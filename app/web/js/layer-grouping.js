/* Automatic Hierarchical Layer Grouping & Human-Readable Chinese Layer Naming */

import { SHAPES_CATALOG } from "/js/catalogs.js";
import { FULL_SHAPE_SECTIONS } from "/js/shapes-extended.js";
import { APP, findItem, getCurFig, groupMemberIds } from "/js/state.js";

const _shapeNameMap = new Map([
  ["rect", "矩形"],
  ["roundrect", "圆角矩形"],
  ["circle", "圆形"],
  ["ellipse", "椭圆"],
  ["diamond", "菱形"],
  ["triangle", "三角形"],
  ["polygon", "多边形"],
  ["path", "矢量路径"],
  ["line", "线段"],
  ["dashed_frame", "虚线分组框"],
  ...SHAPES_CATALOG.map((s) => [s.id, s.name]),
  ...FULL_SHAPE_SECTIONS.flatMap((sec) => (sec.items || []).map((s) => [s.id, s.name])),
]);

const CHART_ZH_NAMES = {
  bar: "柱状图", bar_grouped: "分组柱状图", bar_stacked: "堆叠柱状图",
  line: "折线图", line_ci: "置信区间折线图", area: "面积图",
  scatter: "散点图", scatter_field_2d: "二维散点分布图", scatter_reg: "回归散点图",
  box: "箱线图", violin: "小提琴图", raincloud: "云雨图",
  heatmap: "热力图", contour: "等值线图", contour_field: "等高线场图",
  surface_3d: "三维曲面图", radar: "雷达图", histogram: "直方图",
  kde: "核密度曲线", roc: "ROC 曲线", confusion_matrix: "混淆矩阵",
  forest: "森林图", volcano: "火山图", sankey: "桑基图",
  dotplot: "气泡点图", lollipop: "棒棒糖图", waterfall: "瀑布图",
};

const CONN_ZH_NAMES = {
  straight: "直线连线",
  elbow: "折线连线",
  curved: "贝塞尔弧线",
  spline: "平滑曲线",
  curved_block: "宽带弧箭",
  solid_block_arrow: "实心粗箭",
  block_arrow: "镂空块箭",
  bi_arrow: "双向连线",
  dashed_arrow: "虚线回传",
  ribbon_flow: "丝带流线",
  bridge_jump: "跨线桥接",
  cycle_loop: "循环回路",
};

function _firstLine(v) {
  return String(v || "").split(/\r?\n/)[0].trim();
}

export function isItemHidden(it, sc) {
  if (!it) return true;
  if (it.isAdded) return Boolean(it.hidden);
  return Boolean(sc?.blocks?.[it.id]?.hidden);
}

