"""One-click local publication exporter bridging the desktop studio directly to
dachuang-proposal-writer's 600-DPI renderer, geometry auditor, and native editable PPTX exporter."""
from __future__ import annotations

import logging
import pathlib
import subprocess
import sys
from typing import Any, Dict, Optional

from storage_guard import atomic_write_text

LOGGER = logging.getLogger("scifigure.publisher")
SKILLS_SCRIPTS = pathlib.Path(r"C:\Users\Lenovo\.gemini\config\skills\dachuang-proposal-writer\scripts")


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

    render_py = SKILLS_SCRIPTS / "render_svg_figure.py"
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
    return {
        "ok": ok,
        "code": "" if ok else "ERR_EXPORT_FAILED",
        "auditPassed": res.returncode == 0,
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

    conv_py = SKILLS_SCRIPTS / "svg_to_editable_pptx.py"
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
        if str(SKILLS_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SKILLS_SCRIPTS))
        try:
            import audit_deliverables
            audit_errs = audit_deliverables._check_pptx_genuine_editable(str(pptx_path), True)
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
