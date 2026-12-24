/* Live SVG Canvas Renderer (Formula + Exploded Raw Parts + True Stack Order + Overlap Highlighter) */

import { CANVAS_STYLES } from "/js/catalogs.js";
import { APP, escAttr, findItem, getCurFig, getPal, getScene, hexRgba, isLocked } from "/js/state.js";
import { buildGradientDef, ensureMarker, getManifestVecSvg, renderConnectorMarkup, renderShapeMarkup } from "/js/svg-shapes.js";
import { renderImageItemMarkup } from "/js/specimen-tools.js";
import { applySemanticPaletteToGroup } from "/js/theme-engine.js";
import { applyEffectAttributes, renderEnhancedTextMarkup } from "/js/textbox-wordart.js";

let _bindElementEvents = () => {};
let _startCornerResize = () => {};
let _startConnectorHandleDrag = () => {};
let _applyCanvasTransform = () => {};
let _updateFloatBar = () => {};

export function registerRenderCallbacks(cbs) {
  if (cbs.bindElementEvents) _bindElementEvents = cbs.bindElementEvents;
  if (cbs.startCornerResize) _startCornerResize = cbs.startCornerResize;
  if (cbs.startConnectorHandleDrag) _startConnectorHandleDrag = cbs.startConnectorHandleDrag;
  if (cbs.applyCanvasTransform) _applyCanvasTransform = cbs.applyCanvasTransform;
  if (cbs.updateFloatBar) _updateFloatBar = cbs.updateFloatBar;
}

export function composeTransform(bb, bc) {
  if (!bb || !bc) return "";
  const dx = bc.dx || 0, dy = bc.dy || 0, sc = bc.scale || 1, fx = bc.flipX ? -1 : 1, rot = bc.rotate || 0;
  if (!dx && !dy && Math.abs(sc - 1) < 0.002 && fx === 1 && !rot) return "";
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const parts = [];
  if (dx || dy) parts.push(`translate(${dx.toFixed(1)},${dy.toFixed(1)})`);
  if (rot || Math.abs(sc - 1) >= 0.002 || fx !== 1) {
    parts.push(`translate(${cx.toFixed(1)},${cy.toFixed(1)})`);
    if (rot) parts.push(`rotate(${rot})`);
    if (Math.abs(sc - 1) >= 0.002 || fx !== 1) parts.push(`scale(${(sc * fx).toFixed(4)},${sc.toFixed(4)})`);
    parts.push(`translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})`);
  }
  return parts.join(" ");
}

