/* Designer-Grade Vector Library: 211 MIT Lucide Linear Icons + 40 Bioicons Publication Color Scientific Illustrations */

import { APP, apiGet, apiPost, commitChange, escAttr, findItem, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";

const SWATCH_TINTS = ["#18181b", "#1e3a5f", "#0f766e", "#c85a32", "#3b4992", "#475569", "#a16207", "#b91c1c"];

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
  { id: "all", name: "全部顶刊插图" },
  { id: "ai", name: "AI 与神经网络" },
  { id: "hardware", name: "计算与硬件" },
  { id: "plots", name: "科研曲线微图" },
  { id: "lab", name: "实验仪器装置" },
  { id: "bio", name: "生物与医学" },
];

/* Live runtime stores populated from offline bundled /assets/lucide_pro.json & /assets/bioicons_pro.json */
export let ICON_CATALOG = [];
export let BIOICON_CATALOG = [];
let _packsLoaded = false;

export async function ensureIconPacksLoaded() {
  if (_packsLoaded && ICON_CATALOG.length) return;
  try {
    const [r1, r2] = await Promise.all([
      fetch("/assets/lucide_pro.json", { cache: "no-store" }),
      fetch("/assets/bioicons_pro.json", { cache: "no-store" }),
    ]);
    if (r1.ok) {
      const list = await r1.json();
      if (Array.isArray(list)) ICON_CATALOG = list;
    }
    if (r2.ok) {
      const list = await r2.json();
      if (Array.isArray(list)) BIOICON_CATALOG = list;
    }
    _packsLoaded = true;
  } catch (err) { void err; }
}

