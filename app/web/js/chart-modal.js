/* Offline Pure-Vector Scientific Chart Generator Modal (10 Journal Chart Types + CSV/Excel Paste + Colorblind Palettes) */

import {
  APP,
  apiPost,
  bindImeGuard,
  commitChange,
  getCurFig,
  getScene,
  humanError,
  isLatestSeq,
  nextSeq,
  pushHistory,
  showToast,
} from "/js/state.js";

export const CHART_PRESETS = [
  {
    id: "scatter",
    name: "散点回归",
    title: "预测值与实测值相关性",
    xlabel: "实测指标",
    ylabel: "模型预测",
    csv: "实测,预测,组别\n1.2,1.5,本文方法\n2.1,2.4,本文方法\n3.0,3.2,本文方法\n4.2,4.5,本文方法\n5.1,5.3,本文方法\n6.0,6.2,本文方法\n1.5,2.2,基线模型\n2.6,3.4,基线模型\n3.8,4.1,基线模型\n5.0,4.6,基线模型\n5.8,5.1,基线模型",
  },
  {
    id: "bar_err",
    name: "误差棒柱图",
    title: "不同方法消融对比",
    xlabel: "方法",
    ylabel: "准确率 (%)",
    csv: "方法,均值,误差\nBaseline,78.4,2.2\n+注意门控,84.6,1.7\n+双轨记忆,88.9,1.4\n本文方法,93.2,1.1",
  },
  {
    id: "line_band",
    name: "置信带折线",
    title: "训练收敛曲线 (±SD)",
    xlabel: "Epoch",
    ylabel: "F1 得分",
    csv: "Epoch,本文方法,sd1,基线模型,sd2\n0,0.42,0.05,0.39,0.06\n10,0.68,0.04,0.56,0.05\n20,0.82,0.03,0.69,0.04\n30,0.90,0.025,0.76,0.04\n40,0.94,0.02,0.80,0.035",
  },
  {
    id: "box_jitter",
    name: "箱线+散点",
    title: "多组响应延迟分布",
    xlabel: "模型配置",
    ylabel: "准确率 (%)",
    csv: "基线,消融A,消融B,本文方法\n74,81,85,91\n77,83,87,93\n72,80,84,90\n79,85,88,94\n75,82,86,92\n76,84,89,95\n73,79,85,91",
  },
  {
    id: "violin",
    name: "小提琴图",
    title: "置信度核密度分布",
    xlabel: "实验组别",
    ylabel: "得分",
    csv: "对照组,单模态,双模态,本文全量\n64,74,82,89\n68,78,85,92\n66,75,83,91\n71,80,87,94\n62,72,80,88\n69,77,84,93\n67,76,86,90",
  },
  {
    id: "heatmap",
    name: "热力矩阵",
    title: "多模态特征相关矩阵",
    xlabel: "",
    ylabel: "",
    csv: "模态,视觉,语音,记忆,门控\n视觉,1.00,0.64,0.76,0.83\n语音,0.64,1.00,0.71,0.79\n记忆,0.76,0.71,1.00,0.91\n门控,0.83,0.79,0.91,1.00",
  },
  {
    id: "radar",
    name: "雷达对比",
    title: "系统综合能力评估",
    xlabel: "",
    ylabel: "",
    csv: "指标,本文方法,基线A,基线B\n准确率,94,82,76\n实时性,90,74,85\n隐私安全,96,62,70\n抗噪性,91,78,68\n低功耗,88,79,73",
  },
  {
    id: "roc",
    name: "ROC 曲线",
    title: "分类判别 ROC 对比",
    xlabel: "False Positive Rate",
    ylabel: "True Positive Rate",
    csv: "FPR,本文方法,基线模型\n0.00,0.00,0.00\n0.04,0.68,0.38\n0.10,0.85,0.58\n0.22,0.94,0.74\n0.45,0.98,0.86\n0.72,0.99,0.94\n1.00,1.00,1.00",
  },
  {
    id: "hist_kde",
    name: "直方+KDE",
    title: "端侧推理耗时分布",
    xlabel: "耗时 (ms)",
    ylabel: "密度",
    csv: "本文方法,基线模型\n11.2,23.5\n12.4,26.1\n13.1,24.8\n11.8,28.4\n12.9,25.2\n14.0,27.6\n12.1,24.1\n13.5,29.0\n11.9,26.8\n12.6,25.9",
  },
  {
    id: "waveform",
    name: "信号微图",
    title: "门控触发置信曲线",
    xlabel: "时间 (s)",
    ylabel: "幅值",
    csv: "t,置信度,基线\n0,0.10,0.08\n1,0.16,0.12\n2,0.34,0.18\n3,0.79,0.28\n4,0.92,0.34\n5,0.84,0.31\n6,0.48,0.24\n7,0.21,0.16\n8,0.12,0.11",
  },
];

