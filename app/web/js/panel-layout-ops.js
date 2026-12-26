/* Multi-Panel Container Geometry, Auto a/b/c Re-Indexing, Content Fitting & Unified Caption Rendering */

import { setStyleProfile } from "/js/ai-config-ui.js";
import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";
import { translateConnectorItem } from "/js/wps-commands.js";

export const PANEL_PRESETS = [
  { id: "grid_1x2", title: "1×2 双栏", sub: "a · b", w: 1080, h: 520, rows: 1, cols: 2, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }] },
  { id: "grid_2x1", title: "2×1 上下", sub: "a / b", w: 960, h: 720, rows: 2, cols: 1, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 1, c: 0, rs: 1, cs: 1 }] },
  { id: "grid_2x2", title: "2×2 四格", sub: "a–d", w: 1080, h: 760, rows: 2, cols: 2, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }, { r: 1, c: 0, rs: 1, cs: 1 }, { r: 1, c: 1, rs: 1, cs: 1 }] },
  { id: "grid_1x3", title: "1×3 三栏", sub: "a · b · c", w: 1200, h: 460, rows: 1, cols: 3, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }, { r: 0, c: 2, rs: 1, cs: 1 }] },
  { id: "grid_3x1", title: "3×1 三行", sub: "a / b / c", w: 920, h: 900, rows: 3, cols: 1, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 1, c: 0, rs: 1, cs: 1 }, { r: 2, c: 0, rs: 1, cs: 1 }] },
  { id: "grid_1p2", title: "1+2 左主右双", sub: "左跨行 a + 右 b/c", w: 1080, h: 620, rows: 2, cols: 2, cells: [{ r: 0, c: 0, rs: 2, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }, { r: 1, c: 1, rs: 1, cs: 1 }] },
  { id: "grid_2p1", title: "2+1 上双下通", sub: "上 a/b + 下跨列 c", w: 1080, h: 680, rows: 2, cols: 2, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }, { r: 1, c: 0, rs: 1, cs: 2 }] },
  { id: "grid_2x3", title: "2×3 六格", sub: "a–f", w: 1200, h: 720, rows: 2, cols: 3, cells: [{ r: 0, c: 0, rs: 1, cs: 1 }, { r: 0, c: 1, rs: 1, cs: 1 }, { r: 0, c: 2, rs: 1, cs: 1 }, { r: 1, c: 0, rs: 1, cs: 1 }, { r: 1, c: 1, rs: 1, cs: 1 }, { r: 1, c: 2, rs: 1, cs: 1 }] },
];

export function formatPanelKey(index, style = "lower") {
  const ch = String.fromCharCode(97 + (index % 26));
  if (style === "upper") return ch.toUpperCase();
  if (style === "paren") return `(${ch})`;
  return ch;
}

export function applyPanelBorderAppearance(panel, hideBorders = false) {
  if (!panel) return;
  const filled = (panel.panelContentIds || []).length > 0;
  if (hideBorders) {
    panel.strokeMode = "none";
    panel.strokeWidth = 0;
    panel.fillMode = "none";
    panel.fillOpacity = 0;
  } else if (filled) {
    panel.strokeMode = "solid";
    panel.strokeHex = "#e2e8f0";
    panel.strokeWidth = 0.65;
    panel.strokeDash = "4,4";
    panel.fillMode = "solid";
    panel.fillHex = "#ffffff";
    panel.fillOpacity = 0.01;
  } else {
    panel.strokeMode = "solid";
    panel.strokeHex = "#cbd5e1";
    panel.strokeWidth = 1.2;
    panel.strokeDash = "6,4";
    panel.fillMode = "solid";
    panel.fillHex = "#f8fafc";
    panel.fillOpacity = 0.28;
  }
}

export function setPanelsBorderHidden(sc, hide) {
  if (!sc) return;
  sc.panelMeta = { ...(sc.panelMeta || {}), hideBorders: Boolean(hide) };
  for (const p of getActivePanels(sc)) applyPanelBorderAppearance(p, Boolean(hide));
}

