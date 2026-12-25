/* WPS Editing Commands: Format Painter, Z-Order, Explode Sub-Parts, Overlap Stack Hit-Test, Align, Group & Lock */

import {
  APP,
  commitChange,
  findItem,
  getBc,
  getCurFig,
  getScene,
  groupMemberIds,
  isLocked,
  pushHistory,
  showToast,
} from "/js/state.js";
import { reindexPanels } from "/js/panel-layout-ops.js";
export { canExplodeBlock, explodeSelectedBlock } from "/js/svg-explode.js";

export function translateConnectorItem(it, dx, dy) {
  it.x = Math.round(((Number(it.x) || 0) + dx) * 10) / 10;
  it.y = Math.round(((Number(it.y) || 0) + dy) * 10) / 10;
  it.x2 = Math.round(((Number(it.x2) || 0) + dx) * 10) / 10;
  it.y2 = Math.round(((Number(it.y2) || 0) + dy) * 10) / 10;
  if (Array.isArray(it.waypoints)) {
    it.waypoints = it.waypoints.map((p) => [Math.round((Number(p[0]) + dx) * 10) / 10, Math.round((Number(p[1]) + dy) * 10) / 10]);
  }
  if (it.ctrlX != null) it.ctrlX = Math.round((Number(it.ctrlX) + dx) * 10) / 10;
  if (it.ctrlY != null) it.ctrlY = Math.round((Number(it.ctrlY) + dy) * 10) / 10;
}

export function pruneSceneGroups(sc, fig = getCurFig()) {
  if (!sc || !Array.isArray(sc.groups)) return;
  const live = new Set();
  for (const b of (fig?.blocks || [])) {
    if (!sc.blocks?.[b.id]?.hidden) live.add(b.id);
  }
  for (const a of (sc.addedItems || [])) {
    if (!a.hidden) live.add(a.id);
  }
  sc.groups = sc.groups
    .map((g) => ({ ...g, memberIds: groupMemberIds(g).filter((id) => live.has(id)) }))
    .filter((g) => g.memberIds.length >= 2);
}

export function exitFormatPainter() {
  APP.brushMode = 0;
  APP.brushStyle = null;
  document.getElementById("btnFormatPainter")?.classList.remove("active", "locked-brush");
  document.getElementById("canvasStage")?.classList.remove("tool-painter");
  document.getElementById("fpBanner")?.classList.remove("show");
}

export function setTool(tool) {
  if (tool !== "select") {
    exitFormatPainter();
    document.getElementById("onboardCard")?.classList.add("is-hidden");
  }
  APP.tool = tool;
  document.querySelectorAll("[data-tool]").forEach((b) => b.classList.toggle("active", b.dataset.tool === tool));
  document.querySelectorAll("[data-mtool]").forEach((b) => b.classList.toggle("active", b.dataset.mtool === tool));
  document.getElementById("btnShapeTool")?.classList.toggle("active", tool === "shape");
  document.getElementById("btnTextboxMenu")?.classList.toggle("active", tool === "text");
  document.getElementById("btnConnTool")?.classList.toggle("active", tool === "connector");
  document.getElementById("mBtnShape")?.classList.toggle("active", tool === "shape");
  document.getElementById("mBtnConn")?.classList.toggle("active", tool === "connector");
  const st = document.getElementById("canvasStage");
  st?.classList.toggle("tool-crosshair", ["shape", "connector", "ai_region"].includes(tool));
  st?.classList.toggle("tool-text", tool === "text");
  st?.classList.toggle("tool-pan", tool === "pan");
}

export function captureBrushStyle(id) {
  const fig = getCurFig();
  if (!fig) return null;
  const it = findItem(id, fig);
  if (!it) return null;
  const src = it.isAdded ? it : getBc(fig.id, id);
  return {
    kind: it.kind,
    colorHex: src.colorHex || "", strokeHex: src.strokeHex || "", fillHex: src.fillHex || "",
    fillOpacity: src.fillOpacity, rx: src.rx, strokeWidth: src.strokeWidth || 0,
    strokeDash: src.strokeDash || "", startMarker: src.startMarker || "keep", endMarker: src.endMarker || "keep",
    fontFamily: src.fontFamily || "", bold: src.bold ?? src.boldToggle, italic: src.italic ?? src.italicToggle,
    whiteHalo: Boolean(src.whiteHalo), styleId: src.styleId || "keep",
  };
}

