/* On-Canvas In-Place AI Selection Floating Bar
 * Appears right above (or below near canvas top) the selected region/elements without yanking
 * the user away into the side drawer; never covers the selection box or top rotation lollipop handle.
 */

import { cancelInAppAi, runInAppAi, toggleAiDrawer } from "/js/ai-copilot.js";
import { cropSelectionToAiRef, searchSimilarForSelection } from "/js/ai-region-tools.js";
import { APP, bindImeGuard, commitChange, escAttr, findItem, getCurFig, getScene, isImeEvent, showToast, undo } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";

const QUICK_CHIPS = [
  { id: "redraw", label: "局部重绘", send: true, prompt: "请局部重绘并精细化当前选中区域的图形结构与排版，保持其余部分不变" },
  { id: "text_only", label: "只改文字", send: false, prompt: "只修改当前选中区域的文字内容为：" },
  { id: "palette", label: "统一配色", send: true, prompt: "请将当前选中区域的配色与线条风格统一到整图学术色板，不改变布局位置" },
  { id: "explain", label: "解释这块", send: true, prompt: "请用简洁中文解释当前选中区域的科学含义与构图问题，暂不改动画布" },
  { id: "replace", label: "替换这部分", send: false, prompt: "请将当前选中区域替换为：" },
  { id: "similar", label: "找相似参考", action: "similar" },
];

let _open = false;
let _mode = "compose"; // "compose" | "running" | "done"
let _tempRegionId = "";
let _keepRegion = false;
let _lastAnchorRect = null;
let _stageText = "AI 正在修改这块...";
let _doneSummary = "";
let _doneOk = true;
let _boundEvents = false;

export function isAiInlineBarOpen() {
  return _open;
}

function _removeTempRegionIfNeeded() {
  if (!_tempRegionId || _keepRegion) return;
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const before = (sc.aiRegions || []).length;
  sc.aiRegions = (sc.aiRegions || []).filter((r) => r.id !== _tempRegionId);
  if (sc.aiRegions.length !== before) {
    APP.selectedIds = APP.selectedIds.filter((id) => id !== _tempRegionId);
    commitChange();
  }
  _tempRegionId = "";
}

function _computeAnchorRect() {
  const stage = document.getElementById("canvasStage");
  if (!stage) return null;
  const stR = stage.getBoundingClientRect();
  const ids = APP.selectedIds.length ? APP.selectedIds : (_tempRegionId ? [_tempRegionId] : []);
  const nodes = ids.map((id) => document.querySelector(`.svg-atom[data-bid="${id}"]`)).filter(Boolean);
  if (!nodes.length) return _lastAnchorRect;
  let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
  for (const nd of nodes) {
    const cr = nd.getBoundingClientRect();
    l = Math.min(l, cr.left); t = Math.min(t, cr.top);
    r = Math.max(r, cr.right); b = Math.max(b, cr.bottom);
  }
  const rect = { left: l - stR.left, top: t - stR.top, right: r - stR.left, bottom: b - stR.top, width: r - l, height: b - t, stageW: stR.width, stageH: stR.height };
  _lastAnchorRect = rect;
  return rect;
}

export function positionAiInlineBar() {
  const bar = document.getElementById("aiInlineBar");
  if (!bar || !_open) return;
  const a = _computeAnchorRect();
  if (!a) return;
  const stage = document.getElementById("canvasStage");
  const stR = stage.getBoundingClientRect();
  const rotNode = document.querySelector('#selBoxG circle.rot-handle[data-rotate="1"]');
  const rotR = rotNode ? rotNode.getBoundingClientRect() : null;
  const hudEl = document.getElementById("canvasHudRow");
  const hudBottom = hudEl ? Math.max(54, (hudEl.getBoundingClientRect().bottom - stR.top) + 8) : 54;
  const dockEl = document.getElementById("floatingDock");
  const dockTop = (dockEl && dockEl.offsetHeight > 0) ? ((dockEl.getBoundingClientRect().top - stR.top) - 8) : (a.stageH - 64);

  const bw = bar.offsetWidth || 430;
  const bh = bar.offsetHeight || 92;
  const pad = 10;
  const envTop = rotR ? Math.min(a.top, rotR.top - stR.top) : a.top;
  const envBottom = rotR ? Math.max(a.bottom, rotR.bottom - stR.top) : a.bottom;

  let left = Math.max(pad, Math.min(a.stageW - bw - pad, a.left + a.width / 2 - bw / 2));
  let top = envTop - bh - 12;
  if (top < hudBottom) {
    const below = envBottom + 12;
    if (below + bh <= dockTop) {
      top = below;
    } else {
      const aboveSafe = hudBottom;
      const belowSafe = Math.max(hudBottom, dockTop - bh);
      const hitsRot = (y) => rotR && (y < (rotR.bottom - stR.top + 4)) && (y + bh > (rotR.top - stR.top - 4));
      top = hitsRot(aboveSafe) && !hitsRot(belowSafe) ? belowSafe : aboveSafe;
      if (hitsRot(top) && rotR) {
        const rxL = rotR.left - stR.left, rxR = rotR.right - stR.left;
        if (rxR + 12 + bw <= a.stageW - pad) left = rxR + 12;
        else if (rxL - 12 - bw >= pad) left = rxL - 12 - bw;
      }
    }
  }
  bar.style.left = `${Math.round(left)}px`;
  bar.style.top = `${Math.round(top)}px`;
}

