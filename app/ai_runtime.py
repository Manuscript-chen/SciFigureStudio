"""In-app AI reference attachment, per-figure job state tracking, and search/render orchestration."""
from __future__ import annotations

import base64
import hashlib
import io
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


def compute_image_dhash(data: bytes) -> Optional[int]:
    """Compute a 64-bit horizontal-gradient perceptual dHash to block re-encoded target reference copies."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data)).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        px = list(im.getdata())
        bits = 0
        for row in range(8):
            off = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
        return bits
    except Exception as exc:  # noqa: BLE001 - non-raster/corrupt image skips dHash cleanly
        LOGGER.debug("dHash computation skipped: %s", exc)
        return None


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
        dh = compute_image_dhash(data)
        with self._lock:
            self._by_fig[fig_id] = str(dest)
            self._blocked_hashes.add(digest)
            if dh is not None:
                self._blocked_hashes.add(f"dhash:{dh:016x}")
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

    def start(self, fig_id: str, instruction: str, ref_path: str, stage_name: str = "auto") -> str:
        run_id = f"run_{uuid.uuid4().hex[:8]}"
        with self._lock:
            self._jobs[run_id] = {
                "runId": run_id, "figId": fig_id, "running": True, "ok": None,
                "cancelled": False, "timedOut": False, "code": "",
                "stageName": str(stage_name or "auto").strip().lower(),
                "appliedOpsCount": 0, "startedAt": time.time(), "endedAt": None,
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

    def record_applied_ops(self, run_id: str, count: int) -> None:
        if not run_id or count <= 0:
            return
        with self._lock:
            if run_id in self._jobs:
                self._jobs[run_id]["appliedOpsCount"] = int(self._jobs[run_id].get("appliedOpsCount") or 0) + int(count)

    def get_applied_ops(self, run_id: str) -> int:
        with self._lock:
            return int((self._jobs.get(run_id) or {}).get("appliedOpsCount") or 0)

    def mark_cancelled(self, fig_id: str = "", run_id: str = "") -> List[str]:
        marked: List[str] = []
        with self._lock:
            for rid, j in self._jobs.items():
                if not j.get("running"):
                    continue
                if run_id and rid != run_id:
                    continue
                if fig_id and j.get("figId") != fig_id:
                    continue
                j["cancelled"] = True
                marked.append(rid)
        return marked

    def is_cancelled(self, run_id: str) -> bool:
        with self._lock:
            return bool(self._jobs.get(run_id, {}).get("cancelled"))

    def finish(
        self,
        run_id: str,
        *,
        ok: bool,
        cancelled: bool,
        reply: str,
        exit_code: int,
        code: str = "",
        timed_out: bool = False,
        applied_ops_count: Optional[int] = None,
    ) -> None:
        with self._lock:
            if run_id in self._jobs:
                j = self._jobs[run_id]
                j["running"] = False
                j["ok"] = ok
                j["cancelled"] = cancelled
                j["timedOut"] = bool(timed_out)
                j["code"] = str(code or "")
                j["reply"] = reply
                j["exitCode"] = exit_code
                if applied_ops_count is not None:
                    j["appliedOpsCount"] = int(applied_ops_count)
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


_TOOL_STAGE_HINTS = (
    ("inspect", "正在读取画布结构与坐标..."),
    ("apply", "正在实时修改画布元素..."),
    ("render", "正在渲染画布并检查视觉效果..."),
    ("search", "正在检索公开学术参考与素材..."),
)


def parse_agy_stream_event(evt: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """Extract (conversation_id, stage_label, text_delta, final_response) from agy stream-json."""
    cid = str(evt.get("conversation_id") or evt.get("conversationId") or "")
    stage = ""
    delta = ""
    final_resp = ""
    su = evt.get("step_update") if isinstance(evt.get("step_update"), dict) else None
    if su:
        cid = cid or str(su.get("conversation_id") or "")
        stype = str(su.get("step_type") or "")
        state = str(su.get("state") or "")
        tname = str(su.get("tool_name") or "")
        if stype == "tool" and tname:
            cmd_blob = f"{tname} {su.get('command') or ''} {su.get('tool_input') or ''} {su.get('input') or ''}".lower()
            if state == "ACTIVE":
                if "read_file" in tname or "view_file" in tname:
                    stage = "正在查看参考图与画布预览..."
                else:
                    matched = next((lbl for kw, lbl in _TOOL_STAGE_HINTS if kw in cmd_blob), "")
                    stage = matched or f"正在调用 {tname}..."
            else:
                stage = f"已完成 {tname}"
        elif stype == "agent_response":
            if isinstance(su.get("text_delta"), str) and su["text_delta"]:
                delta = su["text_delta"]
                stage = "正在生成回复..."
            else:
                stage = "正在规划与总结..."
                for k in ("response", "text", "content", "output"):
                    if isinstance(su.get(k), str) and su[k].strip():
                        final_resp = su[k].strip()
                        break
    res_obj = evt.get("result")
    if isinstance(res_obj, dict):
        cid = cid or str(res_obj.get("conversation_id") or "")
        for k in ("response", "text", "output"):
            if isinstance(res_obj.get(k), str) and res_obj[k].strip():
                final_resp = res_obj[k].strip()
                break
    elif isinstance(res_obj, str) and res_obj.strip():
        final_resp = res_obj.strip()
    if not final_resp and not delta:
        for k in ("response", "text"):
            if isinstance(evt.get(k), str) and evt[k].strip():
                final_resp = evt[k].strip()
                break
        if not final_resp and isinstance(evt.get("delta"), str) and evt["delta"]:
            delta = evt["delta"]
    if not final_resp and isinstance(evt.get("message"), dict):
        c = evt["message"].get("content")
        if isinstance(c, str) and c.strip():
            final_resp = c.strip()
        elif isinstance(c, list):
            joined = "".join(x.get("text", "") for x in c if isinstance(x, dict)).strip()
            if joined:
                final_resp = joined
    return cid, stage, delta, final_resp


def resolve_ref_image_file(project_dir: pathlib.Path, raw_path: str) -> Tuple[Optional[pathlib.Path], str]:
    """Safely resolve a previewable reference/search image strictly inside <project_dir>/drafts/."""
    clean = str(raw_path or "").strip()
    if not clean:
        return None, ""
    preview_exts = ALLOWED_REF_EXTS | {".svg"}
    ok_p, _, resolved = validate_safe_path(clean, must_exist=True, expect_dir=False, allow_extensions=preview_exts)
    if not ok_p or resolved is None:
        return None, ""
    drafts_root = (project_dir / "drafts").resolve()
    try:
        resolved.resolve().relative_to(drafts_root)
    except ValueError:
        return None, ""
    mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml"}
    return resolved, mime_map.get(resolved.suffix.lower(), "application/octet-stream")


def format_model_label(agy_cfg: Any, model_id: str, effort: str) -> str:
    """Return a short human-readable model + effort label for chat headers and status pills."""
    base = agy_cfg.resolve_label(model_id) if hasattr(agy_cfg, "resolve_label") else (model_id or "默认模型")
    eff_map = {"low": "低", "medium": "中", "high": "高", "xhigh": "极高", "max": "最高", "none": "关"}
    tag = eff_map.get(str(effort or "").lower(), "")
    if tag:
        base = re.sub(r"\s*\((High|Medium|Low|XHigh|Max)\)\s*$", "", base, flags=re.I).strip()
        return f"{base} · {tag}"
    return base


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

    cmp_crop = body.get("compareCrop") or None
    cmp_regions = body.get("compareRegions") or None
    auto_panels = bool(body.get("autoPanels", True))
    crop_cfg_raw = str(body.get("cropConfig") or "").strip()
    crop_cfg_p = None
    if crop_cfg_raw:
        ok_cc, code_cc, rp = validate_safe_path(crop_cfg_raw, must_exist=True, expect_dir=False)
        if not ok_cc or rp is None:
            return 400, {"ok": False, "code": code_cc, "error": f"Blocked cropConfig: {crop_cfg_raw}"}
        crop_cfg_p = rp
    res = render_live_figure(
        f"http://127.0.0.1:{rt.port}", rt.store, fid,
        out_png=out_p, compare_ref=cmp_p, compare_out=cmp_out_p,
        compare_crop=cmp_crop, compare_regions=cmp_regions, auto_panels=auto_panels,
        crop_config_path=crop_cfg_p, scale=scale,
    )
    return (200 if res.get("ok") else 500), res


def handle_search_request(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    mode = str(body.get("mode") or "paper").strip().lower()
    excl = body.get("excludeUrls") or body.get("excludeIds") or []
    excl_list = [str(x).strip() for x in excl if str(x).strip()] if isinstance(excl, list) else []
    batch = max(0, int(body.get("batch") or 0))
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
            exclude_urls=excl_list,
            batch=batch,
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
        exclude_urls=excl_list,
        batch=batch,
    )
    return (200 if res.get("ok") else 500), res


def handle_prototypes_request(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    from style_profile_loader import list_style_profiles, match_design_prototypes
    intent = str(body.get("intent") or body.get("query") or "").strip()
    profile = str(body.get("profile") or body.get("styleProfile") or "auto").strip()
    top_k = max(1, min(6, int(body.get("topK") or 3)))
    custom = (rt.templates.list_all().get("templates") or []) if hasattr(rt, "templates") else []
    res = match_design_prototypes(intent, profile=profile, top_k=top_k, extra_templates=custom)
    res["profiles"] = list_style_profiles()
    return 200, res
