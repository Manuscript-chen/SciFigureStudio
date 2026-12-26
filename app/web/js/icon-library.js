/* Curated Scientific Icon & Asset Studio (Item 11):
 * - Default landing: "常用科研图标" (7 clear functional groups, uniform crisp thin-stroke vectors)
 * - 5 simplified mode tabs: 常用 | 全部素材库 (Bioicons / 线性图标 / 标本) | 实景图片 | 已用与收藏 | 在线检索
 * - Full Chinese category names & priority-ranked Bioicons default view
 */

import {
  getBioFullTotal, renderBioiconsFullTab, resetBioFullQuery,
} from "/js/asset-library-bio.js";
import { addItemsToProjectAssets, fetchProjectAssets, getProjectAssetsCache } from "/js/asset-pool-store.js";
import { FEATURED_SCI_SECTIONS } from "/js/bioicons-zh.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { renderPartStudioTab } from "/js/part-studio-ui.js";
import { renderProjectAssetsModalTab, setProjectAssetsFilter, triggerProjectAssetUploadPicker } from "/js/personal-assets-ui.js";
import { insertPhotoOntoCanvas, keyWhiteFeathered } from "/js/specimen-tools.js";
import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const SWATCH_TINTS = ["#1c2026", "#1f3c63", "#2d7268", "#b85d3b", "#4a6f94", "#57606f", "#a87c3e", "#8c4a46"];

export const SPECIMEN_CATEGORIES = [
  { id: "all", name: "全部实物微件" },
  { id: "hci_home", name: "人机交互与居家" },
  { id: "cs_edge_ai", name: "CS/AI 与边缘计算" },
  { id: "med_device", name: "医疗器械与传感" },
  { id: "hardware", name: "端侧硬件设备" },
  { id: "energy_city", name: "能源交通与低空" },
  { id: "climate_sci", name: "气候生态与徽标" },
  { id: "ai_algo", name: "算法微图元" },
  { id: "spatial_air", name: "空间构件" },
];

export const PHOTO_CATEGORIES = [
  { id: "all", name: "全部实景图片" },
  { id: "home_daily", name: "居家与桌面" },
  { id: "lab_hw", name: "实验与硬件" },
  { id: "urban_uav", name: "城市与低空" },
  { id: "energy_bio", name: "能源与生医" },
];

export const LUCIDE_CATEGORIES = [
  { id: "featured", name: "常用精选" },
  { id: "ai", name: "计算与 AI" },
  { id: "hardware", name: "硬件与传感" },
  { id: "data", name: "数据与图表" },
  { id: "science", name: "实验与医学" },
  { id: "network", name: "网络与安全" },
  { id: "flow", name: "流程与箭头" },
  { id: "people", name: "人物与文档" },
];

export const BIO_CATEGORIES = [
  { id: "all", name: "全部精选插图" },
  { id: "ai", name: "神经网络" },
  { id: "hardware", name: "计算与硬件" },
  { id: "plots", name: "科研曲线" },
  { id: "lab", name: "实验仪器" },
  { id: "bio", name: "生物与医学" },
];

export let SPECIMEN_CATALOG = [];
export let PHOTO_CATALOG = [];
export let ICON_CATALOG = [];
export let BIOICON_CATALOG = [];
let _packsLoaded = false;

export async function ensureIconPacksLoaded() {
  if (_packsLoaded && ICON_CATALOG.length) return;
  try {
    const [r1, r2, r3, r4] = await Promise.all([
      fetch("/assets/lucide_pro.json", { cache: "no-store" }),
      fetch("/assets/bioicons_pro.json", { cache: "no-store" }),
      fetch("/assets/specimens_pro.json", { cache: "no-store" }).catch(() => ({ ok: false })),
      fetch("/assets/photos_cc0.json", { cache: "no-store" }).catch(() => ({ ok: false })),
    ]);
    if (r1.ok) { const list = await r1.json(); if (Array.isArray(list)) ICON_CATALOG = list; }
    if (r2.ok) { const list = await r2.json(); if (Array.isArray(list)) BIOICON_CATALOG = list; }
    if (r3.ok) { const list = await r3.json(); if (Array.isArray(list)) SPECIMEN_CATALOG = list; }
    if (r4.ok) { const list = await r4.json(); if (Array.isArray(list)) PHOTO_CATALOG = list; }
    _packsLoaded = true;
  } catch (err) { void err; }
}

