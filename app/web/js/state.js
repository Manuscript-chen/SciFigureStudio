/* Single-Owner Frontend State, API Bridge, Async Race Tokens, History & IME Guard */

import { ERROR_MESSAGES, GLOBAL_PALETTES } from "/js/catalogs.js";
import { isOfflineApp, offlineApiGet, offlineApiPost } from "/js/offline-runtime.js";

export const APP = {
  clientId: `cli_${Math.random().toString(36).slice(2, 10)}`,
  venueSpec: "nsfc_a4",
  userZoomed: false,
  boot: null,
  payload: null,
  scenes: {},
  history: {},
  figId: "",
  zoom: 1.0,
  panX: 0,
  panY: 0,
  snapEnabled: true,
  scholarlyMode: false,
  grayscale: false,
  visionMode: "normal",
  ribbonTab: "home",
  compareOrig: false,
  aiDrawerOpen: false,
  aiRunning: false,
  tool: "select",
  activeShape: "roundrect",
  activeConn: "elbow",
  activeConnCfg: { conn: "elbow", startM: "none", endM: "arrow", dash: "none", name: "折线箭头" },
  brushMode: 0,
  brushStyle: null,
  sideTab: "props",
  layerFilter: "all",
  layerSearch: "",
  selectedIds: [],
  clipboard: [],
  memories: { projectRules: [], userPreferences: [], pendingSkillProposals: 0 },
  lastExportDir: "",
  lastLessons: [],
  dirtySync: false,
  dragMode: null,
  spaceDown: false,
  bboxMap: {},
  rawBboxMap: {},
  stackOrder: [],
  overlapPairs: [],
  showOverlaps: false,
  activeShapeGroup: "basic",
  collapsedGroups: {},
  mobileSheetOpen: false,
  mobileInstallPrompt: null,
};

const _seqCounters = {};
let _saveTimer = null;
let _toastTimer = null;
let _hooks = {
  renderCanvas: () => {},
  renderSidebar: () => {},
  renderAiDrawerMeta: () => {},
};

export function registerHooks(hooks) {
  _hooks = { ..._hooks, ...hooks };
}

export function initMotionScale() {
  const params = new URLSearchParams(window.location.search);
  const slow = parseFloat(params.get("motion_slow") || "1");
  if (Number.isFinite(slow) && slow > 0 && slow <= 10) {
    document.documentElement.style.setProperty("--motion-scale", String(slow));
  }
}

export function nextSeq(key) {
  _seqCounters[key] = (_seqCounters[key] || 0) + 1;
  return _seqCounters[key];
}

export function isLatestSeq(key, seq) {
  return _seqCounters[key] === seq;
}

export function humanError(res, fallback = "操作未完成，请稍后重试。") {
  if (!res) return fallback;
  if (res.code && ERROR_MESSAGES[res.code]) return ERROR_MESSAGES[res.code];
  return res.error || fallback;
}

export async function apiGet(path) {
  if (isOfflineApp()) return offlineApiGet(path);
  try {
    const r = await fetch(path, { cache: "no-store" });
    const data = await r.json();
    if (!r.ok && data && data.ok === undefined) data.ok = false;
    return data;
  } catch (err) {
    return { ok: false, code: "ERR_NETWORK", error: String(err) };
  }
}

export async function apiPost(path, body) {
  if (isOfflineApp()) return offlineApiPost(path, body);
  try {
    const r = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await r.json();
    if (!r.ok && data && data.ok === undefined) data.ok = false;
    return data;
  } catch (err) {
    return { ok: false, code: "ERR_NETWORK", error: String(err) };
  }
}

export function getCurFig() {
  return (APP.payload && APP.payload.figures || []).find((f) => f.id === APP.figId) || null;
}

export function getScene(fid = APP.figId) {
  if (!APP.scenes[fid]) {
    APP.scenes[fid] = {
      figId: fid,
      version: 1,
      paletteId: "original",
      canvasBgId: "pure_white",
      blocks: {},
      addedItems: [],
      groups: [],
      aiRegions: [],
      geometry: {},
      aiUndoCount: 0,
      aiHistory: [],
    };
  }
  return APP.scenes[fid];
}

export function getHist(fid = APP.figId) {
  if (!APP.history[fid]) APP.history[fid] = { past: [], future: [] };
  return APP.history[fid];
}

