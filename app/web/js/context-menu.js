/* Canvas Right-Click Context Menu: Overlap Layer Picker (with live hover ring), Z-Order, Explode & Group */

import { isAiInlineBarOpen, openAiInlineBar, positionAiInlineBar } from "/js/ai-inline-bar.js";
import { searchSimilarForSelection } from "/js/ai-region-tools.js";
import { openChartModal } from "/js/chart-modal.js";
import { openMathModal } from "/js/math-modal.js";
import { openSaveLibraryModal } from "/js/save-library-modal.js";
import { APP, commitChange, escAttr, expandWithGroups, findGroupOf, findItem, getBc, getCurFig, isLocked, pushHistory } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";
import {
  activateFormatPainter,
  alignDistributeSelected,
  canExplodeBlock,
  deleteSelected,
  duplicateSelected,
  explodeSelectedBlock,
  groupSelected,
  hitTestStackAtPoint,
  nudgeZOrder,
  toggleLockSelected,
  ungroupSelected,
} from "/js/wps-commands.js";

let _renderSidebar = () => {};
let _toggleAiDrawer = () => {};
let _openInlineTextEditor = () => {};

export function registerContextMenuCallbacks(cbs) {
  if (cbs.renderSidebar) _renderSidebar = cbs.renderSidebar;
  if (cbs.toggleAiDrawer) _toggleAiDrawer = cbs.toggleAiDrawer;
  if (cbs.openInlineTextEditor) _openInlineTextEditor = cbs.openInlineTextEditor;
}

