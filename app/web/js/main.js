/* SciFigureStudio v4.0 Bootstrap: Direction A Floating-Dock Studio, Crafted Sub-Windows, Split AI & Same-Type Swap */

import {
  cancelInAppAi, clearCurrentLocalAiSession, closeLearningReviewModal, connectLiveEvents,
  createNewLocalAiSession, disconnectLiveEvents, doExportFastPng, doExportPublication, doExportSvg,
  isReviewModalOpen, openAiChatWithPrompt, openLearningReviewModal, refreshAiContextPreview,
  registerCopilotCallbacks, renderAiDrawerMeta, runInAppAi, runQuickLocalFix, setAiBusyUi,
  toggleAiChatWide, toggleAiDrawer,
} from "/js/ai-copilot.js";
import { applyAiConfigSnapshot, fetchAiConfig, initAiConfigUi } from "/js/ai-config-ui.js";
import { closeAiInlineBar, isAiInlineBarOpen } from "/js/ai-inline-bar.js";
import { initAiRefSearch, registerAiRefSearchCallbacks } from "/js/ai-ref-search.js";
import { cropSelectionToAiRef, searchSimilarForSelection } from "/js/ai-region-tools.js";
import { fetchProjectAssets, invalidateProjectAssetsCache, pasteOrDropFilesOntoCanvas } from "/js/asset-pool-store.js";
import { CONNECTOR_STYLES } from "/js/catalogs.js";
import { closeChartModal, initChartModal, insertAutoSubfigBadge, isChartModalOpen, openChartModal } from "/js/chart-modal.js";
import { closeQuickDropdown, initQuickDropdowns, isQuickDropOpen } from "/js/color-dropdown.js";
import { closeColorStudio, initColorStudio, isColorStudioOpen, pickColorWithEyedropper } from "/js/color-studio.js";
import { closeContextMenu, isContextMenuOpen, registerContextMenuCallbacks, updateFloatBar } from "/js/context-menu.js";
import { registerDockPopoverCallbacks, renderShapePicker, renderTextboxDropdown } from "/js/dock-popovers.js";
import { initGuardWorkflowUi } from "/js/guard-workflow-ui.js";
import { closeIconModal, ensureIconPacksLoaded, initIconStudio, isIconModalOpen, openIconStudio, registerIconStudioCallbacks } from "/js/icon-library.js";
import { registerSwapCallbacks } from "/js/inspector-swap.js";
import { registerInspectorCallbacks, renderSidebar } from "/js/inspector.js";
import {
  applyCanvasTransform, bindElementEvents, cancelActiveMoveDrag, clientToSvg,
  closeInlineTextEditor, fitViewport, initStageEvents, isInlineEditorOpen,
  openInlineTextEditor, registerInteractionCallbacks, startConnectorHandleDrag,
} from "/js/interactions.js";
import { closeMathModal, initMathModal, isMathModalOpen, openMathModal } from "/js/math-modal.js";
import {
  closePairModal, initMobileUI, isPairModalOpen, openPairModal,
  registerMobileUiCallbacks, setMobileSheetOpen, updateMobilePairBanner, updateMobileSelectionBar,
} from "/js/mobile-ui.js";
import { registerOnboardingCallbacks, syncOnboardingCard } from "/js/onboarding.js";
import { closeLayoutModal, initPanelComposer, isLayoutModalOpen, openLayoutModal, registerPanelComposerCallbacks } from "/js/panel-composer.js";
import { closeSaveLibraryModal, initSaveLibraryModal, isSaveLibraryModalOpen, openSaveLibraryModal } from "/js/save-library-modal.js";
import { registerPickModeCallbacks, syncPickBar, togglePickMode } from "/js/pick-mode.js";
import { initGlobalShortcuts, registerShortcutCallbacks } from "/js/shortcuts.js";
import {
  APP, apiGet, apiPost, bindImeGuard, commitChange, findItem, flushSyncScene,
  getBc, getCurFig, getScene, humanError, initMotionScale, isImeEvent, isLatestSeq,
  isLocked, nextSeq, pushHistory, redo, registerHooks, showToast, undo, updateHistoryButtons,
} from "/js/state.js";
import {
  doSaveBackOriginalSvg, initCollabUi, registerCollabUiCallbacks,
  renderAiSplitPropertyDock, renderLiveRulers,
} from "/js/studio-collab-ui.js";
import { registerRenderCallbacks, renderCanvas, serializeCleanSvg } from "/js/svg-render.js";
import { closeTemplateModal, initTemplateStudio, isTemplateModalOpen, openTemplateStudio, registerTemplateStudioCallbacks } from "/js/template-studio.js";
import { initTouchGestures, registerTouchCallbacks } from "/js/touch-gestures.js";
import { closeCustomDropdowns, isCustomDropdownOpen, mountCustomDropdown } from "/js/ui-dropdown.js";
import {
  activateFormatPainter, alignDistributeSelected, deleteSelected,
  exitFormatPainter, groupSelected, setTool,
} from "/js/wps-commands.js";
import { closeConfirmModal, closeTrashModal, isConfirmModalOpen, isTrashModalOpen, refreshTrashCount } from "/js/trash-modal.js";
import {
  bindCanvasFileDrop, closeSettingsModal, initWpsChrome, isSettingsModalOpen, registerWpsChromeCallbacks,
  renderLeftSlidePane, renderWpsDocTabs, runDeleteFigure, runDuplicateFigure, runImportLocalFiles, runRenameFigure, updateBuildInfoDisplay,
} from "/js/wps-ribbon.js";

