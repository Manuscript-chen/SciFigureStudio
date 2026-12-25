/* Pure SVG Geometry Generators for 32 Scientific Shapes, Arrow Markers, Semantic Slot Matcher & White-Key */

import { CONNECTOR_STYLES, SHAPES_CATALOG } from "/js/catalogs.js";
import { isSpecialConnector, renderSpecialConnectorMarkup } from "/js/connector-special.js";
import { renderCatalogIconMarkup } from "/js/icon-library.js";
import { isOpticsPrimitive, renderOpticsPrimitive } from "/js/optics-primitives.js";
import { FULL_SHAPE_SECTIONS, renderExtendedShape } from "/js/shapes-extended.js";
import { renderAtmosphericShape } from "/js/specimen-tools.js";
import { isSciSpecialShape, renderSciSpecialMarkup } from "/js/svg-icons.js";
import { renderWpsExtendedShape } from "/js/svg-wps-shapes.js";
import { APP, escAttr, hexRgba } from "/js/state.js";

export function buildShapeItem(id, shapeType, x, y, w, h) {
  let meta = null;
  for (const sec of FULL_SHAPE_SECTIONS) {
    const hit = sec.items.find((s) => s.id === shapeType);
    if (hit) { meta = hit; break; }
  }
  if (!meta) meta = SHAPES_CATALOG.find((s) => s.id === shapeType) || null;
  return {
    id, isAdded: true, addType: "shape",
    kind: ["rect", "roundrect", "dashed_frame", "double_frame", "divider_frame", "corners", "slab25d", "gossamer_diamond", "fade_slab_25d", "airspace_strata"].includes(shapeType) ? "plate" : "module",
    shapeType, label: `形状·${meta?.name || shapeType}`,
    x: Math.round(x), y: Math.round(y), w: Math.max(16, Math.round(w)), h: Math.max(16, Math.round(h)),
    rx: 8, rotate: 0, fillMode: "solid", fillHex: "#24496e", fillOpacity: ["gossamer_diamond", "fade_slab_25d", "airspace_strata", "geo_ellipsoid_3d"].includes(shapeType) ? 0.24 : 0.12, gradient: shapeType === "slab25d",
    strokeMode: ["gossamer_diamond", "fade_slab_25d", "soft_wide_arrow_up", "soft_wide_arrow_down"].includes(shapeType) ? "none" : "solid", strokeHex: "#24496e", strokeWidth: 1.4,
    strokeDash: shapeType === "dashed_frame" ? "6,4" : "none", zOffset: ["gossamer_diamond", "fade_slab_25d"].includes(shapeType) ? -8 : 5, locked: false,
  };
}

export function buildConnectorItem(id, x1, y1, x2, y2) {
  const cfg = APP.activeConnCfg || {};
  const preset = CONNECTOR_STYLES.find((c) => c.id === APP.activeConn) || {};
  const cStyle = cfg.conn || preset.conn || APP.activeConn || "straight";
  const cName = cfg.name || preset.name || "箭头";
  return {
    id, isAdded: true, addType: "connector", kind: "connector",
    connStyle: cStyle, label: `连线·${cName}`,
    x: Math.round(x1), y: Math.round(y1), x2: Math.round(x2), y2: Math.round(y2),
    midRatio: 0.5, curveOffset: 34, colorHex: "#1e3a5f", strokeWidth: Number(cfg.sw || preset.sw || 1.8),
    strokeDash: cfg.dash || preset.dash || (cStyle === "dashed_arrow" ? "6,4" : "none"),
    startMarker: cfg.startM || (cStyle === "bi_arrow" ? "arrow" : "none"),
    endMarker: cfg.endM ?? "arrow", zOffset: cStyle === "bridge_jump" ? 16 : 10, locked: false,
  };
}

