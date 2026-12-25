/* Direct On-Canvas Oriented Bounding Box Resize (8 Handles, Local-Axis Rotated Math) & Smooth 360° Lollipop Rotation */

import { APP, apiPost, commitChange, findItem, getBc, getCurFig, isLocked, pushHistory } from "/js/state.js";

let _clientToSvg = () => ({ x: 0, y: 0 });
let _renderCanvas = () => {};

export function registerTransformOpsCallbacks(cbs) {
  if (cbs.clientToSvg) _clientToSvg = cbs.clientToSvg;
  if (cbs.renderCanvas) _renderCanvas = cbs.renderCanvas;
}

function _r1(v) {
  return Math.round(v * 10) / 10;
}

function _normDeg(deg) {
  let a = Math.round(deg * 2) / 2;
  a = ((a + 180) % 360 + 360) % 360 - 180;
  if (a === -180) a = 180;
  return Math.round(a);
}

function _rotatedCursor(handle, rotDeg = 0) {
  const baseAng = { e: 0, se: 45, s: 90, sw: 135, w: 180, nw: 225, n: 270, ne: 315 }[handle];
  if (baseAng == null) return "pointer";
  const a = ((baseAng + (Number(rotDeg) || 0)) % 180 + 180) % 180;
  if (a < 22.5 || a >= 157.5) return "ew-resize";
  if (a < 67.5) return "nwse-resize";
  if (a < 112.5) return "ns-resize";
  return "nesw-resize";
}

function _ensureRawOrig(it, fallbackBb) {
  if (it.addType !== "raw_svg" || it.rawViewBox) return;
  if (!it.origW) it.origW = Math.max(4, it.w || fallbackBb?.width || 40);
  if (!it.origH) it.origH = Math.max(4, it.h || fallbackBb?.height || 40);
  if (it.origX == null) it.origX = it.x ?? fallbackBb?.x ?? 0;
  if (it.origY == null) it.origY = it.y ?? fallbackBb?.y ?? 0;
}

function _applyAnchoredBox(orig, handle, dx, dy, lockRatio) {
  let x0 = orig.x, y0 = orig.y, x1 = orig.x + orig.w, y1 = orig.y + orig.h;
  if (handle.includes("w")) x0 = Math.min(orig.x + dx, x1 - 12);
  if (handle.includes("e")) x1 = Math.max(orig.x + orig.w + dx, x0 + 12);
  if (handle.includes("n")) y0 = Math.min(orig.y + dy, y1 - 12);
  if (handle.includes("s")) y1 = Math.max(orig.y + orig.h + dy, y0 + 12);

  if (lockRatio && handle.length === 2 && orig.w > 1 && orig.h > 1) {
    const ar = orig.w / orig.h;
    const rw = x1 - x0, rh = y1 - y0;
    if (rw / Math.max(rh, 1) > ar) {
      const nh = Math.max(12, rw / ar);
      if (handle.includes("n")) y0 = y1 - nh; else y1 = y0 + nh;
    } else {
      const nw = Math.max(12, rh * ar);
      if (handle.includes("w")) x0 = x1 - nw; else x1 = x0 + nw;
    }
  }
  return { x: x0, y: y0, w: Math.max(12, x1 - x0), h: Math.max(12, y1 - y0) };
}

export function getSingleItemOrientedFrame(id, fig) {
  const it = findItem(id, fig);
  if (!it || it.isAiRegion || it.addType === "connector") return null;
  const rawBb = APP.rawBboxMap[id] || APP.bboxMap[id];
  if (!rawBb) return null;
  if (it.isAdded) {
    const rot = Number(it.rotate || 0) || 0;
    const lx = rawBb.x, ly = rawBb.y, lw = Math.max(rawBb.width, 8), lh = Math.max(rawBb.height, 8);
    return { lx, ly, lw, lh, cx: lx + lw / 2, cy: ly + lh / 2, rot };
  }
  const bc = getBc(fig.id, id);
  const dx = bc?.dx || 0, dy = bc?.dy || 0;
  const sx = bc?.scaleX ?? bc?.scale ?? 1, sy = bc?.scaleY ?? bc?.scale ?? 1;
  const rot = Number(bc?.rotate || 0) || 0;
  const cx = rawBb.x + rawBb.width / 2 + dx;
  const cy = rawBb.y + rawBb.height / 2 + dy;
  const lw = Math.max(rawBb.width * sx, 8);
  const lh = Math.max(rawBb.height * sy, 8);
  return { lx: cx - lw / 2, ly: cy - lh / 2, lw, lh, cx, cy, rot };
}

