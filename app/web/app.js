/* SciFigureStudio — WPS-Grade Human + Zero-API AI Co-Working Canvas Engine */
"use strict";

// =========================================================================
// Catalogs: 12 Scientific Shapes, 5 Connectors, 7 Markers, Palettes, Fonts
// =========================================================================
const SHAPES_CATALOG = [
  { id: "rect", name: "矩形", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "roundrect", name: "圆角框", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "ellipse", name: "椭圆/圆", icon: `<svg viewBox="0 0 44 28"><ellipse cx="22" cy="14" rx="16" ry="9" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "dashed_frame", name: "虚线分组框", icon: `<svg viewBox="0 0 44 28"><rect x="5" y="4" width="34" height="20" rx="5" fill="#f8fafc" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="4 2.5"/></svg>` },
  { id: "corners", name: "开放四角标", icon: `<svg viewBox="0 0 44 28"><path d="M6,11V5h6 M32,5h6v6 M6,17v6h6 M32,23h6v-6" fill="none" stroke="#2563eb" stroke-width="1.8"/></svg>` },
  { id: "diamond", name: "菱形判断", icon: `<svg viewBox="0 0 44 28"><polygon points="22,3 38,14 22,25 6,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "parallelogram", name: "输入输出", icon: `<svg viewBox="0 0 44 28"><polygon points="11,5 39,5 33,23 5,23" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "hexagon", name: "六边形核", icon: `<svg viewBox="0 0 44 28"><polygon points="12,5 32,5 39,14 32,23 12,23 5,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "slab25d", name: "2.5D 托台", icon: `<svg viewBox="0 0 44 28"><polygon points="10,8 34,8 40,20 4,20" fill="#bfdbfe"/><rect x="4" y="20" width="36" height="3.5" fill="#2563eb"/></svg>` },
  { id: "cylinder", name: "圆柱存储", icon: `<svg viewBox="0 0 44 28"><path d="M11,8v12c0,2.8 4.9,5 11,5s11-2.2 11-5V8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><ellipse cx="22" cy="8" rx="11" ry="4" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5"/></svg>` },
  { id: "cloud", name: "云端轮廓", icon: `<svg viewBox="0 0 44 28"><path d="M13,22h19a6,6 0 0,0 1-11.9A8,8 0 0,0 17.5,8a6.5,6.5 0 0,0-5.5,6.4A5,5 0 0,0 13,22z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
  { id: "brace_l", name: "花括号 {", icon: `<svg viewBox="0 0 44 28"><path d="M27,4c-5,0-5,4-5,8 0,2-2,2-4,2 2,0 4,0 4,2 0,4 0,8 5,8" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/></svg>` },
];

const CONNECTOR_STYLES = [
  { id: "straight", name: "直线箭头", icon: `<svg viewBox="0 0 44 24"><line x1="6" y1="18" x2="35" y2="6" stroke="#2563eb" stroke-width="2"/><polygon points="32,3 39,5 35,10" fill="#2563eb"/></svg>` },
  { id: "elbow", name: "正交折线(肘形)", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 H22 V6 H35" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,3 40,6 33,9" fill="#2563eb"/></svg>` },
  { id: "curved", name: "贝塞尔弧线", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 Q22,2 36,15" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,17 40,17 37,11" fill="#2563eb"/></svg>` },
  { id: "block_arrow", name: "实心块状箭", icon: `<svg viewBox="0 0 44 24"><polygon points="5,9 29,9 29,5 39,12 29,19 29,15 5,15" fill="#2563eb"/></svg>` },
  { id: "double_chevron", name: "双折角跨层箭", icon: `<svg viewBox="0 0 44 24"><path d="M8,6l10,6-10,6h6l10-6-10-6z M22,6l10,6-10,6h6l10-6-10-6z" fill="#2563eb"/></svg>` },
];

const MARKER_OPTIONS = [
  { id: "none", name: "无" },
  { id: "arrow", name: "实心箭" },
  { id: "open_arrow", name: "空心箭" },
  { id: "stealth", name: "燕尾箭" },
  { id: "dot", name: "圆点" },
  { id: "diamond", name: "菱形" },
  { id: "tbar", name: "阻断 —|" },
];

const DASH_OPTIONS = [
  { id: "none", name: "实线" },
  { id: "7,4", name: "长虚" },
  { id: "4,3", name: "短虚" },
  { id: "8,3,2,3", name: "点划" },
  { id: "2,4", name: "圆点" },
];

const FONT_FAMILIES = [
  { id: "Noto Sans SC, Microsoft YaHei, sans-serif", name: "思源黑体 / 雅黑" },
  { id: "Noto Serif SC, STZhongsong, serif", name: "思源宋体 / 中宋" },
  { id: "Times New Roman, Noto Serif SC, serif", name: "Times New Roman" },
  { id: "Arial, Noto Sans SC, sans-serif", name: "Arial 无衬线" },
];

const GLOBAL_PALETTES = [
  { id: "original", name: "原图配色", dots: ["#3b82f6", "#10b981", "#f59e0b"], primary: "#2563eb", secondary: "#14968e", accent: "#e07a32", ink: "#17202e" },
  { id: "sky_clear", name: "清朗空天", dots: ["#3368c6", "#58b368", "#f0a030"], primary: "#3368c6", secondary: "#4da362", accent: "#e68a2e", ink: "#17202e" },
  { id: "pearl_glass", name: "珍珠通透", dots: ["#39387a", "#4da86b", "#d97a7e"], primary: "#39387a", secondary: "#4da86b", accent: "#d97a7e", ink: "#1b1d33" },
  { id: "mineral_quad", name: "清润彩韵", dots: ["#4d9a86", "#e46c63", "#e5a83b"], primary: "#4d9a86", secondary: "#e46c63", accent: "#e5a83b", ink: "#1f2933" },
  { id: "cobalt_editorial", name: "期刊钴蓝", dots: ["#2563eb", "#475569", "#94a3b8"], primary: "#2563eb", secondary: "#475569", accent: "#0284c7", ink: "#181e26" },
  { id: "warm_ink", name: "暖米墨灰", dots: ["#9f3a38", "#2d7a78", "#c28b42"], primary: "#9f3a38", secondary: "#2d7a78", accent: "#c28b42", ink: "#241f1c" },
];

const CANVAS_STYLES = [
  { id: "pure_white", name: "纯白纸底", bg: "#ffffff", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#cbd5e1"/></svg>` },
  { id: "warm_paper", name: "浅暖米纸", bg: "#faf7f1", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#faf7f1" stroke="#d8ccb4"/></svg>` },
  { id: "ice_mist", name: "极淡冰蓝", bg: "#f5f9ff", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#f5f9ff" stroke="#cbdcf4"/></svg>` },
  { id: "open_corners", name: "开放四角标", bg: "#ffffff", frame: "corners", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff"/><path d="M11,13V8h7 M62,8h7v5 M11,25v5h7 M62,30h7v-5" fill="none" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "journal_topbar", name: "期刊顶细线", bg: "#ffffff", frame: "journal_rule", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#e2e8f0"/><line x1="11" y1="9" x2="69" y2="9" stroke="#0f172a" stroke-width="1.8"/></svg>` },
  { id: "blueprint_grid", name: "淡点阵纸", bg: "#ffffff", frame: "dotgrid", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#e2e8f0"/><circle cx="24" cy="19" r="1.2" fill="#94a3b8"/><circle cx="40" cy="19" r="1.2" fill="#94a3b8"/><circle cx="56" cy="19" r="1.2" fill="#94a3b8"/></svg>` },
];

const PLATE_STYLES = [
  { id: "keep", name: "保持原样" },
  { id: "slab_25d", name: "2.5D 托台" },
  { id: "soft_dashed_quad", name: "柔彩虚线框" },
  { id: "open_bracket", name: "开放四角标" },
  { id: "pastel_ribbon", name: "无框柔彩带" },
  { id: "hairline_card", name: "白底细线框" },
  { id: "frameless", name: "彻底去框" },
];

const SWATCHES = [
  { hex: "", name: "原色" },
  { hex: "#0f172a", name: "深墨" },
  { hex: "#2563eb", name: "钴蓝" },
  { hex: "#0284c7", name: "天蓝" },
  { hex: "#14968e", name: "青碧" },
  { hex: "#16a34a", name: "翠绿" },
  { hex: "#d97706", name: "杏金" },
  { hex: "#dc2626", name: "朱红" },
  { hex: "#7c3aed", name: "雅紫" },
  { hex: "#64748b", name: "岩灰" },
];

// =========================================================================
// Runtime Application State
// =========================================================================
const APP = {
  boot: null,
  payload: null,
  scenes: {},       // figId -> scene dict synced with backend scene.json
  history: {},      // figId -> { past: [{scene, isAi}], future: [] }
  figId: "",
  zoom: 1.0,
  panX: 0,
  panY: 0,
  snapEnabled: true,
  grayscale: false,
  compareOrig: false,
  aiDrawerOpen: false,
  tool: "select",   // select | shape | text | connector | ai_region
  activeShape: "roundrect",
  activeConn: "elbow",
  brushMode: 0,     // 0=off, 1=single-use, 2=locked continuous!
  brushStyle: null,
  sideTab: "props", // props | layers
  layerFilter: "all",
  layerSearch: "",
  selectedIds: [],
  clipboard: [],
  memories: { projectRules: [], userPreferences: [], pendingSkillProposals: 0 },
  lastExportDir: "",
  lastLessons: [],
};

let _bboxMap = {};
let _rawBboxMap = {};
let _dragMode = null;
let _spaceDown = false;
let _saveTimer = null;

// =========================================================================
// Helpers & API Bridge
// =========================================================================
async function apiGet(path) {
  const r = await fetch(path, { cache: "no-store" });
  return r.json();
}
async function apiPost(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}
function getCurFig() {
  return (APP.payload && APP.payload.figures || []).find(f => f.id === APP.figId) || null;
}
function getScene(fid = APP.figId) {
  if (!APP.scenes[fid]) {
    APP.scenes[fid] = { figId: fid, version: 1, paletteId: "original", canvasBgId: "pure_white", blocks: {}, addedItems: [], groups: [], aiRegions: [], geometry: {}, aiUndoCount: 0, aiHistory: [] };
  }
  return APP.scenes[fid];
}
function getHist(fid = APP.figId) {
  if (!APP.history[fid]) APP.history[fid] = { past: [], future: [] };
  return APP.history[fid];
}
function getBc(fid, bid) {
  const sc = getScene(fid);
  if (!sc.blocks[bid]) {
    sc.blocks[bid] = {
      dx: 0, dy: 0, scale: 1, rotate: 0, flipX: false, opacity: null, zOffset: 0, hidden: false, locked: false,
      styleId: "keep", colorHex: "", strokeHex: "", fillOpacity: null, rx: null, strokeDash: "", strokeWidth: 0,
      startMarker: "keep", endMarker: "keep", arrowMode: "keep", rasterTone: "orig", crop: null,
      assetId: "", assetName: "", customAssetUri: "",
      textEdit: null, fontFamily: "", fontDelta: 0, boldToggle: null, italicToggle: null, underlineToggle: null,
      textAlign: "", whiteHalo: false, boxFill: "", boxStroke: "",
      aiSearch: { enabled: false, source: "open_svg", keywords: "", detail: "" },
      aiCreate: { enabled: false, track: "custom_vector", detail: "" },
    };
  }
  return sc.blocks[bid];
}
function getAllItems(fig = getCurFig()) {
  if (!fig) return [];
  const sc = getScene(fig.id);
  return [...(fig.blocks || []), ...(sc.addedItems || []), ...(sc.aiRegions || [])];
}
function findItem(id, fig = getCurFig()) { return getAllItems(fig).find(x => x.id === id) || null; }
function isLocked(id, fig = getCurFig()) {
  if (!fig) return false;
  const it = findItem(id, fig);
  if (!it) return false;
  if (it.isAdded) return Boolean(it.locked);
  const bc = getScene(fig.id).blocks[id];
  return Boolean(bc && bc.locked);
}
function escAttr(s) { return String(s ?? "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;"); }
function hexRgba(hex, a) {
  if (!hex || !hex.startsWith("#")) return `rgba(37,99,235,${a})`;
  let h = hex.slice(1);
  if (h.length === 3) h = h.split("").map(c => c + c).join("");
  const n = parseInt(h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => t.classList.remove("show"), 2000);
}
function getPal(pid) { return GLOBAL_PALETTES.find(p => p.id === pid) || GLOBAL_PALETTES[0]; }

function pushHistory(isAiBatch = false) {
  const fig = getCurFig(); if (!fig) return;
  const h = getHist(fig.id);
  h.past.push({ scene: JSON.parse(JSON.stringify(getScene(fig.id))), isAi: isAiBatch });
  if (h.past.length > 50) h.past.shift();
  h.future = [];
  updateHistoryButtons();
}
function scheduleSyncScene(bump = true) {
  clearTimeout(_saveTimer);
  _saveTimer = setTimeout(() => {
    const fig = getCurFig(); if (!fig) return;
    const sc = getScene(fig.id);
    // Sync live rendered bounding boxes so AI's `inspect` always sees exact geometry!
    const geom = {};
    for (const [id, b] of Object.entries(_bboxMap)) {
      const it = findItem(id, fig);
      geom[id] = { x: Math.round(b.x * 10) / 10, y: Math.round(b.y * 10) / 10, w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10, kind: it?.kind || "", label: it?.label || "" };
    }
    sc.geometry = geom;
    apiPost("/api/scene", { figId: fig.id, scene: sc, bump }).catch(() => {});
  }, 160);
}
function commitChange(skipSidebar = false) {
  renderCanvas();
  if (!skipSidebar) renderSidebar();
  renderAiDrawerMeta();
  updateHistoryButtons();
  scheduleSyncScene(true);
}
function undo() {
  const fig = getCurFig(); if (!fig) return;
  const h = getHist(fig.id);
  if (!h.past.length) return;
  const prev = h.past.pop();
  h.future.push({ scene: JSON.parse(JSON.stringify(getScene(fig.id))), isAi: false });
  APP.scenes[fig.id] = prev.scene;
  if (prev.isAi) {
    APP.scenes[fig.id].aiUndoCount = (APP.scenes[fig.id].aiUndoCount || 0) + 1;
    showToast("已撤回刚才的 AI 修改（已记入协作反馈）");
  } else {
    showToast("已撤销");
  }
  commitChange();
}
function redo() {
  const fig = getCurFig(); if (!fig) return;
  const h = getHist(fig.id);
  if (!h.future.length) return;
  const nxt = h.future.pop();
  h.past.push({ scene: JSON.parse(JSON.stringify(getScene(fig.id))), isAi: false });
  APP.scenes[fig.id] = nxt.scene;
  commitChange();
  showToast("已重做");
}
function updateHistoryButtons() {
  const h = APP.figId ? getHist(APP.figId) : { past: [], future: [] };
  document.getElementById("btnUndo").disabled = !h.past.length;
  document.getElementById("btnRedo").disabled = !h.future.length;
}

// Group expansion helper
function expandWithGroups(ids) {
  const sc = getScene();
  const out = new Set(ids);
  for (const g of (sc.groups || [])) {
    if ((g.memberIds || []).some(m => out.has(m))) {
      for (const m of g.memberIds) out.add(m);
    }
  }
  return Array.from(out);
}
function findGroupOf(id) {
  return (getScene().groups || []).find(g => (g.memberIds || []).includes(id)) || null;
}

// =========================================================================
// SVG Marker & Shape Geometry Generators (Full WPS Shapes + 7 Arrow Markers!)
// =========================================================================
function ensureMarker(svgRoot, type, color, isStart) {
  if (!type || type === "none" || type === "keep") return "";
  const safe = `${type}_${(color || "#2563eb").replace(/[^a-zA-Z0-9]/g, "")}_${isStart ? "s" : "e"}`;
  const mid = `m_${safe}`;
  let defs = svgRoot.querySelector("defs");
  if (!defs) { defs = document.createElementNS("http://www.w3.org/2000/svg", "defs"); svgRoot.insertBefore(defs, svgRoot.firstChild); }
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

function renderShapeMarkup(svgRoot, item) {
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
    if (!defs) { defs = document.createElementNS("http://www.w3.org/2000/svg", "defs"); svgRoot.insertBefore(defs, svgRoot.firstChild); }
    const old = defs.querySelector(`#${gid}`); if (old) old.remove();
    const lg = document.createElementNS("http://www.w3.org/2000/svg", "linearGradient");
    lg.setAttribute("id", gid); lg.setAttribute("x1", "0"); lg.setAttribute("y1", "0"); lg.setAttribute("x2", "0"); lg.setAttribute("y2", "1");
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

function renderConnectorMarkup(svgRoot, item) {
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
    let d;
    if (dx >= dy) {
      const mx = x1 + (x2 - x1) * mr;
      d = `M${x1},${y1} L${mx.toFixed(1)},${y1} L${mx.toFixed(1)},${y2} L${x2},${y2}`;
    } else {
      const my = y1 + (y2 - y1) * mr;
      d = `M${x1},${y1} L${x1},${my.toFixed(1)} L${x2},${my.toFixed(1)} L${x2},${y2}`;
    }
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

// =========================================================================
// Manifest Semantic Slot Matching + White-Key Transparency
// =========================================================================
function getManifestVecSvg(vid) {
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
function inferSlot(blk) {
  if (!blk || blk.isAdded || blk.isAiRegion || ["text", "plate", "connector"].includes(blk.kind)) return "";
  const raw = `${blk.label || ""} ${blk.group || ""} ${blk.id || ""}`;
  if (/^(?:step\s*\d|0[1-9]\s|规则\s*\d)/i.test((blk.label || "").trim())) return "";
  const rules = (APP.payload.slotManifest && APP.payload.slotManifest.slotRules) || [];
  for (const r of rules) {
    if (!r || !r.slot || !r.pattern) continue;
    try { if (new RegExp(r.pattern, "i").test(raw)) return r.slot; } catch (e) {}
  }
  return "";
}
function getSlotCandidates(blk) {
  const out = [], seen = new Set();
  const slot = inferSlot(blk);
  if (!slot || !APP.payload) return out;
  const manifest = APP.payload.slotManifest || {};
  const assetMeta = {};
  for (const [k, v] of Object.entries(manifest.assets || {})) assetMeta[k.toLowerCase()] = v;
  const bb = _bboxMap[blk.id];
  const blkAR = bb && bb.height > 2 ? bb.width / bb.height : 0;

  for (const a of (APP.payload.rasterAssets || [])) {
    const m = assetMeta[(a.name || "").toLowerCase()];
    if (!m) continue;
    const hit = m.slot === slot || (Array.isArray(m.alsoSlots) && m.alsoSlots.includes(slot));
    const lbl = m.zh || a.name;
    const candAR = a.h > 0 ? a.w / a.h : 0;
    if (hit && isAspectCompatible(blkAR, candAR) && !seen.has(a.id) && !seen.has(lbl)) {
      seen.add(a.id); seen.add(lbl);
      out.push({ id: a.id, label: lbl, aname: `实图:${lbl}`, preview: `<img src="${a.dataUri}"/>` });
    }
  }
  for (const v of ((manifest.vectors || {})[slot] || [])) {
    if (!v || !v.id || !v.svg || seen.has(v.id)) continue;
    const vbM = v.svg.match(/viewBox=["']([^"']+)["']/);
    let candAR = 0;
    if (vbM) { const p = vbM[1].trim().split(/[\s,]+/).map(Number); if (p.length >= 4 && p[3] > 0) candAR = p[2] / p[3]; }
    if (!isAspectCompatible(blkAR, candAR)) continue;
    seen.add(v.id);
    out.push({ id: v.id, label: v.label || v.id, aname: `矢量:${v.label || v.id}`, preview: v.svg });
  }
  return out;
}

function keyWhiteDataUri(dataUri, cb) {
  const img = new Image();
  img.onload = () => {
    const w = Math.min(img.naturalWidth || 400, 900);
    const h = Math.round((img.naturalHeight || 400) * (w / Math.max(img.naturalWidth || 1, 1)));
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const ctx = cv.getContext("2d"); ctx.drawImage(img, 0, 0, w, h);
    const idata = ctx.getImageData(0, 0, w, h); const d = idata.data;
    const isW = (i) => d[i + 3] < 20 || (Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) < 28 && Math.min(d[i], d[i + 1], d[i + 2]) >= 224);
    const vis = new Uint8Array(w * h), st = [];
    for (let x = 0; x < w; x++) {
      if (isW(x * 4)) { vis[x] = 1; st.push(x); }
      const b0 = (h - 1) * w + x; if (isW(b0 * 4)) { vis[b0] = 1; st.push(b0); }
    }
    for (let y = 0; y < h; y++) {
      const l0 = y * w, r0 = y * w + w - 1;
      if (!vis[l0] && isW(l0 * 4)) { vis[l0] = 1; st.push(l0); }
      if (!vis[r0] && isW(r0 * 4)) { vis[r0] = 1; st.push(r0); }
    }
    while (st.length) {
      const p = st.pop(); d[p * 4 + 3] = 0;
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

// =========================================================================
// Canvas Rendering
// =========================================================================
function composeTransform(bb, bc) {
  if (!bb || !bc) return "";
  const dx = bc.dx || 0, dy = bc.dy || 0, sc = bc.scale || 1, fx = bc.flipX ? -1 : 1, rot = bc.rotate || 0;
  if (!dx && !dy && Math.abs(sc - 1) < 0.002 && fx === 1 && !rot) return "";
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const parts = [];
  if (dx || dy) parts.push(`translate(${dx.toFixed(1)},${dy.toFixed(1)})`);
  if (rot || Math.abs(sc - 1) >= 0.002 || fx !== 1) {
    parts.push(`translate(${cx.toFixed(1)},${cy.toFixed(1)})`);
    if (rot) parts.push(`rotate(${rot})`);
    if (Math.abs(sc - 1) >= 0.002 || fx !== 1) parts.push(`scale(${(sc * fx).toFixed(4)},${sc.toFixed(4)})`);
    parts.push(`translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})`);
  }
  return parts.join(" ");
}

function applyVecRecolor(g, fillHex, strokeHex, kind, fillOp) {
  const shapes = Array.from(g.querySelectorAll("rect, path, polygon, circle, ellipse, line, polyline"))
    .filter(s => !s.closest("text") && s.getAttribute("data-hit-pad") !== "1");
  shapes.forEach((sh, idx) => {
    const f = (sh.getAttribute("fill") || "").trim().toLowerCase();
    const s = (sh.getAttribute("stroke") || "").trim().toLowerCase();
    if (strokeHex && s && s !== "none") { sh.setAttribute("stroke", strokeHex); sh.style.stroke = ""; }
    if (fillHex && f && f !== "none" && !["#fff", "#ffffff", "white"].includes(f)) {
      const isEdge = kind === "plate" && idx === shapes.length - 1 && shapes.length >= 2;
      sh.setAttribute("fill", isEdge ? fillHex : hexRgba(fillHex, fillOp ?? (kind === "plate" ? 0.26 : 0.22)));
      sh.style.fill = "";
    }
  });
}

function buildPlateReplacement(sid, bb, col, fillOp) {
  const op = fillOp ?? 0.22;
  const { x, y, width: w, height: h } = bb;
  if (sid === "frameless") return "";
  if (sid === "slab_25d") {
    const dx = Math.min(18, w * 0.05);
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - 5} ${x},${y + h - 5}" fill="${hexRgba(col, Math.min(0.9, op + 0.08))}"/><rect x="${x}" y="${y + h - 5}" width="${w}" height="5" rx="2" fill="${hexRgba(col, 0.74)}"/>`;
  }
  if (sid === "soft_dashed_quad") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="16" fill="${hexRgba(col, op * 0.45)}" stroke="${col}" stroke-width="2" stroke-dasharray="7 4"/>`;
  if (sid === "open_bracket") {
    const k = Math.min(20, w * 0.14, h * 0.22);
    return `<path d="M${x},${y + k}V${y}h${k} M${x + w - k},${y}h${k}v${k} M${x},${y + h - k}v${k}h${k} M${x + w - k},${y + h}h${k}v${-k}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linecap="round"/>`;
  }
  if (sid === "pastel_ribbon") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(18, h / 2)}" fill="${hexRgba(col, op)}"/>`;
  if (sid === "hairline_card") return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#ffffff" stroke="${col}" stroke-width="1.2"/>`;
  return "";
}

function renderCanvas() {
  const svg = document.getElementById("mainSvg");
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const pal = getPal(sc.paletteId);
  const bgObj = CANVAS_STYLES.find(c => c.id === sc.canvasBgId) || CANVAS_STYLES[0];
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;

  svg.setAttribute("viewBox", fig.viewBox || `0 0 ${vw} ${vh}`);
  svg.setAttribute("width", String(vw));
  svg.setAttribute("height", String(vh));

  let bgDecor = "";
  if (!APP.compareOrig) {
    if (bgObj.frame === "corners") bgDecor = `<path d="M12,34V12h22 M${vw - 34},12h22v22 M12,${vh - 34}v22h22 M${vw - 34},${vh - 12}h22v-22" fill="none" stroke="${pal.primary}" stroke-width="1.8" opacity="0.65"/>`;
    else if (bgObj.frame === "journal_rule") bgDecor = `<line x1="16" y1="10" x2="${vw - 16}" y2="10" stroke="${pal.ink}" stroke-width="2"/><line x1="16" y1="${vh - 10}" x2="${vw - 16}" y2="${vh - 10}" stroke="#cbd5e1"/>`;
    else if (bgObj.frame === "dotgrid") bgDecor = `<rect width="${vw}" height="${vh}" fill="url(#sfs_dotgrid)"/>`;
  }

  svg.innerHTML = `
    <defs>
      <pattern id="sfs_dotgrid" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="9" cy="9" r="0.9" fill="#cbd5e1" opacity="0.75"/></pattern>
      ${fig.defs || ""}
    </defs>
    <g id="backdropLayer"><rect x="0" y="0" width="${vw}" height="${vh}" fill="${APP.compareOrig ? "#ffffff" : bgObj.bg}"/>${bgDecor}</g>
    <g id="contentLayer">
      <g id="passiveUnderLayer" pointer-events="none">${fig.passiveUnder || ""}</g>
      <g id="atomsLayer"></g>
      <g id="passiveOverLayer" pointer-events="none">${fig.passiveOver || ""}</g>
      <g id="addedLayer"></g>
    </g>
    <g id="aiMarkersLayer" pointer-events="none"></g>
    <g id="snapGuidesLayer" pointer-events="none"></g>
    <g id="overlayLayer"></g>
    <g id="draftLayer" pointer-events="none"></g>
  `;

  const ns = "http://www.w3.org/2000/svg";
  const atomsHost = document.getElementById("atomsLayer");
  const addedHost = document.getElementById("addedLayer");
  const aiHost = document.getElementById("aiMarkersLayer");
  const ovHost = document.getElementById("overlayLayer");

  _bboxMap = {};
  _rawBboxMap = {};

  // Render original SVG blocks sorted cleanly by layer rank + zOffset
  const rank = (b) => (b.kind === "plate" ? 0 : (b.kind === "text" ? 200 : 100));
  const ordered = [...(fig.blocks || [])].sort((a, b) => {
    const za = APP.compareOrig ? 0 : ((sc.blocks[a.id]?.zOffset) || 0);
    const zb = APP.compareOrig ? 0 : ((sc.blocks[b.id]?.zOffset) || 0);
    return (rank(a) + za * 10) - (rank(b) + zb * 10);
  });

  for (const blk of ordered) {
    const bc = APP.compareOrig ? null : (sc.blocks[blk.id] || null);
    const g = document.createElementNS(ns, "g");
    g.setAttribute("class", `svg-atom kind-${blk.kind}${bc && bc.locked ? " is-locked" : ""}`);
    g.setAttribute("data-bid", blk.id);
    g.innerHTML = blk.svg;
    atomsHost.appendChild(g);

    let rawBb = null;
    try { rawBb = g.getBBox(); } catch (e) {}
    if (rawBb) _rawBboxMap[blk.id] = { x: rawBb.x, y: rawBb.y, width: rawBb.width, height: rawBb.height };

    if (!APP.compareOrig && sc.paletteId !== "original") {
      g.querySelectorAll("rect,path,polygon,circle,ellipse,line,polyline").forEach(el => {
        if (el.closest("text") || el.getAttribute("data-hit-pad") === "1") return;
        const s = (el.getAttribute("stroke") || "").trim().toLowerCase();
        if (s && s !== "none" && !["#fff","#ffffff","white","#000","#0f172a","#111827","#17202e","#181e26"].includes(s)) el.setAttribute("stroke", pal.primary);
      });
    }

    if (bc) {
      if (bc.hidden) {
        g.setAttribute("data-hidden", "1"); g.setAttribute("opacity", "0"); g.style.pointerEvents = "none";
      } else {
        const col = bc.colorHex || pal.primary;
        if (bc.opacity !== null && bc.opacity !== undefined) g.setAttribute("opacity", String(bc.opacity));

        if (blk.kind === "text") {
          const tn = g.querySelector("text") || g;
          if (bc.textEdit !== null) {
            const lns = String(bc.textEdit).split(/\r?\n/);
            if (lns.length === 1) tn.textContent = lns[0];
            else {
              const tx = tn.getAttribute("x") || (rawBb ? rawBb.x : 0);
              const fs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
              tn.innerHTML = lns.map((ln, idx) => `<tspan x="${tx}" dy="${idx === 0 ? 0 : Math.round(fs * 1.32)}">${escAttr(ln)}</tspan>`).join("");
            }
          }
          if (bc.fontFamily) tn.setAttribute("font-family", bc.fontFamily);
          if (bc.fontDelta) {
            const bfs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
            tn.setAttribute("font-size", String(Math.max(7, Math.round(bfs + bc.fontDelta))));
          }
          if (bc.boldToggle !== null) tn.setAttribute("font-weight", bc.boldToggle ? "700" : "400");
          if (bc.italicToggle !== null) tn.setAttribute("font-style", bc.italicToggle ? "italic" : "normal");
          if (bc.underlineToggle !== null) tn.setAttribute("text-decoration", bc.underlineToggle ? "underline" : "none");
          if (bc.textAlign) tn.setAttribute("text-anchor", bc.textAlign);
          if (bc.colorHex) tn.setAttribute("fill", bc.colorHex);
          if (bc.whiteHalo) {
            tn.setAttribute("stroke", "#ffffff"); tn.setAttribute("stroke-width", "4.5");
            tn.setAttribute("stroke-linejoin", "round"); tn.setAttribute("paint-order", "stroke");
            tn.setAttribute("data-halo", "true");
          }
          if ((bc.boxFill || bc.boxStroke) && rawBb) {
            const bx = document.createElementNS(ns, "rect");
            bx.setAttribute("x", String(rawBb.x - 6)); bx.setAttribute("y", String(rawBb.y - 3));
            bx.setAttribute("width", String(rawBb.width + 12)); bx.setAttribute("height", String(rawBb.height + 6));
            bx.setAttribute("rx", "4");
            bx.setAttribute("fill", bc.boxFill || "#ffffff");
            bx.setAttribute("stroke", bc.boxStroke || "none"); bx.setAttribute("stroke-width", "1.2");
            g.insertBefore(bx, g.firstChild);
          }
        } else if ((bc.customAssetUri || bc.assetId) && rawBb && rawBb.width > 4) {
          const ra = (APP.payload.rasterAssets || []).find(a => a.id === bc.assetId);
          const vecXml = bc.assetId ? getManifestVecSvg(bc.assetId) : "";
          const uri = bc.customAssetUri || (ra ? ra.dataUri : "");
          const savedTexts = Array.from(g.querySelectorAll("text")).map(t => t.cloneNode(true));
          if (uri) {
            g.innerHTML = `<image href="${uri}" x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" preserveAspectRatio="xMidYMid meet"/>`;
            savedTexts.forEach(t => g.appendChild(t));
          } else if (vecXml) {
            const vbM = vecXml.match(/viewBox="([^"]+)"/);
            const inner = vecXml.replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
            g.innerHTML = `<svg x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" viewBox="${vbM ? vbM[1] : "0 0 120 100"}" preserveAspectRatio="xMidYMid meet">${inner}</svg>`;
            if (bc.colorHex || bc.strokeHex) applyVecRecolor(g, bc.colorHex, bc.strokeHex || bc.colorHex, blk.kind, bc.fillOpacity);
            savedTexts.forEach(t => g.appendChild(t));
          }
        } else if (blk.kind === "connector") {
          const lns = Array.from(g.querySelectorAll("line, path, polyline")).filter(el => el.getAttribute("data-hit-pad") !== "1");
          lns.forEach(ln => {
            if (bc.colorHex) { ln.setAttribute("stroke", bc.colorHex); ln.style.stroke = ""; }
            if (bc.strokeWidth > 0) ln.setAttribute("stroke-width", String(bc.strokeWidth));
            if (bc.strokeDash === "none") ln.removeAttribute("stroke-dasharray");
            else if (bc.strokeDash) ln.setAttribute("stroke-dasharray", bc.strokeDash);
            const mkCol = bc.colorHex || ln.getAttribute("stroke") || "#2563eb";
            if (bc.startMarker && bc.startMarker !== "keep") {
              if (bc.startMarker === "none") ln.removeAttribute("marker-start");
              else ln.setAttribute("marker-start", ensureMarker(svg, bc.startMarker, mkCol, true));
            }
            if (bc.endMarker && bc.endMarker !== "keep") {
              if (bc.endMarker === "none") ln.removeAttribute("marker-end");
              else ln.setAttribute("marker-end", ensureMarker(svg, bc.endMarker, mkCol, false));
            }
          });
        } else if (blk.kind === "plate") {
          if (bc.styleId && bc.styleId !== "keep" && rawBb) {
            g.querySelectorAll("rect,polygon,path,ellipse").forEach(el => { if (!el.closest("text")) el.setAttribute("display", "none"); });
            const rep = buildPlateReplacement(bc.styleId, rawBb, col, bc.fillOpacity);
            if (rep) { const pg = document.createElementNS(ns, "g"); pg.innerHTML = rep; g.insertBefore(pg, g.firstChild); }
          } else {
            if (bc.colorHex || bc.strokeHex || bc.fillOpacity !== null) applyVecRecolor(g, bc.colorHex || pal.primary, bc.strokeHex || bc.colorHex, "plate", bc.fillOpacity);
            if (bc.rx !== null) g.querySelectorAll("rect").forEach(r => { r.setAttribute("rx", String(bc.rx)); r.setAttribute("ry", String(bc.rx)); });
            if (bc.strokeDash === "none") g.querySelectorAll("rect,path,polygon").forEach(r => r.removeAttribute("stroke-dasharray"));
            else if (bc.strokeDash) g.querySelectorAll("rect,path,polygon").forEach(r => r.setAttribute("stroke-dasharray", bc.strokeDash));
          }
        } else if (bc.colorHex || bc.strokeHex) {
          applyVecRecolor(g, bc.colorHex, bc.strokeHex || bc.colorHex, blk.kind, bc.fillOpacity);
        }

        if (bc.rasterTone && bc.rasterTone !== "orig") {
          const fm = { bright: "brightness(1.07) contrast(1.04)", clay: "grayscale(1) brightness(1.08)", crisp: "contrast(1.12) saturate(1.06)" };
          g.querySelectorAll("image").forEach(im => { im.style.filter = fm[bc.rasterTone] || ""; });
        }

        const xf = composeTransform(rawBb, bc);
        if (xf) g.setAttribute("transform", xf);
      }
    }

    if (blk.kind === "connector" && !(bc && bc.hidden)) {
      g.querySelectorAll("line, path, polyline").forEach(ln => {
        if (ln.getAttribute("data-hit-pad") === "1") return;
        const hit = ln.cloneNode(false);
        hit.setAttribute("data-hit-pad", "1"); hit.setAttribute("stroke", "transparent");
        hit.setAttribute("stroke-width", "16"); hit.setAttribute("fill", "none");
        hit.removeAttribute("marker-start"); hit.removeAttribute("marker-end");
        hit.style.pointerEvents = "stroke";
        g.appendChild(hit);
      });
    }

    if (rawBb) {
      const dx = (bc && !bc.hidden) ? (bc.dx || 0) : 0, dy = (bc && !bc.hidden) ? (bc.dy || 0) : 0, s = (bc && !bc.hidden) ? (bc.scale || 1) : 1;
      const cx = rawBb.x + rawBb.width / 2 + dx, cy = rawBb.y + rawBb.height / 2 + dy;
      _bboxMap[blk.id] = { x: cx - rawBb.width * s / 2, y: cy - rawBb.height * s / 2, width: rawBb.width * s, height: rawBb.height * s };
    }
    bindElementEvents(g, blk);
  }

  // Render Added Shapes, Rich Textboxes & Connectors
  if (!APP.compareOrig) {
    const addedOrdered = [...(sc.addedItems || [])].sort((a, b) => (a.zOffset || 0) - (b.zOffset || 0));
    for (const item of addedOrdered) {
      const g = document.createElementNS(ns, "g");
      g.setAttribute("class", `svg-atom kind-${item.kind}${item.locked ? " is-locked" : ""}`);
      g.setAttribute("data-bid", item.id);
      if (item.addType === "text") {
        const lns = String(item.text || "双击改字").split(/\r?\n/);
        const fs = item.fontSize || 13;
        const halo = item.whiteHalo ? `stroke="#ffffff" stroke-width="4.5" stroke-linejoin="round" paint-order="stroke" data-halo="true"` : "";
        const align = item.textAlign || "middle";
        const boxPadX = 10, boxPadY = 6;
        const textX = item.boxFill || item.boxStroke
          ? (align === "start" ? item.x + boxPadX : (align === "end" ? item.x + (item.w || 130) - boxPadX : item.x + (item.w || 130) / 2))
          : item.x;
        const textY = item.boxFill || item.boxStroke ? item.y + boxPadY + fs : item.y;
        const tspans = lns.length > 1
          ? lns.map((ln, idx) => `<tspan x="${textX}" dy="${idx === 0 ? 0 : Math.round(fs * 1.35)}">${escAttr(ln)}</tspan>`).join("")
          : escAttr(lns[0]);
        const bgRect = (item.boxFill || item.boxStroke)
          ? `<rect x="${item.x}" y="${item.y}" width="${item.w || 130}" height="${Math.max(item.h || 32, lns.length * fs * 1.35 + boxPadY * 2)}" rx="${item.rx ?? 5}" fill="${item.boxFill || "#ffffff"}" stroke="${item.boxStroke || "none"}" stroke-width="1.3"/>`
          : "";
        g.innerHTML = `${bgRect}<text x="${textX}" y="${textY}" font-family="${escAttr(item.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif")}" font-size="${fs}" font-weight="${item.bold ? "700" : "400"}" font-style="${item.italic ? "italic" : "normal"}" text-decoration="${item.underline ? "underline" : "none"}" text-anchor="${align}" fill="${item.colorHex || "#0f172a"}" ${halo}>${tspans}</text>`;
      } else if (item.addType === "shape") {
        g.innerHTML = renderShapeMarkup(svg, item);
      } else if (item.addType === "connector") {
        g.innerHTML = renderConnectorMarkup(svg, item);
      }
      if (item.rotate) {
        const cx = item.x + (item.w || 40) / 2, cy = item.y + (item.h || 20) / 2;
        g.setAttribute("transform", `rotate(${item.rotate} ${cx} ${cy})`);
      }
      addedHost.appendChild(g);
      try {
        const bb = g.getBBox();
        _rawBboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
        _bboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
      } catch (e) {}
      bindElementEvents(g, item);
    }

    // AI Regions
    for (const reg of (sc.aiRegions || [])) {
      const rg = document.createElementNS(ns, "g");
      rg.setAttribute("class", "svg-atom"); rg.setAttribute("data-bid", reg.id); rg.style.pointerEvents = "all";
      rg.innerHTML = `<rect x="${reg.rect.x}" y="${reg.rect.y}" width="${reg.rect.w}" height="${reg.rect.h}" rx="5" fill="rgba(15,118,110,0.08)" stroke="#0f766e" stroke-width="1.5" stroke-dasharray="5 3"/>`;
      aiHost.appendChild(rg);
      _bboxMap[reg.id] = { x: reg.rect.x, y: reg.rect.y, width: reg.rect.w, height: reg.rect.h };
      bindElementEvents(rg, reg);
    }
  }

  if (!APP.compareOrig && APP.selectedIds.length) renderSelectionOverlay(ovHost, fig);

  document.getElementById("artboard").classList.toggle("grayscale", APP.grayscale);
  document.getElementById("btnGray").classList.toggle("active", APP.grayscale);
  document.getElementById("btnSnapToggle").classList.toggle("active", APP.snapEnabled);
  document.getElementById("origBanner").classList.toggle("show", APP.compareOrig);
  document.getElementById("fpBanner").classList.toggle("show", APP.brushMode > 0);
  document.getElementById("sbDims").textContent = `${vw} × ${vh} · 横版`;
  applyCanvasTransform();
  updateFloatBar();
}

function renderSelectionOverlay(ovHost, fig) {
  const ns = "http://www.w3.org/2000/svg";
  const ids = APP.selectedIds.filter(id => _bboxMap[id]);
  if (!ids.length) return;

  // Single added connector -> live START, END, and MIDPOINT/CURVE handles!
  if (ids.length === 1) {
    const it = findItem(ids[0], fig);
    if (it && it.addType === "connector") {
      const g = document.createElementNS(ns, "g");
      let midDot = "";
      if (it.connStyle === "elbow") {
        const dx = Math.abs(it.x2 - it.x), dy = Math.abs(it.y2 - it.y);
        const mx = dx >= dy ? (it.x + (it.x2 - it.x) * (it.midRatio ?? 0.5)) : (it.x + it.x2) / 2;
        const my = dx >= dy ? (it.y + it.y2) / 2 : (it.y + (it.y2 - it.y) * (it.midRatio ?? 0.5));
        midDot = `<rect class="conn-handle" data-end="mid" x="${mx - 4.5}" y="${my - 4.5}" width="9" height="9" rx="2" fill="#f59e0b" stroke="#fff" stroke-width="1.5"/>`;
      } else if (it.connStyle === "curved") {
        const off = it.curveOffset ?? 36;
        const len = Math.max(Math.hypot(it.x2 - it.x, it.y2 - it.y), 1);
        const cx = (it.x + it.x2) / 2 - ((it.y2 - it.y) / len) * off * 0.5;
        const cy = (it.y + it.y2) / 2 + ((it.x2 - it.x) / len) * off * 0.5;
        midDot = `<rect class="conn-handle" data-end="mid" x="${cx - 4.5}" y="${cy - 4.5}" width="9" height="9" rx="2" fill="#f59e0b" stroke="#fff" stroke-width="1.5"/>`;
      }
      g.innerHTML = `${midDot}
        <circle class="conn-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="5.5" fill="#fff" stroke="#2563eb" stroke-width="2"/>
        <circle class="conn-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="5.5" fill="#fff" stroke="#2563eb" stroke-width="2"/>`;
      ovHost.appendChild(g);
      g.querySelectorAll(".conn-handle").forEach(h => h.addEventListener("pointerdown", e => startConnectorHandleDrag(e, it, h.dataset.end)));
      return;
    }
  }

  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const id of ids) { const b = _bboxMap[id]; x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height); }
  const pad = 3, rx = x0 - pad, ry = y0 - pad, rw = Math.max(x1 - x0 + pad * 2, 12), rh = Math.max(y1 - y0 + pad * 2, 12);
  const g = document.createElementNS(ns, "g"); g.setAttribute("id", "selBoxG");
  const locked = ids.length === 1 && isLocked(ids[0], fig);
  const sc = locked ? "#f59e0b" : (ids.length === 1 && findItem(ids[0], fig)?.isAiRegion ? "#0f766e" : "#1d4ed8");
  g.innerHTML = `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" fill="none" stroke="${sc}" stroke-width="1.5" ${locked ? 'stroke-dasharray="4 3"' : ""} pointer-events="none"/>`;

  if (ids.length === 1 && !locked) {
    for (const pt of [{ c: "nw", x: rx, y: ry }, { c: "ne", x: rx + rw, y: ry }, { c: "sw", x: rx, y: ry + rh }, { c: "se", x: rx + rw, y: ry + rh }]) {
      const h = document.createElementNS(ns, "rect");
      h.setAttribute("class", "sel-handle"); h.setAttribute("data-corner", pt.c);
      h.setAttribute("x", (pt.x - 4.5).toFixed(1)); h.setAttribute("y", (pt.y - 4.5).toFixed(1));
      h.setAttribute("width", "9"); h.setAttribute("height", "9"); h.setAttribute("rx", "2");
      h.setAttribute("fill", "#fff"); h.setAttribute("stroke", sc); h.setAttribute("stroke-width", "1.6");
      h.addEventListener("pointerdown", e => startCornerResize(e, ids[0], pt.c));
      g.appendChild(h);
    }
  }
  ovHost.appendChild(g);
}

// =========================================================================
// WPS Interactions: Smart Snap Guides, Rubber-Band Select, Format Painter, Drag/Resize
// =========================================================================
function clientToSvg(cx, cy) {
  const svg = document.getElementById("mainSvg");
  const r = svg.getBoundingClientRect();
  const vb = (svg.getAttribute("viewBox") || "0 0 900 540").split(/[\s,]+/).map(Number);
  return { x: (vb[0] || 0) + (cx - r.left) * ((vb[2] || 900) / Math.max(r.width, 1)), y: (vb[1] || 0) + (cy - r.top) * ((vb[3] || 540) / Math.max(r.height, 1)) };
}

function computeSnap(movingIds, rawDdx, rawDdy) {
  const snapLayer = document.getElementById("snapGuidesLayer");
  if (snapLayer) snapLayer.innerHTML = "";
  if (!APP.snapEnabled) return { ddx: rawDdx, ddy: rawDdy };

  const moveSet = new Set(movingIds);
  let mx0 = Infinity, my0 = Infinity, mx1 = -Infinity, my1 = -Infinity;
  for (const id of movingIds) {
    const b = _bboxMap[id]; if (!b) continue;
    mx0 = Math.min(mx0, b.x); my0 = Math.min(my0, b.y); mx1 = Math.max(mx1, b.x + b.width); my1 = Math.max(my1, b.y + b.height);
  }
  if (!isFinite(mx0)) return { ddx: rawDdx, ddy: rawDdy };
  const bx0 = mx0 + rawDdx, bx1 = mx1 + rawDdx, bcx = (bx0 + bx1) / 2;
  const by0 = my0 + rawDdy, by1 = my1 + rawDdy, bcy = (by0 + by1) / 2;

  const THR = 5.5;
  let bestDx = null, bestSnapX = null, bestDy = null, bestSnapY = null;
  for (const [oid, ob] of Object.entries(_bboxMap)) {
    if (moveSet.has(oid) || ob.width < 4) continue;
    const xs = [ob.x, ob.x + ob.width / 2, ob.x + ob.width];
    const ys = [ob.y, ob.y + ob.height / 2, ob.y + ob.height];
    for (const tx of xs) {
      for (const sx of [bx0, bcx, bx1]) {
        const d = tx - sx;
        if (Math.abs(d) <= THR && (bestDx === null || Math.abs(d) < Math.abs(bestDx))) { bestDx = d; bestSnapX = tx; }
      }
    }
    for (const ty of ys) {
      for (const sy of [by0, bcy, by1]) {
        const d = ty - sy;
        if (Math.abs(d) <= THR && (bestDy === null || Math.abs(d) < Math.abs(bestDy))) { bestDy = d; bestSnapY = ty; }
      }
    }
  }
  const fig = getCurFig();
  const vw = fig?.width || 900, vh = fig?.height || 540;
  let guides = "";
  if (bestSnapX !== null) guides += `<line x1="${bestSnapX.toFixed(1)}" y1="0" x2="${bestSnapX.toFixed(1)}" y2="${vh}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  if (bestSnapY !== null) guides += `<line x1="0" y1="${bestSnapY.toFixed(1)}" x2="${vw}" y2="${bestSnapY.toFixed(1)}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  if (snapLayer && guides) snapLayer.innerHTML = guides;
  return { ddx: rawDdx + (bestDx || 0), ddy: rawDdy + (bestDy || 0) };
}

function captureBrushStyle(id) {
  const fig = getCurFig(); if (!fig) return null;
  const it = findItem(id, fig); if (!it) return null;
  const src = it.isAdded ? it : getBc(fig.id, id);
  return {
    kind: it.kind,
    colorHex: src.colorHex || "", strokeHex: src.strokeHex || "", fillHex: src.fillHex || "",
    fillOpacity: src.fillOpacity, rx: src.rx, strokeWidth: src.strokeWidth || 0,
    strokeDash: src.strokeDash || "", startMarker: src.startMarker || "keep", endMarker: src.endMarker || "keep",
    fontFamily: src.fontFamily || "", bold: src.bold ?? src.boldToggle, italic: src.italic ?? src.italicToggle,
    whiteHalo: Boolean(src.whiteHalo), styleId: src.styleId || "keep",
  };
}
function applyBrushTo(id) {
  if (!APP.brushStyle || isLocked(id)) { showToast("该元素已锁定"); return; }
  const fig = getCurFig(); const it = findItem(id, fig); if (!it) return;
  const st = APP.brushStyle;
  pushHistory();
  if (it.isAdded) {
    if (st.colorHex) it.colorHex = st.colorHex;
    if (st.strokeHex) it.strokeHex = st.strokeHex;
    if (st.fillHex) it.fillHex = st.fillHex;
    if (st.fillOpacity !== null && st.fillOpacity !== undefined) it.fillOpacity = st.fillOpacity;
    if (st.strokeWidth) it.strokeWidth = st.strokeWidth;
    if (st.strokeDash) it.strokeDash = st.strokeDash;
    if (st.startMarker !== "keep") it.startMarker = st.startMarker;
    if (st.endMarker !== "keep") it.endMarker = st.endMarker;
    if (st.fontFamily) it.fontFamily = st.fontFamily;
    if (st.bold !== null && st.bold !== undefined) it.bold = Boolean(st.bold);
    if (st.italic !== null && st.italic !== undefined) it.italic = Boolean(st.italic);
    it.whiteHalo = st.whiteHalo;
  } else {
    const bc = getBc(fig.id, id);
    if (st.colorHex) bc.colorHex = st.colorHex;
    if (st.strokeHex) bc.strokeHex = st.strokeHex;
    if (st.fillOpacity !== null && st.fillOpacity !== undefined) bc.fillOpacity = st.fillOpacity;
    if (st.strokeWidth) bc.strokeWidth = st.strokeWidth;
    if (st.strokeDash) bc.strokeDash = st.strokeDash;
    if (st.startMarker !== "keep") bc.startMarker = st.startMarker;
    if (st.endMarker !== "keep") bc.endMarker = st.endMarker;
    if (st.fontFamily) bc.fontFamily = st.fontFamily;
    if (st.bold !== null && st.bold !== undefined) bc.boldToggle = Boolean(st.bold);
    if (st.italic !== null && st.italic !== undefined) bc.italicToggle = Boolean(st.italic);
    bc.whiteHalo = st.whiteHalo;
    if (st.styleId && st.styleId !== "keep" && it.kind === st.kind) bc.styleId = st.styleId;
  }
  if (APP.brushMode === 1) exitFormatPainter();
  commitChange();
  showToast("已刷入样式");
}
function exitFormatPainter() {
  APP.brushMode = 0; APP.brushStyle = null;
  document.getElementById("btnFormatPainter").classList.remove("active", "locked-brush");
  document.getElementById("canvasStage").classList.remove("tool-painter");
  document.getElementById("fpBanner").classList.remove("show");
}

function bindElementEvents(g, item) {
  g.addEventListener("mousemove", (e) => {
    if (APP.tool !== "select" || _dragMode) return;
    const tag = document.getElementById("hoverTag");
    const kn = { text: "文字", asset3d: "3D 件", plate: "底框", module: "元件", microplot: "微图", connector: "连线", region: "AI 圈选区" }[item.kind] || "元件";
    tag.textContent = `${item.label || item.text || "元件"} · ${kn}${isLocked(item.id) ? " 🔒" : ""}`;
    tag.style.left = `${e.clientX + 12}px`; tag.style.top = `${e.clientY - 26}px`; tag.style.display = "block";
  });
  g.addEventListener("mouseleave", () => { document.getElementById("hoverTag").style.display = "none"; });

  g.addEventListener("dblclick", (e) => {
    if (item.kind !== "text" || isLocked(item.id)) return;
    e.stopPropagation();
    openInlineTextEditor(item);
  });

  g.addEventListener("pointerdown", (e) => {
    if (APP.compareOrig || _spaceDown) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;

    // Format painter click
    if (APP.brushMode > 0) { e.stopPropagation(); applyBrushTo(item.id); return; }
    if (APP.tool !== "select") return;
    e.stopPropagation();
    document.getElementById("hoverTag").style.display = "none";

    if (e.shiftKey) {
      const idx = APP.selectedIds.indexOf(item.id);
      if (idx >= 0) APP.selectedIds.splice(idx, 1); else APP.selectedIds.push(item.id);
      renderCanvas(); renderSidebar(); return;
    }

    if (!APP.selectedIds.includes(item.id)) {
      APP.selectedIds = expandWithGroups([item.id]);
      renderCanvas(); renderSidebar();
    }
    if (APP.selectedIds.some(id => isLocked(id))) return;

    // Alt + Drag clones added/selected item immediately!
    if (e.altKey) duplicateSelected(false);
    startMoveDrag(e);
  });
}

function startMoveDrag(e) {
  const fig = getCurFig(); if (!fig || !APP.selectedIds.length) return;
  const startSvg = clientToSvg(e.clientX, e.clientY);
  const ids = APP.selectedIds.filter(id => !isLocked(id, fig));
  if (!ids.length) return;

  const snap = ids.map(id => {
    const it = findItem(id, fig);
    if (!it) return null;
    if (it.isAdded) return { id, kind: "added", it, x: it.x, y: it.y, x2: it.x2, y2: it.y2 };
    if (it.isAiRegion) return { id, kind: "reg", it, x: it.rect.x, y: it.rect.y };
    const bc = getBc(fig.id, id);
    return { id, kind: "orig", bc, dx0: bc.dx || 0, dy0: bc.dy || 0, rawBb: _rawBboxMap[id] };
  }).filter(Boolean);

  let moved = false;
  _dragMode = "move";
  document.getElementById("floatBar").classList.remove("show");

  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    const rdx = pt.x - startSvg.x, rdy = pt.y - startSvg.y;
    if (!moved && Math.hypot(rdx, rdy) < 2) return;
    if (!moved) { pushHistory(); moved = true; }
    const { ddx, ddy } = computeSnap(ids, rdx, rdy);
    for (const s of snap) {
      const node = document.querySelector(`.svg-atom[data-bid="${s.id}"]`);
      if (s.kind === "orig") {
        s.bc.dx = Math.round((s.dx0 + ddx) * 10) / 10; s.bc.dy = Math.round((s.dy0 + ddy) * 10) / 10;
        if (node) node.setAttribute("transform", composeTransform(s.rawBb, s.bc));
      } else if (s.kind === "added") {
        s.it.x = Math.round(s.x + ddx); s.it.y = Math.round(s.y + ddy);
        if (s.it.addType === "connector") { s.it.x2 = Math.round(s.x2 + ddx); s.it.y2 = Math.round(s.y2 + ddy); }
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      } else if (s.kind === "reg") {
        s.it.rect.x = Math.round(s.x + ddx); s.it.rect.y = Math.round(s.y + ddy);
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      }
    }
    const selG = document.getElementById("selBoxG");
    if (selG) selG.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove); window.removeEventListener("pointerup", onUp);
    const gl = document.getElementById("snapGuidesLayer"); if (gl) gl.innerHTML = "";
    _dragMode = null;
    if (moved) commitChange(); else updateFloatBar();
  }
  window.addEventListener("pointermove", onMove); window.addEventListener("pointerup", onUp);
}

function startCornerResize(e, id, corner) {
  e.stopPropagation();
  const fig = getCurFig(); const it = findItem(id, fig); const bb = _bboxMap[id];
  if (!it || !bb) return;
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const sp = clientToSvg(e.clientX, e.clientY);
  const sDist = Math.max(Math.hypot(sp.x - cx, sp.y - cy), 8);
  const freeBox = it.addType === "shape" || (it.addType === "text" && (it.boxFill || it.boxStroke)) || it.isAiRegion;
  const orig = it.isAiRegion ? { ...it.rect } : { x: it.x, y: it.y, w: it.w || bb.width, h: it.h || bb.height };
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
  const origSc = bc ? (bc.scale || 1) : 1, origFs = it.fontSize || 13;

  let changed = false; _dragMode = "resize";
  document.getElementById("floatBar").classList.remove("show");

  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    if (!changed) { pushHistory(); changed = true; }
    if (freeBox) {
      const target = it.isAiRegion ? it.rect : it;
      let x0 = orig.x, y0 = orig.y, x1 = orig.x + orig.w, y1 = orig.y + orig.h;
      if (corner.includes("w")) x0 = Math.min(pt.x, x1 - 14);
      if (corner.includes("e")) x1 = Math.max(pt.x, x0 + 14);
      if (corner.includes("n")) y0 = Math.min(pt.y, y1 - 14);
      if (corner.includes("s")) y1 = Math.max(pt.y, y0 + 14);
      target.x = Math.round(x0); target.y = Math.round(y0); target.w = Math.round(x1 - x0); target.h = Math.round(y1 - y0);
      renderCanvas();
    } else if (it.addType === "text") {
      const ratio = Math.max(0.5, Math.min(2.8, Math.hypot(pt.x - cx, pt.y - cy) / sDist));
      it.fontSize = Math.max(8, Math.min(44, Math.round(origFs * ratio)));
      renderCanvas();
    } else if (bc) {
      const ratio = Math.max(0.35, Math.min(2.5, Math.hypot(pt.x - cx, pt.y - cy) / sDist));
      bc.scale = Math.round(origSc * ratio * 100) / 100;
      renderCanvas();
    }
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove); window.removeEventListener("pointerup", onUp);
    _dragMode = null;
    if (changed) commitChange();
  }
  window.addEventListener("pointermove", onMove); window.addEventListener("pointerup", onUp);
}

