/* Visual 104-Preset Publication & Modeling Scientific Chart Gallery Modal (Smart Recommender + Instant Search + Visual Spreadsheet + Custom Palette Dropdown) */

import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { CHART_CATS, CHART_GALLERY, ensureChartCatalog } from "/js/chart-catalog.js";
import { renderProChartParams } from "/js/chart-pro-params.js";
import { createChartSheetController } from "/js/chart-sheet.js";
import { APP, apiPost, bindImeGuard, commitChange, escAttr, getCurFig, getScene, humanError, pushHistory, showToast } from "/js/state.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

export { CHART_GALLERY };

const CHART_PALETTE_OPTIONS = [
  { value: "npg", label: "Nature · 墨蓝松青", swatches: ["#264873", "#2D7268", "#C05A3A", "#5A829E", "#C4923E"] },
  { value: "modelviz", label: "Cell · 莫兰迪纸感", swatches: ["#5B7E84", "#B8955A", "#A86C62", "#748C6F", "#6F6C8A"] },
  { value: "earth_teal", label: "Earth · 青褐双极", swatches: ["#2A4A58", "#357E75", "#C7A256", "#C97D4F", "#B55842"] },
  { value: "warm_rose", label: "PNAS · 暖陶鼠尾草", swatches: ["#B8686E", "#CA915B", "#568E7E", "#5A82AD", "#7F6D94"] },
  { value: "okabe_ito", label: "Okabe-Ito · 色盲友好", swatches: ["#1D6396", "#238064", "#BD5924", "#C98D26", "#5895BE"] },
  { value: "ieee", label: "IEEE · 钢灰钴蓝", swatches: ["#1F3C63", "#2D7268", "#B85D3B", "#526070", "#4A6F94"] },
  { value: "science", label: "Science · 暖石靛青", swatches: ["#33486B", "#3B6E5C", "#A8443A", "#685874", "#47787C"] },
  { value: "viridis", label: "Viridis · 柔化感知", swatches: ["#2B697C", "#3A8870", "#4C4E74", "#79A258", "#B89A42"] },
];

let _editingChartItem = null;
let _curStyleSpec = {};
let _curCat = "adv_cluster";
let _curPresetId = "marginal_scatter";
let _searchQuery = "";
let _lastResult = null;
let _renderTimer = null;
let _renderSeq = 0;
let _paletteDrop = null;
let _sheetCtrl = null;

function curPreset() {
  return CHART_GALLERY.find((p) => p.id === _curPresetId) || CHART_GALLERY[0];
}

export function isChartModalOpen() {
  return Boolean(document.getElementById("chartModal")?.classList.contains("open"));
}