export function updateFloatBar() {
  const fb = document.getElementById("floatBar");
  const fig = getCurFig();
  if (!fb || !fig || APP.compareOrig || !APP.selectedIds.length || window.innerWidth <= 820 || APP.dragMode || isAiInlineBarOpen()) {
    fb?.classList.remove("show");
    if (isAiInlineBarOpen()) positionAiInlineBar();
    return;
  }
  const stR = document.getElementById("canvasStage").getBoundingClientRect();
  const selNodes = APP.selectedIds.map((sid) => document.querySelector(`.svg-atom[data-bid="${sid}"]`)).filter(Boolean);
  if (!selNodes.length) { fb.classList.remove("show"); return; }
  let leftB = Infinity, topB = Infinity, rightB = -Infinity, bottomB = -Infinity;
  for (const nd of selNodes) {
    const r = nd.getBoundingClientRect();
    leftB = Math.min(leftB, r.left); topB = Math.min(topB, r.top);
    rightB = Math.max(rightB, r.right); bottomB = Math.max(bottomB, r.bottom);
  }
  const nr = { left: leftB, top: topB, right: rightB, bottom: bottomB, width: rightB - leftB, height: bottomB - topB };
  const it = findItem(APP.selectedIds[0], fig);
  if (!it) { fb.classList.remove("show"); return; }
  const locked = isLocked(it.id, fig);
  const canExp = APP.selectedIds.length === 1 && !locked && canExplodeBlock(it.id);

  let html = "";
  if (APP.selectedIds.length > 1) {
    html = `<span class="fb-count">${APP.selectedIds.length} 项</span>
      <button class="fb-btn" data-fb="group" type="button">成组</button>
      <button class="fb-btn" data-fb="dist_h" type="button">横等距</button>
      <button class="fb-btn" data-fb="dist_v" type="button">竖等距</button>
      <span class="fb-sep"></span>
      <button class="fb-btn ai" data-fb="crop_ai" type="button">AI 改这块</button>
      <button class="fb-btn" data-fb="search_sim" type="button">搜相似图</button>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  } else if (it.isAiRegion) {
    html = `<button class="fb-btn ai" data-fb="crop_ai" type="button">截取给 AI 改</button>
      <button class="fb-btn" data-fb="search_sim" type="button">搜相似参考图</button>
      <span class="fb-sep"></span>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  } else {
    const lockSvg = locked
      ? `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>`
      : `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.3-2.2"/></svg>`;
    html = `<button class="fb-btn" data-fb="brush" type="button">格式刷</button>
      <button class="fb-btn" data-fb="swap" type="button">互换</button>
      <button class="fb-btn ${locked ? "active" : ""}" data-fb="lock" type="button" aria-label="${locked ? "解锁" : "锁定防AI改"}">${lockSvg}<span>${locked ? "已锁" : "锁定"}</span></button>
      <button class="fb-btn" data-fb="z_up" type="button" aria-label="上移一层">↑</button>
      <button class="fb-btn" data-fb="z_down" type="button" aria-label="下移一层">↓</button>
      ${(it.kind === "text" || it.addType === "shape") && !locked ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="fs_down" type="button" aria-label="减小字号">A−</button><button class="fb-btn" data-fb="fs_up" type="button" aria-label="增大字号">A+</button>` : ""}
      ${it.kind === "text" && !locked ? `<button class="fb-btn" data-fb="dbl" type="button">改字</button><button class="fb-btn" data-fb="halo" type="button">白底</button>` : ""}
      ${it.addType === "chart" && !locked ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="chart" type="button">改图表</button>` : ""}
      ${it.addType === "formula" && !locked ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="math" type="button">改公式</button>` : ""}
      ${canExp ? `<span class="fb-sep"></span><button class="fb-btn ai" data-fb="explode" type="button">打散零件</button>` : ""}
      ${!locked ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="dup" type="button">复制</button><button class="fb-btn ai" data-fb="crop_ai" type="button">AI 改</button><button class="fb-btn" data-fb="search_sim" type="button">搜相似</button><button class="fb-btn danger" data-fb="del" type="button">删</button>` : ""}`;
  }
  fb.innerHTML = html;
  fb.classList.add("show");
  const fw = fb.offsetWidth || 230, fh = fb.offsetHeight || 34;
  const rotNode = document.querySelector('#selBoxG circle.rot-handle[data-rotate="1"]');
  const rotR = rotNode ? rotNode.getBoundingClientRect() : null;
  const hudEl = document.getElementById("canvasHudRow");
  const hudBottom = hudEl ? Math.max(54, (hudEl.getBoundingClientRect().bottom - stR.top) + 8) : 54;
  const dockEl = document.getElementById("floatingDock");
  const dockTop = (dockEl && dockEl.offsetHeight > 0) ? ((dockEl.getBoundingClientRect().top - stR.top) - 8) : (stR.height - 64);

  const selTop = nr.top - stR.top;
  const selBottom = nr.bottom - stR.top;
  const envTop = rotR ? Math.min(selTop, rotR.top - stR.top) : selTop;
  const envBottom = rotR ? Math.max(selBottom, rotR.bottom - stR.top) : selBottom;

  let left = Math.max(8, Math.min(stR.width - fw - 8, (nr.left - stR.left) + nr.width / 2 - fw / 2));
  // Generous 20px air above top rotation handle hit ring so the toolbar NEVER crowds or blocks rotation!
  let top = envTop - fh - 20;
  if (top < hudBottom) {
    const below = envBottom + 18;
    if (below + fh <= dockTop) {
      top = below;
    } else {
      const aboveSafe = hudBottom;
      const belowSafe = Math.max(hudBottom, dockTop - fh);
      const hitsRot = (y) => rotR && (y < (rotR.bottom - stR.top + 8)) && (y + fh > (rotR.top - stR.top - 8));
      top = hitsRot(aboveSafe) && !hitsRot(belowSafe) ? belowSafe : aboveSafe;
      if (hitsRot(top) && rotR) {
        const rxL = rotR.left - stR.left, rxR = rotR.right - stR.left;
        if (rxR + 14 + fw <= stR.width - 8) left = rxR + 14;
        else if (rxL - 14 - fw >= 8) left = rxL - 14 - fw;
      }
    }
  }
  fb.style.left = `${left.toFixed(0)}px`;
  fb.style.top = `${top.toFixed(0)}px`;

  fb.querySelectorAll("[data-fb]").forEach((b) => {
    b.onclick = () => {
      const a = b.dataset.fb;
      if (a === "group") groupSelected();
      else if (a === "dist_h") alignDistributeSelected("distribute_h");
      else if (a === "dist_v") alignDistributeSelected("distribute_v");
      else if (a === "lock") toggleLockSelected();
      else if (a === "z_up") nudgeZOrder(APP.selectedIds, "up");
      else if (a === "z_down") nudgeZOrder(APP.selectedIds, "down");
      else if (a === "explode") explodeSelectedBlock(it.id);
      else if (a === "chart") openChartModal(it);
      else if (a === "dup") duplicateSelected(true);
      else if (a === "math") openMathModal(it);
      else if (a === "del") deleteSelected();
      else if (a === "dbl") _openInlineTextEditor(it);
      else if (a === "fs_up" || a === "fs_down") {
        const d = a === "fs_up" ? 1 : -1;
        pushHistory();
        if (it.isAdded) it.fontSize = Math.max(7, Math.min(72, (Number(it.fontSize) || 12.5) + d));
        else getBc(fig.id, it.id).fontDelta = (getBc(fig.id, it.id).fontDelta || 0) + d;
        commitChange();
      }
      else if (a === "halo") { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else getBc(fig.id, it.id).whiteHalo = !getBc(fig.id, it.id).whiteHalo; commitChange(); }
      else if (a === "brush") activateFormatPainter(1);
      else if (a === "swap") {
        APP.sideTab = "swap";
        if (APP.aiDrawerOpen) _toggleAiDrawer(false);
        _renderSidebar();
      }
      else if (a === "crop_ai") openAiInlineBar({ tempRegionId: it?.isAiRegion ? it.id : "" });
      else if (a === "search_sim") searchSimilarForSelection();
      else if (a === "ask_ai") { _toggleAiDrawer(true); document.getElementById("aiPromptInput")?.focus(); }
    };
  });
}

