/* 200+ Searchable, Recolorable, Favoritable Pure-Vector Icon Studio (Insert & In-Place Same-Type Swap) */

import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const SWATCH_TINTS = ["#1e293b", "#2563eb", "#0f766e", "#d97706", "#dc2626", "#7c3aed", "#0284c7", "#475569"];

const mkNum = (n) => `<circle cx="12" cy="12" r="9"/><text x="12" y="15.8" text-anchor="middle" font-size="${n >= 10 ? 8.5 : 10.5}" font-weight="700" fill="currentColor" stroke="none">${n}</text>`;
const mkSym = (ch, fs = 14) => `<text x="12" y="16.5" text-anchor="middle" font-size="${fs}" font-weight="700" fill="currentColor" stroke="none">${ch}</text>`;

export const ICON_CATEGORIES = [
  { id: "featured", name: "精选" },
  { id: "arrows", name: "箭头方向" },
  { id: "symbols", name: "公式符号" },
  { id: "geometry", name: "基础几何" },
  { id: "people", name: "人物角色" },
  { id: "science", name: "科研教育" },
  { id: "hardware", name: "硬件算力" },
  { id: "data", name: "数据流程" },
  { id: "nature", name: "自然生活" },
];

/* 190+ Curated + Programmatic Crisp 24x24 Pure-Vector Icons */
export const ICON_CATALOG = [
  // --- 箭头方向 (32) ---
  { id: "ic_arr_r", c: "arrows", f: 1, n: "右箭头", kw: "right next", p: `<path d="M4 12h16M14 6l6 6-6 6"/>` },
  { id: "ic_arr_l", c: "arrows", n: "左箭头", kw: "left back", p: `<path d="M20 12H4M10 6l-6 6 6 6"/>` },
  { id: "ic_arr_u", c: "arrows", n: "上箭头", kw: "up rise", p: `<path d="M12 20V4M6 10l6-6 6 6"/>` },
  { id: "ic_arr_d", c: "arrows", f: 1, n: "下箭头", kw: "down flow", p: `<path d="M12 4v16M6 14l6 6 6-6"/>` },
  { id: "ic_arr_lr", c: "arrows", n: "水平双向", kw: "bi horizontal", p: `<path d="M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4"/>` },
  { id: "ic_arr_ud", c: "arrows", n: "垂直双向", kw: "bi vertical", p: `<path d="M12 4v16M8 8l4-4 4 4M8 16l4 4 4-4"/>` },
  { id: "ic_arr_dbl_r", c: "arrows", f: 1, n: "双右箭头", kw: "fast forward", p: `<path d="M6 6l6 6-6 6M13 6l6 6-6 6"/>` },
  { id: "ic_arr_dbl_l", c: "arrows", n: "双左箭头", kw: "rewind", p: `<path d="M18 6l-6 6 6 6M11 6l-6 6 6 6"/>` },
  { id: "ic_arr_chev_r", c: "arrows", f: 1, n: "尖角右", kw: "chevron right", p: `<path d="M9 5l7 7-7 7"/>` },
  { id: "ic_arr_chev_d", c: "arrows", n: "尖角下", kw: "chevron down", p: `<path d="M5 9l7 7 7-7"/>` },
  { id: "ic_arr_chev_u", c: "arrows", n: "尖角上", kw: "chevron up", p: `<path d="M5 15l7-7 7 7"/>` },
  { id: "ic_arr_chev_l", c: "arrows", n: "尖角左", kw: "chevron left", p: `<path d="M15 5l-7 7 7 7"/>` },
  { id: "ic_arr_cyc2", c: "arrows", n: "双环循环", kw: "cycle sync loop", p: `<path d="M4 12a8 8 0 0 1 13.7-5.6L20 9M20 4v5h-5M20 12a8 8 0 0 1-13.7 5.6L4 15M4 20v-5h5"/>` },
  { id: "ic_arr_cw", c: "arrows", n: "顺时针旋转", kw: "rotate cw", p: `<path d="M20 12a8 8 0 1 1-2.3-5.7L20 9M20 4v5h-5"/>` },
  { id: "ic_arr_ccw", c: "arrows", n: "逆时针撤销", kw: "rotate ccw undo", p: `<path d="M4 12a8 8 0 1 0 2.3-5.7L4 9M4 4v5h5"/>` },
  { id: "ic_arr_rep", c: "arrows", n: "方框循环", kw: "repeat loop", p: `<path d="M17 2l4 4-4 4M3 11V9a4 4 0 0 1 4-4h14M7 22l-4-4 4-4M21 13v2a4 4 0 0 1-4 4H3"/>` },
  { id: "ic_arr_shuf", c: "arrows", n: "交叉路由", kw: "shuffle cross", p: `<path d="M16 3h5v5M4 20L21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/>` },
  { id: "ic_arr_exch", c: "arrows", n: "对向交换", kw: "exchange swap", p: `<path d="M4 8h16l-4-4M20 16H4l4 4"/>` },
  { id: "ic_arr_split", c: "arrows", n: "三路分流", kw: "branch split fork", p: `<path d="M12 20V5M8 9l4-4 4 4M12 14c0-3 4-4 6-6M15 8h3v3M12 14c0-3-4-4-6-6M9 8H6v3"/>` },
  { id: "ic_arr_merge", c: "arrows", n: "多路归并", kw: "merge converge", p: `<path d="M12 20V6M6 5c0 4 6 5 6 9M18 5c0 4-6 5-6 9M8 16l4 4 4-4"/>` },
  { id: "ic_arr_exp", c: "arrows", n: "四角展开", kw: "expand maximize", p: `<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>` },
  { id: "ic_arr_cmp", c: "arrows", n: "收敛聚焦", kw: "compress focus", p: `<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>` },
  { id: "ic_arr_move", c: "arrows", n: "四向移动", kw: "move pan", p: `<path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"/>` },
  { id: "ic_arr_up_tray", c: "arrows", n: "上传输出", kw: "upload export", p: `<path d="M12 15V4M7 9l5-5 5 5M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>` },
  { id: "ic_arr_dn_tray", c: "arrows", n: "下载输入", kw: "download import", p: `<path d="M12 4v11M7 10l5 5 5-5M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>` },
  { id: "ic_arr_turn_r", c: "arrows", n: "右弯转折", kw: "turn right", p: `<path d="M7 20V11a4 4 0 0 1 4-4h8M15 3l4 4-4 4"/>` },
  { id: "ic_arr_uturn", c: "arrows", n: "U形反馈", kw: "uturn feedback", p: `<path d="M9 14l-4-4 4-4M5 10h9a5 5 0 0 1 0 10h-4"/>` },
  { id: "ic_arr_send", c: "arrows", n: "发送指针", kw: "send pointer", p: `<polygon points="3,11 21,3 13,21 11,13"/>` },
  { id: "ic_arr_tri_loop", c: "arrows", n: "三向循环", kw: "recycle triple", p: `<path d="M7 19H4.8a2 2 0 0 1-1.7-3L5 12M11 4.5l1-1.7a2 2 0 0 1 3.4 0L17.5 6M20 14l1 1.8a2 2 0 0 1-1.7 3H15M8 16l2 3-2 3"/>` },
  { id: "ic_arr_in_box", c: "arrows", n: "进入接口", kw: "login input", p: `<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4M10 17l5-5-5-5M15 12H3"/>` },
  { id: "ic_arr_out_box", c: "arrows", n: "输出接口", kw: "logout output", p: `<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>` },
  { id: "ic_arr_trend", c: "arrows", n: "上升趋势", kw: "trend growth", p: `<path d="M3 17l6-6 4 4 8-8M15 7h6v6"/>` },

  // --- 公式符号与序号 (32 — Screenshot #3) ---
  ...[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => ({ id: `ic_num_${n}`, c: "symbols", f: n === 1 ? 1 : 0, n: `序号 ${n}`, kw: `step number ${n}`, p: mkNum(n) })),
  { id: "ic_sym_ok", c: "symbols", f: 1, n: "对勾", kw: "check pass yes", p: `<path d="M4 12.5l5.2 5.2L20 6.5"/>` },
  { id: "ic_sym_ok_box", c: "symbols", f: 1, n: "方框勾选", kw: "checkbox done", p: `<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M7.5 12l3 3 6-6"/>` },
  { id: "ic_sym_ok_cir", c: "symbols", n: "圆圈通过", kw: "verified ok", p: `<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8 5.4-5.8"/>` },
  { id: "ic_sym_x", c: "symbols", f: 1, n: "叉号拒绝", kw: "close reject no", p: `<path d="M5 5l14 14M19 5L5 19"/>` },
  { id: "ic_sym_x_cir", c: "symbols", n: "圆圈禁止", kw: "error fail", p: `<circle cx="12" cy="12" r="9"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7"/>` },
  { id: "ic_sym_warn", c: "symbols", n: "三角警示", kw: "warning alert", p: `<path d="M10.3 3.8L2.6 17.5A1.8 1.8 0 0 0 4.2 20h15.6a1.8 1.8 0 0 0 1.6-2.5L13.7 3.8a1.8 1.8 0 0 0-3.4 0zM12 9.5v4.2M12 16.8h.01"/>` },
  { id: "ic_sym_info", c: "symbols", n: "圆圈感叹", kw: "info notice", p: `<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>` },
  { id: "ic_sym_q", c: "symbols", n: "问号疑问", kw: "question help", p: `<circle cx="12" cy="12" r="9"/><path d="M9.4 9.2a2.6 2.6 0 1 1 3.7 2.4c-.8.4-1.1.9-1.1 1.7M12 16.5h.01"/>` },
  { id: "ic_sym_ge", c: "symbols", n: "大于等于", kw: "ge math >=", p: mkSym("≥", 16) },
  { id: "ic_sym_le", c: "symbols", n: "小于等于", kw: "le math <=", p: mkSym("≤", 16) },
  { id: "ic_sym_neq", c: "symbols", n: "不等于", kw: "neq math !=", p: mkSym("≠", 16) },
  { id: "ic_sym_approx", c: "symbols", n: "约等于", kw: "approx math ~", p: mkSym("≈", 16) },
  { id: "ic_sym_sqrt", c: "symbols", n: "平方根", kw: "sqrt root", p: `<path d="M3 13h3l3 6 4-14h8"/>` },
  { id: "ic_sym_sum", c: "symbols", n: "求和算子", kw: "sigma sum", p: `<path d="M18 5H6l6 7-6 7h12"/>` },
  { id: "ic_sym_oplus", c: "symbols", n: "圆加融合", kw: "oplus add concat", p: `<circle cx="12" cy="12" r="8.5"/><path d="M12 7v10M7 12h10"/>` },
  { id: "ic_sym_otimes", c: "symbols", n: "圆乘张量", kw: "otimes product", p: `<circle cx="12" cy="12" r="8.5"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7"/>` },
  { id: "ic_sym_div", c: "symbols", n: "除号", kw: "divide", p: `<path d="M5 12h14"/><circle cx="12" cy="7" r="1.2" fill="currentColor"/><circle cx="12" cy="17" r="1.2" fill="currentColor"/>` },
  { id: "ic_sym_pct", c: "symbols", n: "百分号", kw: "percent ratio", p: `<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.2"/><circle cx="17" cy="17" r="2.2"/>` },
  { id: "ic_sym_ban", c: "symbols", n: "空集禁止", kw: "empty ban null", p: `<circle cx="12" cy="12" r="8.5"/><path d="M6 6l12 12"/>` },
  { id: "ic_sym_dots", c: "symbols", n: "省略号", kw: "more ellipsis", p: `<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>` },
  { id: "ic_sym_vs", c: "symbols", n: "对比 VS", kw: "versus compare", p: mkSym("VS", 12) },
  { id: "ic_sym_star_o", c: "symbols", f: 1, n: "星标收藏", kw: "star highlight", p: `<polygon points="12,3 14.8,8.8 21,9.6 16.4,14 17.6,20.2 12,17.2 6.4,20.2 7.6,14 3,9.6 9.2,8.8"/>` },

  // --- 基础几何与多面体 (28 — Screenshots #8–#9) ---
  { id: "ic_geo_cir", c: "geometry", f: 1, n: "线框圆", kw: "circle ring", p: `<circle cx="12" cy="12" r="8.5"/>` },
  { id: "ic_geo_dcir", c: "geometry", n: "虚线圆", kw: "dashed circle", p: `<circle cx="12" cy="12" r="8.5" stroke-dasharray="3.5 2.5"/>` },
  { id: "ic_geo_dbox", c: "geometry", n: "虚线方框", kw: "dashed box roi", p: `<rect x="4" y="4" width="16" height="16" rx="2" stroke-dasharray="3.5 2.5"/>` },
  { id: "ic_geo_conc2", c: "geometry", n: "双同心圆", kw: "concentric target", p: `<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.8"/>` },
  { id: "ic_geo_conc3", c: "geometry", n: "三环靶心", kw: "bullseye target", p: `<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5.5"/><circle cx="12" cy="12" r="2"/>` },
  { id: "ic_geo_cube", c: "geometry", n: "等轴立方", kw: "cube 3d tensor", p: `<polygon points="12,3 20,7.5 12,12 4,7.5"/><path d="M4 7.5v9L12 21l8-4.5v-9M12 12v9"/>` },
  { id: "ic_geo_prism", c: "geometry", n: "长方体", kw: "cuboid block 3d", p: `<polygon points="5,9 14,4 20,7 11,12"/><path d="M5 9v8l6 3 9-5V7M11 12v8"/>` },
  { id: "ic_geo_cone", c: "geometry", n: "圆锥体", kw: "cone 3d", p: `<path d="M12 3L4.5 17.5a7.5 3 0 0 0 15 0L12 3z"/><ellipse cx="12" cy="17.5" rx="7.5" ry="2.8"/>` },
  { id: "ic_geo_cyl", c: "geometry", n: "圆柱库", kw: "cylinder db", p: `<ellipse cx="12" cy="6" rx="7" ry="2.8"/><path d="M5 6v12a7 2.8 0 0 0 14 0V6"/>` },
  { id: "ic_geo_sphere", c: "geometry", n: "立体球", kw: "sphere globe 3d", p: `<circle cx="12" cy="12" r="8.5"/><ellipse cx="12" cy="12" rx="8.5" ry="3.2"/>` },
  { id: "ic_geo_icosa", c: "geometry", n: "多面体", kw: "polyhedron mesh", p: `<polygon points="12,3 20,8 20,16 12,21 4,16 4,8"/><polygon points="12,3 17,12 12,21 7,12"/><path d="M4 8h16M4 16h16"/>` },
  { id: "ic_geo_hex", c: "geometry", n: "六边形", kw: "hexagon", p: `<polygon points="12,3 20,7.5 20,16.5 12,21 4,16.5 4,7.5"/>` },
  { id: "ic_geo_hexgrid", c: "geometry", n: "蜂窝晶格", kw: "lattice honeycomb", p: `<polygon points="9,4 13,6.2 13,10.5 9,12.8 5,10.5 5,6.2"/><polygon points="15,10.5 19,12.8 19,17 15,19.3 11,17 11,12.8"/>` },
  { id: "ic_geo_grid", c: "geometry", n: "矩阵网格", kw: "matrix grid table", p: `<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M3 9.3h18M3 14.7h18M9 4v16M15 4v16"/>` },
  { id: "ic_geo_diam", c: "geometry", n: "钻石棱镜", kw: "diamond facet", p: `<polygon points="6,4 18,4 21,9 12,20 3,9"/><path d="M3 9h18M9 4l-1 5 4 11 4-11-1-5"/>` },
  { id: "ic_geo_wave", c: "geometry", n: "正弦波", kw: "sine wave signal", p: `<path d="M2.5 12c2-6 4.5-6 6.5 0s4.5 6 6.5 0 4-6 6 0"/>` },
  { id: "ic_geo_zigzag", c: "geometry", n: "锯齿波形", kw: "zigzag noise", p: `<path d="M3 12l2.5-4 3 8 3-8 3 8 3-8 2.5 4"/>` },
  { id: "ic_geo_semi", c: "geometry", n: "半圆穹顶", kw: "semicircle dome", p: `<path d="M3.5 16a8.5 8.5 0 0 1 17 0z"/>` },
  { id: "ic_geo_fan", c: "geometry", n: "扇形扫描", kw: "sector radar", p: `<path d="M12 19L4.5 8.5a10 10 0 0 1 15 0z"/>` },
  { id: "ic_geo_tri2", c: "geometry", n: "嵌套三角", kw: "nested triangle", p: `<polygon points="12,3 21,19 3,19"/><polygon points="12,9 16.5,17 7.5,17"/>` },
  { id: "ic_geo_orbit", c: "geometry", n: "轨道行星", kw: "orbit planet", p: `<circle cx="12" cy="12" r="5"/><ellipse cx="12" cy="12" rx="10" ry="3.5" transform="rotate(-28 12 12)"/>` },
  { id: "ic_geo_share", c: "geometry", n: "三节点图", kw: "graph nodes share", p: `<circle cx="18" cy="5.5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="18.5" r="2.5"/><path d="M8.2 10.8l7.6-4.1M8.2 13.2l7.6 4.1"/>` },
  { id: "ic_geo_clip", c: "geometry", n: "回形针", kw: "attachment link", p: `<path d="M21 11.5l-8.5 8.5a5 5 0 0 1-7.1-7.1l9.2-9.2a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.6 1.6 0 0 1-2.3-2.3l7.8-7.8"/>` },
  { id: "ic_geo_map", c: "geometry", n: "折叠地图", kw: "map spatial", p: `<polygon points="3,6 9,4 15,6 21,4 21,18 15,20 9,18 3,20"/><path d="M9 4v14M15 6v14"/>` },

  // --- 人物与角色 (20 — Screenshots #4–#5) ---
  { id: "ic_ppl_user", c: "people", n: "单人用户", kw: "user person", p: `<circle cx="12" cy="8" r="3.8"/><path d="M5 20a7 7 0 0 1 14 0"/>` },
  { id: "ic_ppl_team", c: "people", f: 1, n: "协作团队", kw: "team group users", p: `<circle cx="9" cy="8.5" r="3.2"/><path d="M3 19.5a6 6 0 0 1 12 0"/><circle cx="16.5" cy="9.5" r="2.5"/><path d="M16 14.5a5 5 0 0 1 5 5"/>` },
  { id: "ic_ppl_pres", c: "people", f: 1, n: "汇报演讲", kw: "presenter teacher", p: `<circle cx="7" cy="7.5" r="2.5"/><path d="M3 18v-3a3 3 0 0 1 3-3h4l3-2.5"/><rect x="11" y="5" width="10" height="8" rx="1"/>` },
  { id: "ic_ppl_sci", c: "people", n: "科研人员", kw: "scientist researcher", p: `<circle cx="12" cy="7.5" r="3.5"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0M9.5 7.5h5M10.5 14l1.5 3 1.5-3"/>` },
  { id: "ic_ppl_doc", c: "people", n: "医护人员", kw: "doctor medical care", p: `<circle cx="12" cy="7.5" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0M12 14v4M10 16h4"/>` },
  { id: "ic_ppl_dev", c: "people", n: "工程师", kw: "developer engineer", p: `<circle cx="12" cy="7.5" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0M9 16l-1.5 1.5L9 19M15 16l1.5 1.5L15 19"/>` },
  { id: "ic_ppl_elder", c: "people", n: "照护对象", kw: "elderly care family", p: `<circle cx="12" cy="7.5" r="3.5"/><path d="M9.5 4.2a3 3 0 0 1 5 0M5.5 20a6.5 6.5 0 0 1 13 0M15.5 15.5l1.5 1.5 2-2"/>` },
  { id: "ic_ppl_study", c: "people", n: "阅读学习", kw: "student reading", p: `<circle cx="12" cy="6.5" r="2.8"/><path d="M4 13c3-1.2 6-1 8 1 2-2 5-2.2 8-1v7c-3-1-6-.8-8 1-2-1.8-5-2-8-1z"/>` },
  { id: "ic_ppl_smile", c: "people", f: 1, n: "正向反馈", kw: "smile happy", p: `<circle cx="12" cy="12" r="9"/><path d="M8.5 14.5a4.2 4.2 0 0 0 7 0"/><circle cx="9" cy="10" r="1" fill="currentColor"/><circle cx="15" cy="10" r="1" fill="currentColor"/>` },
  { id: "ic_ppl_shake", c: "people", n: "握手协议", kw: "handshake deal", p: `<path d="M3 11l4-4 4 3 4-3 6 5-3 3-4-2-4 4-3-2zM7 15l3 3M11 17l3 2"/>` },
  { id: "ic_ppl_thumb", c: "people", n: "认可点赞", kw: "thumbs up approve", p: `<path d="M7 11v9H4v-9zM7 11l3.5-7a2 2 0 0 1 2.8 1.8L12.5 10h6a2 2 0 0 1 1.9 2.5l-1.4 6A2 2 0 0 1 17 20H7"/>` },
  { id: "ic_ppl_point", c: "people", f: 1, n: "重点指向", kw: "point finger focus", p: `<path d="M10 9h9a1.5 1.5 0 0 1 0 3h-5M14 12h2a1.5 1.5 0 0 1 0 3h-2M13 15h1.5a1.5 1.5 0 0 1 0 3H9a5 5 0 0 1-5-5V9a2 2 0 0 1 2-2h4"/>` },
  { id: "ic_ppl_care", c: "people", n: "守护关怀", kw: "care protect heart", p: `<path d="M12 13.5l-3.2-3.2a2.2 2.2 0 0 1 3.2-3 2.2 2.2 0 0 1 3.2 3zM3 15c2 0 4 1.5 5 3.5h8c1-2 3-3.5 5-3.5"/>` },
  { id: "ic_ppl_chat", c: "people", n: "对话交互", kw: "chat speech dialog", p: `<path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 8.7 8.7 0 0 1-3.8-.9L3 20.5l1.5-5.2A8.5 8.5 0 1 1 21 11.5z"/>` },
  { id: "ic_ppl_idea", c: "people", n: "智能思考", kw: "thinking ai mind", p: `<path d="M9 19v-2.5A6.5 6.5 0 1 1 17 15l1 2h-2v2.5H9zM13 7l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>` },

  // --- 科研与教育 (24 — Screenshot #6) ---
  { id: "ic_sci_dna", c: "science", n: "DNA 双螺旋", kw: "dna gene bio", p: `<path d="M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9s10 4 10 9M8 6.5h8M8 17.5h8"/>` },
  { id: "ic_sci_mol", c: "science", n: "分子结构", kw: "molecule chemistry", p: `<circle cx="12" cy="12" r="2.4"/><circle cx="12" cy="4.5" r="1.8"/><circle cx="5.5" cy="16.5" r="1.8"/><circle cx="18.5" cy="16.5" r="1.8"/><path d="M12 6.3v3.3M10 13.4l-3 2M14 13.4l3 2"/>` },
  { id: "ic_sci_atom", c: "science", n: "原子轨道", kw: "atom physics", p: `<circle cx="12" cy="12" r="1.6" fill="currentColor"/><ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(35 12 12)"/><ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(-35 12 12)"/>` },
  { id: "ic_sci_flask", c: "science", n: "实验烧瓶", kw: "flask lab chemistry", p: `<path d="M9 3h6M10 3v5.5L4.8 17.8A2 2 0 0 0 6.5 21h11a2 2 0 0 0 1.7-3.2L14 8.5V3M7.2 15h9.6"/>` },
  { id: "ic_sci_micro", c: "science", n: "显微镜", kw: "microscope observe", p: `<path d="M9 4l3 1.5-2.5 5-3-1.5zM10.5 8.5A6.5 6.5 0 0 1 16 19M5 19h14M6 14h6"/>` },
  { id: "ic_sci_nn", c: "science", n: "神经网络", kw: "neural network ai", p: `<circle cx="5" cy="6" r="1.8"/><circle cx="5" cy="12" r="1.8"/><circle cx="5" cy="18" r="1.8"/><circle cx="12" cy="9" r="1.8"/><circle cx="12" cy="15" r="1.8"/><circle cx="19" cy="12" r="2"/><path d="M6.8 6.8l3.5 1.6M6.8 12l3.4-2.2M6.8 12l3.4 2.2M6.8 17.2l3.5-1.6M13.8 9.6l3.4 1.8M13.8 14.4l3.4-1.8"/>` },
  { id: "ic_sci_brain", c: "science", n: "认知决策", kw: "brain ai cognition", p: `<path d="M12 4a3.5 3.5 0 0 0-3.5 3.5A3 3 0 0 0 5 10.5a3.5 3.5 0 0 0 .8 6.8A3 3 0 0 0 12 19V4zM12 4a3.5 3.5 0 0 1 3.5 3.5A3 3 0 0 1 19 10.5a3.5 3.5 0 0 1-.8 6.8A3 3 0 0 1 12 19"/>` },
  { id: "ic_sci_book", c: "science", f: 1, n: "学术文献", kw: "book paper open", p: `<path d="M2.5 5.5A7 7 0 0 1 12 8a7 7 0 0 1 9.5-2.5v13A7 7 0 0 0 12 16a7 7 0 0 0-9.5 2.5zM12 8v8"/>` },
  { id: "ic_sci_books", c: "science", n: "知识库", kw: "library corpus", p: `<rect x="4" y="4" width="4" height="16" rx="1"/><rect x="10" y="5" width="4" height="15" rx="1"/><path d="M16 6l3.5-.8L21 19.2 17.5 20z"/>` },
  { id: "ic_sci_cert", c: "science", n: "专利证书", kw: "certificate award", p: `<rect x="4" y="3" width="16" height="14" rx="2"/><circle cx="15" cy="14" r="2.8"/><path d="M8 7h8M8 10.5h4M13.5 16.5L13 21l2-1.2 2 1.2-.5-4.5"/>` },
  { id: "ic_sci_trophy", c: "science", f: 1, n: "创新奖项", kw: "trophy award", p: `<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a2 2 0 0 0 0 4h3M16 6h3a2 2 0 0 1 0 4h-3M12 13v5M8 20h8"/>` },
  { id: "ic_sci_ruler", c: "science", n: "测量标尺", kw: "ruler metric", p: `<rect x="3" y="9" width="18" height="6" rx="1" transform="rotate(-45 12 12)"/><path d="M8.5 11.5l1.5 1.5M11.5 8.5l1.5 1.5"/>` },
  { id: "ic_sci_edit", c: "science", n: "记录笔记", kw: "note edit write", p: `<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>` },
  { id: "ic_sci_univ", c: "science", n: "科研院所", kw: "university lab", p: `<path d="M3 10l9-6 9 6M5 10v9M9.5 10v9M14.5 10v9M19 10v9M3 19h18"/>` },
  { id: "ic_sci_bulb", c: "science", n: "创新灵感", kw: "idea lightbulb", p: `<path d="M9 18h6M10 21h4M8.5 15a5.5 5.5 0 1 1 7 0c-.8.7-1.2 1.5-1.2 2.5h-4.6c0-1-.4-1.8-1.2-2.5z"/>` },
  { id: "ic_sci_search", c: "science", n: "检索匹配", kw: "search lens", p: `<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>` },

  // --- 硬件与系统 (24) ---
  { id: "ic_hw_chip", c: "hardware", n: "AI 芯片", kw: "cpu gpu chip", p: `<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="0.5"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>` },
  { id: "ic_hw_mon", c: "hardware", f: 1, n: "终端显示", kw: "monitor desktop pc", p: `<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>` },
  { id: "ic_hw_srv", c: "hardware", n: "服务器栈", kw: "server rack", p: `<rect x="4" y="3.5" width="16" height="5" rx="1.2"/><rect x="4" y="10" width="16" height="5" rx="1.2"/><rect x="4" y="16.5" width="16" height="4.5" rx="1.2"/><circle cx="7.5" cy="6" r=".8" fill="currentColor"/><circle cx="7.5" cy="12.5" r=".8" fill="currentColor"/>` },
  { id: "ic_hw_edge", c: "hardware", n: "边缘主机", kw: "edge box router", p: `<rect x="3" y="12" width="18" height="7" rx="2"/><path d="M7 12V6M17 12V6M6 15.5h4"/><circle cx="16.5" cy="15.5" r="1" fill="currentColor"/>` },
  { id: "ic_hw_spk", c: "hardware", n: "智能音箱", kw: "speaker audio voice", p: `<rect x="6" y="3" width="12" height="18" rx="3"/><circle cx="12" cy="14" r="3"/><circle cx="12" cy="7.5" r="1.2"/>` },
  { id: "ic_hw_cam", c: "hardware", n: "视觉传感", kw: "camera vision", p: `<path d="M4 8a2 2 0 0 1 2-2h2l1.5-2h5L16 6h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><circle cx="12" cy="12.5" r="3"/>` },
  { id: "ic_hw_mic", c: "hardware", n: "语音采集", kw: "mic speech audio", p: `<rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v4M9 21h6"/>` },
  { id: "ic_hw_wifi", c: "hardware", n: "无线通信", kw: "wifi signal", p: `<path d="M3 9a13 13 0 0 1 18 0M6.5 12.5a8.2 8.2 0 0 1 11 0M10 16a3.5 3.5 0 0 1 4 0"/><circle cx="12" cy="19" r="1.2" fill="currentColor"/>` },
  { id: "ic_hw_cloud", c: "hardware", n: "云端平台", kw: "cloud server", p: `<path d="M6.5 18.5h11a4.2 4.2 0 0 0 .8-8.3A5.8 5.8 0 0 0 7 8.5a4.5 4.5 0 0 0-.5 10z"/>` },
  { id: "ic_hw_db", c: "hardware", n: "数据库", kw: "database storage", p: `<ellipse cx="12" cy="6" rx="7.5" ry="2.8"/><path d="M4.5 6v12a7.5 2.8 0 0 0 15 0V6M4.5 12a7.5 2.8 0 0 0 15 0"/>` },
  { id: "ic_hw_shield", c: "hardware", n: "安全护盾", kw: "security privacy shield", p: `<path d="M12 3l7.5 3v5.5c0 4.8-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.7-7.5-9.5V6z"/><path d="M9 12l2 2 4-4"/>` },
  { id: "ic_hw_lock", c: "hardware", n: "隐私加密", kw: "lock encrypt", p: `<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>` },
  { id: "ic_hw_bat", c: "hardware", n: "电池储能", kw: "battery energy", p: `<rect x="3" y="7" width="16" height="10" rx="2"/><path d="M21 10v4M7 10v4M11 10v4M15 10v4"/>` },
  { id: "ic_hw_solar", c: "hardware", n: "光伏能源", kw: "solar pv grid", p: `<polygon points="5,8 19,8 21,17 3,17"/><path d="M9.5 8L8.5 17M14.5 8l1 9M4 12.5h16M12 17v4M8 21h8"/>` },
  { id: "ic_hw_robot", c: "hardware", n: "智能体机器人", kw: "robot agent bot", p: `<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 7V4M9 4h6M9 15h6"/><circle cx="9" cy="11.5" r="1.2" fill="currentColor"/><circle cx="15" cy="11.5" r="1.2" fill="currentColor"/>` },
  { id: "ic_hw_gear", c: "hardware", n: "引擎配置", kw: "gear engine config", p: `<circle cx="12" cy="12" r="3"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/>` },

  // --- 数据与流程 (14 — Screenshot #4) ---
  { id: "ic_dat_bar", c: "data", f: 1, n: "柱状增长", kw: "bar chart growth", p: `<path d="M4 19h16M6 19v-5h3v5M11 19v-8h3v8M16 19v-10h3v10M5 10l6-4 5 2 4-4"/>` },
  { id: "ic_dat_line", c: "data", n: "折线曲线", kw: "line chart", p: `<path d="M3 4v16h18M6 15l4-5 4 3 5-7"/>` },
  { id: "ic_dat_pie", c: "data", n: "占比饼图", kw: "pie chart ratio", p: `<path d="M20.5 13a8.5 8.5 0 1 1-9.5-9.5V13z"/><path d="M13 3.5A8.5 8.5 0 0 1 20.5 11H13z"/>` },
  { id: "ic_dat_hier", c: "data", n: "组织树", kw: "hierarchy tree org", p: `<rect x="9" y="3" width="6" height="4.5" rx="1"/><rect x="3" y="16" width="5.5" height="4.5" rx="1"/><rect x="15.5" y="16" width="5.5" height="4.5" rx="1"/><path d="M12 7.5v4.5M5.8 16v-4h12.4v4"/>` },
  { id: "ic_dat_pyr", c: "data", n: "分层金字塔", kw: "pyramid layers", p: `<polygon points="12,3 21,20 3,20"/><path d="M8.5 10h7M6 15h12"/>` },
  { id: "ic_dat_fun", c: "data", n: "筛选漏斗", kw: "funnel filter", p: `<polygon points="3,4 21,4 14.5 12 14.5 20 9.5 18 9.5 12"/>` },
  { id: "ic_dat_gauge", c: "data", n: "性能仪表", kw: "gauge speed metric", p: `<path d="M4 17a8.5 8.5 0 1 1 16 0M12 15l4-5"/><circle cx="12" cy="15" r="1.5"/>` },
  { id: "ic_dat_folder", c: "data", n: "数据集目录", kw: "folder dataset", p: `<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>` },
  { id: "ic_dat_doc", c: "data", n: "报告文档", kw: "document file", p: `<path d="M6 3h8l5 5v13H6zM14 3v5h5M9 12h6M9 16h6"/>` },
  { id: "ic_dat_layers", c: "data", n: "多层堆栈", kw: "layers stack", p: `<polygon points="12,3 21,8 12,13 3,8"/><path d="M3 12.5l9 5 9-5M3 17l9 5 9-5"/>` },

  // --- 自然与生活 (14) ---
  { id: "ic_nat_home", c: "nature", f: 1, n: "居家场景", kw: "home house", p: `<path d="M3 11l9-7 9 7M5 10v10h14V10M10 20v-5h4v5"/>` },
  { id: "ic_nat_leaf", c: "nature", f: 1, n: "绿色低碳", kw: "leaf eco green", p: `<path d="M12 20V10M12 13C7 13 4 9.5 4 5c4.5 0 8 3 8 8zm0 0c5 0 8-3.5 8-8-4.5 0-8 3-8 8z"/>` },
  { id: "ic_nat_drop", c: "nature", n: "流体水滴", kw: "water drop liquid", p: `<path d="M12 3.5S5.5 10.5 5.5 14.8a6.5 6.5 0 0 0 13 0C18.5 10.5 12 3.5 12 3.5z"/>` },
  { id: "ic_nat_fire", c: "nature", n: "热力能源", kw: "fire flame heat", p: `<path d="M12 3c2 3.5 6 5.5 6 10.5a6 6 0 0 1-12 0c0-3 2-5.5 3.5-7 0 2 1.5 3 2.5 2C11.5 6.5 12 5 12 3z"/>` },
  { id: "ic_nat_sun", c: "nature", n: "光照太阳", kw: "sun light", p: `<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.5 1.5M16.9 16.9l1.5 1.5M18.4 5.6l-1.5 1.5M7.1 16.9l-1.5 1.5"/>` },
  { id: "ic_nat_globe", c: "nature", n: "全球广域", kw: "globe world earth", p: `<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3.5 9h17M3.5 15h17"/>` },
  { id: "ic_nat_pin", c: "nature", n: "空间定位", kw: "location pin gps", p: `<path d="M12 21s-6.5-5.8-6.5-11a6.5 6.5 0 1 1 13 0c0 5.2-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.2"/>` },
  { id: "ic_nat_bell", c: "nature", n: "提醒通知", kw: "bell alarm remind", p: `<path d="M18 15H6c1.2-1.5 1.5-3.2 1.5-5.5a4.5 4.5 0 0 1 9 0c0 2.3.3 4 1.5 5.5zM10 18a2 2 0 0 0 4 0"/>` },
  { id: "ic_nat_clock", c: "nature", n: "时序周期", kw: "clock time schedule", p: `<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>` },
  { id: "ic_nat_flag", c: "nature", n: "里程碑旗", kw: "flag milestone", p: `<path d="M5 21V4h11l-2.5 4.5L16 13H5"/>` },
  { id: "ic_nat_vol", c: "nature", n: "声学播报", kw: "volume sound audio", p: `<polygon points="4,9 9,9 14,5 14,19 9,15 4,15"/><path d="M17.5 8.5a5 5 0 0 1 0 7M20 6a8.5 8.5 0 0 1 0 12"/>` },
  { id: "ic_nat_crown", c: "nature", n: "最优标杆", kw: "crown best top", p: `<polygon points="3,18 5,7 9.5,11.5 12,5 14.5,11.5 19,7 21,18"/>` },
];

