/* Customizable Textbox (Horizontal/Vertical/Box/Spacing), 12 Editorial Academic Title/Badge Presets & SVG Effects */

import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { APP, commitChange, escAttr, getCurFig, getScene, hexRgba, pushHistory, showToast } from "/js/state.js";

export const EFFECT_PRESETS = [
  { id: "none", name: "无效果" },
  { id: "shadow_soft", name: "纸面微影" },
  { id: "shadow_deep", name: "层级投影" },
  { id: "halo_paper", name: "白晕防压线" },
];

export const TEXTBOX_PRESETS = [
  { id: "tb_horiz", name: "极简横排框", desc: "纯白细边，支持多行与边距调节", cfg: { text: "双击编辑模块说明", w: 176, h: 42, fontSize: 12.5, boxFill: "#ffffff", boxStroke: "#cbd5e1", borderWidth: 1.1, rx: 6, padX: 10, padY: 8 } },
  { id: "tb_vert", name: "左侧竖排层标", desc: "适配四层架构与泳道纵栏标题", cfg: { text: "端侧感知层", w: 32, h: 136, fontSize: 12, bold: true, vertical: true, colorHex: "#ffffff", boxFill: "#1e3a5f", boxStroke: "#1e3a5f", borderWidth: 1, rx: 5, padX: 6, padY: 10 } },
  { id: "tb_card", name: "期刊浅灰注记卡", desc: "柔和微灰底 + 柔和层次阴影", cfg: { text: "核心创新模块\n支持自定义圆角、行距与字距", w: 214, h: 62, fontSize: 12, boxFill: "#f8fafc", boxStroke: "#cbd5e1", borderWidth: 1.1, rx: 8, padX: 12, padY: 10, effect: "shadow_soft" } },
  { id: "tb_dash", name: "虚线边界说明框", desc: "科研约束条件与计算域标注", cfg: { text: "约束说明：数据本地留存不出户", w: 216, h: 40, fontSize: 11.5, colorHex: "#475569", boxFill: "#f8fafc", boxStroke: "#94a3b8", borderWidth: 1.1, borderDash: "5,3", rx: 6, padX: 10, padY: 8 } },
  { id: "tb_pill", name: "深墨步骤胶囊", desc: "阶段编号、子标与结论强调", cfg: { text: "01 · 核心结论", w: 138, h: 30, fontSize: 11.5, bold: true, colorHex: "#ffffff", boxFill: "#18181b", boxStroke: "#18181b", borderWidth: 1, rx: 15, padX: 12, padY: 6 } },
  { id: "tb_plain", name: "无框透明图注", desc: "顶刊极简标题、轴标与维度注记", cfg: { text: "双击输入图注文字", w: 150, h: 30, fontSize: 12.5, colorHex: "#111827", boxFill: "", boxStroke: "", borderWidth: 0, rx: 0, padX: 4, padY: 4 } },
];

