/* Catalogs for Shapes, Connectors, Markers, Palettes, Fonts, and ERR_* Human Messages */

export const SHAPES_CATALOG = [
  { id: "rect", name: "矩形", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "roundrect", name: "圆角框", icon: `<svg viewBox="0 0 44 28"><rect x="6" y="5" width="32" height="18" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "ellipse", name: "椭圆/圆", icon: `<svg viewBox="0 0 44 28"><ellipse cx="22" cy="14" rx="16" ry="9" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "dashed_frame", name: "虚线分组框", icon: `<svg viewBox="0 0 44 28"><rect x="5" y="4" width="34" height="20" rx="5" fill="#f8fafc" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="4 2.5"/></svg>` },
  { id: "corners", name: "开放四角标", icon: `<svg viewBox="0 0 44 28"><path d="M6,11V5h6 M32,5h6v6 M6,17v6h6 M32,23h6v-6" fill="none" stroke="#2563eb" stroke-width="1.8"/></svg>` },
  { id: "diamond", name: "菱形判断", icon: `<svg viewBox="0 0 44 28"><polygon points="22,3 38,14 22,25 6,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "parallelogram", name: "输入输出", icon: `<svg viewBox="0 0 44 28"><polygon points="11,5 39,5 33,23 5,23" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "hexagon", name: "六边形核", icon: `<svg viewBox="0 0 44 28"><polygon points="12,5 32,5 39,14 32,23 12,23 5,14" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/></svg>` },
  { id: "slab25d", name: "2.5D 托台", icon: `<svg viewBox="0 0 44 28"><polygon points="10,8 34,8 40,20 4,20" fill="#bfdbfe"/><rect x="4" y="20" width="36" height="3.5" fill="#2563eb"/></svg>` },
  { id: "cylinder", name: "圆柱存储", icon: `<svg viewBox="0 0 44 28"><path d="M11,8v12c0,2.8 4.9,5 11,5s11-2.2 11-5V8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/><ellipse cx="22" cy="8" rx="11" ry="4" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5"/></svg>` },
  { id: "cloud", name: "云端轮廓", icon: `<svg viewBox="0 0 44 28"><path d="M13,22h19a6,6 0 0,0 1-11.9A8,8 0 0,0 17.5,8a6.5,6.5 0 0,0-5.5,6.4A5,5 0 0,0 13,22z" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/></svg>` },
  { id: "brace_l", name: "花括号 {", icon: `<svg viewBox="0 0 44 28"><path d="M27,4c-5,0-5,4-5,8 0,2-2,2-4,2 2,0 4,0 4,2 0,4 0,8 5,8" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"/></svg>` },
];

export const CONNECTOR_STYLES = [
  { id: "straight", name: "直线箭头", icon: `<svg viewBox="0 0 44 24"><line x1="6" y1="18" x2="35" y2="6" stroke="#2563eb" stroke-width="2"/><polygon points="32,3 39,5 35,10" fill="#2563eb"/></svg>` },
  { id: "elbow", name: "正交折线", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 H22 V6 H35" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,3 40,6 33,9" fill="#2563eb"/></svg>` },
  { id: "curved", name: "贝塞尔弧线", icon: `<svg viewBox="0 0 44 24"><path d="M6,18 Q22,2 36,15" fill="none" stroke="#2563eb" stroke-width="2"/><polygon points="33,17 40,17 37,11" fill="#2563eb"/></svg>` },
  { id: "block_arrow", name: "实心块状箭", icon: `<svg viewBox="0 0 44 24"><polygon points="5,9 29,9 29,5 39,12 29,19 29,15 5,15" fill="#2563eb"/></svg>` },
  { id: "double_chevron", name: "双折角跨层箭", icon: `<svg viewBox="0 0 44 24"><path d="M8,6l10,6-10,6h6l10-6-10-6z M22,6l10,6-10,6h6l10-6-10-6z" fill="#2563eb"/></svg>` },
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
  { id: "Noto Sans SC, Microsoft YaHei, sans-serif", name: "思源黑体 / 雅黑" },
  { id: "Noto Serif SC, STZhongsong, serif", name: "思源宋体 / 中宋" },
  { id: "Times New Roman, Noto Serif SC, serif", name: "Times New Roman" },
  { id: "Arial, Noto Sans SC, sans-serif", name: "Arial 无衬线" },
];

export const GLOBAL_PALETTES = [
  { id: "original", name: "原图配色", dots: ["#3b82f6", "#10b981", "#f59e0b"], primary: "#2563eb", secondary: "#14968e", accent: "#e07a32", ink: "#17202e" },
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
  ERR_EMPTY_INSTRUCTION: "请先写一句想让 AI 怎么修改。",
  ERR_AI_UNAVAILABLE: "本机未找到 Antigravity 命令行，可改用“复制指令”交给外部对话窗口。",
  ERR_AI_BUSY: "AI 正在处理上一条修改，请稍等或先点“停止 AI”。",
  ERR_NON_LOOPBACK: "为了保护电脑安全，这项操作仅允许在本机桌面窗口里执行。",
  ERR_INVALID_HOST: "请求来源地址不受信任，已被本地安全边界拦截。",
  ERR_INVALID_ORIGIN: "跨站请求已被本地安全边界拦截。",
  ERR_PATH_BLOCKED: "目标路径包含受保护系统目录或敏感文件，已拦截。",
  ERR_DIR_NOT_FOUND: "找不到对应的项目目录，请确认文件夹仍然存在。",
  ERR_NOT_FOUND: "找不到对应的画布元素或接口。",
  ERR_INVALID_JSON: "提交的数据格式有误，请刷新后重试。",
  ERR_LOCKED_BY_HUMAN: "该元素已被你锁定，请先解锁再修改。",
  ERR_INVALID_OP: "画布修改参数不完整，未执行改动。",
  ERR_UNSUPPORTED_OP: "包含当前版本未支持的画布操作。",
  ERR_RENDER_TOOL_MISSING: "本机缺少 600 DPI 渲染脚本，已先保存纯净 SVG。",
  ERR_PPTX_TOOL_MISSING: "本机缺少 PPTX 转换脚本，无法生成演示文稿。",
  ERR_EXPORT_FAILED: "导出未能完成，请查看日志提示后重试。",
  ERR_PICKER_FAILED: "无法弹出系统目录选择器，请重试。",
  ERR_NETWORK: "无法连接本地画布服务，请确认工作台仍在运行。",
};
