/* Authentic WPS Presentation Chrome: Document Tabs, Left Slide Thumbnails, Live Ribbon Font/Color Bar & Right Icon Rail */

import { FONT_FAMILIES } from "/js/catalogs.js";
import { openColorStudio } from "/js/color-studio.js";
import { openChartModal } from "/js/chart-modal.js";
import { openMathModal } from "/js/math-modal.js";
import { openPairModal } from "/js/mobile-ui.js";
import {
  APP, commitChange, escAttr, findItem, getBc, getCurFig, getScene, isLocked, pushHistory, showToast,
} from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";
import { alignDistributeSelected, nudgeZOrder } from "/js/wps-commands.js";

const _thumbCache = new Map();

function buildFigureThumbUrl(fig, isActive) {
  let svgStr = "";
  if (isActive && document.getElementById("mainSvg")?.querySelector("#atomsLayer")) {
    svgStr = serializeCleanSvg();
  } else {
    const cached = _thumbCache.get(fig.id);
    if (cached) return cached;
    const vb = fig.viewBox || `0 0 ${fig.width || 900} ${fig.height || 540}`;
    const body = (fig.blocks || []).map((blk) => blk.svg || "").join("");
    svgStr = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="${vb}"><defs>${fig.defs || ""}</defs><rect width="100%" height="100%" fill="#ffffff"/>${fig.passiveUnder || ""}${body}${fig.passiveOver || ""}</svg>`;
  }
  const prev = _thumbCache.get(isActive ? `__act_${fig.id}` : fig.id);
  if (prev) URL.revokeObjectURL(prev);
  const url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
  _thumbCache.set(isActive ? `__act_${fig.id}` : fig.id, url);
  return url;
}

let _onSwitchFig = () => {};
let _onSwitchRibbon = () => {};
let _onToggleAi = () => {};
let _onRenderSidebar = () => {};
let _onFitViewport = () => {};

export function registerWpsChromeCallbacks(cbs) {
  if (cbs.onSwitchFig) _onSwitchFig = cbs.onSwitchFig;
  if (cbs.onSwitchRibbon) _onSwitchRibbon = cbs.onSwitchRibbon;
  if (cbs.onToggleAi) _onToggleAi = cbs.onToggleAi;
  if (cbs.onRenderSidebar) _onRenderSidebar = cbs.onRenderSidebar;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
}

export function renderWpsDocTabs() {
  const host = document.getElementById("wpsDocTabs");
  if (!host) return;
  const figs = APP.payload?.figures || [];
  host.innerHTML = figs.map((f) => {
    const act = f.id === APP.figId;
    return `<button type="button" class="wps-doc-tab ${act ? "active" : ""}" data-doctab="${escAttr(f.id)}" role="tab" aria-selected="${act}">
      <span class="wps-p-badge" aria-hidden="true">P</span>
      <span class="wps-doc-name">${escAttr(f.name)}</span>
    </button>`;
  }).join("");
  host.querySelectorAll("[data-doctab]").forEach((b) => {
    b.onclick = () => {
      if (b.dataset.doctab !== APP.figId) _onSwitchFig(b.dataset.doctab);
    };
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

  const figs = APP.payload?.figures || [];
  const idx = Math.max(0, figs.findIndex((f) => f.id === fig.id));
  const pageStat = document.getElementById("sbPageStat");
  if (pageStat) pageStat.textContent = `图稿 ${idx + 1}/${Math.max(1, figs.length)}`;

  if (mode === "slides") {
    host.innerHTML = figs.map((f, i) => {
      const act = f.id === fig.id;
      const w = Math.round(f.width || 900);
      const h = Math.round(f.height || 524);
      const count = (f.blocks || []).length;
      const sc = getScene(f.id);
      const addedCnt = (sc.addedItems || []).length;
      const thumbBg = sc.canvasTransparent ? "#ffffff" : (sc.canvasBgHex || "#ffffff");
      const thumbUrl = buildFigureThumbUrl(f, act);
      return `<button type="button" class="wps-slide-item ${act ? "active" : ""}" data-slide-id="${escAttr(f.id)}">
        <span class="wps-slide-num">${i + 1}</span>
        <div class="wps-slide-card">
          <div class="wps-slide-thumb" style="background:${escAttr(thumbBg)}">
            <img class="wps-slide-img" src="${thumbUrl}" alt="" />
          </div>
          <div class="wps-slide-meta">
            <span class="wps-slide-name">${escAttr(f.name)}</span>
            <span class="wps-slide-dim">${w}×${h}${addedCnt ? ` · +${addedCnt}` : ` · ${count}项`}</span>
          </div>
        </div>
      </button>`;
    }).join("");
    host.querySelectorAll("[data-slide-id]").forEach((b) => {
      b.onclick = () => {
        if (b.dataset.slideId !== APP.figId) _onSwitchFig(b.dataset.slideId);
      };
    });
    return;
  }

  // Outline mode: show text headings & added elements of current figure
  const sc = getScene(fig.id);
  const texts = [
    ...(fig.blocks || []).filter((x) => x.kind === "text").slice(0, 40),
    ...(sc.addedItems || []).filter((x) => x.kind === "text" || x.addType === "formula" || x.addType === "chart"),
  ];
  host.innerHTML = texts.length
    ? `<div class="wps-outline-list">${texts.map((it) => {
      const sel = APP.selectedIds.includes(it.id);
      const txt = it.isAdded ? (it.text || it.label || it.id) : (sc.blocks?.[it.id]?.textEdit ?? it.text ?? it.label ?? it.id);
      const tag = it.addType === "formula" ? "式" : (it.addType === "chart" ? "图" : "文");
      return `<button type="button" class="wps-outline-row ${sel ? "active" : ""}" data-ol-id="${escAttr(it.id)}">
        <span class="wps-ol-tag">${tag}</span>
        <span class="wps-ol-txt">${escAttr(String(txt).slice(0, 36))}</span>
      </button>`;
    }).join("")}</div>`
    : `<div class="wps-empty-hint">当前图稿暂无大纲条目</div>`;
  host.querySelectorAll("[data-ol-id]").forEach((b) => {
    b.onclick = () => {
      APP.selectedIds = [b.dataset.olId];
      commitChange(false);
    };
  });
}

function getSelectedTextOrShape() {
  const fig = getCurFig();
  if (!fig || APP.selectedIds.length !== 1) return null;
  const it = findItem(APP.selectedIds[0], fig);
  if (!it || isLocked(it.id, fig)) return null;
  return { fig, it, bc: (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, it.id) : null };
}

export function syncRibbonFormatBar() {
  const ffSel = document.getElementById("ribFontFamily");
  const fsSel = document.getElementById("ribFontSize");
  const boldBtn = document.getElementById("ribBold");
  const italBtn = document.getElementById("ribItalic");
  const underBtn = document.getElementById("ribUnderline");
  const haloBtn = document.getElementById("ribHalo");
  const txtBar = document.getElementById("ribTextColorBar");
  const fillBar = document.getElementById("ribFillColorBar");
  const strokeBar = document.getElementById("ribStrokeColorBar");
  if (!ffSel || !fsSel) return;

  const ctx = getSelectedTextOrShape();
  const defaultFontId = FONT_FAMILIES[0]?.id || "";
  let curFont = defaultFontId, curSize = 14, isB = false, isI = false, isU = false, isHalo = false, curAlign = "middle";
  let txtHex = "#1E293B", fillHex = "#EFF6FF", strokeHex = "#D64522";

  if (ctx) {
    const { it, bc } = ctx;
    if (it.kind === "text") {
      curFont = (it.isAdded ? it.fontFamily : bc.fontFamily) || defaultFontId;
      curSize = Math.round(it.isAdded ? (it.fontSize || 14) : ((it.fontSize || 14) + (bc.fontDelta || 0)));
      isB = Boolean(it.isAdded ? it.bold : (bc.boldToggle ?? it.bold));
      isI = Boolean(it.isAdded ? it.italic : bc.italicToggle);
      isU = Boolean(it.isAdded ? it.underline : bc.underlineToggle);
      isHalo = Boolean(it.isAdded ? it.whiteHalo : bc.whiteHalo);
      curAlign = (it.isAdded ? it.textAlign : bc.textAlign) || "middle";
      txtHex = (it.isAdded ? it.colorHex : bc.colorHex) || "#1E293B";
      fillHex = (it.isAdded ? it.boxFill : bc.boxFill) || "#FFFFFF";
      strokeHex = (it.isAdded ? it.boxStroke : bc.boxStroke) || "#CBD5E1";
    } else if (it.isAdded && it.addType === "shape") {
      fillHex = it.fillMode === "none" ? "transparent" : (it.fillHex || "#EFF6FF");
      strokeHex = it.strokeMode === "none" ? "transparent" : (it.strokeHex || "#D64522");
      txtHex = it.textColor || "#1E293B";
      curSize = Math.round(it.fontSize || 12);
    } else if (bc) {
      fillHex = bc.colorHex || "#EFF6FF";
      strokeHex = bc.strokeHex || bc.colorHex || "#475569";
    }
  }

  ffSel.value = FONT_FAMILIES.some((f) => f.id === curFont) ? curFont : defaultFontId;
  const sizes = [9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 28, 32, 36];
  const nearest = sizes.reduce((a, b) => (Math.abs(b - curSize) < Math.abs(a - curSize) ? b : a), 14);
  fsSel.value = String(nearest);
  boldBtn?.classList.toggle("active", isB);
  italBtn?.classList.toggle("active", isI);
  underBtn?.classList.toggle("active", isU);
  haloBtn?.classList.toggle("active", isHalo);
  document.querySelectorAll("[data-rib-align]").forEach((b) => b.classList.toggle("active", Boolean(ctx && ctx.it.kind === "text" && b.dataset.ribAlign === curAlign)));
  if (txtBar) txtBar.style.background = txtHex;
  if (fillBar) fillBar.style.background = fillHex === "transparent" ? "#e2e8f0" : fillHex;
  if (strokeBar) strokeBar.style.background = strokeHex === "transparent" ? "#e2e8f0" : strokeHex;
}

export function setLeftPaneVisible(vis) {
  APP.leftPaneOpen = vis;
  document.getElementById("workspaceGrid")?.classList.toggle("hide-left", !vis);
  document.getElementById("btnToggleLeftPane")?.classList.toggle("active", vis);
  document.getElementById("btnSbLeftPane")?.classList.toggle("active", vis);
  requestAnimationFrame(_onFitViewport);
}

export function setRightPaneVisible(vis) {
  APP.rightPaneOpen = vis;
  document.getElementById("workspaceGrid")?.classList.toggle("hide-right", !vis);
  document.getElementById("btnToggleRightPane")?.classList.toggle("active", vis);
  document.getElementById("btnSbRightPane")?.classList.toggle("active", vis);
  syncRightRailActive();
  requestAnimationFrame(_onFitViewport);
}

export function syncRightRailActive() {
  const open = APP.rightPaneOpen !== false;
  document.querySelectorAll("[data-rail]").forEach((b) => {
    const id = b.dataset.rail;
    const act = (id === "props" && open && APP.sideTab === "props")
      || (id === "layers" && open && APP.sideTab === "layers")
      || (id === "ai" && APP.aiDrawerOpen);
    b.classList.toggle("active", act);
  });
}

export function initWpsChrome() {
  APP.leftNavMode = "slides";
  APP.leftPaneOpen = true;
  APP.rightPaneOpen = true;

  // Populate live Ribbon Font Family & Size selects
  const ffSel = document.getElementById("ribFontFamily");
  if (ffSel) {
    ffSel.innerHTML = FONT_FAMILIES.map((f) => `<option value="${escAttr(f.id)}">${escAttr(f.name.split("（")[0])}</option>`).join("");
    ffSel.value = FONT_FAMILIES[0]?.id || "";
    ffSel.onchange = () => {
      const ctx = getSelectedTextOrShape();
      if (!ctx || ctx.it.kind !== "text") { showToast("请先选中一个文字元件"); return; }
      pushHistory();
      if (ctx.it.isAdded) ctx.it.fontFamily = ffSel.value;
      else ctx.bc.fontFamily = ffSel.value;
      commitChange();
    };
  }
  const fsSel = document.getElementById("ribFontSize");
  if (fsSel) {
    fsSel.onchange = () => {
      const ctx = getSelectedTextOrShape();
      if (!ctx) { showToast("请先选中文字或带字形状"); return; }
      const v = Number(fsSel.value) || 14;
      pushHistory();
      if (ctx.it.isAdded) ctx.it.fontSize = v;
      else ctx.bc.fontDelta = v - (ctx.it.fontSize || 14);
      commitChange();
    };
  }

  const bumpSize = (delta) => {
    const ctx = getSelectedTextOrShape();
    if (!ctx) { showToast("请先选中文字元件"); return; }
    pushHistory();
    if (ctx.it.isAdded) ctx.it.fontSize = Math.max(8, Math.min(48, (ctx.it.fontSize || 14) + delta));
    else ctx.bc.fontDelta = Math.max(-8, Math.min(24, (ctx.bc.fontDelta || 0) + delta));
    commitChange();
  };
  document.getElementById("ribFontInc")?.addEventListener("click", () => bumpSize(1));
  document.getElementById("ribFontDec")?.addEventListener("click", () => bumpSize(-1));

  const toggleFlag = (addedKey, bcKey) => {
    const ctx = getSelectedTextOrShape();
    if (!ctx || ctx.it.kind !== "text") { showToast("请先选中一个文字元件"); return; }
    pushHistory();
    if (ctx.it.isAdded) ctx.it[addedKey] = !ctx.it[addedKey];
    else ctx.bc[bcKey] = !ctx.bc[bcKey];
    commitChange();
  };
  document.getElementById("ribBold")?.addEventListener("click", () => toggleFlag("bold", "boldToggle"));
  document.getElementById("ribItalic")?.addEventListener("click", () => toggleFlag("italic", "italicToggle"));
  document.getElementById("ribUnderline")?.addEventListener("click", () => toggleFlag("underline", "underlineToggle"));
  document.getElementById("ribHalo")?.addEventListener("click", () => toggleFlag("whiteHalo", "whiteHalo"));

  document.querySelectorAll("[data-rib-align]").forEach((b) => {
    b.onclick = () => {
      const ctx = getSelectedTextOrShape();
      if (!ctx || ctx.it.kind !== "text") {
        if (APP.selectedIds.length > 1) alignDistributeSelected({ start: "left", middle: "hcenter", end: "right" }[b.dataset.ribAlign]);
        else showToast("请先选中文字或框选多个元件");
        return;
      }
      pushHistory();
      if (ctx.it.isAdded) ctx.it.textAlign = b.dataset.ribAlign;
      else ctx.bc.textAlign = b.dataset.ribAlign;
      commitChange();
    };
  });

  // Live Ribbon Text / Fill / Stroke Color Studio buttons
  document.getElementById("ribTextColorBtn")?.addEventListener("click", (e) => {
    const ctx = getSelectedTextOrShape();
    if (!ctx) { showToast("请先选中文字或带字形状"); return; }
    const cur = ctx.it.kind === "text" ? ((ctx.it.isAdded ? ctx.it.colorHex : ctx.bc.colorHex) || "#1E293B") : (ctx.it.textColor || "#1E293B");
    openColorStudio(e.currentTarget, {
      title: "文字颜色", hex: cur, allowNone: true,
      onApply: (hex) => {
        pushHistory();
        if (ctx.it.kind === "text") { if (ctx.it.isAdded) ctx.it.colorHex = hex; else ctx.bc.colorHex = hex; }
        else if (ctx.it.isAdded) ctx.it.textColor = hex;
        commitChange();
      },
    });
  });

  document.getElementById("ribFillBtn")?.addEventListener("click", (e) => {
    const ctx = getSelectedTextOrShape();
    if (!ctx) { showToast("请先选中图形、底框或文本框"); return; }
    const cur = ctx.it.isAdded ? (ctx.it.fillHex || ctx.it.boxFill || "#EFF6FF") : (ctx.bc?.boxFill || ctx.bc?.colorHex || "#EFF6FF");
    openColorStudio(e.currentTarget, {
      title: "形状填充颜色", hex: cur, allowNone: true,
      onApply: (hex) => {
        pushHistory();
        if (ctx.it.isAdded && ctx.it.addType === "shape") {
          ctx.it.fillMode = hex ? "solid" : "none";
          if (hex) ctx.it.fillHex = hex;
        } else if (ctx.it.kind === "text") {
          if (ctx.it.isAdded) ctx.it.boxFill = hex || "";
          else ctx.bc.boxFill = hex || "";
        } else if (ctx.bc) {
          ctx.bc.colorHex = hex;
        }
        commitChange();
      },
    });
  });

  document.getElementById("ribStrokeBtn")?.addEventListener("click", (e) => {
    const ctx = getSelectedTextOrShape();
    if (!ctx) { showToast("请先选中图形、连线或文本框"); return; }
    const cur = ctx.it.isAdded ? (ctx.it.strokeHex || ctx.it.boxStroke || ctx.it.colorHex || "#D64522") : (ctx.bc?.boxStroke || ctx.bc?.strokeHex || "#D64522");
    openColorStudio(e.currentTarget, {
      title: "形状轮廓与线条色", hex: cur, allowNone: true,
      onApply: (hex) => {
        pushHistory();
        if (ctx.it.isAdded && ctx.it.addType === "shape") {
          ctx.it.strokeMode = hex ? "solid" : "none";
          if (hex) ctx.it.strokeHex = hex;
        } else if (ctx.it.isAdded && ctx.it.addType === "connector") {
          ctx.it.colorHex = hex || "#334155";
        } else if (ctx.it.kind === "text") {
          if (ctx.it.isAdded) ctx.it.boxStroke = hex || "";
          else ctx.bc.boxStroke = hex || "";
        } else if (ctx.bc) {
          ctx.bc.strokeHex = hex;
        }
        commitChange();
      },
    });
  });

  document.getElementById("btnRibFront")?.addEventListener("click", () => {
    if (!APP.selectedIds.length) { showToast("请先选中元件"); return; }
    nudgeZOrder("front");
  });

  // Left Nav Tabs (图稿 / 大纲) + Collapse Toggles
  document.querySelectorAll("[data-lnav]").forEach((b) => {
    b.onclick = () => { APP.leftNavMode = b.dataset.lnav; renderLeftSlidePane(); };
  });
  document.getElementById("btnToggleLeftPane")?.addEventListener("click", () => setLeftPaneVisible(!APP.leftPaneOpen));
  document.getElementById("btnSbLeftPane")?.addEventListener("click", () => setLeftPaneVisible(!APP.leftPaneOpen));
  document.getElementById("btnToggleRightPane")?.addEventListener("click", () => setRightPaneVisible(!APP.rightPaneOpen));
  document.getElementById("btnSbRightPane")?.addEventListener("click", () => setRightPaneVisible(!APP.rightPaneOpen));
  document.getElementById("btnCollapseRightPane")?.addEventListener("click", () => setRightPaneVisible(false));

  // Far-Right 38px WPS Quick Tool Dock Rail
  document.querySelectorAll("[data-rail]").forEach((b) => {
    b.onclick = (e) => {
      const act = b.dataset.rail;
      if (act === "props") {
        if (APP.rightPaneOpen && APP.sideTab === "props") setRightPaneVisible(false);
        else { APP.sideTab = "props"; setRightPaneVisible(true); _onRenderSidebar(); }
      } else if (act === "layers") {
        if (APP.rightPaneOpen && APP.sideTab === "layers") setRightPaneVisible(false);
        else { APP.sideTab = "layers"; setRightPaneVisible(true); _onRenderSidebar(); }
      } else if (act === "chart") { openChartModal(null); }
      else if (act === "math") { openMathModal(null); }
      else if (act === "design") {
        _onSwitchRibbon("design");
        APP.selectedIds = []; APP.sideTab = "props"; setRightPaneVisible(true); _onRenderSidebar();
      } else if (act === "ai") { _onToggleAi(); }
      else if (act === "pair") { openPairModal(); }
      else if (act === "help") {
        e.stopPropagation();
        document.getElementById("btnHelpPop")?.click();
      }
      syncRightRailActive();
    };
  });
}
