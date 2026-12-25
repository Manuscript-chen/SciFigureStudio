"""Warm persistent `agy --input-format stream-json --output-format stream-json` worker pool.

Eliminates the 4-5 second cold CLI boot on every AI chat turn by pre-warming and reusing a
live NDJSON worker process per (project, fig_id, model, effort). Automatically handles
cancellation, session resets, model switches, and clean shutdown with zero orphan processes.
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from ai_runtime import append_ai_trace, parse_agy_stream_event

LOGGER = logging.getLogger("scifigure.agy_pool")


class WarmAgyWorker:
    """Single live persistent agy stream-json process attached to one figure session."""

    def __init__(
        self,
        cmd: List[str],
        cwd: pathlib.Path,
        *,
        model: str,
        effort: str,
        session_id: str = "",
    ) -> None:
        self.cmd = list(cmd)
        self.cwd = cwd
        self.model = model
        self.effort = effort
        self.session_id = session_id
        self.turns_completed = 0
        self.busy = False
        self.ready = False
        self.dead = False
        self.last_used = time.monotonic()
        self._lock = threading.Lock()
        self._ready_ev = threading.Event()
        self._proc: Optional[subprocess.Popen] = None
        self._init_error = ""
        self._start()

    def _start(self) -> None:
        p_kw: Dict[str, Any] = {
            "cwd": str(self.cwd),
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            p_kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            self._proc = subprocess.Popen(self.cmd, **p_kw)
        except OSError as exc:
            self.dead = True
            self._init_error = str(exc)
            self._ready_ev.set()
            return
        threading.Thread(target=self._wait_init, daemon=True).start()

    def _wait_init(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            self.dead = True
            self._ready_ev.set()
            return
        try:
            first = proc.stdout.readline()
            if not first:
                err = proc.stderr.read().strip() if proc.stderr else ""
                self._init_error = err or "agy worker exited before init"
                self.dead = True
            else:
                try:
                    evt = json.loads(first.strip())
                    cid = str(evt.get("conversation_id") or "")
                    if cid:
                        self.session_id = cid
                except json.JSONDecodeError as exc:
                    LOGGER.debug("Ignoring non-JSON init line: %s", exc)
                self.ready = True
        except OSError as exc:
            self._init_error = str(exc)
            self.dead = True
        finally:
            self._ready_ev.set()

    def is_alive(self) -> bool:
        return not self.dead and self._proc is not None and self._proc.poll() is None

    def matches(self, cwd: pathlib.Path, model: str, effort: str, saved_cid: str) -> bool:
        if not self.is_alive():
            return False
        if self.cwd != cwd or self.model != model or self.effort != effort:
            return False
        # If user reset session (saved_cid cleared) after turns completed, restart fresh
        if self.turns_completed > 0 and not saved_cid:
            return False
        return True

    def kill(self) -> None:
        self.dead = True
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except OSError as exc:
                LOGGER.debug("Worker stdin close skipped: %s", exc)
            if os.name == "nt":
                try:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=4,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                except (OSError, subprocess.SubprocessError) as exc:
                    LOGGER.debug("taskkill fallback: %s", exc)
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=2.0)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    proc.kill()
                except OSError as exc2:
                    LOGGER.debug("Worker kill ignored: %s", exc2)
        self._ready_ev.set()

    def run_turn(
        self,
        prompt: str,
        project_dir: pathlib.Path,
        run_id: str,
        on_event: Callable[[str, str, str, str], None],
        timeout_sec: float = 1500.0,
    ) -> Tuple[bool, str, str, int]:
        """Send one user turn on the warm NDJSON pipe and stream events until `result`."""
        self._ready_ev.wait(timeout=25.0)
        if not self.is_alive() or self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            return False, self._init_error or "AI 后台引擎未就绪", self.session_id, -1

        self.busy = True
        self.last_used = time.monotonic()
        t_start = self.last_used
        stream_parts: List[str] = []
        final_reply = ""
        ok = False
        rc = 0
        timed_out = [False]
        eff_timeout = max(30.0, float(timeout_sec or 1500.0))

        def _on_timeout() -> None:
            timed_out[0] = True
            LOGGER.warning("agy worker timed out after %.0fs (run=%s); killing process", eff_timeout, run_id)
            self.kill()

        timer = threading.Timer(eff_timeout, _on_timeout)
        timer.daemon = True
        timer.start()
        try:
            payload = {"event": "user", "message": {"role": "user", "content": prompt}}
            self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()

            for raw_line in self._proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    evt = json.loads(line)
                except json.JSONDecodeError:
                    stream_parts.append(line + "\n")
                    continue
                cid, stage, delta, resp = parse_agy_stream_event(evt)
                append_ai_trace(project_dir, run_id, evt)
                if cid:
                    self.session_id = cid
                if delta:
                    stream_parts.append(delta)
                if resp:
                    final_reply = resp
                on_event(self.session_id, stage, delta, resp)
                if evt.get("event") == "result":
                    res_obj = evt.get("result")
                    st = str(res_obj.get("status") or "SUCCESS").upper() if isinstance(res_obj, dict) else "SUCCESS"
                    ok = st in ("SUCCESS", "OK", "")
                    rc = 0 if ok else (124 if "TIMEOUT" in st else 1)
                    self.turns_completed += 1
                    break
            else:
                # EOF reached unexpectedly (process terminated, timed out, or cancelled)
                self.dead = True
                err_out = self._proc.stderr.read().strip() if self._proc.stderr else ""
                rc = self._proc.poll() if self._proc.poll() is not None else -1
                if not final_reply and not stream_parts and err_out:
                    final_reply = err_out
        except OSError as exc:
            self.dead = True
            final_reply = str(exc)
            rc = -1
        finally:
            timer.cancel()
            self.busy = False
            self.last_used = time.monotonic()
        elapsed = self.last_used - t_start
        reply = final_reply or "".join(stream_parts).strip()
        if timed_out[0] or rc == 124 or (not ok and elapsed >= eff_timeout - 1.0):
            return False, reply or f"AI 执行超过 {int(eff_timeout)} 秒超时。", self.session_id, -124
        return ok, reply, self.session_id, rc


class AgySessionPool:
    """Manages warm persistent agy workers per figure for low-latency in-app AI responses."""

    def __init__(self, agy_cfg: Any, app_dir: pathlib.Path, extra_args: Tuple[str, ...] = ()) -> None:
        self._agy_cfg = agy_cfg
        self._app_dir = app_dir
        self._extra_args = tuple(extra_args)
        self._lock = threading.Lock()
        self._workers: Dict[str, WarmAgyWorker] = {}

    def _spawn(self, project_dir: pathlib.Path, fig_id: str, model: str, effort: str) -> Tuple[Optional[WarmAgyWorker], str, str]:
        if not self._agy_cfg.agy_bin:
            return None, "", ""
        cmd, used_model, used_effort = self._agy_cfg.build_stream_command(
            self._app_dir, project_dir, fig_id, model_override=model, effort_override=effort, extra_args=self._extra_args,
        )
        saved_cid = self._agy_cfg.get_session(project_dir, fig_id)
        w = WarmAgyWorker(cmd, project_dir, model=used_model, effort=used_effort, session_id=saved_cid)
        return w, used_model, used_effort

    def warmup(self, project_dir: pathlib.Path, fig_id: str) -> bool:
        """Pre-warm a live agy worker silently in background if not already warm."""
        if not self._agy_cfg.agy_bin or not fig_id:
            return False
        saved_cid = self._agy_cfg.get_session(project_dir, fig_id)
        model = self._agy_cfg.get_model()
        effort = self._agy_cfg.get_effort()
        with self._lock:
            existing = self._workers.get(fig_id)
            if existing and existing.matches(project_dir, model, effort, saved_cid):
                return True
            if existing:
                if existing.busy:
                    return True
                existing.kill()
                self._workers.pop(fig_id, None)
            # Keep pool bounded to 2 warm workers to stay lightweight on RAM
            if len(self._workers) >= 2:
                idle_keys = [k for k, v in self._workers.items() if not v.busy]
                if idle_keys:
                    oldest = min(idle_keys, key=lambda k: self._workers[k].last_used)
                    self._workers.pop(oldest).kill()
            w, _, _ = self._spawn(project_dir, fig_id, model, effort)
            if w is not None:
                self._workers[fig_id] = w
                return True
        return False

    def acquire(
        self,
        project_dir: pathlib.Path,
        fig_id: str,
        model_override: str = "",
        effort_override: str = "",
    ) -> Tuple[Optional[WarmAgyWorker], str, str, bool]:
        """Acquire or spawn a warm worker; returns (worker, used_model, used_effort, is_followup)."""
        cmd, used_model, used_effort = self._agy_cfg.build_stream_command(
            self._app_dir, project_dir, fig_id, model_override=model_override, effort_override=effort_override, extra_args=self._extra_args,
        )
        saved_cid = self._agy_cfg.get_session(project_dir, fig_id)
        with self._lock:
            existing = self._workers.get(fig_id)
            if existing and not existing.busy and existing.matches(project_dir, used_model, used_effort, saved_cid):
                return existing, used_model, used_effort, existing.turns_completed > 0
            if existing and not existing.busy:
                existing.kill()
                self._workers.pop(fig_id, None)
            w = WarmAgyWorker(cmd, project_dir, model=used_model, effort=used_effort, session_id=saved_cid)
            self._workers[fig_id] = w
            return w, used_model, used_effort, bool(saved_cid)

    def has_warm(self, fig_id: str) -> bool:
        with self._lock:
            w = self._workers.get(fig_id)
            return bool(w and w.is_alive())

    def cancel(self, fig_id: str = "") -> bool:
        with self._lock:
            keys = ([fig_id] if fig_id in self._workers else []) if fig_id else list(self._workers.keys())
            targets = [self._workers.pop(k) for k in keys if k in self._workers]
        for w in targets:
            w.kill()
        return bool(targets)

    def shutdown_all(self) -> None:
        self.cancel("")