export function clearPanelContents(panelId) {
  const fig = getCurFig();
  if (!fig || !panelId) return false;
  const sc = getScene(fig.id);
  const panel = (sc.addedItems || []).find((a) => a.id === panelId);
  if (!panel) return false;
  const rmSet = new Set(panel.panelContentIds || []);
  pushHistory();
  sc.addedItems = (sc.addedItems || []).filter((a) => !rmSet.has(a.id));
  panel.panelContentIds = [];
  panel.panelSourceName = "";
  applyPanelBorderAppearance(panel, Boolean(sc.panelMeta?.hideBorders));
  reindexPanels(sc);
  APP.selectedIds = APP.selectedIds.filter((id) => !rmSet.has(id));
  commitChange();
  showToast(`已清空面板 ${panel.panelKey}`);
  return true;
}

export function figItemCount(f) {
  const fsc = APP.scenes?.[f?.id];
  const blkCnt = (f?.blocks || []).filter((b) => !(fsc?.blocks?.[b.id]?.hidden)).length;
  const addCnt = (fsc?.addedItems || []).filter((a) => !a.hidden && !a.isPanelContainer && !a.isPanelLabel).length;
  return blkCnt + addCnt;
}

export async function quickStitchExistingFigures(builder, { createBlankFigure, fitViewport } = {}) {
  const curFig = getCurFig();
  if (!curFig) return 0;
  const allFigs = APP.payload?.figures || [];
  const otherFigs = allFigs.filter((f) => f.id !== curFig.id);
  const curHas = figItemCount(curFig) > 0;
  const srcFigs = (curHas ? allFigs : otherFigs).filter((f) => figItemCount(f) > 0);
  const pickFigs = (srcFigs.length ? srcFigs : otherFigs).slice(0, 6);
  if (!pickFigs.length) { showToast("暂无可拼入的已有图稿"); return 0; }
  const preId = pickFigs.length <= 2 ? "grid_1x2" : (pickFigs.length === 3 ? "grid_1x3" : (pickFigs.length <= 4 ? "grid_2x2" : "grid_2x3"));
  const p = PANEL_PRESETS.find((x) => x.id === preId) || PANEL_PRESETS[0];
  Object.assign(builder, { presetId: p.id, rows: p.rows, cols: p.cols, width: p.w, height: p.h, cells: p.cells.map((c) => ({ ...c })), selCell: 0 });
  const ordered = await applyCustomGridLayout(
    { ...builder, title: `复合图 ${p.rows}×${p.cols}`, captionArea: { ...builder.caption }, hideBorders: builder.hideBorders },
    { preferNewCanvas: curHas, createBlankFigure, fitViewport },
  );
  if (!ordered?.length) return 0;
  let placed = 0;
  for (let i = 0; i < Math.min(ordered.length, pickFigs.length); i++) {
    if (await importFigureIntoPanel(ordered[i].id, pickFigs[i].id, { silent: true })) placed += 1;
  }
  showToast(placed ? `已一键将 ${placed} 张图稿拼入面板（可继续微调或编辑图注）` : "已生成面板，可手动放入内容");
  return placed;
}

export function getActivePanels(sc) {
  return (sc?.addedItems || []).filter((a) => !a.hidden && (a.isPanelContainer || String(a.id || "").startsWith("add_panel_box_")));
}

export function computeGridRects({ width, height, rows, cols, margin = 24, gutter = 18, cells }) {
  const rN = Math.max(1, Number(rows) || 1);
  const cN = Math.max(1, Number(cols) || 1);
  const m = Math.max(4, Number(margin) || 20);
  const g = Math.max(4, Number(gutter) || 16);
  const cw = (width - m * 2 - g * (cN - 1)) / cN;
  const ch = (height - m * 2 - g * (rN - 1)) / rN;
  return (cells || []).map((cell, idx) => {
    const rs = Math.max(1, Math.min(rN - cell.r, Number(cell.rs) || 1));
    const cs = Math.max(1, Math.min(cN - cell.c, Number(cell.cs) || 1));
    return {
      idx,
      r: cell.r, c: cell.c, rs, cs,
      x: Math.round((m + cell.c * (cw + g)) * 10) / 10,
      y: Math.round((m + cell.r * (ch + g)) * 10) / 10,
      w: Math.max(60, Math.round((cs * cw + (cs - 1) * g) * 10) / 10),
      h: Math.max(50, Math.round((rs * ch + (rs - 1) * g) * 10) / 10),
    };
  });
}

