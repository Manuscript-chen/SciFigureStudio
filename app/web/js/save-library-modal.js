/* Unified "Save Good Figure as Template" Modal (Templates-Only + Crisp Blob Image Preview + Usage/Layout Taxonomy) */

import { APP, apiPost, getCurFig, getScene, humanError, showToast } from "/js/state.js";
import { LAYOUT_CATS, USAGE_CATS } from "/js/template-taxonomy.js";
import { buildTemplateSvgString, invalidateTemplateThumb } from "/js/template-thumbs.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

const TPL_USAGE_OPTS = USAGE_CATS.filter((u) => u.id !== "all" && u.id !== "custom").map((u) => ({ value: u.id, label: u.name }));
const TPL_LAYOUT_OPTS = LAYOUT_CATS.filter((l) => l.id !== "all").map((l) => ({ value: l.id, label: l.name }));

let _state = {
  figId: "",
  usage: "general",
  layoutCat: "architecture",
};
let _previewBlobUrl = "";
let _usageDrop = null;
let _layoutDrop = null;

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

function _collectFigureItems(fig, sc) {
  const added = (sc.addedItems || []).filter((it) => !it.hidden);
  let items = JSON.parse(JSON.stringify(added));
  if (!items.length) {
    const blocks = (fig.blocks || []).filter((b) => !(sc.blocks?.[b.id]?.hidden));
    items = blocks
      .filter((b) => b.kind === "plate" || b.kind === "text" || b.kind === "module" || b.kind === "asset3d")
      .slice(0, 24)
      .map((b, i) => {
        const bb = APP.bboxMap[b.id] || { x: b.bbox?.[0] || 60 + i * 24, y: b.bbox?.[1] || 60 + i * 18, width: b.bbox?.[2] || 120, height: b.bbox?.[3] || 48 };
        if (b.kind === "text") {
          return {
            isAdded: true, addType: "text", kind: "text", label: b.label || b.text || `文字${i + 1}`,
            text: sc.blocks?.[b.id]?.textEdit ?? (b.origText || b.text || b.label || ""),
            x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(60, Math.round(bb.width)), h: Math.max(24, Math.round(bb.height)),
            fontSize: 12, colorHex: sc.blocks?.[b.id]?.colorHex || "#0f172a",
          };
        }
        if (b.svg) {
          const rbb = APP.rawBboxMap[b.id] || bb;
          return {
            isAdded: true, addType: "raw_svg", kind: b.kind || "module", label: b.label || `组件${i + 1}`,
            x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(28, Math.round(bb.width)), h: Math.max(28, Math.round(bb.height)),
            rawViewBox: `${(rbb.x || 0).toFixed(1)} ${(rbb.y || 0).toFixed(1)} ${Math.max(1, rbb.width || 100).toFixed(1)} ${Math.max(1, rbb.height || 80).toFixed(1)}`,
            svgMarkup: b.svg, scale: 1, rotate: 0,
          };
        }
        return {
          isAdded: true, addType: "shape", kind: "module", shapeType: "roundrect", label: b.label || `模块${i + 1}`,
          x: Math.round(bb.x), y: Math.round(bb.y), w: Math.max(60, Math.round(bb.width)), h: Math.max(32, Math.round(bb.height)),
          fillMode: "solid", fillHex: "#f8fafc", fillOpacity: 0.96, strokeMode: "solid", strokeHex: "#94a3b8", strokeWidth: 1.2, rx: 6,
        };
      });
  }
  return items;
}

function _renderPreview() {
  const box = document.getElementById("saveLibPreviewBox");
  const hint = document.getElementById("saveLibPreviewMeta");
  if (!box) return;
  const fig = (APP.payload?.figures || []).find((f) => f.id === _state.figId) || getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const items = _collectFigureItems(fig, sc);
  if (!items.length) {
    _revokePreviewBlob();
    box.innerHTML = `<span class="sec-sub">当前图稿暂无可保存的可编辑元素</span>`;
    if (hint) hint.textContent = "请先在画布上绘制或放置元素后再保存为模板";
    return;
  }
  const prevW = fig.width || 900;
  const prevH = fig.height || 540;
  try {
    const xml = buildTemplateSvgString({ id: "savelib_pv", width: prevW, height: prevH, items }, "slp");
    _revokePreviewBlob();
    _previewBlobUrl = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
    box.innerHTML = `<img src="${_previewBlobUrl}" alt="模板预览" style="width:100%;height:100%;object-fit:contain;display:block;"/>`;
  } catch (err) {
    void err;
    box.innerHTML = `<span class="sec-sub">${items.length} 个可编辑元素</span>`;
  }
  if (hint) {
    hint.textContent = `整张图稿版式 · ${items.length} 个可编辑元素 · ${Math.round(prevW)}×${Math.round(prevH)}`;
  }
}

export function openSaveLibraryModal(opts = {}) {
  const m = document.getElementById("saveLibraryModal");
  if (!m) return;
  const fig = (opts.figId ? (APP.payload?.figures || []).find((f) => f.id === opts.figId) : null) || getCurFig();
  _state = {
    figId: fig?.id || APP.figId || "",
    usage: "general",
    layoutCat: "architecture",
  };
  const defName = String(opts.defaultName || "").trim() || (fig ? `${fig.name || "科研图"}_模板` : "我的科研模板");
  const nameInp = document.getElementById("saveLibNameInp");
  const tagsInp = document.getElementById("saveLibTagsInp");
  if (nameInp) nameInp.value = defName;
  if (tagsInp) tagsInp.value = "";

  _usageDrop?.setValue(_state.usage);
  _layoutDrop?.setValue(_state.layoutCat);
  _renderPreview();

  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => { nameInp?.focus(); nameInp?.select(); });
}

async function _handleConfirmSave() {
  const name = (document.getElementById("saveLibNameInp")?.value || "").trim();
  const tags = (document.getElementById("saveLibTagsInp")?.value || "").trim();
  if (!name) { showToast("请先输入模板名称"); return; }

  const fig = (APP.payload?.figures || []).find((f) => f.id === _state.figId) || getCurFig();
  if (!fig) { showToast("未找到当前图稿"); return; }
  const sc = getScene(fig.id);
  const items = _collectFigureItems(fig, sc);
  if (!items.length) { showToast("当前图稿没有可保存的可编辑元素"); return; }

  const okBtn = document.getElementById("btnSaveLibConfirm");
  if (okBtn) okBtn.disabled = true;
  try {
    const outW = fig.width || 900;
    const outH = fig.height || 540;
    let bakedThumb = "";
    try {
      const rawXml = buildTemplateSvgString({ id: "sl_save", width: outW, height: outH, items }, "sls");
      if (rawXml.length <= 115000) bakedThumb = rawXml;
    } catch (err) { void err; }

    const usageName = TPL_USAGE_OPTS.find((u) => u.value === _state.usage)?.label || "通用";
    const res = await apiPost("/api/templates", {
      name,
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
