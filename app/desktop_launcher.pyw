"""Zero-console, zero-unsigned-EXE Windows desktop launcher for SciFigureStudio.

Executed directly by the officially digitally signed runtime/pythonw.exe.
Responsibilities:
  - Enforces single-instance & stale-version replacement via /api/health
  - Resolves portable (.portable -> <app>/data) vs installed (%LOCALAPPDATA%/SciFigureStudio)
  - Isolates MPLCONFIGDIR, TEMP/TMP, PYTHONHOME, TCL/TK inside app-owned data dirs
  - Binds backend python.exe into a Windows Job Object (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
    so closing the app window or terminating the launcher leaves zero zombie processes
  - Retries backend startup up to 2 times and displays a clear Chinese Win32 alert on error
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import datetime
import json
import logging
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

APP_DIR = pathlib.Path(__file__).resolve().parent
BUNDLE_ROOT = APP_DIR.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from build_info import get_build_info  # noqa: E402
from storage_guard import APP_VERSION  # noqa: E402

CREATE_NO_WINDOW = 0x08000000
LOGGER = logging.getLogger("scifigure.launcher")
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class WindowsJobGuard:
    """Binds spawned backend process into a kill-on-close Windows Job Object."""

    def __init__(self) -> None:
        self._handle: Optional[int] = None
        if os.name != "nt":
            return
        k32 = ctypes.windll.kernel32
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        h = k32.CreateJobObjectW(None, None)
        if not h:
            return
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = k32.SetInformationJobObject(
            h,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if ok:
            self._handle = int(h)
        else:
            k32.CloseHandle(h)

    def attach(self, proc: subprocess.Popen[Any]) -> None:
        if not self._handle or os.name != "nt":
            return
        proc_handle = getattr(proc, "_handle", None)
        if proc_handle:
            ctypes.windll.kernel32.AssignProcessToJobObject(
                wintypes.HANDLE(self._handle),
                wintypes.HANDLE(int(proc_handle)),
            )

    def close(self) -> None:
        if self._handle and os.name == "nt":
            ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(self._handle))
            self._handle = None


def _show_alert(no_window: bool, message: str) -> None:
    if no_window or os.name != "nt":
        sys.stderr.write(message + "\n")
        return
    ctypes.windll.user32.MessageBoxW(0, message, "科研图匠 · 启动提示", 0x30)


def _append_log(log_file: pathlib.Path, msg: str) -> None:
    try:
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(f"{ts} {msg}\n")
    except OSError as exc:
        LOGGER.debug("Log append skipped: %s", exc)


def _resolve_data_dir(bundle_root: pathlib.Path) -> pathlib.Path:
    env_data = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
    if env_data:
        return pathlib.Path(env_data)
    if (bundle_root / ".portable").exists():
        return bundle_root / "data"
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return pathlib.Path(local_app) / "SciFigureStudio"
    return bundle_root / "data"


def _resolve_backend_python(bundle_root: pathlib.Path) -> pathlib.Path:
    bundled = bundle_root / "runtime" / "python.exe"
    if bundled.exists():
        return bundled
    cur = pathlib.Path(sys.executable)
    if cur.name.lower() == "pythonw.exe":
        sib = cur.with_name("python.exe")
        if sib.exists():
            return sib
    return cur


def _probe_health(port: int) -> Optional[Dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("app") == "SciFigureStudio":
                return data
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        return None
    return None


def _request_shutdown(port: int) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/shutdown",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(req, timeout=2.0) as resp:
            resp.read()
    except (urllib.error.URLError, OSError) as exc:
        LOGGER.debug("Shutdown signal skipped: %s", exc)


def _launch_browser_window(url: str, profile_dir: pathlib.Path) -> Optional[subprocess.Popen[Any]]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        str(pathlib.Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe") if local_app else "",
    ]
    browser = next((c for c in candidates if c and pathlib.Path(c).exists()), "")
    if browser:
        try:
            return subprocess.Popen([
                browser,
                f"--app={url}",
                f"--user-data-dir={profile_dir}",
                "--window-size=1480,920",
                "--disable-features=Translate",
                "--no-first-run",
                "--no-default-browser-check",
            ])
        except OSError as exc:
            LOGGER.debug("App-mode browser launch failed: %s", exc)
    import webbrowser
    webbrowser.open(url)
    return None


def _build_child_env(bundle_root: pathlib.Path, data_dir: pathlib.Path, memory_dir: pathlib.Path) -> Dict[str, str]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    runtime_dir = bundle_root / "runtime"
    if runtime_dir.exists():
        env["PYTHONHOME"] = str(runtime_dir)
        tcl_dir = runtime_dir / "tcl" / "tcl8.6"
        tk_dir = runtime_dir / "tcl" / "tk8.6"
        if tcl_dir.exists():
            env["TCL_LIBRARY"] = str(tcl_dir)
        if tk_dir.exists():
            env["TK_LIBRARY"] = str(tk_dir)
    mpl_dir = data_dir / "mpl_cache"
    tmp_dir = data_dir / "tmp"
    mpl_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    env["PYTHONUTF8"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env["MPLCONFIGDIR"] = str(mpl_dir)
    env["TEMP"] = str(tmp_dir)
    env["TMP"] = str(tmp_dir)
    env["SCIFIGURE_DATA_DIR"] = str(data_dir)
    env["SCIFIGURE_MEMORY_DIR"] = str(memory_dir)
    env["PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS"] = "1"
    return env


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Zero-Console Desktop Launcher")
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--lan", action="store_true")
    ap.add_argument("--project", default="")
    ap.add_argument("--no-window", action="store_true")
    args = ap.parse_args()

    data_dir = _resolve_data_dir(BUNDLE_ROOT)
    memory_dir = data_dir / "memory"
    profile_dir = data_dir / ".app_profile"
    log_dir = data_dir / "logs"
    try:
        for d in (data_dir, memory_dir, profile_dir, log_dir):
            d.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _show_alert(args.no_window, f"无法创建数据目录：\n{data_dir}\n\n{exc}")
        return 2

    log_file = log_dir / "launcher.log"
    _append_log(log_file, f"=== Launch SciFigureStudio v{APP_VERSION} (port={args.port}, lan={args.lan}, no_window={args.no_window}) ===")

    server_py = APP_DIR / "server.py"
    if not server_py.exists():
        _show_alert(args.no_window, f"未找到核心服务文件：\n{server_py}\n请确认压缩包已完整解压后再运行。")
        return 3

    local_url = f"http://127.0.0.1:{args.port}"
    binfo = get_build_info()
    local_commit = str(binfo.get("commit") or "")
    existing = _probe_health(args.port)
    if existing and existing.get("ok"):
        same_commit = (not local_commit) or (str(existing.get("buildCommit") or "") == local_commit)
        if str(existing.get("version")) == APP_VERSION and bool(existing.get("lanMode")) == bool(args.lan) and same_commit:
            _append_log(log_file, f"Existing healthy v{APP_VERSION} ({local_commit}) on port {args.port}; focusing window.")
            if not args.no_window:
                _launch_browser_window(local_url, profile_dir)
            return 0
        _append_log(log_file, f"Replacing stale/mismatched instance ({existing.get('buildCommit')} -> {local_commit}) on port {args.port}...")
        _request_shutdown(args.port)
        for _ in range(30):
            if _probe_health(args.port) is None:
                break
            time.sleep(0.15)

    py_exe = _resolve_backend_python(BUNDLE_ROOT)
    child_env = _build_child_env(BUNDLE_ROOT, data_dir, memory_dir)
    cmd = [str(py_exe), "-s", "-X", "utf8", str(server_py), "--port", str(args.port), "--no-window"]
    if args.lan:
        cmd.append("--lan")
    if args.project:
        cmd.extend(["--project", args.project])

    job = WindowsJobGuard()
    backend: Optional[subprocess.Popen[Any]] = None
    log_fh = log_file.open("a", encoding="utf-8")
    try:
        healthy = False
        for attempt in (1, 2):
            _append_log(log_file, f"Starting backend attempt {attempt}/2: {py_exe}")
            try:
                backend = subprocess.Popen(
                    cmd,
                    cwd=str(BUNDLE_ROOT),
                    env=child_env,
                    stdout=log_fh,
                    stderr=log_fh,
                    creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except OSError as exc:
                _append_log(log_file, f"Spawn failed: {exc}")
                backend = None
                continue
            job.attach(backend)
            deadline = time.time() + 25.0
            while time.time() < deadline:
                if backend.poll() is not None:
                    break
                h = _probe_health(args.port)
                if h and h.get("ok"):
                    healthy = True
                    break
                time.sleep(0.15)
            if healthy:
                break
            if backend.poll() is None:
                backend.kill()
                backend.wait(timeout=3)
            backend = None
            time.sleep(0.4)

        if not healthy or backend is None:
            _append_log(log_file, "FATAL: Backend failed health check after 2 attempts.")
            _show_alert(args.no_window, f"本地绘图服务启动失败（已自动重试 2 次）。\n\n请查看启动日志排查原因：\n{log_file}")
            return 5

        _append_log(log_file, f"Backend healthy at {local_url} (pid={backend.pid})")
        if args.no_window:
            return int(backend.wait())

        t_launch = time.time()
        browser = _launch_browser_window(local_url, profile_dir)
        if browser is not None:
            while browser.poll() is None and backend.poll() is None:
                time.sleep(0.25)
            elapsed = time.time() - t_launch
            if elapsed < 2.5 and backend.poll() is None:
                backend.wait()
        else:
            backend.wait()

        if backend.poll() is None:
            _request_shutdown(args.port)
            try:
                backend.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                backend.kill()
                backend.wait(timeout=2.0)
        return 0
    finally:
        job.close()
        try:
            log_fh.close()
        except OSError as exc:
            LOGGER.debug("Log close skipped: %s", exc)


if __name__ == "__main__":
    raise SystemExit(main())
