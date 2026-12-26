/* Full Bioicons (2,829 Scientific SVGs) Paginated Browser, Used/Favorites Hub & Project Asset Persistence */

import { translateBioCategory, translateBioiconName } from "/js/bioicons-zh.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { insertPhotoOntoCanvas } from "/js/specimen-tools.js";
import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, humanError, isLatestSeq, nextSeq, pushHistory, showToast } from "/js/state.js";

function _friendlyBioError(res, fallback) {
  const raw = String(humanError(res, fallback) || "").trim();
  if (!raw || /Traceback|Errno|URLError|TimeoutError|HTTPError|Exception|File "/i.test(raw)) return fallback;
  if (raw.length > 96 && !/[\u4e00-\u9fff]/.test(raw)) return fallback;
  return raw;
}

const _bioState = {
  cat: "all",
  page: 1,
  pageSize: 24,
  total: 2829,
  filteredTotal: 0,
  cachedCount: 0,
  offlineOnly: false,
  totalPages: 1,
  categories: [],
  items: [],
  loading: false,
  lastQueryKey: "",
  showAllCats: false,
};

let _projAssets = [];
let _projAssetsLoaded = false;

export function getBioFullTotal() {
  return _bioState.total || 2829;
}

export async function refreshProjectSavedAssets() {
  const r = await apiGet("/api/assets/project");
  const list = Array.isArray(r?.items) ? r.items : (Array.isArray(r?.assets) ? r.assets : null);
  if (r.ok && list) {
    _projAssets = list;
    _projAssetsLoaded = true;
  }
  return _projAssets;
}

export async function saveOnlineAssetToProject(asset) {
  if (!asset || !asset.localPath) {
    showToast("该素材尚未缓存到本地，请先检索后再保存");
    return false;
  }
  const r = await apiPost("/api/assets/save-to-project", {
    path: asset.localPath,
    title: asset.title || "在线素材",
    kind: asset.kind || "photo",
    source: asset.source || "在线检索",
    license: asset.license || "Open",
  });
  if (r.ok) {
    _projAssetsLoaded = false;
    await refreshProjectSavedAssets();
    showToast(`已永久保存到项目素材库：${r.asset?.title || asset.title}`);
    return true;
  }
  showToast(_friendlyBioError(r, "保存到项目素材库失败，请稍后重试"));
  return false;
}

export async function renderBioiconsFullTab({
  tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive = () => true,
}) {
  const q = String(query || "").trim();
  const key = `${q}|${_bioState.cat}|${_bioState.page}|${_bioState.offlineOnly ? 1 : 0}`;
  if (key !== _bioState.lastQueryKey) {
    _bioState.loading = true;
    _bioState.lastQueryKey = key;
    const seq = nextSeq("bioicons_full");
    gridHost.innerHTML = `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">正在加载科研矢量全库（Bioicons 2,829 枚）...</div>`;
    const qs = new URLSearchParams({
      q, cat: _bioState.cat, page: String(_bioState.page), pageSize: String(_bioState.pageSize),
    });
    if (_bioState.offlineOnly) qs.set("offlineOnly", "1");
    const res = await apiGet(`/api/bioicons/index?${qs.toString()}`);
    if (!isLatestSeq("bioicons_full", seq) || !isStillActive()) return;
    _bioState.loading = false;
    if (res.ok) {
      _bioState.total = res.total || 2829;
      _bioState.filteredTotal = res.filteredTotal || 0;
      if (typeof res.cachedCount === "number") _bioState.cachedCount = res.cachedCount;
      _bioState.page = res.page || 1;
      _bioState.totalPages = res.totalPages || 1;
      _bioState.categories = res.categories || [];
      _bioState.items = res.items || [];
    } else {
      _bioState.items = [];
      showToast(_friendlyBioError(res, "生物医学矢量索引读取失败，请稍后重试"));
    }
  }

  const cats = _bioState.categories.length ? _bioState.categories : [{ id: "all", name: "全部分类", count: _bioState.total }];
  const shownCats = _bioState.showAllCats ? cats : cats.slice(0, 9);
  const offlinePill = `<button type="button" class="ic-tab bf-offline-pill ${_bioState.offlineOnly ? "active" : ""}" id="btnBfOfflineOnly" aria-pressed="${_bioState.offlineOnly}">仅看离线秒用${_bioState.cachedCount > 0 ? ` (${_bioState.cachedCount})` : ""}</button>`;
  tabsHost.innerHTML = offlinePill
    + shownCats.map((c) => `<button type="button" class="ic-tab ${_bioState.cat === c.id ? "active" : ""}" data-bfcat="${escAttr(c.id)}">${escAttr(translateBioCategory(c.id, c.name))} (${c.count})</button>`).join("")
    + (cats.length > 9 ? `<button type="button" class="ic-tab" id="btnToggleBfCats">${_bioState.showAllCats ? "收起分类" : `展开全部 ${cats.length} 类`}</button>` : "");

  document.getElementById("btnBfOfflineOnly")?.addEventListener("click", () => {
    _bioState.offlineOnly = !_bioState.offlineOnly;
    _bioState.page = 1;
    _bioState.lastQueryKey = "";
    renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
  });
  tabsHost.querySelectorAll("[data-bfcat]").forEach((b) => {
    b.onclick = () => {
      _bioState.cat = b.dataset.bfcat;
      _bioState.page = 1;
      _bioState.lastQueryKey = "";
      renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
    };
  });
  document.getElementById("btnToggleBfCats")?.addEventListener("click", () => {
    _bioState.showAllCats = !_bioState.showAllCats;
    renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
  });

  if (!_bioState.items.length) {
    gridHost.innerHTML = _bioState.offlineOnly
      ? `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">当前筛选下暂无本地离线缓存的 Bioicons 矢量。<button type="button" class="btn-sm btn-xs" id="btnBfShowAll" style="margin-left:8px;">查看全部 ${_bioState.total} 枚</button></div>`
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">未找到匹配的 Bioicons 科研矢量（支持中英文搜索，如 cell、antibody、microscope、细胞、DNA）</div>`;
    document.getElementById("btnBfShowAll")?.addEventListener("click", () => {
      _bioState.offlineOnly = false;
      _bioState.page = 1;
      _bioState.lastQueryKey = "";
      renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
    });
    return;
  }

  const BLANK_PX = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
  const cardsHtml = _bioState.items.map((it) => {
    const isFav = favorites.has(it.id);
    const label = translateBioiconName(it.name, it.category);
    const catZh = translateBioCategory(it.category);
    const readyTag = it.cached ? `<span class="bf-ready-tag">离线就绪</span>` : "";
    return `<div class="ic-tile-wrap">
      <button type="button" class="ic-tile bio-tile" data-pick-bf="${escAttr(it.id)}">
        <div class="bio-stage"><img src="${BLANK_PX}" data-bf-src="${escAttr(it.previewUrl)}" alt="${escAttr(label)}" style="opacity:0;transition:opacity 0.14s ease;"/></div>
        <span>${escAttr(label.slice(0, 20))}</span>
        <span class="bio-meta">${escAttr(catZh.slice(0, 10))}${readyTag}</span>
      </button>
      <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-bf="${escAttr(it.id)}" aria-label="收藏 ${escAttr(label)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button>
    </div>`;
  }).join("");

  const pagerHtml = `<div class="ic-pager" style="grid-column:1/-1;">
    <span class="sec-sub">共 ${_bioState.filteredTotal} 枚（全库 ${_bioState.total} 枚） · 第 ${_bioState.page} / ${_bioState.totalPages} 页</span>
    <div class="row" style="gap:6px;">
      <button type="button" class="btn-sm btn-xs" id="btnBfPrev" ${_bioState.page <= 1 ? "disabled" : ""}>上一页</button>
      <button type="button" class="btn-sm btn-xs" id="btnBfNext" ${_bioState.page >= _bioState.totalPages ? "disabled" : ""}>下一页</button>
    </div>
  </div>`;

  gridHost.innerHTML = cardsHtml + pagerHtml;
  // Concurrency-limited preview loader (max 3 sockets) so browser HTTP/1.1 pool NEVER starves search/paginate/insert API calls
  const prevSeq = nextSeq("bioicons_prev");
  const imgs = Array.from(gridHost.querySelectorAll("img[data-bf-src]"));
  let idxPtr = 0;
  const loadWorker = () => {
    if (!isLatestSeq("bioicons_prev", prevSeq) || idxPtr >= imgs.length) return;
    const im = imgs[idxPtr++];
    if (!im.isConnected) return;
    im.onload = () => { im.style.opacity = "1"; loadWorker(); };
    im.onerror = () => loadWorker();
    im.src = im.dataset.bfSrc;
  };
  for (let w = 0; w < 3; w++) loadWorker();

  gridHost.querySelectorAll("[data-pick-bf]").forEach((btn) => {
    btn.onclick = () => insertBioiconFullItem(btn.dataset.pickBf, { swapTargetId, onInserted });
  });
  gridHost.querySelectorAll("[data-fav-bf]").forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      onToggleFav(btn.dataset.favBf);
    };
  });
  document.getElementById("btnBfPrev")?.addEventListener("click", () => {
    if (_bioState.page > 1) {
      _bioState.page -= 1;
      _bioState.lastQueryKey = "";
      renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
    }
  });
  document.getElementById("btnBfNext")?.addEventListener("click", () => {
    if (_bioState.page < _bioState.totalPages) {
      _bioState.page += 1;
      _bioState.lastQueryKey = "";
      renderBioiconsFullTab({ tabsHost, gridHost, query, favorites, onToggleFav, onInserted, swapTargetId, isStillActive });
    }
  });
}

