/* SciFigureStudio v4.0 Bootstrap: Direction A Floating-Dock Studio, Crafted Sub-Windows, Split AI & Same-Type Swap */

import {
  cancelInAppAi, clearCurrentLocalAiSession, closeLearningReviewModal, connectLiveEvents,
  createNewLocalAiSession, disconnectLiveEvents, dlBlob, doExportFastPng, doExportPublication,
  isReviewModalOpen, openAiChatWithPrompt, openLearningReviewModal, refreshAiContextPreview,
  registerCopilotCallbacks, renderAiDrawerMeta, runInAppAi, runQuickLocalFix, setAiBusyUi,
  toggleAiChatWide, toggleAiDrawer,
} from "/js/ai-copilot.js";
import { applyAiConfigSnapshot, fetchAiConfig, initAiConfigUi } from "/js/ai-config-ui.js";
import { initAiRefSearch } from "/js/ai-ref-search.js";
import { cropSelectionToAiRef, searchSimilarForSelection } from "/js/ai-region-tools.js";
import { CONNECTOR_STYLES, SHAPES_CATALOG } from "/js/catalogs.js";
import { closeChartModal, initChartModal, insertAutoSubfigBadge, isChartModalOpen, openChartModal } from "/js/chart-modal.js";
import { closeQuickDropdown, initQuickDropdowns, isQuickDropOpen } from "/js/color-dropdown.js";
import { closeColorStudio, initColorStudio, isColorStudioOpen, pickColorWithEyedropper } from "/js/color-studio.js";
import { closeContextMenu, isContextMenuOpen, registerContextMenuCallbacks, updateFloatBar } from "/js/context-menu.js";
import { closeIconModal, ensureIconPacksLoaded, initIconStudio, isIconModalOpen, openIconStudio, registerIconStudioCallbacks } from "/js/icon-library.js";
import { registerSwapCallbacks } from "/js/inspector-swap.js";
import { registerInspectorCallbacks, renderSidebar } from "/js/inspector.js";
import {
  applyCanvasTransform, bindElementEvents, cancelActiveMoveDrag, clientToSvg,
  closeInlineTextEditor, fitViewport, initStageEvents, isInlineEditorOpen,
  openInlineTextEditor, registerInteractionCallbacks, startConnectorHandleDrag, startCornerResize,
} from "/js/interactions.js";
import { closeMathModal, initMathModal, isMathModalOpen, openMathModal } from "/js/math-modal.js";
import {
  closePairModal, initMobileUI, isPairModalOpen, openPairModal,
  registerMobileUiCallbacks, setMobileSheetOpen, updateMobilePairBanner, updateMobileSelectionBar,
} from "/js/mobile-ui.js";
import { FULL_SHAPE_SECTIONS, SMARTART_PRESETS, insertSmartArt } from "/js/shapes-extended.js";
import {
  APP, apiGet, apiPost, bindImeGuard, commitChange, escAttr, findItem, flushSyncScene,
  getBc, getCurFig, getScene, humanError, initMotionScale, isImeEvent, isLatestSeq,
  isLocked, nextSeq, pushHistory, redo, registerHooks, showToast, undo, updateHistoryButtons,
} from "/js/state.js";
import { registerRenderCallbacks, renderCanvas, serializeCleanSvg } from "/js/svg-render.js";
import { closeTemplateModal, initTemplateStudio, isTemplateModalOpen, openTemplateStudio, registerTemplateStudioCallbacks } from "/js/template-studio.js";
import { TEXTBOX_PRESETS, WORDART_PRESETS, insertTextboxPreset, insertWordArtPreset, renderWordArtSwatchSvg } from "/js/textbox-wordart.js";
import { initTouchGestures, registerTouchCallbacks } from "/js/touch-gestures.js";
import { closeCustomDropdowns, isCustomDropdownOpen, mountCustomDropdown } from "/js/ui-dropdown.js";
import {
  activateFormatPainter, alignDistributeSelected, deleteSelected,
  duplicateSelected, exitFormatPainter, groupSelected, setTool, ungroupSelected,
} from "/js/wps-commands.js";
import {
  closeSettingsModal, initWpsChrome, isSettingsModalOpen, registerWpsChromeCallbacks,
  renderLeftSlidePane, renderWpsDocTabs,
} from "/js/wps-ribbon.js";

let _mobFigDrop = null;
let _shapeCatFilter = "all";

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
}

