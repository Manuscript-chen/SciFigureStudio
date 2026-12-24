"""Antigravity (`agy`) model/effort preference store, live model discovery, and per-figure session tracking."""
from __future__ import annotations

import logging
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from learning_memory import get_memory_dir
from storage_guard import atomic_write_json, load_json_checked

LOGGER = logging.getLogger("scifigure.agy_bridge")

SAFE_MODEL_RE = re.compile(r"^[a-zA-Z0-9._:/\-]{0,80}$")
SAFE_CID_RE = re.compile(r"^[a-zA-Z0-9._\-]{4,120}$")
VALID_EFFORTS = ("", "none", "low", "medium", "high", "xhigh", "max")
MODELS_TTL_SEC = 600.0

EFFORT_OPTIONS: List[Dict[str, str]] = [
    {"value": "", "label": "自动（随模型默认）"},
    {"value": "low", "label": "低 · 快速响应 (low)"},
    {"value": "medium", "label": "中 · 均衡推理 (medium)"},
    {"value": "high", "label": "高 · 深度规划 (high)"},
    {"value": "xhigh", "label": "极高 · 复杂重构 (xhigh)"},
    {"value": "max", "label": "最高 · 极限思考 (max)"},
    {"value": "none", "label": "关闭思考 (none)"},
]

FALLBACK_MODELS: List[Dict[str, str]] = [
    {"id": "", "label": "跟随 Antigravity 默认"},
    {"id": "gemini-4-neon-high", "label": "Gemini Neon (High)"},
    {"id": "gemini-4-neon-xhigh", "label": "Gemini Neon (XHigh)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini Neon (Medium)"},
    {"id": "gemini-4-neon-low", "label": "Gemini Neon (Low)"},
    {"id": "gemini-4-carbon-high", "label": "Gemini Carbon (High)"},
    {"id": "gemini-4-carbon-medium", "label": "Gemini Carbon (Medium)"},
    {"id": "gemini-helium-high", "label": "Gemini Helium (High)"},
    {"id": "gemini-4-hydrogen-high", "label": "Gemini Hydrogen (High)"},
    {"id": "gemini-pro-orchestrator-neon", "label": "Orchestrator (Neon)"},
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    {"id": "claude-opus-5-5-medium", "label": "Claude Opus 5.5 (Medium)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High)"},
    {"id": "claude-sonnet-5-5-medium", "label": "Claude Sonnet 5.5 (Medium)"},
]


def _session_key(project_dir: pathlib.Path, fig_id: str) -> str:
    return f"{project_dir.name}::{fig_id}"


def _parse_models_stdout(stdout: str) -> List[Dict[str, str]]:
    parsed: List[Dict[str, str]] = []
    seen = {""}
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line or "\t" not in line:
            continue
        mid, label = [p.strip() for p in line.split("\t", 1)]
        if not mid or mid in seen or not SAFE_MODEL_RE.match(mid):
            continue
        seen.add(mid)
        parsed.append({"id": mid, "label": label or mid})
    return parsed


