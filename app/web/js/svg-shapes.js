/* Pure SVG Geometry Generators, Arrow Markers, Semantic Slot Matcher & White-Key Transparency */

import { APP, hexRgba } from "/js/state.js";

export function ensureMarker(svgRoot, type, color, isStart) {
  if (!type || type === "none" || type === "keep") return "";
  const safe = `${type}_${(color || "#2563eb").replace(/[^a-zA-Z0-9]/g, "")}_${isStart ? "s" : "e"}`;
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
    mk.setAttribute("markerWidth", "11");
    mk.setAttribute("markerHeight", "11");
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

export function renderShapeMarkup(svgRoot, item) {
  const { x, y, w, h, shapeType, fillHex, fillOpacity, gradient, strokeHex, strokeWidth, strokeDash, rx } = item;
  const fCol = fillHex || "#2563eb";
  const sCol = strokeHex || "#2563eb";
  const op = fillOpacity ?? 0.14;
  const dash = strokeDash && strokeDash !== "none" ? `stroke-dasharray="${strokeDash}"` : "";
  const sw = strokeWidth ?? 1.6;
  let fillAttr = op <= 0.005 ? "none" : hexRgba(fCol, op);

  if (gradient && op > 0.01) {
    const gid = `grad_${item.id}`;
    let defs = svgRoot.querySelector("defs");
    if (!defs) {
      defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
      svgRoot.insertBefore(defs, svgRoot.firstChild);
    }
    const old = defs.querySelector(`#${gid}`);
    if (old) old.remove();
    const lg = document.createElementNS("http://www.w3.org/2000/svg", "linearGradient");
    lg.setAttribute("id", gid);
    lg.setAttribute("x1", "0"); lg.setAttribute("y1", "0"); lg.setAttribute("x2", "0"); lg.setAttribute("y2", "1");
    lg.innerHTML = `<stop offset="0%" stop-color="${fCol}" stop-opacity="${Math.max(0.03, op * 0.25)}"/><stop offset="100%" stop-color="${fCol}" stop-opacity="${Math.min(0.85, op * 1.35)}"/>`;
    defs.appendChild(lg);
    fillAttr = `url(#${gid})`;
  }

  if (shapeType === "rect") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "ellipse") return `<ellipse cx="${x + w / 2}" cy="${y + h / 2}" rx="${w / 2}" ry="${h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "dashed_frame") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx ?? 10}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" stroke-dasharray="${strokeDash && strokeDash !== "none" ? strokeDash : "6,4"}"/>`;
  if (shapeType === "corners") {
    const k = Math.min(20, w * 0.18, h * 0.24);
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${op > 0.02 ? hexRgba(fCol, op * 0.3) : "transparent"}" stroke="none"/>
      <path d="M${x},${y + k}V${y}h${k} M${x + w - k},${y}h${k}v${k} M${x},${y + h - k}v${k}h${k} M${x + w - k},${y + h}h${k}v${-k}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 2)}" stroke-linecap="round"/>`;
  }
  if (shapeType === "diamond") return `<polygon points="${x + w / 2},${y} ${x + w},${y + h / 2} ${x + w / 2},${y + h} ${x},${y + h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  if (shapeType === "parallelogram") {
    const sk = Math.min(22, w * 0.18);
    return `<polygon points="${x + sk},${y} ${x + w},${y} ${x + w - sk},${y + h} ${x},${y + h}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "hexagon") {
    const dx = Math.min(22, w * 0.2);
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h / 2} ${x + w - dx},${y + h} ${x + dx},${y + h} ${x},${y + h / 2}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "slab25d") {
    const dx = Math.min(22, w * 0.06);
    const lip = Math.max(4, Math.min(7, h * 0.14));
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - lip} ${x},${y + h - lip}" fill="${fillAttr}" stroke="none"/>
      <rect x="${x}" y="${y + h - lip}" width="${w}" height="${lip}" rx="2" fill="${hexRgba(sCol, 0.78)}"/>`;
  }
  if (shapeType === "cylinder") {
    const ry = Math.min(12, h * 0.2);
    return `<path d="M${x},${y + ry} V${y + h - ry} A${w / 2},${ry} 0 0,0 ${x + w},${y + h - ry} V${y + ry}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>
      <ellipse cx="${x + w / 2}" cy="${y + ry}" rx="${w / 2}" ry="${ry}" fill="${hexRgba(fCol, Math.min(0.6, op + 0.12))}" stroke="${sCol}" stroke-width="${sw}"/>`;
  }
  if (shapeType === "cloud") {
    return `<path d="M${x + w * 0.24},${y + h * 0.84} H${x + w * 0.78} C${x + w * 0.96},${y + h * 0.84} ${x + w * 0.98},${y + h * 0.48} ${x + w * 0.82},${y + h * 0.44} C${x + w * 0.8},${y + h * 0.14} ${x + w * 0.44},${y + h * 0.08} ${x + w * 0.34},${y + h * 0.32} C${x + w * 0.16},${y + h * 0.26} ${x + w * 0.04},${y + h * 0.48} ${x + w * 0.12},${y + h * 0.66} C${x + w * 0.06},${y + h * 0.78} ${x + w * 0.14},${y + h * 0.84} ${x + w * 0.24},${y + h * 0.84} Z" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
  }
  if (shapeType === "brace_l" || shapeType === "brace_r") {
    const dir = shapeType === "brace_l" ? 1 : -1;
    const bx = dir > 0 ? x + w : x;
    const mx = dir > 0 ? x + w * 0.45 : x + w * 0.55;
    const tip = dir > 0 ? x : x + w;
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" stroke="none"/>
      <path d="M${bx},${y} Q${mx},${y} ${mx},${y + h * 0.25} L${mx},${y + h * 0.4} Q${mx},${y + h * 0.5} ${tip},${y + h * 0.5} Q${mx},${y + h * 0.5} ${mx},${y + h * 0.6} L${mx},${y + h * 0.75} Q${mx},${y + h} ${bx},${y + h}" fill="none" stroke="${sCol}" stroke-width="${Math.max(sw, 1.8)}" stroke-linecap="round"/>`;
  }
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx ?? 8}" fill="${fillAttr}" stroke="${sCol}" stroke-width="${sw}" ${dash}/>`;
}