function _makePanelLabelItem(panel, keyText, id) {
  return {
    id: id || `add_panel_lbl_${panel.panelKey || "a"}_${Date.now().toString(36).slice(-4)}`,
    isAdded: true,
    addType: "text",
    kind: "text",
    isPanelLabel: true,
    parentPanelId: panel.id,
    label: `面板角标 ${keyText}`,
    x: Math.round((panel.x + 8) * 10) / 10,
    y: Math.round((panel.y + 6) * 10) / 10,
    w: Math.max(26, keyText.length * 14 + 12),
    h: 26,
    text: keyText,
    fontFamily: "Arial, Helvetica, sans-serif",
    fontSize: 18,
    lineHeight: 1.15,
    letterSpacing: 0,
    bold: true,
    italic: false,
    underline: false,
    strike: false,
    vertical: false,
    textAlign: "start",
    valign: "top",
    colorHex: "#0f172a",
    whiteHalo: true,
    boxFill: "",
    boxStroke: "",
    borderWidth: 0,
    borderDash: "none",
    rx: 0,
    padX: 4,
    padY: 2,
    effect: "none",
    rotate: 0,
    zOffset: 42,
    locked: false,
  };
}

export function reindexPanels(sc, labelStyleOverride = null) {
  if (!sc) return [];
  const items = sc.addedItems || [];
  const panels = getActivePanels(sc);
  const liveIds = new Set(items.filter((a) => !a.hidden).map((a) => a.id));
  const panelIds = new Set(panels.map((p) => p.id));

  // Remove orphaned panel corner labels whose panel was deleted
  sc.addedItems = items.filter((a) => {
    const isLbl = a.isPanelLabel || String(a.id || "").startsWith("add_panel_lbl_");
    if (!isLbl) return true;
    if (a.parentPanelId) return panelIds.has(a.parentPanelId);
    return panels.some((p) => p.panelLabelId === a.id);
  });

  if (!panels.length) return [];

  // Sort panels in natural reading order: row band (within 32px Y tolerance) then left-to-right
  const byY = [...panels].sort((a, b) => (a.y - b.y) || (a.x - b.x));
  const bands = [];
  for (const p of byY) {
    const lastBand = bands[bands.length - 1];
    if (lastBand && Math.abs(p.y - lastBand.refY) <= 32) lastBand.list.push(p);
    else bands.push({ refY: p.y, list: [p] });
  }
  const ordered = bands.flatMap((b) => b.list.sort((a, c) => a.x - c.x));
  const style = labelStyleOverride || ordered[0].panelLabelStyle || sc.panelMeta?.labelStyle || "lower";

  ordered.forEach((p, idx) => {
    const keyText = formatPanelKey(idx, style);
    p.isPanelContainer = true;
    p.panelKey = String.fromCharCode(97 + (idx % 26));
    p.panelOrder = idx;
    p.panelLabelStyle = style;
    p.label = `子图面板 ${keyText}`;
    p.panelContentIds = (p.panelContentIds || []).filter((cid) => liveIds.has(cid) && cid !== p.id && cid !== p.panelLabelId);

    let lbl = sc.addedItems.find((a) => a.id === p.panelLabelId)
      || sc.addedItems.find((a) => a.isPanelLabel && a.parentPanelId === p.id);
    if (!lbl) {
      lbl = _makePanelLabelItem(p, keyText, `add_panel_lbl_${p.panelKey}_${idx}_${Date.now().toString(36).slice(-3)}`);
      sc.addedItems.push(lbl);
    }
    p.panelLabelId = lbl.id;
    lbl.isPanelLabel = true;
    lbl.parentPanelId = p.id;
    lbl.text = keyText;
    lbl.label = `面板角标 ${keyText}`;
    lbl.x = Math.round((p.x + 8) * 10) / 10;
    lbl.y = Math.round((p.y + 6) * 10) / 10;
    lbl.w = Math.max(26, keyText.length * 14 + 12);
    lbl.hidden = false;
  });
  return ordered;
}

