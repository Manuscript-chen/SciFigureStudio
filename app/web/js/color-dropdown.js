/* Rich Color Matrix (10x5 Theme Tints + Standard 10 + 21 Gradient Presets) & Shape Effects Dropdown */

import { openColorStudio, pickColorWithEyedropper } from "/js/color-studio.js";
import { EFFECT_PRESETS } from "/js/textbox-wordart.js";

const THEME_COLS = [
  ["#ffffff", "#f2f2f2", "#d9d9d9", "#bfbfbf", "#808080"],
  ["#000000", "#595959", "#404040", "#262626", "#0d0d0d"],
  ["#f8fafc", "#e2e8f0", "#cbd5e1", "#94a3b8", "#475569"],
  ["#1e3a8a", "#dbeafe", "#93c5fd", "#3b82f6", "#1d4ed8"],
  ["#0f766e", "#ccfbf1", "#5eead4", "#14b8a6", "#115e59"],
  ["#b91c1c", "#fee2e2", "#fca5a5", "#ef4444", "#991b1b"],
  ["#15803d", "#dcfce7", "#86efac", "#22c55e", "#166534"],
  ["#6d28d9", "#ede9fe", "#c4b5fd", "#8b5cf6", "#5b21b6"],
  ["#0369a1", "#e0f2fe", "#7dd3fc", "#0ea5e9", "#075985"],
  ["#c2410c", "#ffedd5", "#fdba74", "#f97316", "#9a3412"],
];

const STANDARD_10 = ["#b91c1c", "#ef4444", "#f97316", "#eab308", "#84cc16", "#16a34a", "#06b6d4", "#2563eb", "#1e3a8a", "#7c3aed"];

export const GRADIENT_PRESETS = [
  ["#eff6ff", "#bfdbfe", 90], ["#ecfdf5", "#a7f3d0", 90], ["#fff7ed", "#fed7aa", 90],
  ["#fef2f2", "#fecaca", 90], ["#f5f3ff", "#ddd6fe", 90], ["#f0f9ff", "#bae6fd", 90],
  ["#f8fafc", "#cbd5e1", 90],
  ["#2563eb", "#60a5fa", 135], ["#0f766e", "#2dd4bf", 135], ["#d97706", "#fbbf24", 135],
  ["#dc2626", "#f87171", 135], ["#6d28d9", "#a78bfa", 135], ["#0284c7", "#38bdf8", 135],
  ["#334155", "#64748b", 135],
  ["#1e3a8a", "#0f766e", 45], ["#3b82f6", "#8b5cf6", 45], ["#10b981", "#06b6d4", 45],
  ["#f97316", "#ef4444", 45], ["#ec4899", "#8b5cf6", 45], ["#fbbf24", "#f97316", 45],
  ["#0f172a", "#334155", 90],
];

let _activeDrop = null;

export function closeQuickDropdown() {
  const el = document.getElementById("quickColorDrop");
  if (el) { el.classList.remove("open"); el.setAttribute("aria-hidden", "true"); }
  const ef = document.getElementById("effectsDrop");
  if (ef) { ef.classList.remove("open"); ef.setAttribute("aria-hidden", "true"); }
  _activeDrop = null;
}

export function isQuickDropOpen() {
  return Boolean(_activeDrop);
}

function positionPop(pop, anchorEl) {
  const r = anchorEl.getBoundingClientRect();
  const pw = pop.offsetWidth || 256, ph = pop.offsetHeight || 340;
  let left = Math.min(window.innerWidth - pw - 10, Math.max(8, r.left));
  let top = r.bottom + 4;
  if (top + ph > window.innerHeight - 10) top = Math.max(8, r.top - ph - 4);
  pop.style.left = `${left.toFixed(0)}px`;
  pop.style.top = `${top.toFixed(0)}px`;
}

