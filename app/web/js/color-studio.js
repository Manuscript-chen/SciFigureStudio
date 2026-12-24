/* Professional Color Studio: HSV Canvas Picker, Hue/Alpha Sliders, HEX/RGB Inputs, Eyedropper,
 * Curated Academic/Morandi/WPS Swatches, Live Document Colors & Global Same-Color Replacer.
 */

import { APP, commitChange, escAttr, getCurFig, getScene, isLocked, pushHistory, showToast } from "/js/state.js";

export const SWATCH_COLLECTIONS = [
  {
    id: "doc",
    name: "本图色",
    colors: [],
  },
  {
    id: "journal",
    name: "顶刊色",
    colors: [
      "#1F3C63", "#2D7268", "#3C5E54", "#B85D3B", "#A87C3E", "#5A5668",
      "#4A6F94", "#558E85", "#688C7E", "#CC7E60", "#C49C5E", "#7E7A8D",
      "#E8EFF6", "#E8F3F1", "#EDF3F0", "#F9EEE9", "#F9F3E7", "#F1F0F4",
    ],
  },
  {
    id: "morandi",
    name: "莫兰迪",
    colors: [
      "#4E657E", "#5A7D74", "#8D6A5E", "#A6895B", "#6D737E", "#7E6C7A",
      "#7E94AB", "#84A39B", "#B59387", "#C7AF87", "#979DA8", "#A393A0",
      "#EBF0F5", "#ECF3F1", "#F5EEEC", "#F7F2E8", "#F1F3F6", "#F4F0F3",
    ],
  },
  {
    id: "wps",
    name: "墨纸灰",
    colors: [
      "#14171A", "#2C333D", "#47515E", "#6B7686", "#9AA3B0", "#CBD2DC",
      "#DFE4EC", "#ECEFF4", "#F4F6F9", "#FAF8F4", "#F4F1EA", "#FFFFFF",
      "#1E3A5F", "#2D6A64", "#3E564D", "#9E5338", "#8F6A34", "#534F5E",
    ],
  },
];

let _recentColors = ["#1F3C63", "#2D7268", "#B85D3B", "#A87C3E", "#4A6F94", "#1C2026"];
let _activeSwatchTab = "journal";
let _state = { h: 221, s: 0.85, v: 0.85, a: 1, allowAlpha: false, allowNone: false };
let _onApply = null;
let _onChangeLive = null;
let _pushedHistory = false;
let _open = false;

export function isColorStudioOpen() {
  return _open;
}

export function normalizeHex(raw) {
  let s = String(raw || "").trim().replace(/^#/, "");
  if (/^[0-9a-fA-F]{3}$/.test(s)) s = s.split("").map((c) => c + c).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(s)) return "";
  return `#${s.toUpperCase()}`;
}

export function rgbToHex(r, g, b) {
  const cl = (v) => Math.max(0, Math.min(255, Math.round(Number(v) || 0))).toString(16).padStart(2, "0");
  return `#${cl(r)}${cl(g)}${cl(b)}`.toUpperCase();
}

export function hexToRgb(hex) {
  const h = normalizeHex(hex) || "#1D4ED8";
  const n = parseInt(h.slice(1), 16);
  return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
}

export function rgbToHsv(r, g, b) {
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const max = Math.max(rn, gn, bn), min = Math.min(rn, gn, bn), d = max - min;
  let h = 0;
  if (d > 1e-6) {
    if (max === rn) h = 60 * (((gn - bn) / d) % 6);
    else if (max === gn) h = 60 * ((bn - rn) / d + 2);
    else h = 60 * ((rn - gn) / d + 4);
    if (h < 0) h += 360;
  }
  const s = max <= 1e-6 ? 0 : d / max;
  return { h, s, v: max };
}

export function hsvToRgb(h, s, v) {
  const c = v * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = v - c;
  let rn = 0, gn = 0, bn = 0;
  if (h < 60) [rn, gn, bn] = [c, x, 0];
  else if (h < 120) [rn, gn, bn] = [x, c, 0];
  else if (h < 180) [rn, gn, bn] = [0, c, x];
  else if (h < 240) [rn, gn, bn] = [0, x, c];
  else if (h < 300) [rn, gn, bn] = [x, 0, c];
  else [rn, gn, bn] = [c, 0, x];
  return { r: Math.round((rn + m) * 255), g: Math.round((gn + m) * 255), b: Math.round((bn + m) * 255) };
}

