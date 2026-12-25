/* Curated Scientific & Presentation Vector Shapes (Zero Novelty Clipart) + 6 Publication-Palette SmartArt Generators */

import { ACADEMIC_SMARTART_META, buildAcademicSmartArtItems } from "/js/academic-presets.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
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
  let d = `M${x + (tl ? f(tl.v) : 0)},${y}`;
  d += tr ? (tr.t === "s" ? ` L${x + w - f(tr.v)},${y} L${x + w},${y + f(tr.v)}` : ` L${x + w - f(tr.v)},${y} Q${x + w},${y} ${x + w},${y + f(tr.v)}`) : ` L${x + w},${y}`;
  d += br ? (br.t === "s" ? ` L${x + w},${y + h - f(br.v)} L${x + w - f(br.v)},${y + h}` : ` L${x + w},${y + h - f(br.v)} Q${x + w},${y + h} ${x + w - f(br.v)},${y + h}`) : ` L${x + w},${y + h}`;
  d += bl ? (bl.t === "s" ? ` L${x + f(bl.v)},${y + h} L${x},${y + h - f(bl.v)}` : ` L${x + f(bl.v)},${y + h} Q${x},${y + h} ${x},${y + h - f(bl.v)}`) : ` L${x},${y + h}`;
  d += tl ? (tl.t === "s" ? ` L${x},${y + f(tl.v)} Z` : ` L${x},${y + f(tl.v)} Q${x},${y} ${x + f(tl.v)},${y} Z`) : ` Z`;
  return d;
}

