/* Live SVG Canvas Renderer (Formula + Exploded Raw Parts + True Stack Order + Overlap Highlighter) */

import { getMultiItemOrientedFrame, getSingleItemOrientedFrame, renderTransformHandles } from "/js/canvas-transform-ops.js";
import { renderConnectorOverlay, syncBoundConnectors } from "/js/connector-edit.js";
import { renderEditablePathHandles } from "/js/optics-primitives.js";
import { buildCaptionLayerMarkup, computeCaptionHeight, getCaptionAreaSpec } from "/js/panel-layout-ops.js";
import { isBackdropItem, renderPickDecor } from "/js/pick-mode.js";
import { CANVAS_STYLES } from "/js/catalogs.js";
import { APP, escAttr, findItem, getCurFig, getPal, getScene, hexRgba, isLocked } from "/js/state.js";
import { renderLiveRulers, updateVenueFontWarning } from "/js/studio-collab-ui.js";
import { ensureMarker, getManifestVecSvg } from "/js/svg-shapes.js";
import { applyVecRecolor, buildAddedItemMarkup, decorateAttachedItem } from "/js/svg-item-render.js";
import { applySemanticPaletteToGroup } from "/js/theme-engine.js";
import { applyEffectAttributes } from "/js/textbox-wordart.js";

let _bindElementEvents = () => {};
let _applyCanvasTransform = () => {};
let _updateFloatBar = () => {};

export function registerRenderCallbacks(cbs) {
  if (cbs.bindElementEvents) _bindElementEvents = cbs.bindElementEvents;
  if (cbs.applyCanvasTransform) _applyCanvasTransform = cbs.applyCanvasTransform;
  if (cbs.updateFloatBar) _updateFloatBar = cbs.updateFloatBar;
}

export function composeTransform(bb, bc) {
  if (!bb || !bc) return "";
  const dx = bc.dx || 0, dy = bc.dy || 0, fx = bc.flipX ? -1 : 1, rot = bc.rotate || 0;
  const sx = (bc.scaleX ?? bc.scale ?? 1), sy = (bc.scaleY ?? bc.scale ?? 1);
  if (!dx && !dy && Math.abs(sx - 1) < 0.002 && Math.abs(sy - 1) < 0.002 && fx === 1 && !rot) return "";
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const parts = [];
  if (dx || dy) parts.push(`translate(${dx.toFixed(1)},${dy.toFixed(1)})`);
  if (rot || Math.abs(sx - 1) >= 0.002 || Math.abs(sy - 1) >= 0.002 || fx !== 1) {
    parts.push(`translate(${cx.toFixed(1)},${cy.toFixed(1)})`);
    if (rot) parts.push(`rotate(${rot})`);
    if (Math.abs(sx - 1) >= 0.002 || Math.abs(sy - 1) >= 0.002 || fx !== 1) parts.push(`scale(${(sx * fx).toFixed(4)},${sy.toFixed(4)})`);
    parts.push(`translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})`);
  }
  return parts.join(" ");
}

