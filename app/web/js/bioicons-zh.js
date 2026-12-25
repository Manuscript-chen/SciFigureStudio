/* Curated Scientific Icon Landing Groups + Full Chinese Bioicons Category & Common Name Localization */

export const FEATURED_SCI_SECTIONS = [
  {
    id: "flow",
    name: "流程与箭头",
    ids: ["lu_workflow", "lu_git_branch", "lu_git_merge", "lu_arrow_right", "lu_arrow_left_right", "lu_repeat", "lu_iteration_cw", "lu_split", "lu_merge", "lu_corner_down_right"],
  },
  {
    id: "data",
    name: "数据与图表",
    ids: ["lu_bar_chart_3", "lu_line_chart", "lu_scatter_chart", "lu_area_chart", "lu_candlestick_chart", "lu_grid_3x3", "lu_table_2", "lu_database", "lu_filter", "lu_trending_up"],
  },
  {
    id: "compute_ai",
    name: "计算与 AI",
    ids: ["lu_brain_circuit", "lu_cpu", "lu_layers", "lu_bot", "lu_network", "lu_server", "lu_cloud", "lu_code_2", "lu_scan_eye", "lu_sliders_horizontal"],
  },
  {
    id: "lab",
    name: "实验与仪器",
    ids: ["lu_microscope", "lu_flask_conical", "lu_test_tube_2", "lu_pipette", "lu_beaker", "lu_atom", "lu_thermometer", "lu_gauge", "lu_telescope", "lu_ruler"],
  },
  {
    id: "biomed",
    name: "生物与医学",
    ids: ["lu_dna", "lu_heart_pulse", "lu_stethoscope", "lu_pill", "lu_syringe", "lu_biohazard", "lu_leaf", "lu_sprout", "lu_droplets", "lu_globe"],
  },
  {
    id: "people_doc",
    name: "人物与文档",
    ids: ["lu_user", "lu_users", "lu_graduation_cap", "lu_book_open", "lu_file_text", "lu_clipboard_check", "lu_folder_tree", "lu_building_2", "lu_clock", "lu_award"],
  },
  {
    id: "annot",
    name: "标注与符号",
    ids: ["lu_target", "lu_check_circle_2", "lu_alert_triangle", "lu_shield_check", "lu_lock", "lu_search", "lu_eye", "lu_map_pin", "lu_lightbulb", "lu_bookmark"],
  },
];

export const BIO_CAT_ZH = {
  all: "全部分类",
  "Amino-Acids": "氨基酸结构",
  Animals: "实验动物",
  Blood_Immunology: "血液与免疫",
  Cell_culture: "细胞培养",
  Cell_lines: "细胞系",
  Cell_membrane: "细胞膜",
  Cell_types: "细胞类型",
  Chemistry: "化学分子",
  "Chemo-_and_Bioinformatics": "生物信息",
  Computer_hardware: "计算硬件",
  Epigenetics: "表观遗传",
  Extracellular_matrix: "细胞外基质",
  General_items: "通用科研项",
  Genetics: "遗传学",
  Genomics: "基因组学",
  Human_physiology: "人体生理",
  Imaging: "显微成像",
  Intracellular_components: "细胞器结构",
  Lab_apparatus: "实验仪器",
  Machine_Learning: "机器学习",
  Microbiology: "微生物",
  Molecular_Biology: "分子生物学",
  Molecular_modelling: "分子建模",
  Nanotechnology: "纳米技术",
  Neuroscience: "神经科学",
  Nucleic_acids: "核酸与基因",
  Oncology: "肿瘤学",
  Parasites: "寄生虫",
  "People-Other": "人物与群体",
  Peptides: "多肽结构",
  Plants_Algae: "植物与藻类",
  Procedures: "实验流程",
  Receptors_channels: "受体与通道",
  Safety_symbols: "安全标识",
  Scientific_graphs: "科研微图",
  Tissues: "组织切片",
  Viruses: "病毒学",
};