export function renderExtendedShape(id, x, y, w, h, fill, stroke, sw, dash, rx) {
  const cx = x + w / 2, cy = y + h / 2, r = Math.min(w, h) / 2, k = Math.min(w, h) * 0.24;
  const st = `fill="${fill}" stroke="${stroke}" stroke-width="${sw}" ${dash}`;
  const ln = `fill="none" stroke="${stroke}" stroke-width="${Math.max(sw, 1.7)}" stroke-linecap="round" stroke-linejoin="round" ${dash}`;

  if (id === "rect_snip1") return `<path d="${rectCornerPath(x, y, w, h, null, { t: "s", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_snip2") return `<path d="${rectCornerPath(x, y, w, h, { t: "s", v: k }, { t: "s", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_snip_diag") return `<path d="${rectCornerPath(x, y, w, h, { t: "s", v: k }, null, { t: "s", v: k }, null)}" ${st}/>`;
  if (id === "rect_rnd1") return `<path d="${rectCornerPath(x, y, w, h, null, { t: "r", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_rnd2") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, { t: "r", v: k }, null, null)}" ${st}/>`;
  if (id === "rect_rnd_diag") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, null, { t: "r", v: k }, null)}" ${st}/>`;
  if (id === "rect_mix") return `<path d="${rectCornerPath(x, y, w, h, { t: "r", v: k }, { t: "s", v: k }, null, null)}" ${st}/>`;

  if (id === "heptagon") return `<polygon points="${regPoly(7, x, y, w, h)}" ${st}/>`;
  if (id === "decagon") return `<polygon points="${regPoly(10, x, y, w, h)}" ${st}/>`;
  if (id === "dodecagon") return `<polygon points="${regPoly(12, x, y, w, h)}" ${st}/>`;

  if (id === "plaque") return `<path d="M${x + k},${y} H${x + w - k} A${k},${k} 0 0,0 ${x + w},${y + k} V${y + h - k} A${k},${k} 0 0,0 ${x + w - k},${y + h} H${x + k} A${k},${k} 0 0,0 ${x},${y + h - k} V${y + k} A${k},${k} 0 0,0 ${x + k},${y} Z" ${st}/>`;
  if (id === "no_symbol") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><circle cx="${cx}" cy="${cy}" r="${(r * 0.68).toFixed(1)}" fill="#ffffff" stroke="${stroke}" stroke-width="${sw}"/><line x1="${(cx - r * 0.48).toFixed(1)}" y1="${(cy - r * 0.48).toFixed(1)}" x2="${(cx + r * 0.48).toFixed(1)}" y2="${(cy + r * 0.48).toFixed(1)}" stroke="${stroke}" stroke-width="${Math.max(sw * 1.4, 2.2)}"/>`;
  if (id === "arch_arc") return `<path d="M${x},${y + h} A${w / 2},${h} 0 0,1 ${x + w},${y + h} H${x + w * 0.78} A${w * 0.28},${h * 0.56} 0 0,0 ${x + w * 0.22},${y + h} Z" ${st}/>`;
  if (id === "frame_box") return `<path fill-rule="evenodd" d="M${x},${y} H${x + w} V${y + h} H${x} Z M${x + k * 0.7},${y + k * 0.7} V${y + h - k * 0.7} H${x + w - k * 0.7} V${y + k * 0.7} Z" ${st}/>`;
  if (id === "l_shape") return `<polygon points="${x},${y} ${x + w * 0.32},${y} ${x + w * 0.32},${y + h * 0.68} ${x + w},${y + h * 0.68} ${x + w},${y + h} ${x},${y + h}" ${st}/>`;
  if (id === "half_frame") return `<polygon points="${x},${y} ${x + w},${y} ${x + w * 0.8},${y + h * 0.24} ${x + w * 0.24},${y + h * 0.24} ${x + w * 0.24},${y + h * 0.8} ${x},${y + h}" ${st}/>`;
  if (id === "bevel_box") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" ${st}/><rect x="${x + k * 0.55}" y="${y + k * 0.55}" width="${Math.max(4, w - k * 1.1)}" height="${Math.max(4, h - k * 1.1)}" fill="none" stroke="${stroke}" stroke-width="${sw * 0.8}"/>`;
  if (id === "brack_round") return `<path d="M${x + w * 0.28},${y + 2} Q${x + 2},${cy} ${x + w * 0.28},${y + h - 2} M${x + w * 0.72},${y + 2} Q${x + w - 2},${cy} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brack_curly") return `<path d="M${x + w * 0.28},${y + 2} Q${x + w * 0.14},${y + 2} ${x + w * 0.14},${y + h * 0.34} Q${x + w * 0.14},${cy} ${x + 2},${cy} Q${x + w * 0.14},${cy} ${x + w * 0.14},${y + h * 0.66} Q${x + w * 0.14},${y + h - 2} ${x + w * 0.28},${y + h - 2} M${x + w * 0.72},${y + 2} Q${x + w * 0.86},${y + 2} ${x + w * 0.86},${y + h * 0.34} Q${x + w * 0.86},${cy} ${x + w - 2},${cy} Q${x + w * 0.86},${cy} ${x + w * 0.86},${y + h * 0.66} Q${x + w * 0.86},${y + h - 2} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brack_sq") return `<path d="M${x + w * 0.26},${y + 2} H${x + 3} V${y + h - 2} H${x + w * 0.26} M${x + w * 0.74},${y + 2} H${x + w - 3} V${y + h - 2} H${x + w * 0.74}" ${ln}/>`;
  if (id === "brace_left") return `<path d="M${x + w * 0.72},${y + 2} Q${x + w * 0.44},${y + 2} ${x + w * 0.44},${y + h * 0.34} Q${x + w * 0.44},${cy} ${x + w * 0.18},${cy} Q${x + w * 0.44},${cy} ${x + w * 0.44},${y + h * 0.66} Q${x + w * 0.44},${y + h - 2} ${x + w * 0.72},${y + h - 2}" ${ln}/>`;
  if (id === "brace_right") return `<path d="M${x + w * 0.28},${y + 2} Q${x + w * 0.56},${y + 2} ${x + w * 0.56},${y + h * 0.34} Q${x + w * 0.56},${cy} ${x + w * 0.82},${cy} Q${x + w * 0.56},${cy} ${x + w * 0.56},${y + h * 0.66} Q${x + w * 0.56},${y + h - 2} ${x + w * 0.28},${y + h - 2}" ${ln}/>`;

  if (id === "arrow_vbi") return `<polygon points="${cx},${y} ${x + w * 0.78},${y + h * 0.26} ${x + w * 0.62},${y + h * 0.26} ${x + w * 0.62},${y + h * 0.74} ${x + w * 0.78},${y + h * 0.74} ${cx},${y + h} ${x + w * 0.22},${y + h * 0.74} ${x + w * 0.38},${y + h * 0.74} ${x + w * 0.38},${y + h * 0.26} ${x + w * 0.22},${y + h * 0.26}" ${st}/>`;
  if (id === "arrow_tri") return `<polygon points="${cx},${y} ${x + w * 0.68},${y + h * 0.28} ${x + w * 0.58},${y + h * 0.28} ${x + w * 0.58},${y + h * 0.54} ${x + w * 0.76},${y + h * 0.54} ${x + w * 0.76},${y + h * 0.42} ${x + w},${y + h * 0.66} ${x + w * 0.76},${y + h * 0.9} ${x + w * 0.76},${y + h * 0.78} ${x + w * 0.24},${y + h * 0.78} ${x + w * 0.24},${y + h * 0.9} ${x},${y + h * 0.66} ${x + w * 0.24},${y + h * 0.42} ${x + w * 0.24},${y + h * 0.54} ${x + w * 0.42},${y + h * 0.54} ${x + w * 0.42},${y + h * 0.28} ${x + w * 0.32},${y + h * 0.28}" ${st}/>`;
  if (id === "arrow_bent_l") return `<path d="M${x + w * 0.8},${y + h} V${y + h * 0.34} H${x + w * 0.3} V${y + h * 0.14} L${x},${y + h * 0.46} L${x + w * 0.3},${y + h * 0.78} V${y + h * 0.58} H${x + w * 0.62} V${y + h} Z" ${st}/>`;
  if (id === "arrow_notched") return `<polygon points="${x},${y + h * 0.26} ${x + w * 0.64},${y + h * 0.26} ${x + w * 0.64},${y + h * 0.08} ${x + w},${cy} ${x + w * 0.64},${y + h * 0.92} ${x + w * 0.64},${y + h * 0.74} ${x},${y + h * 0.74} ${x + w * 0.16},${cy}" ${st}/>`;
  if (id === "arrow_callout_r") return `<path d="M${x},${y} H${x + w * 0.66} V${y + h * 0.36} H${x + w * 0.82} V${y + h * 0.22} L${x + w},${cy} L${x + w * 0.82},${y + h * 0.78} V${y + h * 0.64} H${x + w * 0.66} V${y + h} H${x} Z" ${st}/>`;
  if (id === "arrow_curved_l") return `<path d="M${x + w * 0.84},${y + h * 0.92} Q${x + w * 0.76},${y + h * 0.2} ${x + w * 0.3},${y + h * 0.34} L${x + w * 0.3},${y + h * 0.12} L${x + w * 0.04},${y + h * 0.44} L${x + w * 0.32},${y + h * 0.72} L${x + w * 0.32},${y + h * 0.52} Q${x + w * 0.62},${y + h * 0.42} ${x + w * 0.68},${y + h * 0.92} Z" ${st}/>`;
  if (id === "cycle_bi") return `<path d="M${x + w * 0.22},${cy - h * 0.1} A${w * 0.34},${h * 0.34} 0 0,1 ${x + w * 0.78},${cy - h * 0.1}" ${ln}/><polygon points="${x + w * 0.82},${cy - h * 0.04} ${x + w * 0.84},${cy - h * 0.26} ${x + w * 0.66},${cy - h * 0.18}" fill="${stroke}"/><path d="M${x + w * 0.78},${cy + h * 0.1} A${w * 0.34},${h * 0.34} 0 0,1 ${x + w * 0.22},${cy + h * 0.1}" ${ln}/><polygon points="${x + w * 0.18},${cy + h * 0.04} ${x + w * 0.16},${cy + h * 0.26} ${x + w * 0.34},${cy + h * 0.18}" fill="${stroke}"/>`;

  if (id === "math_plus") return `<polygon points="${x + w * 0.36},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.36} ${x + w * 0.36},${y + h * 0.36}" ${st}/>`;
  if (id === "math_minus") return `<rect x="${x + w * 0.12}" y="${y + h * 0.36}" width="${w * 0.76}" height="${h * 0.28}" rx="2" ${st}/>`;
  if (id === "math_mul") return `<g transform="rotate(45 ${cx} ${cy})"><polygon points="${x + w * 0.36},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.12} ${x + w * 0.64},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.36} ${x + w * 0.88},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.64} ${x + w * 0.64},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.88} ${x + w * 0.36},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.64} ${x + w * 0.12},${y + h * 0.36} ${x + w * 0.36},${y + h * 0.36}" ${st}/></g>`;
  if (id === "math_div") return `<rect x="${x + w * 0.12}" y="${y + h * 0.38}" width="${w * 0.76}" height="${h * 0.24}" rx="2" ${st}/><circle cx="${cx}" cy="${y + h * 0.18}" r="${r * 0.2}" ${st}/><circle cx="${cx}" cy="${y + h * 0.82}" r="${r * 0.2}" ${st}/>`;
  if (id === "math_eq") return `<rect x="${x + w * 0.12}" y="${y + h * 0.22}" width="${w * 0.76}" height="${h * 0.2}" rx="2" ${st}/><rect x="${x + w * 0.12}" y="${y + h * 0.58}" width="${w * 0.76}" height="${h * 0.2}" rx="2" ${st}/>`;
  if (id === "math_neq") return `<rect x="${x + w * 0.12}" y="${y + h * 0.24}" width="${w * 0.76}" height="${h * 0.18}" rx="2" ${st}/><rect x="${x + w * 0.12}" y="${y + h * 0.58}" width="${w * 0.76}" height="${h * 0.18}" rx="2" ${st}/><polygon points="${x + w * 0.62},${y + h * 0.08} ${x + w * 0.76},${y + h * 0.08} ${x + w * 0.38},${y + h * 0.92} ${x + w * 0.24},${y + h * 0.92}" ${st}/>`;

  if (id === "flow_prep") return `<polygon points="${x + w * 0.18},${y} ${x + w * 0.82},${y} ${x + w},${cy} ${x + w * 0.82},${y + h} ${x + w * 0.18},${y + h} ${x},${cy}" ${st}/>`;
  if (id === "flow_manual_in") return `<polygon points="${x},${y + h * 0.24} ${x + w},${y} ${x + w},${y + h} ${x},${y + h}" ${st}/>`;
  if (id === "flow_manual_op") return `<polygon points="${x},${y} ${x + w},${y} ${x + w * 0.82},${y + h} ${x + w * 0.18},${y + h}" ${st}/>`;
  if (id === "flow_offpage") return `<polygon points="${x},${y} ${x + w},${y} ${x + w},${y + h * 0.68} ${cx},${y + h} ${x},${y + h * 0.68}" ${st}/>`;
  if (id === "flow_sum") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><line x1="${(cx - r * 0.7).toFixed(1)}" y1="${(cy - r * 0.7).toFixed(1)}" x2="${(cx + r * 0.7).toFixed(1)}" y2="${(cy + r * 0.7).toFixed(1)}" stroke="${stroke}" stroke-width="${sw}"/><line x1="${(cx + r * 0.7).toFixed(1)}" y1="${(cy - r * 0.7).toFixed(1)}" x2="${(cx - r * 0.7).toFixed(1)}" y2="${(cy + r * 0.7).toFixed(1)}" stroke="${stroke}" stroke-width="${sw}"/>`;
  if (id === "flow_or") return `<circle cx="${cx}" cy="${cy}" r="${r}" ${st}/><line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="${stroke}" stroke-width="${sw}"/><line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="${stroke}" stroke-width="${sw}"/>`;
  if (id === "flow_merge") return `<polygon points="${x},${y} ${x + w},${y} ${cx},${y + h}" ${st}/>`;
  if (id === "flow_display") return `<path d="M${x + w * 0.22},${y} H${x + w * 0.76} Q${x + w},${cy} ${x + w * 0.76},${y + h} H${x + w * 0.22} L${x},${cy} Z" ${st}/>`;
  if (id === "callout_line_l") return `<rect x="${x + w * 0.26}" y="${y}" width="${w * 0.74}" height="${h * 0.76}" rx="${rx || 4}" ${st}/><path d="M${x + w * 0.26},${y + h * 0.4} L${x + w * 0.12},${y + h * 0.4} L${x},${y + h}" ${ln}/>`;
  if (id === "callout_line_r") return `<rect x="${x}" y="${y}" width="${w * 0.74}" height="${h * 0.76}" rx="${rx || 4}" ${st}/><path d="M${x + w * 0.74},${y + h * 0.4} L${x + w * 0.88},${y + h * 0.4} L${x + w},${y + h}" ${ln}/>`;
  if (id === "callout_accent") return `<rect x="${x + w * 0.22}" y="${y}" width="${w * 0.78}" height="${h * 0.78}" rx="2" ${st}/><line x1="${x + w * 0.22}" y1="${y}" x2="${x + w * 0.22}" y2="${y + h * 0.78}" stroke="${stroke}" stroke-width="${Math.max(sw * 2, 2.8)}"/><path d="M${x + w * 0.22},${y + h * 0.45} L${x},${y + h}" ${ln}/>`;
  if (id === "star8") return `<polygon points="${starPoly(8, x, y, w, h, 0.54)}" ${st}/>`;
  return null;
}

function miniIcon(shapeId) {
  const s = renderExtendedShape(shapeId, 5, 3, 22, 16, "#f1f5f9", "#334155", 1.25, "", 3);
  return s ? `<svg viewBox="0 0 32 22">${s}</svg>` : "";
}

/* Curated Scientific & Presentation Geometry Sections (Clean Graphite Previews, Zero Clipart Junk) */
export const FULL_SHAPE_SECTIONS = [
  {
    id: "lines", name: "线条与连线", kind: "connector",
    items: [
      { id: "straight_plain", name: "直线", conn: "straight", endM: "none", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="17" x2="27" y2="5" stroke="#334155" stroke-width="1.6"/></svg>` },
      { id: "straight", name: "单向箭头", conn: "straight", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="17" x2="25" y2="6" stroke="#334155" stroke-width="1.6"/><polygon points="27,5 21,5 24,10" fill="#334155"/></svg>` },
      { id: "bi_arrow", name: "双向箭头", conn: "bi_arrow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="7" y1="16" x2="25" y2="6" stroke="#334155" stroke-width="1.6"/><polygon points="27,5 21,5 24,10" fill="#334155"/><polygon points="5,17 11,17 8,12" fill="#334155"/></svg>` },
      { id: "elbow_plain", name: "正交折线", conn: "elbow", endM: "none", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V5 H27" fill="none" stroke="#334155" stroke-width="1.6"/></svg>` },
      { id: "elbow", name: "折线箭头", conn: "elbow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V6 H25" fill="none" stroke="#334155" stroke-width="1.6"/><polygon points="28,6 23,3 23,9" fill="#334155"/></svg>` },
      { id: "curved", name: "贝塞尔弧箭", conn: "curved", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 Q15,3 26,12" fill="none" stroke="#334155" stroke-width="1.6"/><polygon points="28,14 23,9 22,15" fill="#334155"/></svg>` },
      { id: "dashed_arrow", name: "虚线箭头", conn: "dashed_arrow", endM: "arrow", icon: `<svg viewBox="0 0 32 22"><line x1="4" y1="11" x2="25" y2="11" stroke="#334155" stroke-width="1.6" stroke-dasharray="4 2.5"/><polygon points="28,11 23,8 23,14" fill="#334155"/></svg>` },
      { id: "elbow_dash", name: "虚线折箭", conn: "elbow", endM: "arrow", dash: "5,3", icon: `<svg viewBox="0 0 32 22"><path d="M5,17 H16 V6 H25" fill="none" stroke="#334155" stroke-width="1.5" stroke-dasharray="3.5 2"/><polygon points="28,6 23,3 23,9" fill="#334155"/></svg>` },
      { id: "tbar_line", name: "阻断连线", conn: "straight", endM: "tbar", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="11" x2="25" y2="11" stroke="#334155" stroke-width="1.6"/><line x1="25" y1="6" x2="25" y2="16" stroke="#334155" stroke-width="2"/></svg>` },
    ],
  },
  {
    id: "optics", name: "光学与精密几何", kind: "shape",
    items: [
      { id: "opt_reflection", name: "光路反射", icon: `<svg viewBox="0 0 32 22"><line x1="6" y1="18" x2="26" y2="15" stroke="#1e3a5f" stroke-width="2"/><line x1="16" y1="16" x2="15" y2="4" stroke="#64748b" stroke-width="1" stroke-dasharray="2 1.5"/><line x1="5" y1="5" x2="16" y2="16" stroke="#d97706" stroke-width="1.4"/><line x1="16" y1="16" x2="27" y2="4" stroke="#b91c1c" stroke-width="1.4"/></svg>` },
      { id: "opt_mirror", name: "光学镜面", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="14" x2="27" y2="9" stroke="#1e3a5f" stroke-width="2.2"/><line x1="16" y1="12" x2="16" y2="20" stroke="#475569" stroke-width="2"/><rect x="11" y="19" width="10" height="2" fill="#64748b"/></svg>` },
      { id: "opt_optical_axis", name: "光轴与焦点", icon: `<svg viewBox="0 0 32 22"><line x1="3" y1="11" x2="29" y2="11" stroke="#334155" stroke-width="1.2" stroke-dasharray="5 2 1.5 2"/><circle cx="10" cy="11" r="2.2" fill="#dc2626"/><circle cx="22" cy="11" r="2.2" fill="#dc2626"/></svg>` },
      { id: "opt_ray_beam", name: "平行光束", icon: `<svg viewBox="0 0 32 22"><rect x="4" y="6" width="21" height="10" fill="#3b82f6" fill-opacity="0.18"/><line x1="4" y1="7" x2="26" y2="7" stroke="#1e3a5f" stroke-width="1.2"/><line x1="4" y1="11" x2="27" y2="11" stroke="#1e3a5f" stroke-width="1.5"/><line x1="4" y1="15" x2="26" y2="15" stroke="#1e3a5f" stroke-width="1.2"/></svg>` },
      { id: "opt_lens", name: "光学透镜", icon: `<svg viewBox="0 0 32 22"><line x1="3" y1="11" x2="29" y2="11" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="3 2"/><path d="M16,3 Q22,11 16,19 Q10,11 16,3 Z" fill="#3b82f6" fill-opacity="0.22" stroke="#1e3a5f" stroke-width="1.3"/></svg>` },
      { id: "geo_angle_arc", name: "角度标注", icon: `<svg viewBox="0 0 32 22"><line x1="6" y1="17" x2="27" y2="17" stroke="#334155" stroke-width="1.4"/><line x1="6" y1="17" x2="22" y2="5" stroke="#334155" stroke-width="1.4"/><path d="M16,17 A10,10 0 0,0 14,11" fill="none" stroke="#1e3a5f" stroke-width="1.2"/></svg>` },
      { id: "geo_normal_line", name: "法线垂直标", icon: `<svg viewBox="0 0 32 22"><line x1="4" y1="17" x2="28" y2="17" stroke="#334155" stroke-width="1.6"/><line x1="16" y1="17" x2="16" y2="4" stroke="#334155" stroke-width="1.3" stroke-dasharray="3 2"/><polyline points="16,12 21,12 21,17" fill="none" stroke="#334155" stroke-width="1.1"/></svg>` },
      { id: "geo_dimension", name: "工程尺寸线", icon: `<svg viewBox="0 0 32 22"><line x1="5" y1="5" x2="5" y2="17" stroke="#334155" stroke-width="1.2"/><line x1="27" y1="5" x2="27" y2="17" stroke="#334155" stroke-width="1.2"/><line x1="6" y1="11" x2="26" y2="11" stroke="#1e3a5f" stroke-width="1.4"/></svg>` },
      { id: "geo_constraint", name: "约束边界", icon: `<svg viewBox="0 0 32 22"><path d="M4,16 Q15,6 28,12" fill="none" stroke="#b91c1c" stroke-width="1.6" stroke-dasharray="4 2"/><line x1="10" y1="12" x2="7" y2="17" stroke="#b91c1c" stroke-width="0.9"/><line x1="18" y1="10" x2="15" y2="15" stroke="#b91c1c" stroke-width="0.9"/></svg>` },
      { id: "geo_editable_path", name: "可编辑曲线", icon: `<svg viewBox="0 0 32 22"><path d="M4,17 C10,3 20,19 28,5" fill="none" stroke="#1e3a5f" stroke-width="1.6"/><circle cx="4" cy="17" r="2" fill="#f59e0b"/><circle cx="16" cy="11" r="2" fill="#f59e0b"/><circle cx="28" cy="5" r="2" fill="#f59e0b"/></svg>` },
    ],
  },
  {
    id: "atmosphere", name: "学术空气感与立体层", kind: "shape",
    items: [
      { id: "gossamer_diamond", name: "羽化透视菱形", icon: `<svg viewBox="0 0 32 22"><polygon points="16,3 30,11 16,19 2,11" fill="#4a6f94" fill-opacity="0.22" stroke="#4a6f94" stroke-opacity="0.45" stroke-width="0.9"/></svg>` },
      { id: "fade_slab_25d", name: "融白 2.5D 薄台", icon: `<svg viewBox="0 0 32 22"><polygon points="6,5 26,5 30,17 2,17" fill="#2d7268" fill-opacity="0.22"/><rect x="2" y="17" width="28" height="2.4" rx="1" fill="#2d7268" fill-opacity="0.65"/></svg>` },
      { id: "airspace_strata", name: "多层空域椭圆", icon: `<svg viewBox="0 0 32 22"><ellipse cx="16" cy="6" rx="11" ry="3" fill="#4a6f94" fill-opacity="0.2" stroke="#4a6f94" stroke-width="0.8"/><ellipse cx="16" cy="11" rx="12" ry="3" fill="#4a6f94" fill-opacity="0.14" stroke="#4a6f94" stroke-dasharray="2 1.5" stroke-width="0.8"/><ellipse cx="16" cy="16" rx="13" ry="3.2" fill="#4a6f94" fill-opacity="0.24" stroke="#4a6f94" stroke-width="0.8"/></svg>` },
      { id: "geo_ellipsoid_3d", name: "3D 随机几何椭球", icon: `<svg viewBox="0 0 32 22"><ellipse cx="16" cy="11" rx="12" ry="7.5" fill="#4a6f94" fill-opacity="0.14" stroke="#334155" stroke-width="1"/><ellipse cx="16" cy="11" rx="12" ry="2.6" fill="none" stroke="#334155" stroke-dasharray="2 1.5" stroke-width="0.8"/><circle cx="10" cy="11" r="1.6" fill="#b85d3b"/><circle cx="22" cy="11" r="1.6" fill="#1f3c63"/></svg>` },
      { id: "soft_wide_arrow_up", name: "柔彩上行宽箭", icon: `<svg viewBox="0 0 32 22"><polygon points="16,3 25,11 20,11 20,19 12,19 12,11 7,11" fill="#2d7268" fill-opacity="0.65"/></svg>` },
      { id: "soft_wide_arrow_down", name: "柔彩下行宽箭", icon: `<svg viewBox="0 0 32 22"><polygon points="12,3 20,3 20,11 25,11 16,19 7,11 12,11" fill="#b87a38" fill-opacity="0.68"/></svg>` },
      { id: "bus_branch_3", name: "三支路母线树", icon: `<svg viewBox="0 0 32 22"><path d="M3,11 H12 M12,4 V18 M12,4 H27 M12,11 H27 M12,18 H27" fill="none" stroke="#24496e" stroke-width="1.5"/></svg>` },
    ],
  },
  {
    id: "containers", name: "容器与模块框", kind: "shape",
    items: [
      { id: "rect", name: "矩形" }, { id: "roundrect", name: "圆角矩形" }, { id: "pill", name: "胶囊框" },
      { id: "dashed_frame", name: "虚线分组框" }, { id: "double_frame", name: "双层边界框" }, { id: "divider_frame", name: "双栏对比框" },
      { id: "header_card", name: "标题卡片" }, { id: "stacked_cards", name: "堆叠卡片" }, { id: "slab25d", name: "2.5D 托台" },
      { id: "rect_snip1", name: "单剪角框", icon: miniIcon("rect_snip1") },
      { id: "rect_snip2", name: "双剪角框", icon: miniIcon("rect_snip2") },
      { id: "rect_rnd2", name: "顶圆角框", icon: miniIcon("rect_rnd2") },
      { id: "frame_box", name: "空心框", icon: miniIcon("frame_box") },
      { id: "corners", name: "开放四角标" },
      { id: "brack_curly", name: "双花括号", icon: miniIcon("brack_curly") },
      { id: "brack_sq", name: "双方括号", icon: miniIcon("brack_sq") },
      { id: "brace_left", name: "左花括号", icon: miniIcon("brace_left") },
      { id: "brace_right", name: "右花括号", icon: miniIcon("brace_right") },
    ],
  },
  {
    id: "basic", name: "基础几何与立体", kind: "shape",
    items: [
      { id: "circle", name: "正圆" }, { id: "ellipse", name: "椭圆" }, { id: "donut", name: "同心圆环" },
      { id: "semicircle", name: "半圆" }, { id: "pie_wedge", name: "扇形" }, { id: "arc_line", name: "圆弧" },
      { id: "triangle", name: "三角形" }, { id: "right_tri", name: "直角三角" }, { id: "diamond", name: "菱形" },
      { id: "parallelogram", name: "平行四边" }, { id: "trapezoid", name: "梯形" }, { id: "pentagon", name: "五边形" },
      { id: "hexagon", name: "六边形" }, { id: "octagon", name: "八边形" },
      { id: "cylinder", name: "圆柱数据库" }, { id: "cube3d", name: "3D 张量盒" }, { id: "layer_stack3d", name: "层叠网络" },
      { id: "cloud", name: "云端边界" },
    ],
  },
  {
    id: "arrows", name: "块状与流程箭头", kind: "shape",
    items: [
      { id: "arrow_right", name: "右粗箭" }, { id: "arrow_left", name: "左粗箭" },
      { id: "arrow_up", name: "上粗箭" }, { id: "arrow_down", name: "下粗箭" },
      { id: "wide_bi_arrow", name: "左右双箭" },
      { id: "arrow_vbi", name: "上下双箭", icon: miniIcon("arrow_vbi") },
      { id: "arrow_quad", name: "四向箭" },
      { id: "arrow_tri", name: "三向分流", icon: miniIcon("arrow_tri") },
      { id: "arrow_bent", name: "右折箭" },
      { id: "arrow_uturn", name: "U 形回箭" },
      { id: "arrow_curved", name: "弯弧箭" },
      { id: "cycle_arc", name: "单循环箭" },
      { id: "cycle_bi", name: "双循环箭", icon: miniIcon("cycle_bi") },
      { id: "chevron_step", name: "步骤人字" }, { id: "banner_tag", name: "五边形箭" },
      { id: "arrow_notched", name: "燕尾箭", icon: miniIcon("arrow_notched") },
      { id: "arrow_callout_r", name: "标注箭", icon: miniIcon("arrow_callout_r") },
      { id: "no_symbol", name: "禁止阻断", icon: miniIcon("no_symbol") },
    ],
  },
  {
    id: "flow", name: "标准流程图与算子", kind: "shape",
    items: [
      { id: "flow_term", name: "起止节点" }, { id: "subroutine", name: "子流程" },
      { id: "flow_storage", name: "内部存储" }, { id: "doc_fold", name: "折角文档" },
      { id: "flow_multidoc", name: "多文档" }, { id: "flow_delay", name: "延迟节点" },
      { id: "flow_prep", name: "准备步骤", icon: miniIcon("flow_prep") },
      { id: "flow_manual_op", name: "手动操作", icon: miniIcon("flow_manual_op") },
      { id: "flow_offpage", name: "跨页连接", icon: miniIcon("flow_offpage") },
      { id: "flow_merge", name: "归并节点", icon: miniIcon("flow_merge") },
      { id: "op_plus", name: "求和 ⊕" }, { id: "op_mul", name: "乘积 ⊗" }, { id: "op_sigma", name: "聚合 Σ" },
      { id: "math_plus", name: "加号", icon: miniIcon("math_plus") },
      { id: "math_minus", name: "减号", icon: miniIcon("math_minus") },
      { id: "math_eq", name: "等号", icon: miniIcon("math_eq") },
      { id: "math_neq", name: "不等号", icon: miniIcon("math_neq") },
      { id: "flow_sum", name: "汇总连接", icon: miniIcon("flow_sum") },
    ],
  },
  {
    id: "callouts", name: "论文专用构件与标注", kind: "shape",
    items: [
      { id: "table3", name: "期刊三线表" }, { id: "scalebar", name: "比例尺" },
      { id: "legend_strip", name: "图例条" }, { id: "subfig_badge", name: "子标 (a)" },
      { id: "axis_xy", name: "XY 坐标轴" },
      { id: "callout", name: "方角气泡" }, { id: "callout_round", name: "圆角气泡" },
      { id: "callout_line_l", name: "左引线框", icon: miniIcon("callout_line_l") },
      { id: "callout_line_r", name: "右引线框", icon: miniIcon("callout_line_r") },
      { id: "callout_accent", name: "强调引线", icon: miniIcon("callout_accent") },
    ],
  },
];

