/* Special 3D/Spatial Scientific Connectors:
 * 1. ribbon_flow  — Twisted 3D ribbon along curve (width pinch + front/back shading + occlusion)
 * 2. bridge_jump  — Over-crossing bridge line (auto-detects connector crossings and cuts clean white gaps on both sides)
 * 3. cycle_loop   — Closed / semi-closed twisted cyclic loop with over/under occlusion & directional arrows
 */

import { APP, getCurFig, getScene, hexRgba } from "/js/state.js";

function _shadeHex(hex, factor) {
  const s = String(hex || "#1e3a5f").trim();
  if (!s.startsWith("#")) return s;
  let h = s.slice(1);
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  if (h.length < 6) return s;
  const n = parseInt(h.slice(0, 6), 16);
  const ch = (v) => {
    const out = factor >= 0 ? Math.round(v + (255 - v) * factor) : Math.round(v * (1 + factor));
    return Math.max(0, Math.min(255, out)).toString(16).padStart(2, "0");
  };
  return `#${ch((n >> 16) & 255)}${ch((n >> 8) & 255)}${ch(n & 255)}`;
}

function _quadPt(p0, p1, p2, t) {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
    y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
    tx: 2 * u * (p1.x - p0.x) + 2 * t * (p2.x - p1.x),
    ty: 2 * u * (p1.y - p0.y) + 2 * t * (p2.y - p1.y),
  };
}

function _cubicPt(p0, p1, p2, p3, t) {
  const u = 1 - t;
  return {
    x: u * u * u * p0.x + 3 * u * u * t * p1.x + 3 * u * t * t * p2.x + t * t * t * p3.x,
    y: u * u * u * p0.y + 3 * u * u * t * p1.y + 3 * u * t * t * p2.y + t * t * t * p3.y,
    tx: 3 * u * u * (p1.x - p0.x) + 6 * u * t * (p2.x - p1.x) + 3 * t * t * (p3.x - p2.x),
    ty: 3 * u * u * (p1.y - p0.y) + 6 * u * t * (p2.y - p1.y) + 3 * t * t * (p3.y - p2.y),
  };
}

function _arrowHeadPoly(tipX, tipY, ux, uy, size) {
  const nx = -uy, ny = ux;
  const bx = tipX - ux * size, by = tipY - uy * size;
  const w = size * 0.56;
  return `${tipX.toFixed(1)},${tipY.toFixed(1)} ${(bx + nx * w).toFixed(1)},${(by + ny * w).toFixed(1)} ${(bx + ux * size * 0.22).toFixed(1)},${(by + uy * size * 0.22).toFixed(1)} ${(bx - nx * w).toFixed(1)},${(by - ny * w).toFixed(1)}`;
}

function _buildRibbonPolygon(samples, halfWFn) {
  const leftPts = [];
  const rightPts = [];
  for (const s of samples) {
    const len = Math.max(Math.hypot(s.tx, s.ty), 1e-4);
    const nx = -s.ty / len, ny = s.tx / len;
    const hw = halfWFn(s.t);
    leftPts.push(`${(s.x + nx * hw).toFixed(1)},${(s.y + ny * hw).toFixed(1)}`);
    rightPts.unshift(`${(s.x - nx * hw).toFixed(1)},${(s.y - ny * hw).toFixed(1)}`);
  }
  return `M${leftPts.join(" L")} L${rightPts.join(" L")} Z`;
}

/**
 * 1. Twisted 3D Ribbon Flow (丝带流线)
 * Variable-width band along curve, pinching at the twist point with distinct front/back shading
 * and crisp white edge occlusion so the 3D flip reads clearly.
 */