/**
 * Multi-select / group oriented frame:
 * When every selected rotatable item shares the same rotation angle (within 0.5°),
 * returns a tight rotated bounding box around all members so the box, 8 handles,
 * and lollipop rotation knob rotate cleanly together with the group.
 * Returns null when angles differ (caller falls back to axis-aligned frame).
 */
export function getMultiItemOrientedFrame(ids, fig) {
  if (!Array.isArray(ids) || ids.length < 2) return null;
  const frames = [];
  for (const id of ids) {
    const fr = getSingleItemOrientedFrame(id, fig);
    if (!fr) return null;
    frames.push(fr);
  }
  const normMod = (a) => ((a % 360) + 360) % 360;
  const baseAng = normMod(frames[0].rot);
  for (let i = 1; i < frames.length; i++) {
    const diff = Math.abs(normMod(frames[i].rot) - baseAng);
    if (Math.min(diff, 360 - diff) > 0.5) return null;
  }
  const rot = frames[0].rot;
  const rad = (rot * Math.PI) / 180;
  const cos = Math.cos(rad), sin = Math.sin(rad);
  let minU = Infinity, minV = Infinity, maxU = -Infinity, maxV = -Infinity;
  for (const f of frames) {
    const corners = [
      [f.lx - f.cx, f.ly - f.cy],
      [f.lx + f.lw - f.cx, f.ly - f.cy],
      [f.lx - f.cx, f.ly + f.lh - f.cy],
      [f.lx + f.lw - f.cx, f.ly + f.lh - f.cy],
    ];
    for (const [dx, dy] of corners) {
      const wx = f.cx + dx * cos - dy * sin;
      const wy = f.cy + dx * sin + dy * cos;
      const u = wx * cos + wy * sin;
      const v = -wx * sin + wy * cos;
      minU = Math.min(minU, u); maxU = Math.max(maxU, u);
      minV = Math.min(minV, v); maxV = Math.max(maxV, v);
    }
  }
  if (!Number.isFinite(minU)) return null;
  const lw = Math.max(maxU - minU, 12);
  const lh = Math.max(maxV - minV, 12);
  const uMid = (minU + maxU) / 2;
  const vMid = (minV + maxV) / 2;
  const cx = uMid * cos - vMid * sin;
  const cy = uMid * sin + vMid * cos;
  return { lx: cx - lw / 2, ly: cy - lh / 2, lw, lh, cx, cy, rot };
}