let _mobFigDrop = null;

function syncMobileFigDropdown() {
  const host = document.getElementById("mobFigDropWrap");
  if (!host) return;
  const opts = (APP.payload?.figures || []).map((f) => ({ value: f.id, label: f.name }));
  if (!_mobFigDrop) {
    _mobFigDrop = mountCustomDropdown(host, {
      id: "mobFigDropBtn",
      ariaLabel: "切换图稿",
      options: opts,
      value: APP.figId,
      onChange: (fid) => switchFigureById(fid),
    });
  } else {
    _mobFigDrop.setOptions(opts, APP.figId);
  }
}

function renderSidebarAll() {
  renderSidebar();
  updateMobileSelectionBar();
  renderWpsDocTabs();
  renderLeftSlidePane();
  syncMobileFigDropdown();
  syncPickBar();
  syncOnboardingCard();
  renderAiSplitPropertyDock();
}

function switchRightTab(tab) {
  if (tab === "ai") {
    toggleAiDrawer(true);
    return;
  }
  APP.sideTab = tab;
  if (APP.aiDrawerOpen) toggleAiDrawer(false);
  renderSidebarAll();
}

async function switchFigureById(figId) {
  APP.figId = figId;
  APP.selectedIds = [];
  if (!APP.scenes[figId]) {
    const r = await apiGet(`/api/inspect?fig=${encodeURIComponent(figId)}&versionOnly=1&includeScene=1`);
    if (r?.ok && r.scene) APP.scenes[figId] = r.scene;
  }
  renderCanvas();
  renderSidebarAll();
  renderAiDrawerMeta();
  fetchAiConfig({ figId });
  updateHistoryButtons();
  requestAnimationFrame(fitViewport);
}

async function createBlankFigure(name = "", width = 900, height = 540) {
  if (!name) {
    const used = new Set((APP.payload?.figures || []).map((f) => String(f.name || "").trim()));
    let n = used.size + 1; while (used.has(`图稿 ${n}`)) n += 1;
    name = `图稿 ${n}`;
  }
  const res = await apiPost("/api/figures/new", { name, width, height });
  if (!res.ok || !res.figure) { showToast(humanError(res, "新建画布失败")); return null; }
  APP.payload.figures = [...(APP.payload.figures || []), res.figure];
  APP.scenes[res.figure.id] = res.scene || getScene(res.figure.id);
  switchFigureById(res.figure.id);
  return res.figure;
}

const _figOpsCtx = { switchFigureById, renderCanvas, renderSidebarAll };
const deleteFigureById = (fid) => runDeleteFigure(fid, _figOpsCtx);
const duplicateFigureById = (fid) => runDuplicateFigure(fid, _figOpsCtx);
const renameFigureById = (fid, nm) => runRenameFigure(fid, nm, _figOpsCtx);
const importLocalFiles = (files, mode = "figure") => runImportLocalFiles(files, mode, _figOpsCtx);

