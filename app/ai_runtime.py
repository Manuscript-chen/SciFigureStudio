"""In-app AI reference attachment, per-figure job state tracking, and search/render orchestration."""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import pathlib
import re
import shutil
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from ai_search import run_builtin_ai_search
from scene_renderer import render_live_figure
from storage_guard import validate_safe_path

LOGGER = logging.getLogger("scifigure.ai_runtime")
ALLOWED_REF_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


class ReferenceRegistry:
    """Tracks attached reference images per figure and records their SHA-256 hashes for anti-cheat."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_fig: Dict[str, str] = {}
        self._blocked_hashes: Set[str] = set()

    def attach_from_path(self, project_dir: pathlib.Path, fig_id: str, raw_path: str) -> Dict[str, Any]:
        ok_p, code_p, resolved = validate_safe_path(
            raw_path, must_exist=True, expect_dir=False, allow_extensions=ALLOWED_REF_EXTS
        )
        if not ok_p or resolved is None:
            return {"ok": False, "code": code_p, "error": f"Invalid or blocked reference image: {raw_path}"}
        data = resolved.read_bytes()
        return self._save_attached(project_dir, fig_id, resolved.name, data)

    def attach_from_base64(self, project_dir: pathlib.Path, fig_id: str, file_name: str, b64_data: str) -> Dict[str, Any]:
        try:
            raw = base64.b64decode(b64_data.split(",", 1)[-1]) if b64_data else b""
        except (ValueError, TypeError):
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Reference image base64 decode failed."}
        if not raw or len(raw) > 20 * 1024 * 1024:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Reference image empty or exceeds 20MB."}
        safe_name = pathlib.Path(file_name or "reference.png").name
        if pathlib.Path(safe_name).suffix.lower() not in ALLOWED_REF_EXTS:
            safe_name = f"{pathlib.Path(safe_name).stem}.png"
        return self._save_attached(project_dir, fig_id, safe_name, raw)

    def _save_attached(self, project_dir: pathlib.Path, fig_id: str, orig_name: str, data: bytes) -> Dict[str, Any]:
        digest = hashlib.sha256(data).hexdigest()
        ref_dir = project_dir / "drafts" / "ref_attachments"
        ref_dir.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^a-zA-Z0-9_\-.]", "_", orig_name)[:64] or "ref.png"
        dest = ref_dir / f"{fig_id}_{digest[:8]}_{safe}"
        if not dest.exists():
            dest.write_bytes(data)
        with self._lock:
            self._by_fig[fig_id] = str(dest)
            self._blocked_hashes.add(digest)
        return {"ok": True, "figId": fig_id, "refImagePath": str(dest), "sha256": digest, "name": orig_name}

    def get_ref(self, fig_id: str) -> str:
        with self._lock:
            return self._by_fig.get(fig_id, "")

    def clear_ref(self, fig_id: str) -> None:
        with self._lock:
            self._by_fig.pop(fig_id, None)

    def blocked_hashes(self) -> Set[str]:
        with self._lock:
            return set(self._blocked_hashes)


class AIJobTracker:
    """Tracks active/completed in-app AI runs so both SSE UI and callers can inspect exact status."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def start(self, fig_id: str, instruction: str, ref_path: str) -> str:
        run_id = f"run_{uuid.uuid4().hex[:8]}"
        with self._lock:
            self._jobs[run_id] = {
                "runId": run_id, "figId": fig_id, "running": True, "ok": None,
                "cancelled": False, "startedAt": time.time(), "endedAt": None,
                "stage": "启动内置 AI 共绘...", "reply": "", "exitCode": None,
                "refImagePath": ref_path, "instruction": instruction[:160],
            }
            if len(self._jobs) > 80:
                oldest = sorted(self._jobs.values(), key=lambda j: j["startedAt"])[:20]
                for item in oldest:
                    self._jobs.pop(item["runId"], None)
        return run_id

    def update_stage(self, run_id: str, stage: str) -> None:
        with self._lock:
            if run_id in self._jobs:
                self._jobs[run_id]["stage"] = stage

    def finish(self, run_id: str, *, ok: bool, cancelled: bool, reply: str, exit_code: int) -> None:
        with self._lock:
            if run_id in self._jobs:
                j = self._jobs[run_id]
                j["running"] = False
                j["ok"] = ok
                j["cancelled"] = cancelled
                j["reply"] = reply
                j["exitCode"] = exit_code
                j["endedAt"] = time.time()

    def get(self, run_id: str = "") -> Dict[str, Any]:
        with self._lock:
            if run_id and run_id in self._jobs:
                return dict(self._jobs[run_id])
            active = [j for j in self._jobs.values() if j["running"]]
            latest = max(self._jobs.values(), key=lambda j: j["startedAt"]) if self._jobs else None
            return {
                "ok": True,
                "activeCount": len(active),
                "active": active,
                "latest": dict(latest) if latest else None,
            }


