/* Extended WPS Office Shapes: Circle, Donut, Semicircle, Pie Wedge, Arc, Right Triangle, Octagon,
 * Block Arrows (L/R/U/D/Quad/Bent/U-Turn/Curved), Standard Flowchart Symbols, Stars, Ribbons,
 * Cloud/Rounded Callouts & Academic Double Frame / Mini Coordinate Axis.
 */

function starPoints(cx, cy, rOut, rIn, spikes) {
  const pts = [];
  for (let i = 0; i < spikes * 2; i++) {
    const r = i % 2 === 0 ? rOut : rIn;
    const ang = -Math.PI / 2 + (i * Math.PI) / spikes;
    pts.push(`${(cx + r * Math.cos(ang)).toFixed(1)},${(cy + r * Math.sin(ang)).toFixed(1)}`);
  }
  return pts.join(" ");
}

export function renderWpsExtendedShape(shapeType, x, y, w, h, fillAttr, sCol, sw, dash) {
  const cx = x + w / 2, cy = y + h / 2;
  const r = Math.max(6, Math.min(w, h) / 2);

  // ---- Basic Geometry Additions (WPS Circles, Rings, Arcs, Polygons) ----
  if (shapeType === "circle") {
    return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r.toFixed(1)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "donut") {
    const rIn = r * 0.54;
    const d = `M${cx},${cy - r} A${r},${r} 0 1,0 ${cx},${cy + r} A${r},${r} 0 1,0 ${cx},${cy - r} Z `
      + `M${cx},${cy - rIn} A${rIn},${rIn} 0 1,1 ${cx},${cy + rIn} A${rIn},${rIn} 0 1,1 ${cx},${cy - rIn} Z`;
    return `<path d="${d}" fill="${fillAttr}" fill-rule="evenodd" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "semicircle") {
    const rx = w / 2, ry = h;
    return `<path d="M${x},${y + h} A${rx.toFixed(1)},${ry.toFixed(1)} 0 0,1 ${x + w},${y + h} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "pie_wedge") {
    const xEnd = cx + r * Math.cos(-Math.PI / 6);
    const yEnd = cy + r * Math.sin(-Math.PI / 6);
    return `<path d="M${cx.toFixed(1)},${cy.toFixed(1)} L${cx.toFixed(1)},${(cy - r).toFixed(1)} A${r.toFixed(1)},${r.toFixed(1)} 0 1,0 ${xEnd.toFixed(1)},${yEnd.toFixed(1)} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arc_line") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>`
      + `<path d="M${x + 2},${y + h - 2} A${(w - 4).toFixed(1)},${(h - 4).toFixed(1)} 0 0,1 ${x + w - 2},${y + 2}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 2)}" stroke-linecap="round" ${dash}/>`;
  }
  if (shapeType === "right_tri") {
    return `<polygon points="${x},${y} ${x + w},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "octagon") {
    const dx = w * 0.29, dy = h * 0.29;
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + dy} ${x + w},${y + h - dy} ${x + w - dx},${y + h} ${x + dx},${y + h} ${x},${y + h - dy} ${x},${y + dy}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "plus_cross") {
    const t = 0.32;
    const x1 = x + w * t, x2 = x + w * (1 - t), y1 = y + h * t, y2 = y + h * (1 - t);
    return `<polygon points="${x1},${y} ${x2},${y} ${x2},${y1} ${x + w},${y1} ${x + w},${y2} ${x2},${y2} ${x2},${y + h} ${x1},${y + h} ${x1},${y2} ${x},${y2} ${x},${y1} ${x1},${y1}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }

  // ---- WPS Block Arrows (L/R/U/D, Quad, Bent, U-Turn, Curved) ----
  if (shapeType === "arrow_right") {
    const hd = Math.min(w * 0.38, h * 0.65), sh = h * 0.26;
    return `<polygon points="${x},${y + sh} ${x + w - hd},${y + sh} ${x + w - hd},${y} ${x + w},${cy} ${x + w - hd},${y + h} ${x + w - hd},${y + h - sh} ${x},${y + h - sh}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arrow_left") {
    const hd = Math.min(w * 0.38, h * 0.65), sh = h * 0.26;
    return `<polygon points="${x + w},${y + sh} ${x + hd},${y + sh} ${x + hd},${y} ${x},${cy} ${x + hd},${y + h} ${x + hd},${y + h - sh} ${x + w},${y + h - sh}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arrow_up") {
    const hd = Math.min(h * 0.38, w * 0.65), sh = w * 0.26;
    return `<polygon points="${cx},${y} ${x + w},${y + hd} ${x + w - sh},${y + hd} ${x + w - sh},${y + h} ${x + sh},${y + h} ${x + sh},${y + hd} ${x},${y + hd}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arrow_down") {
    const hd = Math.min(h * 0.38, w * 0.65), sh = w * 0.26;
    return `<polygon points="${x + sh},${y} ${x + w - sh},${y} ${x + w - sh},${y + h - hd} ${x + w},${y + h - hd} ${cx},${y + h} ${x},${y + h - hd} ${x + sh},${y + h - hd}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arrow_quad") {
    const hw = w * 0.22, hh = h * 0.22, sw2 = w * 0.11, sh2 = h * 0.11;
    const pts = [
      [cx, y], [cx + hw, y + hh], [cx + sw2, y + hh], [cx + sw2, cy - sh2],
      [x + w - hw, cy - sh2], [x + w - hw, cy - hh], [x + w, cy], [x + w - hw, cy + hh],
      [x + w - hw, cy + sh2], [cx + sw2, cy + sh2], [cx + sw2, y + h - hh], [cx + hw, y + h - hh],
      [cx, y + h], [cx - hw, y + h - hh], [cx - sw2, y + h - hh], [cx - sw2, cy + sh2],
      [x + hw, cy + sh2], [x + hw, cy + hh], [x, cy], [x + hw, cy - hh],
      [x + hw, cy - sh2], [cx - sw2, cy - sh2], [cx - sw2, y + hh], [cx - hw, y + hh],
    ].map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
    return `<polygon points="${pts}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "arrow_bent") {
    const t = Math.min(w, h) * 0.24, hd = t * 1.4;
    const d = `M${x},${y + h} V${y + hd * 0.5} H${x + w - hd} V${y} L${x + w},${y + hd * 0.5 + t * 0.5} L${x + w - hd},${y + hd + t} V${y + hd * 0.5 + t} H${x + t} V${y + h} Z`;
    return `<path d="${d}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-linejoin="round" ${dash}/>`;
  }
  if (shapeType === "arrow_uturn") {
    const t = Math.min(w, h) * 0.22, rOut = w * 0.42;
    const d = `M${x + t * 0.5},${y + h} V${y + rOut} A${rOut},${rOut} 0 0,1 ${x + w - t},${y + rOut} V${y + h * 0.62} H${x + w} L${x + w - t * 1.35},${y + h} L${x + w - t * 2.7},${y + h * 0.62} H${x + w - t * 1.8} V${y + rOut} A${Math.max(4, rOut - t)},${Math.max(4, rOut - t)} 0 0,0 ${x + t * 1.5},${y + rOut} V${y + h} Z`;
    return `<path d="${d}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-linejoin="round" ${dash}/>`;
  }
  if (shapeType === "arrow_curved") {
    const d = `M${x + w * 0.08},${y + h * 0.86} Q${x + w * 0.16},${y + h * 0.14} ${x + w * 0.72},${y + h * 0.24} L${x + w * 0.72},${y + h * 0.06} L${x + w * 0.96},${y + h * 0.34} L${x + w * 0.70},${y + h * 0.56} L${x + w * 0.70},${y + h * 0.40} Q${x + w * 0.34},${y + h * 0.34} ${x + w * 0.24},${y + h * 0.88} Z`;
    return `<path d="${d}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-linejoin="round" ${dash}/>`;
  }

  // ---- WPS Flowchart Additions ----
  if (shapeType === "flow_term") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(w, h) / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "flow_delay") {
    const r2 = Math.min(w * 0.45, h / 2);
    return `<path d="M${x},${y} H${x + w - r2} A${r2},${h / 2} 0 0,1 ${x + w - r2},${y + h} H${x} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "flow_storage") {
    const lx = x + w * 0.16, ty = y + h * 0.2;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`
      + `<line x1="${lx}" y1="${y}" x2="${lx}" y2="${y + h}" stroke="${sCol}" stroke-width="${sw * 0.85}"/>`
      + `<line x1="${x}" y1="${ty}" x2="${x + w}" y2="${ty}" stroke="${sCol}" stroke-width="${sw * 0.85}"/>`;
  }
  if (shapeType === "flow_multidoc") {
    const off = 5, bw = w - off * 2, bh = h - off * 2;
    const wave = (ox, oy) => `M${ox},${oy} H${ox + bw} V${oy + bh * 0.84} Q${ox + bw * 0.75},${oy + bh * 0.72} ${ox + bw * 0.5},${oy + bh * 0.88} Q${ox + bw * 0.25},${oy + bh * 1.04} ${ox},${oy + bh * 0.9} Z`;
    return `<path d="${wave(x + off * 2, y)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw * 0.8}" ${dash}/>`
      + `<path d="${wave(x + off, y + off)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw * 0.85}" ${dash}/>`
      + `<path d="${wave(x, y + off * 2)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }

  // ---- WPS Stars, Ribbons & Callouts ----
  if (shapeType === "star4") return `<polygon points="${starPoints(cx, cy, r, r * 0.38, 4)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "star5") return `<polygon points="${starPoints(cx, cy, r, r * 0.42, 5)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "star6") return `<polygon points="${starPoints(cx, cy, r, r * 0.52, 6)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "burst8") return `<polygon points="${starPoints(cx, cy, r, r * 0.62, 10)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "ribbon_wave") {
    const fl = Math.min(18, w * 0.14);
    return `<polygon points="${x},${y + h * 0.14} ${x + fl},${y + h * 0.14} ${x + fl},${y} ${x + w - fl},${y} ${x + w - fl},${y + h * 0.14} ${x + w},${y + h * 0.14} ${x + w - fl * 0.6},${cy} ${x + w},${y + h} ${x + w - fl},${y + h} ${x + w - fl},${y + h * 0.86} ${x + fl},${y + h * 0.86} ${x + fl},${y + h} ${x},${y + h} ${x + fl * 0.6},${cy}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-linejoin="round" ${dash}/>`;
  }
  if (shapeType === "callout_round") {
    const bh = h * 0.76, rr = Math.min(14, bh * 0.35);
    return `<path d="M${x + rr},${y} H${x + w - rr} A${rr},${rr} 0 0,1 ${x + w},${y + rr} V${y + bh - rr} A${rr},${rr} 0 0,1 ${x + w - rr},${y + bh} H${x + w * 0.38} L${x + w * 0.18},${y + h} L${x + w * 0.24},${y + bh} H${x + rr} A${rr},${rr} 0 0,1 ${x},${y + bh - rr} V${y + rr} A${rr},${rr} 0 0,1 ${x + rr},${y} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "callout_cloud") {
    const d = `M${x + w * 0.24},${y + h * 0.72} H${x + w * 0.76} A${w * 0.16},${h * 0.18} 0 0,0 ${x + w * 0.82},${y + h * 0.38} A${w * 0.2},${h * 0.24} 0 0,0 ${x + w * 0.44},${y + h * 0.18} A${w * 0.2},${h * 0.22} 0 0,0 ${x + w * 0.16},${y + h * 0.42} A${w * 0.14},${h * 0.16} 0 0,0 ${x + w * 0.24},${y + h * 0.72} Z`;
    return `<path d="${d}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`
      + `<circle cx="${(x + w * 0.26).toFixed(1)}" cy="${(y + h * 0.84).toFixed(1)}" r="${Math.max(3, r * 0.11).toFixed(1)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw * 0.85}"/>`
      + `<circle cx="${(x + w * 0.16).toFixed(1)}" cy="${(y + h * 0.94).toFixed(1)}" r="${Math.max(2, r * 0.07).toFixed(1)}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw * 0.85}"/>`;
  }

  // ---- Academic Layout Frames & Mini Coordinate Axis ----
  if (shapeType === "double_frame") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`
      + `<rect x="${x + 5}" y="${y + 5}" width="${Math.max(4, w - 10)}" height="${Math.max(4, h - 10)}" rx="5" fill="none" stroke="${sCol}" stroke-width="${Math.max(0.8, sw * 0.6)}" stroke-dasharray="4 3"/>`;
  }
  if (shapeType === "divider_frame") {
    const splitX = x + w * 0.5;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`
      + `<line x1="${splitX.toFixed(1)}" y1="${y + 6}" x2="${splitX.toFixed(1)}" y2="${y + h - 6}" stroke="${sCol}" stroke-width="${Math.max(0.9, sw * 0.75)}" stroke-dasharray="4 3"/>`;
  }
  if (shapeType === "axis_xy") {
    const ox = x + 16, oy = y + h - 16;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>`
      + `<line x1="${ox}" y1="${oy}" x2="${x + w - 6}" y2="${oy}" stroke="${sCol}" stroke-width="${Math.max(sw, 1.6)}"/>`
      + `<polygon points="${x + w - 2},${oy} ${x + w - 10},${oy - 4} ${x + w - 10},${oy + 4}" fill="${sCol}"/>`
      + `<line x1="${ox}" y1="${oy}" x2="${ox}" y2="${y + 6}" stroke="${sCol}" stroke-width="${Math.max(sw, 1.6)}"/>`
      + `<polygon points="${ox},${y + 2} ${ox - 4},${y + 10} ${ox + 4},${y + 10}" fill="${sCol}"/>`;
  }

  return "";
}
