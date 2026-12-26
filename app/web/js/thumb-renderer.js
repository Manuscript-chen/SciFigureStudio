/* True-Parity Offscreen SVG Thumbnail Renderer
 * Uses the exact same scene-state rendering pipeline as svg-render.js so inactive and active
 * figure thumbnails are 100% identical to the live canvas (hidden blocks omitted, transforms/rotations
 * applied, exploded parts placed accurately, shapes/charts/formulas/images rendered with real content).
 */

import { CANVAS_STYLES } from "/js/catalogs.js";
import { syncBoundConnectors } from "/js/connector-edit.js";
import { buildCaptionLayerMarkup, computeCaptionHeight, getCaptionAreaSpec } from "/js/panel-layout-ops.js";
import { APP, apiGet, escAttr, getPal, getScene, hexRgba } from "/js/state.js";
import { applyVecRecolor, buildAddedItemMarkup, decorateAttachedItem } from "/js/svg-item-render.js";
import { composeTransform, serializeCleanSvg } from "/js/svg-render.js";
import { ensureMarker, getManifestVecSvg } from "/js/svg-shapes.js";
import { applyEffectAttributes } from "/js/textbox-wordart.js";
import { applySemanticPaletteToGroup } from "/js/theme-engine.js";

const NS = "http://www.w3.org/2000/svg";
const _thumbCache = new Map(); // figId -> { sig, url }
const _inlineImgCache = new Map(); // relative /api/... url -> data: URI
const _inliningUrls = new Set();
const _hydrating = new Set();
let _offHost = null;
let _offSvg = null;

function _decodeXmlUrl(raw) {
  return String(raw || "").replace(/&amp;/g, "&");
}

function _blobToDataUrl(blob) {
  return new Promise((resolve) => {
    const rd = new FileReader();
    rd.onload = () => resolve(String(rd.result || ""));
    rd.onerror = () => resolve("");
    rd.readAsDataURL(blob);
  });
}

async function _fetchInlineDataUrl(rawUrl) {
  const url = _decodeXmlUrl(rawUrl);
  if (!url || url.startsWith("data:")) return url;
  if (_inlineImgCache.has(url)) return _inlineImgCache.get(url);
  try {
    const resp = await fetch(url, { cache: "force-cache" });
    if (!resp.ok) return "";
    const dataUrl = await _blobToDataUrl(await resp.blob());
    if (dataUrl) {
      if (_inlineImgCache.size >= 64) {
        const oldest = _inlineImgCache.keys().next().value;
        _inlineImgCache.delete(oldest);
      }
      _inlineImgCache.set(url, dataUrl);
    }
    return dataUrl;
  } catch (err) {
    void err;
    return "";
  }
}

export async function inlineSvgImagesAsync(svgStr) {
  const src = String(svgStr || "");
  if (!src) return src;
  const re = /\b(?:xlink:)?href="(\/api\/[^"]+)"/g;
  const rawUrls = new Set();
  let m;
  while ((m = re.exec(src)) !== null) rawUrls.add(m[1]);
  if (!rawUrls.size) return src;
  await Promise.all(Array.from(rawUrls).map((u) => _fetchInlineDataUrl(u)));
  return src.replace(re, (full, rawUrl) => {
    const dataUrl = _inlineImgCache.get(_decodeXmlUrl(rawUrl));
    if (!dataUrl) return full;
    const prefix = full.startsWith("xlink:") ? "xlink:href" : "href";
    return `${prefix}="${dataUrl}"`;
  });
}