const EXACT_BIO_ZH = {
  microscope: "光学显微镜",
  mouse: "实验小鼠",
  rat: "实验大鼠",
  dna: "DNA 双螺旋",
  rna: "RNA 单链",
  antibody: "抗体 (IgG)",
  neuron: "神经元",
  brain: "大脑",
  heart: "心脏",
  lung: "肺部",
  lungs: "双肺",
  liver: "肝脏",
  kidney: "肾脏",
  stomach: "胃部",
  intestine: "肠道",
  blood_vessel: "血管",
  macrophage: "巨噬细胞",
  t_cell: "T 细胞",
  b_cell: "B 细胞",
  erythrocyte: "红细胞",
  neutrophil: "中性粒细胞",
  dendritic_cell: "树突状细胞",
  stem_cell: "干细胞",
  mitochondria: "线粒体",
  mitochondrion: "线粒体",
  nucleus: "细胞核",
  ribosome: "核糖体",
  golgi: "高尔基体",
  er: "内质网",
  membrane: "细胞膜",
  lipid_bilayer: "脂质双分子层",
  pipette: "移液枪",
  micropipette: "微量移液器",
  erlenmeyer_flask: "锥形烧瓶",
  flask: "烧瓶",
  beaker: "烧杯",
  eppendorf: "离心管",
  test_tube: "试管",
  petri_dish: "培养皿",
  microplate: "微孔板",
  centrifuge: "离心机",
  syringe: "注射器",
  virus: "病毒颗粒",
  coronavirus: "冠状病毒",
  bacteriophage: "噬菌体",
  bacteria: "细菌",
  e_coli: "大肠杆菌",
  plasmid: "质粒",
  chromosome: "染色体",
  protein: "蛋白质",
  enzyme: "酶分子",
  receptor: "膜受体",
  tumor: "肿瘤组织",
  leaf: "植物叶片",
  plant: "模式植物",
  arabidopsis: "拟南芥",
  zebrafish: "斑马鱼",
  drosophila: "果蝇",
};

const TOKEN_ZH = [
  [/microscope/i, "显微镜"],
  [/antibody|igg/i, "抗体"],
  [/neuron/i, "神经元"],
  [/synapse/i, "突触"],
  [/brain|cortex/i, "大脑"],
  [/heart/i, "心脏"],
  [/lung/i, "肺"],
  [/liver/i, "肝"],
  [/kidney/i, "肾"],
  [/mouse|mice/i, "小鼠"],
  [/rat/i, "大鼠"],
  [/human|person|patient/i, "人体"],
  [/pipette|pipet/i, "移液器"],
  [/flask/i, "烧瓶"],
  [/beaker/i, "烧杯"],
  [/centrifuge/i, "离心机"],
  [/petri|dish/i, "培养皿"],
  [/plate|well/i, "孔板"],
  [/tube|eppendorf|falcon/i, "试管"],
  [/syringe/i, "注射器"],
  [/chromosome/i, "染色体"],
  [/plasmid/i, "质粒"],
  [/dna/i, "DNA"],
  [/rna/i, "RNA"],
  [/mitochondri/i, "线粒体"],
  [/nucleus/i, "细胞核"],
  [/ribosome/i, "核糖体"],
  [/membrane|bilayer/i, "细胞膜"],
  [/receptor|channel/i, "受体通道"],
  [/protein|peptide/i, "蛋白"],
  [/enzyme/i, "酶"],
  [/macrophage/i, "巨噬细胞"],
  [/lymphocyte|t.?cell/i, "免疫细胞"],
  [/cell/i, "细胞"],
  [/virus|phage|capsid/i, "病毒"],
  [/bacteri|coli|microbe/i, "细菌"],
  [/tumor|cancer/i, "肿瘤"],
  [/blood|vessel|erythro/i, "血液"],
  [/plant|leaf|root|seed/i, "植物"],
  [/nano|particle|liposome/i, "纳米颗粒"],
  [/graph|plot|chart|curve/i, "科研曲线"],
  [/computer|server|laptop|chip|gpu/i, "计算设备"],
];

export function translateBioCategory(catId, fallback = "") {
  if (!catId) return fallback || "科研矢量";
  return BIO_CAT_ZH[catId] || fallback || String(catId).replace(/[_-]+/g, " ");
}

export function translateBioiconName(rawName, catId = "") {
  const s = String(rawName || "").trim();
  if (!s) return "科研矢量";
  const key = s.toLowerCase().replace(/[\s-]+/g, "_");
  if (EXACT_BIO_ZH[key]) return EXACT_BIO_ZH[key];
  const cleanEn = s.replace(/[-_]+/g, " ").trim();
  for (const [re, zh] of TOKEN_ZH) {
    if (re.test(cleanEn)) {
      const compact = cleanEn.length <= 14 ? cleanEn : cleanEn.slice(0, 12);
      return `${zh} · ${compact}`;
    }
  }
  const catZh = BIO_CAT_ZH[catId];
  return catZh ? `${catZh} · ${cleanEn.slice(0, 12)}` : cleanEn.slice(0, 20);
}
