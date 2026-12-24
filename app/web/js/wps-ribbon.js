/* Direction A Studio Chrome: Top Doc Tabs, Collapsible Slides & Layers Rail, Light/Dark Theme & 4-Tab Settings */

import { renderLayersTab } from "/js/inspector-layers.js";
import { APP, commitChange, escAttr, getCurFig, getScene, hexRgba } from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";

const _thumbCache = new Map();
const THEME_KEY = "sfs_studio_theme_v4";

let _onSwitchFig = () => {};
let _onFitViewport = () => {};
let _onCreateBlankFig = () => {};

export function registerWpsChromeCallbacks(cbs) {
  if (cbs.onSwitchFig) _onSwitchFig = cbs.onSwitchFig;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
  if (cbs.onCreateBlankFig) _onCreateBlankFig = cbs.onCreateBlankFig;
}

function _renderAddedItemThumb(it) {
  if (it.addType === "raw_svg") return it.svgMarkup || "";
  if (it.addType === "shape") {
    const x = Number(it.x) || 0, y = Number(it.y) || 0, w = Number(it.w ?? it.width ?? 60), h = Number(it.h ?? it.height ?? 36);
    const f = it.fillMode === "none" ? "none" : hexRgba(it.fillHex || "#24496e", it.fillOpacity ?? 0.14);
    const s = it.strokeMode === "none" ? "none" : (it.strokeHex || "#64748b");
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${it.rx ?? 5}" fill="${f}" stroke="${s}" stroke-width="${it.strokeWidth ?? 1.2}"/>`;
  }
  if (it.addType === "connector") {
    const col = it.colorHex || "#475569";
    if (Array.isArray(it.waypoints) && it.waypoints.length >= 2) {
      const d = it.waypoints.map((p, i) => `${i === 0 ? "M" : "L"}${p[0]},${p[1]}`).join(" ");
      return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${it.strokeWidth || 1.5}"/>`;
    }
    return `<line x1="${it.x || 0}" y1="${it.y || 0}" x2="${it.x2 || 0}" y2="${it.y2 || 0}" stroke="${col}" stroke-width="${it.strokeWidth || 1.5}"/>`;
  }
  if (it.addType === "text") {
    const x = Number(it.x) || 0, y = Number(it.y) || 0, w = Number(it.w ?? 80), h = Number(it.h ?? 22);
    const box = (it.boxFill || it.boxStroke) ? `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${it.rx ?? 4}" fill="${it.boxFill || "none"}" stroke="${it.boxStroke || "none"}" stroke-width="${it.borderWidth ?? 1}"/>` : "";
    const tx = escAttr(String(it.text || "").split("\n")[0].slice(0, 24));
    return `${box}<text x="${x + 4}" y="${y + Math.min(h * 0.72, 16)}" font-size="${Math.max(9, Number(it.fontSize) || 12)}" fill="${it.colorHex || "#1c2026"}">${tx}</text>`;
  }
  if (it.addType === "image" && it.dataUri) {
    return `<image href="${escAttr(it.cutoutActive && it.cutoutUri ? it.cutoutUri : it.dataUri)}" x="${it.x || 0}" y="${it.y || 0}" width="${it.w || 160}" height="${it.h || 100}" preserveAspectRatio="xMidYMid slice"/>`;
  }
  if (it.addType === "chart" || it.addType === "formula") {
    return `<rect x="${it.x || 0}" y="${it.y || 0}" width="${it.w || 120}" height="${it.h || 70}" rx="4" fill="#f4f6f9" stroke="#cbd2dc"/>`;
  }
  return "";
}

