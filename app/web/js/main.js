/* Application Bootstrap: 32-Shape Tabs, Math Modal, Right-Click Context Menu, Unified Esc Stack & Shortcuts */

import {
  cancelInAppAi,
  closeLearningReviewModal,
  connectLiveEvents,
  disconnectLiveEvents,
  dlBlob,
  doExportFastPng,
  doExportPublication,
  isReviewModalOpen,
  openLearningReviewModal,
  refreshAiContextPreview,
  registerCopilotCallbacks,
  renderAiDrawerMeta,
  runInAppAi,
  runQuickLocalFix,
  setAiBusyUi,
  toggleAiDrawer,
} from "/js/ai-copilot.js";
import { closeChartModal, initChartModal, isChartModalOpen, openChartModal } from "/js/chart-modal.js";
import { CONNECTOR_STYLES, SHAPE_GROUPS } from "/js/catalogs.js";
import { closeContextMenu, isContextMenuOpen, registerContextMenuCallbacks, updateFloatBar } from "/js/context-menu.js";
import { registerInspectorCallbacks, renderSidebar } from "/js/inspector.js";
import {
  applyCanvasTransform,
  bindElementEvents,
  cancelActiveMoveDrag,
  clientToSvg,
  closeInlineTextEditor,
  fitViewport,
  initStageEvents,
  isInlineEditorOpen,
  openInlineTextEditor,
  registerInteractionCallbacks,
  startConnectorHandleDrag,
  startCornerResize,
} from "/js/interactions.js";
import { closeMathModal, initMathModal, isMathModalOpen, openMathModal } from "/js/math-modal.js";
import {
  closePairModal,
  initMobileUI,
  isPairModalOpen,
  openPairModal,
  registerMobileUiCallbacks,
  setMobileSheetOpen,
  updateMobilePairBanner,
  updateMobileSelectionBar,
} from "/js/mobile-ui.js";
import { initTouchGestures, registerTouchCallbacks } from "/js/touch-gestures.js";
import {
  APP,
  apiGet,
  apiPost,
  bindImeGuard,
  commitChange,
  escAttr,
  findItem,
  flushSyncScene,
  getBc,
  getCurFig,
  getScene,
  humanError,
  initMotionScale,
  isImeEvent,
  isLatestSeq,
  isLocked,
  nextSeq,
  pushHistory,
  redo,
  registerHooks,
  showToast,
  undo,
  updateHistoryButtons,
} from "/js/state.js";
import { registerRenderCallbacks, renderCanvas, serializeCleanSvg } from "/js/svg-render.js";
import {
  activateFormatPainter,
  deleteSelected,
  duplicateSelected,
  exitFormatPainter,
  groupSelected,
  setTool,
  ungroupSelected,
} from "/js/wps-commands.js";

function renderSidebarAll() {
  renderSidebar();
  updateMobileSelectionBar();
}

registerHooks({ renderCanvas, renderSidebar: renderSidebarAll, renderAiDrawerMeta });
registerRenderCallbacks({ bindElementEvents, startCornerResize, startConnectorHandleDrag, applyCanvasTransform, updateFloatBar });
registerInteractionCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer });
registerInspectorCallbacks({ toggleAiDrawer });
registerContextMenuCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer, openInlineTextEditor });
registerTouchCallbacks({ clientToSvg, applyCanvasTransform, openInlineTextEditor, cancelMoveDrag: cancelActiveMoveDrag });

const POPOVERS = [
  { menuId: "shapeMenu", btnId: "btnShapeTool" },
  { menuId: "connMenu", btnId: "btnConnTool" },
  { menuId: "exportMenu", btnId: "btnExportMenu" },
  { menuId: "helpMenu", btnId: "btnHelpPop" },
];

function closeAllPopovers() {
  let closedAny = false;
  for (const p of POPOVERS) {
    const m = document.getElementById(p.menuId);
    const b = document.getElementById(p.btnId);
    if (m?.classList.contains("open")) { m.classList.remove("open"); closedAny = true; }
    b?.setAttribute("aria-expanded", "false");
  }
  return closedAny;
}

function togglePopover(menuId, btnId) {
  const m = document.getElementById(menuId);
  const b = document.getElementById(btnId);
  if (!m || !b) return;
  const willOpen = !m.classList.contains("open");
  closeAllPopovers();
  closeContextMenu();
  if (willOpen) {
    m.classList.add("open");
    b.setAttribute("aria-expanded", "true");
  }
}

