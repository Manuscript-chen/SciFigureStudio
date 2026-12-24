/* WPS Hierarchical Layers Inspector Tab (True Front-to-Back Z-Order + Parent-Child Group Tree) */

import { APP, bindImeGuard, commitChange, escAttr, findItem, getCurFig, getScene, isLocked, pushHistory } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";
import { nudgeZOrder } from "/js/wps-commands.js";

const EYE_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8s-2.5 4.5-6.5 4.5S1.5 8 1.5 8z"/><circle cx="8" cy="8" r="2"/></svg>`;
const EYE_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 2l12 12M5.5 4.2A6.8 6.8 0 0 1 8 3.5c4 0 6.5 4.5 6.5 4.5a11 11 0 0 1-2.2 2.7M3.7 5.3A11 11 0 0 0 1.5 8s2.5 4.5 6.5 4.5a6.5 6.5 0 0 0 2.5-.5"/></svg>`;
const LOCK_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7"/></svg>`;
const LOCK_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 4.6-1.3"/></svg>`;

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
    if (APP.layerFilter === "graphic" && !["asset3d", "module", "microplot"].includes(it.kind)) return false;
    if (APP.layerFilter === "plate" && it.kind !== "plate") return false;
    if (APP.layerFilter === "connector" && it.kind !== "connector") return false;
    if (APP.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (q && !(it.label || it.text || it.id).toLowerCase().includes(q)) return false;
    return true;
  };

  const renderRow = (it, isChild = false) => {
    const bc = it.isAdded ? null : sc.blocks[it.id];
    const hid = Boolean(it.isAdded ? it.hidden : (bc && bc.hidden));
    const lkd = isLocked(it.id, fig);
    const sel = APP.selectedIds.includes(it.id);
    return `<div class="layer-row ${sel ? "active" : ""} ${hid ? "is-dim" : ""} ${isChild ? "is-child" : ""}" data-lid="${it.id}">
      <span class="layer-name">${escAttr(it.label || it.text || it.id)}</span>
      <button type="button" class="layer-mini" data-lzup="${it.id}" aria-label="上移一层" title="上移一层">↑</button>
      <button type="button" class="layer-mini" data-lzdn="${it.id}" aria-label="下移一层" title="下移一层">↓</button>
      <button type="button" class="layer-mini ${lkd ? "locked" : ""}" data-llk="${it.id}" aria-label="${lkd ? "解锁" : "锁定"}" title="${lkd ? "解锁" : "锁定"}">${lkd ? LOCK_ON_SVG : LOCK_OFF_SVG}</button>
      <button type="button" class="layer-mini" data-lhd="${it.id}" aria-label="${hid ? "显示" : "隐藏"}" title="${hid ? "显示" : "隐藏"}">${hid ? EYE_OFF_SVG : EYE_ON_SVG}</button>
      <button type="button" class="layer-mini" data-ldel="${it.id}" aria-label="删除图层" title="删除此图层" style="color:#dc2626;">×</button>
    </div>`;
  };

  const renderedGroups = new Set();
  const rowsHtml = [];
  for (const id of stackIds) {
    const it = findItem(id, fig);
    if (!it) continue;
    const grp = (sc.groups || []).find((g) => (g.ids || []).includes(id));
    if (grp) {
      if (renderedGroups.has(grp.id)) continue;
      renderedGroups.add(grp.id);
      const members = (grp.ids || []).map((mid) => findItem(mid, fig)).filter(matches);
      if (!members.length) continue;
      const collapsed = Boolean(APP.collapsedGroups[grp.id]);
      const grpSel = grp.ids.some((mid) => APP.selectedIds.includes(mid));
      rowsHtml.push(`<div class="layer-group-hd ${grpSel ? "active" : ""}" data-gid="${grp.id}">
        <button type="button" class="layer-mini" data-gtog="${grp.id}" aria-label="${collapsed ? "展开组" : "折叠组"}">${collapsed ? "+" : "−"}</button>
        <span class="layer-name"><strong>组合（${members.length}）</strong></span>
      </div>`);
      if (!collapsed) members.forEach((m) => rowsHtml.push(renderRow(m, true)));
    } else if (matches(it)) {
      rowsHtml.push(renderRow(it, false));
    }
  }

  body.innerHTML = `
    <input type="text" class="in-text" id="layerSearchInp" value="${escAttr(APP.layerSearch)}" placeholder="搜索图层或文字..." aria-label="搜索图层"/>
    <div class="filter-pills">
      ${[["all", "全部"], ["text", "字/式"], ["graphic", "图形"], ["plate", "底框"], ["connector", "连线"], ["added", "新增"]].map(([k, l]) => `<button type="button" class="f-pill ${APP.layerFilter === k ? "active" : ""}" data-lf="${k}">${l}</button>`).join("")}
    </div>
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
  body.querySelectorAll("[data-gid]").forEach((row) => row.onclick = () => {
    const grp = (sc.groups || []).find((g) => g.id === row.dataset.gid);
    if (grp) { APP.selectedIds = [...grp.ids]; renderCanvas(); renderSidebarCb(); }
  });
  body.querySelectorAll("[data-lid]").forEach((r) => r.onclick = (e) => {
    if (e.target.closest("button")) return;
    APP.selectedIds = [r.dataset.lid];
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
    if (isLocked(id, fig)) return;
    const it = findItem(id, fig);
    if (!it) return;
    pushHistory();
    if (it.isAdded) sc.addedItems = (sc.addedItems || []).filter((x) => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = (sc.aiRegions || []).filter((x) => x.id !== id); delete sc.blocks[id]; }
    else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = true; }
    APP.selectedIds = APP.selectedIds.filter((x) => x !== id);
    commitChange();
    renderSidebarCb();
  });
}