export function movePanelWithContents(panel, dx, dy, sc, skipIds = null) {
  if (!panel || !sc || (!dx && !dy)) return;
  const skip = skipIds || new Set();
  const moveOne = (it) => {
    if (!it || skip.has(it.id)) return;
    skip.add(it.id);
    if (it.addType === "connector") translateConnectorItem(it, dx, dy);
    else {
      it.x = Math.round(((Number(it.x) || 0) + dx) * 10) / 10;
      it.y = Math.round(((Number(it.y) || 0) + dy) * 10) / 10;
    }
  };
  if (panel.panelLabelId) moveOne((sc.addedItems || []).find((x) => x.id === panel.panelLabelId));
  for (const cid of (panel.panelContentIds || [])) {
    moveOne((sc.addedItems || []).find((x) => x.id === cid));
  }
}

function _itemBBox(it) {
  if (!it) return null;
  if (APP.bboxMap?.[it.id]) return APP.bboxMap[it.id];
  if (it.addType === "connector") {
    const xs = [Number(it.x) || 0, Number(it.x2) || 0];
    const ys = [Number(it.y) || 0, Number(it.y2) || 0];
    if (Array.isArray(it.waypoints)) {
      for (const p of it.waypoints) { xs.push(Number(p[0]) || 0); ys.push(Number(p[1]) || 0); }
    }
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    return { x: minX, y: minY, width: Math.max(4, maxX - minX), height: Math.max(4, maxY - minY) };
  }
  return {
    x: Number(it.x) || 0,
    y: Number(it.y) || 0,
    width: Math.max(8, Number(it.w ?? it.width ?? 80)),
    height: Math.max(8, Number(it.h ?? it.height ?? 50)),
  };
}

export function fitItemsIntoPanel(panel, itemIds, sc, { fitMode = "contain", pad = null } = {}) {
  if (!panel || !sc || !itemIds?.length) return false;
  const targets = itemIds
    .map((id) => (sc.addedItems || []).find((a) => a.id === id))
    .filter((a) => a && !a.hidden && !a.isPanelContainer && !a.isPanelLabel);
  if (!targets.length) return false;

  const boxes = targets.map((it) => ({ it, b: _itemBBox(it) })).filter((r) => r.b);
  if (!boxes.length) return false;

  const bx0 = Math.min(...boxes.map((r) => r.b.x));
  const by0 = Math.min(...boxes.map((r) => r.b.y));
  const bx1 = Math.max(...boxes.map((r) => r.b.x + r.b.width));
  const by1 = Math.max(...boxes.map((r) => r.b.y + r.b.height));
  const bw = Math.max(8, bx1 - bx0);
  const bh = Math.max(8, by1 - by0);

  const pPad = pad ?? panel.panelPad ?? 12;
  const topLabelClear = 22;
  const tx = panel.x + pPad;
  const ty = panel.y + pPad + topLabelClear;
  const tw = Math.max(32, panel.w - pPad * 2);
  const th = Math.max(32, panel.h - pPad * 2 - topLabelClear);

  let scale = Math.min(tw / bw, th / bh);
  if (fitMode === "fit_width") scale = tw / bw;
  else if (fitMode === "fit_height") scale = th / bh;
  scale = Math.max(0.08, Math.min(6, scale));

  const newW = bw * scale;
  const newH = bh * scale;
  const ox = tx + (tw - newW) / 2;
  const oy = ty + (th - newH) / 2;
  const minZ = Math.max(4, (panel.zOffset || -4) + 10);

  for (const { it } of boxes) {
    // Detach from any previous panel
    for (const op of getActivePanels(sc)) {
      if (op.id !== panel.id && Array.isArray(op.panelContentIds)) {
        op.panelContentIds = op.panelContentIds.filter((x) => x !== it.id);
      }
    }
    if (it.addType === "connector") {
      it.x = Math.round((ox + (it.x - bx0) * scale) * 10) / 10;
      it.y = Math.round((oy + (it.y - by0) * scale) * 10) / 10;
      it.x2 = Math.round((ox + (it.x2 - bx0) * scale) * 10) / 10;
      it.y2 = Math.round((oy + (it.y2 - by0) * scale) * 10) / 10;
      if (Array.isArray(it.waypoints)) {
        it.waypoints = it.waypoints.map((pt) => [
          Math.round((ox + (Number(pt[0]) - bx0) * scale) * 10) / 10,
          Math.round((oy + (Number(pt[1]) - by0) * scale) * 10) / 10,
        ]);
      }
      if (it.strokeWidth) it.strokeWidth = Math.max(0.8, Math.round(it.strokeWidth * Math.sqrt(scale) * 10) / 10);
    } else {
      const iw = Number(it.w ?? it.width ?? 80);
      const ih = Number(it.h ?? it.height ?? 50);
      if (it.addType === "raw_svg") {
        if (!it.origW) it.origW = iw;
        if (!it.origH) it.origH = ih;
      }
      it.x = Math.round((ox + ((Number(it.x) || 0) - bx0) * scale) * 10) / 10;
      it.y = Math.round((oy + ((Number(it.y) || 0) - by0) * scale) * 10) / 10;
      it.w = Math.max(8, Math.round(iw * scale * 10) / 10);
      it.h = Math.max(8, Math.round(ih * scale * 10) / 10);
      if ("width" in it) it.width = it.w;
      if ("height" in it) it.height = it.h;
      if (it.fontSize) it.fontSize = Math.max(7, Math.round(it.fontSize * scale * 10) / 10);
    }
    it.parentPanelId = panel.id;
    it.zOffset = Math.max(minZ, Number(it.zOffset || 0));
  }

  const merged = new Set([...(panel.panelContentIds || []), ...targets.map((t) => t.id)]);
  panel.panelContentIds = [...merged];
  applyPanelBorderAppearance(panel, Boolean(sc.panelMeta?.hideBorders));
  return true;
}

