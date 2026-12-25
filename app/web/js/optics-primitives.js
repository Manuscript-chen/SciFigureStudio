/* Parametric Optics, Precision Geometry & Editable Multi-Point Path Renderer + Inspector (Task E1/E4) */

import { openColorStudio, renderColorChipHtml } from "/js/color-studio.js";
import { bindGeometrySection, bindQuickSwatchRow, renderGeometrySection, renderQuickSwatchRow } from "/js/inspector-canvas.js";
import { APP, commitChange, escAttr, hexRgba, pushHistory } from "/js/state.js";

export const OPTICS_SHAPE_IDS = new Set([
  "opt_reflection", "opt_mirror", "opt_optical_axis", "opt_ray_beam", "opt_lens",
  "geo_angle_arc", "geo_normal_line", "geo_dimension", "geo_constraint", "geo_editable_path",
]);

function _deg2rad(d) { return (Number(d) * Math.PI) / 180; }
function _r1(v) { return (Math.round(v * 10) / 10).toFixed(1); }

function _arrowHead(x, y, ux, uy, col, sz = 7.5) {
  const px = -uy, py = ux;
  const bx = x - ux * sz, by = y - uy * sz;
  return `<polygon points="${_r1(x)},${_r1(y)} ${_r1(bx + px * sz * 0.42)},${_r1(by + py * sz * 0.42)} ${_r1(bx - px * sz * 0.42)},${_r1(by - py * sz * 0.42)}" fill="${col}"/>`;
}

function _arcPath(cx, cy, r, a1Rad, a2Rad) {
  let diff = a2Rad - a1Rad;
  while (diff > Math.PI) diff -= 2 * Math.PI;
  while (diff < -Math.PI) diff += 2 * Math.PI;
  const x1 = cx + r * Math.cos(a1Rad), y1 = cy + r * Math.sin(a1Rad);
  const x2 = cx + r * Math.cos(a1Rad + diff), y2 = cy + r * Math.sin(a1Rad + diff);
  const sweep = diff >= 0 ? 1 : 0;
  const large = Math.abs(diff) > Math.PI ? 1 : 0;
  return { d: `M${_r1(x1)},${_r1(y1)} A${_r1(r)},${_r1(r)} 0 ${large},${sweep} ${_r1(x2)},${_r1(y2)}`, mid: a1Rad + diff / 2, deg: Math.abs((diff * 180) / Math.PI) };
}