def append_ai_trace(project_dir: pathlib.Path, run_id: str, evt: Dict[str, Any]) -> None:
    """Persist compact tool/event trace for full transparency and per-figure provenance records."""
    try:
        tdir = project_dir / "drafts" / "ai_runs"
        tdir.mkdir(parents=True, exist_ok=True)
        su = evt.get("step_update") if isinstance(evt.get("step_update"), dict) else None
        rec: Dict[str, Any] = {"ts": round(time.time(), 1)}
        if su:
            rec["type"] = su.get("step_type")
            rec["state"] = su.get("state")
            rec["tool"] = su.get("tool_name")
            for k in ("tool_input", "input", "args", "command", "response", "text", "error"):
                if k in su and su[k]:
                    rec[k] = str(su[k])[:420]
        else:
            rec["event"] = evt.get("event") or evt.get("type")
            for k in ("error", "result", "text", "response"):
                if k in evt and evt[k]:
                    rec[k] = str(evt[k])[:420]
        if len(rec) > 1:
            with (tdir / f"{run_id}.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError as exc:
        LOGGER.debug("Trace write skipped: %s", exc)


def parse_agy_stream_event(evt: Dict[str, Any]) -> Tuple[str, str, str]:
    """Extract (conversation_id, stage_label, reply_text) from agy --output-format stream-json."""
    cid = str(evt.get("conversation_id") or evt.get("conversationId") or "")
    stage = ""
    reply = ""
    su = evt.get("step_update") if isinstance(evt.get("step_update"), dict) else None
    if su:
        cid = cid or str(su.get("conversation_id") or "")
        stype = str(su.get("step_type") or "")
        state = str(su.get("state") or "")
        tname = str(su.get("tool_name") or "")
        if stype == "tool" and tname:
            stage = f"正在调用 {tname}..." if state == "ACTIVE" else f"已完成 {tname}"
        elif stype == "agent_response":
            stage = "正在规划与总结..."
            for k in ("response", "text", "content", "output"):
                if isinstance(su.get(k), str) and su[k].strip():
                    reply = su[k].strip()
                    break
    for k in ("result", "response", "text", "delta"):
        if isinstance(evt.get(k), str) and evt[k].strip():
            reply = evt[k].strip()
            break
    if not reply and isinstance(evt.get("message"), dict):
        c = evt["message"].get("content")
        if isinstance(c, str):
            reply = c.strip()
        elif isinstance(c, list):
            reply = "".join(x.get("text", "") for x in c if isinstance(x, dict)).strip()
    return cid, stage, reply


def handle_render_request(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    fid = str(body.get("figId") or rt.active_fig_id)
    out_raw = str(body.get("outPath") or "").strip()
    cmp_raw = str(body.get("compareRef") or "").strip() or rt.refs.get_ref(fid)
    cmp_out_raw = str(body.get("compareOut") or "").strip()
    scale = float(body.get("scale", 2.0) or 2.0)

    out_p = None
    if out_raw:
        ok_o, code_o, rp = validate_safe_path(out_raw, must_exist=False)
        if not ok_o or rp is None:
            return 400, {"ok": False, "code": code_o, "error": f"Blocked outPath: {out_raw}"}
        out_p = rp

    cmp_p = None
    if cmp_raw:
        ok_c, code_c, rp = validate_safe_path(cmp_raw, must_exist=True, expect_dir=False)
        if ok_c and rp is not None:
            cmp_p = rp

    cmp_out_p = None
    if cmp_out_raw:
        ok_co, code_co, rp = validate_safe_path(cmp_out_raw, must_exist=False)
        if ok_co and rp is not None:
            cmp_out_p = rp

    res = render_live_figure(
        f"http://127.0.0.1:{rt.port}", rt.store, fid,
        out_png=out_p, compare_ref=cmp_p, compare_out=cmp_out_p, scale=scale,
    )
    return (200 if res.get("ok") else 500), res


def handle_search_request(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    mode = str(body.get("mode") or "paper").strip().lower()
    if mode == "asset":
        from asset_search import search_visual_assets
        query = str(body.get("query") or "").strip()
        if not query:
            return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing asset search query."}
        res = search_visual_assets(
            rt.store.project_dir, query,
            kind=str(body.get("kind") or "all"),
            max_results=max(1, min(12, int(body.get("maxResults") or 6))),
            download=bool(body.get("download", True)),
        )
        return (200 if res.get("ok") else 500), res
    if mode == "map_tile":
        from asset_search import fetch_basemap_tile
        bbox = body.get("bbox")
        if isinstance(bbox, str):
            try:
                bbox = [float(x.strip()) for x in bbox.split(",") if x.strip()]
            except ValueError:
                return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Invalid bbox string."}
        res = fetch_basemap_tile(
            rt.store.project_dir, bbox,
            style=str(body.get("style") or "positron_nolabels"),
            zoom=int(body["zoom"]) if body.get("zoom") is not None else None,
        )
        return (200 if res.get("ok") else 500), res
    query = str(body.get("query") or "").strip()
    if not query:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing search query."}
    res = run_builtin_ai_search(
        rt.store.project_dir,
        query,
        journal_hint=str(body.get("journal") or ""),
        fig_type_hint=str(body.get("figType") or ""),
        max_results=max(1, min(12, int(body.get("maxResults") or 6))),
        download=bool(body.get("download", True)),
        use_ai_expand=bool(body.get("useAiExpand", True)),
        use_web_fallback=bool(body.get("useWebFallback", True)),
        channel=str(body.get("channel") or "auto").strip().lower(),
        agy_bin=rt.agy_bin,
    )
    return (200 if res.get("ok") else 500), res
