/* Unified "Save with Options" Modal:
 * - Dual target: 存为整图模板 (/api/templates) OR 存为可复用素材/组件 (/api/assets/project with project|personal scope)
 * - Crisp, centered Blob SVG preview with automatic /api/... image inlining & tight content framing
 */

import { saveComponentToAssetLibrary } from "/js/asset-pool-store.js";
import { APP, apiPost, getCurFig, getScene, humanError, isLatestSeq, nextSeq, showToast } from "/js/state.js";
import { buildAddedItemMarkup, decorateAttachedItem } from "/js/svg-item-render.js";
import { LAYOUT_CATS, USAGE_CATS } from "/js/template-taxonomy.js";
import { buildTemplateSvgString, invalidateTemplateThumb } from "/js/template-thumbs.js";
import { inlineSvgImagesAsync } from "/js/thumb-renderer.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

const NS = "http://www.w3.org/2000/svg";
const TPL_USAGE_OPTS = USAGE_CATS.filter((u) => u.id !== "all" && u.id !== "custom").map((u) => ({ value: u.id, label: u.name }));
const TPL_LAYOUT_OPTS = LAYOUT_CATS.filter((l) => l.id !== "all").map((l) => ({ value: l.id, label: l.name }));

let _state = {
  figId: "",
  mode: "template", // "template" | "asset"
  range: "whole",   // "selected" | "whole"
  scope: "project", // "project" | "personal"
  usage: "general",
  layoutCat: "architecture",
};
let _previewBlobUrl = "";
let _usageDrop = null;
let _layoutDrop = null;
let _offHost = null;

function _ensureOffHost() {
  if (_offHost && _offHost.isConnected) return _offHost;
  _offHost = document.createElement("div");
  _offHost.setAttribute("aria-hidden", "true");
  Object.assign(_offHost.style, { position: "fixed", left: "-12000px", top: "0", width: "1200px", height: "900px", overflow: "hidden", visibility: "hidden", pointerEvents: "none" });
  document.body.appendChild(_offHost);
  return _offHost;
}

function _revokePreviewBlob() {
  if (_previewBlobUrl) {
    const old = _previewBlobUrl;
    _previewBlobUrl = "";
    setTimeout(() => URL.revokeObjectURL(old), 1000);
  }
}

export function isSaveLibraryModalOpen() {
  return Boolean(document.getElementById("saveLibraryModal")?.classList.contains("open"));
}

