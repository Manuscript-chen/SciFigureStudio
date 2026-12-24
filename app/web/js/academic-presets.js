/* Built-In Publication Flowchart & Academic Framework Presets (6 One-Click Editable Component Packs) */

export const ACADEMIC_SMARTART_META = [
  {
    id: "sa_formula_box",
    name: "虚线公式对照盒",
    icon: `<svg viewBox="0 0 40 28"><rect x="3" y="4" width="34" height="20" rx="3" fill="#f8fafc" stroke="#1e3a5f" stroke-width="1.1"/><rect x="6" y="9" width="12" height="10" rx="2" fill="#fff" stroke="#c85a32" stroke-dasharray="2.5 1.5" stroke-width="1.1"/><rect x="22" y="9" width="12" height="10" rx="2" fill="#fff" stroke="#2563eb" stroke-dasharray="2.5 1.5" stroke-width="1.1"/><path d="M19,14 h2 M20,13 v2" stroke="#334155" stroke-width="1.2"/></svg>`,
  },
  {
    id: "sa_header_zone",
    name: "顶栏任务分区框",
    icon: `<svg viewBox="0 0 40 28"><rect x="3" y="3" width="34" height="22" rx="2" fill="#fff" stroke="#991b1b" stroke-width="1.2"/><rect x="3" y="3" width="34" height="6" fill="#b91c1c"/><rect x="7" y="13" width="10" height="7" rx="1.5" fill="#4d7c0f"/><rect x="23" y="13" width="10" height="7" rx="1.5" fill="#2563eb"/><line x1="17" y1="16.5" x2="22" y2="16.5" stroke="#334155" stroke-width="1.2"/></svg>`,
  },
  {
    id: "sa_badge_cards",
    name: "徽标三联分类卡",
    icon: `<svg viewBox="0 0 40 28"><rect x="2" y="4" width="11" height="20" rx="2" fill="#fff" stroke="#4472c4" stroke-width="1"/><rect x="2" y="17" width="11" height="7" fill="#4472c4"/><circle cx="11" cy="21" r="3" fill="#fff" stroke="#4472c4" stroke-width="0.9"/><rect x="14.5" y="4" width="11" height="20" rx="2" fill="#fff" stroke="#4472c4" stroke-width="1"/><rect x="14.5" y="17" width="11" height="7" fill="#4472c4"/><circle cx="23.5" cy="21" r="3" fill="#fff" stroke="#4472c4" stroke-width="0.9"/><rect x="27" y="4" width="11" height="20" rx="2" fill="#fff" stroke="#4472c4" stroke-width="1"/><rect x="27" y="17" width="11" height="7" fill="#4472c4"/><circle cx="36" cy="21" r="3" fill="#fff" stroke="#4472c4" stroke-width="0.9"/></svg>`,
  },
  {
    id: "sa_brace_group",
    name: "花括号归组标注",
    icon: `<svg viewBox="0 0 40 28"><rect x="3" y="4" width="13" height="6" rx="1.5" fill="#e2f0d9" stroke="#548235" stroke-width="1"/><rect x="3" y="11" width="13" height="6" rx="1.5" fill="#e2f0d9" stroke="#548235" stroke-width="1"/><rect x="3" y="18" width="13" height="6" rx="1.5" fill="#e2f0d9" stroke="#548235" stroke-width="1"/><path d="M18,5 q3,0 3,4 v3 q0,2 2.5,2 q-2.5,0 -2.5,2 v3 q0,4 -3,4" fill="none" stroke="#334155" stroke-width="1.3"/><rect x="25" y="8" width="12" height="12" rx="2" fill="#fff" stroke="#548235" stroke-width="1.1"/></svg>`,
  },
  {
    id: "sa_swimlane",
    name: "中轴总线双泳道",
    icon: `<svg viewBox="0 0 40 28"><rect x="3" y="3" width="7" height="22" rx="1.5" fill="#3f5d32"/><rect x="13" y="3" width="24" height="10" rx="1.5" fill="#fff" stroke="#991b1b" stroke-width="1.1"/><rect x="13" y="3" width="24" height="3.2" fill="#b91c1c"/><rect x="13" y="15" width="24" height="10" rx="1.5" fill="#fff" stroke="#1e3a5f" stroke-width="1.1"/><rect x="13" y="15" width="24" height="3.2" fill="#1e3a5f"/></svg>`,
  },
  {
    id: "sa_dashed_zone",
    name: "虚线研究分区流",
    icon: `<svg viewBox="0 0 40 28"><rect x="3" y="4" width="34" height="20" rx="3" fill="#f8fafc" stroke="#475569" stroke-dasharray="3 2" stroke-width="1.1"/><rect x="6" y="8" width="11" height="5" rx="1.2" fill="#cfe2f3" stroke="#5b9bd5" stroke-width="0.9"/><rect x="22" y="8" width="11" height="5" rx="1.2" fill="#fff2cc" stroke="#bf9000" stroke-width="0.9"/><line x1="17" y1="10.5" x2="21.5" y2="10.5" stroke="#1e293b" stroke-width="1"/><rect x="6" y="16" width="27" height="5" rx="1.2" fill="#e2f0d9" stroke="#548235" stroke-width="0.9"/></svg>`,
  },
];

