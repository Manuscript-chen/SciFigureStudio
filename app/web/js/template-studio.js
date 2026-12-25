/* Publication-Grade WYSIWYG Scientific Templates Studio (Two-Tier Taxonomy: Usage x Composition + Benchmark Filter Chip) */

import { APP, apiGet, apiPost, commitChange, escAttr, getCurFig, getScene, pushHistory, showToast } from "/js/state.js";
import { classifyTemplate, LAYOUT_CATS, USAGE_CATS } from "/js/template-taxonomy.js";
import { buildTemplateSvgString, hydrateTemplateThumbs, invalidateTemplateThumb } from "/js/template-thumbs.js";

let _builtinTemplates = [];
let _customTemplates = [];
let _loadedBuiltins = false;
let _curUsage = "all";
let _curLayout = "all";
let _benchmarkOnly = false;
let _applyMode = "new_canvas"; // "new_canvas" | "current"
let _onAiGenTpl = () => {};
let _onCreateBlankFig = async () => null;

const SEARCH_SYNONYMS = {
  flow: ["流程", "流", "步骤", "pipeline"], flowchart: ["流程"], pipeline: ["流程", "管线"], workflow: ["流程"],
  network: ["网络", "神经"], neural: ["神经", "网络"], arch: ["架构"], architecture: ["架构", "框架"], framework: ["框架"],
  roadmap: ["路线", "技术路线"], route: ["路线"], loop: ["循环", "闭环"], cycle: ["循环"], radial: ["环形", "辐射"],
  layer: ["层", "分层"], stack: ["层叠", "堆叠"], model: ["模型", "建模"], compare: ["对比", "消融"], lens: ["放大"],
  nsfc: ["国自然", "基金", "大创"], mcm: ["美赛"], cumcm: ["国赛", "数模"], nature: ["Nature", "Science", "顶刊"],
  abstract: ["图形摘要", "摘要"], stat: ["统计", "图表", "实验"], map: ["地图", "地形", "热图"],
};

function _searchTokens(q) {
  const base = q.trim().toLowerCase();
  if (!base) return [];
  const toks = new Set([base]);
  base.split(/[\s,，]+/).forEach((w) => {
    if (!w) return;
    toks.add(w);
    (SEARCH_SYNONYMS[w] || []).forEach((s2) => toks.add(s2.toLowerCase()));
    Object.entries(SEARCH_SYNONYMS).forEach(([k, arr]) => { if (arr.some((a) => a.toLowerCase() === w)) toks.add(k); });
  });
  return [...toks];
}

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

function _enrichTemplate(t, extra = {}) {
  const base = { ...t, ...extra };
  const cls = classifyTemplate(base);
  return { ...base, usage: cls.usage, layoutCat: cls.layoutCat };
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
      ...(Array.isArray(benchList) ? benchList.map((t) => _enrichTemplate(t, { benchmark: true })) : []),
      ...(Array.isArray(pubList) ? pubList.map((t) => _enrichTemplate(t, { benchmark: Boolean(t.benchmark) })) : []),
    ];
    if (merged.length) {
      _builtinTemplates = merged;
      _loadedBuiltins = true;
    }
  } catch (err) { console.warn("Failed loading built-in templates:", err); }
}

async function _hydrateCustomTemplate(tpl) {
  if (!tpl) return null;
  if (Array.isArray(tpl.items) && !tpl.summaryOnly) return tpl;
  const res = await apiGet(`/api/templates/item?id=${encodeURIComponent(tpl.id)}`);
  if (res.ok && res.template) {
    Object.assign(tpl, res.template, { summaryOnly: false });
    return tpl;
  }
  return null;
}