export function closeSaveLibraryModal() {
  const m = document.getElementById("saveLibraryModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

function _blockToItem(b, sc, i) {
  const bb = APP.bboxMap[b.id] || { x: b.bbox?.[0] || 60 + i * 24, y: b.bbox?.[1] || 60 + i * 18, width: b.bbox?.[2] || 120, height: b.bbox?.[3] || 48 };
  if (b.kind === "text") {
    return {
      id: b.id, isAdded: true, addType: "text", kind: "text", label: b.label || b.text || `文字${i + 1}`,
      text: sc.blocks?.[b.id]?.textEdit ?? (b.origText || b.text || b.label || ""),
      x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(60, Math.round(bb.width)), h: Math.max(24, Math.round(bb.height)),
      fontSize: 12, colorHex: sc.blocks?.[b.id]?.colorHex || "#0f172a",
    };
  }
  if (b.svg) {
    const rbb = APP.rawBboxMap[b.id] || bb;
    return {
      id: b.id, isAdded: true, addType: "raw_svg", kind: b.kind || "module", label: b.label || `组件${i + 1}`,
      x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(28, Math.round(bb.width)), h: Math.max(28, Math.round(bb.height)),
      rawViewBox: `${(rbb.x || 0).toFixed(1)} ${(rbb.y || 0).toFixed(1)} ${Math.max(1, rbb.width || 100).toFixed(1)} ${Math.max(1, rbb.height || 80).toFixed(1)}`,
      svgMarkup: b.svg, scale: 1, rotate: 0,
    };
  }
  return {
    id: b.id, isAdded: true, addType: "shape", kind: "module", shapeType: "roundrect", label: b.label || `模块${i + 1}`,
    x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(60, Math.round(bb.width)), h: Math.max(32, Math.round(bb.height)),
    fillMode: "solid", fillHex: "#f8fafc", fillOpacity: 0.96, strokeMode: "solid", strokeHex: "#94a3b8", strokeWidth: 1.2, rx: 6,
  };
}

function _collectItems(fig, sc, onlySelected = false) {
  const selSet = onlySelected ? new Set(APP.selectedIds || []) : null;
  const added = (sc.addedItems || []).filter((it) => !it.hidden && (!selSet || selSet.has(it.id)));
  const blocks = (fig.blocks || [])
    .filter((b) => !(sc.blocks?.[b.id]?.hidden) && (!selSet || selSet.has(b.id)))
    .filter((b) => b.kind === "plate" || b.kind === "text" || b.kind === "module" || b.kind === "asset3d" || b.kind === "connector" || b.kind === "formula")
    .slice(0, 32)
    .map((b, i) => _blockToItem(b, sc, i));
  return [...blocks, ...JSON.parse(JSON.stringify(added))];
}

function _computeItemsBounds(items, fig) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const it of items) {
    const bb = it.id && APP.bboxMap?.[it.id] ? APP.bboxMap[it.id] : null;
    if (bb && bb.width > 0.5 && bb.height > 0.5) {
      x0 = Math.min(x0, bb.x); y0 = Math.min(y0, bb.y);
      x1 = Math.max(x1, bb.x + bb.width); y1 = Math.max(y1, bb.y + bb.height);
    } else if (it.addType === "connector") {
      const xs = [Number(it.x) || 0, Number(it.x2) || 0];
      const ys = [Number(it.y) || 0, Number(it.y2) || 0];
      x0 = Math.min(x0, ...xs); y0 = Math.min(y0, ...ys);
      x1 = Math.max(x1, ...xs); y1 = Math.max(y1, ...ys);
    } else {
      const ix = Number(it.x) || 0, iy = Number(it.y) || 0;
      const iw = Math.max(16, Number(it.w ?? it.width ?? 80));
      const ih = Math.max(16, Number(it.h ?? it.height ?? 48));
      x0 = Math.min(x0, ix); y0 = Math.min(y0, iy);
      x1 = Math.max(x1, ix + iw); y1 = Math.max(y1, iy + ih);
    }
  }
  if (!Number.isFinite(x0) || x1 <= x0 || y1 <= y0) {
    return { x: 0, y: 0, w: Number(fig?.width) || 900, h: Number(fig?.height) || 540 };
  }
  return { x: x0, y: y0, w: Math.max(20, x1 - x0), h: Math.max(20, y1 - y0) };
}

async function _buildStandaloneComponentSvg(items, fig) {
  const bounds = _computeItemsBounds(items, fig);
  const pad = Math.max(8, Math.round(Math.min(bounds.w, bounds.h) * 0.08));
  const bw = Math.max(32, Math.round(bounds.w + pad * 2));
  const bh = Math.max(32, Math.round(bounds.h + pad * 2));
  const ox = Math.round((pad - bounds.x) * 10) / 10;
  const oy = Math.round((pad - bounds.y) * 10) / 10;

  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("xmlns", NS);
  svg.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  svg.setAttribute("viewBox", `0 0 ${bw} ${bh}`);
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  svg.setAttribute("width", String(bw));
  svg.setAttribute("height", String(bh));
  svg.innerHTML = `<defs></defs><g id="compRoot" transform="translate(${ox},${oy})"></g>`;
  _ensureOffHost().appendChild(svg);

  const root = svg.querySelector("#compRoot");
  const sorted = items.map((it, i) => ({ it, i })).sort((a, b) => ((a.it.zOffset || 0) - (b.it.zOffset || 0)) || (a.i - b.i));
  for (const { it, i } of sorted) {
    const item = { ...it, id: `cmp_${i}` };
    const g = document.createElementNS(NS, "g");
    if (item.opacity != null) g.setAttribute("opacity", String(item.opacity));
    try {
      g.innerHTML = buildAddedItemMarkup(svg, item);
      root.appendChild(g);
      decorateAttachedItem(g, svg, item, "original", null);
    } catch (err) {
      void err;
    }
  }
  svg.querySelectorAll('[data-hit-pad="1"]').forEach((el) => el.remove());
  const fullXml = await inlineSvgImagesAsync(new XMLSerializer().serializeToString(svg));
  const innerMatch = fullXml.match(/^<svg[^>]*>([\s\S]*)<\/svg>$/i);
  const svgMarkup = innerMatch ? innerMatch[1] : fullXml;
  svg.remove();
  return { fullXml, svgMarkup, viewBox: `0 0 ${bw} ${bh}`, width: bw, height: bh };
}

