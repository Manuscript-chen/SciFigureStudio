/* Direction A Studio Chrome: Top Doc Tabs, Collapsible Slides (Import / Rename / Safe Delete) & Layers Rail, Theme & Settings */

import { renderLayersTab } from "/js/inspector-layers.js";
import { APP, apiPost, commitChange, escAttr, getCurFig, getScene, hexRgba, humanError, showToast } from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";

const _thumbCache = new Map();
const THEME_KEY = "sfs_studio_theme_v4";

const PENCIL_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11.2 2.4l2.4 2.4L5.2 13.2H2.8v-2.4z"/></svg>`;
const TRASH_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.8 4.4h10.4M6 4.4V3.1a.9.9 0 0 1 .9-.9h2.2a.9.9 0 0 1 .9.9v1.3M4.4 4.4l.6 8.3a1 1 0 0 0 1 .9h4a1 1 0 0 0 1-.9l.6-8.3"/></svg>`;
const IMPORT_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 10.5V2.8M5 5.6L8 2.6l3 3"/><path d="M2.8 10.5v2.1a1 1 0 0 0 1 1h8.4a1 1 0 0 0 1-1v-2.1"/></svg>`;
const PLUS_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6"/></svg>`;

let _pendingDelFig = "";
let _pendingDelTimer = null;
let _renamingFig = "";

let _onSwitchFig = () => {};
let _onFitViewport = () => {};
let _onCreateBlankFig = () => {};
let _onDeleteFig = () => {};
let _onRenameFig = () => {};
let _onImportFiles = () => {};

export function registerWpsChromeCallbacks(cbs) {
  if (cbs.onSwitchFig) _onSwitchFig = cbs.onSwitchFig;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
  if (cbs.onCreateBlankFig) _onCreateBlankFig = cbs.onCreateBlankFig;
  if (cbs.onDeleteFig) _onDeleteFig = cbs.onDeleteFig;
  if (cbs.onRenameFig) _onRenameFig = cbs.onRenameFig;
  if (cbs.onImportFiles) _onImportFiles = cbs.onImportFiles;
}

function _renderAddedItemThumb(it) {
  if (it.hidden) return "";
  if (it.addType === "raw_svg") {
    if (it.rawViewBox) {
      const p = String(it.rawViewBox).trim().split(/[\s,]+/).map(Number);
      const vx = p[0] || 0, vy = p[1] || 0, vw = Math.max(p[2] || 100, 1), vh = Math.max(p[3] || 100, 1);
      const sx = (it.w || vw) / vw, sy = (it.h || vh) / vh;
      return `<g transform="translate(${it.x || 0},${it.y || 0}) scale(${sx.toFixed(4)},${sy.toFixed(4)}) translate(${-vx},${-vy})">${it.svgMarkup || ""}</g>`;
    }
    return it.svgMarkup || "";
  }
  if (it.addType === "shape") {
    const x = Number(it.x) || 0, y = Number(it.y) || 0, w = Number(it.w ?? it.width ?? 60), h = Number(it.h ?? it.height ?? 36);
    const f = it.fillMode === "none" ? "none" : hexRgba(it.fillHex || "#24496e", it.fillOpacity ?? 0.14);
    const s = it.strokeMode === "none" ? "none" : (it.strokeHex || "#64748b");
    const rot = Number(it.rotate || 0) ? ` transform="rotate(${it.rotate} ${(x + w / 2).toFixed(1)} ${(y + h / 2).toFixed(1)})"` : "";
    return `<rect${rot} x="${x}" y="${y}" width="${w}" height="${h}" rx="${it.rx ?? 5}" fill="${f}" stroke="${s}" stroke-width="${it.strokeWidth ?? 1.2}"/>`;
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
  if (it.addType === "image" && (it.dataUri || it.previewUrl)) {
    const src = it.cutoutActive && it.cutoutUri ? it.cutoutUri : (it.dataUri || it.previewUrl);
    return `<image href="${escAttr(src)}" x="${it.x || 0}" y="${it.y || 0}" width="${it.w || 160}" height="${it.h || 100}" preserveAspectRatio="xMidYMid meet"/>`;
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

export function triggerImportFigurePicker(mode = "figure") {
  const inp = document.createElement("input");
  inp.type = "file";
  inp.accept = ".svg,.png,.jpg,.jpeg,.webp,image/svg+xml,image/png,image/jpeg,image/webp";
  inp.multiple = true;
  inp.onchange = () => {
    const files = Array.from(inp.files || []);
    if (files.length) _onImportFiles(files, mode);
  };
  inp.click();
}

export async function runDeleteFigure(figId, { switchFigureById, renderSidebarAll }) {
  const res = await apiPost("/api/figures/delete", { figId });
  if (!res.ok) { showToast(humanError(res, "移出图稿失败")); return; }
  APP.payload.figures = res.figures || [];
  delete APP.scenes[figId];
  if (res.activeFigId && res.scene) APP.scenes[res.activeFigId] = res.scene;
  if (res.activeFigId) await switchFigureById(res.activeFigId);
  else renderSidebarAll();
  showToast("已移出图稿（原文件与场景备份已保留）");
}

export async function runRenameFigure(figId, name, { renderSidebarAll }) {
  const res = await apiPost("/api/figures/rename", { figId, name });
  if (!res.ok) { showToast(humanError(res, "重命名失败")); renderLeftSlidePane(); return; }
  const target = (APP.payload?.figures || []).find((f) => f.id === figId);
  if (target) target.name = res.name || name;
  renderSidebarAll();
  showToast(`已重命名为“${res.name || name}”`);
}

function _readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const rd = new FileReader();
    rd.onload = () => resolve(String(rd.result || ""));
    rd.onerror = () => reject(new Error("读取本地文件失败"));
    rd.readAsDataURL(file);
  });
}

