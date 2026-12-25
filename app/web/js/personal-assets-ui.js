/* Unified Project Assets UI:
 * 1. Icon Modal "本项目素材" tab (only 2 lightweight filters: 本图在用 | 本项目全部)
 * 2. Right-Hand "同型互换" Tier 1 section (Project Assets shared across ALL figures + Canvas-aware Auto-Arrange)
 */

import {
  autoArrangeProjectAssets, deleteProjectAssetById, fetchProjectAssets,
  getProjectAssetsCache, insertProjectAssetOntoCanvas, uploadFilesToProjectAssets,
} from "/js/asset-pool-store.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { APP, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const FALLBACK_THUMB = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'%3E%3Crect x='3' y='3' width='42' height='42' rx='7' fill='%23eef2f7' stroke='%23cbd5e1'/%3E%3Cpath d='M13 30l8-8 5 5 8-9' fill='none' stroke='%23475569' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='18' cy='17' r='3' fill='%23264873'/%3E%3C/svg%3E";

let _projFilter = "all"; // "all" (本项目全部) | "in_use" (本图在用)

export function triggerProjectAssetUploadPicker({ onDone = () => {} } = {}) {
  const inp = document.createElement("input");
  inp.type = "file";
  inp.multiple = true;
  inp.accept = ".svg,.png,.jpg,.jpeg,.webp,.gif,image/svg+xml,image/png,image/jpeg,image/webp";
  inp.onchange = async () => {
    const files = inp.files;
    if (!files || !files.length) return;
    const saved = await uploadFilesToProjectAssets(files, { origin: "upload" });
    onDone(saved);
  };
  inp.click();
}

function _collectCurrentCanvasAssets(fig) {
  if (!fig) return [];
  const sc = getScene(fig.id);
  const out = [];
  const seen = new Set();
  for (const it of (sc?.addedItems || [])) {
    if (!it || it.hidden) continue;
    if (!["raw_svg", "image", "formula", "chart"].includes(it.addType) && !(it.addType === "shape" && String(it.shapeType || "").startsWith("lu_"))) {
      continue;
    }
    const key = it.projectAssetId || it.bioId || (it.addType === "shape" ? it.shapeType : "") || it.dataUri?.slice(0, 48) || it.id;
    if (seen.has(key)) continue;
    seen.add(key);
    let previewUrl = "";
    if (it.addType === "image" && it.dataUri) previewUrl = it.dataUri;
    else if (it.projectAssetId) previewUrl = `/api/assets/project/file?id=${encodeURIComponent(it.projectAssetId)}`;
    else if (String(it.bioId || "").startsWith("biofull:")) previewUrl = `/api/bioicons/preview?id=${encodeURIComponent(it.bioId)}`;
    else if (it.bioId) previewUrl = `/api/assets/preview?specimenId=${encodeURIComponent(it.bioId)}`;
    out.push({
      key,
      label: String(it.label || it.text || it.bioId || "画布元素").slice(0, 24),
      addType: it.addType,
      previewUrl,
      item: it,
    });
  }
  return out;
}