export async function importFigureIntoPanel(panelId, sourceFigId, { silent = false } = {}) {
  const curFig = getCurFig();
  if (!curFig || !panelId || !sourceFigId) return false;
  const sc = getScene(curFig.id);
  const panel = (sc.addedItems || []).find((a) => a.id === panelId);
  if (!panel) return false;

  const srcFig = (APP.payload?.figures || []).find((f) => f.id === sourceFigId);
  if (!srcFig) return false;
  let srcSc = APP.scenes[sourceFigId];
  if (!srcSc) {
    const r = await apiGet(`/api/inspect?fig=${encodeURIComponent(sourceFigId)}&versionOnly=1&includeScene=1`);
    if (r?.ok && r.scene) { srcSc = r.scene; APP.scenes[sourceFigId] = srcSc; }
  }

  pushHistory();
  const stamp = Date.now().toString(36).slice(-4);
  const newIds = [];

  // 1. If source figure has original SVG blocks, embed them as a crisp re-editable raw_svg layer
  const visibleBlocks = (srcFig.blocks || []).filter((b) => !srcSc?.blocks?.[b.id]?.hidden);
  if (visibleBlocks.length) {
    const sw = Number(srcFig.width || 900), sh = Number(srcFig.height || 540);
    const defsXml = srcFig.defs ? `<defs>${srcFig.defs}</defs>` : "";
    const innerXml = defsXml
      + (srcFig.passiveUnder || "")
      + visibleBlocks.map((b) => b.svg || "").join("")
      + (srcFig.passiveOver || "");
    const nid = `add_pimp_svg_${stamp}_${Math.random().toString(36).slice(2, 5)}`;
    sc.addedItems.push({
      id: nid, isAdded: true, addType: "raw_svg", kind: "asset",
      label: `图稿 ${srcFig.name}`.slice(0, 24),
      rawViewBox: srcFig.viewBox || `0 0 ${sw} ${sh}`,
      svgMarkup: innerXml.replace(/id="([^"]+)"/g, `id="pi_${stamp}_$1"`).replace(/url\(#([^)]+)\)/g, `url(#pi_${stamp}_$1)`),
      origX: 0, origY: 0, origW: sw, origH: sh, x: 0, y: 0, w: sw, h: sh,
      scale: 1, rotate: 0, zOffset: 10, locked: false,
    });
    newIds.push(nid);
  }

  // 2. Clone all non-panel addedItems from source figure so charts/shapes/texts stay 100% natively editable
  const srcAdded = (srcSc?.addedItems || []).filter((a) => !a.hidden && !a.isPanelContainer && !a.isPanelLabel);
  srcAdded.forEach((a, idx) => {
    const cp = JSON.parse(JSON.stringify(a));
    cp.id = `add_pimp_${stamp}_${idx}_${Math.random().toString(36).slice(2, 5)}`;
    cp.locked = false;
    delete cp.parentPanelId;
    sc.addedItems.push(cp);
    newIds.push(cp.id);
  });

  if (!newIds.length) {
    showToast(`图稿“${srcFig.name}”暂无可放入的可见内容`);
    return false;
  }

  fitItemsIntoPanel(panel, newIds, sc, { fitMode: "contain" });
  panel.panelSourceName = srcFig.name || srcFig.id;
  if (newIds.length >= 2) {
    sc.groups = sc.groups || [];
    sc.groups.push({ id: `grp_pan_${stamp}`, name: `面板 ${panel.panelKey} 内容`, memberIds: [...newIds] });
  }
  reindexPanels(sc);
  APP.selectedIds = [...newIds];
  commitChange();
  if (!silent) showToast(`已将“${srcFig.name}”等比放入面板 ${panel.panelKey}（可继续拆改）`);
  return true;
}

