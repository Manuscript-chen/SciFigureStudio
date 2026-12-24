"""Render an SVG file to a publication-grade 600-DPI PNG via Playwright Chromium,
and enforce automated academic-print visual restraint gates:
  1. Zero clipped text, zero overlapping text, and zero connector lines crossing text (JS geometry check)
  2. Flat-matte gate: zero <radialGradient>, zero <linearGradient>, zero <feDropShadow>
  3. Anti-pill gate: zero pill-shaped small boxes (rx >= 10 on height <= 52 px)
  4. Anti-neon gate: blinding neon pixel ratio (HSV S > 170 AND V > 165) <= 1.5%
     (Allows deep, dark academic inks like #16324F navy and #9A2E25 rust while blocking bright neon!)
  5. White-box gate (optional --max-color-boxes N): prevent rainbow colored text-box soup
  6. Text-punctuation gate: zero '·', prose '/', corner brackets '「」/『』', or prose punct inside SVG text
  7. A4 grayscale printability check
  8. Landscape orientation & content-richness gates: enforce horizontal aspect ratio
     (w/h >= --min-aspect, default 1.25; blocks portrait/square diagrams), effective
     canvas bounding-box coverage (>=72% W and >=68% H), 4x3 grid balance (>=8/12 cells),
     and minimum visual/node substance (blocks hollow high-whitespace stubs)

Usage:
    python render_svg_figure.py <input.svg> <output.png> [--style classic|composite] [--print-cm 15.4] [--gray-out gray.png] [--min-aspect 1.25] [--max-color-boxes 6] [--max-text-nodes 48]
"""

import argparse
import colorsys
import os
import re
import sys
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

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
    # Near-white (#F9F9F9..#FFFFFF) and neutral grays (s <= 0.10) are clean structural boxes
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
    gloss_hits = []
    pill_hits = []
    punct_hits = []
    color_boxes = []
    stripe_hits = []
    dashed_boxes = []
    long_text_hits = []
    long_arrow_hits = []
    dir_word_hits = []
    verbose_label_hits = []

    def walk(elem, in_graphic=False):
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
            except ValueError:
                pass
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
            except ValueError:
                pass
        elif tag in ("ellipse", "circle"):
            try:
                if not is_graphic and _is_chromatic_hex(elem.attrib.get("fill", "")):
                    r_val = float(elem.attrib.get("r", elem.attrib.get("rx", "0")))
                    if r_val >= 20.0:
                        color_boxes.append(f"{tag}(r={r_val:g}, fill={elem.attrib.get('fill')})")
            except ValueError:
                pass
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
    return gloss_hits, pill_hits, punct_hits, color_boxes, stripe_hits, dashed_boxes, long_text_hits, long_arrow_hits, dir_word_hits, verbose_label_hits


def find_browser_exe():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def render_svg(svg_path: str, png_path: str, print_cm: float = 15.4, gray_out: str = None, strict: bool = True, max_color_boxes: int = None, max_text_nodes: int = None, min_print_pt: float = 7.0, max_dashed_boxes: int = 3, max_chars_per_node: int = 16, max_box_lines: int = 4, max_box_chars: int = 36, max_arrow_chars: int = 5, style: str = "classic", min_aspect: float = 1.25, min_nonwhite: float = None, min_text_nodes: int = None, max_text_boxes: int = None):
    svg_abs = os.path.abspath(svg_path)
    png_abs = os.path.abspath(png_path)
    os.makedirs(os.path.dirname(png_abs), exist_ok=True)
    is_composite = (style == "composite")
    eff_max_dashed = max(max_dashed_boxes, 10) if (is_composite and max_dashed_boxes == 3) else max_dashed_boxes
    eff_max_chars = max(max_chars_per_node, 24) if (is_composite and max_chars_per_node == 16) else max_chars_per_node

    with open(svg_abs, "r", encoding="utf-8") as f:
        svg_content = f.read()

    gloss_hits, pill_hits, punct_hits, color_boxes, stripe_hits, dashed_boxes, long_text_hits, long_arrow_hits, dir_word_hits, verbose_label_hits = audit_svg_source(
        svg_content, max_chars_per_node=eff_max_chars, max_arrow_chars=max_arrow_chars, style=style
    )

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: #ffffff;
    display: inline-block;
    font-family: "SimSun", "NSimSun", "Times New Roman", serif;
  }}
  svg {{ display: block; }}