export async function runImportLocalFiles(files, mode, { switchFigureById, renderCanvas, renderSidebarAll }) {
  const list = Array.from(files || []).filter((f) => /\.(svg|png|jpe?g|webp)$/i.test(f.name || ""));
  if (!list.length) { showToast("请选择 SVG / PNG / JPG / WEBP 文件"); return; }
  let importedCount = 0;
  let lastFigId = "";
  let lastItemId = "";
  showToast(`正在导入 ${list.length} 个文件...`, { sticky: true });
  for (const f of list) {
    let dataUrl = "";
    try { dataUrl = await _readFileAsDataUrl(f); } catch (err) { continue; }
    const r = await apiPost("/api/figures/import", { fileName: f.name, base64Data: dataUrl, mode, figId: APP.figId });
    if (!r.ok) { showToast(humanError(r, `导入 ${f.name} 失败`)); continue; }
    importedCount += 1;
    if (r.mode === "figure" && r.figure) {
      APP.payload.figures = [...(APP.payload.figures || []), r.figure];
      if (r.scene) APP.scenes[r.figure.id] = r.scene;
      lastFigId = r.figure.id;
    } else if (r.mode === "canvas" && r.scene) {
      APP.scenes[APP.figId] = r.scene;
      if (r.itemId) lastItemId = r.itemId;
    }
  }
  if (!importedCount) return;
  if (lastFigId) {
    await switchFigureById(lastFigId);
    showToast(`已导入 ${importedCount} 张图稿`);
  } else {
    if (lastItemId) APP.selectedIds = [lastItemId];
    renderCanvas();
    renderSidebarAll();
    showToast(`已无损导入 ${importedCount} 项到当前画布`);
  }
}