function applyVecRecolor(g, fillHex, strokeHex, kind, fillOp, svgRoot = null, gid = "", bc = null) {
  const shapes = Array.from(g.querySelectorAll("rect, path, polygon, circle, ellipse, line, polyline"))
    .filter((s) => !s.closest("text") && s.getAttribute("data-hit-pad") !== "1");
  const fillMode = bc?.fillMode || "";
  const strokeMode = bc?.strokeMode || "";
  const gradUrl = (fillMode === "gradient" && svgRoot && gid)
    ? buildGradientDef(svgRoot, `grad_${gid}`, fillHex || "#2563eb", bc?.fillHex2 || "", fillOp ?? (kind === "plate" ? 0.28 : 0.25), bc?.gradAngle ?? 90)
    : "";
  shapes.forEach((sh, idx) => {
    const f = (sh.style?.fill || sh.getAttribute("fill") || "").trim().toLowerCase();
    const s = (sh.style?.stroke || sh.getAttribute("stroke") || "").trim().toLowerCase();
    const isWhite = ["#fff", "#ffffff", "white", "rgb(255, 255, 255)", "rgb(255,255,255)"].includes(f);
    if (strokeMode === "none") {
      sh.setAttribute("stroke", "none"); sh.style.stroke = "";
    } else if (strokeHex && s && s !== "none") {
      sh.setAttribute("stroke", strokeHex); sh.style.stroke = "";
    }
    if (bc?.strokeWidth > 0 && strokeMode !== "none" && s && s !== "none") {
      sh.setAttribute("stroke-width", String(bc.strokeWidth));
    }
    if (fillMode === "none") {
      sh.setAttribute("fill", "none"); sh.style.fill = "";
    } else if (gradUrl && f && f !== "none") {
      sh.setAttribute("fill", gradUrl); sh.style.fill = "";
    } else if (fillHex && f && f !== "none" && !isWhite) {
      const isEdge = kind === "plate" && idx === shapes.length - 1 && shapes.length >= 2;
      const op = bc?.addType === "raw_svg" ? Math.max(0.65, fillOp ?? 0.95) : (fillOp ?? (kind === "plate" ? 0.26 : 0.22));
      sh.setAttribute("fill", isEdge ? fillHex : hexRgba(fillHex, op));
      sh.style.fill = "";
    }
  });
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
  for (const [id, b] of Object.entries(APP.bboxMap)) {
    const it = findItem(id, fig);
    if (!it || (it.kind !== "text" && it.kind !== "formula")) continue;
    const bc = it.isAdded ? null : sc.blocks[id];
    if (bc && bc.hidden) continue;
    let tb = b;
    if (it.isAdded && it.addType === "text" && !it.boxFill && !it.boxStroke) {
      const tEl = document.querySelector(`#addedLayer [data-bid="${id}"] text`);
      if (tEl) {
        try {
          const r = tEl.getBBox();
          if (r.width > 1 && r.height > 1) tb = { x: r.x, y: r.y, width: r.width, height: r.height };
        } catch (err) { void err; }
      }
    }
    texts.push({ id, b: tb });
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

  svg.setAttribute("viewBox", fig.viewBox || `0 0 ${vw} ${vh}`);
  svg.setAttribute("width", String(vw));
  svg.setAttribute("height", String(vh));

  let bgDecor = "";
  if (!APP.compareOrig) {
    if (bgObj.frame === "corners") bgDecor = `<path d="M12,34V12h22 M${vw - 34},12h22v22 M12,${vh - 34}v22h22 M${vw - 34},${vh - 12}h22v-22" fill="none" stroke="${pal.primary}" stroke-width="1.8" opacity="0.65"/>`;
    else if (bgObj.frame === "journal_rule") bgDecor = `<line x1="16" y1="10" x2="${vw - 16}" y2="10" stroke="${pal.ink}" stroke-width="2"/><line x1="16" y1="${vh - 10}" x2="${vw - 16}" y2="${vh - 10}" stroke="#cbd5e1"/>`;
    else if (bgObj.frame === "dotgrid") bgDecor = `<rect width="${vw}" height="${vh}" fill="url(#sfs_dotgrid)"/>`;
  }

  const customBg = !APP.compareOrig && sc.canvasBgHex ? sc.canvasBgHex : bgObj.bg;
  const isTransBg = !APP.compareOrig && Boolean(sc.canvasTransparent);
  const bgRect = isTransBg ? "" : `<rect x="0" y="0" width="${vw}" height="${vh}" fill="${APP.compareOrig ? "#ffffff" : customBg}"/>`;
  svg.innerHTML = `
    <defs>
      <pattern id="sfs_dotgrid" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="9" cy="9" r="0.9" fill="#cbd5e1" opacity="0.75"/></pattern>
      ${fig.defs || ""}
    </defs>
    <g id="backdropLayer">${bgRect}${bgDecor}</g>
    <g id="contentLayer">
      <g id="passiveUnderLayer" pointer-events="none">${fig.passiveUnder || ""}</g>
      <g id="atomsLayer"></g>
      <g id="passiveOverLayer" pointer-events="none">${fig.passiveOver || ""}</g>
      <g id="addedLayer"></g>
    </g>
    <g id="aiMarkersLayer" pointer-events="none"></g>
    <g id="overlapLayer" pointer-events="none"></g>
    <g id="ctxHoverLayer" pointer-events="none"></g>
    <g id="snapGuidesLayer" pointer-events="none"></g>
    <g id="overlayLayer"></g>
    <g id="draftLayer" pointer-events="none"></g>
  `;

  const ns = "http://www.w3.org/2000/svg";
  const atomsHost = document.getElementById("atomsLayer");
  const addedHost = document.getElementById("addedLayer");
  const aiHost = document.getElementById("aiMarkersLayer");
  const ovHost = document.getElementById("overlayLayer");

  APP.bboxMap = {};
  APP.rawBboxMap = {};
  const renderedStack = [];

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
      const s = (bc && !bc.hidden) ? (bc.scale || 1) : 1;
      const cx = rawBb.x + rawBb.width / 2 + dx, cy = rawBb.y + rawBb.height / 2 + dy;
      APP.bboxMap[blk.id] = { x: cx - rawBb.width * s / 2, y: cy - rawBb.height * s / 2, width: rawBb.width * s, height: rawBb.height * s };
      if (!(bc && bc.hidden)) renderedStack.push(blk.id);
    }
    _bindElementEvents(g, blk);
  }

  if (!APP.compareOrig) {
    const addedOrdered = [...(sc.addedItems || [])].sort((a, b) => (a.zOffset || 0) - (b.zOffset || 0));
    for (const item of addedOrdered) {
      if (item.hidden) continue;
      const g = document.createElementNS(ns, "g");
      g.setAttribute("class", `svg-atom kind-${item.kind}${item.locked ? " is-locked" : ""}`);
      g.setAttribute("data-bid", item.id);
      if (item.opacity != null) g.setAttribute("opacity", String(item.opacity));

      if (item.addType === "text") {
        g.innerHTML = renderEnhancedTextMarkup(item, svg);
      } else if (item.addType === "formula") {
        const ow = Math.max(item.origW || item.w || 100, 1);
        const oh = Math.max(item.origH || item.h || 30, 1);
        const sx = (item.w || ow) / ow, sy = (item.h || oh) / oh;
        const inner = (item.svgMarkup || "").replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
        const bg = item.whiteBg !== false
          ? `<rect x="${(item.x - 4).toFixed(1)}" y="${(item.y - 3).toFixed(1)}" width="${(item.w + 8).toFixed(1)}" height="${(item.h + 6).toFixed(1)}" rx="4" fill="rgba(255,255,255,0.92)" stroke="none"/>`
          : `<rect data-hit-pad="1" x="${(item.x - 3).toFixed(1)}" y="${(item.y - 2).toFixed(1)}" width="${(item.w + 6).toFixed(1)}" height="${(item.h + 4).toFixed(1)}" fill="transparent"/>`;
        g.innerHTML = `${bg}<g transform="translate(${item.x.toFixed(1)},${item.y.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)})">${inner}</g>`;
      } else if (item.addType === "chart") {
        const ow = Math.max(item.origW || item.w || 280, 1);
        const oh = Math.max(item.origH || item.h || 195, 1);
        const cw = item.w || ow, ch = item.h || oh;
        const inner = (item.svgMarkup || "").replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
        const strokeAttr = item.cardBorder !== false ? `stroke="#cbd5e1" stroke-width="1"` : `stroke="none"`;
        const bg = item.whiteBg !== false
          ? `<rect x="${(item.x - 4).toFixed(1)}" y="${(item.y - 4).toFixed(1)}" width="${(cw + 8).toFixed(1)}" height="${(ch + 8).toFixed(1)}" rx="6" fill="#ffffff" ${strokeAttr}/>`
          : `<rect data-hit-pad="1" x="${(item.x - 3).toFixed(1)}" y="${(item.y - 3).toFixed(1)}" width="${(cw + 6).toFixed(1)}" height="${(ch + 6).toFixed(1)}" fill="transparent"/>`;
        g.innerHTML = `${bg}<svg x="${item.x.toFixed(1)}" y="${item.y.toFixed(1)}" width="${cw.toFixed(1)}" height="${ch.toFixed(1)}" viewBox="0 0 ${ow.toFixed(1)} ${oh.toFixed(1)}" preserveAspectRatio="none" overflow="hidden">${inner}</svg>`;
      } else if (item.addType === "raw_svg") {
        if (item.rawViewBox) {
          const vbp = String(item.rawViewBox).trim().split(/[\s,]+/).map(Number);
          const vx = vbp[0] || 0, vy = vbp[1] || 0, vw0 = Math.max(vbp[2] || 100, 1), vh0 = Math.max(vbp[3] || 100, 1);
          const sx = (item.w || vw0) / vw0, sy = (item.h || vh0) / vh0;
          g.innerHTML = `<g transform="translate(${(item.x || 0).toFixed(1)},${(item.y || 0).toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)}) translate(${(-vx).toFixed(1)},${(-vy).toFixed(1)})">${item.svgMarkup || ""}</g>`;
        } else {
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
          g.innerHTML = pts.length ? `<g transform="${pts.join(" ")}">${item.svgMarkup || ""}</g>` : (item.svgMarkup || "");
        }
        const rFill = item.fillHex || item.colorHex || "";
        const rStroke = item.strokeHex || item.colorHex || "";
        if (rFill || rStroke || item.fillMode === "none" || item.strokeMode === "none") {
          applyVecRecolor(g, rFill, rStroke, item.kind, item.fillOpacity ?? 1.0, svg, item.id, item);
        }
      } else if (item.addType === "image") {
        g.innerHTML = renderImageItemMarkup(svg, item);
      } else if (item.addType === "shape") {
        g.innerHTML = renderShapeMarkup(svg, item);
      } else if (item.addType === "connector") {
        g.innerHTML = renderConnectorMarkup(svg, item);
      }
      if (item.rotate && item.addType !== "raw_svg") {
        const cx = item.x + (item.w || item.width || 40) / 2, cy = item.y + (item.h || item.height || 20) / 2;
        g.setAttribute("transform", `rotate(${item.rotate} ${cx} ${cy})`);
      }
      if (sc.paletteId !== "original" && item.addType !== "chart" && item.addType !== "image") {
        applySemanticPaletteToGroup(g, pal, svg);
      }
      addedHost.appendChild(g);
      try {
        const bb = g.getBBox();
        if (item.effect && item.effect !== "none") {
          applyEffectAttributes(g, item.effect, bb, svg, item.strokeHex || item.fillHex || item.colorHex || "#1e56c5");
        }
        APP.rawBboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
        APP.bboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
        renderedStack.push(item.id);
      } catch (err) {
        // Skip empty SVG nodes
      }
      _bindElementEvents(g, item);
    }

    for (const reg of (sc.aiRegions || [])) {
      const rg = document.createElementNS(ns, "g");
      rg.setAttribute("class", "svg-atom");
      rg.setAttribute("data-bid", reg.id);
      rg.style.pointerEvents = "all";
      rg.innerHTML = `<rect x="${reg.rect.x}" y="${reg.rect.y}" width="${reg.rect.w}" height="${reg.rect.h}" rx="5" fill="rgba(15,118,110,0.08)" stroke="#0f766e" stroke-width="1.5" stroke-dasharray="5 3"/>`;
      aiHost.appendChild(rg);
      APP.bboxMap[reg.id] = { x: reg.rect.x, y: reg.rect.y, width: reg.rect.w, height: reg.rect.h };
      renderedStack.push(reg.id);
      _bindElementEvents(rg, reg);
    }
  }

  // True front-to-back stacking order for Layers tab & Overlap Click-Through
  APP.stackOrder = renderedStack.reverse();
  APP.overlapPairs = computeOverlaps(fig, sc);

  // Overlap red highlight overlay when toggled on
  const ovLayer = document.getElementById("overlapLayer");
  if (ovLayer && APP.showOverlaps && APP.overlapPairs.length) {
    ovLayer.innerHTML = APP.overlapPairs.map((o) => `<rect x="${(o.x - 4).toFixed(1)}" y="${(o.y - 4).toFixed(1)}" width="${(o.w + 8).toFixed(1)}" height="${(o.h + 8).toFixed(1)}" rx="4" fill="rgba(220,38,38,0.14)" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="4 2"/>`).join("");
  }

  if (!APP.compareOrig && APP.selectedIds.length) renderSelectionOverlay(ovHost, fig);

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
}

