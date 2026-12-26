/* Unified Project & Personal Assets UI:
 * 1. Icon Modal "本项目素材" tab (3-pill scope filter: 本图在用 | 本项目全部 | 个人跨项目库)
 * 2. Right-Hand "同型互换" Tier 1 section (Project Assets + Personal Cross-Project Library)
 */

import {
  autoArrangeProjectAssets, deleteProjectAssetById, fetchPersonalAssets, fetchProjectAssets,
  getPersonalAssetsCache, getProjectAssetsCache, insertProjectAssetOntoCanvas,
  promoteAssetToPersonal, uploadFilesToProjectAssets,
} from "/js/asset-pool-store.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { APP, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const FALLBACK_THUMB = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'%3E%3Crect x='3' y='3' width='42' height='42' rx='7' fill='%23eef2f7' stroke='%23cbd5e1'/%3E%3Cpath d='M13 30l8-8 5 5 8-9' fill='none' stroke='%23475569' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='18' cy='17' r='3' fill='%23264873'/%3E%3C/svg%3E";

let _projFilter = "all"; // "in_use" | "all" | "personal"

export function setProjectAssetsFilter(filter = "all") {
  if (["in_use", "all", "personal"].includes(filter)) _projFilter = filter;
}

export function triggerProjectAssetUploadPicker({ scope = "project", onDone = () => {} } = {}) {
  const inp = document.createElement("input");
  inp.type = "file";
  inp.multiple = true;
  inp.accept = ".svg,.png,.jpg,.jpeg,.webp,.gif,image/svg+xml,image/png,image/jpeg,image/webp";
  inp.onchange = async () => {
    const files = inp.files;
    if (!files || !files.length) return;
    const saved = await uploadFilesToProjectAssets(files, { origin: "upload", scope });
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
  const [projList, persList] = await Promise.all([
    fetchProjectAssets(false),
    fetchPersonalAssets(_projFilter === "personal"),
  ]);
  if (!isStillActive()) return;
  const fig = getCurFig();
  const inUse = _collectCurrentCanvasAssets(fig);
  const q = String(query || "").trim().toLowerCase();

  tabsHost.innerHTML = `
    <button type="button" class="ic-tab ${_projFilter === "in_use" ? "active" : ""}" data-pfilter="in_use">本图在用 (${inUse.length})</button>
    <button type="button" class="ic-tab ${_projFilter === "all" ? "active" : ""}" data-pfilter="all">本项目全部 (${projList.length})</button>
    <button type="button" class="ic-tab ${_projFilter === "personal" ? "active" : ""}" data-pfilter="personal">个人跨项目库 (${persList.length})</button>
    <button type="button" class="ic-tab pa-action-tab" id="btnProjUploadLocal">+ 导入图片 / SVG</button>`;

  const rerender = () => renderProjectAssetsModalTab({ tabsHost, gridHost, query, onInserted, swapTargetId, isStillActive });
  tabsHost.querySelectorAll("[data-pfilter]").forEach((b) => {
    b.onclick = () => {
      _projFilter = b.dataset.pfilter;
      rerender();
    };
  });
  document.getElementById("btnProjUploadLocal")?.addEventListener("click", () => {
    const targetScope = _projFilter === "personal" ? "personal" : "project";
    triggerProjectAssetUploadPicker({
      scope: targetScope,
      onDone: () => {
        _projFilter = targetScope === "personal" ? "personal" : "all";
        rerender();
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

  const isPersonal = _projFilter === "personal";
  const srcList = isPersonal ? persList : projList;
  const filtered = srcList.filter((a) => !q || `${a.name || ""} ${a.originLabel || ""} ${a.source || ""} ${a.reason || ""}`.toLowerCase().includes(q));
  gridHost.innerHTML = filtered.length
    ? filtered.map((a) => `
      <div class="ic-tile-wrap pa-card-wrap">
        <button type="button" class="ic-tile bio-tile" data-pick-pa-lib="${escAttr(a.id)}">
          <div class="bio-stage"><img src="${escAttr(a.previewUrl || FALLBACK_THUMB)}" alt="${escAttr(a.name)}" loading="lazy" data-pa-fb="1"/></div>
          <span>${escAttr(String(a.name || "").slice(0, 22))}</span>
          <span class="bio-meta">${escAttr(isPersonal ? "个人跨项目库" : (a.originLabel || "项目素材"))}</span>
        </button>
        <div class="pa-card-acts">
          ${isPersonal ? "" : `<button type="button" class="pa-card-btn" data-promote-pa="${escAttr(a.id)}">存到个人库</button>`}
          <button type="button" class="pa-card-btn is-danger" data-del-pa-lib="${escAttr(a.id)}">移出</button>
        </div>
      </div>`).join("")
    : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">${isPersonal
      ? "个人跨项目库暂无素材。在“本项目全部”中点卡片下方“存到个人库”，或在画布右键“存为可复用素材”即可跨项目永久复用。"
      : "本项目暂无共享素材。点击上方“+ 导入图片 / SVG”，或在画布直接 Ctrl+V 粘贴/拖入图片，即可在本项目所有画布共享。"}</div>`;

  gridHost.querySelectorAll("img[data-pa-fb]").forEach((img) => { img.onerror = () => { if (img.src !== FALLBACK_THUMB) img.src = FALLBACK_THUMB; }; });
  gridHost.querySelectorAll("[data-pick-pa-lib]").forEach((b) => {
    b.onclick = async () => {
      const hit = filtered.find((x) => x.id === b.dataset.pickPaLib);
      if (hit) await insertProjectAssetOntoCanvas(hit, { swapTargetId, onDone: onInserted });
    };
  });
  gridHost.querySelectorAll("[data-promote-pa]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const hit = filtered.find((x) => x.id === b.dataset.promotePa);
      if (hit && await promoteAssetToPersonal(hit)) rerender();
    };
  });
  gridHost.querySelectorAll("[data-del-pa-lib]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const ok = await deleteProjectAssetById(b.dataset.delPaLib, isPersonal ? "personal" : "project");
      if (ok) rerender();
    };
  });
}

/** Right-hand "同型互换" Tier 1: Project Assets followed immediately by Personal Cross-Project Library. */
export function renderProjectSwapTierHtml(fig, { isSwapMode = false } = {}) {
  const projAssets = getProjectAssetsCache();
  const projNames = new Set(projAssets.map((a) => String(a.name || "").trim().toLowerCase()).filter(Boolean));
  const persAssets = getPersonalAssetsCache().filter((a) => !projNames.has(String(a.name || "").trim().toLowerCase()));
  const actHint = isSwapMode ? "点选替换" : "跨画布共享";
  const totalCnt = projAssets.length + persAssets.length;
  return `
    <div class="sec">
      <div class="sec-hd">
        <span>${isSwapMode ? "① 本项目与个人库" : "本项目素材"}</span>
        <span class="sec-sub">${totalCnt} 项 · ${actHint}</span>
      </div>
      ${projAssets.length ? `
        <div class="swap-grid">
          ${projAssets.slice(0, 10).map((a, idx) => `
            <div class="swap-card-wrap">
              <button type="button" class="swap-card" data-proj-swap="${idx}">
                <div class="swap-thumb"><img src="${escAttr(a.previewUrl || FALLBACK_THUMB)}" alt="${escAttr(a.name)}" loading="lazy" data-pa-fb="1"/></div>
                <div class="swap-lbl">${escAttr(a.name)}</div>
              </button>
              <button type="button" class="swap-card-x" data-proj-rm="${escAttr(a.id)}" aria-label="移出项目素材 ${escAttr(a.name)}">×</button>
            </div>`).join("")}
        </div>` : ""}
      ${persAssets.length ? `
        <div class="sec-hd" style="margin-top:4px;">
          <span class="sec-sub">个人跨项目库</span>
          <span class="sec-sub">${persAssets.length} 项</span>
        </div>
        <div class="swap-grid">
          ${persAssets.slice(0, 6).map((a, idx) => `
            <div class="swap-card-wrap">
              <button type="button" class="swap-card" data-pers-swap="${idx}">
                <div class="swap-thumb"><img src="${escAttr(a.previewUrl || FALLBACK_THUMB)}" alt="${escAttr(a.name)}" loading="lazy" data-pa-fb="1"/></div>
                <div class="swap-lbl">${escAttr(a.name)}</div>
              </button>
              <button type="button" class="swap-card-x" data-pers-rm="${escAttr(a.id)}" aria-label="移出个人素材 ${escAttr(a.name)}">×</button>
            </div>`).join("")}
        </div>` : ""}
      ${totalCnt ? (isSwapMode ? `
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入新图替换</button>
            <button type="button" class="btn-sm" id="btnSwapOpenProjLib" style="flex:1;min-width:0;padding:0 6px;">全部素材库</button>
          </div>` : `
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm active" id="btnSwapAutoArrange" style="flex:1;min-width:0;padding:0 6px;">一键智能摆位</button>
            <button type="button" class="btn-sm" id="btnSwapRelayoutAll" style="min-width:0;padding:0 8px;">全图重排</button>
          </div>
          <div class="row" style="gap:6px;">
            <button type="button" class="btn-sm ai" id="btnSwapAiArrange" style="flex:1;min-width:0;padding:0 6px;">让 AI 摆位连线</button>
            <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入图/SVG</button>
          </div>`) : `
        <div class="sec-sub">在画布直接 Ctrl+V 粘贴 / 拖入图片，或在“AI 共绘”点“同意 / 收入项目”，素材都会自动沉淀于此并在本项目多张画布共享。</div>
        <div class="row" style="gap:6px;">
          <button type="button" class="btn-sm" id="btnSwapUploadProject" style="flex:1;min-width:0;padding:0 6px;">+ 导入图/SVG</button>
          <button type="button" class="btn-sm" id="btnSwapOpenProjLib" style="flex:1;min-width:0;padding:0 6px;">打开素材库</button>
        </div>`}
    </div>`;
}

export function bindProjectSwapTier(body, fig, { swapTargetId = "", onRefresh = () => {}, onAskAiArrange = () => {}, onOpenProjLib = () => {} } = {}) {
  const projAssets = getProjectAssetsCache();
  const projNames = new Set(projAssets.map((a) => String(a.name || "").trim().toLowerCase()).filter(Boolean));
  const persAssets = getPersonalAssetsCache().filter((a) => !projNames.has(String(a.name || "").trim().toLowerCase()));
  body.querySelectorAll("img[data-pa-fb]").forEach((img) => {
    img.onerror = () => { if (img.src !== FALLBACK_THUMB) img.src = FALLBACK_THUMB; };
  });
  body.querySelectorAll("[data-proj-swap]").forEach((btn) => {
    btn.onclick = () => insertProjectAssetOntoCanvas(projAssets[Number(btn.dataset.projSwap)], { swapTargetId });
  });
  body.querySelectorAll("[data-pers-swap]").forEach((btn) => {
    btn.onclick = () => insertProjectAssetOntoCanvas(persAssets[Number(btn.dataset.persSwap)], { swapTargetId });
  });
  body.querySelectorAll("[data-proj-rm]").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      if (await deleteProjectAssetById(btn.dataset.projRm, "project")) onRefresh();
    };
  });
  body.querySelectorAll("[data-pers-rm]").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      if (await deleteProjectAssetById(btn.dataset.persRm, "personal")) onRefresh();
    };
  });
  document.getElementById("btnSwapAutoArrange")?.addEventListener("click", async () => {
    if (!projAssets.length) return;
    await autoArrangeProjectAssets(projAssets.slice(0, 6), { relayoutAll: false, addFlowArrows: true });
  });
  document.getElementById("btnSwapRelayoutAll")?.addEventListener("click", async () => {
    if (!projAssets.length) return;
    await autoArrangeProjectAssets(projAssets.slice(0, 6), { relayoutAll: true, addFlowArrows: false });
  });
  document.getElementById("btnSwapAiArrange")?.addEventListener("click", async () => {
    if (!projAssets.length) return;
    const names = projAssets.slice(0, 8).map((p) => p.name).join("、");
    await autoArrangeProjectAssets(projAssets.slice(0, 6), { relayoutAll: false, addFlowArrows: false });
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