registerHooks({ renderCanvas, renderSidebar: renderSidebarAll, renderAiDrawerMeta });
registerRenderCallbacks({ bindElementEvents, startConnectorHandleDrag, applyCanvasTransform, updateFloatBar });
registerInteractionCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer });
registerInspectorCallbacks({ toggleAiDrawer });
registerSwapCallbacks({ onAskAiSwap: openAiChatWithPrompt, onOpenSaveModal: openSaveLibraryModal });
registerIconStudioCallbacks({ onAiGenIcon: openAiChatWithPrompt });
registerAiRefSearchCallbacks({ onSwitchToSwapTab: () => switchRightTab("swap") });
registerTemplateStudioCallbacks({ onAiGenTpl: openAiChatWithPrompt, onCreateBlankFig: createBlankFigure });
registerContextMenuCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer, openInlineTextEditor });
registerTouchCallbacks({ clientToSvg, applyCanvasTransform, openInlineTextEditor, cancelMoveDrag: cancelActiveMoveDrag });
registerWpsChromeCallbacks({
  onSwitchFig: switchFigureById,
  onFitViewport: fitViewport,
  onCreateBlankFig: () => createBlankFigure(),
  onDeleteFig: deleteFigureById,
  onDuplicateFig: duplicateFigureById,
  onRenameFig: renameFigureById,
  onImportFiles: importLocalFiles,
});

const POPOVERS = [
  { menuId: "shapeMenu", btnId: "btnShapeTool", preferUp: true },
  { menuId: "textboxMenu", btnId: "btnTextboxMenu", preferUp: true },
  { menuId: "connMenu", btnId: "btnConnTool", preferUp: true },
  { menuId: "alignMenu", btnId: "btnAlignMenu", preferUp: false },
  { menuId: "exportMenu", btnId: "btnExportMenu", preferUp: false },
  { menuId: "aiModelPopover", btnId: "aiModelPopoverBtn", preferUp: true },
  { menuId: "aiToolsMenu", btnId: "btnAiToolsMenu", preferUp: true },
  { menuId: "aiMoreMenu", btnId: "btnAiMoreMenu", preferUp: false },
];

function closeAllPopovers() {
  let closedAny = false;
  for (const p of POPOVERS) {
    const m = document.getElementById(p.menuId);
    const b = document.getElementById(p.btnId);
    if (m?.classList.contains("open")) { m.classList.remove("open"); m.setAttribute("aria-hidden", "true"); closedAny = true; }
    b?.setAttribute("aria-expanded", "false");
  }
  return closedAny;
}

function positionPopover(menuEl, btnEl, preferUp) {
  if (window.innerWidth <= 820 && menuEl.classList.contains("dock-popover")) {
    menuEl.style.left = ""; menuEl.style.top = ""; menuEl.style.bottom = "";
    return;
  }
  const r = btnEl.getBoundingClientRect();
  const mw = menuEl.offsetWidth || 240;
  const mh = menuEl.offsetHeight || 260;
  const margin = 12;
  let left = r.left + r.width / 2 - mw / 2;
  if (!preferUp) left = r.right - mw;
  left = Math.max(margin, Math.min(window.innerWidth - mw - margin, left));

  let top = preferUp ? (r.top - mh - 10) : (r.bottom + 8);
  if (preferUp && top < 54) top = Math.max(54, window.innerHeight - mh - 74);
  if (!preferUp && top + mh > window.innerHeight - margin) top = Math.max(54, r.top - mh - 8);

  menuEl.style.left = `${Math.round(left)}px`;
  menuEl.style.top = `${Math.round(top)}px`;
  menuEl.style.bottom = "auto";
}

function togglePopover(menuId, btnId) {
  const m = document.getElementById(menuId);
  const b = document.getElementById(btnId);
  if (!m || !b) return;
  const spec = POPOVERS.find((x) => x.menuId === menuId) || { preferUp: false };
  const willOpen = !m.classList.contains("open");
  closeAllPopovers();
  closeContextMenu();
  closeQuickDropdown();
  closeCustomDropdowns();
  if (willOpen) {
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    b.setAttribute("aria-expanded", "true");
    positionPopover(m, b, spec.preferUp);
    requestAnimationFrame(() => positionPopover(m, b, spec.preferUp));
  }
}

registerDockPopoverCallbacks({ closeAllPopovers, positionPopover });
registerPickModeCallbacks({
  renderCanvas,
  renderSidebar: renderSidebarAll,
  groupSelected,
  alignDistributeSelected,
  cropToAi: () => cropSelectionToAiRef({ openDrawer: true, focusPrompt: true }),
});
registerOnboardingCallbacks({
  openTemplateStudio,
  openAiDrawer: toggleAiDrawer,
  renderCanvas,
  renderSidebar: renderSidebarAll,
  fitViewport,
  createBlankFigure,
});
registerPanelComposerCallbacks({ createBlankFigure, fitViewport, openChartModal });
registerCollabUiCallbacks({ switchRightTab, serializeCleanSvg });

