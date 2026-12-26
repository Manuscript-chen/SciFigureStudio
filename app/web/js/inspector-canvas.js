/* Direct Human-Centric Canvas Size, Image Masking, Geometry (with Exact Angle + 0° Reset) & Connector Style Inspector Helpers */

import { renderColorChipHtml, openColorStudio } from "/js/color-studio.js";
import { applyPhysicalMatting, cropRealPixelRoiCallout } from "/js/specimen-tools.js";
import { APP, apiPost, bindImeGuard, commitChange, escAttr, getBc, getScene, pushHistory, showToast } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";

const QUICK_SWATCHES = ["#1F3C63", "#2D7268", "#B85D3B", "#3B4992", "#8C6428", "#475569", "#DC2626", "#FFFFFF"];

export function renderQuickSwatchRow(groupId, curHex = "") {
  const cur = String(curHex || "").toUpperCase();
  return `<div class="quick-sw-row">${QUICK_SWATCHES.map((hx) => `<button type="button" class="quick-sw ${cur === hx ? "active" : ""}" data-qsw="${groupId}" data-qhex="${hx}" style="background:${hx};" aria-label="快捷配色 ${hx}"></button>`).join("")}</div>`;
}

export function bindQuickSwatchRow(body, groupId, onPick) {
  body.querySelectorAll(`[data-qsw="${groupId}"]`).forEach((b) => {
    b.onclick = () => onPick(b.dataset.qhex);
  });
}

const CANVAS_PRESETS = [
  { name: "16:9 横版", w: 960, h: 540 },
  { name: "4:3 期刊", w: 960, h: 720 },
  { name: "1:1 方图", w: 840, h: 840 },
  { name: "双栏宽图", w: 1080, h: 520 },
  { name: "竖版框架", w: 820, h: 1040 },
];

export function renderCanvasSizeSection(fig) {
  const cw = Math.round(fig.width || 900);
  const ch = Math.round(fig.height || 540);
  return `<div class="sec">
    <div class="sec-hd"><span>画布尺寸</span><span class="sec-sub">${cw}×${ch} px</span></div>
    <div class="grid-2">
      <label class="num-field"><span>宽</span><input type="number" class="in-num" id="cvWInp" min="320" max="2400" step="10" value="${cw}"/></label>
      <label class="num-field"><span>高</span><input type="number" class="in-num" id="cvHInp" min="240" max="2400" step="10" value="${ch}"/></label>
    </div>
    <div class="filter-pills">
      ${CANVAS_PRESETS.map((p) => `<button type="button" class="f-pill ${cw === p.w && ch === p.h ? "active" : ""}" data-cvpre="${p.w}x${p.h}">${p.name}</button>`).join("")}
      <button type="button" class="f-pill" id="btnCvFitContent">按内容适配</button>
    </div>
  </div>`;
}

async function applyCanvasSize(fig, w, h) {
  const nw = Math.max(320, Math.min(2400, Math.round(Number(w) || 900)));
  const nh = Math.max(240, Math.min(2400, Math.round(Number(h) || 540)));
  fig.width = nw;
  fig.height = nh;
  fig.viewBox = `0 0 ${nw} ${nh}`;
  renderCanvas();
  const opRes = await apiPost("/api/ops", {
    figId: fig.id, actor: "human", senderId: APP.clientId, note: `调整画布尺寸 ${nw}×${nh}`,
    ops: [{ op: "set_canvas", width: nw, height: nh }],
  }).catch((err) => { console.warn("set_canvas sync skipped:", err); return null; });
  if (opRes?.version) getScene(fig.id).version = opRes.version;
  window.dispatchEvent(new CustomEvent("sfs:fit-viewport"));
  showToast(`画布已调整为 ${nw} × ${nh} px`);
}