export function buildFigureThumbUrl(fig, isActive) {
  let svgStr = "";
  const sc = getScene(fig.id);
  if (isActive && document.getElementById("mainSvg")?.querySelector("#atomsLayer")) {
    svgStr = serializeCleanSvg();
  } else {
    const vb = fig.viewBox || `0 0 ${fig.width || 900} ${fig.height || 540}`;
    const body = (fig.blocks || []).map((blk) => blk.svg || "").join("");
    const added = (sc.addedItems || []).map(_renderAddedItemThumb).join("");
    svgStr = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="${vb}"><defs>${fig.defs || ""}</defs><rect width="100%" height="100%" fill="#ffffff"/>${fig.passiveUnder || ""}${body}${fig.passiveOver || ""}${added}</svg>`;
  }
  const prev = _thumbCache.get(fig.id);
  if (prev) setTimeout(() => URL.revokeObjectURL(prev), 3000);
  const url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
  _thumbCache.set(fig.id, url);
  return url;
}

export function applyStudioTheme(theme, persist = true) {
  const mode = theme === "dark" ? "dark" : "light";
  APP.studioTheme = mode;
  document.documentElement.setAttribute("data-theme", mode);
  try { window.chrome?.webview?.postMessage({ type: "theme", mode }); } catch (err) { void err; }
  if (persist) {
    try { localStorage.setItem(THEME_KEY, mode); } catch (err) { void err; }
  }
  const btn = document.getElementById("btnThemeToggle");
  btn?.setAttribute("aria-pressed", String(mode === "dark"));
  document.getElementById("themeIconMoon")?.classList.toggle("is-hidden", mode === "dark");
  document.getElementById("themeIconSun")?.classList.toggle("is-hidden", mode !== "dark");
  document.querySelectorAll("[data-set-theme]").forEach((b) => {
    b.classList.toggle("active", b.dataset.setTheme === mode);
  });
}

export function renderWpsDocTabs() {
  const host = document.getElementById("wpsDocTabs");
  if (!host) return;
  const figs = APP.payload?.figures || [];
  host.innerHTML = figs.map((f) => {
    const act = f.id === APP.figId;
    return `<button type="button" class="doc-tab ${act ? "active" : ""}" data-doctab="${escAttr(f.id)}" role="tab" aria-selected="${act}">
      <span class="doc-name">${escAttr(f.name)}</span>
    </button>`;
  }).join("");
  host.querySelectorAll("[data-doctab]").forEach((b) => {
    b.onclick = () => { if (b.dataset.doctab !== APP.figId) _onSwitchFig(b.dataset.doctab); };
  });
}

export function renderLeftSlidePane() {
  const host = document.getElementById("wpsLeftBody");
  const fig = getCurFig();
  if (!host || !fig) return;
  const mode = APP.leftNavMode || "slides";
  document.querySelectorAll("[data-lnav]").forEach((b) => {
    const act = b.dataset.lnav === mode;
    b.classList.toggle("active", act);
    b.setAttribute("aria-selected", String(act));
  });

  if (mode === "layers") {
    renderLayersTab(host, fig, renderLeftSlidePane);
    return;
  }

  const figs = APP.payload?.figures || [];
  host.innerHTML = figs.map((f, i) => {
    const act = f.id === fig.id;
    const w = Math.round(f.width || 900);
    const h = Math.round(f.height || 524);
    const count = (f.blocks || []).length;
    const sc = getScene(f.id);
    const addedCnt = (sc.addedItems || []).length;
    const thumbBg = sc.canvasTransparent ? "#ffffff" : (sc.canvasBgHex || "#ffffff");
    const thumbUrl = buildFigureThumbUrl(f, act);
    return `<button type="button" class="slide-item ${act ? "active" : ""}" data-slide-id="${escAttr(f.id)}">
      <span class="slide-num">${i + 1}</span>
      <div class="slide-card">
        <div class="slide-thumb" style="background:${escAttr(thumbBg)}"><img class="slide-img" src="${thumbUrl}" alt="" /></div>
        <div class="slide-meta">
          <span class="slide-name">${escAttr(f.name)}</span>
          <span class="slide-dim">${w}×${h}${addedCnt ? ` · +${addedCnt}` : ` · ${count}项`}</span>
        </div>
      </div>
    </button>`;
  }).join("") + `<button type="button" class="btn-sm btn-full slide-new-btn" id="btnNewBlankFig">+ 新建空白画布</button>`;

  host.querySelectorAll("[data-slide-id]").forEach((b) => {
    b.onclick = () => { if (b.dataset.slideId !== APP.figId) _onSwitchFig(b.dataset.slideId); };
  });
  document.getElementById("btnNewBlankFig")?.addEventListener("click", () => _onCreateBlankFig());
}

export function syncRibbonFormatBar() {
  // Direction A uses the unified right inspector and contextual floatBar (zero redundant top ribbon controls).
}

export function setLeftPaneVisible(vis) {
  APP.leftPaneOpen = Boolean(vis);
  document.getElementById("workspaceGrid")?.classList.toggle("hide-left", !APP.leftPaneOpen);
  const chk = document.getElementById("chkSetLeftPane");
  if (chk) chk.checked = APP.leftPaneOpen;
  const topBtn = document.getElementById("btnToggleLeftPane");
  topBtn?.classList.toggle("active", APP.leftPaneOpen);
  topBtn?.setAttribute("aria-pressed", String(APP.leftPaneOpen));
  requestAnimationFrame(_onFitViewport);
}

export function setRulersVisible(vis) {
  APP.rulersVisible = Boolean(vis);
  document.getElementById("canvasStage")?.classList.toggle("no-rulers", !APP.rulersVisible);
  const chk = document.getElementById("chkSetRulers");
  if (chk) chk.checked = APP.rulersVisible;
}

export function switchSettingsTab(tabId) {
  document.querySelectorAll("[data-settab]").forEach((b) => {
    const act = b.dataset.settab === tabId;
    b.classList.toggle("active", act);
    b.setAttribute("aria-selected", String(act));
  });
  document.querySelectorAll("[data-setpane]").forEach((p) => {
    p.classList.toggle("active", p.dataset.setpane === tabId);
  });
}

export function isSettingsModalOpen() {
  return Boolean(document.getElementById("settingsModal")?.classList.contains("open"));
}

export function closeSettingsModal() {
  const m = document.getElementById("settingsModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

export function openSettingsModal(initialTab = "canvas") {
  const m = document.getElementById("settingsModal");
  if (!m) return;
  document.getElementById("toast")?.classList.remove("show");
  const snapChk = document.getElementById("chkSetSnap");
  if (snapChk) snapChk.checked = Boolean(APP.snapEnabled);
  const rulChk = document.getElementById("chkSetRulers");
  if (rulChk) rulChk.checked = Boolean(APP.rulersVisible);
  const lpChk = document.getElementById("chkSetLeftPane");
  if (lpChk) lpChk.checked = Boolean(APP.leftPaneOpen);
  switchSettingsTab(initialTab);
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}

export function initWpsChrome() {
  APP.leftNavMode = "slides";
  APP.leftPaneOpen = false;
  APP.rulersVisible = false;

  let savedTheme = "light";
  try { savedTheme = localStorage.getItem(THEME_KEY) || "light"; } catch (err) { void err; }
  applyStudioTheme(savedTheme, false);

  document.getElementById("btnThemeToggle")?.addEventListener("click", () => {
    applyStudioTheme(APP.studioTheme === "dark" ? "light" : "dark", true);
  });
  document.querySelectorAll("[data-set-theme]").forEach((b) => {
    b.onclick = () => applyStudioTheme(b.dataset.setTheme, true);
  });

  document.getElementById("btnToggleLeftPane")?.addEventListener("click", () => {
    setLeftPaneVisible(!APP.leftPaneOpen);
  });
  document.getElementById("btnTopNewFig")?.addEventListener("click", () => _onCreateBlankFig());

  document.querySelectorAll("[data-lnav]").forEach((b) => {
    b.onclick = () => { APP.leftNavMode = b.dataset.lnav; renderLeftSlidePane(); };
  });

  document.querySelectorAll("[data-settab]").forEach((b) => {
    b.onclick = () => switchSettingsTab(b.dataset.settab);
  });

  document.getElementById("btnOpenSettings")?.addEventListener("click", () => openSettingsModal("canvas"));
  document.getElementById("btnCloseSettings")?.addEventListener("click", closeSettingsModal);
  document.getElementById("settingsModal")?.addEventListener("click", (e) => {
    if (e.target.id === "settingsModal") closeSettingsModal();
  });
  document.getElementById("chkSetSnap")?.addEventListener("change", (e) => {
    APP.snapEnabled = e.target.checked;
    commitChange(true);
  });
  document.getElementById("chkSetRulers")?.addEventListener("change", (e) => setRulersVisible(e.target.checked));
  document.getElementById("chkSetLeftPane")?.addEventListener("change", (e) => setLeftPaneVisible(e.target.checked));
}
