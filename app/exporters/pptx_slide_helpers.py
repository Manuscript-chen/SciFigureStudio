"""Slide post-processing helpers (connector anchoring, textbox padding trim, and semantic replacement library slides)
for svg_to_editable_pptx.py."""
from __future__ import annotations

import logging
import pathlib
import sys
import tempfile
from typing import Dict, List, Tuple

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt

LOGGER = logging.getLogger("scifigure.pptx_helpers")


def render_svg_strings_to_pngs(svg_dict: Dict[str, str], out_dir: pathlib.Path) -> Dict[str, str]:
    """Render bespoke vector icon/microplot SVGs to crisp 3x transparent PNGs for PPTX library slides."""
    exp_dir = str(pathlib.Path(__file__).resolve().parent)
    if exp_dir not in sys.path:
        sys.path.insert(0, exp_dir)
    from browser_helper import launch_headless_chromium
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    res: Dict[str, str] = {}
    with sync_playwright() as p:
        b = launch_headless_chromium(p)
        page = b.new_page(viewport={"width": 400, "height": 300}, device_scale_factor=3)
        for key, sxml in svg_dict.items():
            page.set_content(
                f'<!DOCTYPE html><html><head><style>html,body{{margin:0;padding:0;background:transparent;display:inline-block;}}svg{{display:block;width:160px;height:120px;}}</style></head><body>{sxml}</body></html>',
                wait_until="domcontentloaded",
            )
            fp = out_dir / f"vec_{key}.png"
            page.locator("svg").screenshot(path=str(fp), omit_background=True)
            res[key] = str(fp)
        b.close()
    return res


def bind_slide_connectors(slide, pending_conns) -> None:
    """Bind native PowerPoint connectors to nearest shape/picture anchor sites (stCxn/endCxn)."""
    anchors = [
        sh for sh in slide.shapes
        if sh.shape_type in (MSO_SHAPE_TYPE.AUTO_SHAPE, MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.TEXT_BOX)
        and sh.width > 120000 and sh.height > 80000
    ]
    if not anchors:
        return

    def nearest_anchor(px: int, py: int, skip_id: int = -1):
        best = None
        best_d = 1e18
        for sh in anchors:
            if sh.shape_id == skip_id:
                continue
            sites = [
                (0, sh.left + sh.width / 2.0, sh.top),
                (1, sh.left, sh.top + sh.height / 2.0),
                (2, sh.left + sh.width / 2.0, sh.top + sh.height),
                (3, sh.left + sh.width, sh.top + sh.height / 2.0),
            ]
            for idx, sx, sy in sites:
                d = ((px - sx) ** 2 + (py - sy) ** 2) ** 0.5
                if d < best_d:
                    best_d = d
                    best = (sh.shape_id, idx)
        return best

    ns_p = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    for conn, x1, y1, x2, y2 in pending_conns:
        c_nv = conn._element.find(f"{ns_p}nvCxnSpPr/{ns_p}cNvCxnSpPr")
        if c_nv is None:
            continue
        st = nearest_anchor(x1, y1)
        en = nearest_anchor(x2, y2, skip_id=st[0] if st else -1)
        if st:
            c_nv.append(parse_xml(f'<a:stCxn {nsdecls("a")} id="{st[0]}" idx="{st[1]}"/>'))
        if en:
            c_nv.append(parse_xml(f'<a:endCxn {nsdecls("a")} id="{en[0]}" idx="{en[1]}"/>'))


def trim_slide_textbox_padding(slide) -> None:
    """Trim excess empty textbox padding symmetrically so adjacent click-frames never overlap."""
    def vbox(sh):
        rot = float(getattr(sh, "rotation", 0) or 0) % 360
        if abs(rot - 90) < 20 or abs(rot - 270) < 20:
            cx, cy = sh.left + sh.width / 2.0, sh.top + sh.height / 2.0
            return cx - sh.height / 2.0, cy - sh.width / 2.0, cx + sh.height / 2.0, cy + sh.width / 2.0, True
        return float(sh.left), float(sh.top), float(sh.left + sh.width), float(sh.top + sh.height), False

    tboxes = [sh for sh in slide.shapes if sh.shape_type == MSO_SHAPE_TYPE.TEXT_BOX and sh.has_text_frame and sh.text_frame.text.strip()]
    min_gap = 10000
    for _ in range(6):
        changed = False
        for i in range(len(tboxes)):
            s1 = tboxes[i]
            l1, t1, r1, b1, _ = vbox(s1)
            for j in range(i + 1, len(tboxes)):
                s2 = tboxes[j]
                l2, t2, r2, b2, _ = vbox(s2)
                ox = min(r1, r2) - max(l1, l2)
                oy = min(b1, b2) - max(t1, t2)
                if ox > 12000 and oy > 12000:
                    dy_c = abs((t1 + b1) / 2.0 - (t2 + b2) / 2.0)
                    if oy <= ox or dy_c > (b1 - t1) * 0.45:
                        top_s, bot_s = (s1, s2) if (t1 + b1) <= (t2 + b2) else (s2, s1)
                        _, tt, _, bt, r_top = vbox(top_s)
                        _, tb_, _, bb, r_bot = vbox(bot_s)
                        mid_y = (bt + tb_) / 2.0
                        if not r_top:
                            top_s.height = max(int(mid_y - min_gap / 2 - tt), 65000)
                        if not r_bot:
                            nt = int(mid_y + min_gap / 2)
                            bot_s.top = nt
                            bot_s.height = max(int(bb - nt), 65000)
                    else:
                        left_s, right_s = (s1, s2) if (l1 + r1) <= (l2 + r2) else (s2, s1)
                        ll, _, rl, _, r_l = vbox(left_s)
                        lr, _, rr, _, r_r = vbox(right_s)
                        mid_x = (rl + lr) / 2.0
                        if not r_l:
                            left_s.width = max(int(mid_x - min_gap / 2 - ll), 85000)
                        if not r_r:
                            nl = int(mid_x + min_gap / 2)
                            right_s.left = nl
                            right_s.width = max(int(rr - nl), 85000)
                    changed = True
                    l1, t1, r1, b1, _ = vbox(s1)
        if not changed:
            break