function setHoverHighlight(id) {
  const layer = document.getElementById("ctxHoverLayer");
  if (!layer) return;
  if (!id || !APP.bboxMap[id]) { layer.innerHTML = ""; return; }
  const b = APP.bboxMap[id];
  layer.innerHTML = `<rect x="${(b.x - 3).toFixed(1)}" y="${(b.y - 3).toFixed(1)}" width="${(b.width + 6).toFixed(1)}" height="${(b.height + 6).toFixed(1)}" rx="4" fill="rgba(29,78,216,0.12)" stroke="#1d4ed8" stroke-width="2" stroke-dasharray="5 3"/>`;
}

export function isContextMenuOpen() {
  return Boolean(document.getElementById("ctxMenu")?.classList.contains("open"));
}

export function closeContextMenu() {
  const m = document.getElementById("ctxMenu");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  setHoverHighlight(null);
}

export function openContextMenu(clientX, clientY, svgPt) {
  const fig = getCurFig();
  const menu = document.getElementById("ctxMenu");
  if (!fig || !menu) return;
  const htag = document.getElementById("hoverTag");
  if (htag) htag.style.display = "none";
  document.getElementById("floatBar")?.classList.remove("show");

  const hits = hitTestStackAtPoint(svgPt);
  if (hits.length && !APP.selectedIds.includes(hits[0])) {
    APP.selectedIds = expandWithGroups([hits[0]]);
    renderCanvas();
    _renderSidebar();
    document.getElementById("floatBar")?.classList.remove("show");
  }

  const kindTag = (k) => ({ text: "字", formula: "式", asset3d: "3D", plate: "框", module: "件", microplot: "图", connector: "线", region: "AI" }[k] || "件");
  let html = "";

  // Overlap layer picker whenever 2+ items overlap under the pointer
  if (hits.length >= 2) {
    html += `<div class="ctx-sec-title">重合选层（从上到下 ${hits.length} 层）</div>`;
    hits.slice(0, 8).forEach((hid) => {
      const it = findItem(hid, fig);
      if (!it) return;
      const active = APP.selectedIds.includes(hid);
      const lbl = it.label || it.text || hid;
      html += `<button type="button" class="ctx-item ${active ? "active" : ""}" data-pick-layer="${escAttr(hid)}">
        <span class="ctx-tag">${kindTag(it.kind)}</span>
        <span class="ctx-lbl">${escAttr(lbl)}</span>
        ${isLocked(hid, fig) ? `<span class="ctx-lock" title="已锁定"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg></span>` : ""}
      </button>`;
    });
    html += `<div class="drop-sep"></div>`;
  }

  if (APP.selectedIds.length) {
    const firstId = APP.selectedIds[0];
    const locked = APP.selectedIds.every((id) => isLocked(id, fig));
    const hasGrp = APP.selectedIds.some((id) => findGroupOf(id));
    const explodable = APP.selectedIds.length === 1 && canExplodeBlock(firstId) && !locked;

    html += `<div class="ctx-z-row">
      <button type="button" class="ctx-z-btn" data-act="z_front">置顶</button>
      <button type="button" class="ctx-z-btn" data-act="z_up">上移</button>
      <button type="button" class="ctx-z-btn" data-act="z_down">下移</button>
      <button type="button" class="ctx-z-btn" data-act="z_back">置底</button>
    </div>`;
    if (explodable) {
      html += `<button type="button" class="ctx-item accent" data-act="explode"><span class="ctx-lbl">打散为独立小零件</span></button>`;
    }
    const touchUi = window.innerWidth <= 820;
    if (APP.selectedIds.length >= 2) {
      html += `<button type="button" class="ctx-item" data-act="group"><span class="ctx-lbl">${touchUi ? "成组" : "成组 (Ctrl+G)"}</span></button>`;
    }
    if (hasGrp) {
      html += `<button type="button" class="ctx-item" data-act="ungroup"><span class="ctx-lbl">取消组合</span></button>`;
    }
    html += `<button type="button" class="ctx-item" data-act="brush"><span class="ctx-lbl">格式刷吸取样式</span></button>
      <button type="button" class="ctx-item" data-act="save_asset"><span class="ctx-lbl">存为可复用素材</span></button>
      <button type="button" class="ctx-item" data-act="lock"><span class="ctx-lbl">${locked ? "解锁对象" : "锁定防误改"}</span></button>
      <button type="button" class="ctx-item" data-act="dup"><span class="ctx-lbl">${touchUi ? "复制一份" : "复制 (Ctrl+D)"}</span></button>
      <div class="drop-sep"></div>
      <button type="button" class="ctx-item danger" data-act="del"><span class="ctx-lbl">删除</span></button>`;
  } else {
    html += `<div class="ctx-empty">此处无可选元素</div>`;
  }

  menu.innerHTML = html;
  menu.style.left = `${Math.min(clientX, window.innerWidth - 230)}px`;
  menu.style.top = `${Math.min(clientY, window.innerHeight - 280)}px`;
  menu.classList.add("open");
  menu.setAttribute("aria-hidden", "false");

  // Reposition accurately after layout if near viewport edges
  requestAnimationFrame(() => {
    const r = menu.getBoundingClientRect();
    if (r.right > window.innerWidth - 8) menu.style.left = `${Math.max(8, window.innerWidth - r.width - 8)}px`;
    if (r.bottom > window.innerHeight - 8) menu.style.top = `${Math.max(8, window.innerHeight - r.height - 8)}px`;
  });

  menu.querySelectorAll("[data-pick-layer]").forEach((btn) => {
    btn.onmouseenter = () => setHoverHighlight(btn.dataset.pickLayer);
    btn.onmouseleave = () => setHoverHighlight(null);
    btn.onclick = () => {
      APP.selectedIds = [btn.dataset.pickLayer];
      closeContextMenu();
      renderCanvas();
      _renderSidebar();
    };
  });

  menu.querySelectorAll("[data-act]").forEach((btn) => {
    btn.onclick = () => {
      const act = btn.dataset.act;
      closeContextMenu();
      if (act === "z_front") nudgeZOrder(APP.selectedIds, "front");
      else if (act === "z_up") nudgeZOrder(APP.selectedIds, "up");
      else if (act === "z_down") nudgeZOrder(APP.selectedIds, "down");
      else if (act === "z_back") nudgeZOrder(APP.selectedIds, "back");
      else if (act === "explode") explodeSelectedBlock(APP.selectedIds[0]);
      else if (act === "group") groupSelected();
      else if (act === "ungroup") ungroupSelected();
      else if (act === "brush") activateFormatPainter(1);
      else if (act === "save_asset") openSaveLibraryModal({ figId: fig.id, mode: "asset", range: "selected" });
      else if (act === "lock") toggleLockSelected();
      else if (act === "dup") duplicateSelected(true);
      else if (act === "del") deleteSelected();
    };
  });
}