export function renderSelectionOverlay(ovHost, fig) {
  const ns = "http://www.w3.org/2000/svg";
  const ids = APP.selectedIds.filter((id) => APP.bboxMap[id]);
  if (!ids.length) return;
  const coarse = window.innerWidth <= 820 || window.matchMedia?.("(pointer: coarse)")?.matches;

  if (ids.length === 1) {
    const it = findItem(ids[0], fig);
    if (it && it.addType === "connector") {
      const g = document.createElementNS(ns, "g");
      const rVis = coarse ? 6.5 : 5.5;
      const rHit = coarse ? 15 : 8;
      let midDot = "";
      if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) {
        midDot = it.waypoints.slice(1, -1).map((wp, idx) => `<circle class="conn-handle" data-end="wp_${idx + 1}" cx="${wp[0]}" cy="${wp[1]}" r="${rHit}" fill="transparent"/><rect class="conn-handle" data-end="wp_${idx + 1}" x="${wp[0] - 4.5}" y="${wp[1] - 4.5}" width="9" height="9" rx="2" fill="#c48a28" stroke="#fff" stroke-width="1.4"/>`).join("");
      } else if (it.connStyle === "elbow") {
        const dx = Math.abs(it.x2 - it.x), dy = Math.abs(it.y2 - it.y);
        const mx = dx >= dy ? (it.x + (it.x2 - it.x) * (it.midRatio ?? 0.5)) : (it.x + it.x2) / 2;
        const my = dx >= dy ? (it.y + it.y2) / 2 : (it.y + (it.y2 - it.y) * (it.midRatio ?? 0.5));
        midDot = `<circle class="conn-handle" data-end="mid" cx="${mx}" cy="${my}" r="${rHit}" fill="transparent"/>`
          + `<rect class="conn-handle" data-end="mid" x="${mx - 5}" y="${my - 5}" width="10" height="10" rx="2" fill="#f59e0b" stroke="#fff" stroke-width="1.5"/>`;
      } else if (it.connStyle === "curved") {
        const off = it.curveOffset ?? 36;
        const len = Math.max(Math.hypot(it.x2 - it.x, it.y2 - it.y), 1);
        const cx = (it.x + it.x2) / 2 - ((it.y2 - it.y) / len) * off * 0.5;
        const cy = (it.y + it.y2) / 2 + ((it.x2 - it.x) / len) * off * 0.5;
        midDot = `<circle class="conn-handle" data-end="mid" cx="${cx}" cy="${cy}" r="${rHit}" fill="transparent"/>`
          + `<rect class="conn-handle" data-end="mid" x="${cx - 5}" y="${cy - 5}" width="10" height="10" rx="2" fill="#f59e0b" stroke="#fff" stroke-width="1.5"/>`;
      }
      g.innerHTML = `${midDot}
        <circle class="conn-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="${rHit}" fill="transparent"/>
        <circle class="conn-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="${rVis}" fill="#fff" stroke="#1e56c5" stroke-width="2"/>
        <circle class="conn-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="${rHit}" fill="transparent"/>
        <circle class="conn-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="${rVis}" fill="#fff" stroke="#1e56c5" stroke-width="2"/>`;
      ovHost.appendChild(g);
      g.querySelectorAll(".conn-handle").forEach((h) => h.addEventListener("pointerdown", (e) => _startConnectorHandleDrag(e, it, h.dataset.end)));
      return;
    }
  }

  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const id of ids) {
    const b = APP.bboxMap[id];
    x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y);
    x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
  }
  const pad = 3, rx = x0 - pad, ry = y0 - pad;
  const rw = Math.max(x1 - x0 + pad * 2, 12), rh = Math.max(y1 - y0 + pad * 2, 12);
  const g = document.createElementNS(ns, "g");
  g.setAttribute("id", "selBoxG");
  const locked = ids.length === 1 && isLocked(ids[0], fig);
  const sc = locked ? "#f59e0b" : (ids.length === 1 && findItem(ids[0], fig)?.isAiRegion ? "#0f766e" : "#1e56c5");
  g.innerHTML = `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" fill="none" stroke="${sc}" stroke-width="1.4" ${locked ? 'stroke-dasharray="4 3"' : ""} pointer-events="none"/>`;

  if (ids.length === 1 && !locked) {
    const hVis = coarse ? 11 : 9;
    const hHit = coarse ? 28 : 14;
    for (const pt of [{ c: "nw", x: rx, y: ry }, { c: "ne", x: rx + rw, y: ry }, { c: "sw", x: rx, y: ry + rh }, { c: "se", x: rx + rw, y: ry + rh }]) {
      const hit = document.createElementNS(ns, "rect");
      hit.setAttribute("class", "sel-handle"); hit.setAttribute("data-corner", pt.c);
      hit.setAttribute("x", (pt.x - hHit / 2).toFixed(1)); hit.setAttribute("y", (pt.y - hHit / 2).toFixed(1));
      hit.setAttribute("width", String(hHit)); hit.setAttribute("height", String(hHit));
      hit.setAttribute("fill", "transparent");
      hit.addEventListener("pointerdown", (e) => _startCornerResize(e, ids[0], pt.c));
      g.appendChild(hit);

      const h = document.createElementNS(ns, "circle");
      h.setAttribute("class", "sel-handle"); h.setAttribute("data-corner", pt.c);
      h.setAttribute("cx", pt.x.toFixed(1)); h.setAttribute("cy", pt.y.toFixed(1));
      h.setAttribute("r", (hVis / 2).toFixed(1));
      h.setAttribute("fill", "#ffffff"); h.setAttribute("stroke", sc); h.setAttribute("stroke-width", "1.6");
      h.addEventListener("pointerdown", (e) => _startCornerResize(e, ids[0], pt.c));
      g.appendChild(h);
    }
  }
  ovHost.appendChild(g);
}

export function serializeCleanSvg() {
  const clone = document.getElementById("mainSvg").cloneNode(true);
  ["overlayLayer", "draftLayer", "aiMarkersLayer", "snapGuidesLayer", "overlapLayer", "ctxHoverLayer"].forEach((id) => {
    const el = clone.querySelector(`#${id}`);
    if (el) el.remove();
  });
  clone.querySelectorAll('[data-hit-pad="1"], [data-hidden="1"]').forEach((el) => el.remove());
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
}