function renderRibbonFlow(item, col, sw, dash) {
  const x1 = Number(item.x) || 0, y1 = Number(item.y) || 0;
  const x2 = Number(item.x2) || 0, y2 = Number(item.y2) || 0;
  const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 20);
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  const nx0 = -(y2 - y1) / len, ny0 = (x2 - x1) / len;
  const off = Number(item.curveOffset ?? 38);

  const hasCubic = Number.isFinite(Number(item.c1dx)) && Number.isFinite(Number(item.c2dx));
  const p0 = { x: x1, y: y1 }, p3 = { x: x2, y: y2 };
  const p1 = hasCubic ? { x: x1 + Number(item.c1dx), y: y1 + Number(item.c1dy) } : { x: mx + nx0 * off, y: my + ny0 * off };
  const p2 = hasCubic ? { x: x2 + Number(item.c2dx), y: y2 + Number(item.c2dy) } : p1;

  const evalPt = (t) => hasCubic ? _cubicPt(p0, p1, p2, p3, t) : _quadPt(p0, p1, p3, t);
  const baseHalfW = Math.max(5.5, Math.min(18, (Number(sw) || 2.2) * 3.1));
  const hasEndArr = (item.endMarker ?? "arrow") !== "none";
  const hasStartArr = (item.startMarker || "none") !== "none";
  const tStart = hasStartArr ? Math.min(0.12, 12 / len) : 0;
  const tEnd = hasEndArr ? Math.max(0.84, 1 - 14 / len) : 1;
  const twistT = 0.5;

  const sampleRange = (a, b, steps) => {
    const out = [];
    for (let i = 0; i <= steps; i++) {
      const t = a + (b - a) * (i / steps);
      out.push({ ...evalPt(t), t });
    }
    return out;
  };

  const frontCol = _shadeHex(col, 0.24);
  const backCol = _shadeHex(col, -0.22);
  const edgeCol = _shadeHex(col, -0.32);

  // Back half drawn first (shaded darker), front half drawn on top (brighter) with subtle white occlusion rim at pinch
  const seg1 = sampleRange(tStart, twistT, 18);
  const seg2 = sampleRange(twistT, tEnd, 18);
  const hw1 = (t) => Math.max(0.8, baseHalfW * Math.cos(((t - tStart) / Math.max(twistT - tStart, 0.01)) * (Math.PI / 2)));
  const hw2 = (t) => Math.max(0.8, baseHalfW * Math.sin(((t - twistT) / Math.max(tEnd - twistT, 0.01)) * (Math.PI / 2)));

  const dBack = _buildRibbonPolygon(seg2, hw2);
  const dFront = _buildRibbonPolygon(seg1, hw1);
  const spinePts = sampleRange(0, 1, 24).map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");

  let arrows = "";
  if (hasEndArr) {
    const ePt = evalPt(1);
    const tl = Math.max(Math.hypot(ePt.tx, ePt.ty), 1e-4);
    arrows += `<polygon points="${_arrowHeadPoly(x2, y2, ePt.tx / tl, ePt.ty / tl, Math.max(12, baseHalfW * 1.65))}" fill="${backCol}" stroke="${edgeCol}" stroke-width="0.9" stroke-linejoin="round"/>`;
  }
  if (hasStartArr) {
    const sPt = evalPt(0);
    const tl = Math.max(Math.hypot(sPt.tx, sPt.ty), 1e-4);
    arrows += `<polygon points="${_arrowHeadPoly(x1, y1, -sPt.tx / tl, -sPt.ty / tl, Math.max(12, baseHalfW * 1.65))}" fill="${frontCol}" stroke="${edgeCol}" stroke-width="0.9" stroke-linejoin="round"/>`;
  }

  const dashAttr = dash ? `stroke-dasharray="${dash}"` : "";
  return `
    <path d="${dBack}" fill="${backCol}" stroke="${edgeCol}" stroke-width="1.05" stroke-linejoin="round" ${dashAttr}/>
    <path d="${dFront}" fill="${frontCol}" stroke="#ffffff" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="${dFront}" fill="${frontCol}" stroke="${edgeCol}" stroke-width="1.05" stroke-linejoin="round" ${dashAttr}/>
    ${arrows}
    <path data-hit-pad="1" d="${spinePts}" fill="none" stroke="transparent" stroke-width="20"/>`;
}

function _connectorSegments(it) {
  if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) {
    const segs = [];
    for (let i = 0; i < it.waypoints.length - 1; i++) {
      segs.push([Number(it.waypoints[i][0]), Number(it.waypoints[i][1]), Number(it.waypoints[i + 1][0]), Number(it.waypoints[i + 1][1])]);
    }
    return segs;
  }
  const x1 = Number(it.x) || 0, y1 = Number(it.y) || 0, x2 = Number(it.x2) || 0, y2 = Number(it.y2) || 0;
  if (it.connStyle === "elbow") {
    const mr = it.midRatio ?? 0.5;
    if (Math.abs(x2 - x1) >= Math.abs(y2 - y1)) {
      const mx = x1 + (x2 - x1) * mr;
      return [[x1, y1, mx, y1], [mx, y1, mx, y2], [mx, y2, x2, y2]];
    }
    const my = y1 + (y2 - y1) * mr;
    return [[x1, y1, x1, my], [x1, my, x2, my], [x2, my, x2, y2]];
  }
  return [[x1, y1, x2, y2]];
}