function _renderBar() {
  const bar = document.getElementById("aiInlineBar");
  if (!bar) return;
  if (!_open) {
    bar.classList.remove("show");
    bar.setAttribute("aria-hidden", "true");
    return;
  }

  document.getElementById("floatBar")?.classList.remove("show");

  if (_mode === "running") {
    bar.innerHTML = `<div class="aib-status-row">
      <span class="aib-dot"></span>
      <span class="aib-status-txt">${escAttr(_stageText)}</span>
      <button type="button" class="btn-sm btn-xs danger" id="btnAibCancel">停止</button>
    </div>`;
    bar.classList.add("show");
    bar.setAttribute("aria-hidden", "false");
    document.getElementById("btnAibCancel")?.addEventListener("click", () => cancelInAppAi());
    requestAnimationFrame(positionAiInlineBar);
    return;
  }

  if (_mode === "done") {
    const shortTxt = String(_doneSummary || (_doneOk ? "局部修改已完成" : "本次修改未完成")).replace(/\s+/g, " ").slice(0, 72);
    bar.innerHTML = `<div class="aib-done-row">
      <span class="aib-done-txt ${!_doneOk ? "is-err" : ""}">${escAttr(shortTxt)}</span>
      <div class="row" style="gap:4px;flex-shrink:0;">
        <button type="button" class="btn-sm btn-xs" id="btnAibCompare">按住对比</button>
        <button type="button" class="btn-sm btn-xs" id="btnAibUndo">撤销</button>
        <button type="button" class="btn-sm btn-xs" id="btnAibHistory">看对话</button>
        <button type="button" class="btn-sm btn-xs primary" id="btnAibFinish">完成</button>
      </div>
    </div>`;
    bar.classList.add("show");
    bar.setAttribute("aria-hidden", "false");
    const cmp = document.getElementById("btnAibCompare");
    cmp?.addEventListener("pointerdown", () => { APP.compareOrig = true; renderCanvas(); });
    document.getElementById("btnAibUndo")?.addEventListener("click", () => { undo(); closeAiInlineBar({ discardRegion: true }); });
    document.getElementById("btnAibHistory")?.addEventListener("click", () => { closeAiInlineBar({ discardRegion: true }); toggleAiDrawer(true); });
    document.getElementById("btnAibFinish")?.addEventListener("click", () => closeAiInlineBar({ discardRegion: true }));
    requestAnimationFrame(positionAiInlineBar);
    return;
  }

  const fig = getCurFig();
  const hasRegion = Boolean(_tempRegionId && fig && findItem(_tempRegionId, fig));
  const chipsHtml = QUICK_CHIPS.map((c) => `<button type="button" class="aib-chip" data-aib-chip="${c.id}">${c.label}</button>`).join("");
  bar.innerHTML = `<div class="aib-input-row">
      <input type="text" class="in-text aib-inp" id="aiInlineInput" placeholder="输入想让 AI 如何修改这块（回车发送，Esc 取消）..." autocomplete="off"/>
      <button type="button" class="tb-btn ai-submit aib-send" id="btnAibSend">发送</button>
      <button type="button" class="tb-btn tb-icon-only" id="btnAibClose" aria-label="取消"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>
    </div>
    <div class="aib-chips-row">
      ${chipsHtml}
      ${hasRegion ? `<button type="button" class="aib-keep-btn ${_keepRegion ? "active" : ""}" id="btnAibKeep" aria-pressed="${_keepRegion}">保留选区框</button>` : ""}
    </div>`;

  bar.classList.add("show");
  bar.setAttribute("aria-hidden", "false");

  const inp = document.getElementById("aiInlineInput");
  if (inp) {
    bindImeGuard(inp);
    inp.addEventListener("keydown", (ev) => {
      if (isImeEvent(ev, inp)) return;
      if (ev.key === "Enter") { ev.preventDefault(); submitAiInlinePrompt(inp.value); }
      else if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); closeAiInlineBar({ discardRegion: true }); }
    });
    requestAnimationFrame(() => { positionAiInlineBar(); inp.focus(); });
  }
  document.getElementById("btnAibSend")?.addEventListener("click", () => submitAiInlinePrompt(inp?.value || ""));
  document.getElementById("btnAibClose")?.addEventListener("click", () => closeAiInlineBar({ discardRegion: true }));
  document.getElementById("btnAibKeep")?.addEventListener("click", () => {
    _keepRegion = !_keepRegion;
    const b = document.getElementById("btnAibKeep");
    b?.classList.toggle("active", _keepRegion);
    b?.setAttribute("aria-pressed", String(_keepRegion));
  });
  bar.querySelectorAll("[data-aib-chip]").forEach((btn) => {
    btn.onclick = () => {
      const chip = QUICK_CHIPS.find((c) => c.id === btn.dataset.aibChip);
      if (!chip) return;
      if (chip.action === "similar") {
        closeAiInlineBar({ discardRegion: true });
        searchSimilarForSelection();
        return;
      }
      if (chip.send) {
        submitAiInlinePrompt(chip.prompt);
      } else if (inp) {
        inp.value = chip.prompt;
        inp.focus();
        inp.setSelectionRange(inp.value.length, inp.value.length);
      }
    };
  });
}