export function bindCanvasSizeSection(body, fig, renderSidebarCb) {
  const wInp = document.getElementById("cvWInp");
  const hInp = document.getElementById("cvHInp");
  const onEdit = async () => {
    await applyCanvasSize(fig, wInp?.value, hInp?.value);
    renderSidebarCb?.();
  };
  wInp?.addEventListener("change", onEdit);
  hInp?.addEventListener("change", onEdit);
  body.querySelectorAll("[data-cvpre]").forEach((b) => {
    b.onclick = async () => {
      const [pw, ph] = b.dataset.cvpre.split("x").map(Number);
      await applyCanvasSize(fig, pw, ph);
      renderSidebarCb?.();
    };
  });
  document.getElementById("btnCvFitContent")?.addEventListener("click", async () => {
    const boxes = Object.values(APP.bboxMap || {}).filter((b) => b && b.width > 2 && b.height > 2);
    if (!boxes.length) { showToast("当前画布暂无元素可适配"); return; }
    const mx = Math.max(...boxes.map((b) => b.x + b.width));
    const my = Math.max(...boxes.map((b) => b.y + b.height));
    await applyCanvasSize(fig, Math.ceil((mx + 36) / 10) * 10, Math.ceil((my + 36) / 10) * 10);
    renderSidebarCb?.();
  });
}

export function renderImageCraftSection(it) {
  const clip = String(it.clipShape || ((it.rx ?? 6) > 0 ? "roundrect" : "none")).toLowerCase();
  const opPct = Math.round((it.opacity ?? 1.0) * 100);
  const rot = Math.round(it.rotate || 0);
  return `<div class="sec">
    <div class="sec-hd"><span>位置与旋转</span><span class="sec-sub">px / °</span></div>
    <div class="grid-2">
      <label class="num-field"><span>X</span><input type="number" class="in-num" id="imgXInp" value="${Math.round(it.x || 0)}"/></label>
      <label class="num-field"><span>Y</span><input type="number" class="in-num" id="imgYInp" value="${Math.round(it.y || 0)}"/></label>
      <label class="num-field"><span>宽</span><input type="number" class="in-num" id="imgWInp" value="${Math.round(it.w || 180)}"/></label>
      <label class="num-field"><span>高</span><input type="number" class="in-num" id="imgHInp" value="${Math.round(it.h || 120)}"/></label>
    </div>
    <div class="rot-ctrl-row">
      <span class="rot-lbl">旋转</span>
      <input type="range" id="slImgRot" min="-180" max="180" value="${rot}" aria-label="旋转角度"/>
      <input type="number" class="in-num rot-num" id="numImgRot" min="-360" max="360" value="${rot}" aria-label="角度数值"/>
      <button type="button" class="btn-sm btn-xs" id="btnImgRotZero" ${rot === 0 ? "disabled" : ""}>归零</button>
    </div>
  </div>
  <div class="sec">
    <div class="sec-hd"><span>裁剪与透明</span>${it.photoLic ? `<span class="sec-sub">${escAttr(it.photoLic)}</span>` : ""}</div>
    <div class="seg">
      ${[["none", "直角"], ["roundrect", "圆角"], ["circle", "正圆"], ["ellipse", "椭圆"]].map(([k, lb]) => `<button type="button" class="${clip === k ? "active" : ""}" data-imgclip="${k}">${lb}</button>`).join("")}
    </div>
    ${clip === "roundrect" ? `<div class="slider-row"><label>圆角</label><input type="range" id="slImgRx" min="0" max="48" value="${Math.round(it.rx ?? 6)}"/><span class="val">${Math.round(it.rx ?? 6)}px</span></div>` : ""}
    <div class="slider-row"><label>透明</label><input type="range" id="slImgOp" min="10" max="100" value="${opPct}"/><span class="val">${opPct}%</span></div>
    <div class="row">
      <button type="button" class="btn-sm ${it.frameBorder !== false ? "active" : ""}" id="btnImgBorder" style="flex:1;">边框</button>
      <button type="button" class="btn-sm ${it.softEdge ? "active" : ""}" id="btnImgSoftEdge" style="flex:1;">羽化边</button>
    </div>
    <div class="sec-hd" style="margin-top:4px;"><span>物理去白溢抠底</span><span class="sec-sub">无白边毛刺</span></div>
    <div class="seg" id="imgMatteSeg">
      <button type="button" class="${!it.cutoutActive ? "active" : ""}" data-imgmatte="orig">原底</button>
      <button type="button" class="${it.cutoutActive && it.cutoutShadowMode !== "remove" ? "active" : ""}" data-imgmatte="preserve_soft">保留柔影</button>
      <button type="button" class="${it.cutoutActive && it.cutoutShadowMode === "remove" ? "active" : ""}" data-imgmatte="remove">纯净透明</button>
    </div>
    <div class="row">
      <button type="button" class="btn-sm ${it.groundedShadow ? "active" : ""}" id="btnImgGroundSh" style="flex:1;">额外接触影</button>
      <button type="button" class="btn-sm ai" id="btnImgRoiZoom" style="flex:1;">ROI 放大镜</button>
    </div>
  </div>`;
}

