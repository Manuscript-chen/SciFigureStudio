/* IME-Safe Global Keyboard Shortcuts, Deep-Snapshot Copy/Cut/Paste, Zoom & Space-Pan Guard */

import {
  APP, commitChange, findItem, flushSyncScene, getBc, getCurFig, getScene,
  isLocked, pushHistory, redo, showToast, undo,
} from "/js/state.js";
import {
  activateFormatPainter, deleteSelected, duplicateSelected, exitFormatPainter,
  groupSelected, nudgeZOrder, setTool, toggleLockSelected, ungroupSelected,
} from "/js/wps-commands.js";

let _cb = {
  isAnyModalOpen: () => false,
  closeTopModalOrOverlay: () => false,
  closeAiDrawer: () => false,
  renderCanvas: () => {},
  renderSidebarAll: () => {},
  applyCanvasTransform: () => {},
  updateFloatBar: () => {},
  fitViewport: () => {},
  openMathModal: () => {},
  openChartModal: () => {},
  onPasteExternalFiles: () => {},
};

export function registerShortcutCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

const _TEXT_INPUT_TYPES = new Set(["", "text", "search", "url", "tel", "email", "password", "number"]);

function _isTextInputFocused() {
  const el = document.activeElement;
  if (!el) return false;
  const tag = (el.tagName || "").toUpperCase();
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") return _TEXT_INPUT_TYPES.has(String(el.type || "").toLowerCase());
  if (el.isContentEditable) return true;
  return false;
}

function _hasTextSelectionInUi() {
  const sel = window.getSelection?.();
  if (!sel || sel.isCollapsed || !sel.toString().trim()) return false;
  const anchor = sel.anchorNode;
  if (!anchor) return false;
  const el = anchor.nodeType === 1 ? anchor : anchor.parentElement;
  return Boolean(el && !el.closest("#mainSvg"));
}

function _copySelectionToClipboard() {
  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) return false;
  const items = [];
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig);
    if (!it || it.isAiRegion) continue;
    if (it.isAdded) {
      items.push(JSON.parse(JSON.stringify(it)));
    } else if (it.kind === "text") {
      const bb = APP.bboxMap[id] || { x: 200, y: 200, width: 120, height: 24 };
      const bc = getBc(fig.id, id);
      items.push({
        isAdded: true, addType: "text", kind: "text",
        label: (bc.textEdit || it.label || "文本框").slice(0, 14),
        x: Math.round(bb.x), y: Math.round(bb.y),
        w: Math.round((bb.width || 120) + 16), h: Math.round((bb.height || 24) + 8),
        text: bc.textEdit ?? (it.origText || it.label || ""),
        fontFamily: bc.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif",
        fontSize: 13, bold: Boolean(bc.boldToggle), italic: Boolean(bc.italicToggle),
        textAlign: bc.textAlign || "middle", colorHex: bc.colorHex || "#0f172a",
        whiteHalo: Boolean(bc.whiteHalo), boxFill: bc.boxFill || "", boxStroke: bc.boxStroke || "",
        rotate: bc.rotate || 0, locked: false,
      });
    } else if (it.svg) {
      const bb = APP.bboxMap[id] || APP.rawBboxMap[id] || { x: 120, y: 120, width: 120, height: 80 };
      const rbb = APP.rawBboxMap[id] || bb;
      const bc = getBc(fig.id, id);
      items.push({
        isAdded: true, addType: "raw_svg", kind: it.kind || "module",
        label: (it.label || "复制元件").slice(0, 24),
        x: Math.round(bb.x * 10) / 10, y: Math.round(bb.y * 10) / 10,
        w: Math.max(12, Math.round(bb.width * 10) / 10), h: Math.max(12, Math.round(bb.height * 10) / 10),
        rawViewBox: `${rbb.x.toFixed(1)} ${rbb.y.toFixed(1)} ${Math.max(1, rbb.width).toFixed(1)} ${Math.max(1, rbb.height).toFixed(1)}`,
        svgMarkup: it.svg, colorHex: bc.colorHex || "", strokeHex: bc.strokeHex || "",
        fillOpacity: bc.fillOpacity, rotate: bc.rotate || 0, zOffset: 18, locked: false,
      });
    }
  }
  if (!items.length) return false;
  APP.clipboard = items;
  APP._pasteSeq = 0;
  return true;
}

