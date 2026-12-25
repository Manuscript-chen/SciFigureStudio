/* Offline Pure-Vector Math Equation Editor Modal (Item 9):
 * - Empty input on new formula; presets in a separate strip
 * - Smart «placeholder» auto-selection on structure insert + Tab / Shift+Tab slot jumping
 * - Zero-flicker live preview (keeps previous SVG visible while updating)
 * - Direct numeric font size (8-72 pt), optional white background (default OFF)
 * - Inline vs Display mode, equation numbering (auto/manual), and adjacent-text baseline alignment
 * - One-screen default overview of common structures & symbols + clear category tabs
 */

import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { openColorStudio } from "/js/color-studio.js";
import {
  APP, apiPost, bindImeGuard, commitChange, escAttr, findItem, getCurFig,
  getScene, humanError, isImeEvent, isLatestSeq, nextSeq, pushHistory, showToast,
} from "/js/state.js";

const MATH_GROUPS = [
  {
    id: "common",
    name: "常用全览",
    items: [
      { label: "a/b", tip: "分式", code: "\\frac{«a»}{«b»}" },
      { label: "√x", tip: "平方根", code: "\\sqrt{«x»}" },
      { label: "xⁿ", tip: "上标", code: "«x»^{«n»}" },
      { label: "xᵢ", tip: "下标", code: "«x»_{«i»}" },
      { label: "∑", tip: "连加求和", code: "\\sum_{«i=1»}^{«N»} «x_i»" },
      { label: "∫ₐᵇ", tip: "定积分", code: "\\int_{«a»}^{«b»} «f(x)»\\,\\mathrm{d}x" },
      { label: "lim", tip: "极限", code: "\\lim_{«x» \\to «\\infty»} «f(x)»" },
      { label: "∂/∂x", tip: "偏导", code: "\\frac{\\partial «y»}{\\partial «x»}" },
      { label: "( )", tip: "括号", code: "\\left( «x» \\right)" },
      { label: "‖x‖", tip: "范数", code: "\\left\\| «x» \\right\\|_{«2»}" },
      { label: "2×2", tip: "矩阵", code: "\\begin{pmatrix} «a» & «b» \\\\ «c» & «d» \\end{pmatrix}" },
      { label: "{分段", tip: "分段函数", code: "\\begin{cases} «x», & «x \\geq 0» \\\\ «0», & «x < 0» \\end{cases}" },
      { label: "α", code: "\\alpha " }, { label: "β", code: "\\beta " }, { label: "γ", code: "\\gamma " },
      { label: "θ", code: "\\theta " }, { label: "λ", code: "\\lambda " }, { label: "μ", code: "\\mu " },
      { label: "σ", code: "\\sigma " }, { label: "Δ", code: "\\Delta " }, { label: "Σ", code: "\\Sigma " },
      { label: "≤", code: "\\leq " }, { label: "≥", code: "\\geq " }, { label: "≠", code: "\\neq " },
      { label: "≈", code: "\\approx " }, { label: "±", code: "\\pm " }, { label: "×", code: "\\times " },
      { label: "·", code: "\\cdot " }, { label: "→", code: "\\to " }, { label: "∞", code: "\\infty " },
    ],
  },
  {
    id: "frac",
    name: "分式根式",
    items: [
      { label: "a / b", tip: "标准分式", code: "\\frac{«a»}{«b»}" },
      { label: "a/b", tip: "行内斜分式", code: "{«a»}/{«b»}" },
      { label: "√x", tip: "平方根", code: "\\sqrt{«x»}" },
      { label: "ⁿ√x", tip: "n 次方根", code: "\\sqrt[«n»]{«x»}" },
      { label: "C(n,k)", tip: "二项式系数", code: "\\binom{«n»}{«k»}" },
      { label: "∂y/∂x", tip: "一阶偏导", code: "\\frac{\\partial «y»}{\\partial «x»}" },
      { label: "∂²f/∂x²", tip: "二阶偏导", code: "\\frac{\\partial^2 «f»}{\\partial «x»^2}" },
      { label: "dy/dx", tip: "一阶导数", code: "\\frac{\\mathrm{d}«y»}{\\mathrm{d}«x»}" },
    ],
  },
  {
    id: "script",
    name: "上下标",
    items: [
      { label: "xⁿ", tip: "上标", code: "«x»^{«n»}" },
      { label: "xᵢ", tip: "下标", code: "«x»_{«i»}" },
      { label: "xᵢ⁽ᵏ⁾", tip: "同时上下标", code: "«x»_{«i»}^{(«k»)}" },
      { label: "e⁻ˣ", tip: "自然指数", code: "e^{-«\\lambda x»}" },
      { label: "log₂x", tip: "对数", code: "\\log_{«2»}(«x»)" },
      { label: "xᵀ", tip: "矩阵转置", code: "«X»^{\\top}" },
      { label: "A⁻¹", tip: "逆矩阵", code: "«A»^{-1}" },
      { label: "ℝⁿ", tip: "实数空间", code: "\\mathbb{R}^{«n» \\times «d»}" },
    ],
  },
  {
    id: "int",
    name: "积分极限",
    items: [
      { label: "∫ₐᵇ", tip: "定积分", code: "\\int_{«a»}^{«b»} «f(x)»\\,\\mathrm{d}x" },
      { label: "∫", tip: "不定积分", code: "\\int «f(x)»\\,\\mathrm{d}x" },
      { label: "∬", tip: "二重积分", code: "\\iint_{«D»} «f(x,y)»\\,\\mathrm{d}x\\,\\mathrm{d}y" },
      { label: "∭", tip: "三重积分", code: "\\iiint_{«\\Omega»} «f»\\,\\mathrm{d}V" },
      { label: "∮", tip: "曲线积分", code: "\\oint_{«C»} «\\vec{F}» \\cdot \\mathrm{d}\\vec{r}" },
      { label: "lim", tip: "极限", code: "\\lim_{«x» \\to «\\infty»} «f(x)»" },
      { label: "∇θ", tip: "梯度算子", code: "\\nabla_{«\\theta»} «\\mathcal{L}»" },
      { label: "Δ", tip: "增量", code: "\\Delta «x»" },
    ],
  },
  {
    id: "large",
    name: "大型算符",
    items: [
      { label: "∑ᵢ₌₁ᴺ", tip: "连加求和", code: "\\sum_{«i=1»}^{«N»} «x_i»" },
      { label: "∏ᵢ₌₁ⁿ", tip: "连乘积", code: "\\prod_{«i=1»}^{«n»} «a_i»" },
      { label: "⋃", tip: "集合并", code: "\\bigcup_{«i=1»}^{«n»} «A_i»" },
      { label: "⋂", tip: "集合交", code: "\\bigcap_{«i=1»}^{«n»} «A_i»" },
      { label: "arg max", tip: "最大值点", code: "\\arg\\max_{«\\theta»} «f(\\theta)»" },
      { label: "arg min", tip: "最小值点", code: "\\arg\\min_{«\\theta»} «f(\\theta)»" },
      { label: "𝔼[X]", tip: "数学期望", code: "\\mathbb{E}_{«x \\sim p»}[«f(x)»]" },
      { label: "P(A|B)", tip: "条件概率", code: "P(«A» \\mid «B»)" },
    ],
  },
  {
    id: "bracket",
    name: "括号定界",
    items: [
      { label: "( )", tip: "自适应圆括号", code: "\\left( «x» \\right)" },
      { label: "[ ]", tip: "自适应方括号", code: "\\left[ «x» \\right]" },
      { label: "{ }", tip: "自适应花括号", code: "\\left\\{ «x» \\right\\}" },
      { label: "|x|", tip: "绝对值", code: "\\left| «x» \\right|" },
      { label: "‖x‖₂", tip: "L2 范数", code: "\\left\\| «x» \\right\\|_2^2" },
      { label: "⟨x,y⟩", tip: "内积", code: "\\langle «x», «y» \\rangle" },
      { label: "⌊x⌋", tip: "向下取整", code: "\\lfloor «x» \\rfloor" },
      { label: "⌈x⌉", tip: "向上取整", code: "\\lceil «x» \\rceil" },
    ],
  },
  {
    id: "matrix",
    name: "矩阵方程",
    items: [
      { label: "(2×2)", tip: "2×2 圆括号矩阵", code: "A = \\begin{pmatrix} «a_{11}» & «a_{12}» \\\\ «a_{21}» & «a_{22}» \\end{pmatrix}" },
      { label: "[3×3]", tip: "3×3 方括号矩阵", code: "\\mathbf{H} = \\begin{bmatrix} «1» & «0» & «0» \\\\ «0» & «\\cos\\theta» & «-\\sin\\theta» \\\\ «0» & «\\sin\\theta» & «\\cos\\theta» \\end{bmatrix}" },
      { label: "|det|", tip: "2×2 行列式", code: "\\det(A) = \\begin{vmatrix} «a» & «b» \\\\ «c» & «d» \\end{vmatrix}" },
      { label: "{分段", tip: "分段函数", code: "f(x) = \\begin{cases} «x», & «x \\geq 0» \\\\ «0», & «x < 0» \\end{cases}" },
      { label: "{方程组", tip: "联立方程组", code: "\\begin{cases} «a_1 x + b_1 y = c_1» \\\\ «a_2 x + b_2 y = c_2» \\end{cases}" },
      { label: "双行式", tip: "多行公式", code: "«h_t = \\sigma(W_x x_t + b)» \\\\ «\\hat{y}_t = \\mathrm{softmax}(W_o h_t)»" },
    ],
  },
  {
    id: "accent",
    name: "修饰导数",
    items: [
      { label: "x̄", tip: "平均值", code: "\\bar{«x»}" },
      { label: "x̂", tip: "估计值", code: "\\hat{«y»}" },
      { label: "x̃", tip: "波浪号", code: "\\tilde{«x»}" },
      { label: "v⃗", tip: "向量箭头", code: "\\vec{«v»}" },
      { label: "ẋ", tip: "一阶时间导", code: "\\dot{«x»}" },
      { label: "ẍ", tip: "二阶时间导", code: "\\ddot{«x»}" },
      { label: "AB̄", tip: "长上划线", code: "\\overline{«AB»}" },
      { label: "x粗", tip: "粗体向量", code: "\\mathbf{«x»}" },
    ],
  },
  {
    id: "greek",
    name: "希腊字母",
    items: [
      { label: "α", code: "\\alpha " }, { label: "β", code: "\\beta " }, { label: "γ", code: "\\gamma " },
      { label: "δ", code: "\\delta " }, { label: "ε", code: "\\varepsilon " }, { label: "ζ", code: "\\zeta " },
      { label: "η", code: "\\eta " }, { label: "θ", code: "\\theta " }, { label: "λ", code: "\\lambda " },
      { label: "μ", code: "\\mu " }, { label: "ν", code: "\\nu " }, { label: "ξ", code: "\\xi " },
      { label: "π", code: "\\pi " }, { label: "ρ", code: "\\rho " }, { label: "σ", code: "\\sigma " },
      { label: "τ", code: "\\tau " }, { label: "φ", code: "\\phi " }, { label: "ω", code: "\\omega " },
      { label: "Γ", code: "\\Gamma " }, { label: "Δ", code: "\\Delta " }, { label: "Θ", code: "\\Theta " },
      { label: "Λ", code: "\\Lambda " }, { label: "Σ", code: "\\Sigma " }, { label: "Ω", code: "\\Omega " },
    ],
  },
  {
    id: "rel",
    name: "关系箭头",
    items: [
      { label: "≤", code: "\\leq " }, { label: "≥", code: "\\geq " }, { label: "≠", code: "\\neq " },
      { label: "≈", code: "\\approx " }, { label: "≡", code: "\\equiv " }, { label: "∝", code: "\\propto " },
      { label: "±", code: "\\pm " }, { label: "×", code: "\\times " }, { label: "·", code: "\\cdot " },
      { label: "⊗", code: "\\otimes " }, { label: "⊕", code: "\\oplus " }, { label: "∞", code: "\\infty " },
      { label: "∈", code: "\\in " }, { label: "∉", code: "\\notin " }, { label: "⊂", code: "\\subset " },
      { label: "⊆", code: "\\subseteq " }, { label: "∀", code: "\\forall " }, { label: "∃", code: "\\exists " },
      { label: "→", code: "\\to " }, { label: "⇒", code: "\\Rightarrow " }, { label: "↔", code: "\\leftrightarrow " },
      { label: "⇔", code: "\\Leftrightarrow " }, { label: "⊥", code: "\\perp " }, { label: "∥", code: "\\parallel " },
    ],
  },
];