function renderShapePicker() {
  const tabsHost = document.getElementById("shapeGroupTabs");
  const gridHost = document.getElementById("shapePickerGrid");
  if (!tabsHost || !gridHost) return;

  tabsHost.innerHTML = SHAPE_GROUPS.map((g) => `<button type="button" class="shape-tab ${APP.activeShapeGroup === g.id ? "active" : ""}" data-sgrp="${g.id}">${g.name}</button>`).join("");
  const curGrp = SHAPE_GROUPS.find((g) => g.id === APP.activeShapeGroup) || SHAPE_GROUPS[0];
  gridHost.innerHTML = curGrp.items.map((s) => `<button type="button" class="pick-tile ${APP.activeShape === s.id ? "active" : ""}" data-pick-shape="${s.id}">${s.icon}<span>${s.name}</span></button>`).join("");

  tabsHost.querySelectorAll("[data-sgrp]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    APP.activeShapeGroup = b.dataset.sgrp;
    renderShapePicker();
  });
  gridHost.querySelectorAll("[data-pick-shape]").forEach((b) => b.onclick = () => {
    APP.activeShape = b.dataset.pickShape;
    closeAllPopovers();
    if (APP.mobileSheetOpen) setMobileSheetOpen(false);
    setTool("shape");
    showToast(`已选“${b.innerText.trim()}”，在画布拖拽绘制`);
  });
}

async function bootApp() {
  const seq = nextSeq("boot");
  const data = await apiGet("/api/bootstrap");
  if (!isLatestSeq("boot", seq)) return;
  if (!data.ok) { showToast(humanError(data, "初始化失败")); return; }
  APP.boot = data;
  APP.payload = data.payload;
  APP.scenes = data.scenes || {};
  APP.memories = data.memories || APP.memories;
  setAiBusyUi(Boolean(data.aiRunning));

  const projName = (data.projectDir || "").split(/[\\/]/).filter(Boolean).pop() || "工程";
  const projLbl = document.getElementById("projNameLabel");
  if (projLbl) projLbl.textContent = projName.slice(0, 12);

  updateMobilePairBanner();

  const sel = document.getElementById("figureSelect");
  const figs = APP.payload.figures || [];
  sel.innerHTML = figs.map((f) => `<option value="${escAttr(f.id)}">${escAttr(f.name)}</option>`).join("");
  APP.figId = data.activeFigId || (figs[0]?.id || "");
  sel.value = APP.figId;
  APP.selectedIds = [];
  renderCanvas(); renderSidebarAll(); renderAiDrawerMeta(); updateHistoryButtons();
  requestAnimationFrame(fitViewport);
}

registerCopilotCallbacks({ bootApp });
registerMobileUiCallbacks({
  togglePopover,
  closeAllPopovers,
  renderShapePicker,
  setTool,
  openInlineTextEditor,
  deleteSelected,
  fitViewport,
  bootApp,
});