export function renderCatalogIconMarkup(iconId, x, y, w, h, color = "#1c2026", strokeW = 1.7) {
  const ic = ICON_CATALOG.find((z) => z.id === iconId);
  if (!ic) return null;
  const bw = Math.max(w || 24, 8), bh = Math.max(h || 24, 8);
  const sx = bw / 24, sy = bh / 24;
  const body = String(ic.p || "")
    .replace(/stroke-width="2"/g, `stroke-width="${strokeW}"`)
    .replace(/<(path|circle|rect|line|polyline|polygon|ellipse)\b/g, '<$1 vector-effect="non-scaling-stroke"');
  return `<rect data-hit-pad="1" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" fill="transparent"/>`
    + `<g transform="translate(${x.toFixed(1)},${y.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)})" style="color:${color}" fill="none" stroke="${color}" stroke-width="${strokeW}" stroke-linecap="round" stroke-linejoin="round">${body}</g>`;
}

export function buildBioiconInnerGroup(bio, uid, w = 130, h = 110) {
  const vb = String(bio.vb || "0 0 100 100").trim().split(/[\s,]+/).map(Number);
  const vx = vb[0] || 0, vy = vb[1] || 0, vw = Math.max(vb[2] || 100, 1), vh = Math.max(vb[3] || 100, 1);
  const sc = Math.min(w / vw, h / vh);
  const ox = (w - vw * sc) / 2 - vx * sc;
  const oy = (h - vh * sc) / 2 - vy * sc;
  const scopedBody = String(bio.b || "").replace(/__P__/g, `${uid}_`);
  return `<g transform="translate(${ox.toFixed(2)},${oy.toFixed(2)}) scale(${sc.toFixed(5)})">${scopedBody}</g>`;
}

// 5 clean top modes: "featured" | "all_lib" | "photo" | "used" | "online"
let _mode = "featured";
let _libSub = "sci_vector"; // "sci_vector" (Bioicons 2829) | "lucide" | "specimen" | "bio"
let _featuredSec = "all";
let _curSpecCat = "all";
let _curPhotoCat = "all";
let _curCat = "ai";
let _curBioCat = "all";
let _onlineKind = "icon";
let _onlineItems = [];
let _onlineBusy = false;
let _onlineQuery = "";
let _onlineBatch = 0;
let _onlineSeen = new Set();
let _curTint = "#1c2026";
let _swapTargetId = null;
let _favorites = new Set();
let _onAiGenIcon = () => {};
let _onOpenSaveModal = () => {};

export function registerIconStudioCallbacks(cbs) {
  if (cbs.onAiGenIcon) _onAiGenIcon = cbs.onAiGenIcon;
  if (cbs.onOpenSaveModal) _onOpenSaveModal = cbs.onOpenSaveModal;
}

export function isIconModalOpen() {
  return Boolean(document.getElementById("iconModal")?.classList.contains("open"));
}