export function applyBrushTo(id) {
  if (!APP.brushStyle || isLocked(id)) { showToast("该元素已锁定"); return; }
  const fig = getCurFig();
  const it = findItem(id, fig);
  if (!it) return;
  const st = APP.brushStyle;
  pushHistory();
  if (it.isAdded) {
    if (st.colorHex) it.colorHex = st.colorHex;
    if (st.strokeHex) it.strokeHex = st.strokeHex;
    if (st.fillHex) it.fillHex = st.fillHex;
    if (st.fillOpacity != null) it.fillOpacity = st.fillOpacity;
    if (st.strokeWidth) it.strokeWidth = st.strokeWidth;
    if (st.strokeDash) it.strokeDash = st.strokeDash;
    if (st.startMarker !== "keep") it.startMarker = st.startMarker;
    if (st.endMarker !== "keep") it.endMarker = st.endMarker;
    if (st.fontFamily) it.fontFamily = st.fontFamily;
    if (st.bold != null) it.bold = Boolean(st.bold);
    if (st.italic != null) it.italic = Boolean(st.italic);
    it.whiteHalo = st.whiteHalo;
  } else {
    const bc = getBc(fig.id, id);
    if (st.colorHex) bc.colorHex = st.colorHex;
    if (st.strokeHex) bc.strokeHex = st.strokeHex;
    if (st.fillOpacity != null) bc.fillOpacity = st.fillOpacity;
    if (st.strokeWidth) bc.strokeWidth = st.strokeWidth;
    if (st.strokeDash) bc.strokeDash = st.strokeDash;
    if (st.startMarker !== "keep") bc.startMarker = st.startMarker;
    if (st.endMarker !== "keep") bc.endMarker = st.endMarker;
    if (st.fontFamily) bc.fontFamily = st.fontFamily;
    if (st.bold != null) bc.boldToggle = Boolean(st.bold);
    if (st.italic != null) bc.italicToggle = Boolean(st.italic);
    bc.whiteHalo = st.whiteHalo;
    if (st.styleId && st.styleId !== "keep" && it.kind === st.kind) bc.styleId = st.styleId;
  }
  if (APP.brushMode === 1) exitFormatPainter();
  commitChange();
  showToast("已刷入样式");
}

export function activateFormatPainter(mode) {
  if (!APP.selectedIds.length) { showToast("请先选中一个源元素"); return; }
  APP.brushStyle = captureBrushStyle(APP.selectedIds[0]);
  if (!APP.brushStyle) return;
  setTool("select");
  APP.brushMode = mode;
  const btn = document.getElementById("btnFormatPainter");
  btn?.classList.toggle("active", mode === 1);
  btn?.classList.toggle("locked-brush", mode === 2);
  document.getElementById("canvasStage")?.classList.add("tool-painter");
  const banner = document.getElementById("fpBanner");
  if (banner) {
    banner.textContent = mode === 2 ? "格式刷已锁定（连续刷样式，Esc 退出）" : "格式刷已激活（点击目标刷样式）";
    banner.classList.add("show");
  }
}

export function hitTestStackAtPoint(svgPt) {
  const hits = [];
  const order = APP.stackOrder || Object.keys(APP.bboxMap);
  for (const id of order) {
    const b = APP.bboxMap[id];
    if (!b || b.width <= 0 || b.height <= 0) continue;
    const pad = b.width < 12 || b.height < 12 ? 5 : 2;
    if (svgPt.x >= b.x - pad && svgPt.x <= b.x + b.width + pad && svgPt.y >= b.y - pad && svgPt.y <= b.y + b.height + pad) {
      hits.push(id);
    }
  }
  return hits;
}

function _boxesOverlap(a, b) {
  if (!a || !b) return false;
  return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
}