function _parseCssColorToHex(val) {
  if (!val || val === "none" || val === "transparent" || val.startsWith("url(")) return "";
  const direct = normalizeHex(val);
  if (direct) return direct;
  const m = String(val).match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i);
  return m ? rgbToHex(m[1], m[2], m[3]) : "";
}

export function extractDocumentColors(limit = 16) {
  const svg = document.getElementById("mainSvg");
  if (!svg) return [];
  const counts = new Map();
  svg.querySelectorAll(".svg-atom path, .svg-atom rect, .svg-atom circle, .svg-atom ellipse, .svg-atom polygon, .svg-atom line, .svg-atom text, .svg-atom tspan").forEach((el) => {
    if (el.getAttribute("data-hit-pad") === "1") return;
    for (const attr of ["fill", "stroke"]) {
      const hex = _parseCssColorToHex(el.getAttribute(attr) || el.style?.[attr]);
      if (!hex || hex === "#FFFFFF" || hex === "#000000") continue;
      counts.set(hex, (counts.get(hex) || 0) + 1);
    }
  });
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([hex, count]) => ({ hex, count }));
}

export function replaceDocumentColor(fromHex, toHex) {
  const src = normalizeHex(fromHex);
  const dst = normalizeHex(toHex);
  if (!src || !dst || src === dst) return 0;
  const fig = getCurFig();
  if (!fig) return 0;
  const sc = getScene(fig.id);
  const sRgb = hexToRgb(src);
  const nearMatch = (val) => {
    const h = _parseCssColorToHex(val);
    if (!h) return false;
    if (h === src) return true;
    const r = hexToRgb(h);
    return Math.hypot(r.r - sRgb.r, r.g - sRgb.g, r.b - sRgb.b) <= 18;
  };

  let changed = 0;
  pushHistory();

  // 1. Update added items (shapes, connectors, texts)
  for (const it of (sc.addedItems || [])) {
    if (it.locked) continue;
    let touched = false;
    if (nearMatch(it.fillHex)) { it.fillHex = dst; touched = true; }
    if (nearMatch(it.fillHex2)) { it.fillHex2 = dst; touched = true; }
    if (nearMatch(it.strokeHex)) { it.strokeHex = dst; touched = true; }
    if (nearMatch(it.colorHex)) { it.colorHex = dst; touched = true; }
    if (nearMatch(it.boxFill)) { it.boxFill = dst; touched = true; }
    if (nearMatch(it.boxStroke)) { it.boxStroke = dst; touched = true; }
    if (touched) changed++;
  }

  // 2. Update original blocks whose rendered SVG contains the matching source color
  const svg = document.getElementById("mainSvg");
  if (svg) {
    for (const blk of (fig.blocks || [])) {
      if (isLocked(blk.id, fig)) continue;
      const g = svg.querySelector(`.svg-atom[data-bid="${blk.id}"]`);
      if (!g) continue;
      let hitFill = false, hitStroke = false;
      g.querySelectorAll("path,rect,circle,ellipse,polygon,line,text,tspan").forEach((el) => {
        if (nearMatch(el.getAttribute("fill") || el.style?.fill)) hitFill = true;
        if (nearMatch(el.getAttribute("stroke") || el.style?.stroke)) hitStroke = true;
      });
      if (hitFill || hitStroke) {
        const bc = sc.blocks[blk.id] || (sc.blocks[blk.id] = {});
        if (blk.kind === "text" || blk.kind === "connector") {
          bc.colorHex = dst;
        } else {
          if (hitFill) bc.colorHex = dst;
          if (hitStroke) bc.strokeHex = dst;
        }
        changed++;
      }
    }
  }

  if (changed > 0) {
    commitChange();
    showToast(`已将 ${changed} 处 ${src} 批量替换为 ${dst}`);
  } else {
    showToast("当前图稿未找到匹配的同色元素");
  }
  return changed;
}

function _recordRecent(hex) {
  const norm = normalizeHex(hex);
  if (!norm) return;
  _recentColors = [norm, ..._recentColors.filter((c) => c !== norm)].slice(0, 8);
}

