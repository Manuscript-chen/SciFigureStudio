#!/usr/bin/env python3
"""Sync latest repository app/ sources into the user's installed SciFigureStudio desktop directory.

Features:
- Resolves %LOCALAPPDATA%\\Programs\\SciFigureStudio automatically (zero hardcoded username)
- Preserves runtime/, user data (%LOCALAPPDATA%\\SciFigureStudio), and custom icons
- Mirrors app/ cleanly (removes stale deleted files inside target app/, skips caches)
- Writes target app/build_info.json with exact git commit SHA + build timestamp
- Shuts down any stale SciFigureStudio server running on port 8788 so the next launch loads the new build
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_APP = REPO_ROOT / "app"
SKIP_DIRS = {"__pycache__", "ui-sandbox", ".pytest_cache", ".app_profile"}
KEEP_IN_TARGET = {"SciFigureStudio.ico", "build_info.json"}


def _default_install_dir() -> pathlib.Path:
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        return pathlib.Path(local_app) / "Programs" / "SciFigureStudio"
    return pathlib.Path.home() / "AppData" / "Local" / "Programs" / "SciFigureStudio"


def _git_short_head() -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()[:16]
    except (OSError, subprocess.SubprocessError) as exc:
        sys.stderr.write(f"[warn] git rev-parse failed: {exc}\n")
    return "dev"


def _probe_health(port: int) -> dict | None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("app") == "SciFigureStudio":
                return data
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        return None
    return None


def _shutdown_port(port: int) -> bool:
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
        for _ in range(25):
            if _probe_health(port) is None:
                return True
            time.sleep(0.15)
    except (urllib.error.URLError, OSError):
        return False
    return _probe_health(port) is None


def sync_app_tree(target_root: pathlib.Path, *, port: int = 8788, stop_stale: bool = True) -> dict:
    dst_app = target_root / "app"
    if not dst_app.exists():
        raise FileNotFoundError(f"Installed app directory not found: {dst_app}")

    commit = _git_short_head()
    build_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    src_files: set[pathlib.Path] = set()
    copied = 0
    for root, dirs, files in os.walk(SRC_APP):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel_dir = pathlib.Path(root).relative_to(SRC_APP)
        (dst_app / rel_dir).mkdir(parents=True, exist_ok=True)
        for fn in files:
            if fn.endswith((".pyc", ".pyo", ".pdb")) or fn == "build_info.json":
                continue
            rel = rel_dir / fn
            src_files.add(rel)
            src_fp = SRC_APP / rel
            dst_fp = dst_app / rel
            shutil.copy2(src_fp, dst_fp)
            copied += 1

    removed = 0
    for root, dirs, files in os.walk(dst_app, topdown=False):
        rel_dir = pathlib.Path(root).relative_to(dst_app)
        if any(part in SKIP_DIRS for part in rel_dir.parts):
            shutil.rmtree(root, ignore_errors=True)
            continue
        for fn in files:
            rel = rel_dir / fn
            if rel.as_posix() in KEEP_IN_TARGET or fn.endswith((".pyc", ".pyo")):
                if fn.endswith((".pyc", ".pyo")):
                    try:
                        (dst_app / rel).unlink()
                    except OSError:
                        continue
                continue
            if rel not in src_files:
                try:
                    (dst_app / rel).unlink()
                    removed += 1
                except OSError as exc:
                    sys.stderr.write(f"[warn] Could not remove stale {rel}: {exc}\n")

    info = {
        "commit": commit,
        "buildTime": build_time,
        "source": "installed",
        "syncedFrom": str(REPO_ROOT),
    }
    (dst_app / "build_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    stopped_stale = False
    if stop_stale:
        existing = _probe_health(port)
        if existing and existing.get("buildCommit") != commit:
            stopped_stale = _shutdown_port(port)

    runtime_py = target_root / "runtime" / "python.exe"
    runtime_ok = True
    runtime_err = ""
    if runtime_py.exists():
        chk = subprocess.run(
            [str(runtime_py), "-c", f"import sys; sys.path.insert(0, {str(dst_app)!r}); import server"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        runtime_ok = chk.returncode == 0
        if not runtime_ok:
            runtime_err = (chk.stderr or chk.stdout or "").strip()[-600:]

    return {
        "ok": runtime_ok,
        "targetAppDir": str(dst_app),
        "commit": commit,
        "buildTime": build_time,
        "copiedFiles": copied,
        "removedStaleFiles": removed,
        "stoppedStaleServer": stopped_stale,
        "embeddedRuntimeVerified": runtime_ok,
        **({"embeddedRuntimeError": runtime_err} if runtime_err else {}),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync repo app/ to installed SciFigureStudio desktop app")
    ap.add_argument("--target", default=str(_default_install_dir()), help="Installed SciFigureStudio root directory")
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--no-stop", action="store_true", help="Do not stop running stale server on --port")
    args = ap.parse_args()
    res = sync_app_tree(pathlib.Path(args.target), port=args.port, stop_stale=not args.no_stop)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
