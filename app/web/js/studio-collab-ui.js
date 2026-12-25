/* Co-Working Ergonomics Hub:
   1. Wide-Screen (>=1280px) Simultaneous Upper Property & Lock Split Dock inside AI Panel
   2. Real Zoom/Pan-Calibrated Canvas Rulers (px & journal-column mm)
   3. Live Venue-Column Physical Print Font-Size (< 5.2 pt) HUD Detector
   4. Explicit Save-Back to Original Project SVG (with automatic .bak backup) */

import {
  APP, apiPost, commitChange, escAttr, findItem, flushSyncScene,
  getBc, getCurFig, getScene, humanError, isLocked, pushHistory, showToast,
} from "/js/state.js";
import { nudgeZOrder, toggleLockSelected } from "/js/wps-commands.js";

const VENUE_MM = { nature_1col: 89, nsfc_a4: 154, nature_2col: 183 };
const VENUE_LABEL = { nature_1col: "单栏 89mm", nsfc_a4: "通栏 154mm", nature_2col: "双栏 183mm" };
const QUICK_DOTS = ["#1c2026", "#24496e", "#2d7268", "#b85d3b", "#b87a38", "#646e7a"];

let _splitPropsEnabled = true;
let _smallTextIds = [];
let _cb = { switchRightTab: () => {}, serializeCleanSvg: () => "" };

export function registerCollabUiCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

export function initCollabUi() {
  document.getElementById("chkSetRulers")?.addEventListener("change", () => requestAnimationFrame(renderLiveRulers));
  const toggleBtn = document.getElementById("btnAiToggleSplitProps");
  if (toggleBtn) {
    toggleBtn.onclick = () => {
      _splitPropsEnabled = !_splitPropsEnabled;
      toggleBtn.classList.toggle("active", _splitPropsEnabled);
      toggleBtn.setAttribute("aria-pressed", String(_splitPropsEnabled));
      renderAiSplitPropertyDock();
    };
  }
  document.querySelectorAll("[data-ai-nav]").forEach((b) => {
    b.onclick = () => {
      const target = b.dataset.aiNav;
      if (target === "props" || target === "swap") _cb.switchRightTab(target);
    };
  });
  document.querySelectorAll("#exportVenueSeg [data-venue]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      APP.venueSpec = b.dataset.venue || "nsfc_a4";
      document.querySelectorAll("#exportVenueSeg [data-venue]").forEach((x) => x.classList.toggle("active", x === b));
      updateVenueFontWarning();
      renderLiveRulers();
      showToast(`已按 ${VENUE_LABEL[APP.venueSpec]} 换算印刷字号与标尺`);
    };
  });
  const warnBtn = document.getElementById("btnFontPtWarn");
  if (warnBtn) {
    warnBtn.onclick = () => {
      if (!_smallTextIds.length) return;
      APP.selectedIds = [..._smallTextIds];
      commitChange();
      showToast(`已选中 ${_smallTextIds.length} 处印刷小于 5.2pt 的文字，可点 A+ 放大`);
    };
  }
}

export async function doSaveBackOriginalSvg() {
  await flushSyncScene(false);
  const svg = _cb.serializeCleanSvg();
  if (!svg) return;
  showToast("正在写回原项目 SVG 并生成备份...", { sticky: true });
  const r = await apiPost("/api/figures/save-back", { figId: APP.figId, svg });
  if (!r.ok) {
    showToast(humanError(r, "写回原项目 SVG 失败"));
    return;
  }
  const fname = String(r.svgPath || "").split(/[\\/]/).pop() || "原图.svg";
  showToast(r.backupPath ? `已更新 ${fname}（原稿已自动备份）` : `已写入项目目录 ${fname}`);
}

