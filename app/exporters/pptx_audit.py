"""Self-contained native editable PPTX geometry & editability verifier."""
from __future__ import annotations

import logging
import os
from typing import List, Tuple

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

LOGGER = logging.getLogger("scifigure.pptx_audit")


def _count_pptx_slide1_objects(pptx_path: str) -> Tuple[int, int, int, float, int]:
    prs = Presentation(pptx_path)
    if len(prs.slides) == 0:
        return (0, 0, 0, 0.0, 0)
    slide = prs.slides[0]
    slide_area = float(prs.slide_width) * float(prs.slide_height)

    native_shapes = 0
    native_text = 0
    pic_count = 0
    max_pic_ratio = 0.0
    chart_count = 0

    def walk_shapes(shapes):
        nonlocal native_shapes, native_text, pic_count, max_pic_ratio, chart_count
        for sh in shapes:
            stype = sh.shape_type
            if stype == MSO_SHAPE_TYPE.GROUP:
                walk_shapes(sh.shapes)
            elif stype == MSO_SHAPE_TYPE.PICTURE:
                pic_count += 1
                ratio = (float(sh.width) * float(sh.height)) / max(slide_area, 1.0)
                if ratio > max_pic_ratio:
                    max_pic_ratio = ratio
            elif stype == MSO_SHAPE_TYPE.CHART or getattr(sh, "has_chart", False):
                chart_count += 1
                native_shapes += 1
            else:
                native_shapes += 1
                if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip():
                    native_text += 1

    walk_shapes(slide.shapes)
    return (native_shapes, native_text, pic_count, max_pic_ratio, chart_count)


def check_pptx_genuine_editable(pptx_path: str, is_schematic: bool = True) -> List[str]:
    errs: List[str] = []
    try:
        native_n, text_n, _pic_n, max_pic_r, chart_n = _count_pptx_slide1_objects(pptx_path)
    except (OSError, ValueError, KeyError) as exc:
        return [f"[BAD_PPTX] {os.path.basename(pptx_path)}: {exc}"]

    if is_schematic:
        if max_pic_r > 0.45 and native_n <= 3:
            errs.append(f"[FAKE_EDITABLE_PPTX] {os.path.basename(pptx_path)} Slide 1 is mostly raster ({max_pic_r*100:.0f}%).")
        elif native_n < 4 or text_n < 2:
            errs.append(f"[INSUFFICIENT_NATIVE_SHAPES] {os.path.basename(pptx_path)} has {native_n} shapes and {text_n} text boxes.")
    elif chart_n == 0 and (max_pic_r > 0.45 and native_n <= 2):
        errs.append(f"[FAKE_EDITABLE_CHART_PPTX] {os.path.basename(pptx_path)} has 0 native charts.")

    try:
        prs = Presentation(pptx_path)
        if len(prs.slides) > 0:
            sl = prs.slides[0]
            tboxes = []
            for sh in sl.shapes:
                if sh.shape_type == MSO_SHAPE_TYPE.TEXT_BOX and sh.has_text_frame and sh.text_frame.text.strip():
                    rot = float(getattr(sh, "rotation", 0) or 0) % 360
                    if abs(rot - 90) < 20 or abs(rot - 270) < 20:
                        cx = sh.left + sh.width / 2.0
                        cy = sh.top + sh.height / 2.0
                        l, t, r, b = cx - sh.height / 2.0, cy - sh.width / 2.0, cx + sh.height / 2.0, cy + sh.width / 2.0
                    else:
                        l, t, r, b = sh.left, sh.top, sh.left + sh.width, sh.top + sh.height
                    tboxes.append((l, t, r, b, sh.text_frame.text.strip()[:16]))
            for i in range(len(tboxes)):
                l1, t1, r1, b1, txt1 = tboxes[i]
                for j in range(i + 1, len(tboxes)):
                    l2, t2, r2, b2, txt2 = tboxes[j]
                    if min(r1, r2) - max(l1, l2) > 18000 and min(b1, b2) - max(t1, t2) > 18000:
                        errs.append(f"[PPTX_TEXT_OVERLAP] {os.path.basename(pptx_path)}: '{txt1}' vs '{txt2}'.")
    except (OSError, ValueError, KeyError) as exc:
        LOGGER.warning("PPTX overlap check skipped: %s", exc)
    return errs