const MATH_PRESETS = [
  { name: "损失函数", latex: "\\mathcal{L} = \\alpha L_{\\mathrm{rec}} + \\beta \\sum_{i=1}^{N} \\left\\|x_i - \\hat{x}_i\\right\\|_2^2" },
  { name: "注意力", latex: "\\mathrm{Attn}(Q,K,V) = \\mathrm{softmax}\\left(\\frac{QK^{\\top}}{\\sqrt{d_k}}\\right)V" },
  { name: "旋转矩阵", latex: "\\mathbf{R}(\\theta) = \\begin{pmatrix} \\cos\\theta & -\\sin\\theta \\\\ \\sin\\theta & \\cos\\theta \\end{pmatrix}" },
  { name: "分段函数", latex: "\\mathrm{ReLU}(x) = \\begin{cases} x, & x \\geq 0 \\\\ 0, & x < 0 \\end{cases}" },
  { name: "高斯分布", latex: "p(x) = \\frac{1}{\\sqrt{2\\pi\\sigma^2}} \\exp\\left(-\\frac{(x-\\mu)^2}{2\\sigma^2}\\right)" },
  { name: "贝叶斯", latex: "P(\\theta \\mid D) = \\frac{P(D \\mid \\theta) P(\\theta)}{\\int P(D \\mid \\theta') P(\\theta')\\,\\mathrm{d}\\theta'}" },
  { name: "傅里叶", latex: "X(\\omega) = \\int_{-\\infty}^{\\infty} x(t) e^{-j\\omega t}\\,\\mathrm{d}t" },
  { name: "多行递推", latex: "h_t = \\sigma(W_x x_t + W_h h_{t-1} + b) \\\\ \\hat{y}_t = \\mathrm{softmax}(W_o h_t)" },
];