class AgyBridge:
    """Thread-safe Antigravity CLI configuration, model catalog cache, and session ID store."""

    def __init__(self, agy_bin: str = ""):
        self.agy_bin = agy_bin
        self._lock = threading.Lock()
        self._models_cache: List[Dict[str, str]] = []
        self._models_live = False
        self._models_fetched_at = 0.0
        self._state = self._load_state()

    def _config_path(self) -> pathlib.Path:
        return get_memory_dir() / "ai_config.json"

    def _load_state(self) -> Dict[str, Any]:
        default_state: Dict[str, Any] = {"model": "", "effort": "", "sessions": {}}
        data = load_json_checked(self._config_path(), default_state)
        if not isinstance(data, dict):
            return default_state
        model = str(data.get("model") or "").strip()
        effort = str(data.get("effort") or "").strip().lower()
        raw_sess = data.get("sessions") if isinstance(data.get("sessions"), dict) else {}
        sessions = {
            str(k): str(v).strip()
            for k, v in raw_sess.items()
            if isinstance(k, str) and isinstance(v, str) and SAFE_CID_RE.match(v.strip())
        }
        return {
            "model": model if SAFE_MODEL_RE.match(model) else "",
            "effort": effort if effort in VALID_EFFORTS else "",
            "sessions": sessions,
        }

    def _save_state_locked(self) -> None:
        atomic_write_json(self._config_path(), self._state)

    def get_model(self) -> str:
        with self._lock:
            return str(self._state.get("model") or "")

    def get_effort(self) -> str:
        with self._lock:
            return str(self._state.get("effort") or "")

    def get_session(self, project_dir: pathlib.Path, fig_id: str) -> str:
        key = _session_key(project_dir, fig_id)
        with self._lock:
            return str(self._state.get("sessions", {}).get(key) or "")

    def set_session(self, project_dir: pathlib.Path, fig_id: str, cid: str) -> None:
        clean = str(cid or "").strip()
        if not clean or not SAFE_CID_RE.match(clean):
            return
        key = _session_key(project_dir, fig_id)
        with self._lock:
            sess = self._state.setdefault("sessions", {})
            if sess.get(key) == clean:
                return
            sess[key] = clean
            if len(sess) > 80:
                oldest = next(iter(sess))
                sess.pop(oldest, None)
            self._save_state_locked()

    def clear_session(self, project_dir: pathlib.Path, fig_id: str) -> bool:
        key = _session_key(project_dir, fig_id)
        with self._lock:
            sess = self._state.setdefault("sessions", {})
            existed = key in sess
            sess.pop(key, None)
            if existed:
                self._save_state_locked()
            return existed

    def list_models(self, force_refresh: bool = False) -> Tuple[List[Dict[str, str]], bool, str]:
        now = time.monotonic()
        with self._lock:
            saved_model = str(self._state.get("model") or "")
            cached = list(self._models_cache)
            is_live = self._models_live
            fresh = bool(cached and (now - self._models_fetched_at) < MODELS_TTL_SEC)

        note = ""
        if force_refresh and self.agy_bin:
            kwargs: Dict[str, Any] = {
                "capture_output": True,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "timeout": 14,
            }
            if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            try:
                proc = subprocess.run([self.agy_bin, "models"], **kwargs)
                parsed = _parse_models_stdout(proc.stdout or "")
                if proc.returncode == 0 and parsed:
                    cached = [{"id": "", "label": "跟随 Antigravity 默认"}, *parsed]
                    is_live = True
                    note = f"已从本机 Antigravity 同步 {len(parsed)} 个可用模型"
                    with self._lock:
                        self._models_cache = list(cached)
                        self._models_live = True
                        self._models_fetched_at = time.monotonic()
                else:
                    note = "未能读取实时模型列表，已使用内置常用列表"
            except (OSError, subprocess.TimeoutExpired) as exc:
                LOGGER.warning("agy models discovery skipped: %s", exc)
                note = "拉取本机模型列表超时，已使用内置常用列表"
        elif force_refresh and not self.agy_bin:
            note = "未检测到本机 Antigravity CLI，显示内置参考列表"
        elif not fresh and not cached:
            cached = list(FALLBACK_MODELS)
            is_live = False

        if not cached:
            cached = list(FALLBACK_MODELS)
        if saved_model and not any(m["id"] == saved_model for m in cached):
            cached.append({"id": saved_model, "label": f"{saved_model}（已保存）"})
        return cached, is_live, note

    def snapshot(self, project_dir: pathlib.Path, fig_id: str, force_refresh: bool = False) -> Dict[str, Any]:
        models, is_live, note = self.list_models(force_refresh=force_refresh)
        with self._lock:
            model = str(self._state.get("model") or "")
            effort = str(self._state.get("effort") or "")
            cid = str(self._state.get("sessions", {}).get(_session_key(project_dir, fig_id)) or "")
        return {
            "ok": True,
            "agyAvailable": bool(self.agy_bin),
            "model": model,
            "effort": effort,
            "models": models,
            "modelsLive": is_live,
            "modelsNote": note,
            "efforts": list(EFFORT_OPTIONS),
            "figId": fig_id,
            "sessionId": cid,
        }

    def apply_post(self, project_dir: pathlib.Path, active_fig_id: str, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        fig_id = str(body.get("figId") or active_fig_id or "")
        if "model" in body:
            model = str(body.get("model") or "").strip()
            if not SAFE_MODEL_RE.match(model):
                return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "模型标识格式不合法。"}
            with self._lock:
                self._state["model"] = model
                self._save_state_locked()
        if "effort" in body:
            effort = str(body.get("effort") or "").strip().lower()
            if effort not in VALID_EFFORTS:
                return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "思考强度参数不合法。"}
            with self._lock:
                self._state["effort"] = effort
                self._save_state_locked()
        reset_fig = str(body.get("resetSessionFigId") or "").strip()
        if reset_fig:
            self.clear_session(project_dir, reset_fig)
            fig_id = reset_fig
        return 200, self.snapshot(project_dir, fig_id, force_refresh=False)

    def resolve_label(self, model_id: str) -> str:
        clean = str(model_id or "").strip()
        if not clean:
            return "默认模型"
        with self._lock:
            pool = list(self._models_cache) if self._models_cache else list(FALLBACK_MODELS)
        for item in pool:
            if item.get("id") == clean:
                return str(item.get("label") or clean)
        return clean

    def _resolve_model_effort(self, model_override: str = "", effort_override: str = "") -> Tuple[str, str, str]:
        with self._lock:
            eff_model = (model_override or str(self._state.get("model") or "")).strip()
            eff_effort = (effort_override or str(self._state.get("effort") or "")).strip().lower()
        if not SAFE_MODEL_RE.match(eff_model):
            eff_model = ""
        if eff_effort not in VALID_EFFORTS:
            eff_effort = ""
        cli_effort = eff_effort
        if eff_model:
            m_suf = re.match(r"^(.*)-(low|medium|high|xhigh)$", eff_model)
            if m_suf:
                base_m = m_suf.group(1)
                if eff_effort in ("low", "medium", "high", "xhigh"):
                    tier = "high" if (eff_effort == "xhigh" and ("carbon" in base_m or "claude" in base_m)) else eff_effort
                    eff_model = f"{base_m}-{tier}"
                    eff_effort = tier
                    cli_effort = tier
                else:
                    cli_effort = ""
        return eff_model, eff_effort, cli_effort

    def build_command(
        self,
        prompt: str,
        app_dir: pathlib.Path,
        project_dir: pathlib.Path,
        fig_id: str,
        *,
        model_override: str = "",
        effort_override: str = "",
    ) -> Tuple[List[str], str, str]:
        eff_model, eff_effort, cli_effort = self._resolve_model_effort(model_override, effort_override)
        prev_cid = self.get_session(project_dir, fig_id)
        cmd = [
            self.agy_bin, "-p", prompt,
            "--output-format", "stream-json",
            "--mode", "auto",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--add-dir", str(app_dir),
        ]
        if eff_model:
            cmd.extend(["--model", eff_model])
        if cli_effort:
            cmd.extend(["--effort", cli_effort])
        if prev_cid:
            cmd.extend(["-r", prev_cid])
        return cmd, eff_model, eff_effort

    def build_stream_command(
        self,
        app_dir: pathlib.Path,
        project_dir: pathlib.Path,
        fig_id: str,
        *,
        model_override: str = "",
        effort_override: str = "",
        extra_args: Tuple[str, ...] = (),
    ) -> Tuple[List[str], str, str]:
        """Build persistent NDJSON stream-json worker command (eliminates per-turn cold boot)."""
        eff_model, eff_effort, cli_effort = self._resolve_model_effort(model_override, effort_override)
        prev_cid = self.get_session(project_dir, fig_id)
        cmd = [
            self.agy_bin,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--mode", "auto",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--add-dir", str(app_dir),
            *extra_args,
        ]
        if eff_model:
            cmd.extend(["--model", eff_model])
        if cli_effort:
            cmd.extend(["--effort", cli_effort])
        if prev_cid:
            cmd.extend(["-r", prev_cid])
        return cmd, eff_model, eff_effort

    def register_mcp(self, app_dir: pathlib.Path) -> Tuple[int, Dict[str, Any]]:
        """Register SciFigureStudio stdio MCP server into local Antigravity CLI."""
        if not self.agy_bin:
            return 400, {"ok": False, "code": "ERR_AI_UNAVAILABLE", "error": "本机未检测到 Antigravity，安装后可一键注册。"}
        mcp_script = app_dir / "mcp_server.py"
        cmd = [self.agy_bin, "mcp", "add", "sci-figure-studio", "--", sys.executable, str(mcp_script)]
        kwargs: Dict[str, Any] = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 15}
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            proc = subprocess.run(cmd, **kwargs)
        except (OSError, subprocess.TimeoutExpired) as exc:
            LOGGER.warning("Antigravity MCP registration failed: %s", exc)
            return 500, {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"注册 MCP 失败：{exc}"}
        if proc.returncode == 0:
            return 200, {"ok": True, "registered": True, "message": "已将科研图匠注册到 Antigravity MCP（sci-figure-studio），重启或刷新 Antigravity 后即可直接调用。"}
        err_txt = (proc.stderr or proc.stdout or "注册 MCP 失败").strip()
        return 500, {"ok": False, "code": "ERR_BAD_REQUEST", "error": err_txt[:260]}