function _segIntersect(a, b) {
  const [x1, y1, x2, y2] = a;
  const [x3, y3, x4, y4] = b;
  const den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4);
  if (Math.abs(den) < 1e-4) return null;
  const t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den;
  const u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den;
  if (t > 0.04 && t < 0.96 && u > 0.04 && u < 0.96) {
    return { x: x1 + t * (x2 - x1), y: y1 + t * (y2 - y1), t };
  }
  return null;
}

/**
 * 2. Crossover Bridge Connector (跨线桥接)
 * Automatically detects crossings with other connectors in the active figure and draws clean
 * paper-colored gap clearances on both sides of the upper line so crossing hierarchy is unambiguous.
 */
function renderBridgeJump(item, col, sw, dashAttr, msAttr, meAttr) {
  const mySegs = _connectorSegments(item);
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  const paperBg = (!sc?.canvasTransparent && sc?.canvasBgHex) ? sc.canvasBgHex : "#ffffff";
  const otherSegs = [];
  for (const o of (sc?.addedItems || [])) {
    if (!o || o.hidden || o.id === item.id || o.addType !== "connector") continue;
    otherSegs.push(..._connectorSegments(o));
  }

  let haloMarkup = "";
  const gapSpan = Math.max(10, sw * 4.5);
  const gapW = Math.max(8, sw + 6.5);
  let foundCrossing = false;

  for (const s of mySegs) {
    const dx = s[2] - s[0], dy = s[3] - s[1];
    const slen = Math.max(Math.hypot(dx, dy), 1);
    const ux = dx / slen, uy = dy / slen;
    for (const os of otherSegs) {
      const hit = _segIntersect(s, os);
      if (!hit) continue;
      foundCrossing = true;
      haloMarkup += `<line x1="${(hit.x - ux * gapSpan).toFixed(1)}" y1="${(hit.y - uy * gapSpan).toFixed(1)}" x2="${(hit.x + ux * gapSpan).toFixed(1)}" y2="${(hit.y + uy * gapSpan).toFixed(1)}" stroke="${paperBg}" stroke-width="${gapW.toFixed(1)}" stroke-linecap="butt"/>`;
    }
  }

  let pathD = "";
  for (let i = 0; i < mySegs.length; i++) {
    const s = mySegs[i];
    if (i === 0) pathD += `M${s[0].toFixed(1)},${s[1].toFixed(1)}`;
    pathD += ` L${s[2].toFixed(1)},${s[3].toFixed(1)}`;
  }

  // Even before intersecting another connector, provide a subtle full-path paper halo so any underlying line gets clean side gaps!
  const underHalo = foundCrossing
    ? haloMarkup
    : `<path d="${pathD}" fill="none" stroke="${paperBg}" stroke-width="${(sw + 5.5).toFixed(1)}" stroke-linecap="butt" stroke-linejoin="round"/>`;

  return `
    ${underHalo}
    <path d="${pathD}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" ${dashAttr} ${msAttr} ${meAttr}/>
    <path data-hit-pad="1" d="${pathD}" fill="none" stroke="transparent" stroke-width="18"/>`;
}

/**
 * 3. Twisted Cycle Loop (循环回路)
 * Editable closed or semi-closed twisted cyclic loop (figure-8 / Mobius-style feedback ring)
 * between (x1,y1) and (x2,y2) with front/back shading, clean crossover gap & directional arrows.
 */