let _editingMathItem = null;
let _lastRendered = null;
let _previewTimer = null;
let _returnFocusEl = null;
let _activeGroup = "common";
let _curColor = "#0F172A";
let _displayMode = "display"; // "display" | "inline"
let _whiteBg = false;
let _alignBaseline = false;
let _anchorTextId = "";
let _slots = []; // [{ start, end }] relative to textarea value
let _lastValLen = 0;

export function isMathModalOpen() {
  return Boolean(document.getElementById("mathModal")?.classList.contains("open"));
}

function _insertTemplateWithPlaceholders(el, rawCode) {
  const start = el.selectionStart ?? el.value.length;
  const end = el.selectionEnd ?? el.value.length;
  const selected = el.value.slice(start, end);
  let clean = "";
  const newSlots = [];
  const re = /«([^»]+)»/g;
  let lastIdx = 0;
  let m;
  let firstReplaced = false;
  while ((m = re.exec(rawCode)) !== null) {
    clean += rawCode.slice(lastIdx, m.index);
    const slotStart = start + clean.length;
    const content = (!firstReplaced && selected) ? selected : m[1];
    firstReplaced = true;
    clean += content;
    newSlots.push({ start: slotStart, end: start + clean.length });
    lastIdx = re.lastIndex;
  }
  clean += rawCode.slice(lastIdx);

  const val = el.value;
  el.value = val.slice(0, start) + clean + val.slice(end);
  _lastValLen = el.value.length;
  _slots = newSlots;

  if (newSlots.length) {
    el.focus();
    el.setSelectionRange(newSlots[0].start, newSlots[0].end);
  } else {
    const nextPos = start + clean.length;
    el.focus();
    el.setSelectionRange(nextPos, nextPos);
  }
  schedulePreview();
}