let _editingChartItem = null;
let _lastRendered = null;
let _previewTimer = null;
let _returnFocusEl = null;
let _curType = "scatter";

export function isChartModalOpen() {
  return Boolean(document.getElementById("chartModal")?.classList.contains("open"));
}

function _getPreset(id) {
  return CHART_PRESETS.find((p) => p.id === id) || CHART_PRESETS[0];
}

function _collectSpec() {
  return {
    chartType: _curType,
    title: (document.getElementById("chartTitleInp")?.value || "").trim(),
    xlabel: (document.getElementById("chartXInp")?.value || "").trim(),
    ylabel: (document.getElementById("chartYInp")?.value || "").trim(),
    palette: document.getElementById("chartPaletteSel")?.value || "npg",
    csvData: document.getElementById("chartCsvInp")?.value || "",
    width: Number(document.getElementById("chartWidthInp")?.value || 290),
    height: Number(document.getElementById("chartHeightInp")?.value || 200),
    cleanSpines: Boolean(document.getElementById("chartChkSpines")?.checked),
    showGrid: Boolean(document.getElementById("chartChkGrid")?.checked),
    showLegend: Boolean(document.getElementById("chartChkLegend")?.checked),
    showSig: Boolean(document.getElementById("chartChkSig")?.checked),
    transparent: Boolean(document.getElementById("chartChkTrans")?.checked),
  };
}

function _renderTypeBar() {
  const bar = document.getElementById("chartTypeBar");
  if (!bar) return;
  bar.innerHTML = CHART_PRESETS.map((p) => `<button type="button" class="chart-type-pill ${p.id === _curType ? "active" : ""}" data-ctype="${p.id}">${p.name}</button>`).join("");
  bar.querySelectorAll("[data-ctype]").forEach((btn) => {
    btn.onclick = () => {
      _curType = btn.dataset.ctype;
      const preset = _getPreset(_curType);
      document.getElementById("chartTitleInp").value = preset.title;
      document.getElementById("chartXInp").value = preset.xlabel;
      document.getElementById("chartYInp").value = preset.ylabel;
      document.getElementById("chartCsvInp").value = preset.csv;
      _renderTypeBar();
      scheduleChartPreview(true);
    };
  });
}

async function runChartPreview() {
  const box = document.getElementById("chartPreviewBox");
  const confirmBtn = document.getElementById("btnChartConfirm");
  if (!box) return;
  const spec = _collectSpec();
  const seq = nextSeq("chartPreview");
  box.innerHTML = `<span class="sec-sub">正在生成纯矢量图表...</span>`;
  const res = await apiPost("/api/chart/render", spec);
  if (!isLatestSeq("chartPreview", seq)) return;
  if (!res.ok) {
    _lastRendered = null;
    if (confirmBtn) confirmBtn.disabled = true;
    box.innerHTML = `<span class="math-err">${humanError(res, "数据格式有误")}</span>`;
    return;
  }
  _lastRendered = { ...res, spec };
  if (confirmBtn) confirmBtn.disabled = false;
  box.innerHTML = res.svg;
}

function scheduleChartPreview(immediate = false) {
  if (_previewTimer) clearTimeout(_previewTimer);
  _previewTimer = setTimeout(runChartPreview, immediate ? 0 : 220);
}

export function openChartModal(existingItem = null) {
  _editingChartItem = existingItem;
  _returnFocusEl = document.activeElement;
  const modal = document.getElementById("chartModal");
  const titleEl = document.getElementById("chartModalTitle");
  const confirmBtn = document.getElementById("btnChartConfirm");
  if (!modal) return;

  const spec = existingItem?.chartSpec || null;
  _curType = spec?.chartType || "scatter";
  const preset = _getPreset(_curType);

  document.getElementById("chartTitleInp").value = spec ? (spec.title ?? "") : preset.title;
  document.getElementById("chartXInp").value = spec ? (spec.xlabel ?? "") : preset.xlabel;
  document.getElementById("chartYInp").value = spec ? (spec.ylabel ?? "") : preset.ylabel;
  document.getElementById("chartPaletteSel").value = spec?.palette || "npg";
  document.getElementById("chartCsvInp").value = spec?.csvData || preset.csv;
  document.getElementById("chartWidthInp").value = String(Math.round(existingItem?.w || spec?.width || 290));
  document.getElementById("chartHeightInp").value = String(Math.round(existingItem?.h || spec?.height || 200));
  document.getElementById("chartChkSpines").checked = spec ? Boolean(spec.cleanSpines) : true;
  document.getElementById("chartChkGrid").checked = spec ? Boolean(spec.showGrid) : true;
  document.getElementById("chartChkLegend").checked = spec ? Boolean(spec.showLegend) : true;
  document.getElementById("chartChkSig").checked = spec ? Boolean(spec.showSig) : true;
  document.getElementById("chartChkTrans").checked = spec ? Boolean(spec.transparent) : false;

  if (titleEl) titleEl.textContent = existingItem ? "编辑科研数据图表" : "插入纯矢量科研数据图表";
  if (confirmBtn) confirmBtn.textContent = existingItem ? "更新图表" : "插入画布";

  _renderTypeBar();
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  scheduleChartPreview(true);
}

