/* Right Format & Same-Type Swap Inspector: Full Customizable Textbox/WordArt, Fill/Gradient/Stroke, Effects & Document Colors */

import { CANVAS_STYLES, DASH_OPTIONS, FONT_FAMILIES, GLOBAL_PALETTES, MARKER_OPTIONS } from "/js/catalogs.js";
import { openChartModal } from "/js/chart-modal.js";
import { extractDocumentColors, openColorStudio, renderColorChipHtml, replaceDocumentColor } from "/js/color-studio.js";
import { armSliderHistory, bindCanvasSizeSection, bindConnStyleSection, bindGeometrySection, bindImageCraftSection, bindQuickSwatchRow, bindShapeTextSection, renderCanvasSizeSection, renderConnStyleSection, renderGeometrySection, renderImageCraftSection, renderQuickSwatchRow, renderShapeTextSection } from "/js/inspector-canvas.js";
import { renderSameTypeSwapTab } from "/js/inspector-swap.js";
import { openMathModal } from "/js/math-modal.js";
import { isOpticsPrimitive, renderFullOpticsInspector } from "/js/optics-primitives.js";
import { friendlyLayerName } from "/js/inspector-layers.js";
import { bindPanelInspectorBlock, renderPanelInspectorBlock } from "/js/panel-composer.js";
import { applyScholarlyTypographyMode, convertConnectorToCorridor, sendConnectorsToUnderlay } from "/js/specimen-tools.js";
import { APP, bindImeGuard, commitChange, escAttr, findGroupOf, findItem, getBc, getCurFig, getScene, isLocked, pushHistory, showToast } from "/js/state.js";
import { EFFECT_PRESETS } from "/js/textbox-wordart.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";
import { alignDistributeSelected, canExplodeBlock, deleteSelected, duplicateSelected, explodeSelectedBlock, groupSelected, nudgeZOrder, toggleLockSelected, ungroupSelected } from "/js/wps-commands.js";

let _activePropDrops = [];
function clearPropDrops() {
  for (const d of _activePropDrops) d?.destroy?.();
  _activePropDrops = [];
}

const LOCK_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7"/></svg>`;
const UNLOCK_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 4.6-1.3"/></svg>`;

let _toggleAiChat = () => {};
export function registerInspectorCallbacks(cbs) {
  if (cbs.toggleAiDrawer) _toggleAiChat = cbs.toggleAiDrawer;
}

function renderZRow() {
  return `<div class="grid-4"><button type="button" class="btn-sm" data-z="front">置顶</button><button type="button" class="btn-sm" data-z="up">上移</button><button type="button" class="btn-sm" data-z="down">下移</button><button type="button" class="btn-sm" data-z="back">置底</button></div>`;
}

function bindZRow(body) {
  body.querySelectorAll("[data-z]").forEach((b) => { b.onclick = () => nudgeZOrder(b.dataset.z); });
}

function renderEffectPicker(curEff = "none") {
  const eff = curEff || "none";
  const curName = EFFECT_PRESETS.find((e) => e.id === eff)?.name || "无效果";
  return `<div class="sec">
    <details class="side-disclosure" ${eff !== "none" ? "open" : ""}>
      <summary><span>图形与文字效果</span><span class="sec-sub">${curName}</span></summary>
      <div class="side-disc-body">
        <div class="filter-pills">${EFFECT_PRESETS.map((e) => `<button type="button" class="f-pill ${eff === e.id ? "active" : ""}" data-eff="${e.id}">${e.name}</button>`).join("")}</div>
      </div>
    </details>
  </div>`;
}

export function renderSidebar() {
  clearPropDrops();
  const tabId = APP.sideTab === "swap" ? "swap" : "props";
  document.querySelectorAll("[data-stab]").forEach((t) => {
    const isAct = t.dataset.stab === tabId;
    t.classList.toggle("active", isAct);
    t.setAttribute("aria-selected", String(isAct));
  });
  const body = document.getElementById("sideBody");
  const fig = getCurFig();
  if (!body || !fig) { if (body) body.innerHTML = ""; return; }
  if (tabId === "swap") renderSameTypeSwapTab(body, fig);
  else renderPropsTab(body, fig);
  armSliderHistory(body);
}