function _jumpPlaceholder(el, dir = 1) {
  const pos = dir > 0 ? (el.selectionEnd ?? 0) : (el.selectionStart ?? 0);
  // 1. Prefer tracked slots from recently inserted structure
  if (_slots.length) {
    const candidates = dir > 0
      ? _slots.filter((s) => s.start >= pos && s.end <= el.value.length)
      : _slots.filter((s) => s.end <= pos && s.start >= 0).reverse();
    const target = candidates[0] || (dir > 0 ? _slots[0] : _slots[_slots.length - 1]);
    if (target && target.start <= el.value.length && target.end <= el.value.length) {
      el.setSelectionRange(target.start, target.end);
      return true;
    }
  }
  // 2. Fallback: find next {arg} slot in LaTeX so Tab always works fluidly
  const v = el.value;
  const braces = [];
  for (let i = 0; i < v.length; i++) {
    if (v[i] === "{") {
      let depth = 1, j = i + 1;
      while (j < v.length && depth > 0) {
        if (v[j] === "{") depth++;
        else if (v[j] === "}") depth--;
        j++;
      }
      if (depth === 0 && j - 1 > i + 1) braces.push({ start: i + 1, end: j - 1 });
    }
  }
  if (!braces.length) return false;
  const hit = dir > 0
    ? (braces.find((b) => b.start > pos) || braces[0])
    : ([...braces].reverse().find((b) => b.end < pos) || braces[braces.length - 1]);
  el.setSelectionRange(hit.start, hit.end);
  return true;
}