/* 12 Authentic Human Publication Typography & Editorial Callout Presets (Zero gradient text, zero 2003 WordArt!) */
export const WORDART_PRESETS = [
  { id: "wa_ink", name: "刊印深墨主标", sample: "总体架构", fill: "#1c2026", fill2: "", stroke: "", sw: 0, effect: "none", bold: true, fs: 21 },
  { id: "wa_navy", name: "墨蓝章节标题", sample: "研究框架", fill: "#1f3c63", fill2: "", stroke: "", sw: 0, effect: "none", bold: true, fs: 20 },
  { id: "wa_pill_ink", name: "深墨步骤标", sample: "01 感知层", fill: "#ffffff", fill2: "", stroke: "", sw: 0, boxFill: "#1e242c", boxStroke: "#1e242c", rx: 14, effect: "none", bold: true, fs: 12.5 },
  { id: "wa_kpi_teal", name: "松青指标卡", sample: "+6.7% ↑", fill: "#2d7268", fill2: "", stroke: "", sw: 0, boxFill: "#edf5f3", boxStroke: "#9bc2ba", rx: 6, effect: "none", bold: true, fs: 15 },
  { id: "wa_kpi_coral", name: "暖陶亮点标", sample: "核心创新", fill: "#a84f32", fill2: "", stroke: "", sw: 0, boxFill: "#f9f0eb", boxStroke: "#d8a894", rx: 6, effect: "none", bold: true, fs: 13.5 },
  { id: "wa_subfig", name: "顶刊子图标", sample: "(a) 架构", fill: "#ffffff", fill2: "", stroke: "", sw: 0, boxFill: "#263240", boxStroke: "#263240", rx: 4, effect: "none", bold: true, fs: 12.5 },
  { id: "wa_navy_tag", name: "素蓝柔底标", sample: "特征融合", fill: "#1f3c63", fill2: "", stroke: "", sw: 0, boxFill: "#eef3f8", boxStroke: "#a4bbd4", rx: 5, effect: "none", bold: true, fs: 12.5 },
  { id: "wa_slate_note", name: "纸灰公式卡", sample: "B × L × D", fill: "#333d4a", fill2: "", stroke: "", sw: 0, boxFill: "#f4f6f9", boxStroke: "#cbd2dc", rx: 4, effect: "none", bold: true, fs: 12.5 },
  { id: "wa_halo_dk", name: "白晕防压字", sample: "关键路径", fill: "#1c2026", fill2: "", stroke: "#ffffff", sw: 3.2, effect: "none", bold: true, fs: 17 },
  { id: "wa_sub_plain", name: "无框英文副标", sample: "Methods", fill: "#5a6472", fill2: "", stroke: "", sw: 0, effect: "none", bold: false, fs: 13 },
  { id: "wa_ochre_tag", name: "赭金约束标", sample: "边界约束", fill: "#8c6428", fill2: "", stroke: "", sw: 0, boxFill: "#f9f4e8", boxStroke: "#d8c398", rx: 5, effect: "none", bold: true, fs: 12.5 },
  { id: "wa_paper_badge", name: "白底细框标", sample: "实验验证", fill: "#1f3c63", fill2: "", stroke: "", sw: 0, boxFill: "#ffffff", boxStroke: "#1f3c63", rx: 4, effect: "none", bold: true, fs: 12.5 },
];

export function renderWordArtSwatchSvg(w, scope = "m") {
  const gid = `wasw_${scope}_${w.id}`;
  const hasGrad = Boolean(w.fill2);
  const fillVal = hasGrad ? `url(#${gid})` : w.fill;
  const defs = hasGrad
    ? `<defs><linearGradient id="${gid}" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="${w.fill}"/><stop offset="100%" stop-color="${w.fill2}"/></linearGradient></defs>`
    : "";
  const boxEl = w.boxFill
    ? `<rect x="10" y="3" width="88" height="22" rx="${Math.min(11, w.rx || 5)}" fill="${w.boxFill}" stroke="${w.boxStroke || "none"}" stroke-width="1"/>`
    : "";
  const strokeAttr = w.stroke && w.sw > 0
    ? `stroke="${w.stroke}" stroke-width="${Math.min(w.sw, 2.4)}" stroke-linejoin="round" paint-order="stroke fill"`
    : "";
  const fs = w.boxFill ? 11.5 : 14.5;
  return `<svg class="wa-svg" viewBox="0 0 108 28" width="102" height="26" aria-hidden="true">${defs}${boxEl}<text x="54" y="${w.boxFill ? 18 : 19}" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="${fs}" font-weight="700" fill="${fillVal}" ${strokeAttr}>${escAttr(w.sample)}</text></svg>`;
}

export function ensureEffectFilter(svgRoot, effectId, accentHex = "#1e3a5f") {
  if (!svgRoot || !effectId || effectId === "none" || effectId === "tilt3d" || effectId === "reflect") return "";
  const ns = "http://www.w3.org/2000/svg";
  let defs = svgRoot.querySelector("defs");
  if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
  const cleanCol = (accentHex || "#1e3a5f").replace(/[^0-9a-fA-F]/g, "").slice(0, 6) || "1e3a5f";
  const fid = `eff_${effectId}_${effectId === "glow_soft" ? cleanCol : "std"}`;
  if (!defs.querySelector(`#${fid}`)) {
    const f = document.createElementNS(ns, "filter");
    f.setAttribute("id", fid);
    f.setAttribute("x", "-24%"); f.setAttribute("y", "-24%");
    f.setAttribute("width", "148%"); f.setAttribute("height", "148%");
    if (effectId === "shadow_soft") {
      f.innerHTML = `<feDropShadow dx="0" dy="2" stdDeviation="2.4" flood-color="#1c2026" flood-opacity="0.09"/>`;
    } else if (effectId === "shadow_deep") {
      f.innerHTML = `<feDropShadow dx="1" dy="4" stdDeviation="3.6" flood-color="#1c2026" flood-opacity="0.16"/>`;
    } else if (effectId === "halo_paper") {
      f.innerHTML = `<feDropShadow dx="0" dy="0" stdDeviation="2.2" flood-color="#ffffff" flood-opacity="0.96"/>`;
    } else if (effectId === "glow_soft") {
      f.innerHTML = `<feDropShadow dx="0" dy="0" stdDeviation="2.8" flood-color="#${cleanCol}" flood-opacity="0.28"/>`;
    } else if (effectId === "soft_edge") {
      f.innerHTML = `<feGaussianBlur stdDeviation="1.2"/>`;
    }
    defs.appendChild(f);
  }
  return `url(#${fid})`;
}

