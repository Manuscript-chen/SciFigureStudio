/* Direction A Studio Chrome: Top Doc Tabs, Collapsible Slides (True-Parity Thumbnails / Confirm Delete / Duplicate / Trash), Layers Rail, Theme & Settings */

import { pasteOrDropFilesOntoCanvas } from "/js/asset-pool-store.js";
import { renderLayersTab } from "/js/inspector-layers.js";
import { openSaveLibraryModal } from "/js/save-library-modal.js";
import { APP, apiPost, commitChange, escAttr, flushSyncScene, getCurFig, getScene, humanError, showToast } from "/js/state.js";
import { buildFigureThumbUrl, hydrateMissingFigureScenes, invalidateFigureThumb } from "/js/thumb-renderer.js";
import {
  getTrashCount, initTrashAndConfirmModals, openConfirmModal, openFigureActionMenu,
  openTrashModal, refreshTrashCount, registerTrashCallbacks, restoreTrashById, setTrashCount,
} from "/js/trash-modal.js";

const THEME_KEY = "sfs_studio_theme_v4";
const LEFT_PANE_KEY = "sfs_left_pane_open_v1";

const MORE_SVG = `<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><circle cx="3.2" cy="8" r="1.3"/><circle cx="8" cy="8" r="1.3"/><circle cx="12.8" cy="8" r="1.3"/></svg>`;
const IMPORT_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 10.5V2.8M5 5.6L8 2.6l3 3"/><path d="M2.8 10.5v2.1a1 1 0 0 0 1 1h8.4a1 1 0 0 0 1-1v-2.1"/></svg>`;
const PLUS_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6"/></svg>`;
const TRASH_SVG = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.8 4.4h10.4M6 4.4V3.1a.9.9 0 0 1 .9-.9h2.2a.9.9 0 0 1 .9.9v1.3M4.4 4.4l.6 8.3a1 1 0 0 0 1 .9h4a1 1 0 0 0 1-.9l.6-8.3"/></svg>`;

let _renamingFig = "";

let _onSwitchFig = () => {};
let _onFitViewport = () => {};
let _onCreateBlankFig = () => {};
let _onDeleteFig = () => {};
let _onDuplicateFig = () => {};
let _onRenameFig = () => {};
let _onImportFiles = () => {};

export function registerWpsChromeCallbacks(cbs) {
  if (cbs.onSwitchFig) _onSwitchFig = cbs.onSwitchFig;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
  if (cbs.onCreateBlankFig) _onCreateBlankFig = cbs.onCreateBlankFig;
  if (cbs.onDeleteFig) _onDeleteFig = cbs.onDeleteFig;
  if (cbs.onDuplicateFig) _onDuplicateFig = cbs.onDuplicateFig;
  if (cbs.onRenameFig) _onRenameFig = cbs.onRenameFig;
  if (cbs.onImportFiles) _onImportFiles = cbs.onImportFiles;
}

export { buildFigureThumbUrl };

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

function _startRenameFigure(fid) {
  _renamingFig = fid;
  if (!APP.leftPaneOpen) setLeftPaneVisible(true);
  APP.leftNavMode = "slides";
  renderLeftSlidePane();
}

export async function confirmAndDeleteFigure(figId) {
  const fig = (APP.payload?.figures || []).find((f) => f.id === figId);
  if (!fig) return;
  const ok = await openConfirmModal({
    title: "删除图稿",
    message: `删除《${fig.name || figId}》？删除后可撤销，也可在回收站恢复。`,
    confirmText: "删除",
    cancelText: "取消",
    danger: true,
  });
  if (ok) _onDeleteFig(figId);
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
    const fid = b.dataset.doctab;
    b.onclick = () => { if (fid !== APP.figId) _onSwitchFig(fid); };
    b.onauxclick = (e) => {
      if (e.button === 1) {
        e.preventDefault();
        confirmAndDeleteFigure(fid);
      }
    };
    b.oncontextmenu = (e) => {
      e.preventDefault();
      e.stopPropagation();
      openFigureActionMenu(e.clientX, e.clientY, fid, {
        onRename: _startRenameFigure,
        onDuplicate: (id) => _onDuplicateFig(id),
        onDelete: (id) => confirmAndDeleteFigure(id),
      });
    };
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
  if (APP.dirtySync && figId === APP.figId) await flushSyncScene(false);
  const res = await apiPost("/api/figures/delete", { figId });
  if (!res.ok) { showToast(humanError(res, "删除图稿失败")); return; }
  APP.payload.figures = res.figures || [];
  delete APP.scenes[figId];
  invalidateFigureThumb(figId);
  if (res.trashCount != null) setTrashCount(res.trashCount);
  if (res.activeFigId && res.scene) APP.scenes[res.activeFigId] = res.scene;
  if (res.activeFigId) await switchFigureById(res.activeFigId);
  else renderSidebarAll();
  const delName = res.deletedName || "图稿";
  const trashId = res.trashId || "";
  showToast(`已删除《${delName}》`, trashId ? {
    actionLabel: "撤销",
    ms: 6000,
    onAction: () => restoreTrashById(trashId),
  } : {});
}

