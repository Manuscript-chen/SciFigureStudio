/* Two-Tier Academic Template Taxonomy (Usage x Composition) + Corrected Benchmark Reclassification */

export const USAGE_CATS = [
  { id: "all", name: "全部用途" },
  { id: "mcm", name: "美赛" },
  { id: "cumcm", name: "国赛" },
  { id: "nsfc", name: "基金/大创" },
  { id: "nature", name: "Nature/Science" },
  { id: "general", name: "通用" },
  { id: "custom", name: "个人自存" },
];

export const LAYOUT_CATS = [
  { id: "all", name: "全部构图" },
  { id: "flowchart", name: "流程" },
  { id: "architecture", name: "架构" },
  { id: "roadmap", name: "路线" },
  { id: "cycle_radial", name: "循环/辐射" },
  { id: "compare_zoom", name: "对比/放大" },
  { id: "hierarchy_causal", name: "层次/因果" },
  { id: "stat_chart", name: "统计图表" },
  { id: "mechanism", name: "机制示意" },
  { id: "graphical_abstract", name: "图形摘要" },
];

/** Exact verified classification overrides for all 58 benchmark templates (fixing mislabeled architecture entries). */
export const BENCHMARK_FIXES = {
  bench_mcm_01: { usage: "mcm", layoutCat: "flowchart" },
  bench_mcm_02: { usage: "mcm", layoutCat: "flowchart" },
  bench_mcm_03: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_04: { usage: "mcm", layoutCat: "compare_zoom" },
  bench_mcm_05: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_06: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_07: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_08: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_09: { usage: "mcm", layoutCat: "hierarchy_causal" },
  bench_mcm_10: { usage: "mcm", layoutCat: "cycle_radial" },
  bench_mcm_11: { usage: "mcm", layoutCat: "stat_chart" },
  bench_mcm_12: { usage: "mcm", layoutCat: "compare_zoom" },
  bench_mcm_13: { usage: "mcm", layoutCat: "hierarchy_causal" },
  bench_mcm_14: { usage: "mcm", layoutCat: "stat_chart" },

  bench_cumcm_01: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_02: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_03: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_04: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_05: { usage: "cumcm", layoutCat: "flowchart" },
  bench_cumcm_06: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_07: { usage: "cumcm", layoutCat: "flowchart" },
  bench_cumcm_08: { usage: "cumcm", layoutCat: "stat_chart" },
  bench_cumcm_09: { usage: "cumcm", layoutCat: "roadmap" },

  bench_nsfc_01_microgrid: { usage: "nsfc", layoutCat: "architecture" },
  bench_nsfc_03_dtclain: { usage: "nsfc", layoutCat: "architecture" },
  bench_nsfc_08_phys: { usage: "nsfc", layoutCat: "architecture" },
  bench_nsfc_09_quad: { usage: "nsfc", layoutCat: "roadmap" },
  bench_nsfc_10_lowcarbon: { usage: "nsfc", layoutCat: "mechanism" },
  bench_nsfc_11_carbon: { usage: "nsfc", layoutCat: "cycle_radial" },
  bench_nsfc_12_adaptive: { usage: "nsfc", layoutCat: "cycle_radial" },

  bench_nat_01_corona: { usage: "nature", layoutCat: "mechanism" },
  bench_nat_02_hydrogel: { usage: "nature", layoutCat: "mechanism" },
  bench_nat_03_nanoparticle: { usage: "nature", layoutCat: "mechanism" },
  bench_nat_04_mi: { usage: "nature", layoutCat: "architecture" },
  bench_nat_05_protocols: { usage: "nature", layoutCat: "flowchart" },
  bench_nat_06_3drecon: { usage: "nature", layoutCat: "flowchart" },
  bench_nat_07_stressring: { usage: "nature", layoutCat: "architecture" },
  bench_nat_08_robottextile: { usage: "nature", layoutCat: "compare_zoom" },
  bench_nat_09_tricorr: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_10_digitalmed: { usage: "nature", layoutCat: "flowchart" },
  bench_nat_11_liquidbiopsy: { usage: "nature", layoutCat: "mechanism" },
  bench_nat_12_cellspa: { usage: "nature", layoutCat: "compare_zoom" },
  bench_nat_13_alphafold1: { usage: "nature", layoutCat: "architecture" },
  bench_nat_14_evoformer: { usage: "nature", layoutCat: "architecture" },
  bench_nat_15_af3: { usage: "nature", layoutCat: "architecture" },
  bench_nat_16_af3_fig2: { usage: "nature", layoutCat: "architecture" },
  bench_nat_17_mousebrain1: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_18_mousebrain2: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_19_mousebrain3: { usage: "nature", layoutCat: "mechanism" },
  bench_nat_20_rfdiff1: { usage: "nature", layoutCat: "flowchart" },
  bench_nat_21_rfdiff2: { usage: "nature", layoutCat: "compare_zoom" },
  bench_nat_22_fluoride: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_23_dengue2: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_24_dengue3: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_25_cortex: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_26_planetary: { usage: "nature", layoutCat: "cycle_radial" },
  bench_nat_27_biodiv2: { usage: "nature", layoutCat: "stat_chart" },
  bench_nat_28_biodiv3: { usage: "nature", layoutCat: "stat_chart" },
};

