/* Canvas Pointer Interactions: Snap Guides, Overlap Alt-Click Cycle, Right-Click Menu, Drag, Resize & IME Editor */

import { onAiRegionCreated } from "/js/ai-region-tools.js";
import { registerTransformOpsCallbacks } from "/js/canvas-transform-ops.js";
import { openChartModal } from "/js/chart-modal.js";
import { closeContextMenu, openContextMenu, updateFloatBar } from "/js/context-menu.js";
import { openMathModal } from "/js/math-modal.js";
import { addConnectorWaypointAt, clearConnectorGuides, registerConnectorEditCallbacks, snapConnectorEnd, snapConnectorStart } from "/js/connector-edit.js";
import { isPickSelectable, syncPickBar, togglePickMember } from "/js/pick-mode.js";
import { APP, commitChange, expandWithGroups, findItem, getBc, getCurFig, getScene, hexRgba, isLocked, pushHistory, showToast } from "/js/state.js";
import { composeTransform, renderCanvas } from "/js/svg-render.js";
import { buildConnectorItem, buildShapeItem, renderConnectorMarkup, renderShapeMarkup } from "/js/svg-shapes.js";
import { buildCustomTextboxItem } from "/js/textbox-wordart.js";
import { openInlineTextEditor } from "/js/text-inline-editor.js";
import { checkTouchDoubleTap, isMultiTouchActive } from "/js/touch-gestures.js";
export { closeInlineTextEditor, isInlineEditorOpen, openInlineTextEditor } from "/js/text-inline-editor.js";
export { startConnectorHandleDrag } from "/js/connector-edit.js";
import { applyBrushTo, duplicateSelected, hitTestStackAtPoint, setTool } from "/js/wps-commands.js";

let _renderSidebar = () => {};
let _toggleAiDrawer = () => {};
export function registerInteractionCallbacks(cbs) {
  if (cbs.renderSidebar) _renderSidebar = cbs.renderSidebar;
  if (cbs.toggleAiDrawer) _toggleAiDrawer = cbs.toggleAiDrawer;
}
export function clientToSvg(cx, cy) {
  const svg = document.getElementById("mainSvg");
  const r = svg.getBoundingClientRect();
  const vb = (svg.getAttribute("viewBox") || "0 0 900 540").split(/[\s,]+/).map(Number);
  return { x: (vb[0] || 0) + (cx - r.left) * ((vb[2] || 900) / Math.max(r.width, 1)), y: (vb[1] || 0) + (cy - r.top) * ((vb[3] || 540) / Math.max(r.height, 1)) };
}