</style>
</head>
<body>
{svg_content}
</body>
</html>"""

    _exp_dir = os.path.dirname(os.path.abspath(__file__))
    if _exp_dir not in sys.path:
        sys.path.insert(0, _exp_dir)
    from browser_helper import launch_headless_chromium

    with sync_playwright() as p:
        browser = launch_headless_chromium(p)
        page = browser.new_page(viewport={"width": 1600, "height": 1200}, device_scale_factor=1)
        page.set_content(html, wait_until="load")
        dims = page.evaluate("""async () => {
            const svg = document.querySelector('svg');
            const r = svg.getBoundingClientRect();
            const texts = Array.from(svg.querySelectorAll('text'));
            let minFs = 999;
            let clipped = [];
            for (const t of texts) {
                const fs = parseFloat(window.getComputedStyle(t).fontSize) || 12;
                if (fs < minFs) minFs = fs;
                const tb = t.getBoundingClientRect();
                if (tb.left < r.left - 1 || tb.right > r.right + 1 || tb.top < r.top - 1 || tb.bottom > r.bottom + 1) {
                    clipped.push({text: t.textContent.trim().slice(0, 24), reason: 'outside-canvas'});
                }
            }
            let overlaps = [];
            for (let i = 0; i < texts.length; i++) {
                const a = texts[i].getBoundingClientRect();
                if (a.width === 0 || a.height === 0) continue;
                for (let j = i + 1; j < texts.length; j++) {
                    const b = texts[j].getBoundingClientRect();
                    if (b.width === 0 || b.height === 0) continue;
                    const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                    const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                    if (ox > 2.0 && oy > 2.0) {
                        overlaps.push([texts[i].textContent.trim().slice(0, 16), texts[j].textContent.trim().slice(0, 16)]);
                    }
                }
            }
            // Check connector <line> and <polyline> segments against every <text> bounding box
            function segIntersectsRect(x1, y1, x2, y2, rc) {
                const pad = 1.5;
                const minX = rc.left - pad, maxX = rc.right + pad, minY = rc.top - pad, maxY = rc.bottom + pad;
                if (Math.max(x1, x2) < minX || Math.min(x1, x2) > maxX || Math.max(y1, y2) < minY || Math.min(y1, y2) > maxY) return false;
                // Sample 24 points along the segment for exact intersection check
                for (let k = 0; k <= 24; k++) {
                    const t = k / 24;
                    const px = x1 + (x2 - x1) * t;
                    const py = y1 + (y2 - y1) * t;
                    if (px >= minX && px <= maxX && py >= minY && py <= maxY) return true;
                }
                return false;
            }
            let lineTextHits = [];
            let skewArrows = [];
            let edgeSegGroups = [];
            const lines = Array.from(svg.querySelectorAll('line, polyline'));
            const svgCtm = svg.getScreenCTM();
            for (const el of lines) {
                if (el.closest('[data-role="graphic"]') || el.closest('[data-role="mesh"]')) continue;
                const ctm = el.getScreenCTM();
                if (!ctm) continue;
                let segs = [];
                if (el.tagName.toLowerCase() === 'line') {
                    const p1 = svg.createSVGPoint(); p1.x = parseFloat(el.getAttribute('x1')||0); p1.y = parseFloat(el.getAttribute('y1')||0);
                    const p2 = svg.createSVGPoint(); p2.x = parseFloat(el.getAttribute('x2')||0); p2.y = parseFloat(el.getAttribute('y2')||0);
                    const s1 = p1.matrixTransform(ctm), s2 = p2.matrixTransform(ctm);
                    segs.push([s1.x, s1.y, s2.x, s2.y]);
                } else {
                    const pts = (el.getAttribute('points')||'').trim().split(/[\\s,]+/).map(Number);
                    for (let i = 0; i + 3 < pts.length; i += 2) {
                        const p1 = svg.createSVGPoint(); p1.x = pts[i]; p1.y = pts[i+1];
                        const p2 = svg.createSVGPoint(); p2.x = pts[i+2]; p2.y = pts[i+3];
                        const s1 = p1.matrixTransform(ctm), s2 = p2.matrixTransform(ctm);
                        segs.push([s1.x, s1.y, s2.x, s2.y]);
                    }
                }
                if (segs.length > 0 && (el.getAttribute('marker-end') || el.getAttribute('marker-start'))) {
                    edgeSegGroups.push(segs);
                }
                for (const [x1, y1, x2, y2] of segs) {
                    const adx = Math.abs(x2 - x1), ady = Math.abs(y2 - y1);
                    if (adx > 1.5 && ady > 1.5) {
                        skewArrows.push(`(${Math.round(x1)},${Math.round(y1)})->(${Math.round(x2)},${Math.round(y2)})`);
                    }
                }
                for (const t of texts) {
                    if (t.closest('[data-role="graphic"]') || t.getAttribute('data-halo') === 'true') continue;
                    const tb = t.getBoundingClientRect();
                    if (tb.width === 0 || tb.height === 0) continue;
                    for (const [x1, y1, x2, y2] of segs) {
                        if (segIntersectsRect(x1, y1, x2, y2, tb)) {
                            lineTextHits.push(t.textContent.trim().slice(0, 20));
                            break;
                        }
                    }
                }
            }
            // Check text-to-enclosing-rect horizontal padding and per-leaf-box text density
            let tightPads = [];
            let boxDensityHits = [];
            function cjkEquiv(str) {
                let tot = 0;
                for (const ch of (str || '').trim()) {
                    const cp = ch.codePointAt(0);
                    if (cp > 127) tot += 1.0;
                    else if (!/\\s/.test(ch)) tot += 0.5;
                    else tot += 0.25;
                }
                return tot;
            }
            const rawRects = Array.from(svg.querySelectorAll('rect'))
                .filter(rc => !rc.closest('[data-role="graphic"]'))
                .map(rc => ({
                    el: rc,
                    b: rc.getBoundingClientRect(),
                    dash: rc.getAttribute('stroke-dasharray') || '',
                }))
                .filter(o => o.b.width >= 60 && o.b.width < r.width * 0.92 && o.b.height >= 26 && !o.dash);
            // Exclude top header-bar strip rects when computing enclosing card (so header + body count in one card)
            const cardRects = rawRects.filter(o => !rawRects.some(p =>
                p !== o &&
                Math.abs(o.b.left - p.b.left) <= 3 &&
                Math.abs(o.b.top - p.b.top) <= 3 &&
                Math.abs(o.b.width - p.b.width) <= 3 &&
                o.b.height < p.b.height * 0.55 && o.b.height <= 46
            ));
            const graphicBoxes = Array.from(svg.querySelectorAll('[data-role="graphic"]')).map(g => g.getBoundingClientRect());
            const boxMembers = new Map();
            for (const t of texts) {
                if (t.closest('[data-role="graphic"]')) continue;
                const tb = t.getBoundingClientRect();
                if (tb.width === 0 || tb.height === 0) continue;
                let bestPad = null;
                for (const o of rawRects) {
                    if (tb.left >= o.b.left - 2 && tb.right <= o.b.right + 2 && tb.top >= o.b.top - 2 && tb.bottom <= o.b.bottom + 2) {
                        if (!bestPad || (o.b.width * o.b.height) < (bestPad.b.width * bestPad.b.height)) bestPad = o;
                    }
                }
                if (bestPad) {
                    const padL = tb.left - bestPad.b.left;
                    const padR = bestPad.b.right - tb.right;
                    if (Math.min(padL, padR) < 9.5) {
                        tightPads.push(`${t.textContent.trim().slice(0, 14)}(pad=${Math.min(padL, padR).toFixed(1)}px)`);
                    }
                }
                let bestCard = null;
                for (const o of cardRects) {
                    if (tb.left >= o.b.left - 2 && tb.right <= o.b.right + 2 && tb.top >= o.b.top - 2 && tb.bottom <= o.b.bottom + 2) {
                        if (!bestCard || (o.b.width * o.b.height) < (bestCard.b.width * bestCard.b.height)) bestCard = o;
                    }
                }
                if (bestCard) {
                    if (!boxMembers.has(bestCard)) boxMembers.set(bestCard, []);
                    boxMembers.get(bestCard).push(t.textContent.trim());
                }
            }
            for (const [card, lines] of boxMembers.entries()) {
                // Skip outer containers that wrap sub-cards or monochrome icons
                const hasChildCard = cardRects.some(c => c !== card && c.b.left >= card.b.left - 2 && c.b.right <= card.b.right + 2 && c.b.top >= card.b.top - 2 && c.b.bottom <= card.b.bottom + 2);
                const hasGraphic = graphicBoxes.some(gb => gb.width > 0 && gb.left >= card.b.left - 2 && gb.right <= card.b.right + 2 && gb.top >= card.b.top - 2 && gb.bottom <= card.b.bottom + 2);
                if (hasChildCard || hasGraphic) continue;
                const totalChars = lines.reduce((acc, s) => acc + cjkEquiv(s), 0);
                boxDensityHits.push({title: (lines[0] || '').slice(0, 14), lines: lines.length, chars: Number(totalChars.toFixed(1))});
            }
            // Check decorative bars/thick edge strokes on ANY side (top/bottom/left/right)
            let domStripes = [];
            const textBoxes = texts
                .filter(t => !t.closest('[data-role="graphic"]'))
                .map(t => t.getBoundingClientRect())
                .filter(tb => tb.width > 0 && tb.height > 0);
            for (const el of Array.from(svg.querySelectorAll('rect, path, polygon, polyline'))) {
                if (el.closest('defs') || el.closest('[data-role="graphic"]')) continue;
                const tag = el.tagName.toLowerCase();
                const cs = window.getComputedStyle(el);
                const fill = (cs.fill || '').toLowerCase();
                const b = el.getBoundingClientRect();
                const minSide = Math.min(b.width, b.height);
                const maxSide = Math.max(b.width, b.height);
                const hasFill = fill && fill !== 'none' && fill !== 'transparent' && fill !== 'rgb(255, 255, 255)' && fill !== 'rgba(0, 0, 0, 0)';
                if (hasFill && minSide >= 1.5 && minSide <= 22.0 && maxSide >= 28.0) {
                    if (tag === 'rect' && minSide <= 16.0) continue; // already reported by XML audit
                    const hasText = textBoxes.some(tb => {
                        const cx = (tb.left + tb.right) / 2, cy = (tb.top + tb.bottom) / 2;
                        return cx >= b.left - 2 && cx <= b.right + 2 && cy >= b.top - 2 && cy <= b.bottom + 2;
                    });
                    if (!hasText) {
                        const orient = b.width >= b.height ? 'h-bar' : 'v-bar';
                        domStripes.push(`${tag}-${orient}(${Math.round(b.width)}x${Math.round(b.height)})`);
                    }
                } else if (!hasFill && (tag === 'path' || tag === 'polyline') && !el.getAttribute('marker-end') && !el.getAttribute('marker-start')) {
                    const sw = parseFloat(cs.strokeWidth || el.getAttribute('stroke-width') || '0');
                    if (sw >= 3.2 && minSide <= 6.0 && maxSide >= 24.0) {
                        const orient = b.width >= b.height ? 'h-stroke' : 'v-stroke';
                        domStripes.push(`${tag}-${orient}(sw=${sw.toFixed(1)},len=${Math.round(maxSide)})`);
                    }
                }
            }
            // Check outlined-text fake vector SVGs, isolated/nested dashed boxes, unlanded arrows & isolated work nodes
            const pathCount = svg.querySelectorAll('path').length;
            const glyphCount = svg.querySelectorAll('glyph').length;
            const outlinedText = (texts.length === 0 && (pathCount >= 15 || glyphCount > 0));

            const dashedRects = Array.from(svg.querySelectorAll('rect'))
                .filter(rc => !rc.closest('[data-role="graphic"]') && (rc.getAttribute('stroke-dasharray') || '').trim())
                .map(rc => ({el: rc, b: rc.getBoundingClientRect()}))
                .filter(o => o.b.width >= 24 && o.b.height >= 16);
            const solidContentBoxes = Array.from(svg.querySelectorAll('rect, circle, ellipse, [data-role="graphic"]'))
                .filter(el => !el.closest('defs'))
                .filter(el => !(el.tagName.toLowerCase() === 'rect' && (el.getAttribute('stroke-dasharray') || '').trim()))
                .filter(el => {
                    const b = el.getBoundingClientRect();
                    return b.width >= 10 && b.height >= 10 && !(b.width >= r.width * 0.94 && b.height >= r.height * 0.94);
                })
                .map(el => el.getBoundingClientRect());
            let isolatedDashed = [];
            let nestedDashed = [];
            for (const d of dashedRects) {
                const hasInnerSolid = solidContentBoxes.some(sb =>
                    sb.left >= d.b.left - 3 && sb.right <= d.b.right + 3 && sb.top >= d.b.top - 3 && sb.bottom <= d.b.bottom + 3 &&
                    (sb.width * sb.height) < (d.b.width * d.b.height * 0.95)
                );
                if (!hasInnerSolid) {
                    isolatedDashed.push(`dashed(${Math.round(d.b.width)}x${Math.round(d.b.height)})`);
                }
                const isInsideOtherDashed = dashedRects.some(p =>
                    p !== d &&
                    d.b.left >= p.b.left - 2 && d.b.right <= p.b.right + 2 && d.b.top >= p.b.top - 2 && d.b.bottom <= p.b.bottom + 2 &&
                    (d.b.width * d.b.height) < (p.b.width * p.b.height * 0.95)
                );
                if (isInsideOtherDashed) {
                    nestedDashed.push(`nested-dashed(${Math.round(d.b.width)}x${Math.round(d.b.height)})`);
                }
            }

            function distPointToRectEdge(px, py, rc) {
                const dx = Math.max(rc.left - px, 0, px - rc.right);
                const dy = Math.max(rc.top - py, 0, py - rc.bottom);
                if (dx > 0 || dy > 0) return Math.hypot(dx, dy);
                return Math.min(px - rc.left, rc.right - px, py - rc.top, rc.bottom - py);
            }
            const shapeTargets = Array.from(svg.querySelectorAll('rect, circle, ellipse, polygon, path, [data-component="icon"], [data-component="cloud"], [data-component="storage"], [data-component="bus_line"]'))
                .filter(el => !el.closest('defs') && !el.closest('[data-component="arrow"]'))
                .map(el => ({el, b: el.getBoundingClientRect()}))
                .filter(o => o.b.width >= 8 && o.b.height >= 2 && !(o.b.width >= r.width * 0.94 && o.b.height >= r.height * 0.94));
            let unlandedArrows = [];
            let allConnectorPoints = [];
            for (const el of lines) {
                if (el.closest('[data-role="graphic"]') || el.closest('[data-role="mesh"]')) continue;
                const hasMarker = Boolean(el.getAttribute('marker-end') || el.getAttribute('marker-start'));
                const ctm = el.getScreenCTM();
                if (!ctm) continue;
                let pts = [];
                if (el.tagName.toLowerCase() === 'line') {
                    const p1 = svg.createSVGPoint(); p1.x = parseFloat(el.getAttribute('x1')||0); p1.y = parseFloat(el.getAttribute('y1')||0);
                    const p2 = svg.createSVGPoint(); p2.x = parseFloat(el.getAttribute('x2')||0); p2.y = parseFloat(el.getAttribute('y2')||0);
                    const s1 = p1.matrixTransform(ctm), s2 = p2.matrixTransform(ctm);
                    pts = [[s1.x, s1.y], [s2.x, s2.y]];
                } else {
                    const raw = (el.getAttribute('points')||'').trim().split(/[\\s,]+/).map(Number);
                    for (let i = 0; i + 1 < raw.length; i += 2) {
                        const p = svg.createSVGPoint(); p.x = raw[i]; p.y = raw[i+1];
                        const sp = p.matrixTransform(ctm);
                        pts.push([sp.x, sp.y]);
                    }
                }
                if (pts.length >= 2) {
                    allConnectorPoints.push(pts[0], pts[pts.length - 1]);
                    if (hasMarker && shapeTargets.length > 0) {
                        const st = pts[0], en = pts[pts.length - 1];
                        const dSt = Math.min(...shapeTargets.map(o => distPointToRectEdge(st[0], st[1], o.b)));
                        const dEn = Math.min(...shapeTargets.map(o => distPointToRectEdge(en[0], en[1], o.b)));
                        if (dSt > 18.0 || dEn > 18.0) {
                            unlandedArrows.push(`start=${dSt.toFixed(0)}px,end=${dEn.toFixed(0)}px`);
                        }
                    }
                }
            }
            // Also include block/hollow/bidir arrow polygon bounding boxes as connectivity carriers
            const blockArrowBoxes = Array.from(svg.querySelectorAll('[data-component="block_arrow"], [data-component="hollow_arrow"], [data-component="bidir_block_arrow"], [data-component="bus_line"]'))
                .map(el => el.getBoundingClientRect());
            for (const bb of blockArrowBoxes) {
                allConnectorPoints.push([bb.left, (bb.top + bb.bottom) / 2], [bb.right, (bb.top + bb.bottom) / 2], [(bb.left + bb.right) / 2, bb.top], [(bb.left + bb.right) / 2, bb.bottom]);
            }
            let isolatedNodes = [];
            const leafWorkNodes = [];
            for (const o of cardRects) {
                const isOuter = cardRects.some(c => c !== o && c.b.left >= o.b.left - 2 && c.b.right <= o.b.right + 2 && c.b.top >= o.b.top - 2 && c.b.bottom <= o.b.bottom + 2);
                const comp = o.el.closest('[data-component]');
                const ctype = comp ? comp.getAttribute('data-component') : '';
                if (!isOuter && ctype !== 'coverage_bar' && ctype !== 'soft_plate' && ctype !== 'zone' && o.el.getAttribute('data-role') !== 'standalone') {
                    leafWorkNodes.push({b: o.b, label: (boxMembers.get(o) || ['box'])[0]});
                }
            }
            for (const el of Array.from(svg.querySelectorAll('circle, ellipse'))) {
                if (el.closest('defs') || el.closest('[data-role="graphic"]')) continue;
                const b = el.getBoundingClientRect();
                if (b.width >= 36 && b.height >= 36) {
                    const comp = el.closest('[data-component]');
                    const txt = comp ? (comp.textContent || '').trim().slice(0, 12) : 'oval';
                    leafWorkNodes.push({b, label: txt || 'oval'});
                }
            }
            // Detect collinear overlapping connector segments from distinct arrows (causes ugly line-on-line occlusion)
            let collinearOverlaps = [];
            for (let i = 0; i < edgeSegGroups.length; i++) {
                for (let j = i + 1; j < edgeSegGroups.length; j++) {
                    let hit = false;
                    for (const [ax1, ay1, ax2, ay2] of edgeSegGroups[i]) {
                        const aH = Math.abs(ay1 - ay2) <= 2.0, aV = Math.abs(ax1 - ax2) <= 2.0;
                        for (const [bx1, by1, bx2, by2] of edgeSegGroups[j]) {
                            const bH = Math.abs(by1 - by2) <= 2.0, bV = Math.abs(bx1 - bx2) <= 2.0;
                            if (aH && bH && Math.abs((ay1 + ay2) / 2 - (by1 + by2) / 2) <= 2.5) {
                                const ov = Math.min(Math.max(ax1, ax2), Math.max(bx1, bx2)) - Math.max(Math.min(ax1, ax2), Math.min(bx1, bx2));
                                if (ov > 12.0) { collinearOverlaps.push(`H-overlap(${Math.round(ov)}px@y=${Math.round(ay1)})`); hit = true; break; }
                            } else if (aV && bV && Math.abs((ax1 + ax2) / 2 - (bx1 + bx2) / 2) <= 2.5) {
                                const ov = Math.min(Math.max(ay1, ay2), Math.max(by1, by2)) - Math.max(Math.min(ay1, ay2), Math.min(by1, by2));
                                if (ov > 12.0) { collinearOverlaps.push(`V-overlap(${Math.round(ov)}px@x=${Math.round(ax1)})`); hit = true; break; }
                            }
                        }
                        if (hit) break;
                    }
                }
            }

            // Detect floating decorative icon components AND icon graphic-vs-label collisions
            let floatingIcons = [];
            let iconLabelHits = [];
            const iconEls = Array.from(svg.querySelectorAll('[data-component="icon"]'));
            for (const ic of iconEls) {
                const gEl = ic.querySelector('[data-role="graphic"]');
                const tEl = ic.querySelector('text');
                if (gEl && tEl) {
                    const gb = gEl.getBoundingClientRect(), tb = tEl.getBoundingClientRect();
                    const ox = Math.min(gb.right, tb.right) - Math.max(gb.left, tb.left);
                    const oy = Math.min(gb.bottom, tb.bottom) - Math.max(gb.top, tb.top);
                    if (ox > 1.0 && oy > 0.8) {
                        iconLabelHits.push(`${(tEl.textContent || '').trim().slice(0, 12)}(oy=${oy.toFixed(1)}px)`);
                    }
                }
            }
            if (allConnectorPoints.length > 0) {
                for (const ic of iconEls) {
                    const ib = ic.getBoundingClientRect();
                    if (ib.width < 12 || ib.height < 12) continue;
                    const insideCard = cardRects.some(c =>
                        ib.left >= c.b.left - 3 && ib.right <= c.b.right + 3 && ib.top >= c.b.top - 3 && ib.bottom <= c.b.bottom + 3
                    );
                    if (insideCard) continue;
                    const touched = allConnectorPoints.some(([px, py]) =>
                        px >= ib.left - 28 && px <= ib.right + 28 && py >= ib.top - 28 && py <= ib.bottom + 28
                    );
                    if (!touched) {
                        floatingIcons.push((ic.getAttribute('id') || 'icon') + ':' + (ic.textContent || '').trim().slice(0, 10));
                    }
                }
            }

            if (allConnectorPoints.length > 0 && leafWorkNodes.length >= 3) {
                for (const nd of leafWorkNodes) {
                    const touched = allConnectorPoints.some(([px, py]) =>
                        px >= nd.b.left - 24 && px <= nd.b.right + 24 && py >= nd.b.top - 24 && py <= nd.b.bottom + 24
                    );
                    if (!touched) {
                        // Do NOT silently pardon unconnected work boxes inside dashed groups (catches orphan sub-nodes!)
                        isolatedNodes.push(nd.label);
                    }
                }
            }

            // Anti-box-soup, anti-rainbow-text, structural-hue-limit, and broken-image hard gates:
            // Uses perceptual chroma (C = max - min >= 0.17) so cool charcoal/slate grays (#1E242B, #475569, #64748B) stay neutral
            // while true chromatic hues (blue, teal, green, red, amber, purple) are accurately detected.
            function parseRgbToHueBucket(colorStr) {
                if (!colorStr || colorStr === 'none' || colorStr === 'transparent') return null;
                const m = colorStr.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/i);
                if (!m) return null;
                const r = parseInt(m[1], 10) / 255, g = parseInt(m[2], 10) / 255, b = parseInt(m[3], 10) / 255;
                const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
                const s = mx === 0 ? 0 : d / mx;
                if (d < 0.17 || s < 0.22 || mx < 0.24) return null; // neutral white/grey/charcoal/slate
                let h = 0;
                if (d > 0) {
                    if (mx === r) h = 60 * (((g - b) / d) % 6);
                    else if (mx === g) h = 60 * ((b - r) / d + 2);
                    else h = 60 * ((r - g) / d + 4);
                    if (h < 0) h += 360;
                }
                if (h < 22 || h >= 330) return 'red';
                if (h < 52) return 'orange-brown';
                if (h < 82) return 'yellow-olive';
                if (h < 175) return 'green-teal';
                if (h < 255) return 'blue';
                return 'purple-pink';
            }

            // Gate A: Verify every <image> actually loads (blocks broken relative paths / missing files that render blank white boxes!)
            const brokenImages = [];
            for (const imgEl of Array.from(svg.querySelectorAll('image'))) {
                const href = imgEl.getAttribute('href') || imgEl.getAttribute('xlink:href') || '';
                if (!href.trim()) {
                    brokenImages.push('empty-href');
                    continue;
                }
                const loaded = await new Promise(resolve => {
                    const probe = new Image();
                    probe.onload = () => resolve(probe.naturalWidth > 0 && probe.naturalHeight > 0);
                    probe.onerror = () => resolve(false);
                    probe.src = href;
                });
                if (!loaded) {
                    brokenImages.push(href.slice(0, 64));
                }
            }

            // Gate B: Text-color restraint (neutral black/charcoal >= 85%, chromatic text hues <= 1; excludes nested matplotlib <svg> plots)
            const topTexts = texts.filter(t => t.closest('svg') === svg && !t.closest('[data-component="microplot"]') && !t.closest('[data-role="microplot"]'));
            let chromTextCount = 0;
            const textHueMap = {};
            for (const t of topTexts) {
                const cs = window.getComputedStyle(t);
                const hb = parseRgbToHueBucket(cs.fill);
                if (hb) {
                    chromTextCount += 1;
                    textHueMap[hb] = (textHueMap[hb] || 0) + 1;
                }
            }
            const chromTextRatio = topTexts.length > 0 ? (chromTextCount / topTexts.length) : 0;
            const textHueFamilies = Object.keys(textHueMap);

            // Gate C: Unified text-enclosing stroked <rect> count (BOTH sharp rx=0 AND rounded rx>0!) + structural hue clutter
            const allTextRects = Array.from(svg.querySelectorAll('rect'))
                .filter(rc => rc.closest('svg') === svg && !rc.closest('defs') && !rc.closest('[data-component="microplot"]') && !rc.closest('[data-role="microplot"]') && !(rc.getAttribute('stroke-dasharray') || '').trim())
                .map(rc => ({el: rc, b: rc.getBoundingClientRect(), cs: window.getComputedStyle(rc)}))
                .filter(o => {
                    if (o.b.width < 24 || o.b.height < 14 || o.b.width >= r.width * 0.88 || o.b.height >= r.height * 0.85) return false;
                    // Exclude large region/zone container frames (e.g. full left column panel)
                    if (o.b.width >= r.width * 0.18 && o.b.height >= r.height * 0.48) return false;
                    const st = (o.cs.stroke || '').toLowerCase();
                    const sw = parseFloat(o.cs.strokeWidth || '0');
                    const hasBorder = (st && st !== 'none' && st !== 'transparent' && sw >= 0.55);
                    if (!hasBorder) return false;
                    return topTexts.some(t => {
                        const tb = t.getBoundingClientRect();
                        return tb.width > 0 && tb.height > 0 && tb.left >= o.b.left - 2 && tb.right <= o.b.right + 2 && tb.top >= o.b.top - 2 && tb.bottom <= o.b.bottom + 2;
                    });
                });
            let nestedCardCount = 0;
            let nestedSamples = [];
            let roundedTextRects = [];
            let allSmallTextBoxes = [];
            let boxHueMap = {};
            for (const o of allTextRects) {
                const rx = parseFloat(o.el.getAttribute('rx') || '0');
                const innerLabels = topTexts
                    .filter(t => {
                        const tb = t.getBoundingClientRect();
                        return tb.width > 0 && tb.left >= o.b.left - 2 && tb.right <= o.b.right + 2 && tb.top >= o.b.top - 2 && tb.bottom <= o.b.bottom + 2;
                    })
                    .map(t => (t.textContent || '').trim()).join(' ').slice(0, 14);
                if (o.b.width <= 380 && o.b.height <= 140) {
                    allSmallTextBoxes.push(`${innerLabels || (Math.round(o.b.width) + 'x' + Math.round(o.b.height))}(rx=${rx})`);
                }
                if (rx >= 2.5 && o.b.width <= 360 && o.b.height <= 130) {
                    roundedTextRects.push(`${innerLabels || (Math.round(o.b.width) + 'x' + Math.round(o.b.height))}(rx=${rx})`);
                }
                const hbStroke = parseRgbToHueBucket(o.cs.stroke);
                const hbFill = parseRgbToHueBucket(o.cs.fill);
                if (hbStroke) boxHueMap[hbStroke] = (boxHueMap[hbStroke] || 0) + 1;
                if (hbFill) boxHueMap[hbFill] = (boxHueMap[hbFill] || 0) + 1;
                const parentCard = allTextRects.find(p =>
                    p !== o &&
                    o.b.left >= p.b.left - 2 && o.b.right <= p.b.right + 2 &&
                    o.b.top >= p.b.top - 2 && o.b.bottom <= p.b.bottom + 2 &&
                    (o.b.width * o.b.height) < (p.b.width * p.b.height * 0.88)
                );
                if (parentCard) {
                    nestedCardCount += 1;
                    if (nestedSamples.length < 5) {
                        nestedSamples.push(`${Math.round(o.b.width)}x${Math.round(o.b.height)}in${Math.round(parentCard.b.width)}x${Math.round(parentCard.b.height)}`);
                    }
                }
            }
            const boxHueFamilies = Object.keys(boxHueMap);

            // Gate D: Structural skeleton hue restraint (boxes + non-graphic connector lines + layer slabs <= 2 chromatic hue families;
            // NEVER penalizes <image> photos/specimens or non-text colorful domain graphics!)
            const skelHueMap = {...boxHueMap};
            for (const ln of lines) {
                if (ln.closest('svg') !== svg || ln.closest('[data-role="graphic"]') || ln.closest('[data-role="mesh"]') || ln.closest('[data-component="microplot"]')) continue;
                const hb = parseRgbToHueBucket(window.getComputedStyle(ln).stroke);
                if (hb) skelHueMap[hb] = (skelHueMap[hb] || 0) + 1;
            }
            for (const sl of Array.from(svg.querySelectorAll('[data-component="atmospheric_slab"] polygon, [data-component="atmospheric_slab"] rect, [data-component="atmospheric_slab"] path'))) {
                const cs = window.getComputedStyle(sl);
                const hbF = parseRgbToHueBucket(cs.fill);
                const hbS = parseRgbToHueBucket(cs.stroke);
                if (hbF) skelHueMap[hbF] = (skelHueMap[hbF] || 0) + 1;
                if (hbS) skelHueMap[hbS] = (skelHueMap[hbS] || 0) + 1;
            }
            const skelHueFamilies = Object.keys(skelHueMap);

            let fatSlabs = [];
            for (const sl of Array.from(svg.querySelectorAll('[data-component="atmospheric_slab"]'))) {
                const poly = sl.querySelector('polygon');
                if (!poly) continue;
                const sb = poly.getBoundingClientRect();
                if (sb.height > 108) {
                    fatSlabs.push(`slab(h=${Math.round(sb.height)}px>108px)`);
                }
            }

            return {w: r.width, h: r.height, textCount: texts.length, minFs, clipped, overlaps, lineTextHits, skewArrows, tightPads, boxDensityHits, domStripes, outlinedText, isolatedDashed, nestedDashed, unlandedArrows, isolatedNodes, collinearOverlaps, floatingIcons, iconLabelHits, nestedCardCount, nestedSamples, roundedTextRects, allSmallTextBoxes, boxHueFamilies, skelHueFamilies, chromTextCount, chromTextRatio, textHueFamilies, brokenImages, fatSlabs};
        }""")
        page.close()

        target_px_w = (print_cm / 2.54) * 600.0
        scale = max(2.0, min(5.0, round(target_px_w / max(dims["w"], 1.0), 2)))
        page2 = browser.new_page(
            viewport={"width": int(dims["w"] + 20), "height": int(dims["h"] + 20)},
            device_scale_factor=scale,
        )
        page2.set_content(html, wait_until="load")
        page2.evaluate("""async () => {
            const imgs = Array.from(document.querySelectorAll('svg image'));
            await Promise.all(imgs.map(el => new Promise(res => {
                const href = el.getAttribute('href') || el.getAttribute('xlink:href') || '';
                if (!href) return res();
                const im = new Image();
                im.onload = () => (im.decode ? im.decode().then(res).catch(res) : res());
                im.onerror = () => res();
                im.src = href;
            })));
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }""")
        page2.locator("svg").first.screenshot(path=png_abs)
        browser.close()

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
    # Blinding neon = extreme saturation AND very high brightness; clean academic sapphire/emerald/coral/gold accents are crisp, not neon!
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
        print(f"    [WARN INK-HEAVY] Dark-ink pixels (L<100) = {dark_ink:.2f}% > 7.5% (reserve dark ink for readable typography & primary curves; remove heavy cartoon black outlines on icons/plates!)")
    elif is_composite and dark_ink < 1.1:
        print(f"    [WARN INK-WASHED] Dark-ink pixels (L<100) = {dark_ink:.2f}% < 1.1% (global over-softening weakens print authority; restore crisp charcoal typography & mesh clarity!)")
    if min_aspect is not None and not portrait_fail and aspect_ratio < 1.40:
        print(f"    [WARN NARROW-ASPECT] Aspect ratio {aspect_ratio:.2f} is below recommended landscape range 1.45-1.90 for single-column proposals.")
    if is_composite and not sparse_content_fail and (non_white < 22.0 or dims["textCount"] < 26):
        print(f"    [WARN SPARSE-COMPOSITE] Composite figure looks light (NonWhite={non_white:.1f}%, TextNodes={dims['textCount']}); enrich concrete modules, variables, conditions, or 1:1 microplots for DaChuang proposals.")
    print(f"  Gates -> Portrait: {int(portrait_fail)}, SparseCanvas: {int(sparse_canvas_fail)}, HollowLayout: {int(hollow_layout_fail)}, SparseContent: {int(sparse_content_fail)}, BrokenImg: {len(broken_images)}, Clipped: {len(dims['clipped'])}, Overlaps: {len(dims['overlaps'])}, LineTextHits: {len(dims['lineTextHits'])}, LineOverlap: {len(collinear_overlaps)}, SkewArrows: {len(skew_arrows)}, UnlandedArrows: {len(unlanded_arrows)}, IsolatedNodes: {len(isolated_nodes)}, FloatingIcons: {len(floating_icons)}, DirWords: {len(dir_word_hits)}, TightPad: {len(tight_pads)}, LongText: {len(long_text_hits)}, VerboseLabel: {len(verbose_label_hits)}, BoxSoup: {len(box_soup_hits)}, TextBoxSoup: {len(text_box_soup)}, RoundedBoxSoup: {len(rounded_box_soup)}, TextColorRainbow: {int(text_color_rainbow)}, BoxHueClutter: {len(box_hue_clutter)}, SkelHueClutter: {len(skel_hue_clutter)}, FatSlab: {len(fat_slab_hits)}, ArrowLabel: {len(long_arrow_hits)}, BoxOverflow: {len(box_overflow)}, EdgeStripe: {len(all_stripes)}, BadDashed: {len(bad_dashed)}, DashedSpam: {int(dashed_spam)}, Gloss/Shadow: {len(gloss_hits)}, PillSpam: {len(pill_hits)}, Punct: {len(punct_hits)}, OutlinedText: {int(outlined_text)}, ColorBoxSpam: {int(box_spam)}, FontSmall: {int(font_small)}")
    if broken_images:
        print(f"    [FAIL BROKEN-IMAGE] {len(broken_images)} <image> element(s) failed to load in Chromium (embed as base64 data URI via add_cutout_asset()/add_embedded_microplot() instead of relative href!): {broken_images[:5]}")
    if portrait_fail:
        print(f"    [FAIL PORTRAIT] Aspect ratio {aspect_ratio:.2f} ({dims['w']:.0f}x{dims['h']:.0f}) is below --min-aspect {min_aspect:.2f} (DaChuang/fund proposals forbid portrait/square figures; use landscape 1.45-1.90!)")
    if sparse_canvas_fail:
        print(f"    [FAIL SPARSE-CANVAS] Effective content bounding box {bx_cov:.0f}%W x {by_cov:.0f}%H leaves excessive blank dead margins (requires >=72% W and >=68% H)!")
    if hollow_layout_fail:
        print(f"    [FAIL HOLLOW-LAYOUT] Only {grid_occ}/12 canvas grid zones carry substantive visual content (requires >=8/12 balanced zones; eliminate large hollow white voids!)")
    if sparse_content_fail:
        print(f"    [FAIL SPARSE-CONTENT] Figure content is too thin (NonWhite={non_white:.1f}% vs >={eff_min_nw:.1f}%, TextNodes={dims['textCount']} vs >={eff_min_nodes}); enrich substantive domain details for proposals!")
    if box_soup_hits:
        print(f"    [FAIL BOX-SOUP] {dims.get('nestedCardCount', 0)} solid bordered cards nested inside cards (strip outer white cards; let unframed visual sculptures stand in open white air!): {box_soup_hits[:5]}")
    if text_box_soup:
        print(f"    [FAIL TEXT-BOX-SOUP] {len(text_box_soup)} stroked text-enclosing rectangles (sharp OR rounded) exceed --max-text-boxes {eff_max_text_boxes} (replace text-box chains with real visual graphics/icons/specimens + bare black labels!): {text_box_soup[:8]}")
    if rounded_box_soup:
        print(f"    [FAIL ROUNDED-BOX-SOUP] {len(rounded_box_soup)} stroked rounded text boxes (>5) turn composite architecture into PPT pill-box soup (use bare labels + real physical entities/specimens instead!): {rounded_box_soup[:6]}")
    if text_color_rainbow:
        print(f"    [FAIL TEXT-COLOR-RAINBOW] {chrom_text_ratio*100:.1f}% chromatic text across {len(text_hue_families)} hue(s) ({text_hue_families}) exceeds limits (keep >=85% text pure black/charcoal and <=1 chromatic text hue; put rich color inside images/graphics, NOT text!)")
    if box_hue_clutter:
        print(f"    [FAIL BOX-HUE-CLUTTER] Structural text boxes/tables use {len(box_hue_clutter)} chromatic hue families ({box_hue_clutter}) >= 2 (keep rich colors inside <image> entities/specimens/illustrations; keep structural boxes & tables neutral or at most 1 muted hue!)")
    if skel_hue_clutter:
        print(f"    [FAIL SKEL-HUE-CLUTTER] Structural skeleton (boxes + connector lines + layer slabs) uses {len(skel_hue_clutter)} chromatic hues ({skel_hue_clutter}) >= 3 (keep slabs neutral/uniform pale tone and connectors <=2 hues; reserve rich color strictly for images & visual specimens!)")
    if fat_slab_hits:
        print(f"    [FAIL FAT-SLAB] 2.5D atmospheric slab is drawn like a tall box wall instead of a sleek thin floor pedestal (48-75px): {fat_slab_hits[:5]}")
    if verbose_label_hits:
        print(f"    [FAIL VERBOSE-LABEL] Prose colon/parenthesis clause inside diagram node (use concise 2-8 char noun phrases): {verbose_label_hits[:5]}")
    if skew_arrows:
        print(f"    [FAIL SKEW-ARROW] Connector segment is slightly slanted instead of dead-straight H/V: {skew_arrows[:5]}")
    if collinear_overlaps:
        print(f"    [FAIL LINE-OVERLAP] Distinct arrows overlap collinearly (separate anchor points!): {collinear_overlaps[:5]}")
    if floating_icons:
        print(f"    [FAIL FLOATING-ICON] Decorative icon floats unconnected outside cards: {floating_icons[:5]}")
    if icon_label_hits:
        print(f"    [FAIL ICON-LABEL-OVERLAP] Icon graphic strokes overlap its text label: {icon_label_hits[:5]}")
    if dir_word_hits:
        print(f"    [FAIL DIR-WORD] Layout-direction word used inside diagram label (use substantive domain name): {dir_word_hits[:5]}")
    if unlanded_arrows:
        print(f"    [FAIL UNLANDED-ARROW] Arrow endpoint floats away from shape edges (>18px): {unlanded_arrows[:5]}")
    if isolated_nodes:
        print(f"    [FAIL ISOLATED-NODE] Work module has zero connected arrows or bus taps: {isolated_nodes[:5]}")
    if bad_dashed:
        print(f"    [FAIL BAD-DASHED] Isolated single-line dashed box or nested dashed frame is forbidden: {bad_dashed[:5]}")
    if outlined_text:
        print("    [FAIL OUTLINED-TEXT] SVG contains zero <text> nodes alongside vector paths (curved/outlined text is not editable!)")
    if long_text_hits:
        print(f"    [FAIL LONG-TEXT] Split verbose text into a short arrow-linked logic chain: {long_text_hits[:5]}")
    if long_arrow_hits:
        print(f"    [FAIL ARROW-LABEL] Arrow label exceeds --max-arrow-chars {max_arrow_chars} (keep arrow labels 2-4 chars): {long_arrow_hits[:5]}")
    if box_overflow:
        print(f"    [FAIL BOX-OVERFLOW] Card exceeds --max-box-lines {max_box_lines} or --max-box-chars {max_box_chars} (split into logic chain or trim to <=3 short items): {box_overflow[:5]}")
    if all_stripes:
        print(f"    [FAIL EDGE-STRIPE] Decorative accent stripe/bar on any edge (top/bottom/left/right) is forbidden: {all_stripes[:5]}")
    if dashed_spam:
        print(f"    [FAIL DASHED] {len(dashed_boxes)} dashed container boxes exceed --max-dashed-boxes {eff_max_dashed} (keep dashed frames restrained!)")
    if dims["lineTextHits"]:
        print(f"    [FAIL LINE-TEXT] Connector line crosses text: {dims['lineTextHits'][:5]}")
    if tight_pads:
        print(f"    [FAIL PAD]   Text cramped against box border (<9.5px): {tight_pads[:5]}")
    if gloss_hits:
        print(f"    [FAIL GLOSS] {gloss_hits[:5]}")
    if pill_hits:
        print(f"    [FAIL PILL]  {pill_hits[:5]}")
    if punct_hits:
        print(f"    [FAIL PUNCT] {punct_hits[:5]}")
    if hi_sat > neon_cap:
        print(f"    [FAIL SAT]   High-saturation pixels {hi_sat:.2f}% exceed {neon_cap:.2f}% academic matte ceiling!")
    if box_spam:
        print(f"    [FAIL BOXES] {len(color_boxes)} colored structural boxes exceed --max-color-boxes {max_color_boxes} (keep boxes white, put color in graphics!)")
    if node_spam:
        print(f"    [FAIL NODES] {dims['textCount']} text nodes exceed --max-text-nodes {max_text_nodes} (simplify text logic first!)")
    if font_small:
        print(f"    [FAIL FONT]  Minimum printed font size {printed_min_pt:.1f}pt is below --min-print-pt {min_print_pt:.1f}pt (tighten canvas aspect ratio or enlarge labels!)")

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("svg_path")
    ap.add_argument("png_path")
    ap.add_argument("--style", choices=["classic", "composite"], default="classic", help="classic=flat 2D boxes, composite=2.5D atmospheric/isometric/multi-quadrant publication diagrams")
    ap.add_argument("--print-cm", type=float, default=15.4)
    ap.add_argument("--gray-out", default=None)
    ap.add_argument("--no-strict", action="store_true")
    ap.add_argument("--max-color-boxes", type=int, default=None)
    ap.add_argument("--max-text-nodes", type=int, default=None)
    ap.add_argument("--min-print-pt", type=float, default=7.0)
    ap.add_argument("--max-dashed-boxes", type=int, default=3)
    ap.add_argument("--max-chars-per-node", type=int, default=16)
    ap.add_argument("--max-box-lines", type=int, default=4)
    ap.add_argument("--max-box-chars", type=int, default=36)
    ap.add_argument("--max-arrow-chars", type=int, default=5)
    ap.add_argument("--min-aspect", type=float, default=1.25, help="Minimum horizontal aspect ratio w/h (default 1.25; forbids portrait/square figures)")
    ap.add_argument("--min-nonwhite", type=float, default=None, help="Minimum non-white content coverage %% (default 16.0 for composite, 8.0 for classic)")
    ap.add_argument("--min-text-nodes", type=int, default=None, help="Minimum substantive text node count (default 16 for composite, 8 for classic)")
    ap.add_argument("--max-text-boxes", type=int, default=None, help="Maximum stroked text-enclosing rectangles (sharp or rounded) in composite diagrams (default 6)")
    args = ap.parse_args()
    ok = render_svg(
        args.svg_path,
        args.png_path,
        args.print_cm,
        args.gray_out,
        strict=not args.no_strict,
        max_color_boxes=args.max_color_boxes,
        max_text_nodes=args.max_text_nodes,
        min_print_pt=args.min_print_pt,
        max_dashed_boxes=args.max_dashed_boxes,
        max_chars_per_node=args.max_chars_per_node,
        max_box_lines=args.max_box_lines,
        max_box_chars=args.max_box_chars,
        max_arrow_chars=args.max_arrow_chars,
        style=args.style,
        min_aspect=args.min_aspect,
        min_nonwhite=args.min_nonwhite,
        min_text_nodes=args.min_text_nodes,
        max_text_boxes=args.max_text_boxes,
    )
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
