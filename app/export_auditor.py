"""Export Target-Width Font Legibility Auditor (Task F3).

Inspects every visible <text> element in an exported SVG (accounting for ancestor SVG
scale/matrix transforms) and computes exact printed font sizes in points (pt) at
publication column widths (single-column 89 mm, NSFC 154 mm, full-width 183 mm).
"""
from __future__ import annotations

import logging
import math
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Tuple

from acceptance_gate import load_gate_config, resolve_profile_column_spec

LOGGER = logging.getLogger("scifigure.export_auditor")

_PT_PER_MM = 72.0 / 25.4
_DEFAULT_TARGETS = [
    {"id": "nature_1col", "label": "单栏 89mm", "widthMm": 89.0},
    {"id": "nsfc_a4", "label": "通栏 154mm", "widthMm": 154.0},
    {"id": "nature_2col", "label": "通栏 183mm", "widthMm": 183.0},
]


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[1].lower() if "}" in tag else tag.lower()


def _parse_viewbox(root: ET.Element) -> Tuple[float, float]:
    vb = (root.attrib.get("viewBox") or "").strip()
    if vb:
        parts = [p for p in re.split(r"[\s,]+", vb) if p]
        if len(parts) == 4:
            try:
                return max(10.0, float(parts[2])), max(10.0, float(parts[3]))
            except ValueError as exc:
                LOGGER.debug("Invalid viewBox %r: %s", vb, exc)
    w_s = re.sub(r"[^\d.]", "", str(root.attrib.get("width") or "900")) or "900"
    h_s = re.sub(r"[^\d.]", "", str(root.attrib.get("height") or "540")) or "540"
    return max(10.0, float(w_s)), max(10.0, float(h_s))


def _transform_scale_factor(transform_str: str) -> float:
    """Estimate isotropic vertical scale factor contributed by an SVG transform attribute."""
    if not transform_str:
        return 1.0
    factor = 1.0
    for m in re.finditer(r"(scale|matrix)\s*\(([^)]+)\)", transform_str, re.I):
        fn = m.group(1).lower()
        nums: List[float] = []
        for tok in re.split(r"[\s,]+", m.group(2).strip()):
            if not tok:
                continue
            try:
                nums.append(float(tok))
            except ValueError as exc:
                LOGGER.debug("Skip non-numeric transform token %r: %s", tok, exc)
        if fn == "scale" and nums:
            sy = abs(nums[1]) if len(nums) >= 2 else abs(nums[0])
            if sy > 1e-4:
                factor *= sy
        elif fn == "matrix" and len(nums) >= 4:
            sy = math.hypot(nums[2], nums[3])
            if sy > 1e-4:
                factor *= sy
    return factor


def _extract_font_size_px(elem: ET.Element, inherited_fs: float) -> float:
    raw = elem.attrib.get("font-size")
    if not raw:
        st = elem.attrib.get("style") or ""
        m = re.search(r"font-size\s*:\s*([^;]+)", st, re.I)
        if m:
            raw = m.group(1).strip()
    if raw:
        m_num = re.match(r"^\s*([\d.]+)\s*(px|pt|em|%)?", str(raw), re.I)
        if m_num:
            val = float(m_num.group(1))
            unit = (m_num.group(2) or "px").lower()
            if unit == "pt":
                return val * (96.0 / 72.0)
            if unit == "em":
                return val * inherited_fs
            if unit == "%":
                return inherited_fs * (val / 100.0)
            return val
    return inherited_fs