export async function renderProjectAssetsModalTab({
  tabsHost, gridHost, query, onInserted, swapTargetId, isStillActive = () => true,
}) {
  const list = await fetchProjectAssets(false);
  if (!isStillActive()) return;
  const fig = getCurFig();
  const inUse = _collectCurrentCanvasAssets(fig);
  const q = String(query || "").trim().toLowerCase();

  tabsHost.innerHTML = `
    <button type="button" class="ic-tab ${_projFilter === "all" ? "active" : ""}" data-pfilter="all">本项目全部 (${list.length})</button>
    <button type="button" class="ic-tab ${_projFilter === "in_use" ? "active" : ""}" data-pfilter="in_use">本图在用 (${inUse.length})</button>
    <button type="button" class="ic-tab pa-action-tab" id="btnProjUploadLocal">+ 导入图片 / SVG</button>`;

  tabsHost.querySelectorAll("[data-pfilter]").forEach((b) => {
    b.onclick = () => {
      _projFilter = b.dataset.pfilter;
      renderProjectAssetsModalTab({ tabsHost, gridHost, query, onInserted, swapTargetId, isStillActive });
    };
  });
  document.getElementById("btnProjUploadLocal")?.addEventListener("click", () => {
    triggerProjectAssetUploadPicker({
      onDone: () => {
        _projFilter = "all";
        renderProjectAssetsModalTab({ tabsHost, gridHost, query, onInserted, swapTargetId, isStillActive });
      },
    });
  });

  if (_projFilter === "in_use") {
    const filteredUse = inUse.filter((u) => !q || u.label.toLowerCase().includes(q));
    gridHost.innerHTML = filteredUse.length
      ? filteredUse.map((u, idx) => `
        <div class="ic-tile-wrap">
          <button type="button" class="ic-tile bio-tile" data-pick-inuse="${idx}">
            <div class="bio-stage">${u.previewUrl ? `<img src="${escAttr(u.previewUrl)}" alt="${escAttr(u.label)}" loading="lazy" data-pa-fb="1"/>` : `<span class="bio-meta">${escAttr(u.addType)}</span>`}</div>
            <span>${escAttr(u.label)}</span>
            <span class="bio-meta">本图复用</span>
          </button>
        </div>`).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">当前画布暂无已放入的图标或图片素材。</div>`;
    gridHost.querySelectorAll("img[data-pa-fb]").forEach((img) => { img.onerror = () => { if (img.src !== FALLBACK_THUMB) img.src = FALLBACK_THUMB; }; });
    gridHost.querySelectorAll("[data-pick-inuse]").forEach((b) => {
      b.onclick = () => {
        const u = filteredUse[Number(b.dataset.pickInuse)];
        const curF = getCurFig();
        if (!u || !curF) return;
        const cp = JSON.parse(JSON.stringify(u.item));
        const slot = findOpenCanvasSlot(cp.w || 96, cp.h || 84, curF);
        cp.id = `add_reuse_${Date.now().toString(36).slice(-5)}`;
        cp.x = slot.x; cp.y = slot.y;
        if (cp.origX != null) { cp.origX = slot.x; cp.origY = slot.y; }
        pushHistory();
        getScene(curF.id).addedItems.push(cp);
        APP.selectedIds = [cp.id];
        onInserted();
        commitChange();
        showToast(`已复用“${u.label}”`);
      };
    });
    return;
  }

  const filtered = list.filter((a) => !q || `${a.name || ""} ${a.originLabel || ""} ${a.source || ""} ${a.reason || ""}`.toLowerCase().includes(q));
  gridHost.innerHTML = filtered.length
    ? filtered.map((a) => `
      <div class="ic-tile-wrap">
        <button type="button" class="ic-tile bio-tile" data-pick-pa-lib="${escAttr(a.id)}">
          <div class="bio-stage"><img src="${escAttr(a.previewUrl || FALLBACK_THUMB)}" alt="${escAttr(a.name)}" loading="lazy" data-pa-fb="1"/></div>
          <span>${escAttr(String(a.name || "").slice(0, 22))}</span>
          <span class="bio-meta">${escAttr(a.originLabel || "项目素材")}</span>
        </button>
        <button type="button" class="ol-save-btn pa-del-mini" data-del-pa-lib="${escAttr(a.id)}" aria-label="移除 ${escAttr(a.name)}">删</button>
      </div>`).join("")
    : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">本项目暂无共享素材。在画布直接 Ctrl+V 粘贴/拖入图片，或在“AI 共绘”里点“收入项目 / 同意”，素材会自动沉淀到这里并在本项目所有画布共享。</div>`;

  gridHost.querySelectorAll("img[data-pa-fb]").forEach((img) => { img.onerror = () => { if (img.src !== FALLBACK_THUMB) img.src = FALLBACK_THUMB; }; });
  gridHost.querySelectorAll("[data-pick-pa-lib]").forEach((b) => {
    b.onclick = async () => {
      const hit = filtered.find((x) => x.id === b.dataset.pickPaLib);
      if (hit) await insertProjectAssetOntoCanvas(hit, { swapTargetId, onDone: onInserted });
    };
  });
  gridHost.querySelectorAll("[data-del-pa-lib]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const ok = await deleteProjectAssetById(b.dataset.delPaLib);
      if (ok) renderProjectAssetsModalTab({ tabsHost, gridHost, query, onInserted, swapTargetId, isStillActive });
    };
  });
}