export function bindImageCraftSection(body, it) {
  body.querySelectorAll("[data-imgclip]").forEach((b) => {
    b.onclick = () => {
      pushHistory();
      it.clipShape = b.dataset.imgclip;
      if (it.clipShape === "roundrect" && !(it.rx > 0)) it.rx = 10;
      commitChange();
    };
  });
  document.getElementById("btnImgSoftEdge")?.addEventListener("click", () => { pushHistory(); it.softEdge = !it.softEdge; commitChange(); });
  document.getElementById("btnImgBorder")?.addEventListener("click", () => { pushHistory(); it.frameBorder = it.frameBorder === false; commitChange(); });
  body.querySelectorAll("[data-imgmatte]").forEach((b) => {
    b.onclick = () => applyPhysicalMatting(it, b.dataset.imgmatte);
  });
  document.getElementById("btnImgGroundSh")?.addEventListener("click", () => { pushHistory(); it.groundedShadow = !it.groundedShadow; commitChange(); });
  document.getElementById("btnImgRoiZoom")?.addEventListener("click", () => cropRealPixelRoiCallout(it));
  const slOp = document.getElementById("slImgOp");
  slOp?.addEventListener("input", (e) => {
    it.opacity = Number(e.target.value) / 100;
    const v = e.target.parentElement?.querySelector(".val");
    if (v) v.textContent = `${Math.round(it.opacity * 100)}%`;
    commitChange(true);
  });
  slOp?.addEventListener("change", () => commitChange(false));
  const slRx = document.getElementById("slImgRx");
  slRx?.addEventListener("input", (e) => {
    it.rx = Number(e.target.value);
    it.clipRx = it.rx;
    const v = e.target.parentElement?.querySelector(".val");
    if (v) v.textContent = `${it.rx}px`;
    commitChange(true);
  });
  slRx?.addEventListener("change", () => commitChange(false));
  document.getElementById("imgXInp")?.addEventListener("change", (e) => { pushHistory(); it.x = Number(e.target.value) || 0; commitChange(); });
  document.getElementById("imgYInp")?.addEventListener("change", (e) => { pushHistory(); it.y = Number(e.target.value) || 0; commitChange(); });
  document.getElementById("imgWInp")?.addEventListener("change", (e) => { pushHistory(); it.w = Math.max(20, Number(e.target.value) || 180); commitChange(); });
  document.getElementById("imgHInp")?.addEventListener("change", (e) => { pushHistory(); it.h = Math.max(20, Number(e.target.value) || 120); commitChange(); });
  const slRot = document.getElementById("slImgRot");
  const numRot = document.getElementById("numImgRot");
  const zeroBtn = document.getElementById("btnImgRotZero");
  slRot?.addEventListener("input", (e) => {
    it.rotate = Number(e.target.value) || 0;
    if (numRot) numRot.value = String(it.rotate);
    if (zeroBtn) zeroBtn.disabled = it.rotate === 0;
    commitChange(true);
  });
  slRot?.addEventListener("change", () => commitChange(false));
  numRot?.addEventListener("change", (e) => {
    pushHistory();
    let v = Math.round(Number(e.target.value) || 0);
    v = ((v + 180) % 360 + 360) % 360 - 180;
    it.rotate = v === -180 ? 180 : v;
    commitChange();
  });
  zeroBtn?.addEventListener("click", () => { pushHistory(); it.rotate = 0; commitChange(); });
}