function _shiftTrackedSlots(el) {
  const delta = el.value.length - _lastValLen;
  const caret = el.selectionStart ?? el.value.length;
  if (delta !== 0 && _slots.length) {
    const editAt = caret - Math.max(0, delta);
    _slots = _slots.map((s) => {
      if (s.start >= editAt) return { start: Math.max(0, s.start + delta), end: Math.max(0, s.end + delta) };
      if (s.end >= editAt) return { start: s.start, end: Math.max(s.start, s.end + delta) };
      return s;
    });
  }
  _lastValLen = el.value.length;
}

function renderStructureBar() {
  const tabs = document.getElementById("mathStructTabs");
  const grid = document.getElementById("mathSymBar");
  const inp = document.getElementById("mathInput");
  if (!tabs || !grid || !inp) return;

  tabs.innerHTML = MATH_GROUPS.map((g) => `<button type="button" class="math-tab ${g.id === _activeGroup ? "active" : ""}" data-mgrp="${g.id}">${g.name}</button>`).join("");
  tabs.querySelectorAll("[data-mgrp]").forEach((btn) => {
    btn.onclick = () => { _activeGroup = btn.dataset.mgrp; renderStructureBar(); };
  });

  const cur = MATH_GROUPS.find((g) => g.id === _activeGroup) || MATH_GROUPS[0];
  grid.innerHTML = cur.items.map((s) => `<button type="button" class="sym-chip" data-code="${escAttr(s.code)}" aria-label="${escAttr(s.tip || s.label)}">${escAttr(s.label)}</button>`).join("");
  grid.querySelectorAll("[data-code]").forEach((btn) => {
    btn.onclick = () => _insertTemplateWithPlaceholders(inp, btn.dataset.code);
  });
}

function updateMathColorBtn() {
  const dot = document.getElementById("mathColorInner");
  const lbl = document.getElementById("mathColorHex");
  if (dot) dot.style.background = _curColor;
  if (lbl) lbl.textContent = _curColor;
}

function _currentFontSize() {
  const raw = Number(document.getElementById("mathFontSize")?.value || 16);
  const clamped = Math.max(8, Math.min(72, Math.round(raw || 16)));
  return _displayMode === "inline" ? Math.max(8, Math.round(clamped * 0.88)) : clamped;
}

