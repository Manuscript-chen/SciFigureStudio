/* Designer-Grade Scientific Specimen, CC0 Real-Photo, Bioicons & Lucide Vector Library */

import {
  getBioFullTotal, renderBioiconsFullTab, renderUsedAndFavoritesTab,
  resetBioFullQuery, saveOnlineAssetToProject,
} from "/js/asset-library-bio.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { insertPhotoOntoCanvas, keyWhiteFeathered } from "/js/specimen-tools.js";
import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const SWATCH_TINTS = ["#1c2026", "#1f3c63", "#2d7268", "#b85d3b", "#4a6f94", "#57606f", "#a87c3e", "#8c4a46"];

export const SPECIMEN_CATEGORIES = [
  { id: "all", name: "全部实物与微件" },
  { id: "climate_sci", name: "气候生态与学科徽标" },
  { id: "hardware", name: "端侧硬件设备" },
  { id: "energy_city", name: "能源交通与低空" },
  { id: "ai_algo", name: "AI算法微图元" },
  { id: "spatial_air", name: "空气感空间构件" },
];

export const PHOTO_CATEGORIES = [
  { id: "all", name: "全部开源实景" },
  { id: "home_daily", name: "居家与桌面" },
  { id: "lab_hw", name: "实验与硬件" },
  { id: "urban_uav", name: "城市与低空" },
  { id: "energy_bio", name: "能源与生医" },
];

export const LUCIDE_CATEGORIES = [
  { id: "featured", name: "常用精选" },
  { id: "ai", name: "AI 与算法" },
  { id: "hardware", name: "硬件与传感" },
  { id: "data", name: "数据与分析" },
  { id: "science", name: "实验与医学" },
  { id: "network", name: "云网与安全" },
  { id: "flow", name: "流程与箭头" },
  { id: "people", name: "人物与文档" },
];

export const BIO_CATEGORIES = [
  { id: "all", name: "全部生医插图" },
  { id: "ai", name: "AI 与神经网络" },
  { id: "hardware", name: "计算与硬件" },
  { id: "plots", name: "科研曲线微图" },
  { id: "lab", name: "实验仪器装置" },
  { id: "bio", name: "生物与医学" },
];

/* Live runtime stores populated from offline bundled JSON packs */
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

let _mode = "specimen"; // "specimen" | "sci_vector" | "photo" | "bio" | "lucide" | "used" | "online"
let _curSpecCat = "all";
let _curPhotoCat = "all";
let _curCat = "hardware";
let _curBioCat = "all";
let _onlineKind = "icon"; // "icon" | "photo" | "svg"
let _onlineItems = [];
let _onlineBusy = false;
let _onlineQuery = "";
let _curTint = "#1c2026";
let _favOnly = false;
let _swapTargetId = null;
let _favorites = new Set();
let _onAiGenIcon = () => {};

export function registerIconStudioCallbacks(cbs) {
  if (cbs.onAiGenIcon) _onAiGenIcon = cbs.onAiGenIcon;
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
  if (["specimen", "sci_vector", "photo", "bio", "lucide", "used", "online"].includes(opts.mode)) _mode = opts.mode;
  else if (!SPECIMEN_CATALOG.length && _mode === "specimen") _mode = "bio";
  if (opts.category && LUCIDE_CATEGORIES.some((c) => c.id === opts.category)) _curCat = opts.category;
  if (opts.tint) _curTint = opts.tint;
  _favOnly = false;
  const m = document.getElementById("iconModal");
  if (!m) return;
  const search = document.getElementById("iconSearchInp");
  if (search) search.value = "";
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  await ensureIconPacksLoaded();
  if (_mode === "specimen" && !SPECIMEN_CATALOG.length) _mode = "bio";
  renderIconStudioBody();
  try {
    const res = await apiGet("/api/templates");
    if (res.ok && Array.isArray(res.favorites)) {
      _favorites = new Set(res.favorites);
      renderIconStudioBody();
    }
  } catch (err) { void err; }
}