export async function pickColorWithEyedropper(onPicked) {
  if (typeof window.EyeDropper === "function") {
    try {
      const ed = new window.EyeDropper();
      const res = await ed.open();
      const hex = normalizeHex(res?.sRGBHex);
      if (hex) {
        _recordRecent(hex);
        onPicked(hex);
        showToast(`已吸取颜色 ${hex}`);
        return;
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      console.warn("Native EyeDropper unavailable, falling back to canvas sampler:", err);
    }
  }

  // Built-in Canvas SVG Eyedropper fallback (works in every browser & touch device)
  const stage = document.getElementById("canvasStage");
  if (!stage) return;
  stage.classList.add("tool-eyedrop");
  showToast("点击画布任意元素吸取颜色（Esc 取消）");

  const cleanup = () => {
    stage.classList.remove("tool-eyedrop");
    stage.removeEventListener("pointerdown", onPick, true);
    window.removeEventListener("keydown", onEsc, true);
  };
  const onEsc = (ev) => { if (ev.key === "Escape") { ev.stopPropagation(); cleanup(); } };
  const onPick = (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
    const target = document.elementFromPoint(ev.clientX, ev.clientY);
    cleanup();
    if (!target) return;
    const cs = getComputedStyle(target);
    const hex = _parseCssColorToHex(target.getAttribute?.("fill"))
      || _parseCssColorToHex(target.getAttribute?.("stroke"))
      || _parseCssColorToHex(cs.fill)
      || _parseCssColorToHex(cs.stroke)
      || _parseCssColorToHex(cs.backgroundColor);
    if (hex) {
      _recordRecent(hex);
      onPicked(hex);
      showToast(`已吸取颜色 ${hex}`);
    } else {
      showToast("未检测到可吸取颜色，请点选色块或线条");
    }
  };
  stage.addEventListener("pointerdown", onPick, true);
  window.addEventListener("keydown", onEsc, true);
}

function _drawSvCanvas() {
  const cvs = document.getElementById("csSvCanvas");
  if (!cvs) return;
  const ctx = cvs.getContext("2d");
  const w = cvs.width, h = cvs.height;
  const hueRgb = hsvToRgb(_state.h, 1, 1);
  ctx.fillStyle = rgbToHex(hueRgb.r, hueRgb.g, hueRgb.b);
  ctx.fillRect(0, 0, w, h);

  const wg = ctx.createLinearGradient(0, 0, w, 0);
  wg.addColorStop(0, "#ffffff");
  wg.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = wg;
  ctx.fillRect(0, 0, w, h);

  const bg = ctx.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, "rgba(0,0,0,0)");
  bg.addColorStop(1, "#000000");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  const cx = Math.max(0, Math.min(w, _state.s * w));
  const cy = Math.max(0, Math.min(h, (1 - _state.v) * h));
  const dot = document.getElementById("csSvDot");
  if (dot) {
    const px = Math.max(6, Math.min(w - 6, cx));
    const py = Math.max(6, Math.min(h - 6, cy));
    dot.style.left = `${(px / w) * 100}%`;
    dot.style.top = `${(py / h) * 100}%`;
  }
}

function _syncStudioUi(emitLive = false) {
  const rgb = hsvToRgb(_state.h, _state.s, _state.v);
  const hex = rgbToHex(rgb.r, rgb.g, rgb.b);
  _drawSvCanvas();

  const sw = document.getElementById("csPreviewChip");
  if (sw) sw.style.background = `rgba(${rgb.r},${rgb.g},${rgb.b},${_state.a})`;
  const hexInp = document.getElementById("csHexInp");
  if (hexInp && document.activeElement !== hexInp) hexInp.value = hex;
  const rInp = document.getElementById("csRInp"), gInp = document.getElementById("csGInp"), bInp = document.getElementById("csBInp");
  if (rInp && document.activeElement !== rInp) rInp.value = String(rgb.r);
  if (gInp && document.activeElement !== gInp) gInp.value = String(rgb.g);
  if (bInp && document.activeElement !== bInp) bInp.value = String(rgb.b);
  const hRng = document.getElementById("csHueRng");
  if (hRng) hRng.value = String(Math.round(_state.h));
  const aRow = document.getElementById("csAlphaRow");
  if (aRow) aRow.classList.toggle("is-hidden", !_state.allowAlpha);
  const aRng = document.getElementById("csAlphaRng");
  if (aRng) aRng.value = String(Math.round(_state.a * 100));
  const aVal = document.getElementById("csAlphaVal");
  if (aVal) aVal.textContent = `${Math.round(_state.a * 100)}%`;

  if (emitLive && _onChangeLive) {
    if (!_pushedHistory) { pushHistory(); _pushedHistory = true; }
    _onChangeLive(hex, _state.a);
  }
}

