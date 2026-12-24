/* Publication-Grade WYSIWYG Scientific Templates + Persistent User Custom Templates Studio */

import { APP, apiGet, apiPost, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";
import { serializeCleanSvg } from "/js/svg-render.js";

const TPL_CATS = [
  { id: "all", name: "全部视觉模板" },
  { id: "benchmark", name: "顶刊/数模标杆模板" },
  { id: "custom", name: "个人自存模板" },
  { id: "isometric", name: "空间立体与层叠" },
  { id: "flowchart", name: "算法与求解流程" },
  { id: "architecture", name: "AI模型与系统架构" },
  { id: "mcm_cumcm", name: "数模机理与评价" },
  { id: "roadmap", name: "基金大创技术路线" },
  { id: "radial", name: "环形与辐射机理" },
  { id: "pathway", name: "实验装置与通路" },
  { id: "lens", name: "放大对比与定位" },
  { id: "diagram", name: "集合层次与因果" },
];

let _builtinTemplates = [];
let _customTemplates = [];
let _loadedBuiltins = false;
let _curCat = "all";
let _applyMode = "new_canvas"; // "new_canvas" | "current"
let _onAiGenTpl = () => {};
let _onCreateBlankFig = async () => null;

export function registerTemplateStudioCallbacks(cbs) {
  if (cbs.onAiGenTpl) _onAiGenTpl = cbs.onAiGenTpl;
  if (cbs.onCreateBlankFig) _onCreateBlankFig = cbs.onCreateBlankFig;
}

export function isTemplateModalOpen() {
  return Boolean(document.getElementById("templateModal")?.classList.contains("open"));
}

export function closeTemplateModal() {
  const m = document.getElementById("templateModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

async function ensureBuiltinTemplates() {
  if (_loadedBuiltins && _builtinTemplates.length) return;
  try {
    const [rPub, rBench] = await Promise.all([
      fetch("/assets/templates_pub.json", { cache: "no-store" }),
      fetch("/assets/templates_benchmark.json", { cache: "no-store" }).catch((err) => { console.warn("benchmark templates load skipped:", err); return { ok: false }; }),
    ]);
    const benchList = rBench.ok ? await rBench.json() : [];
    const pubList = rPub.ok ? await rPub.json() : [];
    const merged = [
      ...(Array.isArray(benchList) ? benchList.map((t) => ({ ...t, benchmark: true })) : []),
      ...(Array.isArray(pubList) ? pubList : []),
    ];
    if (merged.length) {
      _builtinTemplates = merged;
      _loadedBuiltins = true;
    }
  } catch (err) { console.warn("Failed loading built-in templates:", err); }
}

export async function openTemplateStudio(initialCat = "all") {
  _curCat = initialCat || "all";
  const m = document.getElementById("templateModal");
  if (!m) return;
  const search = document.getElementById("tplSearchInp");
  if (search) search.value = "";
  document.getElementById("tplSaveBar")?.classList.add("is-hidden");
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  renderTemplateStudio();

  await ensureBuiltinTemplates();
  renderTemplateStudio();
  try {
    const res = await apiGet("/api/templates");
    if (res.ok && Array.isArray(res.templates)) {
      _customTemplates = res.templates;
      renderTemplateStudio();
    }
  } catch (err) { void err; }
}

function renderTemplateStudio() {
  const tabsHost = document.getElementById("tplCatTabs");
  const gridHost = document.getElementById("tplGridHost");
  const modeHost = document.getElementById("tplApplyModeSeg");
  if (!tabsHost || !gridHost) return;

  if (modeHost) {
    modeHost.innerHTML = `
      <button type="button" class="ic-mode-btn ${_applyMode === "new_canvas" ? "active" : ""}" data-tmode="new_canvas">新建空白画布套用</button>
      <button type="button" class="ic-mode-btn ${_applyMode === "current" ? "active" : ""}" data-tmode="current">叠加到当前图</button>`;
    modeHost.querySelectorAll("[data-tmode]").forEach((b) => {
      b.onclick = () => { _applyMode = b.dataset.tmode; renderTemplateStudio(); };
    });
  }

  const titleEl = document.getElementById("tplModalTitle");
  if (titleEl) {
    titleEl.textContent = `顶刊与数模构图及标杆复现模板库（${_builtinTemplates.length + _customTemplates.length} 套可拆改）`;
  }

  tabsHost.innerHTML = TPL_CATS.map((c) => {
    const cnt = c.id === "custom"
      ? _customTemplates.length
      : (c.id === "all"
        ? _builtinTemplates.length + _customTemplates.length
        : (c.id === "benchmark"
          ? _builtinTemplates.filter((t) => t.benchmark).length
          : _builtinTemplates.filter((t) => t.cat === c.id).length));
    return `<button type="button" class="ic-tab ${_curCat === c.id ? "active" : ""}" data-tcat="${c.id}">${c.name} (${cnt})</button>`;
  }).join("");
  tabsHost.querySelectorAll("[data-tcat]").forEach((b) => {
    b.onclick = () => { _curCat = b.dataset.tcat; renderTemplateStudio(); };
  });

  const q = (document.getElementById("tplSearchInp")?.value || "").trim().toLowerCase();
  const builtIns = _curCat === "custom" ? [] : _builtinTemplates.filter((t) => {
    if (_curCat === "benchmark" && !t.benchmark) return false;
    if (_curCat !== "all" && _curCat !== "benchmark" && t.cat !== _curCat) return false;
    if (q) return `${t.name || ""} ${t.desc || ""} ${t.venue || ""} ${(t.tags || []).join(" ")}`.toLowerCase().includes(q);
    return true;
  });
  const customs = (_curCat === "all" || _curCat === "custom")
    ? _customTemplates.filter((t) => !q || `${t.name || ""} ${t.venue || ""} ${t.desc || ""} ${(t.tags || []).join(" ")}`.toLowerCase().includes(q))
    : [];

  const renderCustomThumb = (t) => {
    if (t.thumbSvg) return t.thumbSvg;
    const fw = Math.max(t.width || 900, 1), fh = Math.max(t.height || 540, 1);
    const els = (t.items || []).slice(0, 120).map((it) => {
      const rx = ((it.x || 0) / fw) * 180, ry = ((it.y || 0) / fh) * 110;
      const rw = Math.max(3, ((it.w ?? it.width ?? 60) / fw) * 180);
      const rh = Math.max(2.5, ((it.h ?? it.height ?? 20) / fh) * 110);
      if (it.addType === "connector") {
        const x2 = ((it.x2 ?? (it.x || 0) + 40) / fw) * 180, y2 = ((it.y2 ?? (it.y || 0)) / fh) * 110;
        return `<line x1="${rx.toFixed(1)}" y1="${ry.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${escAttr(it.colorHex || "#475569")}" stroke-width="0.9"/>`;
      }
      if (it.addType === "image" && it.dataUri) {
        return `<image href="${escAttr(it.dataUri)}" x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" preserveAspectRatio="xMidYMid slice"/>`;
      }
      if (it.addType === "chart" && it.svgMarkup) {
        const inner = it.svgMarkup.replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
        const ow = Math.max(it.origW || it.w || 280, 1), oh = Math.max(it.origH || it.h || 195, 1);
        return `<svg x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" viewBox="0 0 ${ow} ${oh}" preserveAspectRatio="xMidYMid meet">${inner}</svg>`;
      }
      if (it.addType === "raw_svg" && it.svgMarkup) {
        const sx = 180 / fw, sy = 110 / fh;
        return `<g transform="scale(${sx.toFixed(4)},${sy.toFixed(4)})">${it.svgMarkup}</g>`;
      }
      if (it.addType === "text") return `<rect x="${rx.toFixed(1)}" y="${(ry + rh * 0.3).toFixed(1)}" width="${Math.min(rw, 42).toFixed(1)}" height="${Math.max(2.2, Math.min(5, rh * 0.35)).toFixed(1)}" rx="1" fill="${escAttr(it.colorHex || "#334155")}" opacity="0.65"/>`;
      return `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" rx="2" fill="${escAttr(it.fillHex || "#f1f5f9")}" fill-opacity="${Math.min(0.85, Math.max(0.2, it.fillOpacity ?? 0.5))}" stroke="${escAttr(it.strokeHex || "#64748b")}" stroke-width="0.7"/>`;
    }).join("");
    return `<svg viewBox="0 0 180 110"><rect width="180" height="110" fill="#ffffff"/>${els}</svg>`;
  };

  const cardsHtml = [
    ...customs.map((t) => `
      <div class="tpl-card">
        <button type="button" class="tpl-card-main" data-apply-utpl="${escAttr(t.id)}">
          <div class="tpl-thumb">${renderCustomThumb(t)}</div>
          <div class="tpl-card-head"><strong>${escAttr(t.name)}</strong><span class="tpl-venue-tag">${escAttr(t.venue || "复现模板")}</span></div>
          <span class="tpl-desc">${escAttr(t.desc || `${(t.items || []).length} 个可拆改矢量组件`)}</span>
        </button>
        <button type="button" class="tpl-del-btn" data-del-utpl="${escAttr(t.id)}" aria-label="删除模板">删除</button>
      </div>`),
    ...builtIns.map((t) => `
      <div class="tpl-card">
        <button type="button" class="tpl-card-main" data-apply-btpl="${escAttr(t.id)}">
          <div class="tpl-thumb">${t.thumb || renderCustomThumb(t)}</div>
          <div class="tpl-card-head"><strong>${escAttr(t.name)}</strong><span class="tpl-venue-tag">${escAttr(t.venue || "顶刊")}</span></div>
          <span class="tpl-desc">${escAttr(t.desc)}</span>
        </button>
      </div>`),
  ].join("");

  gridHost.innerHTML = cardsHtml || `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">${_curCat === "custom" ? "暂无自定义模板，点上方“保存当前图为模板”即可复用你的精排版式" : "正在加载顶刊模板库..."}</div>`;

  gridHost.querySelectorAll("[data-apply-btpl]").forEach((b) => {
    b.onclick = () => {
      const tpl = _builtinTemplates.find((x) => x.id === b.dataset.applyBtpl);
      if (tpl) applyTemplateItems(JSON.parse(JSON.stringify(tpl.items || [])), tpl.name, tpl.width || 900, tpl.height || 540);
    };
  });
  gridHost.querySelectorAll("[data-apply-utpl]").forEach((b) => {
    b.onclick = () => {
      const tpl = _customTemplates.find((x) => x.id === b.dataset.applyUtpl);
      if (tpl) applyTemplateItems(JSON.parse(JSON.stringify(tpl.items || [])), tpl.name, tpl.width, tpl.height);
    };
  });
  gridHost.querySelectorAll("[data-del-utpl]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const res = await apiPost("/api/templates/delete", { id: b.dataset.delUtpl });
      if (res.ok) { _customTemplates = res.templates || []; renderTemplateStudio(); showToast("已删除自定义模板"); }
    };
  });
}

async function applyTemplateItems(rawItems, title, tplW = 900, tplH = 540) {
  if (!rawItems.length) return;
  let fig = getCurFig();
  const hasExisting = Boolean(fig && ((fig.blocks || []).length > 0 || (getScene(fig.id).addedItems || []).length > 0));
  const tw = Math.max(320, Math.min(2400, Math.round(tplW || 900)));
  const th = Math.max(240, Math.min(2400, Math.round(tplH || 540)));
  if (_applyMode === "new_canvas" && hasExisting) {
    const created = await _onCreateBlankFig(title, tw, th);
    if (created) fig = created;
  } else if (fig && !hasExisting && (fig.width !== tw || fig.height !== th)) {
    fig.width = tw;
    fig.height = th;
    fig.viewBox = `0 0 ${tw} ${th}`;
    apiPost("/api/ops", { figId: fig.id, actor: "human", note: `适配模板画布 ${tw}×${th}`, ops: [{ op: "set_canvas", width: tw, height: th }] }).catch((err) => { console.warn("template set_canvas skipped:", err); });
  }
  if (!fig) return;
  const sc = getScene(fig.id);
  const ts = Date.now().toString(36).slice(-4);
  pushHistory();
  const newIds = [];
  rawItems.forEach((it, idx) => {
    const copy = JSON.parse(JSON.stringify(it));
    copy.id = `add_tpl_${ts}_${idx}`;
    copy.isAdded = true;
    sc.addedItems.push(copy);
    newIds.push(copy.id);
  });
  APP.selectedIds = newIds;
  closeTemplateModal();
  commitChange();
  requestAnimationFrame(() => window.dispatchEvent(new CustomEvent("sfs:fit-viewport")));
  showToast(`已套用“${title}”（${newIds.length} 个独立可拆改矢量组件，双击文字直接改）`);
}

function buildLiveThumbSvg(items, fig) {
  // Prefer compact schematic thumbnail of the saved editable items
  const fw = fig.width || 900, fh = fig.height || 540;
  if (items.length <= 40) {
    const rects = items.slice(0, 32).map((it) => {
      const rx = ((it.x || 0) / fw) * 180;
      const ry = ((it.y || 0) / fh) * 110;
      const rw = Math.max(8, ((it.w ?? it.width ?? 80) / fw) * 180);
      const rh = Math.max(6, ((it.h ?? it.height ?? 28) / fh) * 110);
      const fill = it.fillHex || it.boxFill || "#f1f5f9";
      const stroke = it.strokeHex || it.boxStroke || "#64748b";
      return `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" rx="2" fill="${escAttr(fill)}" stroke="${escAttr(stroke)}" stroke-width="0.9"/>`;
    }).join("");
    return `<svg viewBox="0 0 180 110"><rect x="0" y="0" width="180" height="110" fill="#ffffff"/>${rects}</svg>`;
  }
  return serializeCleanSvg().slice(0, 48000);
}

export function initTemplateStudio() {
  document.getElementById("btnCloseTpl")?.addEventListener("click", closeTemplateModal);
  document.getElementById("templateModal")?.addEventListener("click", (e) => { if (e.target.id === "templateModal") closeTemplateModal(); });
  document.getElementById("tplSearchInp")?.addEventListener("input", renderTemplateStudio);

  document.getElementById("btnShowSaveTpl")?.addEventListener("click", () => {
    const bar = document.getElementById("tplSaveBar");
    bar?.classList.remove("is-hidden");
    const inp = document.getElementById("tplNameInp");
    if (inp) { inp.value = `${getCurFig()?.name || "科研图"}_模板`; inp.focus(); inp.select(); }
  });

  document.getElementById("btnAiMakeTpl")?.addEventListener("click", () => {
    closeTemplateModal();
    _onAiGenTpl("请参照 Nature 与 IEEE 顶刊克制风格，帮我构建一套结构清晰、无重叠、使用深海蓝、松青与暖陶配色的可拆改科研架构模板。");
  });

  document.getElementById("btnConfirmSaveTpl")?.addEventListener("click", async () => {
    const fig = getCurFig();
    if (!fig) return;
    const sc = getScene(fig.id);
    const name = (document.getElementById("tplNameInp")?.value || "").trim();
    if (!name) { showToast("请先输入模板名称"); return; }
    let items = JSON.parse(JSON.stringify(sc.addedItems || []));
    if (!items.length) {
      items = (fig.blocks || []).filter((b) => b.kind === "plate" || b.kind === "text").slice(0, 14).map((b, i) => ({
        isAdded: true, addType: b.kind === "text" ? "text" : "shape", kind: b.kind === "text" ? "text" : "module",
        shapeType: "roundrect", label: b.label || b.text || `模块${i + 1}`, text: b.text || b.label || "",
        x: Math.round(b.bbox?.[0] || 60 + i * 28), y: Math.round(b.bbox?.[1] || 60 + i * 22),
        w: Math.max(80, Math.round(b.bbox?.[2] || 140)), h: Math.max(32, Math.round(b.bbox?.[3] || 44)),
        fillMode: "solid", fillHex: "#f8fafc", fillOpacity: 0.96, strokeMode: "solid", strokeHex: "#94a3b8", strokeWidth: 1.2, rx: 6, fontSize: 12,
      }));
    }
    const thumbSvg = buildLiveThumbSvg(items, fig);
    const res = await apiPost("/api/templates", { name, category: "custom", width: fig.width || 900, height: fig.height || 540, items, thumbSvg });
    if (res.ok) {
      _customTemplates = res.templates || [];
      document.getElementById("tplSaveBar")?.classList.add("is-hidden");
      _curCat = "custom";
      renderTemplateStudio();
      showToast(`已保存自定义模板“${name}”`);
    } else {
      showToast("保存模板失败，请重试");
    }
  });
}
