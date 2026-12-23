/* Offline Pure-Vector LaTeX Math Formula Editor Modal */

import { MATH_PRESETS, MATH_SYMBOLS } from "/js/catalogs.js";
import {
  APP,
  apiPost,
  bindImeGuard,
  commitChange,
  getCurFig,
  getScene,
  humanError,
  isImeEvent,
  isLatestSeq,
  nextSeq,
  pushHistory,
  showToast,
} from "/js/state.js";

let _editingItem = null;
let _lastRendered = null;
let _previewTimer = null;
let _returnFocus = null;

export function isMathModalOpen() {
  return Boolean(document.getElementById("mathModal")?.classList.contains("open"));
}

function handleMathTrap(ev) {
  if (ev.key !== "Tab") return;
  const modal = document.getElementById("mathModal");
  if (!modal || !modal.classList.contains("open")) return;
  const list = Array.from(modal.querySelectorAll("button:not(:disabled), input, textarea, select")).filter((el) => el.offsetParent !== null);
  if (!list.length) return;
  const first = list[0], last = list[list.length - 1];
  if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
}

export function closeMathModal() {
  const modal = document.getElementById("mathModal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  modal.removeEventListener("keydown", handleMathTrap);
  _editingItem = null;
  if (_returnFocus && typeof _returnFocus.focus === "function") _returnFocus.focus();
  _returnFocus = null;
}

async function refreshPreview() {
  const inp = document.getElementById("mathInput");
  const prev = document.getElementById("mathPreviewBox");
  const fsEl = document.getElementById("mathFontSize");
  const colEl = document.getElementById("mathColor");
  if (!inp || !prev) return;

  const latex = inp.value.trim();
  if (!latex) {
    _lastRendered = null;
    prev.innerHTML = `<span class="math-empty">输入 LaTeX 公式后实时预览矢量效果</span>`;
    return;
  }
  const seq = nextSeq("mathPreview");
  const res = await apiPost("/api/math/render", {
    latex,
    color: colEl?.value || "#0f172a",
    fontSize: parseFloat(fsEl?.value || "16") || 16,
  });
  if (!isLatestSeq("mathPreview", seq)) return;
  if (!res.ok) {
    _lastRendered = null;
    prev.innerHTML = `<span class="math-err">${humanError(res, "公式写法有误")}</span>`;
    return;
  }
  _lastRendered = res;
  prev.innerHTML = res.svg;
}

function schedulePreview() {
  clearTimeout(_previewTimer);
  _previewTimer = setTimeout(refreshPreview, 120);
}

export function openMathModal(existingItem = null) {
  _returnFocus = document.activeElement;
  _editingItem = existingItem;
  _lastRendered = null;

  const modal = document.getElementById("mathModal");
  const title = document.getElementById("mathModalTitle");
  const inp = document.getElementById("mathInput");
  const fsEl = document.getElementById("mathFontSize");
  const colEl = document.getElementById("mathColor");
  const colInner = document.getElementById("mathColorInner");
  const btnOk = document.getElementById("btnMathConfirm");
  if (!modal || !inp) return;

  title.textContent = existingItem ? "编辑数学公式" : "插入矢量数学公式";
  btnOk.textContent = existingItem ? "更新公式" : "插入画布";
  inp.value = existingItem ? (existingItem.latex || "") : MATH_PRESETS[0].latex;
  fsEl.value = String(existingItem ? (existingItem.fontSize || 16) : 16);
  const col = existingItem ? (existingItem.colorHex || "#0f172a") : "#0f172a";
  colEl.value = col;
  if (colInner) colInner.style.background = col;

  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  modal.addEventListener("keydown", handleMathTrap);
  refreshPreview();
  requestAnimationFrame(() => { inp.focus(); });
}

export function initMathModal() {
  const symHost = document.getElementById("mathSymBar");
  const preHost = document.getElementById("mathPresetBar");
  const inp = document.getElementById("mathInput");
  const fsEl = document.getElementById("mathFontSize");
  const colEl = document.getElementById("mathColor");
  const colInner = document.getElementById("mathColorInner");
  if (!inp) return;

  bindImeGuard(inp);

  if (symHost) {
    symHost.innerHTML = MATH_SYMBOLS.map((s) => `<button type="button" class="sym-chip" data-sym="${s.code.replace(/"/g, "&quot;")}">${s.label}</button>`).join("");
    symHost.querySelectorAll("[data-sym]").forEach((b) => {
      b.onclick = () => {
        const start = inp.selectionStart ?? inp.value.length;
        const end = inp.selectionEnd ?? inp.value.length;
        const code = b.dataset.sym;
        inp.value = inp.value.slice(0, start) + code + inp.value.slice(end);
        inp.focus();
        inp.setSelectionRange(start + code.length, start + code.length);
        schedulePreview();
      };
    });
  }

  if (preHost) {
    preHost.innerHTML = MATH_PRESETS.map((p, i) => `<button type="button" class="btn-sm btn-xs" data-mp="${i}">${p.name}</button>`).join("");
    preHost.querySelectorAll("[data-mp]").forEach((b) => {
      b.onclick = () => {
        inp.value = MATH_PRESETS[Number(b.dataset.mp)].latex;
        refreshPreview();
        inp.focus();
      };
    });
  }

  inp.oninput = schedulePreview;
  inp.addEventListener("keydown", (ev) => {
    if (isImeEvent(ev, inp)) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
      ev.preventDefault();
      document.getElementById("btnMathConfirm")?.click();
    }
  });
  fsEl.onchange = refreshPreview;
  colEl.onchange = () => {
    if (colInner) colInner.style.background = colEl.value;
    refreshPreview();
  };

  document.getElementById("btnCloseMath")?.addEventListener("click", closeMathModal);
  document.getElementById("btnMathCancel")?.addEventListener("click", closeMathModal);
  document.getElementById("mathModal")?.addEventListener("click", (e) => {
    if (e.target.id === "mathModal") closeMathModal();
  });

  document.getElementById("btnMathConfirm")?.addEventListener("click", async () => {
    if (!_lastRendered) await refreshPreview();
    if (!_lastRendered || !_lastRendered.ok) {
      showToast("请先输入有效的 LaTeX 公式");
      return;
    }
    const fig = getCurFig();
    if (!fig) return;
    const sc = getScene(fig.id);
    pushHistory();
    if (_editingItem) {
      _editingItem.latex = _lastRendered.latex;
      _editingItem.svgMarkup = _lastRendered.innerGroup || _lastRendered.svg;
      _editingItem.origW = _lastRendered.width;
      _editingItem.origH = _lastRendered.height;
      _editingItem.w = _lastRendered.width;
      _editingItem.h = _lastRendered.height;
      _editingItem.colorHex = _lastRendered.color;
      _editingItem.fontSize = _lastRendered.fontSize;
      _editingItem.label = `公式·${_lastRendered.latex.slice(0, 14)}`;
    } else {
      const nid = `add_math_${Date.now().toString(36)}`;
      const vw = fig.width || 900, vh = fig.height || 540;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "formula", kind: "formula",
        label: `公式·${_lastRendered.latex.slice(0, 14)}`,
        latex: _lastRendered.latex,
        svgMarkup: _lastRendered.innerGroup || _lastRendered.svg,
        origW: _lastRendered.width, origH: _lastRendered.height,
        x: Math.round((vw - _lastRendered.width) / 2),
        y: Math.round(Math.max(12, vh - _lastRendered.height - 26)),
        w: _lastRendered.width, h: _lastRendered.height,
        whiteBg: true, colorHex: _lastRendered.color, fontSize: _lastRendered.fontSize,
        rotate: 0, zOffset: 15, locked: false,
      });
      APP.selectedIds = [nid];
    }
    closeMathModal();
    commitChange();
    showToast(_editingItem ? "公式已更新" : "已插入纯矢量公式");
  });
}
