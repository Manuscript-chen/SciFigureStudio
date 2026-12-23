/* 130+ Categorized Vector Shapes + 6 SmartArt Generators (Parametric Pure-SVG Engine) */

import { APP, commitChange, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

function regPoly(n, x, y, w, h, rotDeg = -90) {
  const cx = x + w / 2, cy = y + h / 2, rx = w / 2, ry = h / 2;
  const pts = [];
  for (let i = 0; i < n; i++) {
    const a = ((rotDeg + (360 * i) / n) * Math.PI) / 180;
    pts.push(`${(cx + rx * Math.cos(a)).toFixed(1)},${(cy + ry * Math.sin(a)).toFixed(1)}`);
  }
  return pts.join(" ");
}

function starPoly(n, x, y, w, h, innerRatio = 0.45) {
  const cx = x + w / 2, cy = y + h / 2, rx = w / 2, ry = h / 2;
  const pts = [];
  for (let i = 0; i < n * 2; i++) {
    const r = i % 2 === 0 ? 1 : innerRatio;
    const a = ((-90 + (180 * i) / n) * Math.PI) / 180;
    pts.push(`${(cx + rx * r * Math.cos(a)).toFixed(1)},${(cy + ry * r * Math.sin(a)).toFixed(1)}`);
  }
  return pts.join(" ");
}

function rectCornerPath(x, y, w, h, tl, tr, br, bl) {
  const f = (v) => Math.min(w * 0.35, h * 0.35, v);
  const c = (t, r) => (t === "s" ? `L` : (t === "r" ? `Q` : ""));
  let d = `M${x + (tl ? f(tl.v) : 0)},${y}`;
  d += tr ? (tr.t === "s" ? ` L${x + w - f(tr.v)},${y} L${x + w},${y + f(tr.v)}` : ` L${x + w - f(tr.v)},${y} Q${x + w},${y} ${x + w},${y + f(tr.v)}`) : ` L${x + w},${y}`;
  d += br ? (br.t === "s" ? ` L${x + w},${y + h - f(br.v)} L${x + w - f(br.v)},${y + h}` : ` L${x + w},${y + h - f(br.v)} Q${x + w},${y + h} ${x + w - f(br.v)},${y + h}`) : ` L${x + w},${y + h}`;
  d += bl ? (bl.t === "s" ? ` L${x + f(bl.v)},${y + h} L${x},${y + h - f(bl.v)}` : ` L${x + f(bl.v)},${y + h} Q${x},${y + h} ${x},${y + h - f(bl.v)}`) : ` L${x},${y + h}`;
  d += tl ? (tl.t === "s" ? ` L${x},${y + f(tl.v)} Z` : ` L${x},${y + f(tl.v)} Q${x},${y} ${x + f(tl.v)},${y} Z`) : ` Z`;
  void c;
  return d;
}

export function renderExtendedShape(id, x, y, w, h, fill, stroke, sw, dash, rx) {
  const cx = x + w / 2, cy = y + h / 2, r = Math.min(w, h) / 2, k = Math.min(w, h) * 0.24;
  const st = `fill="${fill}" stroke="${stroke}" stroke-width="${sw}" ${dash}`;
  const ln = `fill="none" stroke="${stroke}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round" stroke-linejoin="round" ${dash}`;

  // Rectangle variants (9)
  if (id === "rect_snip1") return `<path d="${rectCornerPath(x, y, w, h, null, { t: "s", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_snip2") return `<path d="${rectCornerPath(x, y, w, h, { t: "s", v: k }, { t: "s", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_snip_diag") return `<path d="${rectCornerPath(x, y, w, h, { t: "s", v: k }, null, { t: "s", v: k }, null)}" ${st}/>`;
  if (id === "rect_rnd1") return `<path d="${rectCornerPath(x, y, w, h, null, { t: "r", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_rnd2") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, { t: "r", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_rnd_diag") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, null, { t: "r", v: k }, null)}" ${st}/>`;
  if (id === "rect_mix") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, { t: "s", v: k }, null, null)}" ${st}/>`;

  // Regular polygons (7, 10, 12)
  if (id === "heptagon") return `<polygon points="${regPoly(7, x, y, w, h)}" ${st}/>`;
  if (id === "decagon") return `<polygon points="${regPoly(10, x, y, w, h)}" ${st}/>`;
  if (id === "dodecagon") return `<polygon points="${regPoly(12, x, y, w, h)}" ${st}/>`;

  // Basic shapes extras
  if (id === "plaque") return `<path d="M${x + k},${y} H${x + w - k} A${k},${k} 0 0,0 ${x + w},${y + k} V${y + h - k} A${k},${k} 0 0,0 ${x + w - k},${y + h} H${x + k} A${k},${k} 0 0,0 ${x},${y + h - k} V${y + k} A${k},${k} 0 0,0 ${x + k},${y} Z" ${st}/>`;
  if (id === "no_symbol") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><circle cx="${cx}" cy="${cy}" r="${(r * 0.68).toFixed(1)}" fill="#ffffff" stroke="${stroke}" stroke-width="${sw}"/><line x1="${(cx - r * 0.48).toFixed(1)}" y1="${(cy - r * 0.48).toFixed(1)}" x2="${(cx + r * 0.48).toFixed(1)}" y2="${(cy + r * 0.48).toFixed(1)}" stroke="${stroke}" stroke-width="${Math.max(sw * 1.4, 2.2)}"/>`;
  if (id === "arch_arc") return `<path d="M${x},${y + h} A${w / 2},${h} 0 0,1 ${x + w},${y + h} H${x + w * 0.78} A${w * 0.28},${h * 0.56} 0 0,0 ${x + w * 0.22},${y + h} Z" ${st}/>`;
  if (id === "heart") return `<path d="M${cx},${y + h * 0.88} C${x + w * 0.05},${y + h * 0.58} ${x},${y + h * 0.16} ${x + w * 0.28},${y + h * 0.14} C${x + w * 0.42},${y + h * 0.14} ${cx},${y + h * 0.28} ${cx},${y + h * 0.34} C${cx},${y + h * 0.28} ${x + w * 0.58},${y + h * 0.14} ${x + w * 0.72},${y + h * 0.14} C${x + w},${y + h * 0.16} ${x + w * 0.95},${y + h * 0.58} ${cx},${y + h * 0.88} Z" ${st}/>`;
  if (id === "lightning") return `<polygon points="${x + w * 0.42},${y} ${x + w * 0.88},${y} ${x + w * 0.54},${y + h * 0.42} ${x + w * 0.82},${y + h * 0.42} ${x + w * 0.22},${y + h} ${x + w * 0.44},${y + h * 0.54} ${x + w * 0.16},${y + h * 0.54}" ${st}/>`;
  if (id === "frame_box") return `<path fill-rule="evenodd" d="M${x},${y} H${x + w} V${y + h} H${x} Z M${x + k * 0.7},${y + k * 0.7} V${y + h - k * 0.7} H${x + w - k * 0.7} V${y + k * 0.7} Z" ${st}/>`;
  if (id === "l_shape") return `<polygon points="${x},${y} ${x + w * 0.32},${y} ${x + w * 0.32},${y + h * 0.68} ${x + w},${y + h * 0.68} ${x + w},${y + h} ${x},${y + h}" ${st}/>`;
  if (id === "half_frame") return `<polygon points="${x},${y} ${x + w},${y} ${x + w * 0.8},${y + h * 0.24} ${x + w * 0.24},${y + h * 0.24} ${x + w * 0.24},${y + h * 0.8} ${x},${y + h}" ${st}/>`;
  if (id === "bevel_box") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" ${st}/><rect x="${x + k * 0.55}" y="${y + k * 0.55}" width="${Math.max(4, w - k * 1.1)}" height="${Math.max(4, h - k * 1.1)}" fill="none" stroke="${stroke}" stroke-width="${sw * 0.8}"/><path d="M${x},${y} L${x + k * 0.55},${y + k * 0.55} M${x + w},${y} L${x + w - k * 0.55},${y + k * 0.55} M${x},${y + h} L${x + k * 0.55},${y + h - k * 0.55} M${x + w},${y + h} L${x + w - k * 0.55},${y + h - k * 0.55}" stroke="${stroke}" stroke-width="${sw * 0.7}"/>`;
  if (id === "brack_round") return `<path d="M${x + w * 0.28},${y + 2} Q${x + 2},${cy} ${x + w * 0.28},${y + h - 2} M${x + w * 0.72},${y + 2} Q${x + w - 2},${cy} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brack_curly") return `<path d="M${x + w * 0.28},${y + 2} Q${x + w * 0.14},${y + 2} ${x + w * 0.14},${y + h * 0.34} Q${x + w * 0.14},${cy} ${x + 2},${cy} Q${x + w * 0.14},${cy} ${x + w * 0.14},${y + h * 0.66} Q${x + w * 0.14},${y + h - 2} ${x + w * 0.28},${y + h - 2} M${x + w * 0.72},${y + 2} Q${x + w * 0.86},${y + 2} ${x + w * 0.86},${y + h * 0.34} Q${x + w * 0.86},${cy} ${x + w - 2},${cy} Q${x + w * 0.86},${cy} ${x + w * 0.86},${y + h * 0.66} Q${x + w * 0.86},${y + h - 2} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brack_sq") return `<path d="M${x + w * 0.26},${y + 2} H${x + 3} V${y + h - 2} H${x + w * 0.26} M${x + w * 0.74},${y + 2} H${x + w - 3} V${y + h - 2} H${x + w * 0.74}" ${ln}/>`;
  if (id === "brace_left") return `<path d="M${x + w * 0.72},${y + 2} Q${x + w * 0.44},${y + 2} ${x + w * 0.44},${y + h * 0.34} Q${x + w * 0.44},${cy} ${x + w * 0.18},${cy} Q${x + w * 0.44},${cy} ${x + w * 0.44},${y + h * 0.66} Q${x + w * 0.44},${y + h - 2} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brace_right") return `<path d="M${x + w * 0.28},${y + 2} Q${x + w * 0.56},${y + 2} ${x + w * 0.56},${y + h * 0.34} Q${x + w * 0.56},${cy} ${x + w * 0.82},${cy} Q${x + w * 0.56},${cy} ${x + w * 0.56},${y + h * 0.66} Q${x + w * 0.56},${y + h - 2} ${x + w * 0.28},${y + h - 2}" ${ln}/>`;

  // Extra Block Arrows
  if (id === "arrow_vbi") return `<polygon points="${cx},${y} ${x + w * 0.78},${y + h * 0.26} ${x + w * 0.62},${y + h * 0.26} ${x + w * 0.62},${y + h * 0.74} ${x + w * 0.78},${y + h * 0.74} ${cx},${y + h} ${x + w * 0.22},${y + h * 0.74} ${x + w * 0.38},${y + h * 0.74} ${x + w * 0.38},${y + h * 0.26} ${x + w * 0.22},${y + h * 0.26}" ${st}/>`;
  if (id === "arrow_tri") return `<polygon points="${cx},${y} ${x + w * 0.68},${y + h * 0.28} ${x + w * 0.58},${y + h * 0.28} ${x + w * 0.58},${y + h * 0.54} ${x + w * 0.76},${y + h * 0.54} ${x + w * 0.76},${y + h * 0.42} ${x + w},${y + h * 0.66} ${x + w * 0.76},${y + h * 0.9} ${x + w * 0.76},${y + h * 0.78} ${x + w * 0.24},${y + h * 0.78} ${x + w * 0.24},${y + h * 0.9} ${x},${y + h * 0.66} ${x + w * 0.24},${y + h * 0.42} ${x + w * 0.24},${y + h * 0.54} ${x + w * 0.42},${y + h * 0.54} ${x + w * 0.42},${y + h * 0.28} ${x + w * 0.32},${y + h * 0.28}" ${st}/>`;
  if (id === "arrow_bent_l") return `<path d="M${x + w * 0.8},${y + h} V${y + h * 0.34} H${x + w * 0.3} V${y + h * 0.14} L${x},${y + h * 0.46} L${x + w * 0.3},${y + h * 0.78} V${y + h * 0.58} H${x + w * 0.62} V${y + h} Z" ${st}/>`;
  if (id === "arrow_notched") return `<polygon points="${x},${y + h * 0.26} ${x + w * 0.64},${y + h * 0.26} ${x + w * 0.64},${y + h * 0.08} ${x + w},${cy} ${x + w * 0.64},${y + h * 0.92} ${x + w * 0.64},${y + h * 0.74} ${x},${y + h * 0.74} ${x + w * 0.16},${cy}" ${st}/>`;
  if (id === "arrow_striped") return `<rect x="${x}" y="${y + h * 0.28}" width="${w * 0.07}" height="${h * 0.44}" ${st}/><rect x="${x + w * 0.12}" y="${y + h * 0.28}" width="${w * 0.1}" height="${h * 0.44}" ${st}/><polygon points="${x + w * 0.28},${y + h * 0.28} ${x + w * 0.66},${y + h * 0.28} ${x + w * 0.66},${y + h * 0.08} ${x + w},${cy} ${x + w * 0.66},${y + h * 0.92} ${x + w * 0.66},${y + h * 0.72} ${x + w * 0.28},${y + h * 0.72}" ${st}/>`;
  if (id === "arrow_callout_r") return `<path d="M${x},${y} H${x + w * 0.66} V${y + h * 0.36} H${x + w * 0.82} V${y + h * 0.22} L${x + w},${cy} L${x + w * 0.82},${y + h * 0.78} V${y + h * 0.64} H${x + w * 0.66} V${y + h} H${x} Z" ${st}/>`;
  if (id === "arrow_callout_lr") return `<path d="M${x + w * 0.18},${y + h * 0.36} H${x + w * 0.28} V${y} H${x + w * 0.72} V${y + h * 0.36} H${x + w * 0.82} V${y + h * 0.22} L${x + w},${cy} L${x + w * 0.82},${y + h * 0.78} V${y + h * 0.64} H${x + w * 0.72} V${y + h} H${x + w * 0.28} V${y + h * 0.64} H${x + w * 0.18} V${y + h * 0.78} L${x},${cy} L${x + w * 0.18},${y + h * 0.22} Z" ${st}/>`;
  if (id === "arrow_curved_l") return `<path d="M${x + w * 0.84},${y + h * 0.92} Q${x + w * 0.76},${y + h * 0.2} ${x + w * 0.3},${y + h * 0.34} L${x + w * 0.3},${y + h * 0.12} L${x + w * 0.04},${y + h * 0.44} L${x + w * 0.32},${y + h * 0.72} L${x + w * 0.32},${y + h * 0.52} Q${x + w * 0.62},${y + h * 0.42} ${x + w * 0.68},${y + h * 0.92} Z" ${st}/>`;
  if (id === "cycle_bi") return `<path d="M${x + w * 0.22},${cy - h * 0.1} A${w * 0.34},${h * 0.34} 0 0,1 ${x + w * 0.78},${cy - h * 0.1}" ${ln}/><polygon points="${x + w * 0.82},${cy - h * 0.04} ${x + w * 0.84},${cy - h * 0.26} ${x + w * 0.66},${cy - h * 0.18}" fill="${stroke}"/><path d="M${x + w * 0.78},${cy + h * 0.1} A${w * 0.34},${h * 0.34} 0 0,1 ${x + w * 0.22},${cy + h * 0.1}" ${ln}/><polygon points="${x + w * 0.18},${cy + h * 0.04} ${x + w * 0.16},${cy + h * 0.26} ${x + w * 0.34},${cy + h * 0.18}" fill="${stroke}"/>`;

  // Math Operator Block Shapes (6 — User Screenshot #1)
  if (id === "math_plus") return `<polygon points="${x + w * 0.36},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.36} ${x + w * 0.36},${y + h * 0.36}" ${st}/>`;
  if (id === "math_minus") return `<rect x="${x + w * 0.12}" y="${y + h * 0.36}" width="${w * 0.76}" height="${h * 0.28}" rx="2" ${st}/>`;
  if (id === "math_mul") return `<g transform="rotate(45 ${cx} ${cy})"><polygon points="${x + w * 0.36},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.36} ${x + w * 0.36},${y + h * 0.36}" ${st}/></g>`;
  if (id === "math_div") return `<rect x="${x + w * 0.12}" y="${y + h * 0.38}" width="${w * 0.76}" height="${h * 0.24}" rx="2" ${st}/><circle cx="${cx}" cy="${y + h * 0.18}" r="${r * 0.2}" ${st}/><circle cx="${cx}" cy="${y + h * 0.82}" r="${r * 0.2}" ${st}/>`;
  if (id === "math_eq") return `<rect x="${x + w * 0.12}" y="${y + h * 0.22}" width="${w * 0.76}" height="${h * 0.2}" rx="2" ${st}/><rect x="${x + w * 0.12}" y="${y + h * 0.58}" width="${w * 0.76}" height="${h * 0.2}" rx="2" ${st}/>`;
  if (id === "math_neq") return `<rect x="${x + w * 0.12}" y="${y + h * 0.24}" width="${w * 0.76}" height="${h * 0.18}" rx="2" ${st}/><rect x="${x + w * 0.12}" y="${y + h * 0.58}" width="${w * 0.76}" height="${h * 0.18}" rx="2" ${st}/><polygon points="${x + w * 0.62},${y + h * 0.08} ${x + w * 0.76},${y + h * 0.08} ${x + w * 0.38},${y + h * 0.92} ${x + w * 0.24},${y + h * 0.92}" ${st}/>`;

  // Extra Flowchart Symbols (User Screenshot #1)
  if (id === "flow_prep") return `<polygon points="${x + w * 0.18},${y} ${x + w * 0.82},${y} ${x + w},${cy} ${x + w * 0.82},${y + h} ${x + w * 0.18},${y + h} ${x},${cy}" ${st}/>`;
  if (id === "flow_manual_in") return `<polygon points="${x},${y + h * 0.24} ${x + w},${y} ${x + w},${y + h} ${x},${y + h}" ${st}/>`;
  if (id === "flow_manual_op") return `<polygon points="${x},${y} ${x + w},${y} ${x + w * 0.82},${y + h} ${x + w * 0.18},${y + h}" ${st}/>`;
  if (id === "flow_offpage") return `<polygon points="${x},${y} ${x + w},${y} ${x + w},${y + h * 0.68} ${cx},${y + h} ${x},${y + h * 0.68}" ${st}/>`;
  if (id === "flow_sum") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><line x1="${(cx - r * 0.7).toFixed(1)}" y1="${(cy - r * 0.7).toFixed(1)}" x2="${(cx + r * 0.7).toFixed(1)}" y2="${(cy + r * 0.7).toFixed(1)}" stroke="${stroke}" stroke-width="${sw}"/><line x1="${(cx + r * 0.7).toFixed(1)}" y1="${(cy - r * 0.7).toFixed(1)}" x2="${(cx - r * 0.7).toFixed(1)}" y2="${(cy + r * 0.7).toFixed(1)}" stroke="${stroke}" stroke-width="${sw}"/>`;
  if (id === "flow_or") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="${stroke}" stroke-width="${sw}"/><line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="${stroke}" stroke-width="${sw}"/>`;
  if (id === "flow_sort") return `<polygon points="${cx},${y} ${x + w},${cy} ${x},${cy}" ${st}/><polygon points="${x},${cy} ${x + w},${cy} ${cx},${y + h}" ${st}/>`;
  if (id === "flow_collate") return `<polygon points="${x},${y} ${x + w},${y} ${cx},${cy}" ${st}/><polygon points="${cx},${cy} ${x + w},${y + h} ${x},${y + h}" ${st}/>`;
  if (id === "flow_merge") return `<polygon points="${x},${y} ${x + w},${y} ${cx},${y + h}" ${st}/>`;
  if (id === "flow_display") return `<path d="M${x + w * 0.22},${y} H${x + w * 0.76} Q${x + w},${cy} ${x + w * 0.76},${y + h} H${x + w * 0.22} L${x},${cy} Z" ${st}/>`;

  // Stars & Banners (User Screenshot #1)
  if (id === "star7") return `<polygon points="${starPoly(7, x, y, w, h, 0.5)}" ${st}/>`;
  if (id === "star8") return `<polygon points="${starPoly(8, x, y, w, h, 0.54)}" ${st}/>`;
  if (id === "star10") return `<polygon points="${starPoly(10, x, y, w, h, 0.58)}" ${st}/>`;
  if (id === "star12") return `<polygon points="${starPoly(12, x, y, w, h, 0.62)}" ${st}/>`;
  if (id === "star16") return `<polygon points="${starPoly(16, x, y, w, h, 0.68)}" ${st}/>`;
  if (id === "scroll_v") return `<path d="M${x + w * 0.16},${y + h * 0.1} H${x + w * 0.88} A${w * 0.1},${h * 0.1} 0 0,1 ${x + w * 0.88},${y + h * 0.26} H${x + w * 0.8} V${y + h * 0.86} A${w * 0.1},${h * 0.12} 0 0,1 ${x + w * 0.7},${y + h} H${x + w * 0.12} A${w * 0.1},${h * 0.1} 0 0,1 ${x + w * 0.12},${y + h * 0.84} H${x + w * 0.2} V${y + h * 0.22} A${w * 0.1},${h * 0.12} 0 0,1 ${x + w * 0.16},${y + h * 0.1} Z" ${st}/>`;
  if (id === "flag_wave") return `<path d="M${x},${y + h * 0.18} Q${x + w * 0.25},${y} ${cx},${y + h * 0.18} T${x + w},${y + h * 0.18} V${y + h * 0.82} Q${x + w * 0.75},${y + h} ${cx},${y + h * 0.82} T${x},${y + h * 0.82} Z" ${st}/>`;

  // Extra Callouts with Leader Lines
  if (id === "callout_line_l") return `<rect x="${x + w * 0.26}" y="${y}" width="${w * 0.74}" height="${h * 0.76}" rx="${rx || 4}" ${st}/><path d="M${x + w * 0.26},${y + h * 0.4} L${x + w * 0.12},${y + h * 0.4} L${x},${y + h}" ${ln}/>`;
  if (id === "callout_line_r") return `<rect x="${x}" y="${y}" width="${w * 0.74}" height="${h * 0.76}" rx="${rx || 4}" ${st}/><path d="M${x + w * 0.74},${y + h * 0.4} L${x + w * 0.88},${y + h * 0.4} L${x + w},${y + h}" ${ln}/>`;
  if (id === "callout_accent") return `<rect x="${x + w * 0.22}" y="${y}" width="${w * 0.78}" height="${h * 0.78}" rx="2" ${st}/><line x1="${x + w * 0.22}" y1="${y}" x2="${x + w * 0.22}" y2="${y + h * 0.78}" stroke="${stroke}" stroke-width="${Math.max(sw * 2, 3)}"/><path d="M${x + w * 0.22},${y + h * 0.45} L${x},${y + h}" ${ln}/>`;

  return null;
}

function miniIcon(shapeId, extra = false) {
  const s = renderExtendedShape(shapeId, 5, 3, 22, 16, "#eef4ff", "#2563eb", 1.3, "", 3);
  if (s) return `<svg viewBox="0 0 32 22">${s}</svg>`;
  return extra ? `<svg viewBox="0 0 32 22"><rect x="5" y="4" width="22" height="14" rx="2" fill="#eef4ff" stroke="#2563eb" stroke-width="1.3"/></svg>` : "";
}

/* Scrollable Categorized Shape Gallery (130+ shapes matching user screenshot #1) */
export const FULL_SHAPE_SECTIONS = [
  {
    id: "lines", name: "线条与连线", kind: "connector",
    items: [
      { id: "straight_plain", name: "直线", conn: "straight", endM: "none", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="17" x2="27" y2="5" stroke="#2563eb" stroke-width="1.7"/></svg>` },
      { id: "straight", name: "单向箭头", conn: "straight", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="17" x2="25" y2="6" stroke="#2563eb" stroke-width="1.7"/><polygon points="27,5 21,5 24,10" fill="#2563eb"/></svg>` },
      { id: "bi_arrow", name: "双向箭头", conn: "bi_arrow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="7" y1="16" x2="25" y2="6" stroke="#2563eb" stroke-width="1.7"/><polygon points="27,5 21,5 24,10" fill="#2563eb"/><polygon points="5,17 11,17 8,12" fill="#2563eb"/></svg>` },
      { id: "elbow_plain", name: "折线", conn: "elbow", endM: "none", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V5 H27" fill="none" stroke="#2563eb" stroke-width="1.7"/></svg>` },
      { id: "elbow", name: "折线箭头", conn: "elbow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V6 H25" fill="none" stroke="#2563eb" stroke-width="1.7"/><polygon points="28,6 23,3 23,9" fill="#2563eb"/></svg>` },
      { id: "elbow_bi", name: "折线双箭", conn: "elbow", endM: "arrow", startM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M7,16 H16 V6 H25" fill="none" stroke="#2563eb" stroke-width="1.7"/><polygon points="28,6 23,3 23,9" fill="#2563eb"/><polygon points="4,16 9,13 9,19" fill="#2563eb"/></svg>` },
      { id: "curved_plain", name: "曲线", conn: "curved", endM: "none", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 Q16,2 27,15" fill="none" stroke="#2563eb" stroke-width="1.7"/></svg>` },
      { id: "curved", name: "曲线箭头", conn: "curved", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 Q15,3 26,12" fill="none" stroke="#2563eb" stroke-width="1.7"/><polygon points="28,14 23,9 22,15" fill="#2563eb"/></svg>` },
      { id: "curved_bi", name: "曲线双箭", conn: "curved", endM: "arrow", startM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M7,16 Q16,3 25,13" fill="none" stroke="#2563eb" stroke-width="1.7"/><polygon points="27,15 22,10 21,16" fill="#2563eb"/><polygon points="4,17 9,16 7,11" fill="#2563eb"/></svg>` },
      { id: "dashed_arrow", name: "虚线箭头", conn: "dashed_arrow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="4" y1="11" x2="25" y2="11" stroke="#2563eb" stroke-width="1.7" stroke-dasharray="4 2.5"/><polygon points="28,11 23,8 23,14" fill="#2563eb"/></svg>` },
      { id: "elbow_dash", name: "虚线折箭", conn: "elbow", endM: "arrow", dash: "5,3", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V6 H25" fill="none" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="3.5 2"/><polygon points="28,6 23,3 23,9" fill="#2563eb"/></svg>` },
      { id: "tbar_line", name: "阻断连线", conn: "straight", endM: "tbar", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="11" x2="25" y2="11" stroke="#2563eb" stroke-width="1.7"/><line x1="25" y1="6" x2="25" y2="16" stroke="#2563eb" stroke-width="2"/></svg>` },
    ],
  },
  {
    id: "rects", name: "矩形变体", kind: "shape",
    items: [
      { id: "rect", name: "矩形" }, { id: "roundrect", name: "圆角矩形" },
      { id: "rect_snip1", name: "单剪角", icon: miniIcon("rect_snip1") },
      { id: "rect_snip2", name: "双顶剪角", icon: miniIcon("rect_snip2") },
      { id: "rect_snip_diag", name: "对角剪角", icon: miniIcon("rect_snip_diag") },
      { id: "rect_rnd1", name: "单圆角", icon: miniIcon("rect_rnd1") },
      { id: "rect_rnd2", name: "双顶圆角", icon: miniIcon("rect_rnd2") },
      { id: "rect_rnd_diag", name: "对角圆角", icon: miniIcon("rect_rnd_diag") },
      { id: "rect_mix", name: "圆剪混合", icon: miniIcon("rect_mix") },
    ],
  },
  {
    id: "basic", name: "基本形状", kind: "shape",
    items: [
      { id: "circle", name: "正圆" }, { id: "ellipse", name: "椭圆" }, { id: "donut", name: "同心圆环" },
      { id: "semicircle", name: "半圆" }, { id: "pie_wedge", name: "扇形" }, { id: "arc_line", name: "圆弧" },
      { id: "pill", name: "胶囊框" }, { id: "triangle", name: "三角形" }, { id: "right_tri", name: "直角三角" },
      { id: "parallelogram", name: "平行四边" }, { id: "trapezoid", name: "梯形" }, { id: "diamond", name: "菱形" },
      { id: "pentagon", name: "五边形" }, { id: "hexagon", name: "六边形" },
      { id: "heptagon", name: "七边形", icon: miniIcon("heptagon") },
      { id: "octagon", name: "八边形" },
      { id: "decagon", name: "十边形", icon: miniIcon("decagon") },
      { id: "dodecagon", name: "十二边形", icon: miniIcon("dodecagon") },
      { id: "cross_plus", name: "十字形" },
      { id: "plaque", name: "缺角牌框", icon: miniIcon("plaque") },
      { id: "cylinder", name: "圆柱体" }, { id: "cube3d", name: "立方体" }, { id: "prism_layer", name: "叠层矩阵" },
      { id: "bevel_box", name: "棱台框", icon: miniIcon("bevel_box") },
      { id: "frame_box", name: "边框矩形", icon: miniIcon("frame_box") },
      { id: "no_symbol", name: "禁止符", icon: miniIcon("no_symbol") },
      { id: "arch_arc", name: "拱形", icon: miniIcon("arch_arc") },
      { id: "heart", name: "心形", icon: miniIcon("heart") },
      { id: "lightning", name: "闪电", icon: miniIcon("lightning") },
      { id: "l_shape", name: "L 形", icon: miniIcon("l_shape") },
      { id: "half_frame", name: "半框角", icon: miniIcon("half_frame") },
      { id: "cloud", name: "云朵" },
      { id: "brack_round", name: "双圆括号", icon: miniIcon("brack_round") },
      { id: "brack_curly", name: "双花括号", icon: miniIcon("brack_curly") },
      { id: "brack_sq", name: "双方括号", icon: miniIcon("brack_sq") },
      { id: "brace_left", name: "左花括号", icon: miniIcon("brace_left") },
      { id: "brace_right", name: "右花括号", icon: miniIcon("brace_right") },
    ],
  },
  {
    id: "arrows", name: "箭头总汇", kind: "shape",
    items: [
      { id: "arrow_right", name: "右粗箭" }, { id: "arrow_left", name: "左粗箭" },
      { id: "arrow_up", name: "上粗箭" }, { id: "arrow_down", name: "下粗箭" },
      { id: "wide_bi_arrow", name: "左右双箭" },
      { id: "arrow_vbi", name: "上下双箭", icon: miniIcon("arrow_vbi") },
      { id: "arrow_quad", name: "四向箭" },
      { id: "arrow_tri", name: "三向分流", icon: miniIcon("arrow_tri") },
      { id: "arrow_bent", name: "右折箭" },
      { id: "arrow_bent_l", name: "左折箭", icon: miniIcon("arrow_bent_l") },
      { id: "arrow_uturn", name: "U 形回箭" },
      { id: "arrow_curved", name: "弯弧右箭" },
      { id: "arrow_curved_l", name: "弯弧左箭", icon: miniIcon("arrow_curved_l") },
      { id: "cycle_arc", name: "单循环箭" },
      { id: "cycle_bi", name: "双循环箭", icon: miniIcon("cycle_bi") },
      { id: "chevron_step", name: "步骤人字" }, { id: "banner_tag", name: "五边形箭" },
      { id: "arrow_notched", name: "燕尾右箭", icon: miniIcon("arrow_notched") },
      { id: "arrow_striped", name: "分段右箭", icon: miniIcon("arrow_striped") },
      { id: "arrow_callout_r", name: "右标注箭", icon: miniIcon("arrow_callout_r") },
      { id: "arrow_callout_lr", name: "双向标注", icon: miniIcon("arrow_callout_lr") },
    ],
  },
  {
    id: "mathops", name: "公式形状", kind: "shape",
    items: [
      { id: "math_plus", name: "加号", icon: miniIcon("math_plus") },
      { id: "math_minus", name: "减号", icon: miniIcon("math_minus") },
      { id: "math_mul", name: "乘号", icon: miniIcon("math_mul") },
      { id: "math_div", name: "除号", icon: miniIcon("math_div") },
      { id: "math_eq", name: "等号", icon: miniIcon("math_eq") },
      { id: "math_neq", name: "不等号", icon: miniIcon("math_neq") },
    ],
  },
  {
    id: "flow", name: "流程图", kind: "shape",
    items: [
      { id: "flow_term", name: "起止框" }, { id: "subroutine", name: "子流程" },
      { id: "flow_storage", name: "内部存储" }, { id: "doc_fold", name: "折角文档" },
      { id: "flow_multidoc", name: "多文档" },
      { id: "flow_prep", name: "准备步骤", icon: miniIcon("flow_prep") },
      { id: "flow_manual_in", name: "手动输入", icon: miniIcon("flow_manual_in") },
      { id: "flow_manual_op", name: "手动操作", icon: miniIcon("flow_manual_op") },
      { id: "flow_offpage", name: "跨页连接", icon: miniIcon("flow_offpage") },
      { id: "flow_delay", name: "延迟节点" },
      { id: "flow_sum", name: "汇总连接", icon: miniIcon("flow_sum") },
      { id: "flow_or", name: "逻辑或", icon: miniIcon("flow_or") },
      { id: "flow_sort", name: "排序节点", icon: miniIcon("flow_sort") },
      { id: "flow_collate", name: "对照整理", icon: miniIcon("flow_collate") },
      { id: "flow_merge", name: "归并节点", icon: miniIcon("flow_merge") },
      { id: "flow_display", name: "显示终端", icon: miniIcon("flow_display") },
      { id: "dashed_frame", name: "虚线分区" }, { id: "double_frame", name: "双层套框" },
      { id: "divider_frame", name: "双栏分框" }, { id: "header_card", name: "标题卡片" },
      { id: "stacked_cards", name: "堆叠卡片" }, { id: "funnel_trapezoid", name: "特征漏斗" },
    ],
  },
  {
    id: "stars", name: "星与旗帜", kind: "shape",
    items: [
      { id: "star4", name: "四角星" }, { id: "star5", name: "五角星" }, { id: "star6", name: "六角星" },
      { id: "star7", name: "七角星", icon: miniIcon("star7") },
      { id: "star8", name: "八角星", icon: miniIcon("star8") },
      { id: "star10", name: "十角星", icon: miniIcon("star10") },
      { id: "star12", name: "十二角星", icon: miniIcon("star12") },
      { id: "star16", name: "十六角星", icon: miniIcon("star16") },
      { id: "burst8", name: "爆炸徽章" }, { id: "ribbon_banner", name: "丝带横幅" },
      { id: "scroll_v", name: "卷轴", icon: miniIcon("scroll_v") },
      { id: "flag_wave", name: "波浪旗", icon: miniIcon("flag_wave") },
      { id: "shield", name: "安全盾牌" }, { id: "gate_node", name: "门控算子" },
    ],
  },
  {
    id: "callouts", name: "标注与论文构件", kind: "shape",
    items: [
      { id: "callout_rect", name: "矩形气泡" }, { id: "callout_round", name: "圆角气泡" },
      { id: "callout_oval", name: "椭圆气泡" }, { id: "callout_cloud", name: "云朵气泡" },
      { id: "callout_line_l", name: "左引线框", icon: miniIcon("callout_line_l") },
      { id: "callout_line_r", name: "右引线框", icon: miniIcon("callout_line_r") },
      { id: "callout_accent", name: "强调引线", icon: miniIcon("callout_accent") },
      { id: "note_tag", name: "角标贴纸" }, { id: "badge_pill", name: "步骤编号" },
      { id: "table3", name: "论文三线表" }, { id: "scalebar", name: "比例尺" },
      { id: "legend_strip", name: "图例条" }, { id: "subfig_badge", name: "子标 (a)" },
      { id: "axis_xy", name: "XY 坐标轴" }, { id: "neural_stack", name: "神经层堆叠" },
    ],
  },
];

/* 6 SmartArt Generators (shown at bottom of Shapes panel like screenshot #1) */
export const SMARTART_PRESETS = [
  { id: "sa_list", name: "并列", icon: `<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="4" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.3"/><rect x="3" y="10" width="18" height="4" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.3"/><rect x="3" y="16" width="18" height="4" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.3"/></svg>` },
  { id: "sa_hier", name: "总分", icon: `<svg viewBox="0 0 24 24"><rect x="8" y="3" width="8" height="5" rx="1" fill="#2563eb"/><path d="M12,8v4M5,12h14M5,12v3M12,12v3M19,12v3" stroke="#2563eb" stroke-width="1.4" fill="none"/><rect x="2" y="15" width="6" height="5" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><rect x="9" y="15" width="6" height="5" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><rect x="16" y="15" width="6" height="5" rx="1" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/></svg>` },
  { id: "sa_cycle", name: "循环", icon: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="7.5" fill="none" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="9 4"/><circle cx="12" cy="4.5" r="2.2" fill="#2563eb"/><circle cx="18.5" cy="15.5" r="2.2" fill="#0f766e"/><circle cx="5.5" cy="15.5" r="2.2" fill="#d97706"/></svg>` },
  { id: "sa_flow", name: "流程", icon: `<svg viewBox="0 0 24 24"><polygon points="2,8 8,8 10,12 8,16 2,16" fill="#2563eb"/><polygon points="9,8 15,8 17,12 15,16 9,16 11,12" fill="#60a5fa"/><polygon points="16,8 21,8 23,12 21,16 16,16 18,12" fill="#93c5fd"/></svg>` },
  { id: "sa_pyramid", name: "金字塔", icon: `<svg viewBox="0 0 24 24"><polygon points="12,3 15.5,9 8.5,9" fill="#2563eb"/><polygon points="8,10 16,10 18.5,14.5 5.5,14.5" fill="#60a5fa"/><polygon points="5,15.5 19,15.5 21.5,20 2.5,20" fill="#bfdbfe" stroke="#2563eb" stroke-width="1"/></svg>` },
  { id: "sa_layers", name: "架构", icon: `<svg viewBox="0 0 24 24"><rect x="3" y="3.5" width="18" height="4.5" rx="1.5" fill="#fef3c7" stroke="#d97706" stroke-width="1.2"/><rect x="3" y="9.8" width="18" height="4.5" rx="1.5" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><rect x="3" y="16" width="18" height="4.5" rx="1.5" fill="#dcfce7" stroke="#16a34a" stroke-width="1.2"/></svg>` },
];

export function insertSmartArt(presetId) {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const ox = Math.round(vw * 0.24), oy = Math.round(vh * 0.22);
  const ts = Date.now().toString(36).slice(-4);
  const items = [];
  const mkShape = (idx, st, x, y, w, h, fill, stroke, txt) => ({
    id: `add_sa_${ts}_${idx}`, isAdded: true, addType: "shape", kind: "module",
    shapeType: st, label: txt || "智能图形", x, y, w, h,
    fillMode: "solid", fillHex: fill, fillOpacity: 0.92, strokeMode: "solid", strokeHex: stroke, strokeWidth: 1.5, rx: 6,
    text: txt, textColor: "#0f172a", fontSize: 12,
  });
  const mkConn = (idx, x1, y1, x2, y2, stroke = "#475569") => ({
    id: `add_sac_${ts}_${idx}`, isAdded: true, addType: "connector", kind: "connector",
    connStyle: "straight", label: "流程连线", x: x1, y: y1, x2, y2,
    colorHex: stroke, strokeWidth: 1.8, strokeDash: "none", startMarker: "none", endMarker: "arrow",
  });

  if (presetId === "sa_list") {
    [["模块一 · 感知输入", "#eef4ff", "#2563eb"], ["模块二 · 特征融合", "#ecfdf5", "#0f766e"], ["模块三 · 决策输出", "#fff7ed", "#d97706"]].forEach(([t, f, s], i) => {
      items.push(mkShape(i, "roundrect", ox + i * 142, oy + 40, 128, 72, f, s, t));
    });
  } else if (presetId === "sa_hier") {
    items.push(mkShape(0, "roundrect", ox + 130, oy, 146, 46, "#eef4ff", "#2563eb", "核心总控中枢"));
    ["分支模块 A", "分支模块 B", "分支模块 C"].forEach((t, i) => {
      const bx = ox + i * 140;
      items.push(mkShape(i + 1, "roundrect", bx, oy + 96, 124, 48, "#f8fafc", "#475569", t));
      items.push(mkConn(i, ox + 203, oy + 46, bx + 62, oy + 96, "#2563eb"));
    });
  } else if (presetId === "sa_cycle") {
    const pts = [[ox + 140, oy, "1. 感知取证", "#eef4ff", "#2563eb"], [ox + 260, oy + 96, "2. 建模推理", "#ecfdf5", "#0f766e"], [ox + 20, oy + 96, "3. 校验反馈", "#fff7ed", "#d97706"]];
    pts.forEach(([px, py, t, f, s], i) => items.push(mkShape(i, "pill", px, py, 128, 46, f, s, t)));
    items.push(mkConn(0, ox + 264, oy + 32, ox + 318, oy + 96, "#2563eb"));
    items.push(mkConn(1, ox + 260, oy + 119, ox + 148, oy + 119, "#0f766e"));
    items.push(mkConn(2, ox + 84, oy + 96, ox + 144, oy + 32, "#d97706"));
  } else if (presetId === "sa_flow") {
    ["步骤 1 · 输入", "步骤 2 · 处理", "步骤 3 · 验证", "步骤 4 · 输出"].forEach((t, i) => {
      const cols = [["#eef4ff", "#2563eb"], ["#ecfdf5", "#0f766e"], ["#f5f3ff", "#7c3aed"], ["#fff7ed", "#d97706"]][i];
      items.push(mkShape(i, "chevron_step", ox - 20 + i * 118, oy + 44, 114, 52, cols[0], cols[1], t));
    });
  } else if (presetId === "sa_pyramid") {
    items.push(mkShape(0, "triangle", ox + 135, oy, 130, 56, "#dbeafe", "#2563eb", "顶层决策"));
    items.push(mkShape(1, "trapezoid", ox + 90, oy + 62, 220, 52, "#dcfce7", "#0f766e", "中层推理与调度"));
    items.push(mkShape(2, "trapezoid", ox + 45, oy + 120, 310, 54, "#fef3c7", "#d97706", "底层数据感知与硬件平台"));
  } else {
    [["交互应用层", "#fef3c7", "#d97706"], ["核心算法与推理层", "#eef4ff", "#2563eb"], ["硬件感知与通信平台", "#dcfce7", "#0f766e"]].forEach(([t, f, s], i) => {
      items.push(mkShape(i, "roundrect", ox + 20, oy + i * 62, 360, 48, f, s, t));
    });
  }

  pushHistory();
  items.forEach((it) => sc.addedItems.push(it));
  APP.selectedIds = items.map((x) => x.id);
  commitChange();
  showToast(`已插入可拆改智能图形（共 ${items.length} 个独立元件）`);
}