function renderCycleLoop(item, col, sw, dash) {
  const x1 = Number(item.x) || 0, y1 = Number(item.y) || 0;
  const x2 = Number(item.x2) || 0, y2 = Number(item.y2) || 0;
  const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2;
  const span = Math.max(Math.hypot(x2 - x1, y2 - y1), 36);
  const angDeg = Math.atan2(y2 - y1, x2 - x1) * (180 / Math.PI);
  const rx = span * 0.5;
  const ry = Math.max(18, Math.min(span * 0.45, Math.abs(Number(item.curveOffset ?? 34)) || span * 0.28));
  const halfBand = Math.max(3.2, Math.min(11, (Number(sw) || 2.2) * 2.1));
  const isOpen = item.loopOpen === true;

  const frontCol = _shadeHex(col, 0.22);
  const backCol = _shadeHex(col, -0.2);
  const edgeCol = _shadeHex(col, -0.3);
  const dashAttr = dash ? `stroke-dasharray="${dash}"` : "";

  // Parametric lemniscate / Mobius twisted loop in local centered coordinates: x = rx*cos(t), y = ry*sin(2t)
  const ptAt = (t) => ({
    x: rx * Math.cos(t),
    y: ry * Math.sin(2 * t),
    tx: -rx * Math.sin(t),
    ty: 2 * ry * Math.cos(2 * t),
  });
  const makeArcPath = (t0, t1, steps) => {
    const pts = [];
    for (let i = 0; i <= steps; i++) {
      const p = ptAt(t0 + (t1 - t0) * (i / steps));
      pts.push(`${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`);
    }
    return pts.join(" ");
  };

  // Back crossing branch (around t = pi/2) drawn underneath; Front crossing branch (around t = 3*pi/2) drawn over with white halo gap!
  const backBranch = makeArcPath(0, Math.PI, 28);
  const frontEnd = isOpen ? (Math.PI * 1.88) : (Math.PI * 2);
  const frontBranch = makeArcPath(Math.PI, frontEnd, 28);

  const arrowAt = (t, fill) => {
    const p = ptAt(t);
    const tl = Math.max(Math.hypot(p.tx, p.ty), 1e-4);
    return `<polygon points="${_arrowHeadPoly(p.x, p.y, p.tx / tl, p.ty / tl, Math.max(10, halfBand * 2.4))}" fill="${fill}" stroke="${edgeCol}" stroke-width="0.9" stroke-linejoin="round"/>`;
  };
  const showArrows = (item.endMarker ?? "arrow") !== "none";
  const arrowsXml = showArrows ? `${arrowAt(0.05, backCol)}${arrowAt(Math.PI + 0.05, frontCol)}` : "";

  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  const paperBg = (!sc?.canvasTransparent && sc?.canvasBgHex) ? sc.canvasBgHex : "#ffffff";

  return `<g transform="translate(${cx.toFixed(1)},${cy.toFixed(1)}) rotate(${angDeg.toFixed(2)})">
    <path d="${backBranch}" fill="none" stroke="${edgeCol}" stroke-width="${(halfBand * 2 + 1.8).toFixed(1)}" stroke-linecap="round"/>
    <path d="${backBranch}" fill="none" stroke="${backCol}" stroke-width="${(halfBand * 2).toFixed(1)}" stroke-linecap="round" ${dashAttr}/>
    <path d="${frontBranch}" fill="none" stroke="${paperBg}" stroke-width="${(halfBand * 2 + 6).toFixed(1)}" stroke-linecap="butt"/>
    <path d="${frontBranch}" fill="none" stroke="${edgeCol}" stroke-width="${(halfBand * 2 + 1.8).toFixed(1)}" stroke-linecap="round"/>
    <path d="${frontBranch}" fill="none" stroke="${frontCol}" stroke-width="${(halfBand * 2).toFixed(1)}" stroke-linecap="round" ${dashAttr}/>
    ${arrowsXml}
    <path data-hit-pad="1" d="${backBranch} ${frontBranch}" fill="none" stroke="transparent" stroke-width="20"/>
  </g>`;
}

export function isSpecialConnector(connStyle) {
  return connStyle === "ribbon_flow" || connStyle === "bridge_jump" || connStyle === "cycle_loop";
}

export function renderSpecialConnectorMarkup(item, col, sw, dashRaw, dashAttr, msAttr, meAttr) {
  if (item.connStyle === "ribbon_flow") return renderRibbonFlow(item, col, sw, dashRaw);
  if (item.connStyle === "bridge_jump") return renderBridgeJump(item, col, sw, dashAttr, msAttr, meAttr);
  if (item.connStyle === "cycle_loop") return renderCycleLoop(item, col, sw, dashRaw);
  return "";
}
