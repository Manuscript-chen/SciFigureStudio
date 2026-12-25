/* Connector Editing: Live H/V Alignment Guides, Edge-Port Snapping, Multi-Waypoints and Two-Handle Bezier Curves */

import { APP, commitChange, findItem, getCurFig, isLocked, pushHistory, showToast } from "/js/state.js";

let _clientToSvg = () => ({ x: 0, y: 0 });
let _renderCanvas = () => {};

export function registerConnectorEditCallbacks(cbs) {
  if (cbs.clientToSvg) _clientToSvg = cbs.clientToSvg;
  if (cbs.renderCanvas) _renderCanvas = cbs.renderCanvas;
}

const NS = "http://www.w3.org/2000/svg";
const PORT_GAP = 4;

function _snapRadius() {
  return Math.max(6, 11 / Math.max(APP.zoom || 1, 0.2));
}

// Edge-midpoint and corner ports of graphic items, pushed slightly outside so arrowheads never sit on top of icons
function _collectPorts(excludeId = "") {
  const fig = getCurFig();
  const ports = [];
  if (!fig) return ports;
  const vw = fig.width || 900, vh = fig.height || 540;
  for (const [id, b] of Object.entries(APP.bboxMap || {})) {
    if (id === excludeId || !b || b.width < 6 || b.height < 6) continue;
    const it = findItem(id, fig);
    if (!it || it.isAiRegion || it.kind === "text" || it.kind === "formula" || it.addType === "connector" || it.kind === "connector") continue;
    if (b.width * b.height > vw * vh * 0.28) continue;
    const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
    ports.push(
      { x: cx, y: b.y - PORT_GAP, id, side: "top" },
      { x: cx, y: b.y + b.height + PORT_GAP, id, side: "bottom" },
      { x: b.x - PORT_GAP, y: cy, id, side: "left" },
      { x: b.x + b.width + PORT_GAP, y: cy, id, side: "right" },
    );
  }
  return ports;
}

function _nearestPort(pt, excludeId = "") {
  const r = _snapRadius();
  let best = null, bestD = r;
  for (const p of _collectPorts(excludeId)) {
    const d = Math.hypot(p.x - pt.x, p.y - pt.y);
    if (d <= bestD) { best = p; bestD = d; }
  }
  return best;
}

export function clearConnectorGuides() {
  const layer = document.getElementById("snapGuidesLayer");
  if (layer) layer.innerHTML = "";
}

