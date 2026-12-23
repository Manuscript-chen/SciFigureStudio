/* Left WPS Inspector Sidebar (Properties + Layers) with Custom Color Picker & IME Guard */

import {
  CANVAS_STYLES,
  CONNECTOR_STYLES,
  DASH_OPTIONS,
  FONT_FAMILIES,
  GLOBAL_PALETTES,
  MARKER_OPTIONS,
  PLATE_STYLES,
  SHAPES_CATALOG,
  SWATCHES,
} from "/js/catalogs.js";
import {
  alignDistributeSelected,
  deleteSelected,
  duplicateSelected,
  groupSelected,
  toggleLockSelected,
  ungroupSelected,
} from "/js/wps-commands.js";
import {
  APP,
  bindImeGuard,
  commitChange,
  escAttr,
  findGroupOf,
  findItem,
  getAllItems,
  getBc,
  getCurFig,
  getScene,
  isLocked,
  pushHistory,
  showToast,
} from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";
import { getSlotCandidates, keyWhiteDataUri } from "/js/svg-shapes.js";

let _toggleAiDrawer = () => {};
export function registerInspectorCallbacks(cbs) {
  if (cbs.toggleAiDrawer) _toggleAiDrawer = cbs.toggleAiDrawer;
}

function renderCustomColorRow(col, fallback) {
  const cur = col || fallback;
  return `<div class="sw-row">
    ${SWATCHES.map((sw) => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${col === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" aria-label="${sw.name}"></button>`).join("")}
    <label class="color-dot-wrap" aria-label="自定义颜色">
      <span class="color-dot-inner" style="background:${cur}"></span>
      <input type="color" class="color-native-input" id="pPickHex" value="${cur}" aria-label="选择自定义颜色"/>
    </label>
  </div>`;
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
  else renderLayersTab(body, fig);
}

function renderPropsTab(body, fig) {
  const sc = getScene(fig.id);

  // 1. Nothing selected -> Canvas Paper & Global Palette
  if (!APP.selectedIds.length) {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>整图纸底与边框</span></div>
        <div class="style-grid">${CANVAS_STYLES.map((c) => `<button type="button" class="st-card ${sc.canvasBgId === c.id ? "active" : ""}" data-cbg="${c.id}"><div class="st-thumb">${c.thumb}</div><div class="st-name">${c.name}</div></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>整图学术配色</span></div>
        <div class="style-grid">${GLOBAL_PALETTES.map((p) => `<button type="button" class="st-card ${sc.paletteId === p.id ? "active" : ""}" data-pal="${p.id}"><div class="st-thumb"><svg viewBox="0 0 80 34"><rect x="4" y="5" width="21" height="24" rx="3" fill="${p.dots[0]}"/><rect x="30" y="5" width="21" height="24" rx="3" fill="${p.dots[1]}"/><rect x="56" y="5" width="20" height="24" rx="3" fill="${p.dots[2]}"/></svg></div><div class="st-name">${p.name}</div></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>常用操作提示</span></div>
        <ul class="hint-list">
          <li>空白处拖拽可以直接框选多个元素</li>
          <li>拖动时自动弹出红线吸附对齐</li>
          <li>选中元素后点格式刷，双击可连续刷</li>
          <li>多选后按 Ctrl+G 成组，Alt+拖可复制</li>
          <li>点右上 AI 助手可在窗口内直接让 AI 改图</li>
        </ul>
      </div>`;
    body.querySelectorAll("[data-cbg]").forEach((el) => el.onclick = () => { pushHistory(); sc.canvasBgId = el.dataset.cbg; commitChange(); });
    body.querySelectorAll("[data-pal]").forEach((el) => el.onclick = () => { pushHistory(); sc.paletteId = el.dataset.pal; commitChange(); });
    return;
  }

  // 2. Multi-selection -> 8-Way Align + Distribute + Group/Ungroup
  if (APP.selectedIds.length > 1) {
    const hasGrp = APP.selectedIds.some((id) => findGroupOf(id));
    body.innerHTML = `
      <div class="sel-header">
        <span class="sel-pill p-group">多选</span>
        <span class="sel-name">已选中 ${APP.selectedIds.length} 个元素</span>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>对齐方式</span></div>
        <div class="seg">
          <button type="button" data-al="left">左对齐</button>
          <button type="button" data-al="hcenter">水平居中</button>
          <button type="button" data-al="right">右对齐</button>
        </div>
        <div class="seg">
          <button type="button" data-al="top">顶对齐</button>
          <button type="button" data-al="vcenter">垂直居中</button>
          <button type="button" data-al="bottom">底对齐</button>
        </div>
        <div class="row">
          <button type="button" class="btn-sm" data-al="distribute_h" style="flex:1;">水平等距分布</button>
          <button type="button" class="btn-sm" data-al="distribute_v" style="flex:1;">垂直等距分布</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>组合与锁定</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnDoGrp" style="flex:1;">成组 (Ctrl+G)</button>
          ${hasGrp ? `<button type="button" class="btn-sm" id="btnDoUngrp" style="flex:1;">取消组合</button>` : ""}
          <button type="button" class="btn-sm" id="btnBatchLock" style="flex:0.8;">🔒 锁定</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>批量统一颜色</span></div>
        <div class="sw-row">${SWATCHES.map((sw) => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-bhex="${sw.hex}" aria-label="${sw.name}"></button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm ai" id="btnBatchAi" style="flex:1.2;">交给 AI 处理这组</button>
          <button type="button" class="btn-sm danger" id="btnBatchDel" style="flex:0.8;">批量删除</button>
        </div>
      </div>`;
    body.querySelectorAll("[data-al]").forEach((b) => b.onclick = () => alignDistributeSelected(b.dataset.al));
    document.getElementById("btnDoGrp").onclick = groupSelected;
    const ug = document.getElementById("btnDoUngrp");
    if (ug) ug.onclick = ungroupSelected;
    document.getElementById("btnBatchLock").onclick = toggleLockSelected;
    body.querySelectorAll("[data-bhex]").forEach((b) => b.onclick = () => {
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig);
        if (!it) continue;
        if (it.isAdded) { it.colorHex = b.dataset.bhex || it.colorHex; it.strokeHex = b.dataset.bhex || it.strokeHex; }
        else if (!it.isAiRegion) getBc(fig.id, id).colorHex = b.dataset.bhex;
      }
      commitChange();
    });
    document.getElementById("btnBatchAi").onclick = () => { _toggleAiDrawer(true); document.getElementById("aiPromptInput")?.focus(); };
    document.getElementById("btnBatchDel").onclick = deleteSelected;
    return;
  }

  // 3. Single Item Selected
  const it = findItem(APP.selectedIds[0], fig);
  if (!it) { APP.selectedIds = []; renderPropsTab(body, fig); return; }
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, it.id) : null;
  const locked = isLocked(it.id, fig);

  const hdr = `<div class="sel-header">
    <span class="sel-pill ${it.kind === "text" ? "p-text" : (it.kind === "connector" ? "p-arrow" : "")}">${{ text: "文本框", asset3d: "3D 件", plate: "底框形状", module: "图形", microplot: "微图", connector: "连线箭头", region: "AI 圈选" }[it.kind] || "元件"}</span>
    <span class="sel-name">${escAttr(it.label || it.text)}</span>
    <button type="button" class="btn-sm btn-xs ${locked ? "active" : ""}" id="btnHdrLock" aria-label="${locked ? "解锁当前元素" : "锁定当前元素"}">${locked ? "🔒" : "🔓"}</button>
    ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="btn-sm btn-xs" id="btnHdrReset">还原</button>` : ""}
  </div>`;

  // --- C1: RICH TEXTBOX ---
  if (it.kind === "text") {
    const val = it.isAdded ? it.text : (bc.textEdit !== null ? bc.textEdit : (it.origText || it.label));
    const ff = it.isAdded ? (it.fontFamily || FONT_FAMILIES[0].id) : (bc.fontFamily || FONT_FAMILIES[0].id);
    const col = it.isAdded ? (it.colorHex || "#0f172a") : (bc.colorHex || "");
    const bOn = it.isAdded ? Boolean(it.bold) : Boolean(bc.boldToggle);
    const iOn = it.isAdded ? Boolean(it.italic) : Boolean(bc.italicToggle);
    const uOn = it.isAdded ? Boolean(it.underline) : Boolean(bc.underlineToggle);
    const hOn = it.isAdded ? Boolean(it.whiteHalo) : Boolean(bc.whiteHalo);
    const boxOn = Boolean(it.isAdded ? (it.boxFill || it.boxStroke) : (bc.boxFill || bc.boxStroke));
    const rot = it.isAdded ? (it.rotate || 0) : (bc.rotate || 0);

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>文字内容</span><span class="sec-sub">画布双击直改</span></div>
        <textarea class="in-area" id="pText" style="min-height:54px;">${escAttr(val)}</textarea>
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
        <div class="row">
          <button type="button" class="btn-sm ${hOn ? "active" : ""}" id="pHalo" style="flex:1;">白色挡线光晕</button>
          <button type="button" class="btn-sm ${boxOn ? "active" : ""}" id="pBoxToggle" style="flex:1;">带底框文本框</button>
        </div>
        <div class="seg">
          <button type="button" data-ta="start">左对齐</button>
          <button type="button" data-ta="middle">居中</button>
          <button type="button" data-ta="end">右对齐</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>文字颜色</span></div>
        ${renderCustomColorRow(col, "#0f172a")}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>角度与操作</span></div>
        <div class="seg">
          <button type="button" data-rot="-90" class="${rot === -90 ? "active" : ""}">竖排 -90°</button>
          <button type="button" data-rot="0" class="${rot === 0 ? "active" : ""}">水平 0°</button>
          <button type="button" data-rot="90" class="${rot === 90 ? "active" : ""}">竖排 +90°</button>
        </div>
        <div class="row">
          <button type="button" class="btn-sm" id="pDup" style="flex:1;">复制 (Ctrl+D)</button>
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    const pt = document.getElementById("pText");
    bindImeGuard(pt);
    pt.oninput = (e) => {
      if (!e.target._hp) { pushHistory(); e.target._hp = true; }
      if (it.isAdded) { it.text = e.target.value; it.label = e.target.value.slice(0, 16) || "文本框"; }
      else bc.textEdit = e.target.value;
      commitChange(true);
    };
    document.getElementById("pFont").onchange = (e) => { pushHistory(); if (it.isAdded) it.fontFamily = e.target.value; else bc.fontFamily = e.target.value; commitChange(); };
    document.getElementById("pFsDn").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.max(8, (it.fontSize || 13) - 1); else bc.fontDelta = (bc.fontDelta || 0) - 1; commitChange(); };
    document.getElementById("pFsUp").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.min(44, (it.fontSize || 13) + 1); else bc.fontDelta = (bc.fontDelta || 0) + 1; commitChange(); };
    document.getElementById("pBold").onclick = () => { pushHistory(); if (it.isAdded) it.bold = !it.bold; else bc.boldToggle = !bc.boldToggle; commitChange(); };
    document.getElementById("pItalic").onclick = () => { pushHistory(); if (it.isAdded) it.italic = !it.italic; else bc.italicToggle = !bc.italicToggle; commitChange(); };
    document.getElementById("pUnder").onclick = () => { pushHistory(); if (it.isAdded) it.underline = !it.underline; else bc.underlineToggle = !bc.underlineToggle; commitChange(); };
    document.getElementById("pHalo").onclick = () => { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else bc.whiteHalo = !bc.whiteHalo; commitChange(); };
    document.getElementById("pBoxToggle").onclick = () => {
      pushHistory();
      const target = it.isAdded ? it : bc;
      if (target.boxFill || target.boxStroke) { target.boxFill = ""; target.boxStroke = ""; }
      else { target.boxFill = "#ffffff"; target.boxStroke = "#94a3b8"; }
      commitChange();
    };
    body.querySelectorAll("[data-ta]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.textAlign = b.dataset.ta; else bc.textAlign = b.dataset.ta; commitChange(); });
    body.querySelectorAll("[data-rot]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.rotate = Number(b.dataset.rot); else bc.rotate = Number(b.dataset.rot); commitChange(); });
    bindColorPick(body, (hex) => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#0f172a"; else bc.colorHex = hex; commitChange(); });
    document.getElementById("pDup").onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C2: CONNECTOR / ARROW ---
  if (it.kind === "connector") {
    const dash = it.isAdded ? (it.strokeDash || "none") : (bc.strokeDash || "none");
    const lw = it.isAdded ? (it.strokeWidth || 2) : (bc.strokeWidth || 1.8);
    const col = it.isAdded ? (it.colorHex || "#2563eb") : (bc.colorHex || "");
    const sm = it.isAdded ? (it.startMarker || "none") : (bc.startMarker || "keep");
    const em = it.isAdded ? (it.endMarker || "arrow") : (bc.endMarker || "keep");

    body.innerHTML = hdr + `
      ${it.isAdded ? `<div class="sec"><div class="sec-hd"><span>连线形态</span></div>
        <select class="in-sel" id="pConnStyle" aria-label="选择连线形态">${CONNECTOR_STYLES.map((c) => `<option value="${c.id}" ${it.connStyle === c.id ? "selected" : ""}>${c.name}</option>`).join("")}</select>
      </div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>线型与粗细</span></div>
        <div class="seg">${DASH_OPTIONS.map((d) => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
        <div class="slider-row">
          <label for="pLw">粗细</label>
          <input type="range" id="pLw" min="0.5" max="6" step="0.2" value="${lw}"/>
          <span class="val">${Number(lw).toFixed(1)}px</span>
        </div>
        <div class="grid-4">
          ${[1.0, 1.8, 2.8, 4.0].map((v) => `<button type="button" class="btn-sm btn-xs ${Math.abs(lw - v) < 0.15 ? "active" : ""}" data-qlw="${v}">${v}px</button>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>起止端点样式</span></div>
        <div class="grid-2">
          <div><div class="sec-sub" style="margin-bottom:3px;">起点</div><select class="in-sel" id="pStartMk" aria-label="起点样式">${MARKER_OPTIONS.map((m) => `<option value="${m.id}" ${sm === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
          <div><div class="sec-sub" style="margin-bottom:3px;">终点</div><select class="in-sel" id="pEndMk" aria-label="终点样式">${MARKER_OPTIONS.map((m) => `<option value="${m.id}" ${em === m.id ? "selected" : ""}>${m.name}</option>`).join("")}</select></div>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>线箭颜色</span></div>
        ${renderCustomColorRow(col, "#2563eb")}
      </div>
      <div class="sec">
        <div class="row">
          ${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    const cs = document.getElementById("pConnStyle");
    if (cs) cs.onchange = (e) => { pushHistory(); it.connStyle = e.target.value; commitChange(); };
    body.querySelectorAll("[data-dash]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.dash; else bc.strokeDash = b.dataset.dash; commitChange(); });
    document.getElementById("pLw").oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseFloat(e.target.value); if (it.isAdded) it.strokeWidth = v; else bc.strokeWidth = v; e.target.nextElementSibling.textContent = `${v.toFixed(1)}px`; commitChange(true); };
    body.querySelectorAll("[data-qlw]").forEach((b) => b.onclick = () => { pushHistory(); const v = parseFloat(b.dataset.qlw); if (it.isAdded) it.strokeWidth = v; else bc.strokeWidth = v; commitChange(); });
    document.getElementById("pStartMk").onchange = (e) => { pushHistory(); if (it.isAdded) it.startMarker = e.target.value; else bc.startMarker = e.target.value; commitChange(); };
    document.getElementById("pEndMk").onchange = (e) => { pushHistory(); if (it.isAdded) it.endMarker = e.target.value; else bc.endMarker = e.target.value; commitChange(); };
    bindColorPick(body, (hex) => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#2563eb"; else bc.colorHex = hex; commitChange(); });
    const dp = document.getElementById("pDup"); if (dp) dp.onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C3: SHAPE OR ORIGINAL PLATE ---
  if (it.addType === "shape" || it.kind === "plate") {
    const col = it.isAdded ? (it.strokeHex || "#2563eb") : (bc.colorHex || "");
    const fOp = Math.round((it.isAdded ? (it.fillOpacity ?? 0.12) : (bc.fillOpacity ?? 0.24)) * 100);
    const rx = it.isAdded ? (it.rx ?? 8) : (bc.rx ?? 6);
    const dash = it.isAdded ? (it.strokeDash || "none") : (bc.strokeDash || "none");

    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>${it.isAdded ? "切换形状" : "底框样式"}</span></div>
        ${it.isAdded
          ? `<select class="in-sel" id="pShpType" aria-label="选择形状">${SHAPES_CATALOG.map((s) => `<option value="${s.id}" ${it.shapeType === s.id ? "selected" : ""}>${s.name}</option>`).join("")}</select>`
          : `<div class="grid-2">${PLATE_STYLES.map((ps) => `<button type="button" class="btn-sm ${(bc.styleId || "keep") === ps.id ? "active" : ""}" data-ps="${ps.id}">${ps.name}</button>`).join("")}</div>`}
      </div>
      <div class="sec">
        <div class="sec-hd"><span>填充、渐变与边框</span></div>
        ${renderCustomColorRow(col, "#2563eb")}
        ${it.isAdded ? `<button type="button" class="btn-sm ${it.gradient ? "active" : ""}" id="pGrad">柔和渐变填充</button>` : ""}
        <div class="slider-row"><label for="pOp">填充度</label><input type="range" id="pOp" min="0" max="100" step="5" value="${fOp}"/><span class="val">${fOp}%</span></div>
        <div class="slider-row"><label for="pRx">圆角</label><input type="range" id="pRx" min="0" max="24" step="2" value="${rx}"/><span class="val">${rx}px</span></div>
        <div class="seg">${DASH_OPTIONS.slice(0, 4).map((d) => `<button type="button" data-dash="${d.id}" class="${dash === d.id ? "active" : ""}">${d.name}</button>`).join("")}</div>
      </div>
      ${it.isAdded ? `<div class="sec"><div class="sec-hd"><span>精确尺寸</span></div>
        <div class="grid-2">
          <div class="num-field"><span>W</span><input type="number" class="in-num" id="pW" value="${Math.round(it.w)}" aria-label="宽度"/></div>
          <div class="num-field"><span>H</span><input type="number" class="in-num" id="pH" value="${Math.round(it.h)}" aria-label="高度"/></div>
        </div></div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>层级顺序</span></div>
        <div class="grid-4">
          <button type="button" class="btn-sm" data-z="front">置顶</button>
          <button type="button" class="btn-sm" data-z="up">上移</button>
          <button type="button" class="btn-sm" data-z="down">下移</button>
          <button type="button" class="btn-sm" data-z="back">置底</button>
        </div>
        <div class="row">
          ${it.isAdded ? `<button type="button" class="btn-sm" id="pDup" style="flex:1;">复制</button>` : ""}
          <button type="button" class="btn-sm danger" id="pDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindHdrActions(fig, it);
    const stSel = document.getElementById("pShpType");
    if (stSel) stSel.onchange = (e) => { pushHistory(); it.shapeType = e.target.value; commitChange(); };
    body.querySelectorAll("[data-ps]").forEach((b) => b.onclick = () => { pushHistory(); bc.styleId = b.dataset.ps; commitChange(); });
    bindColorPick(body, (hex) => { pushHistory(); if (it.isAdded) { it.fillHex = hex || "#2563eb"; it.strokeHex = hex || "#2563eb"; } else bc.colorHex = hex; commitChange(); });
    const gBtn = document.getElementById("pGrad");
    if (gBtn) gBtn.onclick = () => { pushHistory(); it.gradient = !it.gradient; commitChange(); };
    document.getElementById("pOp").oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10) / 100; if (it.isAdded) it.fillOpacity = v; else bc.fillOpacity = v; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
    document.getElementById("pRx").oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } const v = parseInt(e.target.value, 10); if (it.isAdded) it.rx = v; else bc.rx = v; e.target.nextElementSibling.textContent = `${v}px`; commitChange(true); };
    body.querySelectorAll("[data-dash]").forEach((b) => b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.dash; else bc.strokeDash = b.dataset.dash; commitChange(); });
    const pw = document.getElementById("pW"), ph = document.getElementById("pH");
    if (pw) pw.onchange = () => { pushHistory(); it.w = Math.max(12, Number(pw.value) || it.w); commitChange(); };
    if (ph) ph.onchange = () => { pushHistory(); it.h = Math.max(12, Number(ph.value) || it.h); commitChange(); };
    bindZOrder(body, it, bc);
    const dp = document.getElementById("pDup"); if (dp) dp.onclick = () => duplicateSelected(true);
    document.getElementById("pDel").onclick = deleteSelected;
    return;
  }

  // --- C4: 3D / GRAPHIC / MICROPLOT / MODULE / AI REGION ---
  const cands = getSlotCandidates(it);
  const domNode = document.querySelector(`.svg-atom[data-bid="${it.id}"]`);
  const hasImg = Boolean(domNode && domNode.querySelector("image"));
  const scPct = Math.round((bc ? bc.scale || 1 : 1) * 100);
  const opPct = Math.round((bc ? (bc.opacity ?? 1) : 1) * 100);

  body.innerHTML = hdr + `
    ${!it.isAiRegion ? `<div class="sec">
      <div class="sec-hd">
        <span>换同义图${cands.length ? `（${cands.length}）` : ""}</span>
        <div class="row">
          <button type="button" class="btn-sm btn-xs" id="btnUpLocal">+ 传本地图</button>
          ${bc && (bc.assetId || bc.customAssetUri) ? `<button type="button" class="btn-sm btn-xs" id="btnClrSwap">还原</button>` : ""}
        </div>
      </div>
      ${cands.length ? `<div class="swap-grid">${cands.map((c) => `<button type="button" class="swap-card ${bc && bc.assetId === c.id && !bc.customAssetUri ? "active" : ""}" data-aid="${escAttr(c.id)}" data-aname="${escAttr(c.aname)}"><div class="swap-thumb">${c.preview}</div><div class="swap-lbl">${escAttr(c.label)}</div></button>`).join("")}</div>` : `<div class="sec-sub">暂无预置同义图，可点右上“+ 传本地图”或打开右侧“AI 助手”定制重画。</div>`}
    </div>
    <div class="sec">
      <div class="sec-hd"><span>大小、翻转与层级</span></div>
      <div class="slider-row"><label for="pScale">缩放</label><input type="range" id="pScale" min="40" max="200" step="5" value="${scPct}"/><span class="val">${scPct}%</span></div>
      <div class="slider-row"><label for="pOp">透明度</label><input type="range" id="pOp" min="20" max="100" step="5" value="${opPct}"/><span class="val">${opPct}%</span></div>
      <div class="grid-4">
        <button type="button" class="btn-sm ${bc && bc.flipX ? "active" : ""}" id="pFlip">翻转</button>
        <button type="button" class="btn-sm" data-z="front">置顶</button>
        <button type="button" class="btn-sm" data-z="up">上移</button>
        <button type="button" class="btn-sm" data-z="back">置底</button>
      </div>
    </div>
    ${hasImg ? `<div class="sec">
      <div class="sec-hd"><span>图像处理</span></div>
      <div class="seg">
        <button type="button" data-tone="orig" class="${bc.rasterTone === "orig" ? "active" : ""}">原图</button>
        <button type="button" data-tone="bright" class="${bc.rasterTone === "bright" ? "active" : ""}">清透</button>
        <button type="button" data-tone="clay" class="${bc.rasterTone === "clay" ? "active" : ""}">白模灰</button>
        <button type="button" data-tone="crisp" class="${bc.rasterTone === "crisp" ? "active" : ""}">锐利</button>
      </div>
      <button type="button" class="btn-sm btn-full" id="btnKeyW">一键去除白色背景（透明融入）</button>
    </div>` : `<div class="sec">
      <div class="sec-hd"><span>矢量颜色</span></div>
      ${renderCustomColorRow(bc?.colorHex || "", "#2563eb")}
    </div>`}` : `<div style="font-size:12px;color:var(--ai-ink);line-height:1.6;">这是已圈选的 AI 修改区，请在右侧“AI 助手”写明要求后点“让 AI 直接修改”。</div>`}
    <div class="sec">
      <div class="row">
        <button type="button" class="btn-sm ai" id="pGoAi" style="flex:1.4;">让 AI 优化这块</button>
        <button type="button" class="btn-sm danger" id="pDel" style="flex:0.8;">删除</button>
      </div>
    </div>`;

  bindHdrActions(fig, it);
  body.querySelectorAll(".swap-card").forEach((card) => card.onclick = () => {
    pushHistory();
    if (bc.assetId === card.dataset.aid && !bc.customAssetUri) { bc.assetId = ""; bc.assetName = ""; }
    else { bc.assetId = card.dataset.aid; bc.assetName = card.dataset.aname; bc.customAssetUri = ""; }
    commitChange();
  });
  const ul = document.getElementById("btnUpLocal");
  if (ul) ul.onclick = () => {
    const inp = document.getElementById("assetUploadInput");
    inp.value = "";
    inp.onchange = (ev) => {
      const f = ev.target.files?.[0];
      if (!f) return;
      const rd = new FileReader();
      rd.onload = () => { pushHistory(); bc.customAssetUri = String(rd.result || ""); bc.assetId = "local_" + f.name; bc.assetName = "本地:" + f.name; commitChange(); showToast("已替换图片，可点“一键去除白色背景”"); };
      rd.readAsDataURL(f);
    };
    inp.click();
  };
  const cs = document.getElementById("btnClrSwap");
  if (cs) cs.onclick = () => { pushHistory(); bc.assetId = ""; bc.assetName = ""; bc.customAssetUri = ""; commitChange(); };
  const ps = document.getElementById("pScale");
  if (ps) ps.oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } bc.scale = parseInt(e.target.value, 10) / 100; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
  const po = document.getElementById("pOp");
  if (po) po.oninput = (e) => { if (!e.target._hp) { pushHistory(); e.target._hp = true; } bc.opacity = parseInt(e.target.value, 10) / 100; e.target.nextElementSibling.textContent = `${e.target.value}%`; commitChange(true); };
  const pf = document.getElementById("pFlip");
  if (pf) pf.onclick = () => { pushHistory(); bc.flipX = !bc.flipX; commitChange(); };
  bindZOrder(body, it, bc);
  body.querySelectorAll("[data-tone]").forEach((b) => b.onclick = () => { pushHistory(); bc.rasterTone = b.dataset.tone; commitChange(); });
  const kw = document.getElementById("btnKeyW");
  if (kw) kw.onclick = () => {
    const im = domNode?.querySelector("image");
    const u = im ? (im.getAttribute("href") || im.getAttribute("xlink:href") || "") : "";
    if (!u) return;
    keyWhiteDataUri(u, (png) => { pushHistory(); bc.customAssetUri = png; bc.assetName = bc.assetName || `${it.label}(透明底)`; commitChange(); showToast("已去除白色背景"); });
  };
  bindColorPick(body, (hex) => { pushHistory(); bc.colorHex = hex; commitChange(); });
  document.getElementById("pGoAi").onclick = () => { _toggleAiDrawer(true); document.getElementById("aiPromptInput")?.focus(); };
  document.getElementById("pDel").onclick = deleteSelected;
}