function _renderSwatches() {
  const tabs = document.getElementById("csSwatchTabs");
  const grid = document.getElementById("csSwatchGrid");
  const rec = document.getElementById("csRecentRow");
  if (!tabs || !grid) return;

  tabs.innerHTML = SWATCH_COLLECTIONS.map((c) => `<button type="button" class="cs-tab ${c.id === _activeSwatchTab ? "active" : ""}" data-cstab="${c.id}">${c.name}</button>`).join("");
  tabs.querySelectorAll("[data-cstab]").forEach((b) => {
    b.onclick = () => { _activeSwatchTab = b.dataset.cstab; _renderSwatches(); };
  });

  let list = [];
  if (_activeSwatchTab === "doc") {
    list = extractDocumentColors(18).map((x) => x.hex);
  } else {
    list = (SWATCH_COLLECTIONS.find((c) => c.id === _activeSwatchTab) || SWATCH_COLLECTIONS[1]).colors;
  }

  const noneTile = _state.allowNone ? `<button type="button" class="cs-sw reset" data-cshex="" aria-label="无颜色"></button>` : "";
  const shown = _state.allowNone && list.length >= 18 ? list.slice(0, 17) : list;
  grid.innerHTML = noneTile + (shown.length
    ? shown.map((hex) => `<button type="button" class="cs-sw" style="background:${hex}" data-cshex="${hex}" aria-label="${hex}"></button>`).join("")
    : `<span class="sec-sub">当前图稿暂无提取色</span>`);

  if (rec) {
    rec.innerHTML = _recentColors.map((hex) => `<button type="button" class="cs-sw" style="background:${hex}" data-cshex="${hex}" aria-label="${hex}"></button>`).join("");
  }

  const bindPick = (root) => {
    root.querySelectorAll("[data-cshex]").forEach((btn) => {
      btn.onclick = () => {
        const picked = btn.dataset.cshex;
        if (!picked) {
          if (_onApply) _onApply("", _state.a);
          closeColorStudio();
          return;
        }
        const rgb = hexToRgb(picked);
        const hsv = rgbToHsv(rgb.r, rgb.g, rgb.b);
        _state.h = hsv.h; _state.s = hsv.s; _state.v = hsv.v;
        _recordRecent(picked);
        _syncStudioUi(false);
        if (_onApply) _onApply(picked, _state.a);
      };
    });
  };
  bindPick(grid);
  if (rec) bindPick(rec);
}

export function closeColorStudio() {
  const pop = document.getElementById("colorStudioPop");
  if (!pop) return;
  pop.classList.remove("open");
  pop.setAttribute("aria-hidden", "true");
  _open = false;
  _onApply = null;
  _onChangeLive = null;
  _pushedHistory = false;
}

export function openColorStudio(anchorEl, opts = {}) {
  const pop = document.getElementById("colorStudioPop");
  if (!pop) return;
  const initHex = normalizeHex(opts.hex) || "#1D4ED8";
  const rgb = hexToRgb(initHex);
  const hsv = rgbToHsv(rgb.r, rgb.g, rgb.b);
  _state = {
    h: hsv.h, s: hsv.s, v: hsv.v,
    a: opts.alpha != null ? Math.max(0, Math.min(1, Number(opts.alpha))) : 1,
    allowAlpha: Boolean(opts.allowAlpha),
    allowNone: Boolean(opts.allowNone),
  };
  _onApply = opts.onApply || null;
  _onChangeLive = opts.onLive || opts.onApply || null;
  _pushedHistory = false;

  const titleEl = document.getElementById("csTitle");
  if (titleEl) titleEl.textContent = opts.title || "颜色设置";

  _renderSwatches();
  _syncStudioUi(false);

  pop.classList.add("open");
  pop.setAttribute("aria-hidden", "false");
  _open = true;

  if (window.innerWidth > 820 && anchorEl) {
    const r = anchorEl.getBoundingClientRect();
    const pw = 276, ph = 390;
    const left = Math.max(8, Math.min(window.innerWidth - pw - 8, r.left > pw + 18 ? r.left - pw - 10 : r.right + 10));
    const top = Math.max(52, Math.min(window.innerHeight - ph - 12, r.top - 16));
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
  } else {
    pop.style.left = "";
    pop.style.top = "";
  }
}

