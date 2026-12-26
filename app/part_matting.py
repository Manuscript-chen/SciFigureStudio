"""Physical white-background alpha matting & local reference detail magnifier.

Provides:
1. `matte_white_background`: Studio white-background matting with interior white
   highlight protection (border-seeded connected component + hysteresis silhouette
   closure), nearest-core foreground white-spill decontamination, soft natural
   drop-shadow preservation or clean shadow removal, tight cropping, and
   mid-slate halo quality auditing.
2. `audit_matting_quality`: Quantitative edge halo, smoothness, and coverage audit.
3. `crop_reference_image`: High-resolution local region magnifier & overlapping
   grid slicer (`2x2`, `3x2`, `2x3`, ...) with numbered overview contact sheet.
"""
from __future__ import annotations

import io
import logging
import pathlib
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

LOGGER = logging.getLogger("scifigure.part_matting")

VALID_SHADOW_MODES = ("preserve_soft", "remove")
_SLATE_CARD_RGB = np.array([100.0, 116.0, 139.0], dtype=np.float32)  # #64748B
_SHADOW_TONE_RGB = np.array([42.0, 52.0, 68.0], dtype=np.float32)
_GRID_RE = re.compile(r"^\s*(\d+)\s*[xX×,]\s*(\d+)\s*$")
_BOX_PALETTE: Tuple[Tuple[int, int, int], ...] = (
    (37, 99, 235),    # cobalt blue
    (220, 38, 38),    # crimson
    (5, 150, 105),    # emerald
    (217, 119, 6),    # amber
    (124, 58, 237),   # violet
    (8, 145, 178),    # cyan
    (190, 24, 93),    # magenta
    (79, 70, 229),    # indigo
    (22, 163, 74),    # green
)


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    """Hermite smoothstep supporting both ascending and descending edge bounds."""
    if edge1 >= edge0:
        t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    else:
        t = np.clip((edge0 - x) / max(edge0 - edge1, 1e-6), 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def _load_rgba_image(in_path_or_bytes: Any) -> Image.Image:
    """Load an image from a path, bytes buffer, or PIL Image into RGBA mode."""
    if isinstance(in_path_or_bytes, Image.Image):
        return in_path_or_bytes.convert("RGBA")
    if isinstance(in_path_or_bytes, (bytes, bytearray, memoryview)):
        return Image.open(io.BytesIO(bytes(in_path_or_bytes))).convert("RGBA")
    path = pathlib.Path(in_path_or_bytes)
    if not path.exists():
        raise FileNotFoundError(f"Input image not found: {path}")
    with Image.open(path) as img:
        return img.convert("RGBA")


def _extract_solid_core(
    rgb: np.ndarray,
    lum: np.ndarray,
    chroma: np.ndarray,
    ext_bg: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """Identify opaque foreground core while sealing bright white/silver silhouettes.

    Returns `(solid_core, edge_g)` where `solid_core` is guaranteed hole-free so
    interior white highlights (padlocks, pillboxes, glass speculars) stay alpha=255.
    """
    h, w = lum.shape
    gl = np.hypot(
        cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3),
        cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3),
    )
    g_rgb = np.sqrt(
        cv2.Sobel(rgb, cv2.CV_32F, 1, 0, ksize=3) ** 2
        + cv2.Sobel(rgb, cv2.CV_32F, 0, 1, ksize=3) ** 2
    ).max(axis=2)
    edge_g = np.maximum(gl, g_rgb)
    # 3x3 max captures sharp step edges whose Sobel peak sits 1px onto the white side.
    edge_g3 = ndi.maximum_filter(edge_g, size=3)
    lum_min5 = ndi.minimum_filter(lum, size=5)

    # High-confidence object rim seeds ignore smooth studio drop shadows & pre-keyed cuts.
    edge_high = (edge_g3 >= 44.0) & (lum_min5 <= 243.5) & (~ext_bg)
    edge_low = (
        ((edge_g3 >= 34.0) & (lum_min5 <= 243.5))
        | ((edge_g3 >= 28.0) & (lum_min5 <= 238.0))
    ) & (~ext_bg)

    edge_low_link = ndi.binary_dilation(edge_low, iterations=1)
    lbl_e, n_e = ndi.label(edge_low_link, structure=np.ones((3, 3), dtype=int))
    if n_e > 0:
        has_high = ndi.maximum(
            edge_high.astype(np.uint8), lbl_e, index=np.arange(1, n_e + 1)
        ) > 0
        keep_ids = np.zeros(n_e + 1, dtype=bool)
        keep_ids[1:] = has_high
        crisp_edge = edge_low & keep_ids[lbl_e]
    else:
        crisp_edge = np.zeros((h, w), dtype=bool)

    pigment_or_dark = (
        (chroma > 28.0) | (lum < 172.0) | ((chroma > 18.0) & (lum < 210.0))
    ) & (~ext_bg)
    barrier = pigment_or_dark | crisp_edge

    # Close narrow bright specular gaps along rims so enclosed bright faces seal cleanly.
    struct11 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    barrier_closed = cv2.morphologyEx(
        barrier.astype(np.uint8), cv2.MORPH_CLOSE, struct11
    ).astype(bool)
    filled = ndi.binary_fill_holes(barrier_closed)

    strict_interior = filled & (~barrier_closed)
    solid_core = (
        barrier | (ndi.binary_dilation(strict_interior, iterations=5) & filled)
    ) & (~ext_bg)

    # Drop 1px floating hairline noise along old naive shadow cutouts.
    eroded1 = ndi.binary_erosion(solid_core, iterations=1)
    lbl_s, n_s = ndi.label(solid_core)
    if n_s > 0:
        sizes = np.bincount(lbl_s.ravel())
        has_body = ndi.maximum(
            pigment_or_dark.astype(np.uint8), lbl_s, index=np.arange(1, n_s + 1)
        ) > 0
        eroded_area = ndi.sum(
            eroded1.astype(np.int32), lbl_s, index=np.arange(1, n_s + 1)
        )
        keep_s = np.zeros(n_s + 1, dtype=bool)
        keep_s[1:] = (sizes[1:] >= 24) & (has_body | (eroded_area >= 25))
        solid_core = keep_s[lbl_s]

    # Trim 1px hanging near-white shadow spurs without affecting body or enclosed interior.
    spur_cand = (
        solid_core
        & (~strict_interior)
        & (~pigment_or_dark)
        & (lum > 234.0)
        & (chroma <= 12.0)
    )
    if spur_cand.any():
        core_thick = ndi.binary_opening(solid_core, structure=np.ones((3, 3), dtype=bool))
        hanging_scratch = spur_cand & (~ndi.binary_dilation(core_thick, iterations=1))
        solid_core = solid_core & (~hanging_scratch)

    solid_core = ndi.binary_fill_holes(solid_core)
    return solid_core, edge_g


