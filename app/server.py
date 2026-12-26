#!/usr/bin/env python3
"""Local Live-Canvas Collaboration Server + Chromeless Windows Desktop App Launcher
for SciFigureStudio (科研配图人机协同工作台).

Security defaults:
- Binds 127.0.0.1 by default (use --lan only when explicitly pairing a phone on local Wi-Fi).
- Validates Host and Origin headers on every request + enforces strict Content-Security-Policy.
- Default-deny LAN pairing guard: all non-loopback /api/* reads/writes require a verified pair session.
- Permanently locks local OS folder pickers, directory opening, MCP registration, and shutdown to loopback.
"""
from __future__ import annotations

import argparse
import base64
from http.cookies import CookieError, SimpleCookie
import json
import logging
import os
import pathlib
import queue
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

APP_DIR = pathlib.Path(__file__).resolve().parent
WEB_DIR = APP_DIR / "web"
sys.path.insert(0, str(APP_DIR))

from agy_bridge import AgyBridge
from agy_session_pool import AgySessionPool
from ai_fastpath import try_instant_local_command
from ai_runtime import (
    AIJobTracker, ReferenceRegistry, format_model_label,
    handle_prototypes_request, handle_render_request, handle_search_request, resolve_ref_image_file,
)
from browser_pool import shutdown_browser_pool
from build_info import get_build_info
from chart_recommender import generate_reproducible_python, import_tabular_file, recommend_charts
from chart_renderer import render_chart_svg
from math_renderer import render_latex_svg, run_fast_local_fix
from mobile_pairing import LanBridgeServer, MobilePairingManager, detect_lan_ip, render_qr_terminal
from part_routes import handle_crop_ref, handle_generate_part, handle_part_matte, handle_render_3d_part
from publisher import export_fast_png_bytes, export_native_pptx, export_publication_pdf, export_publication_png, save_quick_export
from scene_engine import SceneStore
from server_helpers import EventHub, launch_desktop_window, open_local_folder, pick_project_directory, replace_stale_server, stream_sse_events
from server_routes_extra import (
    handle_asset_preview_file, handle_bioicons_fetch, handle_bioicons_index, handle_bioicons_preview,
    handle_figure_delete, handle_figure_duplicate, handle_figure_import, handle_figure_rename,
    handle_figure_restore, handle_figure_trash_list, handle_guards_config_get, handle_guards_config_post,
    handle_import_shortlist, handle_project_asset_file, handle_project_assets_delete, handle_project_assets_list,
    handle_project_assets_save, handle_save_asset_to_project, handle_save_template, handle_studio_asset_file,
)
from storage_guard import APP_VERSION, SAFE_ASSET_NAME_RE, SAFE_CSS_NAME_RE, SAFE_JS_NAME_RE, is_loopback_address, is_valid_host_header, is_valid_origin_header, validate_safe_path
from templates_store import TemplatesStore
from workspace_defaults import find_local_agy_bin, resolve_default_project

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
LOGGER = logging.getLogger("scifigure.server")

STRICT_LOOPBACK_PATHS = {
    "/api/project/pick", "/api/project/open", "/api/open-folder", "/api/shutdown",
    "/api/mobile/pairing", "/api/mobile/revoke", "/api/mobile/lan", "/api/ai/mcp-register",
}
PUBLIC_UNPAIRED_API_PATHS = {"/api/health", "/api/mobile/claim"}
HTML_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; connect-src 'self' http: https:; object-src 'none'; base-uri 'self'"
)