async function _renderPreview() {
  const seq = nextSeq("savelib_pv");
  const box = document.getElementById("saveLibPreviewBox");
  const hint = document.getElementById("saveLibPreviewMeta");
  if (!box) return;
  const fig = (APP.payload?.figures || []).find((f) => f.id === _state.figId) || getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const onlySel = _state.mode === "asset" && _state.range === "selected" && (APP.selectedIds?.length || 0) > 0;
  const items = _collectItems(fig, sc, onlySel);
  if (!items.length) {
    _revokePreviewBlob();
    box.innerHTML = `<span class="sec-sub">当前暂无可保存的可编辑元素</span>`;
    if (hint) hint.textContent = "请先在画布上绘制或选择元素后再保存";
    return;
  }

  const prevW = Number(fig.width) || 900;
  const prevH = Number(fig.height) || 540;
  try {
    let xml = "";
    if (_state.mode === "asset" || onlySel) {
      const comp = await _buildStandaloneComponentSvg(items, fig);
      xml = comp.fullXml;
    } else {
      const rawXml = buildTemplateSvgString({ id: "savelib_pv", width: prevW, height: prevH, canvasBgHex: sc.canvasBgHex || "#ffffff", items }, "slp");
      const b = _computeItemsBounds(items, fig);
      const areaRatio = (b.w * b.h) / Math.max(1, prevW * prevH);
      let framedXml = rawXml.replace(/<svg\b/, '<svg preserveAspectRatio="xMidYMid meet"');
      if (areaRatio < 0.32 && b.w > 10 && b.h > 10) {
        const pad = Math.max(20, Math.round(Math.min(b.w, b.h) * 0.14));
        const vx = Math.max(0, Math.floor(b.x - pad));
        const vy = Math.max(0, Math.floor(b.y - pad));
        const vw = Math.min(prevW - vx, Math.ceil(b.w + pad * 2));
        const vh = Math.min(prevH - vy, Math.ceil(b.h + pad * 2));
        if (vw > 24 && vh > 24) {
          framedXml = framedXml.replace(/viewBox="[^"]+"/, `viewBox="${vx} ${vy} ${vw} ${vh}"`);
        }
      }
      xml = await inlineSvgImagesAsync(framedXml);
    }
    if (!isLatestSeq("savelib_pv", seq)) return;
    _revokePreviewBlob();
    _previewBlobUrl = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
    box.innerHTML = `<img src="${_previewBlobUrl}" alt="保存内容预览" />`;
  } catch (err) {
    void err;
    box.innerHTML = `<span class="sec-sub">${items.length} 个可编辑元素</span>`;
  }
  if (hint) {
    if (_state.mode === "asset") {
      const scopeLbl = _state.scope === "personal" ? "个人跨项目库" : "仅本项目";
      hint.textContent = `${onlySel ? `选中 ${items.length} 项组件` : `整图组件 (${items.length} 项)`} · 目标：${scopeLbl}`;
    } else {
      hint.textContent = `整张图稿模板 · ${items.length} 个可编辑元素 · ${Math.round(prevW)}×${Math.round(prevH)}`;
    }
  }
}

