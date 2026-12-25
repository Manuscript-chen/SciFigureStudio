/* Layers Panel: real front-to-back order, group tree, Ctrl/Shift multi-select, readable names, hover-only row tools, two-step delete */

import { SHAPES_CATALOG } from "/js/catalogs.js";
import { FULL_SHAPE_SECTIONS } from "/js/shapes-extended.js";
import { APP, bindImeGuard, commitChange, escAttr, findItem, getCurFig, getScene, groupMemberIds, isLocked, pushHistory, showToast } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";
import { nudgeZOrder } from "/js/wps-commands.js";

const EYE_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8s-2.5 4.5-6.5 4.5S1.5 8 1.5 8z"/><circle cx="8" cy="8" r="2"/></svg>`;
const EYE_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 2l12 12M5.5 4.2A6.8 6.8 0 0 1 8 3.5c4 0 6.5 4.5 6.5 4.5a11 11 0 0 1-2.2 2.7M3.7 5.3A11 11 0 0 0 1.5 8s2.5 4.5 6.5 4.5a6.5 6.5 0 0 0 2.5-.5"/></svg>`;
const LOCK_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7"/></svg>`;
const LOCK_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 4.6-1.3"/></svg>`;
const KIND_GLYPH = {
  text: `<path d="M3 4h10M8 4v9"/>`,
  formula: `<path d="M12 3.5H4.5L9 8l-4.5 4.5H12"/>`,
  connector: `<path d="M3 12L12 4M8 4h4v4"/>`,
  plate: `<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/>`,
  image: `<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/><path d="M3 11l3.5-3.5 2.5 2.5 2-2 2.5 2.5"/>`,
  chart: `<path d="M3.5 12.5V9M8 12.5V4M12.5 12.5V7"/>`,
  module: `<circle cx="5.5" cy="6" r="2.5"/><rect x="8.5" y="8.5" width="5" height="4.5" rx="1"/>`,
};
let _pendingDelete = "";
let _pendingTimer = null;
let _lastClickedId = "";

const _shapeNameCache = new Map([
  ...SHAPES_CATALOG.map((s) => [s.id, s.name]),
  ...FULL_SHAPE_SECTIONS.flatMap((sec) => (sec.items || []).map((s) => [s.id, s.name])),
]);
const CONN_NAMES = { straight: "直线", elbow: "折线", curved: "曲线", spline: "平滑曲线", curved_block: "宽弧箭头", solid_block_arrow: "粗箭头", block_arrow: "块箭头", bi_arrow: "双向箭头", dashed_arrow: "虚线箭头" };

function _glyphKey(it) {
  if (it.addType === "image") return "image";
  if (it.addType === "chart" || it.kind === "microplot") return "chart";
  if (it.kind === "text") return "text";
  if (it.kind === "formula" || it.addType === "formula") return "formula";
  if (it.addType === "connector" || it.kind === "connector") return "connector";
  if (it.kind === "plate") return "plate";
  return "module";
}

function _firstLine(v) {
  return String(v || "").split(/\r?\n/)[0].trim();
}

export function friendlyLayerName(it, fig) {
  if (it.addType === "connector") {
    const fig0 = fig || getCurFig();
    const near = (x, y) => {
      let best = "", bestD = 60;
      for (const [id, b] of Object.entries(APP.bboxMap || {})) {
        if (id === it.id) continue;
        const o = findItem(id, fig0);
        const lbl = _firstLine(o?.innerText || o?.text || (o?.kind === "text" ? o?.label : ""));
        if (!lbl) continue;
        const dx = Math.max(b.x - x, 0, x - (b.x + b.width)), dy = Math.max(b.y - y, 0, y - (b.y + b.height));
        const d = Math.hypot(dx, dy);
        if (d < bestD) { bestD = d; best = lbl.slice(0, 6); }
      }
      return best;
    };
    const a = near(it.x, it.y), b = near(it.x2, it.y2);
    const style = CONN_NAMES[it.connStyle] || "连线";
    return a || b ? `${style}：${a || "…"} → ${b || "…"}` : style;
  }
  const txt = _firstLine(it.innerText || it.text);
  if (it.isPanelContainer) return _firstLine(it.label) || `子图面板 ${it.panelKey || ""}`.trim();
  if (it.addType === "shape") {
    const nm = _shapeNameCache.get(it.shapeType) || String(it.label || "").replace(/^形状·/, "") || "形状";
    return txt ? `${nm}「${txt.slice(0, 10)}」` : nm;
  }
  if (it.kind === "text") return txt || _firstLine(it.label) || "文字";
  return _firstLine(it.label) || txt || (it.addType === "image" ? "图片" : "图形");
}

