/* Canvas Region / Selection Visual Crop to AI Reference & 1-Click Similar Published Figure Search */

import { openAiInlineBar } from "/js/ai-inline-bar.js";
import { toggleAiDrawer } from "/js/ai-copilot.js";
import { renderRefBadge, triggerAcademicSearch } from "/js/ai-ref-search.js";
import { APP, apiPost, findItem, getCurFig, getScene, humanError, showToast } from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";

function computeSelectionCropBox(fig) {
  const fw = Number(fig.width || 900);
  const fh = Number(fig.height || 540);
  if (!APP.selectedIds.length) {
    return { x: 0, y: 0, w: fw, h: fh, label: fig.name || "整图" };
  }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  let firstLabel = "";
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig);
    if (!firstLabel && it) firstLabel = it.label || it.text || id;
    const b = it?.isAiRegion && it.rect
      ? { x: it.rect.x, y: it.rect.y, width: it.rect.w, height: it.rect.h }
      : APP.bboxMap[id];
    if (!b || b.width <= 0 || b.height <= 0) continue;
    x0 = Math.min(x0, b.x);
    y0 = Math.min(y0, b.y);
    x1 = Math.max(x1, b.x + b.width);
    y1 = Math.max(y1, b.y + b.height);
  }
  if (!Number.isFinite(x0)) {
    return { x: 0, y: 0, w: fw, h: fh, label: fig.name || "整图" };
  }
  const pad = 14;
  const cx = Math.max(0, Math.floor(x0 - pad));
  const cy = Math.max(0, Math.floor(y0 - pad));
  const cr = Math.min(fw, Math.ceil(x1 + pad));
  const cb = Math.min(fh, Math.ceil(y1 + pad));
  return {
    x: cx,
    y: cy,
    w: Math.max(40, cr - cx),
    h: Math.max(32, cb - cy),
    label: APP.selectedIds.length > 1 ? `已选_${APP.selectedIds.length}项` : String(firstLabel || "局部区域").slice(0, 14),
  };
}

function renderCroppedSvgToPngDataUrl(cropBox) {
  return new Promise((resolve) => {
    const rawSvg = serializeCleanSvg();
    if (!rawSvg) { resolve(""); return; }
    const parser = new DOMParser();
    const doc = parser.parseFromString(rawSvg, "image/svg+xml");
    const svg = doc.documentElement;
    if (!svg || svg.tagName.toLowerCase() !== "svg") { resolve(""); return; }
    const { x, y, w, h } = cropBox;
    svg.setAttribute("viewBox", `${x} ${y} ${w} ${h}`);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    // Ensure crisp white backing inside crop
    const ns = "http://www.w3.org/2000/svg";
    const bg = doc.createElementNS(ns, "rect");
    bg.setAttribute("x", String(x));
    bg.setAttribute("y", String(y));
    bg.setAttribute("width", String(w));
    bg.setAttribute("height", String(h));
    bg.setAttribute("fill", "#ffffff");
    svg.insertBefore(bg, svg.firstChild);

    const xml = new XMLSerializer().serializeToString(svg);
    const blob = new Blob([xml], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const maxDim = 960;
      const scale = Math.min(2.0, maxDim / Math.max(w, h, 1));
      const cw = Math.max(64, Math.round(w * scale));
      const ch = Math.max(48, Math.round(h * scale));
      const canvas = document.createElement("canvas");
      canvas.width = cw;
      canvas.height = ch;
      const ctx = canvas.getContext("2d");
      if (!ctx) { URL.revokeObjectURL(url); resolve(""); return; }
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, cw, ch);
      ctx.drawImage(img, 0, 0, cw, ch);
      URL.revokeObjectURL(url);
      try { resolve(canvas.toDataURL("image/png")); }
      catch (err) { void err; resolve(""); }
    };
    img.onerror = () => { URL.revokeObjectURL(url); resolve(""); };
    img.src = url;
  });
}