export function friendlyLayerName(it, fig, sc = null) {
  if (!it) return "未命名元素";
  const custom = !it.isAdded ? sc?.blocks?.[it.id]?.customLabel : it.customLabel;
  if (custom && String(custom).trim()) return String(custom).trim();

  if (it.addType === "connector") {
    const fig0 = fig || getCurFig();
    const near = (x, y) => {
      let best = "", bestD = 56;
      for (const [id, b] of Object.entries(APP.bboxMap || {})) {
        if (id === it.id) continue;
        const o = findItem(id, fig0);
        const lbl = _firstLine(o?.innerText || o?.text || (o?.kind === "text" ? o?.label : ""));
        if (!lbl) continue;
        const dx = Math.max(b.x - x, 0, x - (b.x + b.width));
        const dy = Math.max(b.y - y, 0, y - (b.y + b.height));
        const d = Math.hypot(dx, dy);
        if (d < bestD) { bestD = d; best = lbl.slice(0, 7); }
      }
      return best;
    };
    const a = near(it.x, it.y), b = near(it.x2, it.y2);
    const style = CONN_ZH_NAMES[it.connStyle] || "连线";
    return a || b ? `${style}：${a || "…"} → ${b || "…"}` : style;
  }

  const rawLbl = _firstLine(it.label);
  const txt = _firstLine(it.innerText || it.text);

  if (it.isPanelContainer) return rawLbl || `子图面板 ${it.panelKey || ""}`.trim();
  if (it.addType === "formula") return rawLbl && !/^公式$/.test(rawLbl) ? rawLbl : `公式 ${String(it.latex || "").slice(0, 14) || ""}`.trim();

  if (it.addType === "chart") {
    const cType = it.chartSpec?.chartType || rawLbl.replace(/^图表·/, "");
    const title = _firstLine(it.chartSpec?.title);
    const zhType = CHART_ZH_NAMES[cType] || "统计图表";
    return title ? `${zhType}「${title.slice(0, 12)}」` : zhType;
  }

  if (it.addType === "image") {
    if (rawLbl && !/^(?:wc_|img_|imp_|photo_)?(?:jpg|png|webp)?_?[a-f0-9]{4,}$/i.test(rawLbl) && !/^wc_jpg_/i.test(rawLbl)) {
      return rawLbl.replace(/^imp_[a-f0-9]+_/i, "").slice(0, 22) || "图片素材";
    }
    return "图片素材";
  }

  if (it.addType === "shape") {
    const cleanRaw = rawLbl.replace(/^形状·/, "");
    const nm = _shapeNameMap.get(it.shapeType) || _shapeNameMap.get(cleanRaw) || (cleanRaw && !/^[a-z0-9_]+$/i.test(cleanRaw) ? cleanRaw : "形状");
    return txt ? `${nm}「${txt.slice(0, 10)}」` : nm;
  }

  if (it.kind === "text") return txt || rawLbl || "文字标签";

  // Clean exploded part suffixes like "原模块名·小框21"
  if (rawLbl.includes("·")) {
    const parts = rawLbl.split("·");
    const tail = parts[parts.length - 1].trim();
    if (/^(小框|图形|路径|零件|文字)\d*$/.test(tail)) {
      return tail.replace("小框", "装饰框");
    }
  }
  if (/^形状·/.test(rawLbl)) {
    const k = rawLbl.replace(/^形状·/, "");
    return _shapeNameMap.get(k) || "矢量形状";
  }
  if (/^连线·/.test(rawLbl)) {
    const k = rawLbl.replace(/^连线·/, "");
    return CONN_ZH_NAMES[k] || "连线";
  }
  if (/^图表·/.test(rawLbl)) {
    const k = rawLbl.replace(/^图表·/, "");
    return CHART_ZH_NAMES[k] || "统计图表";
  }
  if (/^wc_(?:jpg|png)_/i.test(rawLbl)) return "图片素材";
  return rawLbl || txt || "矢量图形";
}

function _itemBox(id, it) {
  const b = APP.bboxMap?.[id];
  if (b && b.width > 0 && b.height > 0) return b;
  if (it?.isAiRegion && it.rect) return { x: it.rect.x, y: it.rect.y, width: it.rect.w, height: it.rect.h };
  if (it?.isAdded) {
    if (it.addType === "connector") {
      const x0 = Math.min(it.x || 0, it.x2 || 0), y0 = Math.min(it.y || 0, it.y2 || 0);
      return { x: x0, y: y0, width: Math.max(8, Math.abs((it.x2 || 0) - (it.x || 0))), height: Math.max(8, Math.abs((it.y2 || 0) - (it.y || 0))) };
    }
    return { x: Number(it.x) || 0, y: Number(it.y) || 0, width: Math.max(8, Number(it.w ?? it.width) || 24), height: Math.max(8, Number(it.h ?? it.height) || 24) };
  }
  return null;
}

function _pickHeadingName(ids, fig, sc, fallback) {
  const cands = [];
  for (const id of ids) {
    const it = findItem(id, fig);
    if (!it) continue;
    const tx = _firstLine(it.innerText || it.text || (it.kind === "text" ? (sc?.blocks?.[id]?.textEdit ?? it.label) : ""));
    if (!tx || tx.length < 2) continue;
    const b = _itemBox(id, it);
    const fs = Number(it.fontSize) || (it.kind === "text" ? 13 : 11);
    const score = fs * 2 - (b ? b.y * 0.04 : 0) + (it.bold ? 4 : 0) - (tx.length > 26 ? 6 : 0);
    cands.push({ tx, score, y: b ? b.y : 9999 });
  }
  cands.sort((a, b) => b.score - a.score || a.y - b.y);
  return cands.length ? cands[0].tx.slice(0, 18) : fallback;
}