export function openQuickColorDrop(anchorEl, opts = {}) {
  const pop = document.getElementById("quickColorDrop");
  if (!pop || !anchorEl) return;
  closeQuickDropdown();
  const mode = opts.mode || "fill"; // "fill" | "stroke" | "text"
  const allowGradient = mode === "fill" && typeof opts.onApplyGradient === "function";

  // Build 10-column x 5-row theme tint grid
  let themeHtml = "";
  for (let row = 0; row < 5; row++) {
    for (let col = 0; col < 10; col++) {
      const hx = THEME_COLS[col][row];
      themeHtml += `<button type="button" class="qcd-sw" data-qcol="${hx}" style="background:${hx}" aria-label="${hx}"></button>`;
    }
  }

  pop.innerHTML = `
    <button type="button" class="qcd-none-btn" data-qnone="1">
      <span class="cchip-sw is-none"></span>
      <span>${mode === "stroke" ? "无边框轮廓" : (mode === "text" ? "恢复原字色" : "无填充颜色")}</span>
    </button>
    <div class="qcd-sec">主题色阶</div>
    <div class="qcd-grid-10">${themeHtml}</div>
    <div class="qcd-sec">标准色</div>
    <div class="qcd-grid-10">${STANDARD_10.map((hx) => `<button type="button" class="qcd-sw" data-qcol="${hx}" style="background:${hx}" aria-label="${hx}"></button>`).join("")}</div>
    ${allowGradient ? `
      <div class="qcd-sec">预设渐变填充</div>
      <div class="qcd-grad-grid">${GRADIENT_PRESETS.map(([c1, c2, ang], idx) => `<button type="button" class="qcd-grad" data-qgrad="${idx}" style="background:linear-gradient(${ang}deg,${c1},${c2})" aria-label="渐变 ${idx + 1}"></button>`).join("")}</div>
    ` : ""}
    ${mode === "stroke" && typeof opts.onApplyWidth === "function" ? `
      <div class="qcd-sec">边框粗细与虚线</div>
      <div class="qcd-row-btns">
        ${[1, 1.5, 2.5, 4].map((w) => `<button type="button" class="btn-sm btn-xs" data-qsw="${w}">${w}px</button>`).join("")}
        <button type="button" class="btn-sm btn-xs" data-qdash="none">实线</button>
        <button type="button" class="btn-sm btn-xs" data-qdash="6,3">虚线</button>
      </div>
    ` : ""}
    <div class="drop-sep"></div>
    <div class="qcd-foot">
      <button type="button" class="drop-item qcd-act" id="qcdMoreColor"><strong>更多填充色（专业取色器）...</strong></button>
      <button type="button" class="drop-item qcd-act" id="qcdEyedrop"><strong>吸管从画布取色</strong></button>
    </div>`;

  pop.classList.add("open");
  pop.setAttribute("aria-hidden", "false");
  positionPop(pop, anchorEl);
  _activeDrop = pop;

  pop.querySelector("[data-qnone]")?.addEventListener("click", () => {
    opts.onApply?.("");
    closeQuickDropdown();
  });
  pop.querySelectorAll("[data-qcol]").forEach((b) => {
    b.onclick = () => { opts.onApply?.(b.dataset.qcol); closeQuickDropdown(); };
  });
  pop.querySelectorAll("[data-qgrad]").forEach((b) => {
    b.onclick = () => {
      const [c1, c2, ang] = GRADIENT_PRESETS[Number(b.dataset.qgrad)];
      opts.onApplyGradient?.(c1, c2, ang);
      closeQuickDropdown();
    };
  });
  pop.querySelectorAll("[data-qsw]").forEach((b) => {
    b.onclick = () => { opts.onApplyWidth?.(Number(b.dataset.qsw)); closeQuickDropdown(); };
  });
  pop.querySelectorAll("[data-qdash]").forEach((b) => {
    b.onclick = () => { opts.onApplyDash?.(b.dataset.qdash); closeQuickDropdown(); };
  });
  document.getElementById("qcdMoreColor")?.addEventListener("click", () => {
    closeQuickDropdown();
    openColorStudio(anchorEl, {
      title: opts.title || "自定义颜色",
      hex: opts.hex || "#1E56C5",
      allowNone: true,
      onApply: (hx) => opts.onApply?.(hx),
    });
  });
  document.getElementById("qcdEyedrop")?.addEventListener("click", () => {
    closeQuickDropdown();
    pickColorWithEyedropper((hx) => opts.onApply?.(hx));
  });
}

export function openEffectsDrop(anchorEl, currentEffect, onSelect) {
  const pop = document.getElementById("effectsDrop");
  if (!pop || !anchorEl) return;
  closeQuickDropdown();
  const icons = {
    none: `<rect x="3" y="3" width="12" height="12" rx="2"/><line x1="4" y1="14" x2="14" y2="4"/>`,
    shadow_soft: `<rect x="5" y="5" width="10" height="10" rx="2" fill="#cbd5e1" stroke="none"/><rect x="3" y="3" width="10" height="10" rx="2" fill="#ffffff"/>`,
    shadow_deep: `<rect x="6" y="6" width="10" height="10" rx="2" fill="#64748b" stroke="none"/><rect x="2.5" y="2.5" width="10" height="10" rx="2" fill="#ffffff"/>`,
    glow_soft: `<rect x="4" y="4" width="10" height="10" rx="2" stroke="#2563eb" stroke-width="2.4" opacity="0.4"/><rect x="4" y="4" width="10" height="10" rx="2"/>`,
    soft_edge: `<rect x="3.5" y="3.5" width="11" height="11" rx="3" stroke-dasharray="2.5 2"/>`,
    reflect: `<rect x="3" y="2.5" width="12" height="7" rx="1.5"/><rect x="3" y="11.5" width="12" height="4" rx="1" opacity="0.35"/>`,
    tilt3d: `<polygon points="5,3 15,3 13,15 3,15"/>`,
  };
  pop.innerHTML = EFFECT_PRESETS.map((ef) => `
    <button type="button" class="ef-item ${currentEffect === ef.id ? "active" : ""}" data-efid="${ef.id}">
      <svg viewBox="0 0 18 18" aria-hidden="true">${icons[ef.id] || ""}</svg>
      <span>${ef.name}</span>
    </button>`).join("");
  pop.classList.add("open");
  pop.setAttribute("aria-hidden", "false");
  positionPop(pop, anchorEl);
  _activeDrop = pop;
  pop.querySelectorAll("[data-efid]").forEach((b) => {
    b.onclick = () => { onSelect(b.dataset.efid); closeQuickDropdown(); };
  });
}

export function initQuickDropdowns() {
  document.addEventListener("pointerdown", (e) => {
    if (!_activeDrop) return;
    if (e.target.closest("#quickColorDrop") || e.target.closest("#effectsDrop") || e.target.closest("[data-qdrop-trigger]")) return;
    closeQuickDropdown();
  });
}