export function closeChartModal() {
  const modal = document.getElementById("chartModal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  _editingChartItem = null;
  if (_returnFocusEl && typeof _returnFocusEl.focus === "function") _returnFocusEl.focus();
  _returnFocusEl = null;
}

export function insertAutoSubfigBadge() {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const existing = (sc.addedItems || []).filter((x) => x.isSubfigBadge).length;
  const letter = String.fromCharCode(97 + (existing % 26));
  const nid = `add_sub_${Date.now().toString(36)}`;
  pushHistory();
  sc.addedItems.push({
    id: nid, isAdded: true, isSubfigBadge: true, addType: "text", kind: "text",
    label: `子图标号 (${letter})`, text: `(${letter})`,
    x: 42 + (existing % 4) * 36, y: 42 + Math.floor(existing / 4) * 32, w: 34, h: 24,
    fontFamily: "Arial, Noto Sans SC, sans-serif", fontSize: 15, bold: true, italic: false, underline: false,
    textAlign: "middle", colorHex: "#0f172a", whiteHalo: true, boxFill: "", boxStroke: "",
    rx: 4, rotate: 0, zOffset: 30, locked: false,
  });
  APP.selectedIds = [nid];
  commitChange();
  showToast(`已插入子图标号 (${letter})，拖到目标面板左上角即可`);
}

export function initChartModal() {
  const modal = document.getElementById("chartModal");
  if (!modal) return;
  const watchIds = [
    "chartTitleInp", "chartXInp", "chartYInp", "chartCsvInp",
    "chartPaletteSel", "chartWidthInp", "chartHeightInp",
    "chartChkSpines", "chartChkGrid", "chartChkLegend", "chartChkSig", "chartChkTrans",
  ];
  for (const id of watchIds) {
    const el = document.getElementById(id);
    if (!el) continue;
    if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") bindImeGuard(el);
    el.addEventListener(el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input", () => scheduleChartPreview(false));
  }

  document.getElementById("btnChartResetData")?.addEventListener("click", () => {
    const preset = _getPreset(_curType);
    document.getElementById("chartTitleInp").value = preset.title;
    document.getElementById("chartXInp").value = preset.xlabel;
    document.getElementById("chartYInp").value = preset.ylabel;
    document.getElementById("chartCsvInp").value = preset.csv;
    scheduleChartPreview(true);
  });

  document.getElementById("btnCloseChart")?.addEventListener("click", closeChartModal);
  document.getElementById("btnChartCancel")?.addEventListener("click", closeChartModal);
  modal.addEventListener("click", (e) => { if (e.target.id === "chartModal") closeChartModal(); });

  document.getElementById("btnChartConfirm")?.addEventListener("click", () => {
    const fig = getCurFig();
    if (!fig || !_lastRendered) return;
    const sc = getScene(fig.id);
    const spec = _lastRendered.spec;
    const preset = _getPreset(spec.chartType);
    pushHistory();
    if (_editingChartItem) {
      _editingChartItem.chartSpec = spec;
      _editingChartItem.svgMarkup = _lastRendered.innerGroup;
      _editingChartItem.origW = _lastRendered.rawW;
      _editingChartItem.origH = _lastRendered.rawH;
      _editingChartItem.w = _lastRendered.width;
      _editingChartItem.h = _lastRendered.height;
      _editingChartItem.whiteBg = !spec.transparent;
      _editingChartItem.label = `图表·${(spec.title || preset.name).slice(0, 14)}`;
      APP.selectedIds = [_editingChartItem.id];
    } else {
      const nid = `add_chart_${Date.now().toString(36)}`;
      const cx = Math.round(((fig.width || 900) - _lastRendered.width) / 2);
      const cy = Math.round(((fig.height || 540) - _lastRendered.height) / 2);
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "chart", kind: "microplot",
        label: `图表·${(spec.title || preset.name).slice(0, 14)}`,
        chartSpec: spec,
        svgMarkup: _lastRendered.innerGroup,
        origW: _lastRendered.rawW, origH: _lastRendered.rawH,
        x: Math.max(24, cx), y: Math.max(24, cy),
        w: _lastRendered.width, h: _lastRendered.height,
        whiteBg: !spec.transparent, cardBorder: true,
        rotate: 0, zOffset: 14, locked: false,
      });
      APP.selectedIds = [nid];
    }
    closeChartModal();
    commitChange();
    showToast("已插入纯矢量科研图表（双击可随时修改数据）");
  });
}