export function resetBioFullQuery() {
  _bioState.page = 1;
  _bioState.lastQueryKey = "";
}

export async function insertBioiconFullItem(iconId, { swapTargetId = null, onInserted = () => {} } = {}) {
  const fig = getCurFig();
  if (!fig || !iconId) return;
  showToast("正在加载可编辑科研矢量...", { sticky: true });
  const r = await apiPost("/api/bioicons/fetch", { id: iconId, saveToProject: true });
  if (!r.ok || !r.svgMarkup) {
    showToast(_friendlyBioError(r, "当前网络暂不可达或该矢量拉取失败，可先切“仅看离线秒用”选用本地就绪矢量"));
    return;
  }
  const sc = getScene(fig.id);
  const uid = `bf_${Date.now().toString(36).slice(-5)}`;
  const vb = String(r.viewBox || "0 0 100 100").trim().split(/[\s,]+/).map(Number);
  const vw = Math.max(vb[2] || 100, 1), vh = Math.max(vb[3] || 100, 1);
  const fit = Math.min(128 / vw, 112 / vh);
  const bw = Math.max(28, Math.round(vw * fit));
  const bh = Math.max(28, Math.round(vh * fit));
  const slot = findOpenCanvasSlot(bw, bh, fig);
  const label = String(r.name || "科研矢量").replace(/[-_]+/g, " ").slice(0, 26);

  pushHistory();
  if (swapTargetId) {
    const it = findItem(swapTargetId, fig);
    if (it && it.isAdded && it.addType === "raw_svg") {
      it.rawViewBox = r.viewBox || "0 0 100 100";
      it.svgMarkup = r.svgMarkup;
      it.bioId = r.id;
      it.bioCat = r.category;
      it.label = label;
      it.colorHex = "";
      it.fillHex = "";
      onInserted();
      commitChange();
      showToast(`已互换为科研矢量“${label}”（支持改色与拆解）`);
      return;
    }
  }
  const item = {
    id: `add_${uid}`,
    isAdded: true,
    addType: "raw_svg",
    kind: "asset",
    bioId: r.id,
    bioCat: r.category,
    label,
    rawViewBox: r.viewBox || "0 0 100 100",
    svgMarkup: r.svgMarkup,
    origX: slot.x, origY: slot.y, origW: bw, origH: bh,
    x: slot.x, y: slot.y, w: bw, h: bh,
    scale: 1, rotate: 0, zOffset: 16, locked: false,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  _projAssetsLoaded = false;
  window.dispatchEvent(new CustomEvent("sfs:project-assets-updated", { detail: { id: r.id } }));
  onInserted();
  commitChange();
  showToast(`已插入科研矢量“${label}”（纯矢量可编辑、可右侧改色与打散）`);
}

export async function renderUsedAndFavoritesTab({
  tabsHost, gridHost, query, favorites, catalogs, onPickSpecimen, onPickBio, onPickLucide, onPickPhoto, onInserted, swapTargetId, isStillActive = () => true,
}) {
  nextSeq("bioicons_prev");
  if (!_projAssetsLoaded) {
    gridHost.innerHTML = `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">正在读取已用与收藏素材...</div>`;
    await refreshProjectSavedAssets();
  }
  if (!isStillActive()) return;
  const q = String(query || "").trim().toLowerCase();
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;

  // Collect used assets in current figure
  const usedList = [];
  const seenUsed = new Set();
  for (const it of (sc?.addedItems || [])) {
    if (it.hidden) continue;
    const key = it.bioId || (it.addType === "shape" && String(it.shapeType || "").startsWith("lu_") ? it.shapeType : "") || it.photoSrc || "";
    if (!key || seenUsed.has(key)) continue;
    seenUsed.add(key);
    usedList.push({ key, label: it.label || key, addType: it.addType, item: it });
  }

  // Collect favorited items across all libraries
  const favItems = [];
  for (const fid of favorites) {
    const sp = catalogs.specimens.find((x) => x.id === fid);
    if (sp) { favItems.push({ kind: "specimen", id: fid, name: sp.n, obj: sp }); continue; }
    const bi = catalogs.bioicons.find((x) => x.id === fid);
    if (bi) { favItems.push({ kind: "bio", id: fid, name: bi.n, obj: bi }); continue; }
    const lu = catalogs.lucide.find((x) => x.id === fid);
    if (lu) { favItems.push({ kind: "lucide", id: fid, name: lu.n, obj: lu }); continue; }
    const ph = catalogs.photos.find((x) => x.id === fid);
    if (ph) { favItems.push({ kind: "photo", id: fid, name: ph.n, obj: ph }); continue; }
    if (String(fid).startsWith("biofull:")) {
      const nm = String(fid).split("/").pop() || fid;
      favItems.push({ kind: "biofull", id: fid, name: nm.replace(/[-_]+/g, " "), previewUrl: `/api/bioicons/preview?id=${encodeURIComponent(fid)}` });
    }
  }

  const filt = (name) => !q || String(name || "").toLowerCase().includes(q);
  const fUsed = usedList.filter((u) => filt(u.label));
  const fFav = favItems.filter((f) => filt(f.name));
  const fProj = _projAssets.filter((p) => filt(p.title));

  tabsHost.innerHTML = `<span class="sec-sub">当前画布已用 ${fUsed.length} 项 · 收藏 ${fFav.length} 项 · 项目已存素材 ${fProj.length} 项（清缓存不丢失）</span>`;

  let html = "";
  if (fProj.length) {
    html += `<div class="ic-sec-hd" style="grid-column:1/-1;">项目内永久保存素材（editable/project_assets）</div>`;
    html += fProj.map((p, idx) => `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-pa="${idx}">
      <div class="bio-stage"><img src="${escAttr(p.previewUrl)}" alt="${escAttr(p.title)}" loading="lazy" style="max-width:100%;max-height:100%;object-fit:contain;display:block;"/></div>
      <span>${escAttr(String(p.title || "").slice(0, 22))}</span>
      <span class="bio-meta">${escAttr(p.source || "项目素材")}</span>
    </button></div>`).join("");
  }
  if (fFav.length) {
    html += `<div class="ic-sec-hd" style="grid-column:1/-1;">我的收藏（跨全部素材库）</div>`;
    html += fFav.map((f, idx) => {
      let stage = "";
      if (f.kind === "specimen" || f.kind === "bio") {
        stage = `<svg viewBox="${escAttr(f.obj.vb || "0 0 100 100")}">${String(f.obj.b || "").replace(/__P__/g, `fv_${idx}_`)}</svg>`;
      } else if (f.kind === "lucide") {
        stage = `<svg viewBox="0 0 24 24" fill="none" stroke="#1c2026" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${f.obj.p}</svg>`;
      } else if (f.kind === "photo") {
        stage = `<img src="${escAttr(f.obj.dataUri)}" alt="" style="width:100%;height:100%;object-fit:cover;display:block;"/>`;
      } else {
        stage = `<img src="${escAttr(f.previewUrl)}" alt="" loading="lazy" style="max-width:100%;max-height:100%;object-fit:contain;display:block;"/>`;
      }
      return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-fav="${idx}">
        <div class="bio-stage">${stage}</div>
        <span>${escAttr(String(f.name || "").slice(0, 22))}</span>
        <span class="bio-meta">已收藏</span>
      </button></div>`;
    }).join("");
  }
  if (fUsed.length) {
    html += `<div class="ic-sec-hd" style="grid-column:1/-1;">当前画布已用素材</div>`;
    html += fUsed.map((u, idx) => `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-used="${idx}">
      <div class="bio-stage"><span class="bio-meta">${escAttr(u.addType || "素材")}</span></div>
      <span>${escAttr(String(u.label || "").slice(0, 22))}</span>
      <span class="bio-meta">复用插入</span>
    </button></div>`).join("");
  }
  if (!html) {
    html = `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">暂无已用或收藏素材。在任意素材分类点星标收藏，或将在线素材“保存到项目”即可在此快速复用。</div>`;
  }
  gridHost.innerHTML = html;

  gridHost.querySelectorAll("[data-pick-pa]").forEach((b) => {
    b.onclick = async () => {
      const pa = fProj[Number(b.dataset.pickPa)];
      if (!pa) return;
      if (String(pa.id || "").startsWith("biofull:")) {
        await insertBioiconFullItem(pa.id, { swapTargetId, onInserted });
        return;
      }
      const curF = getCurFig();
      if (!curF) return;
      const isSvg = String(pa.localPath || "").toLowerCase().endsWith(".svg");
      const slot = findOpenCanvasSlot(isSvg ? 96 : 220, isSvg ? 96 : 160, curF);
      const op = isSvg
        ? { op: "add_raw_svg", label: String(pa.title || "项目矢量").slice(0, 24), svg_file: pa.localPath, x: slot.x, y: slot.y, w: 96, h: 96, keep_aspect: true }
        : { op: "add_image", label: String(pa.title || "项目图片").slice(0, 24), path: pa.localPath, x: slot.x, y: slot.y, w: 220, h: 160 };
      const r = await apiPost("/api/ops", { figId: curF.id, actor: "human", entryPoint: "ui", note: `复用项目素材 ${pa.title}`, ops: [op] });
      if (r.ok && r.scene) { APP.scenes[curF.id] = r.scene; onInserted(); commitChange(); showToast(`已复用项目素材“${pa.title}”`); }
    };
  });
  gridHost.querySelectorAll("[data-pick-fav]").forEach((b) => {
    b.onclick = () => {
      const f = fFav[Number(b.dataset.pickFav)];
      if (!f) return;
      if (f.kind === "specimen") onPickSpecimen(f.obj);
      else if (f.kind === "bio") onPickBio(f.obj);
      else if (f.kind === "lucide") onPickLucide(f.id);
      else if (f.kind === "photo") { onInserted(); insertPhotoOntoCanvas(f.obj); }
      else if (f.kind === "biofull") insertBioiconFullItem(f.id, { swapTargetId, onInserted });
    };
  });
  gridHost.querySelectorAll("[data-pick-used]").forEach((b) => {
    b.onclick = () => {
      const u = fUsed[Number(b.dataset.pickUsed)];
      const curF = getCurFig();
      if (!u || !curF) return;
      const copy = JSON.parse(JSON.stringify(u.item));
      const slot = findOpenCanvasSlot(copy.w || 80, copy.h || 80, curF);
      copy.id = `add_reuse_${Date.now().toString(36).slice(-5)}`;
      copy.x = slot.x; copy.y = slot.y;
      if (copy.origX != null) { copy.origX = slot.x; copy.origY = slot.y; }
      pushHistory();
      getScene(curF.id).addedItems.push(copy);
      APP.selectedIds = [copy.id];
      onInserted();
      commitChange();
      showToast(`已复用素材“${u.label}”`);
    };
  });
}
