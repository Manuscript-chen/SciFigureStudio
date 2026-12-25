/* Layers Panel: Auto-Grouped & Collapsed Tree, Human Chinese Names, Double-Click Rename, Drag Reorder/Re-Group, Multi-Select Batch Bar & Instant Undo Delete */

import { buildLayerTree, friendlyLayerName, isItemHidden } from "/js/layer-grouping.js";
import { APP, bindImeGuard, commitChange, escAttr, findItem, getCurFig, getScene, groupMemberIds, isLocked, pushHistory, showToast, undo } from "/js/state.js";
import { renderCanvas } from "/js/svg-render.js";
import { groupSelected, nudgeZOrder } from "/js/wps-commands.js";

const EYE_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8s-2.5 4.5-6.5 4.5S1.5 8 1.5 8z"/><circle cx="8" cy="8" r="2"/></svg>`;
const EYE_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 2l12 12M5.5 4.2A6.8 6.8 0 0 1 8 3.5c4 0 6.5 4.5 6.5 4.5a11 11 0 0 1-2.2 2.7M3.7 5.3A11 11 0 0 0 1.5 8s2.5 4.5 6.5 4.5a6.5 6.5 0 0 0 2.5-.5"/></svg>`;
const LOCK_ON_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 5 0V7"/></svg>`;
const LOCK_OFF_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.2a2.5 2.5 0 0 1 4.6-1.3"/></svg>`;
const CHEV_R_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5L10.5 8 6 12.5"/></svg>`;
const CHEV_D_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 6L8 10.5 12.5 6"/></svg>`;
const MORE_SVG = `<svg class="ico-xs" viewBox="0 0 16 16" fill="currentColor" stroke="none" aria-hidden="true"><circle cx="3.2" cy="8" r="1.2"/><circle cx="8" cy="8" r="1.2"/><circle cx="12.8" cy="8" r="1.2"/></svg>`;

const KIND_GLYPH = {
  text: `<path d="M3 4h10M8 4v9"/>`,
  formula: `<path d="M12 3.5H4.5L9 8l-4.5 4.5H12"/>`,
  connector: `<path d="M3 12L12 4M8 4h4v4"/>`,
  plate: `<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/>`,
  image: `<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/><path d="M3 11l3.5-3.5 2.5 2.5 2-2 2.5 2.5"/>`,
  chart: `<path d="M3.5 12.5V9M8 12.5V4M12.5 12.5V7"/>`,
  module: `<circle cx="5.5" cy="6" r="2.5"/><rect x="8.5" y="8.5" width="5" height="4.5" rx="1"/>`,
};

let _lastClickedId = "";
let _renamingLayerId = "";
let _showHiddenLayers = false;
let _dragLayerId = "";

export { friendlyLayerName };

function _glyphKey(it) {
  if (it.addType === "image") return "image";
  if (it.addType === "chart" || it.kind === "microplot") return "chart";
  if (it.kind === "text") return "text";
  if (it.kind === "formula" || it.addType === "formula") return "formula";
  if (it.addType === "connector" || it.kind === "connector") return "connector";
  if (it.kind === "plate") return "plate";
  return "module";
}

function _renderItemThumb(it) {
  if (it.addType === "image" && (it.dataUri || it.previewUrl)) {
    const src = it.cutoutActive && it.cutoutUri ? it.cutoutUri : (it.dataUri || it.previewUrl);
    return `<span class="layer-thumb-img"><img src="${escAttr(src)}" alt=""/></span>`;
  }
  if (it.addType === "shape" && it.fillHex && it.fillMode !== "none") {
    return `<span class="layer-swatch" style="background:${escAttr(it.fillHex)};border-color:${escAttr(it.strokeHex || it.fillHex)}"></span>`;
  }
  return `<svg class="layer-kind" viewBox="0 0 16 16" aria-hidden="true">${KIND_GLYPH[_glyphKey(it)]}</svg>`;
}