export function ensureMarker(svgRoot, type, color, isStart, sizePx = 0) {
  if (!type || type === "none" || type === "keep") return "";
  const sz = Math.round(Math.max(6, Math.min(15, sizePx || 9.5)) * 10) / 10;
  const safe = `${type}_${(color || "#2563eb").replace(/[^a-zA-Z0-9]/g, "")}_${String(sz).replace(".", "p")}_${isStart ? "s" : "e"}`;
  const mid = `m_${safe}`;
  let defs = svgRoot.querySelector("defs");
  if (!defs) {
    defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    svgRoot.insertBefore(defs, svgRoot.firstChild);
  }
  if (!defs.querySelector(`#${mid}`)) {
    const mk = document.createElementNS("http://www.w3.org/2000/svg", "marker");
    mk.setAttribute("id", mid);
    mk.setAttribute("viewBox", "0 0 12 12");
    mk.setAttribute("refX", isStart ? "2" : "10");
    mk.setAttribute("refY", "6");
    mk.setAttribute("markerUnits", "userSpaceOnUse");
    mk.setAttribute("markerWidth", String(sz));
    mk.setAttribute("markerHeight", String(sz));
    mk.setAttribute("orient", "auto");
    let inner = "";
    if (type === "arrow") inner = `<path d="${isStart ? "M10,1.5 L1.5,6 L10,10.5 z" : "M1.5,1.5 L10.5,6 L1.5,10.5 z"}" fill="${color}"/>`;
    else if (type === "open_arrow") inner = `<path d="${isStart ? "M9.5,2 L2,6 L9.5,10 z" : "M2,2 L10,6 L2,10 z"}" fill="#ffffff" stroke="${color}" stroke-width="1.6"/>`;
    else if (type === "stealth") inner = `<path d="${isStart ? "M11,1.5 L1.5,6 L11,10.5 L8,6 z" : "M1,1.5 L10.5,6 L1,10.5 L4,6 z"}" fill="${color}"/>`;
    else if (type === "dot") inner = `<circle cx="6" cy="6" r="3.6" fill="${color}"/>`;
    else if (type === "diamond") inner = `<polygon points="6,1.5 10.5,6 6,10.5 1.5,6" fill="${color}"/>`;
    else if (type === "tbar") inner = `<line x1="6" y1="1.2" x2="6" y2="10.8" stroke="${color}" stroke-width="2.4" stroke-linecap="round"/>`;
    mk.innerHTML = inner;
    defs.appendChild(mk);
  }
  return `url(#${mid})`;
}

export function buildGradientDef(svgRoot, gid, col1, col2, op, angle) {
  let defs = svgRoot.querySelector("defs");
  if (!defs) {
    defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    svgRoot.insertBefore(defs, svgRoot.firstChild);
  }
  const old = defs.querySelector(`#${gid}`);
  if (old) old.remove();
  const c1 = col1 || "#2563eb";
  const c2 = col2 || c1;
  const isSingleHue = !col2 || col2.toLowerCase() === c1.toLowerCase();
  const op1 = isSingleHue ? Math.max(0.14, op * 0.62) : Math.max(0.14, op);
  const op2 = isSingleHue ? Math.min(0.95, op * 1.24) : Math.max(0.14, op);
  if (angle === "radial") {
    const rg = document.createElementNS("http://www.w3.org/2000/svg", "radialGradient");
    rg.setAttribute("id", gid);
    rg.setAttribute("cx", "50%"); rg.setAttribute("cy", "50%"); rg.setAttribute("r", "65%");
    rg.innerHTML = `<stop offset="0%" stop-color="${c1}" stop-opacity="${op1}"/><stop offset="100%" stop-color="${c2}" stop-opacity="${op2}"/>`;
    defs.appendChild(rg);
    return `url(#${gid})`;
  }
  const ang = Number(angle ?? 90);
  const coords = {
    0: ["0%", "50%", "100%", "50%"],
    45: ["0%", "0%", "100%", "100%"],
    90: ["50%", "0%", "50%", "100%"],
    135: ["100%", "0%", "0%", "100%"],
  }[ang] || ["50%", "0%", "50%", "100%"];
  const lg = document.createElementNS("http://www.w3.org/2000/svg", "linearGradient");
  lg.setAttribute("id", gid);
  lg.setAttribute("x1", coords[0]); lg.setAttribute("y1", coords[1]);
  lg.setAttribute("x2", coords[2]); lg.setAttribute("y2", coords[3]);
  lg.innerHTML = `<stop offset="0%" stop-color="${c1}" stop-opacity="${op1}"/><stop offset="100%" stop-color="${c2}" stop-opacity="${op2}"/>`;
  defs.appendChild(lg);
  return `url(#${gid})`;
}

