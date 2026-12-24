/* Interactive Parameter Editor Controls for Pro Declarative Scientific Charts (Zero Native <select>) */

import { escAttr } from "/js/state.js";

const CMAP_OPTS = ["parula", "parula_r", "viridis", "coolwarm", "Blues_r", "plasma", "RdBu_r", "terrain"];
const FIELD_MODES = [
  { v: "dem", n: "地形DEM" },
  { v: "streamlines", n: "洋流流线" },
  { v: "wind_field", n: "风场" },
  { v: "wave_field", n: "波浪场" },
];

const SCHEMA = {
  bar3d: [
    { k: "elev", lbl: "仰角°", type: "num", def: 24, min: 5, max: 75, step: 2 },
    { k: "azim", lbl: "方位°", type: "num", def: -56, min: -180, max: 180, step: 4 },
    { k: "barDx", lbl: "柱宽", type: "num", def: 0.54, min: 0.2, max: 0.85, step: 0.04 },
    { k: "barDy", lbl: "柱深", type: "num", def: 0.44, min: 0.2, max: 0.8, step: 0.04 },
    { k: "cmap", lbl: "色阶", type: "pills", def: "viridis", opts: CMAP_OPTS },
  ],
  surface3d_custom: [
    { k: "elev", lbl: "仰角°", type: "num", def: 28, min: 5, max: 80, step: 2 },
    { k: "azim", lbl: "方位°", type: "num", def: -52, min: -180, max: 180, step: 4 },
    { k: "colorbar", lbl: "色条", type: "chk", def: true },
    { k: "cmap", lbl: "色阶", type: "pills", def: "viridis", opts: CMAP_OPTS },
  ],
  area3d_stacked: [
    { k: "depthX", lbl: "横深", type: "num", def: 2.8, min: 0.5, max: 12, step: 0.5 },
    { k: "depthY", lbl: "纵深", type: "num", def: 48, min: 5, max: 260, step: 5 },
  ],
  contour_annotated: [
    { k: "levels", lbl: "层数", type: "num", def: 12, min: 4, max: 90, step: 2 },
    { k: "filled", lbl: "填色", type: "chk", def: true },
    { k: "colorbar", lbl: "色条", type: "chk", def: true },
    { k: "cmap", lbl: "色阶", type: "pills", def: "parula", opts: CMAP_OPTS },
  ],
  scatter_field_2d: [
    { k: "markerSize", lbl: "点径", type: "num", def: 18, min: 4, max: 60, step: 2 },
    { k: "colorbar", lbl: "色条", type: "chk", def: true },
    { k: "cmap", lbl: "色阶", type: "pills", def: "viridis", opts: CMAP_OPTS },
  ],
  dual_axis_line: [
    { k: "y2label", lbl: "右Y轴", type: "txt", def: "右轴指标" },
  ],
  line_gradient: [
    { k: "gradAlpha", lbl: "渐变浓", type: "num", def: 0.55, min: 0.1, max: 0.9, step: 0.05 },
    { k: "dataLabels", lbl: "标数值", type: "chk", def: true },
  ],
  bar_split: [
    { k: "splitIndex", lbl: "分界位", type: "num", def: 2, min: 1, max: 40, step: 1 },
    { k: "barWidth", lbl: "柱宽", type: "num", def: 0.48, min: 0.2, max: 0.85, step: 0.05 },
  ],
  grid_map: [
    { k: "colorbar", lbl: "色条", type: "chk", def: true },
    { k: "cellNumbers", lbl: "格内数", type: "chk", def: true },
    { k: "basemapBlend", lbl: "底图融合", type: "pills", def: "multiply", opts: ["multiply", "alpha"] },
    { k: "cmap", lbl: "色阶", type: "pills", def: "coolwarm", opts: CMAP_OPTS },
  ],
  field_panel: [
    { k: "seed", lbl: "种子", type: "num", def: 17, min: 1, max: 999, step: 1 },
    { k: "mode", lbl: "物理场", type: "pillsObj", def: "dem", opts: FIELD_MODES },
  ],
  step_timeseries: [
    { k: "useStep", lbl: "阶梯折线", type: "chk", def: false },
    { k: "lw", lbl: "线宽", type: "num", def: 0.85, min: 0.4, max: 3.0, step: 0.1 },
  ],
};

export function renderProChartParams(hostEl, chartType, styleSpec, onChange) {
  if (!hostEl) return;
  const fields = SCHEMA[chartType];
  if (!fields || !fields.length) {
    hostEl.innerHTML = "";
    hostEl.classList.add("is-hidden");
    return;
  }
  const cur = styleSpec && typeof styleSpec === "object" ? styleSpec : {};
  hostEl.classList.remove("is-hidden");
  hostEl.innerHTML = `<span class="sec-sub" style="font-weight:600;color:var(--ink);">高阶参数</span>` + fields.map((f) => {
    const val = cur[f.k] !== undefined ? cur[f.k] : f.def;
    if (f.type === "chk") {
      return `<label class="toggle-chip"><input type="checkbox" data-pro-k="${f.k}" ${val ? "checked" : ""}/><span>${f.lbl}</span></label>`;
    }
    if (f.type === "pills") {
      const btns = f.opts.map((o) => `<button type="button" class="ic-tab ${String(val) === o ? "active" : ""}" data-pro-pill="${f.k}" data-pro-val="${escAttr(o)}" style="padding:2px 7px;font-size:11px;">${escAttr(o)}</button>`).join("");
      return `<div class="row" style="gap:3px;flex-wrap:wrap;"><span class="sec-sub">${f.lbl}</span>${btns}</div>`;
    }
    if (f.type === "pillsObj") {
      const btns = f.opts.map((o) => `<button type="button" class="ic-tab ${String(val) === o.v ? "active" : ""}" data-pro-pill="${f.k}" data-pro-val="${escAttr(o.v)}" style="padding:2px 7px;font-size:11px;">${escAttr(o.n)}</button>`).join("");
      return `<div class="row" style="gap:3px;flex-wrap:wrap;"><span class="sec-sub">${f.lbl}</span>${btns}</div>`;
    }
    if (f.type === "txt") {
      return `<label class="row" style="gap:4px;"><span class="sec-sub">${f.lbl}</span><input type="text" class="in-text" data-pro-k="${f.k}" value="${escAttr(String(val || ""))}" style="width:116px;height:26px;"/></label>`;
    }
    return `<label class="row" style="gap:4px;"><span class="sec-sub">${f.lbl}</span><input type="number" class="in-num" data-pro-k="${f.k}" value="${escAttr(String(val))}" min="${f.min}" max="${f.max}" step="${f.step}" style="width:60px;height:26px;"/></label>`;
  }).join("");

  hostEl.querySelectorAll("[data-pro-k]").forEach((el) => {
    const fire = () => {
      const k = el.dataset.proK;
      const f = fields.find((x) => x.k === k);
      if (!f) return;
      const nextVal = f.type === "chk" ? el.checked : (f.type === "num" ? Number(el.value) : el.value);
      onChange(k, nextVal);
    };
    el.addEventListener(el.type === "text" ? "input" : "change", fire);
  });
  hostEl.querySelectorAll("[data-pro-pill]").forEach((btn) => {
    btn.onclick = () => {
      const k = btn.dataset.proPill;
      const v = btn.dataset.proVal;
      hostEl.querySelectorAll(`[data-pro-pill="${k}"]`).forEach((b) => b.classList.toggle("active", b === btn));
      onChange(k, v);
    };
  });
}
