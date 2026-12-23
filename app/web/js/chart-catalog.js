/* 28-Type Publication Scientific Chart Catalog (31 Presets, incl. 12 ModelViz Top-Journal Compound Archetypes) */

export const CHART_CATS = [
  { id: "adv_reg", name: "顶刊复合与聚类" },
  { id: "dist", name: "分布与云雨山脊" },
  { id: "matrix", name: "相关网络与热图" },
  { id: "eval", name: "评估响应与信号" },
  { id: "radial", name: "径向三元与饼环" },
  { id: "scatter", name: "散点与气泡" },
  { id: "bar", name: "柱形与条形" },
  { id: "line", name: "时序双轴与面积" },
  { id: "flow", name: "瀑布与漏斗" },
];

export const CHART_GALLERY = [
  // --- 1. ModelViz Compound Regression & Ordination ---
  {
    id: "marginal_scatter", cat: "adv_reg", variant: "classic", w: 340, h: 300,
    name: "边际密度回归散点", tag: "ModelViz · KDE+CI",
    title: "双组观测拟合与边际分布", xlabel: "实测温度 (°C)", ylabel: "预测响应 (°C)",
    csv: "实测,预测,分组\n12.4,14.1,日间观测\n14.2,16.5,日间观测\n15.8,17.2,日间观测\n17.1,18.9,日间观测\n18.6,19.4,日间观测\n19.5,21.2,日间观测\n21.0,22.4,日间观测\n22.3,23.1,日间观测\n23.8,25.0,日间观测\n25.2,26.1,日间观测\n26.4,27.6,日间观测\n27.9,28.8,日间观测\n29.1,29.5,日间观测\n13.0,13.6,夜间观测\n14.8,15.0,夜间观测\n16.2,16.4,夜间观测\n17.9,17.5,夜间观测\n19.1,18.8,夜间观测\n20.4,20.2,夜间观测\n21.8,21.0,夜间观测\n23.1,22.6,夜间观测\n24.5,23.8,夜间观测\n25.8,25.1,夜间观测\n27.2,26.4,夜间观测\n28.6,27.9,夜间观测",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,14 Q36,4 58,14 Q74,7 88,14 Z" fill="#2b4c7e" opacity=".28"/><path d="M90,18 Q103,32 90,54 Z" fill="#0f8b8d" opacity=".28"/><rect x="16" y="16" width="72" height="40" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/><line x1="20" y1="51" x2="84" y2="21" stroke="#2b4c7e" stroke-width="1.3"/><line x1="20" y1="53" x2="84" y2="26" stroke="#0f8b8d" stroke-width="1.2"/><circle cx="28" cy="47" r="2.2" fill="#2b4c7e"/><circle cx="44" cy="39" r="2.2" fill="#2b4c7e"/><circle cx="62" cy="31" r="2.2" fill="#2b4c7e"/><circle cx="78" cy="24" r="2.2" fill="#2b4c7e"/><rect x="34" y="45" width="3.8" height="3.8" fill="#0f8b8d"/><rect x="54" y="37" width="3.8" height="3.8" fill="#0f8b8d"/><rect x="72" y="29" width="3.8" height="3.8" fill="#0f8b8d"/></svg>`,
  },
  {
    id: "pcoa_ellipse", cat: "adv_reg", variant: "classic", w: 340, h: 300,
    name: "聚类置信椭圆 + 边际", tag: "ModelViz · PCoA",
    title: "多组群落排序与 95% 置信椭圆", xlabel: "PCoA 1 (42.6%)", ylabel: "PCoA 2 (26.4%)",
    csv: "PC1,PC2,分组\n-0.18,0.12,冷温带\n-0.14,0.16,冷温带\n-0.21,0.08,冷温带\n-0.11,0.10,冷温带\n-0.16,0.05,冷温带\n-0.09,0.14,冷温带\n-0.15,0.11,冷温带\n0.02,-0.04,亚热带\n0.06,-0.08,亚热带\n-0.01,-0.10,亚热带\n0.09,-0.02,亚热带\n0.04,-0.12,亚热带\n0.08,-0.06,亚热带\n0.03,-0.01,亚热带\n0.16,0.08,热带组\n0.20,0.12,热带组\n0.13,0.05,热带组\n0.22,0.06,热带组\n0.18,0.15,热带组\n0.15,0.11,热带组\n0.24,0.10,热带组",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,14 Q34,4 50,14 Z" fill="#6a8d92" opacity=".32"/><path d="M52,14 Q70,5 86,14 Z" fill="#c9a66b" opacity=".32"/><path d="M90,18 Q103,32 90,46 Z" fill="#b77b72" opacity=".32"/><rect x="16" y="16" width="72" height="40" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/><ellipse cx="34" cy="30" rx="14" ry="10" fill="#6a8d92" fill-opacity=".22" stroke="#6a8d92" stroke-width="1"/><ellipse cx="56" cy="42" rx="14" ry="9" fill="#c9a66b" fill-opacity=".24" stroke="#c9a66b" stroke-width="1"/><ellipse cx="74" cy="28" rx="11" ry="9" fill="#b77b72" fill-opacity=".22" stroke="#b77b72" stroke-width="1"/></svg>`,
  },

  // --- 2. Distribution, Raincloud & Ridgeline ---
  {
    id: "raincloud", cat: "dist", variant: "classic", w: 350, h: 245,
    name: "云雨秩和检验图", tag: "ModelViz · 顶刊分布",
    title: "不同处理组响应值分布与显著性检验", xlabel: "处理方案", ylabel: "响应指标 (g/kg)",
    csv: "基线方案,单轨改进,本文全量\n32.4,54.1,76.8\n36.8,58.6,82.4\n29.5,51.2,79.1\n41.2,63.4,88.6\n35.1,56.8,84.2\n38.6,61.0,91.5\n31.0,49.8,74.9\n44.5,66.2,86.3\n34.2,55.4,81.0\n39.8,59.7,89.4\n28.4,52.9,77.6\n37.5,60.3,85.8",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M34,15 H84" stroke="#b91c1c" stroke-width="1"/><text x="59" y="13" text-anchor="middle" font-size="8" fill="#b91c1c">****</text><path d="M36,48 Q48,40 36,28 Z" fill="#6a8d92" fill-opacity=".35" stroke="#6a8d92" stroke-width="1"/><rect x="29" y="34" width="5" height="10" fill="#6a8d92" fill-opacity=".6"/><circle cx="24" cy="39" r="1.5" fill="#6a8d92"/><path d="M86,40 Q99,28 86,18 Z" fill="#b77b72" fill-opacity=".35" stroke="#b77b72" stroke-width="1"/><rect x="79" y="25" width="5" height="10" fill="#b77b72" fill-opacity=".6"/><circle cx="74" cy="30" r="1.5" fill="#b77b72"/></svg>`,
  },
  {
    id: "ridgeline", cat: "dist", variant: "classic", w: 350, h: 255,
    name: "山脊密度分布图", tag: "ModelViz · 多组核密",
    title: "多气候带指标分布演进山脊图", xlabel: "综合响应指数", ylabel: "",
    csv: "极地,寒带,干旱,温带,热带\n0.2,0.5,-1.2,0.4,1.6\n0.5,0.2,-0.8,0.8,2.1\n0.8,0.7,-0.4,0.6,2.4\n0.4,0.4,0.1,1.1,1.9\n1.1,0.9,0.5,0.9,2.8\n0.6,0.1,-1.5,0.2,1.4\n0.9,0.6,-0.2,1.3,2.2\n0.3,0.3,0.9,0.7,3.1\n1.4,1.1,1.2,1.5,2.6\n0.7,0.5,-0.6,1.0,1.8\n0.5,0.8,0.3,0.5,2.3\n1.0,0.4,-1.0,1.2,2.0",
    thumb: `<svg viewBox="0 0 116 64"><line x1="56" y1="6" x2="56" y2="56" stroke="#cbd5e1" stroke-dasharray="2 2"/><path d="M16,20 Q46,6 76,20 Z" fill="#6a8d92" opacity=".55"/><path d="M16,32 Q52,16 84,32 Z" fill="#c9a66b" opacity=".55"/><path d="M16,44 Q64,28 96,44 Z" fill="#8c9d82" opacity=".55"/><path d="M16,56 Q72,40 104,56 Z" fill="#b77b72" opacity=".58"/></svg>`,
  },
  {
    id: "box_jitter", cat: "dist", variant: "classic", w: 300, h: 210,
    name: "箱线 + 抖动散点", tag: "顶刊标配",
    title: "响应延迟分布对比", xlabel: "方案", ylabel: "延迟 (ms)",
    csv: "基线,改进A,本文\n82,65,42\n91,70,45\n76,61,39\n88,68,48\n95,73,44\n84,64,41",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="24" y="20" width="16" height="20" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.2"/><line x1="24" y1="30" x2="40" y2="30" stroke="#1e3a5f" stroke-width="1.8"/><rect x="52" y="26" width="16" height="19" fill="#edf8f6" stroke="#0f766e" stroke-width="1.2"/><line x1="52" y1="36" x2="68" y2="36" stroke="#0f766e" stroke-width="1.8"/><rect x="80" y="34" width="16" height="15" fill="#fdf3ee" stroke="#c85a32" stroke-width="1.2"/><line x1="80" y1="42" x2="96" y2="42" stroke="#c85a32" stroke-width="1.8"/></svg>`,
  },
  {
    id: "violin", cat: "dist", variant: "classic", w: 300, h: 210,
    name: "小提琴分布图", tag: "核密度外形",
    title: "置信度分布形态", xlabel: "方法", ylabel: "分数",
    csv: "基线,单轨,本文\n0.61,0.74,0.88\n0.68,0.79,0.92\n0.55,0.72,0.90\n0.72,0.81,0.95\n0.64,0.76,0.91\n0.59,0.83,0.94",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><ellipse cx="32" cy="34" rx="9" ry="16" fill="#eff4fa" stroke="#1e3a5f" stroke-width="1.2"/><ellipse cx="58" cy="30" rx="9" ry="17" fill="#edf8f6" stroke="#0f766e" stroke-width="1.2"/><ellipse cx="84" cy="24" rx="9" ry="15" fill="#fdf3ee" stroke="#c85a32" stroke-width="1.2"/></svg>`,
  },
  {
    id: "hist_kde", cat: "dist", variant: "classic", w: 300, h: 210,
    name: "直方图 + KDE 曲线", tag: "含中位线",
    title: "误差残差分布", xlabel: "残差误差", ylabel: "概率密度",
    csv: "残差\n0.8\n1.1\n1.3\n1.4\n1.6\n1.7\n1.8\n1.9\n2.0\n2.0\n2.1\n2.1\n2.2\n2.2\n2.3\n2.3\n2.4\n2.4\n2.5\n2.6\n2.7\n2.8\n2.9\n3.1\n3.3\n3.5\n3.8\n4.1",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="20" y="42" width="11" height="12" fill="#cbd5e1"/><rect x="33" y="29" width="11" height="25" fill="#93b0d4"/><rect x="46" y="17" width="11" height="37" fill="#1e3a5f"/><rect x="59" y="25" width="11" height="29" fill="#93b0d4"/><rect x="72" y="38" width="11" height="16" fill="#cbd5e1"/><path d="M16,52 Q52,8 96,52" fill="none" stroke="#c85a32" stroke-width="1.6"/></svg>`,
  },

  // --- 3. Correlation, Mantel Network, Chord & Radar ---
  {
    id: "mantel_corr", cat: "matrix", variant: "classic", w: 380, h: 300,
    name: "三角热图 + Mantel 网络", tag: "ModelViz · 顶刊相关",
    title: "环境因子相关矩阵与 Mantel 关联网络", xlabel: "", ylabel: "",
    csv: "特征,温度,湿度,光照,碳通量,氮含量,酸碱度,目标 S1,目标 S2,目标 S3\n温度,1.00,-0.62,0.78,0.45,0.22,-0.38,0.58,0.24,0.12\n湿度,-0.62,1.00,-0.54,0.32,0.68,0.41,0.36,0.55,0.18\n光照,0.78,-0.54,1.00,0.82,0.18,-0.25,0.64,0.15,0.34\n碳通量,0.45,0.32,0.82,1.00,0.56,-0.14,0.52,0.42,0.59\n氮含量,0.22,0.68,0.18,0.56,1.00,0.76,0.19,0.61,0.46\n酸碱度,-0.38,0.41,-0.25,-0.14,0.76,1.00,0.14,0.38,0.54",
    thumb: `<svg viewBox="0 0 116 64"><rect x="18" y="22" width="10" height="10" fill="#8c510a" opacity=".75"/><rect x="18" y="33" width="10" height="10" fill="#01665e" opacity=".8"/><rect x="29" y="33" width="10" height="10" fill="#5ab4ac" opacity=".7"/><rect x="18" y="44" width="10" height="10" fill="#dfc27d"/><rect x="29" y="44" width="10" height="10" fill="#35978f"/><rect x="40" y="44" width="10" height="10" fill="#01665e"/><circle cx="23" cy="16" r="2.8" fill="#0f8b8d"/><circle cx="34" cy="27" r="2.8" fill="#0f8b8d"/><circle cx="45" cy="38" r="2.8" fill="#0f8b8d"/><circle cx="56" cy="49" r="2.8" fill="#0f8b8d"/><path d="M23,16 Q56,8 84,18 M34,27 Q62,18 84,18 M45,38 Q72,30 94,38" fill="none" stroke="#9a5b13" stroke-width="1.2"/><path d="M56,49 Q78,42 94,38" fill="none" stroke="#35978f" stroke-width="1.2"/><circle cx="84" cy="18" r="3.4" fill="#2b7a78"/><circle cx="94" cy="38" r="3.4" fill="#2b7a78"/></svg>`,
  },
  {
    id: "chord_network", cat: "matrix", variant: "classic", w: 360, h: 300,
    name: "SHAP 特征交互环网", tag: "ModelViz · 双色标",
    title: "特征重要度与成对交互强度环网", xlabel: "", ylabel: "",
    csv: "特征,重要度,温度,湿度,辐射,风速,气压,植被,海拔,坡度\n温度,24.5,0,0.82,1.65,0.34,0.48,0.92,1.42,0.28\n湿度,21.0,0.82,0,0.74,0.56,0.30,1.58,0.65,0.44\n辐射,19.4,1.65,0.74,0,0.22,0.35,1.25,0.88,0.96\n风速,12.8,0.34,0.56,0.22,0,0.72,0.38,0.62,0.51\n气压,10.2,0.48,0.30,0.35,0.72,0,0.24,1.35,0.20\n植被,23.2,0.92,1.58,1.25,0.38,0.24,0,0.78,1.10\n海拔,18.6,1.42,0.65,0.88,0.62,1.35,0.78,0,1.24\n坡度,14.1,0.28,0.44,0.96,0.51,0.20,1.10,1.24,0",
    thumb: `<svg viewBox="0 0 116 64"><path d="M58,10 Q58,32 80,32 M58,10 Q58,32 36,32 M80,32 Q58,32 45,51 M36,32 Q58,32 71,51" fill="none" stroke="#6a51a3" stroke-width="1.4" opacity=".75"/><circle cx="58" cy="10" r="4.5" fill="#1b7837"/><circle cx="80" cy="32" r="4" fill="#41ab5d"/><circle cx="71" cy="51" r="3.6" fill="#74c476"/><circle cx="45" cy="51" r="4.2" fill="#238b45"/><circle cx="36" cy="32" r="3.4" fill="#a1d99b"/><rect x="98" y="10" width="5" height="18" fill="#6a51a3"/><rect x="98" y="34" width="5" height="18" fill="#238b45"/></svg>`,
  },
  {
    id: "heatmap", cat: "matrix", variant: "classic", w: 300, h: 220,
    name: "相关 / 混淆热力矩阵", tag: "自动标值",
    title: "混淆矩阵 (%)", xlabel: "预测类别", ylabel: "真实类别",
    csv: "类,放置,遮挡,带离,误触\n放置,95,2,1,2\n遮挡,3,92,3,2\n带离,1,3,94,2\n误触,2,2,2,94",
    thumb: `<svg viewBox="0 0 116 64"><rect x="28" y="11" width="16" height="13" fill="#1e3a5f"/><rect x="46" y="11" width="16" height="13" fill="#dbe5f0"/><rect x="64" y="11" width="16" height="13" fill="#eff4fa"/><rect x="28" y="26" width="16" height="13" fill="#dbe5f0"/><rect x="46" y="26" width="16" height="13" fill="#1e3a5f"/><rect x="64" y="26" width="16" height="13" fill="#b7cae0"/><rect x="28" y="41" width="16" height="13" fill="#eff4fa"/><rect x="46" y="41" width="16" height="13" fill="#b7cae0"/><rect x="64" y="41" width="16" height="13" fill="#1e3a5f"/></svg>`,
  },
  {
    id: "radar", cat: "matrix", variant: "classic", w: 300, h: 240,
    name: "多维性能雷达图", tag: "多模型综合",
    title: "综合能力评估", xlabel: "", ylabel: "",
    csv: "维度,本文方法,基线方案\n准确率,94,81\n响应速度,91,74\n隐私隔离,96,65\n抗干扰,89,72\n低功耗,88,78",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="58,8 82,25 73,52 43,52 34,25" fill="none" stroke="#cbd5e1"/><polygon points="58,14 77,27 69,46 47,46 40,27" fill="#1e3a5f" fill-opacity=".2" stroke="#1e3a5f" stroke-width="1.4"/></svg>`,
  },

  // --- 4. Model Evaluation, Response Surfaces & Signal ---
  {
    id: "taylor", cat: "eval", variant: "classic", w: 340, h: 300,
    name: "泰勒模型评估图", tag: "ModelViz · SD/r/RMSD",
    title: "多模型预测性能泰勒图", xlabel: "标准差 (SD)", ylabel: "标准差 (SD)",
    csv: "模型,标准差,相关系数\n观测基准,1.00,1.00\n线性回归,0.78,0.74\n随机森林,0.89,0.86\nXGBoost,0.95,0.92\n时空融合,1.04,0.95\n本文全量,0.99,0.98",
    thumb: `<svg viewBox="0 0 116 64"><path d="M26,54 V12 A42,42 0 0,1 68,54 Z" fill="none" stroke="#94a3b8" stroke-width="1.1"/><path d="M26,26 A28,28 0 0,1 54,54 M26,40 A14,14 0 0,1 40,54" fill="none" stroke="#cbd5e1" stroke-dasharray="2 2"/><path d="M56,54 A12,12 0 0,0 44,42" fill="none" stroke="#94a3b8" stroke-dasharray="1.5 1.5"/><circle cx="62" cy="46" r="3" fill="#2b4c7e"/><rect x="52" y="38" width="5" height="5" fill="#0f8b8d"/><polygon points="58,50 61,57 55,57" fill="#111827"/></svg>`,
  },
  {
    id: "contour_2d", cat: "eval", variant: "classic", w: 340, h: 255,
    name: "2D 响应面等高线热图", tag: "ModelViz · PDP/GAM",
    title: "双超参非线性响应面等高线", xlabel: "正则权重 λ", ylabel: "学习率 η",
    csv: "λ,η,验证精度\n0.1,0.1,76.2\n0.1,0.3,80.4\n0.1,0.5,83.1\n0.1,0.7,81.5\n0.1,0.9,77.8\n0.3,0.1,81.5\n0.3,0.3,87.4\n0.3,0.5,91.2\n0.3,0.7,88.9\n0.3,0.9,83.4\n0.5,0.1,84.0\n0.5,0.3,90.8\n0.5,0.5,95.4\n0.5,0.7,92.6\n0.5,0.9,86.1\n0.7,0.1,82.1\n0.7,0.3,88.2\n0.7,0.5,91.8\n0.7,0.7,89.4\n0.7,0.9,84.2\n0.9,0.1,77.6\n0.9,0.3,82.5\n0.9,0.5,85.2\n0.9,0.7,83.0\n0.9,0.9,78.5",
    thumb: `<svg viewBox="0 0 116 64"><rect x="16" y="10" width="76" height="44" rx="2" fill="#dfc27d" opacity=".6"/><ellipse cx="54" cy="32" rx="30" ry="18" fill="#80cdc1" opacity=".7"/><ellipse cx="54" cy="32" rx="18" ry="11" fill="#018571" opacity=".8"/><ellipse cx="54" cy="32" rx="18" ry="11" fill="none" stroke="#1e293b" stroke-width=".7"/><rect x="96" y="10" width="6" height="44" fill="#018571" opacity=".75"/></svg>`,
  },
  {
    id: "surface_3d", cat: "eval", variant: "classic", w: 350, h: 270,
    name: "3D 响应面 + 底投影", tag: "ModelViz · 三维曲面",
    title: "三维参数敏感性响应面与底面投影", xlabel: "波动范围", ylabel: "时间窗",
    csv: "波动,时窗,容量\n0.1,0.1,22.4\n0.1,0.3,23.6\n0.1,0.5,24.2\n0.1,0.7,23.5\n0.1,0.9,22.2\n0.3,0.1,23.8\n0.3,0.3,25.2\n0.3,0.5,26.1\n0.3,0.7,25.0\n0.3,0.9,23.4\n0.5,0.1,24.4\n0.5,0.3,26.0\n0.5,0.5,27.2\n0.5,0.7,25.8\n0.5,0.9,24.1\n0.7,0.1,23.5\n0.7,0.3,24.9\n0.7,0.5,25.9\n0.7,0.7,24.8\n0.7,0.9,23.2\n0.9,0.1,22.1\n0.9,0.3,23.3\n0.9,0.5,24.0\n0.9,0.7,23.1\n0.9,0.9,21.9",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="22,48 56,58 94,46 60,36" fill="#3b4992" opacity=".45"/><ellipse cx="58" cy="47" rx="16" ry="6" fill="#d95d39" opacity=".65"/><path d="M24,30 Q58,8 92,28 Q60,40 24,30 Z" fill="#e8aa42" fill-opacity=".28" stroke="#475569" stroke-width="1"/><path d="M36,24 Q58,14 80,25 M44,32 Q58,20 72,31" fill="none" stroke="#475569" stroke-width=".8"/></svg>`,
  },
  {
    id: "roc", cat: "eval", variant: "classic", w: 300, h: 215,
    name: "ROC 评估曲线", tag: "自动 AUC",
    title: "ROC 对比曲线", xlabel: "假阳率 (FPR)", ylabel: "真阳率 (TPR)",
    csv: "FPR,本文,基线\n0.00,0.00,0.00\n0.05,0.72,0.45\n0.12,0.88,0.64\n0.25,0.95,0.78\n0.50,0.98,0.89\n1.00,1.00,1.00",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H102" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="54" x2="98" y2="12" stroke="#cbd5e1" stroke-dasharray="3 2"/><path d="M16,54 Q24,14 98,12" fill="none" stroke="#1e3a5f" stroke-width="1.8"/><path d="M16,54 Q42,28 98,12" fill="none" stroke="#0f766e" stroke-width="1.4"/></svg>`,
  },
  {
    id: "waveform", cat: "eval", variant: "classic", w: 300, h: 205,
    name: "信号 / 门控微图", tag: "门限与窗",
    title: "双码流门限触发", xlabel: "时间 (s)", ylabel: "变化面积",
    csv: "时间,幅值,门限,高亮\n0,0.08,0.38,0\n2,0.12,0.38,0\n4,0.86,0.38,1\n6,0.32,0.38,1\n8,0.14,0.38,0\n10,0.22,0.38,0\n12,0.09,0.38,0",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="38" y="12" width="24" height="42" fill="#eff4fa"/><line x1="14" y1="32" x2="102" y2="32" stroke="#c85a32" stroke-dasharray="3 2"/><polyline points="14,48 32,45 46,15 60,36 76,44 102,47" fill="none" stroke="#1e3a5f" stroke-width="1.6"/></svg>`,
  },

  // --- 5. Radial, Ternary & Pie/Donut ---
  {
    id: "circular_bar", cat: "radial", variant: "classic", w: 340, h: 300,
    name: "270° 环状条形对比", tag: "ModelViz · 径向排名",
    title: "多模型综合指标环状对比", xlabel: "", ylabel: "",
    csv: "模型,得分\n基线模型,152\n随机森林,178\nXGBoost,196\n图神经网络,215\n时序注意力,222\n多模态融合,236\n本文全量,248",
    thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="34" r="22" fill="none" stroke="#2b4c7e" stroke-width="3.5" stroke-dasharray="96 50" transform="rotate(-90 58 34)"/><circle cx="58" cy="34" r="16.5" fill="none" stroke="#0f8b8d" stroke-width="3.5" stroke-dasharray="68 50" transform="rotate(-90 58 34)"/><circle cx="58" cy="34" r="11" fill="none" stroke="#d95d39" stroke-width="3.5" stroke-dasharray="42 40" transform="rotate(-90 58 34)"/></svg>`,
  },
  {
    id: "ternary", cat: "radial", variant: "classic", w: 350, h: 295,
    name: "三元相图", tag: "ModelViz · 三组分",
    title: "三要素协同配比与综合性能分布", xlabel: "", ylabel: "",
    csv: "生态质量,可达便利,碳汇效率,综合得分\n62,24,14,88\n54,30,16,84\n46,36,18,79\n38,42,20,76\n70,18,12,92\n48,26,26,81\n34,32,34,72\n26,48,26,69\n58,20,22,86\n42,28,30,78\n30,36,34,71\n22,56,22,66\n66,22,12,90\n52,22,26,83\n40,48,12,75\n28,28,44,68\n18,38,44,63\n60,28,12,87\n44,34,22,77\n36,24,40,73",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="58,8 26,56 90,56" fill="#f8fafc" stroke="#475569" stroke-width="1.1"/><line x1="42" y1="32" x2="74" y2="32" stroke="#cbd5e1" stroke-dasharray="2 2"/><circle cx="56" cy="26" r="3" fill="#2b4c7e" opacity=".8"/><circle cx="64" cy="38" r="3.4" fill="#0f8b8d" opacity=".8"/><circle cx="48" cy="42" r="2.8" fill="#d95d39" opacity=".8"/><circle cx="60" cy="46" r="2.6" fill="#e8aa42" opacity=".85"/></svg>`,
  },
  {
    id: "pie", cat: "radial", variant: "classic", w: 300, h: 220,
    name: "标准比例饼图", tag: "结构构成",
    title: "误差来源占比分析", xlabel: "", ylabel: "",
    csv: "类别,占比\n遮挡误判,42\n语音噪声,28\n时序错位,18\n其他,12",
    thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="32" r="21" fill="#1e3a5f"/><path d="M58,32 L58,11 A21,21 0 0,1 78,37 Z" fill="#0f766e"/><path d="M58,32 L78,37 A21,21 0 0,1 51,52 Z" fill="#c85a32"/></svg>`,
  },
  {
    id: "pie_donut", chartType: "pie", cat: "radial", variant: "donut", w: 300, h: 220,
    name: "学术圆环图", tag: "清爽中空环",
    title: "算力预算分配", xlabel: "", ylabel: "",
    csv: "模块,占比\n视觉编码,38\n符号推理,32\n本地缓存,18\n通信校验,12",
    thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="32" r="19" fill="none" stroke="#1e3a5f" stroke-width="8" stroke-dasharray="52 75"/><circle cx="58" cy="32" r="19" fill="none" stroke="#0f766e" stroke-width="8" stroke-dasharray="38 90" stroke-dashoffset="-52"/><circle cx="58" cy="32" r="19" fill="none" stroke="#c85a32" stroke-width="8" stroke-dasharray="30 100" stroke-dashoffset="-90"/></svg>`,
  },

  // --- 6. Classic Scatter & Bubble ---
  {
    id: "scatter", cat: "scatter", variant: "classic", w: 300, h: 210,
    name: "散点线性拟合", tag: "自动 R²",
    title: "预测值与实测值相关性", xlabel: "实测指标", ylabel: "模型预测",
    csv: "X,Y,分组\n1.2,1.6,本文方法\n2.1,2.5,本文方法\n3.0,3.4,本文方法\n4.1,4.3,本文方法\n5.1,5.4,本文方法\n6.0,6.2,本文方法\n1.4,1.3,基线模型\n2.6,2.2,基线模型\n3.9,3.1,基线模型\n5.0,4.2,基线模型\n5.8,5.0,基线模型",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><polygon points="22,49 98,13 98,21 22,53" fill="#1e3a5f" opacity=".12"/><line x1="22" y1="51" x2="98" y2="17" stroke="#1e3a5f" stroke-width="1.3" stroke-dasharray="3 2"/><circle cx="28" cy="46" r="2.6" fill="#1e3a5f"/><circle cx="46" cy="38" r="2.6" fill="#1e3a5f"/><circle cx="68" cy="28" r="2.6" fill="#1e3a5f"/><circle cx="90" cy="19" r="2.6" fill="#1e3a5f"/><rect x="35" y="45" width="4.4" height="4.4" fill="#0f766e"/><rect x="57" y="36" width="4.4" height="4.4" fill="#0f766e"/><rect x="81" y="27" width="4.4" height="4.4" fill="#0f766e"/></svg>`,
  },
  {
    id: "bubble", cat: "scatter", variant: "classic", w: 300, h: 220,
    name: "三维度气泡图", tag: "X/Y/大小",
    title: "精度、延迟与参数量对比", xlabel: "推理延迟 (ms)", ylabel: "准确率 (%)",
    csv: "延迟,准确率,参数量,系列\n12,86.4,35,轻量模型\n24,91.2,72,本文方法\n38,93.5,110,本文方法\n52,89.8,240,基线大模型\n68,92.1,320,基线大模型",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="16" y1="32" x2="102" y2="32" stroke="#e2e8f0" stroke-dasharray="2 2"/><circle cx="32" cy="40" r="5.5" fill="#1e3a5f" fill-opacity=".28" stroke="#1e3a5f" stroke-width="1.2"/><circle cx="54" cy="28" r="8.5" fill="#0f766e" fill-opacity=".28" stroke="#0f766e" stroke-width="1.2"/><circle cx="78" cy="21" r="10" fill="#c85a32" fill-opacity=".26" stroke="#c85a32" stroke-width="1.2"/><circle cx="90" cy="42" r="6" fill="#3b4992" fill-opacity=".26" stroke="#3b4992" stroke-width="1.2"/></svg>`,
  },

  // --- 7. Bar & Ranking ---
  {
    id: "bar_err", cat: "bar", variant: "classic", w: 300, h: 210,
    name: "误差棒柱状图", tag: "SD + 星号",
    title: "消融实验性能对比", xlabel: "方法组别", ylabel: "准确率 (%)",
    csv: "组别,均值,误差\n基线,78.4,2.8\n单轨记忆,83.2,2.2\n双轨隔离,89.6,1.8\n本文全量,94.3,1.3",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H106" fill="none" stroke="#94a3b8" stroke-width="1"/><rect x="20" y="36" width="15" height="18" rx="1.5" fill="#94a3b8"/><rect x="42" y="28" width="15" height="26" rx="1.5" fill="#3b4992"/><rect x="64" y="21" width="15" height="33" rx="1.5" fill="#0f766e"/><rect x="86" y="14" width="15" height="40" rx="1.5" fill="#1e3a5f"/><path d="M27.5,31v10M24.5,31h6M93.5,10v8M90.5,10h6" stroke="#111827" stroke-width="1.1"/></svg>`,
  },
  {
    id: "hbar", cat: "bar", variant: "classic", w: 300, h: 205,
    name: "水平排序条形图", tag: "排名对比",
    title: "各模块耗时占比对比", xlabel: "耗时 (ms)", ylabel: "模块",
    csv: "模块,耗时\n视觉取帧,42\n语义检索,28\n门控校验,16\n语音播报,11",
    thumb: `<svg viewBox="0 0 116 64"><line x1="22" y1="8" x2="22" y2="56" stroke="#94a3b8" stroke-width="1"/><rect x="22" y="11" width="76" height="8" rx="1.5" fill="#1e3a5f"/><rect x="22" y="23" width="56" height="8" rx="1.5" fill="#0f766e"/><rect x="22" y="35" width="38" height="8" rx="1.5" fill="#c85a32"/><rect x="22" y="47" width="24" height="8" rx="1.5" fill="#94a3b8"/></svg>`,
  },
  {
    id: "hbar_lolli", chartType: "hbar", cat: "bar", variant: "lollipop", w: 300, h: 205,
    name: "学术棒棒糖图", tag: "高清晰排序",
    title: "多模型综合评分排序", xlabel: "综合分", ylabel: "模型",
    csv: "模型,得分\n本文方法,94.2\n模型 A,88.6\n模型 B,84.1\n基线模型,78.5",
    thumb: `<svg viewBox="0 0 116 64"><line x1="20" y1="10" x2="20" y2="54" stroke="#94a3b8" stroke-width="1"/><line x1="20" y1="16" x2="96" y2="16" stroke="#1e3a5f" stroke-width="1.8"/><circle cx="96" cy="16" r="4" fill="#1e3a5f"/><line x1="20" y1="32" x2="78" y2="32" stroke="#0f766e" stroke-width="1.8"/><circle cx="78" cy="32" r="4" fill="#0f766e"/><line x1="20" y1="48" x2="58" y2="48" stroke="#c85a32" stroke-width="1.8"/><circle cx="58" cy="48" r="4" fill="#c85a32"/></svg>`,
  },

  // --- 8. Dual-Y Time Series, Line Band & Area ---
  {
    id: "dual_axis", cat: "line", variant: "classic", w: 360, h: 235,
    name: "双 Y 轴柱状折线时序", tag: "ModelViz · 双向功率",
    title: "储能系统充放功率与荷电状态时序", xlabel: "时间 (h)", ylabel: "充放功率 (kW)",
    csv: "时间,充放功率,荷电状态 (%)\n1h,-18,22\n2h,26,34\n3h,29,48\n4h,30,62\n5h,28,74\n6h,24,84\n7h,12,88\n8h,-22,76\n9h,-28,60\n10h,-25,46\n11h,-16,38\n12h,14,45\n13h,18,56\n14h,-20,44\n15h,-26,30\n16h,-12,24",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H102 V10" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="14" y1="36" x2="102" y2="36" stroke="#cbd5e1"/><rect x="20" y="18" width="9" height="18" fill="#6f9fd1" opacity=".6"/><rect x="33" y="14" width="9" height="22" fill="#6f9fd1" opacity=".6"/><rect x="48" y="36" width="9" height="14" fill="#6bb8a1" opacity=".6"/><rect x="62" y="36" width="9" height="12" fill="#6bb8a1" opacity=".6"/><rect x="78" y="22" width="9" height="14" fill="#6f9fd1" opacity=".6"/><polyline points="18,46 34,20 52,28 70,42 88,24 98,38" fill="none" stroke="#d95d39" stroke-width="1.6"/><circle cx="34" cy="20" r="2.2" fill="#fff" stroke="#d95d39" stroke-width="1.2"/><circle cx="70" cy="42" r="2.2" fill="#fff" stroke="#d95d39" stroke-width="1.2"/></svg>`,
  },
  {
    id: "line_band", cat: "line", variant: "classic", w: 300, h: 210,
    name: "置信带折线图", tag: "±SD 阴影",
    title: "训练轮次收敛曲线", xlabel: "Epoch", ylabel: "F1 得分",
    csv: "轮次,本文均值,本文误差,基线均值,基线误差\n0,0.42,0.04,0.40,0.05\n10,0.68,0.03,0.58,0.04\n20,0.82,0.025,0.70,0.035\n30,0.90,0.02,0.77,0.03\n40,0.94,0.015,0.81,0.028",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><polygon points="20,46 46,32 74,20 100,14 100,22 74,28 46,39 20,51" fill="#1e3a5f" opacity=".16"/><polyline points="20,48 46,35 74,24 100,18" fill="none" stroke="#1e3a5f" stroke-width="1.8"/><polyline points="20,50 46,42 74,35 100,29" fill="none" stroke="#c85a32" stroke-width="1.5" stroke-dasharray="3 2"/></svg>`,
  },
  {
    id: "area", cat: "line", variant: "classic", w: 300, h: 205,
    name: "平滑面积趋势图", tag: "半透层次",
    title: "多阶段能量消耗趋势", xlabel: "时间 (h)", ylabel: "功率 (kW)",
    csv: "时间,光伏发电,储能输出\n0,12,18\n4,24,14\n8,42,10\n12,56,8\n16,38,16\n20,18,26",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M18,54 L18,40 L44,26 L72,16 L100,30 L100,54 Z" fill="#1e3a5f" opacity=".2"/><polyline points="18,40 44,26 72,16 100,30" fill="none" stroke="#1e3a5f" stroke-width="1.8"/></svg>`,
  },
  {
    id: "area_stack", chartType: "area", cat: "line", variant: "stacked", w: 300, h: 205,
    name: "堆叠面积图", tag: "结构演进",
    title: "系统资源构成演进", xlabel: "阶段", ylabel: "占比",
    csv: "阶段,感知,推理,校验\n1,15,20,10\n2,22,28,14\n3,30,34,18\n4,36,42,22",
    thumb: `<svg viewBox="0 0 116 64"><path d="M16,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M18,54 L18,40 L60,34 L100,28 L100,54 Z" fill="#0f766e" opacity=".32"/><path d="M18,40 L60,34 L100,28 L100,15 L60,21 L18,28 Z" fill="#1e3a5f" opacity=".36"/></svg>`,
  },

  // --- 9. Waterfall & Funnel ---
  {
    id: "waterfall", cat: "flow", variant: "classic", w: 300, h: 215,
    name: "瀑布增减分析图", tag: "逐项贡献",
    title: "消融增益分解", xlabel: "阶段", ylabel: "得分 (%)",
    csv: "阶段,变化\n基线,72\n特征融合,+9\n门控校验,+6\n剪枝量化,-2\n最终总计,85",
    thumb: `<svg viewBox="0 0 116 64"><path d="M12,54 H106" stroke="#94a3b8" stroke-width="1"/><rect x="16" y="28" width="14" height="26" fill="#475569"/><rect x="34" y="18" width="14" height="10" fill="#0f766e"/><rect x="52" y="12" width="14" height="6" fill="#0f766e"/><rect x="70" y="12" width="14" height="5" fill="#c85a32"/><rect x="88" y="17" width="14" height="37" fill="#1e3a5f"/></svg>`,
  },
  {
    id: "funnel", cat: "flow", variant: "classic", w: 320, h: 215,
    name: "漏斗筛选转化图", tag: "逐级收敛",
    title: "样本筛选漏斗", xlabel: "", ylabel: "",
    csv: "阶段,样本量\n原始采集,1000\n质量清洗,760\n精准标注,540\n人工复核,420\n最终入库,360",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="14,9 102,9 92,19 24,19" fill="#1e3a5f"/><polygon points="24,22 92,22 82,32 34,32" fill="#0f766e"/><polygon points="34,35 82,35 72,45 44,45" fill="#c85a32"/><polygon points="44,48 72,48 66,58 50,58" fill="#64748b"/></svg>`,
  },
];
