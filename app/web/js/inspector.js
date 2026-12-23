/* Right WPS Format Inspector: Independent Fill/Stroke/Dual-Gradient, Document Color Replacer, Text/Chart/3D & Layers */

import { CANVAS_STYLES, CONNECTOR_STYLES, DASH_OPTIONS, FONT_FAMILIES, GLOBAL_PALETTES, MARKER_OPTIONS, PLATE_STYLES, SHAPES_CATALOG } from "/js/catalogs.js";
import { insertAutoSubfigBadge, openChartModal } from "/js/chart-modal.js";
import { extractDocumentColors, openColorStudio, renderColorChipHtml, replaceDocumentColor } from "/js/color-studio.js";
import { renderLayersTab } from "/js/inspector-layers.js";
import { openMathModal } from "/js/math-modal.js";
import { APP, bindImeGuard, commitChange, escAttr, findGroupOf, findItem, getBc, getCurFig, getScene, isLocked, pushHistory, showToast } from "/js/state.js";
import { getSlotCandidates, keyWhiteDataUri } from "/js/svg-shapes.js";
import { alignDistributeSelected, canExplodeBlock, deleteSelected, duplicateSelected, explodeSelectedBlock, groupSelected, nudgeZOrder, toggleLockSelected, ungroupSelected } from "/js/wps-commands.js";

const LOCK_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7"/></svg>`;
const UNLOCK_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 4.6-1.3"/></svg>`;

let _toggleAiDrawer = () => {};
export function registerInspectorCallbacks(cbs) {
  if (cbs.toggleAiDrawer) _toggleAiDrawer = cbs.toggleAiDrawer;
}

function renderZRow() {
  return `<div class="grid-4"><button type="button" class="btn-sm" data-z="front">置顶</button><button type="button" class="btn-sm" data-z="up">上移</button><button type="button" class="btn-sm" data-z="down">下移</button><button type="button" class="btn-sm" data-z="back">置底</button></div>`;
}

export function renderSidebar() {
  document.querySelectorAll("[data-stab]").forEach((t) => {
    const isAct = t.dataset.stab === APP.sideTab;
    t.classList.toggle("active", isAct);
    t.setAttribute("aria-selected", String(isAct));
  });
  const body = document.getElementById("sideBody");
  const fig = getCurFig();
  if (!body || !fig) { if (body) body.innerHTML = ""; return; }
  if (APP.sideTab === "props") renderPropsTab(body, fig);
  else renderLayersTab(body, fig, renderSidebar);
}

