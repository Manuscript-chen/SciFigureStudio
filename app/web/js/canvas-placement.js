/* Smart Non-Overlapping Canvas Slot Placement Helper for Newly Inserted Elements */

import { APP, findItem } from "/js/state.js";

function overlapArea(ax, ay, aw, ah, b) {
  const ox = Math.min(ax + aw, b.x + b.width) - Math.max(ax, b.x);
  const oy = Math.min(ay + ah, b.y + b.height) - Math.max(ay, b.y);
  return ox > 0 && oy > 0 ? ox * oy : 0;
}

export function findOpenCanvasSlot(w, h, fig, { preferCenterIfEmpty = true } = {}) {
  const fw = Math.max(320, Number(fig?.width || 900));
  const fh = Math.max(240, Number(fig?.height || 540));
  const bw = Math.min(Math.max(20, Number(w) || 120), fw - 24);
  const bh = Math.min(Math.max(20, Number(h) || 60), fh - 24);
  const pad = 16;

  // Collect obstacles, ignoring huge full-canvas background plates (>52% of canvas area)
  const canvasArea = fw * fh;
  const obstacles = [];
  for (const [id, b] of Object.entries(APP.bboxMap || {})) {
    if (!b || b.width < 4 || b.height < 4) continue;
    const it = fig ? findItem(id, fig) : null;
    if (it && it.kind === "plate" && (b.width * b.height) > canvasArea * 0.52) continue;
    obstacles.push({
      x: b.x - 8,
      y: b.y - 8,
      width: b.width + 16,
      height: b.height + 16,
    });
  }

  const cx = Math.round(Math.max(pad, Math.min(fw - bw - pad, (fw - bw) / 2)));
  const cy = Math.round(Math.max(pad, Math.min(fh - bh - pad, (fh - bh) / 2)));
  if (!obstacles.length && preferCenterIfEmpty) {
    return { x: cx, y: cy };
  }

  const scoreSlot = (x, y) => {
    let pen = 0;
    for (const ob of obstacles) pen += overlapArea(x, y, bw, bh, ob);
    return pen;
  };

  // Try center first if completely clean
  if (scoreSlot(cx, cy) === 0) return { x: cx, y: cy };

  // Build candidate grid across open whitespace (preferring clean top-right, bottom-right, margins, then coarse grid)
  const cands = [
    [fw - bw - pad, pad + 8],
    [fw - bw - pad, fh - bh - pad],
    [pad + 8, fh - bh - pad],
    [pad + 8, pad + 8],
    [cx, pad + 8],
    [cx, fh - bh - pad],
    [fw - bw - pad, cy],
    [pad + 8, cy],
  ];
  const stepX = Math.max(36, Math.round((fw - bw - pad * 2) / 7));
  const stepY = Math.max(28, Math.round((fh - bh - pad * 2) / 6));
  for (let y = pad; y <= fh - bh - pad; y += stepY) {
    for (let x = pad; x <= fw - bw - pad; x += stepX) {
      cands.push([Math.round(x), Math.round(y)]);
    }
  }

  let bestX = cx;
  let bestY = cy;
  let bestPen = Infinity;
  for (const [rx, ry] of cands) {
    const x = Math.round(Math.max(pad, Math.min(fw - bw - pad, rx)));
    const y = Math.round(Math.max(pad, Math.min(fh - bh - pad, ry)));
    const pen = scoreSlot(x, y);
    if (pen === 0) return { x, y };
    if (pen < bestPen) {
      bestPen = pen;
      bestX = x;
      bestY = y;
    }
  }
  return { x: bestX, y: bestY };
}
