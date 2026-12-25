/* Shared Added-Item Markup Builder + Computed-Style Recolor (live canvas and real template thumbnails use the same path) */

import { hexRgba } from "/js/state.js";
import { renderImageItemMarkup } from "/js/specimen-tools.js";
import { buildGradientDef, renderConnectorMarkup, renderShapeMarkup } from "/js/svg-shapes.js";
import { renderEnhancedTextMarkup } from "/js/textbox-wordart.js";
import { applySemanticPaletteToGroup } from "/js/theme-engine.js";
import { applyEffectAttributes } from "/js/textbox-wordart.js";

const SHAPE_SEL = "rect, path, polygon, circle, ellipse, line, polyline";
const SKIP_ANCESTORS = "text, defs, clipPath, mask, marker, pattern, symbol";

function _parseColor(raw) {
  const s = String(raw || "").trim().toLowerCase();
  if (!s || s === "none" || s === "transparent") return null;
  if (s === "black") return { r: 0, g: 0, b: 0 };
  if (s === "white") return { r: 255, g: 255, b: 255 };
  if (s.startsWith("#")) {
    let h = s.slice(1);
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    if (!/^[0-9a-f]{6}/.test(h)) return null;
    const n = parseInt(h.slice(0, 6), 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }
  const m = s.match(/rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/);
  return m ? { r: +m[1], g: +m[2], b: +m[3] } : null;
}

function _rgbToHsl({ r, g, b }) {
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const mx = Math.max(rn, gn, bn), mn = Math.min(rn, gn, bn), d = mx - mn;
  const l = (mx + mn) / 2;
  let h = 0, s = 0;
  if (d > 1e-5) {
    s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
    if (mx === rn) h = ((gn - bn) / d + (gn < bn ? 6 : 0)) / 6;
    else if (mx === gn) h = ((bn - rn) / d + 2) / 6;
    else h = ((rn - gn) / d + 4) / 6;
  }
  return { h, s, l };
}

function _hslToHex({ h, s, l }) {
  const f = (n) => {
    const k = (n + h * 12) % 12;
    const a = s * Math.min(l, 1 - l);
    const c = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(c * 255).toString(16).padStart(2, "0");
  };
  return `#${f(0)}${f(8)}${f(4)}`;
}

function _isWhiteish(c) {
  return Boolean(c) && c.r >= 247 && c.g >= 247 && c.b >= 247;
}

function _paint(sh, prop) {
  if (sh.isConnected) {
    const v = String(getComputedStyle(sh)[prop] || "").trim().toLowerCase();
    if (v) return v;
  }
  for (let cur = sh; cur && cur.nodeType === 1; cur = cur.parentElement) {
    const v = String(cur.style?.[prop] || cur.getAttribute(prop) || "").trim().toLowerCase();
    if (v && v !== "inherit") return v;
    if (cur.classList?.contains("svg-atom")) break;
  }
  return prop === "fill" ? "black" : "none";
}

function _setPaint(el, prop, val) {
  el.setAttribute(prop, val);
  el.style.setProperty(prop, val);
}

function _urlId(v) {
  const m = String(v || "").match(/url\(\s*["']?#([^"')]+)["']?\s*\)/);
  return m ? m[1] : "";
}

function _findDef(id, g, svgRoot) {
  if (!id) return null;
  const esc = typeof CSS !== "undefined" && CSS.escape ? CSS.escape(id) : id;
  return g.querySelector(`#${esc}`) || svgRoot?.querySelector(`#${esc}`) || null;
}

function _gradStops(grad, g, svgRoot, depth = 0) {
  if (!grad || depth > 4) return [];
  const own = Array.from(grad.querySelectorAll("stop"));
  if (own.length) return own;
  const href = grad.getAttribute("href") || grad.getAttribute("xlink:href") || "";
  return href.startsWith("#") ? _gradStops(_findDef(href.slice(1), g, svgRoot), g, svgRoot, depth + 1) : [];
}

// Shift a source tone onto the target hue while keeping its relative lightness, so multi-face 2.5D models keep their shading.
function _toneMap(srcColor, target, meanL) {
  const src = _rgbToHsl(srcColor);
  const l = Math.max(0.06, Math.min(0.95, target.l + (src.l - meanL) * 0.9));
  const sat = target.s < 0.06 ? target.s : Math.max(0.12, Math.min(1, target.s * (0.75 + 0.25 * (1 - Math.abs(src.l - 0.5) * 2))));
  return _hslToHex({ h: target.h, s: sat, l });
}

export function ensureTintFilter(svgRoot, hex) {
  const c = _parseColor(hex);
  if (!svgRoot || !c) return "";
  const fid = `tint_${hex.replace(/[^a-zA-Z0-9]/g, "")}`;
  let defs = svgRoot.querySelector("defs");
  if (!defs) {
    defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    svgRoot.insertBefore(defs, svgRoot.firstChild);
  }
  if (!defs.querySelector(`#${fid}`)) {
    const r = c.r / 255, gg = c.g / 255, b = c.b / 255;
    const row = (k) => `${(0.2126 * k).toFixed(4)} ${(0.7152 * k).toFixed(4)} ${(0.0722 * k).toFixed(4)} 0 0`;
    const f = document.createElementNS("http://www.w3.org/2000/svg", "filter");
    f.setAttribute("id", fid);
    f.setAttribute("color-interpolation-filters", "sRGB");
    f.innerHTML = `<feColorMatrix type="matrix" values="${row(r)} ${row(gg)} ${row(b)} 0 0 0 1 0"/>`;
    defs.appendChild(f);
  }
  return fid;
}

export function applyVecRecolor(g, fillHex, strokeHex, kind, fillOp, svgRoot = null, gid = "", bc = null) {
  const shapes = Array.from(g.querySelectorAll(SHAPE_SEL))
    .filter((s) => !s.closest(SKIP_ANCESTORS) && s.getAttribute("data-hit-pad") !== "1");
  const fillMode = bc?.fillMode || "";
  const strokeMode = bc?.strokeMode || "";
  const gradUrl = (fillMode === "gradient" && svgRoot && gid)
    ? buildGradientDef(svgRoot, `grad_${gid}`, fillHex || "#2563eb", bc?.fillHex2 || "", fillOp ?? (kind === "plate" ? 0.28 : 0.25), bc?.gradAngle ?? 90)
    : "";
  const target = _parseColor(fillHex);
  const tHsl = target ? _rgbToHsl(target) : null;

  // Collect source fill tones (solid + gradient stops) to decide exact vs. shading-preserving recolor
  const info = shapes.map((sh) => {
    const f = _paint(sh, "fill"), s = _paint(sh, "stroke");
    const tag = sh.tagName.toLowerCase();
    return { sh, f, s, tag, hasFill: Boolean(f && f !== "none" && tag !== "line"), hasStroke: Boolean(s && s !== "none") };
  });
  const tones = [];
  for (const it of info) {
    if (!it.hasFill) continue;
    const gid0 = _urlId(it.f);
    if (gid0) _gradStops(_findDef(gid0, g, svgRoot), g, svgRoot).forEach((st) => { const c = _parseColor(st.getAttribute("stop-color") || st.style.stopColor); if (c && !_isWhiteish(c)) tones.push(c); });
    else { const c = _parseColor(it.f); if (c && !_isWhiteish(c)) tones.push(c); }
  }
  const distinct = new Set(tones.map((c) => `${c.r >> 3},${c.g >> 3},${c.b >> 3}`));
  const keepShading = kind !== "plate" && Boolean(tHsl) && distinct.size >= 2 && !gradUrl;
  const meanL = tones.length ? tones.reduce((a, c) => a + _rgbToHsl(c).l, 0) / tones.length : 0.5;
  const solidOp = fillOp != null ? fillOp : (kind === "plate" ? 0.26 : 1);
  const gradCache = new Map();

  info.forEach((it, idx) => {
    const { sh } = it;
    if (strokeMode === "none") _setPaint(sh, "stroke", "none");
    else if (strokeHex && it.hasStroke) _setPaint(sh, "stroke", strokeHex);
    if (bc?.strokeWidth > 0 && strokeMode !== "none" && it.hasStroke) sh.setAttribute("stroke-width", String(bc.strokeWidth));

    if (fillMode === "none") { _setPaint(sh, "fill", "none"); return; }
    if (!it.hasFill) return;
    if (gradUrl) { _setPaint(sh, "fill", gradUrl); return; }
    if (!target) return;
    const srcId = _urlId(it.f);
    if (keepShading && srcId) {
      let newId = gradCache.get(srcId);
      if (!newId) {
        const src = _findDef(srcId, g, svgRoot);
        if (src) {
          const stops = _gradStops(src, g, svgRoot);
          const clone = src.cloneNode(false);
          newId = `${srcId}__rc${fillHex.replace(/[^a-zA-Z0-9]/g, "")}`;
          clone.setAttribute("id", newId);
          clone.removeAttribute("href"); clone.removeAttribute("xlink:href");
          stops.forEach((st) => {
            const nst = st.cloneNode(false);
            const c = _parseColor(st.getAttribute("stop-color") || st.style.stopColor);
            if (c && !_isWhiteish(c)) { nst.setAttribute("stop-color", _toneMap(c, tHsl, meanL)); nst.style.stopColor = ""; }
            clone.appendChild(nst);
          });
          (src.parentNode || g).appendChild(clone);
          gradCache.set(srcId, newId);
        }
      }
      if (newId) _setPaint(sh, "fill", `url(#${newId})`);
      return;
    }
    const srcC = _parseColor(it.f);
    if (_isWhiteish(srcC)) return;
    if (keepShading && srcC) { _setPaint(sh, "fill", _toneMap(srcC, tHsl, meanL)); return; }
    const isEdge = kind === "plate" && idx === info.length - 1 && info.length >= 2;
    _setPaint(sh, "fill", isEdge || solidOp >= 0.999 ? fillHex : hexRgba(fillHex, solidOp));
  });

  if (target && fillMode !== "none" && svgRoot) {
    const imgs = g.querySelectorAll("image");
    if (imgs.length) {
      const fid = ensureTintFilter(svgRoot, fillHex);
      imgs.forEach((im) => { if (fid) im.setAttribute("filter", `url(#${fid})`); });
    }
  }
}

export function buildAddedItemMarkup(svg, item) {
  if (item.addType === "text") return renderEnhancedTextMarkup(item, svg);
  if (item.addType === "formula") {
    const ow = Math.max(item.origW || item.w || 100, 1);
    const oh = Math.max(item.origH || item.h || 30, 1);
    const cw = item.w || ow, ch = item.h || oh;
    const sx = cw / ow, sy = ch / oh;
    const inner = (item.svgMarkup || "").replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
    const eqTag = String(item.eqNumber || "").trim();
    const numW = eqTag ? Math.max(28, eqTag.length * 8 + 14) : 0;
    const totalW = cw + numW;
    const bg = item.whiteBg === true
      ? `<rect x="${(item.x - 4).toFixed(1)}" y="${(item.y - 3).toFixed(1)}" width="${(totalW + 8).toFixed(1)}" height="${(ch + 6).toFixed(1)}" rx="4" fill="rgba(255,255,255,0.92)" stroke="none"/>`
      : `<rect data-hit-pad="1" x="${(item.x - 3).toFixed(1)}" y="${(item.y - 2).toFixed(1)}" width="${(totalW + 6).toFixed(1)}" height="${(ch + 4).toFixed(1)}" fill="transparent"/>`;
    const eqMarkup = eqTag
      ? `<text x="${(item.x + cw + 12).toFixed(1)}" y="${(item.y + ch * 0.68).toFixed(1)}" font-family="Times New Roman, Noto Serif SC, serif" font-size="${Math.max(10, Math.round((item.fontSize || 15) * 0.85))}" fill="${item.colorHex || "#0F172A"}">${eqTag.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</text>`
      : "";
    return `${bg}<g transform="translate(${item.x.toFixed(1)},${item.y.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)})">${inner}</g>${eqMarkup}`;
  }
  if (item.addType === "chart") {
    const ow = Math.max(item.origW || item.w || 280, 1);
    const oh = Math.max(item.origH || item.h || 195, 1);
    const cw = item.w || ow, ch = item.h || oh;
    const sx = cw / ow, sy = ch / oh;
    const inner = (item.svgMarkup || "").replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
    const strokeAttr = item.cardBorder !== false ? `stroke="#cbd5e1" stroke-width="1"` : `stroke="none"`;
    const bg = item.whiteBg !== false
      ? `<rect x="${(item.x - 4).toFixed(1)}" y="${(item.y - 4).toFixed(1)}" width="${(cw + 8).toFixed(1)}" height="${(ch + 8).toFixed(1)}" rx="6" fill="#ffffff" ${strokeAttr}/>`
      : `<rect data-hit-pad="1" x="${(item.x - 3).toFixed(1)}" y="${(item.y - 3).toFixed(1)}" width="${(cw + 6).toFixed(1)}" height="${(ch + 6).toFixed(1)}" fill="transparent"/>`;
    const clipId = `cclip_${String(item.id || "ch").replace(/[^a-zA-Z0-9_-]/g, "")}`;
    if (svg) {
      let defs = svg.querySelector("defs");
      if (!defs) {
        defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
        svg.insertBefore(defs, svg.firstChild);
      }
      let cp = defs.querySelector(`#${clipId}`);
      if (!cp) {
        cp = document.createElementNS("http://www.w3.org/2000/svg", "clipPath");
        cp.setAttribute("id", clipId);
        defs.appendChild(cp);
      }
      cp.innerHTML = `<rect x="0" y="0" width="${ow.toFixed(1)}" height="${oh.toFixed(1)}"/>`;
    }
    return `${bg}<g transform="translate(${item.x.toFixed(1)},${item.y.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)})" clip-path="url(#${clipId})">${inner}</g>`;
  }
  if (item.addType === "raw_svg") {
    if (item.rawViewBox) {
      const vbp = String(item.rawViewBox).trim().split(/[\s,]+/).map(Number);
      const vx = vbp[0] || 0, vy = vbp[1] || 0, vw0 = Math.max(vbp[2] || 100, 1), vh0 = Math.max(vbp[3] || 100, 1);
      const tw = Math.max(item.w || vw0, 8), th = Math.max(item.h || vh0, 8);
      const sx = tw / vw0, sy = th / vh0;
      return `<rect data-hit-pad="1" x="${(item.x || 0).toFixed(1)}" y="${(item.y || 0).toFixed(1)}" width="${tw.toFixed(1)}" height="${th.toFixed(1)}" fill="transparent"/>`
        + `<g transform="translate(${(item.x || 0).toFixed(1)},${(item.y || 0).toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)}) translate(${(-vx).toFixed(1)},${(-vy).toFixed(1)})">${item.svgMarkup || ""}</g>`;
    }
    const dx = (item.x || 0) - (item.origX || 0);
    const dy = (item.y || 0) - (item.origY || 0);
    const ow = Math.max(item.origW || item.w || 20, 1);
    const oh = Math.max(item.origH || item.h || 20, 1);
    const sx = ((item.w || ow) / ow) * (item.scale || 1);
    const sy = ((item.h || oh) / oh) * (item.scale || 1);
    const ox = item.origX || 0, oy = item.origY || 0;
    const pts = [];
    if (dx || dy) pts.push(`translate(${dx.toFixed(1)},${dy.toFixed(1)})`);
    if (Math.abs(sx - 1) >= 0.002 || Math.abs(sy - 1) >= 0.002) {
      pts.push(`translate(${ox.toFixed(1)},${oy.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)}) translate(${(-ox).toFixed(1)},${(-oy).toFixed(1)})`);
    }
    return pts.length ? `<g transform="${pts.join(" ")}">${item.svgMarkup || ""}</g>` : (item.svgMarkup || "");
  }
  if (item.addType === "image") return renderImageItemMarkup(svg, item);
  if (item.addType === "shape") return renderShapeMarkup(svg, item);
  if (item.addType === "connector") return renderConnectorMarkup(svg, item);
  return "";
}

// Runs after the group is attached so computed styles (CSS classes, inherited fills) are visible. Returns the pre-rotation bbox.
export function decorateAttachedItem(g, svg, item, paletteId, pal) {
  if (item.addType === "raw_svg") {
    const rFill = item.fillHex || item.colorHex || "";
    const rStroke = item.strokeHex || item.colorHex || "";
    if (rFill || rStroke || item.fillMode === "none" || item.strokeMode === "none") {
      applyVecRecolor(g, rFill, rStroke, item.kind, item.fillOpacity ?? null, svg, item.id, item);
    }
  } else if (item.addType === "image" && item.tintHex) {
    const fid = ensureTintFilter(svg, item.tintHex);
    g.querySelectorAll("image").forEach((im) => { if (fid) im.setAttribute("filter", `url(#${fid})`); });
  }
  const userColored = Boolean(item.addType === "raw_svg" && (item.fillHex || item.strokeHex || item.colorHex));
  if (paletteId && paletteId !== "original" && item.addType !== "chart" && item.addType !== "image" && item.explodedPaletteId !== paletteId && !userColored) {
    applySemanticPaletteToGroup(g, pal, svg);
  }
  let rawBb = null;
  try { rawBb = g.getBBox(); } catch (err) { return null; }
  if (item.effect && item.effect !== "none") {
    applyEffectAttributes(g, item.effect, rawBb, svg, item.strokeHex || item.fillHex || item.colorHex || "#1e56c5");
  }
  if (item.rotate && item.addType !== "connector" && rawBb.width > 0.2) {
    const rcx = rawBb.x + rawBb.width / 2, rcy = rawBb.y + rawBb.height / 2;
    const rotWrap = document.createElementNS("http://www.w3.org/2000/svg", "g");
    rotWrap.setAttribute("data-rot-wrap", "1");
    rotWrap.setAttribute("transform", `rotate(${item.rotate} ${rcx.toFixed(1)} ${rcy.toFixed(1)})`);
    while (g.firstChild) rotWrap.appendChild(g.firstChild);
    g.appendChild(rotWrap);
  }
  return rawBb;
}
