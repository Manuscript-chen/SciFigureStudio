/* Clean Own-Brand Studio Chrome: Doc Tabs, Left Slides & Layers Pane, Live Ribbon Formatting, Effects & Settings */

import { FONT_FAMILIES } from "/js/catalogs.js";
import { openEffectsDrop, openQuickColorDrop } from "/js/color-dropdown.js";
import { renderLayersTab } from "/js/inspector-layers.js";
import {
  APP, commitChange, escAttr, findItem, getBc, getCurFig, getScene, isLocked, pushHistory, showToast,
} from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";
import { alignDistributeSelected, nudgeZOrder } from "/js/wps-commands.js";

const _thumbCache = new Map();
let _onSwitchFig = () => {};
let _onFitViewport = () => {};
let _onCreateBlankFig = () => {};

export function registerWpsChromeCallbacks(cbs) {
  if (cbs.onSwitchFig) _onSwitchFig = cbs.onSwitchFig;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
  if (cbs.onCreateBlankFig) _onCreateBlankFig = cbs.onCreateBlankFig;
}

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
  const prev = _thumbCache.get(fig.id);
  if (prev) setTimeout(() => URL.revokeObjectURL(prev), 3000);
  const url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
  _thumbCache.set(fig.id, url);
  return url;
}

export function renderWpsDocTabs() {
  const host = document.getElementById("wpsDocTabs");
  if (!host) return;
  const figs = APP.payload?.figures || [];
  host.innerHTML = figs.map((f) => {
    const act = f.id === APP.figId;
    return `<button type="button" class="doc-tab ${act ? "active" : ""}" data-doctab="${escAttr(f.id)}" role="tab" aria-selected="${act}">
      <span class="doc-dot" aria-hidden="true"></span>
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

  const figs = APP.payload?.figures || [];
  const idx = Math.max(0, figs.findIndex((f) => f.id === fig.id));
  const pageStat = document.getElementById("sbPageStat");
  if (pageStat) pageStat.textContent = `图稿 ${idx + 1}/${Math.max(1, figs.length)}`;

  if (mode === "layers") {
    renderLayersTab(host, fig, renderLeftSlidePane);
    return;
  }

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

function getSelCtx() {
  const fig = getCurFig();
  if (!fig || APP.selectedIds.length !== 1) return null;
  const it = findItem(APP.selectedIds[0], fig);
  if (!it || isLocked(it.id, fig)) return null;
  return { fig, it, bc: (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, it.id) : null };
}

export function syncRibbonFormatBar() {
  const ffSel = document.getElementById("ribFontFamily");
  const fsSel = document.getElementById("ribFontSize");
  if (!ffSel || !fsSel) return;

  const ctx = getSelCtx();
  const defFont = FONT_FAMILIES[0]?.id || "";
  let curFont = defFont, curSize = 14, isB = false, isI = false, isU = false, isS = false, isVert = false, curAlign = "middle";
  let txtHex = "#111318", fillHex = "#F4F5F7", strokeHex = "#334155";

  if (ctx) {
    const { it, bc } = ctx;
    if (it.kind === "text") {
      curFont = (it.isAdded ? it.fontFamily : bc.fontFamily) || defFont;
      curSize = Math.round(it.isAdded ? (it.fontSize || 14) : ((it.fontSize || 14) + (bc.fontDelta || 0)));
      isB = Boolean(it.isAdded ? it.bold : (bc.boldToggle ?? it.bold));
      isI = Boolean(it.isAdded ? it.italic : bc.italicToggle);
      isU = Boolean(it.isAdded ? it.underline : bc.underlineToggle);
      isS = Boolean(it.isAdded && it.strike);
      isVert = Boolean(it.isAdded && it.vertical);
      curAlign = (it.isAdded ? it.textAlign : bc.textAlign) || "middle";
      txtHex = (it.isAdded ? it.colorHex : bc.colorHex) || "#0F172A";
      fillHex = (it.isAdded ? it.boxFill : bc.boxFill) || "#FFFFFF";
      strokeHex = (it.isAdded ? it.boxStroke : bc.boxStroke) || "#94A3B8";
    } else if (it.isAdded && it.addType === "shape") {
      fillHex = it.fillMode === "none" ? "transparent" : (it.fillHex || "#EEF4FF");
      strokeHex = it.strokeMode === "none" ? "transparent" : (it.strokeHex || "#1E56C5");
      txtHex = it.textColor || "#0F172A";
      curSize = Math.round(it.fontSize || 12);
    } else if (bc) {
      fillHex = bc.colorHex || "#EEF4FF";
      strokeHex = bc.strokeHex || bc.colorHex || "#475569";
    }
  }

  ffSel.value = FONT_FAMILIES.some((f) => f.id === curFont) ? curFont : defFont;
  const sizes = [9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 28, 32, 36];
  fsSel.value = String(sizes.reduce((a, b) => (Math.abs(b - curSize) < Math.abs(a - curSize) ? b : a), 14));
  document.getElementById("ribBold")?.classList.toggle("active", isB);
  document.getElementById("ribItalic")?.classList.toggle("active", isI);
  document.getElementById("ribUnderline")?.classList.toggle("active", isU);
  document.getElementById("ribStrike")?.classList.toggle("active", isS);
  document.getElementById("ribVertBtn")?.classList.toggle("active", isVert);
  document.querySelectorAll("[data-rib-align]").forEach((b) => b.classList.toggle("active", Boolean(ctx && ctx.it.kind === "text" && b.dataset.ribAlign === curAlign)));
  const tb = document.getElementById("ribTextColorBar");
  const fb = document.getElementById("ribFillColorBar");
  const sb = document.getElementById("ribStrokeColorBar");
  if (tb) tb.style.background = txtHex;
  if (fb) fb.style.background = fillHex === "transparent" ? "#cbd5e1" : fillHex;
  if (sb) sb.style.background = strokeHex === "transparent" ? "#cbd5e1" : strokeHex;
}

export function setLeftPaneVisible(vis) {
  APP.leftPaneOpen = vis;
  document.getElementById("workspaceGrid")?.classList.toggle("hide-left", !vis);
  const chk = document.getElementById("chkSetLeftPane");
  if (chk) chk.checked = vis;
  requestAnimationFrame(_onFitViewport);
}

export function setRulersVisible(vis) {
  APP.rulersVisible = vis;
  document.getElementById("canvasStage")?.classList.toggle("no-rulers", !vis);
  const chk = document.getElementById("chkSetRulers");
  if (chk) chk.checked = vis;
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

export function openSettingsModal() {
  const m = document.getElementById("settingsModal");
  if (!m) return;
  const snapChk = document.getElementById("chkSetSnap");
  if (snapChk) snapChk.checked = Boolean(APP.snapEnabled);
  const rulChk = document.getElementById("chkSetRulers");
  if (rulChk) rulChk.checked = APP.rulersVisible !== false;
  const lpChk = document.getElementById("chkSetLeftPane");
  if (lpChk) lpChk.checked = APP.leftPaneOpen !== false;
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}

export function initWpsChrome() {
  APP.leftNavMode = "slides";
  APP.leftPaneOpen = true;
  APP.rulersVisible = true;

  const ffSel = document.getElementById("ribFontFamily");
  if (ffSel) {
    ffSel.innerHTML = FONT_FAMILIES.map((f) => `<option value="${escAttr(f.id)}">${escAttr(f.name.split("（")[0])}</option>`).join("");
    ffSel.value = FONT_FAMILIES[0]?.id || "";
    ffSel.onchange = () => {
      const ctx = getSelCtx();
      if (!ctx || ctx.it.kind !== "text") { showToast("请先选中一个文字元件"); return; }
      pushHistory();
      if (ctx.it.isAdded) ctx.it.fontFamily = ffSel.value; else ctx.bc.fontFamily = ffSel.value;
      commitChange();
    };
  }
  const fsSel = document.getElementById("ribFontSize");
  if (fsSel) {
    fsSel.onchange = () => {
      const ctx = getSelCtx();
      if (!ctx) { showToast("请先选中文字或带字形状"); return; }
      const v = Number(fsSel.value) || 14;
      pushHistory();
      if (ctx.it.isAdded) ctx.it.fontSize = v; else ctx.bc.fontDelta = v - (ctx.it.fontSize || 14);
      commitChange();
    };
  }
  const bumpSize = (d) => {
    const ctx = getSelCtx();
    if (!ctx) { showToast("请先选中文字元件"); return; }
    pushHistory();
    if (ctx.it.isAdded) ctx.it.fontSize = Math.max(8, Math.min(54, (ctx.it.fontSize || 14) + d));
    else ctx.bc.fontDelta = Math.max(-8, Math.min(24, (ctx.bc.fontDelta || 0) + d));
    commitChange();
  };
  document.getElementById("ribFontInc")?.addEventListener("click", () => bumpSize(1));
  document.getElementById("ribFontDec")?.addEventListener("click", () => bumpSize(-1));

  const tog = (ak, bk) => {
    const ctx = getSelCtx();
    if (!ctx || ctx.it.kind !== "text") { showToast("请先选中一个文字元件"); return; }
    pushHistory();
    if (ctx.it.isAdded) ctx.it[ak] = !ctx.it[ak]; else if (bk) ctx.bc[bk] = !ctx.bc[bk];
    commitChange();
  };
  document.getElementById("ribBold")?.addEventListener("click", () => tog("bold", "boldToggle"));
  document.getElementById("ribItalic")?.addEventListener("click", () => tog("italic", "italicToggle"));
  document.getElementById("ribUnderline")?.addEventListener("click", () => tog("underline", "underlineToggle"));
  document.getElementById("ribStrike")?.addEventListener("click", () => tog("strike", null));
  document.getElementById("ribVertBtn")?.addEventListener("click", () => {
    const ctx = getSelCtx();
    if (!ctx || !ctx.it.isAdded || ctx.it.kind !== "text") { showToast("请先选中一个自定义文本框"); return; }
    pushHistory();
    ctx.it.vertical = !ctx.it.vertical;
    const ow = ctx.it.w ?? ctx.it.width ?? 160, oh = ctx.it.h ?? ctx.it.height ?? 42;
    ctx.it.w = oh; ctx.it.width = oh; ctx.it.h = ow; ctx.it.height = ow;
    commitChange();
  });

  document.querySelectorAll("[data-rib-align]").forEach((b) => {
    b.onclick = () => {
      const ctx = getSelCtx();
      if (!ctx || ctx.it.kind !== "text") {
        if (APP.selectedIds.length > 1) alignDistributeSelected({ start: "left", middle: "hcenter", end: "right" }[b.dataset.ribAlign]);
        else showToast("请先选中文字或框选多个元件");
        return;
      }
      pushHistory();
      if (ctx.it.isAdded) ctx.it.textAlign = b.dataset.ribAlign; else ctx.bc.textAlign = b.dataset.ribAlign;
      commitChange();
    };
  });

  // Rich WPS-style Theme/Gradient Color & Effects Dropdowns
  document.getElementById("ribTextColorBtn")?.addEventListener("click", (e) => {
    const ctx = getSelCtx();
    if (!ctx) { showToast("请先选中文字或带字形状"); return; }
    openQuickColorDrop(e.currentTarget, {
      mode: "text", title: "文字颜色",
      hex: (ctx.it.isAdded ? ctx.it.colorHex : ctx.bc?.colorHex) || "#0F172A",
      onApply: (hx) => {
        pushHistory();
        if (ctx.it.kind === "text") { if (ctx.it.isAdded) ctx.it.colorHex = hx; else ctx.bc.colorHex = hx; }
        else if (ctx.it.isAdded) ctx.it.textColor = hx;
        commitChange();
      },
    });
  });

  document.getElementById("ribFillBtn")?.addEventListener("click", (e) => {
    const ctx = getSelCtx();
    if (!ctx) { showToast("请先选中图形、底框或文本框"); return; }
    openQuickColorDrop(e.currentTarget, {
      mode: "fill", title: "形状与底框填充",
      hex: ctx.it.isAdded ? (ctx.it.fillHex || ctx.it.boxFill || "#EEF4FF") : (ctx.bc?.colorHex || "#EEF4FF"),
      onApply: (hx) => {
        pushHistory();
        if (ctx.it.isAdded && ctx.it.addType === "shape") { ctx.it.fillMode = hx ? "solid" : "none"; if (hx) ctx.it.fillHex = hx; }
        else if (ctx.it.kind === "text") { if (ctx.it.isAdded) { ctx.it.boxFillMode = "solid"; ctx.it.boxFill = hx || ""; } else ctx.bc.boxFill = hx || ""; }
        else if (ctx.bc) { ctx.bc.fillMode = hx ? "solid" : "none"; ctx.bc.colorHex = hx; }
        commitChange();
      },
      onApplyGradient: (c1, c2, ang) => {
        pushHistory();
        if (ctx.it.isAdded && ctx.it.addType === "shape") { ctx.it.fillMode = "gradient"; ctx.it.fillHex = c1; ctx.it.fillHex2 = c2; ctx.it.gradAngle = ang; ctx.it.fillOpacity = 0.92; }
        else if (ctx.it.isAdded && ctx.it.kind === "text") { ctx.it.boxFillMode = "gradient"; ctx.it.boxFill = c1; ctx.it.boxFill2 = c2; }
        else if (ctx.bc) { ctx.bc.fillMode = "gradient"; ctx.bc.colorHex = c1; ctx.bc.fillHex2 = c2; ctx.bc.gradAngle = ang; }
        commitChange();
      },
    });
  });

  document.getElementById("ribStrokeBtn")?.addEventListener("click", (e) => {
    const ctx = getSelCtx();
    if (!ctx) { showToast("请先选中图形、连线或文本框"); return; }
    openQuickColorDrop(e.currentTarget, {
      mode: "stroke", title: "轮廓与线条颜色",
      hex: ctx.it.isAdded ? (ctx.it.strokeHex || ctx.it.boxStroke || ctx.it.colorHex || "#1E56C5") : (ctx.bc?.strokeHex || "#1E56C5"),
      onApply: (hx) => {
        pushHistory();
        if (ctx.it.isAdded && ctx.it.addType === "shape") { ctx.it.strokeMode = hx ? "solid" : "none"; if (hx) ctx.it.strokeHex = hx; }
        else if (ctx.it.isAdded && ctx.it.addType === "connector") { ctx.it.colorHex = hx || "#1E56C5"; }
        else if (ctx.it.kind === "text") { if (ctx.it.isAdded) ctx.it.boxStroke = hx || ""; else ctx.bc.boxStroke = hx || ""; }
        else if (ctx.bc) { ctx.bc.strokeMode = hx ? "solid" : "none"; ctx.bc.strokeHex = hx; }
        commitChange();
      },
      onApplyWidth: (w) => {
        pushHistory();
        if (ctx.it.isAdded) { if (ctx.it.kind === "text") ctx.it.borderWidth = w; else ctx.it.strokeWidth = w; }
        else if (ctx.bc) ctx.bc.strokeWidth = w;
        commitChange();
      },
      onApplyDash: (d) => {
        pushHistory();
        if (ctx.it.isAdded) { if (ctx.it.kind === "text") ctx.it.borderDash = d; else ctx.it.strokeDash = d; }
        else if (ctx.bc) ctx.bc.strokeDash = d;
        commitChange();
      },
    });
  });

  document.getElementById("ribEffectBtn")?.addEventListener("click", (e) => {
    const ctx = getSelCtx();
    if (!ctx || !ctx.it.isAdded) { showToast("请先选中一个新增图形、文本框或艺术字"); return; }
    openEffectsDrop(e.currentTarget, ctx.it.effect || "none", (ef) => {
      pushHistory(); ctx.it.effect = ef; commitChange();
    });
  });

  document.getElementById("btnRibFront")?.addEventListener("click", () => {
    if (!APP.selectedIds.length) { showToast("请先选中元件"); return; }
    nudgeZOrder("front");
  });

  // Left Pane Tabs (图稿 / 图层)
  document.querySelectorAll("[data-lnav]").forEach((b) => {
    b.onclick = () => { APP.leftNavMode = b.dataset.lnav; renderLeftSlidePane(); };
  });

  // Settings Modal Wiring
  document.getElementById("btnOpenSettings")?.addEventListener("click", openSettingsModal);
  document.getElementById("btnCloseSettings")?.addEventListener("click", closeSettingsModal);
  document.getElementById("settingsModal")?.addEventListener("click", (e) => { if (e.target.id === "settingsModal") closeSettingsModal(); });
  document.getElementById("chkSetSnap")?.addEventListener("change", (e) => { APP.snapEnabled = e.target.checked; commitChange(true); });
  document.getElementById("chkSetRulers")?.addEventListener("change", (e) => setRulersVisible(e.target.checked));
  document.getElementById("chkSetLeftPane")?.addEventListener("change", (e) => setLeftPaneVisible(e.target.checked));
}