export function renderConnectorMarkup(svgRoot, item) {
  const { x: x1, y: y1, x2, y2, connStyle, colorHex, strokeWidth, strokeDash, startMarker, endMarker } = item;
  const col = colorHex || "#2563eb";
  const sw = strokeWidth || 2;
  const dash = strokeDash && strokeDash !== "none" ? `stroke-dasharray="${strokeDash}"` : "";
  const mS = ensureMarker(svgRoot, startMarker, col, true);
  const mE = ensureMarker(svgRoot, endMarker, col, false);
  const msAttr = mS ? `marker-start="${mS}"` : "";
  const meAttr = mE ? `marker-end="${mE}"` : "";

  if (connStyle === "elbow") {
    const mr = item.midRatio ?? 0.5;
    const dx = Math.abs(x2 - x1), dy = Math.abs(y2 - y1);
    const d = dx >= dy
      ? `M${x1},${y1} L${(x1 + (x2 - x1) * mr).toFixed(1)},${y1} L${(x1 + (x2 - x1) * mr).toFixed(1)},${y2} L${x2},${y2}`
      : `M${x1},${y1} L${x1},${(y1 + (y2 - y1) * mr).toFixed(1)} L${x2},${(y1 + (y2 - y1) * mr).toFixed(1)} L${x2},${y2}`;
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linejoin="round" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${d}" fill="none" stroke="transparent" stroke-width="16"/>`;
  }
  if (connStyle === "curved") {
    const off = item.curveOffset ?? 36;
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 1);
    const nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
    const cx = mx + nx * off, cy = my + ny * off;
    const d = `M${x1},${y1} Q${cx.toFixed(1)},${cy.toFixed(1)} ${x2},${y2}`;
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" ${dash} ${msAttr} ${meAttr}/>
      <path data-hit-pad="1" d="${d}" fill="none" stroke="transparent" stroke-width="16"/>`;
  }
  if (connStyle === "block_arrow" || connStyle === "double_chevron") {
    const len = Math.max(Math.hypot(x2 - x1, y2 - y1), 20);
    const ang = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;
    const th = Math.max(8, sw * 4.5);
    if (connStyle === "block_arrow") {
      const head = Math.min(18, len * 0.35);
      const pts = `0,${-th / 2} ${len - head},${-th / 2} ${len - head},${-th} ${len},0 ${len - head},${th} ${len - head},${th / 2} 0,${th / 2}`;
      return `<g transform="translate(${x1},${y1}) rotate(${ang.toFixed(2)})"><polygon points="${pts}" fill="${hexRgba(col, 0.22)}" stroke="${col}" stroke-width="1.5"/></g>`;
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
  if (!blk || blk.isAdded || blk.isAiRegion || ["text", "plate", "connector"].includes(blk.kind)) return "";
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
      out.push({ id: a.id, label: lbl, aname: `实图:${lbl}`, preview: `<img src="${a.dataUri}" alt=""/>` });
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
    out.push({ id: v.id, label: v.label || v.id, aname: `矢量:${v.label || v.id}`, preview: v.svg });
  }
  return out;
}

export function keyWhiteDataUri(dataUri, cb) {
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
    cb(cv.toDataURL("image/png"));
  };
  img.src = dataUri;
}
