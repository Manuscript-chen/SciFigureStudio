/* Customizable Textbox (Horizontal/Vertical/Box/Spacing), 12 Pure-Vector WordArt Presets & SVG Effects Engine */

import { APP, commitChange, escAttr, getCurFig, getScene, hexRgba, pushHistory, showToast } from "/js/state.js";

export const EFFECT_PRESETS = [
  { id: "none", name: "无效果" },
  { id: "shadow_soft", name: "柔和阴影" },
  { id: "shadow_deep", name: "立体深影" },
  { id: "glow_soft", name: "柔和发光" },
  { id: "soft_edge", name: "柔化边缘" },
  { id: "reflect", name: "底部微倒影" },
  { id: "tilt3d", name: "立体微倾" },
];

export const TEXTBOX_PRESETS = [
  { id: "tb_horiz", name: "横排文本框", desc: "自由改底色、边框、圆角与间距", cfg: { text: "双击编辑横排文本", width: 170, height: 42, fontSize: 13, boxFill: "#ffffff", boxStroke: "#94a3b8", borderWidth: 1.2, rx: 4, padX: 10, padY: 8 } },
  { id: "tb_vert", name: "竖排文本框", desc: "适配左侧层级与纵栏标注", cfg: { text: "端侧感知与取证层", width: 34, height: 150, fontSize: 13, vertical: true, boxFill: "#f8fafc", boxStroke: "#cbd5e1", borderWidth: 1, rx: 6, padX: 6, padY: 10 } },
  { id: "tb_card", name: "圆角标注卡片", desc: "柔和底色 + 阴影卡片", cfg: { text: "核心创新模块\n支持多行排版与自定义边距", width: 210, height: 64, fontSize: 12.5, boxFill: "#eef4ff", boxStroke: "#2563eb", borderWidth: 1.4, rx: 10, padX: 12, padY: 10, effect: "shadow_soft" } },
  { id: "tb_dash", name: "虚线说明框", desc: "科研注释与边界说明", cfg: { text: "约束说明：数据本地留存不出户", width: 210, height: 42, fontSize: 12, boxFill: "#f8fafc", boxStroke: "#64748b", borderWidth: 1.2, borderDash: "5,3", rx: 6, padX: 10, padY: 8 } },
  { id: "tb_pill", name: "胶囊高亮标签", desc: "状态徽章与结论强调", cfg: { text: "核心结论 · 高精度", width: 148, height: 32, fontSize: 12, bold: true, colorHex: "#ffffff", boxFill: "#1e56c5", boxStroke: "#1e56c5", borderWidth: 1, rx: 16, padX: 12, padY: 6 } },
  { id: "tb_plain", name: "无框透明文字", desc: "纯文字标题与图注", cfg: { text: "双击输入图注文字", width: 150, height: 32, fontSize: 13, boxFill: "", boxStroke: "", borderWidth: 0, rx: 0, padX: 4, padY: 4 } },
];

export const WORDART_PRESETS = [
  { id: "wa_cobalt", name: "学术深蓝", sample: "科研标题", fill: "#1e40af", fill2: "#3b82f6", stroke: "#ffffff", sw: 2.2, effect: "shadow_soft", bold: true },
  { id: "wa_emerald", name: "翡翠流光", sample: "智能协同", fill: "#047857", fill2: "#14b8a6", stroke: "#ffffff", sw: 2.0, effect: "shadow_soft", bold: true },
  { id: "wa_sunset", name: "赤霞渐变", sample: "核心突破", fill: "#c2410c", fill2: "#f59e0b", stroke: "#ffffff", sw: 2.0, effect: "shadow_soft", bold: true },
  { id: "wa_royal", name: "星云靛紫", sample: "神经符号", fill: "#4338ca", fill2: "#8b5cf6", stroke: "#ffffff", sw: 2.0, effect: "glow_soft", bold: true },
  { id: "wa_gold", name: "典雅鎏金", sample: "成果总结", fill: "#92400e", fill2: "#eab308", stroke: "#fef3c7", sw: 1.8, effect: "shadow_deep", bold: true },
  { id: "wa_ink", name: "立体墨影", sample: "总体架构", fill: "#0f172a", fill2: "#334155", stroke: "", sw: 0, effect: "shadow_deep", bold: true },
  { id: "wa_hollow", name: "极简空心", sample: "架构蓝图", fill: "#ffffff", fill2: "", stroke: "#1e56c5", sw: 1.8, effect: "none", bold: true },
  { id: "wa_seal", name: "朱红印刻", sample: "重点标注", fill: "#b91c1c", fill2: "#ef4444", stroke: "#fee2e2", sw: 1.6, effect: "shadow_soft", bold: true },
  { id: "wa_cyan", name: "冰青微光", sample: "多模态融合", fill: "#0369a1", fill2: "#06b6d4", stroke: "#e0f2fe", sw: 1.8, effect: "glow_soft", bold: true },
  { id: "wa_slate", name: "期刊银灰", sample: "方法流程", fill: "#334155", fill2: "#94a3b8", stroke: "#f8fafc", sw: 1.6, effect: "shadow_soft", bold: true },
  { id: "wa_neon", name: "高反差双边", sample: "关键指标", fill: "#ffffff", fill2: "", stroke: "#0f172a", sw: 2.8, effect: "shadow_soft", bold: true },
  { id: "wa_forest", name: "青松立体", sample: "绿色低碳", fill: "#166534", fill2: "#4ade80", stroke: "#f0fdf4", sw: 1.6, effect: "reflect", bold: true },
];