export function updateVenueFontWarning() {
  const btn = document.getElementById("btnFontPtWarn");
  const sep = document.getElementById("fontWarnHudSep");
  const fig = getCurFig();
  const svg = document.getElementById("mainSvg");
  if (!btn || !fig || !svg || APP.compareOrig) {
    btn?.classList.add("is-hidden");
    sep?.classList.add("is-hidden");
    return;
  }
  const vw = Math.max(320, Number(fig.width) || 900);
  const printMm = VENUE_MM[APP.venueSpec || "nsfc_a4"] || 154;
  const ptPerSvgPx = ((printMm / 25.4) * 72.0) / vw;
  let minPt = Infinity;
  const hits = [];
  svg.querySelectorAll("#contentLayer g.svg-atom").forEach((g) => {
    if (g.getAttribute("data-hidden") === "1") return;
    const bid = g.getAttribute("data-bid") || "";
    const tNodes = g.querySelectorAll("text");
    if (!tNodes.length) return;
    tNodes.forEach((t) => {
      const txt = (t.textContent || "").trim();
      if (!txt) return;
      const fs = parseFloat(t.getAttribute("font-size") || getComputedStyle(t).fontSize || "12") || 12;
      const pt = fs * ptPerSvgPx;
      if (pt < 5.2) {
        if (pt < minPt) minPt = pt;
        if (bid && !hits.includes(bid)) hits.push(bid);
      }
    });
  });
  _smallTextIds = hits;
  if (hits.length > 0 && Number.isFinite(minPt)) {
    const vLbl = VENUE_LABEL[APP.venueSpec || "nsfc_a4"] || "通栏";
    btn.textContent = `最小 ${minPt.toFixed(1)}pt (${hits.length})`;
    btn.dataset.tip = `${vLbl}下有 ${hits.length} 处印刷字号小于 5.2pt，点击全选`;
    btn.classList.remove("is-hidden");
    btn.classList.add("has-warn");
    sep?.classList.remove("is-hidden");
  } else {
    btn.dataset.tip = "";
    btn.classList.add("is-hidden");
    btn.classList.remove("has-warn");
    sep?.classList.add("is-hidden");
  }
}

export function renderLiveRulers() {
  const stage = document.getElementById("canvasStage");
  if (!stage || stage.classList.contains("no-rulers")) return;
  const rh = stage.querySelector(".ruler-h");
  const rv = stage.querySelector(".ruler-v");
  const svg = document.getElementById("mainSvg");
  const fig = getCurFig();
  if (!rh || !rv || !svg || !fig) return;

  const stR = stage.getBoundingClientRect();
  const svR = svg.getBoundingClientRect();
  const vw = Math.max(100, Number(fig.width) || 900);
  const vh = Math.max(100, Number(fig.height) || 540);
  const pxPerUnitX = svR.width / vw;
  const pxPerUnitY = svR.height / vh;
  if (pxPerUnitX < 0.05 || pxPerUnitY < 0.05) return;

  const step = pxPerUnitX >= 1.4 ? 50 : (pxPerUnitX >= 0.7 ? 100 : 200);
  const minor = step / 5;
  const ox = svR.left - stR.left;
  const oy = svR.top - stR.top - 16;

  let hSvg = `<svg width="100%" height="16" xmlns="http://www.w3.org/2000/svg" style="display:block;font-size:9px;fill:var(--ink-3);font-family:var(--font-mono);">`;
  for (let u = -200; u <= vw + 200; u += minor) {
    const sx = ox + u * pxPerUnitX;
    if (sx < 16 || sx > stR.width) continue;
    const isMaj = Math.abs(u % step) < 0.01;
    hSvg += `<line x1="${sx.toFixed(1)}" y1="${isMaj ? 3 : 10}" x2="${sx.toFixed(1)}" y2="16" stroke="var(--line-strong)" stroke-width="1"/>`;
    if (isMaj) hSvg += `<text x="${(sx + 3).toFixed(1)}" y="10">${Math.round(u)}</text>`;
  }
  hSvg += `</svg>`;
  rh.innerHTML = hSvg;

  let vSvg = `<svg width="16" height="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;font-size:8.5px;fill:var(--ink-3);font-family:var(--font-mono);">`;
  for (let u = -200; u <= vh + 200; u += minor) {
    const sy = oy + u * pxPerUnitY;
    if (sy < 0 || sy > stR.height - 16) continue;
    const isMaj = Math.abs(u % step) < 0.01;
    vSvg += `<line x1="${isMaj ? 3 : 10}" y1="${sy.toFixed(1)}" x2="16" y2="${sy.toFixed(1)}" stroke="var(--line-strong)" stroke-width="1"/>`;
    if (isMaj) vSvg += `<text x="2" y="${(sy + 9).toFixed(1)}">${Math.round(u)}</text>`;
  }
  vSvg += `</svg>`;
  rv.innerHTML = vSvg;
}