async function bootApp() {
  const seq = nextSeq("boot");
  const sp = new URLSearchParams(window.location.search);
  const urlFig = sp.get("fig") || "";
  const isRm = sp.get("render_mode") === "1";
  const bootUrl = urlFig
    ? `/api/bootstrap?fig=${encodeURIComponent(urlFig)}${isRm ? "&render_mode=1" : ""}`
    : "/api/bootstrap";
  const [data] = await Promise.all([apiGet(bootUrl), ensureIconPacksLoaded()]);
  if (!isLatestSeq("boot", seq)) return;
  if (!data.ok) { showToast(humanError(data, "初始化失败")); return; }
  APP.boot = data;
  APP.payload = data.payload;
  APP.scenes = data.scenes || {};
  APP.memories = data.memories || APP.memories;
  if (data.aiConfig) applyAiConfigSnapshot(data.aiConfig);
  setAiBusyUi(Boolean(data.aiRunning));

  const rawFolder = (data.projectDir || "").split(/[\\/]/).filter(Boolean).pop() || "";
  const isDefaultWs = !rawFolder || rawFolder.toLowerCase() === "workspace";
  const projLbl = document.getElementById("projNameLabel");
  if (projLbl) projLbl.textContent = isDefaultWs ? "项目：默认工作区" : `项目：${rawFolder.slice(0, 10)}`;
  const pickBtn = document.getElementById("btnPickProject");
  if (pickBtn) pickBtn.dataset.tip = data.projectDir || "";
  updateBuildInfoDisplay();
  updateMobilePairBanner();
  refreshTrashCount();
  invalidateProjectAssetsCache();
  fetchProjectAssets(true).then(() => { if (APP.sideTab === "swap") renderSidebar(); }).catch((err) => console.warn("project assets sync skipped:", err));

  const figs = APP.payload.figures || [];
  APP.figId = (urlFig && figs.some((f) => f.id === urlFig)) ? urlFig : (data.activeFigId || (figs[0]?.id || ""));
  if (APP.figId && data.aiConfig && data.aiConfig.figId !== APP.figId) fetchAiConfig({ figId: APP.figId });
  APP.selectedIds = [];
  renderCanvas();
  renderSidebarAll();
  renderAiDrawerMeta();
  updateHistoryButtons();
  window.__sfsRenderApi = {
    ready: true, figId: APP.figId, serializeCleanSvg,
    getGeometry: () => ({ bboxMap: APP.bboxMap, overlapPairs: APP.overlapPairs, width: getCurFig()?.width, height: getCurFig()?.height }),
  };
  if (document.activeElement?.closest?.(".topbar, .canvas-hud")) document.activeElement.blur();
  requestAnimationFrame(fitViewport);
}

registerCopilotCallbacks({
  bootApp,
  onFitViewport: fitViewport,
  renderSidebar: renderSidebarAll,
  onCropRegion: () => cropSelectionToAiRef({ openDrawer: true, focusPrompt: true }),
  onSearchSimilar: () => searchSimilarForSelection(),
});
registerMobileUiCallbacks({
  togglePopover, closeAllPopovers, renderShapePicker, setTool,
  openInlineTextEditor, deleteSelected, fitViewport, bootApp,
});