export function renderWordArtSwatchSvg(w, scope = "m") {
  const gid = `wasw_${scope}_${w.id}`;
  const hasGrad = Boolean(w.fill2);
  const fillVal = hasGrad ? `url(#${gid})` : w.fill;
  const defs = hasGrad
    ? `<defs><linearGradient id="${gid}" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="${w.fill}"/><stop offset="100%" stop-color="${w.fill2}"/></linearGradient></defs>`
    : "";
  const strokeAttr = w.stroke && w.sw > 0
    ? `stroke="${w.stroke}" stroke-width="${Math.min(w.sw, 2.4)}" stroke-linejoin="round" paint-order="stroke fill"`
    : "";
  return `<svg class="wa-svg" viewBox="0 0 108 26" width="102" height="24" aria-hidden="true">${defs}<text x="54" y="19" text-anchor="middle" font-family="SimHei, Noto Sans SC, sans-serif" font-size="16" font-weight="700" fill="${fillVal}" ${strokeAttr}>${escAttr(w.sample)}</text></svg>`;
}

export function ensureEffectFilter(svgRoot, effectId, accentHex = "#1e56c5") {
  if (!svgRoot || !effectId || effectId === "none" || effectId === "tilt3d" || effectId === "reflect") return "";
  const ns = "http://www.w3.org/2000/svg";
  let defs = svgRoot.querySelector("defs");
  if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
  const cleanCol = (accentHex || "#1e56c5").replace(/[^0-9a-fA-F]/g, "").slice(0, 6) || "1e56c5";
  const fid = `eff_${effectId}_${effectId === "glow_soft" ? cleanCol : "std"}`;
  if (!defs.querySelector(`#${fid}`)) {
    const f = document.createElementNS(ns, "filter");
    f.setAttribute("id", fid);
    f.setAttribute("x", "-24%"); f.setAttribute("y", "-24%");
    f.setAttribute("width", "148%"); f.setAttribute("height", "148%");
    if (effectId === "shadow_soft") {
      f.innerHTML = `<feDropShadow dx="0" dy="3" stdDeviation="3.2" flood-color="#0f172a" flood-opacity="0.18"/>`;
    } else if (effectId === "shadow_deep") {
      f.innerHTML = `<feDropShadow dx="2" dy="5" stdDeviation="4.5" flood-color="#0f172a" flood-opacity="0.30"/>`;
    } else if (effectId === "glow_soft") {
      f.innerHTML = `<feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="#${cleanCol}" flood-opacity="0.48"/>`;
    } else if (effectId === "soft_edge") {
      f.innerHTML = `<feGaussianBlur stdDeviation="1.6"/>`;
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
    g.setAttribute("transform", `${prev} translate(${cx.toFixed(1)},${cy.toFixed(1)}) skewX(-8) scale(1,0.96) translate(${(-cx).toFixed(1)},${(-cy).toFixed(1)})`.trim());
  }
}

export function renderEnhancedTextMarkup(it, svgRoot) {
  const x = Number(it.x) || 0, y = Number(it.y) || 0;
  const fs = Number(it.fontSize) || 13;
  const lh = Number(it.lineHeight) || 1.38;
  const ls = Number(it.letterSpacing) || 0;
  const padX = Number(it.padX ?? 10), padY = Number(it.padY ?? 7);
  const rawText = String(it.text || "双击编辑文字");
  const lines = rawText.split(/\r?\n/);
  const isVert = Boolean(it.vertical);

  // Measure automatic or explicit box width/height
  const maxChars = Math.max(1, ...lines.map((l) => Array.from(l).reduce((a, ch) => a + (ch.charCodeAt(0) > 127 ? 1 : 0.56), 0)));
  const estW = isVert ? Math.max(30, lines.length * fs * lh + padX * 2) : Math.max(44, maxChars * (fs + ls) + padX * 2);
  const estH = isVert ? Math.max(50, Math.max(...lines.map((l) => Array.from(l).length)) * (fs * 1.12 + ls) + padY * 2) : Math.max(26, lines.length * fs * lh + padY * 2);
  const w = Math.max(24, Number(it.w ?? it.width) || estW);
  const h = Math.max(22, Number(it.h ?? it.height) || estH);

  // Optional custom box fill (solid or dual gradient) & stroke
  let boxSvg = "";
  const hasBox = Boolean(it.boxFill || it.boxStroke || it.boxFillMode === "gradient");
  if (hasBox) {
    let bFill = it.boxFill ? hexRgba(it.boxFill, it.boxOpacity ?? 0.96) : "none";
    if (it.boxFillMode === "gradient" && svgRoot && it.boxFill) {
      const ns = "http://www.w3.org/2000/svg";
      let defs = svgRoot.querySelector("defs");
      if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
      const gid = `tbg_${it.id}`;
      defs.querySelector(`#${gid}`)?.remove();
      const lg = document.createElementNS(ns, "linearGradient");
      lg.setAttribute("id", gid);
      lg.setAttribute("x1", "0%"); lg.setAttribute("y1", "0%"); lg.setAttribute("x2", "100%"); lg.setAttribute("y2", "100%");
      lg.innerHTML = `<stop offset="0%" stop-color="${it.boxFill}" stop-opacity="${it.boxOpacity ?? 0.96}"/><stop offset="100%" stop-color="${it.boxFill2 || "#ffffff"}" stop-opacity="${it.boxOpacity ?? 0.96}"/>`;
      defs.appendChild(lg);
      bFill = `url(#${gid})`;
    }
    const bStroke = it.boxStroke || "none";
    const bSw = Number(it.borderWidth ?? 1.2);
    const bDash = it.borderDash && it.borderDash !== "none" ? `stroke-dasharray="${it.borderDash}"` : "";
    const brx = Number(it.rx ?? 5);
    boxSvg = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${brx}" fill="${bFill}" stroke="${bStroke}" stroke-width="${bSw}" ${bDash}/>`;
  } else {
    // Transparent hit area so users can drag/resize plain text smoothly
    boxSvg = `<rect data-hit-pad="1" x="${(x - 3).toFixed(1)}" y="${(y - 3).toFixed(1)}" width="${(w + 6).toFixed(1)}" height="${(h + 6).toFixed(1)}" fill="transparent"/>`;
  }

  // WordArt gradient text fill
  let txtFill = it.colorHex || "#0f172a";
  if (it.wordArtFill2 && svgRoot) {
    const ns = "http://www.w3.org/2000/svg";
    let defs = svgRoot.querySelector("defs");
    if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
    const wgid = `wag_${it.id}`;
    defs.querySelector(`#${wgid}`)?.remove();
    const lg = document.createElementNS(ns, "linearGradient");
    lg.setAttribute("id", wgid);
    lg.setAttribute("x1", "0%"); lg.setAttribute("y1", "0%"); lg.setAttribute("x2", "100%"); lg.setAttribute("y2", "100%");
    lg.innerHTML = `<stop offset="0%" stop-color="${txtFill}"/><stop offset="100%" stop-color="${it.wordArtFill2}"/>`;
    defs.appendChild(lg);
    txtFill = `url(#${wgid})`;
  }

  const ff = escAttr(it.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif");
  const fw = it.bold ? "700" : "500";
  const fst = it.italic ? "italic" : "normal";
  const decs = [it.underline ? "underline" : "", it.strike ? "line-through" : ""].filter(Boolean).join(" ") || "none";
  const strokeCol = it.whiteHalo ? "#ffffff" : (it.textStrokeHex || "none");
  const strokeW = it.whiteHalo ? 3.2 : (it.textStrokeHex ? (Number(it.textStrokeWidth) || 1.6) : 0);
  const paintOrder = strokeW > 0 ? `stroke="${strokeCol}" stroke-width="${strokeW}" stroke-linejoin="round" paint-order="stroke fill"` : "";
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
    const tx = align === "start" ? (x + padX) : (align === "end" ? (x + w - padX) : (x + w / 2));
    const lineStep = fs * lh;
    const totalH = lines.length * lineStep;
    const baseY = it.valign === "top"
      ? (y + padY + fs * 0.86)
      : (it.valign === "bottom" ? (y + h - padY - totalH + fs * 0.86) : (y + h / 2 - totalH / 2 + fs * 0.86));
    const tspans = lines.map((ln, i) => `<tspan x="${tx.toFixed(1)}" y="${(baseY + i * lineStep).toFixed(1)}">${escAttr(ln || " ")}</tspan>`).join("");
    textSvg = `<text text-anchor="${align}" font-family="${ff}" font-size="${fs}" font-weight="${fw}" font-style="${fst}" text-decoration="${decs}" fill="${txtFill}" ${lsAttr} ${paintOrder}>${tspans}</text>`;
  }

  // Optional subtle reflection below WordArt/textbox
  let reflectSvg = "";
  if (it.effect === "reflect") {
    reflectSvg = `<g transform="translate(0,${(2 * (y + h) + 2).toFixed(1)}) scale(1,-0.45)" opacity="0.24" pointer-events="none">${textSvg}</g>`;
  }

  return `${boxSvg}${textSvg}${reflectSvg}`;
}

export function insertTextboxPreset(presetId) {
  const fig = getCurFig();
  const pr = TEXTBOX_PRESETS.find((p) => p.id === presetId) || TEXTBOX_PRESETS[0];
  if (!fig) return;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const c = pr.cfg;
  const item = {
    id: `add_txt_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "text", kind: "text", label: pr.name,
    x: Math.round(vw / 2 - (c.width || 160) / 2), y: Math.round(vh / 2 - (c.height || 40) / 2),
    w: c.width || 170, h: c.height || 42,
    text: c.text, fontSize: c.fontSize || 13, fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif",
    lineHeight: 1.38, letterSpacing: 0, textAlign: "middle", valign: "middle",
    vertical: Boolean(c.vertical), bold: Boolean(c.bold), italic: false, underline: false, strike: false,
    colorHex: c.colorHex || "#0f172a", boxFill: c.boxFill ?? "", boxFill2: "", boxFillMode: "solid", boxOpacity: 0.96,
    boxStroke: c.boxStroke ?? "", borderWidth: c.borderWidth ?? 1.2, borderDash: c.borderDash || "none",
    rx: c.rx ?? 5, padX: c.padX ?? 10, padY: c.padY ?? 7, effect: c.effect || "none",
  };
  pushHistory();
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  commitChange();
  showToast(`已插入“${pr.name}”，双击可直接改字，右侧可自定义全部样式`);
}

export function insertWordArtPreset(waId) {
  const fig = getCurFig();
  const wa = WORDART_PRESETS.find((w) => w.id === waId) || WORDART_PRESETS[0];
  if (!fig) return;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const item = {
    id: `add_wa_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "text", kind: "text", isWordArt: true, wordArtId: wa.id, label: `艺术字 · ${wa.name}`,
    x: Math.round(vw / 2 - 110), y: Math.round(vh / 2 - 26), w: 220, h: 52,
    text: wa.sample, fontSize: 26, fontFamily: "SimHei, Noto Sans SC, sans-serif",
    lineHeight: 1.2, letterSpacing: 2, textAlign: "middle", valign: "middle",
    bold: wa.bold, italic: false, underline: false, strike: false,
    colorHex: wa.fill, wordArtFill2: wa.fill2 || "",
    textStrokeHex: wa.stroke || "", textStrokeWidth: wa.sw || 0,
    boxFill: "", boxStroke: "", borderWidth: 0, rx: 0, padX: 8, padY: 6, effect: wa.effect || "shadow_soft",
  };
  pushHistory();
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  commitChange();
  showToast(`已插入艺术字“${wa.name}”，双击可改字`);
}