// Reorders a bottom-to-top stack in place. "up"/"down" jump past the nearest overlapping neighbour so the change is visible.
function _reorderStack(list, isSel, mode) {
  const before = list.map((x) => x.id).join("|");
  if (mode === "front" || mode === "back") {
    const picked = list.filter(isSel), rest = list.filter((x) => !isSel(x));
    list.splice(0, list.length, ...(mode === "front" ? [...rest, ...picked] : [...picked, ...rest]));
  } else {
    const up = mode === "up";
    const picks = list.filter(isSel);
    if (up) picks.reverse();
    for (const me of picks) {
      const i = list.indexOf(me);
      const myBox = APP.bboxMap[me.id];
      let target = -1;
      for (let j = up ? i + 1 : i - 1; up ? j < list.length : j >= 0; j += up ? 1 : -1) {
        if (isSel(list[j])) break;
        if (target < 0) target = j;
        if (_boxesOverlap(myBox, APP.bboxMap[list[j].id])) { target = j; break; }
      }
      if (target < 0) continue;
      list.splice(i, 1);
      list.splice(target, 0, me);
    }
  }
  return list.map((x) => x.id).join("|") !== before;
}

export function nudgeZOrder(idsOrMode, maybeMode) {
  const fig = getCurFig();
  const ids = typeof idsOrMode === "string" ? APP.selectedIds : (Array.isArray(idsOrMode) ? idsOrMode : APP.selectedIds);
  const mode = typeof idsOrMode === "string" ? idsOrMode : maybeMode;
  if (!fig || !ids.length || !mode) return;
  const sel = new Set(ids.filter((id) => !isLocked(id, fig)));
  if (!sel.size) { showToast("选中对象已锁定"); return; }
  const sc = getScene(fig.id);
  pushHistory();
  const added = (sc.addedItems || []).map((it, i) => ({ it, i }))
    .sort((a, b) => ((a.it.zOffset || 0) - (b.it.zOffset || 0)) || (a.i - b.i)).map((x) => x.it);
  let addedChanged = _reorderStack(added, (it) => sel.has(it.id), mode);
  if (addedChanged) {
    const negCount = added.filter((it) => Number(it.zOffset || 0) < 0).length;
    added.forEach((it, k) => {
      it.zOffset = k < negCount ? -(negCount - k) : Math.round((k - negCount) * 100) / 10000;
    });
  }
  // Allow sending added shapes/backdrops directly behind original SVG blocks (#underAtomsLayer, zOffset < 0)
  const hasOrigOverlap = (fig.blocks || []).some((b) => !sc.blocks?.[b.id]?.hidden && [...sel].some((sid) => _boxesOverlap(APP.bboxMap[sid], APP.bboxMap[b.id])));
  if ((mode === "back" || (!addedChanged && mode === "down")) && hasOrigOverlap) {
    let crossed = false;
    for (const it of (sc.addedItems || [])) {
      if (sel.has(it.id) && Number(it.zOffset || 0) >= 0) {
        it.zOffset = -10;
        crossed = true;
      }
    }
    if (crossed) addedChanged = true;
  } else if ((mode === "front" || (!addedChanged && mode === "up")) && [...sel].some((sid) => {
    const it = (sc.addedItems || []).find((x) => x.id === sid);
    return it && Number(it.zOffset || 0) < 0;
  })) {
    for (const it of (sc.addedItems || [])) {
      if (sel.has(it.id) && Number(it.zOffset || 0) < 0) it.zOffset = mode === "front" ? 45 : 1;
    }
    addedChanged = true;
  }
  const rank = (b) => (b.kind === "plate" ? 0 : (b.kind === "text" || b.kind === "formula" ? 200 : 100));
  const blocks = (fig.blocks || []).map((b, i) => ({ b, i }))
    .sort((a, c) => ((rank(a.b) + (sc.blocks[a.b.id]?.zOffset || 0) * 10) - (rank(c.b) + (sc.blocks[c.b.id]?.zOffset || 0) * 10)) || (a.i - c.i))
    .map((x) => x.b);
  const blocksChanged = _reorderStack(blocks, (b) => sel.has(b.id), mode);
  if (blocksChanged) blocks.forEach((b, k) => { getBc(fig.id, b.id).zOffset = (k - rank(b)) / 10; });
  for (const id of sel) {
    const reg = (sc.aiRegions || []).find((r) => r.id === id);
    if (reg) getBc(fig.id, id).zOffset = mode === "front" || mode === "up" ? 45 : -45;
  }
  if (!addedChanged && !blocksChanged) {
    showToast(mode === "up" || mode === "front" ? "已经在最上层了" : "已经在最底层了");
    return;
  }
  commitChange();
  showToast({ front: "已置顶", up: "已上移一层", down: "已下移一层", back: "已置底" }[mode] || "已调整层级");
}