function _catmullPath(pts, closed = false) {
  if (pts.length < 2) return "";
  if (pts.length === 2) return `M${_r1(pts[0][0])},${_r1(pts[0][1])} L${_r1(pts[1][0])},${_r1(pts[1][1])}${closed ? " Z" : ""}`;
  const n = pts.length;
  const at = (i) => closed ? pts[(i + n) % n] : pts[Math.max(0, Math.min(n - 1, i))];
  let d = `M${_r1(pts[0][0])},${_r1(pts[0][1])}`;
  const segs = closed ? n : n - 1;
  for (let i = 0; i < segs; i++) {
    const p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2);
    const c1x = p1[0] + (p2[0] - p0[0]) / 6, c1y = p1[1] + (p2[1] - p0[1]) / 6;
    const c2x = p2[0] - (p3[0] - p1[0]) / 6, c2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C${_r1(c1x)},${_r1(c1y)} ${_r1(c2x)},${_r1(c2y)} ${_r1(p2[0])},${_r1(p2[1])}`;
  }
  return closed ? `${d} Z` : d;
}

export function isOpticsPrimitive(shapeType) {
  return OPTICS_SHAPE_IDS.has(String(shapeType || ""));
}

export function renderOpticsPrimitive(svgRoot, item) {
  const st = String(item.shapeType || "");
  if (!OPTICS_SHAPE_IDS.has(st)) return null;
  const x = Number(item.x) || 0, y = Number(item.y) || 0;
  const w = Math.max(20, Number(item.w ?? item.width ?? 180));
  const h = Math.max(16, Number(item.h ?? item.height ?? 110));
  const p = item.optParams || {};
  const stroke = item.strokeMode === "none" ? "#1e3a5f" : (item.strokeHex || "#1e3a5f");
  const fill = item.fillHex || "#3b82f6";
  const op = item.fillOpacity ?? 0.22;
  const sw = Math.max(0.8, Number(item.strokeWidth ?? 1.5));
  const ff = escAttr(item.fontFamily || "Times New Roman, Noto Sans SC, serif");
  const fs = Math.max(8, Number(item.fontSize || 11.5));
  const tc = item.textColor || "#0f172a";

  // 1. Exact Trigonometric Reflection Optical Path (normal ⊥ surface, exact theta_i == theta_r)
  if (st === "opt_reflection") {
    const ox = x + w * 0.5, oy = y + h * 0.72;
    const tilt = _deg2rad(p.tiltDeg ?? -18);
    const tx = Math.cos(tilt), ty = Math.sin(tilt);
    let nx = -ty, ny = tx;
    const srcAng = _deg2rad(p.incidentDeg ?? -132);
    const sx = Math.cos(srcAng), sy = Math.sin(srcAng);
    if (sx * nx + sy * ny < 0) { nx = -nx; ny = -ny; }
    const dotSN = Math.max(-1, Math.min(1, sx * nx + sy * ny));
    let rx = 2 * dotSN * nx - sx, ry = 2 * dotSN * ny - sy;
    const rn = Math.hypot(rx, ry) || 1; rx /= rn; ry /= rn;

    const halfM = Math.min(w * 0.36, 110);
    const rayL = Math.min(w * 0.44, h * 0.64);
    const nL = rayL * 0.78;
    const m1x = ox - tx * halfM, m1y = oy - ty * halfM;
    const m2x = ox + tx * halfM, m2y = oy + ty * halfM;
    const incCol = p.incidentColor || "#d97706";
    const refCol = p.reflectedColor || "#b91c1c";
    const normCol = p.normalColor || "#475569";
    const bw = Math.max(0, Number(p.beamWidth ?? 14));
    let out = `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`;

    // Optional translucent parallel beam ribbons
    if (bw > 2) {
      const ipx = -sy * bw * 0.5, ipy = sx * bw * 0.5;
      const rpx = -ry * bw * 0.5, rpy = rx * bw * 0.5;
      const sptX = ox + sx * rayL, sptY = oy + sy * rayL;
      const rptX = ox + rx * rayL, rptY = oy + ry * rayL;
      out += `<polygon points="${_r1(sptX + ipx)},${_r1(sptY + ipy)} ${_r1(ox + ipx)},${_r1(oy + ipy)} ${_r1(ox - ipx)},${_r1(oy - ipy)} ${_r1(sptX - ipx)},${_r1(sptY - ipy)}" fill="${hexRgba(incCol, 0.16)}"/>`
        + `<polygon points="${_r1(ox + rpx)},${_r1(oy + rpy)} ${_r1(rptX + rpx)},${_r1(rptY + rpy)} ${_r1(rptX - rpx)},${_r1(rptY - rpy)} ${_r1(ox - rpx)},${_r1(oy - rpy)}" fill="${hexRgba(refCol, 0.14)}"/>`;
    }

    // Mirror face + CAD hatch ticks on back side (-n)
    const backX = -nx * 7, backY = -ny * 7;
    out += `<polygon points="${_r1(m1x)},${_r1(m1y)} ${_r1(m2x)},${_r1(m2y)} ${_r1(m2x + backX)},${_r1(m2y + backY)} ${_r1(m1x + backX)},${_r1(m1y + backY)}" fill="${hexRgba(stroke, 0.14)}" stroke="none"/>`
      + `<line x1="${_r1(m1x)}" y1="${_r1(m1y)}" x2="${_r1(m2x)}" y2="${_r1(m2y)}" stroke="${stroke}" stroke-width="${Math.max(sw + 0.8, 2.2)}" stroke-linecap="round"/>`;
    const nTicks = Math.max(5, Math.floor((halfM * 2) / 14));
    for (let i = 0; i <= nTicks; i++) {
      const f = -1 + (2 * i) / nTicks;
      const px = ox + tx * halfM * f, py = oy + ty * halfM * f;
      out += `<line x1="${_r1(px)}" y1="${_r1(py)}" x2="${_r1(px + backX - tx * 4)}" y2="${_r1(py + backY - ty * 4)}" stroke="${stroke}" stroke-width="0.8" opacity="0.65"/>`;
    }

    // Normal dashed ray + right-angle square symbol
    if (p.showNormal !== false) {
      out += `<line x1="${_r1(ox)}" y1="${_r1(oy)}" x2="${_r1(ox + nx * nL)}" y2="${_r1(oy + ny * nL)}" stroke="${normCol}" stroke-width="1.15" stroke-dasharray="4 3"/>`;
      out += `<text x="${_r1(ox + nx * (nL + 10))}" y="${_r1(oy + ny * (nL + 10) + 3)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-style="italic" font-weight="700" fill="${normCol}">${escAttr(p.labelNormal || "n")}</text>`;
    }
    if (p.showRightAngle !== false) {
      const k = 9;
      const p1x = ox + tx * k, p1y = oy + ty * k;
      const p2x = p1x + nx * k, p2y = p1y + ny * k;
      const p3x = ox + nx * k, p3y = oy + ny * k;
      out += `<polyline points="${_r1(p1x)},${_r1(p1y)} ${_r1(p2x)},${_r1(p2y)} ${_r1(p3x)},${_r1(p3y)}" fill="none" stroke="${normCol}" stroke-width="1"/>`;
    }

    // Incident ray (from source -> origin) & Reflected ray (origin -> reflectedPoint)
    const sX = ox + sx * rayL, sY = oy + sy * rayL;
    const rX = ox + rx * rayL, rY = oy + ry * rayL;
    out += `<line x1="${_r1(sX)}" y1="${_r1(sY)}" x2="${_r1(ox)}" y2="${_r1(oy)}" stroke="${incCol}" stroke-width="${sw + 0.3}"/>`
      + _arrowHead((sX + ox) / 2, (sY + oy) / 2, -sx, -sy, incCol, 8)
      + `<line x1="${_r1(ox)}" y1="${_r1(oy)}" x2="${_r1(rX)}" y2="${_r1(rY)}" stroke="${refCol}" stroke-width="${sw + 0.3}"/>`
      + _arrowHead(rX, rY, rx, ry, refCol, 8)
      + `<circle cx="${_r1(ox)}" cy="${_r1(oy)}" r="2.8" fill="${stroke}"/>`;

    // Equal-angle arcs theta_i & theta_r
    if (p.showEqualAngles !== false) {
      const aN = Math.atan2(ny, nx), aS = Math.atan2(sy, sx), aR = Math.atan2(ry, rx);
      const rArc = Math.min(34, rayL * 0.34);
      const arcI = _arcPath(ox, oy, rArc, aS, aN);
      const arcR = _arcPath(ox, oy, rArc + 4, aN, aR);
      out += `<path d="${arcI.d}" fill="none" stroke="${incCol}" stroke-width="1.2"/>`
        + `<path d="${arcR.d}" fill="none" stroke="${refCol}" stroke-width="1.2"/>`
        + `<text x="${_r1(ox + Math.cos(arcI.mid) * (rArc + 12))}" y="${_r1(oy + Math.sin(arcI.mid) * (rArc + 12) + 3)}" text-anchor="middle" font-family="${ff}" font-size="${fs - 0.5}" font-style="italic" fill="${incCol}">${escAttr(p.labelIncident || "θᵢ")}</text>`
        + `<text x="${_r1(ox + Math.cos(arcR.mid) * (rArc + 16))}" y="${_r1(oy + Math.sin(arcR.mid) * (rArc + 16) + 3)}" text-anchor="middle" font-family="${ff}" font-size="${fs - 0.5}" font-style="italic" fill="${refCol}">${escAttr(p.labelReflected || "θᵣ")}</text>`;
    }
    return out;
  }

  // 2. Optical Mirror / Heliostat CAD Cross-Section (flat / concave / convex / heliostat)
  if (st === "opt_mirror") {
    const mk = String(p.mirrorKind || "flat").toLowerCase();
    const cx = x + w / 2, cy = y + h * (mk === "heliostat" ? 0.38 : 0.52);
    const half = Math.min(w * 0.44, 140);
    const tilt = _deg2rad(p.tiltDeg ?? (mk === "heliostat" ? -18 : 0));
    const tx = Math.cos(tilt), ty = Math.sin(tilt), nx = -ty, ny = tx;
    const curv = Number(p.curvature ?? (mk === "concave" ? 18 : (mk === "convex" ? -18 : 0)));
    const x1 = cx - tx * half, y1 = cy - ty * half, x2 = cx + tx * half, y2 = cy + ty * half;
    const ctrlX = cx - nx * curv, ctrlY = cy - ny * curv;
    let out = `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`;
    if (mk === "heliostat" || p.showPedestal) {
      const baseY = y + h - 4;
      out += `<line x1="${_r1(cx)}" y1="${_r1(cy + 4)}" x2="${_r1(cx)}" y2="${_r1(baseY - 6)}" stroke="#475569" stroke-width="3.2"/>`
        + `<line x1="${_r1(cx - tx * half * 0.45)}" y1="${_r1(cy - ty * half * 0.45 + 6)}" x2="${_r1(cx)}" y2="${_r1(cy + h * 0.22)}" stroke="#64748b" stroke-width="1.3"/>`
        + `<line x1="${_r1(cx + tx * half * 0.45)}" y1="${_r1(cy + ty * half * 0.45 + 6)}" x2="${_r1(cx)}" y2="${_r1(cy + h * 0.22)}" stroke="#64748b" stroke-width="1.3"/>`
        + `<rect x="${_r1(cx - 18)}" y="${_r1(baseY - 6)}" width="36" height="6" rx="1.5" fill="#94a3b8" stroke="#334155" stroke-width="1"/>`
        + `<circle cx="${_r1(cx)}" cy="${_r1(cy + 5)}" r="4" fill="#cbd5e1" stroke="#334155" stroke-width="1.2"/>`;
    }
    const backD = `M${_r1(x1)},${_r1(y1)} Q${_r1(ctrlX)},${_r1(ctrlY)} ${_r1(x2)},${_r1(y2)} L${_r1(x2 - nx * 8)},${_r1(y2 - ny * 8)} Q${_r1(ctrlX - nx * 8)},${_r1(ctrlY - ny * 8)} ${_r1(x1 - nx * 8)},${_r1(y1 - ny * 8)} Z`;
    out += `<path d="${backD}" fill="${hexRgba(fill, Math.max(0.18, op))}" stroke="${stroke}" stroke-width="0.9"/>`
      + `<path d="M${_r1(x1)},${_r1(y1)} Q${_r1(ctrlX)},${_r1(ctrlY)} ${_r1(x2)},${_r1(y2)}" fill="none" stroke="${stroke}" stroke-width="${Math.max(sw + 0.9, 2.4)}" stroke-linecap="round"/>`;
    if (p.showHatching !== false) {
      for (let i = 1; i <= 7; i++) {
        const t = i / 8;
        const px = (1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * ctrlX + t * t * x2;
        const py = (1 - t) * (1 - t) * y1 + 2 * (1 - t) * t * ctrlY + t * t * y2;
        out += `<line x1="${_r1(px)}" y1="${_r1(py)}" x2="${_r1(px - nx * 7 - tx * 3.5)}" y2="${_r1(py - ny * 7 - ty * 3.5)}" stroke="${stroke}" stroke-width="0.8" opacity="0.65"/>`;
      }
    }
    return out;
  }

  // 3. Optical Axis with Focal Points F / F'
  if (st === "opt_optical_axis") {
    const cy = y + h / 2, cx = x + w / 2;
    const fOff = Math.min(w * 0.38, w * Number(p.focalRatio ?? 0.28));
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + `<line x1="${_r1(x + 4)}" y1="${_r1(cy)}" x2="${_r1(x + w - 4)}" y2="${_r1(cy)}" stroke="${stroke}" stroke-width="${Math.max(1.0, sw * 0.85)}" stroke-dasharray="10 4 2 4"/>`
      + `<line x1="${_r1(cx)}" y1="${_r1(cy - 8)}" x2="${_r1(cx)}" y2="${_r1(cy + 8)}" stroke="${stroke}" stroke-width="1"/>`
      + `<circle cx="${_r1(cx - fOff)}" cy="${_r1(cy)}" r="3.4" fill="#dc2626" stroke="#ffffff" stroke-width="1"/>`
      + `<circle cx="${_r1(cx + fOff)}" cy="${_r1(cy)}" r="3.4" fill="#dc2626" stroke="#ffffff" stroke-width="1"/>`
      + `<text x="${_r1(cx - fOff)}" y="${_r1(cy + fs + 7)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-style="italic" font-weight="700" fill="${tc}">F</text>`
      + `<text x="${_r1(cx + fOff)}" y="${_r1(cy + fs + 7)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-style="italic" font-weight="700" fill="${tc}">F′</text>`;
  }

  // 4. Parallel Ray Beam Bundle
  if (st === "opt_ray_beam") {
    const y0 = y + h * 0.22, y1 = y + h * 0.78, cy = y + h / 2;
    return `<rect x="${_r1(x)}" y="${_r1(y0)}" width="${_r1(w)}" height="${_r1(y1 - y0)}" fill="${hexRgba(fill, Math.max(0.16, op))}" stroke="none"/>`
      + [y0, cy, y1].map((ry) => `<line x1="${_r1(x)}" y1="${_r1(ry)}" x2="${_r1(x + w - 4)}" y2="${_r1(ry)}" stroke="${stroke}" stroke-width="${ry === cy ? sw + 0.3 : Math.max(0.9, sw - 0.3)}"/>`
        + _arrowHead(x + w, ry, 1, 0, stroke, 7)).join("");
  }

  // 5. Thin Optical Lens (convex / concave)
  if (st === "opt_lens") {
    const cx = x + w / 2, cy = y + h / 2, rx = Math.max(8, Math.min(w * 0.24, 24));
    const isConcave = String(p.lensKind || "convex").toLowerCase() === "concave";
    const d = isConcave
      ? `M${_r1(cx - rx)},${_r1(y + 4)} L${_r1(cx + rx)},${_r1(y + 4)} Q${_r1(cx + rx * 0.22)},${_r1(cy)} ${_r1(cx + rx)},${_r1(y + h - 4)} L${_r1(cx - rx)},${_r1(y + h - 4)} Q${_r1(cx - rx * 0.22)},${_r1(cy)} ${_r1(cx - rx)},${_r1(y + 4)} Z`
      : `M${_r1(cx)},${_r1(y + 4)} Q${_r1(cx + rx * 1.45)},${_r1(cy)} ${_r1(cx)},${_r1(y + h - 4)} Q${_r1(cx - rx * 1.45)},${_r1(cy)} ${_r1(cx)},${_r1(y + 4)} Z`;
    return `<line x1="${_r1(x + 2)}" y1="${_r1(cy)}" x2="${_r1(x + w - 2)}" y2="${_r1(cy)}" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="8 3 2 3"/>`
      + `<path d="${d}" fill="${hexRgba(fill, Math.max(0.2, op))}" stroke="${stroke}" stroke-width="${sw}"/>`
      + `<line x1="${_r1(cx)}" y1="${_r1(y + 2)}" x2="${_r1(cx)}" y2="${_r1(y + h - 2)}" stroke="${stroke}" stroke-width="0.8" stroke-dasharray="3 2"/>`;
  }

  // 6. Parametric Angle Arc Annotation
  if (st === "geo_angle_arc") {
    const vx = x + w * 0.22, vy = y + h * 0.78;
    const len = Math.min(w * 0.72, h * 0.76);
    const a1 = _deg2rad(p.startDeg ?? 0), a2 = _deg2rad(p.endDeg ?? -42);
    const arc = _arcPath(vx, vy, len * 0.45, a1, a2);
    const isRight = Boolean(p.rightAngle) || Math.abs(arc.deg - 90) < 1.2;
    const lbl = p.labelAngle || item.innerText || `${Math.round(arc.deg)}°`;
    let mark = `<path d="${arc.d}" fill="none" stroke="${stroke}" stroke-width="${sw}"/>`;
    if (isRight) {
      const k = 12;
      const u1x = Math.cos(a1) * k, u1y = Math.sin(a1) * k;
      const u2x = Math.cos(a2) * k, u2y = Math.sin(a2) * k;
      mark = `<polyline points="${_r1(vx + u1x)},${_r1(vy + u1y)} ${_r1(vx + u1x + u2x)},${_r1(vy + u1y + u2y)} ${_r1(vx + u2x)},${_r1(vy + u2y)}" fill="none" stroke="${stroke}" stroke-width="1.2"/>`;
    }
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + `<line x1="${_r1(vx)}" y1="${_r1(vy)}" x2="${_r1(vx + Math.cos(a1) * len)}" y2="${_r1(vy + Math.sin(a1) * len)}" stroke="${stroke}" stroke-width="${sw}"/>`
      + `<line x1="${_r1(vx)}" y1="${_r1(vy)}" x2="${_r1(vx + Math.cos(a2) * len)}" y2="${_r1(vy + Math.sin(a2) * len)}" stroke="${stroke}" stroke-width="${sw}"/>`
      + mark
      + `<text x="${_r1(vx + Math.cos(arc.mid) * (len * 0.66))}" y="${_r1(vy + Math.sin(arc.mid) * (len * 0.66) + 3)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-style="italic" fill="${tc}">${escAttr(lbl)}</text>`;
  }

  // 7. Surface Normal & Perpendicular Tick (⊥)
  if (st === "geo_normal_line") {
    const cx = x + w / 2, by = y + h * 0.8;
    const k = 10;
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + `<line x1="${_r1(x + 8)}" y1="${_r1(by)}" x2="${_r1(x + w - 8)}" y2="${_r1(by)}" stroke="${stroke}" stroke-width="${sw + 0.5}"/>`
      + `<line x1="${_r1(cx)}" y1="${_r1(by)}" x2="${_r1(cx)}" y2="${_r1(y + 12)}" stroke="${stroke}" stroke-width="${sw}" stroke-dasharray="5 3"/>`
      + _arrowHead(cx, y + 8, 0, -1, stroke, 7)
      + `<polyline points="${_r1(cx + k)},${_r1(by)} ${_r1(cx + k)},${_r1(by - k)} ${_r1(cx)},${_r1(by - k)}" fill="none" stroke="${stroke}" stroke-width="1.1"/>`
      + `<text x="${_r1(cx + 12)}" y="${_r1(y + 18)}" font-family="${ff}" font-size="${fs}" font-style="italic" font-weight="700" fill="${tc}">${escAttr(p.labelNormal || "n")}</text>`;
  }

  // 8. Engineering CAD Dimension Line
  if (st === "geo_dimension") {
    const cy = y + h * 0.52;
    const lbl = p.labelDim || item.innerText || "L = 6.0 m";
    const gapW = Math.min(w * 0.48, Math.max(36, lbl.length * fs * 0.62 + 12));
    const cx = x + w / 2;
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + `<line x1="${_r1(x + 2)}" y1="${_r1(y + 4)}" x2="${_r1(x + 2)}" y2="${_r1(y + h - 4)}" stroke="${stroke}" stroke-width="1"/>`
      + `<line x1="${_r1(x + w - 2)}" y1="${_r1(y + 4)}" x2="${_r1(x + w - 2)}" y2="${_r1(y + h - 4)}" stroke="${stroke}" stroke-width="1"/>`
      + `<line x1="${_r1(x + 4)}" y1="${_r1(cy)}" x2="${_r1(cx - gapW / 2)}" y2="${_r1(cy)}" stroke="${stroke}" stroke-width="${sw}"/>`
      + `<line x1="${_r1(cx + gapW / 2)}" y1="${_r1(cy)}" x2="${_r1(x + w - 4)}" y2="${_r1(cy)}" stroke="${stroke}" stroke-width="${sw}"/>`
      + _arrowHead(x + 2, cy, -1, 0, stroke, 7.5)
      + _arrowHead(x + w - 2, cy, 1, 0, stroke, 7.5)
      + `<text x="${_r1(cx)}" y="${_r1(cy + fs * 0.36)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-weight="600" fill="${tc}">${escAttr(lbl)}</text>`;
  }

  // 9. Optimization Constraint Boundary with Infeasible-Region Hatching
  if (st === "geo_constraint") {
    const col = item.strokeHex || "#b91c1c";
    const yL = y + h * 0.68, yM = y + h * 0.28, yR = y + h * 0.52;
    const d = `M${_r1(x + 4)},${_r1(yL)} Q${_r1(x + w * 0.45)},${_r1(yM)} ${_r1(x + w - 4)},${_r1(yR)}`;
    let hatch = "";
    for (let i = 0; i < 9; i++) {
      const t = (i + 0.5) / 9;
      const px = (1 - t) * (1 - t) * (x + 4) + 2 * (1 - t) * t * (x + w * 0.45) + t * t * (x + w - 4);
      const py = (1 - t) * (1 - t) * yL + 2 * (1 - t) * t * yM + t * t * yR;
      hatch += `<line x1="${_r1(px)}" y1="${_r1(py)}" x2="${_r1(px - 7)}" y2="${_r1(py + 12)}" stroke="${col}" stroke-width="0.9" opacity="0.55"/>`;
    }
    const lbl = p.labelConstraint || item.innerText || "g(x) ≤ 0";
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + hatch
      + `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw + 0.4}" stroke-dasharray="6 3"/>`
      + `<rect x="${_r1(x + w * 0.52)}" y="${_r1(y + 4)}" width="${_r1(Math.max(54, lbl.length * fs * 0.64 + 14))}" height="${_r1(fs + 8)}" rx="4" fill="#ffffff" stroke="${col}" stroke-width="0.9"/>`
      + `<text x="${_r1(x + w * 0.52 + Math.max(54, lbl.length * fs * 0.64 + 14) / 2)}" y="${_r1(y + fs + 5)}" text-anchor="middle" font-family="${ff}" font-size="${fs - 0.5}" font-weight="700" fill="${col}">${escAttr(lbl)}</text>`;
  }

  // 10. Multi-Point Editable Curve / Polygon Path
  if (st === "geo_editable_path") {
    const normPts = Array.isArray(p.points) && p.points.length >= 2
      ? p.points
      : [[0.04, 0.78], [0.28, 0.20], [0.56, 0.68], [0.94, 0.16]];
    const absPts = normPts.map((pt) => [x + Number(pt[0]) * w, y + Number(pt[1]) * h]);
    const smooth = p.smooth !== false;
    const closed = Boolean(p.closed);
    const d = smooth
      ? _catmullPath(absPts, closed)
      : (`M${absPts.map((pt) => `${_r1(pt[0])},${_r1(pt[1])}`).join(" L")}${closed ? " Z" : ""}`);
    const fAttr = closed && item.fillMode !== "none" ? hexRgba(fill, op) : "none";
    const dash = item.strokeDash && item.strokeDash !== "none" ? `stroke-dasharray="${item.strokeDash}"` : "";
    let endArr = "";
    if (!closed && item.endMarker === "arrow" && absPts.length >= 2) {
      const a = absPts[absPts.length - 2], b = absPts[absPts.length - 1];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      endArr = _arrowHead(b[0], b[1], (b[0] - a[0]) / L, (b[1] - a[1]) / L, stroke, 8);
    }
    return `<rect data-hit-pad="1" x="${_r1(x)}" y="${_r1(y)}" width="${_r1(w)}" height="${_r1(h)}" fill="transparent"/>`
      + `<path d="${d}" fill="${fAttr}" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" ${dash}/>${endArr}`;
  }
  return null;
}

