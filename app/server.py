#!/usr/bin/env python3
"""Local Live-Canvas Collaboration Server + Chromeless Windows Desktop App Launcher
for SciFigureStudio (科研配图人机协同工作台).

Zero external API keys: invokes your locally installed `agy.exe` (or allows side-by-side
Antigravity/MCP/CLI access) to operate the exact same live canvas via `studio_tools.py`!"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import queue
import shutil
import socket
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

APP_DIR = pathlib.Path(__file__).resolve().parent
WEB_DIR = APP_DIR / "web"
sys.path.insert(0, str(APP_DIR))

from publisher import export_native_pptx, export_publication_png
from scene_engine import SceneStore

DEFAULT_PROJECT = pathlib.Path(r"C:\Users\Lenovo\Desktop\项目\项目计划书\v19_重构工程")


class EventHub:
    """Thread-safe SSE pub/sub hub pushing live AI & human canvas updates to open windows."""

    def __init__(self):
        self._lock = threading.Lock()
        self._clients: List[queue.Queue] = []

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)

    def broadcast(self, event: str, data: Dict[str, Any]) -> None:
        msg = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        with self._lock:
            dead = []
            for q in self._clients:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._clients.remove(q)


class AppRuntime:
    def __init__(self, project_dir: pathlib.Path, port: int):
        self.port = port
        self.store = SceneStore(project_dir)
        self.active_fig_id = self.store.payload["figures"][0]["id"]
        self.hub = EventHub()
        self.ai_lock = threading.Lock()
        self.ai_running = False
        self.ai_conversation_id = ""
        self.agy_bin = shutil.which("agy") or (
            r"C:\Users\Lenovo\AppData\Local\agy\bin\agy.exe"
            if pathlib.Path(r"C:\Users\Lenovo\AppData\Local\agy\bin\agy.exe").exists()
            else ""
        )

    def switch_project(self, new_dir: pathlib.Path) -> Dict[str, Any]:
        self.store = SceneStore(new_dir)
        self.active_fig_id = self.store.payload["figures"][0]["id"]
        self.ai_conversation_id = ""
        self.hub.broadcast("project_changed", {"projectDir": str(self.store.project_dir)})
        return self.bootstrap_data()

    def bootstrap_data(self) -> Dict[str, Any]:
        return {
            "projectDir": str(self.store.project_dir),
            "activeFigId": self.active_fig_id,
            "serverUrl": f"http://127.0.0.1:{self.port}",
            "lanUrl": self._lan_url(),
            "agyAvailable": bool(self.agy_bin),
            "payload": self.store.payload,
            "scenes": self.store.scenes,
            "memories": self.store.get_relevant_memories(),
        }

    def _lan_url(self) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return f"http://{ip}:{self.port}"
        except Exception:
            return f"http://127.0.0.1:{self.port}"

    def run_in_app_ai(self, fig_id: str, instruction: str, selected_ids: List[str]) -> Dict[str, Any]:
        """Run locally installed `agy.exe` (zero extra API!) in a background thread, streaming
        live status to the app while `agy.exe` manipulates the open canvas via `studio_tools.py`."""
        if not self.agy_bin:
            return {"ok": False, "error": "本机未找到 agy.exe，请使用右侧“复制指令给外部 AI”或安装 Antigravity CLI。"}
        with self.ai_lock:
            if self.ai_running:
                return {"ok": False, "error": "AI 正在处理上一条指令，请稍候完成。"}
            self.ai_running = True

        def worker():
            try:
                self.hub.broadcast("ai_status", {"running": True, "stage": "AI 正在查看画布坐标与诊断信息..."})
                tools_py = APP_DIR / "studio_tools.py"
                srv_url = f"http://127.0.0.1:{self.port}"
                sel_note = f"当前用户选中的元素 ID：{selected_ids}" if selected_ids else "用户未单独锁定某个元素，针对整图或已圈选 AI 区域处理。"
                prompt = (
                    f"你正在通过本地实时画布工具与用户协同编辑科研配图（无需改动原始 SVG 源码，严禁覆盖用户锁定的对象）。\n"
                    f"1. 第一步必须先运行命令查看当前画布全部元素坐标、锁定状态、自动碰撞诊断与历史风格记忆：\n"
                    f"   python \"{tools_py}\" --server {srv_url} inspect --fig {fig_id}\n"
                    f"2. 第二步根据用户要求，直接调用基本画布工具执行精准修改（支持批量 JSON apply，含 move / place_near / resize / edit_text / add_text / add_shape / add_connector / align_distribute / format_paint / group / z_order / swap_asset / restyle / delete / clear_ai_task）：\n"
                    f"   python \"{tools_py}\" --server {srv_url} apply --fig {fig_id} --note \"简短中文摘要\" --ops '[...]'\n"
                    f"3. 严禁修改 locked=true 的人类锁定对象；改完后再跑一次 inspect 确认无重叠后，用 2 句简洁中文汇报改了什么。\n\n"
                    f"【{sel_note}】\n"
                    f"【用户要求】：{instruction}"
                )
                cmd = [
                    self.agy_bin, "-p", prompt,
                    "--output-format", "stream-json",
                    "--mode", "accept-edits",
                ]
                if self.ai_conversation_id:
                    cmd.extend(["-r", self.ai_conversation_id])

                proc = subprocess.Popen(
                    cmd,
                    cwd=str(self.store.project_dir),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                final_chunks: List[str] = []
                assert proc.stdout is not None
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        evt = json.loads(line)
                        cid = evt.get("conversation_id") or evt.get("conversationId") or ""
                        if cid:
                            self.ai_conversation_id = cid
                        txt = ""
                        if isinstance(evt.get("text"), str):
                            txt = evt["text"]
                        elif isinstance(evt.get("delta"), str):
                            txt = evt["delta"]
                        elif isinstance(evt.get("result"), str):
                            txt = evt["result"]
                        elif isinstance(evt.get("message"), dict):
                            content = evt["message"].get("content")
                            if isinstance(content, str):
                                txt = content
                            elif isinstance(content, list):
                                txt = "".join(c.get("text", "") for c in content if isinstance(c, dict))
                        if txt:
                            final_chunks.append(txt)
                            self.hub.broadcast("ai_stream", {"text": txt[-300:]})
                    except Exception:
                        final_chunks.append(line)
                        self.hub.broadcast("ai_stream", {"text": line[:200]})

                err_out = proc.stderr.read().strip() if proc.stderr else ""
                rc = proc.wait()
                summary = "\n".join(final_chunks[-6:]).strip() or (err_out if rc != 0 else "AI 已完成画布修改。")
                self.hub.broadcast("ai_done", {"ok": rc == 0, "reply": summary[:1200], "exitCode": rc})
            except Exception as exc:
                self.hub.broadcast("ai_done", {"ok": False, "reply": f"执行失败：{exc}", "exitCode": -1})
            finally:
                with self.ai_lock:
                    self.ai_running = False
                self.hub.broadcast("ai_status", {"running": False, "stage": ""})

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "started": True}


def make_handler(rt: AppRuntime):
    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, obj: Any, status: int = 200):
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> Dict[str, Any]:
            n = int(self.headers.get("Content-Length", "0") or 0)
            if n <= 0:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8"))

        def _serve_file(self, rel_name: str, ctype: str):
            p = WEB_DIR / rel_name
            if not p.exists():
                self.send_error(404)
                return
            data = p.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                return self._serve_file("index.html", "text/html; charset=utf-8")
            if path == "/styles.css":
                return self._serve_file("styles.css", "text/css; charset=utf-8")
            if path == "/app.js":
                return self._serve_file("app.js", "application/javascript; charset=utf-8")
            if path == "/api/bootstrap":
                return self._send_json(rt.bootstrap_data())
            if path == "/api/inspect":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                return self._send_json(rt.store.inspect_scene(fid))
            if path == "/api/trace":
                fid = (qs.get("fig") or [rt.active_fig_id])[0]
                return self._send_json(rt.store.extract_edit_trace(fid))
            if path == "/api/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = rt.hub.subscribe()
                try:
                    self.wfile.write(b"event: hello\ndata: {}\n\n")
                    self.wfile.flush()
                    while True:
                        try:
                            chunk = q.get(timeout=20)
                            self.wfile.write(chunk)
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                except Exception:
                    pass
                finally:
                    rt.hub.unsubscribe(q)
                return
            self.send_error(404)

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            body = self._read_json()

            if path == "/api/scene":
                fid = body.get("figId") or rt.active_fig_id
                rt.active_fig_id = fid
                saved = rt.store.save_scene(fid, body.get("scene") or {}, bump_version=bool(body.get("bump", True)))
                if body.get("broadcast"):
                    rt.hub.broadcast("scene_update", {"figId": fid, "actor": "human", "scene": saved})
                return self._send_json({"ok": True, "version": saved["version"]})

            if path == "/api/ops":
                fid = body.get("figId") or rt.active_fig_id
                rt.active_fig_id = fid
                res = rt.store.apply_ops(
                    fid, body.get("ops") or [],
                    actor=body.get("actor", "ai"),
                    note=body.get("note", "AI 协助修改"),
                    force=bool(body.get("force", False)),
                )
                rt.hub.broadcast("scene_update", {
                    "figId": fid,
                    "actor": body.get("actor", "ai"),
                    "note": res.get("note", ""),
                    "scene": rt.store.get_scene(fid),
                })
                return self._send_json(res)

            if path == "/api/ai/run":
                fid = body.get("figId") or rt.active_fig_id
                inst = (body.get("instruction") or "").strip()
                if not inst:
                    return self._send_json({"ok": False, "error": "请输入要让 AI 修改的内容"}, 400)
                return self._send_json(rt.run_in_app_ai(fid, inst, body.get("selectedIds") or []))

            if path == "/api/export/png":
                fid = body.get("figId") or rt.active_fig_id
                fig = rt.store.get_figure_meta(fid) or {"name": fid}
                res = export_publication_png(body.get("svg", ""), rt.store.project_dir, fig.get("name", fid))
                trace = rt.store.extract_edit_trace(fid)
                res["trace"] = trace
                return self._send_json(res)

            if path == "/api/export/pptx":
                fid = body.get("figId") or rt.active_fig_id
                fig = rt.store.get_figure_meta(fid) or {"name": fid}
                res = export_native_pptx(body.get("svg", ""), rt.store.project_dir, fig.get("name", fid))
                trace = rt.store.extract_edit_trace(fid)
                res["trace"] = trace
                return self._send_json(res)

            if path == "/api/learn":
                fid = body.get("figId") or rt.active_fig_id
                counts = rt.store.save_learning_decisions(fid, body.get("decisions") or [])
                return self._send_json({"ok": True, "saved": counts, "memories": rt.store.get_relevant_memories()})

            if path == "/api/project/pick":
                try:
                    import tkinter as tk
                    from tkinter import filedialog
                    root = tk.Tk()
                    root.withdraw()
                    root.attributes("-topmost", True)
                    chosen = filedialog.askdirectory(title="选择科研配图项目文件夹（含 editable/）", initialdir=str(rt.store.project_dir.parent))
                    root.destroy()
                    if not chosen:
                        return self._send_json({"ok": False, "cancelled": True})
                    return self._send_json({"ok": True, **rt.switch_project(pathlib.Path(chosen))})
                except Exception as exc:
                    return self._send_json({"ok": False, "error": str(exc)}, 500)

            if path == "/api/project/open":
                p = pathlib.Path(body.get("dir", ""))
                if not p.exists() or not p.is_dir():
                    return self._send_json({"ok": False, "error": f"目录不存在：{p}"}, 400)
                return self._send_json({"ok": True, **rt.switch_project(p)})

            if path == "/api/open-folder":
                target = pathlib.Path(body.get("path", str(rt.store.project_dir / "editable" / "studio_exports")))
                if target.is_file():
                    target = target.parent
                if target.exists():
                    os.startfile(str(target))
                return self._send_json({"ok": True})

            self.send_error(404)

        def log_message(self, fmt, *args):
            pass

    return Handler


def _launch_desktop_window(url: str) -> None:
    """Open as a clean chromeless native Windows desktop application window via Edge/Chrome --app."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((c for c in candidates if pathlib.Path(c).exists()), "")
    profile = APP_DIR.parent / ".app_profile"
    profile.mkdir(parents=True, exist_ok=True)
    if browser:
        subprocess.Popen([
            browser,
            f"--app={url}",
            f"--user-data-dir={profile}",
            "--window-size=1480,920",
            "--disable-features=Translate",
        ])
    else:
        import webbrowser
        webbrowser.open(url)


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Local Live-Canvas Desktop App Server")
    ap.add_argument("--project", default=str(DEFAULT_PROJECT if DEFAULT_PROJECT.exists() else APP_DIR.parent))
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--no-window", action="store_true", help="Start server only without launching desktop window")
    args = ap.parse_args()

    rt = AppRuntime(pathlib.Path(args.project), args.port)
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((args.host, args.port), make_handler(rt))
    local_url = f"http://127.0.0.1:{args.port}"
    print(f"SciFigureStudio running at {local_url} (LAN: {rt._lan_url()})", flush=True)
    print(f"Project: {rt.store.project_dir} | agy CLI: {'OK' if rt.agy_bin else 'NOT FOUND'}", flush=True)

    if not args.no_window:
        threading.Timer(0.4, lambda: _launch_desktop_window(local_url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
