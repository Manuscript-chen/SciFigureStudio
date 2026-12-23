/* WPS-Grade Offline Pure-Vector Math Equation Editor Modal:
 * 9 Visual Structure Categories (Fractions, Scripts, Integrals, Large Ops, Brackets, Matrices/Cases,
 * Accents/Derivatives, Full Greek Alphabet, Relations/Arrows) + 8 Presets + Color Studio Integration.
 */

import { openColorStudio } from "/js/color-studio.js";
import {
  APP,
  apiPost,
  bindImeGuard,
  commitChange,
  getCurFig,
  getScene,
  humanError,
  isLatestSeq,
  nextSeq,
  pushHistory,
  showToast,
} from "/js/state.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

const MATH_FONT_SIZES = [
  { value: "12", label: "12 pt" },
  { value: "14", label: "14 pt" },
  { value: "16", label: "16 pt" },
  { value: "20", label: "20 pt" },
  { value: "24", label: "24 pt" },
  { value: "30", label: "30 pt" },
];
let _mathFsDrop = null;

const WPS_MATH_GROUPS = [
  {
    id: "frac",
    name: "分式根式",
    items: [
      { label: "a / b", tip: "标准分式", code: "\\frac{a}{b}" },
      { label: "a/b", tip: "行内斜分式", code: "{a}/{b}" },
      { label: "√x", tip: "平方根", code: "\\sqrt{x}" },
      { label: "ⁿ√x", tip: "n 次方根", code: "\\sqrt[n]{x}" },
      { label: "C(n,k)", tip: "二项式系数", code: "\\binom{n}{k}" },
      { label: "∂y/∂x", tip: "一阶偏导", code: "\\frac{\\partial y}{\\partial x}" },
      { label: "∂²f/∂x²", tip: "二阶偏导", code: "\\frac{\\partial^2 f}{\\partial x^2}" },
      { label: "dy/dx", tip: "一阶导数", code: "\\frac{\\mathrm{d}y}{\\mathrm{d}x}" },
    ],
  },
  {
    id: "script",
    name: "上下标",
    items: [
      { label: "xⁿ", tip: "上标", code: "x^{n}" },
      { label: "xᵢ", tip: "下标", code: "x_{i}" },
      { label: "xᵢ⁽ᵏ⁾", tip: "同时上下标", code: "x_{i}^{(k)}" },
      { label: "e⁻ˣ", tip: "自然指数", code: "e^{-\\lambda x}" },
      { label: "log₂x", tip: "对数", code: "\\log_{2}(x)" },
      { label: "xᵀ", tip: "矩阵转置", code: "X^{\\top}" },
      { label: "A⁻¹", tip: "逆矩阵", code: "A^{-1}" },
      { label: "ℝⁿ", tip: "实数空间", code: "\\mathbb{R}^{n \\times d}" },
    ],
  },
  {
    id: "int",
    name: "积分极限",
    items: [
      { label: "∫ₐᵇ", tip: "定积分", code: "\\int_{a}^{b} f(x)\\,\\mathrm{d}x" },
      { label: "∫", tip: "不定积分", code: "\\int f(x)\\,\\mathrm{d}x" },
      { label: "∬", tip: "二重积分", code: "\\iint_{D} f(x,y)\\,\\mathrm{d}x\\,\\mathrm{d}y" },
      { label: "∭", tip: "三重积分", code: "\\iiint_{\\Omega} f\\,\\mathrm{d}V" },
      { label: "∮", tip: "曲线积分", code: "\\oint_{C} \\vec{F} \\cdot \\mathrm{d}\\vec{r}" },
      { label: "lim", tip: "极限", code: "\\lim_{x \\to \\infty} " },
      { label: "∇θ", tip: "梯度算子", code: "\\nabla_{\\theta} \\mathcal{L}" },
      { label: "Δ", tip: "拉普拉斯/增量", code: "\\Delta x" },
    ],
  },
  {
    id: "large",
    name: "大型算符",
    items: [
      { label: "∑ᵢ₌₁ᴺ", tip: "连加求和", code: "\\sum_{i=1}^{N} " },
      { label: "∏ᵢ₌₁ⁿ", tip: "连乘积", code: "\\prod_{i=1}^{n} " },
      { label: "⋃", tip: "集合并", code: "\\bigcup_{i=1}^{n} A_i" },
      { label: "⋂", tip: "集合交", code: "\\bigcap_{i=1}^{n} A_i" },
      { label: "arg max", tip: "最大值点", code: "\\arg\\max_{\\theta} " },
      { label: "arg min", tip: "最小值点", code: "\\arg\\min_{\\theta} " },
      { label: "𝔼[X]", tip: "数学期望", code: "\\mathbb{E}_{x \\sim p}[f(x)]" },
      { label: "P(A|B)", tip: "条件概率", code: "P(A \\mid B)" },
    ],
  },
  {
    id: "bracket",
    name: "括号定界",
    items: [
      { label: "( )", tip: "自适应圆括号", code: "\\left( x \\right)" },
      { label: "[ ]", tip: "自适应方括号", code: "\\left[ x \\right]" },
      { label: "{ }", tip: "自适应花括号", code: "\\left\\{ x \\right\\}" },
      { label: "|x|", tip: "绝对值", code: "\\left| x \\right|" },
      { label: "‖x‖₂", tip: "L2 范数", code: "\\left\\| x \\right\\|_2^2" },
      { label: "⟨x,y⟩", tip: "内积尖括号", code: "\\langle x, y \\rangle" },
      { label: "⌊x⌋", tip: "向下取整", code: "\\lfloor x \\rfloor" },
      { label: "⌈x⌉", tip: "向上取整", code: "\\lceil x \\rceil" },
    ],
  },
  {
    id: "matrix",
    name: "矩阵方程",
    items: [
      { label: "(2×2)", tip: "2×2 圆括号矩阵", code: "A = \\begin{pmatrix} a_{11} & a_{12} \\\\ a_{21} & a_{22} \\end{pmatrix}" },
      { label: "[3×3]", tip: "3×3 方括号矩阵", code: "\\mathbf{H} = \\begin{bmatrix} 1 & 0 & 0 \\\\ 0 & \\cos\\theta & -\\sin\\theta \\\\ 0 & \\sin\\theta & \\cos\\theta \\end{bmatrix}" },
      { label: "|det|", tip: "2×2 行列式", code: "\\det(A) = \\begin{vmatrix} a & b \\\\ c & d \\end{vmatrix}" },
      { label: "{分段", tip: "分段函数 cases", code: "f(x) = \\begin{cases} x, & x \\geq 0 \\\\ 0, & x < 0 \\end{cases}" },
      { label: "{方程组", tip: "联立方程组", code: "\\begin{cases} a_1 x + b_1 y = c_1 \\\\ a_2 x + b_2 y = c_2 \\end{cases}" },
      { label: "双行式", tip: "多行换行公式", code: "h_t = \\sigma(W_x x_t + W_h h_{t-1} + b) \\\\ \\hat{y}_t = \\mathrm{softmax}(W_o h_t)" },
    ],
  },
  {
    id: "accent",
    name: "修饰导数",
    items: [
      { label: "x̄", tip: "平均值横线", code: "\\bar{x}" },
      { label: "x̂", tip: "估计值帽", code: "\\hat{y}" },
      { label: "x̃", tip: "波浪号", code: "\\tilde{x}" },
      { label: "v⃗", tip: "向量箭头", code: "\\vec{v}" },
      { label: "ẋ", tip: "一阶时间导", code: "\\dot{x}" },
      { label: "ẍ", tip: "二阶时间导", code: "\\ddot{x}" },
      { label: "x̄̄", tip: "长上划线", code: "\\overline{AB}" },
      { label: "x粗", tip: "粗体向量", code: "\\mathbf{x}" },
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

const WPS_MATH_PRESETS = [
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
let _activeGroup = "frac";
let _curColor = "#0F172A";

export function isMathModalOpen() {
  return Boolean(document.getElementById("mathModal")?.classList.contains("open"));
}

function insertAtCursor(el, snippet) {
  const start = el.selectionStart ?? el.value.length;
  const end = el.selectionEnd ?? el.value.length;
  const val = el.value;
  el.value = val.slice(0, start) + snippet + val.slice(end);
  const nextPos = start + snippet.length;
  el.selectionStart = nextPos;
  el.selectionEnd = nextPos;
  el.focus();
  schedulePreview();
}

function renderStructureBar() {
  const tabs = document.getElementById("mathStructTabs");
  const grid = document.getElementById("mathSymBar");
  const inp = document.getElementById("mathInput");
  if (!tabs || !grid || !inp) return;

  tabs.innerHTML = WPS_MATH_GROUPS.map((g) => `<button type="button" class="math-tab ${g.id === _activeGroup ? "active" : ""}" data-mgrp="${g.id}">${g.name}</button>`).join("");
  tabs.querySelectorAll("[data-mgrp]").forEach((btn) => {
    btn.onclick = () => { _activeGroup = btn.dataset.mgrp; renderStructureBar(); };
  });

  const cur = WPS_MATH_GROUPS.find((g) => g.id === _activeGroup) || WPS_MATH_GROUPS[0];
  grid.innerHTML = cur.items.map((s) => `<button type="button" class="sym-chip" data-code="${s.code.replace(/"/g, "&quot;")}" aria-label="${s.tip || s.label}">${s.label}</button>`).join("");
  grid.querySelectorAll("[data-code]").forEach((btn) => {
    btn.onclick = () => insertAtCursor(inp, btn.dataset.code);
  });
}

function updateMathColorBtn() {
  const dot = document.getElementById("mathColorInner");
  const lbl = document.getElementById("mathColorHex");
  if (dot) dot.style.background = _curColor;
  if (lbl) lbl.textContent = _curColor;
}

async function runPreview() {
  const inp = document.getElementById("mathInput");
  const box = document.getElementById("mathPreviewBox");
  const fsEl = document.getElementById("mathFontSize");
  const confirmBtn = document.getElementById("btnMathConfirm");
  if (!inp || !box) return;

  const latex = inp.value.trim();
  if (!latex) {
    _lastRendered = null;
    box.innerHTML = `<span class="math-empty">点上方公式结构快速拼接，或直接输入 LaTeX</span>`;
    if (confirmBtn) confirmBtn.disabled = true;
    return;
  }

  const seq = nextSeq("mathPreview");
  _lastRendered = null;
  if (confirmBtn) confirmBtn.disabled = true;
  box.innerHTML = `<span class="math-empty">正在渲染纯矢量公式...</span>`;
  const res = await apiPost("/api/math/render", {
    latex,
    color: _curColor,
    fontSize: Number(_mathFsDrop?.getValue() || 16),
  });
  if (!isLatestSeq("mathPreview", seq)) return;
  if (!res.ok) {
    _lastRendered = null;
    if (confirmBtn) confirmBtn.disabled = true;
    box.innerHTML = `<span class="math-err">${humanError(res, "公式语法有误")}</span>`;
    return;
  }
  _lastRendered = res;
  if (confirmBtn) confirmBtn.disabled = false;
  box.innerHTML = res.svg;
}

function schedulePreview() {
  if (_previewTimer) clearTimeout(_previewTimer);
  _previewTimer = setTimeout(runPreview, 180);
}

export function openMathModal(existingItem = null) {
  _editingMathItem = existingItem;
  _returnFocusEl = document.activeElement;
  const modal = document.getElementById("mathModal");
  const inp = document.getElementById("mathInput");
  const fsEl = document.getElementById("mathFontSize");
  const titleEl = document.getElementById("mathModalTitle");
  const confirmBtn = document.getElementById("btnMathConfirm");
  if (!modal || !inp) return;

  inp.value = existingItem?.latex || WPS_MATH_PRESETS[0].latex;
  _mathFsDrop?.setValue(String(existingItem?.fontSize || 16), true);
  _curColor = (existingItem?.colorHex || "#0F172A").toUpperCase();
  updateMathColorBtn();
  renderStructureBar();
  if (titleEl) titleEl.textContent = existingItem ? "编辑矢量数学公式" : "插入矢量数学公式";
  if (confirmBtn) confirmBtn.textContent = existingItem ? "更新公式" : "插入画布";

  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  runPreview();
  setTimeout(() => inp.focus(), 60);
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
  if (!modal || !inp) return;

  _mathFsDrop = mountCustomDropdown(document.getElementById("mathFontSizeWrap"), {
    id: "mathFontSize",
    ariaLabel: "公式字号",
    options: MATH_FONT_SIZES,
    value: "16",
    onChange: () => runPreview(),
  });

  bindImeGuard(inp);
  renderStructureBar();

  if (presBar) {
    presBar.innerHTML = WPS_MATH_PRESETS.map((p) => `<button type="button" class="btn-sm btn-xs" data-preset="${p.latex.replace(/"/g, "&quot;")}">${p.name}</button>`).join("");
    presBar.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.onclick = () => { inp.value = btn.dataset.preset; runPreview(); };
    });
  }

  inp.addEventListener("input", schedulePreview);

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
      _editingMathItem.label = `公式·${_lastRendered.latex.slice(0, 14)}`;
      APP.selectedIds = [_editingMathItem.id];
    } else {
      const nid = `add_math_${Date.now().toString(36)}`;
      const cx = Math.round(((fig.width || 900) - _lastRendered.width) / 2);
      const cy = Math.round(((fig.height || 540) - _lastRendered.height) / 2);
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "formula", kind: "formula",
        label: `公式·${_lastRendered.latex.slice(0, 14)}`,
        latex: _lastRendered.latex,
        svgMarkup: _lastRendered.innerGroup,
        origW: _lastRendered.width, origH: _lastRendered.height,
        x: Math.max(24, cx), y: Math.max(24, cy),
        w: _lastRendered.width, h: _lastRendered.height,
        whiteBg: true, colorHex: _lastRendered.color, fontSize: _lastRendered.fontSize,
        rotate: 0, zOffset: 16, locked: false,
      });
      APP.selectedIds = [nid];
    }
    closeMathModal();
    commitChange();
    showToast("已插入纯矢量公式（双击可随时修改）");
  });
}