export function startFreeResize(e, ids, handle) {
  e.stopPropagation();
  const fig = getCurFig();
  if (!fig || !ids.length) return;
  const activeIds = ids.filter((id) => !isLocked(id, fig) && APP.bboxMap[id]);
  if (!activeIds.length) return;

  const sp = _clientToSvg(e.clientX, e.clientY);
  let changed = false;
  APP.dragMode = "resize";
  document.getElementById("floatBar")?.classList.remove("show");

  // Single-element oriented stretch / resize (works identically at ANY rotation angle with opposite corner pinned!)
  if (activeIds.length === 1) {
    const id = activeIds[0];
    const it = findItem(id, fig);
    const bb = APP.bboxMap[id];
    if (!it || !bb) return;
    const rawBb = APP.rawBboxMap[id] || bb;
    const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
    const rotDeg = it.isAiRegion ? 0 : (Number(it.isAdded ? (it.rotate || 0) : (bc?.rotate || 0)) || 0);
    const rad = (rotDeg * Math.PI) / 180;
    const cos = Math.cos(rad), sin = Math.sin(rad);

    const bc0 = bc ? { dx: bc.dx || 0, dy: bc.dy || 0, sx: bc.scaleX ?? bc.scale ?? 1, sy: bc.scaleY ?? bc.scale ?? 1 } : null;
    const orig = it.isAiRegion
      ? { x: Number(it.rect.x) || 0, y: Number(it.rect.y) || 0, w: Math.max(12, Number(it.rect.w) || 40), h: Math.max(12, Number(it.rect.h) || 40) }
      : (it.isAdded
        ? { x: Number(it.x ?? rawBb.x) || 0, y: Number(it.y ?? rawBb.y) || 0, w: Math.max(12, Number(it.w ?? it.width ?? rawBb.width) || 40), h: Math.max(12, Number(it.h ?? it.height ?? rawBb.height) || 40) }
        : {
          x: rawBb.x + rawBb.width / 2 + (bc0?.dx || 0) - (rawBb.width * (bc0?.sx || 1)) / 2,
          y: rawBb.y + rawBb.height / 2 + (bc0?.dy || 0) - (rawBb.height * (bc0?.sy || 1)) / 2,
          w: Math.max(12, rawBb.width * (bc0?.sx || 1)),
          h: Math.max(12, rawBb.height * (bc0?.sy || 1)),
        });
    const origFs = it.fontSize || 13;

    const onMove = (ev) => {
      const pt = _clientToSvg(ev.clientX, ev.clientY);
      const wdx = pt.x - sp.x, wdy = pt.y - sp.y;
      if (!changed && Math.hypot(wdx, wdy) < 1.5) return;
      if (!changed) { pushHistory(); changed = true; }

      // Project world delta into element's local rotated frame
      const ldx = Math.abs(rotDeg) > 0.01 ? (wdx * cos + wdy * sin) : wdx;
      const ldy = Math.abs(rotDeg) > 0.01 ? (-wdx * sin + wdy * cos) : wdy;
      const box = _applyAnchoredBox(orig, handle, ldx, ldy, Boolean(ev.shiftKey));
      const dcxL = (box.x + box.w / 2) - (orig.x + orig.w / 2);
      const dcyL = (box.y + box.h / 2) - (orig.y + orig.h / 2);
      const dcxW = Math.abs(rotDeg) > 0.01 ? (dcxL * cos - dcyL * sin) : dcxL;
      const dcyW = Math.abs(rotDeg) > 0.01 ? (dcxL * sin + dcyL * cos) : dcyL;

      if (it.isAiRegion) {
        it.rect.x = Math.round(box.x); it.rect.y = Math.round(box.y);
        it.rect.w = Math.round(box.w); it.rect.h = Math.round(box.h);
      } else if (it.isAdded) {
        _ensureRawOrig(it, rawBb);
        const newCx = (orig.x + orig.w / 2) + dcxW;
        const newCy = (orig.y + orig.h / 2) + dcyW;
        it.x = _r1(newCx - box.w / 2);
        it.y = _r1(newCy - box.h / 2);
        it.w = _r1(box.w);
        it.h = _r1(box.h);
        if ("width" in it) it.width = it.w;
        if ("height" in it) it.height = it.h;
        if (it.addType === "raw_svg") it.scale = 1;
        if (it.addType === "text" && handle.length === 2 && !it.boxFill && !it.boxStroke) {
          const ratio = Math.max(0.45, Math.min(3.5, Math.sqrt((box.w * box.h) / Math.max(orig.w * orig.h, 1))));
          it.fontSize = Math.max(8, Math.min(72, Math.round(origFs * ratio)));
        }
      } else if (bc && bc0) {
        const nsx = Math.max(0.2, Math.min(6, bc0.sx * (box.w / Math.max(orig.w, 1))));
        const nsy = Math.max(0.2, Math.min(6, bc0.sy * (box.h / Math.max(orig.h, 1))));
        bc.scaleX = Math.round(nsx * 1000) / 1000;
        bc.scaleY = Math.round(nsy * 1000) / 1000;
        bc.scale = Math.round(((nsx + nsy) / 2) * 1000) / 1000;
        bc.dx = _r1(bc0.dx + dcxW);
        bc.dy = _r1(bc0.dy + dcyW);
      }
      _renderCanvas();
    };
    const onUp = async () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      APP.dragMode = null;
      if (!changed) return;
      if (it.isAdded && it.addType === "chart" && it.chartSpec) {
        const oldAr = (it.origW || orig.w) / Math.max(it.origH || orig.h, 1);
        const newAr = it.w / Math.max(it.h, 1);
        if (Math.abs(newAr - oldAr) / Math.max(oldAr, 0.1) > 0.06) {
          const nextSpec = { ...it.chartSpec, width: Math.round(it.w), height: Math.round(it.h) };
          const r = await apiPost("/api/chart/render", nextSpec);
          if (r.ok && r.innerGroup) {
            it.chartSpec = nextSpec;
            it.svgMarkup = r.innerGroup;
            it.origW = r.rawW || r.width || it.w;
            it.origH = r.rawH || r.height || it.h;
          }
        }
      }
      commitChange();
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    return;
  }

  // Group / Multi-selection proportional & free-stretch bounding-box resize
  let gx0 = Infinity, gy0 = Infinity, gx1 = -Infinity, gy1 = -Infinity;
  const members = activeIds.map((id) => {
    const it = findItem(id, fig);
    const b = APP.bboxMap[id];
    if (!it || !b) return null;
    gx0 = Math.min(gx0, b.x); gy0 = Math.min(gy0, b.y);
    gx1 = Math.max(gx1, b.x + b.width); gy1 = Math.max(gy1, b.y + b.height);
    const rawBb = APP.rawBboxMap[id] || b;
    const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
    return {
      id, it, bc, b: { ...b }, rawBb: { ...rawBb },
      x: Number(it.x ?? b.x) || 0, y: Number(it.y ?? b.y) || 0,
      w: Math.max(8, Number(it.w ?? it.width ?? rawBb.width ?? b.width) || 20),
      h: Math.max(8, Number(it.h ?? it.height ?? rawBb.height ?? b.height) || 20),
      x2: Number(it.x2) || 0, y2: Number(it.y2) || 0, fs: it.fontSize || 13,
      wps: Array.isArray(it.waypoints) ? it.waypoints.map((p) => [...p]) : null,
      bc0: bc ? { dx: bc.dx || 0, dy: bc.dy || 0, sx: bc.scaleX ?? bc.scale ?? 1, sy: bc.scaleY ?? bc.scale ?? 1 } : null,
    };
  }).filter(Boolean);
  const gOrig = { x: gx0, y: gy0, w: Math.max(12, gx1 - gx0), h: Math.max(12, gy1 - gy0) };

  const onMove = (ev) => {
    const pt = _clientToSvg(ev.clientX, ev.clientY);
    const dx = pt.x - sp.x, dy = pt.y - sp.y;
    if (!changed && Math.hypot(dx, dy) < 1.5) return;
    if (!changed) { pushHistory(); changed = true; }
    const box = _applyAnchoredBox(gOrig, handle, dx, dy, Boolean(ev.shiftKey));
    const sx = box.w / gOrig.w, sy = box.h / gOrig.h;
    for (const m of members) {
      if (m.it.isAdded) {
        if (m.it.addType === "connector") {
          m.it.x = _r1(box.x + (m.x - gOrig.x) * sx); m.it.y = _r1(box.y + (m.y - gOrig.y) * sy);
          m.it.x2 = _r1(box.x + (m.x2 - gOrig.x) * sx); m.it.y2 = _r1(box.y + (m.y2 - gOrig.y) * sy);
          if (m.wps) m.it.waypoints = m.wps.map((p) => [_r1(box.x + (p[0] - gOrig.x) * sx), _r1(box.y + (p[1] - gOrig.y) * sy)]);
        } else {
          _ensureRawOrig(m.it, m.rawBb);
          m.it.x = _r1(box.x + (m.x - gOrig.x) * sx);
          m.it.y = _r1(box.y + (m.y - gOrig.y) * sy);
          m.it.w = _r1(Math.max(8, m.w * sx));
          m.it.h = _r1(Math.max(8, m.h * sy));
          if ("width" in m.it) m.it.width = m.it.w;
          if ("height" in m.it) m.it.height = m.it.h;
          if (m.it.addType === "raw_svg") m.it.scale = 1;
          if (m.it.addType === "text" && !m.it.boxFill && !m.it.boxStroke) {
            m.it.fontSize = Math.max(8, Math.min(72, Math.round(m.fs * Math.sqrt(sx * sy))));
          }
        }
      } else if (m.bc && m.bc0) {
        const ncx = box.x + ((m.b.x + m.b.width / 2) - gOrig.x) * sx;
        const ncy = box.y + ((m.b.y + m.b.height / 2) - gOrig.y) * sy;
        m.bc.scaleX = Math.round(Math.max(0.2, Math.min(6, m.bc0.sx * sx)) * 1000) / 1000;
        m.bc.scaleY = Math.round(Math.max(0.2, Math.min(6, m.bc0.sy * sy)) * 1000) / 1000;
        m.bc.scale = Math.round(((m.bc.scaleX + m.bc.scaleY) / 2) * 1000) / 1000;
        m.bc.dx = _r1(m.bc0.dx + ncx - (m.b.x + m.b.width / 2));
        m.bc.dy = _r1(m.bc0.dy + ncy - (m.b.y + m.b.height / 2));
      }
    }
    _renderCanvas();
  };
  const onUp = () => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    APP.dragMode = null;
    if (changed) commitChange();
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

export function startRotateDrag(e, ids) {
  e.stopPropagation();
  const fig = getCurFig();
  if (!fig || !ids.length) return;
  const activeIds = ids.filter((id) => !isLocked(id, fig) && APP.bboxMap[id]);
  if (!activeIds.length) return;

  let cx = 0, cy = 0;
  const sharedFrame = activeIds.length === 1
    ? getSingleItemOrientedFrame(activeIds[0], fig)
    : getMultiItemOrientedFrame(activeIds, fig);
  if (sharedFrame) {
    cx = sharedFrame.cx; cy = sharedFrame.cy;
  } else {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const id of activeIds) {
      const b = APP.bboxMap[id];
      x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y);
      x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
    }
    cx = (x0 + x1) / 2; cy = (y0 + y1) / 2;
  }

  const sp = _clientToSvg(e.clientX, e.clientY);
  const startAng = Math.atan2(sp.y - cy, sp.x - cx) * (180 / Math.PI);
  const snap = activeIds.map((id) => {
    const it = findItem(id, fig);
    const fr = getSingleItemOrientedFrame(id, fig);
    const rb = APP.rawBboxMap[id] || APP.bboxMap[id];
    const bc = (!it?.isAdded && !it?.isAiRegion) ? getBc(fig.id, id) : null;
    return {
      id, it, bc,
      rot0: Number(it?.isAdded ? (it.rotate || 0) : (bc?.rotate || 0)) || 0,
      mcx: fr ? fr.cx : (rb.x + rb.width / 2),
      mcy: fr ? fr.cy : (rb.y + rb.height / 2),
      x0: Number(it?.x ?? rb.x) || 0, y0: Number(it?.y ?? rb.y) || 0,
      dx0: bc ? (bc.dx || 0) : 0, dy0: bc ? (bc.dy || 0) : 0,
    };
  }).filter((s) => s.it && !s.it.isAiRegion && s.it.addType !== "connector");
  if (!snap.length) return;

  let changed = false;
  APP.dragMode = "rotate";
  document.getElementById("floatBar")?.classList.remove("show");
  const tag = document.getElementById("hoverTag");

  const onMove = (ev) => {
    const pt = _clientToSvg(ev.clientX, ev.clientY);
    const rawDelta = Math.atan2(pt.y - cy, pt.x - cx) * (180 / Math.PI) - startAng;
    if (!changed && Math.abs(rawDelta) < 0.6) return;
    if (!changed) { pushHistory(); changed = true; }
    let delta = rawDelta;
    let displayDeg = 0;
    let snapped = false;

    if (snap.length === 1) {
      let next = snap[0].rot0 + rawDelta;
      if (ev.shiftKey) {
        next = Math.round(next / 15) * 15;
        snapped = true;
      } else if (!ev.altKey) {
        // Gentle magnetic snap to 0°, ±45°, ±90°, ±135°, 180° within ±2.5°
        const nearest45 = Math.round(next / 45) * 45;
        if (Math.abs(next - nearest45) <= 2.5) { next = nearest45; snapped = true; }
      }
      const deg = _normDeg(next);
      displayDeg = deg;
      if (snap[0].it.isAdded) snap[0].it.rotate = deg;
      else if (snap[0].bc) snap[0].bc.rotate = deg;
    } else {
      if (ev.shiftKey) { delta = Math.round(rawDelta / 15) * 15; snapped = true; }
      displayDeg = _normDeg(delta);
      const rad = (delta * Math.PI) / 180;
      const cos = Math.cos(rad), sin = Math.sin(rad);
      for (const s of snap) {
        const vx = s.mcx - cx, vy = s.mcy - cy;
        const tx = (cx + vx * cos - vy * sin) - s.mcx;
        const ty = (cy + vx * sin + vy * cos) - s.mcy;
        const deg = _normDeg(s.rot0 + delta);
        if (s.it.isAdded) {
          s.it.x = _r1(s.x0 + tx); s.it.y = _r1(s.y0 + ty);
          s.it.rotate = deg;
        } else if (s.bc) {
          s.bc.dx = _r1(s.dx0 + tx); s.bc.dy = _r1(s.dy0 + ty);
          s.bc.rotate = deg;
        }
      }
    }
    if (tag) {
      const prefix = snap.length > 1 ? "整体 " : "";
      const sign = snap.length > 1 && displayDeg > 0 ? "+" : "";
      tag.textContent = `${prefix}${sign}${displayDeg}°${ev.shiftKey ? " · 15°" : (snapped ? " · 吸附" : "")}`;
      tag.style.left = `${ev.clientX + 14}px`;
      tag.style.top = `${ev.clientY - 26}px`;
      tag.style.display = "block";
    }
    _renderCanvas();
  };
  const onUp = () => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    APP.dragMode = null;
    if (tag) tag.style.display = "none";
    if (changed) commitChange();
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