function startConnectorHandleDrag(e, item, endWhich) {
  e.stopPropagation();
  let changed = false; _dragMode = "conn_end";
  document.getElementById("floatBar").classList.remove("show");
  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    if (!changed) { pushHistory(); changed = true; }
    if (endWhich === "start") { item.x = Math.round(pt.x); item.y = Math.round(pt.y); }
    else if (endWhich === "end") { item.x2 = Math.round(pt.x); item.y2 = Math.round(pt.y); }
    else if (endWhich === "mid") {
      if (item.connStyle === "elbow") {
        const dx = Math.abs(item.x2 - item.x), dy = Math.abs(item.y2 - item.y);
        item.midRatio = dx >= dy
          ? Math.max(0.08, Math.min(0.92, (pt.x - item.x) / (item.x2 - item.x || 1)))
          : Math.max(0.08, Math.min(0.92, (pt.y - item.y) / (item.y2 - item.y || 1)));
      } else if (item.connStyle === "curved") {
        const len = Math.max(Math.hypot(item.x2 - item.x, item.y2 - item.y), 1);
        const mx = (item.x + item.x2) / 2, my = (item.y + item.y2) / 2;
        const nx = -(item.y2 - item.y) / len, ny = (item.x2 - item.x) / len;
        item.curveOffset = Math.round(((pt.x - mx) * nx + (pt.y - my) * ny) * 2);
      }
    }
    renderCanvas();
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove); window.removeEventListener("pointerup", onUp);
    _dragMode = null;
    if (changed) commitChange();
  }
  window.addEventListener("pointermove", onMove); window.addEventListener("pointerup", onUp);
}