export function renderOpticsInspectorSection(it) {
  if (!it?.isAdded || !isOpticsPrimitive(it.shapeType)) return "";
  const p = it.optParams || {};
  const st = it.shapeType;
  let controls = "";
  if (st === "opt_reflection") {
    controls = `
      <div class="slider-row"><label>镜倾角</label><input type="range" id="slOptTilt" min="-65" max="65" value="${Math.round(p.tiltDeg ?? -18)}"/><span class="val">${Math.round(p.tiltDeg ?? -18)}°</span></div>
      <div class="slider-row"><label>入射角</label><input type="range" id="slOptInc" min="-170" max="-10" value="${Math.round(p.incidentDeg ?? -132)}"/><span class="val">${Math.round(p.incidentDeg ?? -132)}°</span></div>
      <div class="slider-row"><label>光束宽</label><input type="range" id="slOptBw" min="0" max="36" value="${Math.round(p.beamWidth ?? 14)}"/><span class="val">${Math.round(p.beamWidth ?? 14)}px</span></div>`;
  } else if (st === "opt_mirror") {
    const mk = p.mirrorKind || "flat";
    controls = `
      <div class="seg">${[["flat", "平面"], ["concave", "凹面"], ["convex", "凸面"], ["heliostat", "定日镜"]].map(([k, lb]) => `<button type="button" class="${mk === k ? "active" : ""}" data-opt-mk="${k}">${lb}</button>`).join("")}</div>
      <div class="slider-row"><label>镜倾角</label><input type="range" id="slOptTilt" min="-75" max="75" value="${Math.round(p.tiltDeg ?? 0)}"/><span class="val">${Math.round(p.tiltDeg ?? 0)}°</span></div>
      <div class="slider-row"><label>曲率</label><input type="range" id="slOptCurv" min="-40" max="40" value="${Math.round(p.curvature ?? 0)}"/><span class="val">${Math.round(p.curvature ?? 0)}</span></div>`;
  } else if (st === "geo_angle_arc") {
    controls = `
      <label class="num-field"><span>标注</span><input type="text" class="in-text" id="inOptLbl" value="${escAttr(p.labelAngle || "")}" placeholder="留空自动显示角度"/></label>
      <div class="slider-row"><label>起始角</label><input type="range" id="slOptA1" min="-180" max="180" value="${Math.round(p.startDeg ?? 0)}"/><span class="val">${Math.round(p.startDeg ?? 0)}°</span></div>
      <div class="slider-row"><label>终止角</label><input type="range" id="slOptA2" min="-180" max="180" value="${Math.round(p.endDeg ?? -42)}"/><span class="val">${Math.round(p.endDeg ?? -42)}°</span></div>`;
  } else if (st === "geo_dimension") {
    controls = `<label class="num-field"><span>尺寸</span><input type="text" class="in-text" id="inOptLbl" value="${escAttr(p.labelDim || "L = 6.0 m")}"/></label>`;
  } else if (st === "geo_constraint") {
    controls = `<label class="num-field"><span>约束</span><input type="text" class="in-text" id="inOptLbl" value="${escAttr(p.labelConstraint || "g(x) ≤ 0")}"/></label>`;
  } else if (st === "geo_normal_line") {
    controls = `<label class="num-field"><span>符号</span><input type="text" class="in-text" id="inOptLbl" value="${escAttr(p.labelNormal || "n")}"/></label>`;
  } else if (st === "geo_editable_path") {
    controls = `
      <div class="row">
        <button type="button" class="btn-sm ${p.smooth !== false ? "active" : ""}" id="btnOptSmooth" style="flex:1;">平滑曲线</button>
        <button type="button" class="btn-sm ${p.closed ? "active" : ""}" id="btnOptClosed" style="flex:1;">闭合路径</button>
      </div>
      <button type="button" class="btn-sm btn-full" id="btnOptAddPt">+ 插入曲线控制点</button>`;
  } else if (st === "opt_lens") {
    const lk = p.lensKind || "convex";
    controls = `<div class="seg"><button type="button" class="${lk === "convex" ? "active" : ""}" data-opt-lk="convex">凸透镜</button><button type="button" class="${lk === "concave" ? "active" : ""}" data-opt-lk="concave">凹透镜</button></div>`;
  }
  if (!controls) return "";
  return `<div class="sec"><div class="sec-hd"><span>光学与几何参数</span><span class="sec-sub">实时精确计算</span></div>${controls}</div>`;
}