class AppRuntime:
    def __init__(self, project_dir: pathlib.Path, port: int, lan_mode: bool = False):
        self.port = port
        self.lan_mode = lan_mode
        self.store = SceneStore(project_dir)
        self.templates = TemplatesStore()
        self.active_fig_id = self.store.payload["figures"][0]["id"]
        self.hub = EventHub()
        self.pairing = MobilePairingManager()
        self.lan_bridge = LanBridgeServer()
        self.ai_lock = threading.Lock()
        self.ai_running = False
        self._ai_procs: Dict[str, Optional[str]] = {}
        self.refs = ReferenceRegistry()
        self.jobs = AIJobTracker()
        self.httpd: Optional[ThreadingHTTPServer] = None
        self.agy_bin = find_local_agy_bin()
        self.agy_cfg = AgyBridge(self.agy_bin)
        self.agy_pool = AgySessionPool(self.agy_cfg, APP_DIR, extra_args=("--print-timeout", "1500s"))

    def switch_project(self, new_dir: pathlib.Path) -> Dict[str, Any]:
        self.store = SceneStore(new_dir)
        self.active_fig_id = self.store.payload["figures"][0]["id"]
        self.hub.broadcast("project_changed", {"projectDir": str(self.store.project_dir), "activeFigId": self.active_fig_id})
        return self.bootstrap_data()

    def health_data(self) -> Dict[str, Any]:
        bi = get_build_info()
        return {
            "ok": True, "app": "SciFigureStudio", "version": APP_VERSION,
            "buildCommit": bi["commit"], "buildTime": bi["buildTime"], "buildSource": bi["source"], "appDir": bi["appDir"],
            "pid": os.getpid(), "projectDir": str(self.store.project_dir),
            "agyAvailable": bool(self.agy_bin), "lanMode": self.lan_mode, "aiRunning": self.ai_running,
        }

    @staticmethod
    def _public_scene(sc: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in sc.items() if k != "checkpoints"} if isinstance(sc, dict) else sc

    def bootstrap_data(
        self,
        *,
        is_loopback: bool = True,
        is_paired: bool = False,
        fig_id: str = "",
        render_mode: bool = False,
        meta_only: bool = False,
    ) -> Dict[str, Any]:
        target_fid = fig_id if (fig_id and fig_id in self.store.scenes) else self.active_fig_id
        if meta_only:
            scenes_out: Dict[str, Any] = {}
        elif fig_id and fig_id in self.store.scenes:
            scenes_out = {fig_id: self._public_scene(self.store.get_scene(fig_id))}
        elif len(self.store.scenes) > 12:
            scenes_out = {target_fid: self._public_scene(self.store.get_scene(target_fid))}
        else:
            scenes_out = {k: self._public_scene(v) for k, v in self.store.scenes.items()}
        payload_out = self.store.payload
        if render_mode and fig_id:
            figs = [f for f in (self.store.payload.get("figures") or []) if f.get("id") == fig_id]
            if figs:
                payload_out = {**self.store.payload, "figures": figs}
        return {
            "ok": True, "version": APP_VERSION, "buildInfo": get_build_info(),
            "projectDir": str(self.store.project_dir), "activeFigId": target_fid,
            "serverUrl": f"http://127.0.0.1:{self.port}",
            "lanMode": self.lan_mode, "lanUrl": self._lan_url() if self.lan_mode else "",
            "isLoopback": is_loopback, "mobilePaired": is_paired,
            "aiAuthorized": is_loopback or (self.lan_mode and is_paired),
            "pairedCount": self.pairing.paired_count(), "agyAvailable": bool(self.agy_bin),
            "aiRunning": self.ai_running, "aiConfig": self.agy_cfg.snapshot(self.store.project_dir, target_fid),
            "payload": payload_out, "scenes": scenes_out, "lazyScenes": len(scenes_out) < len(self.store.scenes),
            "memories": self.store.get_relevant_memories(),
        }

    def _lan_url(self) -> str:
        if self.lan_bridge.lan_url:
            return self.lan_bridge.lan_url
        ip = detect_lan_ip()
        return f"http://{ip}:{self.port}" if ip else f"http://127.0.0.1:{self.port}"

    def toggle_lan_mode(self, enabled: bool) -> Dict[str, Any]:
        if enabled:
            if not self.lan_mode:
                ok_l, err_l, url_l = self.lan_bridge.enable(self.port, make_handler(self))
                if not ok_l:
                    return {"ok": False, "code": "ERR_BAD_REQUEST", "error": err_l, "lanMode": False}
                self.lan_mode = True
                return {"ok": True, "lanMode": True, "dynamicLan": True, **self.pairing.info(url_l)}
            return {"ok": True, "lanMode": True, "dynamicLan": self.lan_bridge.active, **self.pairing.info(self._lan_url())}
        self.lan_bridge.disable()
        self.pairing.rotate(clear_sessions=True)
        self.lan_mode = False
        return {"ok": True, "lanMode": False, "dynamicLan": False, **self.pairing.info("")}

    def preview_ai_context(self, fig_id: str, instruction: str, selected_ids: List[str], ref_image_path: str = "", is_followup: bool = False, style_profile: str = "auto", blind_create: bool = False, stage: str = "auto") -> Dict[str, Any]:
        eff_ref = ref_image_path or self.refs.get_ref(fig_id)
        return {"ok": True, **self.store.build_ai_prompt(fig_id, instruction, selected_ids, f"http://127.0.0.1:{self.port}", ref_image_path=eff_ref, is_followup=is_followup, style_profile=style_profile, blind_create=blind_create, stage=stage)}

    def cancel_in_app_ai(self, fig_id: str = "", run_id: str = "") -> Dict[str, Any]:
        self.jobs.mark_cancelled(fig_id=fig_id, run_id=run_id)
        stopped = self.agy_pool.cancel(fig_id)
        if stopped:
            self.hub.broadcast("ai_status", {"running": False, "figId": fig_id, "runId": run_id, "stage": "已停止本次 AI 操作"})
        return {"ok": True, "cancelled": stopped}

    def run_in_app_ai(self, fig_id: str, instruction: str, selected_ids: List[str], ref_image_path: str = "", reset_session: bool = False, model: str = "", effort: str = "", client_bboxes: Optional[Dict[str, Any]] = None, client_overlaps: Optional[List[Any]] = None, style_profile: str = "auto", blind_create: bool = False, stage: str = "auto") -> Dict[str, Any]:
        t_fast = time.monotonic()
        pre_snap = self.store.capture_checkpoint_snapshot(fig_id)
        fast = None if blind_create else try_instant_local_command(self.store, fig_id, instruction, selected_ids, ref_image_path=(ref_image_path or self.refs.get_ref(fig_id)), client_bboxes=client_bboxes, client_overlaps=client_overlaps)
        if fast is not None:
            run_id = self.jobs.start(fig_id, instruction, "")
            self.store.create_turn_checkpoint(fig_id, run_id, f"AI: {instruction[:24]}", pre_state=pre_snap)
            dur = round(max(0.01, time.monotonic() - t_fast), 2)
            self.jobs.finish(run_id, ok=bool(fast.get("ok")), cancelled=False, reply=str(fast.get("reply") or ""), exit_code=0)
            if fast.get("ok") and int(fast.get("changed") or 0) > 0:
                self.hub.broadcast("scene_update", {"figId": fig_id, "actor": "ai", "runId": run_id, "note": fast.get("note", "极速修改"), "scene": self.store.get_scene(fig_id)})
            self.hub.broadcast("ai_done", {"ok": bool(fast.get("ok")), "cancelled": False, "runId": run_id, "figId": fig_id, "modelLabel": "本地极速引擎", "durationSec": dur, "reply": str(fast.get("reply") or "已完成。"), "exitCode": 0})
            return {"ok": True, "started": True, "instant": True, "runId": run_id, "figId": fig_id, "modelLabel": "本地极速引擎"}

        if not self.agy_bin:
            return {"ok": False, "code": "ERR_AI_UNAVAILABLE", "error": "Local agy CLI not found."}
        if ref_image_path:
            att = self.refs.attach_from_path(self.store.project_dir, fig_id, ref_image_path)
            if not att.get("ok"):
                return att
            ref_image_path = att["refImagePath"]
            self.store.blocked_ref_hashes = self.refs.blocked_hashes()
        eff_ref = ref_image_path or self.refs.get_ref(fig_id)
        norm_stage = str(stage or "auto").strip().lower()
        with self.ai_lock:
            if fig_id in self._ai_procs:
                return {"ok": False, "code": "ERR_AI_BUSY", "error": "An AI task is already running on this figure."}
            if len(self._ai_procs) >= 4:
                return {"ok": False, "code": "ERR_AI_QUEUE_FULL", "error": "Global AI concurrency cap (4/4 active figures) reached; retry once a slot frees."}
            run_id = self.jobs.start(fig_id, instruction, eff_ref, stage_name=norm_stage)
            self._ai_procs[fig_id] = run_id
            self.ai_running = True
            if reset_session or norm_stage == "review":
                self.agy_cfg.clear_session(self.store.project_dir, fig_id)
                self.agy_pool.cancel(fig_id)

        self.store.create_turn_checkpoint(fig_id, run_id, f"AI: {instruction[:24]}", pre_state=pre_snap)
        warm_worker, used_model, used_effort, is_followup = self.agy_pool.acquire(self.store.project_dir, fig_id, model_override=model, effort_override=effort)
        is_indep_review = norm_stage == "review"
        ctx = self.preview_ai_context(fig_id, instruction, selected_ids, ref_image_path=eff_ref, is_followup=(is_followup and not eff_ref and not blind_create and not is_indep_review), style_profile=style_profile, blind_create=blind_create, stage=norm_stage)
        eff_stage = str(ctx.get("stage") or norm_stage or "auto").strip().lower()
        pf = ctx.get("preflight") or {}
        if not pf.get("ok", True):
            with self.ai_lock:
                self._ai_procs.pop(fig_id, None)
                self.ai_running = bool(self._ai_procs)
            self.jobs.finish(run_id, ok=False, cancelled=False, reply="提示词长度超过上限，已拦截。", exit_code=2)
            return {"ok": False, "code": "ERR_PROMPT_OVER_LIMIT", "error": "; ".join(v.get("message", "") for v in (pf.get("violations") or [])) or "Prompt exceeds preflight length/token limit.", "preflight": pf}
        sc_meta = self.store.get_scene(fig_id).setdefault("meta", {})
        sc_meta["styleProfileInjected"] = ctx.get("styleProfileInjected", "auto")
        sc_meta["promptAudit"] = {"stage": ctx.get("stage", "auto"), "independentContext": bool(ctx.get("independentContext")), "totalChars": pf.get("totalChars"), "estTokens": pf.get("estTokens"), "styleProfileInjected": ctx.get("styleProfileInjected", "auto")}
        model_lbl = format_model_label(self.agy_cfg, used_model, used_effort)

        def worker() -> None:
            t0 = time.monotonic()
            cur_cid = self.agy_cfg.get_session(self.store.project_dir, fig_id)
            stream_buf: List[str] = []
            try:
                stage0 = f"已就绪 {model_lbl}，正在响应..." if (warm_worker and warm_worker.ready) else f"正在唤醒 {model_lbl}..."
                self.hub.broadcast("ai_status", {"running": True, "runId": run_id, "figId": fig_id, "sessionId": cur_cid, "modelLabel": model_lbl, "stage": stage0})

                def on_evt(cid: str, stage: str, delta: str, resp: str) -> None:
                    nonlocal cur_cid
                    cid_changed = bool(cid and cid != cur_cid)
                    if cid:
                        cur_cid = cid
                        self.agy_cfg.set_session(self.store.project_dir, fig_id, cid)
                    if stage or cid_changed:
                        if stage:
                            self.jobs.update_stage(run_id, stage)
                        self.hub.broadcast("ai_status", {"running": True, "runId": run_id, "figId": fig_id, "sessionId": cur_cid, "modelLabel": model_lbl, "stage": stage or f"已连接 {model_lbl}..."})
                    if delta:
                        stream_buf.append(delta)
                        self.hub.broadcast("ai_stream", {"runId": run_id, "figId": fig_id, "delta": delta, "fullText": "".join(stream_buf)[-12000:], "modelLabel": model_lbl})
                    elif resp:
                        self.hub.broadcast("ai_stream", {"runId": run_id, "figId": fig_id, "delta": "", "fullText": resp[-12000:], "modelLabel": model_lbl})

                ok_t, reply_t, final_cid, rc = warm_worker.run_turn(ctx["prompt"], self.store.project_dir, run_id, on_evt, timeout_sec=1500.0) if warm_worker else (False, "AI 后台不可用", cur_cid, -1)
                if final_cid:
                    cur_cid = final_cid
                    self.agy_cfg.set_session(self.store.project_dir, fig_id, final_cid)
                dur = round(time.monotonic() - t0, 1)
                was_cancelled = self.jobs.is_cancelled(run_id)
                sc_after = self.store.get_scene(fig_id)
                applied_n = self.jobs.get_applied_ops(run_id)
                timed_out = bool(not was_cancelled and (rc == -124 or (dur >= 1500.0 and applied_n == 0)))
                empty_blind = bool(blind_create and eff_stage not in ("plan", "retrieve", "review") and ok_t and not was_cancelled and len(sc_after.get("addedItems") or []) == 0)
                err_code = ""
                if timed_out and applied_n == 0:
                    ok_t, err_code = False, "ERR_AI_TIMEOUT"
                    reply_t = f"AI 响应超过 1500s 且未写入任何画布操作（ERR_AI_TIMEOUT），请拆分任务或通过 status --run-id {run_id} 核查后重试。"
                elif empty_blind:
                    ok_t, reply_t = False, "AI 输出了文字规划但未调用 apply 写入画布（元素数为 0），请重试。"
                reply = "已按你的要求停止本次 AI 修改。" if was_cancelled else (reply_t or ("已完成画布修改。" if ok_t else "本次未收到回复，请重试。"))
                self.jobs.finish(run_id, ok=(ok_t and not was_cancelled), cancelled=was_cancelled, reply=reply[:120000], exit_code=rc, code=err_code, timed_out=timed_out, applied_ops_count=applied_n)
                self.hub.broadcast("ai_done", {"ok": ok_t and not was_cancelled, "cancelled": was_cancelled, "timedOut": timed_out, "code": err_code, "stage": eff_stage, "appliedOpsCount": applied_n, "runId": run_id, "figId": fig_id, "sessionId": cur_cid, "model": used_model, "modelLabel": model_lbl, "effort": used_effort, "durationSec": dur, "reply": reply[:120000], "exitCode": rc})
            except OSError as exc:
                LOGGER.error("AI worker error: %s", exc)
                self.jobs.finish(run_id, ok=False, cancelled=False, reply=str(exc), exit_code=-1)
                self.hub.broadcast("ai_done", {"ok": False, "cancelled": False, "runId": run_id, "figId": fig_id, "modelLabel": model_lbl, "code": "ERR_AI_UNAVAILABLE", "reply": str(exc), "exitCode": -1})
            finally:
                with self.ai_lock:
                    self._ai_procs.pop(fig_id, None)
                    self.ai_running = bool(self._ai_procs)
                self.hub.broadcast("ai_status", {"running": self.ai_running, "runId": run_id, "figId": fig_id, "stage": ""})

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "started": True, "runId": run_id, "figId": fig_id, "modelLabel": model_lbl, "promptVersion": ctx.get("promptVersion", "")}


