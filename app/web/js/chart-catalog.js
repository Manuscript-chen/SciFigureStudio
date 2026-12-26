/* 104-Preset Offline Pure-Vector Scientific & Modeling Chart Catalog Loader */

export const CHART_CATS = [
  { id: "opt_decision", name: "国赛优化决策" },
  { id: "dyn_spatial", name: "美赛动力与空间" },
  { id: "adv_cluster", name: "顶刊复合与聚类" },
  { id: "dist_rain", name: "分布与云雨山脊" },
  { id: "corr_net", name: "相关网络与 SHAP" },
  { id: "eval_curve", name: "预测评估与曲线" },
  { id: "sens_surf", name: "敏感性与响应面" },
  { id: "ts_signal", name: "时序信号与周期" },
  { id: "cmp_rank", name: "比较排序与消融" },
  { id: "comp_flow", name: "组成径向与流向" },
];

const FALLBACK_PRESETS = [
  {
    id: "marginal_scatter", chartType: "marginal_scatter", cat: "adv_cluster", variant: "classic", w: 340, h: 300,
    name: "边际密度回归散点", tag: "ModelViz · KDE+CI",
    title: "双组观测拟合与边际分布", xlabel: "实测温度 (°C)", ylabel: "预测响应 (°C)",
    csv: "实测,预测,分组\n12.4,14.1,日间观测\n14.2,16.5,日间观测\n18.6,19.4,日间观测\n23.8,25.0,日间观测\n27.9,28.8,日间观测\n13.0,13.6,夜间观测\n17.9,17.5,夜间观测\n23.1,22.6,夜间观测\n28.6,27.9,夜间观测",
    tags: ["相关", "回归", "散点", "边际"],
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,14 Q36,4 58,14 Q74,7 88,14 Z" fill="#2b4c7e" opacity=".28"/><rect x="16" y="16" width="72" height="40" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/><line x1="20" y1="51" x2="84" y2="21" stroke="#2b4c7e" stroke-width="1.3"/></svg>`,
  },
  {
    id: "pareto_2d", chartType: "pareto_2d", cat: "opt_decision", variant: "classic", w: 340, h: 245,
    name: "帕累托最优前沿 + 膝点", tag: "国赛多目标 · 膝点",
    title: "成本与碳排放双目标帕累托前沿", xlabel: "总运营成本 (万元)", ylabel: "碳排放总量 (t)",
    csv: "成本,碳排,类型\n108,82,帕累托前沿\n123,58,帕累托前沿\n145,42,帕累托前沿\n182,34,帕累托前沿\n135,71,可行解\n156,57,可行解",
    tags: ["帕累托", "多目标", "优化", "膝点"],
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M24,16 Q42,40 96,48" fill="none" stroke="#2b4c7e" stroke-width="1.8"/><circle cx="50" cy="38" r="3.4" fill="#d95d39"/></svg>`,
  },
  {
    id: "raincloud", chartType: "raincloud", cat: "dist_rain", variant: "classic", w: 350, h: 245,
    name: "云雨秩和检验图", tag: "ModelViz · 顶刊分布",
    title: "不同处理组响应值分布与显著性检验", xlabel: "处理方案", ylabel: "响应指标",
    csv: "基线方案,单轨改进,本文全量\n32.4,54.1,76.8\n36.8,58.6,82.4\n29.5,51.2,79.1\n41.2,63.4,88.6\n35.1,56.8,84.2",
    tags: ["分布", "显著性", "云雨"],
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M36,48 Q48,40 36,28 Z" fill="#6a8d92" fill-opacity=".35" stroke="#6a8d92"/><path d="M86,40 Q99,28 86,18 Z" fill="#b77b72" fill-opacity=".35" stroke="#b77b72"/></svg>`,
  },
  {
    id: "bar_err", chartType: "bar_err", cat: "cmp_rank", variant: "classic", w: 300, h: 210,
    name: "误差棒柱状图", tag: "SD + 星号",
    title: "消融实验性能对比", xlabel: "方法组别", ylabel: "准确率 (%)",
    csv: "组别,均值,误差\n基线,78.4,2.8\n单轨记忆,83.2,2.2\n双轨隔离,89.6,1.8\n本文全量,94.3,1.3",
    tags: ["柱状", "误差棒", "消融"],
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H106" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="20" y="36" width="15" height="18" fill="#94a3b8"/><rect x="52" y="24" width="15" height="30" fill="#0f766e"/><rect x="84" y="14" width="15" height="40" fill="#1e3a5f"/></svg>`,
  },
];