export function closeIconModal() {
  const m = document.getElementById("iconModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  _swapTargetId = null;
}

export async function openIconStudio(opts = {}) {
  _swapTargetId = opts.swapTargetId || null;
  if (opts.mode === "featured" || opts.mode === "all_lib" || opts.mode === "photo" || opts.mode === "used" || opts.mode === "online" || opts.mode === "part_gen") {
    _mode = opts.mode;
  } else if (["sci_vector", "specimen", "bio", "lucide"].includes(opts.mode)) {
    _mode = "all_lib";
    _libSub = opts.mode;
  } else {
    _mode = "featured";
  }
  if (opts.category && LUCIDE_CATEGORIES.some((c) => c.id === opts.category)) _curCat = opts.category;
  if (opts.tint) _curTint = opts.tint;
  const m = document.getElementById("iconModal");
  if (!m) return;
  const search = document.getElementById("iconSearchInp");
  if (search) search.value = "";
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  await ensureIconPacksLoaded();
  renderIconStudioBody();
  try {
    const res = await apiGet("/api/templates");
    if (res.ok && Array.isArray(res.favorites)) {
      _favorites = new Set(res.favorites);
      renderIconStudioBody();
    }
  } catch (err) { void err; }
}

function _renderTintBar() {
  const tintHost = document.getElementById("iconTintBar");
  if (!tintHost) return;
  tintHost.innerHTML = SWATCH_TINTS.map((hx) => `<button type="button" class="ic-tint-dot ${_curTint === hx ? "active" : ""}" style="background:${hx}" data-ictint="${hx}" aria-label="图标配色 ${hx}"></button>`).join("");
  tintHost.querySelectorAll("[data-ictint]").forEach((b) => { b.onclick = () => { _curTint = b.dataset.ictint; renderIconStudioBody(); }; });
}

function _lucideTileHtml(ic) {
  const isFav = _favorites.has(ic.id);
  return `<div class="ic-tile-wrap"><button type="button" class="ic-tile" data-pick-ic="${ic.id}">
    <svg viewBox="0 0 24 24" style="color:${_curTint}" fill="none" stroke="${_curTint}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
    <span>${escAttr(ic.n)}</span></button>
    <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${ic.id}" aria-label="收藏 ${escAttr(ic.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
}

function renderIconStudioBody() {
  const titleEl = document.getElementById("iconModalTitle");
  const modeHost = document.getElementById("iconModeSeg");
  const subHost = document.getElementById("iconSubSeg");
  const tintWrap = document.getElementById("iconTintWrap");
  const tabsHost = document.getElementById("iconCatTabs");
  const gridHost = document.getElementById("iconGridHost");
  if (!tabsHost || !gridHost) return;

  if (titleEl) titleEl.textContent = _swapTargetId ? "同类型素材互换" : "常用科研图标与素材库";

  if (modeHost) {
    const projCnt = getProjectAssetsCache().length;
    modeHost.innerHTML = `
      <button type="button" class="ic-mode-btn ${_mode === "featured" ? "active" : ""}" data-icmode="featured">常用</button>
      <button type="button" class="ic-mode-btn ${_mode === "all_lib" ? "active" : ""}" data-icmode="all_lib">全部素材库</button>
      <button type="button" class="ic-mode-btn ${_mode === "photo" ? "active" : ""}" data-icmode="photo">实景图片</button>
      <button type="button" class="ic-mode-btn ${_mode === "used" ? "active" : ""}" data-icmode="used">本项目素材${projCnt ? ` <span class="ic-cnt">${projCnt}</span>` : ""}</button>
      <button type="button" class="ic-mode-btn ${_mode === "part_gen" ? "active" : ""}" data-icmode="part_gen">单件/3D生成</button>
      <button type="button" class="ic-mode-btn ${_mode === "online" ? "active" : ""}" data-icmode="online">在线检索</button>`;
    modeHost.querySelectorAll("[data-icmode]").forEach((b) => {
      b.onclick = () => { _mode = b.dataset.icmode; renderIconStudioBody(); };
    });
  }

  if (subHost) {
    if (_mode === "all_lib") {
      subHost.classList.remove("is-hidden");
      subHost.innerHTML = `
        <button type="button" class="ic-mode-btn ${_libSub === "sci_vector" ? "active" : ""}" data-icsub="sci_vector">生物医学矢量 (${getBioFullTotal()})</button>
        <button type="button" class="ic-mode-btn ${_libSub === "lucide" ? "active" : ""}" data-icsub="lucide">线性图标 (${ICON_CATALOG.length})</button>
        <button type="button" class="ic-mode-btn ${_libSub === "specimen" ? "active" : ""}" data-icsub="specimen">实物标本 (${SPECIMEN_CATALOG.length})</button>
        <button type="button" class="ic-mode-btn ${_libSub === "bio" ? "active" : ""}" data-icsub="bio">彩色插图 (${BIOICON_CATALOG.length})</button>`;
      subHost.querySelectorAll("[data-icsub]").forEach((b) => {
        b.onclick = () => { _libSub = b.dataset.icsub; renderIconStudioBody(); };
      });
    } else {
      subHost.classList.add("is-hidden");
      subHost.innerHTML = "";
    }
  }

  const showTint = _mode === "featured" || (_mode === "all_lib" && _libSub === "lucide") || (_mode === "online" && _onlineKind === "icon");
  if (tintWrap) tintWrap.classList.toggle("is-hidden", !showTint);
  if (showTint) _renderTintBar();
  document.getElementById("iconSearchInp")?.classList.toggle("is-hidden", _mode === "part_gen");
  gridHost.classList.toggle("is-bio", !(_mode === "featured" || (_mode === "all_lib" && _libSub === "lucide")));

  const q = (document.getElementById("iconSearchInp")?.value || "").trim().toLowerCase();
  const toggleFav = async (id) => {
    if (_favorites.has(id)) _favorites.delete(id); else _favorites.add(id);
    renderIconStudioBody();
    await apiPost("/api/icons/favorite", { iconId: id });
  };
  const bindFavs = () => {
    gridHost.querySelectorAll("[data-fav-any]").forEach((b) => {
      b.onclick = (e) => { e.stopPropagation(); toggleFav(b.dataset.favAny); };
    });
  };

  // Mode 1 (Default): Curated Common Scientific Icons grouped into 7 practical sections
  if (_mode === "featured") {
    tabsHost.innerHTML = `<button type="button" class="ic-tab ${_featuredSec === "all" ? "active" : ""}" data-fsec="all">全部常用</button>`
      + FEATURED_SCI_SECTIONS.map((s) => `<button type="button" class="ic-tab ${_featuredSec === s.id ? "active" : ""}" data-fsec="${s.id}">${s.name}</button>`).join("");
    tabsHost.querySelectorAll("[data-fsec]").forEach((b) => {
      b.onclick = () => { _featuredSec = b.dataset.fsec; renderIconStudioBody(); };
    });

    const byId = new Map(ICON_CATALOG.map((ic) => [ic.id, ic]));
    let html = "";
    if (q) {
      const hits = ICON_CATALOG.filter((ic) => `${ic.n} ${ic.k || ""} ${ic.id}`.toLowerCase().includes(q));
      html = hits.map(_lucideTileHtml).join("");
    } else {
      const secs = _featuredSec === "all" ? FEATURED_SCI_SECTIONS : FEATURED_SCI_SECTIONS.filter((s) => s.id === _featuredSec);
      for (const sec of secs) {
        const items = sec.ids.map((id) => byId.get(id)).filter(Boolean);
        if (!items.length) continue;
        html += `<div class="ic-sec-hd" style="grid-column:1/-1;">${escAttr(sec.name)}</div>`;
        html += items.map(_lucideTileHtml).join("");
      }
    }
    gridHost.innerHTML = html || `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的常用图标，可切换到“全部素材库”搜索更多</div>`;
    gridHost.querySelectorAll("[data-pick-ic]").forEach((b) => { b.onclick = () => applyPickedIcon(b.dataset.pickIc); });
    bindFavs();
    return;
  }

  // Mode 2: Full Asset Library (Bioicons 2829 / Lucide / Specimens / Color Bio)
  if (_mode === "all_lib") {
    if (_libSub === "sci_vector") {
      renderBioiconsFullTab({
        tabsHost, gridHost, query: q, favorites: _favorites,
        onToggleFav: toggleFav, onInserted: closeIconModal, swapTargetId: _swapTargetId,
        isStillActive: () => _mode === "all_lib" && _libSub === "sci_vector",
      });
      return;
    }
    if (_libSub === "lucide") {
      tabsHost.innerHTML = LUCIDE_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curCat === c.id ? "active" : ""}" data-iccat="${c.id}">${c.name}</button>`).join("");
      tabsHost.querySelectorAll("[data-iccat]").forEach((b) => { b.onclick = () => { _curCat = b.dataset.iccat; renderIconStudioBody(); }; });
      const list = ICON_CATALOG.filter((ic) => (q ? `${ic.n} ${ic.k || ""}`.toLowerCase().includes(q) : ic.c === _curCat));
      gridHost.innerHTML = list.length ? list.map(_lucideTileHtml).join("") : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配线性图标</div>`;
      gridHost.querySelectorAll("[data-pick-ic]").forEach((b) => { b.onclick = () => applyPickedIcon(b.dataset.pickIc); });
      bindFavs();
      return;
    }
    if (_libSub === "specimen") {
      tabsHost.innerHTML = SPECIMEN_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curSpecCat === c.id ? "active" : ""}" data-speccat="${c.id}">${c.name}</button>`).join("");
      tabsHost.querySelectorAll("[data-speccat]").forEach((b) => { b.onclick = () => { _curSpecCat = b.dataset.speccat; renderIconStudioBody(); }; });
      const list = SPECIMEN_CATALOG.filter((s) => (_curSpecCat === "all" || s.c === _curSpecCat) && (!q || `${s.n} ${s.k || ""}`.toLowerCase().includes(q)));
      gridHost.innerHTML = list.length
        ? list.map((b) => {
          const previewBody = String(b.b || "").replace(/__P__/g, `sp_${b.id}_`);
          const isFav = _favorites.has(b.id);
          return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-spec="${escAttr(b.id)}">
            <div class="bio-stage"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${previewBody}</svg></div>
            <span>${escAttr(b.n)}</span><span class="bio-meta">矢量标本</span></button>
            <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(b.id)}" aria-label="收藏 ${escAttr(b.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
        }).join("")
        : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的实物微件</div>`;
      gridHost.querySelectorAll("[data-pick-spec]").forEach((btn) => { btn.onclick = () => applyPickedVectorAsset(SPECIMEN_CATALOG.find((x) => x.id === btn.dataset.pickSpec), "sp"); });
      bindFavs();
      return;
    }
    tabsHost.innerHTML = BIO_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curBioCat === c.id ? "active" : ""}" data-biocat="${c.id}">${c.name}</button>`).join("");
    tabsHost.querySelectorAll("[data-biocat]").forEach((b) => { b.onclick = () => { _curBioCat = b.dataset.biocat; renderIconStudioBody(); }; });
    const list = BIOICON_CATALOG.filter((b) => (_curBioCat === "all" || b.c === _curBioCat) && (!q || `${b.n} ${b.k || ""}`.toLowerCase().includes(q)));
    gridHost.innerHTML = list.length
      ? list.map((b) => {
        const previewBody = String(b.b || "").replace(/__P__/g, `pv_${b.id}_`);
        const isFav = _favorites.has(b.id);
        return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-bio="${escAttr(b.id)}">
          <div class="bio-stage"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${previewBody}</svg></div>
          <span>${escAttr(b.n)}</span><span class="bio-meta">彩色矢量</span></button>
          <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(b.id)}" aria-label="收藏 ${escAttr(b.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的彩色科研插图</div>`;
    gridHost.querySelectorAll("[data-pick-bio]").forEach((btn) => { btn.onclick = () => applyPickedVectorAsset(BIOICON_CATALOG.find((x) => x.id === btn.dataset.pickBio), "bi"); });
    bindFavs();
    return;
  }

  // Mode 3: Real Photos
  if (_mode === "photo") {
    tabsHost.innerHTML = PHOTO_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curPhotoCat === c.id ? "active" : ""}" data-phcat="${c.id}">${c.name}</button>`).join("")
      + `<button type="button" class="ic-tab" id="btnUploadCutoutPhoto" style="margin-left:auto;border-color:var(--sel-blue);color:var(--sel-blue);">+ 上传本地实拍</button>`;
    tabsHost.querySelectorAll("[data-phcat]").forEach((b) => { b.onclick = () => { _curPhotoCat = b.dataset.phcat; renderIconStudioBody(); }; });
    document.getElementById("btnUploadCutoutPhoto")?.addEventListener("click", triggerLocalPhotoUpload);
    const list = PHOTO_CATALOG.filter((p) => (_curPhotoCat === "all" || p.c === _curPhotoCat) && (!q || `${p.n} ${p.k || ""}`.toLowerCase().includes(q)));
    gridHost.innerHTML = list.length
      ? list.map((p) => {
        const isFav = _favorites.has(p.id);
        return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-photo="${escAttr(p.id)}">
        <div class="bio-stage" style="height:66px;width:100%;overflow:hidden;border-radius:5px;"><img src="${escAttr(p.dataUri)}" alt="${escAttr(p.n)}" style="width:100%;height:100%;object-fit:cover;display:block;"/></div>
        <span>${escAttr(p.n)}</span><span class="bio-meta">${escAttr(p.lic || "开源实景")}</span></button>
        <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(p.id)}" aria-label="收藏 ${escAttr(p.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">暂无匹配实景图片，可点右侧上传本地图片</div>`;
    gridHost.querySelectorAll("[data-pick-photo]").forEach((btn) => {
      btn.onclick = () => { const ph = PHOTO_CATALOG.find((x) => x.id === btn.dataset.pickPhoto); if (ph) { closeIconModal(); insertPhotoOntoCanvas(ph); } };
    });
    bindFavs();
    return;
  }

  // Mode 4: Unified Project Assets ("本项目素材" -> 本图在用 | 本项目全部)
  if (_mode === "used") {
    renderProjectAssetsModalTab({
      tabsHost, gridHost, query: q,
      onInserted: closeIconModal, swapTargetId: _swapTargetId,
      isStillActive: () => _mode === "used",
    });
    return;
  }

  // Mode 4b: High-Craft Single-Part Generator + Offline 3D Renderer
  if (_mode === "part_gen") {
    renderPartStudioTab({ tabsHost, gridHost, onInserted: closeIconModal });
    return;
  }

  // Mode 5: Online Search (Next Batch / Re-search + 放到画布 & 收入项目)
  tabsHost.innerHTML = `
    <button type="button" class="ic-tab ${_onlineKind === "icon" ? "active" : ""}" data-olkind="icon">开源矢量图标</button>
    <button type="button" class="ic-tab ${_onlineKind === "photo" ? "active" : ""}" data-olkind="photo">公开实景图片</button>
    <button type="button" class="ic-tab ${_onlineKind === "svg" ? "active" : ""}" data-olkind="svg">开放矢量插图与地图</button>
    <button type="button" class="ic-tab" id="btnOnlineGo" style="margin-left:auto;border-color:var(--sel-blue);color:var(--sel-blue);">${_onlineBusy ? "检索中..." : "立即搜索"}</button>
    ${_onlineItems.length ? `<button type="button" class="ic-tab" id="btnOnlineNextBatch">换一批</button><button type="button" class="ic-tab" id="btnOnlineRequery">换关键词</button>` : ""}`;
  tabsHost.querySelectorAll("[data-olkind]").forEach((b) => { b.onclick = () => { _onlineKind = b.dataset.olkind; _onlineBatch = 0; _onlineSeen.clear(); renderIconStudioBody(); }; });
  document.getElementById("btnOnlineGo")?.addEventListener("click", () => runOnlineAssetSearch({ nextBatch: false }));
  document.getElementById("btnOnlineNextBatch")?.addEventListener("click", () => runOnlineAssetSearch({ nextBatch: true }));
  document.getElementById("btnOnlineRequery")?.addEventListener("click", () => {
    const inp = document.getElementById("iconSearchInp");
    if (inp) { inp.focus(); inp.select(); }
  });
  gridHost.innerHTML = _onlineBusy
    ? `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">正在在线检索“${escAttr(_onlineQuery)}”...</div>`
    : (_onlineItems.length
      ? _onlineItems.map((it, idx) => {
        const prevSrc = it.localPath ? `/api/assets/preview?path=${encodeURIComponent(it.localPath)}` : "";
        const imgCls = it.kind === "icon" ? "ol-icon-img" : (it.kind === "photo" ? "ol-photo-img" : "ol-svg-img");
        return `<div class="ic-tile-wrap pa-card-wrap"><button type="button" class="ic-tile bio-tile" data-pick-ol="${idx}">
          <div class="bio-stage ol-stage">${prevSrc ? `<img class="${imgCls}" src="${escAttr(prevSrc)}" alt="${escAttr(it.title)}"/>` : `<span class="bio-meta">无预览</span>`}</div>
          <span>${escAttr(String(it.title || "").slice(0, 22))}</span>
          <span class="bio-meta">${escAttr(it.license || it.source || "开源")}</span></button>
          <div class="pa-card-acts">
            <button type="button" class="pa-card-btn" data-pick-ol="${idx}">放到画布</button>
            <button type="button" class="pa-card-btn is-accent" data-save-ol-proj="${idx}">收入项目</button>
          </div></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">在上方搜索框输入关键词（如 显微镜、细胞、earth、microscope），按回车或点“立即搜索”；点卡片放到画布，或点“收入项目”供全项目画布共享。</div>`);
  gridHost.querySelectorAll("[data-pick-ol]").forEach((btn) => { btn.onclick = () => applyPickedOnlineAsset(_onlineItems[Number(btn.dataset.pickOl)]); });
  gridHost.querySelectorAll("[data-save-ol-proj]").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      const it = _onlineItems[Number(btn.dataset.saveOlProj)];
      if (!it?.localPath) return;
      const saved = await addItemsToProjectAssets([{
        sourcePath: it.localPath,
        name: it.title || "在线素材",
        kind: it.kind || "photo",
        source: it.source || "在线检索",
      }], { origin: "search" });
      if (saved.length) showToast(`已将“${it.title}”收入本项目素材（所有画布与同型互换可用）`);
    };
  });
}

function triggerLocalPhotoUpload() {
  const inp = document.createElement("input");
  inp.type = "file";
  inp.accept = "image/png,image/jpeg,image/webp";
  inp.onchange = () => {
    const f = inp.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const rawUri = String(reader.result || "");
      const img = new Image();
      img.onload = async () => {
        const cutUri = await keyWhiteFeathered(rawUri);
        closeIconModal();
        const item = insertPhotoOntoCanvas({ n: f.name.replace(/\.[^.]+$/, ""), w: img.naturalWidth, h: img.naturalHeight, dataUri: rawUri, lic: "本地上传" }, { cutoutActive: false, groundedShadow: false });
        if (item) { item.cutoutUri = cutUri; showToast("已插入本地图片（右侧可一键去白底或局部放大）"); }
      };
      img.src = rawUri;
    };
    reader.readAsDataURL(f);
  };
  inp.click();
}

function applyPickedIcon(iconId) {
  const fig = getCurFig();
  const ic = ICON_CATALOG.find((x) => x.id === iconId);
  if (!fig || !ic) return;
  const sc = getScene(fig.id);
  pushHistory();
  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded) {
      it.addType = "shape"; it.shapeType = iconId; it.label = ic.n; it.strokeHex = _curTint; it.fillHex = _curTint;
      closeIconModal(); commitChange(); showToast(`已互换为图标“${ic.n}”`); return;
    }
  }
  const slot = findOpenCanvasSlot(48, 48, fig);
  const item = {
    id: `add_ic_${Date.now().toString(36).slice(-5)}`, isAdded: true, addType: "shape", kind: "module", shapeType: iconId,
    label: ic.n, x: slot.x, y: slot.y, w: 48, h: 48,
    fillMode: "solid", fillHex: _curTint, fillOpacity: 0.95, strokeMode: "solid", strokeHex: _curTint, strokeWidth: 1.7, rx: 0,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal(); commitChange(); showToast(`已插入矢量图标“${ic.n}”`);
}