export function alignDistributeSelected(mode) {
  const fig = getCurFig();
  if (!fig || APP.selectedIds.length < 2) return;
  const list = APP.selectedIds.filter((id) => !isLocked(id, fig) && APP.bboxMap[id]).map((id) => ({ id, it: findItem(id, fig), b: APP.bboxMap[id] }));
  if (list.length < 2) return;
  pushHistory();
  const moveBy = (rec, dx, dy) => {
    if (rec.it.isAdded) {
      if (rec.it.addType === "connector") translateConnectorItem(rec.it, dx, dy);
      else { rec.it.x = Math.round((rec.it.x + dx) * 10) / 10; rec.it.y = Math.round((rec.it.y + dy) * 10) / 10; }
    } else if (!rec.it.isAiRegion) {
      const bc = getBc(fig.id, rec.id);
      bc.dx = Math.round(((bc.dx || 0) + dx) * 10) / 10;
      bc.dy = Math.round(((bc.dy || 0) + dy) * 10) / 10;
    }
  };
  if (mode === "left") { const ref = Math.min(...list.map((r) => r.b.x)); list.forEach((r) => moveBy(r, ref - r.b.x, 0)); }
  else if (mode === "right") { const ref = Math.max(...list.map((r) => r.b.x + r.b.width)); list.forEach((r) => moveBy(r, ref - (r.b.x + r.b.width), 0)); }
  else if (mode === "hcenter") { const ref = list.reduce((s, r) => s + r.b.x + r.b.width / 2, 0) / list.length; list.forEach((r) => moveBy(r, ref - (r.b.x + r.b.width / 2), 0)); }
  else if (mode === "top") { const ref = Math.min(...list.map((r) => r.b.y)); list.forEach((r) => moveBy(r, 0, ref - r.b.y)); }
  else if (mode === "bottom") { const ref = Math.max(...list.map((r) => r.b.y + r.b.height)); list.forEach((r) => moveBy(r, 0, ref - (r.b.y + r.b.height))); }
  else if (mode === "vcenter") { const ref = list.reduce((s, r) => s + r.b.y + r.b.height / 2, 0) / list.length; list.forEach((r) => moveBy(r, 0, ref - (r.b.y + r.b.height / 2))); }
  else if (mode === "distribute_h" && list.length >= 3) {
    list.sort((a, b) => a.b.x - b.b.x);
    const x0 = list[0].b.x, x1 = list[list.length - 1].b.x + list[list.length - 1].b.width;
    const gap = (x1 - x0 - list.reduce((s, r) => s + r.b.width, 0)) / (list.length - 1);
    let cx = x0; list.forEach((r) => { moveBy(r, cx - r.b.x, 0); cx += r.b.width + gap; });
  } else if (mode === "distribute_v" && list.length >= 3) {
    list.sort((a, b) => a.b.y - b.b.y);
    const y0 = list[0].b.y, y1 = list[list.length - 1].b.y + list[list.length - 1].b.height;
    const gap = (y1 - y0 - list.reduce((s, r) => s + r.b.height, 0)) / (list.length - 1);
    let cy = y0; list.forEach((r) => { moveBy(r, 0, cy - r.b.y); cy += r.b.height + gap; });
  }
  commitChange(); showToast("已完成对齐与分布");
}

export function groupSelected() {
  if (APP.selectedIds.length < 2) { showToast("请先多选 2 个以上元素"); return; }
  pushHistory();
  const sc = getScene();
  const gid = `grp_${Date.now().toString(36)}`;
  sc.groups = (sc.groups || []).filter((g) => !g.memberIds.some((m) => APP.selectedIds.includes(m)));
  sc.groups.push({ id: gid, name: `组合 ${sc.groups.length + 1}`, memberIds: [...APP.selectedIds] });
  commitChange(); showToast(`已成组（${APP.selectedIds.length} 项）`);
}

export function ungroupSelected() {
  const sc = getScene();
  const before = (sc.groups || []).length;
  pushHistory();
  sc.groups = (sc.groups || []).filter((g) => !g.memberIds.some((m) => APP.selectedIds.includes(m)));
  if (sc.groups.length < before) { commitChange(); showToast("已取消组合"); }
}