function _applyCachedInlineImages(svgStr, figId) {
  const src = String(svgStr || "");
  const re = /\b(?:xlink:)?href="(\/api\/[^"]+)"/g;
  const missing = [];
  const replaced = src.replace(re, (full, rawUrl) => {
    const dec = _decodeXmlUrl(rawUrl);
    const dataUrl = _inlineImgCache.get(dec);
    if (dataUrl) {
      const prefix = full.startsWith("xlink:") ? "xlink:href" : "href";
      return `${prefix}="${dataUrl}"`;
    }
    if (!missing.includes(dec)) missing.push(dec);
    return full;
  });
  if (missing.length && figId) {
    const toFetch = missing.filter((u) => !_inliningUrls.has(u));
    if (toFetch.length) {
      toFetch.forEach((u) => _inliningUrls.add(u));
      Promise.all(toFetch.map((u) => _fetchInlineDataUrl(u))).finally(() => {
        toFetch.forEach((u) => _inliningUrls.delete(u));
        invalidateFigureThumb(figId);
        const fig = (APP.payload?.figures || []).find((f) => f.id === figId);
        if (!fig) return;
        const freshUrl = buildFigureThumbUrl(fig, fig.id === APP.figId);
        document.querySelectorAll(`.slide-item[data-slide-id="${CSS.escape(figId)}"] img.slide-img`).forEach((img) => {
          img.src = freshUrl;
        });
      });
    }
  }
  return replaced;
}

function _ensureOffscreenSvg() {
  if (_offSvg && _offSvg.isConnected) return _offSvg;
  _offHost = document.createElement("div");
  _offHost.setAttribute("aria-hidden", "true");
  _offHost.style.cssText = "position:fixed;left:-99999px;top:-99999px;width:1200px;height:900px;visibility:hidden;pointer-events:none;overflow:hidden;contain:strict;";
  _offSvg = document.createElementNS(NS, "svg");
  _offSvg.setAttribute("xmlns", NS);
  _offHost.appendChild(_offSvg);
  document.body.appendChild(_offHost);
  return _offSvg;
}

function _buildPlateReplacement(sid, bb, col, fillOp) {
  const op = fillOp ?? 0.22;
  const { x, y, width: w, height: h } = bb;
  if (sid === "frameless") return "";
  if (sid === "slab_25d") {
    const dx = Math.min(18, w * 0.05);
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - 5} ${x},${y + h - 5}" fill="${hexRgba(col, Math.min(0.9, op + 0.08))}"/><rect x="${x}" y="${y + h - 5}" width="${w}" height="5" rx="2" fill="${hexRgba(col, 0.74)}"/>`;
  }
  if (sid === "soft_dashed_quad") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="16" fill="${hexRgba(col, op * 0.45)}" stroke="${col}" stroke-width="2" stroke-dasharray="7 4"/>`;
  if (sid === "open_bracket") {
    const k = Math.min(20, w * 0.14, h * 0.22);
    return `<path d="M${x},${y + k}V${y}h${k} M${x + w - k},${y}h${k}v${k} M${x},${y + h - k}v${k}h${k} M${x + w - k},${y + h}h${k}v${-k}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linecap="round"/>`;
  }
  if (sid === "pastel_ribbon") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(18, h / 2)}" fill="${hexRgba(col, op)}"/>`;
  if (sid === "hairline_card") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#ffffff" stroke="${col}" stroke-width="1.2"/>`;
  return "";
}

function _sceneSig(fig, sc) {
  const blocks = sc?.blocks || {};
  const added = sc?.addedItems || [];
  let hash = 0;
  for (const [k, b] of Object.entries(blocks)) {
    const s = `${k}:${b.hidden ? 1 : 0}:${b.dx || 0}:${b.dy || 0}:${b.scale || 1}:${b.scaleX || ""}:${b.scaleY || ""}:${b.rotate || 0}:${b.colorHex || ""}:${b.textEdit || ""}`;
    for (let i = 0; i < s.length; i++) hash = ((hash << 5) - hash + s.charCodeAt(i)) | 0;
  }
  for (const it of added) {
    const imgSig = it.addType === "image" ? `${it.cutoutActive ? 1 : 0}:${String(it.dataUri || "").slice(0, 40)}` : "";
    const s = `${it.id}:${it.hidden ? 1 : 0}:${it.x || 0}:${it.y || 0}:${it.w || 0}:${it.h || 0}:${it.rotate || 0}:${it.colorHex || ""}:${it.fillHex || ""}:${it.text || ""}:${imgSig}`;
    for (let i = 0; i < s.length; i++) hash = ((hash << 5) - hash + s.charCodeAt(i)) | 0;
  }
  return [
    fig.id,
    sc?.version || 1,
    fig.width || 900,
    fig.height || 540,
    sc?.paletteId || "original",
    sc?.canvasBgId || "pure_white",
    sc?.canvasBgHex || "",
    sc?.canvasTransparent ? "t" : "o",
    sc?.captionArea?.enabled ? (sc.captionArea.text || "").length : 0,
    added.length,
    hash,
  ].join("|");
}

