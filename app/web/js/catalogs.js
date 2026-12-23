/* Catalogs: 32 Categorized Scientific Shapes, 5 Connectors, 7 Markers, 10 Fonts, Math Symbols & ERR_* Map */

export const SHAPE_GROUPS = [
  {
    id: "basic",
    name: "基础",
    items: [
      { id: "rect", name: "矩形", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "roundrect", name: "圆角框", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "pill", name: "胶囊", icon: `<svg viewBox="0 0 44 28"><rect x="5" y="7" width="34" height="14" rx="7" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "ellipse", name: "椭圆", icon: `<svg viewBox="0 0 44 28"><ellipse cx="22" cy="14" rx="16" ry="9" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "triangle", name: "三角形", icon: `<svg viewBox="0 0 44 28"><polygon points="22,4 38,24 6,24" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "trapezoid", name: "梯形", icon: `<svg viewBox="0 0 44 28"><polygon points="12,5 32,5 39,23 5,23" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "pentagon", name: "五边形", icon: `<svg viewBox="0 0 44 28"><polygon points="22,3 38,12 32,24 12,24 6,12" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "hexagon", name: "六边形", icon: `<svg viewBox="0 0 44 28"><polygon points="12,5 32,5 39,14 32,23 12,23 5,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
    ],
  },
  {
    id: "flow",
    name: "流程",
    items: [
      { id: "diamond", name: "菱形判断", icon: `<svg viewBox="0 0 44 28"><polygon points="22,3 38,14 22,25 6,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "parallelogram", name: "输入输出", icon: `<svg viewBox="0 0 44 28"><polygon points="11,5 39,5 33,23 5,23" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "header_card", name: "标题卡片", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="4" width="32" height="20" rx="3" fill="#fff" stroke="#2563eb" stroke-width="1.5"/><rect x="6" y="4" width="32" height="6" rx="2" fill="#2563eb"/></svg>` },
      { id: "stacked_cards", name: "堆叠卡片", icon: `<svg viewBox="0 0 44 28"><rect x="11" y="3" width="27" height="16" rx="3" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><rect x="6" y="8" width="27" height="16" rx="3" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "doc_fold", name: "折角文档", icon: `<svg viewBox="0 0 44 28"><path d="M9,4h19l7,7v13H9z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M28,4v7h7" fill="none" stroke="#2563eb" stroke-width="1.3"/></svg>` },
      { id: "subroutine", name: "子流程框", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><line x1="11" y1="5" x2="11" y2="23" stroke="#2563eb" stroke-width="1.4"/><line x1="33" y1="5" x2="33" y2="23" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "dashed_frame", name: "虚线分组", icon: `<svg viewBox="0 0 44 28"><rect x="5" y="4" width="34" height="20" rx="5" fill="#f8fafc" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="4 2.5"/></svg>` },
      { id: "corners", name: "四角标框", icon: `<svg viewBox="0 0 44 28"><path d="M6,11V5h6 M32,5h6v6 M6,17v6h6 M32,23h6v-6" fill="none" stroke="#2563eb" stroke-width="1.8"/></svg>` },
    ],
  },
  {
    id: "sci3d",
    name: "立体",
    items: [
      { id: "slab25d", name: "2.5D 托台", icon: `<svg viewBox="0 0 44 28"><polygon points="10,8 34,8 40,20 4,20" fill="#bfdbfe"/><rect x="4" y="20" width="36" height="3.5" fill="#2563eb"/></svg>` },
      { id: "cube3d", name: "3D 算力盒", icon: `<svg viewBox="0 0 44 28"><polygon points="13,5 37,5 31,11 7,11" fill="#dbeafe" stroke="#2563eb" stroke-width="1.3"/><rect x="7" y="11" width="24" height="13" fill="#eff6ff" stroke="#2563eb" stroke-width="1.3"/><polygon points="31,11 37,5 37,18 31,24" fill="#93c5fd" stroke="#2563eb" stroke-width="1.3"/></svg>` },
      { id: "layer_stack3d", name: "层叠网络", icon: `<svg viewBox="0 0 44 28"><polygon points="12,5 38,5 32,11 6,11" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><polygon points="12,11 38,11 32,17 6,17" fill="#bfdbfe" stroke="#2563eb" stroke-width="1.2"/><polygon points="12,17 38,17 32,23 6,23" fill="#93c5fd" stroke="#2563eb" stroke-width="1.2"/></svg>` },
      { id: "cylinder", name: "圆柱存储", icon: `<svg viewBox="0 0 44 28"><path d="M11,8v12c0,2.8 4.9,5 11,5s11-2.2 11-5V8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><ellipse cx="22" cy="8" rx="11" ry="4" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "cloud", name: "云端轮廓", icon: `<svg viewBox="0 0 44 28"><path d="M13,22h19a6,6 0 0,0 1-11.9A8,8 0 0,0 17.5,8a6.5,6.5 0 0,0-5.5,6.4A5,5 0 0,0 13,22z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "op_plus", name: "求和 ⊕", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="14" r="9.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/><path d="M22,9v10 M17,14h10" stroke="#2563eb" stroke-width="1.7"/></svg>` },
      { id: "op_mul", name: "乘积 ⊗", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="14" r="9.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/><path d="M18,10l8,8 M26,10l-8,8" stroke="#2563eb" stroke-width="1.7"/></svg>` },
      { id: "op_sigma", name: "聚合 Σ", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="14" r="9.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/><path d="M26,9.5h-8l4.5,4.5-4.5,4.5h8" fill="none" stroke="#2563eb" stroke-width="1.6" stroke-linejoin="round"/></svg>` },
    ],
  },
  {
    id: "callout",
    name: "标注",
    items: [
      { id: "brace_l", name: "左花括号 {", icon: `<svg viewBox="0 0 44 28"><path d="M27,4c-5,0-5,4-5,8 0,2-2,2-4,2 2,0 4,0 4,2 0,4 0,8 5,8" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/></svg>` },
      { id: "brace_r", name: "右花括号 }", icon: `<svg viewBox="0 0 44 28"><path d="M17,4c5,0 5,4 5,8 0,2 2,2 4,2 -2,0-4,0-4,2 0,4 0,8-5,8" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/></svg>` },
      { id: "brace_t", name: "横花括号", icon: `<svg viewBox="0 0 44 28"><path d="M6,20c0-5 5-5 12-5 3,0 4-2 4-4 0,2 1,4 4,4 7,0 12,0 12,5" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/></svg>` },
      { id: "callout", name: "气泡批注", icon: `<svg viewBox="0 0 44 28"><path d="M7,5h30a2,2 0 0,1 2,2v11a2,2 0 0,1-2,2H18l-6,5v-5H7a2,2 0 0,1-2-2V7a2,2 0 0,1 2-2z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "banner_tag", name: "标签旗", icon: `<svg viewBox="0 0 44 28"><polygon points="6,6 32,6 39,14 32,22 6,22" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "chevron_step", name: "步骤人字", icon: `<svg viewBox="0 0 44 28"><polygon points="6,6 31,6 38,14 31,22 6,22 13,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "wide_bi_arrow", name: "双向宽箭", icon: `<svg viewBox="0 0 44 28"><polygon points="5,14 13,7 13,11 31,11 31,7 39,14 31,21 31,17 13,17 13,21" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "cycle_arc", name: "循环箭头", icon: `<svg viewBox="0 0 44 28"><path d="M31,10a9,9 0 1,0 1.5,8" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/><polygon points="33,6 35,12 29,11" fill="#2563eb"/></svg>` },
      { id: "table3", name: "三线表", icon: `<svg viewBox="0 0 44 28"><line x1="6" y1="6" x2="38" y2="6" stroke="#0f172a" stroke-width="2"/><line x1="6" y1="11" x2="38" y2="11" stroke="#0f172a" stroke-width="1"/><line x1="6" y1="22" x2="38" y2="22" stroke="#0f172a" stroke-width="2"/><path d="M10,16h6 M20,16h6 M30,16h5" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "scalebar", name: "比例尺", icon: `<svg viewBox="0 0 44 28"><line x1="8" y1="19" x2="36" y2="19" stroke="#2563eb" stroke-width="2"/><line x1="8" y1="15" x2="8" y2="21" stroke="#2563eb" stroke-width="1.8"/><line x1="36" y1="15" x2="36" y2="21" stroke="#2563eb" stroke-width="1.8"/><text x="22" y="13" text-anchor="middle" font-size="8" font-weight="700" fill="#0f172a">50μm</text></svg>` },
      { id: "legend_strip", name: "图例条", icon: `<svg viewBox="0 0 44 28"><rect x="4" y="8" width="36" height="12" rx="3" fill="#fff" stroke="#cbd5e1"/><rect x="8" y="12" width="6" height="4" rx="1" fill="#3C5488"/><rect x="19" y="12" width="6" height="4" rx="1" fill="#00A087"/><rect x="30" y="12" width="6" height="4" rx="1" fill="#E64B35"/></svg>` },
      { id: "subfig_badge", name: "子图标号", icon: `<svg viewBox="0 0 44 28"><rect x="10" y="5" width="24" height="18" rx="4" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><text x="22" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">(a)</text></svg>` },
    ],
  },
  {
    id: "hardware",
    name: "硬件",
    items: [
      { id: "icon_camera", name: "视觉相机", icon: `<svg viewBox="0 0 44 28"><rect x="9" y="8" width="26" height="16" rx="3" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><circle cx="22" cy="16" r="4.8" fill="#fff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_mic", name: "麦克风", icon: `<svg viewBox="0 0 44 28"><rect x="18" y="4" width="8" height="13" rx="4" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M14,14c0,4.5 3.5,7 8,7s8-2.5 8-7 M22,21v4 M17,25h10" fill="none" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_wave", name: "声学波形", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" rx="3" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/><path d="M9,14h4l3-6 4,12 4-12 3,9 3-3h5" fill="none" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "icon_sensor", name: "传感器", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="16" r="3.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M15,10a10,10 0 0,1 14,0 M11,7a15,15 0 0,1 22,0 M22,20v5" fill="none" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_chip", name: "AI 芯片", icon: `<svg viewBox="0 0 44 28"><rect x="14" y="6" width="16" height="16" rx="2.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><rect x="18" y="10" width="8" height="8" rx="1" fill="#fff" stroke="#2563eb" stroke-width="1.2"/><path d="M18,3v3 M26,3v3 M18,22v3 M26,22v3 M10,10h4 M10,18h4 M30,10h4 M30,18h4" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "icon_server", name: "边缘主机", icon: `<svg viewBox="0 0 44 28"><rect x="10" y="4" width="24" height="6" rx="1.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/><rect x="10" y="11" width="24" height="6" rx="1.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/><rect x="10" y="18" width="24" height="6" rx="1.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "icon_phone", name: "手机终端", icon: `<svg viewBox="0 0 44 28"><rect x="15" y="3" width="14" height="22" rx="3" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><rect x="17.5" y="6" width="9" height="14" fill="#fff" stroke="#2563eb" stroke-width="1"/></svg>` },
      { id: "icon_robot", name: "机器人", icon: `<svg viewBox="0 0 44 28"><rect x="11" y="7" width="22" height="15" rx="4" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><circle cx="18" cy="14" r="1.8" fill="#2563eb"/><circle cx="26" cy="14" r="1.8" fill="#2563eb"/><path d="M22,3v4 M17,19h10" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_uav", name: "无人机", icon: `<svg viewBox="0 0 44 28"><rect x="17" y="11" width="10" height="6" rx="2" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/><path d="M17,12L10,7 M27,12L34,7 M17,16L10,21 M27,16L34,21" stroke="#2563eb" stroke-width="1.4"/><ellipse cx="10" cy="7" rx="4.5" ry="1.5" fill="#fff" stroke="#2563eb"/><ellipse cx="34" cy="7" rx="4.5" ry="1.5" fill="#fff" stroke="#2563eb"/></svg>` },
      { id: "icon_solar", name: "光伏板", icon: `<svg viewBox="0 0 44 28"><polygon points="12,6 32,6 36,19 8,19" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M18,6l-2,13 M26,6l2,13 M10,12.5h24 M22,19v5 M16,24h12" stroke="#2563eb" stroke-width="1.3"/></svg>` },
      { id: "icon_battery", name: "储能电池", icon: `<svg viewBox="0 0 44 28"><rect x="8" y="8" width="24" height="12" rx="2.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><rect x="32" y="11" width="3.5" height="6" rx="1" fill="#2563eb"/><polygon points="21,10 17,14.5 20,14.5 19,18 23.5,13.5 20.5,13.5" fill="#2563eb"/></svg>` },
      { id: "icon_user", name: "用户角色", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="9" r="4.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M12,24c0-5.5 4.2-8.5 10-8.5s10,3 10,8.5z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
    ],
  },
  {
    id: "science",
    name: "科研",
    items: [
      { id: "icon_brain", name: "神经网络", icon: `<svg viewBox="0 0 44 28"><circle cx="11" cy="9" r="2.5" fill="#eff6ff" stroke="#2563eb"/><circle cx="11" cy="19" r="2.5" fill="#eff6ff" stroke="#2563eb"/><circle cx="22" cy="6" r="2.5" fill="#eff6ff" stroke="#2563eb"/><circle cx="22" cy="14" r="2.5" fill="#eff6ff" stroke="#2563eb"/><circle cx="22" cy="22" r="2.5" fill="#eff6ff" stroke="#2563eb"/><circle cx="33" cy="14" r="2.5" fill="#eff6ff" stroke="#2563eb"/><path d="M13.5,9L19.5,6 M13.5,9L19.5,14 M13.5,19L19.5,14 M13.5,19L19.5,22 M24.5,6L30.5,14 M24.5,14L30.5,14 M24.5,22L30.5,14" stroke="#2563eb" stroke-width="1.1"/></svg>` },
      { id: "icon_tensor", name: "特征张量", icon: `<svg viewBox="0 0 44 28"><rect x="17" y="4" width="14" height="14" fill="#dbeafe" stroke="#2563eb" stroke-width="1.2"/><rect x="13" y="8" width="14" height="14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.3"/><rect x="9" y="12" width="14" height="14" fill="#fff" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "icon_matrix", name: "注意矩阵", icon: `<svg viewBox="0 0 44 28"><rect x="12" y="4" width="20" height="20" rx="2" fill="#fff" stroke="#2563eb" stroke-width="1.4"/><rect x="12" y="4" width="6.6" height="6.6" fill="#2563eb"/><rect x="18.6" y="10.6" width="6.8" height="6.8" fill="#60a5fa"/><rect x="25.4" y="17.4" width="6.6" height="6.6" fill="#2563eb"/></svg>` },
      { id: "icon_lock", name: "隐私加密", icon: `<svg viewBox="0 0 44 28"><path d="M17,12V9a5,5 0 0,1 10,0v3" fill="none" stroke="#2563eb" stroke-width="1.6"/><rect x="13" y="12" width="18" height="12" rx="2.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_shield", name: "可信安全", icon: `<svg viewBox="0 0 44 28"><path d="M22,3l11,4v7c0,6-4.5,9.5-11,11.5C15.5,23.5 11,20 11,14V7z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M17.5,14l3,3 6-6" fill="none" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "icon_clock", name: "时序双轨", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="14" r="10" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M22,8v6l4.5,2.5" fill="none" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "icon_filter", name: "门控漏斗", icon: `<svg viewBox="0 0 44 28"><polygon points="10,5 34,5 25,15 25,24 19,21 19,15" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_gear", name: "优化控制", icon: `<svg viewBox="0 0 44 28"><circle cx="22" cy="14" r="6.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><circle cx="22" cy="14" r="2.5" fill="#fff" stroke="#2563eb" stroke-width="1.4"/><path d="M22,4v3 M22,21v3 M12,14h3 M29,14h3" stroke="#2563eb" stroke-width="1.6"/></svg>` },
      { id: "icon_doc", name: "知识文档", icon: `<svg viewBox="0 0 44 28"><path d="M13,4h13l5,5v15H13z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><path d="M17,13h10 M17,17h10 M17,21h6" stroke="#2563eb" stroke-width="1.3"/></svg>` },
      { id: "icon_image", name: "图像模态", icon: `<svg viewBox="0 0 44 28"><rect x="10" y="5" width="24" height="18" rx="2.5" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><circle cx="16.5" cy="11" r="2" fill="#2563eb"/><path d="M11,21l6-6 4,4 4-4 7,6" fill="none" stroke="#2563eb" stroke-width="1.4"/></svg>` },
      { id: "icon_flask", name: "实验样本", icon: `<svg viewBox="0 0 44 28"><path d="M18,4h8 M20,4v7l-6,10a2,2 0 0,0 1.7,3h12.6a2,2 0 0,0 1.7-3l-6-10V4" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
      { id: "icon_dna", name: "分子序列", icon: `<svg viewBox="0 0 44 28"><path d="M15,4c0,6 14,6 14,10s-14,4-14,10 M29,4c0,6-14,6-14,10s14,4 14,10" fill="none" stroke="#2563eb" stroke-width="1.5"/><path d="M17,8h10 M17,20h10" stroke="#2563eb" stroke-width="1.2"/></svg>` },
    ],
  },
];

export const SHAPES_CATALOG = SHAPE_GROUPS.flatMap((g) => g.items);

export const CONNECTOR_STYLES = [
  { id: "straight", name: "直线箭头", icon: `<svg viewBox="0 0 44 24"><line x1="6" y1="18" x2="35" y2="6" stroke="#2563eb" stroke-width="2"/><polygon points="32,3 39,5 35,10" fill="#2563eb"/></svg>` },
  { id: "elbow", name: "正交折线", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 H22 V6 H35" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,3 40,6 33,9" fill="#2563eb"/></svg>` },
  { id: "curved", name: "贝塞尔弧线", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 Q22,2 36,15" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,17 40,17 37,11" fill="#2563eb"/></svg>` },
  { id: "block_arrow", name: "实心块状箭", icon: `<svg viewBox="0 0 44 24"><polygon points="5,9 29,9 29,5 39,12 29,19 29,15 5,15" fill="#2563eb"/></svg>` },
  { id: "double_chevron", name: "双折跨层箭", icon: `<svg viewBox="0 0 44 24"><path d="M8,6l10,6-10,6h6l10-6-10-6z M22,6l10,6-10,6h6l10-6-10-6z" fill="#2563eb"/></svg>` },
];

export const MARKER_OPTIONS = [
  { id: "none", name: "无" },
  { id: "arrow", name: "实心箭" },
  { id: "open_arrow", name: "空心箭" },
  { id: "stealth", name: "燕尾箭" },
  { id: "dot", name: "圆点" },
  { id: "diamond", name: "菱形" },
  { id: "tbar", name: "阻断 —|" },
];

export const DASH_OPTIONS = [
  { id: "none", name: "实线" },
  { id: "7,4", name: "长虚" },
  { id: "4,3", name: "短虚" },
  { id: "8,3,2,3", name: "点划" },
  { id: "2,4", name: "圆点" },
];

export const FONT_FAMILIES = [
  { id: "Noto Sans SC, Microsoft YaHei, sans-serif", name: "思源黑体（推荐·中文）" },
  { id: "Microsoft YaHei, Noto Sans SC, sans-serif", name: "微软雅黑（中文通用）" },
  { id: "SimHei, Noto Sans SC, sans-serif", name: "黑体（标题加粗）" },
  { id: "Noto Serif SC, SimSun, serif", name: "思源宋体（论文正文）" },
  { id: "SimSun, Noto Serif SC, serif", name: "宋体（国标传统）" },
  { id: "KaiTi, STKaiti, serif", name: "楷体（注释说明）" },
  { id: "Times New Roman, Noto Serif SC, serif", name: "Times New Roman（推荐·英数）" },
  { id: "Arial, Noto Sans SC, sans-serif", name: "Arial（无衬线英数）" },
  { id: "Cambria, Times New Roman, serif", name: "Cambria（数学英数）" },
  { id: "Consolas, Courier New, monospace", name: "Consolas（代码协议）" },
];

export const MATH_SYMBOLS = [
  { label: "α", code: "\\alpha " },
  { label: "β", code: "\\beta " },
  { label: "θ", code: "\\theta " },
  { label: "λ", code: "\\lambda " },
  { label: "σ", code: "\\sigma " },
  { label: "Δ", code: "\\Delta " },
  { label: "分式", code: "\\frac{a}{b}" },
  { label: "上下标", code: "x_i^{(k)}" },
  { label: "求和", code: "\\sum_{i=1}^{N} " },
  { label: "积分", code: "\\int_{a}^{b} " },
  { label: "根号", code: "\\sqrt{x}" },
  { label: "梯度", code: "\\nabla_{\\theta} " },
  { label: "偏导", code: "\\frac{\\partial y}{\\partial x}" },
  { label: "≤", code: "\\le " },
  { label: "≥", code: "\\ge " },
  { label: "≠", code: "\\neq " },
  { label: "→", code: "\\to " },
  { label: "∈", code: "\\in " },
];

export const MATH_PRESETS = [
  { name: "损失函数", latex: "\\mathcal{L} = \\alpha L_{\\mathrm{rec}} + \\beta \\sum_{i=1}^{N} \\|x_i - \\hat{x}_i\\|_2^2" },
  { name: "注意力", latex: "\\mathrm{Attn}(Q,K,V) = \\mathrm{softmax}\\left(\\frac{QK^T}{\\sqrt{d_k}}\\right)V" },
  { name: "状态更新", latex: "h_t = \\sigma(W_x x_t + W_h h_{t-1} + b)" },
  { name: "双时间", latex: "t_0 \\le t_r,\\quad v_0 \\to v_1" },
];

export const GLOBAL_PALETTES = [
  { id: "original", name: "原图配色", dots: ["#3b82f6", "#10b981", "#f59e0b"], primary: "#2563eb", secondary: "#14968e", accent: "#e07a32", ink: "#17202e" },
  { id: "okabe_ito", name: "Okabe-Ito 色盲友好", dots: ["#0072B2", "#009E73", "#E69F00"], primary: "#0072B2", secondary: "#009E73", accent: "#E69F00", ink: "#111827" },
  { id: "npg_classic", name: "Nature / NPG", dots: ["#3C5488", "#00A087", "#E64B35"], primary: "#3C5488", secondary: "#00A087", accent: "#E64B35", ink: "#17202e" },
  { id: "sky_clear", name: "清朗空天", dots: ["#3368c6", "#58b368", "#f0a030"], primary: "#3368c6", secondary: "#4da362", accent: "#e68a2e", ink: "#17202e" },
  { id: "pearl_glass", name: "珍珠通透", dots: ["#39387a", "#4da86b", "#d97a7e"], primary: "#39387a", secondary: "#4da86b", accent: "#d97a7e", ink: "#1b1d33" },
  { id: "mineral_quad", name: "清润彩韵", dots: ["#4d9a86", "#e46c63", "#e5a83b"], primary: "#4d9a86", secondary: "#e46c63", accent: "#e5a83b", ink: "#1f2933" },
  { id: "cobalt_editorial", name: "期刊钴蓝", dots: ["#2563eb", "#475569", "#94a3b8"], primary: "#2563eb", secondary: "#475569", accent: "#0284c7", ink: "#181e26" },
  { id: "warm_ink", name: "暖米墨灰", dots: ["#9f3a38", "#2d7a78", "#c28b42"], primary: "#9f3a38", secondary: "#2d7a78", accent: "#c28b42", ink: "#241f1c" },
];

export const CANVAS_STYLES = [
  { id: "pure_white", name: "纯白纸底", bg: "#ffffff", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#cbd5e1"/></svg>` },
  { id: "warm_paper", name: "浅暖米纸", bg: "#faf7f1", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#faf7f1" stroke="#d8ccb4"/></svg>` },
  { id: "ice_mist", name: "极淡冰蓝", bg: "#f5f9ff", frame: "none", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#f5f9ff" stroke="#cbdcf4"/></svg>` },
  { id: "open_corners", name: "开放四角标", bg: "#ffffff", frame: "corners", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff"/><path d="M11,13V8h7 M62,8h7v5 M11,25v5h7 M62,30h7v-5" fill="none" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "journal_topbar", name: "期刊顶细线", bg: "#ffffff", frame: "journal_rule", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#e2e8f0"/><line x1="11" y1="9" x2="69" y2="9" stroke="#0f172a" stroke-width="1.8"/></svg>` },
  { id: "blueprint_grid", name: "淡点阵纸", bg: "#ffffff", frame: "dotgrid", thumb: `<svg viewBox="0 0 80 38"><rect x="6" y="4" width="68" height="30" fill="#fff" stroke="#e2e8f0"/><circle cx="24" cy="19" r="1.2" fill="#94a3b8"/><circle cx="40" cy="19" r="1.2" fill="#94a3b8"/><circle cx="56" cy="19" r="1.2" fill="#94a3b8"/></svg>` },
];

export const PLATE_STYLES = [
  { id: "keep", name: "保持原样" },
  { id: "slab_25d", name: "2.5D 托台" },
  { id: "soft_dashed_quad", name: "柔彩虚线框" },
  { id: "open_bracket", name: "开放四角标" },
  { id: "pastel_ribbon", name: "无框柔彩带" },
  { id: "hairline_card", name: "白底细线框" },
  { id: "frameless", name: "彻底去框" },
];

export const SWATCHES = [
  { hex: "", name: "原色" },
  { hex: "#0f172a", name: "深墨" },
  { hex: "#2563eb", name: "钴蓝" },
  { hex: "#0284c7", name: "天蓝" },
  { hex: "#0f766e", name: "松青" },
  { hex: "#16a34a", name: "翠绿" },
  { hex: "#d97706", name: "杏金" },
  { hex: "#dc2626", name: "朱红" },
  { hex: "#4338ca", name: "靛青" },
  { hex: "#64748b", name: "岩灰" },
];

export const ERROR_MESSAGES = {
  ERR_EMPTY_INSTRUCTION: "请先输入修改要求。",
  ERR_AI_UNAVAILABLE: "本机未找到 Antigravity 命令行，可点“复制指令”交给外部对话窗口。",
  ERR_AI_BUSY: "AI 正在改图，请稍等或点“停止”。",
  ERR_NON_LOOPBACK: "为了安全，这项操作只允许在本机桌面窗口执行。",
  ERR_PAIR_REQUIRED: "请先扫电脑屏幕二维码或输入 6 位配对码解锁手机端 AI。",
  ERR_PAIR_INVALID: "配对码不对或已刷新，请核对电脑上的最新 6 位数字。",
  ERR_PAIR_LOCKED: "配对码输错次数过多，请 1 分钟后再试或刷新电脑口令。",
  ERR_INVALID_HOST: "请求地址不受信任，已拦截。",
  ERR_INVALID_ORIGIN: "跨站请求已拦截。",
  ERR_PATH_BLOCKED: "路径包含受保护系统目录或敏感文件，已拦截。",
  ERR_DIR_NOT_FOUND: "找不到对应的项目目录。",
  ERR_NOT_FOUND: "找不到对应的画布元素或接口。",
  ERR_INVALID_JSON: "提交的数据格式有误，请重试。",
  ERR_LOCKED_BY_HUMAN: "该元素已锁定，请先解锁再改。",
  ERR_INVALID_OP: "画布修改参数不完整。",
  ERR_UNSUPPORTED_OP: "包含当前版本未支持的操作。",
  ERR_MATH_SYNTAX: "公式语法有误，请检查括号或 LaTeX 写法。",
  ERR_CHART_DATA: "图表数据格式有误，请检查表头与逗号/制表符分隔的数值。",
  ERR_RENDER_TOOL_MISSING: "缺少 600 DPI 渲染脚本，已先保存 SVG。",
  ERR_PPTX_TOOL_MISSING: "缺少 PPTX 转换脚本。",
  ERR_EXPORT_FAILED: "导出未完成，请重试。",
  ERR_PICKER_FAILED: "无法弹出目录选择器。",
  ERR_NETWORK: "无法连接本地服务，请确认工作台仍在运行。",
};
