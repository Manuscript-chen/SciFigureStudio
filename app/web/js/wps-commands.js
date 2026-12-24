/* WPS Editing Commands: Format Painter, Z-Order, Explode Sub-Parts, Overlap Stack Hit-Test, Align, Group & Lock */

import {
  APP,
  commitChange,
  findItem,
  getBc,
  getCurFig,
  getScene,
  isLocked,
  pushHistory,
  showToast,
} from "/js/state.js";

export function exitFormatPainter() {
  APP.brushMode = 0;
  APP.brushStyle = null;
  document.getElementById("btnFormatPainter")?.classList.remove("active", "locked-brush");
  document.getElementById("canvasStage")?.classList.remove("tool-painter");
  document.getElementById("fpBanner")?.classList.remove("show");
}

export function setTool(tool) {
  if (tool !== "select") exitFormatPainter();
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

export function nudgeZOrder(idsOrMode, maybeMode) {
  const fig = getCurFig();
  const ids = typeof idsOrMode === "string" ? APP.selectedIds : (Array.isArray(idsOrMode) ? idsOrMode : APP.selectedIds);
  const mode = typeof idsOrMode === "string" ? idsOrMode : maybeMode;
  if (!fig || !ids.length || !mode) return;
  pushHistory();
  for (const id of ids) {
    const it = findItem(id, fig);
    if (!it || it.isAiRegion) continue;
    const target = it.isAdded ? it : getBc(fig.id, id);
    if (mode === "front") target.zOffset = 45;
    else if (mode === "back") target.zOffset = -45;
    else target.zOffset = (target.zOffset || 0) + (mode === "up" ? 2 : -2);
  }
  commitChange();
  showToast({ front: "已置顶", up: "已上移一层", down: "已下移一层", back: "已置底" }[mode] || "已调整层级");
}

function collectAtomicChildren(rootG) {
  const out = [];
  const ATOM_TAGS = new Set(["rect", "path", "polygon", "circle", "ellipse", "line", "polyline", "text", "image"]);
  function walk(node) {
    for (const ch of Array.from(node.children || [])) {
      const tag = ch.tagName.toLowerCase();
      if (["defs", "title", "desc", "metadata", "style", "clippath", "mask", "lineargradient", "radialgradient", "filter", "marker"].includes(tag)) continue;
      if (ch.getAttribute("data-hit-pad") === "1" || ch.getAttribute("display") === "none") continue;
      if (ATOM_TAGS.has(tag)) out.push(ch);
      else if (tag === "g" || tag === "svg") walk(ch);
    }
  }
  walk(rootG);
  return out;
}

export function canExplodeBlock(id) {
  const fig = getCurFig();
  if (!fig || !id) return false;
  const it = findItem(id, fig);
  if (!it || it.isAiRegion || it.kind === "text") return false;
  if (it.addType === "shape" && String(it.innerText || it.text || "").trim()) return true;
  const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
  if (!node) return false;
  return collectAtomicChildren(node).length >= 2;
}

export function explodeSelectedBlock(id = APP.selectedIds[0]) {
  const fig = getCurFig();
  if (!fig || !id) return false;
  const it = findItem(id, fig);
  if (!it || it.isAiRegion || isLocked(id, fig)) {
    showToast("当前对象不支持打散或已锁定");
    return false;
  }
  const sc = getScene(fig.id);
  // Shape with inner text -> split into standalone editable shape + standalone editable textbox!
  if (it.addType === "shape" && String(it.innerText || it.text || "").trim()) {
    const txt = String(it.innerText || it.text || "").trim();
    const nid = `exp_txt_${Date.now().toString(36)}`;
    pushHistory();
    it.innerText = "";
    it.text = "";
    sc.addedItems.push({
      id: nid, isAdded: true, addType: "text", kind: "text", label: txt.slice(0, 14),
      x: Math.round((it.x || 0) + 4), y: Math.round((it.y || 0) + Math.max(2, ((it.h || 40) - 24) / 2)),
      w: Math.max(40, Math.round((it.w || 120) - 8)), h: Math.max(24, Math.min(it.h || 40, 32)),
      text: txt, fontFamily: "Noto Sans SC, Microsoft YaHei, sans-serif",
      fontSize: it.fontSize || 12.5, bold: Boolean(it.bold), italic: false, underline: false,
      textAlign: "middle", valign: "middle", colorHex: it.textColor || "#111827", whiteHalo: false,
      boxFill: "", boxStroke: "", rx: 4, rotate: it.rotate || 0, zOffset: (it.zOffset || 10) + 2, locked: false,
    });
    APP.selectedIds = [nid];
    commitChange();
    showToast("已将图形与文字拆分为 2 个独立元件（Ctrl+Z 可复原）");
    return true;
  }

  const svg = document.getElementById("mainSvg");
  const rootG = document.querySelector(`.svg-atom[data-bid="${id}"]`);
  if (!svg || !rootG) return false;
  const children = collectAtomicChildren(rootG);
  if (children.length < 2) {
    showToast("该对象已是最小单件，无需打散");
    return false;
  }

  const rctm = svg.getCTM();
  const baseZ = ((it.isAdded ? it.zOffset : sc.blocks[id]?.zOffset) || 0) + 1;
  const createdIds = [];
  const ser = new XMLSerializer();
  const defsHtml = Array.from(rootG.querySelectorAll("defs")).map((d) => ser.serializeToString(d)).join("");

  pushHistory();
  children.slice(0, 120).forEach((ch, idx) => {
    let bb = null;
    try { bb = ch.getBBox(); } catch (err) { bb = null; }
    if (!bb || (bb.width < 0.8 && bb.height < 0.8)) return;
    const tag = ch.tagName.toLowerCase();
    const ctm = ch.getCTM();
    let matrixAttr = "";
    let rx = bb.x, ry = bb.y, rw = bb.width, rh = bb.height;
    if (rctm && ctm) {
      const m = rctm.inverse().multiply(ctm);
      const isIdentity = Math.abs(m.a - 1) < 1e-4 && Math.abs(m.b) < 1e-4 && Math.abs(m.c) < 1e-4 && Math.abs(m.d - 1) < 1e-4 && Math.abs(m.e) < 0.05 && Math.abs(m.f) < 0.05;
      if (!isIdentity) matrixAttr = `matrix(${m.a.toFixed(4)} ${m.b.toFixed(4)} ${m.c.toFixed(4)} ${m.d.toFixed(4)} ${m.e.toFixed(2)} ${m.f.toFixed(2)})`;
      const pt = (px, py) => ({ x: m.a * px + m.c * py + m.e, y: m.b * px + m.d * py + m.f });
      const pts = [pt(bb.x, bb.y), pt(bb.x + bb.width, bb.y), pt(bb.x, bb.y + bb.height), pt(bb.x + bb.width, bb.y + bb.height)];
      const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
      rx = Math.min(...xs); ry = Math.min(...ys);
      rw = Math.max(...xs) - rx; rh = Math.max(...ys) - ry;
    }

    if (tag === "text") {
      const txt = (ch.textContent || "").trim();
      if (!txt) return;
      const cs = getComputedStyle(ch);
      const nid = `exp_txt_${Date.now().toString(36)}_${idx}`;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "text", kind: "text", label: txt.slice(0, 14),
        x: Math.round(rx - 4), y: Math.round(ry - 2), w: Math.round(rw + 10), h: Math.round(rh + 4),
        text: txt, fontFamily: ch.getAttribute("font-family") || "Noto Sans SC, Microsoft YaHei, sans-serif",
        fontSize: parseFloat(ch.getAttribute("font-size") || cs.fontSize || "12") || 12,
        bold: parseInt(ch.getAttribute("font-weight") || cs.fontWeight || "400", 10) >= 600,
        italic: (ch.getAttribute("font-style") || "") === "italic",
        underline: false, textAlign: "middle",
        colorHex: ch.getAttribute("fill") || "#0f172a", whiteHalo: false,
        boxFill: "", boxStroke: "", rx: 4, rotate: 0, zOffset: baseZ + 2, locked: false,
      });
      createdIds.push(nid);
      return;
    }

    const clone = ch.cloneNode(true);
    clone.removeAttribute("transform");
    const inner = ser.serializeToString(clone);
    const needDefs = defsHtml && inner.includes("url(#") ? defsHtml : "";
    const wrapped = matrixAttr ? `${needDefs}<g transform="${matrixAttr}">${inner}</g>` : `${needDefs}${inner}`;
    const nid = `exp_part_${Date.now().toString(36)}_${idx}`;
    const tagZh = { rect: "小框", path: "路径", polygon: "多边形", circle: "圆点", ellipse: "椭圆", line: "线段", polyline: "折线", image: "图片" }[tag] || "零件";
    sc.addedItems.push({
      id: nid, isAdded: true, addType: "raw_svg",
      kind: tag === "line" || tag === "polyline" ? "connector" : "module",
      label: `${(it.label || "模块").slice(0, 8)}·${tagZh}${idx + 1}`,
      svgMarkup: wrapped,
      origX: Math.round(rx * 10) / 10, origY: Math.round(ry * 10) / 10,
      origW: Math.max(4, Math.round(rw * 10) / 10), origH: Math.max(4, Math.round(rh * 10) / 10),
      x: Math.round(rx * 10) / 10, y: Math.round(ry * 10) / 10,
      w: Math.max(4, Math.round(rw * 10) / 10), h: Math.max(4, Math.round(rh * 10) / 10),
      scale: 1, opacity: null, colorHex: "", fillHex: "", strokeHex: "", fillOpacity: null,
      zOffset: baseZ, locked: false,
    });
    createdIds.push(nid);
  });

  if (!createdIds.length) return false;
  if (it.isAdded) sc.addedItems = sc.addedItems.filter((x) => x.id !== id);
  else getBc(fig.id, id).hidden = true;
  APP.selectedIds = [createdIds[0]];
  commitChange();
  showToast(`已打散为 ${createdIds.length} 个独立小零件（Ctrl+Z 可复原）`);
  return true;
}

