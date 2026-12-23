/* Built-in Scientific Diagram Templates + Persistent User Custom Templates Studio */

import { APP, apiGet, apiPost, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const TPL_CATS = [
  { id: "all", name: "全部精选" },
  { id: "arch", name: "科研架构" },
  { id: "roadmap", name: "技术路线" },
  { id: "flow", name: "流程图" },
  { id: "timeline", name: "时间轴" },
  { id: "cycle", name: "环形循环" },
  { id: "matrix", name: "对比矩阵" },
  { id: "custom", name: "我的自定义模板" },
];

function mkSh(st, x, y, w, h, fill, stroke, text, rx = 6) {
  return {
    isAdded: true, addType: "shape", kind: "module", shapeType: st, label: text || "模块",
    x, y, w, h, fillMode: "solid", fillHex: fill, fillOpacity: 0.94,
    strokeMode: "solid", strokeHex: stroke, strokeWidth: 1.5, rx, text, textColor: "#0f172a", fontSize: 12,
  };
}
function mkLn(x1, y1, x2, y2, color = "#475569", connStyle = "straight", dash = "none") {
  return {
    isAdded: true, addType: "connector", kind: "connector", connStyle, label: "连线",
    x: x1, y: y1, x2, y2, colorHex: color, strokeWidth: 1.7, strokeDash: dash, startMarker: "none", endMarker: "arrow",
  };
}

export const BUILTIN_TEMPLATES = [
  {
    id: "tpl_arch_4layer", name: "四层科研系统架构图", cat: "arch", desc: "横向四层分层架构，适合项目申请书首页总览",
    thumb: `<svg viewBox="0 0 180 110"><rect x="12" y="10" width="156" height="18" rx="4" fill="#fef3c7" stroke="#d97706"/><rect x="12" y="34" width="156" height="18" rx="4" fill="#dbeafe" stroke="#2563eb"/><rect x="12" y="58" width="156" height="18" rx="4" fill="#dcfce7" stroke="#0f766e"/><rect x="12" y="82" width="156" height="18" rx="4" fill="#f1f5f9" stroke="#64748b"/></svg>`,
    build: () => [
      mkSh("roundrect", 120, 48, 660, 74, "#fffbeb", "#d97706", "应用交互与可信决策层"),
      mkSh("roundrect", 120, 148, 660, 84, "#eff6ff", "#2563eb", "核心模型与神经符号推理层"),
      mkSh("roundrect", 120, 258, 660, 84, "#ecfdf5", "#0f766e", "可信通信协议与安全隔离层"),
      mkSh("roundrect", 120, 368, 660, 74, "#f8fafc", "#64748b", "端侧物理硬件与多模态感知层"),
      mkLn(450, 368, 450, 342, "#0f766e"), mkLn(450, 258, 450, 232, "#2563eb"), mkLn(450, 148, 450, 122, "#d97706"),
    ],
  },
  {
    id: "tpl_roadmap", name: "课题技术路线图", cat: "roadmap", desc: "问题定义 -> 理论建模 -> 算法实现 -> 实验验证",
    thumb: `<svg viewBox="0 0 180 110"><rect x="10" y="14" width="36" height="82" rx="4" fill="#dbeafe" stroke="#2563eb"/><rect x="52" y="14" width="36" height="82" rx="4" fill="#dcfce7" stroke="#0f766e"/><rect x="94" y="14" width="36" height="82" rx="4" fill="#ede9fe" stroke="#7c3aed"/><rect x="136" y="14" width="34" height="82" rx="4" fill="#fef3c7" stroke="#d97706"/></svg>`,
    build: () => [
      mkSh("header_card", 60, 80, 175, 290, "#eff6ff", "#2563eb", "一、问题与需求\n痛点分析与边界建模"),
      mkSh("header_card", 265, 80, 175, 290, "#ecfdf5", "#0f766e", "二、核心理论方法\n多模态表征与约束优化"),
      mkSh("header_card", 470, 80, 175, 290, "#f5f3ff", "#7c3aed", "三、原型系统实现\n端侧部署与实时联动"),
      mkSh("header_card", 675, 80, 175, 290, "#fffbeb", "#d97706", "四、实验与评价\n基准对比与消融验证"),
      mkLn(235, 225, 265, 225, "#2563eb"), mkLn(440, 225, 470, 225, "#0f766e"), mkLn(645, 225, 675, 225, "#7c3aed"),
    ],
  },
  {
    id: "tpl_flow_cond", name: "条件分支实验流程图", cat: "flow", desc: "起止框 + 菱形判断 + 双分支回流标准流程",
    thumb: `<svg viewBox="0 0 180 110"><rect x="65" y="8" width="50" height="16" rx="8" fill="#dbeafe" stroke="#2563eb"/><polygon points="90,34 114,50 90,66 66,50" fill="#fef3c7" stroke="#d97706"/><rect x="20" y="78" width="50" height="20" rx="3" fill="#dcfce7" stroke="#0f766e"/><rect x="110" y="78" width="50" height="20" rx="3" fill="#fee2e2" stroke="#dc2626"/></svg>`,
    build: () => [
      mkSh("flow_term", 360, 44, 180, 44, "#eff6ff", "#2563eb", "数据输入与预处理", 22),
      mkSh("diamond", 355, 134, 190, 84, "#fffbeb", "#d97706", "前置门控置信度达标？", 0),
      mkSh("roundrect", 170, 276, 186, 56, "#ecfdf5", "#0f766e", "是：执行核心推理与输出"),
      mkSh("roundrect", 544, 276, 186, 56, "#fef2f2", "#dc2626", "否：触发安全拒答与澄清"),
      mkSh("flow_term", 360, 392, 180, 44, "#f1f5f9", "#475569", "记录证据链并归档", 22),
      mkLn(450, 88, 450, 134, "#2563eb"),
      mkLn(355, 176, 263, 276, "#0f766e", "elbow"),
      mkLn(545, 176, 637, 276, "#dc2626", "elbow"),
      mkLn(263, 332, 410, 392, "#475569", "elbow"),
      mkLn(637, 332, 490, 392, "#475569", "elbow"),
    ],
  },
  {
    id: "tpl_timeline", name: "五阶段横向研究时间轴", cat: "timeline", desc: "适合年度进度计划、里程碑与实验周期展示",
    thumb: `<svg viewBox="0 0 180 110"><line x1="16" y1="36" x2="164" y2="36" stroke="#2563eb" stroke-width="2"/><circle cx="30" cy="36" r="6" fill="#2563eb"/><circle cx="65" cy="36" r="6" fill="#0f766e"/><circle cx="100" cy="36" r="6" fill="#7c3aed"/><circle cx="135" cy="36" r="6" fill="#d97706"/><rect x="14" y="52" width="32" height="42" rx="3" fill="#eff6ff" stroke="#93c5fd"/><rect x="49" y="52" width="32" height="42" rx="3" fill="#ecfdf5" stroke="#6ee7b7"/><rect x="84" y="52" width="32" height="42" rx="3" fill="#f5f3ff" stroke="#c4b5fd"/><rect x="119" y="52" width="32" height="42" rx="3" fill="#fffbeb" stroke="#fcd34d"/></svg>`,
    build: () => {
      const stages = [
        ["阶段 1", "调研与数据集构建", "#eff6ff", "#2563eb"],
        ["阶段 2", "核心算法原型设计", "#ecfdf5", "#0f766e"],
        ["阶段 3", "硬件联调与加速", "#f5f3ff", "#7c3aed"],
        ["阶段 4", "对照实验与消融", "#fffbeb", "#d97706"],
        ["阶段 5", "论文撰写与结题", "#fef2f2", "#dc2626"],
      ];
      const out = [mkLn(90, 145, 810, 145, "#2563eb")];
      stages.forEach(([t, d, f, s], i) => {
        const cx = 125 + i * 160;
        out.push(mkSh("circle", cx - 22, 123, 44, 44, s, s, `0${i + 1}`, 22));
        out.push(mkSh("roundrect", cx - 68, 192, 136, 150, f, s, `${t}\n${d}`, 8));
      });
      return out;
    },
  },
  {
    id: "tpl_cycle4", name: "四节点循环反馈图", cat: "cycle", desc: "感知 -> 决策 -> 执行 -> 反馈循环迭代",
    thumb: `<svg viewBox="0 0 180 110"><circle cx="90" cy="55" r="34" fill="none" stroke="#94a3b8" stroke-dasharray="4 3"/><rect x="64" y="8" width="52" height="18" rx="9" fill="#dbeafe" stroke="#2563eb"/><rect x="122" y="46" width="46" height="18" rx="9" fill="#dcfce7" stroke="#0f766e"/><rect x="64" y="84" width="52" height="18" rx="9" fill="#fef3c7" stroke="#d97706"/><rect x="12" y="46" width="46" height="18" rx="9" fill="#ede9fe" stroke="#7c3aed"/></svg>`,
    build: () => [
      mkSh("pill", 360, 62, 180, 52, "#eff6ff", "#2563eb", "1. 多模态状态感知", 26),
      mkSh("pill", 600, 218, 180, 52, "#ecfdf5", "#0f766e", "2. 知识图谱推理", 26),
      mkSh("pill", 360, 376, 180, 52, "#fffbeb", "#d97706", "3. 安全门控执行", 26),
      mkSh("pill", 120, 218, 180, 52, "#f5f3ff", "#7c3aed", "4. 误差溯源校准", 26),
      mkLn(540, 88, 690, 218, "#2563eb", "curved"),
      mkLn(690, 270, 540, 402, "#0f766e", "curved"),
      mkLn(360, 402, 210, 270, "#d97706", "curved"),
      mkLn(210, 218, 360, 88, "#7c3aed", "curved"),
    ],
  },
  {
    id: "tpl_dual_compare", name: "双轨对比机制矩阵", cat: "matrix", desc: "左右双栏机制对照 + 中央隔离总线",
    thumb: `<svg viewBox="0 0 180 110"><rect x="14" y="14" width="66" height="82" rx="5" fill="#eff6ff" stroke="#2563eb"/><rect x="100" y="14" width="66" height="82" rx="5" fill="#ecfdf5" stroke="#0f766e"/><line x1="90" y1="16" x2="90" y2="94" stroke="#dc2626" stroke-width="2" stroke-dasharray="3 2"/></svg>`,
    build: () => [
      mkSh("dashed_frame", 90, 68, 320, 360, "#eff6ff", "#2563eb", "轨道 A：确定性事实账本", 10),
      mkSh("dashed_frame", 490, 68, 320, 360, "#ecfdf5", "#0f766e", "轨道 B：弹性上下文与陪伴轨", 10),
      mkSh("roundrect", 120, 150, 260, 64, "#ffffff", "#2563eb", "结构化证据与时间索引"),
      mkSh("roundrect", 120, 240, 260, 64, "#ffffff", "#2563eb", "只读核验与零幻觉拒答"),
      mkSh("roundrect", 520, 150, 260, 64, "#ffffff", "#0f766e", "短期意图与偏好槽位"),
      mkSh("roundrect", 520, 240, 260, 64, "#ffffff", "#0f766e", "到期自动衰减防串扰"),
      mkSh("pill", 422, 160, 56, 170, "#fef2f2", "#dc2626", "物理\n隔离", 14),
    ],
  },
  {
    id: "tpl_org_tree", name: "总分层次组织结构图", cat: "arch", desc: "顶层总控 -> 3 组子系统 -> 6 个终端节点",
    thumb: `<svg viewBox="0 0 180 110"><rect x="64" y="10" width="52" height="18" rx="3" fill="#2563eb"/><rect x="16" y="48" width="42" height="18" rx="3" fill="#dbeafe" stroke="#2563eb"/><rect x="69" y="48" width="42" height="18" rx="3" fill="#dcfce7" stroke="#0f766e"/><rect x="122" y="48" width="42" height="18" rx="3" fill="#fef3c7" stroke="#d97706"/><line x1="90" y1="28" x2="90" y2="48" stroke="#64748b"/><line x1="37" y1="38" x2="143" y2="38" stroke="#64748b"/></svg>`,
    build: () => [
      mkSh("roundrect", 340, 48, 220, 54, "#1e56c5", "#1e56c5", "总体协同中枢"),
      mkSh("roundrect", 100, 176, 190, 56, "#eff6ff", "#2563eb", "子系统一：感知采集"),
      mkSh("roundrect", 355, 176, 190, 56, "#ecfdf5", "#0f766e", "子系统二：核心推理"),
      mkSh("roundrect", 610, 176, 190, 56, "#fffbeb", "#d97706", "子系统三：安全评估"),
      mkLn(450, 102, 195, 176, "#475569", "elbow"),
      mkLn(450, 102, 450, 176, "#475569"),
      mkLn(450, 102, 705, 176, "#475569", "elbow"),
    ],
  },
  {
    id: "tpl_table_eval", name: "论文三线表与指标对照框", cat: "matrix", desc: "标准期刊三线表 + 消融亮点标注框",
    thumb: `<svg viewBox="0 0 180 110"><line x1="18" y1="22" x2="162" y2="22" stroke="#0f172a" stroke-width="2"/><line x1="18" y1="38" x2="162" y2="38" stroke="#0f172a" stroke-width="1"/><line x1="18" y1="88" x2="162" y2="88" stroke="#0f172a" stroke-width="2"/><rect x="24" y="46" width="132" height="12" rx="2" fill="#eff6ff"/></svg>`,
    build: () => [
      mkSh("table3", 120, 90, 660, 260, "#ffffff", "#0f172a", ""),
      mkSh("callout_round", 540, 370, 240, 66, "#eff6ff", "#2563eb", "本文方法综合指标提升 +6.7%"),
    ],
  },
];

let _curCat = "all";
let _customTemplates = [];
let _onAiGenTpl = () => {};

export function registerTemplateStudioCallbacks(cbs) {
  if (cbs.onAiGenTpl) _onAiGenTpl = cbs.onAiGenTpl;
}

export function isTemplateModalOpen() {
  return Boolean(document.getElementById("templateModal")?.classList.contains("open"));
}

export function closeTemplateModal() {
  const m = document.getElementById("templateModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

export async function openTemplateStudio(initialCat = "all") {
  _curCat = initialCat || "all";
  const m = document.getElementById("templateModal");
  if (!m) return;
  const search = document.getElementById("tplSearchInp");
  if (search) search.value = "";
  document.getElementById("tplSaveBar")?.classList.add("is-hidden");
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  renderTemplateStudio();
  try {
    const res = await apiGet("/api/templates");
    if (res.ok && Array.isArray(res.templates)) {
      _customTemplates = res.templates;
      renderTemplateStudio();
    }
  } catch (err) { void err; }
}

function renderTemplateStudio() {
  const tabsHost = document.getElementById("tplCatTabs");
  const gridHost = document.getElementById("tplGridHost");
  if (!tabsHost || !gridHost) return;

  tabsHost.innerHTML = TPL_CATS.map((c) => {
    const extra = c.id === "custom" ? ` (${_customTemplates.length})` : "";
    return `<button type="button" class="ic-tab ${_curCat === c.id ? "active" : ""}" data-tcat="${c.id}">${c.name}${extra}</button>`;
  }).join("");
  tabsHost.querySelectorAll("[data-tcat]").forEach((b) => {
    b.onclick = () => { _curCat = b.dataset.tcat; renderTemplateStudio(); };
  });

  const q = (document.getElementById("tplSearchInp")?.value || "").trim().toLowerCase();
  const actionCards = `
    <button type="button" class="tpl-card tpl-card-action" id="btnShowSaveTpl">
      <div class="tpl-act-ico">+</div>
      <strong>保存当前图为自定义模板</strong>
      <span>把当前所有可编辑组件存入个人库</span>
    </button>
    <button type="button" class="tpl-card tpl-card-ai" id="btnAiMakeTpl">
      <div class="tpl-act-ico">✦</div>
      <strong>AI 智能生成构图模板</strong>
      <span>按你的课题逻辑自动搭好可拆改骨架</span>
    </button>`;

  const builtIns = _curCat === "custom" ? [] : BUILTIN_TEMPLATES.filter((t) => {
    if (_curCat !== "all" && t.cat !== _curCat) return false;
    if (q) return t.name.toLowerCase().includes(q) || t.desc.toLowerCase().includes(q);
    return true;
  });
  const customs = (_curCat === "all" || _curCat === "custom")
    ? _customTemplates.filter((t) => !q || String(t.name || "").toLowerCase().includes(q))
    : [];

  const cardsHtml = [
    ...customs.map((t) => `
      <div class="tpl-card">
        <button type="button" class="tpl-card-main" data-apply-utpl="${escAttr(t.id)}">
          <div class="tpl-thumb">${t.thumbSvg || `<svg viewBox="0 0 180 110"><rect x="18" y="16" width="144" height="78" rx="6" fill="#eff6ff" stroke="#2563eb"/><text x="90" y="60" text-anchor="middle" font-size="12" fill="#1e56c5">自定义模板</text></svg>`}</div>
          <strong>${escAttr(t.name)}</strong>
          <span>自定义 · ${(t.items || []).length} 个组件</span>
        </button>
        <button type="button" class="tpl-del-btn" data-del-utpl="${escAttr(t.id)}" aria-label="删除模板">删</button>
      </div>`),
    ...builtIns.map((t) => `
      <button type="button" class="tpl-card tpl-card-main" data-apply-btpl="${t.id}">
        <div class="tpl-thumb">${t.thumb}</div>
        <strong>${escAttr(t.name)}</strong>
        <span>${escAttr(t.desc)}</span>
      </button>`),
  ].join("");

  gridHost.innerHTML = actionCards + (cardsHtml || `<div class="wps-empty-hint" style="grid-column:1/-1;padding:18px;">暂无自定义模板，点击左上角卡片即可把当前图存为模板</div>`);

  document.getElementById("btnShowSaveTpl")?.addEventListener("click", () => {
    const bar = document.getElementById("tplSaveBar");
    bar?.classList.remove("is-hidden");
    const inp = document.getElementById("tplNameInp");
    if (inp) { inp.value = `${getCurFig()?.name || "科研图"}_模板`; inp.focus(); inp.select(); }
  });
  document.getElementById("btnAiMakeTpl")?.addEventListener("click", () => {
    closeTemplateModal();
    _onAiGenTpl("请帮我设计一套可拆改的科研架构/技术路线图模板，分层清晰、无重叠、使用学术蓝绿配色。");
  });
  gridHost.querySelectorAll("[data-apply-btpl]").forEach((b) => {
    b.onclick = () => applyTemplateItems(BUILTIN_TEMPLATES.find((x) => x.id === b.dataset.applyBtpl)?.build() || [], b.querySelector("strong")?.textContent || "模板");
  });
  gridHost.querySelectorAll("[data-apply-utpl]").forEach((b) => {
    b.onclick = () => {
      const tpl = _customTemplates.find((x) => x.id === b.dataset.applyUtpl);
      if (tpl) applyTemplateItems(JSON.parse(JSON.stringify(tpl.items || [])), tpl.name);
    };
  });
  gridHost.querySelectorAll("[data-del-utpl]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const res = await apiPost("/api/templates/delete", { id: b.dataset.delUtpl });
      if (res.ok) { _customTemplates = res.templates || []; renderTemplateStudio(); showToast("已删除自定义模板"); }
    };
  });
}

function applyTemplateItems(rawItems, title) {
  const fig = getCurFig();
  if (!fig || !rawItems.length) return;
  const sc = getScene(fig.id);
  const ts = Date.now().toString(36).slice(-4);
  pushHistory();
  const newIds = [];
  rawItems.forEach((it, idx) => {
    const copy = JSON.parse(JSON.stringify(it));
    copy.id = `add_tpl_${ts}_${idx}`;
    copy.isAdded = true;
    sc.addedItems.push(copy);
    newIds.push(copy.id);
  });
  APP.selectedIds = newIds;
  closeTemplateModal();
  commitChange();
  showToast(`已套用模板“${title}”（插入 ${newIds.length} 个可拆改组件）`);
}

export function initTemplateStudio() {
  document.getElementById("btnCloseTpl")?.addEventListener("click", closeTemplateModal);
  document.getElementById("templateModal")?.addEventListener("click", (e) => { if (e.target.id === "templateModal") closeTemplateModal(); });
  document.getElementById("tplSearchInp")?.addEventListener("input", renderTemplateStudio);
  document.getElementById("btnConfirmSaveTpl")?.addEventListener("click", async () => {
    const fig = getCurFig();
    if (!fig) return;
    const sc = getScene(fig.id);
    const name = (document.getElementById("tplNameInp")?.value || "").trim();
    if (!name) { showToast("请先输入模板名称"); return; }
    // Snapshot added items (or a summary shape if only original blocks exist)
    let items = JSON.parse(JSON.stringify(sc.addedItems || []));
    if (!items.length) {
      items = (fig.blocks || []).filter((b) => b.kind === "plate" || b.kind === "text").slice(0, 12).map((b, i) => ({
        isAdded: true, addType: b.kind === "text" ? "text" : "shape", kind: b.kind === "text" ? "text" : "module",
        shapeType: "roundrect", label: b.label || b.text || `区块${i + 1}`, text: b.text || b.label || "",
        x: Math.round(b.bbox?.[0] || 60 + i * 30), y: Math.round(b.bbox?.[1] || 60 + i * 25),
        w: Math.max(80, Math.round(b.bbox?.[2] || 140)), h: Math.max(32, Math.round(b.bbox?.[3] || 44)),
        fillMode: "solid", fillHex: "#eff6ff", fillOpacity: 0.9, strokeMode: "solid", strokeHex: "#2563eb", strokeWidth: 1.4, rx: 6, fontSize: 12,
      }));
    }
    const thumbSvg = `<svg viewBox="0 0 180 110"><rect x="6" y="6" width="168" height="98" rx="4" fill="#ffffff" stroke="#e2e8f0"/>${items.slice(0, 14).map((it) => {
      const rx = ((it.x || 0) / (fig.width || 900)) * 160 + 10;
      const ry = ((it.y || 0) / (fig.height || 540)) * 90 + 10;
      const rw = Math.max(12, ((it.w ?? it.width ?? 80) / (fig.width || 900)) * 160);
      const rh = Math.max(8, ((it.h ?? it.height ?? 30) / (fig.height || 540)) * 90);
      return `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" rx="2" fill="${escAttr(it.fillHex || it.boxFill || "#dbeafe")}" stroke="${escAttr(it.strokeHex || it.boxStroke || "#2563eb")}" stroke-width="1"/>`;
    }).join("")}</svg>`;
    const res = await apiPost("/api/templates", { name, category: "custom", width: fig.width || 900, height: fig.height || 540, items, thumbSvg });
    if (res.ok) {
      _customTemplates = res.templates || [];
      document.getElementById("tplSaveBar")?.classList.add("is-hidden");
      _curCat = "custom";
      renderTemplateStudio();
      showToast(`已保存自定义模板“${name}”`);
    } else {
      showToast(res.error || "保存模板失败");
    }
  });
}
