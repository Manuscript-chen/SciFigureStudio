"""Server-side live-canvas renderer using SciFigureStudio's own web frontend + headless Chromium.

Guarantees 100% visual parity between live desktop view, AI self-inspection renders,
side-by-side reference comparisons, and exported SVG/PNG outputs.
"""
from __future__ import annotations

import io
import logging
import pathlib
import sys
import urllib.parse
from typing import Any, Dict, Optional

from PIL import Image, ImageDraw, ImageFont

LOGGER = logging.getLogger("scifigure.renderer")
APP_DIR = pathlib.Path(__file__).resolve().parent
EXPORTERS_DIR = APP_DIR / "exporters"


def _make_side_by_side(ref_path: pathlib.Path, rendered_bytes: bytes, out_path: pathlib.Path) -> bool:
    """Create a clean labeled Target | Rendered side-by-side comparison PNG for visual QA."""
    try:
        ref_img = Image.open(ref_path).convert("RGB")
        ren_img = Image.open(io.BytesIO(rendered_bytes)).convert("RGB")
        target_h = max(720, min(1400, max(ref_img.height, ren_img.height)))
        r_w = max(120, int(round(ref_img.width * (target_h / max(1, ref_img.height)))))
        n_w = max(120, int(round(ren_img.width * (target_h / max(1, ren_img.height)))))
        ref_rs = ref_img.resize((r_w, target_h), Image.Resampling.LANCZOS)
        ren_rs = ren_img.resize((n_w, target_h), Image.Resampling.LANCZOS)

        hdr_h = 44
        gap = 24
        pad = 18
        total_w = pad * 2 + r_w + gap + n_w
        total_h = pad * 2 + hdr_h + target_h
        canvas = Image.new("RGB", (total_w, total_h), (244, 246, 249))
        draw = ImageDraw.Draw(canvas)

        font = None
        for fp in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arial.ttf"):
            if pathlib.Path(fp).exists():
                try:
                    font = ImageFont.truetype(fp, 20)
                    break
                except OSError as exc:
                    LOGGER.debug("Font load skipped (%s): %s", fp, exc)
        if font is None:
            font = ImageFont.load_default()

        draw.text((pad + 6, pad + 10), f"TARGET REFERENCE ({ref_img.width}x{ref_img.height})", fill=(30, 41, 59), font=font)
        draw.text((pad + r_w + gap + 6, pad + 10), f"SCIFIGURESTUDIO LIVE RENDER ({ren_img.width}x{ren_img.height})", fill=(20, 83, 45), font=font)

        # Crisp light borders around both panels
        draw.rectangle([pad - 1, pad + hdr_h - 1, pad + r_w, pad + hdr_h + target_h], outline=(203, 213, 225), width=2)
        draw.rectangle([pad + r_w + gap - 1, pad + hdr_h - 1, pad + r_w + gap + n_w, pad + hdr_h + target_h], outline=(203, 213, 225), width=2)

        canvas.paste(ref_rs, (pad, pad + hdr_h))
        canvas.paste(ren_rs, (pad + r_w + gap, pad + hdr_h))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path, format="PNG")
        return True
    except (OSError, ValueError) as exc:
        LOGGER.warning("Side-by-side compare build failed: %s", exc)
        return False