function _drawGuides(lines, port) {
  const layer = document.getElementById("snapGuidesLayer");
  if (!layer) return;
  const fig = getCurFig();
  const vw = fig?.width || 900, vh = fig?.height || 540;
  let html = "";
  for (const g of lines) {
    html += g.axis === "x"
      ? `<line x1="${g.v.toFixed(1)}" y1="0" x2="${g.v.toFixed(1)}" y2="${vh}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`
      : `<line x1="0" y1="${g.v.toFixed(1)}" x2="${vw}" y2="${g.v.toFixed(1)}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  }
  if (port) html += `<circle cx="${port.x.toFixed(1)}" cy="${port.y.toFixed(1)}" r="5" fill="#ffffff" stroke="#e11d48" stroke-width="1.6"/>`;
  layer.innerHTML = html;
}

export function portCoordsForBox(b, side, otherBox = null) {
  const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
  let s = String(side || "auto").toLowerCase();
  if (s === "auto" && otherBox) {
    const ocx = otherBox.x + otherBox.width / 2, ocy = otherBox.y + otherBox.height / 2;
    const dx = ocx - cx, dy = ocy - cy;
    s = Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? "right" : "left") : (dy >= 0 ? "bottom" : "top");
  }
  if (s === "top") return { x: Math.round(cx * 10) / 10, y: Math.round((b.y - PORT_GAP) * 10) / 10 };
  if (s === "bottom") return { x: Math.round(cx * 10) / 10, y: Math.round((b.y + b.height + PORT_GAP) * 10) / 10 };
  if (s === "left") return { x: Math.round((b.x - PORT_GAP) * 10) / 10, y: Math.round(cy * 10) / 10 };
  if (s === "right") return { x: Math.round((b.x + b.width + PORT_GAP) * 10) / 10, y: Math.round(cy * 10) / 10 };
  return { x: Math.round(cx * 10) / 10, y: Math.round(cy * 10) / 10 };
}

function _updateOrthoWp(wps, idx, adj, nx, ny) {
  const ox = Number(wps[idx][0]), oy = Number(wps[idx][1]);
  const ax = Number(wps[adj][0]), ay = Number(wps[adj][1]);
  if (wps.length >= 3) {
    if (Math.abs(ox - ax) <= 1.5 && Math.abs(oy - ay) > 1.5) wps[adj] = [nx, ay];
    else if (Math.abs(oy - ay) <= 1.5 && Math.abs(ox - ax) > 1.5) wps[adj] = [ax, ny];
  }
  wps[idx] = [nx, ny];
}

export function syncBoundConnectors(addedItems, bboxMap) {
  if (!Array.isArray(addedItems) || !bboxMap) return;
  for (const it of addedItems) {
    if (!it || it.hidden || it.addType !== "connector") continue;
    const fb = it.fromBind?.id ? bboxMap[it.fromBind.id] : null;
    const tb = it.toBind?.id ? bboxMap[it.toBind.id] : null;
    if (fb && fb.width > 2) {
      const p1 = portCoordsForBox(fb, it.fromBind.side, tb);
      it.x = p1.x; it.y = p1.y;
      if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) _updateOrthoWp(it.waypoints, 0, 1, p1.x, p1.y);
    }
    if (tb && tb.width > 2) {
      const p2 = portCoordsForBox(tb, it.toBind.side, fb);
      it.x2 = p2.x; it.y2 = p2.y;
      if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) _updateOrthoWp(it.waypoints, it.waypoints.length - 1, it.waypoints.length - 2, p2.x, p2.y);
    }
  }
}

export function snapConnectorStart(pt) {
  const port = _nearestPort(pt);
  if (port) { _drawGuides([], port); return { x: port.x, y: port.y, portId: port.id, side: port.side }; }
  return { x: pt.x, y: pt.y };
}

// Snaps a dragged endpoint: edge ports first, then horizontal/vertical alignment with the anchor and other items' centers
export function snapConnectorEnd(anchor, pt, ev = null, excludeId = "") {
  if (ev && ev.altKey) { clearConnectorGuides(); return { x: pt.x, y: pt.y }; }
  const port = _nearestPort(pt, excludeId);
  const lines = [];
  let x = pt.x, y = pt.y;
  if (port) {
    x = port.x; y = port.y;
  } else if (ev && ev.shiftKey && anchor) {
    const ang = Math.atan2(pt.y - anchor.y, pt.x - anchor.x);
    const step = Math.PI / 4;
    const a = Math.round(ang / step) * step;
    const len = Math.hypot(pt.x - anchor.x, pt.y - anchor.y);
    x = anchor.x + Math.cos(a) * len; y = anchor.y + Math.sin(a) * len;
  } else {
    const r = _snapRadius();
    const xs = anchor ? [anchor.x] : [], ys = anchor ? [anchor.y] : [];
    for (const [id, b] of Object.entries(APP.bboxMap || {})) {
      if (id === excludeId || !b || b.width < 6) continue;
      xs.push(b.x + b.width / 2); ys.push(b.y + b.height / 2);
    }
    let bx = null, by = null;
    for (const v of xs) if (Math.abs(v - pt.x) <= r && (bx === null || Math.abs(v - pt.x) < Math.abs(bx - pt.x))) bx = v;
    for (const v of ys) if (Math.abs(v - pt.y) <= r && (by === null || Math.abs(v - pt.y) < Math.abs(by - pt.y))) by = v;
    if (bx !== null) { x = bx; lines.push({ axis: "x", v: bx }); }
    if (by !== null) { y = by; lines.push({ axis: "y", v: by }); }
  }
  _drawGuides(lines, port);
  return { x, y, portId: port?.id || "", side: port?.side || "" };
}

function _cubicHandles(it) {
  if (Number.isFinite(Number(it.c1dx)) && Number.isFinite(Number(it.c2dx))) {
    return { c1: { x: it.x + Number(it.c1dx), y: it.y + Number(it.c1dy) }, c2: { x: it.x2 + Number(it.c2dx), y: it.y2 + Number(it.c2dy) } };
  }
  // Exact quadratic -> cubic conversion of the current curve so grabbing a handle never makes the line jump
  const mx = (it.x + it.x2) / 2, my = (it.y + it.y2) / 2;
  let qx = Number(it.ctrlX), qy = Number(it.ctrlY);
  if (!Number.isFinite(qx) || !Number.isFinite(qy)) {
    const off = Number(it.curveOffset ?? 36);
    const len = Math.max(Math.hypot(it.x2 - it.x, it.y2 - it.y), 1);
    qx = mx + (-(it.y2 - it.y) / len) * off; qy = my + ((it.x2 - it.x) / len) * off;
  }
  return {
    c1: { x: it.x + (qx - it.x) * (2 / 3), y: it.y + (qy - it.y) * (2 / 3) },
    c2: { x: it.x2 + (qx - it.x2) * (2 / 3), y: it.y2 + (qy - it.y2) * (2 / 3) },
  };
}

export function renderConnectorOverlay(ovHost, it, coarse) {
  const g = document.createElementNS(NS, "g");
  g.setAttribute("id", "connEditG");
  const rVis = coarse ? 6.5 : 5.5;
  const rHit = coarse ? 15 : 8;
  const sq = (key, x, y, fill) => `<circle class="conn-handle" data-end="${key}" cx="${x}" cy="${y}" r="${rHit}" fill="transparent"/>`
    + `<rect class="conn-handle" data-end="${key}" x="${(x - 4.5).toFixed(1)}" y="${(y - 4.5).toFixed(1)}" width="9" height="9" rx="2" fill="${fill}" stroke="#fff" stroke-width="1.4"/>`;
  let mid = "";
  if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) {
    mid = it.waypoints.slice(1, -1).map((wp, idx) => sq(`wp_${idx + 1}`, wp[0], wp[1], "#c48a28")).join("");
  } else if (it.connStyle === "elbow") {
    const dx = Math.abs(it.x2 - it.x), dy = Math.abs(it.y2 - it.y);
    const mx = dx >= dy ? (it.x + (it.x2 - it.x) * (it.midRatio ?? 0.5)) : (it.x + it.x2) / 2;
    const my = dx >= dy ? (it.y + it.y2) / 2 : (it.y + (it.y2 - it.y) * (it.midRatio ?? 0.5));
    mid = sq("mid", mx, my, "#f59e0b");
  } else if (it.connStyle === "curved" || it.connStyle === "spline" || it.connStyle === "curved_block" || it.connStyle === "ribbon_flow" || it.connStyle === "cycle_loop") {
    const { c1, c2 } = _cubicHandles(it);
    if (it.connStyle === "curved_block" || it.connStyle === "cycle_loop") {
      const mx = (it.x + it.x2) / 2, my = (it.y + it.y2) / 2;
      const len = Math.max(Math.hypot(it.x2 - it.x, it.y2 - it.y), 1);
      const off = Number(it.curveOffset ?? 38);
      const qx = mx + (-(it.y2 - it.y) / len) * off * 0.5, qy = my + ((it.x2 - it.x) / len) * off * 0.5;
      mid = sq("cb_mid", qx, qy, "#f59e0b");
    } else {
      mid = `<line x1="${it.x}" y1="${it.y}" x2="${c1.x.toFixed(1)}" y2="${c1.y.toFixed(1)}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3 2" pointer-events="none"/>`
        + `<line x1="${it.x2}" y1="${it.y2}" x2="${c2.x.toFixed(1)}" y2="${c2.y.toFixed(1)}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3 2" pointer-events="none"/>`
        + `<circle class="conn-handle" data-end="c1" cx="${c1.x.toFixed(1)}" cy="${c1.y.toFixed(1)}" r="${rHit}" fill="transparent"/><circle class="conn-handle" data-end="c1" cx="${c1.x.toFixed(1)}" cy="${c1.y.toFixed(1)}" r="4.5" fill="#f59e0b" stroke="#fff" stroke-width="1.4"/>`
        + `<circle class="conn-handle" data-end="c2" cx="${c2.x.toFixed(1)}" cy="${c2.y.toFixed(1)}" r="${rHit}" fill="transparent"/><circle class="conn-handle" data-end="c2" cx="${c2.x.toFixed(1)}" cy="${c2.y.toFixed(1)}" r="4.5" fill="#f59e0b" stroke="#fff" stroke-width="1.4"/>`;
    }
  }
  g.innerHTML = `${mid}
    <circle class="conn-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="${rHit}" fill="transparent"/>
    <circle class="conn-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="${rVis}" fill="#fff" stroke="#1e56c5" stroke-width="2"/>
    <circle class="conn-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="${rHit}" fill="transparent"/>
    <circle class="conn-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="${rVis}" fill="#fff" stroke="#1e56c5" stroke-width="2"/>`;
  ovHost.appendChild(g);
  g.querySelectorAll(".conn-handle").forEach((h) => {
    h.addEventListener("pointerdown", (e) => startConnectorHandleDrag(e, it, h.dataset.end));
    if (String(h.dataset.end).startsWith("wp_")) {
      h.addEventListener("dblclick", (e) => { e.stopPropagation(); removeConnectorWaypoint(it, Number(h.dataset.end.slice(3))); });
    }
  });
}

export function startConnectorHandleDrag(e, item, which) {
  e.stopPropagation();
  if (isLocked(item.id)) return;
  let changed = false;
  APP.dragMode = "conn_end";
  document.getElementById("floatBar")?.classList.remove("show");
  const cub0 = (which === "c1" || which === "c2") ? _cubicHandles(item) : null;
  function onMove(ev) {
    const raw = _clientToSvg(ev.clientX, ev.clientY);
    if (!changed) { pushHistory(); changed = true; }
    if (which === "start" || which === "end") {
      const anchor = which === "start" ? { x: item.x2, y: item.y2 } : { x: item.x, y: item.y };
      const pt = snapConnectorEnd(anchor, raw, ev, item.id);
      const keepC = Number.isFinite(Number(item.c1dx));
      if (which === "start") {
        item.x = Math.round(pt.x); item.y = Math.round(pt.y);
        if (pt.portId) item.fromBind = { id: pt.portId, side: pt.side || "auto" };
        else delete item.fromBind;
        if (Array.isArray(item.waypoints) && item.waypoints.length) item.waypoints[0] = [item.x, item.y];
      } else {
        item.x2 = Math.round(pt.x); item.y2 = Math.round(pt.y);
        if (pt.portId) item.toBind = { id: pt.portId, side: pt.side || "auto" };
        else delete item.toBind;
        if (Array.isArray(item.waypoints) && item.waypoints.length) item.waypoints[item.waypoints.length - 1] = [item.x2, item.y2];
      }
      if (!keepC) { delete item.c1dx; delete item.c1dy; delete item.c2dx; delete item.c2dy; }
    } else if (String(which).startsWith("wp_") && Array.isArray(item.waypoints)) {
      const wi = Number(which.slice(3));
      const prev = item.waypoints[wi - 1], next = item.waypoints[wi + 1];
      const pt = snapConnectorEnd(prev ? { x: prev[0], y: prev[1] } : null, raw, ev, item.id);
      if (next && !ev.altKey) {
        const r = _snapRadius();
        if (Math.abs(pt.x - next[0]) <= r) pt.x = next[0];
        if (Math.abs(pt.y - next[1]) <= r) pt.y = next[1];
      }
      if (item.waypoints[wi]) item.waypoints[wi] = [Math.round(pt.x), Math.round(pt.y)];
    } else if (which === "c1" || which === "c2") {
      if (!Number.isFinite(Number(item.c1dx))) {
        item.c1dx = Math.round(cub0.c1.x - item.x); item.c1dy = Math.round(cub0.c1.y - item.y);
        item.c2dx = Math.round(cub0.c2.x - item.x2); item.c2dy = Math.round(cub0.c2.y - item.y2);
      }
      if (which === "c1") { item.c1dx = Math.round(raw.x - item.x); item.c1dy = Math.round(raw.y - item.y); }
      else { item.c2dx = Math.round(raw.x - item.x2); item.c2dy = Math.round(raw.y - item.y2); }
      if (item.connStyle === "spline") item.connStyle = "curved";
    } else if (which === "cb_mid") {
      const mx = (item.x + item.x2) / 2, my = (item.y + item.y2) / 2;
      const len = Math.max(Math.hypot(item.x2 - item.x, item.y2 - item.y), 1);
      const nx = -(item.y2 - item.y) / len, ny = (item.x2 - item.x) / len;
      item.curveOffset = Math.max(-160, Math.min(160, Math.round(((raw.x - mx) * nx + (raw.y - my) * ny) * 2)));
    } else if (which === "mid") {
      if (item.connStyle === "elbow") {
        const dx = Math.abs(item.x2 - item.x), dy = Math.abs(item.y2 - item.y);
        item.midRatio = dx >= dy
          ? Math.max(0.05, Math.min(0.95, (raw.x - item.x) / (item.x2 - item.x || 1)))
          : Math.max(0.05, Math.min(0.95, (raw.y - item.y) / (item.y2 - item.y || 1)));
      }
    }
    _renderCanvas();
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    clearConnectorGuides();
    APP.dragMode = null;
    if (changed) commitChange();
  }
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function _distToSeg(p, a, b) {
  const vx = b[0] - a[0], vy = b[1] - a[1];
  const t = Math.max(0, Math.min(1, ((p.x - a[0]) * vx + (p.y - a[1]) * vy) / Math.max(vx * vx + vy * vy, 1e-6)));
  return Math.hypot(p.x - (a[0] + vx * t), p.y - (a[1] + vy * t));
}

function _currentPolyline(it) {
  if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) return it.waypoints.map((p) => [Number(p[0]), Number(p[1])]);
  if (it.connStyle === "elbow") {
    const mr = it.midRatio ?? 0.5;
    const dx = Math.abs(it.x2 - it.x), dy = Math.abs(it.y2 - it.y);
    return dx >= dy
      ? [[it.x, it.y], [it.x + (it.x2 - it.x) * mr, it.y], [it.x + (it.x2 - it.x) * mr, it.y2], [it.x2, it.y2]]
      : [[it.x, it.y], [it.x, it.y + (it.y2 - it.y) * mr], [it.x2, it.y + (it.y2 - it.y) * mr], [it.x2, it.y2]];
  }
  return [[it.x, it.y], [it.x2, it.y2]];
}

// Double-click a selected line to add a bend point; curves become smooth multi-point splines
export function addConnectorWaypointAt(it, clientX, clientY) {
  if (!it || it.addType !== "connector" || isLocked(it.id)) return false;
  if (["curved_block", "block_arrow", "solid_block_arrow", "double_chevron"].includes(it.connStyle)) return false;
  const pt = _clientToSvg(clientX, clientY);
  const poly = _currentPolyline(it);
  let bestI = 0, bestD = Infinity;
  for (let i = 0; i < poly.length - 1; i++) {
    const d = _distToSeg(pt, poly[i], poly[i + 1]);
    if (d < bestD) { bestD = d; bestI = i; }
  }
  pushHistory();
  if ((it.connStyle === "curved" || it.connStyle === "spline") && !(Array.isArray(it.waypoints) && it.waypoints.length >= 2)) {
    it.smooth = true;
    it.connStyle = "spline";
  }
  poly.splice(bestI + 1, 0, [Math.round(pt.x), Math.round(pt.y)]);
  it.waypoints = poly.map((p) => [Math.round(p[0]), Math.round(p[1])]);
  delete it.c1dx; delete it.c1dy; delete it.c2dx; delete it.c2dy;
  commitChange();
  showToast("已添加拐点（拖动调整，双击拐点可删除）");
  return true;
}

export function removeConnectorWaypoint(it, idx) {
  if (!Array.isArray(it.waypoints) || idx <= 0 || idx >= it.waypoints.length - 1) return;
  pushHistory();
  it.waypoints.splice(idx, 1);
  if (it.waypoints.length <= 2) {
    delete it.waypoints;
    if (it.connStyle === "spline") it.connStyle = "curved";
  }
  commitChange();
  showToast("已删除拐点");
}