function openInlineTextEditor(item) {
  const fig = getCurFig(); if (!fig) return;
  const node = document.querySelector(`.svg-atom[data-bid="${item.id}"] text`);
  if (!node) return;
  const r = node.getBoundingClientRect();
  const inp = document.getElementById("inlineEditor");
  const bc = item.isAdded ? null : getBc(fig.id, item.id);
  const curVal = item.isAdded ? item.text : (bc.textEdit !== null ? bc.textEdit : (item.origText || item.label));

  inp.value = curVal;
  inp.style.left = `${Math.max(8, r.left - 14)}px`; inp.style.top = `${Math.max(8, r.top - 6)}px`;
  inp.style.width = `${Math.max(120, r.width + 42)}px`;
  inp.style.fontSize = `${Math.max(12, Math.min(22, Math.round(r.height * 0.85)))}px`;
  inp.style.display = "block"; inp.focus(); inp.select();

  function finish(ok) {
    inp.style.display = "none"; inp.onkeydown = null; inp.onblur = null;
    if (ok && inp.value !== curVal) {
      pushHistory();
      if (item.isAdded) { item.text = inp.value; item.label = inp.value.slice(0, 16) || "文本框"; }
      else bc.textEdit = inp.value;
      commitChange();
    }
  }
  inp.onkeydown = ev => { if (ev.key === "Enter") { ev.preventDefault(); finish(true); } else if (ev.key === "Escape") { ev.preventDefault(); finish(false); } };
  inp.onblur = () => finish(true);
}