export function initColorStudio() {
  const pop = document.getElementById("colorStudioPop");
  const cvs = document.getElementById("csSvCanvas");
  if (!pop || !cvs) return;

  const pickSv = (ev) => {
    const r = cvs.getBoundingClientRect();
    _state.s = Math.max(0, Math.min(1, (ev.clientX - r.left) / Math.max(r.width, 1)));
    _state.v = Math.max(0, Math.min(1, 1 - (ev.clientY - r.top) / Math.max(r.height, 1)));
    _syncStudioUi(true);
  };
  cvs.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    pickSv(e);
    const om = (ev) => pickSv(ev);
    const ou = () => {
      window.removeEventListener("pointermove", om);
      window.removeEventListener("pointerup", ou);
      const rgb = hsvToRgb(_state.h, _state.s, _state.v);
      const hex = rgbToHex(rgb.r, rgb.g, rgb.b);
      _recordRecent(hex);
      if (_onApply) _onApply(hex, _state.a);
    };
    window.addEventListener("pointermove", om);
    window.addEventListener("pointerup", ou);
  });

  document.getElementById("csHueRng")?.addEventListener("input", (e) => {
    _state.h = Number(e.target.value) || 0;
    _syncStudioUi(true);
  });
  document.getElementById("csHueRng")?.addEventListener("change", () => {
    const rgb = hsvToRgb(_state.h, _state.s, _state.v);
    const hex = rgbToHex(rgb.r, rgb.g, rgb.b);
    _recordRecent(hex);
    if (_onApply) _onApply(hex, _state.a);
  });

  document.getElementById("csAlphaRng")?.addEventListener("input", (e) => {
    _state.a = Math.max(0, Math.min(1, Number(e.target.value) / 100));
    _syncStudioUi(true);
  });

  document.getElementById("csHexInp")?.addEventListener("change", (e) => {
    const hex = normalizeHex(e.target.value);
    if (!hex) return;
    const rgb = hexToRgb(hex);
    const hsv = rgbToHsv(rgb.r, rgb.g, rgb.b);
    _state.h = hsv.h; _state.s = hsv.s; _state.v = hsv.v;
    _recordRecent(hex);
    _syncStudioUi(false);
    if (_onApply) _onApply(hex, _state.a);
  });

  const bindRgb = () => {
    const r = Number(document.getElementById("csRInp")?.value || 0);
    const g = Number(document.getElementById("csGInp")?.value || 0);
    const b = Number(document.getElementById("csBInp")?.value || 0);
    const hex = rgbToHex(r, g, b);
    const hsv = rgbToHsv(r, g, b);
    _state.h = hsv.h; _state.s = hsv.s; _state.v = hsv.v;
    _recordRecent(hex);
    _syncStudioUi(false);
    if (_onApply) _onApply(hex, _state.a);
  };
  ["csRInp", "csGInp", "csBInp"].forEach((id) => document.getElementById(id)?.addEventListener("change", bindRgb));

  document.getElementById("csEyedropBtn")?.addEventListener("click", () => {
    const applyCb = _onApply;
    const alphaVal = _state.a;
    closeColorStudio();
    pickColorWithEyedropper((hex) => {
      if (applyCb) applyCb(hex, alphaVal);
    });
  });

  document.getElementById("csCloseBtn")?.addEventListener("click", closeColorStudio);
  document.addEventListener("pointerdown", (e) => {
    if (_open && !e.target.closest("#colorStudioPop") && !e.target.closest("[data-color-trigger]")) {
      closeColorStudio();
    }
  });
}

export function renderColorChipHtml(id, hex, label, opts = {}) {
  const norm = normalizeHex(hex);
  const swStyle = norm ? `background:${norm}` : "";
  const alphaTag = opts.alpha != null ? `<span class="cchip-alpha">${Math.round(opts.alpha * 100)}%</span>` : "";
  return `<button type="button" class="color-chip-btn" id="${escAttr(id)}" data-color-trigger="1">
    <span class="cchip-sw ${norm ? "" : "is-none"}" style="${swStyle}"></span>
    <span class="cchip-lbl">${escAttr(label)}</span>
    <span class="cchip-hex">${norm || "原色/无"}</span>
    ${alphaTag}
  </button>`;
}