export function toggleLockSelected() {
  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) return;
  pushHistory();
  const nextLock = !APP.selectedIds.every((id) => isLocked(id, fig));
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig);
    if (!it) continue;
    if (it.isAdded) it.locked = nextLock;
    else if (!it.isAiRegion) getBc(fig.id, id).locked = nextLock;
  }
  commitChange();
  showToast(nextLock ? "已锁定" : "已解锁");
}

export function duplicateSelected(offset = true) {
  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) return;
  const sc = getScene(fig.id);
  const newIds = [];
  pushHistory();
  for (const id of APP.selectedIds) {
    const it = findItem(id, fig);
    if (!it) continue;
    const d = offset ? 18 : 0;
    if (it.isAdded) {
      const cp = JSON.parse(JSON.stringify(it));
      cp.id = `add_cp_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 5)}`;
      if (cp.addType === "connector") translateConnectorItem(cp, d, d);
      else { cp.x += d; cp.y += d; }
      cp.locked = false;
      sc.addedItems.push(cp); newIds.push(cp.id);
    } else if (it.kind === "text") {
      const bb = APP.bboxMap[id] || { x: 200, y: 200, height: 24 };
      const bc = getBc(fig.id, id);
      const nid = `add_txt_${Date.now().toString(36)}`;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "text", kind: "text", label: (bc.textEdit || it.label).slice(0, 14),
        x: Math.round(bb.x + d), y: Math.round(bb.y + d), w: Math.round((bb.width || 120) + 16), h: Math.round((bb.height || 24) + 8),
        text: bc.textEdit ?? (it.origText || it.label),
        fontFamily: bc.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif", fontSize: 13, bold: Boolean(bc.boldToggle),
        textAlign: "middle", colorHex: bc.colorHex || "#0f172a", whiteHalo: Boolean(bc.whiteHalo), locked: false,
      });
      newIds.push(nid);
    } else if (it.svg) {
      const bb = APP.bboxMap[id] || APP.rawBboxMap[id] || { x: 140, y: 140, width: 120, height: 80 };
      const rbb = APP.rawBboxMap[id] || bb;
      const bc = getBc(fig.id, id);
      const nid = `add_vec_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 5)}`;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "raw_svg", kind: it.kind || "module",
        label: (it.label || "复制元件").slice(0, 24),
        x: Math.round((bb.x + d) * 10) / 10, y: Math.round((bb.y + d) * 10) / 10,
        w: Math.max(12, Math.round(bb.width * 10) / 10), h: Math.max(12, Math.round(bb.height * 10) / 10),
        rawViewBox: `${rbb.x.toFixed(1)} ${rbb.y.toFixed(1)} ${Math.max(1, rbb.width).toFixed(1)} ${Math.max(1, rbb.height).toFixed(1)}`,
        svgMarkup: it.svg, colorHex: bc.colorHex || "", strokeHex: bc.strokeHex || "",
        fillOpacity: bc.fillOpacity, rotate: bc.rotate || 0, zOffset: 18, locked: false,
      });
      newIds.push(nid);
    }
  }
  if (newIds.length) { APP.selectedIds = newIds; commitChange(); if (offset) showToast(`已复制 ${newIds.length} 项`); }
}

export function deleteSelected() {
  const fig = getCurFig();
  if (!fig || !APP.selectedIds.length) return;
  const sc = getScene(fig.id);
  const unlocked = APP.selectedIds.filter((id) => !isLocked(id, fig));
  if (!unlocked.length) { showToast("选中对象已锁定"); return; }
  pushHistory();
  let touchedPanel = false;
  for (const id of unlocked) {
    const it = findItem(id, fig);
    if (!it) continue;
    if (it.isPanelContainer || it.isPanelLabel) touchedPanel = true;
    if (it.isAdded) sc.addedItems = sc.addedItems.filter((x) => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = sc.aiRegions.filter((x) => x.id !== id); delete sc.blocks[id]; }
    else getBc(fig.id, id).hidden = true;
  }
  if (touchedPanel) reindexPanels(sc);
  pruneSceneGroups(sc, fig);
  APP.selectedIds = [];
  commitChange(); showToast("已删除");
}