export function getBc(fid, bid) {
  const sc = getScene(fid);
  if (!sc.blocks[bid]) {
    sc.blocks[bid] = {
      dx: 0, dy: 0, scale: 1, rotate: 0, flipX: false, opacity: null, zOffset: 0, hidden: false, locked: false,
      styleId: "keep", colorHex: "", fillHex2: "", fillMode: "", gradAngle: 90, strokeHex: "", strokeMode: "", fillOpacity: null, rx: null, strokeDash: "", strokeWidth: 0,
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

export function getAllItems(fig = getCurFig()) {
  if (!fig) return [];
  const sc = getScene(fig.id);
  return [...(fig.blocks || []), ...(sc.addedItems || []), ...(sc.aiRegions || [])];
}

export function findItem(id, fig = getCurFig()) {
  return getAllItems(fig).find((x) => x.id === id) || null;
}

export function isLocked(id, fig = getCurFig()) {
  if (!fig) return false;
  const it = findItem(id, fig);
  if (!it) return false;
  if (it.isAdded) return Boolean(it.locked);
  const bc = getScene(fig.id).blocks[id];
  return Boolean(bc && bc.locked);
}

export function escAttr(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}

export function hexRgba(hex, a) {
  if (!hex || !hex.startsWith("#")) return `rgba(37,99,235,${a})`;
  let h = hex.slice(1);
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  const n = parseInt(h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export function showToast(msg, opts = {}) {
  const t = document.getElementById("toast");
  if (!t) return;
  if (opts.actionLabel && typeof opts.onAction === "function") {
    t.innerHTML = `<span class="toast-txt">${escAttr(msg)}</span><button type="button" class="toast-act-btn" id="toastActBtn">${escAttr(opts.actionLabel)}</button>`;
    const btn = t.querySelector("#toastActBtn");
    if (btn) {
      btn.onclick = (e) => {
        e.stopPropagation();
        t.classList.remove("show");
        clearTimeout(_toastTimer);
        opts.onAction();
      };
    }
  } else {
    t.textContent = msg;
  }
  t.classList.add("show");
  clearTimeout(_toastTimer);
  // Sticky toasts (long exports) stay until the next toast replaces them, so progress text never outlives the job silently
  const defaultMs = opts.actionLabel ? 5500 : 2200;
  if (!opts.sticky) _toastTimer = setTimeout(() => t.classList.remove("show"), opts.ms || defaultMs);
}

const _LEGACY_PAL_ALIAS = {
  npg_classic: "nature_ink",
  science_aaas: "science_stone",
  ieee_blue_orange: "ieee_steel",
  okabe_ito: "nsfc_slate",
  cell_morandi: "cell_sage",
  lancet_teal: "pnas_terracotta",
  swiss_mono: "print_mono",
};

export function getPal(pid) {
  const mapped = _LEGACY_PAL_ALIAS[pid] || pid;
  return GLOBAL_PALETTES.find((p) => p.id === mapped) || GLOBAL_PALETTES[0];
}

export function bindImeGuard(el) {
  if (!el || el.dataset.imeBound) return;
  el.dataset.imeBound = "1";
  el._imeComposing = false;
  el.addEventListener("compositionstart", () => { el._imeComposing = true; });
  el.addEventListener("compositionend", () => { el._imeComposing = false; });
}

export function isImeEvent(ev, el) {
  return Boolean(ev.isComposing || ev.keyCode === 229 || (el && el._imeComposing));
}

export function updateHistoryButtons() {
  const h = APP.figId ? getHist(APP.figId) : { past: [], future: [] };
  for (const id of ["btnUndo", "btnUndoMob"]) {
    const el = document.getElementById(id);
    if (el) el.disabled = !h.past.length;
  }
  for (const id of ["btnRedo", "btnRedoMob"]) {
    const el = document.getElementById(id);
    if (el) el.disabled = !h.future.length;
  }
}

export function pushHistory(isAiBatch = false) {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  h.past.push({
    scene: JSON.parse(JSON.stringify(getScene(fig.id))),
    selectedIds: [...APP.selectedIds],
    canvasWidth: Number(fig.width) || 900,
    canvasHeight: Number(fig.height) || 540,
    isAi: isAiBatch,
  });
  if (h.past.length > 50) h.past.shift();
  h.future = [];
  updateHistoryButtons();
}

export async function flushSyncScene(bump = true) {
  clearTimeout(_saveTimer);
  const fig = getCurFig();
  if (!fig) return { ok: true };
  const sc = getScene(fig.id);
  const geom = {};
  for (const [id, b] of Object.entries(APP.bboxMap)) {
    const it = findItem(id, fig);
    geom[id] = {
      x: Math.round(b.x * 10) / 10,
      y: Math.round(b.y * 10) / 10,
      w: Math.round(b.width * 10) / 10,
      h: Math.round(b.height * 10) / 10,
      kind: it?.kind || "",
      label: it?.label || "",
    };
  }
  sc.geometry = geom;
  const res = await apiPost("/api/scene", {
    figId: fig.id,
    scene: sc,
    bump,
    baseVersion: sc.version || 1,
    broadcast: true,
    senderId: APP.clientId,
  });
  if (res.ok) {
    if (res.version) sc.version = res.version;
    APP.dirtySync = false;
  } else if (res.code === "ERR_VERSION_CONFLICT" && res.scene) {
    APP.scenes[fig.id] = res.scene;
    APP.dirtySync = false;
    _hooks.renderCanvas();
    _hooks.renderSidebar();
    showToast(humanError(res));
  } else {
    showToast(humanError(res, "保存画布失败，请检查本地服务是否还在运行。"));
  }
  return res;
}

export function scheduleSyncScene(bump = true) {
  APP.dirtySync = true;
  clearTimeout(_saveTimer);
  _saveTimer = setTimeout(() => { flushSyncScene(bump); }, 160);
}

export function commitChange(skipSidebar = false) {
  _hooks.renderCanvas();
  if (!skipSidebar) _hooks.renderSidebar();
  _hooks.renderAiDrawerMeta();
  updateHistoryButtons();
  scheduleSyncScene(true);
}

export function undo() {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  if (!h.past.length) return;
  const curSc = getScene(fig.id);
  const curVer = Number(curSc?.version || 1);
  const curJson = JSON.stringify(curSc);
  let prev = h.past.pop();
  // Skip snapshots identical to the current scene (e.g. live color preview + apply double push) so one Ctrl+Z always shows a visible change
  while (prev && h.past.length && JSON.stringify(prev.scene) === curJson) prev = h.past.pop();
  if (!prev || JSON.stringify(prev.scene) === curJson) { updateHistoryButtons(); showToast("没有可撤销的改动了"); return; }
  h.future.push({
    scene: JSON.parse(curJson),
    selectedIds: [...APP.selectedIds],
    canvasWidth: Number(fig.width) || 900,
    canvasHeight: Number(fig.height) || 540,
    isAi: false,
  });
  prev.scene.version = curVer;
  APP.scenes[fig.id] = prev.scene;
  if (prev.canvasWidth && prev.canvasHeight && (Math.abs(prev.canvasWidth - (fig.width || 0)) > 0.5 || Math.abs(prev.canvasHeight - (fig.height || 0)) > 0.5)) {
    fig.width = prev.canvasWidth;
    fig.height = prev.canvasHeight;
    fig.viewBox = `0 0 ${fig.width} ${fig.height}`;
    apiPost("/api/ops", { figId: fig.id, actor: "human", entryPoint: "ui", note: "撤销画布尺寸", ops: [{ op: "set_canvas", width: fig.width, height: fig.height }] }).catch((err) => console.warn("undo canvas size sync skipped:", err));
  }
  if (Array.isArray(prev.selectedIds)) APP.selectedIds = prev.selectedIds.filter((id) => Boolean(findItem(id, fig)));
  if (prev.isAi) {
    APP.scenes[fig.id].aiUndoCount = (APP.scenes[fig.id].aiUndoCount || 0) + 1;
    showToast("已撤回刚才的 AI 修改（已记入协作反馈）");
  } else {
    showToast("已撤销");
  }
  commitChange();
}

export function redo() {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  if (!h.future.length) return;
  const curSc = getScene(fig.id);
  const curVer = Number(curSc?.version || 1);
  const curJson = JSON.stringify(curSc);
  let nxt = h.future.pop();
  while (nxt && h.future.length && JSON.stringify(nxt.scene) === curJson) nxt = h.future.pop();
  if (!nxt || JSON.stringify(nxt.scene) === curJson) { updateHistoryButtons(); return; }
  h.past.push({
    scene: JSON.parse(curJson),
    selectedIds: [...APP.selectedIds],
    canvasWidth: Number(fig.width) || 900,
    canvasHeight: Number(fig.height) || 540,
    isAi: false,
  });
  nxt.scene.version = curVer;
  APP.scenes[fig.id] = nxt.scene;
  if (nxt.canvasWidth && nxt.canvasHeight && (Math.abs(nxt.canvasWidth - (fig.width || 0)) > 0.5 || Math.abs(nxt.canvasHeight - (fig.height || 0)) > 0.5)) {
    fig.width = nxt.canvasWidth;
    fig.height = nxt.canvasHeight;
    fig.viewBox = `0 0 ${fig.width} ${fig.height}`;
    apiPost("/api/ops", { figId: fig.id, actor: "human", entryPoint: "ui", note: "重做画布尺寸", ops: [{ op: "set_canvas", width: fig.width, height: fig.height }] }).catch((err) => console.warn("redo canvas size sync skipped:", err));
  }
  if (Array.isArray(nxt.selectedIds)) APP.selectedIds = nxt.selectedIds.filter((id) => Boolean(findItem(id, fig)));
  commitChange();
  showToast("已重做");
}

export function groupMemberIds(g) {
  return Array.isArray(g?.memberIds) ? g.memberIds : (Array.isArray(g?.ids) ? g.ids : []);
}

export function expandWithGroups(ids) {
  const sc = getScene();
  const out = new Set(ids);
  for (const g of (sc.groups || [])) {
    const mem = groupMemberIds(g);
    if (mem.some((m) => out.has(m))) {
      for (const m of mem) out.add(m);
    }
  }
  return Array.from(out);
}

export function findGroupOf(id) {
  return (getScene().groups || []).find((g) => groupMemberIds(g).includes(id)) || null;
}
