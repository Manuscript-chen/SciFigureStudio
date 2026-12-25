/* Real 1:1 Template Thumbnails: each template is drawn offscreen by the exact same item renderer the canvas uses */

import { buildAddedItemMarkup, decorateAttachedItem } from "/js/svg-item-render.js";

const NS = "http://www.w3.org/2000/svg";
const MAX_THUMB_CACHE = 48;
const _cache = new Map();
const _queue = [];
let _host = null;
let _busy = false;
let _observer = null;

function _ensureHost() {
  if (_host && _host.isConnected) return _host;
  _host = document.createElement("div");
  _host.setAttribute("aria-hidden", "true");
  Object.assign(_host.style, { position: "fixed", left: "-12000px", top: "0", width: "1px", height: "1px", overflow: "hidden", pointerEvents: "none" });
  document.body.appendChild(_host);
  return _host;
}

export function buildTemplateSvgString(tpl, key = "t") {
  const W = Math.max(120, Number(tpl.width) || 900), H = Math.max(80, Number(tpl.height) || 540);
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("xmlns", NS);
  svg.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("width", String(W));
  svg.setAttribute("height", String(H));
  svg.innerHTML = `<defs></defs><rect width="${W}" height="${H}" fill="${tpl.canvasBgHex || "#ffffff"}"/>`;
  _ensureHost().appendChild(svg);
  const items = (tpl.items || []).map((it, i) => ({ it, i }))
    .sort((a, b) => ((a.it.zOffset || 0) - (b.it.zOffset || 0)) || (a.i - b.i));
  items.forEach(({ it, i }) => {
    if (!it || it.hidden) return;
    const item = { ...it, id: `${key}_${i}` };
    const g = document.createElementNS(NS, "g");
    if (item.opacity != null) g.setAttribute("opacity", String(item.opacity));
    try {
      g.innerHTML = buildAddedItemMarkup(svg, item);
      svg.appendChild(g);
      decorateAttachedItem(g, svg, item, "original", null);
    } catch (err) {
      console.warn("template thumb item skipped:", err);
    }
  });
  svg.querySelectorAll('[data-hit-pad="1"]').forEach((el) => el.remove());
  const xml = new XMLSerializer().serializeToString(svg);
  svg.remove();
  return xml;
}

function _itemsSig(tpl) {
  const arr = Array.isArray(tpl.items) ? tpl.items : [];
  if (!arr.length) return String(tpl.itemCount || 0);
  const first = arr[0]?.id || "";
  const last = arr[arr.length - 1]?.id || "";
  return `${arr.length}_${first}_${last}_${tpl.updatedAt || tpl.createdAt || 0}`;
}

export function invalidateTemplateThumb(tplId) {
  const pref = `${tplId}_`;
  for (const [k, url] of Array.from(_cache.entries())) {
    if (k.startsWith(pref)) {
      _cache.delete(k);
      if (url) setTimeout(() => URL.revokeObjectURL(url), 1200);
    }
  }
}

export function invalidateAllTemplateThumbs() {
  for (const url of _cache.values()) {
    if (url) setTimeout(() => URL.revokeObjectURL(url), 1200);
  }
  _cache.clear();
}

export function templateThumbUrl(tpl) {
  const key = `${tpl.id || "custom"}_${_itemsSig(tpl)}_${tpl.width || 0}x${tpl.height || 0}`;
  if (_cache.has(key)) {
    const hit = _cache.get(key);
    _cache.delete(key);
    _cache.set(key, hit);
    return hit;
  }
  const hasItems = Array.isArray(tpl.items) && tpl.items.length > 0;
  const hasBaked = !hasItems && typeof tpl.thumbSvg === "string" && tpl.thumbSvg.includes("<svg");
  const xml = hasBaked ? tpl.thumbSvg : buildTemplateSvgString(tpl, `th${_cache.size}`);
  const url = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
  if (_cache.size >= MAX_THUMB_CACHE) {
    const oldestKey = _cache.keys().next().value;
    const oldestUrl = _cache.get(oldestKey);
    _cache.delete(oldestKey);
    if (oldestUrl) setTimeout(() => URL.revokeObjectURL(oldestUrl), 1500);
  }
  _cache.set(key, url);
  return url;
}

function _pump() {
  if (_busy) return;
  const job = _queue.shift();
  if (!job) return;
  _busy = true;
  const run = async () => {
    try {
      if (job.img.isConnected) {
        let tpl = job.tpl;
        const needsHydrate = tpl.summaryOnly && !(typeof tpl.thumbSvg === "string" && tpl.thumbSvg.includes("<svg")) && !Array.isArray(tpl.items);
        if (needsHydrate && typeof job.ensureFull === "function") {
          const loaded = await job.ensureFull(tpl);
          if (loaded) tpl = loaded;
        }
        if (job.img.isConnected) {
          job.img.src = templateThumbUrl(tpl);
          job.img.closest(".tpl-thumb")?.classList.add("is-ready");
        }
      }
    } catch (err) {
      console.warn("template thumb render failed:", err);
    }
    _busy = false;
    _pump();
  };
  if (typeof window.requestIdleCallback === "function") window.requestIdleCallback(() => { run(); }, { timeout: 120 });
  else setTimeout(() => { run(); }, 16);
}

// Lazily renders thumbnails as cards scroll into view so opening the gallery stays instant
export function hydrateTemplateThumbs(gridHost, lookup, ensureFull = null) {
  if (_observer) _observer.disconnect();
  _queue.length = 0;
  const imgs = Array.from(gridHost.querySelectorAll("img[data-tpl-thumb]"));
  const enqueue = (img) => {
    const tpl = lookup(img.dataset.tplThumb);
    if (tpl && !img.dataset.queued) { img.dataset.queued = "1"; _queue.push({ img, tpl, ensureFull }); _pump(); }
  };
  if (typeof IntersectionObserver !== "function") { imgs.forEach(enqueue); return; }
  _observer = new IntersectionObserver((entries) => {
    entries.forEach((en) => { if (en.isIntersecting) { _observer.unobserve(en.target); enqueue(en.target); } });
  }, { root: gridHost.closest(".modal-bd") || null, rootMargin: "240px" });
  imgs.forEach((img) => _observer.observe(img));
}