async function submitAiInlinePrompt(rawText) {
  const txt = String(rawText || "").trim();
  if (!txt) {
    showToast("请输入要求或点击下方快捷操作");
    document.getElementById("aiInlineInput")?.focus();
    return;
  }
  _mode = "running";
  _stageText = "正在截取选区并交给 AI...";
  _renderBar();
  // Silently crop selection as visual ref without opening side drawer
  await cropSelectionToAiRef({ openDrawer: false, focusPrompt: false, silentToast: true });
  const sideInp = document.getElementById("aiPromptInput");
  if (sideInp) sideInp.value = txt;
  await runInAppAi();
}

export function openAiInlineBar({ tempRegionId = "" } = {}) {
  if (!_boundEvents) _bindGlobalListeners();
  if (tempRegionId) {
    _tempRegionId = tempRegionId;
    _keepRegion = false;
  }
  _open = true;
  _mode = "compose";
  _doneSummary = "";
  _renderBar();
}

export function closeAiInlineBar({ discardRegion = true } = {}) {
  if (!_open && !_tempRegionId) return;
  _open = false;
  _mode = "compose";
  if (discardRegion) _removeTempRegionIfNeeded();
  const bar = document.getElementById("aiInlineBar");
  if (bar) {
    bar.classList.remove("show");
    bar.setAttribute("aria-hidden", "true");
  }
}

function _bindGlobalListeners() {
  if (_boundEvents) return;
  _boundEvents = true;
  window.addEventListener("sfs:ai-status", (ev) => {
    if (!_open) return;
    const d = ev.detail || {};
    if (d.figId && d.figId !== APP.figId) return;
    if (d.running) {
      _mode = "running";
      _stageText = d.stage || "AI 正在修改这块...";
      _renderBar();
    }
  });
  window.addEventListener("sfs:ai-done", (ev) => {
    if (!_open) return;
    const d = ev.detail || {};
    if (d.figId && d.figId !== APP.figId) return;
    _removeTempRegionIfNeeded();
    _mode = "done";
    _doneOk = Boolean(d.ok);
    _doneSummary = d.cancelled ? "已停止本次 AI 修改" : (d.reply || "已完成修改");
    _renderBar();
  });
}