const PRO_SCI_PRESETS = [
  { id: "speech_bargein", chartType: "waveform", cat: "pro_sci", variant: "classic", w: 360, h: 210, name: "多谐波语音打断波形 (480点)", tag: "高密信号 · 零sin(x)", title: "语音播报与用户打断截断波形", xlabel: "时间 (s)", ylabel: "语音幅值", defaultStyleSpec: { realisticPreset: "speech_bargein" }, csv: "", tags: ["语音", "波形", "打断", "信号", "高密"], thumb: `<svg viewBox="0 0 116 64"><path d="M12,32 L18,22 22,42 26,18 30,44 36,30 48,32 58,32 64,14 68,50 74,18 80,46 88,30 104,32" fill="none" stroke="#264873" stroke-width="1.4"/><line x1="60" y1="8" x2="60" y2="56" stroke="#dc2626" stroke-dasharray="3 2" stroke-width="1.4"/></svg>` },
  { id: "sensor_stream_burst", chartType: "waveform", cat: "pro_sci", variant: "classic", w: 360, h: 210, name: "传感器脉冲事件流 + P95 (420点)", tag: "高密时序 · 阈值", title: "多视角运动能量与事件触发流", xlabel: "时间 (s)", ylabel: "运动能量", defaultStyleSpec: { realisticPreset: "sensor_stream_burst" }, csv: "", tags: ["传感器", "脉冲", "事件", "P95", "时序"], thumb: `<svg viewBox="0 0 116 64"><path d="M12,50 L24,48 32,20 40,44 58,47 68,14 78,43 92,48 104,46" fill="none" stroke="#264873" stroke-width="1.5"/><line x1="12" y1="30" x2="104" y2="30" stroke="#dc2626" stroke-dasharray="3 2" stroke-width="1.2"/></svg>` },
  { id: "bitemporal_ledger", chartType: "scatter", cat: "pro_sci", variant: "classic", w: 340, h: 240, name: "双时间轴事件/入账散点 (180点)", tag: "双时间 · 对角线", title: "事件时刻与延迟补录双时间分布", xlabel: "事件时刻 t_e (h)", ylabel: "入账时刻 t_i (h)", defaultStyleSpec: { realisticPreset: "bitemporal_ledger" }, csv: "", tags: ["双时间", "散点", "对角线", "补录"], thumb: `<svg viewBox="0 0 116 64"><line x1="18" y1="52" x2="98" y2="12" stroke="#94a3b8" stroke-dasharray="3 2" stroke-width="1.2"/><circle cx="34" cy="40" r="2.6" fill="#264873"/><circle cx="52" cy="30" r="2.6" fill="#2d7268"/><circle cx="68" cy="20" r="2.6" fill="#e0866b"/><circle cx="80" cy="18" r="2.6" fill="#264873"/></svg>` },
  { id: "spatial_density_2d", chartType: "scatter_field_2d", cat: "pro_sci", variant: "classic", w: 350, h: 270, name: "高密空间核密度散点场 (900点)", tag: "高密流形 · 900点", title: "高密度二维空间分布场", xlabel: "空间 X", ylabel: "空间 Y", defaultStyleSpec: { realisticPreset: "spatial_density_2d" }, csv: "", tags: ["高密", "空间", "核密度", "散点场", "流形"], thumb: `<svg viewBox="0 0 116 64"><circle cx="36" cy="28" r="14" fill="#5b8fd9" fill-opacity=".35"/><circle cx="72" cy="36" r="16" fill="#4ca89a" fill-opacity=".35"/><circle cx="58" cy="22" r="9" fill="#e0866b" fill-opacity=".4"/></svg>` },
  { id: "dumbbell_paired", chartType: "dumbbell", cat: "pro_sci", variant: "classic", w: 360, h: 230, name: "基线 vs 改进配对哑铃图", tag: "顶刊对比 · 增益标", title: "基线方法与本文方案配对增益对比", xlabel: "得分 (%)", ylabel: "", defaultStyleSpec: { realisticPreset: "dumbbell_paired" }, csv: "", tags: ["哑铃", "对比", "基线", "消融", "增益"], thumb: `<svg viewBox="0 0 116 64"><line x1="30" y1="18" x2="88" y2="18" stroke="#2d7268" stroke-width="2.2"/><circle cx="30" cy="18" r="4" fill="#fff" stroke="#64748b" stroke-width="1.8"/><circle cx="88" cy="18" r="4" fill="#264873"/><line x1="38" y1="34" x2="94" y2="34" stroke="#2d7268" stroke-width="2.2"/><circle cx="38" cy="34" r="4" fill="#fff" stroke="#64748b" stroke-width="1.8"/><circle cx="94" cy="34" r="4" fill="#264873"/><line x1="24" y1="50" x2="80" y2="50" stroke="#2d7268" stroke-width="2.2"/><circle cx="24" cy="50" r="4" fill="#fff" stroke="#64748b" stroke-width="1.8"/><circle cx="80" cy="50" r="4" fill="#264873"/></svg>` },
  { id: "beeswarm_paired", chartType: "box_jitter", cat: "pro_sci", variant: "classic", w: 350, h: 230, name: "多条件逐样本蜂群分布图 (240点)", tag: "逐样本 · 240点", title: "多组实验条件逐样本分布对比", xlabel: "实验组别", ylabel: "指标值", defaultStyleSpec: { realisticPreset: "beeswarm_paired" }, csv: "", tags: ["蜂群", "分布", "箱线", "逐样本"], thumb: `<svg viewBox="0 0 116 64"><rect x="22" y="28" width="14" height="16" fill="#5b8fd9" fill-opacity=".35" stroke="#264873"/><rect x="52" y="20" width="14" height="18" fill="#4ca89a" fill-opacity=".35" stroke="#2d7268"/><rect x="82" y="14" width="14" height="16" fill="#e0866b" fill-opacity=".35" stroke="#c05a3a"/></svg>` },
  { id: "bar3d", chartType: "bar3d", cat: "pro_sci", variant: "classic", w: 380, h: 280, name: "3D 分组柱状图", tag: "三维 · 防遮挡排序", title: "3D 分组对比", xlabel: "类别", ylabel: "指标值", defaultStyleSpec: { elev: 24, azim: -56, barDx: 0.54, barDy: 0.44, cmap: "viridis" }, csv: "项,2019,2023\nA,1.3,1.6\nB,1.5,0.7\nC,1.0,0.65\nD,1.4,0.18\nE,0.7,0.14", tags: ["3D", "柱状", "美赛"], thumb: `<svg viewBox="0 0 116 64"><polygon points="22,48 34,42 34,18 22,24" fill="#3a8870"/><polygon points="48,50 60,44 60,12 48,18" fill="#c9a227"/><polygon points="74,52 86,46 86,28 74,34" fill="#2b697c"/></svg>` },
  { id: "surface3d_custom", chartType: "surface3d_custom", cat: "pro_sci", variant: "classic", w: 370, h: 280, name: "3D 连续响应曲面", tag: "三维 · 色条视角", title: "双参数三维响应曲面", xlabel: "X", ylabel: "Y", defaultStyleSpec: { elev: 28, azim: -52, cmap: "viridis", colorbar: true }, csv: "x,y\n0,0\n1,1", tags: ["3D", "曲面", "国赛"], thumb: `<svg viewBox="0 0 116 64"><path d="M16,44 Q42,10 66,30 T100,24 L94,48 Q64,54 24,52 Z" fill="#3b82f6" fill-opacity=".35" stroke="#1d4ed8" stroke-width="1.3"/></svg>` },
  { id: "contour_annotated", chartType: "contour_annotated", cat: "pro_sci", variant: "classic", w: 360, h: 265, name: "在线标值等值线图", tag: "等高线 · 色条", title: "二维等值线分布", xlabel: "X", ylabel: "Y", defaultStyleSpec: { levels: 12, filled: true, colorbar: true, cmap: "viridis" }, csv: "x,y\n0,0\n1,1", tags: ["等值线", "等高线", "国赛"], thumb: `<svg viewBox="0 0 116 64"><ellipse cx="56" cy="32" rx="40" ry="22" fill="#dbeafe" stroke="#2563eb"/><ellipse cx="56" cy="32" rx="26" ry="14" fill="#93c5fd" stroke="#1d4ed8"/><ellipse cx="56" cy="32" rx="12" ry="6" fill="#3b82f6"/></svg>` },
  { id: "scatter_field_2d", chartType: "scatter_field_2d", cat: "pro_sci", variant: "classic", w: 350, h: 275, name: "高密二维彩色点阵场", tag: "点阵 · 色条", title: "二维空间效率点阵", xlabel: "X (m)", ylabel: "Y (m)", defaultStyleSpec: { cmap: "viridis", markerSize: 18, colorbar: true }, csv: "x,y,v\n-1,0,0.8\n0,1,0.9\n1,0,0.7\n0,-1,0.6", tags: ["点阵", "散点场", "镜场"], thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="32" r="22" fill="none" stroke="#3b82f6" stroke-dasharray="3 3" stroke-width="2"/><circle cx="58" cy="32" r="13" fill="none" stroke="#f59e0b" stroke-dasharray="2 3" stroke-width="2"/><circle cx="58" cy="32" r="4" fill="#dc2626"/></svg>` },
  { id: "area3d_stacked", chartType: "area3d_stacked", cat: "pro_sci", variant: "classic", w: 370, h: 255, name: "3D 挤出堆叠面积图", tag: "立体 · 时序", title: "多区域堆叠演化", xlabel: "年份", ylabel: "指数 (%)", defaultStyleSpec: { depthX: 2.8, depthY: 48 }, csv: "Year,A,B,C,D\n1980,100,115,120,110\n1995,82,102,108,98\n2010,66,88,92,84\n2023,52,76,80,74", tags: ["3D", "面积", "堆叠"], thumb: `<svg viewBox="0 0 116 64"><polygon points="14,50 48,40 94,46 94,54 14,54" fill="#fde68a"/><polygon points="14,36 48,26 94,34 94,46 48,40 14,50" fill="#f9a8d4"/><polygon points="14,22 48,14 94,24 94,34 48,26 14,36" fill="#c084fc"/></svg>` },
  { id: "dual_axis_line", chartType: "dual_axis_line", cat: "pro_sci", variant: "classic", w: 360, h: 235, name: "双 Y 轴多系列实虚线", tag: "双轴 · 对比", title: "双指标同步对比", xlabel: "距离 (m)", ylabel: "左轴速度", defaultStyleSpec: { y2label: "右轴功率 (W/kg)" }, csv: "x,A,B\n0,5,10\n25,8,18\n50,6,14\n75,9,22\n100,7,16", tags: ["双Y轴", "折线", "阶梯"], thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H100 V10" fill="none" stroke="#64748b"/><polyline points="18,44 42,30 68,38 96,20" fill="none" stroke="#2563eb" stroke-width="1.6"/><polyline points="18,22 42,36 68,26 96,42" fill="none" stroke="#dc2626" stroke-dasharray="4 2" stroke-width="1.4"/></svg>` },
  { id: "line_gradient", chartType: "line_gradient", cat: "pro_sci", variant: "classic", w: 340, h: 225, name: "梯度渐变填充折线", tag: "聚类 · 标值", title: "指标随 K 变化", xlabel: "K", ylabel: "Score", defaultStyleSpec: { gradAlpha: 0.55, dataLabels: true }, csv: "K,Score\n2,0.41\n3,0.42\n4,0.43\n5,0.37\n6,0.38", tags: ["渐变", "折线", "肘部"], thumb: `<svg viewBox="0 0 116 64"><polygon points="20,52 20,24 54,16 96,36 96,52" fill="#fca5a5" fill-opacity=".45"/><polyline points="20,24 54,16 96,36" fill="none" stroke="#374151" stroke-width="1.8"/></svg>` },
  { id: "bar_split", chartType: "bar_split", cat: "pro_sci", variant: "classic", w: 360, h: 225, name: "阈值虚线分隔排名柱", tag: "排序 · 筛选", title: "特征重要性排序", xlabel: "特征", ylabel: "重要性", defaultStyleSpec: { splitIndex: 3, barWidth: 0.48 }, csv: "F,V\nF1,98\nF2,84\nF3,62\nF4,41\nF5,24\nF6,19", tags: ["重要性", "柱图", "阈值"], thumb: `<svg viewBox="0 0 116 64"><rect x="18" y="14" width="12" height="40" fill="#b7dca2"/><rect x="34" y="24" width="12" height="30" fill="#b7dca2"/><line x1="54" y1="10" x2="54" y2="54" stroke="#4b6b94" stroke-dasharray="3 2" stroke-width="1.4"/><rect x="62" y="38" width="12" height="16" fill="#cbd5e1"/><rect x="78" y="42" width="12" height="12" fill="#cbd5e1"/></svg>` },
  { id: "area_layered", chartType: "area_layered", cat: "pro_sci", variant: "classic", w: 340, h: 230, name: "前后叠层面积对比", tag: "Before/After", title: "优化前后分布对比", xlabel: "样本", ylabel: "指标", csv: "i,Before,After\n1,0.68,0.65\n2,0.58,0.44\n3,0.52,0.40\n4,0.44,0.35", tags: ["面积", "对比", "公平性"], thumb: `<svg viewBox="0 0 116 64"><polygon points="16,54 16,18 98,32 98,54" fill="#4472c4"/><polygon points="16,54 16,28 98,42 98,54" fill="#ed7d31"/></svg>` },
  { id: "grid_map", chartType: "grid_map", cat: "pro_sci", variant: "classic", w: 350, h: 265, name: "空间网格热力与线路图", tag: "矩阵 · 路网底图", title: "空间密度热力分布", xlabel: "经度", ylabel: "纬度", defaultStyleSpec: { cmap: "coolwarm", colorbar: true, cellNumbers: true }, csv: "c1,c2,c3,c4\n10,24,18,NaN\n35,68,42,15\n20,45,30,12", tags: ["热力", "网格", "地图"], thumb: `<svg viewBox="0 0 116 64"><rect x="16" y="10" width="84" height="44" fill="#93c5fd"/><rect x="44" y="26" width="24" height="14" fill="#fca5a5"/><polyline points="18,18 46,34 86,28" fill="none" stroke="#22c55e" stroke-width="2"/></svg>` },
  { id: "field_panel", chartType: "field_panel", cat: "pro_sci", variant: "classic", w: 330, h: 265, name: "地球物理场/流线/DEM", tag: "地形 · 洋流 · 风浪", title: "研究区标量/流线场", xlabel: "", ylabel: "", defaultStyleSpec: { mode: "streamlines", seed: 17, roiBox: [0.35, 0.30, 0.30, 0.36] }, csv: "x,y\n0,0\n1,1", tags: ["DEM", "洋流", "风场"], thumb: `<svg viewBox="0 0 116 64"><rect x="14" y="8" width="88" height="48" fill="#1e3a5f"/><path d="M18,24 Q48,14 78,28 T100,22 M18,40 Q52,50 82,36" fill="none" stroke="#38bdf8" stroke-width="1.5"/><rect x="44" y="20" width="26" height="22" fill="none" stroke="#ffffff" stroke-width="1.3"/></svg>` },
  { id: "step_timeseries", chartType: "step_timeseries", cat: "pro_sci", variant: "classic", w: 340, h: 225, name: "高密脉冲/阶梯时序", tag: "时序 · 策略", title: "功率输出时序策略", xlabel: "距离", ylabel: "功率", defaultStyleSpec: { useStep: false, lw: 0.85 }, csv: "t,Power\n0,4\n10,6.8\n20,1.2\n35,3.9\n50,7.1\n70,3.8", tags: ["时序", "脉冲", "阶梯"], thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H102" fill="none" stroke="#64748b"/><polyline points="18,34 28,34 32,14 36,48 48,34 64,16 68,36 96,34" fill="none" stroke="#2563eb" stroke-width="1.3"/></svg>` },
  { id: "multi_series_custom", chartType: "multi_series_custom", cat: "pro_sci", variant: "classic", w: 340, h: 230, name: "通用自由组合多系列图", tag: "线/柱/点混搭", title: "多系列组合分析", xlabel: "X", ylabel: "Y", csv: "x,S1,S2\n1,12,8\n2,18,14\n3,15,19\n4,24,16", tags: ["组合", "自定义", "多系列"], thumb: `<svg viewBox="0 0 116 64"><rect x="24" y="34" width="12" height="20" fill="#93c5fd"/><rect x="52" y="22" width="12" height="32" fill="#93c5fd"/><polyline points="30,30 58,18 86,26" fill="none" stroke="#dc2626" stroke-width="1.8"/></svg>` },
];

export const CHART_GALLERY = [...PRO_SCI_PRESETS, ...FALLBACK_PRESETS];

let _catalogLoaded = false;
let _catalogPromise = null;

export async function ensureChartCatalog() {
  if (_catalogLoaded) return CHART_GALLERY;
  if (_catalogPromise) return _catalogPromise;
  _catalogPromise = (async () => {
    try {
      const resp = await fetch("/assets/charts_catalog.json", { cache: "no-store" });
      if (!resp.ok) {
        console.warn(`Chart catalog fetch returned HTTP ${resp.status}; using fallback presets.`);
        return CHART_GALLERY;
      }
      const data = await resp.json();
      if (Array.isArray(data?.categories) && data.categories.length) {
        CHART_CATS.splice(0, CHART_CATS.length, { id: "pro_sci", name: "顶刊/数模高阶图" }, ...data.categories);
      }
      if (Array.isArray(data?.presets) && data.presets.length) {
        CHART_GALLERY.splice(0, CHART_GALLERY.length, ...PRO_SCI_PRESETS, ...data.presets);
        _catalogLoaded = true;
      }
    } catch (err) {
      console.warn("Failed to load /assets/charts_catalog.json; keeping fallback presets:", err);
    } finally {
      _catalogPromise = null;
    }
    return CHART_GALLERY;
  })();
  return _catalogPromise;
}