export function bindOpticsInspectorSection(body, it) {
  if (!it?.isAdded || !isOpticsPrimitive(it.shapeType)) return;
  const ensureP = () => (it.optParams || (it.optParams = {}));
  const syncV = (el, txt) => { const v = el?.parentElement?.querySelector(".val"); if (v) v.textContent = txt; };
  const lblInp = document.getElementById("inOptLbl");
  if (lblInp) {
    const keyMap = { geo_angle_arc: "labelAngle", geo_dimension: "labelDim", geo_constraint: "labelConstraint", geo_normal_line: "labelNormal" };
    const lk = keyMap[it.shapeType];
    if (lk) {
      lblInp.addEventListener("input", () => { ensureP()[lk] = lblInp.value; commitChange(true); });
      lblInp.addEventListener("change", () => commitChange(false));
    }
  }
  const bindSl = (id, key, suffix = "") => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("input", (e) => { ensureP()[key] = Number(e.target.value); syncV(e.target, `${e.target.value}${suffix}`); commitChange(true); });
    el.addEventListener("change", () => commitChange(false));
  };
  bindSl("slOptTilt", "tiltDeg", "°");
  bindSl("slOptInc", "incidentDeg", "°");
  bindSl("slOptBw", "beamWidth", "px");
  bindSl("slOptCurv", "curvature", "");
  bindSl("slOptA1", "startDeg", "°");
  bindSl("slOptA2", "endDeg", "°");
  body.querySelectorAll("[data-opt-mk]").forEach((b) => { b.onclick = () => { pushHistory(); ensureP().mirrorKind = b.dataset.optMk; commitChange(); }; });
  body.querySelectorAll("[data-opt-lk]").forEach((b) => { b.onclick = () => { pushHistory(); ensureP().lensKind = b.dataset.optLk; commitChange(); }; });
  document.getElementById("btnOptSmooth")?.addEventListener("click", () => { pushHistory(); const p = ensureP(); p.smooth = p.smooth === false; commitChange(); });
  document.getElementById("btnOptClosed")?.addEventListener("click", () => { pushHistory(); const p = ensureP(); p.closed = !p.closed; commitChange(); });
  document.getElementById("btnOptAddPt")?.addEventListener("click", () => {
    pushHistory();
    const p = ensureP();
    const pts = Array.isArray(p.points) && p.points.length >= 2 ? p.points.map((q) => [...q]) : [[0.04, 0.78], [0.28, 0.20], [0.56, 0.68], [0.94, 0.16]];
    const i = Math.floor(pts.length / 2);
    pts.splice(i, 0, [Math.round(((pts[i - 1][0] + pts[i][0]) / 2) * 100) / 100, Math.round(((pts[i - 1][1] + pts[i][1]) / 2 - 0.12) * 100) / 100]);
    p.points = pts;
    commitChange();
  });
}