export async function cropSelectionToAiRef({ openDrawer = true, focusPrompt = true, presetPrompt = "", silentToast = false } = {}) {
  const fig = getCurFig();
  if (!fig) return false;
  const box = computeSelectionCropBox(fig);
  const dataUrl = await renderCroppedSvgToPngDataUrl(box);
  if (!dataUrl) {
    showToast("截图局部区域失败，请重试");
    return false;
  }
  const safeName = `${String(box.label || "crop").replace(/[^\u4e00-\u9fffa-zA-Z0-9_\-]/g, "_").slice(0, 20) || "crop"}.png`;
  const r = await apiPost("/api/ai/attach-ref", {
    figId: fig.id,
    fileName: safeName,
    base64Data: dataUrl,
  });
  if (!r.ok) {
    showToast(humanError(r, "局部区域截图绑定失败"));
    return false;
  }
  APP.aiRefImagePath = r.refImagePath || "";
  APP.aiRefName = `画布截取：${box.label}`;
  APP.aiRefPreviewUrl = dataUrl;
  renderRefBadge();
  if (openDrawer) toggleAiDrawer(true);
  const inp = document.getElementById("aiPromptInput");
  if (inp) {
    if (presetPrompt && !inp.value.trim()) inp.value = presetPrompt;
    if (focusPrompt) inp.focus();
  }
  if (!silentToast) showToast(`已截取“${box.label}”并关联到 AI 输入框`);
  return true;
}

export function extractSelectionSearchQuery() {
  const fig = getCurFig();
  if (!fig) return "Nature scientific architecture diagram";
  const sc = getScene(fig.id);
  const snippets = [];
  const selectedRegion = APP.selectedIds.length === 1 ? findItem(APP.selectedIds[0], fig) : null;

  if (selectedRegion?.isAiRegion && selectedRegion.rect) {
    const r = selectedRegion.rect;
    for (const [id, b] of Object.entries(APP.bboxMap || {})) {
      if (id === selectedRegion.id) continue;
      if (b.x + b.width >= r.x && b.x <= r.x + r.w && b.y + b.height >= r.y && b.y <= r.y + r.h) {
        const it = findItem(id, fig);
        const t = (it?.text || it?.label || "").trim();
        if (t && t.length >= 2 && !/^add_|^blk_/.test(t)) snippets.push(t);
      }
    }
  } else if (APP.selectedIds.length) {
    for (const id of APP.selectedIds) {
      const it = findItem(id, fig);
      if (!it) continue;
      if (it.addType === "chart" && it.chartSpec?.chartType) snippets.push(it.chartSpec.chartType);
      const t = (it.text || it.label || "").trim();
      if (t && t.length >= 2 && !/^add_|^blk_/.test(t)) snippets.push(t);
    }
  } else {
    const allItems = [...(sc.addedItems || []), ...(fig.blocks || [])];
    for (const it of allItems.slice(0, 24)) {
      const t = (it.text || it.label || "").trim();
      if (t && t.length >= 2 && t.length <= 24 && !/^add_|^blk_/.test(t)) snippets.push(t);
      if (snippets.length >= 4) break;
    }
  }

  const uniq = [...new Set(snippets.map((s) => s.replace(/\s+/g, " ").trim()))].filter(Boolean);
  const joined = uniq.slice(0, 3).join(" ").slice(0, 44).trim();
  if (joined) return joined;
  const figName = String(fig.name || "").replace(/^fig\d+_?/i, "").replace(/_/g, " ").trim();
  return figName || "Nature 科研架构图";
}

export async function searchSimilarForSelection() {
  const q = extractSelectionSearchQuery();
  toggleAiDrawer(true);
  await triggerAcademicSearch(q);
}

export function onAiRegionCreated(regionId = "") {
  const rid = regionId || (APP.selectedIds.length === 1 ? APP.selectedIds[0] : "");
  openAiInlineBar({ tempRegionId: rid });
}
