/* Smart Drag Alignment Snapping & Equal-Spacing (等距提示) Guides Engine */

import { APP, getCurFig } from "/js/state.js";

function _overlaps1D(a0, a1, b0, b1) {
  return Math.min(a1, b1) - Math.max(a0, b0) > -18;
}

function _buildEqualGapX(bx0, bx1, by0, by1, others, thr) {
  const band = others
    .filter((o) => _overlaps1D(by0, by1, o.y, o.y + o.height))
    .sort((a, b) => a.x - b.x);
  if (band.length < 2) return null;

  const myW = bx1 - bx0;
  let best = null;
  const tryCand = (dx, segs, gap) => {
    if (gap < 3 || Math.abs(dx) > thr) return;
    if (!best || Math.abs(dx) < Math.abs(best.dx)) best = { dx, segs, gap };
  };

  // Case 1: Dragging element sits BETWEEN two neighbors L and R -> equalize gap(L, me) == gap(me, R)
  for (let i = 0; i < band.length - 1; i++) {
    const L = band[i], R = band[i + 1];
    const lx1 = L.x + L.width, rx0 = R.x;
    if (rx0 - lx1 < myW + 6) continue;
    const targetX0 = lx1 + (rx0 - lx1 - myW) / 2;
    const dx = targetX0 - bx0;
    const gap = (rx0 - lx1 - myW) / 2;
    const midY = (Math.max(by0, L.y, R.y) + Math.min(by1, L.y + L.height, R.y + R.height)) / 2 || (by0 + by1) / 2;
    tryCand(dx, [[lx1, targetX0, midY], [targetX0 + myW, rx0, midY]], gap);
  }

  // Case 2: Dragging element sits to the RIGHT of a pair (A, B) -> equalize gap(B, me) == gap(A, B)
  for (let i = 0; i < band.length - 1; i++) {
    const A = band[i], B = band[i + 1];
    const gAB = B.x - (A.x + A.width);
    if (gAB < 3) continue;
    const targetX0 = B.x + B.width + gAB;
    const midY = (by0 + by1) / 2;
    tryCand(targetX0 - bx0, [[A.x + A.width, B.x, midY], [B.x + B.width, targetX0, midY]], gAB);
    // Case 3: Dragging element sits to the LEFT of pair (A, B) -> equalize gap(me, A) == gap(A, B)
    const targetLeftX0 = A.x - gAB - myW;
    tryCand(targetLeftX0 - bx0, [[targetLeftX0 + myW, A.x, midY], [A.x + A.width, B.x, midY]], gAB);
  }
  return best;
}

function _buildEqualGapY(bx0, bx1, by0, by1, others, thr) {
  const band = others
    .filter((o) => _overlaps1D(bx0, bx1, o.x, o.x + o.width))
    .sort((a, b) => a.y - b.y);
  if (band.length < 2) return null;

  const myH = by1 - by0;
  let best = null;
  const tryCand = (dy, segs, gap) => {
    if (gap < 3 || Math.abs(dy) > thr) return;
    if (!best || Math.abs(dy) < Math.abs(best.dy)) best = { dy, segs, gap };
  };

  for (let i = 0; i < band.length - 1; i++) {
    const T = band[i], B = band[i + 1];
    const ty1 = T.y + T.height, by0B = B.y;
    if (by0B - ty1 < myH + 6) continue;
    const targetY0 = ty1 + (by0B - ty1 - myH) / 2;
    const gap = (by0B - ty1 - myH) / 2;
    const midX = (Math.max(bx0, T.x, B.x) + Math.min(bx1, T.x + T.width, B.x + B.width)) / 2 || (bx0 + bx1) / 2;
    tryCand(targetY0 - by0, [[ty1, targetY0, midX], [targetY0 + myH, by0B, midX]], gap);
  }

  for (let i = 0; i < band.length - 1; i++) {
    const A = band[i], B = band[i + 1];
    const gAB = B.y - (A.y + A.height);
    if (gAB < 3) continue;
    const midX = (bx0 + bx1) / 2;
    const targetBelowY0 = B.y + B.height + gAB;
    tryCand(targetBelowY0 - by0, [[A.y + A.height, B.y, midX], [B.y + B.height, targetBelowY0, midX]], gAB);
    const targetAboveY0 = A.y - gAB - myH;
    tryCand(targetAboveY0 - by0, [[targetAboveY0 + myH, A.y, midX], [A.y + A.height, B.y, midX]], gAB);
  }
  return best;
}

function _renderSpacingBarH(x0, x1, y, gap) {
  const mx = (x0 + x1) / 2;
  const lbl = `${Math.round(gap)}px`;
  return `<g data-snap-eq="x">
    <line x1="${x0.toFixed(1)}" y1="${y.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y.toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <line x1="${x0.toFixed(1)}" y1="${(y - 5).toFixed(1)}" x2="${x0.toFixed(1)}" y2="${(y + 5).toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <line x1="${x1.toFixed(1)}" y1="${(y - 5).toFixed(1)}" x2="${x1.toFixed(1)}" y2="${(y + 5).toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <rect x="${(mx - 17).toFixed(1)}" y="${(y - 16).toFixed(1)}" width="34" height="13" rx="3" fill="#0284c7"/>
    <text x="${mx.toFixed(1)}" y="${(y - 6.5).toFixed(1)}" text-anchor="middle" font-size="9" font-weight="600" fill="#ffffff" font-family="Arial, sans-serif">${lbl}</text>
  </g>`;
}