function _deleteLayerIds(ids, fig, sc) {
  const valid = ids.filter((id) => !isLocked(id, fig));
  if (!valid.length) { showToast("选中图层已锁定，请先解锁"); return; }
  pushHistory();
  for (const id of valid) {
    const it = findItem(id, fig);
    if (!it) continue;
    if (it.isAdded) sc.addedItems = (sc.addedItems || []).filter((x) => x.id !== id);
    else if (it.isAiRegion) { sc.aiRegions = (sc.aiRegions || []).filter((x) => x.id !== id); delete sc.blocks[id]; }
    else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = true; }
    for (const g of (sc.groups || [])) {
      if (Array.isArray(g.memberIds)) g.memberIds = g.memberIds.filter((m) => m !== id);
      if (Array.isArray(g.ids)) g.ids = g.ids.filter((m) => m !== id);
    }
  }
  sc.groups = (sc.groups || []).filter((g) => groupMemberIds(g).length >= 2);
  APP.selectedIds = APP.selectedIds.filter((x) => !valid.includes(x));
  commitChange();
  showToast(`已删除 ${valid.length} 个图层（Ctrl+Z 可撤销）`, { actionLabel: "撤销", onAction: undo });
}

function _moveLayerBefore(dragId, targetId, fig, sc) {
  if (!dragId || !targetId || dragId === targetId) return;
  const order = [...(APP.stackOrder || [])];
  const from = order.indexOf(dragId);
  const to = order.indexOf(targetId);
  if (from < 0 || to < 0) return;
  order.splice(from, 1);
  order.splice(to, 0, dragId);
  pushHistory();
  // Assign monotonic zOffset from back (bottom of list) to front (top of list)
  const total = order.length;
  for (let i = 0; i < total; i++) {
    const id = order[i];
    const zVal = total - i;
    const it = findItem(id, fig);
    if (!it) continue;
    if (it.isAdded) it.zOffset = zVal;
    else if (!it.isAiRegion) { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.zOffset = zVal; }
  }
  commitChange();
  showToast("已调整图层顺序");
}

function _moveItemIntoGroup(itemId, groupEntry, sc) {
  if (!itemId || !groupEntry) return;
  pushHistory();
  // Remove from any previous explicit group
  for (const g of (sc.groups || [])) {
    if (Array.isArray(g.memberIds)) g.memberIds = g.memberIds.filter((m) => m !== itemId);
    if (Array.isArray(g.ids)) g.ids = g.ids.filter((m) => m !== itemId);
  }
  if (groupEntry.realGroup) {
    const mem = groupEntry.realGroup.memberIds || (groupEntry.realGroup.memberIds = [...groupMemberIds(groupEntry.realGroup)]);
    if (!mem.includes(itemId)) mem.push(itemId);
  } else {
    // Promote auto-group into an explicit persistent group including the dragged item
    sc.groups = sc.groups || [];
    const mems = Array.from(new Set([...groupEntry.memberIds, itemId]));
    const gid = `grp_${Date.now().toString(36)}`;
    sc.groups.push({ id: gid, name: groupEntry.name, memberIds: mems });
    APP.expandedGroups = APP.expandedGroups || {};
    APP.expandedGroups[gid] = true;
  }
  sc.groups = (sc.groups || []).filter((g) => groupMemberIds(g).length >= 2);
  commitChange();
  showToast(`已移入分组“${groupEntry.name}”`);
}

function _removeItemFromGroups(itemId, fig, sc) {
  const it = findItem(itemId, fig);
  if (!it) return;
  pushHistory();
  for (const g of (sc.groups || [])) {
    if (Array.isArray(g.memberIds)) g.memberIds = g.memberIds.filter((m) => m !== itemId);
    if (Array.isArray(g.ids)) g.ids = g.ids.filter((m) => m !== itemId);
  }
  sc.groups = (sc.groups || []).filter((g) => groupMemberIds(g).length >= 2);
  if (it.isAdded && it.explodedFrom) delete it.explodedFrom;
  commitChange();
  showToast("已移出分组");
}