function applyPickedVectorAsset(asset, prefix = "bi") {
  const fig = getCurFig();
  if (!fig || !asset) return;
  const sc = getScene(fig.id);
  const uid = `${prefix}_${Date.now().toString(36).slice(-5)}`;
  const isSpatial = asset.c === "spatial_air";
  const maxW = isSpatial ? 260 : (prefix === "sp" ? 96 : 136);
  const maxH = isSpatial ? 110 : (prefix === "sp" ? 80 : 112);
  const vb = String(asset.vb || "0 0 100 100").trim().split(/[\s,]+/).map(Number);
  const vw = Math.max(vb[2] || 100, 1), vh = Math.max(vb[3] || 100, 1);
  const fit = Math.min(maxW / vw, maxH / vh);
  const bw = Math.max(24, Math.round(vw * fit));
  const bh = Math.max(24, Math.round(vh * fit));
  const scopedBody = String(asset.b || "").replace(/__P__/g, `${uid}_`);
  const slot = findOpenCanvasSlot(bw, bh, fig);
  pushHistory();
  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded && it.addType === "raw_svg") {
      it.rawViewBox = asset.vb || "0 0 100 100"; it.svgMarkup = scopedBody;
      it.bioId = asset.id; it.bioCat = asset.c; it.label = asset.n;
      closeIconModal(); commitChange(); showToast(`已互换为“${asset.n}”`); return;
    }
  }
  const item = {
    id: `add_${uid}`, isAdded: true, addType: "raw_svg", kind: isSpatial ? "plate" : "asset",
    bioId: asset.id, bioCat: asset.c, label: asset.n,
    rawViewBox: asset.vb || "0 0 100 100", svgMarkup: scopedBody,
    origX: slot.x, origY: slot.y, origW: bw, origH: bh, x: slot.x, y: slot.y, w: bw, h: bh,
    scale: 1, rotate: 0, zOffset: isSpatial ? -8 : 12, locked: false,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal(); commitChange(); showToast(`已插入“${asset.n}”（纯矢量可改色与旋转）`);
}