function _syncOptionControls() {
  document.querySelectorAll("#mathModeSeg [data-mmode]").forEach((b) => {
    b.classList.toggle("active", b.dataset.mmode === _displayMode);
  });
  const bgBtn = document.getElementById("btnMathWhiteBg");
  if (bgBtn) { bgBtn.classList.toggle("active", _whiteBg); bgBtn.setAttribute("aria-pressed", String(_whiteBg)); }
  const blBtn = document.getElementById("btnMathAlignBase");
  if (blBtn) { blBtn.classList.toggle("active", _alignBaseline); blBtn.setAttribute("aria-pressed", String(_alignBaseline)); }
}

async function runPreview() {
  const inp = document.getElementById("mathInput");
  const box = document.getElementById("mathPreviewBox");
  const confirmBtn = document.getElementById("btnMathConfirm");
  if (!inp || !box) return;

  const latex = inp.value.trim();
  if (!latex) {
    _lastRendered = null;
    box.classList.remove("is-updating");
    box.innerHTML = `<span class="math-empty">点击上方结构插入（支持 Tab 切换占位符），或从下方选择预设</span>`;
    if (confirmBtn) confirmBtn.disabled = true;
    return;
  }

  const seq = nextSeq("mathPreview");
  // Keep previous preview visible (zero flicker!) with subtle loading state
  if (box.querySelector("svg")) {
    box.classList.add("is-updating");
  } else {
    box.innerHTML = `<span class="math-empty">正在渲染纯矢量公式...</span>`;
  }
  const eqNum = (document.getElementById("mathEqNumInp")?.value || "").trim();
  const res = await apiPost("/api/math/render", {
    latex,
    color: _curColor,
    fontSize: _currentFontSize(),
  });
  if (!isLatestSeq("mathPreview", seq)) return;
  box.classList.remove("is-updating");
  if (!res.ok) {
    if (confirmBtn) confirmBtn.disabled = true;
    box.innerHTML = `<span class="math-err">${escAttr(humanError(res, "公式语法有误，请检查括号或命令"))}</span>`;
    return;
  }
  _lastRendered = res;
  if (confirmBtn) confirmBtn.disabled = false;
  const numBadge = eqNum ? `<span class="math-eq-tag">${escAttr(eqNum)}</span>` : "";
  const pw = Math.max(24, Math.round((Number(res.width) || 80) * 1.55));
  const ph = Math.max(20, Math.round((Number(res.height) || 32) * 1.55));
  const sizedSvg = String(res.svg || "").replace(/<svg\b([^>]*)>/i, (_, attrs) => {
    const clean = attrs.replace(/\s+(?:width|height)\s*=\s*["'][^"']*["']/gi, "");
    return `<svg${clean} width="${pw}" height="${ph}">`;
  });
  box.innerHTML = `<div class="math-prev-stage ${_whiteBg ? "has-bg" : ""}">${sizedSvg}${numBadge}</div>`;
}

function schedulePreview() {
  if (_previewTimer) clearTimeout(_previewTimer);
  _previewTimer = setTimeout(runPreview, 150);
}

function _nextAutoEqNumber() {
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  let maxN = 0;
  for (const it of (sc?.addedItems || [])) {
    if (it.addType !== "formula" || !it.eqNumber) continue;
    const m = String(it.eqNumber).match(/(\d+)/);
    if (m) maxN = Math.max(maxN, Number(m[1]));
  }
  return `(${maxN + 1})`;
}

function _findAdjacentTextBox(fig, fallbackBox) {
  if (_anchorTextId && APP.bboxMap[_anchorTextId]) return APP.bboxMap[_anchorTextId];
  let best = null, bestD = 180;
  for (const [id, b] of Object.entries(APP.bboxMap || {})) {
    const it = findItem(id, fig);
    if (!it || it.kind !== "text") continue;
    const d = Math.hypot((b.x + b.width / 2) - (fallbackBox.x + fallbackBox.w / 2), (b.y + b.height / 2) - (fallbackBox.y + fallbackBox.h / 2));
    if (d < bestD) { bestD = d; best = b; }
  }
  return best;
}