export function closeChartModal() {
  const m = document.getElementById("chartModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  _editingChartItem = null;
}

function getVisiblePresets() {
  const q = _searchQuery.trim().toLowerCase();
  if (q) {
    const catNameMap = Object.fromEntries(CHART_CATS.map((c) => [c.id, c.name.toLowerCase()]));
    const hits = CHART_GALLERY.filter((p) => {
      const hay = `${p.id} ${p.chartType || ""} ${p.name} ${p.tag || ""} ${(p.tags || []).join(" ")} ${catNameMap[p.cat] || ""}`.toLowerCase();
      return hay.includes(q);
    });
    if (hits.length > 0) return hits;
  }
  return CHART_GALLERY.filter((x) => x.cat === _curCat);
}

function renderChartCategoriesAndCards() {
  const catHost = document.getElementById("chartCatSidebar");
  const cardHost = document.getElementById("chartVariantGrid");
  if (catHost) {
    catHost.innerHTML = CHART_CATS.map((c) => {
      const cnt = CHART_GALLERY.filter((x) => x.cat === c.id).length;
      const isAct = !_searchQuery.trim() && _curCat === c.id;
      return `<button type="button" class="ch-cat-btn ${isAct ? "active" : ""}" data-chcat="${c.id}">${c.name} (${cnt})</button>`;
    }).join("");
    catHost.querySelectorAll("[data-chcat]").forEach((b) => {
      b.onclick = () => {
        _searchQuery = "";
        _curCat = b.dataset.chcat;
        const first = CHART_GALLERY.find((x) => x.cat === _curCat);
        if (first) selectChartPreset(first.id, true);
        else renderChartCategoriesAndCards();
      };
    });
  }
  if (cardHost) {
    const items = getVisiblePresets();
    cardHost.innerHTML = items.map((p) => `
      <button type="button" class="ch-var-card ${_curPresetId === p.id ? "active" : ""}" data-chpid="${p.id}">
        <div class="ch-var-thumb">${p.thumb}</div>
        <div class="ch-var-meta"><strong>${escAttr(p.name)}</strong><span>${escAttr(p.tag)}</span></div>
      </button>`).join("");
    cardHost.querySelectorAll("[data-chpid]").forEach((b) => {
      b.onclick = () => selectChartPreset(b.dataset.chpid, true);
    });
  }
}

function syncProParamsBar() {
  const p = curPreset();
  const host = document.getElementById("chartProParams");
  renderProChartParams(host, p?.chartType || p?.id || "", _curStyleSpec, (k, v) => {
    _curStyleSpec = { ..._curStyleSpec, [k]: v };
    scheduleChartPreview(80);
  });
}

function selectChartPreset(pid, resetData = false) {
  _curPresetId = pid;
  const p = curPreset();
  if (!p) return;
  _curCat = p.cat;
  renderChartCategoriesAndCards();
  if (resetData) {
    _curStyleSpec = JSON.parse(JSON.stringify(p.defaultStyleSpec || {}));
    document.getElementById("chartTitleInp").value = p.title;
    document.getElementById("chartXInp").value = p.xlabel;
    document.getElementById("chartYInp").value = p.ylabel;
    document.getElementById("chartWidthInp").value = String(p.w || 320);
    document.getElementById("chartHeightInp").value = String(p.h || 230);
    const bl = document.getElementById("chartChkBorderless");
    if (bl) bl.checked = Boolean(p.borderless || p.cat === "specimens");
    document.getElementById("chartCsvInp").value = p.csv;
    _sheetCtrl?.refreshFromCsv();
  } else {
    document.getElementById("chartWidthInp").value = String(p.w || 320);
    document.getElementById("chartHeightInp").value = String(p.h || 230);
  }
  syncProParamsBar();
  scheduleChartPreview(60);
}

function readSpec() {
  const p = curPreset();
  const specOut = {
    chartType: p.chartType || p.id,
    variant: p.variant || "classic",
    palette: _paletteDrop?.getValue() || "npg",
    title: (document.getElementById("chartTitleInp")?.value || "").trim(),
    xlabel: (document.getElementById("chartXInp")?.value || "").trim(),
    ylabel: (document.getElementById("chartYInp")?.value || "").trim(),
    width: Math.max(180, Math.min(600, Number(document.getElementById("chartWidthInp")?.value) || p.w || 320)),
    height: Math.max(130, Math.min(460, Number(document.getElementById("chartHeightInp")?.value) || p.h || 230)),
    cleanSpines: Boolean(document.getElementById("chartChkSpines")?.checked),
    showGrid: Boolean(document.getElementById("chartChkGrid")?.checked),
    showLegend: Boolean(document.getElementById("chartChkLegend")?.checked),
    showSig: Boolean(document.getElementById("chartChkSig")?.checked),
    transparent: Boolean(document.getElementById("chartChkTrans")?.checked),
    borderless: Boolean(document.getElementById("chartChkBorderless")?.checked),
    csvData: document.getElementById("chartCsvInp")?.value || "",
  };
  if (_curStyleSpec && Object.keys(_curStyleSpec).length) {
    specOut.styleSpec = JSON.parse(JSON.stringify(_curStyleSpec));
  }
  return specOut;
}

function renderRecommendations(res, preserveUserData = false) {
  const bar = document.getElementById("chartRecBar");
  if (!bar) return;
  const recs = res?.recommendations || [];
  const prof = res?.profile;
  if (!recs.length && !prof?.summary) {
    bar.classList.add("is-hidden");
    return;
  }
  const profHtml = prof?.ok ? `<span class="ch-prof-tag">${escAttr(prof.summary)}</span>` : "";
  const chips = recs.map((r) => `
    <button type="button" class="ch-rec-chip" data-rec-id="${escAttr(r.id)}">
      <strong>${escAttr(r.name)}</strong><span>${escAttr(r.reason)}</span>
    </button>`).join("");
  bar.innerHTML = `${profHtml}${chips}<button type="button" class="btn-sm btn-xs" id="btnCloseChartRec" style="margin-left:auto;">收起推荐</button>`;
  bar.classList.remove("is-hidden");
  document.getElementById("btnCloseChartRec")?.addEventListener("click", () => bar.classList.add("is-hidden"));
  bar.querySelectorAll("[data-rec-id]").forEach((b) => {
    b.onclick = () => {
      _searchQuery = "";
      const hasCustom = preserveUserData && (document.getElementById("chartCsvInp")?.value || "").trim().length > 0;
      selectChartPreset(b.dataset.recId, !hasCustom);
      showToast(`已切换至推荐图型：${curPreset().name}`);
    };
  });
}

function scheduleChartPreview(delay = 180) {
  clearTimeout(_renderTimer);
  _renderTimer = setTimeout(async () => {
    const seq = ++_renderSeq;
    const box = document.getElementById("chartPreviewBox");
    const qNote = document.getElementById("chartQualNote");
    if (!box) return;
    box.innerHTML = `<span class="math-empty">正在离线渲染纯矢量预览...</span>`;
    const res = await apiPost("/api/chart/render", readSpec());
    if (seq !== _renderSeq) return;
    if (!res.ok) {
      _lastResult = null;
      box.innerHTML = `<span class="math-err">${escAttr(humanError(res, "请检查数据列格式"))}</span>`;
      if (qNote) qNote.textContent = "数据格式待调整";
      return;
    }
    _lastResult = res;
    box.innerHTML = res.svg;
    if (qNote) {
      const wn = (res.warnings || []).length;
      qNote.textContent = wn === 0 ? "矢量质检通过 · 0 告警" : `质检提示：${res.warnings[0]}`;
    }
  }, delay);
}

export async function openChartModal(existingItem = null) {
  _editingChartItem = existingItem;
  const m = document.getElementById("chartModal");
  if (!m) return;
  await ensureChartCatalog();
  _searchQuery = "";
  const goalInp = document.getElementById("chartGoalInp");
  if (goalInp) goalInp.value = "";
  document.getElementById("chartModalTitle").textContent = existingItem
    ? "编辑纯矢量科研图表"
    : `顶刊与数模科研图表库（${CHART_GALLERY.length} 套纯矢量）`;
  document.getElementById("btnChartConfirm").textContent = existingItem ? "更新图表" : "插入画布";
  document.getElementById("chartRecBar")?.classList.add("is-hidden");

  if (existingItem && existingItem.chartSpec) {
    const sp = existingItem.chartSpec;
    const matched = CHART_GALLERY.find((x) => (x.chartType || x.id) === sp.chartType && (x.variant || "classic") === (sp.variant || "classic"))
      || CHART_GALLERY.find((x) => (x.chartType || x.id) === sp.chartType) || CHART_GALLERY[0];
    _curPresetId = matched.id;
    _curCat = matched.cat;
    _paletteDrop?.setValue(sp.palette || "npg", true);
    document.getElementById("chartTitleInp").value = sp.title || "";
    document.getElementById("chartXInp").value = sp.xlabel || "";
    document.getElementById("chartYInp").value = sp.ylabel || "";
    document.getElementById("chartWidthInp").value = String(Math.round(existingItem.w || sp.width || matched.w || 320));
    document.getElementById("chartHeightInp").value = String(Math.round(existingItem.h || sp.height || matched.h || 230));
    document.getElementById("chartChkSpines").checked = sp.cleanSpines !== false;
    document.getElementById("chartChkGrid").checked = sp.showGrid !== false;
    document.getElementById("chartChkLegend").checked = sp.showLegend !== false;
    document.getElementById("chartChkSig").checked = sp.showSig !== false;
    document.getElementById("chartChkTrans").checked = Boolean(sp.transparent);
    const bl = document.getElementById("chartChkBorderless");
    if (bl) bl.checked = Boolean(sp.borderless);
    document.getElementById("chartCsvInp").value = sp.csvData || matched.csv;
    _curStyleSpec = JSON.parse(JSON.stringify(sp.styleSpec || matched.defaultStyleSpec || {}));
    renderChartCategoriesAndCards();
    syncProParamsBar();
    _sheetCtrl?.refreshFromCsv();
  } else {
    selectChartPreset(_curPresetId || "marginal_scatter", true);
  }
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  scheduleChartPreview(40);
}

export function insertAutoSubfigBadge() {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const existing = (sc.addedItems || []).filter((x) => x.shapeType === "subfig_badge").length;
  const letter = String.fromCharCode(97 + (existing % 26));
  const id = `add_sub_${Date.now().toString(36).slice(-5)}`;
  // Anchor next to the selected panel's top-left corner when possible, otherwise the nearest free spot to the canvas top-left
  const selB = APP.selectedIds.length ? APP.bboxMap[APP.selectedIds[0]] : null;
  const slot = findOpenCanvasSlot(34, 24, fig, { near: selB ? { x: selB.x - 6, y: selB.y - 30 } : { x: 18, y: 14 } });
  pushHistory();
  sc.addedItems.push({
    id, isAdded: true, addType: "shape", kind: "module", shapeType: "subfig_badge",
    label: `子图标号 (${letter})`, subfigLabel: `(${letter})`,
    x: slot.x, y: slot.y, w: 34, h: 24,
    fillHex: "#1e56c5", fillOpacity: 0.9, strokeHex: "#1e56c5", strokeWidth: 1.5, rx: 4,
  });
  APP.selectedIds = [id];
  commitChange();
  showToast(`已插入子图标号 (${letter})`);
}

async function runSmartRecommend(preserveUserData = false) {
  await ensureChartCatalog();
  const goal = (document.getElementById("chartGoalInp")?.value || "").trim();
  const csvData = document.getElementById("chartCsvInp")?.value || "";
  const res = await apiPost("/api/chart/recommend", { goal, csvData, topK: 4 });
  if (res.ok) renderRecommendations(res, preserveUserData);
}

export function initChartModal() {
  _paletteDrop = mountCustomDropdown(document.getElementById("chartPaletteWrap"), {
    id: "chartPaletteSel",
    ariaLabel: "学术配色",
    options: CHART_PALETTE_OPTIONS,
    value: "npg",
    onChange: () => scheduleChartPreview(80),
  });

  _sheetCtrl = createChartSheetController({
    wrapEl: document.getElementById("chartSheetWrap"),
    csvEl: document.getElementById("chartCsvInp"),
    modeSegEl: document.getElementById("chartDataModeSeg"),
    sheetBtnsEl: document.getElementById("chartSheetBtns"),
    addRowBtn: document.getElementById("btnSheetAddRow"),
    addColBtn: document.getElementById("btnSheetAddCol"),
    onSync: () => scheduleChartPreview(200),
  });

  ["chartTitleInp", "chartXInp", "chartYInp", "chartCsvInp"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    bindImeGuard(el);
    el.addEventListener("input", () => scheduleChartPreview(220));
  });
  const goalInp = document.getElementById("chartGoalInp");
  if (goalInp) {
    bindImeGuard(goalInp);
    goalInp.addEventListener("input", () => {
      _searchQuery = goalInp.value || "";
      renderChartCategoriesAndCards();
    });
    goalInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); runSmartRecommend(false); }
    });
  }
  document.getElementById("btnChartRec")?.addEventListener("click", () => runSmartRecommend(false));

  const fileInp = document.getElementById("chartFileInp");
  document.getElementById("btnChartImport")?.addEventListener("click", () => fileInp?.click());
  fileInp?.addEventListener("change", () => {
    const f = fileInp.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = async () => {
      await ensureChartCatalog();
      const res = await apiPost("/api/chart/import-file", { fileName: f.name, base64Data: String(reader.result || "") });
      fileInp.value = "";
      if (!res.ok) { showToast(res.error || "表格导入失败"); return; }
      document.getElementById("chartCsvInp").value = res.csvData || "";
      _sheetCtrl?.refreshFromCsv();
      renderRecommendations(res, true);
      if (res.recommendations?.[0]?.id) selectChartPreset(res.recommendations[0].id, false);
      else scheduleChartPreview(60);
      showToast(`已导入 ${f.name}（${res.profile?.summary || ""}）`);
    };
    reader.readAsDataURL(f);
  });

  document.getElementById("btnChartCopyPy")?.addEventListener("click", async () => {
    const res = await apiPost("/api/chart/export-code", readSpec());
    if (!res.ok || !res.code) { showToast("生成代码失败"); return; }
    try {
      await navigator.clipboard.writeText(res.code);
      showToast("已复制可复现 Python 绘图脚本");
    } catch (err) {
      void err;
      const blob = new Blob([res.code], { type: "text/x-python;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `${readSpec().chartType}_repro.py`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      showToast("已下载可复现 Python 绘图脚本");
    }
  });

  ["chartWidthInp", "chartHeightInp", "chartChkSpines", "chartChkGrid", "chartChkLegend", "chartChkSig", "chartChkTrans", "chartChkBorderless"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", () => scheduleChartPreview(80));
  });
  document.getElementById("btnChartResetData")?.addEventListener("click", () => selectChartPreset(_curPresetId, true));
  document.getElementById("btnCloseChart")?.addEventListener("click", closeChartModal);
  document.getElementById("btnChartCancel")?.addEventListener("click", closeChartModal);
  document.getElementById("chartModal")?.addEventListener("click", (e) => { if (e.target.id === "chartModal") closeChartModal(); });
  document.getElementById("btnChartConfirm")?.addEventListener("click", async () => {
    const spec = readSpec();
    const res = _lastResult || await apiPost("/api/chart/render", spec);
    if (!res.ok) { showToast(humanError(res, "图表数据有误")); return; }
    const fig = getCurFig();
    if (!fig) return;
    const sc = getScene(fig.id);
    const p = curPreset();
    pushHistory();
    if (_editingChartItem) {
      _editingChartItem.chartSpec = spec;
      _editingChartItem.label = spec.title || p.name;
      _editingChartItem.svgMarkup = res.innerGroup;
      _editingChartItem.origW = res.rawW;
      _editingChartItem.origH = res.rawH;
      _editingChartItem.w = spec.width;
      _editingChartItem.h = spec.height;
      _editingChartItem.whiteBg = !spec.transparent;
    } else {
      const slot = findOpenCanvasSlot(spec.width, spec.height, fig);
      const id = `add_chart_${Date.now().toString(36).slice(-5)}`;
      sc.addedItems.push({
        id, isAdded: true, addType: "chart", kind: "microplot", label: spec.title || p.name,
        chartSpec: spec, svgMarkup: res.innerGroup, origW: res.rawW, origH: res.rawH,
        x: slot.x, y: slot.y,
        w: spec.width, h: spec.height, whiteBg: !spec.transparent, cardBorder: !spec.transparent,
      });
      APP.selectedIds = [id];
    }
    closeChartModal();
    commitChange();
    showToast("已插入纯矢量科研图表（双击可随时修改数据）");
  });
}
