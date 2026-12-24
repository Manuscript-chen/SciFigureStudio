#!/usr/bin/env python3
"""Convert true-vector scientific figure SVGs into a genuine native editable PowerPoint (.pptx) kit:
  - Every <text> label becomes a native editable PowerPoint textbox (font, size, bold, color, alignment preserved).
  - Simple <rect> frames & step cards become native editable PowerPoint shapes (fill, border, corner radius, dash).
  - Every <image> (3D hardware, microplots), every individual tiny icon, and every complex multi-path
    vector graphic (2.5D slabs, isometric wafers, dual-track assembly, curved ribbons) is exported as its OWN
    independent, isolated, text-free 3x-DPI transparent PNG object placed at its exact 1:1 coordinates and
    exact z-order UNDER all native PowerPoint textboxes.
  - Companion library slides organize semantically matched replacement graphics & icons by slot so users
    can Ctrl+C / Ctrl+V directly inside PowerPoint or WPS Office.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import pathlib
import re
import tempfile
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt


def _tag(el: ET.Element) -> str:
    return el.tag.split("}", 1)[-1] if "}" in el.tag else el.tag


def _hex_rgb(val: str, default: Tuple[int, int, int] = (23, 32, 46)) -> Optional[RGBColor]:
    if not val:
        return None
    s = val.strip().lower()
    if s in ("none", "transparent") or s.startswith("url("):
        return None
    m = re.match(r"^#([0-9a-f]{3}|[0-9a-f]{6})$", s)
    if m:
        hx = m.group(1)
        if len(hx) == 3:
            hx = "".join(c * 2 for c in hx)
        return RGBColor(int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))
    m2 = re.match(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", s)
    if m2:
        return RGBColor(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
    named = {"white": (255, 255, 255), "black": (15, 23, 42), "red": (220, 38, 38), "blue": (37, 99, 235)}
    if s in named:
        return RGBColor(*named[s])
    return RGBColor(*default)


def _extract_svg_layers_playwright(svg_path: pathlib.Path, work_dir: pathlib.Path) -> dict:
    """Use headless Chromium to measure pixel-exact root-SVG bboxes & computed styles of every
    text, native rect/line, image, tiny icon, and isolated graphic layer, and render isolated
    text-free 3x transparent PNGs for complex vector parts & individual icons."""
    import sys as _sys
    _exp_dir = str(pathlib.Path(__file__).resolve().parent)
    if _exp_dir not in _sys.path:
        _sys.path.insert(0, _exp_dir)
    from browser_helper import launch_headless_chromium
    from playwright.sync_api import sync_playwright

    raw_svg = svg_path.read_text(encoding="utf-8", errors="ignore")
    py_img_hrefs: List[str] = []
    try:
        _svg_root = ET.fromstring(raw_svg)
        for _el in _svg_root.iter():
            if _tag(_el) == "image":
                py_img_hrefs.append(_el.attrib.get("href") or _el.attrib.get("{http://www.w3.org/1999/xlink}href") or "")
    except Exception:
        py_img_hrefs = []
    stem = svg_path.stem
    out_dir = work_dir / stem
    out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = launch_headless_chromium(p)
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2.5)
        page.set_content(
            f'<!DOCTYPE html><html><head><style>html,body{{margin:0;padding:0;background:transparent;}}</style></head><body>{raw_svg}</body></html>',
            wait_until="domcontentloaded",
        )
        page.wait_for_timeout(120)

        meta = page.evaluate("""() => {
          const svg = document.querySelector('svg');
          const vb = (svg.getAttribute('viewBox') || '0 0 900 540').split(/[\\s,]+/).map(Number);
          const vw = vb[2] || 900, vh = vb[3] || 540;
          svg.setAttribute('width', String(vw));
          svg.setAttribute('height', String(vh));
          const rctm = svg.getCTM();

          function rootBB(el) {
            try {
              const b = el.getBBox();
              if (b.width <= 0 && b.height <= 0) return null;
              const ctm = el.getCTM();
              if (!ctm || !rctm) return {x:b.x, y:b.y, w:b.width, h:b.height};
              const m = rctm.inverse().multiply(ctm);
              const pt = (x,y) => ({x: m.a*x + m.c*y + m.e, y: m.b*x + m.d*y + m.f});
              const pts = [pt(b.x,b.y), pt(b.x+b.width,b.y), pt(b.x,b.y+b.height), pt(b.x+b.width,b.y+b.height)];
              const xs = pts.map(p=>p.x), ys = pts.map(p=>p.y);
              const x0 = Math.min(...xs), y0 = Math.min(...ys);
              return {x:x0, y:y0, w:Math.max(...xs)-x0, h:Math.max(...ys)-y0};
            } catch(e) { return null; }
          }

          // 1. Collect ALL visible <text> nodes as native editable PPTX textboxes
          const texts = [];
          svg.querySelectorAll('text').forEach((t, idx) => {
            if (t.closest('[data-hidden="1"]') || t.getAttribute('display') === 'none') return;
            const cs = getComputedStyle(t);
            if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.02) return;
            const bb = rootBB(t);
            if (!bb) return;
            const xf = (t.getAttribute('transform') || '') + ' ' + (t.parentElement?.getAttribute('transform') || '');
            const rotM = xf.match(/rotate\\(\\s*(-?\\d+(?:\\.\\d+)?)/);
            const rot = rotM ? parseFloat(rotM[1]) : 0;
            const tspans = Array.from(t.querySelectorAll('tspan'));
            // Detect multi-line <tspan> blocks (both horizontal multi-line paragraphs AND stacked vertical columns!)
            let lines = null;
            if (tspans.length >= 2) {
              const fsEst = parseFloat(t.getAttribute('font-size') || cs.fontSize || '12') || 12;
              const ys = tspans.map(sp => {
                try { return sp.getBoundingClientRect().top; } catch(e) { return 0; }
              });
              let lineBreaks = 0;
              for (let k = 1; k < ys.length; k++) {
                const dyAttr = parseFloat(tspans[k].getAttribute('dy') || '0') || 0;
                if (Math.abs(ys[k] - ys[k - 1]) >= fsEst * 0.45 || dyAttr >= fsEst * 0.45) lineBreaks++;
              }
              if (lineBreaks >= 1 || (Math.abs(rot) < 5 && bb.h > bb.w * 2.0)) {
                const grouped = [];
                let curLine = (tspans[0].textContent || '').replace(/\\u200b/g, '');
                for (let k = 1; k < tspans.length; k++) {
                  const dyAttr = parseFloat(tspans[k].getAttribute('dy') || '0') || 0;
                  const seg = (tspans[k].textContent || '').replace(/\\u200b/g, '');
                  if (Math.abs(ys[k] - ys[k - 1]) >= fsEst * 0.45 || dyAttr >= fsEst * 0.45) {
                    if (curLine.trim()) grouped.push(curLine.trim());
                    curLine = seg;
                  } else {
                    curLine += seg;
                  }
                }
                if (curLine.trim()) grouped.push(curLine.trim());
                if (grouped.length >= 2) lines = grouped;
              }
            }
            const rawTxt = (t.textContent || '').replace(/\\u200b/g, '').replace(/\\s+/g, ' ').trim();
            if (!rawTxt && (!lines || !lines.length)) return;
            const po = (t.getAttribute('paint-order') || cs.paintOrder || '').toLowerCase();
            const tStroke = (t.getAttribute('stroke') || cs.stroke || '').toLowerCase();
            const swVal = parseFloat(t.getAttribute('stroke-width') || cs.strokeWidth || '0') || 0;
            const hasHalo = (t.getAttribute('data-halo') === 'true')
              || (po.includes('stroke') && swVal >= 2 && (tStroke.includes('fff') || tStroke.includes('255, 255, 255') || tStroke === 'white'));
            const rawFam = (t.getAttribute('font-family') || cs.fontFamily || '').replace(/["']/g, '');
            const isItalic = ((t.getAttribute('font-style') || cs.fontStyle || '').toLowerCase() === 'italic');
            const isUnderline = ((t.getAttribute('text-decoration') || cs.textDecorationLine || '').toLowerCase().includes('underline'));
            texts.push({
              id: 't_' + idx,
              text: rawTxt,
              lines: lines,
              x: bb.x, y: bb.y, w: bb.w, h: bb.h,
              fontSize: parseFloat(t.getAttribute('font-size') || cs.fontSize || '12') || 12,
              fontFamily: rawFam,
              bold: (t.getAttribute('font-weight') || cs.fontWeight || '').toString() === 'bold' || parseInt(t.getAttribute('font-weight') || cs.fontWeight || '400', 10) >= 600,
              italic: isItalic,
              underline: isUnderline,
              fill: t.getAttribute('fill') || cs.fill || '#111827',
              anchor: t.getAttribute('text-anchor') || 'start',
              rotate: rot,
              hasHalo: hasHalo,
            });
          });

          // 2. Collect top-level & semantically unpacked visual units (excluding <text> which we hide when snapshotting!)
          //    We tag each atomic unit with data-pptx-uid so Playwright can snapshot complex vector units cleanly in isolation.
          let uid = 0;
          const units = [];
          const SKIP_WRAP = new Set([
            'contentlayer', 'atomslayer', 'addedlayer', 'backdroplayer', 'passiveunderlayer', 'passiveoverlayer',
            'iso_edge_server_3d', 'edge_step_stack', 'persona_polyhedron_stairs', 'evidence_pod_shields',
            'wafer-stack', 'swiss-annotations', 'butterfly-wings', 'center-axis-spine',
            'ribbons_back', 'ribbons_main', 'node_bars', 'annotations', 'stage_frame',
            'header', 'footer', 'title-block', 'wing-headers', 'footer-note', 'legend'
          ]);

          const allImages = Array.from(svg.querySelectorAll('image'));
          function rootPt(el, x, y) {
            const ctm = el.getCTM();
            if (!ctm || !rctm) return {x, y};
            const m = rctm.inverse().multiply(ctm);
            return {x: m.a*x + m.c*y + m.e, y: m.b*x + m.d*y + m.f};
          }
          function walk(el, depth) {
            const tag = el.tagName.toLowerCase();
            if (['defs','style','title','desc','metadata','text'].includes(tag)) return;
            if (el.getAttribute('data-hit-pad') === '1' || el.getAttribute('data-hidden') === '1' || el.getAttribute('display') === 'none') return;
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.02) return;
            const cid = (el.id || '').toLowerCase();
            const bb = rootBB(el);
            if (!bb || (bb.w < 1.5 && bb.h < 1.5)) return;
            // Skip full-canvas white background rect
            if (tag === 'rect' && bb.w >= vw * 0.94 && bb.h >= vh * 0.94 && (depth <= 2 || cid === 'backdroplayer')) return;

            if (tag === 'image') {
              const id = 'u_' + (++uid);
              el.setAttribute('data-pptx-uid', id);
              units.push({id, kind:'image', imgIdx: allImages.indexOf(el), bb});
              return;
            }
            if (tag === 'line') {
              const stroke = el.getAttribute('stroke') || cs.stroke || '';
              if (stroke && stroke !== 'none' && !stroke.startsWith('url(')) {
                const p1 = rootPt(el, parseFloat(el.getAttribute('x1') || '0'), parseFloat(el.getAttribute('y1') || '0'));
                const p2 = rootPt(el, parseFloat(el.getAttribute('x2') || '0'), parseFloat(el.getAttribute('y2') || '0'));
                if (Math.hypot(p2.x - p1.x, p2.y - p1.y) >= 4) {
                  const id = 'u_' + (++uid);
                  units.push({
                    id, kind:'line', bb,
                    x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y,
                    stroke,
                    sw: parseFloat(el.getAttribute('stroke-width') || cs.strokeWidth || '1.5') || 1.5,
                    dash: el.getAttribute('stroke-dasharray') || '',
                    hasStart: Boolean(el.getAttribute('marker-start')),
                    hasEnd: Boolean(el.getAttribute('marker-end')),
                  });
                  return;
                }
              }
            }
            if (tag === 'circle' || tag === 'ellipse') {
              const fill = el.getAttribute('fill') || cs.fill || '';
              const stroke = el.getAttribute('stroke') || cs.stroke || '';
              if (!fill.startsWith('url(') && !stroke.startsWith('url(')) {
                const id = 'u_' + (++uid);
                units.push({
                  id, kind:'ellipse', bb, fill, stroke,
                  sw: parseFloat(el.getAttribute('stroke-width') || cs.strokeWidth || '1') || 1,
                  dash: el.getAttribute('stroke-dasharray') || '',
                  opacity: parseFloat(el.getAttribute('fill-opacity') || el.getAttribute('opacity') || '1') || 1,
                });
                return;
              }
            }
            if ((tag === 'path' || tag === 'polyline') && el.closest('g.kind-connector')) {
              const stroke = el.getAttribute('stroke') || cs.stroke || '';
              if (stroke && stroke !== 'none' && !stroke.startsWith('url(')) {
                let len = 0;
                try { len = el.getTotalLength(); } catch(e) { len = 0; }
                if (len >= 6) {
                  const pStart = el.getPointAtLength(0);
                  const pEnd = el.getPointAtLength(len);
                  const p1 = rootPt(el, pStart.x, pStart.y);
                  const p2 = rootPt(el, pEnd.x, pEnd.y);
                  const dRaw = (el.getAttribute('d') || '').toUpperCase();
                  const connKind = (dRaw.includes('C') || dRaw.includes('Q')) ? 'curve_conn' : 'elbow_conn';
                  const id = 'u_' + (++uid);
                  units.push({
                    id, kind: connKind, bb,
                    x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y,
                    stroke,
                    sw: parseFloat(el.getAttribute('stroke-width') || cs.strokeWidth || '1.5') || 1.5,
                    dash: el.getAttribute('stroke-dasharray') || '',
                    hasStart: Boolean(el.getAttribute('marker-start')),
                    hasEnd: Boolean(el.getAttribute('marker-end')),
                  });
                  return;
                }
              }
            }
            if (tag === 'rect') {
              const fill = el.getAttribute('fill') || '';
              const stroke = el.getAttribute('stroke') || '';
              const hasRot = ((el.getAttribute('transform') || '') + ' ' + (el.parentElement?.getAttribute('transform') || '')).includes('rotate');
              if (!hasRot && !fill.startsWith('url(') && !stroke.startsWith('url(')) {
                const id = 'u_' + (++uid);
                units.push({
                  id, kind:'rect', bb,
                  fill, stroke,
                  sw: parseFloat(el.getAttribute('stroke-width') || '1') || 1,
                  dash: el.getAttribute('stroke-dasharray') || '',
                  rx: parseFloat(el.getAttribute('rx') || '0') || 0,
                  opacity: parseFloat(el.getAttribute('fill-opacity') || el.getAttribute('opacity') || '1') || 1,
                });
                return;
              }
            }
            if (tag === 'g') {
              const kids = Array.from(el.children).filter(c => !['defs','title','desc','text'].includes(c.tagName.toLowerCase()) && c.getAttribute('data-hit-pad') !== '1' && c.getAttribute('display') !== 'none');
              if (!kids.length) return;
              // Unwrap pure layout containers or single-primitive wrappers (image / line / rect)
              if (kids.length === 1 && ['image','line','rect'].includes(kids[0].tagName.toLowerCase())) { walk(kids[0], depth+1); return; }
              const hasImgs = kids.some(c => c.tagName.toLowerCase() === 'image');
              const hasNamedSubG = kids.filter(c => c.tagName.toLowerCase() === 'g' && (c.id || c.getAttribute('data-bid'))).length >= 2;
              if (SKIP_WRAP.has(cid) || (depth === 1 && (hasImgs || hasNamedSubG) && cid !== 'dual_track_isolation')) {
                // Keep loose primitives inside container grouped into a background layer, while unpacking images & sub-groups!
                const loose = [];
                kids.forEach(c => {
                  const ct = c.tagName.toLowerCase();
                  if (ct === 'g' || ct === 'image' || ct === 'rect') {
                    if (loose.length) {
                      const wrap = document.createElementNS('http://www.w3.org/2000/svg', 'g');
                      c.parentNode.insertBefore(wrap, loose[0]);
                      loose.forEach(l => wrap.appendChild(l));
                      const lbb = rootBB(wrap);
                      if (lbb && (lbb.w >= 4 || lbb.h >= 4)) {
                        const id = 'u_' + (++uid);
                        wrap.setAttribute('data-pptx-uid', id);
                        units.push({id, kind:'snap', bb: lbb, cid: cid + '_part'});
                      }
                      loose.length = 0;
                    }
                    walk(c, depth + 1);
                  } else {
                    loose.push(c);
                  }
                });
                if (loose.length) {
                  const wrap = document.createElementNS('http://www.w3.org/2000/svg', 'g');
                  loose[0].parentNode.insertBefore(wrap, loose[0]);
                  loose.forEach(l => wrap.appendChild(l));
                  const lbb = rootBB(wrap);
                  if (lbb && (lbb.w >= 4 || lbb.h >= 4)) {
                    const id = 'u_' + (++uid);
                    wrap.setAttribute('data-pptx-uid', id);
                    units.push({id, kind:'snap', bb: lbb, cid: cid + '_part'});
                  }
                }
                return;
              }
              const id = 'u_' + (++uid);
              el.setAttribute('data-pptx-uid', id);
              units.push({id, kind:'snap', bb, cid});
              return;
            }
            // Standalone path / line / polygon / circle / ellipse -> isolated transparent PNG unit
            const id = 'u_' + (++uid);
            el.setAttribute('data-pptx-uid', id);
            units.push({id, kind:'snap', bb, cid: tag});
          }

          Array.from(svg.children).forEach(ch => walk(ch, 1));
          return {vw, vh, texts, units};
        }""")

        # Snapshot every 'snap' unit cleanly in isolation (ALL text hidden, transparent bg, only that unit visible!)
        page.evaluate("""() => {
          const svg = document.querySelector('svg');
          svg.querySelectorAll('text').forEach(t => { t.style.display = 'none'; });
          // Hide full-canvas white bg rect so PNGs are 100% transparent!
          const vb = (svg.getAttribute('viewBox') || '0 0 900 540').split(/[\\s,]+/).map(Number);
          Array.from(svg.children).forEach(c => {
            if (c.tagName.toLowerCase() === 'rect') {
              const rw = parseFloat(c.getAttribute('width') || '0');
              const rh = parseFloat(c.getAttribute('height') || '0');
              if (rw >= (vb[2]||900)*0.94 && rh >= (vb[3]||540)*0.94) c.style.display = 'none';
            }
          });
          // Mark every drawable leaf hidden initially; we toggle one unit visible at a time
          svg.querySelectorAll('[data-pptx-uid]').forEach(el => { el.style.visibility = 'hidden'; });
          // Also hide non-tagged raw rects/lines at root
          Array.from(svg.children).forEach(c => {
            if (!['defs','style'].includes(c.tagName.toLowerCase())) c.style.visibility = 'hidden';
          });
        }""")

        vw, vh = meta["vw"], meta["vh"]
        for u in meta["units"]:
            if u["kind"] == "image":
                img_idx = u.get("imgIdx", -1)
                href = py_img_hrefs[img_idx] if 0 <= img_idx < len(py_img_hrefs) else u.get("href", "")
                if href.startswith("data:image/"):
                    b64 = re.sub(r"\s+", "", href.split(",", 1)[1])
                    im = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")
                    fp = out_dir / f"{u['id']}.png"
                    im.save(fp, format="PNG")
                    u["png"] = str(fp)
                elif href and (svg_path.parent / href).exists():
                    im = Image.open(svg_path.parent / href).convert("RGBA")
                    fp = out_dir / f"{u['id']}.png"
                    im.save(fp, format="PNG")
                    u["png"] = str(fp)
            elif u["kind"] == "snap":
                bb = u["bb"]
                pad = 4.0
                cx = max(0.0, bb["x"] - pad)
                cy = max(0.0, bb["y"] - pad)
                cw = min(vw - cx, bb["w"] + pad * 2)
                ch = min(vh - cy, bb["h"] + pad * 2)
                if cw < 2 or ch < 2:
                    continue
                # Show ONLY this unit (and its ancestors)
                page.evaluate("""(uid) => {
                  const svg = document.querySelector('svg');
                  const target = svg.querySelector(`[data-pptx-uid="${uid}"]`);
                  if (!target) return;
                  let cur = target;
                  while (cur && cur !== svg) {
                    cur.style.visibility = 'visible';
                    cur = cur.parentElement;
                  }
                  target.querySelectorAll('*').forEach(k => {
                    if (k.tagName.toLowerCase() !== 'text') k.style.visibility = 'visible';
                  });
                }""", u["id"])
                fp = out_dir / f"{u['id']}.png"
                page.screenshot(path=str(fp), omit_background=True, clip={"x": cx, "y": cy, "width": cw, "height": ch})
                # Hide back
                page.evaluate("""(uid) => {
                  const svg = document.querySelector('svg');
                  const target = svg.querySelector(`[data-pptx-uid="${uid}"]`);
                  if (!target) return;
                  target.style.visibility = 'hidden';
                  target.querySelectorAll('*').forEach(k => { k.style.visibility = 'hidden'; });
                  let cur = target.parentElement;
                  while (cur && cur !== svg) { cur.style.visibility = 'hidden'; cur = cur.parentElement; }
                }""", u["id"])
                u["png"] = str(fp)
                u["clip"] = {"x": cx, "y": cy, "w": cw, "h": ch}

        browser.close()
    return meta


def _render_svg_strings_to_pngs(svg_dict: Dict[str, str], out_dir: pathlib.Path) -> Dict[str, str]:
    """Render bespoke vector icon/microplot SVGs to crisp 3x transparent PNGs for PPTX library slides."""
    import sys as _sys
    _exp_dir = str(pathlib.Path(__file__).resolve().parent)
    if _exp_dir not in _sys.path:
        _sys.path.insert(0, _exp_dir)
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


def add_figure_slide(prs: Presentation, title: str, meta: dict):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    sw_in, sh_in = prs.slide_width.inches, prs.slide_height.inches
    vw, vh = meta["vw"], meta["vh"]

    # Record clean editable instructions inside speaker notes so the slide visual stays 100% pure & unpolluted
    try:
        prs_notes = slide.notes_slide.notes_text_frame
        prs_notes.text = f"{title}（原生可拆改科研图：文字双击直改；直线/折线/曲线箭头可拖端点；复杂矢量与微图已拆为独立透明高清图层）"
    except (AttributeError, ValueError):
        pass

    # Fit figure cleanly into full slide body (zero intrusive top advertisement banner!)
    pad_x, top_y, pad_b = 0.30, 0.24, 0.24
    avail_w = sw_in - pad_x * 2
    avail_h = sh_in - top_y - pad_b
    sc = min(avail_w / vw, avail_h / vh)
    ox = (sw_in - vw * sc) / 2.0
    oy = top_y + (avail_h - vh * sc) / 2.0

    def to_in(x, y, w, h):
        return Inches(ox + x * sc), Inches(oy + y * sc), Inches(max(w * sc, 0.03)), Inches(max(h * sc, 0.03))

    # 1. Visual units in exact original z-order
    pending_conns = []
    for u in meta["units"]:
        if u["kind"] in ("rect", "ellipse"):
            bb = u["bb"]
            lx, ty, ww, hh = to_in(bb["x"], bb["y"], bb["w"], bb["h"])
            shp_type = MSO_SHAPE.OVAL if u["kind"] == "ellipse" else (MSO_SHAPE.ROUNDED_RECTANGLE if u.get("rx", 0) >= 3 else MSO_SHAPE.RECTANGLE)
            sh = slide.shapes.add_shape(shp_type, lx, ty, ww, hh)
            fc = _hex_rgb(u.get("fill", ""))
            if fc:
                sh.fill.solid()
                sh.fill.fore_color.rgb = fc
                op = float(u.get("opacity", 1.0))
                if 0.0 < op < 0.98:
                    srgb = sh.fill._xPr.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
                    if srgb is not None:
                        srgb.append(parse_xml(f'<a:alpha {nsdecls("a")} val="{int(op * 100000)}"/>'))
            else:
                sh.fill.background()
            sc_rgb = _hex_rgb(u.get("stroke", ""))
            if sc_rgb:
                sh.line.color.rgb = sc_rgb
                sh.line.width = Pt(max(0.5, u.get("sw", 1.0) * sc * 72 * 0.9))
                if u.get("dash"):
                    sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            else:
                sh.line.fill.background()
        elif u["kind"] in ("line", "elbow_conn", "curve_conn"):
            x1 = Inches(ox + u["x1"] * sc)
            y1 = Inches(oy + u["y1"] * sc)
            x2 = Inches(ox + u["x2"] * sc)
            y2 = Inches(oy + u["y2"] * sc)
            c_type = (
                MSO_CONNECTOR.ELBOW if u["kind"] == "elbow_conn"
                else (MSO_CONNECTOR.CURVE if u["kind"] == "curve_conn" else MSO_CONNECTOR.STRAIGHT)
            )
            conn = slide.shapes.add_connector(c_type, x1, y1, x2, y2)
            sc_rgb = _hex_rgb(u.get("stroke", ""), (37, 99, 235))
            if sc_rgb:
                conn.line.color.rgb = sc_rgb
            conn.line.width = Pt(max(0.75, u.get("sw", 1.5) * sc * 72 * 0.9))
            d_str = (u.get("dash") or "").strip()
            if d_str and d_str.lower() != "none":
                nums = re.findall(r"\d+(?:\.\d+)?", d_str)
                if len(nums) >= 4:
                    conn.line.dash_style = MSO_LINE_DASH_STYLE.DASH_DOT
                elif len(nums) >= 2 and float(nums[0]) <= 2.5:
                    conn.line.dash_style = MSO_LINE_DASH_STYLE.ROUND_DOT
                else:
                    conn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            ln_el = conn.line._get_or_add_ln()
            if u.get("hasStart"):
                ln_el.append(parse_xml(f'<a:headEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
            if u.get("hasEnd"):
                ln_el.append(parse_xml(f'<a:tailEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
            pending_conns.append((conn, int(x1), int(y1), int(x2), int(y2)))
        elif u.get("png") and pathlib.Path(u["png"]).exists():
            box = u.get("clip") or u["bb"]
            lx, ty, ww, hh = to_in(box["x"], box["y"], box["w"], box["h"])
            slide.shapes.add_picture(u["png"], lx, ty, width=ww, height=hh)

    # 2. ALL <text> nodes ON TOP as genuine native editable PowerPoint textboxes!
    pt_scale = sc * 72.0  # 1 SVG px -> points on slide
    for t in meta["texts"]:
        rot = float(t.get("rotate", 0) or 0)
        lines = t.get("lines")
        if abs(abs(rot) - 90.0) < 15.0:
            # PowerPoint rotates textboxes around their center: unrotated width = visual vertical span!
            cx = t["x"] + t["w"] / 2.0
            cy = t["y"] + t["h"] / 2.0
            tw = max(t["h"] * 1.18 + 8, 28)
            th = max(t["w"] * 1.35 + 4, 14)
            tx = cx - tw / 2.0
            ty = cy - th / 2.0
            align = PP_ALIGN.CENTER
        elif lines:
            tw = max(t["w"] * 1.32 + 4, 16)
            th = max(t["h"] * 1.06 + 2, 22)
            tx = t["x"] + t["w"] / 2.0 - tw / 2.0
            ty = t["y"] - (th - t["h"]) / 2.0
            align = PP_ALIGN.CENTER
        else:
            tw = max(t["w"] * 1.12 + 6, 18)
            th = max(t["h"] * 1.08 + 1.5, 10)
            tx = t["x"] - (tw - t["w"]) / 2.0 if t["anchor"] == "middle" else (t["x"] - (tw - t["w"]) if t["anchor"] == "end" else t["x"] - 1.5)
            ty = t["y"] - (th - t["h"]) / 2.0
            align = PP_ALIGN.CENTER if t["anchor"] == "middle" else (PP_ALIGN.RIGHT if t["anchor"] == "end" else PP_ALIGN.LEFT)

        lx, ly, ww, hh = to_in(tx, ty, tw, th)
        tb = slide.shapes.add_textbox(lx, ly, ww, hh)
        if abs(rot) > 1:
            tb.rotation = rot
        # Preserve SVG white halo mask so dashed lines/connectors NEVER slice through text in PowerPoint/WPS!
        if t.get("hasHalo"):
            tb.fill.solid()
            tb.fill.fore_color.rgb = RGBColor(255, 255, 255)
        tf = tb.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.02) if t.get("hasHalo") else 0
        tf.margin_top = tf.margin_bottom = 0
        fsize = Pt(max(5.5, min(22.0, t["fontSize"] * pt_scale * 0.92)))
        c = _hex_rgb(t.get("fill", ""), (15, 23, 42))
        raw_fam = str(t.get("fontFamily") or "").lower()
        if "times" in raw_fam:
            latin_font, ea_font = "Times New Roman", ("SimSun" if ("song" in raw_fam or "simsun" in raw_fam) else "Microsoft YaHei")
        elif "georgia" in raw_fam:
            latin_font, ea_font = "Georgia", ("SimSun" if ("song" in raw_fam or "simsun" in raw_fam) else "Microsoft YaHei")
        elif "song" in raw_fam or "simsun" in raw_fam:
            latin_font, ea_font = "Times New Roman", "SimSun"
        elif "arial" in raw_fam or "helvetica" in raw_fam:
            latin_font, ea_font = "Arial", "Microsoft YaHei"
        else:
            latin_font, ea_font = "Microsoft YaHei", "Microsoft YaHei"

        text_lines = lines if lines else [t["text"]]
        for li, line_str in enumerate(text_lines):
            p = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
            p.alignment = align
            if lines:
                p.space_before = Pt(0)
                p.space_after = Pt(0)
            run = p.add_run()
            run.text = line_str
            run.font.name = latin_font
            run.font.size = fsize
            run.font.bold = bool(t["bold"])
            if t.get("italic"):
                run.font.italic = True
            if t.get("underline"):
                run.font.underline = True
            if c:
                run.font.color.rgb = c
            rPr = run._r.get_or_add_rPr()
            if rPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}ea") is None:
                rPr.append(parse_xml(f'<a:ea {nsdecls("a")} typeface="{ea_font}"/>'))

    # Bind native PowerPoint straight connectors to nearest shape/picture anchor sites (stCxn/endCxn)
    # while preserving exact rendered visual coordinates!
    if pending_conns:
        _bind_slide_connectors(slide, pending_conns)

    # Trim excess empty textbox padding symmetrically so adjacent click-frames never overlap in PowerPoint/WPS
    _trim_slide_textbox_padding(slide)


def _bind_slide_connectors(slide, pending_conns):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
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


def _trim_slide_textbox_padding(slide):
    from pptx.enum.shapes import MSO_SHAPE_TYPE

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


def add_library_slide(prs: Presentation, slide_title: str, subtitle: str, groups: List[Tuple[str, List[Tuple[str, str]]]]):
    """Add a clean per-slot semantic replacement library slide (every graphic is an independent copy-pasteable PNG)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sw_in = prs.slide_width.inches

    # Header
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

    # Dynamic 2-column clean grid (stretches height cleanly when slide has 2 rows = 3-4 cards!)
    cols = 2
    rows = max((len(groups) + cols - 1) // cols, 1)
    col_w = (sw_in - 0.95) / cols
    row_h = 2.85 if rows <= 2 else 1.98
    start_y = 0.88

    for idx, (grp_name, items) in enumerate(groups):
        r, c = divmod(idx, cols)
        gx = 0.35 + c * (col_w + 0.25)
        gy = start_y + r * (row_h + 0.16)

        # Light container card with crisp architectural corner radius
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(gx), Inches(gy), Inches(col_w), Inches(row_h))
        try:
            card.adjustments[0] = 0.045
        except Exception:
            pass
        card.fill.solid(); card.fill.fore_color.rgb = RGBColor(248, 250, 252)
        card.line.color.rgb = RGBColor(203, 213, 225); card.line.width = Pt(0.8)

        # Group title strip
        gtb = slide.shapes.add_textbox(Inches(gx + 0.12), Inches(gy + 0.06), Inches(col_w - 0.24), Inches(0.28))
        gtf = gtb.text_frame; gtf.margin_left = gtf.margin_top = 0
        gp = gtf.paragraphs[0]; gr = gp.add_run()
        gr.text = grp_name
        gr.font.name = "Microsoft YaHei"; gr.font.size = Pt(10.5); gr.font.bold = True; gr.font.color.rgb = RGBColor(30, 64, 175)

        # Place each replacement graphic cleanly side-by-side inside the slot card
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

            # Clean wrapped caption with horizontal inset so adjacent 4-col captions NEVER collide!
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


def build_editable_pptx(
    svg_specs: List[Tuple[str, str]],
    out_pptx: pathlib.Path,
    swap_bank_dir: Optional[pathlib.Path] = None,
    vec_icons: Optional[Dict[str, str]] = None,
    slot_manifest_path: Optional[pathlib.Path] = None,
) -> pathlib.Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for title, sp in svg_specs:
            p = pathlib.Path(sp)
            if not p.exists():
                continue
            meta = _extract_svg_layers_playwright(p, tmp)
            add_figure_slide(prs, title, meta)
            print(f"  Slide '{title}': {len(meta['units'])} graphic objects + {len(meta['texts'])} native editable textboxes")

        # Load domain-agnostic project slot_manifest.json (explicit path or <swap_bank_dir>/slot_manifest.json)
        sb = swap_bank_dir
        mf_path = slot_manifest_path or (sb / "slot_manifest.json" if sb else None)
        manifest: dict = {}
        if mf_path and mf_path.exists():
            try:
                manifest = json.loads(mf_path.read_text(encoding="utf-8"))
            except Exception:
                manifest = {}

        # Collect ALL vector SVG strings (explicit vec_icons + manifest["vectors"])
        all_vecs: Dict[str, str] = dict(vec_icons or {})
        for slot_list in (manifest.get("vectors") or {}).values():
            for v in (slot_list or []):
                if isinstance(v, dict) and v.get("id") and v.get("svg"):
                    all_vecs[v["id"]] = v["svg"]
        vec_pngs = _render_svg_strings_to_pngs(all_vecs, tmp / "vec_lib") if all_vecs else {}

        def a_path(name: str) -> str:
            if not sb:
                return ""
            for ext in (".webp", ".png", ".jpg", ".jpeg"):
                cand = sb / f"{name}{ext}"
                if cand.exists():
                    return str(cand)
            return ""

        # Build per-slot replacement groups strictly from project slot_manifest.json (zero hardcoded domain leakage!)
        slot_groups: List[Tuple[str, List[Tuple[str, str]]]] = []
        if manifest:
            slot_titles = manifest.get("slotTitles") or {}
            assets_map = manifest.get("assets") or {}
            vecs_map = manifest.get("vectors") or {}
            ordered_slots: List[str] = []
            for r in (manifest.get("slotRules") or []):
                sl = r.get("slot")
                if sl and sl not in ordered_slots:
                    ordered_slots.append(sl)
            for meta_a in assets_map.values():
                sl = (meta_a or {}).get("slot")
                if sl and sl not in ordered_slots:
                    ordered_slots.append(sl)
            for sl in vecs_map.keys():
                if sl not in ordered_slots:
                    ordered_slots.append(sl)

            for sl in ordered_slots:
                items: List[Tuple[str, str]] = []
                seen_lbls = set()
                for stem, m in assets_map.items():
                    if not isinstance(m, dict):
                        continue
                    if m.get("slot") == sl or sl in (m.get("alsoSlots") or []):
                        ap = a_path(stem)
                        lbl = m.get("zh") or stem
                        if ap and lbl not in seen_lbls:
                            seen_lbls.add(lbl)
                            items.append((lbl, ap))
                for v in (vecs_map.get(sl) or []):
                    vid = v.get("id", "")
                    lbl = v.get("label") or vid
                    vp = vec_pngs.get(vid, "")
                    if vp and lbl not in seen_lbls:
                        seen_lbls.add(lbl)
                        items.append((lbl, vp))
                if items:
                    title_s = slot_titles.get(sl) or f"语义槽位 · {sl}"
                    slot_groups.append((title_s, items[:4]))

        # Balanced pagination across library slides (avoids lonely 1-card trailing slides, e.g. 13 -> 5+4+4!)
        total_n = len(slot_groups)
        total_pages = (total_n + 5) // 6 if total_n else 0
        cursor = 0
        for page_i in range(total_pages):
            rem_pages = total_pages - page_i
            rem_items = total_n - cursor
            take = (rem_items + rem_pages - 1) // rem_pages
            chunk = slot_groups[cursor : cursor + take]
            cursor += take
            pg_tag = f"（第 {page_i + 1}/{total_pages} 页）" if total_pages > 1 else ""
            add_library_slide(
                prs,
                f"逐位专配 · 同义组件与图标替换库{pg_tag}",
                "每一槽位均围绕对应语义单独检索或定制且保持统一视觉风格，直接 Ctrl+C / Ctrl+V 替换前序图稿对应组件",
                chunk,
            )

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    print(f"Saved genuine editable PPTX ({len(prs.slides)} slides): {out_pptx} ({out_pptx.stat().st_size/1024:.1f} KB)")
    return out_pptx


def main() -> int:
    ap = argparse.ArgumentParser(description="Build genuine native editable PPTX kit from true-vector scientific SVGs.")
    ap.add_argument("--out", required=True, help="Output .pptx file path")
    ap.add_argument("--svg", action="append", default=[], help="Figure entry in format 'Title::/path/to/fig.svg'")
    ap.add_argument("--swap-bank", default=None, help="Optional swap_bank directory of semantic replacement WebP/PNGs")
    ap.add_argument("--slot-manifest", default=None, help="Optional slot_manifest.json defining per-slot replacement library slides")
    args = ap.parse_args()
    specs = []
    for item in args.svg:
        if "::" in item:
            t, p = item.split("::", 1)
        else:
            p = item; t = pathlib.Path(item).stem
        specs.append((t, p))
    build_editable_pptx(
        specs,
        pathlib.Path(args.out),
        pathlib.Path(args.swap_bank) if args.swap_bank else None,
        slot_manifest_path=pathlib.Path(args.slot_manifest) if args.slot_manifest else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