function switchFigureById(figId) {
  APP.figId = figId;
  APP.selectedIds = [];
  renderCanvas();
  renderSidebarAll();
  renderAiDrawerMeta();
  fetchAiConfig({ figId });
  updateHistoryButtons();
  requestAnimationFrame(fitViewport);
}

async function createBlankFigure(name = "新建科研画布", width = 900, height = 540) {
  const res = await apiPost("/api/figures/new", { name, width, height });
  if (!res.ok || !res.figure) { showToast(humanError(res, "新建画布失败")); return null; }
  APP.payload.figures = [...(APP.payload.figures || []), res.figure];
  APP.scenes[res.figure.id] = res.scene || getScene(res.figure.id);
  switchFigureById(res.figure.id);
  return res.figure;
}

registerHooks({ renderCanvas, renderSidebar: renderSidebarAll, renderAiDrawerMeta });
registerRenderCallbacks({ bindElementEvents, startCornerResize, startConnectorHandleDrag, applyCanvasTransform, updateFloatBar });
registerInteractionCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer });
registerInspectorCallbacks({ toggleAiDrawer });
registerSwapCallbacks({ onAskAiSwap: openAiChatWithPrompt });
registerIconStudioCallbacks({ onAiGenIcon: openAiChatWithPrompt });
registerTemplateStudioCallbacks({ onAiGenTpl: openAiChatWithPrompt, onCreateBlankFig: createBlankFigure });
registerContextMenuCallbacks({ renderSidebar: renderSidebarAll, toggleAiDrawer, openInlineTextEditor });
registerTouchCallbacks({ clientToSvg, applyCanvasTransform, openInlineTextEditor, cancelMoveDrag: cancelActiveMoveDrag });
registerWpsChromeCallbacks({ onSwitchFig: switchFigureById, onFitViewport: fitViewport, onCreateBlankFig: () => createBlankFigure() });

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