export function renderLayersTab(body, fig, renderSidebarCb) {
  const sc = getScene(fig.id);
  const q = APP.layerSearch.trim().toLowerCase();
  const stackIds = APP.stackOrder.length ? APP.stackOrder : [
    ...(sc.addedItems || []).map((x) => x.id).reverse(),
    ...(fig.blocks || []).map((x) => x.id).reverse(),
  ];

  const matches = (it) => {
    if (!it) return false;
    if (APP.layerFilter === "text" && it.kind !== "text" && it.kind !== "formula") return false;
    if (APP.layerFilter === "graphic" && !["asset3d", "module", "microplot", "asset"].includes(it.kind)) return false;
    if (APP.layerFilter === "plate" && it.kind !== "plate") return false;
    if (APP.layerFilter === "connector" && it.kind !== "connector") return false;
    if (APP.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (q && !`${friendlyLayerName(it, fig)} ${it.label || ""} ${it.text || ""}`.toLowerCase().includes(q)) return false;
    return true;
  };

  const renderRow = (it, isChild = false) => {
    const bc = it.isAdded ? null : sc.blocks[it.id];
    const hid = Boolean(it.isAdded ? it.hidden : (bc && bc.hidden));
    const lkd = isLocked(it.id, fig);
    const sel = APP.selectedIds.includes(it.id);
    const armed = _pendingDelete === it.id;
    const name = friendlyLayerName(it, fig);
    return `<div class="layer-row ${sel ? "active" : ""} ${hid ? "is-dim" : ""} ${isChild ? "is-child" : ""} ${lkd ? "is-locked" : ""}" data-lid="${it.id}">
      <svg class="layer-kind" viewBox="0 0 16 16" aria-hidden="true">${KIND_GLYPH[_glyphKey(it)]}</svg>
      <span class="layer-name">${escAttr(name)}</span>
      <span class="layer-tools">
        <button type="button" class="layer-mini" data-lzup="${it.id}" aria-label="上移一层">↑</button>
        <button type="button" class="layer-mini" data-lzdn="${it.id}" aria-label="下移一层">↓</button>
        <button type="button" class="layer-mini danger ${armed ? "armed" : ""}" data-ldel="${it.id}" aria-label="${armed ? "再点一次确认删除" : "删除图层"}">${armed ? "删?" : "×"}</button>
      </span>
      <span class="layer-pins">
        <button type="button" class="layer-mini layer-pin ${lkd ? "locked" : ""}" data-llk="${it.id}" aria-label="${lkd ? "解锁" : "锁定"}">${lkd ? LOCK_ON_SVG : LOCK_OFF_SVG}</button>
        <button type="button" class="layer-mini layer-pin ${hid ? "off" : ""}" data-lhd="${it.id}" aria-label="${hid ? "显示" : "隐藏"}">${hid ? EYE_OFF_SVG : EYE_ON_SVG}</button>
      </span>
    </div>`;
  };

  const renderedGroups = new Set();
  const rowsHtml = [];
  const flatOrder = [];
  for (const id of stackIds) {
    const it = findItem(id, fig);
    if (!it) continue;
    const grp = (sc.groups || []).find((g) => groupMemberIds(g).includes(id));
    if (grp) {
      if (renderedGroups.has(grp.id)) continue;
      renderedGroups.add(grp.id);
      const memIds = groupMemberIds(grp);
      const members = memIds.map((mid) => findItem(mid, fig)).filter(matches);
      if (!members.length) continue;
      const collapsed = Boolean(APP.collapsedGroups[grp.id]);
      const grpSel = memIds.some((mid) => APP.selectedIds.includes(mid));
      rowsHtml.push(`<div class="layer-group-hd ${grpSel ? "active" : ""}" data-gid="${grp.id}">
        <button type="button" class="layer-mini" data-gtog="${grp.id}" aria-label="${collapsed ? "展开组" : "折叠组"}">${collapsed ? "+" : "−"}</button>
        <span class="layer-name"><strong>${escAttr(grp.name || "组合")}</strong>（${members.length} 项）</span>
      </div>`);
      if (!collapsed) members.forEach((m) => { rowsHtml.push(renderRow(m, true)); flatOrder.push(m.id); });
    } else if (matches(it)) {
      rowsHtml.push(renderRow(it, false));
      flatOrder.push(it.id);
    }
  }

  body.innerHTML = `
    <input type="text" class="in-text" id="layerSearchInp" value="${escAttr(APP.layerSearch)}" placeholder="搜索图层或文字..." aria-label="搜索图层"/>
    <div class="filter-pills">
      ${[["all", "全部"], ["text", "文字"], ["graphic", "图形"], ["plate", "底框"], ["connector", "连线"], ["added", "新增"]].map(([k, l]) => `<button type="button" class="f-pill ${APP.layerFilter === k ? "active" : ""}" data-lf="${k}">${l}</button>`).join("")}
    </div>
    <div class="layer-hint">按住 Ctrl 点选可多选，Shift 连选一段</div>
    <div class="layer-list">${rowsHtml.join("") || `<div class="sec-sub" style="padding:12px 0;text-align:center;">无匹配图层</div>`}</div>`;

  const ls = document.getElementById("layerSearchInp");
  bindImeGuard(ls);
  ls.oninput = (e) => { APP.layerSearch = e.target.value; renderSidebarCb(); };
  body.querySelectorAll("[data-lf]").forEach((b) => b.onclick = () => { APP.layerFilter = b.dataset.lf; renderSidebarCb(); });
  body.querySelectorAll("[data-gtog]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    APP.collapsedGroups[b.dataset.gtog] = !APP.collapsedGroups[b.dataset.gtog];
    renderSidebarCb();
  });
  body.querySelectorAll("[data-gid]").forEach((row) => row.onclick = (e) => {
    const grp = (sc.groups || []).find((g) => g.id === row.dataset.gid);
    if (!grp) return;
    const mem = groupMemberIds(grp);
    APP.selectedIds = (e.ctrlKey || e.metaKey) ? Array.from(new Set([...APP.selectedIds, ...mem])) : [...mem];
    renderCanvas(); renderSidebarCb();
  });
  body.querySelectorAll("[data-lid]").forEach((r) => r.onclick = (e) => {
    if (e.target.closest("button")) return;
    const id = r.dataset.lid;
    if (e.shiftKey && _lastClickedId && flatOrder.includes(_lastClickedId)) {
      const a = flatOrder.indexOf(_lastClickedId), b = flatOrder.indexOf(id);
      const span = flatOrder.slice(Math.min(a, b), Math.max(a, b) + 1);
      APP.selectedIds = Array.from(new Set([...APP.selectedIds, ...span]));
    } else if (e.ctrlKey || e.metaKey) {
      APP.selectedIds = APP.selectedIds.includes(id) ? APP.selectedIds.filter((x) => x !== id) : [...APP.selectedIds, id];
      _lastClickedId = id;
    } else {
      APP.selectedIds = [id];
      _lastClickedId = id;
    }
    renderCanvas(); renderSidebarCb();
  });
  body.querySelectorAll("[data-lzup]").forEach((b) => b.onclick = (e) => { e.stopPropagation(); nudgeZOrder([b.dataset.lzup], "up"); });
  body.querySelectorAll("[data-lzdn]").forEach((b) => b.onclick = (e) => { e.stopPropagation(); nudgeZOrder([b.dataset.lzdn], "down"); });
  body.querySelectorAll("[data-llk]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    const id = b.dataset.llk;
    const it = findItem(id, fig);
    if (!it) return;
    pushHistory();
    if (it.isAdded) it.locked = !it.locked;
    else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.locked = !bc.locked; }
    commitChange();
  });
  body.querySelectorAll("[data-lhd]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    const id = b.dataset.lhd;
    const it = findItem(id, fig);
    pushHistory();
    if (it && it.isAdded) it.hidden = !it.hidden;
    else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = !bc.hidden; }
    commitChange();
  });
  body.querySelectorAll("[data-ldel]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    const id = b.dataset.ldel;
    if (isLocked(id, fig)) { showToast("该图层已锁定，先解锁再删除"); return; }
    if (_pendingDelete !== id) {
      _pendingDelete = id;
      clearTimeout(_pendingTimer);
      _pendingTimer = setTimeout(() => { _pendingDelete = ""; renderSidebarCb(); }, 2600);
      renderSidebarCb();
      return;
    }
    _pendingDelete = "";
    clearTimeout(_pendingTimer);
    const it = findItem(id, fig);
    if (!it) return;
    pushHistory();
    if (it.isAdded) sc.addedItems = (sc.addedItems || []).filter((x) => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = (sc.aiRegions || []).filter((x) => x.id !== id); delete sc.blocks[id]; }
    else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = true; }
    APP.selectedIds = APP.selectedIds.filter((x) => x !== id);
    commitChange();
    showToast("已删除，Ctrl+Z 可撤销");
  });
}