def render_live_figure(
    server_url: str,
    store: Any,
    fig_id: str,
    *,
    out_png: Optional[pathlib.Path] = None,
    compare_ref: Optional[pathlib.Path] = None,
    compare_out: Optional[pathlib.Path] = None,
    scale: float = 2.0,
) -> Dict[str, Any]:
    """Load the live SciFigureStudio page in headless Chromium, extract true SVG + DOM geometry,
    sync real bboxes back into scene.json, and export PNG (+ optional side-by-side comparison)."""
    fig = store.get_figure_meta(fig_id)
    if not fig:
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown figId: {fig_id}"}

    vw = max(320, int(round(float(fig.get("width") or 900))))
    vh = max(240, int(round(float(fig.get("height") or 540))))

    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in fig_id).strip("_") or "figure"
    preview_dir = store.project_dir / "drafts" / "studio_renders"
    preview_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_png or (preview_dir / f"{safe}_render.png")
    svg_path = png_path.with_suffix(".svg")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        return {"ok": False, "code": "ERR_RENDER_FAILED", "error": f"Playwright unavailable: {exc}"}

    if str(EXPORTERS_DIR) not in sys.path:
        sys.path.insert(0, str(EXPORTERS_DIR))
    from browser_helper import launch_headless_chromium

    url = f"{server_url.rstrip('/')}/?fig={urllib.parse.quote(fig_id)}&render_mode=1"
    dpr = max(1.0, min(3.5, float(scale or 2.0)))

    try:
        with sync_playwright() as p:
            browser = launch_headless_chromium(p)
            try:
                vp_w = max(1280, vw + 80)
                vp_h = max(840, vh + 80)
                page = browser.new_page(viewport={"width": vp_w, "height": vp_h}, device_scale_factor=dpr)
                page.goto(url, wait_until="networkidle", timeout=30000)
                page.wait_for_function("() => Boolean(window.__sfsRenderApi && window.__sfsRenderApi.ready)", timeout=15000)
                page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                page.wait_for_timeout(140)

                meta = page.evaluate(
                    """() => {
                        const api = window.__sfsRenderApi;
                        const svgText = api.serializeCleanSvg();
                        const geo = api.getGeometry();
                        return { svgText, geo };
                    }"""
                )
                svg_text = str(meta.get("svgText") or "")
                geo = meta.get("geo") or {}

                # Render clean serialized SVG at exact 1:1 viewport for crisp zero-chrome PNG
                shot_page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=dpr)
                shot_page.set_content(
                    f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
                    f'html,body{{margin:0;padding:0;background:#fff;overflow:hidden;}}'
                    f'svg{{display:block;width:{vw}px;height:{vh}px;}}</style></head><body>{svg_text}</body></html>',
                    wait_until="load",
                )
                shot_page.evaluate(
                    """async () => {
                        if (document.fonts) await document.fonts.ready;
                        const imgs = Array.from(document.querySelectorAll('image'));
                        await Promise.all(imgs.map(im => new Promise(r => setTimeout(r, 30))));
                    }"""
                )
                shot_page.wait_for_timeout(90)
                png_bytes = shot_page.locator("svg").first.screenshot(type="png")
                shot_page.close()
            finally:
                browser.close()

        png_path.parent.mkdir(parents=True, exist_ok=True)
        png_path.write_bytes(png_bytes)
        svg_path.write_text(svg_text, encoding="utf-8")

        # Sync real Chromium DOM bounding boxes into scene.json geometry
        bbox_map = geo.get("bboxMap") or {}
        if isinstance(bbox_map, dict) and bbox_map:
            sc = store.get_scene(fig_id)
            clean_geo = {}
            for k, b in bbox_map.items():
                if isinstance(b, dict):
                    clean_geo[k] = {
                        "x": round(float(b.get("x", 0)), 1),
                        "y": round(float(b.get("y", 0)), 1),
                        "w": round(float(b.get("width", b.get("w", 0))), 1),
                        "h": round(float(b.get("height", b.get("h", 0))), 1),
                    }
            sc["geometry"] = clean_geo
            store.save_scene(fig_id, sc, bump_version=False)

        overlaps = geo.get("overlapPairs") or []
        oob_count = 0
        for b in bbox_map.values():
            if not isinstance(b, dict):
                continue
            bx, by = float(b.get("x", 0)), float(b.get("y", 0))
            bw, bh = float(b.get("width", 0)), float(b.get("height", 0))
            if bx < -4 or by < -4 or bx + bw > vw + 4 or by + bh > vh + 4:
                oob_count += 1

        cmp_path_str = ""
        if compare_ref and compare_ref.exists():
            cmp_target = compare_out or (preview_dir / f"{safe}_compare.png")
            if _make_side_by_side(compare_ref, png_bytes, cmp_target):
                cmp_path_str = str(cmp_target)

        return {
            "ok": True,
            "figId": fig_id,
            "width": vw,
            "height": vh,
            "pngPath": str(png_path),
            "svgPath": str(svg_path),
            "comparePath": cmp_path_str,
            "elementCount": len(bbox_map),
            "overlapCount": len(overlaps),
            "overlaps": overlaps[:12],
            "oobCount": oob_count,
        }
    except (OSError, RuntimeError, ValueError) as exc:
        LOGGER.error("Live canvas render failed (%s): %s", fig_id, exc)
        return {"ok": False, "code": "ERR_RENDER_FAILED", "error": str(exc)}