function getShapeCellIcon(item) {
  if (item.icon) return item.icon;
  const found = SHAPES_CATALOG.find((x) => x.id === item.id);
  if (found?.icon) return found.icon.replace(/#2563eb/gi, "#334155").replace(/#eff6ff|#dbeafe|#bfdbfe|#93c5fd/gi, "#f1f5f9");
  return `<svg viewBox="0 0 32 22"><rect x="5" y="4" width="22" height="14" rx="2" fill="#f1f5f9" stroke="#334155" stroke-width="1.3"/></svg>`;
}

function renderShapePicker() {
  const host = document.getElementById("shapeGalleryHost");
  const saHost = document.getElementById("smartArtHost");
  const pillsHost = document.getElementById("shapeCatPills");
  if (!host) return;

  if (pillsHost) {
    const cats = [{ id: "all", name: "全部" }, ...FULL_SHAPE_SECTIONS.map((s) => ({ id: s.name, name: s.name }))];
    pillsHost.innerHTML = cats.map((c) => `<button type="button" class="ic-tab ${_shapeCatFilter === c.id ? "active" : ""}" data-shcat="${escAttr(c.id)}">${escAttr(c.name)}</button>`).join("");
    pillsHost.querySelectorAll("[data-shcat]").forEach((b) => {
      b.onclick = (ev) => { ev.stopPropagation(); _shapeCatFilter = b.dataset.shcat; renderShapePicker(); };
    });
  }

  const q = (document.getElementById("shapeSearchInp")?.value || "").trim().toLowerCase();
  const visibleSections = FULL_SHAPE_SECTIONS.map((sec) => {
    if (_shapeCatFilter !== "all" && sec.name !== _shapeCatFilter) return null;
    const items = q ? sec.items.filter((it) => (it.name + " " + it.id + " " + sec.name).toLowerCase().includes(q)) : sec.items;
    return items.length ? { ...sec, items } : null;
  }).filter(Boolean);

  host.innerHTML = visibleSections.length
    ? visibleSections.map((sec) => `
      <div class="sh-sec">
        <div class="sh-sec-title">${escAttr(sec.name)}（${sec.items.length}）</div>
        <div class="sh-dense-grid">
          ${sec.items.map((it) => `<button type="button" class="sh-cell ${sec.kind === "shape" && APP.activeShape === it.id ? "active" : ""}" data-shkind="${sec.kind}" data-shid="${escAttr(it.id)}" aria-label="${escAttr(it.name)}">
            ${getShapeCellIcon(it)}
            <span class="sh-cell-lbl">${escAttr(it.name)}</span>
          </button>`).join("")}
        </div>
      </div>`).join("")
    : `<div class="sec-sub" style="padding:18px;text-align:center;">未找到匹配形状，换个关键词试试</div>`;

  host.querySelectorAll(".sh-cell").forEach((b) => {
    b.onclick = () => {
      const kind = b.dataset.shkind, id = b.dataset.shid;
      const lbl = b.getAttribute("aria-label") || "形状";
      closeAllPopovers();
      if (APP.mobileSheetOpen) setMobileSheetOpen(false);
      if (kind === "connector") {
        const sec = FULL_SHAPE_SECTIONS[0];
        const cObj = sec.items.find((x) => x.id === id) || {};
        const baseConn = cObj.conn || "straight";
        APP.activeConn = baseConn;
        APP.activeConnCfg = {
          conn: baseConn === "bi_arrow" || baseConn === "dashed_arrow" ? "straight" : baseConn,
          startM: cObj.startM || (baseConn === "bi_arrow" ? "arrow" : "none"),
          endM: cObj.endM ?? "arrow",
          dash: cObj.dash || (baseConn === "dashed_arrow" ? "6,4" : "none"),
          name: cObj.name || lbl,
        };
        setTool("connector");
        showToast(`已选“${APP.activeConnCfg.name}”，在画布拖拽绘制`);
      } else {
        APP.activeShape = id;
        setTool("shape");
        showToast(`已选“${lbl}”，点击或拖拽画布绘制`);
      }
    };
  });

  if (saHost) {
    const saItems = q ? SMARTART_PRESETS.filter((p) => (p.name + " 智能图形 结构").toLowerCase().includes(q)) : SMARTART_PRESETS;
    saHost.classList.toggle("is-hidden", !saItems.length);
    saHost.innerHTML = `<div class="sa-hd">智能图形（一键生成可拆改结构）</div>
      <div class="sa-grid">${saItems.map((p) => `<button type="button" class="sa-btn" data-sa="${p.id}">${p.icon}<span>${p.name}</span></button>`).join("")}</div>`;
    saHost.querySelectorAll("[data-sa]").forEach((b) => {
      b.onclick = () => { closeAllPopovers(); insertSmartArt(b.dataset.sa); };
    });
  }
  const shapeMenuEl = document.getElementById("shapeMenu");
  const shapeBtnEl = document.getElementById("btnShapeTool");
  if (shapeMenuEl?.classList.contains("open") && shapeBtnEl) {
    requestAnimationFrame(() => positionPopover(shapeMenuEl, shapeBtnEl, true));
  }
}

function renderTextboxDropdown() {
  const tbHost = document.getElementById("textboxPresetGrid");
  const waHost = document.getElementById("wordArtPresetGrid");
  if (tbHost) {
    tbHost.innerHTML = TEXTBOX_PRESETS.map((p) => `<button type="button" class="tb-preset-card" data-ins-tb="${p.id}"><strong>${escAttr(p.name)}</strong><span>${escAttr(p.desc)}</span></button>`).join("");
    tbHost.querySelectorAll("[data-ins-tb]").forEach((b) => {
      b.onclick = () => { closeAllPopovers(); insertTextboxPreset(b.dataset.insTb); };
    });
  }
  if (waHost) {
    waHost.innerHTML = WORDART_PRESETS.map((w) => `<button type="button" class="wa-card" data-ins-wa="${w.id}">
      ${renderWordArtSwatchSvg(w, "drop")}
      <span class="wa-lbl">${escAttr(w.name)}</span>
    </button>`).join("");
    waHost.querySelectorAll("[data-ins-wa]").forEach((b) => {
      b.onclick = () => { closeAllPopovers(); insertWordArtPreset(b.dataset.insWa); };
    });
  }
}

async function bootApp() {
  const seq = nextSeq("boot");
  const [data] = await Promise.all([apiGet("/api/bootstrap"), ensureIconPacksLoaded()]);
  if (!isLatestSeq("boot", seq)) return;
  if (!data.ok) { showToast(humanError(data, "初始化失败")); return; }
  APP.boot = data;
  APP.payload = data.payload;
  APP.scenes = data.scenes || {};
  APP.memories = data.memories || APP.memories;
  if (data.aiConfig) applyAiConfigSnapshot(data.aiConfig);
  setAiBusyUi(Boolean(data.aiRunning));

  const projName = (data.projectDir || "").split(/[\\/]/).filter(Boolean).pop() || "工程";
  const projLbl = document.getElementById("projNameLabel");
  if (projLbl) projLbl.textContent = projName.slice(0, 12);
  updateMobilePairBanner();

  const figs = APP.payload.figures || [];
  const urlFig = new URLSearchParams(window.location.search).get("fig");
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
  requestAnimationFrame(fitViewport);
}

registerCopilotCallbacks({
  bootApp,
  onFitViewport: fitViewport,
  onCropRegion: () => cropSelectionToAiRef({ openDrawer: true, focusPrompt: true }),
  onSearchSimilar: () => searchSimilarForSelection(),
});
registerMobileUiCallbacks({
  togglePopover, closeAllPopovers, renderShapePicker, setTool,
  openInlineTextEditor, deleteSelected, fitViewport, bootApp,
});

function initUI() {
  initMotionScale(); initWpsChrome(); initQuickDropdowns();
  renderShapePicker(); renderTextboxDropdown();
  initIconStudio(); initTemplateStudio(); initMathModal(); initChartModal();
  initColorStudio(); initAiConfigUi(); initAiRefSearch();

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
  document.querySelectorAll("[data-tool]").forEach((b) => b.onclick = () => { closeAllPopovers(); setTool(b.dataset.tool); });

  const fpBtn = document.getElementById("btnFormatPainter");
  fpBtn.onclick = () => { if (APP.brushMode > 0) exitFormatPainter(); else activateFormatPainter(1); };
  fpBtn.ondblclick = () => activateFormatPainter(2);

  document.getElementById("btnPickProject").onclick = async () => {
    const r = await apiPost("/api/project/pick", {});
    if (r.ok) { await bootApp(); showToast("已切换项目工程"); }
    else if (!r.cancelled) showToast(humanError(r, "切换目录失败"));
  };
  document.getElementById("btnQuickSvg")?.addEventListener("click", () => {
    dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${getCurFig()?.name || "fig"}_edited.svg`);
    showToast("已保存 SVG");
  });
  document.getElementById("btnUndo").onclick = undo;
  document.getElementById("btnRedo").onclick = redo;

  const cmp = document.getElementById("btnCompare");
  cmp?.addEventListener("pointerdown", () => { APP.compareOrig = true; renderCanvas(); });
  window.addEventListener("pointerup", () => { if (APP.compareOrig) { APP.compareOrig = false; renderCanvas(); } });

  document.getElementById("btnZoomOut").onclick = () => { APP.zoom = Math.max(0.25, APP.zoom - 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomIn").onclick = () => { APP.zoom = Math.min(3.5, APP.zoom + 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("zoomVal").onclick = () => { APP.zoom = 1.0; APP.panX = 0; APP.panY = 0; applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomFit").onclick = fitViewport;
  document.getElementById("btnMobileFit").onclick = fitViewport;

  document.getElementById("btnOverlapBadge").onclick = () => {
    if (!APP.overlapPairs.length) { showToast("当前没有文字或公式重叠"); return; }
    if (APP.showOverlaps) { runQuickLocalFix("fix_overlap"); APP.showOverlaps = false; }
    else { APP.showOverlaps = true; renderCanvas(); showToast(`已标红 ${APP.overlapPairs.length} 处重叠，再点一次自动散开`); }
  };

  document.querySelectorAll("[data-stab]").forEach((t) => t.onclick = () => { APP.sideTab = t.dataset.stab; renderSidebarAll(); });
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

  document.getElementById("miPubPng").onclick = () => { closeAllPopovers(); doExportPublication("png"); };
  document.getElementById("miPubPptx").onclick = () => { closeAllPopovers(); doExportPublication("pptx"); };
  document.getElementById("miFastSvg").onclick = () => { closeAllPopovers(); dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${getCurFig()?.name || "fig"}_edited.svg`); showToast("已保存 SVG"); };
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

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (isInlineEditorOpen()) { closeInlineTextEditor(false); return; }
      if (isCustomDropdownOpen()) { closeCustomDropdowns(); return; }
      if (isQuickDropOpen()) { closeQuickDropdown(); return; }
      if (isColorStudioOpen()) { closeColorStudio(); return; }
      if (isIconModalOpen()) { closeIconModal(); return; }
      if (isTemplateModalOpen()) { closeTemplateModal(); return; }
      if (isSettingsModalOpen()) { closeSettingsModal(); return; }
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
  window.addEventListener("resize", () => { closeAllPopovers(); fitViewport(); });
  window.addEventListener("sfs:fit-viewport", fitViewport);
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