async function runOnlineAssetSearch({ nextBatch = false } = {}) {
  const q = (document.getElementById("iconSearchInp")?.value || "").trim();
  if (!q) { showToast("请先输入搜索关键词"); return; }
  if (!nextBatch || q !== _onlineQuery) {
    _onlineBatch = 0;
    _onlineSeen.clear();
  } else {
    _onlineBatch += 1;
  }
  _onlineQuery = q;
  _onlineBusy = true;
  renderIconStudioBody();
  try {
    const res = await apiPost("/api/ai/search", {
      mode: "asset", kind: _onlineKind, query: q, maxResults: 10, download: true,
      batch: _onlineBatch, excludeUrls: nextBatch ? Array.from(_onlineSeen) : [],
    });
    const list = res.ok && Array.isArray(res.results) ? res.results : [];
    if (list.length) {
      _onlineItems = list;
      for (const x of list) {
        if (x.url) _onlineSeen.add(x.url);
        if (x.localPath) _onlineSeen.add(x.localPath);
      }
    } else if (nextBatch) {
      showToast("没有更多新结果了，可修改关键词再搜");
    } else {
      _onlineItems = [];
      showToast("未检索到匹配素材，请换关键词重试");
    }
  } catch (err) {
    showToast("在线素材检索失败，请检查网络");
  } finally {
    _onlineBusy = false;
    renderIconStudioBody();
  }
}