export function applyEffectAttributes(g, effectId, bbox, svgRoot, accentHex) {
  if (!effectId || effectId === "none") return;
  const fUrl = ensureEffectFilter(svgRoot, effectId, accentHex);
  if (fUrl) g.setAttribute("filter", fUrl);
  if (effectId === "tilt3d" && bbox) {
    const cx = bbox.x + bbox.width / 2, cy = bbox.y + bbox.height / 2;
    const prev = g.getAttribute("transform") || "";
    g.setAttribute("transform", `${prev} translate(${cx.toFixed(1)},${cy.toFixed(1)}) skewX(-7) scale(1,0.96) translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})`.trim());
  }
}

export function renderEnhancedTextMarkup(it, svgRoot) {
  const x = Number(it.x) || 0, y = Number(it.y) || 0;
  const fs = Number(it.fontSize) || 13;
  const lh = Number(it.lineHeight) || 1.36;
  const ls = Number(it.letterSpacing) || 0;
  const padX = Number(it.padX ?? 10), padY = Number(it.padY ?? 7);
  const rawText = String(it.text || "双击编辑文字");
  const lines = rawText.split(/\r?\n/);
  const isVert = Boolean(it.vertical);

  const maxChars = Math.max(1, ...lines.map((l) => Array.from(l).reduce((a, ch) => a + (ch.charCodeAt(0) > 127 ? 1 : 0.56), 0)));
  const estW = isVert ? Math.max(30, lines.length * fs * lh + padX * 2) : Math.max(44, maxChars * (fs + ls) + padX * 2);
  const estH = isVert ? Math.max(50, Math.max(...lines.map((l) => Array.from(l).length)) * (fs * 1.12 + ls) + padY * 2) : Math.max(26, lines.length * fs * lh + padY * 2);
  const w = Math.max(10, Number(it.w ?? it.width) || estW);
  const h = Math.max(10, Number(it.h ?? it.height) || estH);
  const effPadX = w < 26 ? Math.min(padX, 2) : padX;
  const effPadY = h < 22 ? Math.min(padY, 1) : padY;

  let boxSvg = "";
  const hasBox = Boolean(it.boxFill || it.boxStroke || it.boxFillMode === "gradient");
  if (hasBox) {
    let bFill = it.boxFill ? hexRgba(it.boxFill, it.boxOpacity ?? 0.98) : "none";
    if (it.boxFillMode === "gradient" && svgRoot && it.boxFill) {
      const ns = "http://www.w3.org/2000/svg";
      let defs = svgRoot.querySelector("defs");
      if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
      const gid = `tbg_${it.id}`;
      defs.querySelector(`#${gid}`)?.remove();
      const lg = document.createElementNS(ns, "linearGradient");
      lg.setAttribute("id", gid);
      lg.setAttribute("x1", "0%"); lg.setAttribute("y1", "0%"); lg.setAttribute("x2", "100%"); lg.setAttribute("y2", "100%");
      lg.innerHTML = `<stop offset="0%" stop-color="${it.boxFill}" stop-opacity="${it.boxOpacity ?? 0.98}"/><stop offset="100%" stop-color="${it.boxFill2 || "#ffffff"}" stop-opacity="${it.boxOpacity ?? 0.98}"/>`;
      defs.appendChild(lg);
      bFill = `url(#${gid})`;
    }
    const bStroke = it.boxStroke || "none";
    const bSw = Number(it.borderWidth ?? 1.1);
    const bDash = it.borderDash && it.borderDash !== "none" ? `stroke-dasharray="${it.borderDash}"` : "";
    const brx = Number(it.rx ?? 5);
    boxSvg = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${brx}" fill="${bFill}" stroke="${bStroke}" stroke-width="${bSw}" ${bDash}/>`;
  } else {
    const hp = (w < 36 || h < 24) ? 1 : 3;
    boxSvg = `<rect data-hit-pad="1" x="${(x - hp).toFixed(1)}" y="${(y - hp).toFixed(1)}" width="${(w + hp * 2).toFixed(1)}" height="${(h + hp * 2).toFixed(1)}" fill="transparent"/>`;
  }

  let txtFill = it.colorHex || "#111827";
  if (it.wordArtFill2 && svgRoot) {
    const ns = "http://www.w3.org/2000/svg";
    let defs = svgRoot.querySelector("defs");
    if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
    const wgid = `wag_${it.id}`;
    defs.querySelector(`#${wgid}`)?.remove();
    const lg = document.createElementNS(ns, "linearGradient");
    lg.setAttribute("id", wgid);
    lg.setAttribute("x1", "0%"); lg.setAttribute("y1", "0%"); lg.setAttribute("x2", "100%"); lg.setAttribute("y2", "0%");
    lg.innerHTML = `<stop offset="0%" stop-color="${txtFill}"/><stop offset="100%" stop-color="${it.wordArtFill2}"/>`;
    defs.appendChild(lg);
    txtFill = `url(#${wgid})`;
  }

  const rawFf = String(it.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif").trim();
  const normFf = /^(?:SimSun|宋体)$/i.test(rawFf) ? "STZhongsong, STSong, SimSun, Noto Serif SC, serif" : rawFf;
  const ff = escAttr(normFf);
  const fw = String(it.fontWeight || (it.bold ? "700" : "500"));
  const fst = it.italic ? "italic" : "normal";
  const decs = [it.underline ? "underline" : "", it.strike ? "line-through" : ""].filter(Boolean).join(" ") || "none";
  const strokeCol = it.whiteHalo ? "#ffffff" : (it.textStrokeHex || "none");
  const strokeW = it.whiteHalo ? 3.2 : (it.textStrokeHex ? (Number(it.textStrokeWidth) || 1.6) : 0);
  const haloAttr = it.whiteHalo ? 'data-halo="true"' : "";
  const paintOrder = strokeW > 0 ? `${haloAttr} stroke="${strokeCol}" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill"` : haloAttr;
  const lsAttr = ls ? `letter-spacing="${ls}"` : "";

  let textSvg = "";
  if (isVert) {
    const colStep = fs * lh;
    const totalColsW = lines.length * colStep;
    const startX = x + w / 2 + totalColsW / 2 - colStep / 2;
    textSvg = lines.map((ln, ci) => {
      const chars = Array.from(ln);
      const cx = startX - ci * colStep;
      const charStep = fs * 1.12 + ls;
      const totalH = chars.length * charStep;
      const sy = it.valign === "top" ? (y + padY + fs * 0.85) : (it.valign === "bottom" ? (y + h - padY - totalH + fs * 0.85) : (y + h / 2 - totalH / 2 + fs * 0.85));
      return chars.map((ch, ri) => `<text x="${cx.toFixed(1)}" y="${(sy + ri * charStep).toFixed(1)}" text-anchor="middle" font-family="${ff}" font-size="${fs}" font-weight="${fw}" font-style="${fst}" text-decoration="${decs}" fill="${txtFill}" ${paintOrder}>${escAttr(ch)}</text>`).join("");
    }).join("");
  } else {
    const align = it.textAlign || (hasBox ? "middle" : "start");
    const tx = align === "start" ? (x + effPadX) : (align === "end" ? (x + w - effPadX) : (x + w / 2));
    const lineStep = fs * lh;
    const totalH = lines.length * lineStep;
    const baseY = it.valign === "top"
      ? (y + effPadY + fs * 0.86)
      : (it.valign === "bottom" ? (y + h - effPadY - totalH + fs * 0.86) : (y + h / 2 - totalH / 2 + fs * 0.86));
    const fmtInline = (s) => escAttr(s || " ")
      .replace(/_\{([^{}]{1,24})\}/g, '<tspan baseline-shift="sub" font-size="74%">$1</tspan>')
      .replace(/\^\{([^{}]{1,24})\}/g, '<tspan baseline-shift="super" font-size="74%">$1</tspan>');
    const tspans = lines.map((ln, i) => `<tspan x="${tx.toFixed(1)}" y="${(baseY + i * lineStep).toFixed(1)}">${fmtInline(ln)}</tspan>`).join("");
    textSvg = `<text xml:space="preserve" text-anchor="${align}" font-family="${ff}" font-size="${fs}" font-weight="${fw}" font-style="${fst}" text-decoration="${decs}" fill="${txtFill}" ${lsAttr} ${paintOrder}>${tspans}</text>`;
  }

  let reflectSvg = "";
  if (it.effect === "reflect") {
    reflectSvg = `<g transform="translate(0,${(2 * (y + h) + 2).toFixed(1)}) scale(1,-0.45)" opacity="0.22" pointer-events="none">${textSvg}</g>`;
  }
  return `${boxSvg}${textSvg}${reflectSvg}`;
}

export function buildCustomTextboxItem(bx, by, bw, bh) {
  const sch = Boolean(APP.scholarlyMode);
  return {
    id: `add_txt_${Date.now().toString(36)}`,
    isAdded: true, addType: "text", kind: "text", label: sch ? "无框书卷裸字" : "自定义文本框",
    x: bx, y: by, w: bw, h: bh,
    text: "双击输入文字", fontFamily: sch ? "STZhongsong, STSong, Noto Serif SC, Times New Roman, serif" : "Noto Sans SC, Microsoft YaHei, sans-serif",
    fontSize: sch ? 12.5 : 13, lineHeight: 1.36, letterSpacing: 0, bold: false, italic: false, underline: false, strike: false,
    vertical: false, textAlign: "middle", valign: "middle",
    colorHex: sch ? "#3a3636" : "#1c2026", whiteHalo: false, boxFill: sch ? "" : "#ffffff", boxStroke: sch ? "" : "#cbd2dc",
    borderWidth: sch ? 0 : 1.1, borderDash: "none", rx: sch ? 0 : 5, padX: sch ? 4 : 10, padY: sch ? 3 : 6, effect: "none", rotate: 0, zOffset: 20, locked: false,
  };
}

export function insertTextboxPreset(presetId) {
  const fig = getCurFig();
  const pr = TEXTBOX_PRESETS.find((p) => p.id === presetId) || TEXTBOX_PRESETS[0];
  if (!fig) return;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const c = pr.cfg;
  const bw = c.w || 176, bh = c.h || 42;
  const slot = findOpenCanvasSlot(bw, bh, fig);
  const item = {
    id: `add_txt_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "text", kind: "text", label: pr.name,
    x: slot.x, y: slot.y, w: bw, h: bh,
    text: c.text, fontSize: c.fontSize || 12.5, fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif",
    lineHeight: 1.36, letterSpacing: 0, textAlign: "middle", valign: "middle",
    vertical: Boolean(c.vertical), bold: Boolean(c.bold), italic: false, underline: false, strike: false,
    colorHex: c.colorHex || "#111827", boxFill: c.boxFill ?? "", boxFill2: "", boxFillMode: "solid", boxOpacity: 0.98,
    boxStroke: c.boxStroke ?? "", borderWidth: c.borderWidth ?? 1.1, borderDash: c.borderDash || "none",
    rx: c.rx ?? 6, padX: c.padX ?? 10, padY: c.padY ?? 7, effect: c.effect || "none",
  };
  pushHistory();
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  commitChange();
  showToast(`已插入“${pr.name}”，双击可直接改字`);
}

export function insertWordArtPreset(waId) {
  const fig = getCurFig();
  const wa = WORDART_PRESETS.find((w) => w.id === waId) || WORDART_PRESETS[0];
  if (!fig) return;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const bw = wa.boxFill ? 136 : 186;
  const bh = wa.boxFill ? 34 : 44;
  const slot = findOpenCanvasSlot(bw, bh, fig);
  const item = {
    id: `add_wa_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "text", kind: "text", isWordArt: true, wordArtId: wa.id, label: `标题 · ${wa.name}`,
    x: slot.x, y: slot.y, w: bw, h: bh,
    text: wa.sample, fontSize: wa.fs || 20, fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif",
    lineHeight: 1.25, letterSpacing: wa.boxFill ? 0.5 : 1, textAlign: "middle", valign: "middle",
    bold: wa.bold, italic: false, underline: false, strike: false,
    colorHex: wa.fill, wordArtFill2: wa.fill2 || "",
    textStrokeHex: wa.stroke || "", textStrokeWidth: wa.sw || 0,
    boxFill: wa.boxFill || "", boxStroke: wa.boxStroke || "", borderWidth: wa.boxStroke ? 1.1 : 0,
    rx: wa.rx ?? 6, padX: 10, padY: 6, effect: wa.effect || "none",
  };
  pushHistory();
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  commitChange();
  showToast(`已插入“${wa.name}”，双击可改字`);
}