def add_library_slide(prs: Presentation, slide_title: str, subtitle: str, groups: List[Tuple[str, List[Tuple[str, str]]]]) -> None:
    """Add a clean per-slot semantic replacement library slide (every graphic is an independent copy-pasteable PNG)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sw_in = prs.slide_width.inches

    htb = slide.shapes.add_textbox(Inches(0.35), Inches(0.18), Inches(sw_in - 0.7), Inches(0.5))
    htf = htb.text_frame
    htf.margin_left = htf.margin_top = 0
    hp = htf.paragraphs[0]
    hr = hp.add_run()
    hr.text = slide_title
    hr.font.name = "Microsoft YaHei"; hr.font.size = Pt(15); hr.font.bold = True; hr.font.color.rgb = RGBColor(15, 23, 42)
    hp2 = htf.add_paragraph()
    hr2 = hp2.add_run()
    hr2.text = subtitle
    hr2.font.name = "Microsoft YaHei"; hr2.font.size = Pt(9.5); hr2.font.color.rgb = RGBColor(71, 85, 105)

    cols = 2
    rows = max((len(groups) + cols - 1) // cols, 1)
    col_w = (sw_in - 0.95) / cols
    row_h = 2.85 if rows <= 2 else 1.98
    start_y = 0.88

    for idx, (grp_name, items) in enumerate(groups):
        r, c = divmod(idx, cols)
        gx = 0.35 + c * (col_w + 0.25)
        gy = start_y + r * (row_h + 0.16)

        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(gx), Inches(gy), Inches(col_w), Inches(row_h))
        try:
            card.adjustments[0] = 0.045
        except (IndexError, AttributeError, ValueError) as exc:
            LOGGER.debug("Rounded card adjustment skipped: %s", exc)
        card.fill.solid(); card.fill.fore_color.rgb = RGBColor(248, 250, 252)
        card.line.color.rgb = RGBColor(203, 213, 225); card.line.width = Pt(0.8)

        gtb = slide.shapes.add_textbox(Inches(gx + 0.12), Inches(gy + 0.06), Inches(col_w - 0.24), Inches(0.28))
        gtf = gtb.text_frame; gtf.margin_left = gtf.margin_top = 0
        gp = gtf.paragraphs[0]; gr = gp.add_run()
        gr.text = grp_name
        gr.font.name = "Microsoft YaHei"; gr.font.size = Pt(10.5); gr.font.bold = True; gr.font.color.rgb = RGBColor(30, 64, 175)

        n = max(len(items), 1)
        cell_w = (col_w - 0.24) / n
        cap_h = 0.38
        for j, (lbl, img_path) in enumerate(items):
            if not img_path or not pathlib.Path(img_path).exists():
                continue
            cx = gx + 0.12 + j * cell_w
            cy = gy + 0.36
            max_iw = cell_w - 0.14
            max_ih = row_h - 0.40 - cap_h
            im = Image.open(img_path)
            iw, ih = im.size
            ratio = min(max_iw / max(iw, 1), max_ih / max(ih, 1))
            pw, ph = iw * ratio, ih * ratio
            px = cx + (cell_w - pw) / 2.0
            py = cy + (max_ih - ph) / 2.0
            src_p = img_path
            if str(img_path).lower().endswith(".webp"):
                tmp_conv = pathlib.Path(tempfile.gettempdir()) / f"pptx_conv_{pathlib.Path(img_path).stem}.png"
                im.convert("RGBA").save(tmp_conv, format="PNG")
                src_p = str(tmp_conv)
            slide.shapes.add_picture(src_p, Inches(px), Inches(py), width=Inches(pw), height=Inches(ph))

            ltb = slide.shapes.add_textbox(Inches(cx + 0.04), Inches(gy + row_h - cap_h - 0.02), Inches(max(cell_w - 0.08, 0.4)), Inches(cap_h))
            ltf = ltb.text_frame
            ltf.word_wrap = True
            ltf.vertical_anchor = MSO_ANCHOR.TOP
            ltf.margin_left = ltf.margin_right = ltf.margin_top = ltf.margin_bottom = 0
            lp = ltf.paragraphs[0]; lp.alignment = PP_ALIGN.CENTER
            lr = lp.add_run()
            lr.text = lbl
            lr.font.name = "Microsoft YaHei"
            lr.font.size = Pt(7.5 if (n >= 4 or len(lbl) > 10) else 8.4)
            lr.font.color.rgb = RGBColor(51, 65, 85)