function _syncModeUi() {
  const isAsset = _state.mode === "asset";
  const selCnt = (APP.selectedIds || []).length;
  if (isAsset && _state.range === "selected" && !selCnt) _state.range = "whole";

  document.querySelectorAll("#saveLibModeSeg [data-slmode]").forEach((b) => {
    b.classList.toggle("active", b.dataset.slmode === _state.mode);
  });
  document.getElementById("saveLibTplCats")?.classList.toggle("is-hidden", isAsset);
  document.getElementById("saveLibAssetOpts")?.classList.toggle("is-hidden", !isAsset);

  const selBtn = document.querySelector('#saveLibRangeSeg [data-slrange="selected"]');
  if (selBtn) {
    selBtn.textContent = `仅选中元素 (${selCnt})`;
    selBtn.disabled = selCnt === 0;
  }
  document.querySelectorAll("#saveLibRangeSeg [data-slrange]").forEach((b) => {
    b.classList.toggle("active", b.dataset.slrange === _state.range);
  });
  document.querySelectorAll("#saveLibScopeSeg [data-slscope]").forEach((b) => {
    b.classList.toggle("active", b.dataset.slscope === _state.scope);
  });

  const titleEl = document.getElementById("saveLibModalTitle");
  const lblEl = document.getElementById("saveLibNameLbl");
  const footHint = document.getElementById("saveLibFootHint");
  const okBtn = document.getElementById("btnSaveLibConfirm");
  if (titleEl) titleEl.textContent = "带选项保存";
  if (lblEl) lblEl.textContent = isAsset ? "素材 / 组件名称" : "模板名称";
  if (footHint) {
    footHint.textContent = isAsset
      ? (_state.scope === "personal" ? "保存为纯矢量 SVG，可在所有项目的“个人跨项目库”中一键复用" : "保存为纯矢量 SVG，在本项目所有图稿与同型互换中共享")
      : "保存后可在模板库中按分类一键套用到新图";
  }
  if (okBtn) {
    okBtn.textContent = isAsset
      ? (_state.scope === "personal" ? "保存到个人跨项目库" : "保存到本项目素材")
      : "保存到我的模板";
  }
}

export function openSaveLibraryModal(opts = {}) {
  const m = document.getElementById("saveLibraryModal");
  if (!m) return;
  const fig = (opts.figId ? (APP.payload?.figures || []).find((f) => f.id === opts.figId) : null) || getCurFig();
  const selCnt = (APP.selectedIds || []).length;
  const initMode = opts.mode === "asset" ? "asset" : "template";
  const initRange = opts.range === "selected" || (initMode === "asset" && selCnt > 0) ? (selCnt > 0 ? "selected" : "whole") : "whole";
  _state = {
    figId: fig?.id || APP.figId || "",
    mode: initMode,
    range: initRange,
    scope: opts.scope === "personal" ? "personal" : "project",
    usage: "general",
    layoutCat: "architecture",
  };
  const defName = String(opts.defaultName || "").trim()
    || (initMode === "asset" && selCnt > 0 ? `${fig?.name || "科研"}_组件` : (fig ? `${fig.name || "科研图"}_模板` : "我的科研模板"));
  const nameInp = document.getElementById("saveLibNameInp");
  const tagsInp = document.getElementById("saveLibTagsInp");
  if (nameInp) nameInp.value = defName;
  if (tagsInp) tagsInp.value = "";

  _usageDrop?.setValue(_state.usage);
  _layoutDrop?.setValue(_state.layoutCat);
  _syncModeUi();
  _renderPreview();

  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => { nameInp?.focus(); nameInp?.select(); });
}