async function applyPickedOnlineAsset(asset) {
  const fig = getCurFig();
  if (!fig || !asset || !asset.localPath) { showToast("该素材尚未就绪，请重试"); return; }
  const isSvg = String(asset.localPath).toLowerCase().endsWith(".svg");
  const aw = isSvg ? 72 : 240, ah = isSvg ? 72 : 180;
  const slot = findOpenCanvasSlot(aw, ah, fig);
  const op = isSvg
    ? { op: "add_raw_svg", label: String(asset.title || "开源图标").slice(0, 24), svg_file: asset.localPath, color: _onlineKind === "icon" ? _curTint : "", x: slot.x, y: slot.y, w: aw, h: ah }
    : { op: "add_image", label: String(asset.title || "开放实景").slice(0, 24), path: asset.localPath, x: slot.x, y: slot.y, w: aw, h: ah, clip_shape: "roundrect", rx: 8, frame_border: false };
  pushHistory(false);
  const res = await apiPost("/api/ops", { figId: fig.id, actor: "human", note: `插入在线素材 ${asset.title}`, ops: [op] });
  if (res.ok && res.scene) {
    APP.scenes[fig.id] = res.scene;
    const lastId = res.results?.[0]?.id;
    if (lastId) APP.selectedIds = [lastId];
    addItemsToProjectAssets([{ sourcePath: asset.localPath, name: asset.title || "在线素材", kind: asset.kind || "photo", source: asset.source || "在线检索" }], { origin: "search", silent: true });
    closeIconModal();
    commitChange();
    showToast(`已插入“${asset.title}”并收入本项目素材`);
  } else {
    showToast(res.error || "插入在线素材失败");
  }
}

