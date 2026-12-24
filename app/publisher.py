"""One-click local publication exporter bridging the desktop studio directly to
dachuang-proposal-writer's 600-DPI renderer, geometry auditor, and native editable PPTX exporter."""
from __future__ import annotations

import logging
import pathlib
import subprocess
import sys
from typing import Any, Dict, Optional

from chart_recommender import inspect_exported_png
from storage_guard import atomic_write_text

LOGGER = logging.getLogger("scifigure.publisher")
EXPORTERS_DIR = pathlib.Path(__file__).resolve().parent / "exporters"


def export_publication_png(
    svg_text: str,
    project_dir: pathlib.Path,
    fig_name: str,
    out_dir: Optional[pathlib.Path] = None,
) -> Dict[str, Any]:
    """Save clean edited SVG atomically and render 600-DPI color + grayscale PNG with geometry audit."""
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in fig_name).strip("_") or "figure"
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

    cmd = [
        sys.executable, str(render_py),
        str(svg_path), str(png_path),
        "--style", "composite",
        "--print-cm", "15.4",
        "--gray-out", str(gray_path),
        "--min-print-pt", "5.0",
        "--min-aspect", "1.20",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    ok = png_path.exists()
    img_check = inspect_exported_png(png_path) if ok else {"ok": False, "blankRisk": True, "issues": ["未生成 PNG"]}
    return {
        "ok": ok and not img_check.get("blankRisk"),
        "code": "" if (ok and not img_check.get("blankRisk")) else "ERR_EXPORT_FAILED",
        "auditPassed": res.returncode == 0 and bool(img_check.get("ok")),
        "imageCheck": img_check,
        "svgPath": str(svg_path),
        "pngPath": str(png_path) if png_path.exists() else "",
        "grayPath": str(gray_path) if gray_path.exists() else "",
        "log": (res.stdout + "\n" + res.stderr).strip(),
    }


def export_native_pptx(
    svg_text: str,
    project_dir: pathlib.Path,
    fig_name: str,
    out_dir: Optional[pathlib.Path] = None,
) -> Dict[str, Any]:
    """Save clean edited SVG atomically and convert it directly into a native editable PPTX."""
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in fig_name).strip("_") or "figure"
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
        "svgPath": str(svg_path),
        "pptxPath": str(pptx_path) if pptx_path.exists() else "",
        "auditErrors": audit_errs,
        "log": (res.stdout + "\n" + res.stderr).strip(),
    }


def export_fast_png_bytes(svg_text: str, scale: float = 3.0) -> Dict[str, Any]:
    """Render an exact high-DPI PNG in headless Chromium so fonts, markers, halos and vector
    LaTeX formulas match the live canvas 1:1 (avoids browser canvas SVG security/font bugs)."""
    import re
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        return {"ok": False, "code": "ERR_EXPORT_FAILED", "error": f"Playwright unavailable: {exc}"}

    vb_m = re.search(r'viewBox="([^"]+)"', svg_text)
    vw, vh = 900, 540
    if vb_m:
        parts = [float(x) for x in re.split(r"[\s,]+", vb_m.group(1).strip()) if x]
        if len(parts) == 4:
            vw, vh = max(100, int(round(parts[2]))), max(100, int(round(parts[3])))

    try:
        if str(EXPORTERS_DIR) not in sys.path:
            sys.path.insert(0, str(EXPORTERS_DIR))
        from browser_helper import launch_headless_chromium
        with sync_playwright() as p:
            browser = launch_headless_chromium(p)
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=max(1.0, min(4.0, scale)))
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