export function renderTransformHandles(selG, rx, ry, rw, rh, ids, sc, coarse, fig, opts = {}) {
  const ns = "http://www.w3.org/2000/svg";
  const unlocked = ids.filter((id) => !isLocked(id, fig));
  if (!unlocked.length) return;
  const rotDeg = Number(opts.rot || 0) || 0;
  const hVis = coarse ? 11 : 8.5;
  const hHit = coarse ? 28 : 16;

  // 4 Corner handles (oriented with the box!)
  for (const pt of [{ c: "nw", x: rx, y: ry }, { c: "ne", x: rx + rw, y: ry }, { c: "sw", x: rx, y: ry + rh }, { c: "se", x: rx + rw, y: ry + rh }]) {
    const cur = _rotatedCursor(pt.c, rotDeg);
    const hit = document.createElementNS(ns, "rect");
    hit.setAttribute("class", "sel-handle"); hit.setAttribute("data-corner", pt.c);
    hit.setAttribute("x", (pt.x - hHit / 2).toFixed(1)); hit.setAttribute("y", (pt.y - hHit / 2).toFixed(1));
    hit.setAttribute("width", String(hHit)); hit.setAttribute("height", String(hHit));
    hit.setAttribute("fill", "transparent"); hit.style.cursor = cur;
    hit.addEventListener("pointerdown", (e) => startFreeResize(e, unlocked, pt.c));
    selG.appendChild(hit);

    const dot = document.createElementNS(ns, "circle");
    dot.setAttribute("class", "sel-handle"); dot.setAttribute("data-corner", pt.c);
    dot.setAttribute("cx", pt.x.toFixed(1)); dot.setAttribute("cy", pt.y.toFixed(1));
    dot.setAttribute("r", (hVis / 2).toFixed(1));
    dot.setAttribute("fill", "#ffffff"); dot.setAttribute("stroke", sc); dot.setAttribute("stroke-width", "1.6");
    dot.style.cursor = cur;
    dot.addEventListener("pointerdown", (e) => startFreeResize(e, unlocked, pt.c));
    selG.appendChild(dot);
  }

  // 4 Edge midpoint stretch handles
  const edges = [];
  if (rw >= 24) edges.push({ c: "n", x: rx + rw / 2, y: ry, w: 12, h: 4.6 }, { c: "s", x: rx + rw / 2, y: ry + rh, w: 12, h: 4.6 });
  if (rh >= 24) edges.push({ c: "w", x: rx, y: ry + rh / 2, w: 4.6, h: 12 }, { c: "e", x: rx + rw, y: ry + rh / 2, w: 4.6, h: 12 });
  for (const ed of edges) {
    const cur = _rotatedCursor(ed.c, rotDeg);
    const hit = document.createElementNS(ns, "rect");
    hit.setAttribute("class", "sel-handle"); hit.setAttribute("data-corner", ed.c);
    hit.setAttribute("x", (ed.x - Math.max(ed.w, 15) / 2).toFixed(1)); hit.setAttribute("y", (ed.y - Math.max(ed.h, 15) / 2).toFixed(1));
    hit.setAttribute("width", String(Math.max(ed.w, 15))); hit.setAttribute("height", String(Math.max(ed.h, 15)));
    hit.setAttribute("fill", "transparent"); hit.style.cursor = cur;
    hit.addEventListener("pointerdown", (e) => startFreeResize(e, unlocked, ed.c));
    selG.appendChild(hit);

    const bar = document.createElementNS(ns, "rect");
    bar.setAttribute("class", "sel-handle"); bar.setAttribute("data-corner", ed.c);
    bar.setAttribute("x", (ed.x - ed.w / 2).toFixed(1)); bar.setAttribute("y", (ed.y - ed.h / 2).toFixed(1));
    bar.setAttribute("width", String(ed.w)); bar.setAttribute("height", String(ed.h)); bar.setAttribute("rx", "2.2");
    bar.setAttribute("fill", "#ffffff"); bar.setAttribute("stroke", sc); bar.setAttribute("stroke-width", "1.4");
    bar.style.cursor = cur;
    bar.addEventListener("pointerdown", (e) => startFreeResize(e, unlocked, ed.c));
    selG.appendChild(bar);
  }

  // Oriented Lollipop Rotation Handle (orbits cleanly with the box; never flips mid-drag!)
  const canRotate = unlocked.some((id) => {
    const it = findItem(id, fig);
    return it && !it.isAiRegion && it.addType !== "connector";
  });
  if (canRotate) {
    const rmx = rx + rw / 2;
    const off = coarse ? 28 : 24;
    const vh = Number(fig?.height || 540);
    const placeBelow = APP.dragMode !== "rotate" && Math.abs(rotDeg) < 15 && ry < off + 8 && (ry + rh + off + 8) < vh;
    const rmy = placeBelow ? (ry + rh + off) : (ry - off);
    const stem = document.createElementNS(ns, "line");
    stem.setAttribute("x1", rmx.toFixed(1)); stem.setAttribute("y1", (placeBelow ? (ry + rh) : ry).toFixed(1));
    stem.setAttribute("x2", rmx.toFixed(1)); stem.setAttribute("y2", (placeBelow ? (rmy - 7) : (rmy + 7)).toFixed(1));
    stem.setAttribute("stroke", sc); stem.setAttribute("stroke-width", "1.25"); stem.setAttribute("pointer-events", "none");
    selG.appendChild(stem);

    const rHit = document.createElementNS(ns, "circle");
    rHit.setAttribute("class", "rot-handle"); rHit.setAttribute("data-rotate", "1");
    rHit.setAttribute("cx", rmx.toFixed(1)); rHit.setAttribute("cy", rmy.toFixed(1));
    rHit.setAttribute("r", String(coarse ? 18 : 13)); rHit.setAttribute("fill", "transparent");
    rHit.addEventListener("pointerdown", (e) => startRotateDrag(e, unlocked));
    selG.appendChild(rHit);

    const knob = document.createElementNS(ns, "circle");
    knob.setAttribute("class", "rot-handle"); knob.setAttribute("data-rotate", "1");
    knob.setAttribute("cx", rmx.toFixed(1)); knob.setAttribute("cy", rmy.toFixed(1));
    knob.setAttribute("r", String(coarse ? 8.5 : 7));
    knob.setAttribute("fill", "#ffffff"); knob.setAttribute("stroke", sc); knob.setAttribute("stroke-width", "1.6");
    knob.addEventListener("pointerdown", (e) => startRotateDrag(e, unlocked));
    selG.appendChild(knob);

    const arc = document.createElementNS(ns, "path");
    arc.setAttribute("d", `M${(rmx - 3).toFixed(1)},${(rmy - 0.8).toFixed(1)} A3.1,3.1 0 1,1 ${(rmx + 2.4).toFixed(1)},${(rmy + 2.1).toFixed(1)}`);
    arc.setAttribute("fill", "none"); arc.setAttribute("stroke", sc); arc.setAttribute("stroke-width", "1.35");
    arc.setAttribute("stroke-linecap", "round"); arc.setAttribute("pointer-events", "none");
    selG.appendChild(arc);
  }
}