export async function applyCustomGridLayout(cfg, { preferNewCanvas = false, createBlankFigure = null, fitViewport = () => {} } = {}) {
  let fig = getCurFig();
  let sc = fig ? getScene(fig.id) : null;
  let createdFresh = false;
  const hasContent = fig && sc && (
    (fig.blocks || []).some((b) => !sc.blocks?.[b.id]?.hidden)
    || (sc.addedItems || []).some((a) => !a.hidden && !a.isPanelContainer && !a.isPanelLabel && !String(a.id || "").startsWith("add_panel_"))
  );
  if (preferNewCanvas && hasContent && typeof createBlankFigure === "function") {
    const baseTitle = String(cfg.title || `复合拼版 ${cfg.rows}×${cfg.cols}`).trim();
    const usedNames = new Set((APP.payload?.figures || []).map((f) => String(f.name || "").trim()));
    let uniqTitle = baseTitle;
    let seq = 2;
    while (usedNames.has(uniqTitle)) { uniqTitle = `${baseTitle} (${seq++})`; }
    fig = await createBlankFigure(uniqTitle, cfg.width, cfg.height);
    if (!fig) return null;
    sc = getScene(fig.id);
    createdFresh = true;
  }
  if (!fig || !sc) return null;

  const nw = Math.max(360, Math.min(2400, Math.round(cfg.width || 1080)));
  const nh = Math.max(300, Math.min(2400, Math.round(cfg.height || 720)));
  const needsResize = !createdFresh && (Math.round(fig.width || 0) !== nw || Math.round(fig.height || 0) !== nh);
  fig.width = nw; fig.height = nh; fig.viewBox = `0 0 ${nw} ${nh}`;
  if (needsResize) {
    const opRes = await apiPost("/api/ops", {
      figId: fig.id, actor: "human", entryPoint: "ui", senderId: APP.clientId, note: `多面板拼版 ${cfg.rows}×${cfg.cols}`,
      ops: [{ op: "set_canvas", width: nw, height: nh }],
    }).catch((err) => { console.warn("layout set_canvas skipped:", err); return null; });
    if (opRes?.version) sc.version = opRes.version;
  }

  pushHistory();
  // Preserve docked content arrays in order so switching grids re-fits existing panel contents automatically
  const oldPanels = reindexPanels(sc);
  const oldContents = oldPanels.map((p) => [...(p.panelContentIds || [])]);
  sc.addedItems = (sc.addedItems || []).filter((a) => !a.isPanelContainer && !a.isPanelLabel && !String(a.id || "").startsWith("add_panel_"));

  const rects = computeGridRects({ ...cfg, width: nw, height: nh });
  const ts = Date.now().toString(36).slice(-4);
  const newPanels = [];
  rects.forEach((r, idx) => {
    const keyChar = String.fromCharCode(97 + (idx % 26));
    const panel = {
      id: `add_panel_box_${keyChar}_${ts}_${idx}`,
      isAdded: true, isPanelContainer: true,
      addType: "shape", kind: "plate", shapeType: "dashed_frame",
      panelKey: keyChar, panelOrder: idx, panelLabelStyle: cfg.labelStyle || "lower",
      panelRow: r.r, panelCol: r.c, rowSpan: r.rs, colSpan: r.cs, panelPad: 12,
      panelContentIds: [],
      label: `子图面板 ${formatPanelKey(idx, cfg.labelStyle || "lower")}`,
      x: r.x, y: r.y, w: r.w, h: r.h, rx: 6, rotate: 0,
      fillMode: "solid", fillHex: "#f8fafc", fillOpacity: 0.28,
      strokeMode: "solid", strokeHex: "#cbd5e1", strokeWidth: 1.2, strokeDash: "6,4",
      zOffset: -4, locked: false,
    };
    sc.addedItems.push(panel);
    newPanels.push(panel);
  });

  const hideBorders = Boolean(cfg.hideBorders ?? sc.panelMeta?.hideBorders);
  sc.panelMeta = { rows: cfg.rows, cols: cfg.cols, margin: cfg.margin, gutter: cfg.gutter, labelStyle: cfg.labelStyle || "lower", hideBorders };
  if (cfg.captionArea && (createdFresh || cfg.captionArea.enabled)) {
    sc.captionArea = { ...cfg.captionArea };
  }
  const ordered = reindexPanels(sc, cfg.labelStyle || "lower");
  ordered.forEach((p, idx) => {
    if (oldContents[idx]?.length) fitItemsIntoPanel(p, oldContents[idx], sc, { fitMode: "contain" });
    applyPanelBorderAppearance(p, hideBorders);
  });

  APP.selectedIds = [];
  setStyleProfile("nature_science");
  commitChange();
  fitViewport();
  const keys = ordered.map((p) => formatPanelKey(p.panelOrder, p.panelLabelStyle)).join("/");
  showToast(`已生成 ${ordered.length} 面板拼版（${nw}×${nh}，角标 ${keys}）`);
  return ordered;
}

