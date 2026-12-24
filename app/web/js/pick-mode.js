/* Explicit Pick & Group Mode: backdrops auto-lock, every selectable part shows an outline and a check mark, click toggles, marquee adds */

import { APP, expandWithGroups, findItem, getCurFig, isLocked, showToast } from "/js/state.js";

const NS = "http://www.w3.org/2000/svg";
let _cb = { renderCanvas: () => {}, renderSidebar: () => {}, groupSelected: () => {}, alignDistributeSelected: () => {}, cropToAi: () => {} };

export function registerPickModeCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

// Large panels that sit behind everything: clicking them selects, but dragging on them starts a marquee instead of moving them
export function isBackdropItem(item, bb, vw, vh) {
  if (!item || !bb || item.kind === "text" || item.kind === "formula" || item.addType === "connector") return false;
  const area = bb.width * bb.height, canvas = Math.max(vw * vh, 1);
  if (item.kind === "plate" && area > canvas * 0.12) return true;
  return area > canvas * 0.45;
}

export function isPickSelectable(id, fig = getCurFig()) {
  if (!fig || isLocked(id, fig)) return false;
  const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
  if (!node || node.classList.contains("is-backdrop") || node.getAttribute("data-hidden") === "1") return false;
  const it = findItem(id, fig);
  return Boolean(it && !it.isAiRegion);
}

export function togglePickMode(force) {
  APP.pickMode = typeof force === "boolean" ? force : !APP.pickMode;
  const stage = document.getElementById("canvasStage");
  stage?.classList.toggle("pick-mode", APP.pickMode);
  const btn = document.getElementById("btnPickMode");
  btn?.classList.toggle("active", APP.pickMode);
  btn?.setAttribute("aria-pressed", String(APP.pickMode));
  if (APP.pickMode) {
    const fig = getCurFig();
    APP.selectedIds = APP.selectedIds.filter((id) => isPickSelectable(id, fig));
    showToast("选件模式：点一下加选或取消，拖空白处框选，底板已锁定");
  }
  _cb.renderCanvas();
  _cb.renderSidebar();
  syncPickBar();
}

export function togglePickMember(id) {
  const ids = expandWithGroups([id]);
  const allIn = ids.every((x) => APP.selectedIds.includes(x));
  APP.selectedIds = allIn
    ? APP.selectedIds.filter((x) => !ids.includes(x))
    : Array.from(new Set([...APP.selectedIds, ...ids]));
}

export function renderPickDecor(ovHost, fig) {
  if (!APP.pickMode || !ovHost) return;
  const g = document.createElementNS(NS, "g");
  g.setAttribute("id", "pickDecorG");
  g.setAttribute("pointer-events", "none");
  const sel = new Set(APP.selectedIds);
  const k = 1 / Math.max(APP.zoom || 1, 0.3);
  let html = "";
  for (const [id, b] of Object.entries(APP.bboxMap || {})) {
    if (!isPickSelectable(id, fig) || b.width < 2 || b.height < 2) continue;
    const on = sel.has(id);
    html += `<rect x="${(b.x - 2).toFixed(1)}" y="${(b.y - 2).toFixed(1)}" width="${(b.width + 4).toFixed(1)}" height="${(b.height + 4).toFixed(1)}" rx="3" fill="${on ? "rgba(30,86,197,0.07)" : "none"}" stroke="${on ? "#1e56c5" : "#64748b"}" stroke-width="${(on ? 1.5 : 0.9) * k}" stroke-dasharray="${on ? "none" : `${3 * k} ${2.5 * k}`}" opacity="${on ? 1 : 0.7}"/>`;
    if (on) {
      const cx = b.x + b.width + 2, cy = b.y - 2, r = 6.5 * k;
      html += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r.toFixed(1)}" fill="#1e56c5" stroke="#ffffff" stroke-width="${1.4 * k}"/>`
        + `<path d="M${(cx - 3 * k).toFixed(1)},${cy.toFixed(1)} l${(2.2 * k).toFixed(1)},${(2.3 * k).toFixed(1)} l${(3.8 * k).toFixed(1)},${(-4.4 * k).toFixed(1)}" fill="none" stroke="#ffffff" stroke-width="${1.6 * k}" stroke-linecap="round" stroke-linejoin="round"/>`;
    }
  }
  g.innerHTML = html;
  ovHost.appendChild(g);
}

function _ensurePickBar() {
  let bar = document.getElementById("pickBar");
  if (bar) return bar;
  const stage = document.getElementById("canvasStage");
  if (!stage) return null;
  bar = document.createElement("div");
  bar.id = "pickBar";
  bar.className = "pick-bar";
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "选件模式操作");
  stage.appendChild(bar);
  bar.addEventListener("pointerdown", (e) => e.stopPropagation());
  bar.addEventListener("click", (e) => {
    const b = e.target.closest("[data-pick-act]");
    if (!b) return;
    const act = b.dataset.pickAct;
    const fig = getCurFig();
    if (act === "all") APP.selectedIds = Object.keys(APP.bboxMap || {}).filter((id) => isPickSelectable(id, fig));
    else if (act === "clear") APP.selectedIds = [];
    else if (act === "done") { togglePickMode(false); return; }
    else if (act === "group") { _cb.groupSelected(); syncPickBar(); return; }
    else if (act === "ai") { _cb.cropToAi(); return; }
    else if (act.startsWith("al_")) { _cb.alignDistributeSelected(act.slice(3)); syncPickBar(); return; }
    _cb.renderCanvas();
    _cb.renderSidebar();
    syncPickBar();
  });
  return bar;
}

export function syncPickBar() {
  const bar = _ensurePickBar();
  if (!bar) return;
  bar.classList.toggle("show", Boolean(APP.pickMode));
  if (!APP.pickMode) return;
  const n = APP.selectedIds.length;
  const dis = (min) => (n < min ? "disabled" : "");
  bar.innerHTML = `<span class="pick-count">已选 <strong>${n}</strong> 项</span>
    <button type="button" class="pick-btn" data-pick-act="all">全选可选件</button>
    <button type="button" class="pick-btn" data-pick-act="clear" ${dis(1)}>清空</button>
    <span class="pick-sep" aria-hidden="true"></span>
    <button type="button" class="pick-btn" data-pick-act="group" ${dis(2)}>成组</button>
    <button type="button" class="pick-btn" data-pick-act="al_left" ${dis(2)}>左对齐</button>
    <button type="button" class="pick-btn" data-pick-act="al_top" ${dis(2)}>顶对齐</button>
    <button type="button" class="pick-btn" data-pick-act="al_distribute_h" ${dis(3)}>横向等距</button>
    <button type="button" class="pick-btn ai" data-pick-act="ai" ${dis(1)}>交给 AI</button>
    <span class="pick-sep" aria-hidden="true"></span>
    <button type="button" class="pick-btn primary" data-pick-act="done">完成</button>`;
}