export function renderGeometrySection(it, fig = null) {
  if (!it || it.addType === "connector" || it.isAiRegion) return "";
  const rawBb = APP.rawBboxMap?.[it.id] || APP.bboxMap?.[it.id];
  const bc = (!it.isAdded && fig) ? getBc(fig.id, it.id) : null;
  let gx = 0, gy = 0, gw = 80, gh = 48;
  if (it.isAdded) {
    gx = Math.round(it.x ?? rawBb?.x ?? 0);
    gy = Math.round(it.y ?? rawBb?.y ?? 0);
    gw = Math.round(it.w ?? it.width ?? rawBb?.width ?? 80);
    gh = Math.round(it.h ?? it.height ?? rawBb?.height ?? 48);
  } else if (rawBb) {
    const sx = bc?.scaleX ?? bc?.scale ?? 1, sy = bc?.scaleY ?? bc?.scale ?? 1;
    gw = Math.round(rawBb.width * sx);
    gh = Math.round(rawBb.height * sy);
    gx = Math.round(rawBb.x + rawBb.width / 2 + (bc?.dx || 0) - gw / 2);
    gy = Math.round(rawBb.y + rawBb.height / 2 + (bc?.dy || 0) - gh / 2);
  }
  const rot = Math.round(it.isAdded ? (it.rotate || 0) : (bc?.rotate || 0));
  return `<div class="sec">
    <div class="sec-hd"><span>位置与旋转</span><span class="sec-sub">px / °</span></div>
    <div class="grid-2">
      <label class="num-field"><span>X</span><input type="number" class="in-num" id="geoX" value="${gx}"/></label>
      <label class="num-field"><span>Y</span><input type="number" class="in-num" id="geoY" value="${gy}"/></label>
      <label class="num-field"><span>宽</span><input type="number" class="in-num" id="geoW" value="${gw}"/></label>
      <label class="num-field"><span>高</span><input type="number" class="in-num" id="geoH" value="${gh}"/></label>
    </div>
    <div class="rot-ctrl-row">
      <span class="rot-lbl">旋转</span>
      <input type="range" id="slGeoRot" min="-180" max="180" value="${rot}" aria-label="旋转角度"/>
      <input type="number" class="in-num rot-num" id="numGeoRot" min="-360" max="360" value="${rot}" aria-label="角度数值"/>
      <button type="button" class="btn-sm btn-xs" id="btnGeoRotZero" ${rot === 0 ? "disabled" : ""}>归零</button>
    </div>
  </div>`;
}

