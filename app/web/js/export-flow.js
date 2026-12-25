/* Unified Export Flow: every desktop export (3x PNG, SVG, 600 DPI PNG, editable PPTX) lands in one project folder with one result card */

import { APP, apiPost, escAttr, flushSyncScene, getCurFig, getScene, humanError, showToast } from "/js/state.js";
import { getRemoteHost, isOfflineApp, renderSvgToPngBlobOffline } from "/js/offline-runtime.js";
import { serializeCleanSvg } from "/js/svg-render.js";

export function dlBlob(blob, filename) {
  if (window.SciFigureAndroid && typeof window.SciFigureAndroid.saveFileBase64 === "function") {
    const reader = new FileReader();
    reader.onloadend = () => {
      const dataUrl = String(reader.result || "");
      const b64 = dataUrl.includes(",") ? dataUrl.split(",", 2)[1] : "";
      const saved = window.SciFigureAndroid.saveFileBase64(filename, blob.type || "application/octet-stream", b64);
      if (saved) showToast(`已保存到手机下载目录：${saved}`);
    };
    reader.readAsDataURL(blob);
    return;
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function _fileName(p) {
  return String(p || "").split(/[\\/]/).pop();
}

function _renderLegibilityHtml(rep) {
  if (!rep || !rep.ok || !Array.isArray(rep.targets)) return "";
  const pills = rep.targets.map((t) => {
    const cls = t.status === "fail" ? "leg-fail" : (t.status === "warn" ? "leg-warn" : "leg-ok");
    const ptTxt = t.minPt != null ? `${t.minPt}pt` : "—";
    return `<span class="exp-leg-pill ${cls}">${escAttr(t.label)}：最小 ${ptTxt}</span>`;
  }).join("");
  const bad = (rep.offendingTexts || []).slice(0, 4).map((o) => `<li>“${escAttr(o.text)}” (${o.fontPx}px → 单栏 ${o.ptAt89mm}pt / 通栏 ${o.ptAt183mm}pt)</li>`).join("");
  return `<div class="exp-leg-box">
    <div class="exp-leg-hd">目标栏宽字号可读性检查（建议 ≥ ${rep.recommendedPt || 7}pt，底线 ≥ ${rep.minAcceptablePt || 5}pt）</div>
    <div class="exp-leg-pills">${pills}</div>
    ${bad ? `<ul class="exp-leg-bad">${bad}</ul>` : `<div class="sec-sub">所有文字在各目标出版栏宽下均清晰可读</div>`}
  </div>`;
}

function _showExportResult(title, files, dir, legibilityReport = null) {
  APP.lastExportDir = dir || files[0]?.path || "";
  APP.lastLessons = [];
  const m = document.getElementById("reviewModal");
  if (!m) return;
  document.getElementById("reviewTitle").textContent = title;
  document.getElementById("reviewBody").innerHTML = `<div class="export-result-box">
    <div class="exp-hd">已保存到项目里的“导出”文件夹</div>
    <ul class="exp-files">${files.filter((f) => f.path).map((f) => `<li><span class="exp-kind">${escAttr(f.label)}</span><span class="exp-name">${escAttr(_fileName(f.path))}</span></li>`).join("")}</ul>
    ${files.some((f) => f.note) ? `<div class="exp-note">${files.filter((f) => f.note).map((f) => escAttr(f.note)).join("；")}</div>` : ""}
    ${_renderLegibilityHtml(legibilityReport)}
  </div>`;
  document.getElementById("btnOpenExportDir")?.classList.toggle("is-hidden", !APP.lastExportDir);
  document.getElementById("btnSaveLearn")?.classList.add("is-hidden");
  const skip = document.getElementById("btnSkipLearn");
  if (skip) skip.textContent = "完成";
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}

async function _quickExportToProject(format) {
  const r = await apiPost("/api/export/fast_png", { figId: APP.figId, svg: serializeCleanSvg(), scale: 3.0, saveToProject: true, format });
  if (!r.ok) { showToast(humanError(r, "导出失败")); return; }
  showToast("导出完成");
  _showExportResult(format === "svg" ? "矢量 SVG 已导出" : "高清 PNG 已导出", [
    format === "svg" ? { label: "矢量 SVG", path: r.svgPath } : { label: "3 倍高清 PNG", path: r.pngPath },
  ], r.outDir, r.legibilityReport || null);
}

export async function doExportFastPng() {
  showToast("正在导出高清 PNG...", { sticky: true });
  if (isOfflineApp() && !getRemoteHost()) {
    try {
      const blob = await renderSvgToPngBlobOffline(serializeCleanSvg(), 3);
      if (!blob) { showToast("PNG 导出失败"); return; }
      dlBlob(blob, `${getCurFig()?.name || "fig"}_hd.png`);
      showToast("高清 PNG 已保存");
    } catch (err) {
      void err;
      showToast("PNG 导出失败");
    }
    return;
  }
  try {
    await _quickExportToProject("png");
  } catch (err) {
    void err;
    showToast("PNG 导出连接中断");
  }
}

export async function doExportSvg() {
  if (isOfflineApp() && !getRemoteHost()) {
    dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${getCurFig()?.name || "fig"}.svg`);
    showToast("已保存 SVG");
    return;
  }
  showToast("正在导出 SVG...", { sticky: true });
  try {
    await _quickExportToProject("svg");
  } catch (err) {
    void err;
    showToast("SVG 导出连接中断");
  }
}

export async function doExportPublication(mode) {
  await flushSyncScene(false);
  const waitMsg = mode === "pptx"
    ? "正在生成可编辑 PPTX，约需 10 秒..."
    : (mode === "pdf" ? "正在导出纯矢量出版 PDF..." : "正在渲染 600 DPI 彩色稿和黑白稿，约需 10 秒...");
  showToast(waitMsg, { sticky: true });
  const endpoint = mode === "pptx" ? "/api/export/pptx" : (mode === "pdf" ? "/api/export/pdf" : "/api/export/png");
  let r;
  try {
    r = await apiPost(endpoint, { figId: APP.figId, svg: serializeCleanSvg(), venueSpec: APP.venueSpec || "nsfc_a4" });
  } catch (err) {
    void err;
    r = { ok: false };
  }
  if (!r.ok) { showToast(humanError(r, "导出失败，请重试")); return; }
  showToast("导出完成");
  const files = mode === "pptx"
    ? [{
      label: "可编辑 PPTX",
      path: r.pptxPath,
      note: (r.auditErrors || []).length ? `有 ${(r.auditErrors || []).length} 处复杂图形已转为高清透明部件` : "校验错误：0（全部文字与连接线均可直接编辑）",
    }]
    : (mode === "pdf"
      ? [{ label: "纯矢量出版 PDF", path: r.pdfPath, note: "可直接插入 LaTeX (\\includegraphics) 无限放大不失真" }, { label: "矢量 SVG", path: r.svgPath }]
      : [{ label: "600 DPI 彩色稿", path: r.pngPath }, { label: "600 DPI 黑白稿", path: r.grayPath }, { label: "矢量 SVG", path: r.svgPath }]);
  const cardTitle = mode === "pptx" ? "PPTX 已导出" : (mode === "pdf" ? "纯矢量 PDF 已导出" : "出版级 PNG 已导出");
  _showExportResult(cardTitle, files, r.outDir || "", r.legibilityReport || null);
}

