/* Multi-Panel Composer Modal & Panel Container Inspector UI — Crafted Operate-Mode Redesign */

import {
  PANEL_PRESETS, applyCustomGridLayout, clearPanelContents, equalizePanels, figItemCount, fitItemsIntoPanel,
  formatPanelKey, importFigureIntoPanel, quickStitchExistingFigures, reindexPanels, setPanelsBorderHidden,
} from "/js/panel-layout-ops.js";
import { APP, apiPost, bindImeGuard, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

let _cb = { createBlankFigure: null, fitViewport: () => {}, openChartModal: null };
let _panelDrops = [];
let _inspPanelDrop = null;
const _builder = {
  presetId: "grid_2x2", rows: 2, cols: 2, width: 1080, height: 760, margin: 24, gutter: 18,
  labelStyle: "lower", hideBorders: false,
  caption: { enabled: false, text: "", height: 68, includeInExport: true, fontSize: 12 },
  cells: [
    { r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 },
    { r: 1, c: 0, rs: 1, cs: 1 }, { r: 1, c: 1, rs: 1, cs: 1 },
  ],
  selCell: 0,
};

function _buildFigOptions(excludeFigId) {
  const opts = [{ value: "", label: "放入已有图稿…" }];
  (APP.payload?.figures || []).forEach((f, idx) => {
    if (f.id !== excludeFigId) opts.push({ value: f.id, label: `#${idx + 1} ${f.name || f.id} (${figItemCount(f)}项)` });
  });
  return opts;
}

function _clearPanelDrops() {
  for (const d of _panelDrops) d?.destroy?.();
  _panelDrops = [];
}

function _renderPresetThumbSvg(p) {
  const W = 44, H = 28, m = 2, g = 2;
  const cw = (W - m * 2 - g * (p.cols - 1)) / p.cols;
  const ch = (H - m * 2 - g * (p.rows - 1)) / p.rows;
  const rects = p.cells.map((c) => {
    const x = (m + c.c * (cw + g)).toFixed(1);
    const y = (m + c.r * (ch + g)).toFixed(1);
    const w = Math.max(4, c.cs * cw + (c.cs - 1) * g).toFixed(1);
    const h = Math.max(4, c.rs * ch + (c.rs - 1) * g).toFixed(1);
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="1.6"/>`;
  }).join("");
  return `<svg class="ly-pre-svg" viewBox="0 0 ${W} ${H}" aria-hidden="true">${rects}</svg>`;
}

export function registerPanelComposerCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

export function isLayoutModalOpen() {
  return Boolean(document.getElementById("layoutModal")?.classList.contains("open"));
}

export function closeLayoutModal() {
  _clearPanelDrops();
  const m = document.getElementById("layoutModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

function _resetGridCells(rows, cols) {
  _builder.presetId = "";
  _builder.rows = rows;
  _builder.cols = cols;
  _builder.cells = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) _builder.cells.push({ r, c, rs: 1, cs: 1 });
  }
  _builder.selCell = 0;
}

function _canSpan(dir) {
  const cur = _builder.cells[_builder.selCell];
  if (!cur) return false;
  const nr = dir === "down" ? cur.r + cur.rs : cur.r;
  const nc = dir === "right" ? cur.c + cur.cs : cur.c;
  const spanR = dir === "down" ? 1 : cur.rs;
  const spanC = dir === "right" ? 1 : cur.cs;
  if (nr + spanR > _builder.rows || nc + spanC > _builder.cols) return false;
  let hits = 0;
  for (let i = 0; i < _builder.cells.length; i++) {
    if (i === _builder.selCell) continue;
    const o = _builder.cells[i];
    const hit = o.r < nr + spanR && o.r + o.rs > nr && o.c < nc + spanC && o.c + o.cs > nc;
    if (!hit) continue;
    const inside = o.r >= nr && o.r + o.rs <= nr + spanR && o.c >= nc && o.c + o.cs <= nc + spanC;
    if (!inside) return false;
    hits += 1;
  }
  return hits > 0;
}

function _spanCell(dir) {
  if (!_canSpan(dir)) { showToast("当前单元格无法继续向该方向合并"); return; }
  const cur = _builder.cells[_builder.selCell];
  const nr = dir === "down" ? cur.r + cur.rs : cur.r;
  const nc = dir === "right" ? cur.c + cur.cs : cur.c;
  const spanR = dir === "down" ? 1 : cur.rs;
  const spanC = dir === "right" ? 1 : cur.cs;
  const victims = _builder.cells.filter((o, i) => i !== _builder.selCell && o.r < nr + spanR && o.r + o.rs > nr && o.c < nc + spanC && o.c + o.cs > nc);
  if (dir === "right") cur.cs += 1; else cur.rs += 1;
  _builder.presetId = "";
  _builder.cells = _builder.cells.filter((x) => !victims.includes(x));
  _builder.selCell = _builder.cells.indexOf(cur);
  renderLayoutModalBody();
}

function _splitCell() {
  const cur = _builder.cells[_builder.selCell];
  if (!cur || (cur.rs === 1 && cur.cs === 1)) return;
  const pieces = [];
  for (let r = cur.r; r < cur.r + cur.rs; r++) {
    for (let c = cur.c; c < cur.c + cur.cs; c++) pieces.push({ r, c, rs: 1, cs: 1 });
  }
  _builder.presetId = "";
  _builder.cells.splice(_builder.selCell, 1, ...pieces);
  renderLayoutModalBody();
}

export function triggerUploadImageIntoPanel(panelId) {
  const fig = getCurFig();
  if (!fig || !panelId) return;
  const sc = getScene(fig.id);
  const panel = (sc.addedItems || []).find((a) => a.id === panelId);
  if (!panel) return;
  const inp = document.createElement("input");
  inp.type = "file";
  inp.accept = ".svg,.png,.jpg,.jpeg,.webp,image/svg+xml,image/png,image/jpeg,image/webp";
  inp.onchange = () => {
    const f = inp.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const uri = String(reader.result || "");
      if (/\.svg$/i.test(f.name)) {
        const r = await apiPost("/api/figures/import", { fileName: f.name, base64Data: uri, mode: "canvas", figId: fig.id });
        if (!r.ok || !r.scene || !r.itemId) { showToast(r.error || "导入 SVG 到面板失败"); return; }
        APP.scenes[fig.id] = r.scene;
        const scNow = getScene(fig.id);
        const panNow = (scNow.addedItems || []).find((a) => a.id === panelId);
        if (panNow) {
          fitItemsIntoPanel(panNow, [r.itemId], scNow, { fitMode: "contain" });
          panNow.panelSourceName = f.name.replace(/\.[^.]+$/, "").slice(0, 20);
          reindexPanels(scNow);
        }
        APP.selectedIds = [r.itemId];
        commitChange();
        if (isLayoutModalOpen()) renderLayoutModalBody();
        showToast(`已将矢量图放入面板 ${panel.panelKey}`);
        return;
      }
      const img = new Image();
      img.onload = () => {
        pushHistory();
        const nid = `add_pimg_${Date.now().toString(36).slice(-5)}`;
        sc.addedItems.push({
          id: nid, isAdded: true, addType: "image", kind: "asset",
          label: f.name.replace(/\.[^.]+$/, "").slice(0, 22),
          dataUri: uri, origDataUri: uri, naturalW: img.naturalWidth, naturalH: img.naturalHeight,
          x: panel.x + 12, y: panel.y + 32, w: img.naturalWidth || 240, h: img.naturalHeight || 160,
          clipShape: "none", rx: 0, frameBorder: false, opacity: 1, rotate: 0, zOffset: 12, locked: false,
        });
        fitItemsIntoPanel(panel, [nid], sc, { fitMode: "contain" });
        panel.panelSourceName = f.name.replace(/\.[^.]+$/, "").slice(0, 20);
        reindexPanels(sc);
        APP.selectedIds = [nid];
        commitChange();
        if (isLayoutModalOpen()) renderLayoutModalBody();
        showToast(`已无损等比放入面板 ${panel.panelKey}`);
      };
      img.src = uri;
    };
    reader.readAsDataURL(f);
  };
  inp.click();
}

export function addOnePanelAndReindex() {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const panels = reindexPanels(sc);
  pushHistory();
  const ref = panels[panels.length - 1];
  const pw = ref ? ref.w : 480, ph = ref ? ref.h : 340;
  const px = ref ? Math.min(Math.max(24, (fig.width || 1080) - pw - 24), ref.x + 28) : 24;
  const py = ref ? Math.min(Math.max(24, (fig.height || 720) - ph - 24), ref.y + 28) : 24;
  const nid = `add_panel_box_new_${Date.now().toString(36).slice(-4)}`;
  sc.addedItems.push({
    id: nid, isAdded: true, isPanelContainer: true,
    addType: "shape", kind: "plate", shapeType: "dashed_frame",
    panelKey: "z", panelOrder: panels.length, panelLabelStyle: ref?.panelLabelStyle || "lower",
    panelPad: 12, panelContentIds: [], label: "子图面板",
    x: px, y: py, w: pw, h: ph, rx: 6, rotate: 0,
    fillMode: "solid", fillHex: "#f8fafc", fillOpacity: 0.28,
    strokeMode: "solid", strokeHex: "#cbd5e1", strokeWidth: 1.2, strokeDash: "6,4",
    zOffset: -4, locked: false,
  });
  const ordered = reindexPanels(sc);
  APP.selectedIds = [nid];
  commitChange();
  if (isLayoutModalOpen()) renderLayoutModalBody();
  showToast(`已新增面板，当前共 ${ordered.length} 块`);
}

export function deletePanelById(panelId) {
  const fig = getCurFig();
  if (!fig || !panelId) return;
  const sc = getScene(fig.id);
  const panel = (sc.addedItems || []).find((a) => a.id === panelId);
  if (!panel) return;
  pushHistory();
  const lblId = panel.panelLabelId;
  sc.addedItems = (sc.addedItems || []).filter((a) => a.id !== panelId && a.id !== lblId);
  for (const a of sc.addedItems) {
    if (a.parentPanelId === panelId) delete a.parentPanelId;
  }
  reindexPanels(sc);
  APP.selectedIds = APP.selectedIds.filter((x) => x !== panelId && x !== lblId);
  commitChange();
  if (isLayoutModalOpen()) renderLayoutModalBody();
  showToast("已删除面板并重排角标");
}

export function swapPanelOrder(panelId, delta) {
  const fig = getCurFig();
  if (!fig || !panelId) return;
  const sc = getScene(fig.id);
  const panels = reindexPanels(sc);
  const idx = panels.findIndex((p) => p.id === panelId);
  const targetIdx = idx + delta;
  if (idx < 0 || targetIdx < 0 || targetIdx >= panels.length) return;
  pushHistory();
  const a = panels[idx], b = panels[targetIdx];
  const rectA = { x: a.x, y: a.y, w: a.w, h: a.h, r: a.panelRow, c: a.panelCol, rs: a.rowSpan, cs: a.colSpan };
  a.x = b.x; a.y = b.y; a.w = b.w; a.h = b.h; a.panelRow = b.panelRow; a.panelCol = b.panelCol; a.rowSpan = b.rowSpan; a.colSpan = b.colSpan;
  b.x = rectA.x; b.y = rectA.y; b.w = rectA.w; b.h = rectA.h; b.panelRow = rectA.r; b.panelCol = rectA.c; b.rowSpan = rectA.rs; b.colSpan = rectA.cs;
  if (a.panelContentIds?.length) fitItemsIntoPanel(a, a.panelContentIds, sc, { fitMode: "contain" });
  if (b.panelContentIds?.length) fitItemsIntoPanel(b, b.panelContentIds, sc, { fitMode: "contain" });
  reindexPanels(sc);
  commitChange();
  if (isLayoutModalOpen()) renderLayoutModalBody();
  showToast("已交换面板位置并重排角标");
}

export function openLayoutModal() {
  const m = document.getElementById("layoutModal");
  if (!m) return;
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  if (sc?.panelMeta) {
    _builder.margin = sc.panelMeta.margin ?? _builder.margin;
    _builder.gutter = sc.panelMeta.gutter ?? _builder.gutter;
    _builder.labelStyle = sc.panelMeta.labelStyle || _builder.labelStyle;
    _builder.hideBorders = Boolean(sc.panelMeta.hideBorders);
  }
  if (sc?.captionArea) _builder.caption = { ..._builder.caption, ...sc.captionArea };
  if (fig) {
    _builder.width = Math.round(fig.width || 1080);
    _builder.height = Math.round(fig.height || 720);
  }
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  renderLayoutModalBody();
}

async function _quickStitchExistingFigures() {
  await quickStitchExistingFigures(_builder, { createBlankFigure: _cb.createBlankFigure, fitViewport: _cb.fitViewport });
  renderLayoutModalBody();
}

export function renderLayoutModalBody() {
  _clearPanelDrops();
  const host = document.getElementById("layoutModalBody");
  const foot = document.getElementById("layoutModalFooter");
  const fig = getCurFig();
  if (!host || !fig) return;
  const sc = getScene(fig.id);
  const panels = reindexPanels(sc);
  const otherFigs = (APP.payload?.figures || []).filter((f) => f.id !== fig.id);
  const cap = sc.captionArea || _builder.caption;
  const hideBorders = Boolean(sc.panelMeta?.hideBorders ?? _builder.hideBorders);
  const figOpts = _buildFigOptions(fig.id);
  const selNonPanel = APP.selectedIds.filter((id) => {
    const it = (sc.addedItems || []).find((a) => a.id === id);
    return it && !it.isPanelContainer && !it.isPanelLabel;
  });

  const curCell = _builder.cells[_builder.selCell];
  const canSplit = Boolean(curCell && (curCell.rs > 1 || curCell.cs > 1));
  const canRight = _canSpan("right");
  const canDown = _canSpan("down");

  const gridPreview = `<div class="ly-paper-board">
    <div class="ly-grid-preview" style="grid-template-columns:repeat(${_builder.cols},1fr);grid-template-rows:repeat(${_builder.rows},1fr);">
      ${_builder.cells.map((cell, i) => `<button type="button" class="ly-cell ${_builder.selCell === i ? "active" : ""}" data-ly-cell="${i}" style="grid-row:${cell.r + 1}/span ${cell.rs};grid-column:${cell.c + 1}/span ${cell.cs};">
        <span class="ly-cell-badge">${escAttr(formatPanelKey(i, _builder.labelStyle))}</span>
        ${(cell.rs > 1 || cell.cs > 1) ? `<span class="ly-cell-span">${cell.rs}×${cell.cs}</span>` : ""}
      </button>`).join("")}
    </div>
  </div>`;

  const panelRows = panels.length ? panels.map((p, idx) => {
    const keyLbl = formatPanelKey(idx, p.panelLabelStyle);
    const cnt = (p.panelContentIds || []).length;
    const filledLbl = cnt ? (p.panelSourceName ? `已放：${p.panelSourceName}` : `已放 ${cnt} 项`) : "空面板";
    return `<div class="ly-prow">
      <div class="ly-prow-top">
        <div class="ly-prow-id">
          <span class="ly-pbadge">${escAttr(keyLbl)}</span>
          <span class="ly-pdim">${Math.round(p.w)} × ${Math.round(p.h)} px</span>
          <span class="ly-pstat ${cnt ? "is-filled" : ""}">${escAttr(filledLbl)}</span>
        </div>
        <div class="ly-prow-nav">
          ${cnt ? `<button type="button" class="btn-sm btn-xs" data-ly-clear="${escAttr(p.id)}">清空</button>` : ""}
          <button type="button" class="layer-mini" data-ly-swap="${escAttr(p.id)}" data-dir="-1" aria-label="前移面板" ${idx === 0 ? "disabled" : ""}>↑</button>
          <button type="button" class="layer-mini" data-ly-swap="${escAttr(p.id)}" data-dir="1" aria-label="后移面板" ${idx === panels.length - 1 ? "disabled" : ""}>↓</button>
          <button type="button" class="layer-mini danger" data-ly-del="${escAttr(p.id)}" aria-label="删除面板">×</button>
        </div>
      </div>
      <div class="ly-prow-acts">
        ${selNonPanel.length ? `<button type="button" class="btn-sm btn-xs ai" data-ly-putsel="${escAttr(p.id)}">放入已选 (${selNonPanel.length})</button>` : ""}
        <button type="button" class="btn-sm btn-xs" data-ly-putimg="${escAttr(p.id)}">导入图片 / SVG</button>
        ${otherFigs.length ? `<div class="ly-fig-drop" data-ly-figdrop="${escAttr(p.id)}"></div>` : ""}
      </div>
    </div>`;
  }).join("") : `<div class="ly-empty-card">
    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="12" y1="3" x2="12" y2="21"/></svg>
    <strong>当前画布尚无拼版面板</strong>
    <span>在左侧选好预设，点击下方按钮即可快速生成并拼入已有图稿。</span>
    ${otherFigs.length >= 1 ? `<button type="button" class="tb-btn ai-submit" data-ly-quick-stitch="1" style="margin-top:4px;">一键把已有图稿拼入面板</button>` : ""}
  </div>`;

  host.innerHTML = `
    <div class="ly-pane-left">
      <div class="ly-block">
        <div class="ly-block-hd"><span>常用期刊布局</span><span class="sec-sub">点选即预览</span></div>
        <div class="ly-preset-grid">${PANEL_PRESETS.map((p) => `<button type="button" class="ly-preset-btn ${_builder.presetId === p.id ? "active" : ""}" data-ly-preset="${p.id}">
          ${_renderPresetThumbSvg(p)}
          <span>${p.title.split(" ")[0]}</span>
        </button>`).join("")}</div>
      </div>

      <div class="ly-block">
        <div class="ly-block-hd"><span>网格与合并</span><span class="sec-sub">点选格子可跨行/跨列</span></div>
        <div class="ly-rc-grid">
          <div class="ly-field"><span class="ly-flbl">行数</span><div class="seg">${[1, 2, 3, 4].map((n) => `<button type="button" class="${_builder.rows === n ? "active" : ""}" data-ly-rows="${n}">${n}</button>`).join("")}</div></div>
          <div class="ly-field"><span class="ly-flbl">列数</span><div class="seg">${[1, 2, 3, 4].map((n) => `<button type="button" class="${_builder.cols === n ? "active" : ""}" data-ly-cols="${n}">${n}</button>`).join("")}</div></div>
        </div>
        <div class="ly-field">
          <span class="ly-flbl">子图角标格式</span>
          <div class="seg">${[["lower", "a  b  c"], ["paren", "(a)  (b)"], ["upper", "A  B  C"]].map(([k, lb]) => `<button type="button" class="${_builder.labelStyle === k ? "active" : ""}" data-ly-lstyle="${k}">${lb}</button>`).join("")}</div>
        </div>
        ${gridPreview}
        <div class="ly-merge-row">
          <button type="button" class="btn-sm btn-xs" id="btnLySpanRight" ${canRight ? "" : "disabled"}>向右跨列</button>
          <button type="button" class="btn-sm btn-xs" id="btnLySpanDown" ${canDown ? "" : "disabled"}>向下跨行</button>
          <button type="button" class="btn-sm btn-xs" id="btnLySplitCell" ${canSplit ? "" : "disabled"}>拆分单元格</button>
        </div>
      </div>

      <div class="ly-block">
        <div class="ly-block-hd"><span>画幅与边距</span><span class="sec-sub">px</span></div>
        <div class="ly-metrics-grid">
          <label class="ly-metric"><span>画布宽</span><input type="number" class="in-num" id="lyWInp" min="360" max="2400" step="20" value="${_builder.width}"/></label>
          <label class="ly-metric"><span>画布高</span><input type="number" class="in-num" id="lyHInp" min="300" max="2400" step="20" value="${_builder.height}"/></label>
          <label class="ly-metric"><span>外边距</span><input type="number" class="in-num" id="lyMInp" min="4" max="64" value="${_builder.margin}"/></label>
          <label class="ly-metric"><span>面板间距</span><input type="number" class="in-num" id="lyGInp" min="4" max="64" value="${_builder.gutter}"/></label>
        </div>
      </div>
    </div>

    <div class="ly-pane-right">
      <div class="ly-block ly-panels-block">
        <div class="ly-block-hd">
          <span>当前画布面板 (${panels.length})</span>
          <div class="row" style="gap:4px;">
            <button type="button" class="btn-sm btn-xs" id="btnLyAddPanel">+ 增面板</button>
            <button type="button" class="btn-sm btn-xs" id="btnLyEqH" ${panels.length < 2 ? "disabled" : ""}>等高</button>
            <button type="button" class="btn-sm btn-xs" id="btnLyEqW" ${panels.length < 2 ? "disabled" : ""}>等宽</button>
            <button type="button" class="btn-sm btn-xs" id="btnLyReflow" ${panels.length ? "" : "disabled"}>统一边距</button>
          </div>
        </div>
        <div class="ly-panel-list">${panelRows}</div>
        ${panels.length ? `<div class="ly-switch-row" style="margin-top:4px;">
          <div class="set-item-txt"><strong>隐藏面板虚线框</strong><span>仅保留子图角标与内容，出版级清爽呈现</span></div>
          <label class="sfs-switch"><input type="checkbox" id="chkLyHideBorders" ${hideBorders ? "checked" : ""}/><span class="sfs-switch-track"></span></label>
        </div>` : ""}
      </div>

      <div class="ly-block ly-caption-block">
        <div class="ly-block-hd"><span>底部统一图注区</span></div>
        <div class="ly-switch-row">
          <div class="set-item-txt"><strong>启用底部图注</strong><span>在拼版下方保留统一排版的 Fig. 1 图注区</span></div>
          <label class="sfs-switch"><input type="checkbox" id="chkLyCapEnable" ${cap.enabled ? "checked" : ""}/><span class="sfs-switch-track"></span></label>
        </div>
        ${cap.enabled ? `
          <div class="ly-switch-row">
            <div class="set-item-txt"><strong>导出时包含图注</strong><span>关闭则仅预览，导出 SVG/PDF/PNG/PPTX 不带图注</span></div>
            <label class="sfs-switch"><input type="checkbox" id="chkLyCapExport" ${cap.includeInExport !== false ? "checked" : ""}/><span class="sfs-switch-track"></span></label>
          </div>
          <textarea class="in-area ly-cap-ta" id="lyCapText" rows="3" placeholder="例如：Fig. 1. 多面板实验对比结果：(a) 系统架构；(b) 性能曲线；(c) 消融分析。">${escAttr(cap.text || "")}</textarea>
          <div class="ly-metrics-grid">
            <label class="ly-metric"><span>图注字号 (px)</span><input type="number" class="in-num" id="lyCapFs" min="9" max="22" value="${Math.round(cap.fontSize || 12)}"/></label>
            <label class="ly-metric"><span>最小高度 (px)</span><input type="number" class="in-num" id="lyCapH" min="44" max="220" value="${Math.round(cap.height || 68)}"/></label>
          </div>` : ""}
      </div>
    </div>`;

  if (foot) {
    const showQuick = panels.length === 0 && otherFigs.length >= 1;
    foot.innerHTML = `<span class="sec-sub ly-foot-meta">${_builder.rows}×${_builder.cols} · ${_builder.cells.length} 个面板 · ${_builder.width} × ${_builder.height} px</span>
      <div class="row" style="gap:8px;">
        ${showQuick ? `<button type="button" class="btn-sm ai" data-ly-quick-stitch="1">一键把已有图稿拼入面板</button>` : ""}
        <button type="button" class="btn-sm" id="btnLyApplyNew">新建拼版画布</button>
        <button type="button" class="tb-btn primary" id="btnLyApplyCur">应用到当前画布</button>
      </div>`;
  }

  // Bind preset thumbnails
  host.querySelectorAll("[data-ly-preset]").forEach((btn) => {
    btn.onclick = () => {
      const p = PANEL_PRESETS.find((x) => x.id === btn.dataset.lyPreset);
      if (!p) return;
      _builder.presetId = p.id;
      _builder.rows = p.rows; _builder.cols = p.cols; _builder.width = p.w; _builder.height = p.h;
      _builder.cells = p.cells.map((c) => ({ ...c })); _builder.selCell = 0;
      renderLayoutModalBody();
    };
  });
  host.querySelectorAll("[data-ly-rows]").forEach((b) => { b.onclick = () => { _resetGridCells(Number(b.dataset.lyRows), _builder.cols); renderLayoutModalBody(); }; });
  host.querySelectorAll("[data-ly-cols]").forEach((b) => { b.onclick = () => { _resetGridCells(_builder.rows, Number(b.dataset.lyCols)); renderLayoutModalBody(); }; });
  host.querySelectorAll("[data-ly-lstyle]").forEach((b) => {
    b.onclick = () => {
      _builder.labelStyle = b.dataset.lyLstyle;
      if (panels.length) { pushHistory(); reindexPanels(sc, _builder.labelStyle); commitChange(); }
      renderLayoutModalBody();
    };
  });
  host.querySelectorAll("[data-ly-cell]").forEach((b) => { b.onclick = () => { _builder.selCell = Number(b.dataset.lyCell); renderLayoutModalBody(); }; });
  document.getElementById("btnLySpanRight")?.addEventListener("click", () => _spanCell("right"));
  document.getElementById("btnLySpanDown")?.addEventListener("click", () => _spanCell("down"));
  document.getElementById("btnLySplitCell")?.addEventListener("click", _splitCell);
  document.getElementById("lyWInp")?.addEventListener("change", (e) => { _builder.width = Math.max(360, Number(e.target.value) || 1080); renderLayoutModalBody(); });
  document.getElementById("lyHInp")?.addEventListener("change", (e) => { _builder.height = Math.max(300, Number(e.target.value) || 720); renderLayoutModalBody(); });
  document.getElementById("lyMInp")?.addEventListener("change", (e) => { _builder.margin = Math.max(4, Number(e.target.value) || 24); });
  document.getElementById("lyGInp")?.addEventListener("change", (e) => { _builder.gutter = Math.max(4, Number(e.target.value) || 18); });

  const runApply = async (preferNew) => {
    await applyCustomGridLayout(
      { ..._builder, title: `复合图 ${_builder.rows}×${_builder.cols}`, captionArea: { ..._builder.caption }, hideBorders: _builder.hideBorders },
      { preferNewCanvas: preferNew, createBlankFigure: _cb.createBlankFigure, fitViewport: _cb.fitViewport },
    );
    renderLayoutModalBody();
  };
  document.getElementById("btnLyApplyCur")?.addEventListener("click", () => runApply(false));
  document.getElementById("btnLyApplyNew")?.addEventListener("click", () => runApply(true));
  document.querySelectorAll("[data-ly-quick-stitch]").forEach((b) => { b.onclick = _quickStitchExistingFigures; });
  document.getElementById("chkLyHideBorders")?.addEventListener("change", (e) => {
    _builder.hideBorders = e.target.checked;
    pushHistory(); setPanelsBorderHidden(sc, _builder.hideBorders); commitChange();
  });

  // Panel container actions + custom figure picker dropdown for EVERY panel
  document.getElementById("btnLyAddPanel")?.addEventListener("click", addOnePanelAndReindex);
  document.getElementById("btnLyEqH")?.addEventListener("click", () => { equalizePanels("height", sc, fig); renderLayoutModalBody(); });
  document.getElementById("btnLyEqW")?.addEventListener("click", () => { equalizePanels("width", sc, fig); renderLayoutModalBody(); });
  document.getElementById("btnLyReflow")?.addEventListener("click", () => { equalizePanels("reflow", sc, fig, { margin: _builder.margin, gutter: _builder.gutter }); renderLayoutModalBody(); });
  host.querySelectorAll("[data-ly-putsel]").forEach((b) => {
    b.onclick = () => {
      const p = (sc.addedItems || []).find((x) => x.id === b.dataset.lyPutsel);
      if (!p) return;
      pushHistory();
      fitItemsIntoPanel(p, selNonPanel, sc, { fitMode: "contain" });
      reindexPanels(sc);
      commitChange();
      renderLayoutModalBody();
      showToast(`已将选中的 ${selNonPanel.length} 项放入面板 ${p.panelKey}`);
    };
  });
  host.querySelectorAll("[data-ly-putimg]").forEach((b) => { b.onclick = () => triggerUploadImageIntoPanel(b.dataset.lyPutimg); });
  host.querySelectorAll("[data-ly-figdrop]").forEach((el) => {
    const pid = el.dataset.lyFigdrop;
    const drop = mountCustomDropdown(el, {
      ariaLabel: "选择已有图稿放入面板", options: figOpts, value: "",
      onChange: async (srcFid) => {
        if (!srcFid) return;
        await importFigureIntoPanel(pid, srcFid);
        renderLayoutModalBody();
      },
    });
    if (drop) _panelDrops.push(drop);
  });
  host.querySelectorAll("[data-ly-clear]").forEach((b) => {
    b.onclick = () => { if (clearPanelContents(b.dataset.lyClear)) renderLayoutModalBody(); };
  });
  host.querySelectorAll("[data-ly-swap]").forEach((b) => { b.onclick = () => swapPanelOrder(b.dataset.lySwap, Number(b.dataset.dir)); });
  host.querySelectorAll("[data-ly-del]").forEach((b) => { b.onclick = () => deletePanelById(b.dataset.lyDel); });

  const ensureCap = () => {
    if (!sc.captionArea) sc.captionArea = { ..._builder.caption };
    return sc.captionArea;
  };
  document.getElementById("chkLyCapEnable")?.addEventListener("change", (e) => {
    pushHistory();
    const c = ensureCap(); c.enabled = e.target.checked; _builder.caption = { ...c };
    commitChange(); _cb.fitViewport(); renderLayoutModalBody();
  });
  document.getElementById("chkLyCapExport")?.addEventListener("change", (e) => {
    pushHistory();
    const c = ensureCap(); c.includeInExport = e.target.checked; _builder.caption = { ...c };
    commitChange();
    showToast(e.target.checked ? "导出将包含底部图注" : "导出将仅保留主图（不含图注）");
  });
  const capTa = document.getElementById("lyCapText");
  if (capTa) {
    bindImeGuard(capTa);
    capTa.addEventListener("input", () => { const c = ensureCap(); c.text = capTa.value; _builder.caption = { ...c }; commitChange(true); });
    capTa.addEventListener("change", () => commitChange(false));
  }
  document.getElementById("lyCapFs")?.addEventListener("change", (e) => {
    pushHistory(); const c = ensureCap(); c.fontSize = Math.max(9, Math.min(22, Number(e.target.value) || 12)); _builder.caption = { ...c }; commitChange();
  });
  document.getElementById("lyCapH")?.addEventListener("change", (e) => {
    pushHistory(); const c = ensureCap(); c.height = Math.max(44, Math.min(220, Number(e.target.value) || 68)); _builder.caption = { ...c }; commitChange();
  });
}

export function renderPanelInspectorBlock(it, fig) {
  if (!it?.isPanelContainer) return "";
  const sc = getScene(fig.id);
  const cnt = (it.panelContentIds || []).length;
  const statLbl = cnt ? (it.panelSourceName ? `已放：${it.panelSourceName}` : `已放 ${cnt} 项`) : "空面板";
  const otherCnt = (APP.payload?.figures || []).filter((f) => f.id !== fig.id).length;
  const hideBd = Boolean(sc?.panelMeta?.hideBorders);
  return `<div class="sec">
    <div class="sec-hd"><span>拼版面板 (${escAttr(formatPanelKey(it.panelOrder || 0, it.panelLabelStyle))})</span><span class="sec-sub">${escAttr(statLbl)}</span></div>
    ${otherCnt ? `<div id="inspPanFigDropHost"></div>` : ""}
    <div class="row">
      <button type="button" class="btn-sm" id="btnPanPutImg" style="flex:1;">导入图片 / SVG</button>
      ${cnt ? `<button type="button" class="btn-sm" id="btnPanClear">清空</button>` : ""}
      <button type="button" class="btn-sm" id="btnPanOpenComposer">拼版设置</button>
    </div>
    <div class="ly-switch-row">
      <span class="sec-sub">隐藏面板虚线框</span>
      <label class="sfs-switch"><input type="checkbox" id="chkInspHideBorders" ${hideBd ? "checked" : ""}/><span class="sfs-switch-track"></span></label>
    </div>
    <div class="grid-4">
      <button type="button" class="btn-sm btn-xs" id="btnPanPrev">前移</button>
      <button type="button" class="btn-sm btn-xs" id="btnPanNext">后移</button>
      <button type="button" class="btn-sm btn-xs" id="btnPanEqH">等高</button>
      <button type="button" class="btn-sm btn-xs" id="btnPanEqW">等宽</button>
    </div>
  </div>`;
}

export function bindPanelInspectorBlock(body, it, fig) {
  _inspPanelDrop?.destroy?.();
  _inspPanelDrop = null;
  if (!it?.isPanelContainer) return;
  const sc = getScene(fig.id);
  const dropHost = document.getElementById("inspPanFigDropHost");
  if (dropHost) {
    _inspPanelDrop = mountCustomDropdown(dropHost, {
      id: "inspPanFigDropBtn", ariaLabel: "选择已有图稿放入面板", options: _buildFigOptions(fig.id), value: "",
      onChange: async (srcFid) => { if (srcFid) await importFigureIntoPanel(it.id, srcFid); },
    });
  }
  document.getElementById("btnPanPutImg")?.addEventListener("click", () => triggerUploadImageIntoPanel(it.id));
  document.getElementById("btnPanClear")?.addEventListener("click", () => clearPanelContents(it.id));
  document.getElementById("btnPanOpenComposer")?.addEventListener("click", openLayoutModal);
  document.getElementById("chkInspHideBorders")?.addEventListener("change", (e) => {
    pushHistory(); setPanelsBorderHidden(sc, e.target.checked); commitChange();
  });
  document.getElementById("btnPanPrev")?.addEventListener("click", () => swapPanelOrder(it.id, -1));
  document.getElementById("btnPanNext")?.addEventListener("click", () => swapPanelOrder(it.id, 1));
  document.getElementById("btnPanEqH")?.addEventListener("click", () => equalizePanels("height", sc, fig));
  document.getElementById("btnPanEqW")?.addEventListener("click", () => equalizePanels("width", sc, fig));
}

export function initPanelComposer() {
  document.getElementById("btnCloseLayout")?.addEventListener("click", closeLayoutModal);
  document.getElementById("layoutModal")?.addEventListener("click", (e) => { if (e.target.id === "layoutModal") closeLayoutModal(); });
}