/** Right-hand "同型互换" Tier 1: Unified Project Assets (shared across all figures in current project). */
export function renderProjectSwapTierHtml(fig, { isSwapMode = false } = {}) {
  const assets = getProjectAssetsCache();
  const actHint = isSwapMode ? "点选替换" : "跨画布共享";
  return `
    <div class="sec">
      <div class="sec-hd">
        <span>${isSwapMode ? "① 本项目素材" : "本项目素材"}</span>
        <span class="sec-sub">${assets.length} 项 · ${actHint}</span>
      </div>
      ${assets.length ? `
        <div class="swap-grid">
          ${assets.slice(0, 12).map((a, idx) => `
            <div class="swap-card-wrap">
              <button type="button" class="swap-card" data-proj-swap="${idx}">
                <div class="swap-thumb"><img src="${escAttr(a.previewUrl || FALLBACK_THUMB)}" alt="${escAttr(a.name)}" loading="lazy" data-pa-fb="1"/></div>
                <div class="swap-lbl">${escAttr(a.name)}</div>
              </button>
              <button type="button" class="swap-card-x" data-proj-rm="${escAttr(a.id)}" aria-label="移出项目素材 ${escAttr(a.name)}">×</button>
            </div>`).join("")}
        </div>
        ${!isSwapMode ? `
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm active" id="btnSwapAutoArrange" style="flex:1;min-width:0;padding:0 6px;">一键智能摆位</button>
            <button type="button" class="btn-sm" id="btnSwapRelayoutAll" style="min-width:0;padding:0 8px;">全图重排</button>
          </div>
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm ai" id="btnSwapAiArrange" style="flex:1;min-width:0;padding:0 6px;">让 AI 摆位连线</button>
            <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入图/SVG</button>
          </div>` : `
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入新图替换</button>
            <button type="button" class="btn-sm" id="btnSwapOpenProjLib" style="flex:1;min-width:0;padding:0 6px;">全部本项目素材</button>
          </div>`}
      ` : `
        <div class="sec-sub">在画布直接 Ctrl+V 粘贴 / 拖入图片，或在“AI 共绘”点“同意 / 收入项目”，素材都会自动沉淀于此并在本项目多张画布共享。</div>
        <div class="row" style="gap:6px;">
          <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入图/SVG</button>
          <button type="button" class="btn-sm" id="btnSwapOpenProjLib" style="flex:1;min-width:0;padding:0 6px;">打开素材库</button>
        </div>`}
    </div>`;
}

export function bindProjectSwapTier(body, fig, { swapTargetId = "", onRefresh = () => {}, onAskAiArrange = () => {}, onOpenProjLib = () => {} } = {}) {
  const assets = getProjectAssetsCache();
  body.querySelectorAll("img[data-pa-fb]").forEach((img) => {
    img.onerror = () => { if (img.src !== FALLBACK_THUMB) img.src = FALLBACK_THUMB; };
  });
  body.querySelectorAll("[data-proj-swap]").forEach((btn) => {
    btn.onclick = () => insertProjectAssetOntoCanvas(assets[Number(btn.dataset.projSwap)], { swapTargetId });
  });
  body.querySelectorAll("[data-proj-rm]").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      const ok = await deleteProjectAssetById(btn.dataset.projRm);
      if (ok) onRefresh();
    };
  });
  document.getElementById("btnSwapAutoArrange")?.addEventListener("click", async () => {
    if (!assets.length) return;
    await autoArrangeProjectAssets(assets.slice(0, 6), { relayoutAll: false, addFlowArrows: true });
  });
  document.getElementById("btnSwapRelayoutAll")?.addEventListener("click", async () => {
    if (!assets.length) return;
    await autoArrangeProjectAssets(assets.slice(0, 6), { relayoutAll: true, addFlowArrows: false });
  });
  document.getElementById("btnSwapAiArrange")?.addEventListener("click", async () => {
    if (!assets.length) return;
    const names = assets.slice(0, 8).map((p) => p.name).join("、");
    await autoArrangeProjectAssets(assets.slice(0, 6), { relayoutAll: false, addFlowArrows: false });
    onAskAiArrange(`已将本项目素材（${names}）放入画布空白区，请帮我按学术期刊规范微调布局、补全标题标注与流向连线并完成自检。`);
  });
  document.getElementById("btnSwapUploadProject")?.addEventListener("click", () => {
    triggerProjectAssetUploadPicker({
      onDone: async (saved) => {
        onRefresh();
        if (swapTargetId && saved?.[0]) {
          await insertProjectAssetOntoCanvas(saved[0], { swapTargetId });
        }
      },
    });
  });
  document.getElementById("btnSwapOpenProjLib")?.addEventListener("click", onOpenProjLib);
}
