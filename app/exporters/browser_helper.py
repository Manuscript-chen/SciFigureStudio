"""Shared headless browser launcher for SciFigureStudio offline exporters.

Tries Windows built-in Microsoft Edge and Google Chrome first (zero 280 MB download),
then falls back to Playwright channels and bundled Chromium.
"""
from __future__ import annotations

import logging
import pathlib
from typing import Any, List

LOGGER = logging.getLogger("scifigure.browser")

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
    from playwright.sync_api import Error as PlaywrightError

    errors: List[str] = []
    attempts = []
    for candidate in SYSTEM_BROWSER_CANDIDATES:
        if pathlib.Path(candidate).exists():
            attempts.append({"executable_path": candidate, "headless": True})
    attempts.append({"channel": "msedge", "headless": True})
    attempts.append({"channel": "chrome", "headless": True})
    attempts.append({"headless": True})

    for kwargs in attempts:
        try:
            return playwright_obj.chromium.launch(**kwargs)
        except (OSError, RuntimeError, PlaywrightError) as exc:
            LOGGER.debug("Browser launch candidate %s failed: %s", kwargs, exc)
            errors.append(f"{kwargs}: {exc}")
    raise RuntimeError("No usable headless Edge/Chrome/Chromium browser found:\n" + "\n".join(errors[-3:]))
