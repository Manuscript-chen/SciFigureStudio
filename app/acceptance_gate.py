"""Hard acceptance gate, fixed compare-crop calibration, local panel/ROI metrics,
structural container/font/stroke audit, and mandatory provenance tracking for SciFigureStudio."""
from __future__ import annotations

import copy
import datetime
import json
import logging
import os
import pathlib
from typing import Any, Dict, List, Optional, Tuple

from storage_guard import atomic_write_json, load_json_checked

LOGGER = logging.getLogger("scifigure.acceptance_gate")
APP_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_GATE_CONFIG_PATH = APP_DIR / "gate_config.json"
DEFAULT_CROP_CONFIG_PATH = APP_DIR / "benchmark_crop_config.json"

MECHANICAL_KEYS = (
    "overlapCount", "textLineHitCount", "textBorderHitCount", "rawSvgCollisionCount",
    "oobCount", "stickFigureCount", "placeholderDotCount",
)

DEFAULT_THRESHOLDS: Dict[str, Any] = {
    "version": "2.0",
    "visualFidelity": {
        "minColorHistCorr": 0.65, "minTextureRatio": 0.45, "minGrayCorr": 0.55,
        "localPanelMinColorHistCorr": 0.60, "localPanelMinTextureRatio": 0.40, "localPanelMinGrayCorr": 0.50,
        "watermarkVeilThreshold": 0.08, "minWmRobustEdgeCorr": 0.50,
        "strictWatermarkRegistryOnly": True, "maxTextureRatioWarn": 2.8,
    },
    "structural": {
        "maxBorderedContainerNestingDepth": 1, "maxContainerAreaRatio": 0.65,
        "minFontSizePx": 8.0, "minLineWidthPx": 0.5, "minContainerDimPx": 24.0,
    },
    "exportLegibility": {
        "minAcceptablePt": 5.0, "recommendedPt": 7.0,
        "targetsMm": {"single_col_89mm": 89.0, "nsfc_a4_154mm": 154.0, "full_width_183mm": 183.0},
    },
    "enforcement": {
        "structuralNesting": "hard", "structuralLegibility": "hard", "structuralLineWidth": "hard",
        "structuralContainerArea": "warn", "visualFidelity": "hard",
    },
}