function initUI() {
  initMotionScale();
  renderShapePicker();
  initMathModal();
  initChartModal();

  document.getElementById("connPickerGrid").innerHTML = CONNECTOR_STYLES.map((c) => `<button type="button" class="pick-tile ${APP.activeConn === c.id ? "active" : ""}" data-pick-conn="${c.id}">${c.icon}<span>${c.name}</span></button>`).join("");
  document.querySelectorAll("[data-pick-conn]").forEach((b) => b.onclick = () => {
    APP.activeConn = b.dataset.pickConn;
    document.querySelectorAll("[data-pick-conn]").forEach((x) => x.classList.toggle("active", x === b));
    closeAllPopovers();
    if (APP.mobileSheetOpen) setMobileSheetOpen(false);
    setTool("connector");
    showToast(`已选“${b.innerText.trim()}”，在画布拖拽绘制`);
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".pop-wrap")) closeAllPopovers();
    if (!e.target.closest("#ctxMenu")) closeContextMenu();
  });

  document.getElementById("btnShapeTool").onclick = (e) => { e.stopPropagation(); renderShapePicker(); togglePopover("shapeMenu", "btnShapeTool"); };
  document.getElementById("btnConnTool").onclick = (e) => { e.stopPropagation(); togglePopover("connMenu", "btnConnTool"); };
  document.getElementById("btnExportMenu").onclick = (e) => { e.stopPropagation(); togglePopover("exportMenu", "btnExportMenu"); };
  document.getElementById("btnHelpPop").onclick = (e) => { e.stopPropagation(); togglePopover("helpMenu", "btnHelpPop"); };
  document.getElementById("btnMathTool").onclick = () => { closeAllPopovers(); openMathModal(null); };
  document.getElementById("btnChartTool").onclick = () => { closeAllPopovers(); openChartModal(null); };

  document.querySelectorAll("[data-tool]").forEach((b) => b.onclick = () => { closeAllPopovers(); setTool(b.dataset.tool); });

  const fpBtn = document.getElementById("btnFormatPainter");
  fpBtn.onclick = () => { if (APP.brushMode > 0) exitFormatPainter(); else activateFormatPainter(1); };
  fpBtn.ondblclick = () => activateFormatPainter(2);

  document.getElementById("btnPickProject").onclick = async () => {
    const r = await apiPost("/api/project/pick", {});
    if (r.ok) { await bootApp(); showToast("已切换项目工程"); }
    else if (!r.cancelled) showToast(humanError(r, "切换目录失败"));
  };
  document.getElementById("figureSelect").onchange = (e) => {
    APP.figId = e.target.value;
    APP.selectedIds = [];
    renderCanvas(); renderSidebarAll(); renderAiDrawerMeta(); updateHistoryButtons();
    requestAnimationFrame(fitViewport);
  };
  document.getElementById("btnUndo").onclick = undo;
  document.getElementById("btnRedo").onclick = redo;
  document.getElementById("btnSnapToggle").onclick = () => { APP.snapEnabled = !APP.snapEnabled; renderCanvas(); showToast(APP.snapEnabled ? "红线吸附已开" : "红线吸附已关"); };

  const cmp = document.getElementById("btnCompare");
  cmp.addEventListener("pointerdown", () => { APP.compareOrig = true; renderCanvas(); });
  window.addEventListener("pointerup", () => { if (APP.compareOrig) { APP.compareOrig = false; renderCanvas(); } });
  document.getElementById("btnGray").onclick = () => { APP.grayscale = !APP.grayscale; renderCanvas(); };
  document.getElementById("btnZoomOut").onclick = () => { APP.zoom = Math.max(0.25, APP.zoom - 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomIn").onclick = () => { APP.zoom = Math.min(3.5, APP.zoom + 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomFit").onclick = fitViewport;

  document.getElementById("btnOverlapBadge").onclick = () => {
    if (!APP.overlapPairs.length) { showToast("当前没有文字或公式重叠"); return; }
    if (APP.showOverlaps) {
      runQuickLocalFix("fix_overlap");
      APP.showOverlaps = false;
    } else {
      APP.showOverlaps = true;
      renderCanvas();
      showToast(`已标红 ${APP.overlapPairs.length} 处重叠，再点一次即可自动散开`);
    }
  };

  document.querySelectorAll("[data-stab]").forEach((t) => t.onclick = () => { APP.sideTab = t.dataset.stab; renderSidebarAll(); });
  document.getElementById("btnToggleAiDrawer").onclick = () => { closeAllPopovers(); closeContextMenu(); toggleAiDrawer(); };
  document.getElementById("btnCloseAiDrawer").onclick = () => toggleAiDrawer(false);

  const aiPromptInp = document.getElementById("aiPromptInput");
  bindImeGuard(aiPromptInp);
  aiPromptInp.addEventListener("keydown", (ev) => {
    if (isImeEvent(ev, aiPromptInp)) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); runInAppAi(); }
  });

  document.getElementById("aiContextDetails").addEventListener("toggle", (ev) => {
    if (ev.target.open) refreshAiContextPreview();
  });

  // 0.1s Instant Local Deterministic AI Quick Chips
  document.querySelectorAll("[data-qaction]").forEach((b) => b.onclick = () => runQuickLocalFix(b.dataset.qaction));
  document.getElementById("btnRunInAppAi").onclick = () => runInAppAi();
  document.getElementById("btnCancelAi").onclick = () => cancelInAppAi();
  document.getElementById("btnCopyExtAi").onclick = () => {
    const req = aiPromptInp.value.trim() || "请检查并优化当前画布";
    const srv = APP.boot?.serverUrl || "http://127.0.0.1:8788";
    const cmd = `请使用本地实时画布工具连接 ${srv}（当前图 ${APP.figId}，选中元素 ${JSON.stringify(APP.selectedIds)}），先 inspect 再调用基本工具完成：${req}`;
    navigator.clipboard?.writeText(cmd).then(() => showToast("已复制指令"));
  };
  document.getElementById("btnAiRollback").onclick = async () => {
    const r = await apiPost("/api/ops", { figId: APP.figId, actor: "human", note: "回滚上次 AI 改动", ops: [{ op: "rollback" }] });
    if (r.ok) { await bootApp(); showToast("已撤回上次 AI 改动"); }
    else showToast("没有可撤回的 AI 改动");
  };

  // Export Menu Actions
  document.getElementById("miPubPng").onclick = () => { closeAllPopovers(); doExportPublication("png"); };
  document.getElementById("miPubPptx").onclick = () => { closeAllPopovers(); doExportPublication("pptx"); };
  document.getElementById("miFastSvg").onclick = () => { closeAllPopovers(); dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${getCurFig()?.name || "fig"}_edited.svg`); showToast("已保存 SVG"); };
  document.getElementById("miFastPng").onclick = () => { closeAllPopovers(); doExportFastPng(); };
  document.getElementById("miLearnReview").onclick = async () => {
    closeAllPopovers();
    await flushSyncScene(false);
    const tr = await apiGet(`/api/trace?fig=${encodeURIComponent(APP.figId)}`);
    if (!tr.ok && tr.code) { showToast(humanError(tr)); return; }
    APP.lastLessons = tr.lessons || [];
    openLearningReviewModal("10 秒习惯微复盘", null);
  };
  document.getElementById("miResetFig").onclick = () => {
    closeAllPopovers(); pushHistory();
    APP.scenes[APP.figId] = { figId: APP.figId, version: 1, paletteId: "original", canvasBgId: "pure_white", blocks: {}, addedItems: [], groups: [], aiRegions: [], geometry: {}, aiUndoCount: 0, aiHistory: [] };
    APP.selectedIds = []; commitChange(); showToast("已还原初稿");
  };

  // Learning Review Modal Buttons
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
      APP.memories = r.memories || APP.memories;
      renderAiDrawerMeta();
      closeLearningReviewModal();
      const s = r.saved || {};
      showToast(`已保存：项目 ${s.project || 0} · 个人 ${s.user_pref || 0} · Skill ${s.skill_proposal || 0}`);
    } else showToast(humanError(r));
  };

  document.getElementById("btnCopyLan").onclick = () => openPairModal();

  // Unified Esc Stack + Global WPS Shortcuts
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (isInlineEditorOpen()) { closeInlineTextEditor(false); return; }
      if (isMathModalOpen()) { closeMathModal(); return; }
      if (isChartModalOpen()) { closeChartModal(); return; }
      if (isPairModalOpen()) { closePairModal(); return; }
      if (isReviewModalOpen()) { closeLearningReviewModal(); return; }
      if (isContextMenuOpen()) { closeContextMenu(); return; }
      if (closeAllPopovers()) return;
      if (APP.brushMode > 0) { exitFormatPainter(); return; }
      if (APP.tool !== "select") { setTool("select"); return; }
      if (APP.aiDrawerOpen) { toggleAiDrawer(false); return; }
      if (APP.selectedIds.length) { APP.selectedIds = []; renderCanvas(); renderSidebarAll(); }
      return;
    }

    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const mod = e.ctrlKey || e.metaKey;
    const k = e.key.toLowerCase();
    if (mod && k === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
    if (mod && k === "y") { e.preventDefault(); redo(); return; }
    if (mod && k === "g") { e.preventDefault(); if (e.shiftKey) ungroupSelected(); else groupSelected(); return; }
    if (mod && k === "d") { e.preventDefault(); duplicateSelected(true); return; }
    if (mod && k === "c") { APP.clipboard = [...APP.selectedIds]; showToast("已复制"); return; }
    if (mod && k === "v" && APP.clipboard.length) { e.preventDefault(); APP.selectedIds = [...APP.clipboard]; duplicateSelected(true); return; }
    if (e.code === "Space") { APP.spaceDown = true; document.getElementById("canvasStage").classList.add("panning"); return; }
    if (e.key === "Delete" || e.key === "Backspace") { if (APP.selectedIds.length) { e.preventDefault(); deleteSelected(); } return; }
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key) && APP.selectedIds.length) {
      e.preventDefault();
      const step = e.shiftKey ? 5 : 1;
      const dx = e.key === "ArrowLeft" ? -step : (e.key === "ArrowRight" ? step : 0);
      const dy = e.key === "ArrowUp" ? -step : (e.key === "ArrowDown" ? step : 0);
      const fig = getCurFig();
      if (!fig) return;
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig);
        if (!it) continue;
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
    else if (k === "f") openMathModal(null);
    else if (k === "c") openChartModal(null);
    else if (k === "a") setTool("connector");
    else if (k === "m") setTool("ai_region");
  });

  window.addEventListener("keyup", (e) => {
    if (e.code === "Space") { APP.spaceDown = false; document.getElementById("canvasStage").classList.remove("panning"); }
  });
  window.addEventListener("resize", fitViewport);
  window.addEventListener("beforeunload", () => {
    disconnectLiveEvents();
    if (APP.dirtySync) {
      const fig = getCurFig();
      if (fig && navigator.sendBeacon) {
        navigator.sendBeacon("/api/scene", new Blob([JSON.stringify({ figId: fig.id, scene: getScene(fig.id), bump: true })], { type: "application/json" }));
      }
    }
  });

  initStageEvents();
  initTouchGestures();
  initMobileUI();
  connectLiveEvents();
  bootApp();
}

initUI();
