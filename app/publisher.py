"""One-click local publication exporter bridging the desktop studio to 600-DPI color/gray PNG,
pure-vector publication PDF (for LaTeX/Overleaf), venue-column print checks, and editable PPTX."""
from __future__ import annotations

import logging
import pathlib
import re
import subprocess
import sys
from typing import Any, Dict, Optional, Tuple

from chart_recommender import inspect_exported_png
from storage_guard import atomic_write_text

LOGGER = logging.getLogger("scifigure.publisher")
EXPORTERS_DIR = pathlib.Path(__file__).resolve().parent / "exporters"

VENUE_SPECS: Dict[str, Dict[str, float]] = {
    "nature_1col": {"print_cm": 8.9, "min_pt": 5.0, "min_aspect": 0.30},
    "ieee_1col": {"print_cm": 8.89, "min_pt": 5.0, "min_aspect": 0.30},
    "nsfc_a4": {"print_cm": 15.4, "min_pt": 5.0, "min_aspect": 0.35},
    "nature_2col": {"print_cm": 18.3, "min_pt": 5.0, "min_aspect": 0.35},
}


def _safe_name(fig_name: str, fig_id: str = "") -> str:
    base = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(fig_name or "")).strip("_") or "figure"
    if base in ("新建科研画布", "新建手机画布", "figure") and fig_id:
        suffix = "".join(c for c in fig_id if c.isalnum())[-5:]
        if suffix and not base.endswith(suffix):
            base = f"{base}_{suffix}"
    return base


def _parse_svg_dims(svg_text: str) -> Tuple[int, int]:
    vb_m = re.search(r'viewBox="([^"]+)"', svg_text)
    if vb_m:
        parts = [float(x) for x in re.split(r"[\s,]+", vb_m.group(1).strip()) if x]
        if len(parts) == 4:
            return max(100, int(round(parts[2]))), max(100, int(round(parts[3])))
    return 900, 540


def _sandbox_page(page: Any) -> None:
    """Block file:// and external network beacons when rendering SVG strings in headless browser."""
    def _guard_route(route: Any) -> None:
        url = str(route.request.url or "").lower()
        if url.startswith(("about:", "data:", "blob:")):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", _guard_route)