/* 12 Restraint-Styled SmartArt & Academic Framework Presets */
export const SMARTART_PRESETS = [
  { id: "sa_list", name: "并列", icon: `<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="4" rx="1" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.3"/><rect x="3" y="10" width="18" height="4" rx="1" fill="#edf8f6" stroke="#0f766e" stroke-width="1.3"/><rect x="3" y="16" width="18" height="4" rx="1" fill="#f1f5f9" stroke="#475569" stroke-width="1.3"/></svg>` },
  { id: "sa_hier", name: "总分", icon: `<svg viewBox="0 0 24 24"><rect x="8" y="3" width="8" height="5" rx="1" fill="#1e3a5f"/><path d="M12,8v4M5,12h14M5,12v3M12,12v3M19,12v3" stroke="#475569" stroke-width="1.3" fill="none"/><rect x="2" y="15" width="6" height="5" rx="1" fill="#f1f5f9" stroke="#334155" stroke-width="1.2"/><rect x="9" y="15" width="6" height="5" rx="1" fill="#f1f5f9" stroke="#334155" stroke-width="1.2"/><rect x="16" y="15" width="6" height="5" rx="1" fill="#f1f5f9" stroke="#334155" stroke-width="1.2"/></svg>` },
  { id: "sa_cycle", name: "循环", icon: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="7.5" fill="none" stroke="#64748b" stroke-width="1.4" stroke-dasharray="8 4"/><circle cx="12" cy="4.5" r="2.2" fill="#1e3a5f"/><circle cx="18.5" cy="15.5" r="2.2" fill="#0f766e"/><circle cx="5.5" cy="15.5" r="2.2" fill="#c85a32"/></svg>` },
  { id: "sa_flow", name: "流程", icon: `<svg viewBox="0 0 24 24"><polygon points="2,8 8,8 10,12 8,16 2,16" fill="#1e3a5f"/><polygon points="9,8 15,8 17,12 15,16 9,16 11,12" fill="#0f766e"/><polygon points="16,8 21,8 23,12 21,16 16,16 18,12" fill="#475569"/></svg>` },
  { id: "sa_pyramid", name: "金字塔", icon: `<svg viewBox="0 0 24 24"><polygon points="12,3 15.5,9 8.5,9" fill="#1e3a5f"/><polygon points="8,10 16,10 18.5,14.5 5.5,14.5" fill="#0f766e"/><polygon points="5,15.5 19,15.5 21.5,20 2.5,20" fill="#cbd5e1" stroke="#334155" stroke-width="1"/></svg>` },
  { id: "sa_layers", name: "架构", icon: `<svg viewBox="0 0 24 24"><rect x="3" y="3.5" width="18" height="4.5" rx="1.5" fill="#fdf3ee" stroke="#c85a32" stroke-width="1.2"/><rect x="3" y="9.8" width="18" height="4.5" rx="1.5" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.2"/><rect x="3" y="16" width="18" height="4.5" rx="1.5" fill="#edf8f6" stroke="#0f766e" stroke-width="1.2"/></svg>` },
  ...ACADEMIC_SMARTART_META,
];

export function insertSmartArt(presetId) {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const slot = findOpenCanvasSlot(440, 260, fig);
  const cx = Math.round(slot.x + 220), cy = Math.round(slot.y + 130);
  const ts = Date.now().toString(36).slice(-4);
  const items = [];
  let seq = 0;

  const mkShape = (st, x, y, w, h, fill, stroke, txt = "", opts = {}) => ({
    id: `add_sa_${ts}_${seq++}`, isAdded: true, addType: "shape", kind: opts.kind || "module",
    shapeType: st, label: opts.label || txt || "智能图形", x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h),
    fillMode: opts.fillMode || "solid", fillHex: fill, fillOpacity: opts.op ?? 0.96,
    strokeMode: stroke === "none" ? "none" : "solid", strokeHex: stroke === "none" ? fill : stroke,
    strokeWidth: stroke === "none" ? 0 : (opts.sw ?? 1.3), strokeDash: opts.dash || "none", rx: opts.rx ?? 7,
    text: txt, innerText: txt, textColor: opts.tc || "#111827", fontSize: opts.fs || 12,
    zOffset: opts.z ?? 10, locked: false,
  });
  const mkTxt = (text, x, y, w, h, opts = {}) => ({
    id: `add_sat_${ts}_${seq++}`, isAdded: true, addType: "text", kind: "text",
    label: text.split("\n")[0].slice(0, 14), text,
    x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h),
    fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif", fontSize: opts.fs || 12,
    lineHeight: 1.35, letterSpacing: 0, bold: Boolean(opts.bold), italic: false, underline: false, strike: false,
    textAlign: opts.align || "start", valign: "middle", colorHex: opts.color || "#111827",
    boxFill: opts.boxFill || "", boxStroke: opts.boxStroke || "", borderWidth: opts.boxStroke ? 1 : 0,
    rx: opts.rx || 0, padX: opts.padX ?? 4, padY: 3, zOffset: opts.z ?? 18, locked: false,
  });
  const mkConn = (x1, y1, x2, y2, opts = {}) => ({
    id: `add_sac_${ts}_${seq++}`, isAdded: true, addType: "connector", kind: "connector",
    connStyle: opts.style || "straight", label: opts.label || "结构连线",
    x: Math.round(x1), y: Math.round(y1), x2: Math.round(x2), y2: Math.round(y2),
    midRatio: opts.midRatio ?? 0.5, curveOffset: opts.curve ?? 28,
    colorHex: opts.color || "#475569", strokeWidth: opts.sw ?? 1.6, strokeDash: opts.dash || "none",
    startMarker: opts.startM || "none", endMarker: opts.endM ?? "arrow", zOffset: opts.z ?? 14, locked: false,
  });
  const mkRaw = (label, x, y, w, h, innerSvg, z = 8) => ({
    id: `add_sar_${ts}_${seq++}`, isAdded: true, addType: "raw_svg", kind: "module",
    label, svgMarkup: `<g>${innerSvg}</g>`,
    origX: Math.round(x), origY: Math.round(y), x: Math.round(x), y: Math.round(y),
    w: Math.round(w), h: Math.round(h), scale: 1, zOffset: z, locked: false,
  });

  const acadItems = buildAcademicSmartArtItems(presetId, cx, cy, { mkShape, mkTxt, mkConn, mkRaw });
  if (acadItems && acadItems.length) {
    items.push(...acadItems);
  } else if (presetId === "sa_list") {
    // 3 Stacked Structured Horizontal List Rows with Numbered Accent Badges (matches icon!)
    const x0 = cx - 220, y0 = cy - 112;
    const rows = [
      ["01", "多源感知与数据采集", "同步记录视觉、声学与时序传感信号，完成去噪对齐", "#1e3a5f", "#eff4fa"],
      ["02", "特征提取与跨模态融合", "构建统一表征空间，捕捉关键语义关联与异常变化", "#0f766e", "#edf8f6"],
      ["03", "前置校验与可控输出", "引入阈值门控核验机制，保证响应准确且可回溯", "#c85a32", "#fdf3ee"],
    ];
    rows.forEach(([num, title, sub, acc, soft], i) => {
      const ry = y0 + i * 80;
      items.push(mkShape("roundrect", x0 + 52, ry, 388, 66, "#ffffff", "#cbd5e1", "", { rx: 8, sw: 1.1, z: 6, label: `并列卡·${title}` }));
      items.push(mkShape("roundrect", x0, ry + 11, 44, 44, acc, acc, num, { rx: 10, tc: "#ffffff", fs: 15, z: 10, label: `序号 ${num}` }));
      items.push(mkRaw(`色条·${num}`, x0 + 52, ry + 10, 4, 46, `<rect x="${x0 + 52}" y="${ry + 10}" width="4" height="46" rx="2" fill="${acc}"/>`, 12));
      items.push(mkTxt(title, x0 + 68, ry + 8, 356, 22, { fs: 13.5, bold: true, color: "#111827" }));
      items.push(mkTxt(sub, x0 + 68, ry + 34, 356, 22, { fs: 11, color: "#64748b" }));
      items.push(mkShape("pill", x0 + 382, ry + 12, 46, 20, soft, "none", `S${i + 1}`, { tc: acc, fs: 10.5, z: 14, label: `徽标 S${i + 1}` }));
    });
  } else if (presetId === "sa_hier") {
    // True Orthogonal Organization Tree (Top Root + Clean Horizontal Bus Bracket + 3 Branch Cards)
    const rootW = 190, rootH = 48, rx = cx - rootW / 2, ry = cy - 118;
    const busY = ry + rootH + 34, childY = busY + 34, cw = 152, ch = 82, gap = 22;
    const totalW = cw * 3 + gap * 2, startX = cx - totalW / 2;
    const centers = [0, 1, 2].map((i) => startX + i * (cw + gap) + cw / 2);

    // Crisp orthogonal bus tree lines (zero diagonal spider legs!)
    const busSvg = `<path d="M${cx},${ry + rootH} V${busY} M${centers[0]},${busY} H${centers[2]} M${centers[0]},${busY} V${childY - 6} M${centers[1]},${busY} V${childY - 6} M${centers[2]},${busY} V${childY - 6}" fill="none" stroke="#475569" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`
      + centers.map((bx) => `<polygon points="${bx},${childY} ${bx - 4.5},${childY - 7} ${bx + 4.5},${childY - 7}" fill="#475569"/>`).join("");
    items.push(mkRaw("正交树干连线", centers[0] - 6, ry + rootH, totalW, childY - ry - rootH + 4, busSvg, 8));
    items.push(mkShape("roundrect", rx, ry, rootW, rootH, "#1e3a5f", "#1e3a5f", "核心总控框架", { rx: 8, tc: "#ffffff", fs: 13.5, z: 12 }));

    const branches = [
      ["分支 A · 感知输入", "多通道传感采帧\n边缘实时降噪", "#1e3a5f", "#eff4fa"],
      ["分支 B · 核心算法", "跨模态特征对齐\n轻量量化推理", "#0f766e", "#edf8f6"],
      ["分支 C · 校验反馈", "确定性阈值门控\n人工复核回溯", "#c85a32", "#fdf3ee"],
    ];
    branches.forEach(([title, desc, acc, soft], i) => {
      const bx = startX + i * (cw + gap);
      items.push(mkShape("header_card", bx, childY, cw, ch, acc, acc, "", { op: 0.25, rx: 7, sw: 1.2, z: 10, label: title }));
      items.push(mkTxt(title, bx + 6, childY + 2, cw - 12, 22, { fs: 11.5, bold: true, color: acc, align: "middle" }));
      items.push(mkTxt(desc, bx + 8, childY + 30, cw - 16, 44, { fs: 11, color: "#475569", align: "middle" }));
      void soft;
    });
  } else if (presetId === "sa_cycle") {
    // True 4-Node Circular Closed-Loop Ring with Smooth Tangent Curved Arrows!
    const R = 112;
    const guideSvg = `<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="#cbd5e1" stroke-width="1.3" stroke-dasharray="5 4"/>`
      + `<circle cx="${cx}" cy="${cy}" r="42" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.2"/>`;
    items.push(mkRaw("循环轨道环", cx - R - 4, cy - R - 4, R * 2 + 8, R * 2 + 8, guideSvg, 4));
    items.push(mkTxt("协同\n循环", cx - 34, cy - 22, 68, 44, { fs: 12.5, bold: true, color: "#1e3a5f", align: "middle", z: 16 }));

    const nodes = [
      [cx, cy - R, "01 · 感知采集", "#1e3a5f", "#eff4fa"],
      [cx + R + 32, cy, "02 · 建模推理", "#0f766e", "#edf8f6"],
      [cx, cy + R, "03 · 核验评估", "#c85a32", "#fdf3ee"],
      [cx - R - 32, cy, "04 · 迭代优化", "#475569", "#f1f5f9"],
    ];
    const nw = 128, nh = 42;
    nodes.forEach(([nx, ny, title, acc, soft]) => {
      items.push(mkShape("pill", nx - nw / 2, ny - nh / 2, nw, nh, soft, acc, title, { sw: 1.5, tc: acc, fs: 12, z: 12 }));
    });
    // 4 Smooth clockwise curved arcs connecting adjacent nodes around the ring
    items.push(mkConn(cx + 68, cy - R + 10, cx + R + 22, cy - 26, { style: "curved", color: "#1e3a5f", curve: -26, label: "流向 1→2" }));
    items.push(mkConn(cx + R + 22, cy + 26, cx + 68, cy + R - 10, { style: "curved", color: "#0f766e", curve: -26, label: "流向 2→3" }));
    items.push(mkConn(cx - 68, cy + R - 10, cx - R - 22, cy + 26, { style: "curved", color: "#c85a32", curve: -26, label: "流向 3→4" }));
    items.push(mkConn(cx - R - 22, cy - 26, cx - 68, cy - R + 10, { style: "curved", color: "#475569", curve: -26, label: "流向 4→1" }));
  } else if (presetId === "sa_flow") {
    // True Flush Interlocking 4-Stage Process Chevrons (Flat Left Start + Interlocking Tips + Bottom Subtitles)
    const cw = 128, ch = 52, step = 112, startX = cx - (step * 3 + cw) / 2, fy = cy - 42;
    const stages = [
      ["01 数据输入", "原始采集与清洗", "#1e3a5f", "#eff4fa", "banner_tag"],
      ["02 特征编码", "多尺度空间映射", "#0f766e", "#edf8f6", "chevron_step"],
      ["03 融合推理", "跨模态权重交互", "#3b4992", "#f0f2fa", "chevron_step"],
      ["04 结果输出", "置信判别与溯源", "#c85a32", "#fdf3ee", "chevron_step"],
    ];
    stages.forEach(([title, sub, acc, soft, st], i) => {
      const sx = startX + i * step;
      items.push(mkShape(st, sx, fy, cw, ch, soft, acc, title, { sw: 1.5, tc: acc, fs: 12.5, z: 10 + i }));
      items.push(mkTxt(sub, sx + (i === 0 ? 4 : 12), fy + ch + 10, cw - 16, 22, { fs: 11, color: "#64748b", align: "middle" }));
    });
  } else if (presetId === "sa_pyramid") {
    // Exact Mathematical Continuous-Slope 4-Tier Pyramid (ZERO Jagged Overhangs + Clean Side Leader on Apex!)
    const W = 380, H = 248, topY = cy - H / 2 - 6, gap = 6;
    const tiers = [
      ["顶层战略决策", "目标定义与全局约束", "#1e3a5f", "#ffffff"],
      ["中层协同推理", "多模态融合与权重调度", "#0f766e", "#ffffff"],
      ["底层特征建模", "信号降噪、表征编码与对齐", "#3b82a6", "#ffffff"],
      ["物理硬件与感知基座", "端侧传感采集与本地低延迟缓存", "#dce8f5", "#1e3a5f"],
    ];
    const n = tiers.length, segH = (H - gap * (n - 1)) / n;
    tiers.forEach(([title, note, fill, tc], i) => {
      const y0 = topY + i * (segH + gap);
      const y1 = y0 + segH;
      const hw0 = (W / 2) * ((y0 - topY) / H);
      const hw1 = (W / 2) * ((y1 - topY) / H);
      const pts = i === 0
        ? `${cx},${y0.toFixed(1)} ${(cx + hw1).toFixed(1)},${y1.toFixed(1)} ${(cx - hw1).toFixed(1)},${y1.toFixed(1)}`
        : `${(cx - hw0).toFixed(1)},${y0.toFixed(1)} ${(cx + hw0).toFixed(1)},${y0.toFixed(1)} ${(cx + hw1).toFixed(1)},${y1.toFixed(1)} ${(cx - hw1).toFixed(1)},${y1.toFixed(1)}`;
      const polySvg = `<polygon points="${pts}" fill="${fill}" stroke="#ffffff" stroke-width="1.2" stroke-linejoin="round"/>`;
      items.push(mkRaw(`金字塔第 ${i + 1} 层`, cx - hw1, y0, hw1 * 2, segH, polySvg, 10 + i));
      const midY = (y0 + y1) / 2;
      if (i === 0) {
        // Apex is narrow: put clean horizontal leader callout on right so text NEVER overflows!
        const lx = cx + hw1 * 0.55 + 6;
        const ldr = `<circle cx="${lx.toFixed(1)}" cy="${(midY + 6).toFixed(1)}" r="3" fill="${fill}"/><line x1="${(lx + 4).toFixed(1)}" y1="${(midY + 6).toFixed(1)}" x2="${cx + 126}" y2="${(midY + 6).toFixed(1)}" stroke="${fill}" stroke-width="1.2"/>`;
        items.push(mkRaw("顶层引线", lx - 4, midY, 134, 14, ldr, 16));
        items.push(mkTxt(title, cx + 132, midY - 12, 126, 20, { fs: 12.5, bold: true, color: fill }));
        items.push(mkTxt(note, cx + 132, midY + 8, 144, 18, { fs: 10.5, color: "#64748b" }));
      } else {
        items.push(mkTxt(title, cx - hw1 + 14, midY - 11, hw1 * 2 - 28, 22, { fs: i === 1 ? 12 : 12.5, bold: true, color: tc, align: "middle", z: 20 }));
      }
    });
  } else {
    // True 2.5D Three-Tier Floating Perspective Architecture with Vertical Connectors & Layer Indices
    const deckW = 420, deckH = 68, lip = 8, dx = 22, x0 = cx - deckW / 2 + 24;
    const decks = [
      [cy - 116, "L3", "应用与决策层", ["状态可视化", "人工复核", "低延迟响应"], "#fdf3ee", "#f0c8b6", "#c85a32"],
      [cy - 20, "L2", "算法与推理层", ["特征对齐", "注意力融合", "确定性门控"], "#eff4fa", "#bed4ec", "#1e3a5f"],
      [cy + 76, "L1", "感知与硬件层", ["多路传感", "本地缓存", "边缘算力"], "#edf8f6", "#b6e2da", "#0f766e"],
    ];
    decks.forEach(([dy, code, lname, chips, topF, lipF, acc], idx) => {
      const slabSvg = `<polygon points="${x0 + dx},${dy} ${x0 + deckW - dx},${dy} ${x0 + deckW},${dy + deckH - lip} ${x0},${dy + deckH - lip}" fill="${topF}" stroke="${acc}" stroke-width="1.25" stroke-linejoin="round"/>`
        + `<polygon points="${x0},${dy + deckH - lip} ${x0 + deckW},${dy + deckH - lip} ${x0 + deckW},${dy + deckH} ${x0},${dy + deckH}" fill="${lipF}" stroke="${acc}" stroke-width="1.1" stroke-linejoin="round"/>`;
      items.push(mkRaw(`立体层·${lname}`, x0, dy, deckW, deckH, slabSvg, 6 + idx));
      items.push(mkTxt(code, x0 - 124, dy + 12, 30, 24, { fs: 15.5, bold: true, color: acc }));
      items.push(mkTxt(lname, x0 - 94, dy + 14, 88, 22, { fs: 12, bold: true, color: "#111827" }));
      chips.forEach((chLbl, ci) => {
        const chx = x0 + 44 + ci * 116;
        items.push(mkShape("roundrect", chx, dy + 16, 102, 30, "#ffffff", acc, chLbl, { rx: 5, sw: 1.1, tc: "#111827", fs: 11, z: 12 + idx }));
      });
    });
    // Vertical bidirectional inter-layer arrows
    items.push(mkConn(x0 + deckW / 2, cy + 74, x0 + deckW / 2, cy + 50, { color: "#0f766e", sw: 1.6, label: "L1→L2 上行" }));
    items.push(mkConn(x0 + deckW / 2, cy - 22, x0 + deckW / 2, cy - 46, { color: "#1e3a5f", sw: 1.6, label: "L2→L3 上行" }));
  }

  pushHistory();
  items.forEach((it) => sc.addedItems.push(it));
  APP.selectedIds = items.map((x) => x.id);
  commitChange();
  showToast(`已插入可拆改智能图形（共 ${items.length} 个独立元件）`);
}