export function equalizePanels(mode, sc, fig, { margin = null, gutter = null } = {}) {
  const panels = reindexPanels(sc);
  if (!panels.length) { showToast("当前画布没有面板容器"); return false; }
  pushHistory();
  if (mode === "height") {
    const avgH = Math.round(panels.reduce((s, p) => s + p.h, 0) / panels.length);
    for (const p of panels) p.h = Math.max(80, avgH);
  } else if (mode === "width") {
    const avgW = Math.round(panels.reduce((s, p) => s + p.w, 0) / panels.length);
    for (const p of panels) p.w = Math.max(80, avgW);
  } else if (mode === "reflow") {
    const m = Math.max(4, Number(margin ?? sc.panelMeta?.margin ?? 24));
    const g = Math.max(4, Number(gutter ?? sc.panelMeta?.gutter ?? 18));
    const cw = Number(fig?.width || 1080), ch = Number(fig?.height || 720);
    const hasGrid = panels.every((p) => Number.isFinite(p.panelRow) && Number.isFinite(p.panelCol));
    const rows = hasGrid ? Math.max(...panels.map((p) => p.panelRow + (p.rowSpan || 1))) : 1;
    const cols = hasGrid ? Math.max(...panels.map((p) => p.panelCol + (p.colSpan || 1))) : panels.length;
    const cellW = (cw - m * 2 - g * (cols - 1)) / cols;
    const cellH = (ch - m * 2 - g * (rows - 1)) / rows;
    panels.forEach((p, i) => {
      const r = hasGrid ? p.panelRow : 0, c = hasGrid ? p.panelCol : i;
      const rs = hasGrid ? (p.rowSpan || 1) : 1, cs = hasGrid ? (p.colSpan || 1) : 1;
      p.x = Math.round((m + c * (cellW + g)) * 10) / 10;
      p.y = Math.round((m + r * (cellH + g)) * 10) / 10;
      p.w = Math.max(60, Math.round((cs * cellW + (cs - 1) * g) * 10) / 10);
      p.h = Math.max(50, Math.round((rs * cellH + (rs - 1) * g) * 10) / 10);
    });
    sc.panelMeta = { ...(sc.panelMeta || {}), margin: m, gutter: g };
  }
  for (const p of panels) {
    if (p.panelContentIds?.length) fitItemsIntoPanel(p, p.panelContentIds, sc, { fitMode: "contain" });
  }
  reindexPanels(sc);
  commitChange();
  showToast(mode === "height" ? "已将所有面板等高对齐并重适配内容" : (mode === "width" ? "已将所有面板等宽对齐并重适配内容" : "已按统一边距重排面板"));
  return true;
}