const OLD_CAT_TO_LAYOUT = {
  flowchart: "flowchart",
  architecture: "architecture",
  isometric: "architecture",
  roadmap: "roadmap",
  radial: "cycle_radial",
  lens: "compare_zoom",
  diagram: "hierarchy_causal",
  pathway: "mechanism",
  mcm_cumcm: "mechanism",
  stat_chart: "stat_chart",
  compare_zoom: "compare_zoom",
  cycle_radial: "cycle_radial",
  hierarchy_causal: "hierarchy_causal",
  mechanism: "mechanism",
  graphical_abstract: "graphical_abstract",
};

export function classifyTemplate(tpl) {
  if (!tpl) return { usage: "general", layoutCat: "architecture" };
  if (tpl.id && BENCHMARK_FIXES[tpl.id]) return BENCHMARK_FIXES[tpl.id];
  if (tpl.usage && tpl.layoutCat) return { usage: tpl.usage, layoutCat: tpl.layoutCat };

  const hay = `${tpl.id || ""} ${tpl.venue || ""} ${tpl.name || ""} ${tpl.desc || ""}`.toLowerCase();
  let usage = "general";
  if (tpl.isCustom || tpl.cat === "custom") usage = "custom";
  else if (/\bmcm\b|\bicm\b|美赛/.test(hay)) usage = "mcm";
  else if (/\bcumcm\b|国赛/.test(hay)) usage = "cumcm";
  else if (/nsfc|国自然|省自科|基金|大创|申报书|论证活页|重点研发|立项/.test(hay)) usage = "nsfc";
  else if (/nature|science|cell|lancet|npj|pnas|adv\.\s*mater|biorender/.test(hay)) usage = "nature";

  let layoutCat = OLD_CAT_TO_LAYOUT[tpl.cat] || "architecture";
  if (/图形摘要|graphical\s*abstract/.test(hay)) layoutCat = "graphical_abstract";
  else if (/热图|热力|散点|柱状|折线|箱线|小提琴|统计|曲面|等深线|等高线|umap|相关矩阵|雷达/.test(hay)) layoutCat = "stat_chart";
  else if (/对比|消融|放大|双联对照|实验结果/.test(hay)) layoutCat = "compare_zoom";
  else if (/路线|甘特|进度/.test(hay)) layoutCat = "roadmap";
  else if (/循环|辐射|放射|闭环|环形/.test(hay)) layoutCat = "cycle_radial";
  else if (/因果|韦恩|集合|决策树|层级|鱼骨|象限/.test(hay)) layoutCat = "hierarchy_causal";

  return { usage, layoutCat };
}