export function openMathModal(existingItem = null) {
  _editingMathItem = existingItem;
  _returnFocusEl = document.activeElement;
  _slots = [];
  const fig = getCurFig();
  const selItem = !existingItem && APP.selectedIds.length === 1 ? findItem(APP.selectedIds[0], fig) : null;
  _anchorTextId = selItem?.kind === "text" ? selItem.id : "";

  const modal = document.getElementById("mathModal");
  const inp = document.getElementById("mathInput");
  const fsInp = document.getElementById("mathFontSize");
  const eqInp = document.getElementById("mathEqNumInp");
  const titleEl = document.getElementById("mathModalTitle");
  const confirmBtn = document.getElementById("btnMathConfirm");
  if (!modal || !inp) return;

  // Item 9: New formula starts EMPTY (presets listed separately!)
  inp.value = existingItem?.latex || "";
  _lastValLen = inp.value.length;
  if (fsInp) fsInp.value = String(existingItem?.rawFontSize || existingItem?.fontSize || 16);
  if (eqInp) eqInp.value = existingItem?.eqNumber || "";
  _curColor = (existingItem?.colorHex || "#0F172A").toUpperCase();
  _displayMode = existingItem?.displayMode === "inline" ? "inline" : "display";
  _whiteBg = existingItem ? (existingItem.whiteBg === true) : false;
  _alignBaseline = existingItem ? Boolean(existingItem.alignBaseline) : Boolean(_anchorTextId);
  _activeGroup = "common";

  updateMathColorBtn();
  _syncOptionControls();
  renderStructureBar();
  if (titleEl) titleEl.textContent = existingItem ? "编辑纯矢量数学公式" : "插入纯矢量数学公式";
  if (confirmBtn) confirmBtn.textContent = existingItem ? "更新公式" : "插入画布";

  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  runPreview();
  setTimeout(() => inp.focus(), 50);
}