/**
 * Build ordered display entries: either { type: "group", id, name, realGroup, memberIds, source }
 * or { type: "item", id }.
 */
export function buildLayerTree(stackIds, fig, sc) {
  const assigned = new Set();
  const entries = [];
  const figW = Number(fig?.width || 900);
  const figH = Number(fig?.height || 540);
  const figArea = Math.max(figW * figH, 1);

  const itemsById = new Map();
  for (const id of stackIds) {
    const it = findItem(id, fig);
    if (it) itemsById.set(id, it);
  }

  // 1. Subfigure panel containers (highest priority)
  const panels = [];
  for (const id of stackIds) {
    const it = itemsById.get(id);
    if (it?.isPanelContainer) panels.push({ id, it, box: _itemBox(id, it) });
  }
  for (const p of panels) {
    if (assigned.has(p.id)) continue;
    const mems = [p.id];
    if (p.it.panelLabelId && itemsById.has(p.it.panelLabelId)) mems.push(p.it.panelLabelId);
    for (const cid of (p.it.panelContentIds || [])) {
      if (itemsById.has(cid) && !mems.includes(cid)) mems.push(cid);
    }
    if (p.box) {
      for (const id of stackIds) {
        if (assigned.has(id) || mems.includes(id)) continue;
        const b = _itemBox(id, itemsById.get(id));
        if (!b) continue;
        const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        if (cx >= p.box.x - 4 && cx <= p.box.x + p.box.width + 4 && cy >= p.box.y - 4 && cy <= p.box.y + p.box.height + 4) {
          if (b.width * b.height <= p.box.width * p.box.height * 1.05) mems.push(id);
        }
      }
    }
    const cleanMems = mems.filter((m) => !assigned.has(m));
    if (cleanMems.length) {
      cleanMems.forEach((m) => assigned.add(m));
      const nm = _pickHeadingName(cleanMems.filter((m) => m !== p.it.panelLabelId), fig, sc, p.it.label || `面板 ${p.it.panelKey || ""}`.trim());
      entries.push({ type: "group", id: `auto_panel_${p.id}`, name: nm, realGroup: null, memberIds: cleanMems, source: "panel" });
    }
  }

  // 2. Explicit saved groups (sc.groups)
  for (const grp of (sc?.groups || [])) {
    const mems = groupMemberIds(grp).filter((mid) => itemsById.has(mid) && !assigned.has(mid));
    if (!mems.length) continue;
    mems.forEach((m) => assigned.add(m));
    const nm = (grp.name && String(grp.name).trim()) || _pickHeadingName(mems, fig, sc, "组合");
    entries.push({ type: "group", id: grp.id, name: nm, realGroup: grp, memberIds: mems, source: "explicit" });
  }

  // 3. Exploded parts (grouped by explodedFrom or "原名·小框N" prefix)
  const expBuckets = new Map();
  for (const id of stackIds) {
    if (assigned.has(id)) continue;
    const it = itemsById.get(id);
    if (!it || !it.isAdded) continue;
    let origin = String(it.explodedFrom || "").trim();
    if (!origin && String(it.label || "").includes("·")) {
      const idx = String(it.label).lastIndexOf("·");
      const tail = String(it.label).slice(idx + 1).trim();
      if (/^(小框|图形|路径|零件|文字)\d*$/.test(tail)) origin = String(it.label).slice(0, idx).trim();
    }
    if (origin) {
      if (!expBuckets.has(origin)) expBuckets.set(origin, []);
      expBuckets.get(origin).push(id);
    }
  }
  for (const [origin, mems] of expBuckets.entries()) {
    if (mems.length < 2) continue;
    mems.forEach((m) => assigned.add(m));
    entries.push({ type: "group", id: `auto_exp_${origin}`, name: origin.slice(0, 18), realGroup: null, memberIds: mems, source: "exploded" });
  }

  // 4. Spatial grouping for flat dense scenes (>= 12 remaining items)
  const rem = stackIds.filter((id) => !assigned.has(id));
  if (rem.length >= 12) {
    // 4a: Group by enclosing card/container boxes (area between 2.5% and 55% of canvas)
    const containers = [];
    for (const id of rem) {
      const it = itemsById.get(id);
      if (!it || (it.kind !== "plate" && it.addType !== "shape")) continue;
      if (it.addType === "shape" && !["rect", "roundrect", "dashed_frame", "card", "panel_box", "bracket_box"].includes(it.shapeType)) continue;
      const b = _itemBox(id, it);
      if (!b) continue;
      const ar = (b.width * b.height) / figArea;
      if (ar >= 0.025 && ar <= 0.58) containers.push({ id, b, area: b.width * b.height });
    }
    // Smallest containers first so nested cards capture inner items cleanly
    containers.sort((a, b) => a.area - b.area);
    let cardIdx = 0;
    for (const c of containers) {
      if (assigned.has(c.id)) continue;
      const mems = [c.id];
      for (const id of rem) {
        if (assigned.has(id) || id === c.id) continue;
        const b = _itemBox(id, itemsById.get(id));
        if (!b) continue;
        const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        if (cx >= c.b.x - 4 && cx <= c.b.x + c.b.width + 4 && cy >= c.b.y - 4 && cy <= c.b.y + c.b.height + 4 && b.width * b.height <= c.area * 1.02) {
          mems.push(id);
        }
      }
      if (mems.length >= 3) {
        cardIdx += 1;
        mems.forEach((m) => assigned.add(m));
        const nm = _pickHeadingName(mems, fig, sc, `模块区域 ${cardIdx}`);
        entries.push({ type: "group", id: `auto_box_${c.id}`, name: nm, realGroup: null, memberIds: mems, source: "spatial" });
      }
    }

    // 4b: Remaining ungrouped items -> proximity clusters (<= 34px gap) when still dense
    const left = rem.filter((id) => !assigned.has(id));
    if (left.length >= 10) {
      const boxes = new Map(left.map((id) => [id, _itemBox(id, itemsById.get(id))]));
      const visited = new Set();
      let clIdx = 0;
      const nearEnough = (a, b) => {
        if (!a || !b) return false;
        const gx = Math.max(a.x - (b.x + b.width), b.x - (a.x + a.width), 0);
        const gy = Math.max(a.y - (b.y + b.height), b.y - (a.y + a.height), 0);
        return Math.hypot(gx, gy) <= 28;
      };
      for (const seed of left) {
        if (visited.has(seed)) continue;
        const comp = [];
        const q = [seed];
        visited.add(seed);
        while (q.length) {
          const cur = q.shift();
          comp.push(cur);
          const cb = boxes.get(cur);
          if (!cb || (cb.width * cb.height) / figArea > 0.45) continue;
          for (const cand of left) {
            if (visited.has(cand)) continue;
            const nb = boxes.get(cand);
            if (!nb || (nb.width * nb.height) / figArea > 0.45) continue;
            if (nearEnough(cb, nb)) {
              visited.add(cand);
              q.push(cand);
            }
          }
        }
        if (comp.length >= 3) {
          clIdx += 1;
          comp.forEach((m) => assigned.add(m));
          const nm = _pickHeadingName(comp, fig, sc, `邻近图形组 ${clIdx}`);
          entries.push({ type: "group", id: `auto_prox_${clIdx}_${comp[0]}`, name: nm, realGroup: null, memberIds: comp, source: "spatial" });
        }
      }
    }
  }

  // Remaining ungrouped individual items
  for (const id of stackIds) {
    if (!assigned.has(id)) entries.push({ type: "item", id });
  }
  return entries;
}