export function renderAiSplitPropertyDock() {
  const host = document.getElementById("aiSplitInspectorDock");
  const dr = document.getElementById("aiDrawer");
  if (!host || !dr) return;
  const show = APP.aiDrawerOpen && _splitPropsEnabled && !dr.classList.contains("is-wide") && window.innerWidth >= 1200;
  host.classList.toggle("is-hidden", !show);
  if (!show) return;

  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) {
    host.innerHTML = `<div class="ai-sp-head"><span>点选画布元素后，可在此直接上锁防 AI 误改、改字号或换色</span></div>`;
    return;
  }
  const first = findItem(APP.selectedIds[0], fig);
  if (!first) { host.classList.add("is-hidden"); return; }
  const locked = APP.selectedIds.every((id) => isLocked(id, fig));
  const title = APP.selectedIds.length > 1 ? `已选 ${APP.selectedIds.length} 项元素` : (first.label || first.text || "选中元素").slice(0, 18);
  const canFont = APP.selectedIds.some((id) => {
    const it = findItem(id, fig);
    return it && (it.kind === "text" || it.addType === "shape");
  });

  host.innerHTML = `
    <div class="ai-sp-head">
      <strong>${escAttr(title)}</strong>
      <div class="ai-sp-row">
        <button type="button" class="btn-sm btn-xs ${locked ? "ai" : ""}" data-aisp="lock">${locked ? "已锁防AI改" : "锁定防AI改"}</button>
        <button type="button" class="btn-sm btn-xs" data-aisp="swap">同型互换</button>
        <button type="button" class="btn-sm btn-xs" data-aisp="props">完整属性</button>
      </div>
    </div>
    ${locked ? "" : `<div class="ai-sp-row">
      ${canFont ? `<button type="button" class="btn-sm btn-xs" data-aisp="fs_down">A−</button><button type="button" class="btn-sm btn-xs" data-aisp="fs_up">A+</button><button type="button" class="btn-sm btn-xs" data-aisp="bold">加粗</button>` : ""}
      <button type="button" class="btn-sm btn-xs" data-aisp="z_front">置顶</button>
      <button type="button" class="btn-sm btn-xs" data-aisp="z_back">置底</button>
      ${QUICK_DOTS.map((hx) => `<button type="button" class="cchip-sw" data-aisp-col="${hx}" aria-label="快速设色 ${hx}" style="width:16px;height:16px;border-radius:99px;background:${hx};border:1px solid var(--line-strong);"></button>`).join("")}
    </div>`}`;

  host.querySelectorAll("[data-aisp]").forEach((b) => {
    b.onclick = () => {
      const act = b.dataset.aisp;
      if (act === "lock") toggleLockSelected();
      else if (act === "swap") _cb.switchRightTab("swap");
      else if (act === "props") _cb.switchRightTab("props");
      else if (act === "z_front") nudgeZOrder(APP.selectedIds, "front");
      else if (act === "z_back") nudgeZOrder(APP.selectedIds, "back");
      else if (act === "fs_up" || act === "fs_down") {
        const d = act === "fs_up" ? 1 : -1;
        pushHistory();
        for (const id of APP.selectedIds) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (!it) continue;
          if (it.isAdded) it.fontSize = Math.max(7, Math.min(72, (Number(it.fontSize) || 12.5) + d));
          else getBc(fig.id, id).fontDelta = (getBc(fig.id, id).fontDelta || 0) + d;
        }
        commitChange();
      } else if (act === "bold") {
        pushHistory();
        for (const id of APP.selectedIds) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (!it) continue;
          if (it.isAdded) it.bold = !it.bold;
          else { const bc = getBc(fig.id, id); bc.boldToggle = !bc.boldToggle; }
        }
        commitChange();
      }
    };
  });
  host.querySelectorAll("[data-aisp-col]").forEach((b) => {
    b.onclick = () => {
      const hx = b.dataset.aispCol;
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig);
        if (!it) continue;
        if (it.isAdded) {
          if (it.kind === "text" || it.addType === "connector") it.colorHex = hx;
          else { it.fillHex = hx; it.strokeHex = hx; it.colorHex = hx; }
        } else getBc(fig.id, id).colorHex = hx;
      }
      commitChange();
    };
  });
}