export function alignDistributeSelected(mode) {
  const fig = getCurFig();
  if (!fig || APP.selectedIds.length < 2) return;
  const list = APP.selectedIds.filter((id) => !isLocked(id, fig) && APP.bboxMap[id]).map((id) => ({ id, it: findItem(id, fig), b: APP.bboxMap[id] }));
  if (list.length < 2) return;
  pushHistory();
  const moveBy = (rec, dx, dy) => {
    if (rec.it.isAdded) {
      rec.it.x = Math.round(rec.it.x + dx); rec.it.y = Math.round(rec.it.y + dy);
      if (rec.it.addType === "connector") { rec.it.x2 = Math.round(rec.it.x2 + dx); rec.it.y2 = Math.round(rec.it.y2 + dy); }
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
      cp.x += d; cp.y += d; if (cp.addType === "connector") { cp.x2 += d; cp.y2 += d; }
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
  for (const id of unlocked) {
    const it = findItem(id, fig);
    if (!it) continue;
    if (it.isAdded) sc.addedItems = sc.addedItems.filter((x) => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = sc.aiRegions.filter((x) => x.id !== id); delete sc.blocks[id]; }
    else getBc(fig.id, id).hidden = true;
  }
  APP.selectedIds = [];
  commitChange(); showToast("已删除");
}