export function computeSnap(movingIds, rawDdx, rawDdy) {
  const snapLayer = document.getElementById("snapGuidesLayer");
  if (snapLayer) snapLayer.innerHTML = "";
  if (!APP.snapEnabled) return { ddx: rawDdx, ddy: rawDdy };

  const moveSet = new Set(movingIds);
  let mx0 = Infinity, my0 = Infinity, mx1 = -Infinity, my1 = -Infinity;
  for (const id of movingIds) {
    const b = APP.bboxMap[id];
    if (!b) continue;
    mx0 = Math.min(mx0, b.x); my0 = Math.min(my0, b.y);
    mx1 = Math.max(mx1, b.x + b.width); my1 = Math.max(my1, b.y + b.height);
  }
  if (!Number.isFinite(mx0)) return { ddx: rawDdx, ddy: rawDdy };
  const bx0 = mx0 + rawDdx, bx1 = mx1 + rawDdx, bcx = (bx0 + bx1) / 2;
  const by0 = my0 + rawDdy, by1 = my1 + rawDdy, bcy = (by0 + by1) / 2;

  const THR = 5.5;
  let bestDx = null, bestSnapX = null, bestDy = null, bestSnapY = null;
  for (const [oid, ob] of Object.entries(APP.bboxMap)) {
    if (moveSet.has(oid) || ob.width < 4) continue;
    for (const tx of [ob.x, ob.x + ob.width / 2, ob.x + ob.width]) {
      for (const sx of [bx0, bcx, bx1]) {
        const d = tx - sx;
        if (Math.abs(d) <= THR && (bestDx === null || Math.abs(d) < Math.abs(bestDx))) { bestDx = d; bestSnapX = tx; }
      }
    }
    for (const ty of [ob.y, ob.y + ob.height / 2, ob.y + ob.height]) {
      for (const sy of [by0, bcy, by1]) {
        const d = ty - sy;
        if (Math.abs(d) <= THR && (bestDy === null || Math.abs(d) < Math.abs(bestDy))) { bestDy = d; bestSnapY = ty; }
      }
    }
  }
  const fig = getCurFig();
  const vw = fig?.width || 900, vh = fig?.height || 540;
  let guides = "";
  if (bestSnapX !== null) guides += `<line x1="${bestSnapX.toFixed(1)}" y1="0" x2="${bestSnapX.toFixed(1)}" y2="${vh}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  if (bestSnapY !== null) guides += `<line x1="0" y1="${bestSnapY.toFixed(1)}" x2="${vw}" y2="${bestSnapY.toFixed(1)}" stroke="#e11d48" stroke-width="1" stroke-dasharray="4 3"/>`;
  if (snapLayer && guides) snapLayer.innerHTML = guides;
  return { ddx: rawDdx + (bestDx || 0), ddy: rawDdy + (bestDy || 0) };
}

export function bindElementEvents(g, item) {
  g.addEventListener("mousemove", (e) => {
    if (APP.tool !== "select" || APP.dragMode) return;
    const tag = document.getElementById("hoverTag");
    if (!tag) return;
    const kn = { text: "文字", formula: "公式", asset3d: "3D件", plate: "底框", module: "元件", microplot: "微图", connector: "连线", region: "AI区" }[item.kind] || "元件";
    tag.textContent = `${item.label || item.text || "元件"} · ${kn}${isLocked(item.id) ? " · 已锁定" : ""}`;
    tag.style.left = `${e.clientX + 12}px`;
    tag.style.top = `${e.clientY - 26}px`;
    tag.style.display = "block";
  });
  g.addEventListener("mouseleave", () => {
    const tag = document.getElementById("hoverTag");
    if (tag) tag.style.display = "none";
  });

  g.addEventListener("dblclick", (e) => {
    if (APP.tool !== "select" || APP.spaceDown || isLocked(item.id)) return;
    if (item.addType === "connector") { e.stopPropagation(); addConnectorWaypointAt(item, e.clientX, e.clientY); return; }
    if (item.kind === "text" || item.addType === "shape") { e.stopPropagation(); openInlineTextEditor(item); }
    else if (item.addType === "formula") { e.stopPropagation(); openMathModal(item); }
    else if (item.addType === "chart") { e.stopPropagation(); openChartModal(item); }
  });

  g.addEventListener("pointerdown", (e) => {
    if (APP.compareOrig || APP.spaceDown || isMultiTouchActive()) return;
    if (e.pointerType === "touch" && !e.isPrimary) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    closeContextMenu();

    if (APP.brushMode > 0) { e.stopPropagation(); applyBrushTo(item.id); return; }
    if (APP.tool !== "select") return;
    // Big backdrop panels: let the stage start a marquee unless the panel is already selected
    if (g.classList.contains("is-backdrop") && !APP.selectedIds.includes(item.id) && !e.altKey) return;
    e.stopPropagation();
    const tag = document.getElementById("hoverTag");
    if (tag) tag.style.display = "none";
    if (checkTouchDoubleTap(e, item)) return;

    // Alt + Click without dragging cycles through overlapping layers underneath cursor!
    if (e.altKey) {
      const pt = clientToSvg(e.clientX, e.clientY);
      const stack = hitTestStackAtPoint(pt);
      const sx = e.clientX, sy = e.clientY;
      let dragged = false;
      const om = (ev) => {
        if (!dragged && Math.hypot(ev.clientX - sx, ev.clientY - sy) >= 4) {
          dragged = true;
          window.removeEventListener("pointermove", om);
          window.removeEventListener("pointerup", ou);
          if (!APP.selectedIds.includes(item.id)) APP.selectedIds = expandWithGroups([item.id]);
          if (!APP.selectedIds.some((id) => isLocked(id))) { duplicateSelected(false); startMoveDrag(ev); }
        }
      };
      const ou = () => {
        window.removeEventListener("pointermove", om);
        window.removeEventListener("pointerup", ou);
        if (!dragged && stack.length >= 2) {
          const curIdx = stack.indexOf(APP.selectedIds[0]);
          const nextId = stack[(curIdx + 1) % stack.length];
          APP.selectedIds = [nextId];
          renderCanvas(); _renderSidebar();
          const picked = findItem(nextId);
          showToast(`已穿透选中：${picked?.label || picked?.text || nextId}（${((curIdx + 1) % stack.length) + 1}/${stack.length}）`);
        }
      };
      window.addEventListener("pointermove", om);
      window.addEventListener("pointerup", ou);
      return;
    }

    if (APP.pickMode) {
      if (!isPickSelectable(item.id)) return;
      const wasSel = APP.selectedIds.includes(item.id);
      if (!wasSel) { togglePickMember(item.id); renderCanvas(); _renderSidebar(); syncPickBar(); }
      startMoveDrag(e, null, wasSel ? () => { togglePickMember(item.id); renderCanvas(); _renderSidebar(); syncPickBar(); } : null);
      return;
    }

    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      const grpIds = expandWithGroups([item.id]);
      const allIn = grpIds.every((gid) => APP.selectedIds.includes(gid));
      if (allIn) APP.selectedIds = APP.selectedIds.filter((sid) => !grpIds.includes(sid));
      else APP.selectedIds = Array.from(new Set([...APP.selectedIds, ...grpIds]));
      renderCanvas(); _renderSidebar(); return;
    }

    const wasMultiSelected = APP.selectedIds.length > 1 && APP.selectedIds.includes(item.id);
    if (!APP.selectedIds.includes(item.id)) {
      APP.selectedIds = expandWithGroups([item.id]);
      renderCanvas(); _renderSidebar();
    }
    if (APP.selectedIds.some((id) => isLocked(id))) return;
    startMoveDrag(e, wasMultiSelected ? item.id : null);
  });
}

let _activeMoveCancel = null;

export function cancelActiveMoveDrag() {
  if (_activeMoveCancel) _activeMoveCancel();
}

export function startMoveDrag(e, narrowClickId = null, onClickNoMove = null) {
  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) return;
  const startSvg = clientToSvg(e.clientX, e.clientY);
  const ids = APP.selectedIds.filter((id) => !isLocked(id, fig));
  if (!ids.length) return;

  const snap = ids.map((id) => {
    const it = findItem(id, fig);
    if (!it) return null;
    if (it.isAdded) return { id, kind: "added", it, x: Number(it.x) || 0, y: Number(it.y) || 0, x2: Number(it.x2) || 0, y2: Number(it.y2) || 0, wps: Array.isArray(it.waypoints) ? it.waypoints.map((p) => [...p]) : null };
    if (it.isAiRegion) return { id, kind: "reg", it, x: Number(it.rect.x) || 0, y: Number(it.rect.y) || 0 };
    const bc = getBc(fig.id, id);
    return { id, kind: "orig", bc, dx0: bc.dx || 0, dy0: bc.dy || 0, rawBb: APP.rawBboxMap[id] };
  }).filter(Boolean);

  let moved = false;
  APP.dragMode = "move";
  document.getElementById("floatBar")?.classList.remove("show");

  function onMove(ev) {
    if (isMultiTouchActive() || APP.dragMode !== "move") return;
    const pt = clientToSvg(ev.clientX, ev.clientY);
    const rdx = pt.x - startSvg.x, rdy = pt.y - startSvg.y;
    if (!moved && Math.hypot(rdx, rdy) < (ev.pointerType === "touch" ? 5 : 2)) return;
    if (!moved) { pushHistory(); moved = true; }
    const { ddx, ddy } = computeSnap(ids, rdx, rdy);
    for (const s of snap) {
      const node = document.querySelector(`.svg-atom[data-bid="${s.id}"]`);
      if (s.kind === "orig") {
        s.bc.dx = Math.round((s.dx0 + ddx) * 10) / 10;
        s.bc.dy = Math.round((s.dy0 + ddy) * 10) / 10;
        if (node) node.setAttribute("transform", composeTransform(s.rawBb, s.bc));
      } else if (s.kind === "added") {
        s.it.x = Math.round((s.x + ddx) * 10) / 10;
        s.it.y = Math.round((s.y + ddy) * 10) / 10;
        if (s.it.addType === "connector") { s.it.x2 = Math.round(s.x2 + ddx); s.it.y2 = Math.round(s.y2 + ddy); if (s.wps) s.it.waypoints = s.wps.map((p) => [Math.round(p[0] + ddx), Math.round(p[1] + ddy)]); }
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      } else if (s.kind === "reg") {
        s.it.rect.x = Math.round(s.x + ddx); s.it.rect.y = Math.round(s.y + ddy);
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      }
    }
    const selG = document.getElementById("selBoxG");
    if (selG) selG.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
  }
  function cleanup(commit) {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    window.removeEventListener("pointercancel", onCancel);
    _activeMoveCancel = null;
    const gl = document.getElementById("snapGuidesLayer");
    if (gl) gl.innerHTML = "";
    if (APP.dragMode === "move") APP.dragMode = null;
    if (commit && moved) commitChange();
    else if (!commit && moved) renderCanvas();
    else if (commit && !moved && onClickNoMove) onClickNoMove();
    else if (commit && !moved && narrowClickId) {
      const narrowed = expandWithGroups([narrowClickId]);
      if (narrowed.length !== APP.selectedIds.length) {
        APP.selectedIds = narrowed;
        renderCanvas();
        _renderSidebar();
      } else {
        updateFloatBar();
      }
    } else updateFloatBar();
  }
  function onUp() { cleanup(true); }
  function onCancel() { cleanup(false); }
  _activeMoveCancel = () => cleanup(false);
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
  window.addEventListener("pointercancel", onCancel);
}

export function initStageEvents() {
  const stage = document.getElementById("canvasStage");
  registerTransformOpsCallbacks({ clientToSvg, renderCanvas });
  registerConnectorEditCallbacks({ clientToSvg, renderCanvas });
  let suppressNextCtx = false;

  function beginPanDrag(ev, deferRightBtn = false) {
    const sx = ev.clientX, sy = ev.clientY, px0 = APP.panX, py0 = APP.panY;
    let active = !deferRightBtn;
    if (active) {
      ev.preventDefault();
      APP.dragMode = "pan";
      stage.classList.add("panning", "is-panning-active");
    }
    const om = (mv) => {
      const d = Math.hypot(mv.clientX - sx, mv.clientY - sy);
      if (!active) {
        if (d < 5) return;
        active = true;
        suppressNextCtx = true;
        APP.dragMode = "pan";
        stage.classList.add("panning", "is-panning-active");
        closeContextMenu();
      }
      APP.panX = px0 + (mv.clientX - sx);
      APP.panY = py0 + (mv.clientY - sy);
      applyCanvasTransform();
      updateFloatBar();
    };
    const ou = () => {
      window.removeEventListener("pointermove", om);
      window.removeEventListener("pointerup", ou);
      window.removeEventListener("pointercancel", ou);
      if (APP.dragMode === "pan") APP.dragMode = null;
      stage.classList.remove("is-panning-active");
      if (!APP.spaceDown) stage.classList.remove("panning");
    };
    window.addEventListener("pointermove", om);
    window.addEventListener("pointerup", ou);
    window.addEventListener("pointercancel", ou);
  }

  stage.addEventListener("contextmenu", (e) => {
    if (e.target.closest(".ai-drawer")) return;
    e.preventDefault();
    if (suppressNextCtx) { suppressNextCtx = false; return; }
    openContextMenu(e.clientX, e.clientY, clientToSvg(e.clientX, e.clientY));
  });

  stage.addEventListener("wheel", (e) => {
    if (e.target.closest(".ai-drawer")) return;
    e.preventDefault();
    closeContextMenu();
    if (e.shiftKey) {
      const delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
      APP.panX -= delta;
      applyCanvasTransform(); updateFloatBar();
      return;
    }
    if (e.altKey) {
      APP.panY -= e.deltaY;
      applyCanvasTransform(); updateFloatBar();
      return;
    }
    if (!e.ctrlKey && Math.abs(e.deltaX) > Math.abs(e.deltaY) * 1.4 && Math.abs(e.deltaX) > 2) {
      APP.panX -= e.deltaX;
      applyCanvasTransform(); updateFloatBar();
      return;
    }
    const f = e.deltaY < 0 ? 1.1 : 0.91;
    const nextZoom = Math.max(0.25, Math.min(4.0, APP.zoom * f));
    const ratio = nextZoom / APP.zoom;
    const rect = stage.getBoundingClientRect();
    const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
    APP.panX = (APP.panX - (e.clientX - cx)) * ratio + (e.clientX - cx);
    APP.panY = (APP.panY - (e.clientY - cy)) * ratio + (e.clientY - cy);
    APP.zoom = nextZoom;
    APP.userZoomed = true;
    applyCanvasTransform(); updateFloatBar();
  }, { passive: false });

  stage.addEventListener("pointerdown", (e) => {
    if (e.target.closest(".ai-drawer") || e.target.closest(".float-bar") || e.target.closest(".canvas-hud") || e.target.closest(".canvas-zoom-hud") || e.target.closest(".floating-dock")) return;
    if (isMultiTouchActive() || (e.pointerType === "touch" && !e.isPrimary)) return;
    if (e.button === 2 && e.pointerType === "mouse") {
      suppressNextCtx = false;
      beginPanDrag(e, true);
      return;
    }
    closeContextMenu();
    if (e.button === 1 || (e.button === 0 && (APP.spaceDown || APP.tool === "pan"))) {
      beginPanDrag(e, false);
      return;
    }
    if (e.button !== 0 || APP.compareOrig) return;
    const svg = document.getElementById("mainSvg");
    const fig = getCurFig();
    if (!fig) return;
    const sc = getScene(fig.id);
    const startPt = clientToSvg(e.clientX, e.clientY);

    if (APP.tool === "select") {
      const hitAtom = e.target.closest(".svg-atom");
      const backdrop = hitAtom && hitAtom.classList.contains("is-backdrop") ? hitAtom : null;
      if ((hitAtom && !backdrop) || e.target.closest(".sel-handle") || e.target.closest(".rot-handle") || e.target.closest(".conn-handle")) return;
      if (backdrop && APP.selectedIds.includes(backdrop.dataset.bid)) return;
      const additive = APP.pickMode || e.shiftKey || e.ctrlKey || e.metaKey;
      const baseSel = additive ? [...APP.selectedIds] : [];
      if (!additive && APP.selectedIds.length) { APP.selectedIds = []; renderCanvas(); _renderSidebar(); }
      // When zoomed in, left-dragging gray stage margin outside the paper pans smoothly
      if (e.pointerType === "mouse" && APP.zoom > 1.05 && !e.target.closest("#artboard")) {
        beginPanDrag(e, false);
        return;
      }
      // On touch screens, dragging empty canvas pans smoothly instead of drawing a tiny marquee
      if (e.pointerType === "touch") {
        const sx = e.clientX, sy = e.clientY, px0 = APP.panX, py0 = APP.panY;
        const om = (ev) => {
          if (isMultiTouchActive()) return;
          if (Math.hypot(ev.clientX - sx, ev.clientY - sy) < 6) return;
          APP.dragMode = "pan";
          APP.panX = px0 + (ev.clientX - sx);
          APP.panY = py0 + (ev.clientY - sy);
          applyCanvasTransform();
        };
        const ou = () => {
          window.removeEventListener("pointermove", om);
          window.removeEventListener("pointerup", ou);
          window.removeEventListener("pointercancel", ou);
          if (APP.dragMode === "pan") APP.dragMode = null;
        };
        window.addEventListener("pointermove", om);
        window.addEventListener("pointerup", ou);
        window.addEventListener("pointercancel", ou);
        return;
      }
      const draft = document.getElementById("draftLayer");
      let curPt = startPt, dragged = false;
      const om = (ev) => {
        curPt = clientToSvg(ev.clientX, ev.clientY);
        if (!dragged && Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y) < 5) return;
        dragged = true; APP.dragMode = "marquee";
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const w = Math.abs(curPt.x - startPt.x), h = Math.abs(curPt.y - startPt.y);
        if (draft) draft.innerHTML = `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="rgba(37,99,235,0.1)" stroke="#2563eb" stroke-width="1.2" stroke-dasharray="4 2"/>`;
      };
      const ou = () => {
        window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou);
        if (draft) draft.innerHTML = ""; APP.dragMode = null;
        if (!dragged) {
          if (backdrop && !APP.pickMode) { APP.selectedIds = expandWithGroups([backdrop.dataset.bid]); renderCanvas(); _renderSidebar(); }
          return;
        }
        const x0 = Math.min(startPt.x, curPt.x), y0 = Math.min(startPt.y, curPt.y);
        const x1 = Math.max(startPt.x, curPt.x), y1 = Math.max(startPt.y, curPt.y);
        const hits = [];
        for (const [id, b] of Object.entries(APP.bboxMap)) {
          if (isLocked(id, fig)) continue;
          const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
          if (!node || node.classList.contains("is-backdrop") || node.getAttribute("data-hidden") === "1") continue;
          if (b.x + b.width >= x0 && b.x <= x1 && b.y + b.height >= y0 && b.y <= y1) hits.push(id);
        }
        APP.selectedIds = Array.from(new Set([...baseSel, ...expandWithGroups(hits)]));
        renderCanvas(); _renderSidebar(); syncPickBar();
      };
      window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
      return;
    }

    if (!svg.contains(e.target)) return;
    e.preventDefault();

    if (APP.tool === "text") {
      APP.dragMode = "create";
      let curPt = startPt;
      const draft = document.getElementById("draftLayer");
      const om = (ev) => {
        curPt = clientToSvg(ev.clientX, ev.clientY);
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const w = Math.max(24, Math.abs(curPt.x - startPt.x)), h = Math.max(24, Math.abs(curPt.y - startPt.y));
        if (draft) draft.innerHTML = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="6" fill="rgba(255,255,255,0.9)" stroke="#2563eb" stroke-width="1.4" stroke-dasharray="4 3"/>`;
      };
      const ou = () => {
        window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou);
        APP.dragMode = null; if (draft) draft.innerHTML = "";
        const dragged = Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y) >= 16;
        const bw = dragged ? Math.max(72, Math.round(Math.abs(curPt.x - startPt.x))) : 156;
        const bh = dragged ? Math.max(32, Math.round(Math.abs(curPt.y - startPt.y))) : 38;
        const bx = dragged ? Math.round(Math.min(startPt.x, curPt.x)) : Math.round(startPt.x - bw / 2);
        const by = dragged ? Math.round(Math.min(startPt.y, curPt.y)) : Math.round(startPt.y - bh / 2);
        pushHistory();
        const item = buildCustomTextboxItem(bx, by, bw, bh);
        sc.addedItems.push(item);
        setTool("select"); APP.selectedIds = [item.id]; commitChange();
        setTimeout(() => openInlineTextEditor(item), 35);
      };
      window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
      return;
    }

    APP.dragMode = "create";
    const connStart = APP.tool === "connector" ? snapConnectorStart(startPt) : null;
    if (connStart) { startPt.x = connStart.x; startPt.y = connStart.y; }
    let curPt = startPt;
    const draft = document.getElementById("draftLayer");
    const om = (ev) => {
      curPt = clientToSvg(ev.clientX, ev.clientY);
      if (connStart) curPt = snapConnectorEnd(startPt, curPt, ev);
      const isSym = ["circle", "donut", "pie_wedge", "op_plus", "op_mul", "op_sigma", "no_symbol", "flow_sum", "star4", "star5", "star6"].includes(APP.activeShape);
      if (APP.tool === "shape" && (ev.shiftKey || isSym)) {
        const s = Math.max(Math.abs(curPt.x - startPt.x), Math.abs(curPt.y - startPt.y));
        curPt = { x: startPt.x + Math.sign(curPt.x - startPt.x || 1) * s, y: startPt.y + Math.sign(curPt.y - startPt.y || 1) * s };
      }
      if (!draft) return;
      if (APP.tool === "connector") {
        draft.innerHTML = `<g opacity="0.88">${renderConnectorMarkup(svg, buildConnectorItem("draft_c", startPt.x, startPt.y, curPt.x, curPt.y))}</g>`;
      } else if (APP.tool === "shape") {
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        draft.innerHTML = `<g opacity="0.88">${renderShapeMarkup(svg, buildShapeItem("draft_s", APP.activeShape, x, y, Math.max(12, Math.abs(curPt.x - startPt.x)), Math.max(12, Math.abs(curPt.y - startPt.y))))}</g>`;
      } else {
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        draft.innerHTML = `<rect x="${x}" y="${y}" width="${Math.abs(curPt.x - startPt.x)}" height="${Math.abs(curPt.y - startPt.y)}" rx="5" fill="${hexRgba("#0f766e", 0.1)}" stroke="#0f766e" stroke-width="1.6" stroke-dasharray="5 3"/>`;
      }
    };
    const ou = () => {
      window.removeEventListener("pointermove", om); window.removeEventListener("pointerup", ou);
      APP.dragMode = null; if (draft) draft.innerHTML = "";
      if (connStart) clearConnectorGuides();
      const dist = Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y);

      if (APP.tool === "shape" && dist < 10) {
        pushHistory();
        const nid = `add_shp_${Date.now().toString(36)}`;
        const isSq = ["circle", "donut", "pie_wedge", "op_plus", "op_mul", "op_sigma", "no_symbol", "flow_sum", "math_plus", "math_minus", "math_eq", "math_neq"].includes(APP.activeShape);
        const dw = isSq ? 64 : (APP.activeShape === "subfig_badge" ? 40 : (APP.activeShape === "table3" || APP.activeShape === "legend_strip" ? 210 : 128));
        const dh = isSq ? 64 : (APP.activeShape === "subfig_badge" ? 28 : (APP.activeShape === "table3" ? 96 : (APP.activeShape === "legend_strip" ? 30 : 72)));
        sc.addedItems.push(buildShapeItem(nid, APP.activeShape, startPt.x - dw / 2, startPt.y - dh / 2, dw, dh));
        setTool("select"); APP.selectedIds = [nid]; commitChange();
        return;
      }
      if (dist < 10) return;

      pushHistory();
      if (APP.tool === "connector") {
        const nid = `add_conn_${Date.now().toString(36)}`;
        const connItem = buildConnectorItem(nid, startPt.x, startPt.y, curPt.x, curPt.y);
        if (connStart?.portId) connItem.fromBind = { id: connStart.portId, side: connStart.side || "auto" };
        if (curPt?.portId) connItem.toBind = { id: curPt.portId, side: curPt.side || "auto" };
        sc.addedItems.push(connItem);
        setTool("select"); APP.selectedIds = [nid]; commitChange();
      } else if (APP.tool === "shape") {
        const nid = `add_shp_${Date.now().toString(36)}`;
        sc.addedItems.push(buildShapeItem(nid, APP.activeShape, Math.min(startPt.x, curPt.x), Math.min(startPt.y, curPt.y), Math.abs(curPt.x - startPt.x), Math.abs(curPt.y - startPt.y)));
        setTool("select"); APP.selectedIds = [nid]; commitChange();
      } else if (APP.tool === "ai_region") {
        const nid = `ai_reg_${Date.now().toString(36)}`;
        sc.aiRegions.push({
          id: nid, isAiRegion: true, kind: "region", label: `AI 圈选区 ${(sc.aiRegions || []).length + 1}`,
          rect: { x: Math.round(Math.min(startPt.x, curPt.x)), y: Math.round(Math.min(startPt.y, curPt.y)), w: Math.round(Math.abs(curPt.x - startPt.x)), h: Math.round(Math.abs(curPt.y - startPt.y)) },
        });
        setTool("select"); APP.selectedIds = [nid]; commitChange();
        setTimeout(() => onAiRegionCreated(), 40);
      }
    };
    window.addEventListener("pointermove", om); window.addEventListener("pointerup", ou);
  });
}

export function applyCanvasTransform() {
  const pan = document.getElementById("canvasPan");
  if (pan) pan.style.transform = `translate(${APP.panX.toFixed(1)}px, ${APP.panY.toFixed(1)}px) scale(${APP.zoom.toFixed(4)})`;
  const pct = Math.round(APP.zoom * 100);
  const zv = document.getElementById("zoomVal");
  if (zv) zv.textContent = `${pct}%`;
  const zr = document.getElementById("sbZoomRange");
  if (zr && document.activeElement !== zr) zr.value = String(Math.max(25, Math.min(350, pct)));
}

export function fitViewport() {
  const fig = getCurFig();
  const st = document.getElementById("canvasStage");
  if (!fig || !st) return;
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const pad = window.innerWidth <= 820 ? 20 : 44;
  APP.zoom = Math.max(0.2, Math.min((st.clientWidth - pad) / vw, (st.clientHeight - pad) / vh, 1.05));
  APP.panX = 0; APP.panY = 0;
  APP.userZoomed = false;
  applyCanvasTransform(); updateFloatBar();
}
