/* Multi-Line In-Place Text Editor Sized to the Real Text Box (Enter = new line, Ctrl+Enter or click outside = done, Esc = cancel) */

import { APP, bindImeGuard, commitChange, getBc, getCurFig, isImeEvent, pushHistory, showToast } from "/js/state.js";

let _activeFinish = null;
let _hintShown = false;

export function isInlineEditorOpen() {
  const el = document.getElementById("inlineEditor");
  return Boolean(el && el.style.display === "block");
}

export function closeInlineTextEditor(ok = false) {
  if (_activeFinish) _activeFinish(ok);
}

function _autoGrow(ta, minH) {
  ta.style.height = "auto";
  ta.style.height = `${Math.max(minH, ta.scrollHeight + 2)}px`;
}

export function openInlineTextEditor(item) {
  const fig = getCurFig();
  if (!fig) return;
  const isShapeTxt = item.addType === "shape";
  const atom = document.querySelector(`.svg-atom[data-bid="${item.id}"]`);
  if (!atom) return;
  const textNode = atom.querySelector("text");
  const boxNode = (isShapeTxt || (item.isAdded && (item.boxFill || item.boxStroke || item.w))) ? atom : (textNode || atom);
  const r = boxNode.getBoundingClientRect();
  const ta = document.getElementById("inlineEditor");
  if (!ta) return;
  bindImeGuard(ta);
  const bc = item.isAdded ? null : getBc(fig.id, item.id);
  const curVal = isShapeTxt ? (item.innerText || item.text || "") : (item.isAdded ? (item.text || "") : (bc.textEdit != null ? bc.textEdit : (item.origText || item.label || "")));

  const zoom = APP.zoom || 1;
  const baseFs = isShapeTxt ? (item.fontSize || 12) : (item.isAdded ? (item.fontSize || 13) : (parseFloat(textNode?.getAttribute("font-size") || "13") || 13));
  const fsPx = window.innerWidth <= 820 ? 16 : Math.max(12, Math.min(44, baseFs * zoom));
  const align = isShapeTxt ? "center" : ({ start: "left", middle: "center", end: "right" }[item.textAlign || bc?.textAlign || ""] || "left");
  const lines = Math.max(1, String(curVal).split(/\r?\n/).length);
  const minH = Math.round(fsPx * 1.36 * lines + 12);
  const w = Math.max(150, Math.round(r.width + 16));
  const h = Math.max(minH, Math.round(r.height + 8));
  const left = Math.max(8, Math.min(window.innerWidth - w - 8, Math.round(r.left + r.width / 2 - w / 2)));
  const top = Math.max(8, Math.min(window.innerHeight - h - 8, Math.round(r.top + r.height / 2 - h / 2)));

  ta.value = curVal;
  Object.assign(ta.style, {
    display: "block", left: `${left}px`, top: `${top}px`, width: `${w}px`, height: `${h}px`,
    fontSize: `${fsPx}px`, textAlign: align, fontWeight: (item.bold ?? bc?.boldToggle) ? "700" : "500",
  });
  ta.focus();
  ta.select();
  _autoGrow(ta, h);
  if (!_hintShown) { _hintShown = true; showToast("回车换行，Ctrl+Enter 或点空白处完成，Esc 放弃"); }

  let done = false;
  function finish(ok) {
    if (done) return;
    done = true;
    _activeFinish = null;
    ta.style.display = "none";
    ta.onkeydown = null; ta.onblur = null; ta.oninput = null;
    const val = ta.value.replace(/\r\n/g, "\n");
    if (ok && val !== curVal) {
      pushHistory();
      if (isShapeTxt) { item.innerText = val; item.text = val; if (val.trim()) item.label = val.trim().split("\n")[0].slice(0, 14); }
      else if (item.isAdded) { item.text = val; item.label = val.split("\n")[0].slice(0, 16) || "文本框"; }
      else bc.textEdit = val;
      commitChange();
    }
  }
  _activeFinish = finish;
  ta.oninput = () => _autoGrow(ta, h);
  ta.onkeydown = (ev) => {
    if (isImeEvent(ev, ta)) return;
    if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); finish(true); }
    else if (ev.key === "Escape") { ev.preventDefault(); finish(false); }
    ev.stopPropagation();
  };
  ta.onblur = () => finish(true);
}
