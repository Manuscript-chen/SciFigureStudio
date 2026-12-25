"""Runtime build commit & timestamp metadata for SciFigureStudio.

Allows desktop_launcher.pyw, /api/health, and Settings UI to verify the exact
installed build commit and build timestamp without touching user data.
"""
from __future__ import annotations

import datetime
import json
import logging
import pathlib
import subprocess
from typing import Any, Dict

from storage_guard import APP_VERSION

LOGGER = logging.getLogger("scifigure.build_info")
APP_DIR = pathlib.Path(__file__).resolve().parent
BUILD_INFO_FILE = APP_DIR / "build_info.json"

_CACHE: Dict[str, Any] | None = None


def _latest_web_mtime_iso() -> str:
    newest = 0.0
    for sub in (APP_DIR, APP_DIR / "web", APP_DIR / "web" / "js", APP_DIR / "web" / "css"):
        if not sub.is_dir():
            continue
        for fp in sub.iterdir():
            if fp.is_file() and fp.suffix.lower() in {".py", ".js", ".css", ".html"}:
                try:
                    mt = fp.stat().st_mtime
                    if mt > newest:
                        newest = mt
                except OSError as exc:
                    LOGGER.debug("stat skipped for %s: %s", fp, exc)
    dt = datetime.datetime.fromtimestamp(newest or datetime.datetime.now().timestamp())
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _detect_git_commit() -> str:
    repo_root = APP_DIR.parent
    if not (repo_root / ".git").exists():
        return ""
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()[:16]
    except (OSError, subprocess.SubprocessError) as exc:
        LOGGER.debug("git rev-parse skipped: %s", exc)
    return ""


def get_build_info(force_reload: bool = False) -> Dict[str, Any]:
    global _CACHE
    if _CACHE is not None and not force_reload:
        return dict(_CACHE)

    info: Dict[str, Any] = {
        "version": APP_VERSION,
        "commit": "",
        "buildTime": "",
        "source": "repo" if (APP_DIR.parent / ".git").exists() else "installed",
        "appDir": str(APP_DIR),
    }

    if BUILD_INFO_FILE.is_file():
        try:
            raw = json.loads(BUILD_INFO_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                info["commit"] = str(raw.get("commit") or "").strip()[:16]
                info["buildTime"] = str(raw.get("buildTime") or "").strip()[:32]
                if raw.get("source"):
                    info["source"] = str(raw["source"])
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("Could not read build_info.json: %s", exc)

    if not info["commit"]:
        info["commit"] = _detect_git_commit() or "unknown"
    if not info["buildTime"]:
        info["buildTime"] = _latest_web_mtime_iso()

    _CACHE = dict(info)
    return info