function initUI() {
  document.addEventListener("keydown", (ev) => { if (ev.key === "Tab") document.documentElement.classList.add("kbd-nav"); }, true);
  document.addEventListener("pointerdown", () => document.documentElement.classList.remove("kbd-nav"), true);
  initMotionScale();
  initWpsChrome({
    onRestoreFigure: async (res) => {
      if (Array.isArray(res.figures)) APP.payload.figures = res.figures;
      if (res.activeFigId && res.scene) APP.scenes[res.activeFigId] = res.scene;
      if (res.activeFigId) await switchFigureById(res.activeFigId);
      else renderSidebarAll();
    },
  });
  initQuickDropdowns(); initCollabUi();
  renderShapePicker(); renderTextboxDropdown();
  initIconStudio(); initTemplateStudio(); initMathModal(); initChartModal(); initPanelComposer();
  initColorStudio(); initAiConfigUi(); initAiRefSearch(); initSaveLibraryModal(); initGuardWorkflowUi();
  window.addEventListener("sfs:open-swap-tab", () => switchRightTab("swap"));
  window.addEventListener("sfs:project-assets-updated", () => {
    fetchProjectAssets(true).then(() => { if (APP.sideTab === "swap") renderSidebar(); }).catch((err) => console.warn("project assets refresh skipped:", err));
  });

  const shapeSearch = document.getElementById("shapeSearchInp");
  if (shapeSearch) { bindImeGuard(shapeSearch); shapeSearch.addEventListener("input", renderShapePicker); }

  document.getElementById("connPickerGrid").innerHTML = CONNECTOR_STYLES.map((c) => `<button type="button" class="pick-tile ${APP.activeConn === c.id ? "active" : ""}" data-pick-conn="${c.id}">${c.icon}<span>${c.name}</span></button>`).join("");
  document.querySelectorAll("[data-pick-conn]").forEach((b) => b.onclick = () => {
    const cid = b.dataset.pickConn;
    const cObj = CONNECTOR_STYLES.find((x) => x.id === cid) || {};
    APP.activeConn = cid;
    APP.activeConnCfg = {
      conn: cid,
      startM: cObj.startM || "none",
      endM: cObj.endM ?? "arrow",
      dash: cObj.dash || "none",
      name: cObj.name || b.innerText.trim(),
    };
    document.querySelectorAll("[data-pick-conn]").forEach((x) => x.classList.toggle("active", x === b));
    closeAllPopovers();
    if (APP.mobileSheetOpen) setMobileSheetOpen(false);
    setTool("connector");
    showToast(`已选“${APP.activeConnCfg.name}”，在画布拖拽绘制`);
  });

  document.addEventListener("click", (e) => {
    if (!e.target.isConnected) return;
    if (!e.target.closest(".pop-wrap") && !e.target.closest(".pop-menu") && !e.target.closest(".sfs-drop-menu") && !e.target.closest("#aiModelPopoverBtn") && !e.target.closest("#btnAiToolsMenu")) closeAllPopovers();
    if (!e.target.closest("#ctxMenu")) closeContextMenu();
  });
  document.querySelectorAll("[data-close-pop]").forEach((b) => {
    b.onclick = (e) => { e.stopPropagation(); closeAllPopovers(); };
  });
  document.getElementById("mBtnTextbox")?.addEventListener("click", (e) => {
    e.stopPropagation();
    togglePopover("textboxMenu", "btnTextboxMenu");
  });

  // Floating Dock & Header Popovers
  document.getElementById("btnShapeTool").onclick = (e) => { e.stopPropagation(); renderShapePicker(); togglePopover("shapeMenu", "btnShapeTool"); };
  document.getElementById("btnTextboxMenu").onclick = (e) => { e.stopPropagation(); togglePopover("textboxMenu", "btnTextboxMenu"); };
  document.getElementById("btnConnTool").onclick = (e) => { e.stopPropagation(); togglePopover("connMenu", "btnConnTool"); };
  document.getElementById("btnAlignMenu").onclick = (e) => { e.stopPropagation(); togglePopover("alignMenu", "btnAlignMenu"); };
  document.getElementById("btnExportMenu").onclick = (e) => { e.stopPropagation(); togglePopover("exportMenu", "btnExportMenu"); };
  document.getElementById("aiModelPopoverBtn")?.addEventListener("click", (e) => { e.stopPropagation(); togglePopover("aiModelPopover", "aiModelPopoverBtn"); });
  document.getElementById("btnAiToolsMenu")?.addEventListener("click", (e) => { e.stopPropagation(); togglePopover("aiToolsMenu", "btnAiToolsMenu"); });
  document.getElementById("btnAiMoreMenu")?.addEventListener("click", (e) => { e.stopPropagation(); togglePopover("aiMoreMenu", "btnAiMoreMenu"); });
  document.getElementById("btnAiNewSession")?.addEventListener("click", () => { closeAllPopovers(); createNewLocalAiSession(); });
  document.getElementById("btnAiClearSession")?.addEventListener("click", () => { closeAllPopovers(); clearCurrentLocalAiSession(); });
  document.getElementById("btnDrawCustomTextbox")?.addEventListener("click", () => {
    closeAllPopovers();
    setTool("text");
    showToast("在画布拖拽框出任意尺寸即可创建自定义文本框");
  });
  document.getElementById("btnIconStudio").onclick = () => { closeAllPopovers(); document.getElementById("toast")?.classList.remove("show"); openIconStudio(); };
  document.getElementById("btnLayoutStudio")?.addEventListener("click", () => { closeAllPopovers(); document.getElementById("toast")?.classList.remove("show"); openLayoutModal(); });
  document.getElementById("btnTemplateStudio").onclick = () => { closeAllPopovers(); document.getElementById("toast")?.classList.remove("show"); openTemplateStudio("all"); };
  document.getElementById("btnMathTool").onclick = () => { closeAllPopovers(); document.getElementById("toast")?.classList.remove("show"); openMathModal(null); };
  document.getElementById("btnChartTool").onclick = () => { closeAllPopovers(); document.getElementById("toast")?.classList.remove("show"); openChartModal(null); };
  document.getElementById("btnInsSubfig").onclick = () => { closeAllPopovers(); insertAutoSubfigBadge(); };

  document.querySelectorAll("[data-ral]").forEach((b) => b.onclick = () => { closeAllPopovers(); alignDistributeSelected(b.dataset.ral); });

  document.getElementById("btnEyedropTool").onclick = () => {
    pickColorWithEyedropper((hex) => {
      if (!APP.selectedIds.length) { navigator.clipboard?.writeText(hex); return; }
      const fig = getCurFig();
      if (!fig) return;
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig);
        if (!it) continue;
        if (it.isAdded) { it.fillHex = hex; it.strokeHex = hex; if (it.kind === "text" || it.addType === "connector") it.colorHex = hex; }
        else if (!it.isAiRegion) getBc(fig.id, id).colorHex = hex;
      }
      commitChange();
    });
  };

  // Vision Modes & Tools
  document.querySelectorAll("[data-vmode]").forEach((b) => b.onclick = () => {
    APP.visionMode = b.dataset.vmode;
    APP.grayscale = APP.visionMode === "grayscale";
    renderCanvas();
  });
  document.getElementById("btnViewPair")?.addEventListener("click", () => { closeSettingsModal(); openPairModal(); });
  document.querySelectorAll("[data-tool]").forEach((b) => b.onclick = () => {
    closeAllPopovers();
    const target = b.dataset.tool;
    const next = (target === "pan" || target === "ai_region") && APP.tool === target ? "select" : target;
    setTool(next);
    if (next === "ai_region") showToast("在画布上拖框圈选区域，松手即可就地向 AI 提问");
  });
  document.getElementById("btnZoomHint")?.addEventListener("click", () => {
    showToast("滚轮缩放 · 空格拖动画布 · Shift/Alt + 滚轮平移", { ms: 3200 });
  });

  const fpBtn = document.getElementById("btnFormatPainter");
  fpBtn.onclick = () => { if (APP.brushMode > 0) exitFormatPainter(); else activateFormatPainter(1); };
  fpBtn.ondblclick = () => activateFormatPainter(2);

  document.getElementById("btnPickProject").onclick = async () => {
    const r = await apiPost("/api/project/pick", {});
    if (r.ok) { await bootApp(); showToast("已切换项目工程"); }
    else if (!r.cancelled) showToast(humanError(r, "切换目录失败"));
  };
  document.getElementById("btnQuickSvg")?.addEventListener("click", () => {
    doExportSvg();
  });
  document.getElementById("btnPickMode")?.addEventListener("click", () => togglePickMode());
  document.getElementById("btnUndo").onclick = undo;
  document.getElementById("btnRedo").onclick = redo;

  const cmp = document.getElementById("btnCompare");
  cmp?.addEventListener("pointerdown", () => { APP.compareOrig = true; renderCanvas(); });
  window.addEventListener("pointerup", () => { if (APP.compareOrig) { APP.compareOrig = false; renderCanvas(); } });

  document.getElementById("btnZoomOut").onclick = () => { APP.zoom = Math.max(0.25, APP.zoom - 0.12); APP.userZoomed = true; applyCanvasTransform(); updateFloatBar(); renderLiveRulers(); };
  document.getElementById("btnZoomIn").onclick = () => { APP.zoom = Math.min(4.0, APP.zoom + 0.12); APP.userZoomed = true; applyCanvasTransform(); updateFloatBar(); renderLiveRulers(); };
  document.getElementById("zoomVal").onclick = () => { APP.zoom = 1.0; APP.panX = 0; APP.panY = 0; APP.userZoomed = true; applyCanvasTransform(); updateFloatBar(); renderLiveRulers(); };
  document.getElementById("btnZoomFit").onclick = () => { fitViewport(); renderLiveRulers(); };
  document.getElementById("btnMobileFit").onclick = () => { fitViewport(); renderLiveRulers(); };

  document.getElementById("btnOverlapBadge").onclick = () => {
    if (!APP.overlapPairs.length) { showToast("当前没有文字或公式重叠"); return; }
    if (APP.showOverlaps) { runQuickLocalFix("fix_overlap"); APP.showOverlaps = false; }
    else { APP.showOverlaps = true; renderCanvas(); showToast(`已标红 ${APP.overlapPairs.length} 处重叠，再点一次自动散开`); }
  };

  document.querySelectorAll("[data-stab]").forEach((t) => t.onclick = () => switchRightTab(t.dataset.stab));
  document.getElementById("btnToggleAiDrawer").onclick = () => { closeAllPopovers(); closeContextMenu(); toggleAiDrawer(); };
  document.getElementById("btnCloseAiDrawer").onclick = () => toggleAiDrawer(false);
  document.getElementById("btnAiWideToggle")?.addEventListener("click", () => toggleAiChatWide());
  document.getElementById("btnAiBackSplit")?.addEventListener("click", () => toggleAiChatWide(false));
  document.getElementById("btnChatPickRegion")?.addEventListener("click", () => {
    toggleAiChatWide(false);
    setTool("ai_region");
    showToast("在左侧画布拖出虚线框即可圈给 AI");
  });

  const aiPromptInp = document.getElementById("aiPromptInput");
  bindImeGuard(aiPromptInp);
  aiPromptInp.addEventListener("keydown", (ev) => {
    if (isImeEvent(ev, aiPromptInp)) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); runInAppAi(); }
  });
  document.getElementById("aiContextDetails")?.addEventListener("toggle", (ev) => { if (ev.target.open) refreshAiContextPreview(); });

  document.querySelectorAll("[data-qaction]").forEach((b) => b.onclick = () => { closeAllPopovers(); runQuickLocalFix(b.dataset.qaction); });
  document.getElementById("btnCropSelToAi")?.addEventListener("click", () => { closeAllPopovers(); cropSelectionToAiRef({ openDrawer: true, focusPrompt: true }); });
  document.getElementById("btnRunInAppAi").onclick = () => runInAppAi();
  document.getElementById("btnCancelAi").onclick = () => cancelInAppAi();
  document.getElementById("btnCopyExtAi").onclick = () => {
    closeAllPopovers();
    const req = aiPromptInp.value.trim() || "请检查并优化当前画布";
    const srv = APP.boot?.serverUrl || "http://127.0.0.1:8788";
    const cmd = `请使用本地实时画布工具连接 ${srv}（当前图 ${APP.figId}，选中元素 ${JSON.stringify(APP.selectedIds)}），先 inspect 再调用基本工具完成：${req}`;
    navigator.clipboard?.writeText(cmd).then(() => showToast("已复制指令"));
  };

  document.getElementById("miPubPdf")?.addEventListener("click", () => { closeAllPopovers(); doExportPublication("pdf"); });
  document.getElementById("miPubPng").onclick = () => { closeAllPopovers(); doExportPublication("png"); };
  document.getElementById("miPubPptx").onclick = () => { closeAllPopovers(); doExportPublication("pptx"); };
  document.getElementById("miSaveBackSvg")?.addEventListener("click", () => { closeAllPopovers(); doSaveBackOriginalSvg(); });
  document.getElementById("miSaveToLibrary")?.addEventListener("click", () => { closeAllPopovers(); openSaveLibraryModal({ figId: APP.figId }); });
  document.getElementById("miFastSvg").onclick = () => { closeAllPopovers(); doExportSvg(); };
  document.getElementById("miFastPng").onclick = () => { closeAllPopovers(); doExportFastPng(); };
  document.getElementById("miLearnReview").onclick = async () => {
    closeSettingsModal(); await flushSyncScene(false);
    const tr = await apiGet(`/api/trace?fig=${encodeURIComponent(APP.figId)}`);
    if (!tr.ok && tr.code) { showToast(humanError(tr)); return; }
    APP.lastLessons = tr.lessons || [];
    openLearningReviewModal("10 秒习惯微复盘", null);
  };
  document.getElementById("miResetFig").onclick = () => {
    closeSettingsModal(); pushHistory();
    APP.scenes[APP.figId] = { figId: APP.figId, version: 1, paletteId: "original", canvasBgId: "pure_white", blocks: {}, addedItems: [], groups: [], aiRegions: [], geometry: {}, aiUndoCount: 0, aiHistory: [] };
    APP.selectedIds = []; commitChange(); showToast("已还原初稿");
  };

  document.getElementById("btnCloseReview").onclick = closeLearningReviewModal;
  document.getElementById("btnSkipLearn").onclick = closeLearningReviewModal;
  document.getElementById("reviewModal").addEventListener("click", (e) => { if (e.target.id === "reviewModal") closeLearningReviewModal(); });
  document.getElementById("btnOpenExportDir").onclick = async () => {
    const r = await apiPost("/api/open-folder", { path: APP.lastExportDir });
    if (!r.ok) showToast(humanError(r));
  };
  document.getElementById("btnSaveLearn").onclick = async () => {
    const decs = [];
    document.querySelectorAll("[data-lidx]").forEach((card) => {
      const idx = Number(card.dataset.lidx);
      const ls = APP.lastLessons[idx];
      const act = card.querySelector(".seg button.active");
      if (ls && act) decs.push({ category: ls.category, summary: ls.summary, tier: act.dataset.tier });
    });
    const r = await apiPost("/api/learn", { figId: APP.figId, decisions: decs });
    if (r.ok) {
      APP.memories = r.memories || APP.memories; renderAiDrawerMeta(); closeLearningReviewModal();
      const s = r.saved || {}; showToast(`已保存：项目 ${s.project || 0} · 个人 ${s.user_pref || 0} · Skill ${s.skill_proposal || 0}`);
    } else showToast(humanError(r));
  };

  registerShortcutCallbacks({
    isAnyModalOpen: () => Boolean(
      isInlineEditorOpen() || isAiInlineBarOpen() || isConfirmModalOpen() || isTrashModalOpen() || isSaveLibraryModalOpen()
      || isColorStudioOpen() || isIconModalOpen() || isLayoutModalOpen() || isTemplateModalOpen()
      || isSettingsModalOpen() || isMathModalOpen() || isChartModalOpen() || isPairModalOpen() || isReviewModalOpen()
    ),
    closeTopModalOrOverlay: () => {
      if (isInlineEditorOpen()) { closeInlineTextEditor(false); return true; }
      if (isConfirmModalOpen()) { closeConfirmModal(false); return true; }
      if (isSaveLibraryModalOpen()) { closeSaveLibraryModal(); return true; }
      if (isTrashModalOpen()) { closeTrashModal(); return true; }
      if (isAiInlineBarOpen()) { closeAiInlineBar({ discardRegion: true }); return true; }
      if (isCustomDropdownOpen()) { closeCustomDropdowns(); return true; }
      if (isQuickDropOpen()) { closeQuickDropdown(); return true; }
      if (isColorStudioOpen()) { closeColorStudio(); return true; }
      if (isLayoutModalOpen()) { closeLayoutModal(); return true; }
      if (isIconModalOpen()) { closeIconModal(); return true; }
      if (isTemplateModalOpen()) { closeTemplateModal(); return true; }
      if (isSettingsModalOpen()) { closeSettingsModal(); return true; }
      if (isMathModalOpen()) { closeMathModal(); return true; }
      if (isChartModalOpen()) { closeChartModal(); return true; }
      if (isPairModalOpen()) { closePairModal(); return true; }
      if (isReviewModalOpen()) { closeLearningReviewModal(); return true; }
      if (isContextMenuOpen()) { closeContextMenu(); return true; }
      if (closeAllPopovers()) return true;
      if (APP.pickMode) { togglePickMode(false); return true; }
      return false;
    },
    closeAiDrawer: () => { if (APP.aiDrawerOpen) { toggleAiDrawer(false); return true; } return false; },
    renderCanvas, renderSidebarAll, applyCanvasTransform, updateFloatBar, fitViewport, openMathModal, openChartModal,
    onPasteExternalFiles: (files) => pasteOrDropFilesOntoCanvas(files, { origin: "paste" }),
  });
  initGlobalShortcuts();

  window.addEventListener("resize", () => {
    closeAllPopovers();
    const actTag = (document.activeElement?.tagName || "").toUpperCase();
    if (!APP.userZoomed && actTag !== "INPUT" && actTag !== "TEXTAREA") fitViewport();
    renderLiveRulers();
    renderAiSplitPropertyDock();
  });
  window.addEventListener("sfs:fit-viewport", fitViewport);
  window.addEventListener("beforeunload", () => {
    disconnectLiveEvents();
    if (APP.dirtySync) {
      const fig = getCurFig();
      if (fig && navigator.sendBeacon) {
        const sc = getScene(fig.id);
        navigator.sendBeacon("/api/scene", new Blob([JSON.stringify({
          figId: fig.id,
          scene: sc,
          bump: true,
          baseVersion: sc.version || 1,
          broadcast: true,
          senderId: APP.clientId,
        })], { type: "application/json" }));
      }
    }
  });

  initStageEvents();
  bindCanvasFileDrop(document.getElementById("canvasStage"), (files, ev) => {
    const dropPt = ev ? clientToSvg(ev.clientX, ev.clientY) : null;
    pasteOrDropFilesOntoCanvas(files, { origin: "drop", dropPt });
  });
  initTouchGestures();
  initMobileUI();
  connectLiveEvents();
  bootApp();
}

initUI();
