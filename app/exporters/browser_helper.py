"""Shared headless browser launcher for SciFigureStudio offline exporters.

Tries Playwright bundled Chromium when available, and automatically falls back to
Windows built-in Microsoft Edge or Google Chrome so packaged builds run cleanly on
any Windows 10/11 PC without shipping a 280 MB browser download.
"""
from __future__ import annotations

import pathlib
from typing import Any, List

SYSTEM_BROWSER_CANDIDATES: List[str] = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_system_browser() -> str:
    for candidate in SYSTEM_BROWSER_CANDIDATES:
        if pathlib.Path(candidate).exists():
            return candidate
    return ""


def launch_headless_chromium(playwright_obj: Any) -> Any:
    """Launch headless Chromium using system Edge/Chrome when present, else Playwright Chromium."""
    sys_exe = find_system_browser()
    if sys_exe:
        try:
            return playwright_obj.chromium.launch(executable_path=sys_exe, headless=True)
        except OSError:
            pass
    return playwright_obj.chromium.launch(headless=True)