export function bindGeometrySection(it, fig = null) {
  if (!it || it.addType === "connector" || it.isAiRegion) return;
  const ensureRawOrig = () => {
    if (it.addType === "raw_svg") {
      const rb = APP.rawBboxMap?.[it.id] || APP.bboxMap?.[it.id];
      if (!it.origW) it.origW = it.w || rb?.width || 80;
      if (!it.origH) it.origH = it.h || rb?.height || 60;
      if (it.origX == null) it.origX = it.x ?? rb?.x ?? 0;
      if (it.origY == null) it.origY = it.y ?? rb?.y ?? 0;
      it.scale = 1;
    }
  };
  const slRot = document.getElementById("slGeoRot");
  const numRot = document.getElementById("numGeoRot");
  const zeroBtn = document.getElementById("btnGeoRotZero");

  if (it.isAdded) {
    document.getElementById("geoX")?.addEventListener("change", (e) => { pushHistory(); it.x = Number(e.target.value) || 0; commitChange(); });
    document.getElementById("geoY")?.addEventListener("change", (e) => { pushHistory(); it.y = Number(e.target.value) || 0; commitChange(); });
    document.getElementById("geoW")?.addEventListener("change", (e) => {
      pushHistory(); ensureRawOrig();
      it.w = Math.max(8, Number(e.target.value) || 60);
      if ("width" in it) it.width = it.w;
      commitChange();
    });
    document.getElementById("geoH")?.addEventListener("change", (e) => {
      pushHistory(); ensureRawOrig();
      it.h = Math.max(8, Number(e.target.value) || 40);
      if ("height" in it) it.height = it.h;
      commitChange();
    });
    slRot?.addEventListener("input", (e) => {
      it.rotate = Number(e.target.value) || 0;
      if (numRot) numRot.value = String(it.rotate);
      if (zeroBtn) zeroBtn.disabled = it.rotate === 0;
      commitChange(true);
    });
    slRot?.addEventListener("change", () => commitChange(false));
    numRot?.addEventListener("change", (e) => {
      pushHistory();
      let v = Math.round(Number(e.target.value) || 0);
      v = ((v + 180) % 360 + 360) % 360 - 180;
      it.rotate = v === -180 ? 180 : v;
      commitChange();
    });
    zeroBtn?.addEventListener("click", () => { pushHistory(); it.rotate = 0; commitChange(); });
    return;
  }
  if (!fig) return;
  const bc = getBc(fig.id, it.id);
  const rawBb = APP.rawBboxMap?.[it.id] || APP.bboxMap?.[it.id];
  document.getElementById("geoX")?.addEventListener("change", (e) => {
    const sx = bc.scaleX ?? bc.scale ?? 1;
    const nw = (rawBb?.width || 0) * sx;
    pushHistory();
    bc.dx = Math.round(((Number(e.target.value) || 0) + nw / 2) - ((rawBb?.x || 0) + (rawBb?.width || 0) / 2));
    commitChange();
  });
  document.getElementById("geoY")?.addEventListener("change", (e) => {
    const sy = bc.scaleY ?? bc.scale ?? 1;
    const nh = (rawBb?.height || 0) * sy;
    pushHistory();
    bc.dy = Math.round(((Number(e.target.value) || 0) + nh / 2) - ((rawBb?.y || 0) + (rawBb?.height || 0) / 2));
    commitChange();
  });
  document.getElementById("geoW")?.addEventListener("change", (e) => {
    const rw = Math.max(rawBb?.width || 1, 1);
    pushHistory();
    bc.scaleX = Math.max(0.2, Math.min(6, (Number(e.target.value) || rw) / rw));
    if (bc.scaleY == null) bc.scaleY = bc.scale || 1;
    bc.scale = Math.round(((bc.scaleX + bc.scaleY) / 2) * 1000) / 1000;
    commitChange();
  });
  document.getElementById("geoH")?.addEventListener("change", (e) => {
    const rh = Math.max(rawBb?.height || 1, 1);
    pushHistory();
    bc.scaleY = Math.max(0.2, Math.min(6, (Number(e.target.value) || rh) / rh));
    if (bc.scaleX == null) bc.scaleX = bc.scale || 1;
    bc.scale = Math.round(((bc.scaleX + bc.scaleY) / 2) * 1000) / 1000;
    commitChange();
  });
  slRot?.addEventListener("input", (e) => {
    bc.rotate = Number(e.target.value) || 0;
    if (numRot) numRot.value = String(bc.rotate);
    if (zeroBtn) zeroBtn.disabled = bc.rotate === 0;
    commitChange(true);
  });
  slRot?.addEventListener("change", () => commitChange(false));
  numRot?.addEventListener("change", (e) => {
    pushHistory();
    let v = Math.round(Number(e.target.value) || 0);
    v = ((v + 180) % 360 + 360) % 360 - 180;
    bc.rotate = v === -180 ? 180 : v;
    commitChange();
  });
  zeroBtn?.addEventListener("click", () => { pushHistory(); bc.rotate = 0; commitChange(); });
}

const CONN_STYLE_BTNS = [
  ["straight", "直线"], ["elbow", "折线"], ["curved", "曲线"],
  ["ribbon_flow", "丝带流线"], ["bridge_jump", "跨线桥接"], ["cycle_loop", "循环回路"],
  ["curved_block", "宽带弧箭"], ["solid_block_arrow", "实心粗箭"],
];

