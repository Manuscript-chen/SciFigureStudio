/* Mobile Touch Gestures: Two-Finger Pinch-to-Zoom & Pan, 450ms Long-Press Overlap Menu, Touch Double-Tap */

import { openChartModal } from "/js/chart-modal.js";
import { closeContextMenu, openContextMenu, updateFloatBar } from "/js/context-menu.js";
import { openMathModal } from "/js/math-modal.js";
import { APP, isLocked } from "/js/state.js";

const _touches = new Map();
let _pinchPrev = null;
let _longTimer = null;
let _longStart = null;
let _lastTap = { id: "", time: 0, x: 0, y: 0 };

let _cb = {
  clientToSvg: () => ({ x: 0, y: 0 }),
  applyCanvasTransform: () => {},
  openInlineTextEditor: () => {},
  cancelMoveDrag: () => {},
};

export function registerTouchCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

export function isMultiTouchActive() {
  return _touches.size >= 2 || APP.dragMode === "pinch";
}

export function clearLongPressTimer() {
  if (_longTimer) {
    clearTimeout(_longTimer);
    _longTimer = null;
  }
  _longStart = null;
}

export function checkTouchDoubleTap(e, item) {
  if (e.pointerType !== "touch" || !e.isPrimary || isMultiTouchActive()) return false;
  if (isLocked(item.id)) return false;
  const now = Date.now();
  const hit = (
    _lastTap.id === item.id
    && now - _lastTap.time < 340
    && Math.hypot(e.clientX - _lastTap.x, e.clientY - _lastTap.y) < 26
  );
  _lastTap = { id: item.id, time: now, x: e.clientX, y: e.clientY };
  if (!hit) return false;
  _lastTap.time = 0;
  clearLongPressTimer();
  if (item.kind === "text") {
    _cb.openInlineTextEditor(item);
    return true;
  }
  if (item.addType === "formula") {
    openMathModal(item);
    return true;
  }
  if (item.addType === "chart") {
    openChartModal(item);
    return true;
  }
  return false;
}

function _pairMetrics() {
  const pts = [..._touches.values()];
  if (pts.length < 2) return null;
  const a = pts[0], b = pts[1];
  return {
    mx: (a.x + b.x) / 2,
    my: (a.y + b.y) / 2,
    dist: Math.max(Math.hypot(b.x - a.x, b.y - a.y), 12),
  };
}

export function initTouchGestures() {
  const stage = document.getElementById("canvasStage");
  if (!stage) return;

  stage.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "touch") return;
    if (e.target.closest(".ai-drawer") || e.target.closest(".float-bar")) return;

    _touches.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (_touches.size >= 2) {
      clearLongPressTimer();
      closeContextMenu();
      _cb.cancelMoveDrag();
      APP.dragMode = "pinch";
      _pinchPrev = _pairMetrics();
      return;
    }

    // Single finger: arm 450ms long-press for overlap layer context menu
    if (APP.tool === "select" && !APP.compareOrig) {
      clearLongPressTimer();
      const sx = e.clientX, sy = e.clientY;
      _longStart = { x: sx, y: sy, id: e.pointerId };
      _longTimer = setTimeout(() => {
        _longTimer = null;
        if (!_longStart || _touches.size !== 1 || APP.dragMode === "pinch") return;
        _cb.cancelMoveDrag();
        APP.dragMode = "longpress";
        if (navigator.vibrate) navigator.vibrate(18);
        openContextMenu(sx, sy, _cb.clientToSvg(sx, sy));
      }, 450);
    }
  }, { capture: true });

  window.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "touch" || !_touches.has(e.pointerId)) return;
    _touches.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (_longStart && e.pointerId === _longStart.id) {
      if (Math.hypot(e.clientX - _longStart.x, e.clientY - _longStart.y) >= 8) {
        clearLongPressTimer();
      }
    }

    if (_touches.size >= 2 && _pinchPrev) {
      const cur = _pairMetrics();
      if (!cur) return;
      const ratio = cur.dist / _pinchPrev.dist;
      const nextZoom = Math.max(0.25, Math.min(3.5, APP.zoom * ratio));
      const actualRatio = nextZoom / APP.zoom;
      const rect = stage.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;

      // Zoom around the live two-finger midpoint + follow midpoint translation
      const dxMid = cur.mx - _pinchPrev.mx;
      const dyMid = cur.my - _pinchPrev.my;
      APP.panX = (APP.panX - (_pinchPrev.mx - cx)) * actualRatio + (_pinchPrev.mx - cx) + dxMid;
      APP.panY = (APP.panY - (_pinchPrev.my - cy)) * actualRatio + (_pinchPrev.my - cy) + dyMid;
      APP.zoom = nextZoom;

      _pinchPrev = cur;
      _cb.applyCanvasTransform();
      updateFloatBar();
    }
  }, { passive: true });

  function finishTouch(e) {
    if (e.pointerType !== "touch") return;
    _touches.delete(e.pointerId);
    if (_longStart && e.pointerId === _longStart.id) clearLongPressTimer();
    if (_touches.size < 2) {
      _pinchPrev = null;
      if (APP.dragMode === "pinch" && _touches.size === 0) {
        APP.dragMode = null;
      }
    }
    if (_touches.size === 0 && APP.dragMode === "longpress") {
      APP.dragMode = null;
    }
  }

  window.addEventListener("pointerup", finishTouch);
  window.addEventListener("pointercancel", finishTouch);
}
