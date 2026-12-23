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
  { id: "scatter", cat: "scatter", variant: "classic", name: "散点线性拟合", tag: "自动 R²", title: "预测值与实测值相关性", xlabel: "实测指标", ylabel: "模型预测", csv: "X,Y,分组\n1.2,1.6,本文方法\n2.1,2.5,本文方法\n3.0,3.4,本文方法\n4.1,4.3,本文方法\n5.1,5.4,本文方法\n6.0,6.2,本文方法\n1.4,1.3,基线模型\n2.6,2.2,基线模型\n3.9,3.1,基线模型\n5.0,4.2,基线模型\n5.8,5.0,基线模型", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><polygon points="22,49 98,13 98,21 22,53" fill="#1e3a5f" opacity=".12"/><line x1="22" y1="51" x2="98" y2="17" stroke="#1e3a5f" stroke-width="1.3" stroke-dasharray="3 2"/><circle cx="28" cy="46" r="2.6" fill="#1e3a5f"/><circle cx="46" cy="38" r="2.6" fill="#1e3a5f"/><circle cx="68" cy="28" r="2.6" fill="#1e3a5f"/><circle cx="90" cy="19" r="2.6" fill="#1e3a5f"/><rect x="35" y="45" width="4.4" height="4.4" fill="#0f766e"/><rect x="57" y="36" width="4.4" height="4.4" fill="#0f766e"/><rect x="81" y="27" width="4.4" height="4.4" fill="#0f766e"/></svg>` },
  { id: "bubble", cat: "scatter", variant: "classic", name: "三维度气泡图", tag: "X/Y/大小", title: "精度、延迟与参数量对比", xlabel: "推理延迟 (ms)", ylabel: "准确率 (%)", csv: "延迟,准确率,参数量,系列\n12,86.4,35,轻量模型\n24,91.2,72,本文方法\n38,93.5,110,本文方法\n52,89.8,240,基线大模型\n68,92.1,320,基线大模型", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="32" x2="102" y2="32" stroke="#e2e8f0" stroke-dasharray="2 2"/><circle cx="32" cy="40" r="5.5" fill="#1e3a5f" fill-opacity=".28" stroke="#1e3a5f" stroke-width="1.2"/><circle cx="54" cy="28" r="8.5" fill="#0f766e" fill-opacity=".28" stroke="#0f766e" stroke-width="1.2"/><circle cx="78" cy="21" r="10" fill="#c85a32" fill-opacity=".26" stroke="#c85a32" stroke-width="1.2"/><circle cx="90" cy="42" r="6" fill="#3b4992" fill-opacity=".26" stroke="#3b4992" stroke-width="1.2"/></svg>` },
  { id: "bar_err", cat: "bar", variant: "classic", name: "误差棒柱状图", tag: "SD + 星号", title: "消融实验性能对比", xlabel: "方法组别", ylabel: "准确率 (%)", csv: "组别,均值,误差\n基线,78.4,2.8\n单轨记忆,83.2,2.2\n双轨隔离,89.6,1.8\n本文全量,94.3,1.3", thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H106" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="20" y="36" width="15" height="18" rx="1.5" fill="#94a3b8"/><rect x="42" y="28" width="15" height="26" rx="1.5" fill="#3b4992"/><rect x="64" y="21" width="15" height="33" rx="1.5" fill="#0f766e"/><rect x="86" y="14" width="15" height="40" rx="1.5" fill="#1e3a5f"/><path d="M27.5,31v10M24.5,31h6M93.5,10v8M90.5,10h6" stroke="#111827" stroke-width="1.1"/></svg>` },
  { id: "hbar", cat: "bar", variant: "classic", name: "水平排序条形图", tag: "排名对比", title: "各模块耗时占比对比", xlabel: "耗时 (ms)", ylabel: "模块", csv: "模块,耗时\n视觉取帧,42\n语义检索,28\n门控校验,16\n语音播报,11", thumb: `<svg viewBox="0 0 116 64"><line x1="22" y1="8" x2="22" y2="56" stroke="#94a3b8" stroke-width="1"/><rect x="22" y="11" width="76" height="8" rx="1.5" fill="#1e3a5f"/><rect x="22" y="23" width="56" height="8" rx="1.5" fill="#0f766e"/><rect x="22" y="35" width="38" height="8" rx="1.5" fill="#c85a32"/><rect x="22" y="47" width="24" height="8" rx="1.5" fill="#94a3b8"/></svg>` },
  { id: "hbar_lolli", chartType: "hbar", cat: "bar", variant: "lollipop", name: "学术棒棒糖图", tag: "高清晰排序", title: "多模型综合评分排序", xlabel: "综合分", ylabel: "模型", csv: "模型,得分\n本文方法,94.2\n模型 A,88.6\n模型 B,84.1\n基线模型,78.5", thumb: `<svg viewBox="0 0 116 64"><line x1="20" y1="10" x2="20" y2="54" stroke="#94a3b8" stroke-width="1"/><line x1="20" y1="16" x2="96" y2="16" stroke="#1e3a5f" stroke-width="1.8"/><circle cx="96" cy="16" r="4" fill="#1e3a5f"/><line x1="20" y1="32" x2="78" y2="32" stroke="#0f766e" stroke-width="1.8"/><circle cx="78" cy="32" r="4" fill="#0f766e"/><line x1="20" y1="48" x2="58" y2="48" stroke="#c85a32" stroke-width="1.8"/><circle cx="58" cy="48" r="4" fill="#c85a32"/></svg>` },
  { id: "line_band", cat: "line", variant: "classic", name: "置信带折线图", tag: "±SD 阴影", title: "训练轮次收敛曲线", xlabel: "Epoch", ylabel: "F1 得分", csv: "轮次,本文均值,本文误差,基线均值,基线误差\n0,0.42,0.04,0.40,0.05\n10,0.68,0.03,0.58,0.04\n20,0.82,0.025,0.70,0.035\n30,0.90,0.02,0.77,0.03\n40,0.94,0.015,0.81,0.028", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><polygon points="20,46 46,32 74,20 100,14 100,22 74,28 46,39 20,51" fill="#1e3a5f" opacity=".16"/><polyline points="20,48 46,35 74,24 100,18" fill="none" stroke="#1e3a5f" stroke-width="1.8"/><polyline points="20,50 46,42 74,35 100,29" fill="none" stroke="#c85a32" stroke-width="1.5" stroke-dasharray="3 2"/></svg>` },
  { id: "area", cat: "line", variant: "classic", name: "平滑面积趋势图", tag: "半透层次", title: "多阶段能量消耗趋势", xlabel: "时间 (h)", ylabel: "功率 (kW)", csv: "时间,光伏发电,储能输出\n0,12,18\n4,24,14\n8,42,10\n12,56,8\n16,38,16\n20,18,26", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M18,54 L18,40 L44,26 L72,16 L100,30 L100,54 Z" fill="#1e3a5f" opacity=".2"/><polyline points="18,40 44,26 72,16 100,30" fill="none" stroke="#1e3a5f" stroke-width="1.8"/></svg>` },
  { id: "area_stack", chartType: "area", cat: "line", variant: "stacked", name: "堆叠面积图", tag: "结构演进", title: "系统资源构成演进", xlabel: "阶段", ylabel: "占比", csv: "阶段,感知,推理,校验\n1,15,20,10\n2,22,28,14\n3,30,34,18\n4,36,42,22", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M18,54 L18,40 L60,34 L100,28 L100,54 Z" fill="#0f766e" opacity=".32"/><path d="M18,40 L60,34 L100,28 L100,15 L60,21 L18,28 Z" fill="#1e3a5f" opacity=".36"/></svg>` },
  { id: "pie", cat: "pie", variant: "classic", name: "标准比例饼图", tag: "结构构成", title: "误差来源占比分析", xlabel: "", ylabel: "", csv: "类别,占比\n遮挡误判,42\n语音噪声,28\n时序错位,18\n其他,12", thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="32" r="21" fill="#1e3a5f"/><path d="M58,32 L58,11 A21,21 0 0,1 78,37 Z" fill="#0f766e"/><path d="M58,32 L78,37 A21,21 0 0,1 51,52 Z" fill="#c85a32"/></svg>` },
  { id: "pie_donut", chartType: "pie", cat: "pie", variant: "donut", name: "学术圆环图", tag: "清爽中空环", title: "算力预算分配", xlabel: "", ylabel: "", csv: "模块,占比\n视觉编码,38\n符号推理,32\n本地缓存,18\n通信校验,12", thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="32" r="19" fill="none" stroke="#1e3a5f" stroke-width="8" stroke-dasharray="52 75"/><circle cx="58" cy="32" r="19" fill="none" stroke="#0f766e" stroke-width="8" stroke-dasharray="38 90" stroke-dashoffset="-52"/><circle cx="58" cy="32" r="19" fill="none" stroke="#c85a32" stroke-width="8" stroke-dasharray="30 100" stroke-dashoffset="-90"/></svg>` },
  { id: "box_jitter", cat: "dist", variant: "classic", name: "箱线 + 抖动散点", tag: "顶刊标配", title: "响应延迟分布对比", xlabel: "方案", ylabel: "延迟 (ms)", csv: "基线,改进A,本文\n82,65,42\n91,70,45\n76,61,39\n88,68,48\n95,73,44\n84,64,41", thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="24" y="20" width="16" height="20" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.2"/><line x1="24" y1="30" x2="40" y2="30" stroke="#1e3a5f" stroke-width="1.8"/><rect x="52" y="26" width="16" height="19" fill="#edf8f6" stroke="#0f766e" stroke-width="1.2"/><line x1="52" y1="36" x2="68" y2="36" stroke="#0f766e" stroke-width="1.8"/><rect x="80" y="34" width="16" height="15" fill="#fdf3ee" stroke="#c85a32" stroke-width="1.2"/><line x1="80" y1="42" x2="96" y2="42" stroke="#c85a32" stroke-width="1.8"/></svg>` },
  { id: "violin", cat: "dist", variant: "classic", name: "小提琴分布图", tag: "核密度外形", title: "置信度分布形态", xlabel: "方法", ylabel: "分数", csv: "基线,单轨,本文\n0.61,0.74,0.88\n0.68,0.79,0.92\n0.55,0.72,0.90\n0.72,0.81,0.95\n0.64,0.76,0.91\n0.59,0.83,0.94", thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><ellipse cx="32" cy="34" rx="9" ry="16" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.2"/><ellipse cx="58" cy="30" rx="9" ry="17" fill="#edf8f6" stroke="#0f766e" stroke-width="1.2"/><ellipse cx="84" cy="24" rx="9" ry="15" fill="#fdf3ee" stroke="#c85a32" stroke-width="1.2"/></svg>` },
  { id: "hist_kde", cat: "dist", variant: "classic", name: "直方图 + KDE 曲线", tag: "含中位线", title: "误差残差分布", xlabel: "误差", ylabel: "密度", csv: "样本值\n1.2\n1.5\n1.8\n2.0\n2.1\n2.3\n2.4\n2.6\n2.8\n3.0\n3.4\n3.9", thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="20" y="42" width="11" height="12" fill="#cbd5e1"/><rect x="33" y="29" width="11" height="25" fill="#93b0d4"/><rect x="46" y="17" width="11" height="37" fill="#1e3a5f"/><rect x="59" y="25" width="11" height="29" fill="#93b0d4"/><rect x="72" y="38" width="11" height="16" fill="#cbd5e1"/><path d="M16,52 Q52,8 96,52" fill="none" stroke="#c85a32" stroke-width="1.6"/></svg>` },
  { id: "heatmap", cat: "matrix", variant: "classic", name: "相关 / 混淆热力矩阵", tag: "自动标值", title: "混淆矩阵 (%)", xlabel: "预测类别", ylabel: "真实类别", csv: "类,放置,遮挡,带离,误触\n放置,95,2,1,2\n遮挡,3,92,3,2\n带离,1,3,94,2\n误触,2,2,2,94", thumb: `<svg viewBox="0 0 116 64"><rect x="28" y="11" width="16" height="13" fill="#1e3a5f"/><rect x="46" y="11" width="16" height="13" fill="#dbe5f0"/><rect x="64" y="11" width="16" height="13" fill="#eff4fa"/><rect x="28" y="26" width="16" height="13" fill="#dbe5f0"/><rect x="46" y="26" width="16" height="13" fill="#1e3a5f"/><rect x="64" y="26" width="16" height="13" fill="#b7cae0"/><rect x="28" y="41" width="16" height="13" fill="#eff4fa"/><rect x="46" y="41" width="16" height="13" fill="#b7cae0"/><rect x="64" y="41" width="16" height="13" fill="#1e3a5f"/></svg>` },
  { id: "radar", cat: "matrix", variant: "classic", name: "多维性能雷达图", tag: "多模型综合", title: "综合能力评估", xlabel: "", ylabel: "", csv: "维度,本文方法,基线方案\n准确率,94,81\n响应速度,91,74\n隐私隔离,96,65\n抗干扰,89,72\n低功耗,88,78", thumb: `<svg viewBox="0 0 116 64"><polygon points="58,8 82,25 73,52 43,52 34,25" fill="none" stroke="#cbd5e1"/><polygon points="58,14 77,27 69,46 47,46 40,27" fill="#1e3a5f" fill-opacity=".2" stroke="#1e3a5f" stroke-width="1.4"/></svg>` },
  { id: "waterfall", cat: "flow", variant: "classic", name: "瀑布增减分析图", tag: "逐项贡献", title: "消融增益分解", xlabel: "阶段", ylabel: "得分 (%)", csv: "阶段,变化\n基线,72\n特征融合,+9\n门控校验,+6\n剪枝量化,-2\n最终总计,85", thumb: `<svg viewBox="0 0 116 64"><path d="M12,54 H106" stroke="#94a3b8" stroke-width="1"/><rect x="16" y="28" width="14" height="26" fill="#475569"/><rect x="34" y="18" width="14" height="10" fill="#0f766e"/><rect x="52" y="12" width="14" height="6" fill="#0f766e"/><rect x="70" y="12" width="14" height="5" fill="#c85a32"/><rect x="88" y="17" width="14" height="37" fill="#1e3a5f"/></svg>` },
  { id: "funnel", cat: "flow", variant: "classic", name: "漏斗筛选转化图", tag: "逐级收敛", title: "样本筛选漏斗", xlabel: "", ylabel: "", csv: "阶段,样本量\n原始采集,1000\n质量清洗,760\n精准标注,540\n人工复核,420\n最终入库,360", thumb: `<svg viewBox="0 0 116 64"><rect x="16" y="9" width="84" height="10" rx="2" fill="#1e3a5f"/><rect x="26" y="22" width="64" height="10" rx="2" fill="#0f766e"/><rect x="36" y="35" width="44" height="10" rx="2" fill="#c85a32"/><rect x="44" y="48" width="28" height="10" rx="2" fill="#64748b"/></svg>` },
  { id: "roc", cat: "eval", variant: "classic", name: "ROC 评估曲线", tag: "自动 AUC", title: "ROC 对比曲线", xlabel: "假阳率 (FPR)", ylabel: "真阳率 (TPR)", csv: "FPR,本文,基线\n0.00,0.00,0.00\n0.05,0.72,0.45\n0.12,0.88,0.64\n0.25,0.95,0.78\n0.50,0.98,0.89\n1.00,1.00,1.00", thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H102" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="54" x2="98" y2="12" stroke="#cbd5e1" stroke-dasharray="3 2"/><path d="M16,54 Q24,14 98,12" fill="none" stroke="#1e3a5f" stroke-width="1.8"/><path d="M16,54 Q42,28 98,12" fill="none" stroke="#0f766e" stroke-width="1.4"/></svg>` },
  { id: "waveform", cat: "eval", variant: "classic", name: "信号 / 门控微图", tag: "门限与窗", title: "双码流门限触发", xlabel: "时间 (s)", ylabel: "变化面积", csv: "时间,幅值,门限,高亮\n0,0.08,0.38,0\n2,0.12,0.38,0\n4,0.86,0.38,1\n6,0.32,0.38,1\n8,0.14,0.38,0\n10,0.22,0.38,0\n12,0.09,0.38,0", thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="38" y="12" width="24" height="42" fill="#eff4fa"/><line x1="14" y1="32" x2="102" y2="32" stroke="#c85a32" stroke-dasharray="3 2"/><polyline points="14,48 32,45 46,15 60,36 76,44 102,47" fill="none" stroke="#1e3a5f" stroke-width="1.6"/></svg>` },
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