def audit_svg_export_legibility(svg_text: str, venue_spec: str = "", style_profile: str = "") -> Dict[str, Any]:
    """Audit printed font legibility across 89 mm (1-col), 154 mm (A4), and 183 mm (2-col) widths."""
    cfg = load_gate_config().get("exportLegibility") or {}
    min_ok_pt = float(cfg.get("minAcceptablePt", 5.0))
    rec_pt = float(cfg.get("recommendedPt", 7.0))
    col_spec = resolve_profile_column_spec(style_profile=style_profile, venue_spec=venue_spec)
    eff_venue = col_spec["venueSpec"]

    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        return {
            "ok": False,
            "passed": False,
            "error": f"SVG parse failed: {exc}",
            "summary": "SVG 解析失败，无法检查导出字号可读性",
            "targets": [],
            "offendingTexts": [],
        }

    vw, vh = _parse_viewbox(root)
    texts: List[Dict[str, Any]] = []

    def walk(node: ET.Element, scale_acc: float, inh_fs: float) -> None:
        tag = _local_tag(node.tag)
        if tag in ("defs", "clippath", "mask", "symbol", "pattern", "metadata", "title", "desc"):
            return
        if node.attrib.get("display") == "none" or node.attrib.get("data-hidden") == "1":
            return
        if node.attrib.get("visibility") == "hidden":
            return
        cur_scale = scale_acc * _transform_scale_factor(node.attrib.get("transform") or "")
        cur_fs = _extract_font_size_px(node, inh_fs)
        if tag == "text":
            txt = " ".join("".join(node.itertext()).split()).strip()
            if txt:
                # Check if tspans specify smaller font sizes
                eff_px = cur_fs * cur_scale
                for ts in node.iter():
                    if _local_tag(ts.tag) == "tspan":
                        ts_fs = _extract_font_size_px(ts, cur_fs)
                        eff_px = min(eff_px, ts_fs * cur_scale)
                texts.append({"text": txt[:40], "fontPx": round(eff_px, 2)})
            return
        for ch in list(node):
            walk(ch, cur_scale, cur_fs)

    walk(root, 1.0, 12.0)

    if not texts:
        return {
            "ok": True,
            "passed": True,
            "venueSpec": eff_venue,
            "styleProfile": style_profile or "",
            "targetColumnMm": col_spec["widthMm"],
            "viewBox": [vw, vh],
            "textCount": 0,
            "minFontPx": None,
            "minFontSizePtAtTargetColumn": None,
            "minAcceptablePt": min_ok_pt,
            "recommendedPt": rec_pt,
            "targets": [
                {"id": t["id"], "label": t["label"], "widthMm": t["widthMm"], "minPt": None, "status": "pass", "belowMinCount": 0, "belowRecCount": 0}
                for t in _DEFAULT_TARGETS
            ],
            "offendingTexts": [],
            "summary": "当前画布无文字元素（0 处字号告警）",
        }

    texts.sort(key=lambda r: r["fontPx"])
    min_px = texts[0]["fontPx"]
    targets_out: List[Dict[str, Any]] = []
    active_passed = True
    active_min_pt = None

    for t in _DEFAULT_TARGETS:
        width_pt = t["widthMm"] * _PT_PER_MM
        ratio = width_pt / max(vw, 1.0)
        min_pt = round(min_px * ratio, 2)
        below_min = sum(1 for r in texts if r["fontPx"] * ratio < min_ok_pt)
        below_rec = sum(1 for r in texts if r["fontPx"] * ratio < rec_pt)
        status = "fail" if below_min > 0 else ("warn" if below_rec > 0 else "pass")
        if t["id"] == eff_venue:
            active_min_pt = min_pt
            if below_min > 0:
                active_passed = False
        targets_out.append({
            "id": t["id"],
            "label": t["label"],
            "widthMm": t["widthMm"],
            "minPt": min_pt,
            "status": status,
            "belowMinCount": below_min,
            "belowRecCount": below_rec,
        })

    # Build top offending texts list with pt sizes at 89mm and 183mm
    r89 = (89.0 * _PT_PER_MM) / max(vw, 1.0)
    r183 = (183.0 * _PT_PER_MM) / max(vw, 1.0)
    offending = []
    for item in texts[:12]:
        pt89 = round(item["fontPx"] * r89, 2)
        pt183 = round(item["fontPx"] * r183, 2)
        if pt89 < rec_pt or pt183 < rec_pt:
            offending.append({
                "text": item["text"],
                "fontPx": item["fontPx"],
                "ptAt89mm": pt89,
                "ptAt183mm": pt183,
            })

    t89 = next(t for t in targets_out if t["id"] == "nature_1col")
    t183 = next(t for t in targets_out if t["id"] == "nature_2col")
    summary = (
        f"共检测 {len(texts)} 处文字（最小 {min_px}px）："
        f"单栏 89mm 最小 {t89['minPt']}pt（{'偏小' if t89['status'] == 'fail' else ('偏紧' if t89['status'] == 'warn' else '清晰')}），"
        f"通栏 183mm 最小 {t183['minPt']}pt（{'偏小' if t183['status'] == 'fail' else ('偏紧' if t183['status'] == 'warn' else '清晰')}）。"
    )
    return {
        "ok": True,
        "passed": active_passed,
        "venueSpec": eff_venue,
        "styleProfile": style_profile or "",
        "targetColumnMm": col_spec["widthMm"],
        "viewBox": [round(vw, 1), round(vh, 1)],
        "textCount": len(texts),
        "minFontPx": min_px,
        "minFontSizePtAtTargetColumn": active_min_pt,
        "minAcceptablePt": min_ok_pt,
        "recommendedPt": rec_pt,
        "targets": targets_out,
        "offendingTexts": offending,
        "summary": summary,
    }