export function armSliderHistory(body) {
  body?.querySelectorAll("input[type=range]").forEach((r) => {
    r.addEventListener("pointerdown", () => pushHistory());
    r.addEventListener("keydown", (e) => { if (!e.repeat && e.key.startsWith("Arrow")) pushHistory(); });
  });
  body?.querySelectorAll("input[type=text], textarea").forEach((t) => {
    if (t.id === "layerSearchInp") return;
    t.addEventListener("focus", () => pushHistory(), { once: true });
  });
}

export function renderShapeTextSection(it) {
  const txt = String(it.innerText || it.text || "");
  const hasTxt = Boolean(txt.trim());
  const fs = Math.round((it.fontSize || 12) * 10) / 10;
  return `<div class="sec">
    <details class="side-disclosure" ${hasTxt ? "open" : ""}>
      <summary><span>形状内文字</span><span class="sec-sub">${hasTxt ? `${fs}px` : "添加文字"}</span></summary>
      <div class="side-disc-body">
        <textarea class="in-area" id="inShapeTxt" rows="2" placeholder="输入图形内文字（双击画布也可直接改）...">${escAttr(txt)}</textarea>
        <div class="row">
          <button type="button" class="btn-sm" id="btnShFsDec" aria-label="字号减小">A−</button>
          <label class="num-field" style="flex:1;"><span>字号</span><input type="number" class="in-num" id="inShFs" min="6" max="72" step="0.5" value="${fs}"/></label>
          <button type="button" class="btn-sm" id="btnShFsInc" aria-label="字号增大">A+</button>
          <button type="button" class="btn-sm ${it.bold !== false ? "active" : ""}" id="btnShBold" aria-label="加粗"><b>B</b></button>
        </div>
        ${renderColorChipHtml("btnShapeTxtCol", it.textColor || "#0F172A", "文字颜色")}
      </div>
    </details>
  </div>`;
}

export function bindShapeTextSection(it) {
  const ta = document.getElementById("inShapeTxt");
  if (ta) {
    bindImeGuard(ta);
    ta.oninput = () => { it.innerText = ta.value; it.text = ta.value; commitChange(true); };
    ta.onchange = () => { if (ta.value.trim()) it.label = ta.value.trim().split("\n")[0].slice(0, 14); commitChange(false); };
  }
  const setFs = (v) => { pushHistory(); it.fontSize = Math.max(6, Math.min(72, Math.round(v * 2) / 2)); commitChange(); };
  document.getElementById("btnShFsDec")?.addEventListener("click", () => setFs((it.fontSize || 12) - 1));
  document.getElementById("btnShFsInc")?.addEventListener("click", () => setFs((it.fontSize || 12) + 1));
  document.getElementById("inShFs")?.addEventListener("change", (e) => setFs(Number(e.target.value) || 12));
  document.getElementById("btnShBold")?.addEventListener("click", () => { pushHistory(); it.bold = it.bold === false; commitChange(); });
  document.getElementById("btnShapeTxtCol")?.addEventListener("click", (e) => openColorStudio(e.currentTarget, {
    title: "图形内文字色", hex: it.textColor || "#0F172A",
    onApply: (hex) => { pushHistory(); it.textColor = hex || "#0F172A"; commitChange(); },
  }));
}

