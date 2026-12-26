"""Server-side live-canvas renderer using SciFigureStudio's own web frontend + headless Chromium.

Guarantees 100% visual parity between live desktop view, AI self-inspection renders,
side-by-side reference comparisons, and exported SVG/PNG outputs.
"""
from __future__ import annotations

import datetime
import io
import logging
import os
import pathlib
import sys
import threading
import urllib.parse
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont

from acceptance_gate import (
    compute_local_panel_metrics,
    compute_structural_audit,
    compute_visual_metrics_arrays,
    evaluate_acceptance_gate,
    is_watermarked_reference,
    load_gate_config,
    normalize_provenance,
    parse_regions_arg,
    resolve_compare_crop,
)
from guard_prefs import effective_gate_enforcement

LOGGER = logging.getLogger("scifigure.renderer")
_RENDER_CONCURRENCY = max(1, min(4, int(os.environ.get("SCIFIGURE_RENDER_CONCURRENCY", "2") or 2)))
_RENDER_SEMAPHORE = threading.BoundedSemaphore(_RENDER_CONCURRENCY)
APP_DIR = pathlib.Path(__file__).resolve().parent
EXPORTERS_DIR = APP_DIR / "exporters"


def _load_ref_image(ref_path: pathlib.Path, compare_crop: Optional[Any] = None) -> Image.Image:
    """Open reference image and optionally crop to figure body via [x, y, w, h] (normalized 0..1 or pixels)."""
    im = Image.open(ref_path).convert("RGB")
    if compare_crop:
        vals: list[float] = []
        if isinstance(compare_crop, str):
            vals = [float(v.strip()) for v in compare_crop.split(",") if v.strip()]
        elif isinstance(compare_crop, (list, tuple)):
            vals = [float(v) for v in compare_crop]
        if len(vals) >= 4:
            cx, cy, cw, ch = vals[:4]
            iw, ih = im.width, im.height
            if max(cx, cy, cw, ch) <= 1.05:
                x0 = max(0, min(iw - 8, int(round(cx * iw))))
                y0 = max(0, min(ih - 8, int(round(cy * ih))))
                x1 = max(x0 + 8, min(iw, int(round((cx + cw) * iw))))
                y1 = max(y0 + 8, min(ih, int(round((cy + ch) * ih))))
            else:
                x0 = max(0, min(iw - 8, int(round(cx))))
                y0 = max(0, min(ih - 8, int(round(cy))))
                x1 = max(x0 + 8, min(iw, int(round(cx + cw))))
                y1 = max(y0 + 8, min(ih, int(round(cy + ch))))
            im = im.crop((x0, y0, x1, y1))
    return im


def _make_side_by_side(
    ref_path: pathlib.Path,
    rendered_bytes: bytes,
    out_path: pathlib.Path,
    compare_crop: Optional[Any] = None,
) -> bool:
    """Create a clean labeled Target | Rendered side-by-side comparison PNG for visual QA."""
    try:
        ref_img = _load_ref_image(ref_path, compare_crop)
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

        crop_tag = " [BODY CROP]" if compare_crop else ""
        draw.text((pad + 6, pad + 10), f"TARGET REFERENCE ({ref_img.width}x{ref_img.height}){crop_tag}", fill=(30, 41, 59), font=font)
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