function buildPlateReplacement(sid, bb, col, fillOp) {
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

function computeOverlaps(fig, sc) {
  const texts = [];
  const mainSvg = document.getElementById("mainSvg");
  const rctm = mainSvg && typeof mainSvg.getCTM === "function" ? mainSvg.getCTM() : null;
  for (const [id, b] of Object.entries(APP.bboxMap)) {
    const it = findItem(id, fig);
    if (!it || (it.kind !== "text" && it.kind !== "formula")) continue;
    const bc = it.isAdded ? null : sc.blocks[id];
    if (bc && bc.hidden) continue;
    let tb = b;
    if (it.isAdded && it.addType === "text" && !it.boxFill && !it.boxStroke) {
      const tEl = document.querySelector(`#contentLayer [data-bid="${id}"] text`);
      if (tEl) {
        try {
          const r = tEl.getBBox();
          const ctm = typeof tEl.getCTM === "function" ? tEl.getCTM() : null;
          if (r.width > 1 && r.height > 1 && ctm && rctm && Math.abs(Number(it.rotate || 0)) > 0.5) {
            const m = rctm.inverse().multiply(ctm);
            const pts = [
              [r.x, r.y], [r.x + r.width, r.y], [r.x, r.y + r.height], [r.x + r.width, r.y + r.height],
            ].map(([px, py]) => ({ x: m.a * px + m.c * py + m.e, y: m.b * px + m.d * py + m.f }));
            const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
            tb = { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
          } else if (r.width > 1 && r.height > 1) {
            tb = { x: r.x, y: r.y, width: r.width, height: r.height };
          }
        } catch (err) { void err; }
      }
    }
    texts.push({ id, b: tb, owner: id, isRaw: false });
  }
  // Include inline <text> nodes inside raw_svg (add_vec_*) so live overlap badge NEVER misses raw_svg collisions!
  if (mainSvg && rctm) {
    for (const rawG of Array.from(mainSvg.querySelectorAll('#contentLayer g.svg-atom[data-bid^="add_vec_"]'))) {
      if (rawG.getAttribute("data-hidden") === "1") continue;
      const ownerId = rawG.getAttribute("data-bid") || "";
      let tIdx = 0;
      for (const tEl of Array.from(rawG.querySelectorAll("text"))) {
        if (!(tEl.textContent || "").trim()) continue;
        try {
          const r = tEl.getBBox();
          const ctm = typeof tEl.getCTM === "function" ? tEl.getCTM() : null;
          if (!r || r.width <= 1 || r.height <= 1 || !ctm) continue;
          const m = rctm.inverse().multiply(ctm);
          const pts = [[r.x, r.y], [r.x + r.width, r.y], [r.x, r.y + r.height], [r.x + r.width, r.y + r.height]]
            .map(([px, py]) => ({ x: m.a * px + m.c * py + m.e, y: m.b * px + m.d * py + m.f }));
          const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
          texts.push({ id: `${ownerId}#t${tIdx++}`, owner: ownerId, isRaw: true, b: { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) } });
        } catch (err) { void err; }
      }
    }
  }
  const pairs = [];
  for (let i = 0; i < texts.length; i++) {
    for (let j = i + 1; j < texts.length; j++) {
      const a = texts[i].b, b = texts[j].b;
      const ox = Math.min(a.x + a.width, b.x + b.width) - max2(a.x, b.x);
      const oy = Math.min(a.y + a.height, b.y + b.height) - max2(a.y, b.y);
      if (ox > 2.5 && oy > 2.5) {
        pairs.push({ ids: [texts[i].id, texts[j].id], x: max2(a.x, b.x), y: max2(a.y, b.y), w: ox, h: oy });
      }
    }
  }
  return pairs;
}
function max2(a, b) { return a > b ? a : b; }

export function renderCanvas() {
  const svg = document.getElementById("mainSvg");
  const fig = getCurFig();
  if (!fig || !svg) return;
  const sc = getScene(fig.id);
  const pal = getPal(sc.paletteId);
  const bgObj = CANVAS_STYLES.find((c) => c.id === sc.canvasBgId) || CANVAS_STYLES[0];
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const capSpec = !APP.compareOrig ? getCaptionAreaSpec(sc) : null;
  const capH = capSpec ? computeCaptionHeight(vw, capSpec) : 0;
  const totalH = vh + capH;

  svg.setAttribute("viewBox", `0 0 ${vw} ${totalH}`);
  svg.setAttribute("width", String(vw));
  svg.setAttribute("height", String(totalH));
  svg.dataset.baseHeight = String(vh);
  svg.dataset.baseWidth = String(vw);

  let bgDecor = "";
  if (!APP.compareOrig) {
    if (bgObj.frame === "corners") bgDecor = `<path d="M12,34V12h22 M${vw - 34},12h22v22 M12,${vh - 34}v22h22 M${vw - 34},${vh - 12}h22v-22" fill="none" stroke="${pal.primary}" stroke-width="1.8" opacity="0.65"/>`;
    else if (bgObj.frame === "journal_rule") bgDecor = `<line x1="16" y1="10" x2="${vw - 16}" y2="10" stroke="${pal.ink}" stroke-width="2"/><line x1="16" y1="${vh - 10}" x2="${vw - 16}" y2="${vh - 10}" stroke="#cbd5e1"/>`;
    else if (bgObj.frame === "dotgrid") bgDecor = `<rect width="${vw}" height="${vh}" fill="url(#sfs_dotgrid)"/>`;
  }

  const customBg = !APP.compareOrig && sc.canvasBgHex ? sc.canvasBgHex : bgObj.bg;
  const isTransBg = !APP.compareOrig && Boolean(sc.canvasTransparent);
  const bgRect = isTransBg ? "" : `<rect data-bg-rect="1" x="0" y="0" width="${vw}" height="${totalH}" fill="${APP.compareOrig ? "#ffffff" : customBg}"/>`;
  const captionXml = capSpec ? buildCaptionLayerMarkup(vw, vh, capSpec, false) : "";
  svg.innerHTML = `
    <defs>
      <pattern id="sfs_dotgrid" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="9" cy="9" r="0.9" fill="#cbd5e1" opacity="0.75"/></pattern>
      ${fig.defs || ""}
    </defs>
    <g id="backdropLayer">${bgRect}${bgDecor}</g>
    <g id="contentLayer">
      <g id="passiveUnderLayer" pointer-events="none">${fig.passiveUnder || ""}</g>
      <g id="underAtomsLayer"></g>
      <g id="atomsLayer"></g>
      <g id="passiveOverLayer" pointer-events="none">${fig.passiveOver || ""}</g>
      <g id="addedLayer"></g>
      ${captionXml ? `<g id="captionAreaLayer">${captionXml}</g>` : ""}
    </g>
    <g id="aiMarkersLayer" pointer-events="none"></g>
    <g id="overlapLayer" pointer-events="none"></g>
    <g id="ctxHoverLayer" pointer-events="none"></g>
    <g id="snapGuidesLayer" pointer-events="none"></g>
    <g id="overlayLayer"></g>
    <g id="draftLayer" pointer-events="none"></g>
  `;

  const ns = "http://www.w3.org/2000/svg";
  const underHost = document.getElementById("underAtomsLayer");
  const atomsHost = document.getElementById("atomsLayer");
  const addedHost = document.getElementById("addedLayer");
  const aiHost = document.getElementById("aiMarkersLayer");
  const ovHost = document.getElementById("overlayLayer");

  APP.bboxMap = {};
  APP.rawBboxMap = {};
  const underStack = [];
  const origStack = [];
  const overStack = [];
  const regStack = [];

  const rank = (b) => (b.kind === "plate" ? 0 : (b.kind === "text" || b.kind === "formula" ? 200 : 100));
  const ordered = [...(fig.blocks || [])].sort((a, b) => {
    const za = APP.compareOrig ? 0 : ((sc.blocks[a.id]?.zOffset) || 0);
    const zb = APP.compareOrig ? 0 : ((sc.blocks[b.id]?.zOffset) || 0);
    return (rank(a) + za * 10) - (rank(b) + zb * 10);
  });

  for (const blk of ordered) {
    const bc = APP.compareOrig ? null : (sc.blocks[blk.id] || null);
    const g = document.createElementNS(ns, "g");
    g.setAttribute("class", `svg-atom kind-${blk.kind}${bc && bc.locked ? " is-locked" : ""}`);
    g.setAttribute("data-bid", blk.id);
    g.innerHTML = blk.svg;
    atomsHost.appendChild(g);

    let rawBb = null;
    try { rawBb = g.getBBox(); } catch (err) { rawBb = null; }
    if (rawBb) APP.rawBboxMap[blk.id] = { x: rawBb.x, y: rawBb.y, width: rawBb.width, height: rawBb.height };

    if (!APP.compareOrig && sc.paletteId !== "original") {
      applySemanticPaletteToGroup(g, pal, svg);
    }

    if (bc) {
      if (bc.hidden) {
        g.setAttribute("data-hidden", "1"); g.setAttribute("opacity", "0"); g.style.pointerEvents = "none";
      } else {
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
            tn.setAttribute("data-halo", "true");
          } else if (bc.textStrokeHex) {
            tn.setAttribute("stroke", bc.textStrokeHex);
            tn.setAttribute("stroke-width", String(bc.textStrokeWidth || 1.6));
            tn.setAttribute("stroke-linejoin", "round");
            tn.setAttribute("paint-order", "stroke fill");
          }
          let textBb = rawBb;
          try {
            const nb = tn.getBBox();
            if (nb && nb.width > 1 && nb.height > 1) textBb = nb;
          } catch (err) { void err; }
          if ((bc.boxFill || bc.boxStroke) && textBb) {
            const padX = 8, padY = 4;
            const bx = document.createElementNS(ns, "rect");
            bx.setAttribute("x", String(textBb.x - padX)); bx.setAttribute("y", String(textBb.y - padY));
            bx.setAttribute("width", String(textBb.width + padX * 2)); bx.setAttribute("height", String(textBb.height + padY * 2));
            bx.setAttribute("rx", String(bc.rx ?? 6));
            bx.setAttribute("fill", bc.boxFill || "#ffffff");
            bx.setAttribute("stroke", bc.boxStroke || "none");
            bx.setAttribute("stroke-width", String(bc.borderWidth ?? 1.2));
            if (bc.borderDash && bc.borderDash !== "none") bx.setAttribute("stroke-dasharray", bc.borderDash);
            g.insertBefore(bx, g.firstChild);
            rawBb = { x: textBb.x - padX, y: textBb.y - padY, width: textBb.width + padX * 2, height: textBb.height + padY * 2 };
            APP.rawBboxMap[blk.id] = rawBb;
          }
          if (bc.effect && bc.effect !== "none" && rawBb) {
            applyEffectAttributes(g, bc.effect, rawBb, svg, bc.boxStroke || bc.colorHex || "#1e56c5");
          }
        } else if ((bc.customAssetUri || bc.assetId) && rawBb && rawBb.width > 4) {
          const ra = (APP.payload.rasterAssets || []).find((a) => a.id === bc.assetId);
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
          const lns = Array.from(g.querySelectorAll("line, path, polyline")).filter((el) => el.getAttribute("data-hit-pad") !== "1");
          lns.forEach((ln) => {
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
            const rep = buildPlateReplacement(bc.styleId, rawBb, col, bc.fillOpacity);
            if (rep) { const pg = document.createElementNS(ns, "g"); pg.innerHTML = rep; g.insertBefore(pg, g.firstChild); }
          } else {
            if (bc.colorHex || bc.strokeHex || bc.fillOpacity != null || bc.fillMode || bc.strokeMode || bc.strokeWidth > 0) {
              applyVecRecolor(g, bc.colorHex || pal.primary, bc.strokeHex || bc.colorHex, "plate", bc.fillOpacity, svg, blk.id, bc);
            }
            if (bc.rx != null && Number.isFinite(Number(bc.rx))) {
              g.querySelectorAll("rect").forEach((r) => { r.setAttribute("rx", String(bc.rx)); r.setAttribute("ry", String(bc.rx)); });
            }
            if (bc.strokeDash === "none") g.querySelectorAll("rect,path,polygon").forEach((r) => r.removeAttribute("stroke-dasharray"));
            else if (bc.strokeDash) g.querySelectorAll("rect,path,polygon").forEach((r) => r.setAttribute("stroke-dasharray", bc.strokeDash));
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
    }

    if (blk.kind === "connector" && !(bc && bc.hidden)) {
      g.querySelectorAll("line, path, polyline").forEach((ln) => {
        if (ln.getAttribute("data-hit-pad") === "1") return;
        const hit = ln.cloneNode(false);
        hit.setAttribute("data-hit-pad", "1"); hit.setAttribute("stroke", "transparent");
        hit.setAttribute("stroke-width", "16"); hit.setAttribute("fill", "none");
        hit.removeAttribute("marker-start"); hit.removeAttribute("marker-end");
        hit.style.pointerEvents = "stroke";
        g.appendChild(hit);
      });
    }

    if (rawBb) {
      const dx = (bc && !bc.hidden) ? (bc.dx || 0) : 0;
      const dy = (bc && !bc.hidden) ? (bc.dy || 0) : 0;
      const sx = (bc && !bc.hidden) ? (bc.scaleX ?? bc.scale ?? 1) : 1;
      const sy = (bc && !bc.hidden) ? (bc.scaleY ?? bc.scale ?? 1) : 1;
      const rot = (bc && !bc.hidden) ? (bc.rotate || 0) : 0;
      const cx = rawBb.x + rawBb.width / 2 + dx, cy = rawBb.y + rawBb.height / 2 + dy;
      const hw = (rawBb.width * sx) / 2, hh = (rawBb.height * sy) / 2;
      if (rot) {
        const rad = (rot * Math.PI) / 180, ca = Math.abs(Math.cos(rad)), sa = Math.abs(Math.sin(rad));
        const rw = hw * ca + hh * sa, rh = hw * sa + hh * ca;
        APP.bboxMap[blk.id] = { x: cx - rw, y: cy - rh, width: rw * 2, height: rh * 2 };
      } else {
        APP.bboxMap[blk.id] = { x: cx - hw, y: cy - hh, width: hw * 2, height: hh * 2 };
      }
      if (!(bc && bc.hidden)) origStack.push(blk.id);
      if (isBackdropItem(blk, APP.bboxMap[blk.id], vw, vh)) g.classList.add("is-backdrop");
    }
    _bindElementEvents(g, blk);
  }

  if (!APP.compareOrig) {
    const addedOrdered = [...(sc.addedItems || [])].sort((a, b) => (a.zOffset || 0) - (b.zOffset || 0));
    const nonConns = addedOrdered.filter((x) => !x.hidden && x.addType !== "connector");
    const conns = addedOrdered.filter((x) => !x.hidden && x.addType === "connector");
    const mountedById = new Map();
    const mountAdded = (item) => {
      const isUnder = Number(item.zOffset || 0) < 0 && underHost;
      const host = isUnder ? underHost : addedHost;
      const g = document.createElementNS(ns, "g");
      g.setAttribute("class", `svg-atom kind-${item.kind}${item.locked ? " is-locked" : ""}`);
      g.setAttribute("data-bid", item.id);
      if (item.opacity != null) g.setAttribute("opacity", String(item.opacity));

      g.innerHTML = buildAddedItemMarkup(svg, item);
      host.appendChild(g);
      mountedById.set(item.id, { g, host, isUnder });
      const rawBb = decorateAttachedItem(g, svg, item, sc.paletteId, pal);
      if (rawBb) {
        APP.rawBboxMap[item.id] = { x: rawBb.x, y: rawBb.y, width: rawBb.width, height: rawBb.height };
        const bb = g.getBBox();
        APP.bboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
        if (isBackdropItem(item, bb, vw, vh)) g.classList.add("is-backdrop");
      }
      _bindElementEvents(g, item);
    };
    nonConns.forEach(mountAdded);
    syncBoundConnectors(conns, APP.bboxMap);
    conns.forEach(mountAdded);
    // Reconcile true DOM z-order so connectors respect numeric zOffset (never pierce higher-z shapes/text)
    for (const item of addedOrdered) {
      if (item.hidden) continue;
      const rec = mountedById.get(item.id);
      if (!rec) continue;
      rec.host.appendChild(rec.g);
      if (APP.bboxMap[item.id]) {
        if (rec.isUnder) underStack.push(item.id);
        else overStack.push(item.id);
      }
    }

    for (const reg of (sc.aiRegions || [])) {
      const rg = document.createElementNS(ns, "g");
      rg.setAttribute("class", "svg-atom");
      rg.setAttribute("data-bid", reg.id);
      rg.style.pointerEvents = "all";
      rg.innerHTML = `<rect x="${reg.rect.x}" y="${reg.rect.y}" width="${reg.rect.w}" height="${reg.rect.h}" rx="5" fill="rgba(15,118,110,0.08)" stroke="#0f766e" stroke-width="1.5" stroke-dasharray="5 3"/>`;
      aiHost.appendChild(rg);
      APP.bboxMap[reg.id] = { x: reg.rect.x, y: reg.rect.y, width: reg.rect.w, height: reg.rect.h };
      regStack.push(reg.id);
      _bindElementEvents(rg, reg);
    }
  }

  // True front-to-back stacking order across underAtomsLayer -> atomsLayer -> addedLayer -> aiRegions
  APP.stackOrder = [...underStack, ...origStack, ...overStack, ...regStack].reverse();
  APP.overlapPairs = computeOverlaps(fig, sc);

  // Overlap red highlight overlay when toggled on
  const ovLayer = document.getElementById("overlapLayer");
  if (ovLayer && APP.showOverlaps && APP.overlapPairs.length) {
    ovLayer.innerHTML = APP.overlapPairs.map((o) => `<rect x="${(o.x - 4).toFixed(1)}" y="${(o.y - 4).toFixed(1)}" width="${(o.w + 8).toFixed(1)}" height="${(o.h + 8).toFixed(1)}" rx="4" fill="rgba(220,38,38,0.14)" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="4 2"/>`).join("");
  }

  if (!APP.compareOrig && APP.selectedIds.length) renderSelectionOverlay(ovHost, fig);
  if (!APP.compareOrig) renderPickDecor(ovHost, fig);

  const art = document.getElementById("artboard");
  if (art) {
    art.classList.toggle("grayscale", APP.grayscale || APP.visionMode === "grayscale");
    art.classList.toggle("is-transparent", !APP.compareOrig && Boolean(sc.canvasTransparent));
    art.setAttribute("data-vision", APP.grayscale ? "grayscale" : (APP.visionMode || "normal"));
  }
  const btnGray = document.getElementById("btnGray");
  btnGray?.classList.toggle("active", APP.grayscale || APP.visionMode === "grayscale");
  btnGray?.setAttribute("aria-pressed", String(APP.grayscale || APP.visionMode === "grayscale"));
  document.querySelectorAll("[data-vmode]").forEach((b) => b.classList.toggle("active", b.dataset.vmode === (APP.grayscale ? "grayscale" : APP.visionMode)));
  const vLbl = document.getElementById("sbVisionTag");
  if (vLbl) {
    const vm = APP.grayscale ? "grayscale" : (APP.visionMode || "normal");
    const vNames = { normal: "", grayscale: "黑白打印", deuteranopia: "绿弱色盲", protanopia: "红弱色盲", tritanopia: "蓝黄色盲" };
    vLbl.textContent = vNames[vm] || "";
    vLbl.classList.toggle("is-hidden", !vNames[vm]);
  }
  const btnSnap = document.getElementById("btnSnapToggle");
  btnSnap?.classList.toggle("active", APP.snapEnabled);
  btnSnap?.setAttribute("aria-pressed", String(APP.snapEnabled));
  document.getElementById("origBanner")?.classList.toggle("show", APP.compareOrig);
  document.getElementById("fpBanner")?.classList.toggle("show", APP.brushMode > 0);

  const ovBtn = document.getElementById("btnOverlapBadge");
  const ovSep = document.getElementById("overlapHudSep");
  if (ovBtn) {
    const n = APP.overlapPairs.length;
    ovBtn.textContent = `重叠 ${n}`;
    ovBtn.classList.toggle("is-hidden", n <= 0);
    ovSep?.classList.toggle("is-hidden", n <= 0);
    ovBtn.classList.toggle("has-warn", n > 0);
    ovBtn.classList.toggle("active", Boolean(APP.showOverlaps && n > 0));
  }
  _applyCanvasTransform();
  _updateFloatBar();
  updateVenueFontWarning();
  renderLiveRulers();
}

export function renderSelectionOverlay(ovHost, fig) {
  const ns = "http://www.w3.org/2000/svg";
  const ids = APP.selectedIds.filter((id) => APP.bboxMap[id]);
  if (!ids.length) return;
  const coarse = window.innerWidth <= 820 || window.matchMedia?.("(pointer: coarse)")?.matches;

  if (ids.length === 1) {
    const it = findItem(ids[0], fig);
    if (it && it.addType === "connector") {
      renderConnectorOverlay(ovHost, it, coarse);
      return;
    }
  }

  const pad = 3;
  let rx = 0, ry = 0, rw = 12, rh = 12, rotDeg = 0, rcx = 0, rcy = 0;
  const orientedFrame = ids.length === 1
    ? getSingleItemOrientedFrame(ids[0], fig)
    : getMultiItemOrientedFrame(ids, fig);
  if (orientedFrame) {
    rx = orientedFrame.lx - pad;
    ry = orientedFrame.ly - pad;
    rw = Math.max(orientedFrame.lw + pad * 2, 12);
    rh = Math.max(orientedFrame.lh + pad * 2, 12);
    rotDeg = orientedFrame.rot;
    rcx = orientedFrame.cx;
    rcy = orientedFrame.cy;
  } else {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const id of ids) {
      const b = APP.bboxMap[id];
      x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y);
      x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
    }
    rx = x0 - pad; ry = y0 - pad;
    rw = Math.max(x1 - x0 + pad * 2, 12); rh = Math.max(y1 - y0 + pad * 2, 12);
  }

  const g = document.createElementNS(ns, "g");
  g.setAttribute("id", "selBoxG");
  if (Math.abs(rotDeg) > 0.01) {
    const baseTf = `rotate(${rotDeg.toFixed(2)} ${rcx.toFixed(1)} ${rcy.toFixed(1)})`;
    g.setAttribute("transform", baseTf);
    g.dataset.baseTransform = baseTf;
  }
  const locked = ids.every((id) => isLocked(id, fig));
  const sc = locked ? "#f59e0b" : (ids.length === 1 && findItem(ids[0], fig)?.isAiRegion ? "#0f766e" : "#1e56c5");
  g.innerHTML = `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" fill="none" stroke="${sc}" stroke-width="1.4" ${locked ? 'stroke-dasharray="4 3"' : ""} pointer-events="none"/>`;

  if (!locked) {
    renderTransformHandles(g, rx, ry, rw, rh, ids, sc, coarse, fig, { rot: rotDeg, cx: rcx, cy: rcy });
    if (ids.length === 1) {
      const single = findItem(ids[0], fig);
      if (single?.shapeType === "geo_editable_path") {
        const toSvg = (cx, cy) => {
          const svg = document.getElementById("mainSvg");
          const r = svg.getBoundingClientRect();
          const vb = (svg.getAttribute("viewBox") || "0 0 900 540").split(/[\s,]+/).map(Number);
          let px = (vb[0] || 0) + (cx - r.left) * ((vb[2] || 900) / Math.max(r.width, 1));
          let py = (vb[1] || 0) + (cy - r.top) * ((vb[3] || 540) / Math.max(r.height, 1));
          if (Math.abs(rotDeg) > 0.01) {
            const a = (-rotDeg * Math.PI) / 180;
            const dx = px - rcx, dy = py - rcy;
            px = rcx + dx * Math.cos(a) - dy * Math.sin(a);
            py = rcy + dx * Math.sin(a) + dy * Math.cos(a);
          }
          return { x: px, y: py };
        };
        renderEditablePathHandles(g, single, toSvg, renderCanvas);
      }
    }
  }
  ovHost.appendChild(g);
}

export function serializeCleanSvg(opts = {}) {
  const mainSvg = document.getElementById("mainSvg");
  const clone = mainSvg.cloneNode(true);
  ["overlayLayer", "draftLayer", "aiMarkersLayer", "snapGuidesLayer", "overlapLayer", "ctxHoverLayer"].forEach((id) => {
    const el = clone.querySelector(`#${id}`);
    if (el) el.remove();
  });
  clone.querySelectorAll('[data-hit-pad="1"], [data-hidden="1"], [data-caption-helper="1"]').forEach((el) => el.remove());
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  const capSpec = getCaptionAreaSpec(sc);
  const includeCap = opts.includeCaption ?? (capSpec ? capSpec.includeInExport : false);
  if (capSpec && !includeCap) {
    clone.querySelector("#captionAreaLayer")?.remove();
    const bw = Number(mainSvg.dataset.baseWidth || fig?.width || 900);
    const bh = Number(mainSvg.dataset.baseHeight || fig?.height || 540);
    clone.setAttribute("viewBox", `0 0 ${bw} ${bh}`);
    clone.setAttribute("width", String(bw));
    clone.setAttribute("height", String(bh));
    const bgr = clone.querySelector('[data-bg-rect="1"]');
    if (bgr) bgr.setAttribute("height", String(bh));
  }
  clone.removeAttribute("data-base-height");
  clone.removeAttribute("data-base-width");
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
}