function renderPropsTab(body, fig) {
  const sc = getScene(fig.id);

  // 1. Canvas unselected -> Calm Editorial Paper Chips, Palette Dropdown & Pure Color Tiles
  if (!APP.selectedIds.length) {
    const docCols = extractDocumentColors(12);
    const curBg = sc.canvasBgHex || (CANVAS_STYLES.find((c) => c.id === sc.canvasBgId)?.bg || "#FFFFFF");
    body.innerHTML = `
      ${renderCanvasSizeSection(fig)}
      <div class="sec">
        <div class="sec-hd">
          <span>画布背景</span>
          <div class="row" style="gap:5px;">
            <button type="button" class="btn-sm btn-xs ${sc.canvasBgHex && !sc.canvasTransparent ? "active" : ""}" id="btnSideBgHex"><span class="paper-sw" style="background:${sc.canvasTransparent ? "transparent" : curBg}"></span>自选色</button>
            <button type="button" class="btn-sm btn-xs ${sc.canvasTransparent ? "active" : ""}" id="btnSideTransBg">透明底</button>
          </div>
        </div>
        <div class="paper-chip-grid">${CANVAS_STYLES.map((c) => `<button type="button" class="paper-chip ${!sc.canvasBgHex && !sc.canvasTransparent && sc.canvasBgId === c.id ? "active" : ""}" data-cbg="${c.id}"><span class="paper-sw" style="background:${c.sw || c.bg}"></span><span>${c.name}</span></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>主题配色</span><span class="sec-sub">一键换色</span></div>
        <div id="sidePaletteDropHost"></div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>本图已用色</span><span class="sec-sub">点选批量替换</span></div>
        <div class="doc-color-grid">${docCols.length
          ? docCols.map((d) => `<button type="button" class="doc-sw" data-docrep="${d.hex}" data-color-trigger="1" title="批量替换 ${d.hex}" aria-label="批量替换 ${d.hex}" style="background:${d.hex};"></button>`).join("")
          : `<span class="sec-sub" style="grid-column:1/-1;">暂未检测到可替换颜色</span>`}</div>
      </div>
      <div class="sec">
        <details class="side-disclosure">
          <summary>顶刊精排工具</summary>
          <div class="row" style="padding-top:8px;">
            <button type="button" class="btn-sm ${APP.scholarlyMode ? "active" : ""}" id="btnScholarlyMode" style="flex:1;">全图书卷宋体</button>
            <button type="button" class="btn-sm" id="btnUnderlayWires" style="flex:1;">连线置底层网</button>
          </div>
        </details>
      </div>`;

    bindCanvasSizeSection(body, fig, renderSidebar);
    document.getElementById("btnSideTransBg").onclick = () => { pushHistory(); sc.canvasTransparent = !sc.canvasTransparent; commitChange(); };
    document.getElementById("btnSideBgHex").onclick = (e) => openColorStudio(e.currentTarget, { title: "自定义画布背景色", hex: curBg, allowNone: true, onApply: (hex) => { pushHistory(); sc.canvasTransparent = !hex; sc.canvasBgHex = hex || ""; commitChange(); } });
    body.querySelectorAll("[data-cbg]").forEach((el) => el.onclick = () => { pushHistory(); sc.canvasBgId = el.dataset.cbg; sc.canvasBgHex = ""; sc.canvasTransparent = false; commitChange(); });
    const palDrop = mountCustomDropdown(document.getElementById("sidePaletteDropHost"), { id: "sidePaletteDropBtn", ariaLabel: "选择主题配色", options: GLOBAL_PALETTES.map((p) => ({ value: p.id, label: p.name, swatches: p.dots })), value: sc.paletteId || "original", onChange: (pid) => { pushHistory(); sc.paletteId = pid; commitChange(); } });
    if (palDrop) _activePropDrops.push(palDrop);
    document.getElementById("btnScholarlyMode").onclick = () => applyScholarlyTypographyMode(fig);
    document.getElementById("btnUnderlayWires").onclick = () => sendConnectorsToUnderlay(fig, false);
    body.querySelectorAll("[data-docrep]").forEach((btn) => btn.onclick = (e) => openColorStudio(e.currentTarget, { title: `批量替换 ${btn.dataset.docrep} 为...`, hex: btn.dataset.docrep, onApply: (toHex) => { if (toHex) replaceDocumentColor(btn.dataset.docrep, toHex); } }));
    return;
  }

  // 2. Multi-selection
  if (APP.selectedIds.length > 1) {
    const hasGrp = APP.selectedIds.some((id) => findGroupOf(id));
    body.innerHTML = `<div class="sel-header"><span class="sel-pill p-group">多选</span><span class="sel-name">已选 ${APP.selectedIds.length} 项</span></div>
      <div class="sec"><div class="sec-hd"><span>对齐与分布</span></div>
        <div class="seg"><button type="button" data-al="left">左对齐</button><button type="button" data-al="hcenter">水平居中</button><button type="button" data-al="right">右对齐</button></div>
        <div class="seg"><button type="button" data-al="top">顶对齐</button><button type="button" data-al="vcenter">垂直居中</button><button type="button" data-al="bottom">底对齐</button></div>
        <div class="row"><button type="button" class="btn-sm" data-al="distribute_h" style="flex:1;">横向等距</button><button type="button" class="btn-sm" data-al="distribute_v" style="flex:1;">纵向等距</button></div>
      </div>
      <div class="sec"><div class="sec-hd"><span>组合与层级</span></div>
        <div class="row"><button type="button" class="btn-sm" id="btnDoGrp" style="flex:1;">成组</button>${hasGrp ? `<button type="button" class="btn-sm" id="btnDoUngrp" style="flex:1;">解组</button>` : ""}<button type="button" class="btn-sm" id="btnBatchLock" style="flex:0.8;">${LOCK_SVG} 锁</button></div>
        ${renderZRow()}
      </div>
      <div class="sec"><div class="sec-hd"><span>批量着色</span></div>${renderColorChipHtml("btnBatchFill", "#1E56C5", "统一填充色")}${renderColorChipHtml("btnBatchStroke", "#1E56C5", "统一描边色")}</div>
      <div class="sec"><div class="row"><button type="button" class="btn-sm ai" id="btnBatchAi" style="flex:1.2;">交给 AI 对话</button><button type="button" class="btn-sm danger" id="btnBatchDel" style="flex:0.8;">删除</button></div></div>`;
    body.querySelectorAll("[data-al]").forEach((b) => b.onclick = () => alignDistributeSelected(b.dataset.al));
    document.getElementById("btnDoGrp").onclick = groupSelected;
    document.getElementById("btnDoUngrp")?.addEventListener("click", ungroupSelected);
    document.getElementById("btnBatchLock").onclick = toggleLockSelected;
    bindZRow(body);
    document.getElementById("btnBatchFill").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "统一填充色", hex: "#1E56C5",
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
      title: "统一描边色", hex: "#1E56C5",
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
    document.getElementById("btnBatchAi").onclick = () => _toggleAiChat(true);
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
    text: [it.isWordArt ? "标题" : "文本", "p-text"], formula: ["公式", "p-text"], connector: ["连线", "p-arrow"],
    plate: [it.isPanelContainer ? "面板" : "图形", ""], asset3d: ["3D", ""], region: ["AI区", "p-group"], microplot: ["图表", "p-group"],
  };
  const [pLabel, pCls] = isOpticsPrimitive(it.shapeType) ? ["光学", "p-arrow"] : (pillMap[it.kind] || ["图形", ""]);
  const dispName = friendlyLayerName(it, fig);
  const hdr = `<div class="sel-header">
    <span class="sel-pill ${pCls}">${pLabel}</span>
    <span class="sel-name">${escAttr(dispName)}</span>
    <button type="button" class="btn-sm btn-xs" id="btnJumpSwap">互换</button>
    <button type="button" class="btn-sm btn-xs ${locked ? "active" : ""}" id="btnTogLock" aria-label="${locked ? "解锁" : "锁定"}">${locked ? LOCK_SVG : UNLOCK_SVG}</button>
    <button type="button" class="btn-sm btn-xs danger" id="btnHdrDel" title="删除选中元素 (Delete)">删</button>
  </div>`;

  const bindCommonHeader = () => {
    document.getElementById("btnTogLock")?.addEventListener("click", toggleLockSelected);
    document.getElementById("btnJumpSwap")?.addEventListener("click", () => { APP.sideTab = "swap"; renderSidebar(); });
    document.getElementById("btnHdrDel")?.addEventListener("click", deleteSelected);
  };

  // --- C0: VECTOR MATH FORMULA ---
  if (it.addType === "formula") {
    const canExpF = canExplodeBlock(id);
    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>纯矢量数学公式</span></div>
        <div class="formula-code-box">${escAttr(it.latex || "")}</div>
        <button type="button" class="btn-sm active btn-full" id="btnReEditMath">重新编辑公式 / 换色</button>
        <button type="button" class="btn-sm ${it.whiteBg !== false ? "active" : ""}" id="btnMathBg">白底防遮挡</button>
      </div>
      ${renderGeometrySection(it, fig)}
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        ${canExpF ? `<button type="button" class="btn-sm ai btn-full" id="btnExpParts">打散为独立矢量零件</button>` : ""}
        <div class="row"><button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button><button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button></div>
      </div>`;
    bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig);
    document.getElementById("btnReEditMath").onclick = () => openMathModal(it);
    document.getElementById("btnMathBg").onclick = () => { pushHistory(); it.whiteBg = it.whiteBg === false; commitChange(); };
    document.getElementById("btnExpParts")?.addEventListener("click", () => explodeSelectedBlock(id));
    document.getElementById("btnDup").onclick = () => duplicateSelected(true);
    document.getElementById("btnDel").onclick = deleteSelected;
    return;
  }

  // --- C0B: SCIENTIFIC CHART ---
  if (it.addType === "chart") {
    const canExpC = canExplodeBlock(id);
    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>纯矢量数据图表</span></div>
        <button type="button" class="btn-sm active btn-full" id="btnReEditChart">编辑数据 / 切换图表类型</button>
        <div class="row">
          <button type="button" class="btn-sm ${it.whiteBg !== false ? "active" : ""}" id="btnChartBg" style="flex:1;">白底卡片</button>
          <button type="button" class="btn-sm ${it.cardBorder !== false ? "active" : ""}" id="btnChartBd" style="flex:1;">细边框</button>
        </div>
      </div>
      ${renderGeometrySection(it, fig)}${renderEffectPicker(it.effect)}
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        ${canExpC ? `<button type="button" class="btn-sm ai btn-full" id="btnExpParts">打散为独立可改小零件</button>` : ""}
        <div class="row"><button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button><button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button></div>
      </div>`;
    bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig);
    document.getElementById("btnReEditChart").onclick = () => openChartModal(it);
    document.getElementById("btnChartBg").onclick = () => { pushHistory(); it.whiteBg = it.whiteBg === false; commitChange(); };
    document.getElementById("btnChartBd").onclick = () => { pushHistory(); it.cardBorder = it.cardBorder === false; commitChange(); };
    document.getElementById("btnExpParts")?.addEventListener("click", () => explodeSelectedBlock(id));
    body.querySelectorAll("[data-eff]").forEach((b) => b.onclick = () => { pushHistory(); it.effect = b.dataset.eff; commitChange(); });
    document.getElementById("btnDup").onclick = () => duplicateSelected(true);
    document.getElementById("btnDel").onclick = deleteSelected;
    return;
  }

  // --- C0C: REAL PHOTO / CUTOUT SPECIMEN ---
  if (it.addType === "image") {
    body.innerHTML = hdr + renderImageCraftSection(it) + `
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        <div class="row"><button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button><button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button></div>
      </div>`;
    bindCommonHeader(); bindZRow(body); bindImageCraftSection(body, it);
    document.getElementById("btnDup").onclick = () => duplicateSelected(true);
    document.getElementById("btnDel").onclick = deleteSelected;
    return;
  }

  // --- C0D: PRECISION OPTICS & GEOMETRY PRIMITIVES (Only real working controls!) ---
  if (it.isAdded && isOpticsPrimitive(it.shapeType)) {
    renderFullOpticsInspector(body, it, fig, { hdr, renderZRow, bindCommonHeader, bindZRow, duplicateSelected, deleteSelected });
    return;
  }

  // --- C1: FULL CUSTOMIZABLE TEXTBOX & WORDART ---
  if (it.kind === "text") {
    const curTxt = it.isAdded ? (it.text || "") : (bc.textEdit ?? it.origText ?? it.text ?? it.label ?? "");
    const curFont = (it.isAdded ? it.fontFamily : bc.fontFamily) || FONT_FAMILIES[0].id;
    const isB = Boolean(it.isAdded ? it.bold : bc.boldToggle);
    const isI = Boolean(it.isAdded ? it.italic : bc.italicToggle);
    const isU = Boolean(it.isAdded ? it.underline : bc.underlineToggle);
    const isS = Boolean(it.isAdded ? it.strike : false);
    const isVert = Boolean(it.isAdded && it.vertical);
    const curAlign = (it.isAdded ? it.textAlign : bc.textAlign) || "middle";
    const curValign = it.isAdded ? (it.valign || "middle") : "middle";
    const curCol = (it.isAdded ? it.colorHex : bc.colorHex) || "";
    const curBoxFill = (it.isAdded ? it.boxFill : bc.boxFill) || "";
    const curBoxStroke = (it.isAdded ? it.boxStroke : bc.boxStroke) || "";

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>文本内容</span><span class="sec-sub">回车可换行</span></div>
        <textarea class="in-area" id="propText">${escAttr(curTxt)}</textarea>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>字体与段落排版</span></div>
        <div id="propFontWrap"></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnFDec" style="flex:1;">A−</button>
          <button type="button" class="btn-sm" id="btnFInc" style="flex:1;">A+</button>
          <button type="button" class="btn-sm ${isB ? "active" : ""}" id="btnFB"><b>B</b></button>
          <button type="button" class="btn-sm ${isI ? "active" : ""}" id="btnFI"><i>I</i></button>
          <button type="button" class="btn-sm ${isU ? "active" : ""}" id="btnFU"><u>U</u></button>
          ${it.isAdded ? `<button type="button" class="btn-sm ${isS ? "active" : ""}" id="btnFS"><s>S</s></button>` : ""}
        </div>
        <div class="seg">
          <button type="button" class="${curAlign === "start" ? "active" : ""}" data-ta="start">左对齐</button>
          <button type="button" class="${curAlign === "middle" ? "active" : ""}" data-ta="middle">居中</button>
          <button type="button" class="${curAlign === "end" ? "active" : ""}" data-ta="end">右对齐</button>
        </div>
        ${it.isAdded ? `
          <div class="row">
            <button type="button" class="btn-sm ${!isVert ? "active" : ""}" id="btnTxtHoriz" style="flex:1;">横排文字</button>
            <button type="button" class="btn-sm ${isVert ? "active" : ""}" id="btnTxtVert" style="flex:1;">竖排文字</button>
          </div>
          <div class="seg">
            <button type="button" class="${curValign === "top" ? "active" : ""}" data-tva="top">顶对齐</button>
            <button type="button" class="${curValign === "middle" ? "active" : ""}" data-tva="middle">垂直居中</button>
            <button type="button" class="${curValign === "bottom" ? "active" : ""}" data-tva="bottom">底对齐</button>
          </div>
          <div class="slider-row"><label>行距</label><input type="range" id="slLineH" min="10" max="24" value="${Math.round((it.lineHeight || 1.38) * 10)}"/><span class="val">${(it.lineHeight || 1.38).toFixed(1)}</span></div>
          <div class="slider-row"><label>字距</label><input type="range" id="slLetterS" min="-1" max="10" value="${Math.round(it.letterSpacing || 0)}"/><span class="val">${Math.round(it.letterSpacing || 0)}px</span></div>
        ` : ""}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>文字颜色与艺术字描边</span></div>
        ${renderColorChipHtml("btnTxtColor", curCol, "文字颜色")}
        ${it.isAdded ? `
          ${renderColorChipHtml("btnTxtGrad2", it.wordArtFill2 || "", "渐变第二色（艺术字）")}
          ${renderColorChipHtml("btnTxtStroke", it.textStrokeHex || "", "文字描边色")}
        ` : ""}
        <div class="row">
          <button type="button" class="btn-sm ${(it.isAdded ? it.whiteHalo : bc.whiteHalo) ? "active" : ""}" id="btnHalo" style="flex:1;">挡线白底</button>
          <button type="button" class="btn-sm ${curBoxFill || curBoxStroke ? "active" : ""}" id="btnTxtBox" style="flex:1;">${curBoxFill || curBoxStroke ? "关闭底框" : "开启底框"}</button>
        </div>
      </div>
      ${renderGeometrySection(it, fig)}
      <div class="sec">
        <details class="side-disclosure" ${curBoxFill || curBoxStroke ? "open" : ""}>
          <summary><span>文本框底框外观</span><span class="sec-sub">${curBoxFill || curBoxStroke ? "已开启" : "无底框"}</span></summary>
          <div class="side-disc-body">
            ${renderColorChipHtml("btnBoxFill", curBoxFill, "底框填充色")}
            ${renderColorChipHtml("btnBoxStroke", curBoxStroke, "边框轮廓色")}
            ${it.isAdded ? `
              <div class="slider-row"><label>圆角</label><input type="range" id="slTbRx" min="0" max="28" value="${Math.round(it.rx ?? 5)}"/><span class="val">${Math.round(it.rx ?? 5)}px</span></div>
              <div class="slider-row"><label>边距</label><input type="range" id="slTbPad" min="0" max="24" value="${Math.round(it.padX ?? 10)}"/><span class="val">${Math.round(it.padX ?? 10)}px</span></div>
              <div class="slider-row"><label>框宽</label><input type="range" id="slTbBw" min="0" max="6" step="0.5" value="${it.borderWidth ?? 1.2}"/><span class="val">${it.borderWidth ?? 1.2}px</span></div>
              <div class="filter-pills">${DASH_OPTIONS.map((d) => `<button type="button" class="f-pill ${(it.borderDash || "none") === d.id ? "active" : ""}" data-tbdash="${d.id}">${d.name}</button>`).join("")}</div>
            ` : ""}
          </div>
        </details>
      </div>
      ${it.isAdded ? renderEffectPicker(it.effect) : ""}
      <div class="sec">
        <div class="sec-hd"><span>层级与操作</span></div>
        ${renderZRow()}
        <div class="row">
          <button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button>
          <button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button>
        </div>
      </div>`;

    bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig);
    const ta = document.getElementById("propText");
    bindImeGuard(ta);
    ta.addEventListener("input", () => { if (it.isAdded) it.text = ta.value; else bc.textEdit = ta.value; commitChange(true); });
    ta.addEventListener("change", () => commitChange(false));
    _activePropDrops.push(mountCustomDropdown(document.getElementById("propFontWrap"), {
      id: "propFont", ariaLabel: "字体", options: FONT_FAMILIES.map((f) => ({ value: f.id, label: f.name })), value: curFont,
      onChange: (val) => { pushHistory(); if (it.isAdded) it.fontFamily = val; else bc.fontFamily = val; commitChange(); },
    }));
    document.getElementById("btnFDec").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.max(8, (it.fontSize || 13) - 1); else bc.fontDelta = Math.max(-8, (bc.fontDelta || 0) - 1); commitChange(); };
    document.getElementById("btnFInc").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.min(54, (it.fontSize || 13) + 1); else bc.fontDelta = Math.min(24, (bc.fontDelta || 0) + 1); commitChange(); };
    document.getElementById("btnFB").onclick = () => { pushHistory(); if (it.isAdded) it.bold = !it.bold; else bc.boldToggle = !bc.boldToggle; commitChange(); };
    document.getElementById("btnFI").onclick = () => { pushHistory(); if (it.isAdded) it.italic = !it.italic; else bc.italicToggle = !bc.italicToggle; commitChange(); };
    document.getElementById("btnFU").onclick = () => { pushHistory(); if (it.isAdded) it.underline = !it.underline; else bc.underlineToggle = !bc.underlineToggle; commitChange(); };
    document.getElementById("btnFS")?.addEventListener("click", () => { pushHistory(); it.strike = !it.strike; commitChange(); });
    body.querySelectorAll("[data-ta]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.textAlign = b.dataset.ta; else bc.textAlign = b.dataset.ta; commitChange(); });
    body.querySelectorAll("[data-tva]").forEach((b) => b.onclick = () => { pushHistory(); it.valign = b.dataset.tva; commitChange(); });
    document.getElementById("btnTxtHoriz")?.addEventListener("click", () => { pushHistory(); it.vertical = false; commitChange(); });
    document.getElementById("btnTxtVert")?.addEventListener("click", () => { pushHistory(); it.vertical = true; const ow = it.w ?? it.width ?? 160, oh = it.h ?? it.height ?? 42; if (ow > oh) { it.w = Math.max(34, oh); it.h = Math.max(120, ow); } commitChange(); });
    const syncVal = (el, txt) => { const v = el?.parentElement?.querySelector(".val"); if (v) v.textContent = txt; };
    document.getElementById("slLineH")?.addEventListener("input", (e) => { it.lineHeight = Number(e.target.value) / 10; syncVal(e.target, it.lineHeight.toFixed(1)); commitChange(true); });
    document.getElementById("slLetterS")?.addEventListener("input", (e) => { it.letterSpacing = Number(e.target.value); syncVal(e.target, `${Math.round(it.letterSpacing)}px`); commitChange(true); });
    document.getElementById("slTbRx")?.addEventListener("input", (e) => { it.rx = Number(e.target.value); syncVal(e.target, `${Math.round(it.rx)}px`); commitChange(true); });
    document.getElementById("slTbPad")?.addEventListener("input", (e) => { it.padX = Number(e.target.value); it.padY = Math.max(2, Math.round(it.padX * 0.7)); syncVal(e.target, `${Math.round(it.padX)}px`); commitChange(true); });
    document.getElementById("slTbBw")?.addEventListener("input", (e) => { it.borderWidth = Number(e.target.value); syncVal(e.target, `${it.borderWidth}px`); commitChange(true); });
    body.querySelectorAll("[data-tbdash]").forEach((b) => b.onclick = () => { pushHistory(); it.borderDash = b.dataset.tbdash; commitChange(); });
    body.querySelectorAll("[data-eff]").forEach((b) => b.onclick = () => { pushHistory(); it.effect = b.dataset.eff; commitChange(); });

    document.getElementById("btnTxtColor").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "文字颜色", hex: curCol || "#0F172A", allowNone: true,
      onApply: (hex) => { pushHistory(); if (it.isAdded) it.colorHex = hex; else bc.colorHex = hex; commitChange(); },
    });
    document.getElementById("btnTxtGrad2")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "艺术字渐变第二色", hex: it.wordArtFill2 || "#3B82F6", allowNone: true,
      onApply: (hex) => { pushHistory(); it.wordArtFill2 = hex; commitChange(); },
    }));
    document.getElementById("btnTxtStroke")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
      title: "文字描边色", hex: it.textStrokeHex || "#FFFFFF", allowNone: true,
      onApply: (hex) => { pushHistory(); it.textStrokeHex = hex; if (hex && !it.textStrokeWidth) it.textStrokeWidth = 1.8; commitChange(); },
    }));
    document.getElementById("btnBoxFill").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "文本框底色填充", hex: curBoxFill || "#FFFFFF", allowNone: true,
      onApply: (hex) => { pushHistory(); if (it.isAdded) it.boxFill = hex; else bc.boxFill = hex; commitChange(); },
    });
    document.getElementById("btnBoxStroke").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "文本框边框色", hex: curBoxStroke || "#1E56C5", allowNone: true,
      onApply: (hex) => { pushHistory(); if (it.isAdded) it.boxStroke = hex; else bc.boxStroke = hex; commitChange(); },
    });
    document.getElementById("btnHalo").onclick = () => { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else bc.whiteHalo = !bc.whiteHalo; commitChange(); };
    document.getElementById("btnTxtBox").onclick = () => {
      pushHistory();
      const on = !(curBoxFill || curBoxStroke);
      if (it.isAdded) { it.boxFill = on ? "#ffffff" : ""; it.boxStroke = on ? "#94a3b8" : ""; }
      else { bc.boxFill = on ? "#ffffff" : ""; bc.boxStroke = on ? "#94a3b8" : ""; }
      commitChange();
    };
    document.getElementById("btnDup").onclick = () => duplicateSelected(true);
    document.getElementById("btnDel").onclick = deleteSelected;
    return;
  }

  // --- C2: CONNECTOR ---
  if (it.addType === "connector") {
    body.innerHTML = hdr + renderConnStyleSection(it) + `
      <div class="sec">
        <div class="sec-hd"><span>线条与箭头颜色</span></div>
        ${renderColorChipHtml("btnConnCol", it.colorHex || "#1E56C5", "线条颜色")}
        <div class="slider-row"><label>线宽</label><input type="range" id="slCsw" min="0.8" max="12" step="0.4" value="${it.strokeWidth || 1.8}"/><span class="val">${it.strokeWidth || 1.8}px</span></div>
        <div class="filter-pills">${DASH_OPTIONS.map((d) => `<button type="button" class="f-pill ${(it.strokeDash || "none") === d.id ? "active" : ""}" data-cdash="${d.id}">${d.name}</button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>起止端点箭头</span></div>
        <div class="grid-2">
          <div id="selStartMWrap"></div>
          <div id="selEndMWrap"></div>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>绕行走廊与底层线网</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnAddWp" style="flex:1;">+ 添加拐点绕行</button>
          <button type="button" class="btn-sm" id="btnConnUnder" style="flex:1;">置入底层网</button>
        </div>
        ${Array.isArray(it.waypoints) && it.waypoints.length ? `<button type="button" class="btn-sm btn-full" id="btnResetWp">清除拐点恢复常规线</button>` : ""}
      </div>
      <div class="sec"><div class="sec-hd"><span>层级与操作</span></div>${renderZRow()}
        <div class="row"><button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button><button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button></div>
      </div>`;
    bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig); bindConnStyleSection(body, it);
    document.getElementById("btnConnCol").onclick = (e) => openColorStudio(e.currentTarget, {
      title: "连线颜色", hex: it.colorHex || "#1E56C5",
      onApply: (hex) => { pushHistory(); it.colorHex = hex || "#1E56C5"; commitChange(); },
    });
    document.getElementById("slCsw").oninput = (e) => { it.strokeWidth = Number(e.target.value); const v = e.target.parentElement?.querySelector(".val"); if (v) v.textContent = `${it.strokeWidth}px`; commitChange(true); };
    body.querySelectorAll("[data-cdash]").forEach((b) => b.onclick = () => { pushHistory(); it.strokeDash = b.dataset.cdash; commitChange(); });
    _activePropDrops.push(mountCustomDropdown(document.getElementById("selStartMWrap"), {
      id: "selStartM", ariaLabel: "起点箭头", options: MARKER_OPTIONS.map((m) => ({ value: m.id, label: `起：${m.name}` })), value: it.startMarker || "none",
      onChange: (val) => { pushHistory(); it.startMarker = val; commitChange(); },
    }));
    _activePropDrops.push(mountCustomDropdown(document.getElementById("selEndMWrap"), {
      id: "selEndM", ariaLabel: "终点箭头", options: MARKER_OPTIONS.map((m) => ({ value: m.id, label: `终：${m.name}` })), value: it.endMarker || "arrow",
      onChange: (val) => { pushHistory(); it.endMarker = val; commitChange(); },
    }));
    document.getElementById("btnAddWp").onclick = () => convertConnectorToCorridor(it);
    document.getElementById("btnConnUnder").onclick = () => sendConnectorsToUnderlay(fig, true);
    document.getElementById("btnResetWp")?.addEventListener("click", () => { pushHistory(); delete it.waypoints; commitChange(); });
    document.getElementById("btnDup").onclick = () => duplicateSelected(true);
    document.getElementById("btnDel").onclick = deleteSelected;
    return;
  }

  // --- C3: SHAPE / ICON / ORIGINAL BLOCK ---
  const curFillMode = it.isAdded ? (it.fillMode || (it.gradient ? "gradient" : "solid")) : (bc?.fillMode || "solid");
  const curFill1 = it.isAdded ? (it.fillHex || "#1E56C5") : (bc?.colorHex || "");
  const curFill2 = it.isAdded ? (it.fillHex2 || "") : (bc?.fillHex2 || "");
  const curOp = Math.round(((it.isAdded ? it.fillOpacity : bc?.fillOpacity) ?? (it.addType === "shape" || it.kind === "plate" ? 0.22 : 1)) * 100);
  const curStrokeMode = it.isAdded ? (it.strokeMode || "solid") : (bc?.strokeMode || "solid");
  const curStrokeHex = it.isAdded ? (it.strokeHex || "#1E56C5") : (bc?.strokeHex || "");
  const curSw = it.isAdded ? (it.strokeWidth ?? 1.6) : (bc?.strokeWidth ?? 0);
  const canExp = !it.isAiRegion && canExplodeBlock(id);

  body.innerHTML = hdr + `
    ${it.isPanelContainer ? renderPanelInspectorBlock(it, fig) : ""}
    ${renderGeometrySection(it, fig)}
    ${it.isAdded && it.addType === "shape" && !it.isPanelContainer ? renderShapeTextSection(it) : ""}
    <div class="sec">
      <div class="sec-hd"><span>填充颜色</span></div>
      <div class="seg">
        <button type="button" class="${curFillMode === "none" ? "active" : ""}" data-fmode="none">无填充</button>
        <button type="button" class="${curFillMode === "solid" ? "active" : ""}" data-fmode="solid">纯色</button>
        <button type="button" class="${curFillMode === "gradient" ? "active" : ""}" data-fmode="gradient">渐变</button>
      </div>
      ${curFillMode !== "none" ? `
        ${renderQuickSwatchRow("fill", curFill1)}
        ${renderColorChipHtml("btnFill1", curFill1, curFillMode === "gradient" ? "起始色" : "填充色", `${curOp}%`)}
        ${curFillMode === "gradient" ? `
          ${renderColorChipHtml("btnFill2", curFill2 || "#FFFFFF", "结束色")}
          <div class="filter-pills">
            ${[[0, "横→"], [45, "斜↘"], [90, "竖↓"], [135, "斜↙"], ["radial", "径向"]].map(([a, nm]) => `<button type="button" class="f-pill ${String(it.isAdded ? (it.gradAngle ?? 90) : (bc?.gradAngle ?? 90)) === String(a) ? "active" : ""}" data-gang="${a}">${nm}</button>`).join("")}
          </div>` : ""}
        <div class="slider-row"><label>浓度</label><input type="range" id="slFillOp" min="4" max="100" value="${curOp}"/><span class="val">${curOp}%</span></div>
      ` : ""}
    </div>
    <div class="sec">
      <div class="sec-hd"><span>轮廓描边</span><button type="button" class="btn-sm btn-xs ${curStrokeMode === "none" ? "active" : ""}" id="btnNoStroke">${curStrokeMode === "none" ? "已去边" : "无描边"}</button></div>
      ${curStrokeMode !== "none" ? `
        ${renderColorChipHtml("btnStrokeCol", curStrokeHex, "描边颜色")}
        <div class="slider-row"><label>粗细</label><input type="range" id="slSw" min="0.5" max="7" step="0.5" value="${curSw || 1.5}"/><span class="val">${curSw || 1.5}px</span></div>
        <div class="filter-pills">${DASH_OPTIONS.map((d) => `<button type="button" class="f-pill ${(it.isAdded ? (it.strokeDash || "none") : (bc?.strokeDash || "none")) === d.id ? "active" : ""}" data-sdash="${d.id}">${d.name}</button>`).join("")}</div>
      ` : ""}
    </div>
    ${it.isAdded ? renderEffectPicker(it.effect) : ""}
    <div class="sec">
      <div class="sec-hd"><span>层级与操作</span></div>
      ${renderZRow()}
      ${canExp ? `<button type="button" class="btn-sm ai btn-full" id="btnExpParts">打散为独立可改零件</button>` : ""}
      <div class="row">
        <button type="button" class="btn-sm" id="btnDup" style="flex:1;">克隆</button>
        <button type="button" class="btn-sm danger" id="btnDel" style="flex:1;">删除</button>
      </div>
    </div>`;

  const setSl = (elId, apply) => {
    const el = document.getElementById(elId);
    if (!el) return;
    el.addEventListener("input", (e) => {
      const txt = apply(Number(e.target.value));
      const lbl = e.target.parentElement?.querySelector(".val");
      if (lbl) lbl.textContent = txt;
      commitChange(true);
    });
    el.addEventListener("change", () => commitChange(false));
  };
  bindCommonHeader(); bindZRow(body); bindGeometrySection(it, fig);
  if (it.isPanelContainer) bindPanelInspectorBlock(body, it, fig);
  bindQuickSwatchRow(body, "fill", (hex) => {
    pushHistory();
    if (it.isAdded) { it.fillMode = curFillMode === "gradient" ? "gradient" : "solid"; it.fillHex = hex; if (it.addType === "raw_svg") it.colorHex = hex; }
    else if (bc) { bc.fillMode = curFillMode === "none" ? "solid" : curFillMode; bc.colorHex = hex; }
    commitChange();
  });
  if (document.getElementById("inShapeTxt")) bindShapeTextSection(it);
  body.querySelectorAll("[data-fmode]").forEach((b) => b.onclick = () => {
    pushHistory();
    if (it.isAdded) {
      it.fillMode = b.dataset.fmode; it.gradient = b.dataset.fmode === "gradient";
      if (b.dataset.fmode === "none" && it.addType === "raw_svg") { it.colorHex = ""; it.fillHex = ""; }
    } else if (bc) bc.fillMode = b.dataset.fmode;
    commitChange();
  });
  document.getElementById("btnFill1")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "填充颜色", hex: curFill1 || "#1E56C5", allowNone: true, alpha: curOp / 100,
    onApply: (hex, a) => {
      pushHistory();
      if (it.isAdded) { it.fillMode = hex ? (curFillMode === "gradient" ? "gradient" : "solid") : "none"; it.fillHex = hex || ""; if (it.addType === "raw_svg") it.colorHex = hex || ""; if (a != null) it.fillOpacity = a; }
      else if (bc) { bc.fillMode = hex ? curFillMode : "none"; bc.colorHex = hex; if (a != null) bc.fillOpacity = a; }
      commitChange();
    },
  }));
  document.getElementById("btnFill2")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "渐变结束色", hex: curFill2 || "#FFFFFF",
    onApply: (hex) => { pushHistory(); if (it.isAdded) it.fillHex2 = hex; else if (bc) bc.fillHex2 = hex; commitChange(); },
  }));
  body.querySelectorAll("[data-gang]").forEach((b) => b.onclick = () => {
    const val = b.dataset.gang === "radial" ? "radial" : Number(b.dataset.gang);
    pushHistory(); if (it.isAdded) it.gradAngle = val; else if (bc) bc.gradAngle = val; commitChange();
  });
  setSl("slFillOp", (v) => { const f = v / 100; if (it.isAdded) it.fillOpacity = f; else if (bc) bc.fillOpacity = f; return `${Math.round(v)}%`; });
  document.getElementById("btnNoStroke")?.addEventListener("click", () => {
    pushHistory(); const next = curStrokeMode === "none" ? "solid" : "none";
    if (it.isAdded) it.strokeMode = next; else if (bc) bc.strokeMode = next; commitChange();
  });
  document.getElementById("btnStrokeCol")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "描边颜色", hex: curStrokeHex || "#1E56C5", allowNone: true,
    onApply: (hex) => { pushHistory(); if (it.isAdded) { it.strokeMode = hex ? "solid" : "none"; if (hex) it.strokeHex = hex; } else if (bc) { bc.strokeMode = hex ? "solid" : "none"; bc.strokeHex = hex; } commitChange(); },
  }));
  setSl("slSw", (v) => { if (it.isAdded) it.strokeWidth = v; else if (bc) bc.strokeWidth = v; return `${v}px`; });
  body.querySelectorAll("[data-sdash]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.sdash; else if (bc) bc.strokeDash = b.dataset.sdash; commitChange(); });
  body.querySelectorAll("[data-eff]").forEach((b) => b.onclick = () => { pushHistory(); it.effect = b.dataset.eff; commitChange(); });
  document.getElementById("btnExpParts")?.addEventListener("click", () => explodeSelectedBlock(id));
  document.getElementById("btnDup").onclick = () => duplicateSelected(true);
  document.getElementById("btnDel").onclick = deleteSelected;
}