def _make_diff_diagnostics(
    ref_path: pathlib.Path,
    rendered_bytes: bytes,
    out_path: pathlib.Path,
    canvas_w: int,
    canvas_h: int,
    compare_crop: Optional[Any] = None,
    compare_regions: Optional[List[Dict[str, Any]]] = None,
    gate_cfg: Optional[Dict[str, Any]] = None,
    watermarked_ref: bool = False,
) -> Dict[str, Any]:
    """Build 50/50 overlay + residual heatmap PNG and return full + local panel visual fidelity diagnostics."""
    try:
        import numpy as np
        cfg = (gate_cfg or load_gate_config()).get("visualFidelity") or {}
        ref_im = _load_ref_image(ref_path, compare_crop).resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
        ren_im = Image.open(io.BytesIO(rendered_bytes)).convert("RGB").resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
        a = np.asarray(ref_im, dtype=np.float32)
        b = np.asarray(ren_im, dtype=np.float32)
        diff = np.abs(a - b).mean(axis=2)
        full_m = compute_visual_metrics_arrays(
            a, b,
            min_color=float(cfg.get("minColorHistCorr", 0.65)),
            min_texture=float(cfg.get("minTextureRatio", 0.45)),
            min_gray=float(cfg.get("minGrayCorr", 0.55)),
            watermarked_ref=watermarked_ref,
        )
        mae = full_m["mae"]
        corr = full_m["grayCorr"]
        color_hist_corr = full_m["colorHistCorr"]
        tex_ratio = full_m["textureRatio"]
        vis_warns: List[str] = list(full_m["warnings"])
        vis_soft: List[str] = list(full_m.get("softWarnings") or [])

        panel_diag = (
            compute_local_panel_metrics(a, b, compare_regions, gate_cfg=gate_cfg, watermarked_ref=watermarked_ref)
            if compare_regions else {"panelMetrics": [], "localPanelWarnings": [], "localPanelSoftWarnings": []}
        )
        for lw in panel_diag["localPanelWarnings"]:
            if lw not in vis_warns:
                vis_warns.append(lw)
        for lsw in panel_diag.get("localPanelSoftWarnings") or []:
            if lsw not in vis_soft:
                vis_soft.append(lsw)

        # 50/50 transparent blend (left) + colorized residual map (right)
        overlay = Image.blend(ref_im, ren_im, 0.5)
        norm = np.clip(diff / 75.0, 0.0, 1.0)
        heat_rgb = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)
        heat_rgb[..., 0] = np.clip(255.0 * np.minimum(1.0, norm * 2.0), 0, 255).astype(np.uint8)
        heat_rgb[..., 1] = np.clip(255.0 * (1.0 - np.abs(norm - 0.35) * 1.8), 0, 255).astype(np.uint8)
        heat_rgb[..., 2] = np.clip(255.0 * np.maximum(0.0, 1.0 - norm * 2.2), 0, 255).astype(np.uint8)
        heat_im = Image.fromarray(heat_rgb, mode="RGB")

        # Grid hotspot scan (8x6 cells) to locate Top-5 mismatch boxes in exact canvas coordinates
        gx, gy = 8, 6
        cw, ch = max(1, canvas_w // gx), max(1, canvas_h // gy)
        cells = []
        for iy in range(gy):
            for ix in range(gx):
                x0, y0 = ix * cw, iy * ch
                x1 = canvas_w if ix == gx - 1 else (ix + 1) * cw
                y1 = canvas_h if iy == gy - 1 else (iy + 1) * ch
                cmae = float(diff[y0:y1, x0:x1].mean())
                cells.append({"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0, "mae": round(cmae, 1)})
        cells.sort(key=lambda c: c["mae"], reverse=True)
        hotspots = cells[:5]

        # Draw crisp numbered boxes on heatmap for Top-5 hotspots
        draw_h = ImageDraw.Draw(heat_im)
        for idx, hs in enumerate(hotspots, 1):
            draw_h.rectangle([hs["x"], hs["y"], hs["x"] + hs["w"] - 1, hs["y"] + hs["h"] - 1], outline=(255, 255, 255), width=2)
            draw_h.text((hs["x"] + 4, hs["y"] + 3), f"#{idx}:{hs['mae']}", fill=(255, 255, 255))

        gap, pad, hdr = 18, 14, 34
        panel = Image.new("RGB", (pad * 2 + canvas_w * 2 + gap, pad * 2 + hdr + canvas_h), (244, 246, 249))
        pd = ImageDraw.Draw(panel)
        pd.text((pad + 4, pad + 6), f"50/50 OVERLAY (MAE={mae:.1f}, Corr={corr:.3f}, ColorCorr={color_hist_corr:.3f}, TexRatio={tex_ratio:.2f})", fill=(30, 41, 59))
        pd.text((pad + canvas_w + gap + 4, pad + 6), "RESIDUAL HEATMAP (Top-5 Hotspots)", fill=(153, 27, 27))
        panel.paste(overlay, (pad, pad + hdr))
        panel.paste(heat_im, (pad + canvas_w + gap, pad + hdr))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        panel.save(out_path, format="PNG")
        return {
            "diffPath": str(out_path),
            "mae": round(mae, 2),
            "grayCorr": round(corr, 4),
            "colorHistCorr": round(color_hist_corr, 4),
            "textureRatio": round(tex_ratio, 3),
            "watermarkDetected": bool(full_m.get("watermarkDetected")),
            "watermarkVeilRatio": full_m.get("watermarkVeilRatio"),
            "wmRobustGrayCorr": full_m.get("wmRobustGrayCorr"),
            "wmRobustEdgeCorr": full_m.get("wmRobustEdgeCorr"),
            "wmRobustTextureRatio": full_m.get("wmRobustTextureRatio"),
            "visualFidelityWarnings": vis_warns,
            "visualSoftWarnings": vis_soft,
            "panelMetrics": panel_diag["panelMetrics"],
            "localPanelWarnings": panel_diag["localPanelWarnings"],
            "localPanelSoftWarnings": panel_diag.get("localPanelSoftWarnings") or [],
            "topHotspots": hotspots,
        }
    except Exception as exc:  # noqa: BLE001 - optional visual diagnostic
        LOGGER.warning("Diff diagnostic build skipped: %s", exc)
        return {}


def _dedupe_overlaps(geo_overlaps: List[Dict[str, Any]], raw_overlaps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate overlaps between geo.overlapPairs and raw_svg_text_overlaps by pair key & bbox proximity."""
    merged: List[Dict[str, Any]] = []
    seen_exact: set[tuple[str, str]] = set()
    seen_boxes: List[tuple[tuple[str, str], float, float, float, float]] = []

    def _keys(item: Dict[str, Any]) -> tuple[tuple[str, str], tuple[str, str]]:
        ids = item.get("ids") if isinstance(item.get("ids"), (list, tuple)) and len(item["ids"]) >= 2 else None
        a_k = str(ids[0]) if ids else str(item.get("a") or item.get("aId") or "")
        b_k = str(ids[1]) if ids else str(item.get("b") or item.get("bId") or "")
        a_own = str(item.get("aId") or a_k.split("#", 1)[0])
        b_own = str(item.get("bId") or b_k.split("#", 1)[0])
        exact = (a_k, b_k) if a_k <= b_k else (b_k, a_k)
        owner = (a_own, b_own) if a_own <= b_own else (b_own, a_own)
        return exact, owner

    for item in list(geo_overlaps or []) + list(raw_overlaps or []):
        if not isinstance(item, dict):
            continue
        exact_k, owner_k = _keys(item)
        if exact_k in seen_exact:
            continue
        ix, iy = float(item.get("x", 0.0)), float(item.get("y", 0.0))
        iw, ih = float(item.get("w", 0.0)), float(item.get("h", 0.0))
        dup_box = any(
            ok == owner_k and abs(ix - sx) <= 4.0 and abs(iy - sy) <= 4.0 and abs(iw - sw) <= 4.0 and abs(ih - sh) <= 4.0
            for ok, sx, sy, sw, sh in seen_boxes
        )
        if dup_box:
            continue
        seen_exact.add(exact_k)
        seen_boxes.append((owner_k, ix, iy, iw, ih))
        merged.append(item)
    return merged


def render_live_figure(
    server_url: str,
    store: Any,
    fig_id: str,
    *,
    out_png: Optional[pathlib.Path] = None,
    compare_ref: Optional[pathlib.Path] = None,
    compare_out: Optional[pathlib.Path] = None,
    compare_crop: Optional[Any] = None,
    compare_regions: Optional[Any] = None,
    auto_panels: bool = True,
    crop_config_path: Optional[pathlib.Path] = None,
    scale: float = 2.0,
    venue_spec: str = "",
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
        with _RENDER_SEMAPHORE:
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
                            const textLineHits = [];
                            const textBorderHits = [];
                            const rawSvgTextOverlaps = [];
                            const rawSvgPathHits = [];
                            const stickFigureWarnings = [];
                            const placeholderDotWarnings = [];
                            const borderedContainers = [];
                            const fontSizesPx = [];
                            const lineWidthsPx = [];
                            const svgEl = document.getElementById("mainSvg");
                            if (svgEl) {
                                const rctm = svgEl.getCTM();
                                const mapBox = (el) => {
                                    const b0 = el.getBBox();
                                    const ctm = el.getCTM();
                                    if (!b0 || !ctm || !rctm) return b0;
                                    const m = rctm.inverse().multiply(ctm);
                                    const pt = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
                                    const ps = [pt(b0.x, b0.y), pt(b0.x + b0.width, b0.y), pt(b0.x, b0.y + b0.height), pt(b0.x + b0.width, b0.y + b0.height)];
                                    const xs = ps.map(p => p.x), ys = ps.map(p => p.y);
                                    return { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
                                };
                                for (const tEl of Array.from(svgEl.querySelectorAll("#contentLayer text"))) {
                                    const gOwn = tEl.closest("[data-bid]");
                                    if (gOwn?.getAttribute("data-hidden") === "1") continue;
                                    if (!(tEl.textContent || "").trim()) continue;
                                    const rawFs = parseFloat(tEl.getAttribute("font-size") || getComputedStyle(tEl).fontSize || "0");
                                    const ctm = tEl.getCTM();
                                    let scaleF = 1.0;
                                    if (ctm && rctm) {
                                        const m = rctm.inverse().multiply(ctm);
                                        scaleF = Math.hypot(m.a, m.b) || 1.0;
                                    }
                                    if (rawFs > 0 && Number.isFinite(rawFs * scaleF)) fontSizesPx.push(Number((rawFs * scaleF).toFixed(2)));
                                }
                                for (const sEl of Array.from(svgEl.querySelectorAll("#contentLayer rect, #contentLayer path, #contentLayer line, #contentLayer polyline, #contentLayer polygon, #contentLayer circle, #contentLayer ellipse"))) {
                                    if (sEl.getAttribute("data-hit-pad") === "1") continue;
                                    const gOwn = sEl.closest("[data-bid]");
                                    if (gOwn?.getAttribute("data-hidden") === "1") continue;
                                    const st = (sEl.getAttribute("stroke") || getComputedStyle(sEl).stroke || "").toLowerCase();
                                    if (!st || st === "none" || st === "transparent") continue;
                                    const sw = parseFloat(sEl.getAttribute("stroke-width") || getComputedStyle(sEl).strokeWidth || "0");
                                    if (sw > 0 && Number.isFinite(sw)) lineWidthsPx.push(Number(sw.toFixed(2)));
                                    const tag = sEl.tagName.toLowerCase();
                                    const isContainer = (tag === "rect" || tag === "polygon") && !gOwn?.classList.contains("kind-connector") && !gOwn?.classList.contains("kind-text");
                                    if (isContainer && sw > 0) {
                                        try {
                                            const mb = mapBox(sEl);
                                            if (mb && mb.width >= 24 && mb.height >= 24) {
                                                borderedContainers.push({ id: gOwn?.getAttribute("data-bid") || "", x: Number(mb.x.toFixed(1)), y: Number(mb.y.toFixed(1)), w: Number(mb.width.toFixed(1)), h: Number(mb.height.toFixed(1)) });
                                            }
                                        } catch (e) {}
                                    }
                                }
                                const textEls = Array.from(svgEl.querySelectorAll("#contentLayer g.kind-text, #contentLayer g.kind-formula"));
                                const texts = [];
                                for (const g of textEls) {
                                    if (g.getAttribute("data-hidden") === "1") continue;
                                    const bid = g.getAttribute("data-bid") || "";
                                    const hasBg = Boolean(g.querySelector("rect:not([data-hit-pad='1'])") || g.querySelector("text[data-halo='true']") || g.querySelector("text[paint-order^='stroke']"));
                                    const tNode = g.querySelector("text") || g;
                                    try {
                                        const b = mapBox(tNode);
                                        if (b && b.width > 2 && b.height > 2) texts.push({ bid, hasBg, b, txt: (tNode.textContent || "").trim().slice(0, 20) });
                                    } catch (e) {}
                                }
                                // True raw_svg internal <text> + cross-layer text overlap detection
                                const allTextNodes = [];
                                for (const g of Array.from(svgEl.querySelectorAll("#contentLayer g.svg-atom"))) {
                                    if (g.getAttribute("data-hidden") === "1") continue;
                                    const bid = g.getAttribute("data-bid") || "";
                                    const isMicroplot = g.classList.contains("kind-microplot");
                                    const isTopText = g.classList.contains("kind-text") || g.classList.contains("kind-formula");
                                    const isRawSvg = bid.startsWith("add_vec_") || (!isTopText && !isMicroplot && !g.classList.contains("kind-connector"));
                                    const tNodes = Array.from(g.querySelectorAll("text"));
                                    if (isTopText && !tNodes.length) {
                                        try {
                                            const fb = mapBox(g);
                                            if (fb && fb.width > 2 && fb.height > 2) allTextNodes.push({ bid, key: bid, isRawSvg: false, isMicroplot: false, isTopText: true, b: fb, txt: (g.getAttribute("data-label") || "formula").slice(0, 24) });
                                        } catch (e) {}
                                    }
                                    tNodes.forEach((tEl, ti) => {
                                        const cs = getComputedStyle(tEl);
                                        if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity || "1") < 0.02) return;
                                        const txt = (tEl.textContent || "").trim();
                                        if (!txt) return;
                                        try {
                                            const tb = mapBox(tEl);
                                            if (tb && tb.width > 1.5 && tb.height > 1.5) {
                                                allTextNodes.push({ bid, key: isTopText ? bid : `${bid}#t${ti}`, isRawSvg, isMicroplot, isTopText, b: tb, txt: txt.slice(0, 24) });
                                            }
                                        } catch (e) {}
                                    });
                                }
                                for (let i = 0; i < allTextNodes.length; i++) {
                                    const a = allTextNodes[i];
                                    for (let j = i + 1; j < allTextNodes.length; j++) {
                                        const b = allTextNodes[j];
                                        if ((a.isMicroplot && b.isMicroplot) || (a.isTopText && b.isTopText)) continue;
                                        if (!(a.isRawSvg || b.isRawSvg || (a.isTopText && b.isMicroplot) || (a.isMicroplot && b.isTopText))) continue;
                                        if (a.bid === b.bid && a.txt === b.txt && Math.abs(a.b.x - b.b.x) < 3 && Math.abs(a.b.y - b.b.y) < 3) continue;
                                        const ox = Math.min(a.b.x + a.b.width, b.b.x + b.b.width) - Math.max(a.b.x, b.b.x);
                                        const oy = Math.min(a.b.y + a.b.height, b.b.y + b.b.height) - Math.max(a.b.y, b.b.y);
                                        if (ox > 2.5 && oy > 2.5) {
                                            rawSvgTextOverlaps.push({
                                                a: a.key, b: b.key, aId: a.bid, bId: b.bid, textA: a.txt, textB: b.txt,
                                                kind: (a.isRawSvg || b.isRawSvg) ? "raw_svg_text_overlap" : "chart_text_overlap",
                                                x: Number(Math.max(a.b.x, b.b.x).toFixed(1)), y: Number(Math.max(a.b.y, b.b.y).toFixed(1)),
                                                w: Number(ox.toFixed(1)), h: Number(oy.toFixed(1)),
                                            });
                                        }
                                    }
                                }
                                // Top-level bare text + raw_svg internal <text> colliding with raw_svg stroked paths/shapes
                                const topBareTexts = texts.filter((t) => !t.hasBg);
                                const rawPathHitSeen = new Set();
                                for (const g of Array.from(svgEl.querySelectorAll("#contentLayer g.svg-atom"))) {
                                    const vid = g.getAttribute("data-bid") || "";
                                    if (!vid.startsWith("add_vec_") || g.getAttribute("data-hidden") === "1") continue;
                                    let gb = null;
                                    try { gb = mapBox(g); } catch (e) {}
                                    const topCands = gb ? topBareTexts.filter((t) => !(gb.x + gb.width < t.b.x - 2 || gb.x > t.b.x + t.b.width + 2 || gb.y + gb.height < t.b.y - 2 || gb.y > t.b.y + t.b.height + 2)) : topBareTexts;
                                    const internalCands = [];
                                    Array.from(g.querySelectorAll("text")).forEach((tEl, ti) => {
                                        const csT = getComputedStyle(tEl);
                                        if (csT.display === "none" || csT.visibility === "hidden" || parseFloat(csT.opacity || "1") < 0.02) return;
                                        if (tEl.getAttribute("data-halo") === "true" || (tEl.getAttribute("paint-order") || "").startsWith("stroke")) return;
                                        const txt = (tEl.textContent || "").trim();
                                        if (!txt) return;
                                        try {
                                            const tb = mapBox(tEl);
                                            if (tb && tb.width > 1.5 && tb.height > 1.5) internalCands.push({ bid: `${vid}#t${ti}`, b: tb, txt: txt.slice(0, 24), isInternal: true });
                                        } catch (e) {}
                                    });
                                    const candTexts = topCands.concat(internalCands);
                                    if (!candTexts.length) continue;
                                    for (const sEl of Array.from(g.querySelectorAll("path, line, polyline, polygon, rect, circle, ellipse"))) {
                                        if (sEl.getAttribute("data-hit-pad") === "1") continue;
                                        const cs = getComputedStyle(sEl);
                                        const st = (sEl.getAttribute("stroke") || cs.stroke || "").toLowerCase();
                                        const sw = parseFloat(sEl.getAttribute("stroke-width") || cs.strokeWidth || "0");
                                        const sop = parseFloat(sEl.getAttribute("stroke-opacity") || cs.strokeOpacity || "1");
                                        if (!st || st === "none" || st === "transparent" || !(sw > 0) || sop < 0.05) continue;
                                        let len = 0;
                                        try { len = sEl.getTotalLength(); } catch (e) { len = 0; }
                                        if (len < 6) continue;
                                        let sb = null;
                                        try { sb = mapBox(sEl); } catch (e) {}
                                        const ctm = sEl.getCTM();
                                        if (!sb || !ctm || !rctm) continue;
                                        const m = rctm.inverse().multiply(ctm);
                                        const tag = sEl.tagName.toLowerCase();
                                        const steps = Math.max(12, Math.min(72, Math.ceil((len * (Math.hypot(m.a, m.b) || 1)) / 6)));
                                        for (const t of candTexts) {
                                            const pk = `${t.bid}|${vid}`;
                                            if (rawPathHitSeen.has(pk)) continue;
                                            if (sb.x + sb.width < t.b.x || sb.x > t.b.x + t.b.width || sb.y + sb.height < t.b.y || sb.y > t.b.y + t.b.height) continue;
                                            if ((tag === "rect" || tag === "polygon") && t.b.x >= sb.x + 1.5 && t.b.x + t.b.width <= sb.x + sb.width - 1.5 && t.b.y >= sb.y + 1.5 && t.b.y + t.b.height <= sb.y + sb.height - 1.5) continue;
                                            for (let k = 0; k <= steps; k++) {
                                                const lp = sEl.getPointAtLength((len * k) / steps);
                                                const wx = m.a * lp.x + m.c * lp.y + m.e, wy = m.b * lp.x + m.d * lp.y + m.f;
                                                if (wx > t.b.x + 1 && wx < t.b.x + t.b.width - 1 && wy > t.b.y + 1 && wy < t.b.y + t.b.height - 1) {
                                                    rawPathHitSeen.add(pk);
                                                    rawSvgPathHits.push({ textId: t.bid, text: t.txt, connId: vid, rawSvgId: vid, shapeTag: tag, kind: t.isInternal ? "raw_svg_internal_path_hit" : "raw_svg_path_hit" });
                                                    break;
                                                }
                                            }
                                        }
                                    }
                                }
                                const connPaths = Array.from(svgEl.querySelectorAll("#contentLayer g.kind-connector path:not([data-hit-pad='1']), #contentLayer g.kind-connector line:not([data-hit-pad='1'])"));
                                for (const p of connPaths) {
                                    const gConn = p.closest("[data-bid]");
                                    if (gConn?.getAttribute("data-hidden") === "1") continue;
                                    const cid = gConn?.getAttribute("data-bid") || "";
                                    let len = 0;
                                    try { len = p.getTotalLength(); } catch (e) { len = 0; }
                                    if (len < 8) continue;
                                    for (const t of texts) {
                                        if (t.hasBg) continue;
                                        for (let k = 2; k <= 12; k++) {
                                            const pt = p.getPointAtLength((len * k) / 14);
                                            if (pt.x > t.b.x + 1 && pt.x < t.b.x + t.b.width - 1 && pt.y > t.b.y + 1 && pt.y < t.b.y + t.b.height - 1) {
                                                textLineHits.push({ textId: t.bid, text: t.txt, connId: cid });
                                                break;
                                            }
                                        }
                                    }
                                }
                                const rects = Array.from(svgEl.querySelectorAll("#contentLayer g.kind-plate rect, #contentLayer g.kind-module rect"));
                                for (const r of rects) {
                                    const st = (r.getAttribute("stroke") || "").toLowerCase();
                                    if (!st || st === "none" || st === "transparent") continue;
                                    const gOwn = r.closest("[data-bid]");
                                    if (gOwn?.getAttribute("data-hidden") === "1") continue;
                                    const sid = gOwn?.getAttribute("data-bid") || "";
                                    let rb = null;
                                    try { rb = mapBox(r); } catch (e) {}
                                    if (!rb || rb.width < 12 || rb.height < 12) continue;
                                    for (const t of texts) {
                                        const tb = t.b;
                                        const inside = tb.x >= rb.x + 2 && tb.x + tb.width <= rb.x + rb.width - 2 && tb.y >= rb.y + 2 && tb.y + tb.height <= rb.y + rb.height - 2;
                                        const outside = tb.x + tb.width <= rb.x - 1 || tb.x >= rb.x + rb.width + 1 || tb.y + tb.height <= rb.y - 1 || tb.y >= rb.y + rb.height + 1;
                                        if (!inside && !outside && !t.hasBg) {
                                            const ox = Math.min(tb.x + tb.width, rb.x + rb.width) - Math.max(tb.x, rb.x);
                                            const oy = Math.min(tb.y + tb.height, rb.y + rb.height) - Math.max(tb.y, rb.y);
                                            if (ox > 3 && oy > 3 && (tb.x < rb.x - 1 || tb.x + tb.width > rb.x + rb.width + 1 || tb.y < rb.y - 1 || tb.y + tb.height > rb.y + rb.height + 1)) {
                                                textBorderHits.push({ textId: t.bid, text: t.txt, shapeId: sid });
                                            }
                                        }
                                    }
                                }
                                // Automated anti-stick-figure & dot-spam microscopy placeholder audit
                                const vecGroups = Array.from(svgEl.querySelectorAll("#contentLayer g.svg-atom"));
                                for (const g of vecGroups) {
                                    const bid = g.getAttribute("data-bid") || "";
                                    if (!bid.startsWith("add_vec_")) continue;
                                    const circles = Array.from(g.querySelectorAll("circle, ellipse"));
                                    const lines = Array.from(g.querySelectorAll("line"));
                                    const paths = Array.from(g.querySelectorAll("path"));
                                    const polys = Array.from(g.querySelectorAll("polygon, rect"));
                                    // Detect crude dot-spam pretending to be microscopy/histology photo (exclude 3D molecular ball-and-stick or compact <90px diffusion clouds)
                                    const hasRadGrad = Boolean(g.querySelector("radialGradient"));
                                    let smallCloud = false;
                                    try { const gb0 = g.getBBox(); smallCloud = Boolean(gb0 && gb0.width < 92 && gb0.height < 92); } catch (e) {}
                                    let collinearLegend = false;
                                    let regularBubbleGrid = false;
                                    if (circles.length >= 28) {
                                        const pts = circles.map((c) => ({
                                            cx: parseFloat(c.getAttribute("cx") || "NaN"),
                                            cy: parseFloat(c.getAttribute("cy") || "NaN"),
                                        })).filter((p) => Number.isFinite(p.cx) && Number.isFinite(p.cy));
                                        const cxs = pts.map((p) => p.cx);
                                        if (cxs.length >= 28 && (Math.max(...cxs) - Math.min(...cxs)) <= 3.0) collinearLegend = true;
                                        if (!collinearLegend && pts.length >= 28) {
                                            const cluster1D = (vals, tol = 2.5) => {
                                                const sorted = [...vals].sort((a, b) => a - b);
                                                const centers = [];
                                                for (const v of sorted) {
                                                    if (!centers.length || Math.abs(v - centers[centers.length - 1]) > tol) centers.push(v);
                                                }
                                                return centers;
                                            };
                                            const ux = cluster1D(pts.map((p) => p.cx), 2.5);
                                            const uy = cluster1D(pts.map((p) => p.cy), 2.5);
                                            if (ux.length >= 2 && uy.length >= 2 && ux.length <= 32 && uy.length <= 32) {
                                                const cap = ux.length * uy.length;
                                                const fillRatio = pts.length / Math.max(1, cap);
                                                const spacingOk = (arr) => {
                                                    if (arr.length <= 2) return true;
                                                    const ds = [];
                                                    for (let i = 1; i < arr.length; i++) ds.push(arr[i] - arr[i - 1]);
                                                    const mean = ds.reduce((a, b) => a + b, 0) / ds.length;
                                                    if (mean <= 1e-3) return false;
                                                    const sd = Math.sqrt(ds.reduce((a, d) => a + (d - mean) ** 2, 0) / ds.length);
                                                    return (sd / mean) <= 0.35;
                                                };
                                                if (fillRatio >= 0.45 && pts.length <= cap * 1.15 && spacingOk(ux) && spacingOk(uy)) {
                                                    regularBubbleGrid = true;
                                                }
                                            }
                                        }
                                    }
                                    if (circles.length >= 28 && polys.length <= 2 && paths.length <= 3 && lines.length < 6 && !hasRadGrad && !smallCloud && !collinearLegend && !regularBubbleGrid) {
                                        placeholderDotWarnings.push({ id: bid, circleCount: circles.length, hint: "High-count raw SVG circle spam; replace with real open-licensed photo via search --mode asset --kind photo." });
                                    }
                                    // Detect stick-figure human (tiny head circle + >=4 bare stroke lines, zero filled body polygons/paths)
                                    const smallHeads = circles.filter((c) => {
                                        const r = parseFloat(c.getAttribute("r") || c.getAttribute("rx") || "99");
                                        return r > 0.5 && r <= 7.5;
                                    });
                                    const filledPaths = paths.filter((p) => {
                                        const f = (p.getAttribute("fill") || "none").toLowerCase();
                                        return f && f !== "none" && f !== "transparent";
                                    }).length;
                                    const openLines = lines.length + (paths.length - filledPaths);
                                    if (smallHeads.length >= 1 && smallHeads.length <= 4 && openLines >= 4 && openLines <= 18 && polys.length === 0 && filledPaths === 0) {
                                        try {
                                            const gb = g.getBBox();
                                            if (gb && gb.width <= 120 && gb.height <= 120 && gb.height >= gb.width * 0.7) {
                                                stickFigureWarnings.push({ id: bid, heads: smallHeads.length, strokes: openLines, hint: "Stick-figure detected; replace with built-in specimen (sp_dc_elderly_cohort) or real photo." });
                                            }
                                        } catch (e) {}
                                    }
                                }
                            }
                            return {
                                svgText, geo, textLineHits, textBorderHits, rawSvgTextOverlaps, rawSvgPathHits,
                                stickFigureWarnings, placeholderDotWarnings,
                                structuralRaw: { borderedContainers, fontSizesPx, lineWidthsPx },
                            };
                        }"""
                    )
                    svg_text = str(meta.get("svgText") or "")
                    geo = meta.get("geo") or {}
                    text_line_hits = list(meta.get("textLineHits") or [])
                    text_border_hits = meta.get("textBorderHits") or []
                    raw_svg_text_overlaps = list(meta.get("rawSvgTextOverlaps") or [])
                    raw_svg_path_hits = list(meta.get("rawSvgPathHits") or [])
                    stick_warnings = meta.get("stickFigureWarnings") or []
                    dot_warnings = meta.get("placeholderDotWarnings") or []
                    structural_raw = meta.get("structuralRaw") or {}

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

        # Sync real Chromium DOM bounding boxes into scene.json geometry under store lock
        bbox_map = geo.get("bboxMap") or {}
        if isinstance(bbox_map, dict) and bbox_map:
            with store._lock:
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

        overlaps = _dedupe_overlaps(geo.get("overlapPairs") or [], raw_svg_text_overlaps)
        text_line_hits = text_line_hits + raw_svg_path_hits
        raw_svg_collisions = raw_svg_text_overlaps + raw_svg_path_hits
        oob_count = 0
        for b in bbox_map.values():
            if not isinstance(b, dict):
                continue
            bx, by = float(b.get("x", 0)), float(b.get("y", 0))
            bw, bh = float(b.get("width", 0)), float(b.get("height", 0))
            if bx < -4 or by < -4 or bx + bw > vw + 4 or by + bh > vh + 4:
                oob_count += 1

        gate_cfg = load_gate_config()
        sc_for_audit = store.get_scene(fig_id)
        sc_meta_read = sc_for_audit.get("meta") if isinstance(sc_for_audit.get("meta"), dict) else {}
        injected_profile = str(sc_meta_read.get("styleProfileInjected") or "")
        eff_venue = str(venue_spec or sc_meta_read.get("venueSpec") or "").strip()
        structural_audit = compute_structural_audit(
            structural_raw, vw, vh, gate_cfg=gate_cfg, style_profile=injected_profile, venue_spec=eff_venue,
        )
        crop_cal = resolve_compare_crop(compare_ref, compare_crop, fig_key=fig_id, config_path=crop_config_path) if compare_ref else {"crop": None, "source": "no_compare", "fixed": True, "label": "无参考图"}
        eff_crop = crop_cal.get("crop")
        is_wm_ref = is_watermarked_reference(compare_ref, fig_key=fig_id, config_path=crop_config_path) if compare_ref else False

        regions = parse_regions_arg(compare_regions, vw, vh)
        if not regions and auto_panels:
            sc_now = sc_for_audit
            for it in sc_now.get("addedItems") or []:
                if not isinstance(it, dict) or it.get("hidden"):
                    continue
                if it.get("isPanelContainer") or str(it.get("id") or "").startswith("add_panel_box_"):
                    regions.append({
                        "name": str(it.get("panelKey") or it.get("label") or it.get("id")),
                        "bbox": [int(round(float(it.get("x", 0)))), int(round(float(it.get("y", 0)))), max(8, int(round(float(it.get("w", 80))))), max(8, int(round(float(it.get("h", 80)))))],
                    })

        cmp_path_str = ""
        diff_diag: Dict[str, Any] = {}
        has_live_compare = bool(compare_ref and compare_ref.exists())
        if has_live_compare:
            cmp_target = compare_out or (preview_dir / f"{safe}_compare.png")
            if _make_side_by_side(compare_ref, png_bytes, cmp_target, compare_crop=eff_crop):
                cmp_path_str = str(cmp_target)
            diff_target = cmp_target.with_name(cmp_target.stem.replace("_compare", "") + "_diff.png")
            diff_diag = _make_diff_diagnostics(
                compare_ref, png_bytes, diff_target, vw, vh,
                compare_crop=eff_crop, compare_regions=regions or None, gate_cfg=gate_cfg,
                watermarked_ref=is_wm_ref,
            )

        last_render_summary = {
            "renderedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "width": vw,
            "height": vh,
            "elementCount": len(bbox_map),
            "overlapCount": len(overlaps),
            "textLineHitCount": len(text_line_hits),
            "textCrossingLineCount": len(text_line_hits),
            "rawSvgCollisionCount": len(raw_svg_collisions),
            "textBorderHitCount": len(text_border_hits),
            "stickFigureCount": len(stick_warnings),
            "placeholderDotCount": len(dot_warnings),
            "oobCount": oob_count,
            "cropCalibration": crop_cal,
            "structuralAudit": structural_audit,
            "mae": diff_diag.get("mae"),
            "grayCorr": diff_diag.get("grayCorr"),
            "colorHistCorr": diff_diag.get("colorHistCorr"),
            "textureRatio": diff_diag.get("textureRatio"),
            "watermarkDetected": diff_diag.get("watermarkDetected"),
            "watermarkVeilRatio": diff_diag.get("watermarkVeilRatio"),
            "wmRobustGrayCorr": diff_diag.get("wmRobustGrayCorr"),
            "wmRobustEdgeCorr": diff_diag.get("wmRobustEdgeCorr"),
            "wmRobustTextureRatio": diff_diag.get("wmRobustTextureRatio"),
            "visualFidelityWarnings": diff_diag.get("visualFidelityWarnings") or [],
            "visualSoftWarnings": diff_diag.get("visualSoftWarnings") or [],
            "panelMetrics": diff_diag.get("panelMetrics") or [],
            "localPanelWarnings": diff_diag.get("localPanelWarnings") or [],
            "localPanelSoftWarnings": diff_diag.get("localPanelSoftWarnings") or [],
        }
        gate_eval = evaluate_acceptance_gate(
            last_render_summary,
            gate_cfg=gate_cfg,
            enforcement_override=effective_gate_enforcement(builtin=has_live_compare),
        )
        last_render_summary["gateEvaluation"] = gate_eval

        with store._lock:
            sc_m = store.get_scene(fig_id)
            meta_obj = sc_m.setdefault("meta", {})
            prov = normalize_provenance(meta_obj.get("provenance"))
            meta_obj["provenance"] = prov
            meta_obj["lastRender"] = last_render_summary
            store.save_scene(fig_id, sc_m, bump_version=False)

        result = {
            "ok": True,
            "figId": fig_id,
            "width": vw,
            "height": vh,
            "pngPath": str(png_path),
            "svgPath": str(svg_path),
            "comparePath": cmp_path_str,
            "compareCrop": eff_crop,
            "cropCalibration": crop_cal,
            "structuralAudit": structural_audit,
            "provenance": prov,
            **diff_diag,
            "elementCount": len(bbox_map),
            "overlapCount": len(overlaps),
            "overlaps": overlaps[:12],
            "textLineHitCount": len(text_line_hits),
            "textCrossingLineCount": len(text_line_hits),
            "textLineHits": text_line_hits[:10],
            "rawSvgCollisionCount": len(raw_svg_collisions),
            "rawSvgCollisions": raw_svg_collisions[:12],
            "textBorderHitCount": len(text_border_hits),
            "textBorderHits": text_border_hits[:10],
            "stickFigureCount": len(stick_warnings),
            "stickFigureWarnings": stick_warnings[:8],
            "placeholderDotCount": len(dot_warnings),
            "placeholderDotWarnings": dot_warnings[:8],
            "oobCount": oob_count,
            "gateEvaluation": gate_eval,
        }
        return result
    except Exception as exc:  # noqa: BLE001 - catches Playwright TimeoutError and OS/render faults cleanly
        LOGGER.error("Live canvas render failed (%s): %s", fig_id, exc)
        return {"ok": False, "code": "ERR_RENDER_FAILED", "error": str(exc)}