// =========================================================================
// Stage Interactions: Rubber-Band Marquee Select, Draw Shape/Text/Connector/AI-Region, Pan & Zoom
// =========================================================================
function initStageEvents() {
  const stage = document.getElementById("canvasStage");

  stage.addEventListener("wheel", (e) => {
    e.preventDefault();
    const f = e.deltaY < 0 ? 1.1 : 0.91;
    APP.zoom = Math.max(0.25, Math.min(3.5, APP.zoom * f));
    applyCanvasTransform(); updateFloatBar();
  }, { passive: false });

  stage.addEventListener("pointerdown", (e) => {
    if (e.button === 1 || (_spaceDown && e.button === 0)) {
      e.preventDefault(); _dragMode = "pan"; stage.classList.add("panning");
      const sx = e.clientX, sy = e.clientY, px0 = APP.panX, py0 = APP.panY;
      const om = ev => { APP.panX = px0 + (ev.clientX - sx); APP.panY = py0 + (ev.clientY - sy); applyCanvasTransform(); updateFloatBar(); };
      const ou = () => { window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou); _dragMode = null; stage.classList.remove("panning"); };
      window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
      return;
    }
    if (e.button !== 0 || APP.compareOrig) return;
    const svg = document.getElementById("mainSvg");
    const fig = getCurFig(); if (!fig) return;
    const sc = getScene(fig.id);
    const startPt = clientToSvg(e.clientX, e.clientY);

    // Rubber-band marquee multi-select when dragging empty canvas in select mode!
    if (APP.tool === "select") {
      if (e.target.closest(".svg-atom") || e.target.closest(".sel-handle") || e.target.closest(".conn-handle")) return;
      if (APP.selectedIds.length) { APP.selectedIds = []; renderCanvas(); renderSidebar(); }
      const draft = document.getElementById("draftLayer");
      let curPt = startPt, dragged = false;
      const om = (ev) => {
        curPt = clientToSvg(ev.clientX, ev.clientY);
        if (!dragged && Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y) < 5) return;
        dragged = true; _dragMode = "marquee";
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const w = Math.abs(curPt.x - startPt.x), h = Math.abs(curPt.y - startPt.y);
        if (draft) draft.innerHTML = `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="rgba(37,99,235,0.1)" stroke="#2563eb" stroke-width="1.2" stroke-dasharray="4 2"/>`;
      };
      const ou = () => {
        window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou);
        if (draft) draft.innerHTML = ""; _dragMode = null;
        if (!dragged) return;
        const x0 = Math.min(startPt.x, curPt.x), y0 = Math.min(startPt.y, curPt.y);
        const x1 = Math.max(startPt.x, curPt.x), y1 = Math.max(startPt.y, curPt.y);
        const hits = [];
        for (const [id, b] of Object.entries(_bboxMap)) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (it && it.kind === "plate" && b.width > 300 && b.height > 200) continue; // skip huge canvas frames during marquee
          if (b.x + b.width >= x0 && b.x <= x1 && b.y + b.height >= y0 && b.y <= y1) hits.push(id);
        }
        APP.selectedIds = expandWithGroups(hits);
        renderCanvas(); renderSidebar();
      };
      window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
      return;
    }

    if (!svg.contains(e.target)) return;
    e.preventDefault();

    // Click to insert Textbox
    if (APP.tool === "text") {
      pushHistory();
      const nid = `add_txt_${Date.now().toString(36)}`;
      const item = {
        id: nid, isAdded: true, addType: "text", kind: "text", label: "新文本框",
        x: Math.round(startPt.x), y: Math.round(startPt.y), w: 130, h: 30,
        text: "新标注文字", fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif",
        fontSize: 13, bold: true, italic: false, underline: false, textAlign: "middle",
        colorHex: "#0f172a", whiteHalo: true, boxFill: "", boxStroke: "", rx: 5, rotate: 0, locked: false,
      };
      sc.addedItems.push(item);
      setTool("select"); APP.selectedIds = [nid];
      commitChange();
      setTimeout(() => openInlineTextEditor(item), 35);
      return;
    }

    // Drag to create Shape, Connector, or AI Region
    _dragMode = "create";
    let curPt = startPt;
    const draft = document.getElementById("draftLayer");
    const om = (ev) => {
      curPt = clientToSvg(ev.clientX, ev.clientY);
      if (!draft) return;
      if (APP.tool === "connector") {
        draft.innerHTML = `<line x1="${startPt.x}" y1="${startPt.y}" x2="${curPt.x}" y2="${curPt.y}" stroke="#2563eb" stroke-width="2" stroke-dasharray="4 2"/>`;
      } else {
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const w = Math.abs(curPt.x - startPt.x), h = Math.abs(curPt.y - startPt.y);
        const col = APP.tool === "ai_region" ? "#0f766e" : "#1d4ed8";
        draft.innerHTML = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="5" fill="${hexRgba(col, 0.1)}" stroke="${col}" stroke-width="1.6" stroke-dasharray="5 3"/>`;
      }
    };
    const ou = () => {
      window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou);
      _dragMode = null; if (draft) draft.innerHTML = "";
      if (Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y) < 10) return;

      pushHistory();
      if (APP.tool === "connector") {
        const nid = `add_conn_${Date.now().toString(36)}`;
        sc.addedItems.push({
          id: nid, isAdded: true, addType: "connector", kind: "connector",
          connStyle: APP.activeConn, label: `连线·${CONNECTOR_STYLES.find(c => c.id === APP.activeConn)?.name || "箭头"}`,
          x: Math.round(startPt.x), y: Math.round(startPt.y), x2: Math.round(curPt.x), y2: Math.round(curPt.y),
          midRatio: 0.5, curveOffset: 34, colorHex: "#2563eb", strokeWidth: 2, strokeDash: "none",
          startMarker: "none", endMarker: "arrow", locked: false,
        });
        setTool("select"); APP.selectedIds = [nid]; commitChange();
        showToast("已绘制连线（可拖两端蓝点与中段黄点微调）");
      } else if (APP.tool === "shape") {
        const nid = `add_shp_${Date.now().toString(36)}`;
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const shpMeta = SHAPES_CATALOG.find(s => s.id === APP.activeShape);
        sc.addedItems.push({
          id: nid, isAdded: true, addType: "shape",
          kind: ["rect", "roundrect", "dashed_frame", "corners", "slab25d"].includes(APP.activeShape) ? "plate" : "module",
          shapeType: APP.activeShape, label: `形状·${shpMeta?.name || APP.activeShape}`,
          x: Math.round(x), y: Math.round(y), w: Math.round(Math.abs(curPt.x - startPt.x)), h: Math.round(Math.abs(curPt.y - startPt.y)),
          rx: 8, rotate: 0, fillHex: "#2563eb", fillOpacity: 0.12, gradient: APP.activeShape === "slab25d",
          strokeHex: "#2563eb", strokeWidth: 1.6, strokeDash: APP.activeShape === "dashed_frame" ? "6,4" : "none", locked: false,
        });
        setTool("select"); APP.selectedIds = [nid]; commitChange();
      } else if (APP.tool === "ai_region") {
        const nid = `ai_reg_${Date.now().toString(36)}`;
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        sc.aiRegions.push({
          id: nid, isAiRegion: true, kind: "region", label: `AI 圈选区 ${(sc.aiRegions || []).length + 1}`,
          rect: { x: Math.round(x), y: Math.round(y), w: Math.round(Math.abs(curPt.x - startPt.x)), h: Math.round(Math.abs(curPt.y - startPt.y)) },
        });
        setTool("select"); APP.selectedIds = [nid];
        toggleAiDrawer(true); commitChange();
        document.getElementById("aiPromptInput").focus();
        showToast("已圈选区域，在右侧写明修改需求点「让 AI 直接动手」");
      }
    };
    window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
  });
}

function setTool(tool) {
  if (tool !== "select") exitFormatPainter();
  APP.tool = tool;
  document.querySelectorAll("[data-tool]").forEach(b => b.classList.toggle("active", b.dataset.tool === tool));
  document.getElementById("btnShapeTool").classList.toggle("active", tool === "shape");
  document.getElementById("btnConnTool").classList.toggle("active", tool === "connector");
  const st = document.getElementById("canvasStage");
  st.classList.toggle("tool-crosshair", ["shape", "connector", "ai_region"].includes(tool));
  st.classList.toggle("tool-text", tool === "text");
}
function applyCanvasTransform() {
  document.getElementById("canvasPan").style.transform = `translate(${APP.panX.toFixed(1)}px, ${APP.panY.toFixed(1)}px) scale(${APP.zoom.toFixed(4)})`;
  document.getElementById("zoomVal").textContent = `${Math.round(APP.zoom * 100)}%`;
}
function fitViewport() {
  const fig = getCurFig(); const st = document.getElementById("canvasStage");
  if (!fig || !st) return;
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const pad = window.innerWidth <= 820 ? 20 : 52;
  APP.zoom = Math.min((st.clientWidth - pad) / vw, (st.clientHeight - pad) / vh, 1.05);
  APP.panX = 0; APP.panY = 0;
  applyCanvasTransform(); updateFloatBar();
}

// =========================================================================
// WPS Commands: Align/Distribute, Group/Ungroup, Lock, Duplicate, Delete
// =========================================================================
function alignDistributeSelected(mode) {
  const fig = getCurFig(); if (!fig || APP.selectedIds.length < 2) return;
  const list = APP.selectedIds.filter(id => !isLocked(id, fig) && _bboxMap[id]).map(id => ({ id, it: findItem(id, fig), b: _bboxMap[id] }));
  if (list.length < 2) return;
  pushHistory();
  const moveBy = (rec, dx, dy) => {
    if (rec.it.isAdded) {
      rec.it.x = Math.round(rec.it.x + dx); rec.it.y = Math.round(rec.it.y + dy);
      if (rec.it.addType === "connector") { rec.it.x2 = Math.round(rec.it.x2 + dx); rec.it.y2 = Math.round(rec.it.y2 + dy); }
    } else if (!rec.it.isAiRegion) {
      const bc = getBc(fig.id, rec.id); bc.dx = Math.round(((bc.dx || 0) + dx) * 10) / 10; bc.dy = Math.round(((bc.dy || 0) + dy) * 10) / 10;
    }
  };
  if (mode === "left") { const ref = Math.min(...list.map(r => r.b.x)); list.forEach(r => moveBy(r, ref - r.b.x, 0)); }
  else if (mode === "right") { const ref = Math.max(...list.map(r => r.b.x + r.b.width)); list.forEach(r => moveBy(r, ref - (r.b.x + r.b.width), 0)); }
  else if (mode === "hcenter") { const ref = list.reduce((s, r) => s + r.b.x + r.b.width / 2, 0) / list.length; list.forEach(r => moveBy(r, ref - (r.b.x + r.b.width / 2), 0)); }
  else if (mode === "top") { const ref = Math.min(...list.map(r => r.b.y)); list.forEach(r => moveBy(r, 0, ref - r.b.y)); }
  else if (mode === "bottom") { const ref = Math.max(...list.map(r => r.b.y + r.b.height)); list.forEach(r => moveBy(r, 0, ref - (r.b.y + r.b.height))); }
  else if (mode === "vcenter") { const ref = list.reduce((s, r) => s + r.b.y + r.b.height / 2, 0) / list.length; list.forEach(r => moveBy(r, 0, ref - (r.b.y + r.b.height / 2))); }
  else if (mode === "distribute_h" && list.length >= 3) {
    list.sort((a, b) => a.b.x - b.b.x);
    const x0 = list[0].b.x, x1 = list[list.length - 1].b.x + list[list.length - 1].b.width;
    const sumW = list.reduce((s, r) => s + r.b.width, 0);
    const gap = (x1 - x0 - sumW) / (list.length - 1);
    let cx = x0; list.forEach(r => { moveBy(r, cx - r.b.x, 0); cx += r.b.width + gap; });
  } else if (mode === "distribute_v" && list.length >= 3) {
    list.sort((a, b) => a.b.y - b.b.y);
    const y0 = list[0].b.y, y1 = list[list.length - 1].b.y + list[list.length - 1].b.height;
    const sumH = list.reduce((s, r) => s + r.b.height, 0);
    const gap = (y1 - y0 - sumH) / (list.length - 1);
    let cy = y0; list.forEach(r => { moveBy(r, 0, cy - r.b.y); cy += r.b.height + gap; });
  }
  commitChange(); showToast("已完成对齐/分布");
}

function groupSelected() {
  if (APP.selectedIds.length < 2) { showToast("请先框选或 Shift 多选 2 个以上元素"); return; }
  pushHistory();
  const sc = getScene();
  const gid = `grp_${Date.now().toString(36)}`;
  sc.groups = (sc.groups || []).filter(g => !g.memberIds.some(m => APP.selectedIds.includes(m)));
  sc.groups.push({ id: gid, name: `组合 ${sc.groups.length + 1}`, memberIds: [...APP.selectedIds] });
  commitChange(); showToast(`已将 ${APP.selectedIds.length} 项编为组合 (Ctrl+Shift+G 解组)`);
}
function ungroupSelected() {
  const sc = getScene();
  const before = (sc.groups || []).length;
  pushHistory();
  sc.groups = (sc.groups || []).filter(g => !g.memberIds.some(m => APP.selectedIds.includes(m)));
  if (sc.groups.length < before) { commitChange(); showToast("已取消组合"); }
}
function toggleLockSelected() {
  const fig = getCurFig(); if (!fig || !APP.selectedIds.length) return;
  pushHistory();
  const nextLock = !APP.selectedIds.every(id => isLocked(id, fig));
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig); if (!it) continue;
    if (it.isAdded) it.locked = nextLock;
    else if (!it.isAiRegion) getBc(fig.id, id).locked = nextLock;
  }
  commitChange();
  showToast(nextLock ? "已锁定（防误拖且禁止 AI 误改）" : "已解锁");
}
function duplicateSelected(offset = true) {
  const fig = getCurFig(); if (!fig || !APP.selectedIds.length) return;
  const sc = getScene(fig.id);
  const newIds = [];
  pushHistory();
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig); if (!it) continue;
    const d = offset ? 18 : 0;
    if (it.isAdded) {
      const cp = JSON.parse(JSON.stringify(it));
      cp.id = `add_cp_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 5)}`;
      cp.x += d; cp.y += d; if (cp.addType === "connector") { cp.x2 += d; cp.y2 += d; }
      cp.locked = false;
      sc.addedItems.push(cp); newIds.push(cp.id);
    } else if (it.kind === "text") {
      const bb = _bboxMap[id] || { x: 200, y: 200 };
      const bc = getBc(fig.id, id);
      const nid = `add_txt_${Date.now().toString(36)}`;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "text", kind: "text", label: (bc.textEdit || it.label).slice(0, 14),
        x: Math.round(bb.x + d), y: Math.round(bb.y + bb.height + d), text: bc.textEdit ?? (it.origText || it.label),
        fontFamily: bc.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif", fontSize: 13, bold: Boolean(bc.boldToggle),
        textAlign: "middle", colorHex: bc.colorHex || "#0f172a", whiteHalo: Boolean(bc.whiteHalo), locked: false,
      });
      newIds.push(nid);
    }
  }
  if (newIds.length) { APP.selectedIds = newIds; commitChange(); if (offset) showToast(`已复制 ${newIds.length} 项`); }
}
function deleteSelected() {
  const fig = getCurFig(); if (!fig || !APP.selectedIds.length) return;
  const sc = getScene(fig.id);
  const unlocked = APP.selectedIds.filter(id => !isLocked(id, fig));
  if (!unlocked.length) { showToast("选中对象已锁定，请先解锁再删除"); return; }
  pushHistory();
  for (const id of unlocked) {
    const it = findItem(id, fig); if (!it) continue;
    if (it.isAdded) sc.addedItems = sc.addedItems.filter(x => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = sc.aiRegions.filter(x => x.id !== id); delete sc.blocks[id]; }
    else getBc(fig.id, id).hidden = true;
  }
  APP.selectedIds = [];
  commitChange(); showToast("已删除（Ctrl+Z 可撤销）");
}

// =========================================================================
// Floating Contextual Quick-Bar
// =========================================================================
function updateFloatBar() {
  const fb = document.getElementById("floatBar");
  const fig = getCurFig();
  if (!fig || APP.compareOrig || !APP.selectedIds.length || window.innerWidth <= 820 || _dragMode) { fb.classList.remove("show"); return; }
  const stR = document.getElementById("canvasStage").getBoundingClientRect();
  const node = document.querySelector(`.svg-atom[data-bid="${APP.selectedIds[0]}"]`);
  if (!node) { fb.classList.remove("show"); return; }
  const nr = node.getBoundingClientRect();
  const it = findItem(APP.selectedIds[0], fig); if (!it) { fb.classList.remove("show"); return; }
  const locked = isLocked(it.id, fig);

  let html = "";
  if (APP.selectedIds.length > 1) {
    html = `<span style="font-size:11px;font-weight:700;color:var(--accent);padding:0 5px;">${APP.selectedIds.length} 项</span>
      <button class="fb-btn" data-fb="group" type="button">成组</button>
      <button class="fb-btn" data-fb="dist_h" type="button">横等距</button>
      <button class="fb-btn" data-fb="dist_v" type="button">竖等距</button>
      <span class="fb-sep"></span>
      <button class="fb-btn ai" data-fb="ask_ai" type="button">✦ 问 AI</button>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  } else {
    html = `<button class="fb-btn" data-fb="brush" type="button" title="吸取当前样式刷给别人">格式刷</button>
      <button class="fb-btn ${locked ? "active" : ""}" data-fb="lock" type="button">${locked ? "🔒 已锁" : "🔒 锁"}</button>
      ${it.kind === "text" && !locked ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="dbl" type="button">改字</button><button class="fb-btn" data-fb="halo" type="button">挡线白底</button>` : ""}
      ${!locked ? `<span class="fb-sep"></span><button class="fb-btn ai" data-fb="ask_ai" type="button">✦ 交给 AI</button><button class="fb-btn danger" data-fb="del" type="button">删</button>` : ""}`;
  }
  fb.innerHTML = html; fb.classList.add("show");
  const fw = fb.offsetWidth || 210, fh = fb.offsetHeight || 34;
  let left = Math.max(8, Math.min(stR.width - fw - 8, (nr.left - stR.left) + nr.width / 2 - fw / 2));
  let top = (nr.top - stR.top) - fh - 10;
  if (top < 8) top = Math.min(stR.height - fh - 8, (nr.bottom - stR.top) + 10);
  fb.style.left = `${left.toFixed(0)}px`; fb.style.top = `${top.toFixed(0)}px`;

  fb.querySelectorAll("[data-fb]").forEach(b => {
    b.onclick = () => {
      const a = b.dataset.fb;
      if (a === "group") groupSelected();
      else if (a === "dist_h") alignDistributeSelected("distribute_h");
      else if (a === "dist_v") alignDistributeSelected("distribute_v");
      else if (a === "lock") toggleLockSelected();
      else if (a === "del") deleteSelected();
      else if (a === "dbl") openInlineTextEditor(it);
      else if (a === "halo") { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else getBc(fig.id, it.id).whiteHalo = !getBc(fig.id, it.id).whiteHalo; commitChange(); }
      else if (a === "brush") activateFormatPainter(1);
      else if (a === "ask_ai") { toggleAiDrawer(true); document.getElementById("aiPromptInput").focus(); }
    };
  });
}

function activateFormatPainter(mode) {
  if (!APP.selectedIds.length) { showToast("请先选中一个源元素，再点格式刷"); return; }
  APP.brushStyle = captureBrushStyle(APP.selectedIds[0]);
  if (!APP.brushStyle) return;
  setTool("select");
  APP.brushMode = mode;
  const btn = document.getElementById("btnFormatPainter");
  btn.classList.toggle("active", mode === 1);
  btn.classList.toggle("locked-brush", mode === 2);
  document.getElementById("canvasStage").classList.add("tool-painter");
  document.getElementById("fpBanner").textContent = mode === 2 ? "格式刷已锁定 · 连续点击多个元素刷样式（Esc 退出）" : "格式刷已激活 · 点击目标元素应用样式（双击格式刷可连续刷）";
  document.getElementById("fpBanner").classList.add("show");
}

// =========================================================================
// Left WPS Inspector Sidebar (2 Clean Tabs: 属性 | 图层)
// =========================================================================
function renderSidebar() {
  document.querySelectorAll("[data-stab]").forEach(t => t.classList.toggle("active", t.dataset.stab === APP.sideTab));
  const body = document.getElementById("sideBody");
  const fig = getCurFig(); if (!fig) { body.innerHTML = ""; return; }
  if (APP.sideTab === "props") renderPropsTab(body, fig);
  else renderLayersTab(body, fig);
}

function renderPropsTab(body, fig) {
  const sc = getScene(fig.id);

  // 1. Nothing selected -> Canvas Paper, Global Palette & Snap
  if (!APP.selectedIds.length) {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>整图纸底与边框</span></div>
        <div class="style-grid">${CANVAS_STYLES.map(c => `<div class="st-card ${sc.canvasBgId === c.id ? "active" : ""}" data-cbg="${c.id}"><div class="st-thumb">${c.thumb}</div><div class="st-name">${c.name}</div></div>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>整图学术配色</span></div>
        <div class="style-grid">${GLOBAL_PALETTES.map(p => `<div class="st-card ${sc.paletteId === p.id ? "active" : ""}" data-pal="${p.id}"><div class="st-thumb"><svg viewBox="0 0 80 34"><rect x="4" y="5" width="21" height="24" rx="3" fill="${p.dots[0]}"/><rect x="30" y="5" width="21" height="24" rx="3" fill="${p.dots[1]}"/><rect x="56" y="5" width="20" height="24" rx="3" fill="${p.dots[2]}"/></svg></div><div class="st-name">${p.name}</div></div>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>WPS 级操控提示</span></div>
        <div style="font-size:11.5px;color:var(--ink-3);line-height:1.65;">
          • 空白处拖拉直接<b>框选多选</b><br/>
          • 拖动自动弹出<b>红线智能吸附</b><br/>
          • 选中源元素点<b>格式刷</b>（双击连续刷）<br/>
          • 多选后按 <b>Ctrl+G</b> 成组、<b>Alt+拖</b> 克隆<br/>
          • 点右上 <b>AI 助手</b> 可直接在应用内零 API 改图
        </div>
      </div>`;
    body.querySelectorAll("[data-cbg]").forEach(el => el.onclick = () => { pushHistory(); sc.canvasBgId = el.dataset.cbg; commitChange(); });
    body.querySelectorAll("[data-pal]").forEach(el => el.onclick = () => { pushHistory(); sc.paletteId = el.dataset.pal; commitChange(); });
    return;
  }

  // 2. Multi-selection -> WPS Full 8-Way Align + Distribute + Group/Ungroup
  if (APP.selectedIds.length > 1) {
    const hasGrp = APP.selectedIds.some(id => findGroupOf(id));
    body.innerHTML = `
      <div class="sel-header">
        <span class="sel-pill p-group">多选</span>
        <span class="sel-name">已选中 ${APP.selectedIds.length} 个元素</span>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>对齐方式</span></div>
        <div class="seg">
          <button type="button" data-al="left">左对齐</button>
          <button type="button" data-al="hcenter">水平居中</button>
          <button type="button" data-al="right">右对齐</button>
        </div>
        <div class="seg">
          <button type="button" data-al="top">顶对齐</button>
          <button type="button" data-al="vcenter">垂直居中</button>
          <button type="button" data-al="bottom">底对齐</button>
        </div>
        <div class="row">
          <button type="button" class="btn-sm" data-al="distribute_h" style="flex:1;">水平等距分布</button>
          <button type="button" class="btn-sm" data-al="distribute_v" style="flex:1;">垂直等距分布</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>组合与锁定</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnDoGrp" style="flex:1;">成组 (Ctrl+G)</button>
          ${hasGrp ? `<button type="button" class="btn-sm" id="btnDoUngrp" style="flex:1;">取消组合</button>` : ""}
          <button type="button" class="btn-sm" id="btnBatchLock" style="flex:0.8;">🔒 锁定</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>批量统一颜色</span></div>
        <div class="sw-row">${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-bhex="${sw.hex}" title="${sw.name}"></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm ai" id="btnBatchAi" style="flex:1.2;">✦ 交给 AI 处理这组</button>
          <button type="button" class="btn-sm danger" id="btnBatchDel" style="flex:0.8;">批量删除</button>
        </div>
      </div>`;
    body.querySelectorAll("[data-al]").forEach(b => b.onclick = () => alignDistributeSelected(b.dataset.al));
    document.getElementById("btnDoGrp").onclick = groupSelected;
    const ug = document.getElementById("btnDoUngrp"); if (ug) ug.onclick = ungroupSelected;
    document.getElementById("btnBatchLock").onclick = toggleLockSelected;
    body.querySelectorAll("[data-bhex]").forEach(b => b.onclick = () => {
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig); if (!it) continue;
        if (it.isAdded) { it.colorHex = b.dataset.bhex || it.colorHex; it.strokeHex = b.dataset.bhex || it.strokeHex; }
        else if (!it.isAiRegion) getBc(fig.id, id).colorHex = b.dataset.bhex;
      }
      commitChange();
    });
    document.getElementById("btnBatchAi").onclick = () => { toggleAiDrawer(true); document.getElementById("aiPromptInput").focus(); };
    document.getElementById("btnBatchDel").onclick = deleteSelected;
    return;
  }

  // 3. Single Item Selected
  const it = findItem(APP.selectedIds[0], fig);
  if (!it) { APP.selectedIds = []; renderPropsTab(body, fig); return; }
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, it.id) : null;
  const locked = isLocked(it.id, fig);
  const bb = _bboxMap[it.id] || { x: 0, y: 0, width: 80, height: 40 };

  const hdr = `<div class="sel-header">
    <span class="sel-pill ${it.kind === "text" ? "p-text" : (it.kind === "connector" ? "p-arrow" : "")}">${{ text: "文本框", asset3d: "3D 件", plate: "底框/形状", module: "图形", microplot: "微图", connector: "连线箭头", region: "AI 圈选" }[it.kind] || "元件"}</span>
    <span class="sel-name" title="${escAttr(it.label || it.text)}">${escAttr(it.label || it.text)}</span>
    <button type="button" class="btn-sm ${locked ? "active" : ""}" id="btnHdrLock" style="height:23px;padding:0 6px;" title="锁定/解锁（防误拖及防AI覆盖）">${locked ? "🔒" : "🔓"}</button>
    ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="btn-sm" id="btnHdrReset" style="height:23px;padding:0 6px;font-size:11px;">还原</button>` : ""}
  </div>`;

  // --- C1: RICH TEXTBOX ---
  if (it.kind === "text") {
    const val = it.isAdded ? it.text : (bc.textEdit !== null ? bc.textEdit : (it.origText || it.label));
    const ff = it.isAdded ? (it.fontFamily || FONT_FAMILIES[0].id) : (bc.fontFamily || FONT_FAMILIES[0].id);
    const col = it.isAdded ? (it.colorHex || "#0f172a") : (bc.colorHex || "");
    const bOn = it.isAdded ? Boolean(it.bold) : Boolean(bc.boldToggle);
    const iOn = it.isAdded ? Boolean(it.italic) : Boolean(bc.italicToggle);
    const uOn = it.isAdded ? Boolean(it.underline) : Boolean(bc.underlineToggle);
    const hOn = it.isAdded ? Boolean(it.whiteHalo) : Boolean(bc.whiteHalo);
    const boxOn = Boolean(it.isAdded ? (it.boxFill || it.boxStroke) : (bc.boxFill || bc.boxStroke));
    const rot = it.isAdded ? (it.rotate || 0) : (bc.rotate || 0);

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>文字内容</span><span class="sec-sub">画布双击直改</span></div>
        <textarea class="in-area" id="pText" style="min-height:52px;">${escAttr(val)}</textarea>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>字体与排版</span></div>
        <select class="in-sel" id="pFont">${FONT_FAMILIES.map(f => `<option value="${escAttr(f.id)}" ${ff === f.id ? "selected" : ""}>${f.name}</option>`).join("")}</select>
        <div class="row">
          <button type="button" class="btn-sm" id="pFsDn" style="flex:1;">A−</button>
          <button type="button" class="btn-sm" id="pFsUp" style="flex:1;">A+</button>
          <button type="button" class="btn-sm ${bOn ? "active" : ""}" id="pBold" style="flex:0.8;"><b>B</b></button>
          <button type="button" class="btn-sm ${iOn ? "active" : ""}" id="pItalic" style="flex:0.8;"><i>I</i></button>
          <button type="button" class="btn-sm ${uOn ? "active" : ""}" id="pUnder" style="flex:0.8;"><u>U</u></button>
        </div>
        <div class="row">
          <button type="button" class="btn-sm ${hOn ? "active" : ""}" id="pHalo" style="flex:1;">白色挡线光晕</button>
          <button type="button" class="btn-sm ${boxOn ? "active" : ""}" id="pBoxToggle" style="flex:1;">带底框文本框</button>
        </div>
        <div class="seg">
          <button type="button" data-ta="start">左对齐</button>
          <button type="button" data-ta="middle">居中</button>
          <button type="button" data-ta="end">右对齐</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>文字颜色</span></div>
        <div class="sw-row">${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${col === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}"></button>`).join("")}
          <input type="color" id="pPickHex" value="${col || "#0f172a"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>角度与操作</span></div>
        <div class="seg">
          <button type="button" data-rot="-90" class="${rot === -90 ? "active" : ""}">竖排 -90°</button>
          <button type="button" data-rot="0" class="${rot === 0 ? "active" : ""}">水平 0°</button>
          <button type="button" data-rot="90" class="${rot === 90 ? "active" : ""}">竖排 +90°</button>
        </div>
        <div class="row">
          <button type="button" class="btn-sm" id="pDup" style="flex:1;">复制 (Ctrl+D)</button>
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    document.getElementById("pText").oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } if (it.isAdded) { it.text = e.target.value; it.label = e.target.value.slice(0, 16) || "文本框"; } else bc.textEdit = e.target.value; commitChange(true); };
    document.getElementById("pFont").onchange = e => { pushHistory(); if (it.isAdded) it.fontFamily = e.target.value; else bc.fontFamily = e.target.value; commitChange(); };
    document.getElementById("pFsDn").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.max(8, (it.fontSize || 13) - 1); else bc.fontDelta = (bc.fontDelta || 0) - 1; commitChange(); };
    document.getElementById("pFsUp").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.min(44, (it.fontSize || 13) + 1); else bc.fontDelta = (bc.fontDelta || 0) + 1; commitChange(); };
    document.getElementById("pBold").onclick = () => { pushHistory(); if (it.isAdded) it.bold = !it.bold; else bc.boldToggle = !bc.boldToggle; commitChange(); };
    document.getElementById("pItalic").onclick = () => { pushHistory(); if (it.isAdded) it.italic = !it.italic; else bc.italicToggle = !bc.italicToggle; commitChange(); };
    document.getElementById("pUnder").onclick = () => { pushHistory(); if (it.isAdded) it.underline = !it.underline; else bc.underlineToggle = !bc.underlineToggle; commitChange(); };
    document.getElementById("pHalo").onclick = () => { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else bc.whiteHalo = !bc.whiteHalo; commitChange(); };
    document.getElementById("pBoxToggle").onclick = () => {
      pushHistory();
      const target = it.isAdded ? it : bc;
      if (target.boxFill || target.boxStroke) { target.boxFill = ""; target.boxStroke = ""; }
      else { target.boxFill = "#ffffff"; target.boxStroke = "#94a3b8"; }
      commitChange();
    };
    body.querySelectorAll("[data-ta]").forEach(b => b.onclick = () => { pushHistory(); if (it.isAdded) it.textAlign = b.dataset.ta; else bc.textAlign = b.dataset.ta; commitChange(); });
    body.querySelectorAll("[data-rot]").forEach(b => b.onclick = () => { pushHistory(); if (it.isAdded) it.rotate = Number(b.dataset.rot); else bc.rotate = Number(b.dataset.rot); commitChange(); });
    bindColorPick(body, hex => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#0f172a"; else bc.colorHex = hex; commitChange(); });
    document.getElementById("pDup").onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C2: FULL CONNECTOR / ARROW ---
  if (it.kind === "connector") {
    const dash = it.isAdded ? (it.strokeDash || "none") : (bc.strokeDash || "none");
    const lw = it.isAdded ? (it.strokeWidth || 2) : (bc.strokeWidth || 1.8);
    const col = it.isAdded ? (it.colorHex || "#2563eb") : (bc.colorHex || "");
    const sm = it.isAdded ? (it.startMarker || "none") : (bc.startMarker || "keep");
    const em = it.isAdded ? (it.endMarker || "arrow") : (bc.endMarker || "keep");

    body.innerHTML = hdr + `
      ${it.isAdded ? `<div class="sec"><div class="sec-hd"><span>连线形态</span></div>
        <select class="in-sel" id="pConnStyle">${CONNECTOR_STYLES.map(c => `<option value="${c.id}" ${it.connStyle === c.id ? "selected" : ""}>${c.name}</option>`).join("")}</select>
      </div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>线型与粗细</span></div>
        <div class="seg">${DASH_OPTIONS.map(d => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
        <div class="slider-row">
          <label>粗细</label>
          <input type="range" id="pLw" min="0.5" max="6" step="0.2" value="${lw}"/>
          <span class="val">${Number(lw).toFixed(1)}px</span>
        </div>
        <div class="grid-4">
          ${[1.0, 1.8, 2.8, 4.0].map(v => `<button type="button" class="btn-sm ${Math.abs(lw - v) < 0.15 ? "active" : ""}" data-qlw="${v}" style="height:23px;font-size:11px;">${v}px</button>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>起止端点样式</span></div>
        <div class="grid-2">
          <div><div class="sec-sub" style="margin-bottom:3px;">起点</div><select class="in-sel" id="pStartMk">${MARKER_OPTIONS.map(m => `<option value="${m.id}" ${sm === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
          <div><div class="sec-sub" style="margin-bottom:3px;">终点</div><select class="in-sel" id="pEndMk">${MARKER_OPTIONS.map(m => `<option value="${m.id}" ${em === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>线箭颜色</span></div>
        <div class="sw-row">${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${col === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}"></button>`).join("")}
          <input type="color" id="pPickHex" value="${col || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>
      <div class="sec">
        <div class="row">
          ${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    const cs = document.getElementById("pConnStyle"); if (cs) cs.onchange = e => { pushHistory(); it.connStyle = e.target.value; commitChange(); };
    body.querySelectorAll("[data-dash]").forEach(b => b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.dash; else bc.strokeDash = b.dataset.dash; commitChange(); });
    document.getElementById("pLw").oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseFloat(e.target.value); if (it.isAdded) it.strokeWidth = v; else bc.strokeWidth = v; e.target.nextElementSibling.textContent = `${v.toFixed(1)}px`; commitChange(true); };
    body.querySelectorAll("[data-qlw]").forEach(b => b.onclick = () => { pushHistory(); const v = parseFloat(b.dataset.qlw); if (it.isAdded) it.strokeWidth = v; else bc.strokeWidth = v; commitChange(); });
    document.getElementById("pStartMk").onchange = e => { pushHistory(); if (it.isAdded) it.startMarker = e.target.value; else bc.startMarker = e.target.value; commitChange(); };
    document.getElementById("pEndMk").onchange = e => { pushHistory(); if (it.isAdded) it.endMarker = e.target.value; else bc.endMarker = e.target.value; commitChange(); };
    bindColorPick(body, hex => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#2563eb"; else bc.colorHex = hex; commitChange(); });
    const dp = document.getElementById("pDup"); if (dp) dp.onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C3: ADDED SHAPE OR ORIGINAL PLATE ---
  if (it.addType === "shape" || it.kind === "plate") {
    const col = it.isAdded ? (it.strokeHex || "#2563eb") : (bc.colorHex || "");
    const fOp = Math.round((it.isAdded ? (it.fillOpacity ?? 0.12) : (bc.fillOpacity ?? 0.24)) * 100);
    const rx = it.isAdded ? (it.rx ?? 8) : (bc.rx ?? 6);
    const dash = it.isAdded ? (it.strokeDash || "none") : (bc.strokeDash || "none");

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>${it.isAdded ? "切换形状" : "底框样式"}</span></div>
        ${it.isAdded
          ? `<select class="in-sel" id="pShpType">${SHAPES_CATALOG.map(s => `<option value="${s.id}" ${it.shapeType === s.id ? "selected" : ""}>${s.name}</option>`).join("")}</select>`
          : `<div class="grid-2">${PLATE_STYLES.map(ps => `<button type="button" class="btn-sm ${(bc.styleId || "keep") === ps.id ? "active" : ""}" data-ps="${ps.id}">${ps.name}</button>`).join("")}</div>`}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>填充、渐变与边框</span></div>
        <div class="sw-row">${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${col === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}"></button>`).join("")}
          <input type="color" id="pPickHex" value="${col || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
        ${it.isAdded ? `<button type="button" class="btn-sm ${it.gradient ? "active" : ""}" id="pGrad">柔和渐变填充</button>` : ""}
        <div class="slider-row"><label>填充度</label><input type="range" id="pOp" min="0" max="100" step="5" value="${fOp}"/><span class="val">${fOp}%</span></div>
        <div class="slider-row"><label>圆角</label><input type="range" id="pRx" min="0" max="24" step="2" value="${rx}"/><span class="val">${rx}px</span></div>
        <div class="seg">${DASH_OPTIONS.slice(0, 4).map(d => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
      </div>
      ${it.isAdded ? `<div class="sec"><div class="sec-hd"><span>精确尺寸</span></div>
        <div class="grid-2">
          <div class="num-field"><span>W</span><input type="number" class="in-num" id="pW" value="${Math.round(it.w)}"/></div>
          <div class="num-field"><span>H</span><input type="number" class="in-num" id="pH" value="${Math.round(it.h)}"/></div>
        </div></div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>层级顺序</span></div>
        <div class="grid-4">
          <button type="button" class="btn-sm" data-z="front">置顶</button>
          <button type="button" class="btn-sm" data-z="up">上移</button>
          <button type="button" class="btn-sm" data-z="down">下移</button>
          <button type="button" class="btn-sm" data-z="back">置底</button>
        </div>
        <div class="row">
          ${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    const stSel = document.getElementById("pShpType"); if (stSel) stSel.onchange = e => { pushHistory(); it.shapeType = e.target.value; commitChange(); };
    body.querySelectorAll("[data-ps]").forEach(b => b.onclick = () => { pushHistory(); bc.styleId = b.dataset.ps; commitChange(); });
    bindColorPick(body, hex => { pushHistory(); if (it.isAdded) { it.fillHex = hex || "#2563eb"; it.strokeHex = hex || "#2563eb"; } else bc.colorHex = hex; commitChange(); });
    const gBtn = document.getElementById("pGrad"); if (gBtn) gBtn.onclick = () => { pushHistory(); it.gradient = !it.gradient; commitChange(); };
    document.getElementById("pOp").oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10) / 100; if (it.isAdded) it.fillOpacity = v; else bc.fillOpacity = v; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
    document.getElementById("pRx").oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10); if (it.isAdded) it.rx = v; else bc.rx = v; e.target.nextElementSibling.textContent = `${v}px`; commitChange(true); };
    body.querySelectorAll("[data-dash]").forEach(b => b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.dash; else bc.strokeDash = b.dataset.dash; commitChange(); });
    const pw = document.getElementById("pW"), ph = document.getElementById("pH");
    if (pw) pw.onchange = () => { pushHistory(); it.w = Math.max(12, Number(pw.value) || it.w); commitChange(); };
    if (ph) ph.onchange = () => { pushHistory(); it.h = Math.max(12, Number(ph.value) || it.h); commitChange(); };
    bindZOrder(body, it, bc);
    const dp = document.getElementById("pDup"); if (dp) dp.onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C4: 3D / GRAPHIC / MICROPLOT / MODULE ---
  const cands = getSlotCandidates(it);
  const domNode = document.querySelector(`.svg-atom[data-bid="${it.id}"]`);
  const hasImg = Boolean(domNode && domNode.querySelector("image"));
  const scPct = Math.round((bc ? bc.scale || 1 : 1) * 100);
  const opPct = Math.round((bc ? (bc.opacity ?? 1) : 1) * 100);

  body.innerHTML = hdr + `
    ${!it.isAiRegion ? `<div class="sec">
      <div class="sec-hd">
        <span>换同义图${cands.length ? `（${cands.length}）` : ""}</span>
        <div class="row">
          <button type="button" class="btn-sm" id="btnUpLocal" style="height:22px;font-size:11px;padding:0 7px;">+ 传本地图</button>
          ${bc && (bc.assetId || bc.customAssetUri) ? `<button type="button" class="btn-sm" id="btnClrSwap" style="height:22px;font-size:11px;padding:0 7px;">还原</button>` : ""}
        </div>
      </div>
      ${cands.length ? `<div class="swap-grid">${cands.map(c => `<div class="swap-card ${bc && bc.assetId === c.id && !bc.customAssetUri ? "active" : ""}" data-aid="${escAttr(c.id)}" data-aname="${escAttr(c.aname)}"><div class="swap-thumb">${c.preview}</div><div class="swap-lbl">${escAttr(c.label)}</div></div>`).join("")}</div>` : `<div style="font-size:11px;color:var(--ink-3);">暂无预置同义图，可点右上「+ 传本地图」或打开右侧「AI 助手」定制重画。</div>`}
    </div>
    <div class="sec">
      <div class="sec-hd"><span>大小、翻转与层级</span></div>
      <div class="slider-row"><label>缩放</label><input type="range" id="pScale" min="40" max="200" step="5" value="${scPct}"/><span class="val">${scPct}%</span></div>
      <div class="slider-row"><label>透明度</label><input type="range" id="pOp" min="20" max="100" step="5" value="${opPct}"/><span class="val">${opPct}%</span></div>
      <div class="grid-4">
        <button type="button" class="btn-sm ${bc && bc.flipX ? "active" : ""}" id="pFlip">翻转</button>
        <button type="button" class="btn-sm" data-z="front">置顶</button>
        <button type="button" class="btn-sm" data-z="up">上移</button>
        <button type="button" class="btn-sm" data-z="back">置底</button>
      </div>
    </div>
    ${hasImg ? `<div class="sec">
      <div class="sec-hd"><span>图像处理</span></div>
      <div class="seg">
        <button type="button" data-tone="orig" class="${bc.rasterTone === "orig" ? "active" : ""}">原图</button>
        <button type="button" data-tone="bright" class="${bc.rasterTone === "bright" ? "active" : ""}">清透</button>
        <button type="button" data-tone="clay" class="${bc.rasterTone === "clay" ? "active" : ""}">白模灰</button>
        <button type="button" data-tone="crisp" class="${bc.rasterTone === "crisp" ? "active" : ""}">锐利</button>
      </div>
      <button type="button" class="btn-sm btn-full" id="btnKeyW">一键去除白色背景（透明融入）</button>
    </div>` : `<div class="sec">
      <div class="sec-hd"><span>矢量颜色</span></div>
      <div class="sw-row">${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${bc && bc.colorHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}"></button>`).join("")}
        <input type="color" id="pPickHex" value="${(bc && bc.colorHex) || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
      </div>
    </div>`}` : `<div style="font-size:12px;color:var(--ai);line-height:1.6;">这是紫色 AI 圈选区，请在右侧「AI 助手」里输入具体修改要求并点击「让 AI 直接动手」。</div>`}
    <div class="sec">
      <div class="row">
        <button type="button" class="btn-sm ai" id="pGoAi" style="flex:1.4;">✦ 让 AI 优化这块</button>
        <button type="button" class="btn-sm danger" id="pDel" style="flex:0.8;">删除</button>
      </div>
    </div>`;

  bindHdrActions(fig, it);
  body.querySelectorAll(".swap-card").forEach(card => card.onclick = () => {
    pushHistory();
    if (bc.assetId === card.dataset.aid && !bc.customAssetUri) { bc.assetId = ""; bc.assetName = ""; }
    else { bc.assetId = card.dataset.aid; bc.assetName = card.dataset.aname; bc.customAssetUri = ""; }
    commitChange();
  });
  const ul = document.getElementById("btnUpLocal");
  if (ul) ul.onclick = () => {
    const inp = document.getElementById("assetUploadInput"); inp.value = "";
    inp.onchange = ev => {
      const f = ev.target.files?.[0]; if (!f) return;
      const rd = new FileReader();
      rd.onload = () => { pushHistory(); bc.customAssetUri = String(rd.result || ""); bc.assetId = "local_" + f.name; bc.assetName = "本地:" + f.name; commitChange(); showToast("已替换，可点「一键去白底」"); };
      rd.readAsDataURL(f);
    };
    inp.click();
  };
  const cs = document.getElementById("btnClrSwap"); if (cs) cs.onclick = () => { pushHistory(); bc.assetId = ""; bc.assetName = ""; bc.customAssetUri = ""; commitChange(); };
  const ps = document.getElementById("pScale"); if (ps) ps.oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } bc.scale = parseInt(e.target.value, 10) / 100; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
  const po = document.getElementById("pOp"); if (po) po.oninput = e => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } bc.opacity = parseInt(e.target.value, 10) / 100; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
  const pf = document.getElementById("pFlip"); if (pf) pf.onclick = () => { pushHistory(); bc.flipX = !bc.flipX; commitChange(); };
  bindZOrder(body, it, bc);
  body.querySelectorAll("[data-tone]").forEach(b => b.onclick = () => { pushHistory(); bc.rasterTone = b.dataset.tone; commitChange(); });
  const kw = document.getElementById("btnKeyW");
  if (kw) kw.onclick = () => {
    const im = domNode?.querySelector("image");
    const u = im ? (im.getAttribute("href") || im.getAttribute("xlink:href") || "") : "";
    if (!u) return;
    keyWhiteDataUri(u, png => { pushHistory(); bc.customAssetUri = png; bc.assetName = bc.assetName || `${it.label}(透明底)`; commitChange(); showToast("已去除白色背景"); });
  };
  bindColorPick(body, hex => { pushHistory(); bc.colorHex = hex; commitChange(); });
  document.getElementById("pGoAi").onclick = () => { toggleAiDrawer(true); document.getElementById("aiPromptInput").focus(); };
  document.getElementById("pDel").onclick = deleteSelected;
}

function bindHdrActions(fig, it) {
  document.getElementById("btnHdrLock").onclick = toggleLockSelected;
  const rb = document.getElementById("btnHdrReset");
  if (rb) rb.onclick = () => { pushHistory(); delete getScene(fig.id).blocks[it.id]; commitChange(); showToast("已还原"); };
}
function bindColorPick(body, cb) {
  body.querySelectorAll("[data-hex]").forEach(b => b.onclick = () => cb(b.dataset.hex));
  const pk = document.getElementById("pPickHex"); if (pk) pk.onchange = e => cb(e.target.value);
}
function bindZOrder(body, it, bc) {
  body.querySelectorAll("[data-z]").forEach(b => b.onclick = () => {
    pushHistory();
    const target = it.isAdded ? it : bc;
    const z = b.dataset.z;
    target.zOffset = z === "front" ? 40 : (z === "back" ? -40 : (target.zOffset || 0) + (z === "up" ? 1 : -1));
    commitChange();
  });
}

function renderLayersTab(body, fig) {
  const sc = getScene(fig.id);
  const all = getAllItems(fig);
  const kw = (APP.layerSearch || "").trim().toLowerCase();
  const items = all.filter(it => {
    if (APP.layerFilter === "text" && it.kind !== "text") return false;
    if (APP.layerFilter === "graphic" && !["asset3d", "module", "microplot"].includes(it.kind)) return false;
    if (APP.layerFilter === "plate" && it.kind !== "plate") return false;
    if (APP.layerFilter === "connector" && it.kind !== "connector") return false;
    if (APP.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (kw && !String(it.label || it.text || "").toLowerCase().includes(kw)) return false;
    return true;
  });

  body.innerHTML = `
    <input type="text" class="in-text" id="inLSearch" placeholder="搜索文字或组件..." value="${escAttr(APP.layerSearch)}"/>
    <div class="filter-pills">
      ${[["all", "全部"], ["text", "文字"], ["graphic", "图形3D"], ["plate", "底框"], ["connector", "连线"], ["added", "新增"]].map(([id, l]) => `<button type="button" class="f-pill ${APP.layerFilter === id ? "active" : ""}" data-lf="${id}">${l}</button>`).join("")}
    </div>
    <div class="layer-list">
      ${items.map(it => {
        const bc = it.isAdded ? null : sc.blocks[it.id];
        const hid = Boolean(bc && bc.hidden);
        const lck = isLocked(it.id, fig);
        const act = APP.selectedIds.includes(it.id);
        return `<div class="layer-row ${act ? "active" : ""} ${hid ? "is-hidden" : ""}" data-lid="${escAttr(it.id)}">
          <span class="layer-name">${escAttr(it.label || it.text || it.id)}</span>
          <button type="button" class="layer-mini ${lck ? "locked" : ""}" data-lck="${escAttr(it.id)}" title="锁定">${lck ? "🔒" : "·"}</button>
          ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="layer-mini" data-eye="${escAttr(it.id)}" title="显隐">${hid ? "◌" : "◉"}</button>` : ""}
        </div>`;
      }).join("")}
    </div>`;

  document.getElementById("inLSearch").oninput = e => { APP.layerSearch = e.target.value; renderLayersTab(body, fig); };
  body.querySelectorAll("[data-lf]").forEach(b => b.onclick = () => { APP.layerFilter = b.dataset.lf; renderLayersTab(body, fig); });
  body.querySelectorAll("[data-lid]").forEach(r => r.onclick = e => {
    if (e.target.closest("[data-lck]") || e.target.closest("[data-eye]")) return;
    APP.selectedIds = e.shiftKey ? [...new Set([...APP.selectedIds, r.dataset.lid])] : [r.dataset.lid];
    renderCanvas(); renderLayersTab(body, fig);
  });
  body.querySelectorAll("[data-lck]").forEach(b => b.onclick = e => {
    e.stopPropagation(); pushHistory();
    const it = findItem(b.dataset.lck, fig);
    if (it?.isAdded) it.locked = !it.locked; else getBc(fig.id, b.dataset.lck).locked = !getBc(fig.id, b.dataset.lck).locked;
    commitChange();
  });
  body.querySelectorAll("[data-eye]").forEach(b => b.onclick = e => {
    e.stopPropagation(); pushHistory();
    const bc = getBc(fig.id, b.dataset.eye); bc.hidden = !bc.hidden;
    commitChange();
  });
}

// =========================================================================
// Right Collapsible In-App AI Copilot Drawer + Live SSE Sync
// =========================================================================
function toggleAiDrawer(forceState) {
  APP.aiDrawerOpen = forceState !== undefined ? Boolean(forceState) : !APP.aiDrawerOpen;
  document.getElementById("workspaceGrid").classList.toggle("ai-open", APP.aiDrawerOpen);
  document.getElementById("btnToggleAiDrawer").classList.toggle("active", APP.aiDrawerOpen);
  renderAiDrawerMeta();
  setTimeout(fitViewport, 200);
}

function renderAiDrawerMeta() {
  const fig = getCurFig(); if (!fig) return;
  const sc = getScene(fig.id);
  const hint = document.getElementById("aiTargetHint");
  if (APP.selectedIds.length === 1) {
    const it = findItem(APP.selectedIds[0], fig);
    hint.textContent = `针对「${it?.label || it?.text || APP.selectedIds[0]}」下达指令`;
  } else if (APP.selectedIds.length > 1) {
    hint.textContent = `针对当前选中的 ${APP.selectedIds.length} 个元素下达指令`;
  } else {
    hint.textContent = "针对当前整张图下达指令";
  }

  const hl = document.getElementById("aiHistoryList");
  const hist = (sc.aiHistory || []).slice(-5).reverse();
  hl.innerHTML = hist.length
    ? hist.map(h => `<div class="hist-card"><div><b>${escAttr(h.note)}</b>（${h.opsCount} 项操作）</div><div class="h-meta">${escAttr(h.ts)}</div></div>`).join("")
    : `<div style="font-size:11px;color:var(--ink-3);">暂无 AI 操作记录，输入需求点上方按钮即可让 AI 实时画给你看。</div>`;

  const ml = document.getElementById("aiMemoryList");
  const pr = APP.memories.projectRules || [];
  const up = APP.memories.userPreferences || [];
  document.getElementById("memSummaryCount").textContent = `项目 ${pr.length} · 个人 ${up.length}`;
  const merged = [...pr.slice(-3).map(r => `[项目] ${r.summary}`), ...up.slice(-2).map(r => `[长期] ${r.summary}`)];
  ml.innerHTML = merged.length
    ? merged.map(t => `<div class="hist-card" style="font-size:11px;color:var(--ink-2);">${escAttr(t)}</div>`).join("")
    : `<div style="font-size:11px;color:var(--ink-3);">导出成图后可一键沉淀本次修改习惯，AI 越用越懂你。</div>`;
}

async function runInAppAi(instruction) {
  const fig = getCurFig(); if (!fig) return;
  const txt = (instruction || document.getElementById("aiPromptInput").value || "").trim();
  if (!txt) { showToast("请先写一句你想让 AI 怎么改"); return; }
  // Force sync latest geometry before AI inspects!
  await apiPost("/api/scene", { figId: fig.id, scene: getScene(fig.id), bump: false });
  const box = document.getElementById("aiStreamBox");
  box.style.display = "block"; box.textContent = "正在通过本机 agy.exe 连接实时画布...\n";
  document.getElementById("aiDot").classList.add("busy");
  const res = await apiPost("/api/ai/run", { figId: fig.id, instruction: txt, selectedIds: APP.selectedIds });
  if (!res.ok) {
    document.getElementById("aiDot").classList.remove("busy");
    box.textContent += `\n[提示] ${res.error || "启动失败"}`;
    showToast(res.error || "启动失败");
  }
}

function connectLiveEvents() {
  const es = new EventSource("/api/events");
  es.addEventListener("scene_update", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      if (d.actor === "ai" && d.scene) {
        if (d.figId === APP.figId) pushHistory(true);
        APP.scenes[d.figId] = d.scene;
        if (d.figId === APP.figId) { renderCanvas(); renderSidebar(); renderAiDrawerMeta(); }
        showToast(`AI 已实时更新画布：${d.note || "完成"}（Ctrl+Z 可撤回）`);
      }
    } catch (e) {}
  });
  es.addEventListener("ai_status", (ev) => {
    const d = JSON.parse(ev.data);
    document.getElementById("aiDot").classList.toggle("busy", Boolean(d.running));
    if (d.stage) { const b = document.getElementById("aiStreamBox"); b.style.display = "block"; b.textContent += d.stage + "\n"; b.scrollTop = b.scrollHeight; }
  });
  es.addEventListener("ai_stream", (ev) => {
    const d = JSON.parse(ev.data);
    const b = document.getElementById("aiStreamBox"); b.style.display = "block"; b.textContent += d.text + "\n"; b.scrollTop = b.scrollHeight;
  });
  es.addEventListener("ai_done", (ev) => {
    const d = JSON.parse(ev.data);
    document.getElementById("aiDot").classList.remove("busy");
    const b = document.getElementById("aiStreamBox"); b.style.display = "block";
    b.textContent += `\n${d.ok ? "✓ 完成：" : "✗ 提示："}${d.reply || ""}`;
    b.scrollTop = b.scrollHeight;
  });
  es.addEventListener("project_changed", () => bootApp());
  es.onerror = () => { document.getElementById("sbLiveStatus").textContent = "○ 重连协同服务中..."; };
  es.onopen = () => { document.getElementById("sbLiveStatus").textContent = "● 实时协同已连接"; };
}

// =========================================================================
// Publication Export (600 DPI PNG / Native PPTX / Clean SVG) + 10s Learning Review
// =========================================================================
function serializeCleanSvg() {
  const clone = document.getElementById("mainSvg").cloneNode(true);
  ["overlayLayer", "draftLayer", "aiMarkersLayer", "snapGuidesLayer"].forEach(id => { const el = clone.querySelector(`#${id}`); if (el) el.remove(); });
  clone.querySelectorAll('[data-hit-pad="1"], [data-hidden="1"]').forEach(el => el.remove());
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
}
function dlBlob(blob, name) {
  const u = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = u; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 1200);
}

async function doExportPublication(kind) {
  const fig = getCurFig(); if (!fig) return;
  showToast(kind === "pptx" ? "正在生成原生可拆改 PPTX（带锚点连接器）..." : "正在渲染 600 DPI 彩稿与灰度稿...");
  await apiPost("/api/scene", { figId: fig.id, scene: getScene(fig.id), bump: false });
  const svgStr = serializeCleanSvg();
  const res = await apiPost(kind === "pptx" ? "/api/export/pptx" : "/api/export/png", { figId: fig.id, svg: svgStr });
  if (!res.ok) { showToast("导出失败：" + (res.error || res.log || "")); return; }
  APP.lastExportDir = res.pptxPath || res.pngPath || res.svgPath || "";
  openLearningReviewModal(kind === "pptx" ? "原生可拆改 PPTX 已生成" : "600 DPI 出版彩稿/灰度稿已生成", res);
}

function openLearningReviewModal(title, exportRes = null) {
  document.getElementById("reviewTitle").textContent = `${title} · 10 秒协作经验微复盘`;
  const body = document.getElementById("reviewBody");
  const openBtn = document.getElementById("btnOpenExportDir");
  openBtn.style.display = exportRes ? "inline-flex" : "none";

  let html = "";
  if (exportRes) {
    const lines = [];
    if (exportRes.pngPath) lines.push(`600 DPI 彩稿：${exportRes.pngPath}`);
    if (exportRes.grayPath) lines.push(`600 DPI 灰度稿：${exportRes.grayPath}`);
    if (exportRes.pptxPath) lines.push(`原生可拆改 PPTX：${exportRes.pptxPath}（审计错误：${(exportRes.auditErrors || []).length}）`);
    if (exportRes.svgPath) lines.push(`纯净矢量 SVG：${exportRes.svgPath}`);
    html += `<div class="export-result-box"><strong>✓ 本地出版成品已导出：</strong><br/>${lines.map(escAttr).join("<br/>")}</div>`;
  }

  const lessons = (exportRes && exportRes.trace && exportRes.trace.lessons) || APP.lastLessons || [];
  APP.lastLessons = lessons;
  if (lessons.length) {
    html += `<div style="font-size:12px;color:var(--ink-2);font-weight:600;margin-top:4px;">系统对比 AI 初稿与你的手修记录，提炼出 ${lessons.length} 条可学习经验（一键选择去向，防污染通用规则）：</div>`;
    lessons.forEach((ls, idx) => {
      const def = ls.suggestedTier || "project";
      html += `<div class="lesson-card" data-lidx="${idx}">
        <div class="l-cat">${escAttr(ls.category)}</div>
        <div class="l-txt">${escAttr(ls.summary)}</div>
        <div class="seg" data-lseg="${idx}">
          <button type="button" data-tier="skip">本次特例不记</button>
          <button type="button" data-tier="project" class="${def === "project" ? "active" : ""}">仅本项目记住</button>
          <button type="button" data-tier="user_pref" class="${def === "user_pref" ? "active" : ""}">长期个人偏好</button>
          <button type="button" data-tier="skill_proposal" class="${def === "skill_proposal" ? "active" : ""}">提报升级 Skill</button>
        </div>
      </div>`;
    });
  } else {
    html += `<div style="font-size:12px;color:var(--ink-3);padding:10px 0;">本次暂无新增的重复手修规律，可直接关闭继续改图。</div>`;
  }

  body.innerHTML = html;
  body.querySelectorAll("[data-lseg]").forEach(seg => {
    seg.querySelectorAll("button").forEach(b => b.onclick = () => {
      seg.querySelectorAll("button").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
    });
  });
  document.getElementById("reviewModal").classList.add("open");
}

// =========================================================================
// Boot & Global Bindings
// =========================================================================
async function bootApp() {
  const data = await apiGet("/api/bootstrap");
  APP.boot = data; APP.payload = data.payload; APP.scenes = data.scenes || {};
  APP.memories = data.memories || APP.memories;
  const projName = (data.projectDir || "").split(/[\\/]/).filter(Boolean).pop() || "当前工程";
  document.getElementById("projNameLabel").textContent = projName.slice(0, 12);
  document.getElementById("aiSubbar").textContent = data.agyAvailable
    ? "● 本机 agy.exe 已就绪（零额外 API）· 实时操控同一张活画布"
    : "○ 未检测到 agy.exe · 可通过复制指令或本地 MCP 协同外部 AI";

  const sel = document.getElementById("figureSelect");
  const figs = APP.payload.figures || [];
  sel.innerHTML = figs.map(f => `<option value="${f.id}">${escAttr(f.name)}</option>`).join("");
  APP.figId = data.activeFigId || (figs[0]?.id || "");
  sel.value = APP.figId;
  APP.selectedIds = [];
  renderCanvas(); renderSidebar(); renderAiDrawerMeta(); updateHistoryButtons();
  requestAnimationFrame(fitViewport);
}

function initUI() {
  // Build Shape & Connector Popover Picker Grids
  document.getElementById("shapePickerGrid").innerHTML = SHAPES_CATALOG.map(s => `<button type="button" class="pick-tile ${APP.activeShape === s.id ? "active" : ""}" data-pick-shape="${s.id}">${s.icon}<span>${s.name}</span></button>`).join("");
  document.getElementById("connPickerGrid").innerHTML = CONNECTOR_STYLES.map(c => `<button type="button" class="pick-tile ${APP.activeConn === c.id ? "active" : ""}" data-pick-conn="${c.id}">${c.icon}<span>${c.name}</span></button>`).join("");

  const closePops = () => document.querySelectorAll(".pop-panel").forEach(p => p.classList.remove("open"));
  document.addEventListener("click", e => { if (!e.target.closest(".pop-wrap")) closePops(); });

  document.getElementById("btnShapeTool").onclick = e => { e.stopPropagation(); const m = document.getElementById("shapeMenu"); const o = m.classList.contains("open"); closePops(); if (!o) m.classList.add("open"); };
  document.getElementById("btnConnTool").onclick = e => { e.stopPropagation(); const m = document.getElementById("connMenu"); const o = m.classList.contains("open"); closePops(); if (!o) m.classList.add("open"); };
  document.getElementById("btnExportMenu").onclick = e => { e.stopPropagation(); const m = document.getElementById("exportMenu"); const o = m.classList.contains("open"); closePops(); if (!o) m.classList.add("open"); };

  document.querySelectorAll("[data-pick-shape]").forEach(b => b.onclick = () => {
    APP.activeShape = b.dataset.pickShape;
    document.querySelectorAll("[data-pick-shape]").forEach(x => x.classList.toggle("active", x === b));
    closePops(); setTool("shape"); showToast(`已选形状「${b.innerText.trim()}」，在画布拖拽绘制`);
  });
  document.querySelectorAll("[data-pick-conn]").forEach(b => b.onclick = () => {
    APP.activeConn = b.dataset.pickConn;
    document.querySelectorAll("[data-pick-conn]").forEach(x => x.classList.toggle("active", x === b));
    closePops(); setTool("connector"); showToast(`已选「${b.innerText.trim()}」，在画布拖拽绘制`);
  });

  document.querySelectorAll("[data-tool]").forEach(b => b.onclick = () => { closePops(); setTool(b.dataset.tool); });

  // Format Painter: single click = once, double click = locked!
  const fpBtn = document.getElementById("btnFormatPainter");
  fpBtn.onclick = () => { if (APP.brushMode > 0) exitFormatPainter(); else activateFormatPainter(1); };
  fpBtn.ondblclick = () => activateFormatPainter(2);

  document.getElementById("btnPickProject").onclick = async () => {
    const r = await apiPost("/api/project/pick", {});
    if (r.ok) { await bootApp(); showToast("已切换项目工程"); }
  };
  document.getElementById("figureSelect").onchange = e => {
    APP.figId = e.target.value; APP.selectedIds = [];
    renderCanvas(); renderSidebar(); renderAiDrawerMeta(); updateHistoryButtons(); requestAnimationFrame(fitViewport);
  };
  document.getElementById("btnUndo").onclick = undo;
  document.getElementById("btnRedo").onclick = redo;
  document.getElementById("btnSnapToggle").onclick = () => { APP.snapEnabled = !APP.snapEnabled; renderCanvas(); showToast(APP.snapEnabled ? "已开启红线吸附对齐" : "已关闭红线吸附"); };

  const cmp = document.getElementById("btnCompare");
  cmp.addEventListener("pointerdown", () => { APP.compareOrig = true; renderCanvas(); });
  window.addEventListener("pointerup", () => { if (APP.compareOrig) { APP.compareOrig = false; renderCanvas(); } });
  document.getElementById("btnGray").onclick = () => { APP.grayscale = !APP.grayscale; renderCanvas(); };
  document.getElementById("btnZoomOut").onclick = () => { APP.zoom = Math.max(0.25, APP.zoom - 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomIn").onclick = () => { APP.zoom = Math.min(3.5, APP.zoom + 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomFit").onclick = fitViewport;

  document.querySelectorAll("[data-stab]").forEach(t => t.onclick = () => { APP.sideTab = t.dataset.stab; renderSidebar(); });
  document.getElementById("btnToggleAiDrawer").onclick = () => toggleAiDrawer();
  document.getElementById("btnCloseAiDrawer").onclick = () => toggleAiDrawer(false);

  document.querySelectorAll("[data-qprompt]").forEach(b => b.onclick = () => {
    document.getElementById("aiPromptInput").value = b.dataset.qprompt;
    runInAppAi(b.dataset.qprompt);
  });
  document.getElementById("btnRunInAppAi").onclick = () => runInAppAi();
  document.getElementById("btnCopyExtAi").onclick = () => {
    const req = document.getElementById("aiPromptInput").value.trim() || "请检查并优化当前画布";
    const srv = APP.boot?.serverUrl || "http://127.0.0.1:8788";
    const cmd = `请使用本地实时画布工具连接 ${srv}（当前图 ${APP.figId}，选中元素 ${JSON.stringify(APP.selectedIds)}），先 inspect 再调用基本工具完成：${req}`;
    navigator.clipboard?.writeText(cmd).then(() => showToast("已复制外部 AI 协同指令"));
  };
  document.getElementById("btnAiRollback").onclick = async () => {
    const r = await apiPost("/api/ops", { figId: APP.figId, actor: "human", note: "回滚上次 AI 改动", ops: [{ op: "rollback" }] });
    if (r.ok) { await bootApp(); showToast("已回滚上一步 AI 改动"); } else showToast("无可回滚的 AI 改动");
  };

  // Export Menu Actions
  document.getElementById("miPubPng").onclick = () => { closePops(); doExportPublication("png"); };
  document.getElementById("miPubPptx").onclick = () => { closePops(); doExportPublication("pptx"); };
  document.getElementById("miFastSvg").onclick = () => { closePops(); dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${getCurFig()?.name || "fig"}_edited.svg`); showToast("已保存纯净 SVG"); };
  document.getElementById("miFastPng").onclick = () => {
    closePops(); const fig = getCurFig(); if (!fig) return;
    const u = URL.createObjectURL(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }));
    const im = new Image(); im.onload = () => {
      const cv = document.createElement("canvas"); cv.width = (fig.width || 900) * 4; cv.height = (fig.height || 540) * 4;
      const ctx = cv.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
      ctx.drawImage(im, 0, 0, cv.width, cv.height); URL.revokeObjectURL(u);
      cv.toBlob(b => b && dlBlob(b, `${fig.name}_4x.png`), "image/png"); showToast("已下载 4× 高清 PNG");
    }; im.src = u;
  };
  document.getElementById("miLearnReview").onclick = async () => {
    closePops();
    await apiPost("/api/scene", { figId: APP.figId, scene: getScene(), bump: false });
    const tr = await apiGet(`/api/trace?fig=${APP.figId}`);
    APP.lastLessons = tr.lessons || [];
    openLearningReviewModal("协作经验微复盘", null);
  };
  document.getElementById("miResetFig").onclick = () => {
    closePops(); pushHistory();
    APP.scenes[APP.figId] = { figId: APP.figId, version: 1, paletteId: "original", canvasBgId: "pure_white", blocks: {}, addedItems: [], groups: [], aiRegions: [], geometry: {}, aiUndoCount: 0, aiHistory: [] };
    APP.selectedIds = []; commitChange(); showToast("已还原当前图（Ctrl+Z 可撤回）");
  };

  // Learning Review Modal Buttons
  document.getElementById("btnCloseReview").onclick = () => document.getElementById("reviewModal").classList.remove("open");
  document.getElementById("btnSkipLearn").onclick = () => document.getElementById("reviewModal").classList.remove("open");
  document.getElementById("btnOpenExportDir").onclick = () => apiPost("/api/open-folder", { path: APP.lastExportDir });
  document.getElementById("btnSaveLearn").onclick = async () => {
    const decs = [];
    document.querySelectorAll("[data-lidx]").forEach(card => {
      const idx = Number(card.dataset.lidx);
      const ls = APP.lastLessons[idx];
      const act = card.querySelector(".seg button.active");
      if (ls && act) decs.push({ category: ls.category, summary: ls.summary, tier: act.dataset.tier });
    });
    const r = await apiPost("/api/learn", { figId: APP.figId, decisions: decs });
    if (r.ok) {
      APP.memories = r.memories || APP.memories;
      renderAiDrawerMeta();
      document.getElementById("reviewModal").classList.remove("open");
      const s = r.saved || {};
      showToast(`已保存经验：项目 ${s.project || 0} 条 · 长期 ${s.user_pref || 0} 条 · Skill 提案 ${s.skill_proposal || 0} 条`);
    }
  };

  document.getElementById("btnCopyLan").onclick = () => {
    const u = APP.boot?.lanUrl || "";
    if (u && navigator.clipboard) navigator.clipboard.writeText(u).then(() => showToast(`手机同一 Wi-Fi 打开：${u}`));
  };

  // Global WPS Keyboard Shortcuts
  window.addEventListener("keydown", e => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const mod = e.ctrlKey || e.metaKey;
    const k = e.key.toLowerCase();
    if (mod && k === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
    if (mod && k === "y") { e.preventDefault(); redo(); return; }
    if (mod && k === "g") { e.preventDefault(); if (e.shiftKey) ungroupSelected(); else groupSelected(); return; }
    if (mod && k === "d") { e.preventDefault(); duplicateSelected(true); return; }
    if (mod && k === "c") { APP.clipboard = [...APP.selectedIds]; showToast("已复制对象"); return; }
    if (mod && k === "v" && APP.clipboard.length) { e.preventDefault(); APP.selectedIds = [...APP.clipboard]; duplicateSelected(true); return; }
    if (e.code === "Space") { _spaceDown = true; document.getElementById("canvasStage").classList.add("panning"); return; }
    if (e.key === "Escape") {
      closePops(); exitFormatPainter(); setTool("select");
      document.getElementById("reviewModal").classList.remove("open");
      if (APP.selectedIds.length) { APP.selectedIds = []; renderCanvas(); renderSidebar(); }
      return;
    }
    if (e.key === "Delete" || e.key === "Backspace") { if (APP.selectedIds.length) { e.preventDefault(); deleteSelected(); } return; }
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key) && APP.selectedIds.length) {
      e.preventDefault();
      const step = e.shiftKey ? 5 : 1;
      const dx = e.key === "ArrowLeft" ? -step : (e.key === "ArrowRight" ? step : 0);
      const dy = e.key === "ArrowUp" ? -step : (e.key === "ArrowDown" ? step : 0);
      const fig = getCurFig(); if (!fig) return;
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig); if (!it) continue;
        if (it.isAdded) { it.x += dx; it.y += dy; if (it.addType === "connector") { it.x2 += dx; it.y2 += dy; } }
        else if (it.isAiRegion) { it.rect.x += dx; it.rect.y += dy; }
        else { const bc = getBc(fig.id, id); bc.dx = (bc.dx || 0) + dx; bc.dy = (bc.dy || 0) + dy; }
      }
      commitChange(); return;
    }
    if (k === "v") setTool("select");
    else if (k === "p") activateFormatPainter(1);
    else if (k === "r") setTool("shape");
    else if (k === "t") setTool("text");
    else if (k === "a") setTool("connector");
    else if (k === "m") setTool("ai_region");
  });
  window.addEventListener("keyup", e => { if (e.code === "Space") { _spaceDown = false; document.getElementById("canvasStage").classList.remove("panning"); } });
  window.addEventListener("resize", fitViewport);

  initStageEvents();
  connectLiveEvents();
  bootApp();
}

initUI();