async function _handleConfirmSave() {
  const name = (document.getElementById("saveLibNameInp")?.value || "").trim();
  const tags = (document.getElementById("saveLibTagsInp")?.value || "").trim();
  if (!name) { showToast("请先输入保存名称"); return; }

  const fig = (APP.payload?.figures || []).find((f) => f.id === _state.figId) || getCurFig();
  if (!fig) { showToast("未找到当前图稿"); return; }
  const sc = getScene(fig.id);
  const onlySel = _state.mode === "asset" && _state.range === "selected" && (APP.selectedIds?.length || 0) > 0;
  const items = _collectItems(fig, sc, onlySel);
  if (!items.length) { showToast("当前没有可保存的可编辑元素"); return; }

  const okBtn = document.getElementById("btnSaveLibConfirm");
  if (okBtn) okBtn.disabled = true;
  try {
    if (_state.mode === "asset") {
      const comp = await _buildStandaloneComponentSvg(items, fig);
      const saved = await saveComponentToAssetLibrary({
        name,
        svgMarkup: comp.svgMarkup,
        viewBox: comp.viewBox,
        kind: "svg",
        scope: _state.scope,
        tags,
        source: onlySel ? "画布选区组件" : "整图组件",
      });
      if (!saved) return;
      closeSaveLibraryModal();
      const targetName = _state.scope === "personal" ? "个人跨项目库" : "本项目素材";
      showToast(`已保存到“${targetName}”：《${name}》`);
      return;
    }

    const outW = Number(fig.width) || 900;
    const outH = Number(fig.height) || 540;
    let bakedThumb = "";
    try {
      const rawXml = buildTemplateSvgString({ id: "sl_save", width: outW, height: outH, items }, "sls");
      const inlined = await inlineSvgImagesAsync(rawXml);
      if (inlined.length <= 145000) bakedThumb = inlined;
      else if (rawXml.length <= 115000) bakedThumb = rawXml;
    } catch (err) { void err; }

    const usageName = TPL_USAGE_OPTS.find((u) => u.value === _state.usage)?.label || "通用";
    const res = await apiPost("/api/templates", {
      name,
      figId: fig.id,
      category: _state.layoutCat || "architecture",
      usage: _state.usage || "general",
      layoutCat: _state.layoutCat || "architecture",
      venue: usageName,
      tags,
      desc: `${items.length} 个可编辑元素${tags ? ` · ${tags}` : ""}`,
      width: outW,
      height: outH,
      items,
      thumbSvg: bakedThumb,
    });
    if (!res.ok) { showToast(humanError(res, "保存模板失败")); return; }
    if (res.template?.id) invalidateTemplateThumb(res.template.id);
    window.dispatchEvent(new CustomEvent("sfs:templates-updated", { detail: { id: res.template?.id } }));
    closeSaveLibraryModal();
    showToast(`已保存到“我的模板”：《${name}》（模板库随时一键套用）`);
  } finally {
    if (okBtn) okBtn.disabled = false;
  }
}

export function initSaveLibraryModal() {
  const m = document.getElementById("saveLibraryModal");
  if (!m) return;
  document.getElementById("btnCloseSaveLib")?.addEventListener("click", closeSaveLibraryModal);
  document.getElementById("btnSaveLibCancel")?.addEventListener("click", closeSaveLibraryModal);
  document.getElementById("btnSaveLibConfirm")?.addEventListener("click", _handleConfirmSave);
  m.addEventListener("click", (e) => { if (e.target.id === "saveLibraryModal") closeSaveLibraryModal(); });

  document.querySelectorAll("#saveLibModeSeg [data-slmode]").forEach((b) => {
    b.addEventListener("click", () => {
      _state.mode = b.dataset.slmode === "asset" ? "asset" : "template";
      if (_state.mode === "asset" && (APP.selectedIds?.length || 0) > 0) _state.range = "selected";
      _syncModeUi();
      _renderPreview();
    });
  });
  document.querySelectorAll("#saveLibRangeSeg [data-slrange]").forEach((b) => {
    b.addEventListener("click", () => {
      if (b.disabled) return;
      _state.range = b.dataset.slrange === "selected" ? "selected" : "whole";
      _syncModeUi();
      _renderPreview();
    });
  });
  document.querySelectorAll("#saveLibScopeSeg [data-slscope]").forEach((b) => {
    b.addEventListener("click", () => {
      _state.scope = b.dataset.slscope === "personal" ? "personal" : "project";
      _syncModeUi();
      _renderPreview();
    });
  });

  const uHost = document.getElementById("saveLibUsageDrop");
  const lHost = document.getElementById("saveLibLayoutDrop");
  if (uHost) {
    _usageDrop = mountCustomDropdown(uHost, {
      id: "saveLibUsageBtn", ariaLabel: "模板用途分类", options: TPL_USAGE_OPTS, value: _state.usage,
      onChange: (v) => { _state.usage = v; },
    });
  }
  if (lHost) {
    _layoutDrop = mountCustomDropdown(lHost, {
      id: "saveLibLayoutBtn", ariaLabel: "模板构图分类", options: TPL_LAYOUT_OPTS, value: _state.layoutCat,
      onChange: (v) => { _state.layoutCat = v; },
    });
  }
}