function _pasteFromClipboard() {
  const fig = getCurFig();
  if (!fig || !Array.isArray(APP.clipboard) || !APP.clipboard.length) return false;
  if (typeof APP.clipboard[0] === "string") {
    APP.selectedIds = [...APP.clipboard];
    duplicateSelected(true);
    return true;
  }
  const sc = getScene(fig.id);
  APP._pasteSeq = (APP._pasteSeq || 0) + 1;
  const off = 18 * Math.min(APP._pasteSeq, 6);
  const newIds = [];
  pushHistory();
  for (const src of APP.clipboard) {
    const cp = JSON.parse(JSON.stringify(src));
    cp.id = `add_cp_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
    cp.isAdded = true;
    cp.x = Math.round(((Number(cp.x) || 60) + off) * 10) / 10;
    cp.y = Math.round(((Number(cp.y) || 60) + off) * 10) / 10;
    if (cp.addType === "connector") {
      cp.x2 = Math.round(((Number(cp.x2) || cp.x + 80) + off) * 10) / 10;
      cp.y2 = Math.round(((Number(cp.y2) || cp.y) + off) * 10) / 10;
      if (Array.isArray(cp.waypoints)) cp.waypoints = cp.waypoints.map((p) => [Math.round(p[0] + off), Math.round(p[1] + off)]);
    }
    cp.locked = false;
    sc.addedItems.push(cp);
    newIds.push(cp.id);
  }
  if (!newIds.length) return false;
  APP.selectedIds = newIds;
  commitChange();
  showToast(`已粘贴 ${newIds.length} 项`);
  return true;
}

function _selectAllCanvasItems() {
  const fig = getCurFig();
  if (!fig) return;
  const hits = Object.keys(APP.bboxMap || {}).filter((id) => !isLocked(id, fig));
  if (!hits.length) { showToast("当前画布没有可选元素"); return; }
  APP.selectedIds = hits;
  _cb.renderCanvas();
  _cb.renderSidebarAll();
  showToast(`已全选 ${hits.length} 项`);
}

function _clearSpacePan() {
  if (!APP.spaceDown) return;
  APP.spaceDown = false;
  document.getElementById("canvasStage")?.classList.remove("panning", "is-panning-active");
}

export function initGlobalShortcuts() {
  window.addEventListener("blur", _clearSpacePan);

  // Zero-modal canvas Ctrl+V paste: OS screenshot / local image / SVG -> directly onto canvas + auto-save to Project Assets!
  window.addEventListener("paste", (e) => {
    if (_isTextInputFocused() || _cb.isAnyModalOpen()) return;
    const cd = e.clipboardData;
    const files = [];
    if (cd?.files?.length) {
      for (const f of Array.from(cd.files)) {
        if (String(f.type || "").startsWith("image/") || /\.(svg|png|jpe?g|webp|gif)$/i.test(f.name || "")) files.push(f);
      }
    } else if (cd?.items?.length) {
      for (const it of Array.from(cd.items)) {
        if (it.kind === "file" && (String(it.type || "").startsWith("image/") || it.type === "image/svg+xml")) {
          const f = it.getAsFile();
          if (f) files.push(f);
        }
      }
    }
    if (!files.length && cd) {
      const txt = String(cd.getData("text/plain") || "").trim();
      if (txt.startsWith("<svg") && txt.includes("</svg>")) {
        files.push(new File([txt], `pasted_${Date.now().toString(36).slice(-4)}.svg`, { type: "image/svg+xml" }));
      }
    }
    if (files.length) {
      e.preventDefault();
      _cb.onPasteExternalFiles(files);
      return;
    }
    if (Array.isArray(APP.clipboard) && APP.clipboard.length) {
      e.preventDefault();
      _pasteFromClipboard();
    }
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (_cb.closeTopModalOrOverlay()) return;
      if (APP.brushMode > 0) { exitFormatPainter(); return; }
      if (APP.tool !== "select") { setTool("select"); return; }
      if (_cb.closeAiDrawer()) return;
      if (APP.selectedIds.length) { APP.selectedIds = []; _cb.renderCanvas(); _cb.renderSidebarAll(); }
      return;
    }

    if (_isTextInputFocused()) return;

    const mod = e.ctrlKey || e.metaKey;
    const code = e.code || "";
    const k = (e.key || "").toLowerCase();

    // Modifier shortcuts use physical e.code so Chinese IME & CapsLock never break them
    if (mod) {
      if (code === "KeyS") {
        e.preventDefault();
        flushSyncScene(true).then(() => showToast("已保存当前画布"));
        return;
      }
      if (code === "Equal" || code === "NumpadAdd" || e.key === "+") {
        e.preventDefault();
        APP.zoom = Math.min(4.0, APP.zoom * 1.15);
        _cb.applyCanvasTransform(); _cb.updateFloatBar();
        return;
      }
      if (code === "Minus" || code === "NumpadSubtract" || e.key === "-") {
        e.preventDefault();
        APP.zoom = Math.max(0.25, APP.zoom / 1.15);
        _cb.applyCanvasTransform(); _cb.updateFloatBar();
        return;
      }
      if (code === "Digit0" || code === "Numpad0") {
        e.preventDefault();
        _cb.fitViewport();
        return;
      }
      if (code === "Digit1" || code === "Numpad1") {
        e.preventDefault();
        APP.zoom = 1.0; APP.panX = 0; APP.panY = 0;
        _cb.applyCanvasTransform(); _cb.updateFloatBar();
        return;
      }
      if (_cb.isAnyModalOpen()) return;
      if (code === "KeyZ") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
      if (code === "KeyY") { e.preventDefault(); redo(); return; }
      if (code === "KeyG") { e.preventDefault(); if (e.shiftKey) ungroupSelected(); else groupSelected(); return; }
      if (code === "KeyD") { e.preventDefault(); duplicateSelected(true); return; }
      if (code === "KeyL") { e.preventDefault(); toggleLockSelected(); return; }
      if (code === "KeyA") {
        if (_hasTextSelectionInUi()) return;
        e.preventDefault();
        _selectAllCanvasItems();
        return;
      }
      if (code === "KeyC") {
        if (_hasTextSelectionInUi() || !APP.selectedIds.length) return;
        e.preventDefault();
        if (_copySelectionToClipboard()) showToast(`已复制 ${APP.clipboard.length} 项`);
        return;
      }
      if (code === "KeyX") {
        if (_hasTextSelectionInUi() || !APP.selectedIds.length) return;
        e.preventDefault();
        if (_copySelectionToClipboard()) { deleteSelected(); showToast("已剪切，按 Ctrl+V 可粘贴"); }
        return;
      }
      if (code === "KeyV") {
        // Let the native 'paste' event handle BOTH OS clipboard images/SVGs (zero-modal project asset) and internal canvas clipboard!
        return;
      }
      if (code === "BracketRight") { e.preventDefault(); nudgeZOrder(e.shiftKey ? "front" : "up"); return; }
      if (code === "BracketLeft") { e.preventDefault(); nudgeZOrder(e.shiftKey ? "back" : "down"); return; }
      return;
    }

    if (_cb.isAnyModalOpen()) return;

    // Hold Space to pan smoothly (preventDefault + blur focused toolbar buttons!)
    if (code === "Space") {
      e.preventDefault();
      if (document.activeElement && document.activeElement !== document.body && typeof document.activeElement.blur === "function") {
        document.activeElement.blur();
      }
      if (!e.repeat) {
        APP.spaceDown = true;
        document.getElementById("canvasStage")?.classList.add("panning");
      }
      return;
    }

    if (e.key === "Delete" || e.key === "Backspace") {
      if (APP.selectedIds.length) { e.preventDefault(); deleteSelected(); }
      return;
    }

    // Arrow nudge (1px / Shift 5px) & Alt+ArrowLeft/Right quick 15° rotation
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key) && APP.selectedIds.length) {
      e.preventDefault();
      const fig = getCurFig();
      if (!fig) return;
      if (e.altKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
        const dAng = e.key === "ArrowLeft" ? -15 : 15;
        pushHistory();
        for (const id of APP.selectedIds) {
          if (isLocked(id, fig)) continue;
          const it = findItem(id, fig);
          if (!it || it.isAiRegion || it.addType === "connector") continue;
          if (it.isAdded) it.rotate = (((it.rotate || 0) + dAng + 540) % 360) - 180;
          else { const bc = getBc(fig.id, id); bc.rotate = (((bc.rotate || 0) + dAng + 540) % 360) - 180; }
        }
        commitChange();
        return;
      }
      const step = e.shiftKey ? 5 : 1;
      const dx = e.key === "ArrowLeft" ? -step : (e.key === "ArrowRight" ? step : 0);
      const dy = e.key === "ArrowUp" ? -step : (e.key === "ArrowDown" ? step : 0);
      pushHistory();
      for (const id of APP.selectedIds) {
        if (isLocked(id, fig)) continue;
        const it = findItem(id, fig);
        if (!it) continue;
        if (it.isAdded) {
          it.x = Math.round(((Number(it.x) || 0) + dx) * 10) / 10;
          it.y = Math.round(((Number(it.y) || 0) + dy) * 10) / 10;
          if (it.addType === "connector") {
            it.x2 = Math.round(((Number(it.x2) || 0) + dx) * 10) / 10;
            it.y2 = Math.round(((Number(it.y2) || 0) + dy) * 10) / 10;
            if (Array.isArray(it.waypoints)) it.waypoints = it.waypoints.map((p) => [Math.round((p[0] + dx) * 10) / 10, Math.round((p[1] + dy) * 10) / 10]);
            if (it.ctrlX != null) it.ctrlX = Math.round((Number(it.ctrlX) + dx) * 10) / 10;
            if (it.ctrlY != null) it.ctrlY = Math.round((Number(it.ctrlY) + dy) * 10) / 10;
          }
        } else if (it.isAiRegion) {
          it.rect.x += dx; it.rect.y += dy;
        } else {
          const bc = getBc(fig.id, id);
          bc.dx = (bc.dx || 0) + dx; bc.dy = (bc.dy || 0) + dy;
        }
      }
      commitChange();
      return;
    }

    // Single-key tool switches (blocked during IME composition or Alt combos)
    if (e.altKey || e.isComposing || e.keyCode === 229) return;
    if (code === "KeyV" || k === "v") setTool("select");
    else if (code === "KeyH" || k === "h") setTool(APP.tool === "pan" ? "select" : "pan");
    else if (code === "KeyP" || k === "p") activateFormatPainter(1);
    else if (code === "KeyR" || k === "r") setTool("shape");
    else if (code === "KeyT" || k === "t") setTool("text");
    else if (code === "KeyF" || k === "f") _cb.openMathModal(null);
    else if (code === "KeyC" || k === "c") _cb.openChartModal(null);
    else if (code === "KeyA" || k === "a") setTool("connector");
    else if (code === "KeyM" || k === "m") setTool("ai_region");
  });

  window.addEventListener("keyup", (e) => {
    if (e.code === "Space") _clearSpacePan();
  });
}