def _now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def load_gate_config(config_path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    env_p = os.environ.get("SCIFIGURE_GATE_CONFIG", "").strip()
    target = config_path or (pathlib.Path(env_p) if env_p else DEFAULT_GATE_CONFIG_PATH)
    merged = copy.deepcopy(DEFAULT_THRESHOLDS)
    loaded = load_json_checked(target, {}, LOGGER)
    if isinstance(loaded, dict):
        if loaded.get("version"):
            merged["version"] = str(loaded["version"])
        for sec in ("visualFidelity", "structural", "exportLegibility", "enforcement"):
            if isinstance(loaded.get(sec), dict):
                merged[sec].update(loaded[sec])
    return merged


def parse_crop_box(raw: Any) -> Optional[List[float]]:
    if not raw:
        return None
    vals: List[float] = []
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        try:
            vals = [float(p) for p in parts]
        except ValueError:
            return None
    elif isinstance(raw, (list, tuple)):
        try:
            vals = [float(v) for v in raw]
        except (TypeError, ValueError):
            return None
    if len(vals) < 4:
        return None
    return [round(vals[0], 4), round(vals[1], 4), round(vals[2], 4), round(vals[3], 4)]


def _crops_match(a: Optional[List[float]], b: Optional[List[float]], tol: float = 1e-3) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None or len(a) != 4 or len(b) != 4:
        return False
    return all(abs(a[i] - b[i]) <= tol for i in range(4))


def load_crop_config(config_path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    env_p = os.environ.get("SCIFIGURE_BENCHMARK_CROP_CONFIG", "").strip()
    target = config_path or (pathlib.Path(env_p) if env_p else DEFAULT_CROP_CONFIG_PATH)
    data = load_json_checked(target, {"schema": "scifigure-benchmark-crop-config-v1", "crops": {}}, LOGGER)
    if not isinstance(data, dict):
        return {"schema": "scifigure-benchmark-crop-config-v1", "crops": {}}
    if not isinstance(data.get("crops"), dict):
        data["crops"] = {}
    return data


def register_fixed_crop(
    figure_key: str,
    crop_val: Any,
    reason: str = "",
    config_path: Optional[pathlib.Path] = None,
) -> Dict[str, Any]:
    box = parse_crop_box(crop_val)
    if not figure_key or not box:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Need valid figure_key and 4-value crop box."}
    env_p = os.environ.get("SCIFIGURE_BENCHMARK_CROP_CONFIG", "").strip()
    target = config_path or (pathlib.Path(env_p) if env_p else DEFAULT_CROP_CONFIG_PATH)
    data = load_crop_config(target)
    data["crops"][str(figure_key).strip()] = {
        "crop": box,
        "reason": str(reason or "Benchmark fixed figure body crop").strip(),
        "registeredAt": _now_iso(),
    }
    atomic_write_json(target, data)
    return {"ok": True, "figureKey": figure_key, "crop": box, "configPath": str(target)}


def resolve_compare_crop(
    ref_path: Optional[pathlib.Path],
    cli_crop: Any = None,
    *,
    fig_key: str = "",
    config_path: Optional[pathlib.Path] = None,
) -> Dict[str, Any]:
    """Resolve compare-crop strictly from benchmark config; flag ad-hoc CLI crops as non-fixed."""
    cfg = load_crop_config(config_path)
    crops = cfg.get("crops") or {}
    candidates: List[str] = []
    if fig_key:
        candidates.append(str(fig_key).strip())
    if ref_path is not None:
        candidates.append(ref_path.stem)
        candidates.append(ref_path.name)
    reg_key = ""
    reg_crop: Optional[List[float]] = None
    for cand in candidates:
        entry = crops.get(cand)
        if isinstance(entry, dict) and entry.get("crop"):
            reg_key = cand
            reg_crop = parse_crop_box(entry.get("crop"))
            break
        if isinstance(entry, (list, str)):
            reg_key = cand
            reg_crop = parse_crop_box(entry)
            break

    cli_box = parse_crop_box(cli_crop)
    if cli_box is None:
        if reg_crop is not None:
            return {"crop": reg_crop, "source": "config_fixed", "fixed": True, "label": "固定口径", "configKey": reg_key, "registeredCrop": reg_crop}
        return {"crop": None, "source": "full_image", "fixed": True, "label": "全图固定口径", "configKey": "", "registeredCrop": None}

    if reg_crop is not None and _crops_match(cli_box, reg_crop):
        return {"crop": cli_box, "source": "config_fixed", "fixed": True, "label": "固定口径", "configKey": reg_key, "registeredCrop": reg_crop}
    return {
        "crop": cli_box, "source": "cli_adhoc", "fixed": False, "label": "非固定口径",
        "configKey": reg_key, "registeredCrop": reg_crop,
        "warning": "NON_FIXED_CROP_CALIBRATION: ad-hoc CLI --compare-crop does not match benchmark config; blocked from built-in promotion",
    }


def resolve_profile_column_spec(style_profile: str = "", venue_spec: str = "") -> Dict[str, Any]:
    """Single source of truth mapping style_profile / venue_spec to print column width (89 / 154 / 183 mm)."""
    v = str(venue_spec or "").strip().lower()
    p = str(style_profile or "").strip().lower()
    spec_table = {
        "nature_1col": {"venueSpec": "nature_1col", "label": "单栏 89mm", "widthMm": 89.0, "printCm": 8.9},
        "ieee_1col": {"venueSpec": "nature_1col", "label": "单栏 89mm", "widthMm": 89.0, "printCm": 8.89},
        "single_col": {"venueSpec": "nature_1col", "label": "单栏 89mm", "widthMm": 89.0, "printCm": 8.9},
        "89mm": {"venueSpec": "nature_1col", "label": "单栏 89mm", "widthMm": 89.0, "printCm": 8.9},
        "nsfc_a4": {"venueSpec": "nsfc_a4", "label": "通栏 154mm", "widthMm": 154.0, "printCm": 15.4},
        "154mm": {"venueSpec": "nsfc_a4", "label": "通栏 154mm", "widthMm": 154.0, "printCm": 15.4},
        "nature_2col": {"venueSpec": "nature_2col", "label": "通栏 183mm", "widthMm": 183.0, "printCm": 18.3},
        "full_width": {"venueSpec": "nature_2col", "label": "通栏 183mm", "widthMm": 183.0, "printCm": 18.3},
        "183mm": {"venueSpec": "nature_2col", "label": "通栏 183mm", "widthMm": 183.0, "printCm": 18.3},
    }
    if v in spec_table:
        return dict(spec_table[v])
    profile_map = {
        "nature_science": "nature_2col",
        "nature": "nature_2col",
        "science": "nature_2col",
        "ieee": "nature_1col",
        "nsfc": "nsfc_a4",
        "cumcm": "nsfc_a4",
        "mcm": "nsfc_a4",
    }
    mapped = profile_map.get(p, "nsfc_a4")
    return dict(spec_table[mapped])


def is_watermarked_reference(
    ref_path: Optional[pathlib.Path],
    *,
    fig_key: str = "",
    config_path: Optional[pathlib.Path] = None,
) -> bool:
    """Return True if ref_path or fig_key is registered as a heavily watermarked benchmark reference."""
    cfg = load_crop_config(config_path)
    wm_list = cfg.get("watermarkedReferences")
    if not isinstance(wm_list, list):
        wm_list = ["02_mcm_146_p4_c1", "03_cumcm_33_p15"]
    wm_set = {str(x).strip().lower() for x in wm_list if str(x).strip()}
    cands: List[str] = []
    if fig_key:
        cands.append(str(fig_key).strip().lower())
    if ref_path is not None:
        cands.append(ref_path.stem.lower())
        cands.append(ref_path.name.lower())
    return any(c in wm_set for c in cands)


def compute_visual_metrics_arrays(
    a: Any,
    b: Any,
    *,
    min_color: float = 0.65,
    min_texture: float = 0.45,
    min_gray: float = 0.55,
    prefix: str = "",
    watermarked_ref: bool = False,
    gate_cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute visual fidelity metrics + watermark-robust structural metrics on float32 RGB arrays."""
    import numpy as np

    vcfg = (gate_cfg or load_gate_config()).get("visualFidelity") or {}
    veil_thr = float(vcfg.get("watermarkVeilThreshold", 0.08))
    min_wm_edge = float(vcfg.get("minWmRobustEdgeCorr", 0.50))
    strict_wm_only = bool(vcfg.get("strictWatermarkRegistryOnly", True))
    max_tex_warn = float(vcfg.get("maxTextureRatioWarn", 2.8))

    diff = np.abs(a - b).mean(axis=2)
    mae = float(diff.mean())
    ga2d = a.mean(axis=2)
    gb2d = b.mean(axis=2)
    ga, gb = ga2d.ravel(), gb2d.ravel()
    sa, sb = float(ga.std()), float(gb.std())
    corr = float(np.corrcoef(ga, gb)[0, 1]) if (sa > 1e-4 and sb > 1e-4) else 0.0

    sat_a = a.max(axis=2) - a.min(axis=2)
    sat_b = b.max(axis=2) - b.min(axis=2)
    veil_a = (ga2d >= 165.0) & (ga2d <= 242.0) & (sat_a <= 18.0)
    veil_b = (gb2d >= 165.0) & (gb2d <= 242.0) & (sat_b <= 18.0)
    wm_veil_ratio = float(veil_a.mean())
    wm_detected = bool(watermarked_ref) if strict_wm_only else bool(watermarked_ref or wm_veil_ratio >= veil_thr)

    ga_clean = np.where(veil_a, 255.0, ga2d)
    gb_clean = np.where(veil_b, 255.0, gb2d)
    gac_f, gbc_f = ga_clean.ravel(), gb_clean.ravel()
    wm_robust_gray = float(np.corrcoef(gac_f, gbc_f)[0, 1]) if (float(gac_f.std()) > 1e-4 and float(gbc_f.std()) > 1e-4) else corr

    if ga_clean.shape[0] >= 8 and ga_clean.shape[1] >= 8:
        gxa = np.abs(ga_clean[:, 1:] - ga_clean[:, :-1])[:-1, :]
        gya = np.abs(ga_clean[1:, :] - ga_clean[:-1, :])[:, :-1]
        gxb = np.abs(gb_clean[:, 1:] - gb_clean[:, :-1])[:-1, :]
        gyb = np.abs(gb_clean[1:, :] - gb_clean[:-1, :])[:, :-1]
        ea = np.hypot(gxa, gya)
        eb = np.hypot(gxb, gyb)
        hh, ww = (ea.shape[0] // 4) * 4, (ea.shape[1] // 4) * 4
        ea_p = ea[:hh, :ww].reshape(hh // 4, 4, ww // 4, 4).mean(axis=(1, 3)).ravel()
        eb_p = eb[:hh, :ww].reshape(hh // 4, 4, ww // 4, 4).mean(axis=(1, 3)).ravel()
        wm_robust_edge = float(np.corrcoef(ea_p, eb_p)[0, 1]) if (float(ea_p.std()) > 1e-4 and float(eb_p.std()) > 1e-4) else wm_robust_gray
    else:
        wm_robust_edge = wm_robust_gray

    mask_a = (a.max(axis=2) < 246) | (sat_a > 12)
    if wm_detected:
        mask_a_nowm = mask_a & (~veil_a)
        if int(mask_a_nowm.sum()) > 120:
            mask_a = mask_a_nowm
    mask_b = (b.max(axis=2) < 246) | (sat_b > 12)
    ch_corrs = []
    min_pix = min(200, max(24, int(a.shape[0] * a.shape[1] * 0.04)))
    for ch in range(3):
        va = a[..., ch][mask_a] if int(mask_a.sum()) > min_pix else a[..., ch].ravel()
        vb = b[..., ch][mask_b] if int(mask_b.sum()) > min_pix else b[..., ch].ravel()
        ha, _ = np.histogram(va, bins=32, range=(0, 256))
        hb, _ = np.histogram(vb, bins=32, range=(0, 256))
        if float(ha.std()) > 1e-4 and float(hb.std()) > 1e-4:
            ch_corrs.append(float(np.corrcoef(ha, hb)[0, 1]))
    color_hist_corr = float(np.mean(ch_corrs)) if ch_corrs else 0.0

    if ga2d.shape[0] >= 3 and ga2d.shape[1] >= 3:
        lap_a = np.abs(4.0 * ga2d[1:-1, 1:-1] - ga2d[:-2, 1:-1] - ga2d[2:, 1:-1] - ga2d[1:-1, :-2] - ga2d[1:-1, 2:])
        lap_b = np.abs(4.0 * gb2d[1:-1, 1:-1] - gb2d[:-2, 1:-1] - gb2d[2:, 1:-1] - gb2d[1:-1, :-2] - gb2d[1:-1, 2:])
        tex_ratio = float(lap_b.mean() / max(float(lap_a.mean()), 1e-4))
        lap_ac = np.abs(4.0 * ga_clean[1:-1, 1:-1] - ga_clean[:-2, 1:-1] - ga_clean[2:, 1:-1] - ga_clean[1:-1, :-2] - ga_clean[1:-1, 2:])
        lap_bc = np.abs(4.0 * gb_clean[1:-1, 1:-1] - gb_clean[:-2, 1:-1] - gb_clean[2:, 1:-1] - gb_clean[1:-1, :-2] - gb_clean[1:-1, 2:])
        wm_robust_tex = float(lap_bc.mean() / max(float(lap_ac.mean()), 1e-4))
    else:
        tex_ratio = 1.0
        wm_robust_tex = 1.0

    tag = f"[{prefix}] " if prefix else ""
    warns: List[str] = []
    soft_warns: List[str] = []
    if color_hist_corr < min_color:
        warns.append(f"{tag}LOW_COLOR_FIDELITY(colorHistCorr={color_hist_corr:.3f}<{min_color:.2f}): check colormap/palette drift")
    tex_pass = tex_ratio >= min_texture or (wm_detected and wm_robust_tex >= min_texture)
    if not tex_pass:
        warns.append(f"{tag}OVER_SMOOTHED_OR_SPARSE(textureRatio={tex_ratio:.2f}<{min_texture:.2f}): missing fine contour/spatial/heatmap detail")
    if tex_ratio > max_tex_warn:
        soft_warns.append(f"{tag}HIGH_TEXTURE_RATIO(textureRatio={tex_ratio:.2f}>{max_tex_warn:.2f}): crisp vector edges denser than reference (soft info)")
    struct_pass = corr >= min_gray or (wm_detected and (wm_robust_gray >= min_gray or wm_robust_edge >= min_wm_edge))
    if not struct_pass:
        warns.append(f"{tag}LOW_STRUCTURAL_CORR(grayCorr={corr:.3f}<{min_gray:.2f}): layout/density diverges from reference")
    return {
        "mae": round(mae, 2),
        "grayCorr": round(corr, 4),
        "colorHistCorr": round(color_hist_corr, 4),
        "textureRatio": round(tex_ratio, 3),
        "watermarkDetected": wm_detected,
        "watermarkVeilRatio": round(wm_veil_ratio, 4),
        "wmRobustGrayCorr": round(wm_robust_gray, 4),
        "wmRobustEdgeCorr": round(wm_robust_edge, 4),
        "wmRobustTextureRatio": round(wm_robust_tex, 3),
        "warnings": warns,
        "softWarnings": soft_warns,
    }


def parse_regions_arg(raw: Any, canvas_w: int, canvas_h: int) -> List[Dict[str, Any]]:
    """Parse local ROI/panel specs from list[dict] or CLI 'a:0,0,450,300;b:450,0,450,300'."""
    out: List[Dict[str, Any]] = []
    if not raw:
        return out
    items: List[Any] = []
    if isinstance(raw, str):
        for idx, chunk in enumerate(raw.split(";")):
            chunk = chunk.strip()
            if not chunk:
                continue
            if ":" in chunk:
                name, coords = chunk.split(":", 1)
            else:
                name, coords = f"roi_{idx + 1}", chunk
            box = parse_crop_box(coords)
            if box:
                items.append({"name": name.strip() or f"roi_{idx + 1}", "bbox": box})
    elif isinstance(raw, list):
        items = raw

    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        box = parse_crop_box(it.get("bbox") or [it.get("x"), it.get("y"), it.get("w"), it.get("h")])
        if not box:
            continue
        x, y, w, h = box
        if max(x, y, w, h) <= 1.05:
            x0, y0 = int(round(x * canvas_w)), int(round(y * canvas_h))
            rw, rh = int(round(w * canvas_w)), int(round(h * canvas_h))
        else:
            x0, y0 = int(round(x)), int(round(y))
            rw, rh = int(round(w)), int(round(h))
        x0 = max(0, min(canvas_w - 8, x0))
        y0 = max(0, min(canvas_h - 8, y0))
        rw = max(8, min(canvas_w - x0, rw))
        rh = max(8, min(canvas_h - y0, rh))
        out.append({"name": str(it.get("name") or f"panel_{idx + 1}"), "bbox": [x0, y0, rw, rh]})
    return out


def compute_local_panel_metrics(
    ref_arr: Any,
    ren_arr: Any,
    regions: List[Dict[str, Any]],
    gate_cfg: Optional[Dict[str, Any]] = None,
    *,
    watermarked_ref: bool = False,
) -> Dict[str, Any]:
    """Evaluate visual fidelity on each cropped panel/ROI independently."""
    full_cfg = gate_cfg or load_gate_config()
    cfg = full_cfg.get("visualFidelity") or {}
    min_c = float(cfg.get("localPanelMinColorHistCorr", 0.60))
    min_t = float(cfg.get("localPanelMinTextureRatio", 0.40))
    min_g = float(cfg.get("localPanelMinGrayCorr", 0.50))
    h_tot, w_tot = ref_arr.shape[:2]
    results: List[Dict[str, Any]] = []
    all_warns: List[str] = []
    all_soft: List[str] = []
    for reg in regions:
        name = str(reg.get("name") or "panel")
        x0, y0, rw, rh = reg["bbox"]
        x1, y1 = min(w_tot, x0 + rw), min(h_tot, y0 + rh)
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        m = compute_visual_metrics_arrays(
            ref_arr[y0:y1, x0:x1],
            ren_arr[y0:y1, x0:x1],
            min_color=min_c,
            min_texture=min_t,
            min_gray=min_g,
            prefix=f"PANEL:{name}",
            watermarked_ref=watermarked_ref,
            gate_cfg=full_cfg,
        )
        results.append({"panel": name, "bbox": [x0, y0, x1 - x0, y1 - y0], **m})
        all_warns.extend(m["warnings"])
        all_soft.extend(m.get("softWarnings") or [])
    return {"panelMetrics": results, "localPanelWarnings": all_warns, "localPanelSoftWarnings": all_soft}


def compute_structural_audit(
    raw_dom: Dict[str, Any],
    canvas_w: float,
    canvas_h: float,
    gate_cfg: Optional[Dict[str, Any]] = None,
    *,
    style_profile: str = "",
    venue_spec: str = "",
) -> Dict[str, Any]:
    """Compute bordered-container nesting depth, container area ratio, min font size & min line width
    aligned with export-pptx column-width font conversion (89 / 154 / 183 mm)."""
    full_cfg = gate_cfg or load_gate_config()
    cfg = full_cfg.get("structural") or {}
    exp_cfg = full_cfg.get("exportLegibility") or {}
    min_ok_pt = float(exp_cfg.get("minAcceptablePt", 5.0))
    col_spec = resolve_profile_column_spec(style_profile=style_profile, venue_spec=venue_spec)
    min_dim = float(cfg.get("minContainerDimPx", 24.0))
    rects_raw = raw_dom.get("borderedContainers") or []
    boxes: List[Tuple[float, float, float, float, str]] = []
    for r in rects_raw:
        if not isinstance(r, dict):
            continue
        x, y = float(r.get("x", 0)), float(r.get("y", 0))
        w, h = float(r.get("w", 0)), float(r.get("h", 0))
        if w >= min_dim and h >= min_dim:
            boxes.append((x, y, x + w, y + h, str(r.get("id") or "")))

    # Max strict containment depth of full-bordered containers
    n = len(boxes)
    memo: Dict[int, int] = {}

    def _contains(outer: Tuple[float, float, float, float, str], inner: Tuple[float, float, float, float, str]) -> bool:
        oa = (outer[2] - outer[0]) * (outer[3] - outer[1])
        ia = (inner[2] - inner[0]) * (inner[3] - inner[1])
        if oa <= ia * 1.05:
            return False
        tol = 3.0
        return outer[0] - tol <= inner[0] and outer[1] - tol <= inner[1] and outer[2] + tol >= inner[2] and outer[3] + tol >= inner[3]

    def _depth(idx: int, stack: set) -> int:
        if idx in memo:
            return memo[idx]
        best = 1
        for j in range(n):
            if j == idx or j in stack:
                continue
            if _contains(boxes[idx], boxes[j]):
                stack.add(idx)
                best = max(best, 1 + _depth(j, stack))
                stack.discard(idx)
        memo[idx] = best
        return best

    max_depth = max((_depth(i, set()) for i in range(n)), default=0)

    # Exact union area via coordinate compression (clamped to canvas)
    cw, ch = max(1.0, float(canvas_w)), max(1.0, float(canvas_h))
    clamped = []
    xs_set = set()
    for x0, y0, x1, y1, _ in boxes:
        cx0, cy0 = max(0.0, min(cw, x0)), max(0.0, min(ch, y0))
        cx1, cy1 = max(0.0, min(cw, x1)), max(0.0, min(ch, y1))
        if cx1 > cx0 and cy1 > cy0:
            clamped.append((cx0, cy0, cx1, cy1))
            xs_set.add(cx0)
            xs_set.add(cx1)
    xs_sorted = sorted(xs_set)
    union_area = 0.0
    for i in range(len(xs_sorted) - 1):
        xa, xb = xs_sorted[i], xs_sorted[i + 1]
        if xb <= xa:
            continue
        intervals = sorted((cy0, cy1) for cx0, cy0, cx1, cy1 in clamped if cx0 <= xa and cx1 >= xb)
        if not intervals:
            continue
        cur_s, cur_e = intervals[0]
        span = 0.0
        for s, e in intervals[1:]:
            if s <= cur_e:
                cur_e = max(cur_e, e)
            else:
                span += cur_e - cur_s
                cur_s, cur_e = s, e
        span += cur_e - cur_s
        union_area += (xb - xa) * span

    area_ratio = round(min(1.0, union_area / (cw * ch)), 4)
    font_sizes = [float(v) for v in (raw_dom.get("fontSizesPx") or []) if isinstance(v, (int, float)) and v > 0]
    line_widths = [float(v) for v in (raw_dom.get("lineWidthsPx") or []) if isinstance(v, (int, float)) and v > 0]
    min_fs = round(min(font_sizes), 2) if font_sizes else None
    min_lw = round(min(line_widths), 2) if line_widths else None

    def _pt_at(mm: float) -> Optional[float]:
        if min_fs is None:
            return None
        return round(min_fs * ((mm * 72.0 / 25.4) / cw), 2)

    target_mm = float(col_spec["widthMm"])
    min_pt_target = _pt_at(target_mm)
    distinct_tiers = sorted({round(v, 1) for v in font_sizes})
    metrics = {
        "borderedContainerCount": n,
        "borderedContainerNestingDepth": max_depth,
        "containerAreaRatio": area_ratio,
        "minFontSizePx": min_fs,
        "targetVenueSpec": col_spec["venueSpec"],
        "targetColumnMm": target_mm,
        "targetColumnLabel": col_spec["label"],
        "minFontSizePtAtTargetColumn": min_pt_target,
        "minFontSizePtAt89mm": _pt_at(89.0),
        "minFontSizePtAt154mm": _pt_at(154.0),
        "minFontSizePtAt183mm": _pt_at(183.0),
        "fontSizeTierCount": len(distinct_tiers),
        "minLineWidthPx": min_lw,
    }
    thresholds = {
        "maxBorderedContainerNestingDepth": int(cfg.get("maxBorderedContainerNestingDepth", 1)),
        "maxContainerAreaRatio": float(cfg.get("maxContainerAreaRatio", 0.65)),
        "minFontSizePx": float(cfg.get("minFontSizePx", 8.0)),
        "minAcceptablePt": min_ok_pt,
        "minLineWidthPx": float(cfg.get("minLineWidthPx", 0.5)),
    }
    warnings: List[str] = []
    if max_depth > thresholds["maxBorderedContainerNestingDepth"]:
        warnings.append(f"STRUCT_CONTAINER_NESTING({max_depth}>{thresholds['maxBorderedContainerNestingDepth']})")
    if area_ratio > thresholds["maxContainerAreaRatio"]:
        warnings.append(f"STRUCT_CONTAINER_AREA({area_ratio:.2f}>{thresholds['maxContainerAreaRatio']:.2f})")
    if min_fs is not None and min_fs < thresholds["minFontSizePx"]:
        warnings.append(f"STRUCT_MIN_FONT_PX({min_fs}px<{thresholds['minFontSizePx']}px)")
    if min_pt_target is not None and min_pt_target < min_ok_pt:
        warnings.append(f"STRUCT_MIN_FONT_PT({min_pt_target}pt<{min_ok_pt}pt@{int(target_mm)}mm)")
    if min_lw is not None and min_lw < thresholds["minLineWidthPx"]:
        warnings.append(f"STRUCT_MIN_LINE_WIDTH({min_lw}px<{thresholds['minLineWidthPx']}px)")

    return {"metrics": metrics, "thresholds": thresholds, "warnings": warnings, "passed": len(warnings) == 0}


def validate_exception_record(exc: Optional[Dict[str, Any]]) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    if exc is None:
        return False, "No exception record supplied.", None
    if not isinstance(exc, dict):
        return False, "Exception record must be a JSON object.", None
    reason = str(exc.get("reason") or "").strip()
    approver = str(exc.get("approver") or exc.get("confirmedBy") or "").strip()
    approved_at = str(exc.get("approvedAt") or exc.get("timestamp") or "").strip()
    missing = []
    if len(reason) < 4:
        missing.append("reason (>=4 chars)")
    if not approver:
        missing.append("approver")
    if not approved_at:
        missing.append("approvedAt")
    if missing:
        return False, f"Incomplete exception record; missing: {', '.join(missing)}", None
    return True, "", {
        "reason": reason,
        "approver": approver,
        "approvedAt": approved_at,
        "warningCodes": list(exc.get("warningCodes") or []),
    }


def normalize_provenance(
    raw: Optional[Dict[str, Any]] = None,
    *,
    actor: str = "",
    entry_point: str = "",
    manual_modified: Optional[bool] = None,
    external_script_ops: Optional[bool] = None,
    source_script: str = "",
    style_profile_injected: str = "",
) -> Dict[str, Any]:
    base = dict(raw) if isinstance(raw, dict) else {}
    eff_actor = str(actor or base.get("actor") or "unknown").strip()
    eff_entry = str(entry_point or base.get("entryPoint") or "cli").strip().lower()
    if eff_entry not in ("ui", "cli", "mcp", "external_script"):
        eff_entry = "cli"
    ext_flag = bool(external_script_ops) if external_script_ops is not None else bool(base.get("externalScriptOps", False))
    src_script = str(source_script or base.get("sourceScript") or "").strip()
    if src_script or eff_entry == "external_script" or eff_actor == "external_script":
        ext_flag = True
        eff_entry = "external_script"
    man_flag = bool(manual_modified) if manual_modified is not None else bool(base.get("manualModified", False))
    prof = str(style_profile_injected or base.get("styleProfileInjected") or "").strip()
    return {
        "actor": eff_actor, "entryPoint": eff_entry, "manualModified": man_flag,
        "externalScriptOps": ext_flag, "sourceScript": src_script,
        "styleProfileInjected": prof, "updatedAt": _now_iso(),
    }


def _struct_warning_rule_key(warn: str) -> str:
    if warn.startswith(("STRUCT_CONTAINER_NESTING", "STRUCT_NESTING_DEPTH")):
        return "structuralNesting"
    if warn.startswith(("STRUCT_MIN_FONT_PT", "STRUCT_MIN_FONT_PX", "STRUCT_MIN_FONT(")):
        return "structuralLegibility"
    if warn.startswith("STRUCT_MIN_LINE_WIDTH"):
        return "structuralLineWidth"
    if warn.startswith("STRUCT_CONTAINER_AREA"):
        return "structuralContainerArea"
    return "structuralNesting"


def _collect_visual_warnings(render_meta: Dict[str, Any], vcfg: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Collect and re-verify global + local panel visual warnings and soft warnings."""
    min_color = float(vcfg.get("minColorHistCorr", 0.65))
    min_tex = float(vcfg.get("minTextureRatio", 0.45))
    min_gray = float(vcfg.get("minGrayCorr", 0.55))
    min_wm_edge = float(vcfg.get("minWmRobustEdgeCorr", 0.50))
    max_tex_warn = float(vcfg.get("maxTextureRatioWarn", 2.8))
    p_min_c = float(vcfg.get("localPanelMinColorHistCorr", 0.60))
    p_min_t = float(vcfg.get("localPanelMinTextureRatio", 0.40))
    p_min_g = float(vcfg.get("localPanelMinGrayCorr", 0.50))

    vis_warns: List[str] = []
    soft_warns: List[str] = []
    for k in ("visualFidelityWarnings", "localPanelWarnings"):
        for w in render_meta.get(k) or []:
            ws = str(w).strip()
            if ws and ws not in vis_warns:
                vis_warns.append(ws)
    for k in ("visualSoftWarnings", "localPanelSoftWarnings"):
        for w in render_meta.get(k) or []:
            ws = str(w).strip()
            if ws and ws not in soft_warns:
                soft_warns.append(ws)

    def _check_block(m: Dict[str, Any], mc: float, mt: float, mg: float, tag: str) -> None:
        c_v, t_v, g_v = m.get("colorHistCorr"), m.get("textureRatio"), m.get("grayCorr")
        wm_d = bool(m.get("watermarkDetected"))
        wm_g, wm_e, wm_t = m.get("wmRobustGrayCorr"), m.get("wmRobustEdgeCorr"), m.get("wmRobustTextureRatio")
        wm_s_ok = wm_d and (
            (isinstance(wm_g, (int, float)) and float(wm_g) >= mg)
            or (isinstance(wm_e, (int, float)) and float(wm_e) >= min_wm_edge)
        )
        wm_t_ok = wm_d and isinstance(wm_t, (int, float)) and float(wm_t) >= mt
        if isinstance(c_v, (int, float)) and float(c_v) < mc and not any(f"{tag}LOW_COLOR_FIDELITY" in w for w in vis_warns):
            vis_warns.append(f"{tag}LOW_COLOR_FIDELITY(colorHistCorr={float(c_v):.3f}<{mc:.2f})")
        if isinstance(t_v, (int, float)) and float(t_v) < mt and not wm_t_ok and not any(f"{tag}OVER_SMOOTHED_OR_SPARSE" in w for w in vis_warns):
            vis_warns.append(f"{tag}OVER_SMOOTHED_OR_SPARSE(textureRatio={float(t_v):.2f}<{mt:.2f})")
        if isinstance(t_v, (int, float)) and float(t_v) > max_tex_warn and not any(f"{tag}HIGH_TEXTURE_RATIO" in w for w in soft_warns):
            soft_warns.append(f"{tag}HIGH_TEXTURE_RATIO(textureRatio={float(t_v):.2f}>{max_tex_warn:.2f})")
        if isinstance(g_v, (int, float)) and float(g_v) < mg and not wm_s_ok and not any(f"{tag}LOW_STRUCTURAL_CORR" in w for w in vis_warns):
            vis_warns.append(f"{tag}LOW_STRUCTURAL_CORR(grayCorr={float(g_v):.3f}<{mg:.2f})")

    _check_block(render_meta, min_color, min_tex, min_gray, "")
    for pm in render_meta.get("panelMetrics") or []:
        if not isinstance(pm, dict):
            continue
        for w in pm.get("warnings") or []:
            ws = str(w).strip()
            if ws and ws not in vis_warns:
                vis_warns.append(ws)
        for sw in pm.get("softWarnings") or []:
            sws = str(sw).strip()
            if sws and sws not in soft_warns:
                soft_warns.append(sws)
        pname = str(pm.get("panel") or pm.get("name") or "panel")
        _check_block(pm, p_min_c, p_min_t, p_min_g, f"[PANEL:{pname}] ")
    return vis_warns, soft_warns


def evaluate_acceptance_gate(
    render_meta: Dict[str, Any],
    *,
    exception: Optional[Dict[str, Any]] = None,
    allow_draft: bool = False,
    gate_cfg: Optional[Dict[str, Any]] = None,
    require_fixed_crop: bool = True,
    enforcement_override: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Hard gate unifying 7 mechanical metrics, structural audit rules, visual fidelity + local
    panel metrics, fixed crop calibration, configurable enforcement modes, and exceptions."""
    full_cfg = gate_cfg or load_gate_config()
    vcfg = full_cfg.get("visualFidelity") or {}
    scfg = full_cfg.get("structural") or {}
    ecfg = full_cfg.get("exportLegibility") or {}
    enforcement = dict(DEFAULT_THRESHOLDS["enforcement"])
    for src_map in (full_cfg.get("enforcement"), enforcement_override):
        if isinstance(src_map, dict):
            for ek, ev in src_map.items():
                mode = str(ev or "").strip().lower()
                if mode in ("hard", "warn", "off"):
                    enforcement[ek] = mode

    mech_fails = {
        k: int(render_meta.get(k) or 0)
        for k in MECHANICAL_KEYS
        if int(render_meta.get(k) or 0) > 0
    }

    soft_warns: List[str] = []
    struct_audit = render_meta.get("structuralAudit") if isinstance(render_meta.get("structuralAudit"), dict) else {}
    raw_struct: List[str] = [str(w).strip() for w in (struct_audit.get("warnings") or []) if str(w).strip()]
    sm = struct_audit.get("metrics") if isinstance(struct_audit.get("metrics"), dict) else {}
    max_nest_lim = int(scfg.get("maxBorderedContainerNestingDepth", 1))
    max_area_lim = float(scfg.get("maxContainerAreaRatio", 0.65))
    min_fs_px_lim = float(scfg.get("minFontSizePx", 8.0))
    min_fs_pt_lim = float(ecfg.get("minAcceptablePt", 5.0))
    min_lw_lim = float(scfg.get("minLineWidthPx", 0.5))
    if isinstance(sm.get("borderedContainerNestingDepth"), (int, float)) and int(sm["borderedContainerNestingDepth"]) > max_nest_lim:
        if not any(_struct_warning_rule_key(w) == "structuralNesting" for w in raw_struct):
            raw_struct.append(f"STRUCT_CONTAINER_NESTING({int(sm['borderedContainerNestingDepth'])}>{max_nest_lim})")
    if isinstance(sm.get("containerAreaRatio"), (int, float)) and float(sm["containerAreaRatio"]) > max_area_lim:
        if not any(_struct_warning_rule_key(w) == "structuralContainerArea" for w in raw_struct):
            raw_struct.append(f"STRUCT_CONTAINER_AREA({float(sm['containerAreaRatio']):.2f}>{max_area_lim:.2f})")
    if isinstance(sm.get("minFontSizePx"), (int, float)) and float(sm["minFontSizePx"]) < min_fs_px_lim:
        if not any(w.startswith(("STRUCT_MIN_FONT_PX", "STRUCT_MIN_FONT(")) for w in raw_struct):
            raw_struct.append(f"STRUCT_MIN_FONT_PX({float(sm['minFontSizePx'])}px<{min_fs_px_lim}px)")
    if isinstance(sm.get("minFontSizePtAtTargetColumn"), (int, float)) and float(sm["minFontSizePtAtTargetColumn"]) < min_fs_pt_lim:
        if not any(w.startswith("STRUCT_MIN_FONT_PT") for w in raw_struct):
            raw_struct.append(f"STRUCT_MIN_FONT_PT({float(sm['minFontSizePtAtTargetColumn'])}pt<{min_fs_pt_lim}pt)")
    if isinstance(sm.get("minLineWidthPx"), (int, float)) and float(sm["minLineWidthPx"]) < min_lw_lim:
        if not any(_struct_warning_rule_key(w) == "structuralLineWidth" for w in raw_struct):
            raw_struct.append(f"STRUCT_MIN_LINE_WIDTH({float(sm['minLineWidthPx'])}px<{min_lw_lim}px)")

    struct_warns_kept: List[str] = []
    struct_blocking: List[str] = []
    for sw in raw_struct:
        mode = enforcement.get(_struct_warning_rule_key(sw), "hard")
        if mode == "off":
            continue
        struct_warns_kept.append(sw)
        if mode == "hard":
            struct_blocking.append(sw)
        elif sw not in soft_warns:
            soft_warns.append(sw)

    crop_cal = render_meta.get("cropCalibration") if isinstance(render_meta.get("cropCalibration"), dict) else {}
    crop_fixed = crop_cal.get("fixed", True) is not False
    has_compare = bool(
        any(isinstance(render_meta.get(k), (int, float)) for k in ("colorHistCorr", "textureRatio", "grayCorr", "mae"))
        or (render_meta.get("visualFidelityWarnings") or [])
        or (render_meta.get("localPanelWarnings") or [])
        or (render_meta.get("panelMetrics") or [])
        or str(render_meta.get("comparePath") or "").strip()
        or str(crop_cal.get("source") or "") not in ("", "no_compare")
    )

    vis_warns_kept: List[str] = []
    vis_blocking: List[str] = []
    if has_compare:
        raw_vis, raw_vis_soft = _collect_visual_warnings(render_meta, vcfg)
        for sw in raw_vis_soft:
            if sw not in soft_warns:
                soft_warns.append(sw)
        vis_mode = enforcement.get("visualFidelity", "hard")
        if vis_mode != "off":
            vis_warns_kept = list(raw_vis)
            if vis_mode == "hard":
                vis_blocking = list(raw_vis)
            else:
                for w in raw_vis:
                    if w not in soft_warns:
                        soft_warns.append(w)

    blocking_reasons: List[str] = []
    err_code = ""
    exc_used: Optional[Dict[str, Any]] = None

    if require_fixed_crop and not crop_fixed:
        crop_msg = crop_cal.get("warning") or "Ad-hoc CLI --compare-crop is non-fixed calibration and cannot enter built-in library."
        if allow_draft:
            if crop_msg not in soft_warns:
                soft_warns.append(crop_msg)
        else:
            err_code = "ERR_NON_FIXED_CROP"
            blocking_reasons.append(crop_msg)

    if mech_fails and not allow_draft:
        err_code = err_code or "ERR_TEMPLATE_GATE"
        blocking_reasons.append(f"Mechanical/geometric defects present: {mech_fails}")

    if (struct_blocking or vis_blocking) and not allow_draft:
        if exception is not None:
            ok_exc, exc_err, norm_exc = validate_exception_record(exception)
            if ok_exc and norm_exc is not None:
                norm_exc["warningCodes"] = list(struct_blocking) + list(vis_blocking)
                exc_used = norm_exc
            else:
                err_code = err_code or "ERR_EXCEPTION_INCOMPLETE"
                blocking_reasons.append(exc_err)
        else:
            if struct_blocking:
                err_code = err_code or "ERR_STRUCTURAL_GATE"
                blocking_reasons.append(f"Structural gate violations ({len(struct_blocking)}): {'; '.join(struct_blocking)}")
            if vis_blocking:
                err_code = err_code or "ERR_VISUAL_FIDELITY_GATE"
                blocking_reasons.append(f"Unresolved visual fidelity warnings ({len(vis_blocking)}): {'; '.join(vis_blocking)}")

    passed = len(blocking_reasons) == 0
    if allow_draft and not crop_fixed:
        status = "draft_non_fixed_crop"
    elif allow_draft and (mech_fails or struct_blocking or vis_blocking):
        status = "pending_review"
    elif not passed:
        status = "rejected"
    elif exc_used is not None:
        status = "verified_with_exception"
    else:
        status = "verified"

    return {
        "passed": passed, "status": status, "code": "" if passed else (err_code or "ERR_TEMPLATE_GATE"),
        "enforcement": enforcement, "mechanicalFailures": mech_fails,
        "structuralWarnings": struct_warns_kept, "structuralFailures": struct_blocking,
        "visualWarnings": vis_warns_kept, "softWarnings": soft_warns,
        "cropFixed": bool(crop_fixed), "cropCalibration": crop_cal,
        "exception": exc_used, "structuralAudit": struct_audit, "blockingReasons": blocking_reasons,
    }
