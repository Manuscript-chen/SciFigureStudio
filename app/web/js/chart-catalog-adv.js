/* 22 ModelViz Top-Journal Compound & Analytical Chart Presets (Companion to chart-catalog.js) */

export const ADV_CHART_GALLERY = [
  // --- 1. Compound Regression, Clustering & Ordination ---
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
  {
    id: "rda_biplot", cat: "adv_reg", variant: "classic", w: 340, h: 270,
    name: "RDA 冗余双序图", tag: "ModelViz · 环境箭头",
    title: "RDA 排序与环境驱动因子矢量", xlabel: "RDA 1 (31.2%)", ylabel: "RDA 2 (25.6%)",
    csv: "RDA1,RDA2,类别,标签\n-1.4,0.8,冷温带,\n-1.1,1.2,冷温带,\n-0.8,0.5,冷温带,\n-1.6,0.2,冷温带,\n0.4,-0.9,亚热带,\n0.9,-0.5,亚热带,\n0.2,-1.3,亚热带,\n1.1,-0.8,亚热带,\n1.4,0.9,热带组,\n1.8,0.4,热带组,\n1.2,1.3,热带组,\n1.6,0.7,热带组,\n0.4,2.1,环境因子,水分利用\n2.1,-0.3,环境因子,年均温\n1.7,-1.2,环境因子,年降水\n-1.9,-1.0,环境因子,叶绿素\n-1.6,1.3,环境因子,氮含量\n0.9,-1.6,环境因子,相对湿度",
    thumb: `<svg viewBox="0 0 116 64"><rect x="16" y="10" width="84" height="44" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/><line x1="58" y1="10" x2="58" y2="54" stroke="#e2e8f0" stroke-dasharray="2 2"/><line x1="16" y1="32" x2="100" y2="32" stroke="#e2e8f0" stroke-dasharray="2 2"/><circle cx="38" cy="24" r="2.6" fill="#6a8d92"/><circle cx="72" cy="40" r="2.6" fill="#c9a66b"/><circle cx="80" cy="22" r="2.6" fill="#b77b72"/><path d="M58,32 L84,18 M58,32 L88,42 M58,32 L30,44 M58,32 L34,16" stroke="#1e293b" stroke-width="1.2"/></svg>`,
  },

  // --- 2. Distribution, Raincloud & Ridgeline ---
  {
    id: "raincloud", cat: "dist", variant: "classic", w: 350, h: 245,
    name: "云雨秩和检验图", tag: "ModelViz · 顶刊分布",
    title: "不同处理组响应值分布与显著性检验", xlabel: "处理方案", ylabel: "响应指标 (g/kg)",
    csv: "基线方案,单轨改进,本文全量\n32.4,54.1,76.8\n36.8,58.6,82.4\n29.5,51.2,79.1\n41.2,63.4,88.6\n35.1,56.8,84.2\n38.6,61.0,91.5\n31.0,49.8,74.9\n44.5,66.2,86.3\n34.2,55.4,81.0\n39.8,59.7,89.4\n28.4,52.9,77.6\n37.5,60.3,85.8",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H104" fill="none" stroke="#94a3b8" stroke-width="1"/><path d="M34,15 H84" stroke="#b91c1c" stroke-width="1"/><text x="59" y="13" text-anchor="middle" font-size="6.5" fill="#b91c1c">p&lt;0.001</text><path d="M36,48 Q48,40 36,28 Z" fill="#6a8d92" fill-opacity=".35" stroke="#6a8d92" stroke-width="1"/><rect x="29" y="34" width="5" height="10" fill="#6a8d92" fill-opacity=".6"/><circle cx="24" cy="39" r="1.5" fill="#6a8d92"/><path d="M86,40 Q99,28 86,18 Z" fill="#b77b72" fill-opacity=".35" stroke="#b77b72" stroke-width="1"/><rect x="79" y="25" width="5" height="10" fill="#b77b72" fill-opacity=".6"/><circle cx="74" cy="30" r="1.5" fill="#b77b72"/></svg>`,
  },
  {
    id: "ridgeline", cat: "dist", variant: "classic", w: 350, h: 255,
    name: "山脊密度分布图", tag: "ModelViz · 多组核密",
    title: "多气候带指标分布演进山脊图", xlabel: "综合响应指数", ylabel: "",
    csv: "极地,寒带,干旱,温带,热带\n0.2,0.5,-1.2,0.4,1.6\n0.5,0.2,-0.8,0.8,2.1\n0.8,0.7,-0.4,0.6,2.4\n0.4,0.4,0.1,1.1,1.9\n1.1,0.9,0.5,0.9,2.8\n0.6,0.1,-1.5,0.2,1.4\n0.9,0.6,-0.2,1.3,2.2\n0.3,0.3,0.9,0.7,3.1\n1.4,1.1,1.2,1.5,2.6\n0.7,0.5,-0.6,1.0,1.8\n0.5,0.8,0.3,0.5,2.3\n1.0,0.4,-1.0,1.2,2.0",
    thumb: `<svg viewBox="0 0 116 64"><line x1="56" y1="6" x2="56" y2="56" stroke="#cbd5e1" stroke-dasharray="2 2"/><path d="M16,20 Q46,6 76,20 Z" fill="#6a8d92" opacity=".55"/><path d="M16,32 Q52,16 84,32 Z" fill="#c9a66b" opacity=".55"/><path d="M16,44 Q64,28 96,44 Z" fill="#8c9d82" opacity=".55"/><path d="M16,56 Q72,40 104,56 Z" fill="#b77b72" opacity=".58"/></svg>`,
  },

  // --- 3. Correlation, Mantel, Cluster, Pairplot, Split-Triangle, Chord & SHAP ---
  {
    id: "mantel_corr", cat: "matrix", variant: "classic", w: 380, h: 300,
    name: "三角热图 + Mantel 网络", tag: "ModelViz · 顶刊相关",
    title: "环境因子相关矩阵与 Mantel 关联网络", xlabel: "", ylabel: "",
    csv: "特征,温度,湿度,光照,碳通量,氮含量,酸碱度,目标 S1,目标 S2,目标 S3\n温度,1.00,-0.62,0.78,0.45,0.22,-0.38,0.58,0.24,0.12\n湿度,-0.62,1.00,-0.54,0.32,0.68,0.41,0.36,0.55,0.18\n光照,0.78,-0.54,1.00,0.82,0.18,-0.25,0.64,0.15,0.34\n碳通量,0.45,0.32,0.82,1.00,0.56,-0.14,0.52,0.42,0.59\n氮含量,0.22,0.68,0.18,0.56,1.00,0.76,0.19,0.61,0.46\n酸碱度,-0.38,0.41,-0.25,-0.14,0.76,1.00,0.14,0.38,0.54",
    thumb: `<svg viewBox="0 0 116 64"><rect x="18" y="22" width="10" height="10" fill="#8c510a" opacity=".75"/><rect x="18" y="33" width="10" height="10" fill="#01665e" opacity=".8"/><rect x="29" y="33" width="10" height="10" fill="#5ab4ac" opacity=".7"/><rect x="18" y="44" width="10" height="10" fill="#dfc27d"/><rect x="29" y="44" width="10" height="10" fill="#35978f"/><rect x="40" y="44" width="10" height="10" fill="#01665e"/><circle cx="23" cy="16" r="2.8" fill="#0f8b8d"/><circle cx="34" cy="27" r="2.8" fill="#0f8b8d"/><circle cx="45" cy="38" r="2.8" fill="#0f8b8d"/><circle cx="56" cy="49" r="2.8" fill="#0f8b8d"/><path d="M23,16 Q56,8 84,18 M34,27 Q62,18 84,18 M45,38 Q72,30 94,38" fill="none" stroke="#9a5b13" stroke-width="1.2"/><circle cx="84" cy="18" r="3.4" fill="#2b7a78"/><circle cx="94" cy="38" r="3.4" fill="#2b7a78"/></svg>`,
  },
  {
    id: "cluster_heatmap", cat: "matrix", variant: "classic", w: 360, h: 295,
    name: "层次聚类热图 + 树状图", tag: "ModelViz · 双树聚类",
    title: "多因子 Spearman 层次聚类热图", xlabel: "", ylabel: "",
    csv: "指标,碳储量,氮循环,生物量,含水率,有机质,孔隙度\n土壤呼吸,0.82,0.68,0.74,-0.32,0.88,0.42\n光合速率,0.76,0.54,0.86,-0.18,0.62,0.35\n微生物量,0.64,0.84,0.58,0.45,0.78,0.61\n蒸发散,-0.48,-0.25,-0.52,0.79,-0.41,0.55\n径流系数,-0.62,-0.38,-0.68,0.85,-0.56,0.48\n盐分指标,-0.74,-0.61,-0.72,0.22,-0.80,-0.34",
    thumb: `<svg viewBox="0 0 116 64"><path d="M36,14 V8 H56 V14 M72,14 V10 H92 V14 M46,8 V4 H82 V10" fill="none" stroke="#475569" stroke-width="1"/><path d="M24,22 H16 V36 H24 M24,44 H18 V54 H24 M16,29 H10 V49 H18" fill="none" stroke="#475569" stroke-width="1"/><rect x="28" y="18" width="16" height="12" fill="#e66101"/><rect x="46" y="18" width="16" height="12" fill="#fdb863"/><rect x="64" y="18" width="16" height="12" fill="#b2abd2"/><rect x="82" y="18" width="16" height="12" fill="#5e3c99"/><rect x="28" y="32" width="16" height="12" fill="#fdb863"/><rect x="46" y="32" width="16" height="12" fill="#e66101"/><rect x="64" y="32" width="16" height="12" fill="#5e3c99"/><rect x="82" y="32" width="16" height="12" fill="#b2abd2"/></svg>`,
  },
  {
    id: "pair_matrix", cat: "matrix", variant: "classic", w: 360, h: 310,
    name: "散点回归 + 相关热块矩阵", tag: "ModelViz · Pairplot",
    title: "多变量分布、拟合与相关性综合矩阵", xlabel: "", ylabel: "",
    csv: "特征 A,特征 B,特征 C,目标 Y\n12,24,4.2,62\n15,28,4.8,68\n18,31,5.1,72\n21,36,5.9,79\n24,39,6.2,84\n27,42,6.8,88\n14,22,4.5,65\n19,33,5.4,75\n23,37,6.0,81\n28,45,7.1,91\n16,29,4.9,70\n25,40,6.4,86",
    thumb: `<svg viewBox="0 0 116 64"><rect x="22" y="8" width="22" height="14" fill="#edf4fb" stroke="#94a3b8" stroke-width=".7"/><rect x="47" y="8" width="22" height="14" fill="#f7c8c8" stroke="#94a3b8" stroke-width=".7"/><rect x="72" y="8" width="22" height="14" fill="#f29b9b" stroke="#94a3b8" stroke-width=".7"/><rect x="22" y="25" width="22" height="14" fill="#ffffff" stroke="#94a3b8" stroke-width=".7"/><line x1="25" y1="36" x2="41" y2="28" stroke="#d95d39" stroke-width="1"/><rect x="47" y="25" width="22" height="14" fill="#e8f5f1" stroke="#94a3b8" stroke-width=".7"/><rect x="72" y="25" width="22" height="14" fill="#f7c8c8" stroke="#94a3b8" stroke-width=".7"/><rect x="22" y="42" width="22" height="14" fill="#ffffff" stroke="#94a3b8" stroke-width=".7"/><rect x="47" y="42" width="22" height="14" fill="#ffffff" stroke="#94a3b8" stroke-width=".7"/><rect x="72" y="42" width="22" height="14" fill="#fef3e8" stroke="#94a3b8" stroke-width=".7"/></svg>`,
  },
  {
    id: "split_tri_heatmap", cat: "matrix", variant: "classic", w: 360, h: 300,
    name: "双变量对角分割三角热图", tag: "ModelViz · 双指标",
    title: "区域旱涝双指标同步性对角分割矩阵", xlabel: "", ylabel: "",
    csv: "区域,华北,华南,东亚,欧洲,北美,澳新\n华北,0.85,0.62,0.74,0.28,0.45,0.36\n华南,0.42,0.88,0.71,0.34,0.52,0.64\n东亚,0.68,0.58,0.90,0.46,0.38,0.49\n欧洲,0.22,0.40,0.32,0.82,0.76,0.28\n北美,0.51,0.35,0.44,0.68,0.86,0.41\n澳新,0.29,0.72,0.48,0.24,0.33,0.84",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="24,14 40,14 24,30" fill="#c51b8a" opacity=".75"/><polygon points="40,14 40,30 24,30" fill="#2b8cbe" opacity=".75"/><polygon points="24,32 40,32 24,48" fill="#fa9fb5"/><polygon points="40,32 40,48 24,48" fill="#0868ac" opacity=".8"/><polygon points="42,32 58,32 42,48" fill="#7a0177" opacity=".75"/><polygon points="58,32 58,48 42,48" fill="#7bccc4"/><rect x="92" y="12" width="5" height="18" fill="#c51b8a"/><rect x="92" y="34" width="5" height="18" fill="#2b8cbe"/></svg>`,
  },
  {
    id: "chord_network", cat: "matrix", variant: "classic", w: 360, h: 300,
    name: "SHAP 特征交互环网", tag: "ModelViz · 双色标",
    title: "特征重要度与成对交互强度环网", xlabel: "", ylabel: "",
    csv: "特征,重要度,温度,湿度,辐射,风速,气压,植被,海拔,坡度\n温度,24.5,0,0.82,1.65,0.34,0.48,0.92,1.42,0.28\n湿度,21.0,0.82,0,0.74,0.56,0.30,1.58,0.65,0.44\n辐射,19.4,1.65,0.74,0,0.22,0.35,1.25,0.88,0.96\n风速,12.8,0.34,0.56,0.22,0,0.72,0.38,0.62,0.51\n气压,10.2,0.48,0.30,0.35,0.72,0,0.24,1.35,0.20\n植被,23.2,0.92,1.58,1.25,0.38,0.24,0,0.78,1.10\n海拔,18.6,1.42,0.65,0.88,0.62,1.35,0.78,0,1.24\n坡度,14.1,0.28,0.44,0.96,0.51,0.20,1.10,1.24,0",
    thumb: `<svg viewBox="0 0 116 64"><path d="M58,10 Q58,32 80,32 M58,10 Q58,32 36,32 M80,32 Q58,32 45,51 M36,32 Q58,32 71,51" fill="none" stroke="#6a51a3" stroke-width="1.4" opacity=".75"/><circle cx="58" cy="10" r="4.5" fill="#1b7837"/><circle cx="80" cy="32" r="4" fill="#41ab5d"/><circle cx="71" cy="51" r="3.6" fill="#74c476"/><circle cx="45" cy="51" r="4.2" fill="#238b45"/><circle cx="36" cy="32" r="3.4" fill="#a1d99b"/><rect x="98" y="10" width="5" height="18" fill="#6a51a3"/><rect x="98" y="34" width="5" height="18" fill="#238b45"/></svg>`,
  },
  {
    id: "shap_beeswarm", cat: "matrix", variant: "classic", w: 350, h: 255,
    name: "SHAP 蜂群特征贡献图", tag: "ModelViz · 可解释 AI",
    title: "关键特征 SHAP 贡献方向与取值分布", xlabel: "SHAP 贡献值", ylabel: "",
    csv: "特征,SHAP值,特征值\n跨模态权重,0.84,0.92\n跨模态权重,0.68,0.85\n跨模态权重,0.42,0.71\n跨模态权重,-0.28,0.26\n跨模态权重,-0.62,0.12\n跨模态权重,-0.78,0.08\n时序延迟,-0.64,0.91\n时序延迟,-0.45,0.78\n时序延迟,0.18,0.34\n时序延迟,0.48,0.18\n时序延迟,0.62,0.09\n环境噪声,-0.52,0.88\n环境噪声,-0.31,0.72\n环境噪声,0.14,0.42\n环境噪声,0.39,0.16\n缓存命中,0.46,0.90\n缓存命中,0.28,0.74\n缓存命中,-0.22,0.28\n缓存命中,-0.41,0.12\n门控阈值,0.32,0.86\n门控阈值,0.15,0.62\n门控阈值,-0.19,0.24\n门控阈值,-0.30,0.10",
    thumb: `<svg viewBox="0 0 116 64"><line x1="56" y1="8" x2="56" y2="56" stroke="#94a3b8" stroke-dasharray="2 2"/><circle cx="34" cy="16" r="2.6" fill="#3b4cc0"/><circle cx="44" cy="18" r="2.6" fill="#7092f3"/><circle cx="72" cy="16" r="2.6" fill="#f08a6c"/><circle cx="84" cy="17" r="2.6" fill="#b40426"/><circle cx="38" cy="32" r="2.6" fill="#b40426"/><circle cx="48" cy="31" r="2.6" fill="#f08a6c"/><circle cx="68" cy="32" r="2.6" fill="#7092f3"/><circle cx="78" cy="33" r="2.6" fill="#3b4cc0"/><circle cx="44" cy="48" r="2.6" fill="#3b4cc0"/><circle cx="66" cy="48" r="2.6" fill="#b40426"/></svg>`,
  },
  {
    id: "effect_forest", cat: "matrix", variant: "classic", w: 350, h: 245,
    name: "双向效应气泡 / 森林图", tag: "ModelViz · SEM/CI",
    title: "关键因子标准化直接与间接效应分解", xlabel: "标准化效应量 (95% CI)", ylabel: "",
    csv: "因子,效应量,误差,权重\n跨模态对齐,+0.68,0.09,92\n确定性门控,+0.52,0.08,80\n端侧缓存,+0.34,0.07,65\n温度漂移,-0.28,0.08,52\n遮挡干扰,-0.46,0.09,74\n语音混响,-0.58,0.10,85",
    thumb: `<svg viewBox="0 0 116 64"><line x1="58" y1="8" x2="58" y2="56" stroke="#64748b" stroke-dasharray="2 2"/><line x1="58" y1="16" x2="90" y2="16" stroke="#0f8b8d" stroke-width="1.6"/><circle cx="90" cy="16" r="4.2" fill="#0f8b8d"/><line x1="58" y1="28" x2="78" y2="28" stroke="#0f8b8d" stroke-width="1.6"/><circle cx="78" cy="28" r="3.4" fill="#0f8b8d"/><line x1="58" y1="40" x2="36" y2="40" stroke="#d95d39" stroke-width="1.6"/><circle cx="36" cy="40" r="3.4" fill="#d95d39"/><line x1="58" y1="52" x2="26" y2="52" stroke="#d95d39" stroke-width="1.6"/><circle cx="26" cy="52" r="4.2" fill="#d95d39"/></svg>`,
  },

  // --- 4. Evaluation, Taylor, Response Surfaces & 3D ---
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
    thumb: `<svg viewBox="0 0 116 64"><polygon points="22,48 56,58 94,46 60,36" fill="#3b4992" opacity=".45"/><ellipse cx="58" cy="47" rx="16" ry="6" fill="#d95d39" opacity=".65"/><path d="M24,30 Q58,8 92,28 Q60,40 24,30 Z" fill="#e8aa42" fill-opacity=".28" stroke="#475569" stroke-width="1"/></svg>`,
  },
  {
    id: "waterfall_3d", cat: "eval", variant: "classic", w: 350, h: 270,
    name: "3D 瀑布频谱切片图", tag: "ModelViz · 光谱演化",
    title: "多条件高斯响应频谱三维瀑布图", xlabel: "波长 (nm)", ylabel: "幅值 (mV)",
    csv: "波长,条件A,条件B,条件C,条件D\n800,12,8,6,4\n950,48,22,10,6\n1100,165,78,24,10\n1250,92,195,88,28\n1400,24,112,228,118\n1550,10,34,132,260\n1700,6,14,42,140\n1850,4,8,16,38",
    thumb: `<svg viewBox="0 0 116 64"><path d="M36,22 Q68,4 96,22 Z" fill="#2b4c7e" opacity=".45"/><path d="M28,32 Q58,14 88,32 Z" fill="#0f8b8d" opacity=".48"/><path d="M20,42 Q50,24 80,42 Z" fill="#e8aa42" opacity=".52"/><path d="M12,52 Q42,34 72,52 Z" fill="#d95d39" opacity=".55"/></svg>`,
  },

  // --- 5. Radial, Rose, Ternary, Alluvial & Venn ---
  {
    id: "circular_bar", cat: "radial", variant: "classic", w: 340, h: 300,
    name: "270° 环状条形对比", tag: "ModelViz · 径向排名",
    title: "多模型综合指标环状对比", xlabel: "", ylabel: "",
    csv: "模型,得分\n基线模型,156\n随机森林,184\nXGBoost,208\n多模态融合,232\n本文全量,248",
    thumb: `<svg viewBox="0 0 116 64"><circle cx="58" cy="34" r="22" fill="none" stroke="#2b4c7e" stroke-width="3.5" stroke-dasharray="96 50" transform="rotate(-90 58 34)"/><circle cx="58" cy="34" r="16.5" fill="none" stroke="#0f8b8d" stroke-width="3.5" stroke-dasharray="68 50" transform="rotate(-90 58 34)"/><circle cx="58" cy="34" r="11" fill="none" stroke="#d95d39" stroke-width="3.5" stroke-dasharray="42 40" transform="rotate(-90 58 34)"/></svg>`,
  },
  {
    id: "rose_chart", cat: "radial", variant: "classic", w: 330, h: 280,
    name: "南丁格尔玫瑰图", tag: "ModelViz · 极坐标",
    title: "各维度特征贡献南丁格尔玫瑰图", xlabel: "", ylabel: "",
    csv: "维度,得分\n感知精度,94\n时序对齐,88\n隐私隔离,96\n语义召回,82\n抗噪能力,79\n功耗效率,85\n响应速度,91",
    thumb: `<svg viewBox="0 0 116 64"><path d="M58,32 L58,10 A22,22 0 0,1 76,20 Z" fill="#2b4c7e" opacity=".8"/><path d="M58,32 L76,20 A22,22 0 0,1 78,40 Z" fill="#0f8b8d" opacity=".8"/><path d="M58,32 L72,44 A16,16 0 0,1 54,48 Z" fill="#e8aa42" opacity=".85"/><path d="M58,32 L46,44 A18,18 0 0,1 40,26 Z" fill="#d95d39" opacity=".8"/><circle cx="58" cy="32" r="5" fill="#ffffff"/></svg>`,
  },
  {
    id: "ternary", cat: "radial", variant: "classic", w: 350, h: 295,
    name: "三元相图", tag: "ModelViz · 三组分",
    title: "三要素协同配比与综合性能分布", xlabel: "", ylabel: "",
    csv: "生态质量,可达便利,碳汇效率,综合得分\n62,24,14,88\n54,30,16,84\n46,36,18,79\n38,42,20,76\n70,18,12,92\n48,26,26,81\n34,32,34,72\n26,48,26,69\n58,20,22,86\n42,28,30,78\n30,36,34,71\n22,56,22,66\n66,22,12,90\n52,22,26,83\n40,48,12,75\n28,28,44,68\n18,38,44,63\n60,28,12,87\n44,34,22,77\n36,24,40,73",
    thumb: `<svg viewBox="0 0 116 64"><polygon points="58,8 26,56 90,56" fill="#f8fafc" stroke="#475569" stroke-width="1.1"/><line x1="42" y1="32" x2="74" y2="32" stroke="#cbd5e1" stroke-dasharray="2 2"/><circle cx="56" cy="26" r="3" fill="#2b4c7e" opacity=".8"/><circle cx="64" cy="38" r="3.4" fill="#0f8b8d" opacity=".8"/><circle cx="48" cy="42" r="2.8" fill="#d95d39" opacity=".8"/><circle cx="60" cy="46" r="2.6" fill="#e8aa42" opacity=".85"/></svg>`,
  },
  {
    id: "alluvial_bar", cat: "radial", variant: "classic", w: 340, h: 235,
    name: "流动趋势百分比堆叠", tag: "ModelViz · 冲积演进",
    title: "多阶段能源结构占比流动演进", xlabel: "发展阶段", ylabel: "结构占比 (%)",
    csv: "阶段,光伏储能,微网调度,边缘算力,常规供电\n2022,18,22,16,44\n2023,26,25,21,28\n2024,34,27,24,15\n2025,42,28,22,8",
    thumb: `<svg viewBox="0 0 116 64"><rect x="16" y="14" width="14" height="40" fill="#2b4c7e"/><rect x="16" y="34" width="14" height="20" fill="#0f8b8d"/><path d="M30,14 C44,14 44,18 54,18 V32 C44,32 44,34 30,34 Z" fill="#2b4c7e" opacity=".25"/><rect x="54" y="18" width="14" height="36" fill="#2b4c7e"/><rect x="54" y="32" width="14" height="22" fill="#0f8b8d"/><path d="M68,18 C80,18 80,12 90,12 V26 C80,26 80,32 68,32 Z" fill="#2b4c7e" opacity=".25"/><rect x="90" y="12" width="14" height="42" fill="#2b4c7e"/><rect x="90" y="26" width="14" height="28" fill="#0f8b8d"/></svg>`,
  },
  {
    id: "venn_3set", cat: "radial", variant: "classic", w: 320, h: 270,
    name: "三集合定量韦恩图", tag: "ModelViz · 交集计数",
    title: "多源检出样本定量交集韦恩图", xlabel: "", ylabel: "",
    csv: "区域,样本数\n视觉感知,46\n语音意图,38\n行为日志,32\n视觉∩语音,24\n语音∩日志,19\n视觉∩日志,21\n三源共同,58",
    thumb: `<svg viewBox="0 0 116 64"><circle cx="48" cy="28" r="16" fill="#2b4c7e" fill-opacity=".28" stroke="#2b4c7e" stroke-width="1.2"/><circle cx="68" cy="28" r="16" fill="#0f8b8d" fill-opacity=".28" stroke="#0f8b8d" stroke-width="1.2"/><circle cx="58" cy="42" r="16" fill="#d95d39" fill-opacity=".28" stroke="#d95d39" stroke-width="1.2"/></svg>`,
  },

  // --- 6. Dual-Y Time Series ---
  {
    id: "dual_axis", cat: "line", variant: "classic", w: 360, h: 235,
    name: "双 Y 轴柱状折线时序", tag: "ModelViz · 双向功率",
    title: "储能系统充放功率与荷电状态时序", xlabel: "时间 (h)", ylabel: "充放功率 (kW)",
    csv: "时间,充放功率,荷电状态 (%)\n1h,-18,22\n2h,26,34\n3h,29,48\n4h,30,62\n5h,28,74\n6h,24,84\n7h,12,88\n8h,-22,76\n9h,-28,60\n10h,-25,46\n11h,-16,38\n12h,14,45\n13h,18,56\n14h,-20,44\n15h,-26,30\n16h,-12,24",
    thumb: `<svg viewBox="0 0 116 64"><path d="M14,10 V54 H102 V10" fill="none" stroke="#94a3b8" stroke-width="1"/><line x1="14" y1="36" x2="102" y2="36" stroke="#cbd5e1"/><rect x="20" y="18" width="9" height="18" fill="#6f9fd1" opacity=".6"/><rect x="33" y="14" width="9" height="22" fill="#6f9fd1" opacity=".6"/><rect x="48" y="36" width="9" height="14" fill="#6bb8a1" opacity=".6"/><rect x="62" y="36" width="9" height="12" fill="#6bb8a1" opacity=".6"/><rect x="78" y="22" width="9" height="14" fill="#6f9fd1" opacity=".6"/><polyline points="18,46 34,20 52,28 70,42 88,24 98,38" fill="none" stroke="#d95d39" stroke-width="1.6"/><circle cx="34" cy="20" r="2.2" fill="#fff" stroke="#d95d39" stroke-width="1.2"/><circle cx="70" cy="42" r="2.2" fill="#fff" stroke="#d95d39" stroke-width="1.2"/></svg>`,
  },
];
