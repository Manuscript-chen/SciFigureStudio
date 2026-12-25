"""Thread-safe warm headless Chromium/Edge pool for sub-second fast PNG & pure-vector PDF exports.

Playwright's sync API must stay on a single thread; this module runs one lazy daemon worker thread
that keeps a sandboxed browser warm across rapid exports and auto-closes it after 90s idle.
"""
from __future__ import annotations

import logging
import pathlib
import queue
import sys
import threading
from typing import Any, Dict, Optional, Tuple

LOGGER = logging.getLogger("scifigure.browser_pool")
EXPORTERS_DIR = pathlib.Path(__file__).resolve().parent / "exporters"
IDLE_TTL_SEC = 90.0


def _sandbox_page(page: Any) -> None:
    """Block file:// and external network beacons when rendering SVG strings."""
    def _guard_route(route: Any) -> None:
        url = str(route.request.url or "").lower()
        if url.startswith(("about:", "data:", "blob:")):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", _guard_route)


class _HeadlessRenderPool:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: queue.Queue[Optional[Tuple[str, Dict[str, Any], queue.Queue[Tuple[bool, Any]]]]] = queue.Queue()
        self._thread: Optional[threading.Thread] = None

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._worker_loop, name="sfs-browser-pool", daemon=True)
            self._thread.start()

    def _close_handles(self, browser: Any, pw: Any) -> None:
        if browser is not None:
            try:
                browser.close()
            except (OSError, RuntimeError) as exc:
                LOGGER.debug("Browser pool close notice: %s", exc)
        if pw is not None:
            try:
                pw.stop()
            except (OSError, RuntimeError) as exc:
                LOGGER.debug("Playwright stop notice: %s", exc)

    def _worker_loop(self) -> None:
        pw = None
        browser = None
        try:
            while True:
                try:
                    item = self._jobs.get(timeout=IDLE_TTL_SEC)
                except queue.Empty:
                    if browser is not None or pw is not None:
                        self._close_handles(browser, pw)
                        browser, pw = None, None
                    continue

                if item is None:
                    break

                kind, params, reply_q = item
                try:
                    if browser is None:
                        if str(EXPORTERS_DIR) not in sys.path:
                            sys.path.insert(0, str(EXPORTERS_DIR))
                        from browser_helper import launch_headless_chromium
                        from playwright.sync_api import sync_playwright
                        pw = sync_playwright().start()
                        browser = launch_headless_chromium(pw)
                    out = self._run_render(browser, kind, params)
                    reply_q.put((True, out))
                except (ImportError, OSError, RuntimeError, ValueError) as exc:
                    LOGGER.warning("Pooled headless render error (%s), resetting browser: %s", kind, exc)
                    self._close_handles(browser, pw)
                    browser, pw = None, None
                    reply_q.put((False, exc))
        finally:
            self._close_handles(browser, pw)

    def _run_render(self, browser: Any, kind: str, params: Dict[str, Any]) -> bytes:
        svg_text = str(params["svg_text"])
        vw = int(params["vw"])
        vh = int(params["vh"])
        scale = float(params.get("scale", 1.0))
        ctx_kwargs: Dict[str, Any] = {"viewport": {"width": vw, "height": vh}}
        if kind == "png":
            ctx_kwargs["device_scale_factor"] = max(1.0, min(4.0, scale))
        page = browser.new_page(**ctx_kwargs)
        try:
            _sandbox_page(page)
            if kind == "pdf":
                html = (
                    f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
                    f'@page{{size:{vw}px {vh}px;margin:0;}}'
                    f'html,body{{margin:0;padding:0;width:{vw}px;height:{vh}px;background:#fff;overflow:hidden;}}'
                    f'svg{{display:block;width:{vw}px;height:{vh}px;}}</style></head><body>{svg_text}</body></html>'
                )
                page.set_content(html, wait_until="load")
                page.wait_for_timeout(60)
                return page.pdf(
                    width=f"{vw}px",
                    height=f"{vh}px",
                    print_background=True,
                    margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
                    page_ranges="1",
                )
            html = (
                f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
                f'html,body{{margin:0;padding:0;background:#fff;overflow:hidden;}}'
                f'svg{{display:block;width:{vw}px;height:{vh}px;}}</style></head><body>{svg_text}</body></html>'
            )
            page.set_content(html, wait_until="load")
            page.wait_for_timeout(60)
            return page.locator("svg").first.screenshot(type="png")
        finally:
            page.close()

    def submit(self, kind: str, params: Dict[str, Any], timeout: float = 90.0) -> bytes:
        self._ensure_worker()
        reply_q: queue.Queue[Tuple[bool, Any]] = queue.Queue(maxsize=1)
        self._jobs.put((kind, params, reply_q))
        ok, payload = reply_q.get(timeout=timeout)
        if not ok:
            raise payload
        return payload

    def shutdown(self) -> None:
        with self._lock:
            t = self._thread
            self._thread = None
        if t is not None and t.is_alive():
            self._jobs.put(None)
            t.join(timeout=4.0)


_POOL = _HeadlessRenderPool()


def render_svg_to_png(svg_text: str, vw: int, vh: int, scale: float = 3.0) -> bytes:
    return _POOL.submit("png", {"svg_text": svg_text, "vw": vw, "vh": vh, "scale": scale})


def render_svg_to_pdf(svg_text: str, vw: int, vh: int) -> bytes:
    return _POOL.submit("pdf", {"svg_text": svg_text, "vw": vw, "vh": vh})


def shutdown_browser_pool() -> None:
    _POOL.shutdown()