function renderPropsTab(body, fig) {
  const sc = getScene(fig.id);

  // 1. Nothing selected -> WPS Page Design, Custom Canvas Color, Academic Palettes & Document Color Batch Replace
  if (!APP.selectedIds.length) {
    const docCols = extractDocumentColors(12);
    const curBg = sc.canvasBgHex || (CANVAS_STYLES.find((c) => c.id === sc.canvasBgId)?.bg || "#FFFFFF");
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>页面背景与纸底</span><button type="button" class="btn-sm btn-xs ${sc.canvasTransparent ? "active" : ""}" id="btnSideTransBg">透明底</button></div>
        ${renderColorChipHtml("btnSideBgHex", sc.canvasTransparent ? "" : curBg, "自定义底色")}
        <div class="style-grid">${CANVAS_STYLES.map((c) => `<button type="button" class="st-card ${!sc.canvasBgHex && !sc.canvasTransparent && sc.canvasBgId === c.id ? "active" : ""}" data-cbg="${c.id}"><div class="st-thumb">${c.thumb}</div><div class="st-name">${c.name}</div></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>学术主题配色</span></div>
        <div class="style-grid">${GLOBAL_PALETTES.map((p) => `<button type="button" class="st-card ${sc.paletteId === p.id ? "active" : ""}" data-pal="${p.id}"><div class="st-thumb"><svg viewBox="0 0 80 34"><rect x="4" y="5" width="21" height="24" rx="3" fill="${p.dots[0]}"/><rect x="30" y="5" width="21" height="24" rx="3" fill="${p.dots[1]}"/><rect x="56" y="5" width="20" height="24" rx="3" fill="${p.dots[2]}"/></svg></div><div class="st-name">${p.name}</div></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>本图已用色（点击批量换色）</span><span class="sec-sub">${docCols.length} 色</span></div>
        <div class="doc-color-grid">${docCols.length
          ? docCols.map((d) => `<button type="button" class="doc-sw" data-docrep="${d.hex}" data-color-trigger="1" aria-label="批量替换 ${d.hex}"><span class="doc-sw-dot" style="background:${d.hex}"></span><span>${d.hex.slice(1)}</span></button>`).join("")
          : `<span class="sec-sub">暂未检测到可替换颜色</span>`}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>科研快捷构件</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnQuickChart" style="flex:1;">数据图表</button>
          <button type="button" class="btn-sm" id="btnQuickFormula" style="flex:1;">公式</button>
          <button type="button" class="btn-sm" id="btnQuickSubfig" style="flex:1;">标号 (a)</button>
        </div>
      </div>`;

    document.getElementById("btnSideTransBg").onclick = () => { pushHistory(); sc.canvasTransparent = !sc.canvasTransparent; commitChange(); };
    document.getElementById("btnSideBgHex").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "自定义画布背景色", hex: curBg, allowNone: true,
      onApply: (hex) => { pushHistory(); sc.canvasTransparent = !hex; sc.canvasBgHex = hex || ""; commitChange(); },
    });
    body.querySelectorAll("[data-cbg]").forEach((el) => el.onclick = () => {
      pushHistory(); sc.canvasBgId = el.dataset.cbg; sc.canvasBgHex = ""; sc.canvasTransparent = false; commitChange();
    });
    body.querySelectorAll("[data-pal]").forEach((el) => el.onclick = () => { pushHistory(); sc.paletteId = el.dataset.pal; commitChange(); });
    body.querySelectorAll("[data-docrep]").forEach((btn) => btn.onclick = (e) => {
      const fromHex = btn.dataset.docrep;
      openColorStudio(e.currentTarget, {
        title: `批量替换 ${fromHex} 为...`, hex: fromHex,
        onApply: (toHex) => { if (toHex) replaceDocumentColor(fromHex, toHex); },
      });
    });
    document.getElementById("btnQuickChart").onclick = () => openChartModal(null);
    document.getElementById("btnQuickFormula").onclick = () => openMathModal(null);
    document.getElementById("btnQuickSubfig").onclick = () => insertAutoSubfigBadge();
    return;
  }

  // 2. Multi-selection -> 8-Way Align + Distribute + Group + Unified Fill/Stroke Color
  if (APP.selectedIds.length > 1) {
    const hasGrp = APP.selectedIds.some((id) => findGroupOf(id));
    body.innerHTML = `
      <div class="sel-header"><span class="sel-pill p-group">多选</span><span class="sel-name">已选 ${APP.selectedIds.length} 项</span></div>
      <div class="sec">
        <div class="sec-hd"><span>对齐与分布</span></div>
        <div class="seg"><button type="button" data-al="left">左对齐</button><button type="button" data-al="hcenter">水平居中</button><button type="button" data-al="right">右对齐</button></div>
        <div class="seg"><button type="button" data-al="top">顶对齐</button><button type="button" data-al="vcenter">垂直居中</button><button type="button" data-al="bottom">底对齐</button></div>
        <div class="row"><button type="button" class="btn-sm" data-al="distribute_h" style="flex:1;">横向等距</button><button type="button" class="btn-sm" data-al="distribute_v" style="flex:1;">纵向等距</button></div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>组合与层级</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnDoGrp" style="flex:1;">成组</button>
          ${hasGrp ? `<button type="button" class="btn-sm" id="btnDoUngrp" style="flex:1;">解组</button>` : ""}
          <button type="button" class="btn-sm" id="btnBatchLock" style="flex:0.8;">${LOCK_SVG} 锁</button>
        </div>
        ${renderZRow()}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>批量着色</span></div>
        ${renderColorChipHtml("btnBatchFill", "#1D4ED8", "统一填充色")}
        ${renderColorChipHtml("btnBatchStroke", "#1D4ED8", "统一描边色")}
      </div>
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm ai" id="btnBatchAi" style="flex:1.2;">交给 AI</button>
          <button type="button" class="btn-sm danger" id="btnBatchDel" style="flex:0.8;">删除</button>
        </div>
      </div>`;
    body.querySelectorAll("[data-al]").forEach((b) => b.onclick = () => alignDistributeSelected(b.dataset.al));
    document.getElementById("btnDoGrp").onclick = groupSelected;
    document.getElementById("btnDoUngrp")?.addEventListener("click", ungroupSelected);
    document.getElementById("btnBatchLock").onclick = toggleLockSelected;
    bindZRow(body);
    document.getElementById("btnBatchFill").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "统一填充色", hex: "#1D4ED8",
      onApply: (hex) => {
        pushHistory();
        for (const id of APP.selectedIds) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (!it) continue;
          if (it.isAdded) { it.fillHex = hex; if (it.kind === "text") it.colorHex = hex; }
          else if (!it.isAiRegion) getBc(fig.id, id).colorHex = hex;
        }
        commitChange();
      },
    });
    document.getElementById("btnBatchStroke").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "统一描边色", hex: "#1D4ED8",
      onApply: (hex) => {
        pushHistory();
        for (const id of APP.selectedIds) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (!it) continue;
          if (it.isAdded) { it.strokeHex = hex; if (it.addType === "connector") it.colorHex = hex; }
          else if (!it.isAiRegion) getBc(fig.id, id).strokeHex = hex;
        }
        commitChange();
      },
    });
    document.getElementById("btnBatchAi").onclick = () => { _toggleAiDrawer(true); document.getElementById("aiPromptInput")?.focus(); };
    document.getElementById("btnBatchDel").onclick = deleteSelected;
    return;
  }

  // 3. Single item selected
  const id = APP.selectedIds[0];
  const it = findItem(id, fig);
  if (!it) { APP.selectedIds = []; renderPropsTab(body, fig); return; }
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
  const locked = isLocked(id, fig);
  const pillMap = {
    text: ["文字", "p-text"], formula: ["公式", "p-text"], connector: ["连线", "p-arrow"],
    plate: ["底框", ""], asset3d: ["3D件", ""], region: ["AI区", "p-group"], microplot: ["图表", "p-group"],
  };
  const [pLabel, pCls] = pillMap[it.kind] || ["图形", ""];
  const hdr = `<div class="sel-header">
    <span class="sel-pill ${pCls}">${pLabel}</span>
    <span class="sel-name">${escAttr(it.label || it.text || id)}</span>
    <button type="button" class="btn-sm btn-xs ${locked ? "active" : ""}" id="btnTogLock" aria-label="${locked ? "解锁" : "锁定"}">${locked ? LOCK_SVG : UNLOCK_SVG}</button>
    ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="btn-sm btn-xs" id="btnResetOne">还原</button>` : ""}
  </div>`;

  // --- C0: VECTOR MATH FORMULA ---
  if (it.addType === "formula") {
    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>WPS 数学公式</span><span class="sec-sub">双击画布重编</span></div>
        <div class="formula-code-box">${escAttr(it.latex || "")}</div>
        <div class="row">
          <button type="button" class="btn-sm active" id="pEditFormula" style="flex:1;">编辑公式</button>
          <button type="button" class="btn-sm ${it.whiteBg !== false ? "active" : ""}" id="pFormulaBg" style="flex:1;">白底挡线</button>
        </div>
      </div>
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        <div class="row"><button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button><button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button></div>
      </div>`;
    bindHdrActions(fig, it); bindZRow(body);
    document.getElementById("pEditFormula").onclick = () => openMathModal(it);
    document.getElementById("pFormulaBg").onclick = () => { pushHistory(); it.whiteBg = it.whiteBg === false; commitChange(); };
    document.getElementById("pDup").onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C0b: SCIENTIFIC DATA CHART ---
  if (it.addType === "chart") {
    body.innerHTML = hdr + `<div class="sec"><div class="sec-hd"><span>科研数据图表</span><span class="sec-sub">双击改数据</span></div><button type="button" class="btn-sm active" id="pEditChart" style="width:100%;">编辑图表数据与配色</button><div class="row"><button type="button" class="btn-sm ${it.whiteBg !== false ? "active" : ""}" id="pChartBg" style="flex:1;">白底卡片</button><button type="button" class="btn-sm ${it.cardBorder !== false ? "active" : ""}" id="pChartBorder" style="flex:1;">细边框</button></div>${renderZRow()}<div class="row"><button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button><button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button></div></div>`;
    bindHdrActions(fig, it); bindZRow(body);
    document.getElementById("pEditChart").onclick = () => openChartModal(it);
    document.getElementById("pChartBg").onclick = () => { pushHistory(); it.whiteBg = it.whiteBg === false; commitChange(); };
    document.getElementById("pChartBorder").onclick = () => { pushHistory(); it.cardBorder = it.cardBorder === false; commitChange(); };
    document.getElementById("pDup").onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C1: RICH TEXTBOX (Independent Text Color + Box Fill + Box Stroke) ---
  if (it.kind === "text") {
    const target = it.isAdded ? it : bc;
    const val = it.isAdded ? it.text : (bc.textEdit != null ? bc.textEdit : (it.origText || it.label));
    const ff = target.fontFamily || FONT_FAMILIES[0].id;
    const col = target.colorHex || (it.isAdded ? "#0F172A" : "");
    const bOn = it.isAdded ? Boolean(it.bold) : Boolean(bc.boldToggle);
    const iOn = it.isAdded ? Boolean(it.italic) : Boolean(bc.italicToggle);
    const uOn = it.isAdded ? Boolean(it.underline) : Boolean(bc.underlineToggle);
    const hOn = Boolean(target.whiteHalo);
    const boxOn = Boolean(target.boxFill || target.boxStroke);
    const rot = target.rotate || 0;

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>文本内容</span><span class="sec-sub">双击画布直改</span></div>
        <textarea class="in-area" id="pText" style="min-height:50px;">${escAttr(val)}</textarea>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>字体与排版</span></div>
        <select class="in-sel" id="pFont" aria-label="选择字体">${FONT_FAMILIES.map((f) => `<option value="${escAttr(f.id)}" ${ff === f.id ? "selected" : ""}>${f.name}</option>`).join("")}</select>
        <div class="row">
          <button type="button" class="btn-sm" id="pFsDn" style="flex:1;">A−</button>
          <button type="button" class="btn-sm" id="pFsUp" style="flex:1;">A+</button>
          <button type="button" class="btn-sm ${bOn ? "active" : ""}" id="pBold" style="flex:0.8;" aria-label="加粗"><b>B</b></button>
          <button type="button" class="btn-sm ${iOn ? "active" : ""}" id="pItalic" style="flex:0.8;" aria-label="斜体"><i>I</i></button>
          <button type="button" class="btn-sm ${uOn ? "active" : ""}" id="pUnder" style="flex:0.8;" aria-label="下划线"><u>U</u></button>
        </div>
        <div class="seg"><button type="button" data-ta="start">左对齐</button><button type="button" data-ta="middle">居中</button><button type="button" data-ta="end">右对齐</button></div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>文字与底框颜色</span></div>
        ${renderColorChipHtml("pTextColorBtn", col, "文字颜色")}
        <div class="row">
          <button type="button" class="btn-sm ${hOn ? "active" : ""}" id="pHalo" style="flex:1;">挡线白底</button>
          <button type="button" class="btn-sm ${boxOn ? "active" : ""}" id="pBoxToggle" style="flex:1;">文本框底框</button>
        </div>
        ${boxOn ? `${renderColorChipHtml("pBoxFillBtn", target.boxFill || "#FFFFFF", "底框填充")}${renderColorChipHtml("pBoxStrokeBtn", target.boxStroke || "", "底框描边")}` : ""}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>方向与层级</span></div>
        <div class="seg"><button type="button" data-rot="-90" class="${rot === -90 ? "active" : ""}">-90°</button><button type="button" data-rot="0" class="${rot === 0 ? "active" : ""}">水平</button><button type="button" data-rot="90" class="${rot === 90 ? "active" : ""}">+90°</button></div>
        ${renderZRow()}
        <div class="row"><button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button><button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button></div>
      </div>`;
    bindHdrActions(fig, it); bindZRow(body);
    const pt = document.getElementById("pText"); bindImeGuard(pt);
    pt.oninput = (e) => {
      if (!e.target._hp) { pushHistory(); e.target._hp = true; }
      if (it.isAdded) { it.text = e.target.value; it.label = e.target.value.slice(0, 16) || "文本框"; } else bc.textEdit = e.target.value;
      commitChange(true);
    };
    document.getElementById("pFont").onchange = (e) => { pushHistory(); target.fontFamily = e.target.value; commitChange(); };
    document.getElementById("pFsDn").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.max(8, (it.fontSize || 13) - 1); else bc.fontDelta = (bc.fontDelta || 0) - 1; commitChange(); };
    document.getElementById("pFsUp").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.min(44, (it.fontSize || 13) + 1); else bc.fontDelta = (bc.fontDelta || 0) + 1; commitChange(); };
    document.getElementById("pBold").onclick = () => { pushHistory(); if (it.isAdded) it.bold = !it.bold; else bc.boldToggle = !bc.boldToggle; commitChange(); };
    document.getElementById("pItalic").onclick = () => { pushHistory(); if (it.isAdded) it.italic = !it.italic; else bc.italicToggle = !bc.italicToggle; commitChange(); };
    document.getElementById("pUnder").onclick = () => { pushHistory(); if (it.isAdded) it.underline = !it.underline; else bc.underlineToggle = !bc.underlineToggle; commitChange(); };
    document.getElementById("pHalo").onclick = () => { pushHistory(); target.whiteHalo = !target.whiteHalo; commitChange(); };
    document.getElementById("pBoxToggle").onclick = () => {
      pushHistory();
      if (target.boxFill || target.boxStroke) { target.boxFill = ""; target.boxStroke = ""; }
      else { target.boxFill = "#FFFFFF"; target.boxStroke = "#94A3B8"; }
      commitChange();
    };
    document.getElementById("pTextColorBtn").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "文字颜色", hex: col || "#0F172A", allowNone: !it.isAdded,
      onApply: (hex) => { pushHistory(); target.colorHex = hex || (it.isAdded ? "#0F172A" : ""); commitChange(); },
    });
    document.getElementById("pBoxFillBtn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "底框填充色", hex: target.boxFill || "#FFFFFF", allowNone: true,
      onApply: (hex) => { pushHistory(); target.boxFill = hex; commitChange(); },
    }));
    document.getElementById("pBoxStrokeBtn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "底框描边色", hex: target.boxStroke || "#94A3B8", allowNone: true,
      onApply: (hex) => { pushHistory(); target.boxStroke = hex; commitChange(); },
    }));
    body.querySelectorAll("[data-ta]").forEach((b) => b.onclick = () => { pushHistory(); target.textAlign = b.dataset.ta; commitChange(); });
    body.querySelectorAll("[data-rot]").forEach((b) => b.onclick = () => { pushHistory(); target.rotate = Number(b.dataset.rot); commitChange(); });
    document.getElementById("pDup").onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C2: CONNECTOR / ARROW ---
  if (it.kind === "connector" && it.addType !== "raw_svg") {
    const target = it.isAdded ? it : bc;
    const dash = target.strokeDash || "none";
    const lw = target.strokeWidth || (it.isAdded ? 2 : 1.8);
    const col = target.colorHex || (it.isAdded ? "#2563EB" : "");
    const sm = target.startMarker || (it.isAdded ? "none" : "keep");
    const em = target.endMarker || (it.isAdded ? "arrow" : "keep");

    body.innerHTML = hdr + `
      ${it.isAdded ? `<div class="sec"><div class="sec-hd"><span>连线形态</span></div><select class="in-sel" id="pConnStyle" aria-label="选择连线形态">${CONNECTOR_STYLES.map((c) => `<option value="${c.id}" ${it.connStyle === c.id ? "selected" : ""}>${c.name}</option>`).join("")}</select></div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>线条颜色与粗细</span></div>
        ${renderColorChipHtml("pConnColorBtn", col, "线条颜色")}
        <div class="seg">${DASH_OPTIONS.map((d) => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
        <div class="slider-row"><label for="pLw">线宽</label><input type="range" id="pLw" min="0.5" max="6" step="0.2" value="${lw}"/><span class="val">${Number(lw).toFixed(1)}px</span></div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>起止箭头端点</span></div>
        <div class="grid-2">
          <div><div class="sec-sub" style="margin-bottom:3px;">起点</div><select class="in-sel" id="pStartMk" aria-label="起点">${MARKER_OPTIONS.map((m) => `<option value="${m.id}" ${sm === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
          <div><div class="sec-sub" style="margin-bottom:3px;">终点</div><select class="in-sel" id="pEndMk" aria-label="终点">${MARKER_OPTIONS.map((m) => `<option value="${m.id}" ${em === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
        </div>
      </div>
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        <div class="row">${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}<button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button></div>
      </div>`;
    bindHdrActions(fig, it); bindZRow(body);
    document.getElementById("pConnStyle")?.addEventListener("change", (e) => { pushHistory(); it.connStyle = e.target.value; commitChange(); });
    document.getElementById("pConnColorBtn").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "连线颜色", hex: col || "#2563EB",
      onApply: (hex) => { pushHistory(); target.colorHex = hex || "#2563EB"; commitChange(); },
    });
    body.querySelectorAll("[data-dash]").forEach((b) => b.onclick = () => { pushHistory(); target.strokeDash = b.dataset.dash; commitChange(); });
    document.getElementById("pLw").oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } target.strokeWidth = parseFloat(e.target.value); e.target.nextElementSibling.textContent = `${target.strokeWidth.toFixed(1)}px`; commitChange(true); };
    document.getElementById("pStartMk").onchange = (e) => { pushHistory(); target.startMarker = e.target.value; commitChange(); };
    document.getElementById("pEndMk").onchange = (e) => { pushHistory(); target.endMarker = e.target.value; commitChange(); };
    document.getElementById("pDup")?.addEventListener("click", () => duplicateSelected(true));
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C3: SHAPE OR ORIGINAL PLATE (Independent Fill, Dual-Color Multi-Angle Gradient, Independent Stroke, Inner Text) ---
  if (it.addType === "shape" || it.kind === "plate") {
    const target = it.isAdded ? it : bc;
    const fillHex = it.isAdded ? (it.fillHex || "#2563EB") : (bc.colorHex || "");
    const fillHex2 = target.fillHex2 || "#0F766E";
    const fillMode = target.fillMode || (target.gradient ? "gradient" : ((target.fillOpacity ?? 0.14) <= 0.005 ? "none" : "solid"));
    const gradAng = target.gradAngle ?? 90;
    const fOp = Math.round((target.fillOpacity ?? (it.isAdded ? 0.14 : 0.24)) * 100);
    const strokeHex = target.strokeHex || (it.isAdded ? "#2563EB" : (bc.colorHex || ""));
    const strokeOff = target.strokeMode === "none";
    const sw = target.strokeWidth || 1.6;
    const rx = target.rx ?? (it.isAdded ? 8 : 6);
    const dash = target.strokeDash || "none";
    const canExp = !it.isAdded && !locked && canExplodeBlock(it.id);

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>${it.isAdded ? "形状样式" : "底框风格"}</span></div>
        ${it.isAdded
          ? `<select class="in-sel" id="pShpType" aria-label="切换形状">${SHAPES_CATALOG.map((s) => `<option value="${s.id}" ${it.shapeType === s.id ? "selected" : ""}>${s.name}</option>`).join("")}</select>`
          : `<div class="grid-2">${PLATE_STYLES.map((ps) => `<button type="button" class="btn-sm ${(bc.styleId || "keep") === ps.id ? "active" : ""}" data-ps="${ps.id}">${ps.name}</button>`).join("")}</div>`}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>填充（支持纯色与双色渐变）</span></div>
        <div class="seg">
          <button type="button" data-fmode="none" class="${fillMode === "none" ? "active" : ""}">无填充</button>
          <button type="button" data-fmode="solid" class="${fillMode === "solid" ? "active" : ""}">纯色</button>
          <button type="button" data-fmode="gradient" class="${fillMode === "gradient" ? "active" : ""}">双色渐变</button>
        </div>
        ${fillMode !== "none" ? `
          ${renderColorChipHtml("pFill1Btn", fillHex, fillMode === "gradient" ? "起点色" : "填充色", { alpha: fOp / 100 })}
          ${fillMode === "gradient" ? `
            <div class="row">
              <div style="flex:1;">${renderColorChipHtml("pFill2Btn", fillHex2, "终点色")}</div>
              <button type="button" class="btn-sm btn-xs" id="pSwapGrad" aria-label="互换渐变方向">⇄</button>
            </div>
            <div class="seg">${[[0, "0°"], [45, "45°"], [90, "90°"], [135, "135°"], ["radial", "径向"]].map(([v, lb]) => `<button type="button" data-gang="${v}" class="${String(gradAng) === String(v) ? "active" : ""}">${lb}</button>`).join("")}</div>
          ` : ""}
          <div class="slider-row"><label for="pOp">不透明</label><input type="range" id="pOp" min="0" max="100" step="5" value="${fOp}"/><span class="val">${fOp}%</span></div>
        ` : ""}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>线条与边框（独立于填充）</span><button type="button" class="btn-sm btn-xs ${strokeOff ? "active" : ""}" id="pNoStroke">无描边</button></div>
        ${!strokeOff ? `
          ${renderColorChipHtml("pStrokeBtn", strokeHex, "描边颜色")}
          <div class="slider-row"><label for="pSw">线宽</label><input type="range" id="pSw" min="0.5" max="6" step="0.2" value="${sw}"/><span class="val">${Number(sw).toFixed(1)}px</span></div>
          <div class="seg">${DASH_OPTIONS.slice(0, 4).map((d) => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
        ` : ""}
        <div class="slider-row"><label for="pRx">圆角</label><input type="range" id="pRx" min="0" max="24" step="2" value="${rx}"/><span class="val">${rx}px</span></div>
      </div>
      ${it.isAdded ? `<div class="sec">
        <div class="sec-hd"><span>形状内文字与尺寸</span><span class="sec-sub">双击形状直改</span></div>
        <input type="text" class="in-text" id="pShapeTxt" value="${escAttr(it.innerText || "")}" placeholder="在形状中央显示文字..."/>
        ${it.innerText ? renderColorChipHtml("pShapeTxtCol", it.textColor || "#0F172A", "文字颜色") : ""}
        <div class="grid-2">
          <div class="num-field"><span>W</span><input type="number" class="in-num" id="pW" value="${Math.round(it.w)}" aria-label="宽度"/></div>
          <div class="num-field"><span>H</span><input type="number" class="in-num" id="pH" value="${Math.round(it.h)}" aria-label="高度"/></div>
        </div>
      </div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>层级顺序</span></div>
        ${renderZRow()}
        ${canExp ? `<button type="button" class="btn-sm ai btn-full" id="pExplode">打散为独立小零件</button>` : ""}
        <div class="row">${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}<button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button></div>
      </div>`;
    bindHdrActions(fig, it); bindZRow(body);
    document.getElementById("pShpType")?.addEventListener("change", (e) => { pushHistory(); it.shapeType = e.target.value; commitChange(); });
    body.querySelectorAll("[data-ps]").forEach((b) => b.onclick = () => { pushHistory(); bc.styleId = b.dataset.ps; commitChange(); });
    body.querySelectorAll("[data-fmode]").forEach((b) => b.onclick = () => {
      pushHistory();
      target.fillMode = b.dataset.fmode;
      target.gradient = b.dataset.fmode === "gradient";
      if (b.dataset.fmode !== "none" && (target.fillOpacity ?? 0) <= 0.01) target.fillOpacity = 0.2;
      if (b.dataset.fmode === "gradient" && !target.fillHex2) target.fillHex2 = "#0F766E";
      commitChange();
    });
    document.getElementById("pFill1Btn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: fillMode === "gradient" ? "渐变起点色" : "填充颜色", hex: fillHex || "#2563EB", allowAlpha: true, alpha: fOp / 100,
      onLive: (hex, a) => { if (it.isAdded) it.fillHex = hex; else bc.colorHex = hex; target.fillOpacity = a; commitChange(true); },
      onApply: (hex, a) => { pushHistory(); if (it.isAdded) it.fillHex = hex; else bc.colorHex = hex; target.fillOpacity = a; commitChange(); },
    }));
    document.getElementById("pFill2Btn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "渐变终点色", hex: fillHex2,
      onApply: (hex) => { pushHistory(); target.fillHex2 = hex; commitChange(); },
    }));
    document.getElementById("pSwapGrad")?.addEventListener("click", () => {
      pushHistory();
      const c1 = it.isAdded ? (it.fillHex || "#2563EB") : (bc.colorHex || "#2563EB");
      const c2 = target.fillHex2 || "#0F766E";
      if (it.isAdded) it.fillHex = c2; else bc.colorHex = c2;
      target.fillHex2 = c1; commitChange();
    });
    body.querySelectorAll("[data-gang]").forEach((b) => b.onclick = () => { pushHistory(); target.gradAngle = b.dataset.gang === "radial" ? "radial" : Number(b.dataset.gang); commitChange(); });
    document.getElementById("pOp")?.addEventListener("input", (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } target.fillOpacity = parseInt(e.target.value, 10) / 100; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); });
    document.getElementById("pNoStroke").onclick = () => { pushHistory(); target.strokeMode = strokeOff ? "solid" : "none"; commitChange(); };
    document.getElementById("pStrokeBtn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "边框描边色", hex: strokeHex || "#2563EB",
      onApply: (hex) => { pushHistory(); target.strokeHex = hex; target.strokeMode = "solid"; commitChange(); },
    }));
    document.getElementById("pSw")?.addEventListener("input", (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } target.strokeWidth = parseFloat(e.target.value); e.target.nextElementSibling.textContent = `${target.strokeWidth.toFixed(1)}px`; commitChange(true); });
    document.getElementById("pRx").oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } target.rx = parseInt(e.target.value, 10); e.target.nextElementSibling.textContent = `${target.rx}px`; commitChange(true); };
    body.querySelectorAll("[data-dash]").forEach((b) => b.onclick = () => { pushHistory(); target.strokeDash = b.dataset.dash; commitChange(); });
    const stx = document.getElementById("pShapeTxt");
    if (stx) { bindImeGuard(stx); stx.oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } it.innerText = e.target.value; commitChange(true); }; }
    document.getElementById("pShapeTxtCol")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "形状文字颜色", hex: it.textColor || "#0F172A",
      onApply: (hex) => { pushHistory(); it.textColor = hex; commitChange(); },
    }));
    const pw = document.getElementById("pW"), ph = document.getElementById("pH");
    if (pw) pw.onchange = () => { pushHistory(); it.w = Math.max(12, Number(pw.value) || it.w); commitChange(); };
    if (ph) ph.onchange = () => { pushHistory(); it.h = Math.max(12, Number(ph.value) || it.h); commitChange(); };
    document.getElementById("pExplode")?.addEventListener("click", () => explodeSelectedBlock(it.id));
    document.getElementById("pDup")?.addEventListener("click", () => duplicateSelected(true));
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C4: 3D / GRAPHIC / MICROPLOT / EXPLODED PART / AI REGION ---
  const isRaw = it.addType === "raw_svg";
  const cands = isRaw ? [] : getSlotCandidates(it);
  const domNode = document.querySelector(`.svg-atom[data-bid="${it.id}"]`);
  const hasImg = Boolean(domNode && domNode.querySelector("image"));
  const scPct = Math.round((isRaw ? (it.scale || 1) : (bc ? bc.scale || 1 : 1)) * 100);
  const opPct = Math.round((isRaw ? (it.opacity ?? 1) : (bc ? (bc.opacity ?? 1) : 1)) * 100);
  const canExp = !it.isAdded && !it.isAiRegion && !locked && canExplodeBlock(it.id);

  body.innerHTML = hdr + `
    ${!it.isAiRegion ? `${!isRaw ? `<div class="sec">
      <div class="sec-hd"><span>换图${cands.length ? `（${cands.length}）` : ""}</span><div class="row"><button type="button" class="btn-sm btn-xs" id="btnUpLocal">+ 传图</button>${bc && (bc.assetId || bc.customAssetUri) ? `<button type="button" class="btn-sm btn-xs" id="btnClrSwap">还原</button>` : ""}</div></div>
      ${cands.length ? `<div class="swap-grid">${cands.map((c) => `<button type="button" class="swap-card ${bc && bc.assetId === c.id && !bc.customAssetUri ? "active" : ""}" data-aid="${escAttr(c.id)}" data-aname="${escAttr(c.aname)}"><div class="swap-thumb">${c.preview}</div><div class="swap-lbl">${escAttr(c.label)}</div></button>`).join("")}</div>` : ""}
    </div>` : ""}
    ${canExp ? `<div class="sec"><button type="button" class="btn-sm ai btn-full" id="pExplode">打散为独立小零件</button></div>` : ""}
    <div class="sec">
      <div class="sec-hd"><span>大小与层级</span></div>
      <div class="slider-row"><label for="pScale">缩放</label><input type="range" id="pScale" min="40" max="200" step="5" value="${scPct}"/><span class="val">${scPct}%</span></div>
      <div class="slider-row"><label for="pOp">不透明</label><input type="range" id="pOp" min="20" max="100" step="5" value="${opPct}"/><span class="val">${opPct}%</span></div>
      ${!isRaw ? `<button type="button" class="btn-sm ${bc && bc.flipX ? "active" : ""}" id="pFlip">水平翻转</button>` : ""}
      ${renderZRow()}
    </div>
    ${hasImg && !isRaw ? `<div class="sec"><div class="sec-hd"><span>图像调节</span></div>
      <div class="seg"><button type="button" data-tone="orig" class="${bc.rasterTone === "orig" ? "active" : ""}">原图</button><button type="button" data-tone="bright" class="${bc.rasterTone === "bright" ? "active" : ""}">清透</button><button type="button" data-tone="clay" class="${bc.rasterTone === "clay" ? "active" : ""}">灰模</button><button type="button" data-tone="crisp" class="${bc.rasterTone === "crisp" ? "active" : ""}">锐利</button></div>
      <button type="button" class="btn-sm" id="pKeyWhite">一键去白底</button>
    </div>` : `<div class="sec"><div class="sec-hd"><span>独立填充与描边</span></div>
      ${renderColorChipHtml("pVecFillBtn", (isRaw ? it.colorHex : bc?.colorHex) || "", "填充色")}
      ${renderColorChipHtml("pVecStrokeBtn", (isRaw ? it.strokeHex : bc?.strokeHex) || "", "描边色")}
    </div>`}` : ""}
    <div class="sec"><div class="row"><button type="button" class="btn-sm ai" id="pAskAi" style="flex:1.2;">交给 AI</button><button type="button" class="btn-sm danger" id="pDel" style="flex:0.8;">删除</button></div></div>`;

  bindHdrActions(fig, it); bindZRow(body);
  body.querySelectorAll("[data-aid]").forEach((c) => c.onclick = () => { pushHistory(); bc.assetId = c.dataset.aid; bc.assetName = c.dataset.aname; bc.customAssetUri = ""; commitChange(); });
  document.getElementById("btnClrSwap")?.addEventListener("click", () => { pushHistory(); bc.assetId = ""; bc.assetName = ""; bc.customAssetUri = ""; commitChange(); });
  document.getElementById("btnUpLocal")?.addEventListener("click", () => {
    const inp = document.getElementById("assetUploadInput");
    inp.value = "";
    inp.onchange = (ev) => {
      const f = ev.target.files?.[0];
      if (!f) return;
      const rd = new FileReader();
      rd.onload = () => { pushHistory(); bc.customAssetUri = rd.result; bc.assetName = f.name; bc.assetId = ""; commitChange(); showToast(`已替换：${f.name}`); };
      rd.readAsDataURL(f);
    };
    inp.click();
  });
  document.getElementById("pExplode")?.addEventListener("click", () => explodeSelectedBlock(it.id));
  document.getElementById("pScale")?.addEventListener("input", (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10) / 100; if (isRaw) it.scale = v; else bc.scale = v; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); });
  document.getElementById("pOp")?.addEventListener("input", (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10) / 100; if (isRaw) it.opacity = v; else bc.opacity = v; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); });
  document.getElementById("pFlip")?.addEventListener("click", () => { pushHistory(); bc.flipX = !bc.flipX; commitChange(); });
  body.querySelectorAll("[data-tone]").forEach((b) => b.onclick = () => { pushHistory(); bc.rasterTone = b.dataset.tone; commitChange(); });
  document.getElementById("pKeyWhite")?.addEventListener("click", () => {
    const im = domNode?.querySelector("image");
    const u = im && (im.getAttribute("href") || im.getAttribute("xlink:href"));
    if (!u) return;
    keyWhiteDataUri(u, (clean) => { pushHistory(); bc.customAssetUri = clean; bc.assetName = `${it.label}_去白底`; commitChange(); showToast("已去白底"); });
  });
  document.getElementById("pVecFillBtn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "元素填充色", hex: (isRaw ? it.colorHex : bc?.colorHex) || "#2563EB", allowNone: true,
    onApply: (hex) => { pushHistory(); if (isRaw) it.colorHex = hex; else { bc.colorHex = hex; bc.fillMode = hex ? "solid" : "none"; } commitChange(); },
  }));
  document.getElementById("pVecStrokeBtn")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "元素描边色", hex: (isRaw ? it.strokeHex : bc?.strokeHex) || "#2563EB", allowNone: true,
    onApply: (hex) => { pushHistory(); if (isRaw) it.strokeHex = hex; else { bc.strokeHex = hex; bc.strokeMode = hex ? "solid" : "none"; } commitChange(); },
  }));
  document.getElementById("pAskAi").onclick = () => { _toggleAiDrawer(true); document.getElementById("aiPromptInput")?.focus(); };
  document.getElementById("pDel").onclick = deleteSelected;
}

function bindHdrActions(fig, it) {
  document.getElementById("btnTogLock")?.addEventListener("click", toggleLockSelected);
  document.getElementById("btnResetOne")?.addEventListener("click", () => {
    pushHistory();
    delete getScene(fig.id).blocks[it.id];
    commitChange();
    showToast("已还原原样");
  });
}

function bindZRow(container) {
  container.querySelectorAll("[data-z]").forEach((b) => {
    b.onclick = () => nudgeZOrder(APP.selectedIds, b.dataset.z);
  });
}
