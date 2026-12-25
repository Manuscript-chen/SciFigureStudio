"""Server infrastructure helpers: thread-safe SSE EventHub, desktop window launcher,
stale daemon replacement, and OS folder dialogs (keeps app/server.py focused on HTTP routing)."""
from __future__ import annotations

import json
import logging
import os
import pathlib
import queue
import subprocess
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from build_info import get_build_info
from storage_guard import APP_VERSION, validate_safe_path
from workspace_defaults import resolve_profile_dir

LOGGER = logging.getLogger("scifigure.server_helpers")


class EventHub:
    """Thread-safe SSE pub/sub hub pushing live AI & human canvas updates to open windows."""

    def __init__(self) -> None:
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


def launch_desktop_window(url: str, app_root: pathlib.Path) -> None:
    """Open as a clean chromeless native Windows desktop application window via Edge/Chrome --app."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((c for c in candidates if pathlib.Path(c).exists()), "")
    profile = resolve_profile_dir(app_root)
    if browser:
        subprocess.Popen([browser, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1480,920", "--disable-features=Translate"])
    else:
        import webbrowser
        webbrowser.open(url)


def probe_existing_server(port: int) -> Optional[Dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("app") == "SciFigureStudio":
                return data
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.debug("No existing SciFigureStudio on port %s: %s", port, exc)
    return None


def replace_stale_server(port: int, lan_mode: bool, no_window: bool, app_root: pathlib.Path) -> bool:
    """Return True if an up-to-date instance already serves this port; shut down stale versions."""
    existing = probe_existing_server(port)
    if not existing:
        return False
    old_ver = str(existing.get("version") or "unknown")
    old_lan = bool(existing.get("lanMode"))
    local_commit = str(get_build_info().get("commit") or "")
    old_commit = str(existing.get("buildCommit") or "")
    if old_ver == APP_VERSION and old_lan == lan_mode and (not local_commit or old_commit == local_commit):
        print(f"SciFigureStudio v{APP_VERSION} ({local_commit}) already running at http://127.0.0.1:{port}", flush=True)
        if not no_window:
            launch_desktop_window(f"http://127.0.0.1:{port}", app_root)
        return True
    print(f"Replacing stale SciFigureStudio v{old_ver}/{old_commit} (pid {existing.get('pid')}) on port {port} with v{APP_VERSION}/{local_commit}...", flush=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener.open(req, timeout=2.5) as resp:
            resp.read()
    except (urllib.error.URLError, OSError) as exc:
        LOGGER.debug("Shutdown signal returned: %s", exc)
    for _ in range(25):
        if probe_existing_server(port) is None:
            return False
        time.sleep(0.16)
    return False


def pick_project_directory(initial_parent: pathlib.Path) -> Tuple[int, Dict[str, Any], Optional[pathlib.Path]]:
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="选择科研配图项目文件夹", initialdir=str(initial_parent))
        root.destroy()
        if not chosen:
            return 200, {"ok": False, "cancelled": True}, None
        ok_p, code_p, resolved = validate_safe_path(chosen, must_exist=True, expect_dir=True)
        if not ok_p or resolved is None:
            return 400, {"ok": False, "code": code_p, "error": "Selected directory blocked."}, None
        return 200, {"ok": True}, resolved
    except (ImportError, OSError, RuntimeError) as exc:
        LOGGER.error("Folder picker failed: %s", exc)
        return 500, {"ok": False, "code": "ERR_PICKER_FAILED", "error": str(exc)}, None


def open_local_folder(raw_path: str) -> Tuple[int, Dict[str, Any]]:
    ok_p, code_p, resolved = validate_safe_path(raw_path, must_exist=True)
    if not ok_p or resolved is None:
        return 400, {"ok": False, "code": code_p, "error": "Target folder blocked or missing."}
    target = resolved.parent if resolved.is_file() else resolved
    os.startfile(str(target))
    return 200, {"ok": True}


def stream_sse_events(handler: Any, hub: EventHub, extra_headers: Dict[str, str]) -> None:
    """Stream Server-Sent Events to a connected browser tab until clean disconnect."""
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache")
    handler.send_header("Connection", "keep-alive")
    for hk, hv in extra_headers.items():
        handler.send_header(hk, hv)
    handler.end_headers()
    q = hub.subscribe()
    try:
        handler.wfile.write(b"event: hello\ndata: {}\n\n")
        handler.wfile.flush()
        while True:
            try:
                chunk = q.get(timeout=20)
                handler.wfile.write(chunk)
                handler.wfile.flush()
            except queue.Empty:
                handler.wfile.write(b": ping\n\n")
                handler.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError) as exc:
        LOGGER.debug("SSE client disconnected cleanly: %s", exc)
    finally:
        hub.unsubscribe(q)