export function renderCatalogIconMarkup(iconId, x, y, w, h, color = "#18181b", strokeW = 1.7) {
  const ic = ICON_CATALOG.find((z) => z.id === iconId);
  if (!ic) return null;
  const s = Math.min(w, h) / 24;
  const tx = x + (w - 24 * s) / 2, ty = y + (h - 24 * s) / 2;
  const body = String(ic.p || "").replace(/stroke-width="2"/g, `stroke-width="${strokeW}"`);
  return `<g transform="translate(${tx.toFixed(1)},${ty.toFixed(1)}) scale(${s.toFixed(4)})" style="color:${color}" fill="none" stroke="${color}" stroke-width="${strokeW}" stroke-linecap="round" stroke-linejoin="round">${body}</g>`;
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

let _mode = "lucide"; // "lucide" | "bio"
let _curCat = "featured";
let _curBioCat = "all";
let _curTint = "#18181b";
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
  if (opts.mode === "bio" || opts.mode === "lucide") _mode = opts.mode;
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
    titleEl.textContent = _swapTargetId
      ? "同类型图标与科研插图互换"
      : `专业矢量图标与科研插图库（${ICON_CATALOG.length + BIOICON_CATALOG.length} 项）`;
  }
  if (modeHost) {
    modeHost.innerHTML = `
      <button type="button" class="ic-mode-btn ${_mode === "lucide" ? "active" : ""}" data-icmode="lucide">极简线性图标 · Lucide (${ICON_CATALOG.length})</button>
      <button type="button" class="ic-mode-btn ${_mode === "bio" ? "active" : ""}" data-icmode="bio">顶刊彩色科研插图 · Bioicons (${BIOICON_CATALOG.length})</button>`;
    modeHost.querySelectorAll("[data-icmode]").forEach((b) => {
      b.onclick = () => { _mode = b.dataset.icmode; _favOnly = false; renderIconStudioBody(); };
    });
  }
  if (tintWrap) tintWrap.classList.toggle("is-hidden", _mode === "bio");
  gridHost.classList.toggle("is-bio", _mode === "bio");

  if (_mode === "bio") {
    tabsHost.innerHTML = BIO_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${_curBioCat === c.id ? "active" : ""}" data-biocat="${c.id}">${c.name}</button>`).join("");
    tabsHost.querySelectorAll("[data-biocat]").forEach((b) => {
      b.onclick = () => { _curBioCat = b.dataset.biocat; renderIconStudioBody(); };
    });
    const q = (document.getElementById("iconSearchInp")?.value || "").trim().toLowerCase();
    const list = BIOICON_CATALOG.filter((b) => {
      if (_curBioCat !== "all" && b.c !== _curBioCat) return false;
      if (q) return (b.n + " " + b.k).toLowerCase().includes(q);
      return true;
    });
    gridHost.innerHTML = list.length
      ? list.map((b) => {
        const previewBody = String(b.b || "").replace(/__P__/g, `pv_${b.id}_`);
        return `<div class="ic-tile-wrap">
          <button type="button" class="ic-tile bio-tile" data-pick-bio="${escAttr(b.id)}">
            <div class="bio-stage"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${previewBody}</svg></div>
            <span>${escAttr(b.n)}</span>
            <span class="bio-meta">${escAttr((b.lic || "CC0").toUpperCase())}</span>
          </button>
        </div>`;
      }).join("")
      : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配的彩色科研插图，可点右上角“AI 生成图标”定制</div>`;
    gridHost.querySelectorAll("[data-pick-bio]").forEach((btn) => {
      btn.onclick = () => applyPickedBioicon(btn.dataset.pickBio);
    });
    return;
  }

  // Lucide Linear Icons View
  tabsHost.innerHTML = `<button type="button" class="ic-tab ${_favOnly ? "active" : ""}" data-iccat="__fav">收藏 (${_favorites.size})</button>`
    + LUCIDE_CATEGORIES.map((c) => `<button type="button" class="ic-tab ${!_favOnly && _curCat === c.id ? "active" : ""}" data-iccat="${c.id}">${c.name}</button>`).join("");
  tabsHost.querySelectorAll("[data-iccat]").forEach((b) => {
    b.onclick = () => {
      if (b.dataset.iccat === "__fav") _favOnly = true;
      else { _favOnly = false; _curCat = b.dataset.iccat; }
      renderIconStudioBody();
    };
  });

  if (tintHost) {
    tintHost.innerHTML = SWATCH_TINTS.map((hx) => `<button type="button" class="ic-tint-dot ${_curTint === hx ? "active" : ""}" style="background:${hx}" data-ictint="${hx}" aria-label="图标配色 ${hx}"></button>`).join("");
    tintHost.querySelectorAll("[data-ictint]").forEach((b) => {
      b.onclick = () => { _curTint = b.dataset.ictint; renderIconStudioBody(); };
    });
  }

  const q = (document.getElementById("iconSearchInp")?.value || "").trim().toLowerCase();
  const list = ICON_CATALOG.filter((ic) => {
    if (_favOnly && !_favorites.has(ic.id)) return false;
    if (q) return (ic.n + " " + (ic.k || "")).toLowerCase().includes(q);
    if (_favOnly) return true;
    return ic.c === _curCat;
  });

  gridHost.innerHTML = list.length
    ? list.map((ic) => {
      const isFav = _favorites.has(ic.id);
      return `<div class="ic-tile-wrap">
        <button type="button" class="ic-tile" data-pick-ic="${ic.id}">
          <svg viewBox="0 0 24 24" style="color:${_curTint}" fill="none" stroke="${_curTint}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
          <span>${escAttr(ic.n)}</span>
        </button>
        <button type="button" class="ic-fav-btn ${isFav ? "active" : ""}" data-fav-ic="${ic.id}" aria-label="收藏 ${escAttr(ic.n)}">
          <svg viewBox="0 0 16 16"><polygon points="8,2 9.9,6 14.2,6.5 11,9.5 11.8,13.8 8,11.7 4.2,13.8 5,9.5 1.8,6.5 6.1,6"/></svg>
        </button>
      </div>`;
    }).join("")
    : `<div class="wps-empty-hint" style="grid-column:1/-1;padding:24px;">未找到匹配图标，可点右上角“AI 生成图标”直接定制</div>`;

  gridHost.querySelectorAll("[data-pick-ic]").forEach((b) => {
    b.onclick = () => applyPickedIcon(b.dataset.pickIc);
  });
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

function applyPickedIcon(iconId) {
  const fig = getCurFig();
  const ic = ICON_CATALOG.find((x) => x.id === iconId);
  if (!fig || !ic) return;
  const sc = getScene(fig.id);
  pushHistory();

  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded) {
      it.addType = "shape";
      it.shapeType = iconId;
      it.label = ic.n;
      it.strokeHex = _curTint;
      it.fillHex = _curTint;
      closeIconModal();
      commitChange();
      showToast(`已互换为同类型图标“${ic.n}”`);
      return;
    }
  }

  const vw = fig.width || 900, vh = fig.height || 540;
  const item = {
    id: `add_ic_${Date.now().toString(36).slice(-5)}`,
    isAdded: true, addType: "shape", kind: "module", shapeType: iconId,
    label: ic.n, x: Math.round(vw / 2 - 24), y: Math.round(vh / 2 - 24), w: 48, h: 48,
    fillMode: "solid", fillHex: _curTint, fillOpacity: 0.95, strokeMode: "solid", strokeHex: _curTint, strokeWidth: 1.7, rx: 0,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal();
  commitChange();
  showToast(`已插入矢量图标“${ic.n}”`);
}

function applyPickedBioicon(bioId) {
  const fig = getCurFig();
  const bio = BIOICON_CATALOG.find((x) => x.id === bioId);
  if (!fig || !bio) return;
  const sc = getScene(fig.id);
  const uid = `bi_${Date.now().toString(36).slice(-5)}`;
  const vw = fig.width || 900, vh = fig.height || 540;
  const bw = 136, bh = 112;
  const gx = Math.round(vw / 2 - bw / 2), gy = Math.round(vh / 2 - bh / 2);
  const inner = buildBioiconInnerGroup(bio, uid, bw, bh);
  const wrapped = `<g transform="translate(${gx},${gy})">${inner}</g>`;

  pushHistory();
  if (_swapTargetId) {
    const it = findItem(_swapTargetId, fig);
    if (it && it.isAdded && it.addType === "raw_svg") {
      const tw = it.w || bw, th = it.h || bh;
      it.svgMarkup = `<g transform="translate(${Math.round(it.origX || it.x)},${Math.round(it.origY || it.y)})">${buildBioiconInnerGroup(bio, uid, tw, th)}</g>`;
      it.bioId = bio.id;
      it.bioCat = bio.c;
      it.label = bio.n;
      closeIconModal();
      commitChange();
      showToast(`已互换为彩色科研插图“${bio.n}”`);
      return;
    }
  }

  const item = {
    id: `add_${uid}`, isAdded: true, addType: "raw_svg", kind: "asset",
    bioId: bio.id, bioCat: bio.c, label: bio.n, svgMarkup: wrapped,
    origX: gx, origY: gy, x: gx, y: gy, w: bw, h: bh, scale: 1, zOffset: 12, locked: false,
  };
  sc.addedItems.push(item);
  APP.selectedIds = [item.id];
  closeIconModal();
  commitChange();
  showToast(`已插入顶刊彩色科研插图“${bio.n}”（纯矢量 600 DPI 清晰）`);
}

export function initIconStudio() {
  ensureIconPacksLoaded();
  document.getElementById("btnCloseIcon")?.addEventListener("click", closeIconModal);
  document.getElementById("iconModal")?.addEventListener("click", (e) => { if (e.target.id === "iconModal") closeIconModal(); });
  document.getElementById("iconSearchInp")?.addEventListener("input", renderIconStudioBody);
  document.getElementById("btnAiGenIcon")?.addEventListener("click", () => {
    const q = (document.getElementById("iconSearchInp")?.value || "").trim();
    closeIconModal();
    _onAiGenIcon(q ? `请为画布设计并插入一枚风格克制统一的纯矢量科研图标：${q}` : "请根据当前科研图主题，设计并插入一枚简洁清晰的纯矢量科研图标");
  });
}
