"""Static XML audit and post-render visual/geometry gate evaluator for render_svg_figure.py."""
from __future__ import annotations

import colorsys
import logging
import os
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

LOGGER = logging.getLogger("scifigure.render_audit")

ALLOWED_SLASH = re.compile(
    r"(TCP/IP|HTTP/HTTPS|I/O|RGB/IR|[A-Za-z0-9α-ωΑ-Ωμ°²³\u4e00-\u9fff]{1,8}\s*/\s*[A-Za-z0-9α-ωΑ-Ωμ°²³\u4e00-\u9fff]{1,8})",
    re.I,
)
DIR_LAYOUT_WORD_RE = re.compile(r"(左翼|右翼|左侧|右侧|左边|右边|上方|下方)")


def _is_chromatic_hex(color: str) -> bool:
    c = (color or "").strip().lower()
    if not re.match(r"^#[0-9a-f]{6}$", c):
        return False
    r, g, b = int(c[1:3], 16) / 255.0, int(c[3:5], 16) / 255.0, int(c[5:7], 16) / 255.0
    _, s, v = colorsys.rgb_to_hsv(r, g, b)
    return s > 0.12 and v < 0.985


def _cjk_equiv_len(text: str) -> float:
    total = 0.0
    for ch in text.strip():
        if ord(ch) > 127:
            total += 1.0
        elif not ch.isspace():
            total += 0.5
        else:
            total += 0.25
    return total