export function renderFigureOffscreenSvg(fig, sc) {
  const svg = _ensureOffscreenSvg();
  const pal = getPal(sc.paletteId);
  const bgObj = CANVAS_STYLES.find((c) => c.id === sc.canvasBgId) || CANVAS_STYLES[0];
  const vb = (fig.viewBox || `0 0 ${fig.width || 900} ${fig.height || 540}`).split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const capSpec = getCaptionAreaSpec(sc);
  const capH = capSpec ? computeCaptionHeight(vw, capSpec) : 0;
  const totalH = vh + capH;

  svg.setAttribute("viewBox", `0 0 ${vw} ${totalH}`);
  svg.setAttribute("width", String(vw));
  svg.setAttribute("height", String(totalH));

  let bgDecor = "";
  if (bgObj.frame === "corners") bgDecor = `<path d="M12,34V12h22 M${vw - 34},12h22v22 M12,${vh - 34}v22h22 M${vw - 34},${vh - 12}h22v-22" fill="none" stroke="${pal.primary}" stroke-width="1.8" opacity="0.65"/>`;
  else if (bgObj.frame === "journal_rule") bgDecor = `<line x1="16" y1="10" x2="${vw - 16}" y2="10" stroke="${pal.ink}" stroke-width="2"/><line x1="16" y1="${vh - 10}" x2="${vw - 16}" y2="${vh - 10}" stroke="#cbd5e1"/>`;
  else if (bgObj.frame === "dotgrid") bgDecor = `<rect width="${vw}" height="${vh}" fill="url(#sfs_dotgrid)"/>`;

  const customBg = sc.canvasBgHex || bgObj.bg;
  const bgRect = sc.canvasTransparent ? "" : `<rect x="0" y="0" width="${vw}" height="${totalH}" fill="${customBg}"/>`;
  const captionXml = capSpec ? buildCaptionLayerMarkup(vw, vh, capSpec, false) : "";
  svg.innerHTML = `<defs><pattern id="sfs_dotgrid" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="9" cy="9" r="0.9" fill="#cbd5e1" opacity="0.75"/></pattern>${fig.defs || ""}</defs>`
    + `<g>${bgRect}${bgDecor}</g>`
    + `<g>${fig.passiveUnder || ""}</g>`
    + `<g id="thUnder"></g><g id="thAtoms"></g>`
    + `<g>${fig.passiveOver || ""}</g>`
    + `<g id="thAdded"></g>${captionXml ? `<g>${captionXml}</g>` : ""}`;

  const underHost = svg.querySelector("#thUnder");
  const atomsHost = svg.querySelector("#thAtoms");
  const addedHost = svg.querySelector("#thAdded");
  const localBbox = {};

  const rank = (b) => (b.kind === "plate" ? 0 : (b.kind === "text" || b.kind === "formula" ? 200 : 100));
  const ordered = [...(fig.blocks || [])].sort((a, b) => (rank(a) + ((sc.blocks?.[a.id]?.zOffset) || 0) * 10) - (rank(b) + ((sc.blocks?.[b.id]?.zOffset) || 0) * 10));

  for (const blk of ordered) {
    const bc = sc.blocks?.[blk.id] || null;
    if (bc && bc.hidden) continue;
    const g = document.createElementNS(NS, "g");
    g.setAttribute("class", `svg-atom kind-${blk.kind}`);
    g.innerHTML = blk.svg || "";
    atomsHost.appendChild(g);

    let rawBb = null;
    try { rawBb = g.getBBox(); } catch (err) { rawBb = null; }
    if (sc.paletteId && sc.paletteId !== "original") applySemanticPaletteToGroup(g, pal, svg);

    if (bc) {
      const col = bc.colorHex || pal.primary;
      if (bc.opacity != null) g.setAttribute("opacity", String(bc.opacity));
      if (blk.kind === "text") {
        const tn = g.querySelector("text") || g;
        if (bc.textEdit != null) {
          const lns = String(bc.textEdit).split(/\r?\n/);
          if (lns.length === 1) tn.textContent = lns[0];
          else {
            const tx = tn.getAttribute("x") || (rawBb ? rawBb.x : 0);
            const fs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
            tn.innerHTML = lns.map((ln, idx) => `<tspan x="${tx}" dy="${idx === 0 ? 0 : Math.round(fs * 1.32)}">${escAttr(ln)}</tspan>`).join("");
          }
        }
        if (bc.fontFamily) tn.setAttribute("font-family", bc.fontFamily);
        if (bc.fontDelta) {
          const bfs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
          tn.setAttribute("font-size", String(Math.max(7, Math.round(bfs + bc.fontDelta))));
        }
        if (bc.boldToggle != null) tn.setAttribute("font-weight", bc.boldToggle ? "700" : "400");
        if (bc.italicToggle != null) tn.setAttribute("font-style", bc.italicToggle ? "italic" : "normal");
        if (bc.underlineToggle != null) tn.setAttribute("text-decoration", bc.underlineToggle ? "underline" : "none");
        if (bc.textAlign) tn.setAttribute("text-anchor", bc.textAlign);
        if (bc.colorHex) tn.setAttribute("fill", bc.colorHex);
        if (bc.whiteHalo) {
          tn.setAttribute("stroke", "#ffffff"); tn.setAttribute("stroke-width", "4.5");
          tn.setAttribute("stroke-linejoin", "round"); tn.setAttribute("paint-order", "stroke");
        } else if (bc.textStrokeHex) {
          tn.setAttribute("stroke", bc.textStrokeHex); tn.setAttribute("stroke-width", String(bc.textStrokeWidth || 1.6));
          tn.setAttribute("stroke-linejoin", "round"); tn.setAttribute("paint-order", "stroke fill");
        }
        let textBb = rawBb;
        try { const nb = tn.getBBox(); if (nb && nb.width > 1) textBb = nb; } catch (err) { void err; }
        if ((bc.boxFill || bc.boxStroke) && textBb) {
          const bx = document.createElementNS(NS, "rect");
          bx.setAttribute("x", String(textBb.x - 8)); bx.setAttribute("y", String(textBb.y - 4));
          bx.setAttribute("width", String(textBb.width + 16)); bx.setAttribute("height", String(textBb.height + 8));
          bx.setAttribute("rx", String(bc.rx ?? 6)); bx.setAttribute("fill", bc.boxFill || "#ffffff");
          bx.setAttribute("stroke", bc.boxStroke || "none"); bx.setAttribute("stroke-width", String(bc.borderWidth ?? 1.2));
          if (bc.borderDash && bc.borderDash !== "none") bx.setAttribute("stroke-dasharray", bc.borderDash);
          g.insertBefore(bx, g.firstChild);
          rawBb = { x: textBb.x - 8, y: textBb.y - 4, width: textBb.width + 16, height: textBb.height + 8 };
        }
        if (bc.effect && bc.effect !== "none" && rawBb) applyEffectAttributes(g, bc.effect, rawBb, svg, bc.boxStroke || bc.colorHex || "#1e56c5");
      } else if ((bc.customAssetUri || bc.assetId) && rawBb && rawBb.width > 4) {
        const ra = (APP.payload?.rasterAssets || []).find((a) => a.id === bc.assetId);
        const vecXml = bc.assetId ? getManifestVecSvg(bc.assetId) : "";
        const uri = bc.customAssetUri || (ra ? ra.dataUri : "");
        const savedTexts = Array.from(g.querySelectorAll("text")).map((t) => t.cloneNode(true));
        if (uri) {
          g.innerHTML = `<image href="${uri}" x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" preserveAspectRatio="xMidYMid meet"/>`;
          savedTexts.forEach((t) => g.appendChild(t));
        } else if (vecXml) {
          const vbM = vecXml.match(/viewBox="([^"]+)"/);
          const vbP = (vbM ? vbM[1] : "0 0 120 100").trim().split(/[\s,]+/).map(Number);
          const vbw = vbP[2] || 120, vbh = vbP[3] || 100;
          const s = Math.min(rawBb.width / vbw, rawBb.height / vbh);
          const ox = rawBb.x + (rawBb.width - vbw * s) / 2 - (vbP[0] || 0) * s;
          const oy = rawBb.y + (rawBb.height - vbh * s) / 2 - (vbP[1] || 0) * s;
          const inner = vecXml.replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
          g.innerHTML = `<g transform="translate(${ox.toFixed(1)},${oy.toFixed(1)}) scale(${s.toFixed(4)})">${inner}</g>`;
          if (bc.colorHex || bc.strokeHex) applyVecRecolor(g, bc.colorHex, bc.strokeHex || bc.colorHex, blk.kind, bc.fillOpacity);
          savedTexts.forEach((t) => g.appendChild(t));
        }
      } else if (blk.kind === "connector") {
        Array.from(g.querySelectorAll("line, path, polyline")).forEach((ln) => {
          if (bc.colorHex) { ln.setAttribute("stroke", bc.colorHex); ln.style.stroke = ""; }
          if (bc.strokeWidth > 0) ln.setAttribute("stroke-width", String(bc.strokeWidth));
          if (bc.strokeDash === "none") ln.removeAttribute("stroke-dasharray");
          else if (bc.strokeDash) ln.setAttribute("stroke-dasharray", bc.strokeDash);
          const mkCol = bc.colorHex || ln.getAttribute("stroke") || "#2563eb";
          if (bc.startMarker && bc.startMarker !== "keep") {
            if (bc.startMarker === "none") ln.removeAttribute("marker-start");
            else ln.setAttribute("marker-start", ensureMarker(svg, bc.startMarker, mkCol, true));
          }
          if (bc.endMarker && bc.endMarker !== "keep") {
            if (bc.endMarker === "none") ln.removeAttribute("marker-end");
            else ln.setAttribute("marker-end", ensureMarker(svg, bc.endMarker, mkCol, false));
          }
        });
      } else if (blk.kind === "plate") {
        if (bc.styleId && bc.styleId !== "keep" && rawBb) {
          g.querySelectorAll("rect,polygon,path,ellipse").forEach((el) => { if (!el.closest("text")) el.setAttribute("display", "none"); });
          const rep = _buildPlateReplacement(bc.styleId, rawBb, col, bc.fillOpacity);
          if (rep) { const pg = document.createElementNS(NS, "g"); pg.innerHTML = rep; g.insertBefore(pg, g.firstChild); }
        } else {
          if (bc.colorHex || bc.strokeHex || bc.fillOpacity != null || bc.fillMode || bc.strokeMode || bc.strokeWidth > 0) {
            applyVecRecolor(g, bc.colorHex || pal.primary, bc.strokeHex || bc.colorHex, "plate", bc.fillOpacity, svg, blk.id, bc);
          }
          if (bc.rx != null && Number.isFinite(Number(bc.rx))) {
            g.querySelectorAll("rect").forEach((r) => { r.setAttribute("rx", String(bc.rx)); r.setAttribute("ry", String(bc.rx)); });
          }
        }
      } else if (bc.colorHex || bc.strokeHex || bc.fillMode || bc.strokeMode) {
        applyVecRecolor(g, bc.colorHex, bc.strokeHex || bc.colorHex, blk.kind, bc.fillOpacity, svg, blk.id, bc);
      }
      if (bc.rasterTone && bc.rasterTone !== "orig") {
        const fm = { bright: "brightness(1.07) contrast(1.04)", clay: "grayscale(1) brightness(1.08)", crisp: "contrast(1.12) saturate(1.06)" };
        g.querySelectorAll("image").forEach((im) => { im.style.filter = fm[bc.rasterTone] || ""; });
      }
      const xf = composeTransform(rawBb, bc);
      if (xf) g.setAttribute("transform", xf);
    }
    if (rawBb) {
      const dx = bc?.dx || 0, dy = bc?.dy || 0;
      const sx = bc?.scaleX ?? bc?.scale ?? 1, sy = bc?.scaleY ?? bc?.scale ?? 1;
      localBbox[blk.id] = {
        x: rawBb.x + rawBb.width / 2 + dx - (rawBb.width * sx) / 2,
        y: rawBb.y + rawBb.height / 2 + dy - (rawBb.height * sy) / 2,
        width: rawBb.width * sx, height: rawBb.height * sy,
      };
    }
  }

  const addedOrdered = [...(sc.addedItems || [])].filter((x) => !x.hidden).sort((a, b) => (a.zOffset || 0) - (b.zOffset || 0));
  const nonConns = addedOrdered.filter((x) => x.addType !== "connector");
  const conns = addedOrdered.filter((x) => x.addType === "connector");
  const mounted = new Map();
  const mountAdded = (item) => {
    const isUnder = Number(item.zOffset || 0) < 0;
    const host = isUnder ? underHost : addedHost;
    const g = document.createElementNS(NS, "g");
    g.setAttribute("class", `svg-atom kind-${item.kind || "module"}`);
    if (item.opacity != null) g.setAttribute("opacity", String(item.opacity));
    g.innerHTML = buildAddedItemMarkup(svg, item);
    host.appendChild(g);
    mounted.set(item.id, { g, host });
    const rawBb = decorateAttachedItem(g, svg, item, sc.paletteId, pal);
    if (rawBb) {
      try {
        const bb = g.getBBox();
        localBbox[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
      } catch (err) { void err; }
    }
  };
  nonConns.forEach(mountAdded);
  syncBoundConnectors(conns, localBbox);
  conns.forEach(mountAdded);
  for (const item of addedOrdered) {
    const rec = mounted.get(item.id);
    if (rec) rec.host.appendChild(rec.g);
  }

  svg.querySelectorAll('[data-hit-pad="1"], [data-hidden="1"], [data-caption-helper="1"]').forEach((el) => el.remove());
  svg.setAttribute("xmlns", NS);
  svg.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  const xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(svg);
  svg.innerHTML = "";
  return xml;
}