export function renderEditablePathHandles(selG, item, clientToSvg, renderCanvas) {
  if (!selG || !item || item.shapeType !== "geo_editable_path") return;
  const ns = "http://www.w3.org/2000/svg";
  const p = item.optParams || (item.optParams = {});
  if (!Array.isArray(p.points) || p.points.length < 2) {
    p.points = [[0.04, 0.78], [0.28, 0.20], [0.56, 0.68], [0.94, 0.16]];
  }
  const x = Number(item.x) || 0, y = Number(item.y) || 0;
  const w = Math.max(16, Number(item.w ?? item.width ?? 160));
  const h = Math.max(16, Number(item.h ?? item.height ?? 90));
  p.points.forEach((pt, idx) => {
    const px = x + Number(pt[0]) * w, py = y + Number(pt[1]) * h;
    const dot = document.createElementNS(ns, "circle");
    dot.setAttribute("class", "conn-handle");
    dot.setAttribute("data-path-pt", String(idx));
    dot.setAttribute("cx", _r1(px));
    dot.setAttribute("cy", _r1(py));
    dot.setAttribute("r", "5");
    dot.setAttribute("fill", "#f59e0b");
    dot.setAttribute("stroke", "#ffffff");
    dot.setAttribute("stroke-width", "1.5");
    dot.style.cursor = "move";
    dot.addEventListener("pointerdown", (e) => {
      e.stopPropagation();
      let changed = false;
      APP.dragMode = "path_pt";
      const onMove = (ev) => {
        const svgPt = clientToSvg(ev.clientX, ev.clientY);
        if (!changed) { pushHistory(); changed = true; }
        const nx = Math.max(-0.5, Math.min(1.5, (svgPt.x - x) / w));
        const ny = Math.max(-0.5, Math.min(1.5, (svgPt.y - y) / h));
        p.points[idx] = [Math.round(nx * 1000) / 1000, Math.round(ny * 1000) / 1000];
        renderCanvas();
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        APP.dragMode = null;
        if (changed) commitChange();
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
    dot.addEventListener("dblclick", (e) => {
      e.stopPropagation();
      if (p.points.length <= 2) return;
      pushHistory();
      p.points.splice(idx, 1);
      commitChange();
    });
    selG.appendChild(dot);
  });
}

export function renderFullOpticsInspector(body, it, fig, { hdr, renderZRow, bindCommonHeader, bindZRow, duplicateSelected, deleteSelected }) {
  const hasFillOpt = ["opt_mirror", "opt_ray_beam", "opt_lens", "geo_editable_path"].includes(it.shapeType);
  const curStrokeHex = it.strokeHex || "#1E3A5F";
  const curSw = it.strokeWidth ?? 1.5;
  body.innerHTML = hdr
    + renderOpticsInspectorSection(it)
    + `<div class="sec">
      <div class="sec-hd"><span>线条与着色</span></div>
      ${renderQuickSwatchRow("opt_stroke", curStrokeHex)}
      ${renderColorChipHtml("btnOptStrokeCol", curStrokeHex, "主线颜色")}
      ${hasFillOpt ? renderColorChipHtml("btnOptFillCol", it.fillHex || "#3B82F6", "辅助填充色") : ""}
      <div class="slider-row"><label>线宽</label><input type="range" id="slOptSw" min="0.8" max="6" step="0.2" value="${curSw}"/><span class="val">${curSw}px</span></div>
    </div>`
    + renderGeometrySection(it, fig)
    + `<div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
      <div class="row"><button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button><button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button></div>
    </div>`;
  bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig); bindOpticsInspectorSection(body, it);
  bindQuickSwatchRow(body, "opt_stroke", (hex) => { pushHistory(); it.strokeHex = hex; it.strokeMode = "solid"; commitChange(); });
  document.getElementById("btnOptStrokeCol")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "主线颜色", hex: curStrokeHex, onApply: (hex) => { pushHistory(); it.strokeHex = hex || "#1E3A5F"; it.strokeMode = "solid"; commitChange(); },
  }));
  document.getElementById("btnOptFillCol")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "辅助填充色", hex: it.fillHex || "#3B82F6", allowNone: true,
    onApply: (hex) => { pushHistory(); it.fillMode = hex ? "solid" : "none"; if (hex) it.fillHex = hex; commitChange(); },
  }));
  const slOsw = document.getElementById("slOptSw");
  slOsw?.addEventListener("input", (e) => { it.strokeWidth = Number(e.target.value); const v = e.target.parentElement?.querySelector(".val"); if (v) v.textContent = `${it.strokeWidth}px`; commitChange(true); });
  slOsw?.addEventListener("change", () => commitChange(false));
  document.getElementById("btnDup").onclick = () => duplicateSelected(true);
  document.getElementById("btnDel").onclick = deleteSelected;
}