export async function openTemplateStudio(initialCat = "all", opts = {}) {
  _curUsage = "all";
  _curLayout = "all";
  _benchmarkOnly = false;
  if (USAGE_CATS.some((u) => u.id === initialCat)) _curUsage = initialCat;
  else if (LAYOUT_CATS.some((l) => l.id === initialCat)) _curLayout = initialCat;
  else if (initialCat === "benchmark") _benchmarkOnly = true;

  const m = document.getElementById("templateModal");
  if (!m) return;
  const search = document.getElementById("tplSearchInp");
  if (search) search.value = String(opts.query || "");
  document.getElementById("tplSaveBar")?.classList.add("is-hidden");
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  renderTemplateStudio();

  await ensureBuiltinTemplates();
  renderTemplateStudio();
  try {
    const res = await apiGet("/api/templates?summary=1");
    if (res.ok && Array.isArray(res.templates)) {
      _customTemplates = res.templates.map((t) => _enrichTemplate(t, { isCustom: true }));
      renderTemplateStudio();
    }
  } catch (err) { void err; }
}

function renderTemplateStudio() {
  const usageHost = document.getElementById("tplCatTabs");
  const layoutHost = document.getElementById("tplLayoutTabs");
  const gridHost = document.getElementById("tplGridHost");
  const modeHost = document.getElementById("tplApplyModeSeg");
  if (!usageHost || !gridHost) return;

  if (modeHost) {
    modeHost.innerHTML = `
      <button type="button" class="ic-mode-btn ${_applyMode === "new_canvas" ? "active" : ""}" data-tmode="new_canvas">新建画布套用</button>
      <button type="button" class="ic-mode-btn ${_applyMode === "current" ? "active" : ""}" data-tmode="current">叠加到当前图</button>`;
    modeHost.querySelectorAll("[data-tmode]").forEach((b) => {
      b.onclick = () => { _applyMode = b.dataset.tmode; renderTemplateStudio(); };
    });
  }

  const allPool = [..._customTemplates, ..._builtinTemplates];
  const titleEl = document.getElementById("tplModalTitle");
  if (titleEl) {
    titleEl.textContent = `科研构图与流程模板库（${allPool.length} 套可编辑）`;
  }

  const q = (document.getElementById("tplSearchInp")?.value || "").trim().toLowerCase();
  const toks = _searchTokens(q);
  const hitSearch = (t) => {
    if (!toks.length) return true;
    const hay = `${t.name || ""} ${t.desc || ""} ${t.venue || ""} ${t.usage || ""} ${t.layoutCat || ""} ${(t.tags || []).join(" ")}`.toLowerCase();
    return toks.some((k) => hay.includes(k));
  };

  const baseAfterSearchAndBench = allPool.filter((t) => (!_benchmarkOnly || t.benchmark) && hitSearch(t));

  // Level 1: Usage tabs (hide empty categories except "all")
  const usageHtml = USAGE_CATS.map((u) => {
    const cnt = u.id === "all"
      ? baseAfterSearchAndBench.length
      : baseAfterSearchAndBench.filter((t) => (u.id === "custom" ? t.isCustom : (!t.isCustom && t.usage === u.id))).length;
    if (u.id !== "all" && cnt === 0 && _curUsage !== u.id) return "";
    return `<button type="button" class="ic-tab ${_curUsage === u.id ? "active" : ""}" data-tusage="${u.id}" data-tcat="${u.id}">${u.name} (${cnt})</button>`;
  }).filter(Boolean).join("");

  const benchCount = allPool.filter((t) => t.benchmark && hitSearch(t)).length;
  const benchChip = benchCount > 0
    ? `<button type="button" class="ic-tab tpl-bench-chip ${_benchmarkOnly ? "active" : ""}" id="btnTplBenchOnly">仅看标杆复现 (${benchCount})</button>`
    : "";
  usageHost.innerHTML = `<span class="tpl-tier-lbl">用途</span>${usageHtml}${benchChip}`;

  usageHost.querySelectorAll("[data-tusage]").forEach((b) => {
    b.onclick = () => {
      _curUsage = b.dataset.tusage;
      if (_curUsage === "custom") _curLayout = "all";
      renderTemplateStudio();
    };
  });
  document.getElementById("btnTplBenchOnly")?.addEventListener("click", () => {
    _benchmarkOnly = !_benchmarkOnly;
    if (_benchmarkOnly && _curUsage === "custom") _curUsage = "all";
    renderTemplateStudio();
  });

  // Level 2: Composition / Layout tabs scoped by active Usage (hide empty categories!)
  const afterUsage = baseAfterSearchAndBench.filter((t) => {
    if (_curUsage === "all") return true;
    if (_curUsage === "custom") return Boolean(t.isCustom);
    return !t.isCustom && t.usage === _curUsage;
  });

  if (layoutHost) {
    if (_curUsage === "custom") {
      layoutHost.innerHTML = "";
      layoutHost.classList.add("is-hidden");
    } else {
      layoutHost.classList.remove("is-hidden");
      const layoutHtml = LAYOUT_CATS.map((l) => {
        const cnt = l.id === "all" ? afterUsage.length : afterUsage.filter((t) => t.layoutCat === l.id).length;
        if (l.id !== "all" && cnt === 0 && _curLayout !== l.id) return "";
        return `<button type="button" class="ic-tab ${_curLayout === l.id ? "active" : ""}" data-tlayout="${l.id}">${l.name} (${cnt})</button>`;
      }).filter(Boolean).join("");
      layoutHost.innerHTML = `<span class="tpl-tier-lbl">构图</span>${layoutHtml}`;
      layoutHost.querySelectorAll("[data-tlayout]").forEach((b) => {
        b.onclick = () => { _curLayout = b.dataset.tlayout; renderTemplateStudio(); };
      });
    }
  }

  const finalList = afterUsage.filter((t) => _curLayout === "all" || t.layoutCat === _curLayout);
  const layoutNameOf = (id) => LAYOUT_CATS.find((l) => l.id === id)?.name || "";

  const cardsHtml = finalList.map((t) => {
    const attrKey = t.isCustom ? `data-apply-utpl="${escAttr(t.id)}"` : `data-apply-btpl="${escAttr(t.id)}"`;
    const benchTag = t.benchmark ? `<span class="tpl-bench-tag">标杆复现</span>` : "";
    const lTag = layoutNameOf(t.layoutCat);
    const vTag = t.isCustom ? "个人自存" : (lTag || t.venue || "通用");
    return `<div class="tpl-card">
      <button type="button" class="tpl-card-main" ${attrKey}>
        <div class="tpl-thumb"><img class="tpl-thumb-img" data-tpl-thumb="${escAttr(t.id)}" alt="${escAttr(t.name)}"/></div>
        <div class="tpl-card-head">
          <strong>${escAttr(t.name)}</strong>
          <span class="tpl-tags-row">${benchTag}<span class="tpl-venue-tag">${escAttr(vTag)}</span></span>
        </div>
        <span class="tpl-desc">${escAttr(t.desc || `${t.itemCount ?? (t.items || []).length} 个可编辑矢量组件`)}</span>
      </button>
      ${t.isCustom ? `<button type="button" class="tpl-del-btn" data-del-utpl="${escAttr(t.id)}" aria-label="删除模板">删除</button>` : ""}
    </div>`;
  }).join("");

  const emptyMsg = _curUsage === "custom" && !q
    ? "暂无个人自存模板，点上方“保存当前图为模板”即可复用你的版式"
    : (!_loadedBuiltins && !q ? "正在加载模板库..." : "当前筛选条件下暂无模板，可切换用途/构图或清空搜索词");
  gridHost.innerHTML = cardsHtml || `<div class="wps-empty-hint" style="grid-column:1/-1;padding:28px;">${emptyMsg}</div>`;
  hydrateTemplateThumbs(gridHost, (tid) => _builtinTemplates.find((x) => x.id === tid) || _customTemplates.find((x) => x.id === tid), _hydrateCustomTemplate);

  gridHost.querySelectorAll("[data-apply-btpl]").forEach((b) => {
    b.onclick = () => {
      const tpl = _builtinTemplates.find((x) => x.id === b.dataset.applyBtpl);
      if (tpl) applyTemplateItems(JSON.parse(JSON.stringify(tpl.items || [])), tpl.name, tpl.width || 900, tpl.height || 540);
    };
  });
  gridHost.querySelectorAll("[data-apply-utpl]").forEach((b) => {
    b.onclick = async () => {
      const tpl = _customTemplates.find((x) => x.id === b.dataset.applyUtpl);
      if (!tpl) return;
      const full = await _hydrateCustomTemplate(tpl);
      if (full && Array.isArray(full.items) && full.items.length) {
        applyTemplateItems(JSON.parse(JSON.stringify(full.items)), full.name, full.width, full.height);
      } else {
        showToast("加载自定义模板内容失败，请重试");
      }
    };
  });
  gridHost.querySelectorAll("[data-del-utpl]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const res = await apiPost("/api/templates/delete", { id: b.dataset.delUtpl });
      if (res.ok) {
        _customTemplates = (res.templates || []).map((t) => _enrichTemplate(t, { isCustom: true }));
        renderTemplateStudio();
        showToast("已删除自定义模板");
      }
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
  } else if (fig && !hasExisting) {
    const rename = /^新建(科研)?画布/.test(fig.name || "") ? String(title || "").slice(0, 40) : "";
    fig.width = tw;
    fig.height = th;
    fig.viewBox = `0 0 ${tw} ${th}`;
    if (rename) fig.name = rename;
    const opRes = await apiPost("/api/ops", {
      figId: fig.id, actor: "human", senderId: APP.clientId, note: `套用模板 ${title}`,
      ops: [{ op: "set_canvas", width: tw, height: th, name: rename }],
    }).catch((err) => { console.warn("template set_canvas skipped:", err); return null; });
    if (opRes?.version) getScene(fig.id).version = opRes.version;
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
  APP.selectedIds = [];
  closeTemplateModal();
  commitChange();
  requestAnimationFrame(() => window.dispatchEvent(new CustomEvent("sfs:fit-viewport")));
  showToast(`已套用“${title}”，共 ${newIds.length} 个可编辑元素`);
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
    _onAiGenTpl("请帮我按学术期刊风格构建一套结构清晰、无重叠、可拆改的科研模板。");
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
    let bakedThumb = "";
    try {
      const rawXml = buildTemplateSvgString({ id: "save_preview", width: fig.width || 900, height: fig.height || 540, items }, "sv");
      if (rawXml.length <= 115000) bakedThumb = rawXml;
    } catch (err) { void err; }
    const res = await apiPost("/api/templates", { name, category: "custom", width: fig.width || 900, height: fig.height || 540, items, thumbSvg: bakedThumb });
    if (res.ok) {
      if (res.template?.id) invalidateTemplateThumb(res.template.id);
      _customTemplates = (res.templates || []).map((t) => _enrichTemplate(t, { isCustom: true }));
      document.getElementById("tplSaveBar")?.classList.add("is-hidden");
      _curUsage = "custom";
      _curLayout = "all";
      renderTemplateStudio();
      showToast(`已保存自定义模板“${name}”`);
    } else {
      showToast("保存模板失败，请重试");
    }
  });

  window.addEventListener("sfs:templates-updated", async (ev) => {
    const tid = ev?.detail?.id || ev?.detail?.deletedId || "";
    if (tid) invalidateTemplateThumb(tid);
    const res = await apiGet("/api/templates?summary=1");
    if (res.ok && Array.isArray(res.templates)) {
      _customTemplates = res.templates.map((t) => _enrichTemplate(t, { isCustom: true }));
      if (isTemplateModalOpen()) renderTemplateStudio();
    }
  });
}