export function buildFigureThumbUrl(fig, isActive) {
  const sc = getScene(fig.id);
  const sig = _sceneSig(fig, sc);
  const cached = _thumbCache.get(fig.id);
  if (cached && cached.sig === sig && cached.url) return cached.url;

  let svgStr = "";
  if (isActive && !APP.compareOrig && document.getElementById("mainSvg")?.querySelector("#atomsLayer")) {
    svgStr = serializeCleanSvg({ includeCaption: true });
  } else {
    svgStr = renderFigureOffscreenSvg(fig, sc);
  }
  svgStr = _applyCachedInlineImages(svgStr, fig.id);
  const url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
  if (cached?.url) setTimeout(() => URL.revokeObjectURL(cached.url), 4000);
  _thumbCache.set(fig.id, { sig, url });
  return url;
}

export function invalidateFigureThumb(figId) {
  const cached = _thumbCache.get(figId);
  if (cached?.url) setTimeout(() => URL.revokeObjectURL(cached.url), 3000);
  _thumbCache.delete(figId);
}

export function hydrateMissingFigureScenes(onHydrated) {
  const figs = APP.payload?.figures || [];
  const missing = figs.filter((f) => f?.id && !APP.scenes[f.id] && !_hydrating.has(f.id));
  if (!missing.length) return;
  let ptr = 0;
  const worker = async () => {
    while (ptr < missing.length) {
      const f = missing[ptr++];
      if (!f || APP.scenes[f.id] || _hydrating.has(f.id)) continue;
      _hydrating.add(f.id);
      const r = await apiGet(`/api/inspect?fig=${encodeURIComponent(f.id)}&versionOnly=1&includeScene=1`);
      _hydrating.delete(f.id);
      if (r?.ok && r.scene) {
        APP.scenes[f.id] = r.scene;
        invalidateFigureThumb(f.id);
        onHydrated?.(f.id);
      }
    }
  };
  for (let i = 0; i < 2; i++) worker();
}