export function bindCanvasFileDrop(stageEl, onDropFiles) {
  if (!stageEl) return;
  let dragDepth = 0;
  const hasFiles = (ev) => Array.from(ev.dataTransfer?.types || []).includes("Files");
  stageEl.addEventListener("dragenter", (ev) => { if (hasFiles(ev)) { ev.preventDefault(); dragDepth += 1; stageEl.classList.add("is-file-drag"); } });
  stageEl.addEventListener("dragover", (ev) => { if (hasFiles(ev)) ev.preventDefault(); });
  stageEl.addEventListener("dragleave", (ev) => { if (hasFiles(ev)) { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) stageEl.classList.remove("is-file-drag"); } });
  stageEl.addEventListener("drop", (ev) => {
    if (!hasFiles(ev)) return;
    ev.preventDefault();
    dragDepth = 0;
    stageEl.classList.remove("is-file-drag");
    if (ev.dataTransfer?.files?.length) onDropFiles(ev.dataTransfer.files);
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
  const actionsBar = `<div class="left-actions-bar">
    <button type="button" class="btn-sm btn-xs" id="btnNewBlankFig">${PLUS_SVG}<span>新建画布</span></button>
    <button type="button" class="btn-sm btn-xs" id="btnImportFig">${IMPORT_SVG}<span>导入图稿</span></button>
  </div>`;

  const listHtml = figs.map((f, i) => {
    const act = f.id === fig.id;
    const w = Math.round(f.width || 900);
    const h = Math.round(f.height || 540);
    const count = (f.blocks || []).length;
    const sc = getScene(f.id);
    const addedCnt = (sc.addedItems || []).filter((x) => !x.hidden).length;
    const thumbBg = sc.canvasTransparent ? "#ffffff" : (sc.canvasBgHex || "#ffffff");
    const thumbUrl = buildFigureThumbUrl(f, act);
    const armed = _pendingDelFig === f.id;
    const isRen = _renamingFig === f.id;
    const metaText = addedCnt ? `${w}×${h} · ${addedCnt}项` : `${w}×${h}${count ? ` · ${count}项` : ""}`;
    return `<div class="slide-item ${act ? "active" : ""} ${armed ? "is-armed" : ""}" data-slide-id="${escAttr(f.id)}" role="button" tabindex="0">
      <span class="slide-num">${i + 1}</span>
      <div class="slide-card">
        <div class="slide-thumb" style="background:${escAttr(thumbBg)}">
          <img class="slide-img" src="${thumbUrl}" alt="" />
          <div class="slide-acts">
            <button type="button" class="slide-act-btn" data-slide-ren="${escAttr(f.id)}" aria-label="重命名图稿">${PENCIL_SVG}</button>
            <button type="button" class="slide-act-btn danger ${armed ? "armed" : ""}" data-slide-del="${escAttr(f.id)}" aria-label="${armed ? "再点确认移出" : "移出图稿"}">${armed ? "移出?" : TRASH_SVG}</button>
          </div>
        </div>
        <div class="slide-meta">
          ${isRen
            ? `<input type="text" class="slide-rename-inp" id="slideRenameInp" value="${escAttr(f.name)}" maxlength="48" aria-label="图稿名称"/>`
            : `<span class="slide-name" data-slide-lbl="${escAttr(f.id)}">${escAttr(f.name)}</span>`}
          <span class="slide-dim">${metaText}</span>
        </div>
      </div>
    </div>`;
  }).join("");

  const footerHint = `<button type="button" class="left-drop-hint" id="btnImportToCanvas">${IMPORT_SVG}<span>导入图片 / SVG 到当前画布</span></button>`;

  host.innerHTML = actionsBar + `<div class="slide-list">${listHtml}</div>` + footerHint;

  host.querySelectorAll("[data-slide-id]").forEach((row) => {
    row.onclick = (e) => {
      if (e.target.closest("button") || e.target.closest("input")) return;
      if (row.dataset.slideId !== APP.figId) _onSwitchFig(row.dataset.slideId);
    };
    row.onkeydown = (e) => {
      if ((e.key === "Enter" || e.key === " ") && !e.target.closest("input") && !e.target.closest("button")) {
        e.preventDefault();
        if (row.dataset.slideId !== APP.figId) _onSwitchFig(row.dataset.slideId);
      }
    };
  });
  host.querySelectorAll("[data-slide-ren]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      _pendingDelFig = "";
      _renamingFig = b.dataset.slideRen;
      renderLeftSlidePane();
    };
  });
  host.querySelectorAll("[data-slide-lbl]").forEach((sp) => {
    sp.ondblclick = (e) => {
      e.stopPropagation();
      _renamingFig = sp.dataset.slideLbl;
      renderLeftSlidePane();
    };
  });
  const renInp = document.getElementById("slideRenameInp");
  if (renInp) {
    renInp.focus();
    renInp.select();
    let done = false;
    const finish = (save) => {
      if (done) return;
      done = true;
      const fid = _renamingFig;
      const val = renInp.value.trim();
      _renamingFig = "";
      if (save && fid && val) _onRenameFig(fid, val);
      else renderLeftSlidePane();
    };
    renInp.onkeydown = (e) => {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); finish(false); }
    };
    renInp.onblur = () => finish(true);
  }
  host.querySelectorAll("[data-slide-del]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const fid = b.dataset.slideDel;
      if (_pendingDelFig !== fid) {
        _pendingDelFig = fid;
        clearTimeout(_pendingDelTimer);
        _pendingDelTimer = setTimeout(() => { _pendingDelFig = ""; renderLeftSlidePane(); }, 3000);
        renderLeftSlidePane();
        return;
      }
      _pendingDelFig = "";
      clearTimeout(_pendingDelTimer);
      _onDeleteFig(fid);
    };
  });
  document.getElementById("btnNewBlankFig")?.addEventListener("click", () => _onCreateBlankFig());
  document.getElementById("btnImportFig")?.addEventListener("click", () => triggerImportFigurePicker("figure"));
  document.getElementById("btnImportToCanvas")?.addEventListener("click", () => triggerImportFigurePicker("canvas"));
}

export function syncRibbonFormatBar() {}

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
  document.getElementById("btnToggleLeftPane")?.addEventListener("click", () => setLeftPaneVisible(!APP.leftPaneOpen));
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
  document.getElementById("chkSetSnap")?.addEventListener("change", (e) => { APP.snapEnabled = e.target.checked; commitChange(true); });
  document.getElementById("chkSetRulers")?.addEventListener("change", (e) => setRulersVisible(e.target.checked));
  document.getElementById("chkSetLeftPane")?.addEventListener("change", (e) => setLeftPaneVisible(e.target.checked));
}