function renderIconStudioBody() {
  const titleEl = document.getElementById("iconModalTitle");
  const modeHost = document.getElementById("iconModeSeg");
  const tintWrap = document.getElementById("iconTintWrap");
  const tabsHost = document.getElementById("iconCatTabs");
  const tintHost = document.getElementById("iconTintBar");
  const gridHost = document.getElementById("iconGridHost");
  if (!tabsHost || !gridHost) return;

  if (titleEl) {
    titleEl.textContent = _swapTargetId ? "同类型素材互换" : "科研素材与矢量库";
  }
  if (modeHost) {
    modeHost.innerHTML = `
      <button type="button" class="ic-mode-btn ${_mode === "specimen" ? "active" : ""}" data-icmode="specimen">标本 <span class="ic-cnt">${SPECIMEN_CATALOG.length}</span></button>
      <button type="button" class="ic-mode-btn ${_mode === "sci_vector" ? "active" : ""}" data-icmode="sci_vector">Bioicons <span class="ic-cnt">${getBioFullTotal()}</span></button>
      <button type="button" class="ic-mode-btn ${_mode === "bio" ? "active" : ""}" data-icmode="bio">精选插图 <span class="ic-cnt">${BIOICON_CATALOG.length}</span></button>
      <button type="button" class="ic-mode-btn ${_mode === "lucide" ? "active" : ""}" data-icmode="lucide">线性图标 <span class="ic-cnt">${ICON_CATALOG.length}</span></button>
      <button type="button" class="ic-mode-btn ${_mode === "photo" ? "active" : ""}" data-icmode="photo">实景 <span class="ic-cnt">${PHOTO_CATALOG.length}</span></button>
      <button type="button" class="ic-mode-btn ${_mode === "used" ? "active" : ""}" data-icmode="used">已用与收藏${_favorites.size ? ` <span class="ic-cnt">${_favorites.size}</span>` : ""}</button>
      <button type="button" class="ic-mode-btn ${_mode === "online" ? "active" : ""}" data-icmode="online">在线检索</button>`;
    modeHost.querySelectorAll("[data-icmode]").forEach((b) => {
      b.onclick = () => { _mode = b.dataset.icmode; _favOnly = false; renderIconStudioBody(); };
    });
  }
  if (tintWrap) tintWrap.classList.toggle("is-hidden", _mode !== "lucide" && !(_mode === "online" && _onlineKind === "icon"));
  gridHost.classList.toggle("is-bio", _mode !== "lucide");

  const q = (document.getElementById("iconSearchInp")?.value || "").trim().toLowerCase();
  const toggleFav = async (id) => {
    if (_favorites.has(id)) _favorites.delete(id); else _favorites.add(id);
    renderIconStudioBody();
    await apiPost("/api/icons/favorite", { iconId: id });
  };

  if (_mode === "sci_vector") {
    renderBioiconsFullTab({
      tabsHost, gridHost, query: q, favorites: _favorites,
      onToggleFav: toggleFav, onInserted: closeIconModal, swapTargetId: _swapTargetId,
      isStillActive: () => _mode === "sci_vector",
    });
    return;
  }

  if (_mode === "used") {
    renderUsedAndFavoritesTab({
      tabsHost, gridHost, query: q, favorites: _favorites,
      catalogs: { specimens: SPECIMEN_CATALOG, bioicons: BIOICON_CATALOG, lucide: ICON_CATALOG, photos: PHOTO_CATALOG },
      onPickSpecimen: (s) => applyPickedVectorAsset(s, "sp"),
      onPickBio: (b) => applyPickedVectorAsset(b, "bi"),
      onPickLucide: (id) => applyPickedIcon(id),
      onPickPhoto: (p) => { closeIconModal(); insertPhotoOntoCanvas(p); },
      onInserted: closeIconModal, swapTargetId: _swapTargetId,
      isStillActive: () => _mode === "used",
    });
    return;
  }

  // Mode 5: Online Open-Source Iconify (200k+ SVGs) & Openverse/Wikimedia Photos/Maps
  if (_mode === "online") {
    tabsHost.innerHTML = `
      <button type="button" class="ic-tab ${_onlineKind === "icon" ? "active" : ""}" data-olkind="icon">开源矢量图标 (Iconify 20万+)</button>
      <button type="button" class="ic-tab ${_onlineKind === "photo" ? "active" : ""}" data-olkind="photo">公开实景/生态图 (Openverse)</button>
      <button type="button" class="ic-tab ${_onlineKind === "svg" ? "active" : ""}" data-olkind="svg">开放矢量地图/插图 (Wikimedia)</button>
      <button type="button" class="ic-tab" id="btnOnlineGo" style="margin-left:auto;border-color:var(--sel-blue);color:var(--sel-blue);">${_onlineBusy ? "检索中..." : "立即在线搜索"}</button>`;
    if (tintHost && _onlineKind === "icon") {
      tintHost.innerHTML = SWATCH_TINTS.map((hx) => `<button type="button" class="ic-tint-dot ${_curTint === hx ? "active" : ""}" style="background:${hx}" data-ictint="${hx}" aria-label="图标配色 ${hx}"></button>`).join("");
      tintHost.querySelectorAll("[data-ictint]").forEach((b) => { b.onclick = () => { _curTint = b.dataset.ictint; renderIconStudioBody(); }; });
    }
    tabsHost.querySelectorAll("[data-olkind]").forEach((b) => {
      b.onclick = () => { _onlineKind = b.dataset.olkind; renderIconStudioBody(); };
    });
    document.getElementById("btnOnlineGo")?.addEventListener("click", () => runOnlineAssetSearch());
    gridHost.innerHTML = _onlineBusy
      ? `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">正在从 Bioicons / Iconify / Openverse / Wikimedia 在线检索“${escAttr(_onlineQuery)}”...</div>`
      : (_onlineItems.length
        ? _onlineItems.map((it, idx) => {
          const prevSrc = it.localPath ? `/api/assets/preview?path=${encodeURIComponent(it.localPath)}` : "";
          return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-ol="${idx}">
            <div class="bio-stage" style="height:64px;width:100%;overflow:hidden;border-radius:5px;display:flex;align-items:center;justify-content:center;">
              ${prevSrc ? `<img src="${escAttr(prevSrc)}" alt="${escAttr(it.title)}" style="max-width:100%;max-height:100%;object-fit:${it.kind === "photo" ? "cover" : "contain"};display:block;"/>` : `<span class="bio-meta">无预览</span>`}
            </div>
            <span>${escAttr(String(it.title || "").slice(0, 22))}</span>
            <span class="bio-meta">${escAttr(it.license || it.source || "Open")}</span></button>
            <button type="button" class="ol-save-btn" data-save-ol="${idx}">存项目</button></div>`;
        }).join("")
        : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">在上方搜索框输入英文关键词（如 microscope、earth、rocket、iceberg、world map、factory），按回车或点“立即在线搜索”即可直接点选插入画布，点“存项目”可永久保存在项目目录内。</div>`);
    gridHost.querySelectorAll("[data-pick-ol]").forEach((btn) => {
      btn.onclick = () => applyPickedOnlineAsset(_onlineItems[Number(btn.dataset.pickOl)]);
    });
    gridHost.querySelectorAll("[data-save-ol]").forEach((btn) => {
      btn.onclick = (e) => { e.stopPropagation(); saveOnlineAssetToProject(_onlineItems[Number(btn.dataset.saveOl)]); };
    });
    return;
  }

  // Mode 1: NSFC / Top-Paper Colored Engineering Specimens & Atmospheric Primitives
  if (_mode === "specimen") {
    tabsHost.innerHTML = SPECIMEN_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curSpecCat === c.id ? "active" : ""}" data-speccat="${c.id}">${c.name}</button>`).join("");
    tabsHost.querySelectorAll("[data-speccat]").forEach((b) => {
      b.onclick = () => { _curSpecCat = b.dataset.speccat; renderIconStudioBody(); };
    });
    const list = SPECIMEN_CATALOG.filter((s) => (_curSpecCat === "all" || s.c === _curSpecCat) && (!q || (s.n + " " + (s.k || "")).toLowerCase().includes(q)));
    gridHost.innerHTML = list.length
      ? list.map((b) => {
        const previewBody = String(b.b || "").replace(/__P__/g, `sp_${b.id}_`);
        const isFav = _favorites.has(b.id);
        return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-spec="${escAttr(b.id)}">
          <div class="bio-stage"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${previewBody}</svg></div>
          <span>${escAttr(b.n)}</span><span class="bio-meta">无接缝矢量</span></button>
          <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(b.id)}" aria-label="收藏 ${escAttr(b.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的实物微件</div>`;
    gridHost.querySelectorAll("[data-pick-spec]").forEach((btn) => {
      btn.onclick = () => applyPickedVectorAsset(SPECIMEN_CATALOG.find((x) => x.id === btn.dataset.pickSpec), "sp");
    });
    gridHost.querySelectorAll("[data-fav-any]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); toggleFav(b.dataset.favAny); }; });
    return;
  }

  // Mode 2: Real Open-License CC0/CC-BY Photographs + Local Photo Auto-Cutout Upload
  if (_mode === "photo") {
    tabsHost.innerHTML = PHOTO_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curPhotoCat === c.id ? "active" : ""}" data-phcat="${c.id}">${c.name}</button>`).join("")
      + `<button type="button" class="ic-tab" id="btnUploadCutoutPhoto" style="margin-left:auto;border-color:var(--sel-blue);color:var(--sel-blue);">+ 上传本地实拍（支持一键抠白底）</button>`;
    tabsHost.querySelectorAll("[data-phcat]").forEach((b) => {
      b.onclick = () => { _curPhotoCat = b.dataset.phcat; renderIconStudioBody(); };
    });
    document.getElementById("btnUploadCutoutPhoto")?.addEventListener("click", triggerLocalPhotoUpload);
    const list = PHOTO_CATALOG.filter((p) => (_curPhotoCat === "all" || p.c === _curPhotoCat) && (!q || (p.n + " " + (p.k || "")).toLowerCase().includes(q)));
    gridHost.innerHTML = list.length
      ? list.map((p) => {
        const isFav = _favorites.has(p.id);
        return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-photo="${escAttr(p.id)}">
        <div class="bio-stage" style="height:66px;width:100%;overflow:hidden;border-radius:5px;"><img src="${escAttr(p.dataUri)}" alt="${escAttr(p.n)}" style="width:100%;height:100%;object-fit:cover;display:block;"/></div>
        <span>${escAttr(p.n)}</span><span class="bio-meta">${escAttr(p.lic || "CC0")}</span></button>
        <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(p.id)}" aria-label="收藏 ${escAttr(p.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">暂无匹配实景照片，可点右侧上传本地照片</div>`;
    gridHost.querySelectorAll("[data-pick-photo]").forEach((btn) => {
      btn.onclick = () => {
        const ph = PHOTO_CATALOG.find((x) => x.id === btn.dataset.pickPhoto);
        if (ph) { closeIconModal(); insertPhotoOntoCanvas(ph); }
      };
    });
    gridHost.querySelectorAll("[data-fav-any]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); toggleFav(b.dataset.favAny); }; });
    return;
  }

  // Mode 3: Bioicons Colored Scientific Illustrations
  if (_mode === "bio") {
    tabsHost.innerHTML = BIO_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curBioCat === c.id ? "active" : ""}" data-biocat="${c.id}">${c.name}</button>`).join("");
    tabsHost.querySelectorAll("[data-biocat]").forEach((b) => {
      b.onclick = () => { _curBioCat = b.dataset.biocat; renderIconStudioBody(); };
    });
    const list = BIOICON_CATALOG.filter((b) => (_curBioCat === "all" || b.c === _curBioCat) && (!q || (b.n + " " + b.k).toLowerCase().includes(q)));
    gridHost.innerHTML = list.length
      ? list.map((b) => {
        const previewBody = String(b.b || "").replace(/__P__/g, `pv_${b.id}_`);
        const isFav = _favorites.has(b.id);
        return `<div class="ic-tile-wrap"><button type="button" class="ic-tile bio-tile" data-pick-bio="${escAttr(b.id)}">
          <div class="bio-stage"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${previewBody}</svg></div>
          <span>${escAttr(b.n)}</span><span class="bio-meta">${escAttr((b.lic || "CC0").toUpperCase())}</span></button>
          <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-any="${escAttr(b.id)}" aria-label="收藏 ${escAttr(b.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的彩色科研插图</div>`;
    gridHost.querySelectorAll("[data-pick-bio]").forEach((btn) => {
      btn.onclick = () => applyPickedVectorAsset(BIOICON_CATALOG.find((x) => x.id === btn.dataset.pickBio), "bi");
    });
    gridHost.querySelectorAll("[data-fav-any]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); toggleFav(b.dataset.favAny); }; });
    return;
  }

  // Mode 4: Lucide Linear Icons
  tabsHost.innerHTML = `<button type="button" class="ic-tab ${_favOnly ? "active" : ""}" data-iccat="__fav">收藏 (${_favorites.size})</button>`
    + LUCIDE_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${!_favOnly && _curCat === c.id ? "active" : ""}" data-iccat="${c.id}">${c.name}</button>`).join("");
  tabsHost.querySelectorAll("[data-iccat]").forEach((b) => {
    b.onclick = () => { if (b.dataset.iccat === "__fav") _favOnly = true; else { _favOnly = false; _curCat = b.dataset.iccat; } renderIconStudioBody(); };
  });
  if (tintHost) {
    tintHost.innerHTML = SWATCH_TINTS.map((hx) => `<button type="button" class="ic-tint-dot ${_curTint === hx ? "active" : ""}" style="background:${hx}" data-ictint="${hx}" aria-label="图标配色 ${hx}"></button>`).join("");
    tintHost.querySelectorAll("[data-ictint]").forEach((b) => { b.onclick = () => { _curTint = b.dataset.ictint; renderIconStudioBody(); }; });
  }
  const list = ICON_CATALOG.filter((ic) => {
    if (_favOnly && !_favorites.has(ic.id)) return false;
    if (q) return (ic.n + " " + (ic.k || "")).toLowerCase().includes(q);
    return _favOnly ? true : ic.c === _curCat;
  });
  gridHost.innerHTML = list.length
    ? list.map((ic) => {
      const isFav = _favorites.has(ic.id);
      return `<div class="ic-tile-wrap"><button type="button" class="ic-tile" data-pick-ic="${ic.id}">
        <svg viewBox="0 0 24 24" style="color:${_curTint}" fill="none" stroke="${_curTint}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
        <span>${escAttr(ic.n)}</span></button>
        <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-ic="${ic.id}" aria-label="收藏 ${escAttr(ic.n)}"><svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg></button></div>`;
    }).join("")
    : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配图标</div>`;
  gridHost.querySelectorAll("[data-pick-ic]").forEach((b) => { b.onclick = () => applyPickedIcon(b.dataset.pickIc); });
  gridHost.querySelectorAll("[data-fav-ic]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const id = b.dataset.favIc;
      if (_favorites.has(id)) _favorites.delete(id); else _favorites.add(id);
      renderIconStudioBody();
      await apiPost("/api/icons/favorite", { iconId: id });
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
        if (item) { item.cutoutUri = cutUri; showToast("已插入本地实拍（右侧可一键羽化去白底或生成 ROI 放大镜）"); }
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
      closeIconModal(); commitChange(); showToast(`已互换为同类型图标“${ic.n}”`); return;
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
  const gx = slot.x, gy = slot.y;
  pushHistory();
  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded && it.addType === "raw_svg") {
      it.rawViewBox = asset.vb || "0 0 100 100";
      it.svgMarkup = scopedBody;
      it.bioId = asset.id; it.bioCat = asset.c; it.label = asset.n;
      closeIconModal(); commitChange(); showToast(`已互换为科研插图“${asset.n}”`); return;
    }
  }
  const item = {
    id: `add_${uid}`, isAdded: true, addType: "raw_svg", kind: isSpatial ? "plate" : "asset",
    bioId: asset.id, bioCat: asset.c, label: asset.n,
    rawViewBox: asset.vb || "0 0 100 100", svgMarkup: scopedBody,
    origX: gx, origY: gy, origW: bw, origH: bh, x: gx, y: gy, w: bw, h: bh,
    scale: 1, rotate: 0, zOffset: isSpatial ? -8 : 12, locked: false,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal(); commitChange(); showToast(`已插入“${asset.n}”（纯矢量 600 DPI 清晰，可任意拉伸与旋转）`);
}

async function runOnlineAssetSearch() {
  const q = (document.getElementById("iconSearchInp")?.value || "").trim();
  if (!q) { showToast("请先输入搜索关键词（建议英文词，如 globe、microscope）"); return; }
  _onlineQuery = q;
  _onlineBusy = true;
  renderIconStudioBody();
  try {
    const res = await apiPost("/api/ai/search", { mode: "asset", kind: _onlineKind, query: q, maxResults: 10, download: true });
    _onlineItems = res.ok && Array.isArray(res.results) ? res.results : [];
    if (!_onlineItems.length) showToast("未检索到匹配的开放素材，请换英文关键词重试");
  } catch (err) {
    showToast("在线素材检索失败，请检查网络");
  } finally {
    _onlineBusy = false;
    renderIconStudioBody();
  }
}

async function applyPickedOnlineAsset(asset) {
  const fig = getCurFig();
  if (!fig || !asset || !asset.localPath) { showToast("该素材未成功缓存到本地，请重试"); return; }
  const isSvg = String(asset.localPath).toLowerCase().endsWith(".svg");
  const aw = isSvg ? 72 : 240, ah = isSvg ? 72 : 180;
  const slot = findOpenCanvasSlot(aw, ah, fig);
  const op = isSvg
    ? { op: "add_raw_svg", label: String(asset.title || "开源图标").slice(0, 24), svg_file: asset.localPath, color: _onlineKind === "icon" ? _curTint : "", x: slot.x, y: slot.y, w: aw, h: ah }
    : { op: "add_image", label: String(asset.title || "开放实景").slice(0, 24), path: asset.localPath, x: slot.x, y: slot.y, w: aw, h: ah, clip_shape: "roundrect", rx: 8, frame_border: false };
  const res = await apiPost("/api/ops", { figId: fig.id, actor: "human", note: `插入在线开源素材 ${asset.title}`, ops: [op] });
  if (res.ok && res.scene) {
    APP.scenes[fig.id] = res.scene;
    const lastId = res.results?.[0]?.id;
    if (lastId) APP.selectedIds = [lastId];
    closeIconModal();
    commitChange();
    showToast(`已插入“${asset.title}”（可直接在右侧裁剪/换色/调尺寸）`);
  } else {
    showToast(res.error || "插入在线素材失败");
  }
}

export function initIconStudio() {
  ensureIconPacksLoaded();
  document.getElementById("btnCloseIcon")?.addEventListener("click", closeIconModal);
  document.getElementById("iconModal")?.addEventListener("click", (e) => { if (e.target.id === "iconModal") closeIconModal(); });
  const inp = document.getElementById("iconSearchInp");
  inp?.addEventListener("input", () => {
    if (_mode === "sci_vector") { resetBioFullQuery(); renderIconStudioBody(); }
    else if (_mode !== "online") renderIconStudioBody();
  });
  inp?.addEventListener("keydown", (e) => { if (e.key === "Enter" && _mode === "online") { e.preventDefault(); runOnlineAssetSearch(); } });
  document.getElementById("btnAiGenIcon")?.addEventListener("click", () => {
    const q = (document.getElementById("iconSearchInp")?.value || "").trim();
    closeIconModal();
    _onAiGenIcon(q ? `请为画布设计并插入一枚风格克制统一、无硬黑框的纯矢量科研实物微件：${q}` : "请根据当前科研图主题，设计并插入一枚无硬黑框的纯矢量科研实物微件");
  });
}
