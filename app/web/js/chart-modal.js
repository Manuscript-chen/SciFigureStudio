/* Visual 16-Type Scientific Chart Gallery Modal (Left Categories + Right Style Cards + Live Preview & Excel Paste) */

import { APP, apiPost, bindImeGuard, commitChange, escAttr, getCurFig, getScene, humanError, pushHistory, showToast } from "/js/state.js";

const CHART_CATS = [
  { id: "scatter", name: "散点与气泡" },
  { id: "bar", name: "柱形与条形" },
  { id: "line", name: "折线与面积" },
  { id: "pie", name: "饼图与圆环" },
  { id: "dist", name: "箱线与分布" },
  { id: "matrix", name: "热力与雷达" },
  { id: "flow", name: "瀑布与漏斗" },
  { id: "eval", name: "ROC 与信号" },
];

export const CHART_GALLERY = [
  { id: "scatter", cat: "scatter", variant: "classic", name: "散点线性拟合", tag: "自动 R²", title: "预测值与实测值相关性", xlabel: "实测指标", ylabel: "模型预测", csv: "X,Y,分组\n1.2,1.6,本文方法\n2.1,2.5,本文方法\n3.0,3.4,本文方法\n4.1,4.3,本文方法\n5.1,5.4,本文方法\n6.0,6.2,本文方法\n1.4,1.3,基线模型\n2.6,2.2,基线模型\n3.9,3.1,基线模型\n5.0,4.2,基线模型\n5.8,5.0,基线模型", thumb: `<svg viewBox="0 0 110 62"><line x1="14" y1="50" x2="98" y2="12" stroke="#93c5fd" stroke-width="5" opacity=".45"/><line x1="14" y1="50" x2="98" y2="12" stroke="#1e56c5" stroke-width="1.4" stroke-dasharray="3 2"/><circle cx="24" cy="44" r="3" fill="#1e56c5"/><circle cx="42" cy="36" r="3" fill="#1e56c5"/><circle cx="66" cy="25" r="3" fill="#1e56c5"/><circle cx="88" cy="15" r="3" fill="#1e56c5"/><circle cx="34" cy="46" r="2.8" fill="#0f766e"/><circle cx="58" cy="36" r="2.8" fill="#0f766e"/><circle cx="82" cy="26" r="2.8" fill="#0f766e"/></svg>` },
  { id: "bubble", cat: "scatter", variant: "classic", name: "三维度气泡图", tag: "X/Y/大小", title: "精度、延迟与参数量对比", xlabel: "推理延迟 (ms)", ylabel: "准确率 (%)", csv: "延迟,准确率,参数量,系列\n12,86.4,35,轻量模型\n24,91.2,72,本文方法\n38,93.5,110,本文方法\n52,89.8,240,基线大模型\n68,92.1,320,基线大模型", thumb: `<svg viewBox="0 0 110 62"><circle cx="28" cy="40" r="6" fill="#1e56c5" opacity=".55"/><circle cx="52" cy="26" r="9" fill="#0f766e" opacity=".55"/><circle cx="76" cy="18" r="11" fill="#d97706" opacity=".55"/><circle cx="86" cy="42" r="7" fill="#7c3aed" opacity=".55"/></svg>` },
  { id: "bar_err", cat: "bar", variant: "classic", name: "误差棒柱状图", tag: "SD + 星号", title: "消融实验性能对比", xlabel: "方法组别", ylabel: "准确率 (%)", csv: "组别,均值,误差\n基线,78.4,2.8\n单轨记忆,83.2,2.2\n双轨隔离,89.6,1.8\n本文全量,94.3,1.3", thumb: `<svg viewBox="0 0 110 62"><rect x="14" y="34" width="16" height="20" rx="2" fill="#3C5488"/><rect x="38" y="26" width="16" height="28" rx="2" fill="#00A087"/><rect x="62" y="18" width="16" height="36" rx="2" fill="#E64B35"/><rect x="86" y="12" width="16" height="42" rx="2" fill="#4DBBD5"/><line x1="22" y1="29" x2="22" y2="39" stroke="#0f172a" stroke-width="1.2"/><line x1="94" y1="8" x2="94" y2="16" stroke="#0f172a" stroke-width="1.2"/></svg>` },
  { id: "hbar", cat: "bar", variant: "classic", name: "水平排序条形图", tag: "排名对比", title: "各模块耗时占比对比", xlabel: "耗时 (ms)", ylabel: "模块", csv: "模块,耗时\n视觉取帧,42\n语义检索,28\n门控校验,16\n语音播报,11", thumb: `<svg viewBox="0 0 110 62"><rect x="26" y="10" width="70" height="9" rx="2" fill="#1e56c5"/><rect x="26" y="23" width="52" height="9" rx="2" fill="#0f766e"/><rect x="26" y="36" width="36" height="9" rx="2" fill="#d97706"/><rect x="26" y="49" width="22" height="9" rx="2" fill="#64748b"/></svg>` },
  { id: "hbar_lolli", chartType: "hbar", cat: "bar", variant: "lollipop", name: "学术棒棒糖图", tag: "高清晰排序", title: "多模型综合评分排序", xlabel: "综合分", ylabel: "模型", csv: "模型,得分\n本文方法,94.2\n模型 A,88.6\n模型 B,84.1\n基线模型,78.5", thumb: `<svg viewBox="0 0 110 62"><line x1="22" y1="14" x2="92" y2="14" stroke="#1e56c5" stroke-width="2"/><circle cx="92" cy="14" r="4.5" fill="#1e56c5"/><line x1="22" y1="29" x2="76" y2="29" stroke="#0f766e" stroke-width="2"/><circle cx="76" cy="29" r="4.5" fill="#0f766e"/><line x1="22" y1="44" x2="58" y2="44" stroke="#d97706" stroke-width="2"/><circle cx="58" cy="44" r="4.5" fill="#d97706"/></svg>` },
  { id: "line_band", cat: "line", variant: "classic", name: "置信带折线图", tag: "±SD 阴影", title: "训练轮次收敛曲线", xlabel: "Epoch", ylabel: "F1 得分", csv: "轮次,本文均值,本文误差,基线均值,基线误差\n0,0.42,0.04,0.40,0.05\n10,0.68,0.03,0.58,0.04\n20,0.82,0.025,0.70,0.035\n30,0.90,0.02,0.77,0.03\n40,0.94,0.015,0.81,0.028", thumb: `<svg viewBox="0 0 110 62"><polygon points="12,48 38,32 66,20 96,13 96,21 66,28 38,40 12,54" fill="#1e56c5" opacity=".18"/><polyline points="12,51 38,36 66,24 96,17" fill="none" stroke="#1e56c5" stroke-width="2"/><polyline points="12,52 38,42 66,34 96,28" fill="none" stroke="#0f766e" stroke-width="1.6" stroke-dasharray="3 2"/></svg>` },
  { id: "area", cat: "line", variant: "classic", name: "平滑面积趋势图", tag: "渐变填充", title: "多阶段能量消耗趋势", xlabel: "时间 (h)", ylabel: "功率 (kW)", csv: "时间,光伏发电,储能输出\n0,12,18\n4,24,14\n8,42,10\n12,56,8\n16,38,16\n20,18,26", thumb: `<svg viewBox="0 0 110 62"><path d="M12,52 L12,38 L40,24 L70,14 L98,28 L98,52 Z" fill="#1e56c5" opacity=".25"/><polyline points="12,38 40,24 70,14 98,28" fill="none" stroke="#1e56c5" stroke-width="2"/></svg>` },
  { id: "area_stack", chartType: "area", cat: "line", variant: "stacked", name: "堆叠面积图", tag: "结构占比变化", title: "系统资源构成演进", xlabel: "阶段", ylabel: "占比", csv: "阶段,感知,推理,校验\n1,15,20,10\n2,22,28,14\n3,30,34,18\n4,36,42,22", thumb: `<svg viewBox="0 0 110 62"><path d="M12,54 L12,40 L55,34 L98,28 L98,54 Z" fill="#0f766e" opacity=".4"/><path d="M12,40 L55,34 L98,28 L98,14 L55,20 L12,28 Z" fill="#1e56c5" opacity=".45"/></svg>` },
  { id: "pie", cat: "pie", variant: "classic", name: "标准比例饼图", tag: "结构构成", title: "误差来源占比分析", xlabel: "", ylabel: "", csv: "类别,占比\n遮挡误判,42\n语音噪声,28\n时序错位,18\n其他,12", thumb: `<svg viewBox="0 0 110 62"><circle cx="55" cy="31" r="22" fill="#1e56c5"/><path d="M55,31 L55,9 A22,22 0 0,1 76,36 Z" fill="#0f766e"/><path d="M55,31 L76,36 A22,22 0 0,1 48,52 Z" fill="#d97706"/></svg>` },
  { id: "pie_donut", chartType: "pie", cat: "pie", variant: "donut", name: "学术圆环图", tag: "清爽中空环", title: "算力预算分配", xlabel: "", ylabel: "", csv: "模块,占比\n视觉编码,38\n符号推理,32\n本地缓存,18\n通信校验,12", thumb: `<svg viewBox="0 0 110 62"><circle cx="55" cy="31" r="20" fill="none" stroke="#1e56c5" stroke-width="9" stroke-dasharray="55 75"/><circle cx="55" cy="31" r="20" fill="none" stroke="#0f766e" stroke-width="9" stroke-dasharray="40 90" stroke-dashoffset="-55"/><circle cx="55" cy="31" r="20" fill="none" stroke="#d97706" stroke-width="9" stroke-dasharray="32 100" stroke-dashoffset="-95"/></svg>` },
  { id: "box_jitter", cat: "dist", variant: "classic", name: "箱线 + 抖动散点", tag: "顶刊标配", title: "响应延迟分布对比", xlabel: "方案", ylabel: "延迟 (ms)", csv: "基线,改进A,本文\n82,65,42\n91,70,45\n76,61,39\n88,68,48\n95,73,44\n84,64,41", thumb: `<svg viewBox="0 0 110 62"><rect x="18" y="20" width="18" height="22" fill="#dbeafe" stroke="#1e56c5"/><line x1="18" y1="31" x2="36" y2="31" stroke="#1e56c5" stroke-width="2"/><rect x="48" y="26" width="18" height="20" fill="#d1fae5" stroke="#0f766e"/><line x1="48" y1="36" x2="66" y2="36" stroke="#0f766e" stroke-width="2"/><rect x="78" y="34" width="18" height="16" fill="#ffedd5" stroke="#d97706"/><line x1="78" y1="42" x2="96" y2="42" stroke="#d97706" stroke-width="2"/></svg>` },
  { id: "violin", cat: "dist", variant: "classic", name: "小提琴分布图", tag: "核密度外形", title: "置信度分布形态", xlabel: "方法", ylabel: "分数", csv: "基线,单轨,本文\n0.61,0.74,0.88\n0.68,0.79,0.92\n0.55,0.72,0.90\n0.72,0.81,0.95\n0.64,0.76,0.91\n0.59,0.83,0.94", thumb: `<svg viewBox="0 0 110 62"><ellipse cx="28" cy="34" rx="10" ry="18" fill="#dbeafe" stroke="#1e56c5"/><ellipse cx="56" cy="30" rx="10" ry="19" fill="#d1fae5" stroke="#0f766e"/><ellipse cx="84" cy="24" rx="10" ry="17" fill="#ffedd5" stroke="#d97706"/></svg>` },
  { id: "hist_kde", cat: "dist", variant: "classic", name: "直方图 + KDE 曲线", tag: "含中位线", title: "误差残差分布", xlabel: "误差", ylabel: "密度", csv: "样本值\n1.2\n1.5\n1.8\n2.0\n2.1\n2.3\n2.4\n2.6\n2.8\n3.0\n3.4\n3.9", thumb: `<svg viewBox="0 0 110 62"><rect x="16" y="42" width="12" height="12" fill="#93c5fd"/><rect x="30" y="28" width="12" height="26" fill="#60a5fa"/><rect x="44" y="16" width="12" height="38" fill="#1e56c5"/><rect x="58" y="24" width="12" height="30" fill="#60a5fa"/><rect x="72" y="38" width="12" height="16" fill="#93c5fd"/><path d="M12,50 Q50,6 96,50" fill="none" stroke="#dc2626" stroke-width="1.6"/></svg>` },
  { id: "heatmap", cat: "matrix", variant: "classic", name: "相关 / 混淆热力矩阵", tag: "自动标值", title: "混淆矩阵 (%)", xlabel: "预测类别", ylabel: "真实类别", csv: "类,放置,遮挡,带离,误触\n放置,95,2,1,2\n遮挡,3,92,3,2\n带离,1,3,94,2\n误触,2,2,2,94", thumb: `<svg viewBox="0 0 110 62"><rect x="24" y="10" width="15" height="13" fill="#1e40af"/><rect x="40" y="10" width="15" height="13" fill="#dbeafe"/><rect x="56" y="10" width="15" height="13" fill="#eff6ff"/><rect x="24" y="24" width="15" height="13" fill="#dbeafe"/><rect x="40" y="24" width="15" height="13" fill="#1e40af"/><rect x="56" y="24" width="15" height="13" fill="#bfdbfe"/><rect x="24" y="38" width="15" height="13" fill="#eff6ff"/><rect x="40" y="38" width="15" height="13" fill="#bfdbfe"/><rect x="56" y="38" width="15" height="13" fill="#1e40af"/></svg>` },
  { id: "radar", cat: "matrix", variant: "classic", name: "多维性能雷达图", tag: "多模型综合", title: "综合能力评估", xlabel: "", ylabel: "", csv: "维度,本文方法,基线方案\n准确率,94,81\n响应速度,91,74\n隐私隔离,96,65\n抗干扰,89,72\n低功耗,88,78", thumb: `<svg viewBox="0 0 110 62"><polygon points="55,8 78,24 69,50 41,50 32,24" fill="none" stroke="#cbd5e1"/><polygon points="55,13 74,26 65,45 45,45 38,26" fill="#1e56c5" fill-opacity=".24" stroke="#1e56c5" stroke-width="1.5"/></svg>` },
  { id: "waterfall", cat: "flow", variant: "classic", name: "瀑布增减分析图", tag: "逐项贡献", title: "消融增益分解", xlabel: "阶段", ylabel: "得分 (%)", csv: "阶段,变化\n基线,72\n特征融合,+9\n门控校验,+6\n剪枝量化,-2\n最终总计,85", thumb: `<svg viewBox="0 0 110 62"><rect x="12" y="28" width="14" height="26" fill="#1e56c5"/><rect x="31" y="18" width="14" height="10" fill="#0f766e"/><rect x="50" y="12" width="14" height="6" fill="#0f766e"/><rect x="69" y="12" width="14" height="5" fill="#dc2626"/><rect x="88" y="17" width="14" height="37" fill="#1e56c5"/></svg>` },
  { id: "funnel", cat: "flow", variant: "classic", name: "漏斗筛选转化图", tag: "逐级收敛", title: "样本筛选漏斗", xlabel: "", ylabel: "", csv: "阶段,样本量\n原始采集,1000\n质量清洗,760\n精准标注,540\n人工复核,420\n最终入库,360", thumb: `<svg viewBox="0 0 110 62"><rect x="14" y="8" width="82" height="10" rx="2" fill="#1e56c5"/><rect x="24" y="21" width="62" height="10" rx="2" fill="#0f766e"/><rect x="34" y="34" width="42" height="10" rx="2" fill="#d97706"/><rect x="42" y="47" width="26" height="10" rx="2" fill="#64748b"/></svg>` },
  { id: "roc", cat: "eval", variant: "classic", name: "ROC 评估曲线", tag: "自动 AUC", title: "ROC 对比曲线", xlabel: "假阳率 (FPR)", ylabel: "真阳率 (TPR)", csv: "FPR,本文,基线\n0.00,0.00,0.00\n0.05,0.72,0.45\n0.12,0.88,0.64\n0.25,0.95,0.78\n0.50,0.98,0.89\n1.00,1.00,1.00", thumb: `<svg viewBox="0 0 110 62"><line x1="16" y1="52" x2="94" y2="10" stroke="#cbd5e1" stroke-dasharray="3 2"/><path d="M16,52 Q24,14 94,10" fill="none" stroke="#1e56c5" stroke-width="2"/><path d="M16,52 Q42,26 94,10" fill="none" stroke="#0f766e" stroke-width="1.5"/></svg>` },
  { id: "waveform", cat: "eval", variant: "classic", name: "信号 / 门控微图", tag: "门限与窗", title: "双码流门限触发", xlabel: "时间 (s)", ylabel: "变化面积", csv: "时间,幅值,门限,高亮\n0,0.08,0.38,0\n2,0.12,0.38,0\n4,0.86,0.38,1\n6,0.32,0.38,1\n8,0.14,0.38,0\n10,0.22,0.38,0\n12,0.09,0.38,0", thumb: `<svg viewBox="0 0 110 62"><rect x="36" y="10" width="24" height="42" fill="#dbeafe" opacity=".5"/><line x1="12" y1="32" x2="98" y2="32" stroke="#dc2626" stroke-dasharray="3 2"/><polyline points="12,48 30,45 44,14 58,36 74,44 98,47" fill="none" stroke="#1e56c5" stroke-width="1.8"/></svg>` },
];