def audit_svg_source(svg_content: str, max_chars_per_node: int = 16, max_arrow_chars: int = 5, style: str = "classic"):
    """Static XML inspection for gloss gradients, drop shadows, pill spam, colored shape spam, long text/arrow labels, and text punctuation."""
    root = ET.fromstring(svg_content)
    is_composite = (style == "composite")
    gloss_hits: List[str] = []
    pill_hits: List[str] = []
    punct_hits: List[str] = []
    color_boxes: List[str] = []
    stripe_hits: List[str] = []
    dashed_boxes: List[str] = []
    long_text_hits: List[str] = []
    long_arrow_hits: List[str] = []
    dir_word_hits: List[str] = []
    verbose_label_hits: List[str] = []

    def walk(elem: ET.Element, in_graphic: bool = False) -> None:
        tag = elem.tag.split("}")[-1]
        role = elem.attrib.get("data-role", "")
        is_graphic = in_graphic or (role in ("graphic", "mesh"))
        if tag in ("radialGradient", "linearGradient", "feDropShadow"):
            if not is_composite:
                gloss_hits.append(f"<{tag} id='{elem.attrib.get('id', '')}'>")
        elif tag == "rect":
            try:
                rx = float(elem.attrib.get("rx", "0"))
                w = float(elem.attrib.get("width", "0"))
                h = float(elem.attrib.get("height", "999"))
                fill_val = elem.attrib.get("fill", "none").strip().lower()
                if (not is_composite) and rx >= 10.0 and h <= 52.0:
                    pill_hits.append(f"rect(rx={rx:g}, h={h:g})")
                if not is_graphic and elem.attrib.get("stroke-dasharray", "").strip():
                    dashed_boxes.append(f"dashed({w:g}x{h:g})")
                if fill_val not in ("none", "#ffffff", "white", "transparent"):
                    if (not is_graphic and 1.5 <= w <= 16.0 and h >= 28.0) or (1.5 <= w <= 12.0 and h >= 56.0):
                        stripe_hits.append(f"v-stripe({w:g}x{h:g}, fill={elem.attrib.get('fill')})")
                    elif (not is_graphic and 1.5 <= h <= 16.0 and w >= 28.0) or (1.5 <= h <= 12.0 and w >= 60.0):
                        stripe_hits.append(f"h-stripe({w:g}x{h:g}, fill={elem.attrib.get('fill')})")
                if not is_graphic and w >= 52.0 and h >= 18.0 and _is_chromatic_hex(elem.attrib.get("fill", "")):
                    color_boxes.append(f"rect({w:g}x{h:g}, fill={elem.attrib.get('fill')})")
            except ValueError as exc:
                LOGGER.debug("Skipping non-numeric rect attribute during SVG audit: %s", exc)
        elif tag == "line":
            try:
                if (
                    not is_graphic
                    and not elem.attrib.get("marker-end")
                    and not elem.attrib.get("marker-start")
                ):
                    sw = float(elem.attrib.get("stroke-width", "1"))
                    x1 = float(elem.attrib.get("x1", "0"))
                    y1 = float(elem.attrib.get("y1", "0"))
                    x2 = float(elem.attrib.get("x2", "0"))
                    y2 = float(elem.attrib.get("y2", "0"))
                    seg_len = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
                    if sw >= 3.2 and seg_len >= 24.0:
                        stripe_hits.append(f"edge-line(sw={sw:g}, len={seg_len:.0f})")
            except ValueError as exc:
                LOGGER.debug("Skipping non-numeric line attribute during SVG audit: %s", exc)
        elif tag in ("ellipse", "circle"):
            try:
                if not is_graphic and _is_chromatic_hex(elem.attrib.get("fill", "")):
                    r_val = float(elem.attrib.get("r", elem.attrib.get("rx", "0")))
                    if r_val >= 20.0:
                        color_boxes.append(f"{tag}(r={r_val:g}, fill={elem.attrib.get('fill')})")
            except ValueError as exc:
                LOGGER.debug("Skipping non-numeric ellipse/circle attribute during SVG audit: %s", exc)
        elif tag == "text":
            txt = "".join(elem.itertext()).strip()
            if (not is_composite) and ("·" in txt or "・" in txt):
                punct_hits.append(f"middot:'{txt}'")
            if "/" in ALLOWED_SLASH.sub("", txt):
                punct_hits.append(f"slash:'{txt}'")
            if "•" in txt or "？" in txt or "。" in txt:
                punct_hits.append(f"prose-punct:'{txt}'")
            if any(ch in txt for ch in ("「", "」", "『", "』")):
                punct_hits.append(f"corner-bracket:'{txt}'")
            if DIR_LAYOUT_WORD_RE.search(txt):
                dir_word_hits.append(f"dir-word:'{txt}'")
            if (
                max_arrow_chars is not None
                and elem.attrib.get("data-role") == "arrow-label"
                and _cjk_equiv_len(txt) > max_arrow_chars
            ):
                long_arrow_hits.append(f"'{txt}'({_cjk_equiv_len(txt):.1f}>{max_arrow_chars})")
            if (
                max_chars_per_node is not None
                and not is_graphic
                and elem.attrib.get("data-role") != "caption"
                and _cjk_equiv_len(txt) > max_chars_per_node
            ):
                long_text_hits.append(f"'{txt[:22]}'({_cjk_equiv_len(txt):.1f}>{max_chars_per_node})")
            if is_composite and not is_graphic and elem.attrib.get("data-role") != "caption":
                cjk_len = _cjk_equiv_len(txt)
                if ("：" in txt and not re.match(r"^(Step\s*\d+|步骤\s*\d+|环境信息)", txt, re.I) and cjk_len > 11.0):
                    verbose_label_hits.append(f"colon-prose:'{txt[:20]}'")
                elif ("（" in txt and "）" in txt and cjk_len > 13.0):
                    verbose_label_hits.append(f"paren-prose:'{txt[:20]}'")
        for child in elem:
            walk(child, is_graphic)

    walk(root, False)
    return (
        gloss_hits, pill_hits, punct_hits, color_boxes, stripe_hits,
        dashed_boxes, long_text_hits, long_arrow_hits, dir_word_hits, verbose_label_hits,
    )