export function buildAcademicSmartArtItems(presetId, cx, cy, helpers) {
  const { mkShape, mkTxt, mkConn } = helpers;
  const items = [];

  if (presetId === "sa_formula_box") {
    const x0 = cx - 180, y0 = cy - 64;
    items.push(mkShape("rect", x0, y0, 360, 128, "#ffffff", "#548235", "", { rx: 4, sw: 1.2, z: 4, label: "公式分析外框" }));
    items.push(mkShape("rect", x0, y0, 360, 26, "#c5e0b4", "#548235", "Correlation / Formula Module", { rx: 0, sw: 1.0, tc: "#1f2937", fs: 12, z: 6, label: "分析顶栏" }));
    items.push(mkTxt("Antecedent", x0 + 18, y0 + 32, 130, 18, { fs: 10.5, bold: true, color: "#b91c1c", align: "middle" }));
    items.push(mkTxt("Consequent", x0 + 178, y0 + 32, 100, 18, { fs: 10.5, bold: true, color: "#1d4ed8", align: "middle" }));
    items.push(mkShape("dashed_frame", x0 + 16, y0 + 52, 146, 30, "#ffffff", "#b91c1c", "y = w1·x1 + w2·x2", { rx: 3, sw: 1.1, dash: "4,3", tc: "#111827", fs: 11.5, z: 10, label: "红虚线公式盒" }));
    items.push(mkTxt("+", x0 + 166, y0 + 56, 18, 22, { fs: 13, bold: true, color: "#111827", align: "middle" }));
    items.push(mkShape("dashed_frame", x0 + 188, y0 + 52, 84, 30, "#ffffff", "#1d4ed8", "m_c", { rx: 3, sw: 1.1, dash: "4,3", tc: "#111827", fs: 11.5, z: 10, label: "蓝虚线公式盒" }));
    items.push(mkConn(x0 + 274, y0 + 67, x0 + 298, y0 + 82, { style: "straight", color: "#1e293b", sw: 1.1, label: "推导细箭" }));
    items.push(mkShape("roundrect", x0 + 300, y0 + 68, 48, 28, "#f8fafc", "#64748b", "GRI", { rx: 4, sw: 1.1, tc: "#111827", fs: 11.5, z: 10, label: "输出指标" }));
    items.push(mkShape("dashed_frame", x0 + 16, y0 + 90, 146, 26, "#ffffff", "#b91c1c", "f_int, f_par", { rx: 3, sw: 1.1, dash: "4,3", tc: "#111827", fs: 11, z: 10, label: "次级条件盒" }));
    items.push(mkShape("dashed_frame", x0 + 188, y0 + 90, 84, 26, "#ffffff", "#1d4ed8", "f_max", { rx: 3, sw: 1.1, dash: "4,3", tc: "#111827", fs: 11, z: 10, label: "次级结论盒" }));
    return items;
  }

  if (presetId === "sa_header_zone") {
    const x0 = cx - 190, y0 = cy - 110;
    items.push(mkTxt("Task 1 · 核心模型预测流程", x0, y0 - 24, 380, 22, { fs: 13.5, bold: true, color: "#991b1b", align: "middle" }));
    items.push(mkShape("rect", x0, y0, 380, 220, "#ffffff", "#991b1b", "", { rx: 0, sw: 1.6, z: 4, label: "任务外框" }));
    items.push(mkShape("rect", x0, y0, 380, 30, "#b91c1c", "#b91c1c", "Model Architecture", { rx: 0, sw: 1.0, tc: "#ffffff", fs: 12.5, z: 6, label: "深红顶栏" }));
    items.push(mkShape("roundrect", x0 + 22, y0 + 48, 128, 38, "#658344", "#526b36", "特征输入与预处理", { rx: 4, sw: 1.0, tc: "#ffffff", fs: 11.5, z: 10, label: "绿色步骤1" }));
    items.push(mkShape("roundrect", x0 + 22, y0 + 116, 128, 38, "#658344", "#526b36", "模型训练与调参", { rx: 4, sw: 1.0, tc: "#ffffff", fs: 11.5, z: 10, label: "绿色步骤2" }));
    items.push(mkShape("roundrect", x0 + 216, y0 + 82, 140, 42, "#4a7ebb", "#3b6599", "预测区间与输出", { rx: 4, sw: 1.0, tc: "#ffffff", fs: 11.5, z: 10, label: "蓝色结果节点" }));
    items.push(mkConn(x0 + 86, y0 + 86, x0 + 86, y0 + 114, { style: "straight", color: "#1e293b", sw: 1.1, label: "步骤细箭" }));
    items.push(mkConn(x0 + 152, y0 + 135, x0 + 214, y0 + 105, { style: "curved_block", color: "#769a47", sw: 7, curve: 26, label: "宽带弧箭" }));
    return items;
  }

  if (presetId === "sa_badge_cards") {
    const cw = 152, ch = 150, gap = 18;
    const x0 = cx - (cw * 3 + gap * 2) / 2, y0 = cy - ch / 2;
    const defs = [
      ["Sector A", "• Core Factor 1\n• Core Factor 2\n• Core Factor 3", "#4472c4"],
      ["Sector B", "• Core Factor 1\n• Core Factor 2\n• Core Factor 3", "#2d7268"],
      ["Sector C", "• Core Factor 1\n• Core Factor 2\n• Core Factor 3", "#b85d3b"],
    ];
    defs.forEach(([title, bullets, col], i) => {
      const bx = x0 + i * (cw + gap);
      items.push(mkShape("roundrect", bx, y0, cw, ch, "#ffffff", col, "", { rx: 10, sw: 1.5, z: 6, label: `卡片·${title}` }));
      items.push(mkTxt(bullets, bx + 10, y0 + 10, cw - 20, 82, { fs: 10.5, color: "#1f2937", align: "start", z: 12 }));
      items.push(mkShape("rect", bx, y0 + ch - 46, cw, 46, col, col, "", { rx: 0, sw: 1.0, z: 8, label: `底栏·${title}` }));
      items.push(mkTxt(title, bx + 10, y0 + ch - 36, cw - 56, 26, { fs: 13, bold: true, color: "#ffffff", align: "start", z: 14 }));
      items.push(mkShape("circle", bx + cw - 44, y0 + ch - 44, 42, 42, "#ffffff", col, "★", { sw: 1.5, tc: col, fs: 16, z: 16, label: `徽标槽·${title}` }));
    });
    return items;
  }

  if (presetId === "sa_brace_group") {
    const x0 = cx - 170, y0 = cy - 72;
    ["特征维度 A", "特征维度 B", "特征维度 C"].forEach((lbl, i) => {
      items.push(mkShape("roundrect", x0, y0 + i * 52, 136, 36, "#c5e0b4", "#548235", lbl, { rx: 4, sw: 1.1, tc: "#1f2937", fs: 11.5, z: 10, label: lbl }));
    });
    items.push(mkShape("brace_right", x0 + 144, y0 + 4, 24, 134, "none", "#475569", "", { op: 0, sw: 1.5, z: 12, label: "右侧花括号" }));
    items.push(mkShape("roundrect", x0 + 178, y0 + 38, 156, 66, "#ffffff", "#548235", "综合评估与决策输出", { rx: 6, sw: 1.3, tc: "#1f2937", fs: 12, z: 10, label: "汇总输出框" }));
    return items;
  }

  if (presetId === "sa_swimlane") {
    const x0 = cx - 220, y0 = cy - 125;
    items.push(mkShape("rect", x0, y0, 44, 250, "#465e39", "#374b2c", "", { rx: 2, sw: 1.1, z: 8, label: "中轴数据流竖栏" }));
    items.push(mkTxt("数据预处理 → 核心数据集", x0 + 8, y0 + 16, 28, 218, { fs: 13, bold: true, color: "#ffffff", align: "middle", z: 14 }));
    items[items.length - 1].vertical = true;
    const lanes = [
      ["Task A · 上游建模泳道", "#b91c1c", y0],
      ["Task B · 下游验证泳道", "#1e3a5f", y0 + 132],
    ];
    lanes.forEach(([title, col, ly]) => {
      items.push(mkShape("rect", x0 + 56, ly, 384, 118, "#ffffff", col, "", { rx: 0, sw: 1.4, z: 6, label: title }));
      items.push(mkShape("rect", x0 + 56, ly, 384, 26, col, col, title, { rx: 0, sw: 1.0, tc: "#ffffff", fs: 11.5, z: 8, label: `栏头·${title}` }));
      items.push(mkShape("roundrect", x0 + 76, ly + 44, 100, 48, "#f8fafc", col, "步骤 1", { rx: 5, sw: 1.1, tc: "#1f2937", fs: 11, z: 10 }));
      items.push(mkShape("roundrect", x0 + 206, ly + 44, 100, 48, "#f8fafc", col, "步骤 2", { rx: 5, sw: 1.1, tc: "#1f2937", fs: 11, z: 10 }));
      items.push(mkShape("roundrect", x0 + 334, ly + 44, 92, 48, "#eef3f8", col, "输出", { rx: 5, sw: 1.1, tc: col, fs: 11, z: 10 }));
      items.push(mkConn(x0 + 178, ly + 68, x0 + 204, ly + 68, { style: "straight", color: "#334155", sw: 1.1 }));
      items.push(mkConn(x0 + 308, ly + 68, x0 + 332, ly + 68, { style: "straight", color: "#334155", sw: 1.1 }));
    });
    return items;
  }

  if (presetId === "sa_dashed_zone") {
    const x0 = cx - 210, y0 = cy - 110;
    items.push(mkTxt("TASK 1", x0 + 2, y0 - 22, 86, 20, { fs: 13.5, bold: true, color: "#c2593f", align: "start" }));
    items.push(mkShape("dashed_frame", x0, y0, 420, 220, "#f8fafc", "#64748b", "", { rx: 4, sw: 1.2, dash: "6,4", z: 4, label: "虚线外分区" }));
    items.push(mkTxt("PART 1", x0 + 10, y0 + 8, 72, 18, { fs: 11.5, bold: true, color: "#c2593f", align: "start" }));
    items.push(mkTxt("PART 2", x0 + 220, y0 + 8, 72, 18, { fs: 11.5, bold: true, color: "#c2593f", align: "start" }));
    items.push(mkShape("rect", x0 + 18, y0 + 36, 162, 34, "#cfe2f3", "#5b9bd5", "基础统计回归模型", { rx: 2, sw: 1.0, dash: "4,3", tc: "#111827", fs: 11.5, z: 10 }));
    items.push(mkShape("rect", x0 + 18, y0 + 104, 162, 34, "#cfe2f3", "#5b9bd5", "参数拟合与后验推断", { rx: 2, sw: 1.0, dash: "4,3", tc: "#111827", fs: 11.5, z: 10 }));
    items.push(mkShape("rect", x0 + 224, y0 + 36, 174, 34, "#fff2cc", "#bf9000", "零膨胀边界模块", { rx: 2, sw: 1.0, dash: "4,3", tc: "#111827", fs: 11.5, z: 10 }));
    items.push(mkShape("rect", x0 + 224, y0 + 104, 174, 48, "#e2f0d9", "#548235", "多指标关联分析结果", { rx: 2, sw: 1.0, tc: "#111827", fs: 11.5, z: 10 }));
    items.push(mkConn(x0 + 99, y0 + 70, x0 + 99, y0 + 102, { style: "straight", color: "#1e293b", sw: 1.1, label: "细学术箭1" }));
    items.push(mkConn(x0 + 180, y0 + 53, x0 + 222, y0 + 53, { style: "straight", color: "#1e293b", sw: 1.1, label: "细学术箭2" }));
    items.push(mkConn(x0 + 311, y0 + 70, x0 + 311, y0 + 102, { style: "straight", color: "#1e293b", sw: 1.1, label: "细学术箭3" }));
    return items;
  }

  return null;
}