export function initIconStudio() {
  ensureIconPacksLoaded();
  fetchProjectAssets(false).catch((err) => { void err; });
  document.getElementById("btnCloseIcon")?.addEventListener("click", closeIconModal);
  document.getElementById("iconModal")?.addEventListener("click", (e) => { if (e.target.id === "iconModal") closeIconModal(); });
  document.getElementById("btnUploadCustomAsset")?.addEventListener("click", () => {
    triggerProjectAssetUploadPicker({
      onDone: (saved) => {
        if (saved.length) {
          setProjectAssetsFilter("all");
          _mode = "used";
          renderIconStudioBody();
        }
      },
    });
  });
  window.addEventListener("sfs:project-assets-updated", () => {
    fetchProjectAssets(true).then(() => { if (isIconModalOpen()) renderIconStudioBody(); }).catch((err) => { void err; });
  });
  const inp = document.getElementById("iconSearchInp");
  inp?.addEventListener("input", () => {
    if (_mode === "all_lib" && _libSub === "sci_vector") { resetBioFullQuery(); renderIconStudioBody(); }
    else if (_mode !== "online") renderIconStudioBody();
  });
  inp?.addEventListener("keydown", (e) => { if (e.key === "Enter" && _mode === "online") { e.preventDefault(); runOnlineAssetSearch({ nextBatch: false }); } });
  document.getElementById("btnAiGenIcon")?.addEventListener("click", () => {
    const q = (document.getElementById("iconSearchInp")?.value || "").trim();
    closeIconModal();
    _onAiGenIcon(q ? `请为画布设计并插入一枚风格统一的纯矢量科研图标：${q}` : "请根据当前科研图主题，设计并插入一枚风格统一的纯矢量科研图标");
  });
}