def evaluate_and_report_gates(
    png_abs: str,
    dims: Dict[str, Any],
    static_hits: Tuple[List[str], ...],
    *,
    print_cm: float,
    gray_out: Optional[str],
    strict: bool,
    style: str,
    is_composite: bool,
    max_color_boxes: Optional[int],
    max_text_nodes: Optional[int],
    min_print_pt: Optional[float],
    eff_max_dashed: Optional[int],
    max_box_lines: Optional[int],
    max_box_chars: Optional[int],
    max_arrow_chars: Optional[int],
    min_aspect: Optional[float],
    min_nonwhite: Optional[float],
    min_text_nodes: Optional[int],
    max_text_boxes: Optional[int],
) -> bool:
    """Compute rendered pixel metrics, print audit summary, and return gate pass/fail."""
    (
        gloss_hits, pill_hits, punct_hits, color_boxes, stripe_hits,
        dashed_boxes, long_text_hits, long_arrow_hits, dir_word_hits, verbose_label_hits,
    ) = static_hits

    im = Image.open(png_abs).convert("RGB")
    gray = im.convert("L")
    if gray_out:
        os.makedirs(os.path.dirname(os.path.abspath(gray_out)), exist_ok=True)
        gray.save(gray_out)

    garr = np.array(gray)
    hsv = np.array(im.convert("HSV"))
    ink_mask = garr < 245
    non_white = float(np.mean(ink_mask)) * 100.0
    dark_ink = float(np.mean(garr < 100)) * 100.0
    harsh_black = float(np.mean(garr < 60)) * 100.0
    aspect_ratio = dims["w"] / max(dims["h"], 1.0)
    ys, xs = np.where(ink_mask)
    if len(xs) > 0:
        bx_cov = float(xs.max() - xs.min() + 1) / max(im.width, 1) * 100.0
        by_cov = float(ys.max() - ys.min() + 1) / max(im.height, 1) * 100.0
    else:
        bx_cov, by_cov = 0.0, 0.0
    cell_thr = 0.03 if is_composite else 0.015
    h_px, w_px = ink_mask.shape
    grid_occ = 0
    for gr in range(3):
        for gc in range(4):
            sub = ink_mask[gr * h_px // 3 : (gr + 1) * h_px // 3, gc * w_px // 4 : (gc + 1) * w_px // 4]
            if sub.size > 0 and float(np.mean(sub)) >= cell_thr:
                grid_occ += 1

    neon_s = 205 if is_composite else 170
    neon_v = 200 if is_composite else 165
    neon_cap = 2.0 if is_composite else 1.5
    hi_sat = float(np.mean((hsv[:, :, 1] > neon_s) & (hsv[:, :, 2] > neon_v))) * 100.0
    g_std = float(np.std(garr[ink_mask])) if np.any(ink_mask) else 0.0
    eq_dpi = im.width / (print_cm / 2.54)
    printed_min_pt = dims["minFs"] * 0.75 * ((print_cm / 2.54) * 96.0 / max(dims["w"], 1.0))

    eff_min_nw = min_nonwhite if min_nonwhite is not None else (16.0 if is_composite else 8.0)
    eff_min_nodes = min_text_nodes if min_text_nodes is not None else (16 if is_composite else 8)
    portrait_fail = (min_aspect is not None and aspect_ratio < min_aspect)
    sparse_canvas_fail = (bx_cov < 72.0 or by_cov < 68.0)
    hollow_layout_fail = (grid_occ < 8)
    sparse_content_fail = (non_white < eff_min_nw or dims["textCount"] < eff_min_nodes)

    box_spam = (max_color_boxes is not None and len(color_boxes) > max_color_boxes)
    node_spam = (max_text_nodes is not None and dims["textCount"] > max_text_nodes)
    font_small = (min_print_pt is not None and printed_min_pt < min_print_pt)
    dashed_spam = (eff_max_dashed is not None and len(dashed_boxes) > eff_max_dashed)
    box_overflow = [
        f"'{b['title']}'({b['lines']}L,{b['chars']}ch)"
        for b in dims.get("boxDensityHits", [])
        if (max_box_lines is not None and b["lines"] > max_box_lines)
        or (max_box_chars is not None and b["chars"] > max_box_chars)
    ]
    all_stripes = [] if is_composite else (stripe_hits + dims.get("domStripes", []))
    bad_dashed = dims.get("isolatedDashed", []) + ([] if is_composite else dims.get("nestedDashed", []))
    unlanded_arrows = [] if is_composite else dims.get("unlandedArrows", [])
    isolated_nodes = [] if is_composite else dims.get("isolatedNodes", [])
    collinear_overlaps = dims.get("collinearOverlaps", [])
    floating_icons = [] if is_composite else dims.get("floatingIcons", [])
    icon_label_hits = dims.get("iconLabelHits", [])
    tight_pads = [] if is_composite else dims.get("tightPads", [])
    skew_arrows = [] if is_composite else dims.get("skewArrows", [])
    eff_max_text_boxes = max_text_boxes if max_text_boxes is not None else 6
    box_soup_hits = dims.get("nestedSamples", []) if (is_composite and dims.get("nestedCardCount", 0) > 6) else []
    text_box_soup = dims.get("allSmallTextBoxes", []) if (is_composite and len(dims.get("allSmallTextBoxes", [])) > eff_max_text_boxes) else []
    rounded_box_soup = dims.get("roundedTextRects", []) if (is_composite and len(dims.get("roundedTextRects", [])) > 5) else []
    box_hue_clutter = dims.get("boxHueFamilies", []) if (is_composite and len(dims.get("boxHueFamilies", [])) >= 2) else []
    skel_hue_clutter = dims.get("skelHueFamilies", []) if (is_composite and len(dims.get("skelHueFamilies", [])) >= 3) else []
    chrom_text_ratio = float(dims.get("chromTextRatio", 0.0))
    text_hue_families = dims.get("textHueFamilies", [])
    text_color_rainbow = is_composite and (chrom_text_ratio > 0.15 or len(text_hue_families) >= 2)
    broken_images = dims.get("brokenImages", [])
    fat_slab_hits = dims.get("fatSlabs", []) if is_composite else []
    outlined_text = bool(dims.get("outlinedText", False))

    print(f"Rendered: {os.path.basename(png_abs)} [style={style}]")
    print(f"  Pixels: {im.width}x{im.height} | Aspect: {aspect_ratio:.2f} | eqDPI@{print_cm}cm: {eq_dpi:.0f} | TextNodes: {dims['textCount']} | MinPt: {printed_min_pt:.1f}")
    print(f"  NonWhite: {non_white:.1f}% | BBox: {bx_cov:.0f}%x{by_cov:.0f}% | GridOcc: {grid_occ}/12 | InkDark: {dark_ink:.2f}% | HarshBlk: {harsh_black:.2f}% | NeonSat: {hi_sat:.2f}% | GrayStd: {g_std:.1f} | ColorBoxes: {len(color_boxes)} | DashedBoxes: {len(dashed_boxes)} | NestedCards: {dims.get('nestedCardCount', 0)} | TextBoxes: {len(dims.get('allSmallTextBoxes', []))} | RoundedTextBoxes: {len(dims.get('roundedTextRects', []))} | ChromText: {chrom_text_ratio*100:.1f}%({len(text_hue_families)}h) | BoxHues: {len(dims.get('boxHueFamilies', []))} | SkelHues: {len(dims.get('skelHueFamilies', []))} | BrokenImgs: {len(broken_images)}")
    if is_composite and dark_ink > 7.5:
        print(f"    [WARN INK-HEAVY] Dark-ink pixels (L<100) = {dark_ink:.2f}% > 7.5%")
    elif is_composite and dark_ink < 1.1:
        print(f"    [WARN INK-WASHED] Dark-ink pixels (L<100) = {dark_ink:.2f}% < 1.1%")
    if min_aspect is not None and not portrait_fail and aspect_ratio < 1.40:
        print(f"    [WARN NARROW-ASPECT] Aspect ratio {aspect_ratio:.2f} is below recommended landscape range 1.45-1.90.")
    if is_composite and not sparse_content_fail and (non_white < 22.0 or dims["textCount"] < 26):
        print(f"    [WARN SPARSE-COMPOSITE] Composite figure looks light (NonWhite={non_white:.1f}%, TextNodes={dims['textCount']}).")
    print(f"  Gates -> Portrait: {int(portrait_fail)}, SparseCanvas: {int(sparse_canvas_fail)}, HollowLayout: {int(hollow_layout_fail)}, SparseContent: {int(sparse_content_fail)}, BrokenImg: {len(broken_images)}, Clipped: {len(dims['clipped'])}, Overlaps: {len(dims['overlaps'])}, LineTextHits: {len(dims['lineTextHits'])}, LineOverlap: {len(collinear_overlaps)}, SkewArrows: {len(skew_arrows)}, UnlandedArrows: {len(unlanded_arrows)}, IsolatedNodes: {len(isolated_nodes)}, FloatingIcons: {len(floating_icons)}, DirWords: {len(dir_word_hits)}, TightPad: {len(tight_pads)}, LongText: {len(long_text_hits)}, VerboseLabel: {len(verbose_label_hits)}, BoxSoup: {len(box_soup_hits)}, TextBoxSoup: {len(text_box_soup)}, RoundedBoxSoup: {len(rounded_box_soup)}, TextColorRainbow: {int(text_color_rainbow)}, BoxHueClutter: {len(box_hue_clutter)}, SkelHueClutter: {len(skel_hue_clutter)}, FatSlab: {len(fat_slab_hits)}, ArrowLabel: {len(long_arrow_hits)}, BoxOverflow: {len(box_overflow)}, EdgeStripe: {len(all_stripes)}, BadDashed: {len(bad_dashed)}, DashedSpam: {int(dashed_spam)}, Gloss/Shadow: {len(gloss_hits)}, PillSpam: {len(pill_hits)}, Punct: {len(punct_hits)}, OutlinedText: {int(outlined_text)}, ColorBoxSpam: {int(box_spam)}, FontSmall: {int(font_small)}")

    fail_msgs = [
        (broken_images, f"[FAIL BROKEN-IMAGE] {broken_images[:5]}"),
        (portrait_fail, f"[FAIL PORTRAIT] Aspect ratio {aspect_ratio:.2f} below --min-aspect {min_aspect}"),
        (sparse_canvas_fail, f"[FAIL SPARSE-CANVAS] BBox {bx_cov:.0f}%W x {by_cov:.0f}%H"),
        (hollow_layout_fail, f"[FAIL HOLLOW-LAYOUT] Only {grid_occ}/12 grid zones occupied"),
        (sparse_content_fail, f"[FAIL SPARSE-CONTENT] NonWhite={non_white:.1f}%, TextNodes={dims['textCount']}"),
        (box_soup_hits, f"[FAIL BOX-SOUP] {box_soup_hits[:5]}"),
        (text_box_soup, f"[FAIL TEXT-BOX-SOUP] {text_box_soup[:8]}"),
        (rounded_box_soup, f"[FAIL ROUNDED-BOX-SOUP] {rounded_box_soup[:6]}"),
        (text_color_rainbow, f"[FAIL TEXT-COLOR-RAINBOW] {chrom_text_ratio*100:.1f}% across {text_hue_families}"),
        (box_hue_clutter, f"[FAIL BOX-HUE-CLUTTER] {box_hue_clutter}"),
        (skel_hue_clutter, f"[FAIL SKEL-HUE-CLUTTER] {skel_hue_clutter}"),
        (fat_slab_hits, f"[FAIL FAT-SLAB] {fat_slab_hits[:5]}"),
        (verbose_label_hits, f"[FAIL VERBOSE-LABEL] {verbose_label_hits[:5]}"),
        (skew_arrows, f"[FAIL SKEW-ARROW] {skew_arrows[:5]}"),
        (collinear_overlaps, f"[FAIL LINE-OVERLAP] {collinear_overlaps[:5]}"),
        (floating_icons, f"[FAIL FLOATING-ICON] {floating_icons[:5]}"),
        (icon_label_hits, f"[FAIL ICON-LABEL-OVERLAP] {icon_label_hits[:5]}"),
        (dir_word_hits, f"[FAIL DIR-WORD] {dir_word_hits[:5]}"),
        (unlanded_arrows, f"[FAIL UNLANDED-ARROW] {unlanded_arrows[:5]}"),
        (isolated_nodes, f"[FAIL ISOLATED-NODE] {isolated_nodes[:5]}"),
        (bad_dashed, f"[FAIL BAD-DASHED] {bad_dashed[:5]}"),
        (outlined_text, "[FAIL OUTLINED-TEXT] Zero <text> nodes alongside vector paths"),
        (long_text_hits, f"[FAIL LONG-TEXT] {long_text_hits[:5]}"),
        (long_arrow_hits, f"[FAIL ARROW-LABEL] (> {max_arrow_chars}): {long_arrow_hits[:5]}"),
        (box_overflow, f"[FAIL BOX-OVERFLOW] {box_overflow[:5]}"),
        (all_stripes, f"[FAIL EDGE-STRIPE] {all_stripes[:5]}"),
        (dashed_spam, f"[FAIL DASHED] {len(dashed_boxes)} > {eff_max_dashed}"),
        (dims["lineTextHits"], f"[FAIL LINE-TEXT] {dims['lineTextHits'][:5]}"),
        (tight_pads, f"[FAIL PAD] {tight_pads[:5]}"),
        (gloss_hits, f"[FAIL GLOSS] {gloss_hits[:5]}"),
        (pill_hits, f"[FAIL PILL] {pill_hits[:5]}"),
        (punct_hits, f"[FAIL PUNCT] {punct_hits[:5]}"),
        (hi_sat > neon_cap, f"[FAIL SAT] {hi_sat:.2f}% > {neon_cap:.2f}%"),
        (box_spam, f"[FAIL BOXES] {len(color_boxes)} > {max_color_boxes}"),
        (node_spam, f"[FAIL NODES] {dims['textCount']} > {max_text_nodes}"),
        (font_small, f"[FAIL FONT] {printed_min_pt:.1f}pt < {min_print_pt}pt"),
    ]
    for cond, msg in fail_msgs:
        if cond:
            print(f"    {msg}")

    layout_ok = (
        (not portrait_fail)
        and (not sparse_canvas_fail)
        and len(broken_images) == 0
        and len(dims["clipped"]) == 0
        and len(dims["overlaps"]) == 0
        and len(dims["lineTextHits"]) == 0
        and len(collinear_overlaps) == 0
        and len(skew_arrows) == 0
        and len(unlanded_arrows) == 0
        and len(isolated_nodes) == 0
        and len(floating_icons) == 0
        and len(icon_label_hits) == 0
        and len(tight_pads) == 0
        and (not outlined_text)
        and (not font_small)
    )
    matte_ok = (
        (not hollow_layout_fail)
        and (not sparse_content_fail)
        and len(gloss_hits) == 0
        and len(pill_hits) == 0
        and len(punct_hits) == 0
        and len(dir_word_hits) == 0
        and len(all_stripes) == 0
        and len(bad_dashed) == 0
        and len(long_text_hits) == 0
        and len(verbose_label_hits) == 0
        and len(box_soup_hits) == 0
        and len(text_box_soup) == 0
        and len(rounded_box_soup) == 0
        and (not text_color_rainbow)
        and len(box_hue_clutter) == 0
        and len(skel_hue_clutter) == 0
        and len(fat_slab_hits) == 0
        and len(long_arrow_hits) == 0
        and len(box_overflow) == 0
        and (not dashed_spam)
        and hi_sat <= neon_cap
        and (not box_spam)
        and (not node_spam)
    )
    return (layout_ok and matte_ok) if strict else layout_ok
