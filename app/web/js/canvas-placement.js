/* Smart Non-Overlapping Canvas Slot Placement for Newly Inserted Elements (backdrop panels ignored, fine grid search) */

import { APP, findItem } from "/js/state.js";

function overlapArea(ax, ay, aw, ah, b) {
  const ox = Math.min(ax + aw, b.x + b.width) - Math.max(ax, b.x);
  const oy = Math.min(ay + ah, b.y + b.height) - Math.max(ay, b.y);
  return ox > 0 && oy > 0 ? ox * oy : 0;
}

function _obstacles(fig, fw, fh, margin = 8) {
  const canvasArea = fw * fh;
  const out = [];
  for (const [id, b] of Object.entries(APP.bboxMap || {})) {
    if (!b || b.width < 4 || b.height < 4) continue;
    const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
    if (node && (node.classList.contains("is-backdrop") || node.getAttribute("data-hidden") === "1")) continue;
    const it = fig ? findItem(id, fig) : null;
    if (it && it.kind === "plate" && (b.width * b.height) > canvasArea * 0.18) continue;
    if ((b.width * b.height) > canvasArea * 0.45) continue;
    const weight = it && (it.kind === "text" || it.kind === "formula") ? 2.4 : 1;
    out.push({ x: b.x - margin, y: b.y - margin, width: b.width + margin * 2, height: b.height + margin * 2, weight });
  }
  return out;
}

export function findOpenCanvasSlot(w, h, fig, { preferCenterIfEmpty = true, near = null } = {}) {
  const fw = Math.max(320, Number(fig?.width || 900));
  const fh = Math.max(240, Number(fig?.height || 540));
  const bw = Math.min(Math.max(20, Number(w) || 120), fw - 24);
  const bh = Math.min(Math.max(20, Number(h) || 60), fh - 24);
  const pad = 14;
  const obstacles = _obstacles(fig, fw, fh);

  const cx = Math.round(Math.max(pad, Math.min(fw - bw - pad, (fw - bw) / 2)));
  const cy = Math.round(Math.max(pad, Math.min(fh - bh - pad, (fh - bh) / 2)));
  if (!obstacles.length && preferCenterIfEmpty && !near) return { x: cx, y: cy };

  const score = (x, y) => {
    let pen = 0;
    for (const ob of obstacles) pen += overlapArea(x, y, bw, bh, ob) * ob.weight;
    return pen;
  };
  const clampX = (x) => Math.round(Math.max(pad, Math.min(fw - bw - pad, x)));
  const clampY = (y) => Math.round(Math.max(pad, Math.min(fh - bh - pad, y)));
  const ax = near ? near.x : cx, ay = near ? near.y : cy;

  if (!near && score(cx, cy) === 0) return { x: cx, y: cy };
  const step = Math.max(10, Math.round(Math.min(bw, bh) / 3));
  let best = { x: clampX(ax), y: clampY(ay) }, bestPen = Infinity, bestDist = Infinity;
  for (let y = pad; y <= fh - bh - pad; y += step) {
    for (let x = pad; x <= fw - bw - pad; x += step) {
      const pen = score(x, y);
      const dist = Math.hypot(x - ax, y - ay);
      if (pen < bestPen - 0.5 || (Math.abs(pen - bestPen) <= 0.5 && dist < bestDist)) {
        bestPen = pen; bestDist = dist; best = { x: clampX(x), y: clampY(y) };
      }
    }
  }
  return best;
}