export async function runDuplicateFigure(figId, { switchFigureById }) {
  if (APP.dirtySync && figId === APP.figId) await flushSyncScene(false);
  const res = await apiPost("/api/figures/duplicate", { figId });
  if (!res.ok || !res.figure) { showToast(humanError(res, "复制图稿失败")); return; }
  APP.payload.figures = res.figures || [...(APP.payload.figures || []), res.figure];
  if (res.scene) APP.scenes[res.figure.id] = res.scene;
  await switchFigureById(res.figure.id);
  showToast(`已复制图稿《${res.figure.name}》`);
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
  const list = Array.from(files || []).filter((f) => /\.(svg|png|jpe?g|webp|gif)$/i.test(f.name || "") || String(f.type || "").startsWith("image/"));
  if (!list.length) { showToast("请选择 SVG / PNG / JPG / WEBP 文件"); return; }
  if (mode === "canvas") {
    await pasteOrDropFilesOntoCanvas(list, { origin: "upload" });
    return;
  }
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
    if (ev.dataTransfer?.files?.length) onDropFiles(ev.dataTransfer.files, ev);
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

  hydrateMissingFigureScenes(() => {
    if ((APP.leftNavMode || "slides") === "slides") renderLeftSlidePane();
  });

  const figs = APP.payload?.figures || [];
  const actionsBar = `<div class="left-actions-bar">
    <button type="button" class="btn-sm btn-xs" id="btnNewBlankFig">${PLUS_SVG}<span>新建画布</span></button>
    <button type="button" class="btn-sm btn-xs" id="btnImportFig">${IMPORT_SVG}<span>导入图稿</span></button>
  </div>`;

  const listHtml = figs.map((f, i) => {
    const act = f.id === fig.id;
    const w = Math.round(f.width || 900);
    const h = Math.round(f.height || 540);
    const sc = getScene(f.id);
    const visibleBlocks = (f.blocks || []).filter((b) => !(sc.blocks?.[b.id]?.hidden)).length;
    const addedCnt = (sc.addedItems || []).filter((x) => !x.hidden).length;
    const totalCnt = visibleBlocks + addedCnt;
    const thumbBg = sc.canvasTransparent ? "#ffffff" : (sc.canvasBgHex || "#ffffff");
    const thumbUrl = buildFigureThumbUrl(f, act);
    const isRen = _renamingFig === f.id;
    const metaText = `${w}×${h}${totalCnt ? ` · ${totalCnt}项` : ""}`;
    return `<div class="slide-item ${act ? "active" : ""}" data-slide-id="${escAttr(f.id)}" role="button" tabindex="0">
      <span class="slide-num">${i + 1}</span>
      <div class="slide-card">
        <div class="slide-thumb" style="background:${escAttr(thumbBg)}">
          <img class="slide-img" src="${thumbUrl}" alt="" />
        </div>
        <div class="slide-meta-row">
          <div class="slide-meta">
            ${isRen
              ? `<input type="text" class="slide-rename-inp" id="slideRenameInp" value="${escAttr(f.name)}" maxlength="48" aria-label="图稿名称"/>`
              : `<span class="slide-name" data-slide-lbl="${escAttr(f.id)}">${escAttr(f.name)}</span>`}
            <span class="slide-dim">${metaText}</span>
          </div>
          <button type="button" class="slide-more-btn" data-slide-more="${escAttr(f.id)}" aria-label="更多操作">${MORE_SVG}</button>
        </div>
      </div>
    </div>`;
  }).join("");

  const tc = getTrashCount();
  const footerBar = `<div class="left-foot-stack">
    <button type="button" class="left-drop-hint" id="btnImportToCanvas">${IMPORT_SVG}<span>导入图片 / SVG 到画布</span></button>
    <button type="button" class="left-trash-btn" id="btnOpenTrash">${TRASH_SVG}<span>回收站</span><span class="trash-cnt ${tc > 0 ? "" : "is-hidden"}" id="trashCountBadge">${tc}</span></button>
  </div>`;

  host.innerHTML = actionsBar + `<div class="slide-list">${listHtml}</div>` + footerBar;

  host.querySelectorAll("[data-slide-id]").forEach((row) => {
    const fid = row.dataset.slideId;
    row.onclick = (e) => {
      if (e.target.closest("button") || e.target.closest("input")) return;
      if (fid !== APP.figId) _onSwitchFig(fid);
    };
    row.onkeydown = (e) => {
      if ((e.key === "Enter" || e.key === " ") && !e.target.closest("input") && !e.target.closest("button")) {
        e.preventDefault();
        if (fid !== APP.figId) _onSwitchFig(fid);
      }
    };
    row.oncontextmenu = (e) => {
      e.preventDefault();
      e.stopPropagation();
      openFigureActionMenu(e.clientX, e.clientY, fid, {
        onRename: _startRenameFigure,
        onDuplicate: (id) => _onDuplicateFig(id),
        onSaveLib: (id) => openSaveLibraryModal({ target: "template", scope: "figure", figId: id }),
        onDelete: (id) => confirmAndDeleteFigure(id),
      });
    };
  });
  host.querySelectorAll("[data-slide-more]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const r = b.getBoundingClientRect();
      openFigureActionMenu(r.left, r.bottom + 4, b.dataset.slideMore, {
        onRename: _startRenameFigure,
        onDuplicate: (id) => _onDuplicateFig(id),
        onSaveLib: (id) => openSaveLibraryModal({ target: "template", scope: "figure", figId: id }),
        onDelete: (id) => confirmAndDeleteFigure(id),
      });
    };
  });
  host.querySelectorAll("[data-slide-lbl]").forEach((sp) => {
    sp.ondblclick = (e) => {
      e.stopPropagation();
      _startRenameFigure(sp.dataset.slideLbl);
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
  document.getElementById("btnNewBlankFig")?.addEventListener("click", () => _onCreateBlankFig());
  document.getElementById("btnImportFig")?.addEventListener("click", () => triggerImportFigurePicker("figure"));
  document.getElementById("btnImportToCanvas")?.addEventListener("click", () => triggerImportFigurePicker("canvas"));
  document.getElementById("btnOpenTrash")?.addEventListener("click", () => openTrashModal());
}

export function syncRibbonFormatBar() {}

export function setLeftPaneVisible(vis, persist = true) {
  APP.leftPaneOpen = Boolean(vis);
  document.getElementById("workspaceGrid")?.classList.toggle("hide-left", !APP.leftPaneOpen);
  const chk = document.getElementById("chkSetLeftPane");
  if (chk) chk.checked = APP.leftPaneOpen;
  const topBtn = document.getElementById("btnToggleLeftPane");
  topBtn?.classList.toggle("active", APP.leftPaneOpen);
  topBtn?.setAttribute("aria-pressed", String(APP.leftPaneOpen));
  if (persist) {
    try { localStorage.setItem(LEFT_PANE_KEY, APP.leftPaneOpen ? "1" : "0"); } catch (err) { void err; }
  }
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

export function updateBuildInfoDisplay() {
  const bi = APP.boot?.buildInfo;
  const el = document.getElementById("settingsBuildInfo");
  if (!el || !bi) return;
  const srcLbl = bi.source === "installed" ? "桌面安装版" : "源码开发版";
  el.textContent = `v${bi.version || APP.boot?.version || "4.0.0"} · 提交 ${bi.commit || "unknown"} · 构建 ${bi.buildTime || ""}（${srcLbl}）`;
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
  updateBuildInfoDisplay();
  switchSettingsTab(initialTab);
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}

export function initWpsChrome({ onRestoreFigure } = {}) {
  APP.leftNavMode = "slides";
  APP.rulersVisible = false;
  initTrashAndConfirmModals();
  if (onRestoreFigure) registerTrashCallbacks({ onRestore: onRestoreFigure });

  // Item 7 & 12: Default open on first desktop visit, then remember user's preference
  let savedLeft = null;
  try { savedLeft = localStorage.getItem(LEFT_PANE_KEY); } catch (err) { void err; }
  const initialLeftOpen = savedLeft === null ? window.innerWidth > 820 : savedLeft === "1";
  setLeftPaneVisible(initialLeftOpen, false);

  let savedTheme = "light";
  try { savedTheme = localStorage.getItem(THEME_KEY) || "light"; } catch (err) { void err; }
  applyStudioTheme(savedTheme, false);

  document.getElementById("btnThemeToggle")?.addEventListener("click", () => {
    applyStudioTheme(APP.studioTheme === "dark" ? "light" : "dark", true);
  });
  document.querySelectorAll("[data-set-theme]").forEach((b) => {
    b.onclick = () => applyStudioTheme(b.dataset.setTheme, true);
  });
  document.getElementById("btnToggleLeftPane")?.addEventListener("click", () => setLeftPaneVisible(!APP.leftPaneOpen, true));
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
  document.getElementById("chkSetLeftPane")?.addEventListener("change", (e) => setLeftPaneVisible(e.target.checked, true));
  refreshTrashCount();
}