let _editingChartItem = null;
let _curCat = "scatter";
let _curPresetId = "scatter";
let _lastResult = null;
let _renderTimer = null;
let _renderSeq = 0;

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

function renderChartCategoriesAndCards() {
  const catHost = document.getElementById("chartCatSidebar");
  const cardHost = document.getElementById("chartVariantGrid");
  if (catHost) {
    catHost.innerHTML = CHART_CATS.map((c) => `<button type="button" class="ch-cat-btn ${_curCat === c.id ? "active" : ""}" data-chcat="${c.id}">${c.name}</button>`).join("");
    catHost.querySelectorAll("[data-chcat]").forEach((b) => {
      b.onclick = () => {
        _curCat = b.dataset.chcat;
        const first = CHART_GALLERY.find((x) => x.cat === _curCat);
        if (first) selectChartPreset(first.id, true);
        else renderChartCategoriesAndCards();
      };
    });
  }
  if (cardHost) {
    const items = CHART_GALLERY.filter((x) => x.cat === _curCat);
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

function selectChartPreset(pid, resetData = false) {
  _curPresetId = pid;
  const p = curPreset();
  _curCat = p.cat;
  renderChartCategoriesAndCards();
  if (resetData) {
    document.getElementById("chartTitleInp").value = p.title;
    document.getElementById("chartXInp").value = p.xlabel;
    document.getElementById("chartYInp").value = p.ylabel;
    document.getElementById("chartCsvInp").value = p.csv;
  }
  scheduleChartPreview(60);
}

function readSpec() {
  const p = curPreset();
  return {
    chartType: p.chartType || p.id,
    variant: p.variant || "classic",
    palette: document.getElementById("chartPaletteSel")?.value || "npg",
    title: (document.getElementById("chartTitleInp")?.value || "").trim(),
    xlabel: (document.getElementById("chartXInp")?.value || "").trim(),
    ylabel: (document.getElementById("chartYInp")?.value || "").trim(),
    width: Math.max(180, Math.min(600, Number(document.getElementById("chartWidthInp")?.value) || 290)),
    height: Math.max(130, Math.min(460, Number(document.getElementById("chartHeightInp")?.value) || 200)),
    cleanSpines: Boolean(document.getElementById("chartChkSpines")?.checked),
    showGrid: Boolean(document.getElementById("chartChkGrid")?.checked),
    showLegend: Boolean(document.getElementById("chartChkLegend")?.checked),
    showSig: Boolean(document.getElementById("chartChkSig")?.checked),
    transparent: Boolean(document.getElementById("chartChkTrans")?.checked),
    csvData: document.getElementById("chartCsvInp")?.value || "",
  };
}

function scheduleChartPreview(delay = 180) {
  clearTimeout(_renderTimer);
  _renderTimer = setTimeout(async () => {
    const seq = ++_renderSeq;
    const box = document.getElementById("chartPreviewBox");
    if (!box) return;
    box.innerHTML = `<span class="math-empty">正在离线渲染纯矢量预览...</span>`;
    const res = await apiPost("/api/chart/render", readSpec());
    if (seq !== _renderSeq) return;
    if (!res.ok) {
      _lastResult = null;
      box.innerHTML = `<span class="math-err">${escAttr(humanError(res, "请检查数据列格式"))}</span>`;
      return;
    }
    _lastResult = res;
    box.innerHTML = res.svg;
  }, delay);
}

export function openChartModal(existingItem = null) {
  _editingChartItem = existingItem;
  const m = document.getElementById("chartModal");
  if (!m) return;
  document.getElementById("chartModalTitle").textContent = existingItem ? "编辑纯矢量科研图表" : "科研数据图表库（16 类纯矢量）";
  document.getElementById("btnChartConfirm").textContent = existingItem ? "更新图表" : "插入画布";

  if (existingItem && existingItem.chartSpec) {
    const sp = existingItem.chartSpec;
    const matched = CHART_GALLERY.find((x) => (x.chartType || x.id) === sp.chartType && (x.variant || "classic") === (sp.variant || "classic"))
      || CHART_GALLERY.find((x) => (x.chartType || x.id) === sp.chartType) || CHART_GALLERY[0];
    _curPresetId = matched.id;
    _curCat = matched.cat;
    document.getElementById("chartPaletteSel").value = sp.palette || "npg";
    document.getElementById("chartTitleInp").value = sp.title || "";
    document.getElementById("chartXInp").value = sp.xlabel || "";
    document.getElementById("chartYInp").value = sp.ylabel || "";
    document.getElementById("chartWidthInp").value = String(Math.round(existingItem.w || sp.width || 290));
    document.getElementById("chartHeightInp").value = String(Math.round(existingItem.h || sp.height || 200));
    document.getElementById("chartChkSpines").checked = sp.cleanSpines !== false;
    document.getElementById("chartChkGrid").checked = sp.showGrid !== false;
    document.getElementById("chartChkLegend").checked = sp.showLegend !== false;
    document.getElementById("chartChkSig").checked = sp.showSig !== false;
    document.getElementById("chartChkTrans").checked = Boolean(sp.transparent);
    document.getElementById("chartCsvInp").value = sp.csvData || matched.csv;
    renderChartCategoriesAndCards();
  } else {
    selectChartPreset(_curPresetId || "scatter", true);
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
  pushHistory();
  sc.addedItems.push({
    id, isAdded: true, addType: "shape", kind: "module", shapeType: "subfig_badge",
    label: `子图标号 (${letter})`, subfigLabel: `(${letter})`,
    x: 24 + existing * 42, y: 20, w: 34, h: 24,
    fillHex: "#1e56c5", fillOpacity: 0.9, strokeHex: "#1e56c5", strokeWidth: 1.5, rx: 4,
  });
  APP.selectedIds = [id];
  commitChange();
  showToast(`已插入子图标号 (${letter})`);
}

export function initChartModal() {
  ["chartTitleInp", "chartXInp", "chartYInp", "chartCsvInp"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    bindImeGuard(el);
    el.addEventListener("input", () => scheduleChartPreview(220));
  });
  ["chartPaletteSel", "chartWidthInp", "chartHeightInp", "chartChkSpines", "chartChkGrid", "chartChkLegend", "chartChkSig", "chartChkTrans"].forEach((id) => {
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
      const vw = fig.width || 900, vh = fig.height || 540;
      const id = `add_chart_${Date.now().toString(36).slice(-5)}`;
      sc.addedItems.push({
        id, isAdded: true, addType: "chart", kind: "microplot", label: spec.title || p.name,
        chartSpec: spec, svgMarkup: res.innerGroup, origW: res.rawW, origH: res.rawH,
        x: Math.round(vw / 2 - spec.width / 2), y: Math.round(vh / 2 - spec.height / 2),
        w: spec.width, h: spec.height, whiteBg: !spec.transparent, cardBorder: !spec.transparent,
      });
      APP.selectedIds = [id];
    }
    closeChartModal();
    commitChange();
    showToast("已插入纯矢量科研图表（双击可随时修改数据）");
  });
}