function _renderSpacingBarV(y0, y1, x, gap) {
  const my = (y0 + y1) / 2;
  const lbl = `${Math.round(gap)}px`;
  return `<g data-snap-eq="y">
    <line x1="${x.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x.toFixed(1)}" y2="${y1.toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <line x1="${(x - 5).toFixed(1)}" y1="${y0.toFixed(1)}" x2="${(x + 5).toFixed(1)}" y2="${y0.toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <line x1="${(x - 5).toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(x + 5).toFixed(1)}" y2="${y1.toFixed(1)}" stroke="#0284c7" stroke-width="1.2"/>
    <rect x="${(x + 4).toFixed(1)}" y="${(my - 6.5).toFixed(1)}" width="34" height="13" rx="3" fill="#0284c7"/>
    <text x="${(x + 21).toFixed(1)}" y="${(my + 3).toFixed(1)}" text-anchor="middle" font-size="9" font-weight="600" fill="#ffffff" font-family="Arial, sans-serif">${lbl}</text>
  </g>`;
}

export function computeSnap(movingIds, rawDdx, rawDdy) {
  const snapLayer = document.getElementById("snapGuidesLayer");
  if (snapLayer) snapLayer.innerHTML = "";
  if (!APP.snapEnabled) return { ddx: rawDdx, ddy: rawDdy };

  const moveSet = new Set(movingIds);
  let mx0 = Infinity, my0 = Infinity, mx1 = -Infinity, my1 = -Infinity;
  for (const id of movingIds) {
    const b = APP.bboxMap[id];
    if (!b) continue;
    mx0 = Math.min(mx0, b.x); my0 = Math.min(my0, b.y);
    mx1 = Math.max(mx1, b.x + b.width); my1 = Math.max(my1, b.y + b.height);
  }
  if (!Number.isFinite(mx0)) return { ddx: rawDdx, ddy: rawDdy };
  const bx0 = mx0 + rawDdx, bx1 = mx1 + rawDdx, bcx = (bx0 + bx1) / 2;
  const by0 = my0 + rawDdy, by1 = my1 + rawDdy, bcy = (by0 + by1) / 2;

  const THR = 5.5;
  let bestDx = null, bestSnapX = null, bestDy = null, bestSnapY = null;
  const others = [];
  for (const [oid, ob] of Object.entries(APP.bboxMap)) {
    if (moveSet.has(oid) || ob.width < 4 || ob.height < 4) continue;
    others.push(ob);
    for (const tx of [ob.x, ob.x + ob.width / 2, ob.x + ob.width]) {
      for (const sx of [bx0, bcx, bx1]) {
        const d = tx - sx;
        if (Math.abs(d) <= THR && (bestDx === null || Math.abs(d) < Math.abs(bestDx))) { bestDx = d; bestSnapX = tx; }
      }
    }
    for (const ty of [ob.y, ob.y + ob.height / 2, ob.y + ob.height]) {
      for (const sy of [by0, bcy, by1]) {
        const d = ty - sy;
        if (Math.abs(d) <= THR && (bestDy === null || Math.abs(d) < Math.abs(bestDy))) { bestDy = d; bestSnapY = ty; }
      }
    }
  }

  // Equal-spacing (等距提示) snap along X and Y
  const eqX = _buildEqualGapX(bx0, bx1, by0, by1, others, THR);
  const eqY = _buildEqualGapY(bx0, bx1, by0, by1, others, THR);
  let useEqX = null, useEqY = null;
  if (eqX && (bestDx === null || Math.abs(eqX.dx) <= Math.abs(bestDx) + 0.5)) {
    bestDx = eqX.dx;
    useEqX = eqX;
  }
  if (eqY && (bestDy === null || Math.abs(eqY.dy) <= Math.abs(bestDy) + 0.5)) {
    bestDy = eqY.dy;
    useEqY = eqY;
  }

  const fig = getCurFig();
  const vw = fig?.width || 900, vh = fig?.height || 540;
  let guides = "";
  if (bestSnapX !== null && !useEqX) {
    guides += `<line data-snap-align="x" x1="${bestSnapX.toFixed(1)}" y1="0" x2="${bestSnapX.toFixed(1)}" y2="${vh}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  }
  if (bestSnapY !== null && !useEqY) {
    guides += `<line data-snap-align="y" x1="0" y1="${bestSnapY.toFixed(1)}" x2="${vw}" y2="${bestSnapY.toFixed(1)}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  }
  if (useEqX) {
    for (const [x0, x1, y] of useEqX.segs) guides += _renderSpacingBarH(x0, x1, y, useEqX.gap);
  }
  if (useEqY) {
    for (const [y0, y1, x] of useEqY.segs) guides += _renderSpacingBarV(y0, y1, x, useEqY.gap);
  }
  if (snapLayer && guides) snapLayer.innerHTML = guides;
  return { ddx: rawDdx + (bestDx || 0), ddy: rawDdy + (bestDy || 0) };
}