export function renderConnStyleSection(it) {
  const st = it.connStyle || "straight";
  const isCurve = st === "curved" || st === "curved_block" || st === "spline" || st === "ribbon_flow" || st === "cycle_loop";
  const hasWp = Array.isArray(it.waypoints) && it.waypoints.length >= 3;
  const off = Math.round(Number(it.curveOffset ?? (st === "curved_block" ? 38 : 36)));
  const manual = Number.isFinite(Number(it.c1dx));
  const rad = Math.round(Number(it.cornerRadius ?? 6));
  return `<div class="sec">
    <div class="sec-hd"><span>连线形态</span><span class="sec-sub">双击加拐点</span></div>
    <div class="filter-pills">${CONN_STYLE_BTNS.map(([k, lb]) => `<button type="button" class="f-pill ${st === k || (k === "curved" && st === "spline") ? "active" : ""}" data-cstyle="${k}">${lb}</button>`).join("")}</div>
    ${st === "cycle_loop" ? `<div class="seg"><button type="button" class="${!it.loopOpen ? "active" : ""}" data-cloop="closed">闭合回路</button><button type="button" class="${it.loopOpen ? "active" : ""}" data-cloop="open">半开回路</button></div>` : ""}
    ${isCurve && !hasWp ? `
      <div class="slider-row"><label>${st === "cycle_loop" ? "环幅" : "曲率"}</label><input type="range" id="slConnCurve" min="-160" max="160" step="2" value="${manual ? 0 : off}"/><span class="val">${manual ? "手动" : off}</span></div>
      ${st !== "cycle_loop" ? `<div class="seg">
        <button type="button" class="${it.curveArch === "up" ? "active" : ""}" data-carch="up">向上拱</button>
        <button type="button" class="${it.curveArch === "down" ? "active" : ""}" data-carch="down">向下弯</button>
        <button type="button" class="${!it.curveArch ? "active" : ""}" data-carch="">自由</button>
      </div>` : ""}
      ${manual ? `<button type="button" class="btn-sm btn-full" id="btnConnResetCtrl">恢复自动弧度</button>` : `<div class="sec-sub">${st === "cycle_loop" ? "拖动两端点或滑块调整回路方向与幅度" : "拖动曲线橙色控制点可微调弧度"}</div>`}` : ""}
    ${st === "elbow" || hasWp ? `<div class="slider-row"><label>圆角</label><input type="range" id="slConnRadius" min="0" max="30" value="${rad}"/><span class="val">${rad}px</span></div>` : ""}
    ${hasWp ? `<div class="row"><button type="button" class="btn-sm ${it.smooth ? "active" : ""}" id="btnConnSmooth" style="flex:1;">平滑穿过拐点</button></div>` : ""}
  </div>`;
}

export function bindConnStyleSection(body, it) {
  body.querySelectorAll("[data-cstyle]").forEach((b) => {
    b.onclick = () => {
      pushHistory();
      it.connStyle = b.dataset.cstyle;
      if (it.connStyle === "curved_block" && (it.strokeWidth || 1.8) < 4) it.strokeWidth = 8;
      if (it.connStyle === "bridge_jump") it.zOffset = Math.max(16, Number(it.zOffset) || 16);
      commitChange();
    };
  });
  body.querySelectorAll("[data-cloop]").forEach((b) => {
    b.onclick = () => { pushHistory(); it.loopOpen = b.dataset.cloop === "open"; commitChange(); };
  });
  const sync = (el, txt) => { const v = el?.parentElement?.querySelector(".val"); if (v) v.textContent = txt; };
  const slC = document.getElementById("slConnCurve");
  slC?.addEventListener("input", (e) => {
    it.curveOffset = Number(e.target.value);
    delete it.c1dx; delete it.c1dy; delete it.c2dx; delete it.c2dy; delete it.ctrlX; delete it.ctrlY;
    sync(e.target, String(it.curveOffset));
    commitChange(true);
  });
  slC?.addEventListener("change", () => commitChange(false));
  body.querySelectorAll("[data-carch]").forEach((b) => {
    b.onclick = () => {
      pushHistory();
      it.curveArch = b.dataset.carch;
      if (it.curveArch && Math.abs(Number(it.curveOffset ?? 36)) < 12) it.curveOffset = 48;
      delete it.c1dx; delete it.c1dy; delete it.c2dx; delete it.c2dy; delete it.ctrlX; delete it.ctrlY;
      commitChange();
    };
  });
  document.getElementById("btnConnResetCtrl")?.addEventListener("click", () => {
    pushHistory();
    delete it.c1dx; delete it.c1dy; delete it.c2dx; delete it.c2dy;
    commitChange();
  });
  const slR = document.getElementById("slConnRadius");
  slR?.addEventListener("input", (e) => {
    it.cornerRadius = Number(e.target.value);
    sync(e.target, `${it.cornerRadius}px`);
    commitChange(true);
  });
  slR?.addEventListener("change", () => commitChange(false));
  document.getElementById("btnConnSmooth")?.addEventListener("click", () => { pushHistory(); it.smooth = !it.smooth; commitChange(); });
}
