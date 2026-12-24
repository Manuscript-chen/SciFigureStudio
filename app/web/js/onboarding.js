/* Empty-Canvas Scene Preset Starter Card: 1-click canvas dimensions, style profile & curated templates */

import { setStyleProfile } from "/js/ai-config-ui.js";
import { APP, apiPost, getCurFig, getScene, showToast } from "/js/state.js";

const SCENE_PRESETS = [
  { id: "nsfc", title: "国自然 / 大创技术路线", sub: "960 × 540 · 素蓝青架构", w: 960, h: 540, profile: "nsfc", query: "国自然" },
  { id: "mcm", title: "美赛 MCM 机理与评价", sub: "960 × 600 · 英文衬线排版", w: 960, h: 600, profile: "mcm", query: "美赛" },
  { id: "cumcm", title: "国赛 CUMCM 求解流程", sub: "960 × 600 · 中文数模规范", w: 960, h: 600, profile: "cumcm", query: "数模" },
  { id: "nature", title: "Nature / IEEE 顶刊复合图", sub: "1080 × 600 · 高密度双栏", w: 1080, h: 600, profile: "nature_science", query: "Nature" },
];

const _dismissed = new Set();
let _cb = { openTemplateStudio: () => {}, openAiDrawer: () => {}, renderCanvas: () => {}, renderSidebar: () => {}, fitViewport: () => {} };

export function registerOnboardingCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

function _isBlankCanvas(fig, sc) {
  if (!fig || !sc) return false;
  if (_dismissed.has(fig.id)) return false;
  const hasBlocks = (fig.blocks || []).some((b) => !sc.blocks?.[b.id]?.hidden);
  const hasAdded = (sc.addedItems || []).some((a) => !a.hidden);
  return !hasBlocks && !hasAdded;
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
      <span>选一个科研场景自动配好画幅与风格，或直接空白起稿</span>
    </div>
    <div class="ob-grid">
      ${SCENE_PRESETS.map((p) => `<button type="button" class="ob-preset" data-ob-preset="${p.id}">
        <strong>${p.title}</strong>
        <span>${p.sub}</span>
      </button>`).join("")}
    </div>
    <div class="ob-actions">
      <button type="button" class="btn-sm" data-ob-act="templates">浏览全部模板</button>
      <button type="button" class="btn-sm ai" data-ob-act="ai">让 AI 帮我画</button>
      <button type="button" class="btn-sm" data-ob-act="blank">从空白开始画</button>
    </div>`;
  el.addEventListener("pointerdown", (e) => e.stopPropagation());
  el.addEventListener("click", async (e) => {
    const pBtn = e.target.closest("[data-ob-preset]");
    if (pBtn) {
      const p = SCENE_PRESETS.find((x) => x.id === pBtn.dataset.obPreset);
      const fig = getCurFig();
      if (!p || !fig) return;
      _dismissed.add(fig.id);
      fig.width = p.w; fig.height = p.h; fig.viewBox = `0 0 ${p.w} ${p.h}`;
      setStyleProfile(p.profile);
      apiPost("/api/ops", { figId: fig.id, actor: "human", note: `切换画幅 ${p.title}`, ops: [{ op: "set_canvas", width: p.w, height: p.h }] })
        .catch((err) => { console.warn("onboard set_canvas skipped:", err); });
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