export function getCaptionAreaSpec(sc) {
  const cap = sc?.captionArea;
  if (!cap || !cap.enabled) return null;
  const text = String(cap.text || "").trim();
  const fs = Math.max(9, Math.min(22, Number(cap.fontSize || 12)));
  const minH = Math.max(44, Number(cap.height || 68));
  return {
    enabled: true,
    text: text || "图 1. 多面板复合实验结果示意（双击或在拼版面板编辑统一图注，可在导出时选择包含或不包含）",
    fontSize: fs,
    fontFamily: cap.fontFamily || "Noto Sans SC, Microsoft YaHei, Arial, sans-serif",
    align: cap.align || "start",
    includeInExport: cap.includeInExport !== false,
    height: minH,
  };
}

function _wrapCaptionLines(text, maxPx, fs) {
  const rawParas = String(text || "").split(/\r?\n/);
  const lines = [];
  for (const para of rawParas) {
    let cur = "", w = 0;
    for (const ch of para) {
      const cw = /[\u2e80-\uffff]/.test(ch) ? fs * 1.02 : fs * 0.56;
      if (w + cw > maxPx && cur) { lines.push(cur); cur = ch; w = cw; }
      else { cur += ch; w += cw; }
    }
    if (cur || !lines.length) lines.push(cur);
  }
  return lines;
}

export function computeCaptionHeight(vw, cap) {
  if (!cap) return 0;
  const lines = _wrapCaptionLines(cap.text, Math.max(200, vw - 48), cap.fontSize);
  const needed = Math.ceil(lines.length * cap.fontSize * 1.48 + 26);
  return Math.max(cap.height || 64, needed);
}

export function buildCaptionLayerMarkup(vw, vh, cap, isExport = false) {
  if (!cap) return "";
  const capH = computeCaptionHeight(vw, cap);
  const fs = cap.fontSize;
  const lh = Math.round(fs * 1.48);
  const lines = _wrapCaptionLines(cap.text, Math.max(200, vw - 48), fs);
  const tx = cap.align === "middle" ? vw / 2 : 24;
  const anchor = cap.align === "middle" ? "middle" : "start";
  const tspans = lines.map((ln, idx) => {
    const dy = idx === 0 ? 0 : lh;
    if (idx === 0) {
      const m = ln.match(/^((?:Fig(?:ure)?\.?\s*\d+[.:]?|图\s*\d+[.、:：]?)\s*)(.*)$/i);
      if (m) {
        return `<tspan x="${tx}" dy="0" font-weight="700">${escAttr(m[1])}</tspan><tspan font-weight="400">${escAttr(m[2])}</tspan>`;
      }
    }
    return `<tspan x="${tx}" dy="${dy}">${escAttr(ln)}</tspan>`;
  }).join("");
  const previewMark = (!isExport && !cap.includeInExport)
    ? `<rect data-caption-helper="1" x="12" y="${vh + 4}" width="${vw - 24}" height="${capH - 10}" rx="5" fill="none" stroke="#94a3b8" stroke-width="1" stroke-dasharray="5 3"/><text data-caption-helper="1" x="${vw - 20}" y="${vh + 19}" text-anchor="end" font-size="10" fill="#64748b" font-family="Arial, sans-serif">导出不含图注</text>`
    : "";
  return `<line x1="20" y1="${vh + 2}" x2="${vw - 20}" y2="${vh + 2}" stroke="#cbd5e1" stroke-width="0.9"/>${previewMark}<text x="${tx}" y="${vh + 16 + fs}" text-anchor="${anchor}" font-family="${escAttr(cap.fontFamily)}" font-size="${fs}" fill="#1e293b">${tspans}</text>`;
}