def audit_matting_quality(rgba_arr: Union[np.ndarray, Image.Image]) -> Dict[str, Any]:
    """Audit matted RGBA quality by compositing on mid-slate #64748B and checking alpha."""
    if isinstance(rgba_arr, Image.Image):
        arr = np.asarray(rgba_arr.convert("RGBA"), dtype=np.float32)
    else:
        arr = np.asarray(rgba_arr, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise ValueError(f"Expected HxWx4 RGBA array, got shape {arr.shape}")

    rgb = arr[..., :3]
    alpha_u8 = arr[..., 3]
    alpha_norm = alpha_u8 / 255.0

    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    chroma = rgb.max(axis=2) - rgb.min(axis=2)

    semi = (alpha_u8 > 15.0) & (alpha_u8 < 235.0)
    semi_count = int(semi.sum())
    if semi_count > 0:
        white_fringe = semi & (lum > 235.0) & (chroma < 18.0)
        white_fringe_ratio = float(white_fringe.sum()) / float(semi_count)
    else:
        white_fringe_ratio = 0.0

    # Composite onto mid-slate #64748B to measure visible milky halo brighten-out.
    comp_slate = rgb * alpha_norm[..., None] + _SLATE_CARD_RGB.reshape(1, 1, 3) * (
        1.0 - alpha_norm[..., None]
    )
    comp_lum = (
        0.299 * comp_slate[..., 0]
        + 0.587 * comp_slate[..., 1]
        + 0.114 * comp_slate[..., 2]
    )
    comp_chroma = comp_slate.max(axis=2) - comp_slate.min(axis=2)
    if semi_count > 0:
        slate_halo = semi & (comp_lum > 168.0) & (comp_chroma < 18.0)
        slate_halo_ratio = float(slate_halo.sum()) / float(semi_count)
    else:
        slate_halo_ratio = 0.0

    # Edge smoothness: 1 - normalized high-frequency alpha staircase residual on edge band.
    fg_loose = alpha_u8 > 15.0
    fg_tight = alpha_u8 >= 235.0
    edge_band = ndi.binary_dilation(fg_loose, iterations=2) & (
        ~ndi.binary_erosion(fg_tight, iterations=2)
    )
    if edge_band.any():
        alpha_blur = cv2.GaussianBlur(alpha_norm.astype(np.float32), (0, 0), 1.15)
        hf_resid = np.abs(alpha_norm - alpha_blur)
        staircase_norm = float(np.clip(hf_resid[edge_band].mean() / 0.22, 0.0, 1.0))
        edge_smoothness = 1.0 - staircase_norm
    else:
        edge_smoothness = 1.0

    alpha_coverage = float((alpha_u8 > 3.0).mean())
    return {
        "whiteFringeRatio": round(white_fringe_ratio, 4),
        "slateHaloRatio": round(slate_halo_ratio, 4),
        "edgeSmoothness": round(edge_smoothness, 4),
        "semiTransPixels": semi_count,
        "alphaCoverage": round(alpha_coverage, 4),
    }


def matte_white_background(
    in_path_or_bytes: Any,
    out_path: Optional[Union[str, pathlib.Path]] = None,
    *,
    shadow_mode: str = "preserve_soft",
    feather: float = 1.0,
    trim: bool = True,
    pad: int = 4,
    bg_threshold: int = 246,
    recomposite_white: bool = True,
) -> Dict[str, Any]:
    """Physically matte a studio white-background RGB or pre-keyed RGBA part image."""
    mode = str(shadow_mode or "preserve_soft").strip().lower()
    if mode not in VALID_SHADOW_MODES:
        return {
            "ok": False,
            "error": f"Invalid shadow_mode '{shadow_mode}'; expected one of {VALID_SHADOW_MODES}.",
        }

    try:
        im_rgba = _load_rgba_image(in_path_or_bytes)
    except Exception as exc:
        LOGGER.debug("matte_white_background failed to load image: %s", exc)
        return {"ok": False, "error": f"Failed to load input image: {exc}"}

    arr = np.asarray(im_rgba, dtype=np.float32)
    h, w = arr.shape[:2]
    a_in = arr[..., 3:4] / 255.0
    if recomposite_white:
        rgb = arr[..., :3] * a_in + 255.0 * (1.0 - a_in)
    else:
        rgb = np.where(a_in > (1.0 / 255.0), arr[..., :3], 255.0)

    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    min_rgb = rgb.min(axis=2)
    max_rgb = rgb.max(axis=2)
    chroma = max_rgb - min_rgb

    bg_thr = float(np.clip(int(bg_threshold), 200, 254))
    feather_val = float(np.clip(float(feather), 0.0, 8.0))
    pad_px = max(0, min(128, int(pad)))

    # 1. Border-seeded exterior near-white background flood-fill (protects interior whites).
    near_white = (min_rgb >= bg_thr) & (chroma <= 12.0)
    if not recomposite_white:
        near_white = near_white | (arr[..., 3] <= 1.0)
    padded = np.pad(near_white, 1, mode="constant", constant_values=True)
    labeled, _ = ndi.label(padded)
    ext_bg = labeled[1:-1, 1:-1] == labeled[0, 0]

    # 2. Hole-free solid foreground core.
    solid_core, edge_g = _extract_solid_core(rgb, lum, chroma, ext_bg)

    # 3. Distance from solid core + nearest clean interior solid RGB for spill removal.
    if solid_core.any():
        dist_from_core, (iy, ix) = ndi.distance_transform_edt(
            ~solid_core, return_indices=True
        )
        inner_core = ndi.binary_erosion(solid_core, iterations=2)
        if inner_core.any():
            _, (iy_c, ix_c) = ndi.distance_transform_edt(
                ~inner_core, return_indices=True
            )
            fg_near = rgb[iy_c, ix_c]
        else:
            fg_near = rgb[iy, ix]
    else:
        dist_from_core = np.full((h, w), 999.0, dtype=np.float32)
        fg_near = rgb.copy()

    # 4. Exterior transition band: colored translucent/AA boundary vs neutral drop shadow.
    w_color = _smoothstep(14.0, 26.0, chroma)
    fg_chroma = fg_near.max(axis=2) - fg_near.min(axis=2)
    warm_vignette = (
        _smoothstep(8.0, 18.0, chroma)
        * _smoothstep(22.0, 42.0, fg_chroma)
        * _smoothstep(35.0, 4.0, dist_from_core)
    )
    w_color = np.maximum(w_color, warm_vignette)

    # Low-gradient pale caustic shadow beneath translucent glass routes to shadow branch.
    is_pale_caustic = (
        (chroma <= 28.0)
        & (lum >= 190.0)
        & (edge_g < 24.0)
        & (dist_from_core > 1.8)
        & (fg_chroma < 38.0)
    )
    w_color = np.where(is_pale_caustic, 0.0, w_color)

    # 4a. Colored translucent / anti-aliased alpha via RGB white-vector projection.
    d_obs = np.maximum(0.0, 255.0 - rgb)
    d_fg = np.maximum(0.0, 255.0 - fg_near)
    fg_norm2 = (d_fg * d_fg).sum(axis=2)
    alpha_proj = np.clip(
        (d_obs * d_fg).sum(axis=2) / np.maximum(fg_norm2, 600.0), 0.0, 1.0
    )
    alpha_tint = np.clip((255.0 - min_rgb) / 145.0 + chroma / 85.0, 0.0, 1.0)
    alpha_tint *= _smoothstep(254.0, 242.0, min_rgb)
    w_proj = _smoothstep(22.0, 3.0, dist_from_core) * _smoothstep(
        18.0, 42.0, np.sqrt(fg_norm2)
    )
    alpha_color = np.clip(w_proj * alpha_proj + (1.0 - w_proj) * alpha_tint, 0.0, 1.0)

    # 4b. Neutral exterior cast shadow alpha.
    if mode == "preserve_soft":
        ext_lum = np.where(solid_core, np.maximum(lum, 208.0), lum)
        lum_soft = cv2.GaussianBlur(ext_lum, (0, 0), max(3.2, feather_val * 3.2))
        alpha_sh = _smoothstep(0.0, 1.0, (251.5 - lum_soft) / 215.0)
        alpha_sh *= _smoothstep(240.0, 80.0, dist_from_core)
        alpha_sh = np.where(alpha_sh < 0.015, 0.0, alpha_sh)
    else:
        edge_ramp = _smoothstep(max(1.8, feather_val * 2.0), 0.0, dist_from_core)
        alpha_sh = edge_ramp * _smoothstep(252.0, 205.0, lum)

    alpha_trans = w_color * alpha_color + (1.0 - w_color) * alpha_sh
    alpha = np.where(solid_core, 1.0, np.where(ext_bg, 0.0, alpha_trans)).astype(
        np.float32
    )

    if feather_val > 0.0:
        sigma = max(0.5, feather_val)
        alpha_sm = cv2.GaussianBlur(alpha, (0, 0), sigma)
        inner_lock = ndi.binary_erosion(
            solid_core, iterations=max(1, int(round(sigma + 1.0)))
        )
        alpha = np.where(inner_lock, 1.0, alpha_sm)
        alpha = np.where(alpha < 0.008, 0.0, alpha)

    # 5. Analytical RGB white-spill decontamination blended with nearest solid RGB.
    a_safe = np.maximum(alpha, 0.08)[..., None]
    f_raw = np.clip((rgb - (1.0 - alpha[..., None]) * 255.0) / a_safe, 0.0, 255.0)
    w_near = _smoothstep(0.32, 0.06, alpha)[..., None]
    f_color = (1.0 - w_near) * f_raw + w_near * fg_near

    shadow_rgb = _SHADOW_TONE_RGB.reshape(1, 1, 3)
    fg_edge = np.minimum(fg_near, 232.0)
    if mode == "remove":
        trans_rgb = w_color[..., None] * f_color + (1.0 - w_color[..., None]) * fg_edge
    else:
        fg_lum = (
            0.299 * fg_near[..., 0]
            + 0.587 * fg_near[..., 1]
            + 0.114 * fg_near[..., 2]
        )
        bright_rim = _smoothstep(2.0, 0.4, dist_from_core) * _smoothstep(
            185.0, 220.0, fg_lum
        )
        neutral_rgb = bright_rim[..., None] * fg_edge + (
            1.0 - bright_rim[..., None]
        ) * shadow_rgb
        trans_rgb = (
            w_color[..., None] * f_color + (1.0 - w_color[..., None]) * neutral_rgb
        )

    in_solid_w = _smoothstep(0.86, 0.98, alpha) * solid_core.astype(np.float32)
    out_rgb = in_solid_w[..., None] * rgb + (1.0 - in_solid_w[..., None]) * trans_rgb
    out_rgba = np.dstack(
        [np.clip(out_rgb, 0.0, 255.0), np.clip(alpha * 255.0, 0.0, 255.0)]
    ).astype(np.uint8)

    # 6. Auto tight-crop with safe padding.
    x0, y0, x1, y1 = 0, 0, w, h
    trimmed = False
    if trim:
        ys, xs = np.where(out_rgba[..., 3] > 3)
        if len(xs) > 0:
            x0 = max(0, int(xs.min()) - pad_px)
            y0 = max(0, int(ys.min()) - pad_px)
            x1 = min(w, int(xs.max()) + 1 + pad_px)
            y1 = min(h, int(ys.max()) + 1 + pad_px)
            trimmed = (x0 > 0) or (y0 > 0) or (x1 < w) or (y1 < h)
            out_rgba = out_rgba[y0:y1, x0:x1]

    audit = audit_matting_quality(out_rgba)
    out_img = Image.fromarray(out_rgba, mode="RGBA")
    out_h, out_w = out_rgba.shape[:2]

    result: Dict[str, Any] = {
        "ok": True,
        "outPath": "",
        "width": int(out_w),
        "height": int(out_h),
        "origWidth": int(w),
        "origHeight": int(h),
        "shadowMode": mode,
        "trimmed": bool(trimmed),
        "trimBox": [int(x0), int(y0), int(x1), int(y1)],
        "audit": audit,
    }
    if out_path is not None:
        out_file = pathlib.Path(out_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_img.save(out_file, format="PNG")
        result["outPath"] = str(out_file)
    else:
        buf = io.BytesIO()
        out_img.save(buf, format="PNG")
        result["bytes"] = buf.getvalue()
    return result


def _parse_region_spec(
    region: Union[str, Sequence[float]], orig_w: int, orig_h: int
) -> Tuple[int, int, int, int]:
    """Parse normalized (<=1.05) or pixel 'x,y,w,h' region into clamped pixel box."""
    if isinstance(region, str):
        parts = [p.strip() for p in re.split(r"[\s,;]+", region.strip()) if p.strip()]
        if len(parts) != 4:
            raise ValueError(f"region must have 4 numbers 'x,y,w,h', got '{region}'")
        vals = [float(p) for p in parts]
    else:
        vals = [float(v) for v in region]
        if len(vals) != 4:
            raise ValueError(f"region sequence must have 4 values, got {len(vals)}")

    rx, ry, rw, rh = vals
    if rw <= 0.0 or rh <= 0.0:
        raise ValueError("region width and height must be positive.")

    is_norm = all(0.0 <= v <= 1.05 for v in vals)
    if is_norm:
        x0 = int(round(rx * orig_w))
        y0 = int(round(ry * orig_h))
        cw = max(8, int(round(rw * orig_w)))
        ch = max(8, int(round(rh * orig_h)))
    else:
        x0 = int(round(rx))
        y0 = int(round(ry))
        cw = max(8, int(round(rw)))
        ch = max(8, int(round(rh)))

    x0 = max(0, min(orig_w - 8, x0))
    y0 = max(0, min(orig_h - 8, y0))
    x1 = max(x0 + 8, min(orig_w, x0 + cw))
    y1 = max(y0 + 8, min(orig_h, y0 + ch))
    return x0, y0, x1 - x0, y1 - y0


def _load_badge_font(size: int) -> Any:
    """Load a crisp sans-serif TrueType font if present, else PIL default."""
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in candidates:
        if pathlib.Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except OSError as exc:
                LOGGER.debug("Font load skipped for %s: %s", fp, exc)
    return ImageFont.load_default()


def _save_overview_sheet(
    base_img: Image.Image,
    boxes: List[Tuple[int, str, Tuple[int, int, int, int]]],
    overview_path: pathlib.Path,
) -> None:
    """Draw numbered colored crop frames onto the reference image and save overview."""
    orig_w, orig_h = base_img.size
    max_side = 1600
    ratio = min(1.0, max_side / float(max(orig_w, orig_h, 1)))
    ov_w = max(1, int(round(orig_w * ratio)))
    ov_h = max(1, int(round(orig_h * ratio)))

    canvas = base_img.convert("RGB")
    if ratio < 1.0:
        canvas = canvas.resize((ov_w, ov_h), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas)
    font_sz = max(14, min(28, int(round(min(ov_w, ov_h) * 0.028))))
    font = _load_badge_font(font_sz)
    stroke_w = max(2, int(round(min(ov_w, ov_h) * 0.0035)))

    for idx, label, (px, py, pw, ph) in boxes:
        color = _BOX_PALETTE[(idx - 1) % len(_BOX_PALETTE)]
        x0 = int(round(px * ratio))
        y0 = int(round(py * ratio))
        x1 = min(ov_w - 1, int(round((px + pw) * ratio)))
        y1 = min(ov_h - 1, int(round((py + ph) * ratio)))
        draw.rectangle([x0, y0, x1, y1], outline=color, width=stroke_w)
        badge = f" #{idx} {label} "
        tb = draw.textbbox((0, 0), badge, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        bx0 = min(max(0, x0), max(0, ov_w - tw - 8))
        by0 = min(max(0, y0), max(0, ov_h - th - 8))
        draw.rectangle([bx0, by0, bx0 + tw + 6, by0 + th + 6], fill=color)
        draw.text((bx0 + 3, by0 + 2), badge, fill=(255, 255, 255), font=font)

    overview_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(overview_path, format="PNG")


def crop_reference_image(
    ref_path: Union[str, pathlib.Path],
    *,
    region: Union[str, Sequence[float]] = "",
    grid: str = "",
    scale: float = 3.0,
    out_path: Optional[Union[str, pathlib.Path]] = None,
    out_dir: Optional[Union[str, pathlib.Path]] = None,
    sharpen: bool = True,
) -> Dict[str, Any]:
    """Magnify a local region or auto-slice an overlapping grid from a reference image."""
    ref_file = pathlib.Path(ref_path)
    if not ref_file.exists():
        return {"ok": False, "error": f"Reference image not found: {ref_file}"}

    try:
        with Image.open(ref_file) as raw_im:
            base_img = raw_im.convert("RGBA" if "A" in raw_im.getbands() else "RGB")
    except Exception as exc:
        LOGGER.debug("crop_reference_image open failed for %s: %s", ref_file, exc)
        return {"ok": False, "error": f"Failed to open reference image: {exc}"}

    orig_w, orig_h = base_img.size
    scale_f = float(np.clip(float(scale), 0.5, 8.0))
    stem = ref_file.stem

    specs: List[Tuple[int, str, Tuple[int, int, int, int]]] = []
    mode = "region" if (isinstance(region, str) and region.strip()) or (
        not isinstance(region, str) and bool(region)
    ) else "grid"

    if mode == "region":
        try:
            box = _parse_region_spec(region, orig_w, orig_h)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        specs.append((1, "roi", box))
    else:
        grid_str = (grid or "2x2").strip()
        m = _GRID_RE.match(grid_str)
        if not m:
            return {
                "ok": False,
                "error": f"Invalid grid '{grid_str}'; expected format like '2x2', '3x2', or '2x3'.",
            }
        cols, rows = int(m.group(1)), int(m.group(2))
        if not (1 <= cols <= 6 and 1 <= rows <= 6):
            return {"ok": False, "error": "Grid dimensions must be between 1 and 6."}
        cell_w = 1.0 / float(cols)
        cell_h = 1.0 / float(rows)
        # 4% cell margin on each interior edge -> 8% total overlap between adjacent tiles.
        pad_x = cell_w * 0.04
        pad_y = cell_h * 0.04
        idx = 1
        for r in range(rows):
            for c in range(cols):
                nx0 = max(0.0, c * cell_w - (pad_x if c > 0 else 0.0))
                nx1 = min(1.0, (c + 1) * cell_w + (pad_x if c < cols - 1 else 0.0))
                ny0 = max(0.0, r * cell_h - (pad_y if r > 0 else 0.0))
                ny1 = min(1.0, (r + 1) * cell_h + (pad_y if r < rows - 1 else 0.0))
                px = int(round(nx0 * orig_w))
                py = int(round(ny0 * orig_h))
                pw = max(8, min(orig_w - px, int(round((nx1 - nx0) * orig_w))))
                ph = max(8, min(orig_h - py, int(round((ny1 - ny0) * orig_h))))
                specs.append((idx, f"r{r + 1}c{c + 1}", (px, py, pw, ph)))
                idx += 1

    # Resolve target folder & overview path.
    if out_dir is not None:
        target_dir = pathlib.Path(out_dir)
    elif out_path is not None:
        op = pathlib.Path(out_path)
        target_dir = op.parent if mode == "region" else (op.parent / f"{op.stem}_grid")
    else:
        target_dir = ref_file.parent / f"{stem}_crops"
    target_dir.mkdir(parents=True, exist_ok=True)

    crops_out: List[Dict[str, Any]] = []
    for idx, label, (px, py, pw, ph) in specs:
        patch = base_img.crop((px, py, px + pw, py + ph))
        eff_scale = min(scale_f, 2400.0 / float(max(pw, ph, 1)))
        if eff_scale < 1.0 and max(pw, ph) <= 2400:
            eff_scale = 1.0
        new_w = max(1, int(round(pw * eff_scale)))
        new_h = max(1, int(round(ph * eff_scale)))
        if (new_w, new_h) != (pw, ph):
            patch = patch.resize((new_w, new_h), Image.Resampling.LANCZOS)
        if sharpen:
            patch = patch.filter(
                ImageFilter.UnsharpMask(radius=1.1, percent=65, threshold=2)
            )

        if mode == "region" and out_path is not None:
            tile_path = pathlib.Path(out_path)
            tile_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            tile_path = target_dir / f"{stem}_{idx:02d}_{label}.png"
        patch.save(tile_path, format="PNG")
        crops_out.append(
            {
                "index": idx,
                "label": label,
                "regionNorm": [
                    round(px / float(orig_w), 4),
                    round(py / float(orig_h), 4),
                    round(pw / float(orig_w), 4),
                    round(ph / float(orig_h), 4),
                ],
                "regionPx": [px, py, pw, ph],
                "outPath": str(tile_path),
                "width": int(new_w),
                "height": int(new_h),
            }
        )

    overview_path = (
        (pathlib.Path(out_path).with_name(f"{pathlib.Path(out_path).stem}_overview.png"))
        if (mode == "region" and out_path is not None and out_dir is None)
        else (target_dir / f"{stem}_overview.png")
    )
    _save_overview_sheet(base_img, specs, overview_path)

    return {
        "ok": True,
        "refPath": str(ref_file),
        "origSize": [int(orig_w), int(orig_h)],
        "scale": scale_f,
        "mode": mode,
        "crops": crops_out,
        "overviewPath": str(overview_path),
    }