function bindHdrActions(fig, it) {
  document.getElementById("btnHdrLock").onclick = toggleLockSelected;
  const rb = document.getElementById("btnHdrReset");
  if (rb) rb.onclick = () => { pushHistory(); delete getScene(fig.id).blocks[it.id]; commitChange(); showToast("已还原"); };
}

function bindColorPick(body, cb) {
  body.querySelectorAll("[data-hex]").forEach((b) => b.onclick = () => cb(b.dataset.hex));
  const pk = document.getElementById("pPickHex");
  if (pk) pk.onchange = (e) => {
    const inner = body.querySelector(".color-dot-inner");
    if (inner) inner.style.background = e.target.value;
    cb(e.target.value);
  };
}

function bindZOrder(body, it, bc) {
  body.querySelectorAll("[data-z]").forEach((b) => b.onclick = () => {
    pushHistory();
    const target = it.isAdded ? it : bc;
    const z = b.dataset.z;
    target.zOffset = z === "front" ? 40 : (z === "back" ? -40 : (target.zOffset || 0) + (z === "up" ? 1 : -1));
    commitChange();
  });
}

function renderLayersTab(body, fig) {
  const sc = getScene(fig.id);
  const all = getAllItems(fig);
  const kw = (APP.layerSearch || "").trim().toLowerCase();
  const items = all.filter((it) => {
    if (APP.layerFilter === "text" && it.kind !== "text") return false;
    if (APP.layerFilter === "graphic" && !["asset3d", "module", "microplot"].includes(it.kind)) return false;
    if (APP.layerFilter === "plate" && it.kind !== "plate") return false;
    if (APP.layerFilter === "connector" && it.kind !== "connector") return false;
    if (APP.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (kw && !String(it.label || it.text || "").toLowerCase().includes(kw)) return false;
    return true;
  });

  body.innerHTML = `
    <input type="text" class="in-text" id="inLSearch" placeholder="搜索文字或组件..." value="${escAttr(APP.layerSearch)}" aria-label="搜索图层"/>
    <div class="filter-pills">
      ${[["all", "全部"], ["text", "文字"], ["graphic", "图形3D"], ["plate", "底框"], ["connector", "连线"], ["added", "新增"]].map(([id, l]) => `<button type="button" class="f-pill ${APP.layerFilter === id ? "active" : ""}" data-lf="${id}">${l}</button>`).join("")}
    </div>
    <div class="layer-list">
      ${items.map((it) => {
        const bc = it.isAdded ? null : sc.blocks[it.id];
        const hid = Boolean(bc && bc.hidden);
        const lck = isLocked(it.id, fig);
        const act = APP.selectedIds.includes(it.id);
        return `<div class="layer-row ${act ? "active" : ""} ${hid ? "is-dim" : ""}" data-lid="${escAttr(it.id)}">
          <span class="layer-name">${escAttr(it.label || it.text || it.id)}</span>
          <button type="button" class="layer-mini ${lck ? "locked" : ""}" data-lck="${escAttr(it.id)}" aria-label="${lck ? "解锁" : "锁定"}">${lck ? "🔒" : "·"}</button>
          ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="layer-mini" data-eye="${escAttr(it.id)}" aria-label="${hid ? "显示" : "隐藏"}">${hid ? "◌" : "◉"}</button>` : ""}
        </div>`;
      }).join("")}
    </div>`;

  const searchInp = document.getElementById("inLSearch");
  bindImeGuard(searchInp);
  searchInp.oninput = (e) => {
    if (searchInp._imeComposing) return;
    APP.layerSearch = e.target.value;
    renderLayersTab(body, fig);
    const nextInp = document.getElementById("inLSearch");
    if (nextInp) { nextInp.focus(); nextInp.setSelectionRange(nextInp.value.length, nextInp.value.length); }
  };
  searchInp.addEventListener("compositionend", (e) => {
    APP.layerSearch = e.target.value;
    renderLayersTab(body, fig);
    const nextInp = document.getElementById("inLSearch");
    if (nextInp) { nextInp.focus(); nextInp.setSelectionRange(nextInp.value.length, nextInp.value.length); }
  });

  body.querySelectorAll("[data-lf]").forEach((b) => b.onclick = () => { APP.layerFilter = b.dataset.lf; renderLayersTab(body, fig); });
  body.querySelectorAll("[data-lid]").forEach((r) => r.onclick = (e) => {
    if (e.target.closest("[data-lck]") || e.target.closest("[data-eye]")) return;
    APP.selectedIds = e.shiftKey ? [...new Set([...APP.selectedIds, r.dataset.lid])] : [r.dataset.lid];
    renderCanvas(); renderLayersTab(body, fig);
  });
  body.querySelectorAll("[data-lck]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation(); pushHistory();
    const it = findItem(b.dataset.lck, fig);
    if (it?.isAdded) it.locked = !it.locked; else getBc(fig.id, b.dataset.lck).locked = !getBc(fig.id, b.dataset.lck).locked;
    commitChange();
  });
  body.querySelectorAll("[data-eye]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation(); pushHistory();
    const bc = getBc(fig.id, b.dataset.eye); bc.hidden = !bc.hidden;
    commitChange();
  });
}
