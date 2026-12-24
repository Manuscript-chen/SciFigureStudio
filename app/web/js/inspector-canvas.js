/* Direct Human-Centric Canvas Size, Image Masking, Geometry & Connector Style Inspector Helpers */

import { cropRealPixelRoiCallout, togglePhotoCutout } from "/js/specimen-tools.js";
import { APP, apiPost, commitChange, escAttr, getScene, pushHistory, showToast } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";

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
    <div class="filter-pills" style="margin-top:6px;">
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
  await apiPost("/api/ops", {
    figId: fig.id, actor: "human", note: `调整画布尺寸 ${nw}×${nh}`,
    ops: [{ op: "set_canvas", width: nw, height: nh }],
  }).catch((err) => { console.warn("set_canvas sync skipped:", err); });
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
  return `<div class="sec">
    <div class="sec-hd"><span>实景裁剪与抠底工艺</span>${it.photoLic ? `<span class="sec-sub">${escAttr(it.photoLic)}</span>` : ""}</div>
    <div class="seg">
      ${[["none", "直角"], ["roundrect", "圆角"], ["circle", "正圆"], ["ellipse", "椭圆"]].map(([k, lb]) => `<button type="button" class="${clip === k ? "active" : ""}" data-imgclip="${k}">${lb}</button>`).join("")}
    </div>
    <div class="row">
      <button type="button" class="btn-sm ${it.softEdge ? "active" : ""}" id="btnImgSoftEdge" style="flex:1;">软边羽化</button>
      <button type="button" class="btn-sm ${it.frameBorder !== false ? "active" : ""}" id="btnImgBorder" style="flex:1;">显示边框</button>
    </div>
    <div class="row">
      <button type="button" class="btn-sm ${it.cutoutActive ? "active" : ""}" id="btnImgCutout" style="flex:1;">${it.cutoutActive ? "恢复原底" : "羽化去白底"}</button>
      <button type="button" class="btn-sm ${it.groundedShadow ? "active" : ""}" id="btnImgGroundSh" style="flex:1;">贴地接触影</button>
    </div>
    <div class="slider-row"><label>透明</label><input type="range" id="slImgOp" min="10" max="100" value="${opPct}"/><span class="val">${opPct}%</span></div>
    ${clip === "roundrect" ? `<div class="slider-row"><label>圆角</label><input type="range" id="slImgRx" min="0" max="48" value="${Math.round(it.rx ?? 6)}"/><span class="val">${Math.round(it.rx ?? 6)}px</span></div>` : ""}
    <div class="grid-2">
      <label class="num-field"><span>宽</span><input type="number" class="in-num" id="imgWInp" value="${Math.round(it.w || 180)}"/></label>
      <label class="num-field"><span>高</span><input type="number" class="in-num" id="imgHInp" value="${Math.round(it.h || 120)}"/></label>
    </div>
    <button type="button" class="btn-sm ai btn-full" id="btnImgRoiZoom">生成真像素 ROI 局部放大镜</button>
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
  document.getElementById("btnImgCutout")?.addEventListener("click", () => togglePhotoCutout(it));
  document.getElementById("btnImgGroundSh")?.addEventListener("click", () => { pushHistory(); it.groundedShadow = !it.groundedShadow; commitChange(); });
  document.getElementById("btnImgRoiZoom")?.addEventListener("click", () => cropRealPixelRoiCallout(it));
  document.getElementById("slImgOp")?.addEventListener("input", (e) => {
    it.opacity = Number(e.target.value) / 100;
    const v = e.target.parentElement?.querySelector(".val");
    if (v) v.textContent = `${Math.round(it.opacity * 100)}%`;
    commitChange(true);
  });
  document.getElementById("slImgRx")?.addEventListener("input", (e) => {
    it.rx = Number(e.target.value);
    it.clipRx = it.rx;
    const v = e.target.parentElement?.querySelector(".val");
    if (v) v.textContent = `${it.rx}px`;
    commitChange(true);
  });
  document.getElementById("imgWInp")?.addEventListener("change", (e) => { pushHistory(); it.w = Math.max(20, Number(e.target.value) || 180); commitChange(); });
  document.getElementById("imgHInp")?.addEventListener("change", (e) => { pushHistory(); it.h = Math.max(20, Number(e.target.value) || 120); commitChange(); });
}

export function renderGeometrySection(it) {
  if (!it?.isAdded || it.addType === "connector") return "";
  return `<div class="sec">
    <div class="sec-hd"><span>位置与尺寸</span><span class="sec-sub">px / °</span></div>
    <div class="grid-2">
      <label class="num-field"><span>X</span><input type="number" class="in-num" id="geoX" value="${Math.round(it.x || 0)}"/></label>
      <label class="num-field"><span>Y</span><input type="number" class="in-num" id="geoY" value="${Math.round(it.y || 0)}"/></label>
      <label class="num-field"><span>宽</span><input type="number" class="in-num" id="geoW" value="${Math.round(it.w ?? it.width ?? 80)}"/></label>
      <label class="num-field"><span>高</span><input type="number" class="in-num" id="geoH" value="${Math.round(it.h ?? it.height ?? 48)}"/></label>
    </div>
    <div class="slider-row" style="margin-top:4px;"><label>旋转</label><input type="range" id="slGeoRot" min="-180" max="180" value="${Math.round(it.rotate || 0)}"/><span class="val">${Math.round(it.rotate || 0)}°</span></div>
  </div>`;
}

export function bindGeometrySection(it) {
  if (!it?.isAdded || it.addType === "connector") return;
  document.getElementById("geoX")?.addEventListener("change", (e) => { pushHistory(); it.x = Number(e.target.value) || 0; commitChange(); });
  document.getElementById("geoY")?.addEventListener("change", (e) => { pushHistory(); it.y = Number(e.target.value) || 0; commitChange(); });
  document.getElementById("geoW")?.addEventListener("change", (e) => { pushHistory(); it.w = Math.max(8, Number(e.target.value) || 60); if ("width" in it) it.width = it.w; commitChange(); });
  document.getElementById("geoH")?.addEventListener("change", (e) => { pushHistory(); it.h = Math.max(8, Number(e.target.value) || 40); if ("height" in it) it.height = it.h; commitChange(); });
  document.getElementById("slGeoRot")?.addEventListener("input", (e) => {
    it.rotate = Number(e.target.value);
    const v = e.target.parentElement?.querySelector(".val");
    if (v) v.textContent = `${it.rotate}°`;
    commitChange(true);
  });
}

const CONN_STYLE_BTNS = [
  ["straight", "直线"], ["elbow", "折线"], ["curved", "曲线"],
  ["curved_block", "宽带弧箭"], ["solid_block_arrow", "实心粗箭"],
];

export function renderConnStyleSection(it) {
  const st = it.connStyle || "straight";
  return `<div class="sec">
    <div class="sec-hd"><span>连线形态</span></div>
    <div class="filter-pills">${CONN_STYLE_BTNS.map(([k, lb]) => `<button type="button" class="f-pill ${st === k ? "active" : ""}" data-cstyle="${k}">${lb}</button>`).join("")}</div>
  </div>`;
}

export function bindConnStyleSection(body, it) {
  body.querySelectorAll("[data-cstyle]").forEach((b) => {
    b.onclick = () => {
      pushHistory();
      it.connStyle = b.dataset.cstyle;
      if (it.connStyle === "curved_block" && (it.strokeWidth || 1.8) < 4) it.strokeWidth = 8;
      commitChange();
    };
  });
}