def export_publication_png(
    svg_text: str,
    project_dir: pathlib.Path,
    fig_name: str,
    out_dir: Optional[pathlib.Path] = None,
    *,
    fig_id: str = "",
    venue_spec: str = "nsfc_a4",
) -> Dict[str, Any]:
    """Save clean edited SVG atomically and render 600-DPI color + grayscale PNG with venue audit."""
    safe = _safe_name(fig_name, fig_id)
    target_dir = out_dir or (project_dir / "editable" / "studio_exports")
    target_dir.mkdir(parents=True, exist_ok=True)
    svg_path = target_dir / f"{safe}_studio.svg"
    png_path = target_dir / f"{safe}_600dpi.png"
    gray_path = target_dir / f"{safe}_600dpi_gray.png"
    atomic_write_text(svg_path, svg_text)

    render_py = EXPORTERS_DIR / "render_svg_figure.py"
    if not render_py.exists():
        return {
            "ok": False,
            "code": "ERR_RENDER_TOOL_MISSING",
            "error": f"render_svg_figure.py not found at {render_py}",
            "svgPath": str(svg_path),
        }

    spec = VENUE_SPECS.get(str(venue_spec or "nsfc_a4"), VENUE_SPECS["nsfc_a4"])
    cmd = [
        sys.executable, str(render_py),
        str(svg_path), str(png_path),
        "--style", "composite",
        "--print-cm", str(spec["print_cm"]),
        "--gray-out", str(gray_path),
        "--min-print-pt", str(spec["min_pt"]),
        "--min-aspect", str(spec["min_aspect"]),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    ok = png_path.exists()
    img_check = inspect_exported_png(png_path) if ok else {"ok": False, "blankRisk": True, "issues": ["未生成 PNG"]}
    return {
        "ok": ok and not img_check.get("blankRisk"),
        "code": "" if (ok and not img_check.get("blankRisk")) else "ERR_EXPORT_FAILED",
        "auditPassed": res.returncode == 0 and bool(img_check.get("ok")),
        "imageCheck": img_check,
        "outDir": str(target_dir),
        "svgPath": str(svg_path),
        "pngPath": str(png_path) if png_path.exists() else "",
        "grayPath": str(gray_path) if gray_path.exists() else "",
        "log": (res.stdout + "\n" + res.stderr).strip(),
    }


def export_publication_pdf(
    svg_text: str,
    project_dir: pathlib.Path,
    fig_name: str,
    out_dir: Optional[pathlib.Path] = None,
    *,
    fig_id: str = "",
) -> Dict[str, Any]:
    """Export an infinite-zoom pure-vector PDF directly usable in LaTeX/Overleaf (\\includegraphics)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        return {"ok": False, "code": "ERR_EXPORT_FAILED", "error": f"Playwright unavailable: {exc}"}

    safe = _safe_name(fig_name, fig_id)
    target_dir = out_dir or (project_dir / "editable" / "studio_exports")
    target_dir.mkdir(parents=True, exist_ok=True)
    svg_path = target_dir / f"{safe}_studio.svg"
    pdf_path = target_dir / f"{safe}_vector.pdf"
    atomic_write_text(svg_path, svg_text)

    vw, vh = _parse_svg_dims(svg_text)
    try:
        if str(EXPORTERS_DIR) not in sys.path:
            sys.path.insert(0, str(EXPORTERS_DIR))
        from browser_helper import launch_headless_chromium
        with sync_playwright() as p:
            browser = launch_headless_chromium(p)
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh})
                _sandbox_page(page)
                html = (
                    f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
                    f'@page{{size:{vw}px {vh}px;margin:0;}}'
                    f'html,body{{margin:0;padding:0;width:{vw}px;height:{vh}px;background:#fff;overflow:hidden;}}'
                    f'svg{{display:block;width:{vw}px;height:{vh}px;}}</style></head><body>{svg_text}</body></html>'
                )
                page.set_content(html, wait_until="load")
                page.wait_for_timeout(80)
                pdf_bytes = page.pdf(
                    width=f"{vw}px",
                    height=f"{vh}px",
                    print_background=True,
                    margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
                    page_ranges="1",
                )
            finally:
                browser.close()
        tmp = pdf_path.with_suffix(".pdf.tmp")
        tmp.write_bytes(pdf_bytes)
        tmp.replace(pdf_path)
        return {"ok": True, "pdfPath": str(pdf_path), "svgPath": str(svg_path), "outDir": str(target_dir)}
    except (OSError, RuntimeError, ValueError) as exc:
        LOGGER.error("Pure-vector PDF export failed: %s", exc)
        return {"ok": False, "code": "ERR_EXPORT_FAILED", "error": str(exc)}


def export_native_pptx(
    svg_text: str,
    project_dir: pathlib.Path,
    fig_name: str,
    out_dir: Optional[pathlib.Path] = None,
    *,
    fig_id: str = "",
) -> Dict[str, Any]:
    """Save clean edited SVG atomically and convert it directly into a native editable PPTX."""
    safe = _safe_name(fig_name, fig_id)
    target_dir = out_dir or (project_dir / "editable" / "studio_exports")
    target_dir.mkdir(parents=True, exist_ok=True)
    svg_path = target_dir / f"{safe}_studio.svg"
    pptx_path = target_dir / f"{safe}_原生可拆改.pptx"
    atomic_write_text(svg_path, svg_text)

    conv_py = EXPORTERS_DIR / "svg_to_editable_pptx.py"
    if not conv_py.exists():
        return {"ok": False, "code": "ERR_PPTX_TOOL_MISSING", "error": f"svg_to_editable_pptx.py not found at {conv_py}"}

    cmd = [
        sys.executable, str(conv_py),
        "--out", str(pptx_path),
        "--svg", f"{fig_name}::{svg_path}",
    ]
    swap_bank = project_dir / "editable" / "swap_bank"
    manifest = project_dir / "editable" / "slot_manifest.json"
    if swap_bank.exists():
        cmd.extend(["--swap-bank", str(swap_bank)])
    if manifest.exists():
        cmd.extend(["--slot-manifest", str(manifest)])

    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    audit_errs = []
    if pptx_path.exists():
        if str(EXPORTERS_DIR) not in sys.path:
            sys.path.insert(0, str(EXPORTERS_DIR))
        try:
            from pptx_audit import check_pptx_genuine_editable
            audit_errs = check_pptx_genuine_editable(str(pptx_path), True)
        except (ImportError, OSError, ValueError) as exc:
            LOGGER.warning("PPTX audit import/run failed: %s", exc)
            audit_errs = [str(exc)]
    ok = pptx_path.exists() and res.returncode == 0
    return {
        "ok": ok,
        "code": "" if ok else "ERR_EXPORT_FAILED",
        "outDir": str(target_dir),
        "svgPath": str(svg_path),
        "pptxPath": str(pptx_path) if pptx_path.exists() else "",
        "auditErrors": audit_errs,
        "log": (res.stdout + "\n" + res.stderr).strip(),
    }


def save_quick_export(svg_text: str, project_dir: pathlib.Path, fig_name: str, fmt: str = "png", scale: float = 3.0, fig_id: str = "") -> Dict[str, Any]:
    """Quick 3x PNG or clean SVG written into the same studio_exports folder as 600 DPI and PPTX."""
    target_dir = project_dir / "editable" / "studio_exports"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe = _safe_name(fig_name, fig_id)
    if fmt == "svg":
        path = target_dir / f"{safe}.svg"
        atomic_write_text(path, svg_text)
        return {"ok": True, "svgPath": str(path), "outDir": str(target_dir)}
    res = export_fast_png_bytes(svg_text, scale=scale)
    if not res.get("ok"):
        return res
    path = target_dir / f"{safe}_hd.png"
    tmp = path.with_suffix(".png.tmp")
    tmp.write_bytes(res["bytes"])
    tmp.replace(path)
    return {"ok": True, "pngPath": str(path), "outDir": str(target_dir)}


def export_fast_png_bytes(svg_text: str, scale: float = 3.0) -> Dict[str, Any]:
    """Render an exact high-DPI PNG in sandboxed headless Chromium matching the live canvas 1:1."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        return {"ok": False, "code": "ERR_EXPORT_FAILED", "error": f"Playwright unavailable: {exc}"}

    vw, vh = _parse_svg_dims(svg_text)
    try:
        if str(EXPORTERS_DIR) not in sys.path:
            sys.path.insert(0, str(EXPORTERS_DIR))
        from browser_helper import launch_headless_chromium
        with sync_playwright() as p:
            browser = launch_headless_chromium(p)
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=max(1.0, min(4.0, scale)))
                _sandbox_page(page)
                page.set_content(
                    f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{{margin:0;padding:0;background:#fff;overflow:hidden;}}svg{{display:block;width:{vw}px;height:{vh}px;}}</style></head><body>{svg_text}</body></html>',
                    wait_until="load",
                )
                page.wait_for_timeout(80)
                png_bytes = page.locator("svg").first.screenshot(type="png")
            finally:
                browser.close()
        return {"ok": True, "bytes": png_bytes, "width": vw, "height": vh}
    except (OSError, RuntimeError, ValueError) as exc:
        LOGGER.error("Fast PNG headless render failed: %s", exc)
        return {"ok": False, "code": "ERR_EXPORT_FAILED", "error": str(exc)}