def make_handler(rt: AppRuntime):
    class Handler(BaseHTTPRequestHandler):
        def _paired_cors(self) -> Dict[str, str]:
            origin = self.headers.get("Origin", "").strip()
            if rt.lan_mode and origin in ("null", "file://") and self._has_valid_pair_session():
                return {"Access-Control-Allow-Origin": "null", "Access-Control-Allow-Headers": "Content-Type, X-Pair-Session"}
            return {}

        def _send_json(self, obj: Any, status: int = 200, extra_headers: Optional[Dict[str, str]] = None) -> None:
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for hk, hv in {**self._paired_cors(), **(extra_headers or {})}.items():
                self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(data)

        def _get_pair_session(self) -> str:
            hdr_tok = self.headers.get("X-Pair-Session", "").strip()
            if hdr_tok:
                return hdr_tok
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            q_tok = (qs.get("pair_session") or [""])[0].strip()
            if q_tok:
                return q_tok
            raw_cookie = self.headers.get("Cookie", "")
            if not raw_cookie:
                return ""
            jar = SimpleCookie()
            try:
                jar.load(raw_cookie)
            except CookieError as exc:
                LOGGER.debug("Malformed Cookie header ignored: %s", exc)
                return ""
            morsel = jar.get(MobilePairingManager.COOKIE_NAME)
            return morsel.value if morsel else ""

        def _has_valid_pair_session(self) -> bool:
            return rt.lan_mode and rt.pairing.is_valid_session(self._get_pair_session())

        def _is_true_loopback(self) -> bool:
            if not is_loopback_address(self.client_address[0]):
                return False
            fwd = self.headers.get("X-Forwarded-For", "").strip()
            if fwd:
                first_hop = fwd.split(",", 1)[0].strip()
                if not is_loopback_address(first_hop):
                    return False
            return True

        def _drain_request_body(self) -> None:
            try:
                n = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                return
            if 0 < n <= 65536:
                try:
                    self.rfile.read(n)
                except OSError as exc:
                    LOGGER.debug("Ignoring drain error on rejected POST: %s", exc)

        def _reject(self, obj: Dict[str, Any], is_post: bool, status: int = 403) -> bool:
            if is_post:
                self._drain_request_body()
            self._send_json(obj, status)
            return False

        def _check_request_guards(self, path: str, is_post: bool) -> bool:
            host = self.headers.get("Host", "")
            if not is_valid_host_header(host, rt.lan_mode):
                return self._reject({"ok": False, "code": "ERR_INVALID_HOST", "error": "Invalid Host header."}, is_post)
            if is_post:
                origin = self.headers.get("Origin", "")
                if origin in ("null", "file://") and self._has_valid_pair_session():
                    pass
                elif not is_valid_origin_header(origin, host, rt.lan_mode):
                    return self._reject({"ok": False, "code": "ERR_INVALID_ORIGIN", "error": "Cross-origin POST blocked."}, is_post)
            if not self._is_true_loopback():
                if path in STRICT_LOOPBACK_PATHS or not rt.lan_mode:
                    return self._reject({"ok": False, "code": "ERR_NON_LOOPBACK", "error": "Endpoint restricted to loopback client."}, is_post)
                if path.startswith("/api/") and path not in PUBLIC_UNPAIRED_API_PATHS and not self._has_valid_pair_session():
                    return self._reject({"ok": False, "code": "ERR_PAIR_REQUIRED", "error": "Mobile pairing required."}, is_post)
            return True

        def _read_json(self) -> Optional[Dict[str, Any]]:
            try:
                n = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                return None
            if n <= 0:
                return {}
            if n > 25 * 1024 * 1024:
                return None
            try:
                raw = self.rfile.read(n).decode("utf-8")
                obj = json.loads(raw)
                return obj if isinstance(obj, dict) else None
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                LOGGER.warning("Malformed JSON payload: %s", exc)
                return None

        def _serve_file(self, target: pathlib.Path, ctype: str, extra_headers: Optional[Dict[str, str]] = None) -> None:
            if not target.exists() or not target.is_file():
                self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": "Asset not found."}, 404)
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for hk, hv in (extra_headers or {}).items():
                self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            for hk, hv in self._paired_cors().items():
                self.send_header(hk, hv)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)
            if not self._check_request_guards(path, is_post=False):
                return

            if path in ("/", "/index.html"):
                if rt.lan_mode and "pair" in qs:
                    tok = (qs.get("pair") or [""])[0]
                    ok_p, _, sid = rt.pairing.claim(token=tok, client_ip=self.client_address[0], user_agent=self.headers.get("User-Agent", ""))
                    self.send_response(302)
                    if ok_p:
                        self.send_header("Set-Cookie", f"{MobilePairingManager.COOKIE_NAME}={sid}; Path=/; HttpOnly; SameSite=Lax")
                        self.send_header("Location", "/?paired=1")
                    else:
                        self.send_header("Location", "/?pair_err=1")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                return self._serve_file(WEB_DIR / "index.html", "text/html; charset=utf-8", {"Content-Security-Policy": HTML_CSP})
            if path in ("/styles.css", "/manifest.webmanifest", "/sw.js", "/icon.svg", "/icon-192.png", "/icon-512.png"):
                _sm = {"/styles.css": ("styles.css", "text/css; charset=utf-8", None), "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8", None), "/sw.js": ("sw.js", "application/javascript; charset=utf-8", {"Service-Worker-Allowed": "/"}), "/icon.svg": ("icon.svg", "image/svg+xml", None), "/icon-192.png": ("icon-192.png", "image/png", None), "/icon-512.png": ("icon-512.png", "image/png", None)}[path]
                return self._serve_file(WEB_DIR / _sm[0], _sm[1], _sm[2])
            if path.startswith("/css/"):
                name = path[5:]
                return self._serve_file(WEB_DIR / "css" / name, "text/css; charset=utf-8") if SAFE_CSS_NAME_RE.match(name) else self._send_json({"ok": False, "code": "ERR_PATH_BLOCKED", "error": "Invalid stylesheet path."}, 400)
            if path.startswith("/js/"):
                name = path[4:]
                return self._serve_file(WEB_DIR / "js" / name, "application/javascript; charset=utf-8") if SAFE_JS_NAME_RE.match(name) else self._send_json({"ok": False, "code": "ERR_PATH_BLOCKED", "error": "Invalid module path."}, 400)
            if path.startswith("/assets/"):
                name = path[8:]
                return self._serve_file(WEB_DIR / "assets" / name, "application/json; charset=utf-8") if SAFE_ASSET_NAME_RE.match(name) else self._send_json({"ok": False, "code": "ERR_PATH_BLOCKED", "error": "Invalid asset path."}, 400)
            if path == "/api/health":
                return self._send_json(rt.health_data())
            if path == "/api/bootstrap":
                b_fid = (qs.get("fig") or [""])[0].strip()
                b_rm = (qs.get("render_mode") or [""])[0] == "1"
                b_mo = (qs.get("metaOnly") or [""])[0] == "1"
                return self._send_json(rt.bootstrap_data(
                    is_loopback=self._is_true_loopback(), is_paired=self._has_valid_pair_session(),
                    fig_id=b_fid, render_mode=b_rm, meta_only=b_mo,
                ))
            if path == "/api/mobile/pairing":
                lan_url = rt._lan_url() if rt.lan_mode else ""
                return self._send_json({"ok": True, "lanMode": rt.lan_mode, "dynamicLan": rt.lan_bridge.active, **rt.pairing.info(lan_url)})
            if path == "/api/templates":
                summary = (qs.get("summary") or [""])[0] == "1"
                return self._send_json(rt.templates.list_all(summary=summary))
            if path == "/api/templates/item":
                tid = (qs.get("id") or [""])[0]
                res_ti = rt.templates.get_item(tid)
                return self._send_json(res_ti, 200 if res_ti.get("ok") else 404)
            if path == "/api/bioicons/index":
                st_bi, res_bi = handle_bioicons_index(rt, qs)
                return self._send_json(res_bi, st_bi)
            if path == "/api/bioicons/preview":
                st_bp, raw_bp, ctype_bp = handle_bioicons_preview(rt, qs)
                if not raw_bp:
                    return self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": ctype_bp}, st_bp)
                self.send_response(200); self.send_header("Content-Type", ctype_bp); self.send_header("Content-Length", str(len(raw_bp))); self.send_header("Cache-Control", "public, max-age=86400"); self.end_headers(); self.wfile.write(raw_bp); return
            if path == "/api/assets/project":
                st_pa, res_pa = handle_project_assets_list(rt, qs)
                return self._send_json(res_pa, st_pa)
            if path == "/api/assets/project/file":
                pa_p, pa_ct = handle_project_asset_file(rt, qs)
                return self._serve_file(pa_p, pa_ct) if pa_p else self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": "Project asset file not found."}, 404)
            if path == "/api/assets/preview":
                ap_p, ap_ct = handle_asset_preview_file(rt, qs)
                return self._serve_file(ap_p, ap_ct) if ap_p else self._send_json({"ok": False, "code": "ERR_PATH_BLOCKED", "error": "Asset preview unavailable."}, 404)
            if path == "/api/studio-asset":
                sa_p, sa_ct = handle_studio_asset_file(rt, qs)
                return self._serve_file(sa_p, sa_ct) if sa_p else self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": "Studio asset not found."}, 404)
            if path == "/api/figures/trash":
                st_ft, res_ft = handle_figure_trash_list(rt)
                return self._send_json(res_ft, st_ft)
            if path == "/api/inspect":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                if (qs.get("versionOnly") or [""])[0] == "1":
                    sc = rt.store.get_scene(fid)
                    return self._send_json({"ok": True, "figId": fid, "version": sc.get("version", 1), "scene": rt._public_scene(sc) if (qs.get("includeScene") or [""])[0] == "1" else None})
                return self._send_json(rt.store.inspect_scene(fid))
            if path == "/api/trace":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                return self._send_json(rt.store.extract_edit_trace(fid))
            if path == "/api/ai/config":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                if (qs.get("warmup") or [""])[0] == "1":
                    rt.agy_pool.warmup(rt.store.project_dir, fid)
                return self._send_json(rt.agy_cfg.snapshot(rt.store.project_dir, fid, force_refresh=(qs.get("refresh") or [""])[0] == "1"))
            if path == "/api/guards/config": st_gc, res_gc = handle_guards_config_get(rt); return self._send_json(res_gc, st_gc)
            if path == "/api/ai/status":
                rid = (qs.get("runId") or [""])[0]
                return self._send_json(rt.jobs.get(rid))
            if path == "/api/ai/ref-image":
                img_p, ctype = resolve_ref_image_file(rt.store.project_dir, (qs.get("path") or [""])[0])
                return self._serve_file(img_p, ctype) if img_p else self._send_json({"ok": False, "code": "ERR_PATH_BLOCKED", "error": "Reference image blocked or missing."}, 404)
            if path == "/api/state/summary":
                from benchmark_state import build_unified_state_summary
                rdir = (qs.get("resultsDir") or [""])[0]
                return self._send_json(build_unified_state_summary(pathlib.Path(rdir) if rdir else None))
            if path == "/api/ai/preview":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                inst = (qs.get("instruction") or [""])[0]
                sel = [x for x in (qs.get("selected") or [""])[0].split(",") if x]
                stg = (qs.get("stage") or ["auto"])[0]
                return self._send_json(rt.preview_ai_context(fid, inst, sel, stage=stg))
            if path == "/api/events":
                return stream_sse_events(self, rt.hub, self._paired_cors())
            self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown route: {path}"}, 404)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if not self._check_request_guards(path, is_post=True):
                return

            body = self._read_json()
            if body is None:
                return self._send_json({"ok": False, "code": "ERR_INVALID_JSON", "error": "Invalid JSON body."}, 400)

            if path == "/api/scene":
                fid = body.get("figId") or rt.active_fig_id
                rt.active_fig_id = fid
                base_v = body.get("baseVersion")
                exp_v = int(base_v) if isinstance(base_v, (int, float)) and not body.get("forceOverwrite") else None
                sc_in = body.get("scene") or {}
                if isinstance(sc_in, dict) and body.get("bump", True):
                    from acceptance_gate import normalize_provenance
                    p0 = (rt.store.get_scene(fid).get("meta") or {}).get("provenance")
                    sc_in.setdefault("meta", {})["provenance"] = normalize_provenance(p0, actor="human", entry_point="ui", manual_modified=True)
                saved = rt.store.save_scene(fid, sc_in, bump_version=bool(body.get("bump", True)), expected_version=exp_v)
                if saved.get("_conflict"):
                    return self._send_json({"ok": False, "code": "ERR_VERSION_CONFLICT", "version": saved["version"], "scene": saved["scene"]}, 409)
                if body.get("broadcast", True):
                    rt.hub.broadcast("scene_update", {"figId": fid, "actor": "human", "senderId": str(body.get("senderId") or ""), "scene": saved})
                return self._send_json({"ok": True, "version": saved["version"]})

            if path == "/api/ops":
                fid = body.get("figId") or rt.active_fig_id
                rt.active_fig_id = fid
                res = rt.store.apply_ops(
                    fid, body.get("ops") or [], actor=body.get("actor", "ai"), note=body.get("note", "AI 协助修改"),
                    force=bool(body.get("force", False)), entry_point=str(body.get("entryPoint") or ""),
                    external_script_ops=bool(body.get("externalScriptOps", False)), source_script=str(body.get("sourceScript") or ""),
                )
                ok_ops = sum(1 for r_op in (res.get("results") or []) if r_op.get("ok"))
                if ok_ops > 0 and rt._ai_procs.get(fid):
                    rt.jobs.record_applied_ops(str(rt._ai_procs.get(fid) or ""), ok_ops)
                rt.hub.broadcast("scene_update", {"figId": fid, "actor": body.get("actor", "ai"), "senderId": str(body.get("senderId") or ""), "note": res.get("note", ""), "scene": rt.store.get_scene(fid)})
                return self._send_json(res)

            if path == "/api/ai/preview":
                fid = body.get("figId") or rt.active_fig_id
                inst = str(body.get("instruction") or "").strip()
                sel = body.get("selectedIds") if isinstance(body.get("selectedIds"), list) else []
                return self._send_json(rt.preview_ai_context(fid, inst, sel, ref_image_path=str(body.get("refImagePath") or ""), style_profile=str(body.get("styleProfile") or body.get("profile") or "auto"), blind_create=bool(body.get("blindCreate", False)), stage=str(body.get("stage") or "auto")))
            if path == "/api/ai/prototypes":
                st_p, res_p = handle_prototypes_request(rt, body)
                return self._send_json(res_p, st_p)
            if path == "/api/ai/attach-ref":
                fid = body.get("figId") or rt.active_fig_id
                if body.get("clear"):
                    rt.refs.clear_ref(fid)
                    return self._send_json({"ok": True, "figId": fid, "refImagePath": ""})
                res = rt.refs.attach_from_base64(rt.store.project_dir, fid, str(body.get("fileName") or "ref.png"), str(body.get("base64Data") or "")) if body.get("base64Data") else rt.refs.attach_from_path(rt.store.project_dir, fid, str(body.get("path") or ""))
                if res.get("ok"):
                    rt.store.blocked_ref_hashes = rt.refs.blocked_hashes()
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/ai/search":
                st_code, res = handle_search_request(rt, body)
                return self._send_json(res, st_code)
            if path == "/api/render":
                st_code, res = handle_render_request(rt, body)
                return self._send_json(res, st_code)
            if path == "/api/ai/config":
                st_cfg, res_cfg = rt.agy_cfg.apply_post(rt.store.project_dir, rt.active_fig_id, body)
                fid_cfg = str(body.get("figId") or rt.active_fig_id)
                if st_cfg == 200 and any(k in body for k in ("model", "effort", "resetSessionFigId")) and rt.agy_pool.has_warm(fid_cfg):
                    rt.agy_pool.warmup(rt.store.project_dir, fid_cfg)
                return self._send_json(res_cfg, st_cfg)
            if path == "/api/ai/mcp-register":
                st_m, res_m = rt.agy_cfg.register_mcp(APP_DIR)
                return self._send_json(res_m, st_m)

            if path == "/api/ai/run":
                fid = body.get("figId") or rt.active_fig_id
                inst = str(body.get("instruction") or "").strip()
                if not inst:
                    return self._send_json({"ok": False, "code": "ERR_EMPTY_INSTRUCTION", "error": "Empty AI instruction."}, 400)
                sel = body.get("selectedIds") if isinstance(body.get("selectedIds"), list) else []
                return self._send_json(rt.run_in_app_ai(fid, inst, sel, ref_image_path=str(body.get("refImagePath") or ""), reset_session=bool(body.get("resetSession", False)), model=str(body.get("model") or ""), effort=str(body.get("effort") or ""), client_bboxes=body.get("clientBboxes"), client_overlaps=body.get("clientOverlaps"), style_profile=str(body.get("styleProfile") or body.get("profile") or "auto"), blind_create=bool(body.get("blindCreate", False)), stage=str(body.get("stage") or "auto")))
            if path == "/api/ai/cancel":
                return self._send_json(rt.cancel_in_app_ai(fig_id=str(body.get("figId") or ""), run_id=str(body.get("runId") or "")))
            if path == "/api/ai/quick":
                fid = body.get("figId") or rt.active_fig_id
                action = str(body.get("action") or "").strip()
                sel = body.get("selectedIds") if isinstance(body.get("selectedIds"), list) else []
                res = run_fast_local_fix(rt.store, fid, action, sel, client_bboxes=body.get("clientBboxes"), client_overlaps=body.get("clientOverlaps"))
                if res.get("ok") and res.get("changed", 0) > 0:
                    sc_now = rt.store.get_scene(fid)
                    res["scene"] = sc_now
                    rt.hub.broadcast("scene_update", {"figId": fid, "actor": "ai", "note": res.get("note", "快捷优化"), "scene": sc_now})
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/math/render":
                res = render_latex_svg(str(body.get("latex", "")), color=str(body.get("color", "#0f172a")), font_size=float(body.get("fontSize", 16.0) or 16.0))
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/chart/render":
                res = render_chart_svg(body)
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/chart/recommend":
                res = recommend_charts(str(body.get("goal") or ""), str(body.get("csvData") or ""), top_k=int(body.get("topK") or 4))
                return self._send_json(res)
            if path == "/api/chart/import-file":
                b64 = str(body.get("base64Data") or "")
                try:
                    raw_b = base64.b64decode(b64.split(",", 1)[-1]) if b64 else b""
                except (ValueError, TypeError):
                    return self._send_json({"ok": False, "code": "ERR_BAD_REQUEST", "error": "文件内容解码失败"}, 400)
                if not raw_b or len(raw_b) > 8 * 1024 * 1024:
                    return self._send_json({"ok": False, "code": "ERR_BAD_REQUEST", "error": "文件为空或超过 8MB 限制"}, 400)
                res = import_tabular_file(str(body.get("fileName") or ""), raw_b, str(body.get("sheetName") or ""))
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/chart/export-code":
                return self._send_json({"ok": True, "code": generate_reproducible_python(body)})
            if path == "/api/figures/new":
                name = str(body.get("name") or "新建科研画布").strip()[:40] or "新建科研画布"
                w = max(320, min(2400, int(body.get("width", 900) or 900)))
                h = max(240, min(1800, int(body.get("height", 540) or 540)))
                fig = rt.store.create_blank_figure(name=name, width=w, height=h)
                rt.active_fig_id = fig["id"]
                return self._send_json({"ok": True, "figure": fig, "scene": rt.store.get_scene(fig["id"])})
            if path == "/api/figures/delete":
                st_fd, res_fd = handle_figure_delete(rt, body)
                return self._send_json(res_fd, st_fd)
            if path == "/api/figures/duplicate":
                st_fp, res_fp = handle_figure_duplicate(rt, body)
                return self._send_json(res_fp, st_fp)
            if path == "/api/figures/restore":
                st_fs, res_fs = handle_figure_restore(rt, body)
                return self._send_json(res_fs, st_fs)
            if path == "/api/figures/rename":
                st_fr, res_fr = handle_figure_rename(rt, body)
                return self._send_json(res_fr, st_fr)
            if path == "/api/figures/import":
                st_fi, res_fi = handle_figure_import(rt, body)
                return self._send_json(res_fi, st_fi)
            if path == "/api/figures/save-back":
                fid = body.get("figId") or rt.active_fig_id
                res = rt.store.save_back_original_svg(fid, str(body.get("svg", "")))
                return self._send_json(res, 200 if res.get("ok") else 400)
            if path == "/api/templates": st_st, res_st = handle_save_template(rt, body); return self._send_json(res_st, st_st)
            if path == "/api/guards/config": st_gp2, res_gp2 = handle_guards_config_post(rt, body); return self._send_json(res_gp2, st_gp2)
            if path == "/api/templates/delete":
                res = rt.templates.delete_template(str(body.get("id") or ""))
                if res.get("ok"):
                    rt.hub.broadcast("templates_updated", {"deletedId": str(body.get("id") or "")})
                return self._send_json(res, 200 if res.get("ok") else 400)

            if path == "/api/bioicons/fetch": st_bf, res_bf = handle_bioicons_fetch(rt, body); return self._send_json(res_bf, st_bf)
            if path == "/api/assets/save-to-project": st_sp, res_sp = handle_save_asset_to_project(rt, body); return self._send_json(res_sp, st_sp)
            if path == "/api/assets/import-shortlist": st_is, res_is = handle_import_shortlist(rt, body); return self._send_json(res_is, st_is)
            if path == "/api/assets/project": st_ps, res_ps = handle_project_assets_save(rt, body); return self._send_json(res_ps, st_ps)
            if path == "/api/assets/project/delete": st_pd, res_pd = handle_project_assets_delete(rt, body); return self._send_json(res_pd, st_pd)
            if path == "/api/assets/matte": st_mt, res_mt = handle_part_matte(rt, body); return self._send_json(res_mt, st_mt)
            if path == "/api/assets/generate-part": st_gp, res_gp = handle_generate_part(rt, body); return self._send_json(res_gp, st_gp)
            if path == "/api/assets/render-3d": st_3d, res_3d = handle_render_3d_part(rt, body); return self._send_json(res_3d, st_3d)
            if path == "/api/ai/crop-ref": st_cr, res_cr = handle_crop_ref(rt, body); return self._send_json(res_cr, st_cr)
            if path == "/api/icons/favorite":
                res = rt.templates.toggle_favorite(str(body.get("iconId") or ""))
                return self._send_json(res, 200 if res.get("ok") else 400)

            if path == "/api/export/fast_png":
                fid_q = body.get("figId") or rt.active_fig_id
                if body.get("saveToProject"):
                    fig_q = rt.store.get_figure_meta(fid_q) or {}
                    res = save_quick_export(str(body.get("svg", "")), rt.store.project_dir, fig_q.get("name") or "figure", str(body.get("format") or "png"), float(body.get("scale", 3.0) or 3.0), fig_id=fid_q)
                    return self._send_json(res, 200 if res.get("ok") else 500)
                res = export_fast_png_bytes(str(body.get("svg", "")), scale=float(body.get("scale", 3.0) or 3.0))
                if not res.get("ok"):
                    return self._send_json({"ok": False, "code": res.get("code", "ERR_EXPORT_FAILED"), "error": res.get("error", "")}, 500)
                raw = res["bytes"]
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/export/png":
                fid = body.get("figId") or rt.active_fig_id
                fig = rt.store.get_figure_meta(fid) or {"name": fid}
                sp_inj = str((rt.store.get_scene(fid).get("meta") or {}).get("styleProfileInjected") or "")
                res = export_publication_png(str(body.get("svg", "")), rt.store.project_dir, fig.get("name", fid), fig_id=fid, venue_spec=str(body.get("venueSpec") or ""), style_profile=sp_inj)
                res["trace"] = rt.store.extract_edit_trace(fid)
                return self._send_json(res, 200 if res.get("ok") else 500)
            if path == "/api/export/pdf":
                fid = body.get("figId") or rt.active_fig_id
                fig = rt.store.get_figure_meta(fid) or {"name": fid}
                sp_inj = str((rt.store.get_scene(fid).get("meta") or {}).get("styleProfileInjected") or "")
                res = export_publication_pdf(str(body.get("svg", "")), rt.store.project_dir, fig.get("name", fid), fig_id=fid, venue_spec=str(body.get("venueSpec") or ""), style_profile=sp_inj)
                return self._send_json(res, 200 if res.get("ok") else 500)
            if path == "/api/export/pptx":
                fid = body.get("figId") or rt.active_fig_id
                fig = rt.store.get_figure_meta(fid) or {"name": fid}
                sp_inj = str((rt.store.get_scene(fid).get("meta") or {}).get("styleProfileInjected") or "")
                res = export_native_pptx(str(body.get("svg", "")), rt.store.project_dir, fig.get("name", fid), fig_id=fid, venue_spec=str(body.get("venueSpec") or ""), style_profile=sp_inj)
                res["trace"] = rt.store.extract_edit_trace(fid)
                return self._send_json(res, 200 if res.get("ok") else 500)

            if path == "/api/mobile/claim":
                ok_c, code_c, sid = rt.pairing.claim(pin=str(body.get("pin", "")), token=str(body.get("token", "")), client_ip=self.client_address[0], user_agent=self.headers.get("User-Agent", ""))
                if not ok_c:
                    return self._send_json({"ok": False, "code": code_c, "error": "Pairing code invalid or locked."}, 403)
                cookie_hdr = f"{MobilePairingManager.COOKIE_NAME}={sid}; Path=/; HttpOnly; SameSite=Lax"
                return self._send_json({"ok": True, "paired": True, "aiAuthorized": True, "pairSession": sid}, 200, {"Set-Cookie": cookie_hdr})

            if path == "/api/mobile/revoke":
                rt.pairing.rotate(clear_sessions=True)
                lan_url = rt._lan_url() if rt.lan_mode else ""
                return self._send_json({"ok": True, "lanMode": rt.lan_mode, "dynamicLan": rt.lan_bridge.active, **rt.pairing.info(lan_url)})

            if path == "/api/mobile/lan":
                res_lan = rt.toggle_lan_mode(bool(body.get("enabled", True)))
                return self._send_json(res_lan, 200 if res_lan.get("ok") else 400)

            if path == "/api/learn":
                fid = body.get("figId") or rt.active_fig_id
                counts = rt.store.save_learning_decisions(fid, body.get("decisions") or [])
                return self._send_json({"ok": True, "saved": counts, "memories": rt.store.get_relevant_memories()})

            if path == "/api/project/pick":
                st_p, obj_p, resolved = pick_project_directory(rt.store.project_dir.parent)
                if resolved is not None:
                    return self._send_json({"ok": True, **rt.switch_project(resolved)})
                return self._send_json(obj_p, st_p)

            if path == "/api/project/open":
                raw_dir = str(body.get("dir", ""))
                ok_p, code_p, resolved = validate_safe_path(raw_dir, must_exist=True, expect_dir=True)
                if not ok_p or resolved is None:
                    return self._send_json({"ok": False, "code": code_p, "error": f"Invalid directory: {raw_dir}"}, 400)
                return self._send_json({"ok": True, **rt.switch_project(resolved)})

            if path == "/api/open-folder":
                raw_path = str(body.get("path") or (rt.store.project_dir / "editable" / "studio_exports"))
                st_o, obj_o = open_local_folder(raw_path)
                return self._send_json(obj_o, st_o)

            if path == "/api/shutdown":
                rt.cancel_in_app_ai()
                rt.agy_pool.shutdown_all()
                shutdown_browser_pool()
                rt.lan_bridge.disable()
                self._send_json({"ok": True, "shuttingDown": True})
                if rt.httpd is not None:
                    threading.Thread(target=rt.httpd.shutdown, daemon=True).start()
                return

            self._send_json({"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown route: {path}"}, 404)

        def log_message(self, fmt: str, *args: Any) -> None:
            LOGGER.debug(fmt, *args)

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Local Live-Canvas Desktop App Server")
    ap.add_argument("--project", default="")
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--host", default="", help="Override bind host (defaults to 127.0.0.1 unless --lan is set)")
    ap.add_argument("--lan", action="store_true", help="Expose read/edit canvas on local Wi-Fi (paired devices only)")
    ap.add_argument("--no-window", action="store_true", help="Start server only without launching desktop window")
    args = ap.parse_args()

    lan_mode = bool(args.lan or args.host == "0.0.0.0")
    bind_host = args.host or ("0.0.0.0" if lan_mode else "127.0.0.1")

    if args.port > 0 and replace_stale_server(args.port, lan_mode=lan_mode, no_window=args.no_window, app_root=APP_DIR.parent):
        return 0

    proj_path = pathlib.Path(args.project) if args.project else resolve_default_project(APP_DIR.parent)
    rt = AppRuntime(proj_path, args.port, lan_mode=lan_mode)
    ThreadingHTTPServer.allow_reuse_address = os.name != "nt"
    ThreadingHTTPServer.request_queue_size = 128
    httpd = ThreadingHTTPServer((bind_host, args.port), make_handler(rt))
    rt.httpd = httpd
    local_url = f"http://127.0.0.1:{args.port}"
    mode_tag = f"LAN({rt._lan_url()})" if lan_mode else "Loopback-Only"
    print(f"SciFigureStudio v{APP_VERSION} running at {local_url} [{mode_tag}]", flush=True)
    print(f"Project: {rt.store.project_dir} | local assistant: {'READY' if rt.agy_bin else 'NOT FOUND'}", flush=True)
    if lan_mode:
        pinfo = rt.pairing.info(rt._lan_url())
        pin = pinfo["pairPin"]
        print(f"Phone URL : {pinfo['lanUrl']}", flush=True)
        print(f"Pair PIN  : {pin[:3]} {pin[3:]}  (or scan QR below to unlock phone AI)", flush=True)
        try:
            print(render_qr_terminal(pinfo["pairUrl"]), flush=True)
        except (ValueError, UnicodeEncodeError) as exc:
            LOGGER.debug("Skipping terminal QR print: %s", exc)

    if not args.no_window:
        threading.Timer(0.4, lambda: launch_desktop_window(local_url, APP_DIR.parent)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Shutting down on keyboard interrupt.")
    finally:
        rt.cancel_in_app_ai()
        rt.agy_pool.shutdown_all()
        shutdown_browser_pool()
        rt.lan_bridge.disable()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