function _openLayerContextMenu(x, y, id, fig, sc, renderSidebarCb) {
  const menu = document.getElementById("ctxMenu");
  const it = findItem(id, fig);
  if (!menu || !it) return;
  const inGroup = (sc.groups || []).some((g) => groupMemberIds(g).includes(id)) || Boolean(it.explodedFrom);
  menu.innerHTML = `
    <div class="ctx-sec-title">${escAttr(friendlyLayerName(it, fig, sc))}</div>
    <button type="button" class="ctx-item" data-lact="rename"><span class="ctx-lbl">重命名</span></button>
    <div class="ctx-z-row">
      <button type="button" class="ctx-z-btn" data-lact="front">置顶</button>
      <button type="button" class="ctx-z-btn" data-lact="up">上移</button>
      <button type="button" class="ctx-z-btn" data-lact="down">下移</button>
      <button type="button" class="ctx-z-btn" data-lact="back">置底</button>
    </div>
    ${inGroup ? `<button type="button" class="ctx-item" data-lact="ungroup_one"><span class="ctx-lbl">移出分组</span></button>` : ""}
    ${APP.selectedIds.length >= 2 ? `<button type="button" class="ctx-item" data-lact="group"><span class="ctx-lbl">将已选 ${APP.selectedIds.length} 项成组</span></button>` : ""}
    <div class="drop-sep"></div>
    <button type="button" class="ctx-item danger" data-lact="delete"><span class="ctx-lbl">删除</span></button>`;
  menu.style.left = `${Math.min(x, window.innerWidth - 200)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - 200)}px`;
  menu.classList.add("open");
  menu.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => {
    const r = menu.getBoundingClientRect();
    if (r.right > window.innerWidth - 8) menu.style.left = `${Math.max(8, window.innerWidth - r.width - 8)}px`;
    if (r.bottom > window.innerHeight - 8) menu.style.top = `${Math.max(8, window.innerHeight - r.height - 8)}px`;
  });
  menu.querySelectorAll("[data-lact]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      menu.classList.remove("open");
      menu.setAttribute("aria-hidden", "true");
      const a = b.dataset.lact;
      if (a === "rename") { _renamingLayerId = id; renderSidebarCb(); }
      else if (a === "front" || a === "up" || a === "down" || a === "back") nudgeZOrder([id], a);
      else if (a === "ungroup_one") _removeItemFromGroups(id, fig, sc);
      else if (a === "group") groupSelected();
      else if (a === "delete") _deleteLayerIds([id], fig, sc);
    };
  });
}