export function closeMathModal() {
  const modal = document.getElementById("mathModal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  _editingMathItem = null;
  if (_returnFocusEl && typeof _returnFocusEl.focus === "function") _returnFocusEl.focus();
  _returnFocusEl = null;
}

export function initMathModal() {
  const modal = document.getElementById("mathModal");
  const inp = document.getElementById("mathInput");
  const presBar = document.getElementById("mathPresetBar");
  const fsInp = document.getElementById("mathFontSize");
  const eqInp = document.getElementById("mathEqNumInp");
  if (!modal || !inp) return;

  bindImeGuard(inp);
  renderStructureBar();

  if (presBar) {
    presBar.innerHTML = `<span class="math-pres-lbl">常用预设</span>`
      + MATH_PRESETS.map((p) => `<button type="button" class="btn-sm btn-xs" data-preset="${escAttr(p.latex)}">${p.name}</button>`).join("");
    presBar.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.onclick = () => {
        inp.value = btn.dataset.preset;
        _slots = [];
        _lastValLen = inp.value.length;
        inp.focus();
        runPreview();
      };
    });
  }

  inp.addEventListener("input", () => {
    _shiftTrackedSlots(inp);
    schedulePreview();
  });
  inp.addEventListener("keydown", (ev) => {
    if (isImeEvent(ev, inp)) return;
    if (ev.key === "Tab") {
      if (_jumpPlaceholder(inp, ev.shiftKey ? -1 : 1)) {
        ev.preventDefault();
      }
    } else if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
      ev.preventDefault();
      document.getElementById("btnMathConfirm")?.click();
    }
  });

  const bumpFs = (d) => {
    if (!fsInp) return;
    const cur = Math.max(8, Math.min(72, Math.round((Number(fsInp.value) || 16) + d)));
    fsInp.value = String(cur);
    schedulePreview();
  };
  fsInp?.addEventListener("input", schedulePreview);
  document.getElementById("btnMathFsDec")?.addEventListener("click", () => bumpFs(-2));
  document.getElementById("btnMathFsInc")?.addEventListener("click", () => bumpFs(2));
  eqInp?.addEventListener("input", schedulePreview);
  document.getElementById("btnMathAutoNum")?.addEventListener("click", () => {
    if (!eqInp) return;
    eqInp.value = eqInp.value.trim() ? "" : _nextAutoEqNumber();
    runPreview();
  });

  document.querySelectorAll("#mathModeSeg [data-mmode]").forEach((b) => {
    b.onclick = () => {
      _displayMode = b.dataset.mmode === "inline" ? "inline" : "display";
      if (_displayMode === "inline") _alignBaseline = true;
      _syncOptionControls();
      runPreview();
    };
  });
  document.getElementById("btnMathWhiteBg")?.addEventListener("click", () => {
    _whiteBg = !_whiteBg;
    _syncOptionControls();
    if (_lastRendered) runPreview();
  });
  document.getElementById("btnMathAlignBase")?.addEventListener("click", () => {
    _alignBaseline = !_alignBaseline;
    _syncOptionControls();
  });

  document.getElementById("btnMathColorPick")?.addEventListener("click", (e) => {
    openColorStudio(e.currentTarget, {
      title: "公式颜色",
      hex: _curColor,
      onApply: (hex) => { _curColor = hex || "#0F172A"; updateMathColorBtn(); runPreview(); },
    });
  });

  document.getElementById("btnCloseMath")?.addEventListener("click", closeMathModal);
  document.getElementById("btnMathCancel")?.addEventListener("click", closeMathModal);
  modal.addEventListener("click", (e) => { if (e.target.id === "mathModal") closeMathModal(); });

  document.getElementById("btnMathConfirm")?.addEventListener("click", () => {
    const fig = getCurFig();
    if (!fig || !_lastRendered) return;
    const sc = getScene(fig.id);
    const eqNumber = (eqInp?.value || "").trim().slice(0, 14);
    const rawFs = Math.max(8, Math.min(72, Math.round(Number(fsInp?.value) || 16)));
    pushHistory();
    if (_editingMathItem) {
      _editingMathItem.latex = _lastRendered.latex;
      _editingMathItem.svgMarkup = _lastRendered.innerGroup;
      _editingMathItem.origW = _lastRendered.width;
      _editingMathItem.origH = _lastRendered.height;
      _editingMathItem.w = _lastRendered.width;
      _editingMathItem.h = _lastRendered.height;
      _editingMathItem.colorHex = _lastRendered.color;
      _editingMathItem.fontSize = _lastRendered.fontSize;
      _editingMathItem.rawFontSize = rawFs;
      _editingMathItem.whiteBg = _whiteBg;
      _editingMathItem.displayMode = _displayMode;
      _editingMathItem.eqNumber = eqNumber;
      _editingMathItem.alignBaseline = _alignBaseline;
      if (_alignBaseline) {
        const tb = _findAdjacentTextBox(fig, _editingMathItem);
        if (tb) _editingMathItem.y = Math.round(tb.y + tb.height * 0.8 - _editingMathItem.h * 0.72);
      }
      _editingMathItem.label = `公式·${_lastRendered.latex.slice(0, 14)}`;
      APP.selectedIds = [_editingMathItem.id];
    } else {
      const nid = `add_math_${Date.now().toString(36)}`;
      const slot = findOpenCanvasSlot(_lastRendered.width, _lastRendered.height, fig);
      let x = slot.x, y = slot.y;
      if (_alignBaseline) {
        const tb = _findAdjacentTextBox(fig, { x, y, w: _lastRendered.width, h: _lastRendered.height });
        if (tb) {
          x = Math.round(tb.x + tb.width + 6);
          y = Math.round(tb.y + tb.height * 0.8 - _lastRendered.height * 0.72);
        }
      }
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "formula", kind: "formula",
        label: `公式·${_lastRendered.latex.slice(0, 14)}`,
        latex: _lastRendered.latex,
        svgMarkup: _lastRendered.innerGroup,
        origW: _lastRendered.width, origH: _lastRendered.height,
        x, y,
        w: _lastRendered.width, h: _lastRendered.height,
        whiteBg: _whiteBg, displayMode: _displayMode, eqNumber, alignBaseline: _alignBaseline,
        colorHex: _lastRendered.color, fontSize: _lastRendered.fontSize, rawFontSize: rawFs,
        rotate: 0, zOffset: 16, locked: false,
      });
      APP.selectedIds = [nid];
    }
    closeMathModal();
    commitChange();
    showToast("已插入纯矢量公式（画布双击可随时编辑）");
  });
}