export function renderShapeMarkup(svgRoot, item) {
  const { x, y, shapeType, fillHex, fillHex2, fillMode, gradAngle, fillOpacity, gradient, strokeHex, strokeMode, strokeWidth, strokeDash, rx } = item;
  const w = item.w ?? item.width ?? 90;
  const h = item.h ?? item.height ?? 56;
  const fCol = fillHex || "#1e56c5";
  const sCol = strokeMode === "none" ? "none" : (strokeHex || "#1e56c5");
  const op = fillOpacity ?? 0.14;
  const dash = strokeDash && strokeDash !== "none" ? `stroke-dasharray="${strokeDash}"` : "";
  const sw = strokeMode === "none" ? 0 : (strokeWidth ?? 1.6);
  const useGrad = fillMode === "gradient" || (fillMode !== "none" && fillMode !== "solid" && Boolean(gradient));

  let fillAttr = (fillMode === "none" || op <= 0.005) ? "none" : hexRgba(fCol, op);
  if (useGrad && op > 0.01) {
    fillAttr = buildGradientDef(svgRoot, `grad_${item.id}`, fCol, fillHex2 || "", op, gradAngle ?? 90);
  }

  let bodyMarkup = "";
  if (shapeType && (shapeType.startsWith("lu_") || shapeType.startsWith("ic_"))) {
    bodyMarkup = renderCatalogIconMarkup(shapeType, x, y, w, h, sCol === "none" ? fCol : sCol, sw || 1.7) || "";
  } else if (isOpticsPrimitive(shapeType)) {
    bodyMarkup = renderOpticsPrimitive(svgRoot, { ...item, w, h }) || "";
  } else if (isSciSpecialShape(shapeType)) {
    bodyMarkup = renderSciSpecialMarkup(shapeType, x, y, w, h, fCol, op, sCol === "none" ? fCol : sCol, sw || 1.6, item.subfigLabel || item.innerText || item.text || "");
  } else {
    bodyMarkup = renderAtmosphericShape(svgRoot, { ...item, w, h })
      || renderExtendedShape(shapeType, x, y, w, h, fillAttr, sCol, sw, dash, rx)
      || renderWpsExtendedShape(shapeType, x, y, w, h, fillAttr, sCol, sw, dash);
  }
  if (!bodyMarkup) {
    bodyMarkup = _renderCoreShapeBody(svgRoot, { ...item, w, h }, fillAttr, sCol, sw, dash, rx);
  }

  // Inner shape text (double-click any shape to edit text directly inside; skip built-in text specials)
  const builtInTextSpecials = ["table3", "scalebar", "legend_strip", "subfig_badge", "opt_reflection", "opt_optical_axis", "geo_angle_arc", "geo_normal_line", "geo_dimension", "geo_constraint"];
  const txt = builtInTextSpecials.includes(shapeType) ? "" : String(item.innerText || item.text || "").trim();
  if (txt) {
    const fs = item.fontSize || 12;
    const tCol = item.textColor || "#0f172a";
    const ff = escAttr(item.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif");
    const lns = txt.split("\n");
    const cx = x + w / 2, startY = y + h / 2 - ((lns.length - 1) * fs * 1.3) / 2 + fs * 0.35;
    const tspans = lns.length > 1
      ? lns.map((ln, i) => `<tspan x="${cx.toFixed(1)}" dy="${i === 0 ? 0 : Math.round(fs * 1.3)}">${escAttr(ln)}</tspan>`).join("")
      : escAttr(lns[0]);
    bodyMarkup += `<text x="${cx.toFixed(1)}" y="${startY.toFixed(1)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-weight="${item.bold !== false ? "600" : "400"}" fill="${tCol}" pointer-events="none">${tspans}</text>`;
  }
  return bodyMarkup;
}

function _renderCoreShapeBody(svgRoot, item, fillAttr, sCol, sw, dash, rx) {
  const { x, y, w, h, shapeType, fillHex, strokeDash } = item;
  const fCol = fillHex || "#1e3a5f";
  const op = item.fillOpacity ?? 0.14;
  const lipCol = sCol === "none" ? fCol : sCol;

  // Group 1: Basic geometry
  if (shapeType === "rect") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "pill") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(w, h) / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "ellipse") return `<ellipse cx="${x + w / 2}" cy="${y + h / 2}" rx="${w / 2}" ry="${h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "triangle") return `<polygon points="${x + w / 2},${y} ${x + w},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "trapezoid") {
    const dx = Math.min(26, w * 0.18);
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "pentagon") return `<polygon points="${x + w / 2},${y} ${x + w},${y + h * 0.38} ${x + w * 0.81},${y + h} ${x + w * 0.19},${y + h} ${x},${y + h * 0.38}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "hexagon") {
    const dx = Math.min(22, w * 0.2);
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h / 2} ${x + w - dx},${y + h} ${x + dx},${y + h} ${x},${y + h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }

  // Group 2: Flowchart & Cards
  if (shapeType === "diamond") return `<polygon points="${x + w / 2},${y} ${x + w},${y + h / 2} ${x + w / 2},${y + h} ${x},${y + h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "parallelogram") {
    const sk = Math.min(22, w * 0.18);
    return `<polygon points="${x + sk},${y} ${x + w},${y} ${x + w - sk},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "header_card") {
    const hh = Math.max(16, Math.min(26, h * 0.28));
    const r = rx ?? 7;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="#ffffff" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <path d="M${x},${y + r} A${r},${r} 0 0,1 ${x + r},${y} H${x + w - r} A${r},${r} 0 0,1 ${x + w},${y + r} V${y + hh} H${x} Z" fill="${hexRgba(fCol, Math.max(0.28, op + 0.18))}"/>`;
  }
  if (shapeType === "stacked_cards") {
    const off = Math.min(10, w * 0.08, h * 0.14);
    const r = rx ?? 6;
    return `<rect x="${x + off}" y="${y}" width="${w - off}" height="${h - off}" rx="${r}" fill="${hexRgba(fCol, op * 0.7)}" stroke="${sCol}" stroke-width="${sw * 0.85}" ${dash}/>
      <rect x="${x}" y="${y + off}" width="${w - off}" height="${h - off}" rx="${r}" fill="#ffffff" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <rect x="${x}" y="${y + off}" width="${w - off}" height="${h - off}" rx="${r}" fill="${fillAttr}" stroke="none"/>`;
  }
  if (shapeType === "doc_fold") {
    const f = Math.min(18, w * 0.22, h * 0.26);
    return `<path d="M${x},${y} H${x + w - f} L${x + w},${y + f} V${y + h} H${x} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <path d="M${x + w - f},${y} V${y + f} H${x + w}" fill="none" stroke="${sCol}" stroke-width="${sw * 0.9}"/>`;
  }
  if (shapeType === "subroutine") {
    const inset = Math.max(8, Math.min(18, w * 0.12));
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <line x1="${x + inset}" y1="${y}" x2="${x + inset}" y2="${y + h}" stroke="${sCol}" stroke-width="${sw}"/>
      <line x1="${x + w - inset}" y1="${y}" x2="${x + w - inset}" y2="${y + h}" stroke="${sCol}" stroke-width="${sw}"/>`;
  }
  if (shapeType === "dashed_frame") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx ?? 10}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-dasharray="${strokeDash && strokeDash !== "none" ? strokeDash : "6,4"}"/>`;
  if (shapeType === "corners") {
    const k = Math.min(20, w * 0.18, h * 0.24);
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${op > 0.02 ? hexRgba(fCol, op * 0.3) : "transparent"}" stroke="none"/>
      <path d="M${x},${y + k}V${y}h${k} M${x + w - k},${y}h${k}v${k} M${x},${y + h - k}v${k}h${k} M${x + w - k},${y + h}h${k}v${-k}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 2)}" stroke-linecap="round"/>`;
  }

  // Group 3: 3D & Scientific Operators
  if (shapeType === "slab25d") {
    const dx = Math.min(22, w * 0.06);
    const lip = Math.max(4, Math.min(7, h * 0.14));
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - lip} ${x},${y + h - lip}" fill="${fillAttr}" stroke="none"/>
      <rect x="${x}" y="${y + h - lip}" width="${w}" height="${lip}" rx="2" fill="${hexRgba(lipCol, 0.78)}"/>`;
  }
  if (shapeType === "cube3d") {
    const d = Math.min(18, w * 0.2, h * 0.25);
    return `<polygon points="${x + d},${y} ${x + w},${y} ${x + w - d},${y + d} ${x},${y + d}" fill="${hexRgba(fCol, Math.min(0.55, op + 0.14))}" stroke="${sCol}" stroke-width="${sw}"/>
      <rect x="${x}" y="${y + d}" width="${w - d}" height="${h - d}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}"/>
      <polygon points="${x + w - d},${y + d} ${x + w},${y} ${x + w},${y + h - d} ${x + w - d},${y + h}" fill="${hexRgba(fCol, Math.min(0.75, op + 0.28))}" stroke="${sCol}" stroke-width="${sw}"/>`;
  }
  if (shapeType === "layer_stack3d") {
    const sk = Math.min(20, w * 0.18);
    const sh = h * 0.28;
    const step = (h - sh) / 2;
    return [0, 1, 2].map((i) => {
      const yy = y + i * step;
      return `<polygon points="${x + sk},${yy} ${x + w},${yy} ${x + w - sk},${yy + sh} ${x},${yy + sh}" fill="${hexRgba(fCol, Math.min(0.8, op + i * 0.12))}" stroke="${sCol}" stroke-width="${sw * 0.9}"/>`;
    }).join("");
  }
  if (shapeType === "cylinder") {
    const ry = Math.min(12, h * 0.2);
    return `<path d="M${x},${y + ry} V${y + h - ry} A${w / 2},${ry} 0 0,0 ${x + w},${y + h - ry} V${y + ry}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <ellipse cx="${x + w / 2}" cy="${y + ry}" rx="${w / 2}" ry="${ry}" fill="${hexRgba(fCol, Math.min(0.6, op + 0.12))}" stroke="${sCol}" stroke-width="${sw}"/>`;
  }
  if (shapeType === "cloud") {
    return `<path d="M${x + w * 0.24},${y + h * 0.84} H${x + w * 0.78} C${x + w * 0.96},${y + h * 0.84} ${x + w * 0.98},${y + h * 0.48} ${x + w * 0.82},${y + h * 0.44} C${x + w * 0.8},${y + h * 0.14} ${x + w * 0.44},${y + h * 0.08} ${x + w * 0.34},${y + h * 0.32} C${x + w * 0.16},${y + h * 0.26} ${x + w * 0.04},${y + h * 0.48} ${x + w * 0.12},${y + h * 0.66} C${x + w * 0.06},${y + h * 0.78} ${x + w * 0.14},${y + h * 0.84} ${x + w * 0.24},${y + h * 0.84} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "op_plus" || shapeType === "op_mul" || shapeType === "op_sigma") {
    const cx = x + w / 2, cy = y + h / 2, r = Math.min(w, h) / 2;
    const arm = r * 0.52;
    let sym = `<path d="M${cx},${cy - arm} V${cy + arm} M${cx - arm},${cy} H${cx + arm}" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round"/>`;
    if (shapeType === "op_mul") {
      const d = arm * 0.78;
      sym = `<path d="M${cx - d},${cy - d} L${cx + d},${cy + d} M${cx + d},${cy - d} L${cx - d},${cy + d}" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round"/>`;
    } else if (shapeType === "op_sigma") {
      const a = arm * 0.85;
      sym = `<path d="M${cx + a * 0.8},${cy - a} H${cx - a * 0.8} L${cx + a * 0.15},${cy} L${cx - a * 0.8},${cy + a} H${cx + a * 0.8}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linejoin="round" stroke-linecap="round"/>`;
    }
    return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}"/>${sym}`;
  }

  // Group 4: Braces & Callouts
  if (shapeType === "brace_l" || shapeType === "brace_r") {
    const dir = shapeType === "brace_l" ? 1 : -1;
    const bx = dir > 0 ? x + w : x;
    const mx = dir > 0 ? x + w * 0.45 : x + w * 0.55;
    const tip = dir > 0 ? x : x + w;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>
      <path d="M${bx},${y} Q${mx},${y} ${mx},${y + h * 0.25} L${mx},${y + h * 0.4} Q${mx},${y + h * 0.5} ${tip},${y + h * 0.5} Q${mx},${y + h * 0.5} ${mx},${y + h * 0.6} L${mx},${y + h * 0.75} Q${mx},${y + h} ${bx},${y + h}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round"/>`;
  }
  if (shapeType === "brace_t") {
    const my = y + h * 0.52;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>
      <path d="M${x},${y + h} Q${x},${my} ${x + w * 0.22},${my} L${x + w * 0.42},${my} Q${x + w * 0.5},${my} ${x + w * 0.5},${y} Q${x + w * 0.5},${my} ${x + w * 0.58},${my} L${x + w * 0.78},${my} Q${x + w},${my} ${x + w},${y + h}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round"/>`;
  }
  if (shapeType === "callout") {
    const bh = h * 0.76, r = Math.min(8, rx ?? 6);
    return `<path d="M${x + r},${y} H${x + w - r} A${r},${r} 0 0,1 ${x + w},${y + r} V${y + bh - r} A${r},${r} 0 0,1 ${x + w - r},${y + bh} H${x + w * 0.34} L${x + w * 0.16},${y + h} V${y + bh} H${x + r} A${r},${r} 0 0,1 ${x},${y + bh - r} V${y + r} A${r},${r} 0 0,1 ${x + r},${y} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "banner_tag") {
    const tip = Math.min(20, w * 0.22);
    return `<polygon points="${x},${y} ${x + w - tip},${y} ${x + w},${y + h / 2} ${x + w - tip},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "chevron_step") {
    const tip = Math.min(20, w * 0.22);
    return `<polygon points="${x},${y} ${x + w - tip},${y} ${x + w},${y + h / 2} ${x + w - tip},${y + h} ${x},${y + h} ${x + tip},${y + h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "wide_bi_arrow") {
    const hd = Math.min(24, w * 0.24), sh = h * 0.26;
    return `<polygon points="${x},${y + h / 2} ${x + hd},${y} ${x + hd},${y + sh} ${x + w - hd},${y + sh} ${x + w - hd},${y} ${x + w},${y + h / 2} ${x + w - hd},${y + h} ${x + w - hd},${y + h - sh} ${x + hd},${y + h - sh} ${x + hd},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "cycle_arc") {
    const cx = x + w / 2, cy = y + h / 2, r = Math.max(8, Math.min(w, h) * 0.42);
    const sx = cx + r * 0.72, sy = cy - r * 0.68;
    const ex = cx + r * 0.85, ey = cy + r * 0.52;
    const mE = ensureMarker(svgRoot, "arrow", sCol, false);
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>
      <path d="M${sx.toFixed(1)},${sy.toFixed(1)} A${r.toFixed(1)},${r.toFixed(1)} 0 1,0 ${ex.toFixed(1)},${ey.toFixed(1)}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 2)}" stroke-linecap="round" ${dash} marker-end="${mE}"/>`;
  }

  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx ?? 8}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
}

export function renderConnectorMarkup(svgRoot, item) {
  const { x: x1, y: y1, x2, y2, connStyle, colorHex, strokeWidth } = item;
  const col = colorHex || "#1e3a5f";
  const sw = strokeWidth || 1.8;
  const effDash = item.strokeDash && item.strokeDash !== "none"
    ? item.strokeDash
    : (connStyle === "dashed_arrow" ? "6,4" : "");
  const dash = effDash ? `stroke-dasharray="${effDash}"` : "";
  const effStart = item.startMarker ?? (connStyle === "bi_arrow" ? "arrow" : "none");
  const effEnd = item.endMarker ?? "arrow";
  const mkSz = Number(item.markerSize) || Math.max(6.8, Math.min(13.5, 5.0 + sw * 2.5));
  const mS = ensureMarker(svgRoot, effStart, col, true, mkSz);
  const mE = ensureMarker(svgRoot, effEnd, col, false, mkSz);
  const msAttr = mS ? `marker-start="${mS}"` : "";
  const meAttr = mE ? `marker-end="${mE}"` : "";
  if (isSpecialConnector(connStyle)) {
    return renderSpecialConnectorMarkup(item, col, sw, effDash, dash, msAttr, meAttr);
  }

  if (Array.isArray(item.waypoints) && item.waypoints.length >= 2 && !(connStyle === "curved" && item.waypoints.length <= 2)) {
    const pts = item.waypoints.map((p) => [Number(p[0]) || 0, Number(p[1]) || 0]);
    let d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
    if ((connStyle === "spline" || item.smooth) && pts.length >= 3) {
      for (let i = 0; i < pts.length - 1; i++) {
        const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
        const c1x = p1[0] + (p2[0] - p0[0]) / 6, c1y = p1[1] + (p2[1] - p0[1]) / 6;
        const c2x = p2[0] - (p3[0] - p1[0]) / 6, c2y = p2[1] - (p3[1] - p1[1]) / 6;
        d += ` C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
      }
    } else {
      const r = Number(item.cornerRadius ?? 6);
      for (let i = 1; i < pts.length - 1; i++) {
        const [px, py] = pts[i - 1], [cx, cy] = pts[i], [nx, ny] = pts[i + 1];
        const d1 = Math.hypot(cx - px, cy - py), d2 = Math.hypot(nx - cx, ny - cy);
        const rad = Math.min(r, d1 * 0.4, d2 * 0.4);
        if (rad > 1.2) {
          const ax = cx - ((cx - px) / d1) * rad, ay = cy - ((cy - py) / d1) * rad;
          const bx = cx + ((nx - cx) / d2) * rad, by = cy + ((ny - cy) / d2) * rad;
          d += ` L${ax.toFixed(1)},${ay.toFixed(1)} Q${cx.toFixed(1)},${cy.toFixed(1)} ${bx.toFixed(1)},${by.toFixed(1)}`;
        } else {
          d += ` L${cx.toFixed(1)},${cy.toFixed(1)}`;
        }
      }
      const last = pts[pts.length - 1];
      d += ` L${last[0].toFixed(1)},${last[1].toFixed(1)}`;
    }
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linejoin="round" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${d}" fill="none" stroke="transparent" stroke-width="16"/>`;
  }
  if (connStyle === "elbow") {
    const mr = item.midRatio ?? 0.5;
    const dx = Math.abs(x2 - x1), dy = Math.abs(y2 - y1);
    const d = dx >= dy
      ? `M${x1},${y1} L${(x1 + (x2 - x1) * mr).toFixed(1)},${y1} L${(x1 + (x2 - x1) * mr).toFixed(1)},${y2} L${x2},${y2}`
      : `M${x1},${y1} L${x1},${(y1 + (y2 - y1) * mr).toFixed(1)} L${x2},${(y1 + (y2 - y1) * mr).toFixed(1)} L${x2},${y2}`;
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linejoin="round" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${d}" fill="none" stroke="transparent" stroke-width="16"/>`;
  }
  if (connStyle === "curved" || connStyle === "spline") {
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    if (Number.isFinite(Number(item.c1dx)) && Number.isFinite(Number(item.c2dx))) {
      const c1x = x1 + Number(item.c1dx), c1y = y1 + Number(item.c1dy), c2x = x2 + Number(item.c2dx), c2y = y2 + Number(item.c2dy);
      const dc = `M${x1},${y1} C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${x2},${y2}`;
      return `<path d="${dc}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${dc}" fill="none" stroke="transparent" stroke-width="16"/>`;
    }
    let cx = Number(item.ctrlX), cy = Number(item.ctrlY);
    if (!Number.isFinite(cx) || !Number.isFinite(cy)) {
      const off = Number(item.curveOffset ?? 36);
      const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 1);
      let nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
      const arch = String(item.curveArch || "").toLowerCase();
      const mag = Math.abs(off) || 36;
      if (arch === "up") {
        if (ny > 0) { nx = -nx; ny = -ny; }
        cx = mx + nx * mag; cy = my + ny * mag;
      } else if (arch === "down") {
        if (ny < 0) { nx = -nx; ny = -ny; }
        cx = mx + nx * mag; cy = my + ny * mag;
      } else if (arch === "left") {
        if (nx > 0) { nx = -nx; ny = -ny; }
        cx = mx + nx * mag; cy = my + ny * mag;
      } else if (arch === "right") {
        if (nx < 0) { nx = -nx; ny = -ny; }
        cx = mx + nx * mag; cy = my + ny * mag;
      } else {
        cx = mx + nx * off; cy = my + ny * off;
      }
    }
    const d = `M${x1},${y1} Q${cx.toFixed(1)},${cy.toFixed(1)} ${x2},${y2}`;
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${d}" fill="none" stroke="transparent" stroke-width="16"/>`;
  }
  if (connStyle === "curved_block") {
    const off = item.curveOffset ?? 38;
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 16);
    const nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
    const cx = mx + nx * off, cy = my + ny * off;
    const w0 = Math.max(2.5, sw * 0.55), w1 = Math.max(4.5, sw * 1.15);
    const hdLen = Math.min(len * 0.34, Math.max(11, sw * 2.8));
    const hdHalf = Math.max(w1 * 1.85, 8);
    // Tangent near endpoint t = 0.85 -> 1.0
    const tx0 = x2 - cx, ty0 = y2 - cy;
    const tlen = Math.max(Math.hypot(tx0, ty0), 1);
    const ux = tx0 / tlen, uy = ty0 / tlen;
    const pnx = -uy, pny = ux;
    const bx = x2 - ux * hdLen, by = y2 - uy * hdLen;
    const sdx = cx - x1, sdy = cy - y1, slen = Math.max(Math.hypot(sdx, sdy), 1);
    const snx = -sdy / slen, sny = sdx / slen;
    const d = `M${(x1 + snx * w0).toFixed(1)},${(y1 + sny * w0).toFixed(1)} `
      + `Q${(cx + nx * (w0 + w1) * 0.55).toFixed(1)},${(cy + ny * (w0 + w1) * 0.55).toFixed(1)} ${(bx + pnx * w1).toFixed(1)},${(by + pny * w1).toFixed(1)} `
      + `L${(bx + pnx * hdHalf).toFixed(1)},${(by + pny * hdHalf).toFixed(1)} L${x2.toFixed(1)},${y2.toFixed(1)} `
      + `L${(bx - pnx * hdHalf).toFixed(1)},${(by - pny * hdHalf).toFixed(1)} L${(bx - pnx * w1).toFixed(1)},${(by - pny * w1).toFixed(1)} `
      + `Q${(cx - nx * (w0 + w1) * 0.55).toFixed(1)},${(cy - ny * (w0 + w1) * 0.55).toFixed(1)} ${(x1 - snx * w0).toFixed(1)},${(y1 - sny * w0).toFixed(1)} Z`;
    return `<path d="${d}" fill="${col}" fill-opacity="${item.opacity ?? 0.92}" stroke="none"/>`;
  }
  if (connStyle === "block_arrow" || connStyle === "solid_block_arrow" || connStyle === "double_chevron") {
    const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 14);
    const ang = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;
    const th = Math.min(Math.max(5.5, sw * 2.4), len * 0.44);
    if (connStyle === "block_arrow" || connStyle === "solid_block_arrow") {
      const head = Math.min(18, len * 0.42);
      const wing = th * 0.92;
      const pts = `0,${-th / 2} ${len - head},${-th / 2} ${len - head},${-wing} ${len},0 ${len - head},${wing} ${len - head},${th / 2} 0,${th / 2}`;
      const fCol = connStyle === "solid_block_arrow" ? col : hexRgba(col, 0.22);
      const sAttr = connStyle === "solid_block_arrow" ? `stroke="none"` : `stroke="${col}" stroke-width="1.4"`;
      return `<g transform="translate(${x1},${y1}) rotate(${ang.toFixed(2)})"><polygon points="${pts}" fill="${fCol}" ${sAttr}/></g>`;
    }
    const cw = Math.min(16, len * 0.32);
    return `<g transform="translate(${x1},${y1}) rotate(${ang.toFixed(2)})">
      <path d="M0,${-th * 0.8} L${cw},0 L0,${th * 0.8} H${cw * 0.55} L${cw * 1.55},0 L${cw * 0.55},${-th * 0.8} Z" fill="${hexRgba(col, 0.55)}"/>
      <path d="M${cw * 1.1},${-th * 0.8} L${cw * 2.1},0 L${cw * 1.1},${th * 0.8} H${cw * 1.65} L${cw * 2.65},0 L${cw * 1.65},${-th * 0.8} Z" fill="${col}"/>
    </g>`;
  }
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
    <line data-hit-pad="1" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="transparent" stroke-width="16"/>`;
}

export function getManifestVecSvg(vid) {
  if (!vid || !APP.payload) return "";
  const vecs = (APP.payload.slotManifest && APP.payload.slotManifest.vectors) || {};
  const cleanId = vid.startsWith("vec:") ? vid.slice(4) : vid;
  for (const list of Object.values(vecs)) {
    for (const v of (list || [])) if (v && (v.id === vid || v.id === cleanId) && v.svg) return v.svg;
  }
  return "";
}

function isAspectCompatible(a, b) {
  if (!(a > 0 && b > 0)) return true;
  if ((a < 0.45 && b > 1.25) || (a > 2.2 && b < 0.65)) return false;
  return Math.max(a / b, b / a) <= 2.6;
}

export function inferSlot(blk) {
  if (!blk || blk.isAdded || blk.isAiRegion || ["text", "plate", "connector", "formula"].includes(blk.kind)) return "";
  const raw = `${blk.label || ""} ${blk.group || ""} ${blk.id || ""}`;
  if (/^(?:step\s*\d|0[1-9]\s|规则\s*\d)/i.test((blk.label || "").trim())) return "";
  const rules = (APP.payload.slotManifest && APP.payload.slotManifest.slotRules) || [];
  for (const r of rules) {
    if (!r || !r.slot || !r.pattern) continue;
    try {
      if (new RegExp(r.pattern, "i").test(raw)) return r.slot;
    } catch (err) {
      console.warn("Invalid manifest regex rule:", r.pattern, err);
    }
  }
  return "";
}

export function getSlotCandidates(blk) {
  const out = [];
  const seen = new Set();
  const slot = inferSlot(blk);
  if (!slot || !APP.payload) return out;
  const manifest = APP.payload.slotManifest || {};
  const assetMeta = {};
  for (const [k, v] of Object.entries(manifest.assets || {})) assetMeta[k.toLowerCase()] = v;
  const bb = APP.bboxMap[blk.id];
  const blkAR = bb && bb.height > 2 ? bb.width / bb.height : 0;

  for (const a of (APP.payload.rasterAssets || [])) {
    const m = assetMeta[(a.name || "").toLowerCase()];
    if (!m) continue;
    const hit = m.slot === slot || (Array.isArray(m.alsoSlots) && m.alsoSlots.includes(slot));
    const lbl = m.zh || a.name;
    const candAR = a.h > 0 ? a.w / a.h : 0;
    if (hit && isAspectCompatible(blkAR, candAR) && !seen.has(a.id) && !seen.has(lbl)) {
      seen.add(a.id); seen.add(lbl);
      out.push({ id: a.id, name: lbl, label: lbl, aname: `实图:${lbl}`, dataUri: a.dataUri, preview: `<img src="${a.dataUri}" alt=""/>` });
    }
  }
  for (const v of ((manifest.vectors || {})[slot] || [])) {
    if (!v || !v.id || !v.svg || seen.has(v.id)) continue;
    const vbM = v.svg.match(/viewBox=["']([^"']+)["']/);
    let candAR = 0;
    if (vbM) {
      const p = vbM[1].trim().split(/[\s,]+/).map(Number);
      if (p.length >= 4 && p[3] > 0) candAR = p[2] / p[3];
    }
    if (!isAspectCompatible(blkAR, candAR)) continue;
    seen.add(v.id);
    const vLbl = v.label || v.id;
    out.push({ id: v.id, name: vLbl, label: vLbl, aname: `矢量:${vLbl}`, svg: v.svg, preview: v.svg });
  }
  return out;
}

export function keyWhiteDataUri(dataUri, cb) {
  const prom = new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const w = Math.min(img.naturalWidth || 400, 900);
      const h = Math.round((img.naturalHeight || 400) * (w / Math.max(img.naturalWidth || 1, 1)));
      const cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      const ctx = cv.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);
      const idata = ctx.getImageData(0, 0, w, h);
      const d = idata.data;
      const isW = (i) => d[i + 3] < 20 || (Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) < 28 && Math.min(d[i], d[i + 1], d[i + 2]) >= 224);
      const vis = new Uint8Array(w * h);
      const st = [];
      for (let x = 0; x < w; x++) {
        if (isW(x * 4)) { vis[x] = 1; st.push(x); }
        const b0 = (h - 1) * w + x;
        if (isW(b0 * 4)) { vis[b0] = 1; st.push(b0); }
      }
      for (let y = 0; y < h; y++) {
        const l0 = y * w, r0 = y * w + w - 1;
        if (!vis[l0] && isW(l0 * 4)) { vis[l0] = 1; st.push(l0); }
        if (!vis[r0] && isW(r0 * 4)) { vis[r0] = 1; st.push(r0); }
      }
      while (st.length) {
        const p = st.pop();
        d[p * 4 + 3] = 0;
        const x = p % w, y = (p - x) / w;
        for (const np of [x > 0 ? p - 1 : -1, x + 1 < w ? p + 1 : -1, y > 0 ? p - w : -1, y + 1 < h ? p + w : -1]) {
          if (np >= 0 && !vis[np] && isW(np * 4)) { vis[np] = 1; st.push(np); }
        }
      }
      ctx.putImageData(idata, 0, 0);
      const out = cv.toDataURL("image/png");
      if (typeof cb === "function") cb(out);
      resolve(out);
    };
    img.onerror = () => {
      if (typeof cb === "function") cb(dataUri);
      resolve(dataUri);
    };
    img.src = dataUri;
  });
  return prom;
}