export function renderLayersTab(body, fig, renderSidebarCb) {
  const sc = getScene(fig.id);
  APP.expandedGroups = APP.expandedGroups || {};
  const q = APP.layerSearch.trim().toLowerCase();

  const rawStack = APP.stackOrder.length ? [...APP.stackOrder] : [
    ...(sc.addedItems || []).map((x) => x.id).reverse(),
    ...(fig.blocks || []).map((x) => x.id).reverse(),
  ];
  // Collect hidden original/added items separately so they never clutter the default list
  const hiddenIds = [];
  for (const b of (fig.blocks || [])) {
    if (sc.blocks?.[b.id]?.hidden && !rawStack.includes(b.id)) hiddenIds.push(b.id);
  }
  for (const a of (sc.addedItems || [])) {
    if (a.hidden && !rawStack.includes(a.id)) hiddenIds.push(a.id);
  }
  const allVisibleIds = rawStack.filter((id) => !isItemHidden(findItem(id, fig), sc));
  const fullStack = _showHiddenLayers ? [...allVisibleIds, ...hiddenIds] : allVisibleIds;

  const matches = (it) => {
    if (!it) return false;
    if (APP.layerFilter === "text" && it.kind !== "text" && it.kind !== "formula") return false;
    if (APP.layerFilter === "graphic" && !["asset3d", "module", "microplot", "asset"].includes(it.kind)) return false;
    if (APP.layerFilter === "plate" && it.kind !== "plate") return false;
    if (APP.layerFilter === "connector" && it.kind !== "connector") return false;
    if (APP.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (q && !`${friendlyLayerName(it, fig, sc)} ${it.label || ""} ${it.text || ""}`.toLowerCase().includes(q)) return false;
    return true;
  };

  const tree = buildLayerTree(fullStack, fig, sc);
  const groupEntryMap = new Map();
  const rowsHtml = [];
  const flatOrder = [];

  const renderRow = (it, isChild = false) => {
    const hid = isItemHidden(it, sc);
    const lkd = isLocked(it.id, fig);
    const sel = APP.selectedIds.includes(it.id);
    const name = friendlyLayerName(it, fig, sc);
    const isRen = _renamingLayerId === it.id;
    return `<div class="layer-row ${sel ? "active" : ""} ${hid ? "is-dim" : ""} ${isChild ? "is-child" : ""} ${lkd ? "is-locked" : ""}" data-lid="${escAttr(it.id)}" draggable="true">
      ${_renderItemThumb(it)}
      ${isRen
        ? `<input type="text" class="layer-ren-inp" id="layerRenameInp" value="${escAttr(name)}" maxlength="40" aria-label="图层名称"/>`
        : `<span class="layer-name" data-lname="${escAttr(it.id)}">${escAttr(name)}</span>`}
      <span class="layer-pins">
        <button type="button" class="layer-mini layer-pin ${hid ? "off" : ""}" data-lhd="${escAttr(it.id)}" aria-label="${hid ? "显示" : "隐藏"}">${hid ? EYE_OFF_SVG : EYE_ON_SVG}</button>
        <button type="button" class="layer-mini layer-pin ${lkd ? "locked" : ""}" data-llk="${escAttr(it.id)}" aria-label="${lkd ? "解锁" : "锁定"}">${lkd ? LOCK_ON_SVG : LOCK_OFF_SVG}</button>
        <button type="button" class="layer-mini layer-more" data-lmore="${escAttr(it.id)}" aria-label="更多图层操作">${MORE_SVG}</button>
      </span>
    </div>`;
  };

  for (const entry of tree) {
    if (entry.type === "group") {
      const members = entry.memberIds.map((mid) => findItem(mid, fig)).filter(matches);
      if (!members.length) continue;
      groupEntryMap.set(entry.id, entry);
      const isExpanded = Boolean(q) || Boolean(APP.expandedGroups[entry.id]);
      const grpSel = entry.memberIds.some((mid) => APP.selectedIds.includes(mid));
      rowsHtml.push(`<div class="layer-group-hd ${grpSel ? "active" : ""}" data-gid="${escAttr(entry.id)}">
        <button type="button" class="layer-mini" data-gtog="${escAttr(entry.id)}" aria-label="${isExpanded ? "折叠组" : "展开组"}">${isExpanded ? CHEV_D_SVG : CHEV_R_SVG}</button>
        <span class="layer-name"><strong>${escAttr(entry.name)}</strong><span class="layer-gcnt">${members.length}</span></span>
      </div>`);
      if (isExpanded) {
        members.forEach((m) => { rowsHtml.push(renderRow(m, true)); flatOrder.push(m.id); });
      }
    } else {
      const it = findItem(entry.id, fig);
      if (!matches(it)) continue;
      rowsHtml.push(renderRow(it, false));
      flatOrder.push(it.id);
    }
  }

  const batchBar = APP.selectedIds.length >= 2 ? `<div class="layer-batch-bar">
    <div class="layer-batch-hd">
      <span class="layer-batch-cnt">已选 ${APP.selectedIds.length} 项</span>
      <button type="button" class="layer-batch-clr" id="btnLBatchClear">取消</button>
    </div>
    <div class="layer-batch-acts">
      <button type="button" class="btn-sm btn-xs" id="btnLBatchHide">隐/显</button>
      <button type="button" class="btn-sm btn-xs" id="btnLBatchLock">锁定</button>
      <button type="button" class="btn-sm btn-xs" id="btnLBatchGroup">成组</button>
      <button type="button" class="btn-sm btn-xs danger" id="btnLBatchDel">删除</button>
    </div>
  </div>` : "";

  const ungroupDrop = `<div class="layer-ungroup-drop is-hidden" id="layerUngroupDrop">拖到这里移出分组</div>`;
  const hiddenToggle = hiddenIds.length ? `<button type="button" class="layer-hidden-toggle" id="btnToggleHiddenLayers">${_showHiddenLayers ? "隐藏已隐藏项" : `显示隐藏项 (${hiddenIds.length})`}</button>` : "";

  body.innerHTML = `
    <input type="text" class="in-text" id="layerSearchInp" value="${escAttr(APP.layerSearch)}" placeholder="搜索图层..." aria-label="搜索图层"/>
    <div class="filter-pills">
      ${[["all", "全部"], ["text", "文字"], ["graphic", "图形"], ["plate", "底框"], ["connector", "连线"], ["added", "新增"]].map(([k, l]) => `<button type="button" class="f-pill ${APP.layerFilter === k ? "active" : ""}" data-lf="${k}">${l}</button>`).join("")}
    </div>
    ${batchBar}
    ${ungroupDrop}
    <div class="layer-list">${rowsHtml.join("") || `<div class="sec-sub" style="padding:12px 0;text-align:center;">无匹配图层</div>`}</div>
    ${hiddenToggle}`;

  const ls = document.getElementById("layerSearchInp");
  bindImeGuard(ls);
  ls.oninput = (e) => { APP.layerSearch = e.target.value; renderSidebarCb(); };
  body.querySelectorAll("[data-lf]").forEach((b) => { b.onclick = () => { APP.layerFilter = b.dataset.lf; renderSidebarCb(); }; });
  document.getElementById("btnToggleHiddenLayers")?.addEventListener("click", () => { _showHiddenLayers = !_showHiddenLayers; renderSidebarCb(); });

  // Multi-select batch actions
  document.getElementById("btnLBatchClear")?.addEventListener("click", () => {
    APP.selectedIds = [];
    renderCanvas();
    renderSidebarCb();
  });
  document.getElementById("btnLBatchHide")?.addEventListener("click", () => {
    pushHistory();
    const anyVis = APP.selectedIds.some((id) => !isItemHidden(findItem(id, fig), sc));
    for (const id of APP.selectedIds) {
      const it = findItem(id, fig);
      if (!it) continue;
      if (it.isAdded) it.hidden = anyVis;
      else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = anyVis; }
    }
    commitChange();
  });
  document.getElementById("btnLBatchLock")?.addEventListener("click", () => {
    pushHistory();
    const anyUnlk = APP.selectedIds.some((id) => !isLocked(id, fig));
    for (const id of APP.selectedIds) {
      const it = findItem(id, fig);
      if (!it) continue;
      if (it.isAdded) it.locked = anyUnlk;
      else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.locked = anyUnlk; }
    }
    commitChange();
  });
  document.getElementById("btnLBatchGroup")?.addEventListener("click", () => groupSelected());
  document.getElementById("btnLBatchDel")?.addEventListener("click", () => _deleteLayerIds([...APP.selectedIds], fig, sc));

  // Group expand/collapse, click-select & drop-into-group
  body.querySelectorAll("[data-gtog]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const gid = b.dataset.gtog;
      APP.expandedGroups[gid] = !APP.expandedGroups[gid];
      renderSidebarCb();
    };
  });
  body.querySelectorAll("[data-gid]").forEach((row) => {
    const gid = row.dataset.gid;
    const entry = groupEntryMap.get(gid);
    row.onclick = (e) => {
      if (e.target.closest("button")) return;
      if (!entry) return;
      APP.selectedIds = (e.ctrlKey || e.metaKey) ? Array.from(new Set([...APP.selectedIds, ...entry.memberIds])) : [...entry.memberIds];
      renderCanvas(); renderSidebarCb();
    };
    row.ondragover = (e) => { if (_dragLayerId) { e.preventDefault(); row.classList.add("is-drop-over"); } };
    row.ondragleave = () => row.classList.remove("is-drop-over");
    row.ondrop = (e) => {
      e.preventDefault();
      row.classList.remove("is-drop-over");
      if (_dragLayerId && entry) _moveItemIntoGroup(_dragLayerId, entry, sc);
      _dragLayerId = "";
    };
  });

  // Ungroup dropzone
  const uDrop = document.getElementById("layerUngroupDrop");
  if (uDrop) {
    uDrop.ondragover = (e) => { if (_dragLayerId) { e.preventDefault(); uDrop.classList.add("is-drop-over"); } };
    uDrop.ondragleave = () => uDrop.classList.remove("is-drop-over");
    uDrop.ondrop = (e) => {
      e.preventDefault();
      uDrop.classList.remove("is-drop-over");
      if (_dragLayerId) _removeItemFromGroups(_dragLayerId, fig, sc);
      _dragLayerId = "";
    };
  }

  // Row select, double-click rename, right-click menu & drag reorder
  body.querySelectorAll("[data-lid]").forEach((r) => {
    const id = r.dataset.lid;
    r.onclick = (e) => {
      if (e.target.closest("button") || e.target.closest("input")) return;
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
    };
    r.oncontextmenu = (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (!APP.selectedIds.includes(id)) { APP.selectedIds = [id]; renderCanvas(); }
      _openLayerContextMenu(e.clientX, e.clientY, id, fig, sc, renderSidebarCb);
    };
    r.ondragstart = (e) => {
      _dragLayerId = id;
      r.classList.add("is-dragging");
      e.dataTransfer?.setData("text/plain", id);
      document.getElementById("layerUngroupDrop")?.classList.remove("is-hidden");
    };
    r.ondragend = () => {
      _dragLayerId = "";
      r.classList.remove("is-dragging");
      document.getElementById("layerUngroupDrop")?.classList.add("is-hidden");
    };
    r.ondragover = (e) => { if (_dragLayerId && _dragLayerId !== id) { e.preventDefault(); r.classList.add("is-drop-over"); } };
    r.ondragleave = () => r.classList.remove("is-drop-over");
    r.ondrop = (e) => {
      e.preventDefault();
      r.classList.remove("is-drop-over");
      if (_dragLayerId && _dragLayerId !== id) _moveLayerBefore(_dragLayerId, id, fig, sc);
      _dragLayerId = "";
    };
  });

  body.querySelectorAll("[data-lname]").forEach((sp) => {
    sp.ondblclick = (e) => {
      e.stopPropagation();
      _renamingLayerId = sp.dataset.lname;
      renderSidebarCb();
    };
  });
  const renInp = document.getElementById("layerRenameInp");
  if (renInp) {
    bindImeGuard(renInp);
    renInp.focus();
    renInp.select();
    let done = false;
    const finish = (save) => {
      if (done) return;
      done = true;
      const lid = _renamingLayerId;
      const val = renInp.value.trim();
      _renamingLayerId = "";
      if (save && lid && val) {
        const it = findItem(lid, fig);
        if (it) {
          pushHistory();
          if (it.isAdded) { it.customLabel = val; it.label = val; }
          else { const bc = sc.blocks[lid] || (sc.blocks[lid] = {}); bc.customLabel = val; }
          commitChange();
          return;
        }
      }
      renderSidebarCb();
    };
    renInp.onkeydown = (e) => {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); finish(false); }
    };
    renInp.onblur = () => finish(true);
  }

  body.querySelectorAll("[data-lmore]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const r = b.getBoundingClientRect();
      _openLayerContextMenu(r.left, r.bottom + 4, b.dataset.lmore, fig, sc, renderSidebarCb);
    };
  });
  body.querySelectorAll("[data-llk]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const id = b.dataset.llk;
      const it = findItem(id, fig);
      if (!it) return;
      pushHistory();
      if (it.isAdded) it.locked = !it.locked;
      else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.locked = !bc.locked; }
      commitChange();
    };
  });
  body.querySelectorAll("[data-lhd]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const id = b.dataset.lhd;
      const it = findItem(id, fig);
      if (!it) return;
      pushHistory();
      if (it.isAdded) it.hidden = !it.hidden;
      else { const bc = sc.blocks[id] || (sc.blocks[id] = {}); bc.hidden = !bc.hidden; }
      commitChange();
    };
  });
}