export function renderCatalogIconMarkup(iconId, x, y, w, h, color = "#1e293b", strokeW = 1.8) {
  const ic = ICON_CATALOG.find((z) => z.id === iconId);
  if (!ic) return null;
  const s = Math.min(w, h) / 24;
  const tx = x + (w - 24 * s) / 2, ty = y + (h - 24 * s) / 2;
  return `<g transform="translate(${tx.toFixed(1)},${ty.toFixed(1)}) scale(${s.toFixed(4)})" style="color:${color}" fill="none" stroke="${color}" stroke-width="${strokeW}" stroke-linecap="round" stroke-linejoin="round">${ic.p}</g>`;
}

let _curCat = "featured";
let _curTint = "#1e293b";
let _favOnly = false;
let _swapTargetId = null;
let _favorites = new Set();
let _onAiGenIcon = () => {};

export function registerIconStudioCallbacks(cbs) {
  if (cbs.onAiGenIcon) _onAiGenIcon = cbs.onAiGenIcon;
}

export function isIconModalOpen() {
  return Boolean(document.getElementById("iconModal")?.classList.contains("open"));
}

export function closeIconModal() {
  const m = document.getElementById("iconModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  _swapTargetId = null;
}

export async function openIconStudio(opts = {}) {
  _swapTargetId = opts.swapTargetId || null;
  if (opts.category && ICON_CATEGORIES.some((c) => c.id === opts.category)) _curCat = opts.category;
  if (opts.tint) _curTint = opts.tint;
  _favOnly = false;
  const m = document.getElementById("iconModal");
  if (!m) return;
  const title = document.getElementById("iconModalTitle");
  if (title) title.textContent = _swapTargetId ? "同类型图标互换（点击即替换）" : `矢量图标库（${ICON_CATALOG.length} 枚纯矢量）`;
  const search = document.getElementById("iconSearchInp");
  if (search) search.value = "";
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  renderIconStudioBody();
  try {
    const res = await apiGet("/api/templates");
    if (res.ok && Array.isArray(res.favorites)) {
      _favorites = new Set(res.favorites);
      renderIconStudioBody();
    }
  } catch (err) { void err; }
}

function renderIconStudioBody() {
  const tabsHost = document.getElementById("iconCatTabs");
  const tintHost = document.getElementById("iconTintBar");
  const gridHost = document.getElementById("iconGridHost");
  if (!tabsHost || !gridHost) return;

  tabsHost.innerHTML = `<button type="button" class="ic-tab ${_favOnly ? "active" : ""}" data-iccat="__fav">收藏 (${_favorites.size})</button>`
    + ICON_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${!_favOnly && _curCat === c.id ? "active" : ""}" data-iccat="${c.id}">${c.name}</button>`).join("");
  tabsHost.querySelectorAll("[data-iccat]").forEach((b) => {
    b.onclick = () => {
      if (b.dataset.iccat === "__fav") { _favOnly = true; }
      else { _favOnly = false; _curCat = b.dataset.iccat; }
      renderIconStudioBody();
    };
  });

  if (tintHost) {
    tintHost.innerHTML = SWATCH_TINTS.map((hx) => `<button type="button" class="ic-tint-dot ${_curTint === hx ? "active" : ""}" style="background:${hx}" data-ictint="${hx}" aria-label="图标配色 ${hx}"></button>`).join("");
    tintHost.querySelectorAll("[data-ictint]").forEach((b) => {
      b.onclick = () => { _curTint = b.dataset.ictint; renderIconStudioBody(); };
    });
  }

  const q = (document.getElementById("iconSearchInp")?.value || "").trim().toLowerCase();
  const list = ICON_CATALOG.filter((ic) => {
    if (_favOnly && !_favorites.has(ic.id)) return false;
    if (q) return ic.n.toLowerCase().includes(q) || (ic.kw || "").toLowerCase().includes(q);
    if (_favOnly) return true;
    return _curCat === "featured" ? Boolean(ic.f) : ic.c === _curCat;
  });

  gridHost.innerHTML = list.length
    ? list.map((ic) => {
      const isFav = _favorites.has(ic.id);
      return `<div class="ic-tile-wrap">
        <button type="button" class="ic-tile" data-pick-ic="${ic.id}">
          <svg viewBox="0 0 24 24" style="color:${_curTint}" fill="none" stroke="${_curTint}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
          <span>${escAttr(ic.n)}</span>
        </button>
        <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-ic="${ic.id}" aria-label="收藏 ${escAttr(ic.n)}">
          <svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg>
        </button>
      </div>`;
    }).join("")
    : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配图标，可点上方“AI 生成图标”直接定制</div>`;

  gridHost.querySelectorAll("[data-pick-ic]").forEach((b) => {
    b.onclick = () => applyPickedIcon(b.dataset.pickIc);
  });
  gridHost.querySelectorAll("[data-fav-ic]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const id = b.dataset.favIc;
      if (_favorites.has(id)) _favorites.delete(id); else _favorites.add(id);
      renderIconStudioBody();
      await apiPost("/api/icons/favorite", { iconId: id });
    };
  });
}

function applyPickedIcon(iconId) {
  const fig = getCurFig();
  const ic = ICON_CATALOG.find((x) => x.id === iconId);
  if (!fig || !ic) return;
  const sc = getScene(fig.id);
  pushHistory();

  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded) {
      it.addType = "shape";
      it.shapeType = iconId;
      it.label = ic.n;
      it.strokeHex = _curTint;
      it.fillHex = _curTint;
      closeIconModal();
      commitChange();
      showToast(`已互换为同类型图标“${ic.n}”`);
      return;
    }
  }

  const vw = fig.width || 900, vh = fig.height || 540;
  const item = {
    id: `add_ic_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "shape", kind: "module", shapeType: iconId,
    label: ic.n, x: Math.round(vw / 2 - 28), y: Math.round(vh / 2 - 28), width: 56, height: 56,
    fillMode: "solid", fillHex: _curTint, fillOpacity: 0.92, strokeMode: "solid", strokeHex: _curTint, strokeWidth: 1.9, rx: 0,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal();
  commitChange();
  showToast(`已插入矢量图标“${ic.n}”`);
}

export function initIconStudio() {
  document.getElementById("btnCloseIcon")?.addEventListener("click", closeIconModal);
  document.getElementById("iconModal")?.addEventListener("click", (e) => { if (e.target.id === "iconModal") closeIconModal(); });
  document.getElementById("iconSearchInp")?.addEventListener("input", renderIconStudioBody);
  document.getElementById("btnAiGenIcon")?.addEventListener("click", () => {
    const q = (document.getElementById("iconSearchInp")?.value || "").trim();
    closeIconModal();
    _onAiGenIcon(q ? `请为画布设计并插入一枚风格统一的纯矢量图标：${q}` : "请根据当前科研图主题，设计并插入一枚简洁清晰的纯矢量科研图标");
  });
}
