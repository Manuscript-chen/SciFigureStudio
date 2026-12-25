/* Empty-Canvas Scene Preset Starter Card & Multi-Panel Composite Figure Grid Presets (SCI-6) */

import { setStyleProfile } from "/js/ai-config-ui.js";
import { APP, apiPost, commitChange, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const SCENE_PRESETS = [
  { id: "nsfc", title: "国自然 / 大创技术路线", sub: "960 × 540 · 素蓝青架构", w: 960, h: 540, profile: "nsfc", query: "国自然" },
  { id: "mcm", title: "美赛 MCM 机理与评价", sub: "960 × 600 · 英文衬线排版", w: 960, h: 600, profile: "mcm", query: "美赛" },
  { id: "cumcm", title: "国赛 CUMCM 求解流程", sub: "960 × 600 · 中文数模规范", w: 960, h: 600, profile: "cumcm", query: "数模" },
  { id: "nature", title: "Nature / IEEE 顶刊复合图", sub: "1080 × 600 · 高密度双栏", w: 1080, h: 600, profile: "nature_science", query: "Nature" },
];

export const COMPOSITE_LAYOUTS = [
  {
    id: "grid_1x2",
    title: "1×2 双栏并排",
    sub: "a · b 对照",
    w: 1080,
    h: 520,
    panels: [
      { key: "a", x: 24, y: 24, w: 506, h: 472 },
      { key: "b", x: 550, y: 24, w: 506, h: 472 },
    ],
  },
  {
    id: "grid_2x2",
    title: "2×2 四象限",
    sub: "a–d 四联图",
    w: 1080,
    h: 760,
    panels: [
      { key: "a", x: 24, y: 24, w: 506, h: 346 },
      { key: "b", x: 550, y: 24, w: 506, h: 346 },
      { key: "c", x: 24, y: 390, w: 506, h: 346 },
      { key: "d", x: 550, y: 390, w: 506, h: 346 },
    ],
  },
  {
    id: "grid_1p2",
    title: "1+2 机理+双图",
    sub: "左宽 a 右 b/c",
    w: 1080,
    h: 620,
    panels: [
      { key: "a", x: 24, y: 24, w: 580, h: 572 },
      { key: "b", x: 624, y: 24, w: 432, h: 276 },
      { key: "c", x: 624, y: 320, w: 432, h: 276 },
    ],
  },
];

const _dismissed = new Set();
let _cb = {
  openTemplateStudio: () => {},
  openAiDrawer: () => {},
  renderCanvas: () => {},
  renderSidebar: () => {},
  fitViewport: () => {},
  createBlankFigure: null,
};

export function registerOnboardingCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

function _isBlankOrPanelOnly(fig, sc) {
  if (!fig || !sc) return false;
  const hasBlocks = (fig.blocks || []).some((b) => !sc.blocks?.[b.id]?.hidden);
  if (hasBlocks) return false;
  const nonPanelAdded = (sc.addedItems || []).some((a) => !a.hidden && !String(a.id || "").startsWith("add_panel_"));
  return !nonPanelAdded;
}

function _isBlankCanvas(fig, sc) {
  if (!fig || !sc) return false;
  if (_dismissed.has(fig.id)) return false;
  const hasBlocks = (fig.blocks || []).some((b) => !sc.blocks?.[b.id]?.hidden);
  const hasAdded = (sc.addedItems || []).some((a) => !a.hidden);
  return !hasBlocks && !hasAdded;
}

export async function applyCompositePanelLayout(layoutId, { preferNewCanvas = false } = {}) {
  const layout = COMPOSITE_LAYOUTS.find((x) => x.id === layoutId);
  if (!layout) return;
  let fig = getCurFig();
  let sc = fig ? getScene(fig.id) : null;
  let createdFresh = false;
  if (preferNewCanvas && fig && sc && !_isBlankOrPanelOnly(fig, sc) && typeof _cb.createBlankFigure === "function") {
    fig = await _cb.createBlankFigure(`复合图 · ${layout.title}`, layout.w, layout.h);
    if (!fig) return;
    sc = getScene(fig.id);
    createdFresh = true;
  }
  if (!fig || !sc) return;

  _dismissed.add(fig.id);
  const needsResize = !createdFresh && (Math.round(fig.width || 0) !== layout.w || Math.round(fig.height || 0) !== layout.h);
  fig.width = layout.w;
  fig.height = layout.h;
  fig.viewBox = `0 0 ${layout.w} ${layout.h}`;
  if (needsResize) {
    const opRes = await apiPost("/api/ops", {
      figId: fig.id, actor: "human", senderId: APP.clientId, note: `多面板拼版 ${layout.title}`,
      ops: [{ op: "set_canvas", width: layout.w, height: layout.h }],
    }).catch((err) => { console.warn("composite set_canvas skipped:", err); return null; });
    if (opRes?.version) sc.version = opRes.version;
  }
  pushHistory();
  sc.addedItems = (sc.addedItems || []).filter((a) => !String(a.id || "").startsWith("add_panel_"));

  const ts = Date.now().toString(36).slice(-4);
  for (const p of layout.panels) {
    sc.addedItems.push({
      id: `add_panel_box_${p.key}_${ts}`,
      isAdded: true,
      addType: "shape",
      kind: "plate",
      shapeType: "dashed_frame",
      label: `子图面板 ${p.key}`,
      x: p.x,
      y: p.y,
      w: p.w,
      h: p.h,
      rx: 6,
      rotate: 0,
      fillMode: "solid",
      fillHex: "#f8fafc",
      fillOpacity: 0.32,
      strokeMode: "solid",
      strokeHex: "#cbd5e1",
      strokeWidth: 1.2,
      strokeDash: "6,4",
      zOffset: -4,
      locked: false,
    });
    sc.addedItems.push({
      id: `add_panel_lbl_${p.key}_${ts}`,
      isAdded: true,
      addType: "text",
      kind: "text",
      label: `面板角标 ${p.key}`,
      x: p.x + 8,
      y: p.y + 6,
      w: 28,
      h: 26,
      text: p.key,
      fontFamily: "Arial, Helvetica, sans-serif",
      fontSize: 18,
      lineHeight: 1.15,
      letterSpacing: 0,
      bold: true,
      italic: false,
      underline: false,
      strike: false,
      vertical: false,
      textAlign: "start",
      valign: "top",
      colorHex: "#0f172a",
      whiteHalo: false,
      boxFill: "",
      boxStroke: "",
      borderWidth: 0,
      borderDash: "none",
      rx: 0,
      padX: 4,
      padY: 2,
      effect: "none",
      rotate: 0,
      zOffset: 30,
      locked: false,
    });
  }

  APP.selectedIds = [];
  setStyleProfile("nature_science");
  syncOnboardingCard();
  commitChange();
  _cb.fitViewport();
  const keys = layout.panels.map((p) => p.key).join("/");
  showToast(`已生成 ${layout.title}（${layout.w}×${layout.h}，含 ${keys} 角标）`);
}

function _ensureCard() {
  let el = document.getElementById("onboardCard");
  if (el) return el;
  const stage = document.getElementById("canvasStage");
  if (!stage) return null;
  el = document.createElement("div");
  el.id = "onboardCard";
  el.className = "onboard-card is-hidden";
  el.setAttribute("role", "region");
  el.setAttribute("aria-label", "新建图稿快速起步");
  el.innerHTML = `
    <div class="ob-head">
      <strong>从这里开始做图</strong>
      <span>选一个科研场景自动配好画幅与风格，或直接套用多面板复合图网格</span>
    </div>
    <div class="ob-grid">
      ${SCENE_PRESETS.map((p) => `<button type="button" class="ob-preset" data-ob-preset="${p.id}">
        <strong>${p.title}</strong>
        <span>${p.sub}</span>
      </button>`).join("")}
    </div>
    <div class="ob-sub-title">多面板复合图网格（自动配 a–d 顶刊角标）</div>
    <div class="ob-grid-3">
      ${COMPOSITE_LAYOUTS.map((c) => `<button type="button" class="ob-preset" data-ob-comp="${c.id}">
        <strong>${c.title}</strong>
        <span>${c.sub}</span>
      </button>`).join("")}
    </div>
    <div class="ob-actions">
      <button type="button" class="btn-sm" data-ob-act="templates">浏览全部模板</button>
      <button type="button" class="btn-sm ai" data-ob-act="ai">让 AI 帮我画</button>
      <button type="button" class="btn-sm" data-ob-act="blank">从空白开始画</button>
    </div>`;
  el.addEventListener("pointerdown", (e) => e.stopPropagation());
  el.addEventListener("click", async (e) => {
    const cBtn = e.target.closest("[data-ob-comp]");
    if (cBtn) {
      await applyCompositePanelLayout(cBtn.dataset.obComp, { preferNewCanvas: false });
      return;
    }
    const pBtn = e.target.closest("[data-ob-preset]");
    if (pBtn) {
      const p = SCENE_PRESETS.find((x) => x.id === pBtn.dataset.obPreset);
      const fig = getCurFig();
      if (!p || !fig) return;
      _dismissed.add(fig.id);
      fig.width = p.w; fig.height = p.h; fig.viewBox = `0 0 ${p.w} ${p.h}`;
      setStyleProfile(p.profile);
      const opRes = await apiPost("/api/ops", {
        figId: fig.id, actor: "human", senderId: APP.clientId, note: `切换画幅 ${p.title}`,
        ops: [{ op: "set_canvas", width: p.w, height: p.h }],
      }).catch((err) => { console.warn("onboard set_canvas skipped:", err); return null; });
      if (opRes?.version) getScene(fig.id).version = opRes.version;
      syncOnboardingCard();
      _cb.renderCanvas(); _cb.renderSidebar(); _cb.fitViewport();
      _cb.openTemplateStudio("all", { query: p.query });
      showToast(`已设为 ${p.title}（${p.w}×${p.h}）`);
      return;
    }
    const aBtn = e.target.closest("[data-ob-act]");
    if (!aBtn) return;
    const act = aBtn.dataset.obAct;
    const fig = getCurFig();
    if (fig) _dismissed.add(fig.id);
    syncOnboardingCard();
    if (act === "templates") _cb.openTemplateStudio("all");
    else if (act === "ai") _cb.openAiDrawer(true);
  });
  stage.appendChild(el);
  return el;
}

export function syncOnboardingCard() {
  const el = _ensureCard();
  if (!el) return;
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  const show = _isBlankCanvas(fig, sc) && APP.tool === "select" && !APP.compareOrig;
  el.classList.toggle("is-hidden", !show);
}
