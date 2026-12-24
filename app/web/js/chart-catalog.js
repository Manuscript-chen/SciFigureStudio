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

export const CHART_GALLERY = [...FALLBACK_PRESETS];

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
        CHART_CATS.splice(0, CHART_CATS.length, ...data.categories);
      }
      if (Array.isArray(data?.presets) && data.presets.length) {
        CHART_GALLERY.splice(0, CHART_GALLERY.length, ...data.presets);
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
