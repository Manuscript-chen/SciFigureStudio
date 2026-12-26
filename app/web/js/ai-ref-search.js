/* In-App AI Reference Image Attachment & Fast Visual Academic Reference Search Controller */

import { addItemsToProjectAssets } from "/js/asset-pool-store.js";
import { setActiveAiStage } from "/js/ai-workflow-cards.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { isOfflineApp } from "/js/offline-runtime.js";
import { runRefDetailCrop3x } from "/js/part-studio-ui.js";
import { APP, apiGet, apiPost, commitChange, escAttr, getCurFig, humanError, pushHistory, showToast } from "/js/state.js";

async function _postWithTimeout(path, body, timeoutMs = 18000) {
  if (isOfflineApp()) return apiPost(path, body);
  const ctrl = typeof AbortController === "function" ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
  try {
    const r = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: ctrl?.signal,
    });
    const data = await r.json().catch(() => ({ ok: false }));
    if (!r.ok && data && data.ok === undefined) data.ok = false;
    return data;
  } catch (err) {
    if (err?.name === "AbortError") {
      return { ok: false, timedOut: true, error: "检索超时（超过 18 秒未响应），请检查网络或稍后重试。" };
    }
    return { ok: false, code: "ERR_NETWORK", error: String(err) };
  } finally {
    if (timer) clearTimeout(timer);
  }
}

let _onSwitchToSwapTab = () => {};
export function registerAiRefSearchCallbacks(cbs) {
  if (cbs.onSwitchToSwapTab) _onSwitchToSwapTab = cbs.onSwitchToSwapTab;
}

function refThumbUrl(pathStr) {
  if (!pathStr) return "";
  return `/api/ai/ref-image?path=${encodeURIComponent(pathStr)}`;
}

export function renderRefBadge() {
  const pill = document.getElementById("aiRefPill");
  const clearBtn = document.getElementById("btnClearAiRef");
  const prevRow = document.getElementById("aiRefPreviewRow");
  const prevImg = document.getElementById("aiRefPreviewImg");
  const prevName = document.getElementById("aiRefPreviewName");
  const name = APP.aiRefName || "";
  const hasRef = Boolean(name || APP.aiRefImagePath);

  if (pill) {
    if (hasRef) {
      pill.textContent = `参考图：${name.slice(0, 18)}`;
      pill.classList.remove("is-hidden");
    } else {
      pill.textContent = "";
      pill.classList.add("is-hidden");
    }
  }
  clearBtn?.classList.toggle("is-hidden", !hasRef);

  if (prevRow && prevImg) {
    const src = APP.aiRefPreviewUrl || refThumbUrl(APP.aiRefImagePath);
    if (hasRef && src) {
      prevImg.src = src;
      if (prevName) prevName.textContent = name || "已关联参考图";
      prevRow.classList.remove("is-hidden");
    } else {
      prevImg.removeAttribute("src");
      prevRow.classList.add("is-hidden");
    }
  }
  window.dispatchEvent(new CustomEvent("sfs:ref-updated"));
}

export function clearAttachedRef() {
  APP.aiRefImagePath = "";
  APP.aiRefName = "";
  APP.aiRefPreviewUrl = "";
  renderRefBadge();
}

let _runSearchFn = null;
let _runTopoFn = null;

export async function triggerAcademicSearch(queryText = "", { deepAi = false } = {}) {
  const searchPanel = document.getElementById("aiSearchPanel");
  const searchInp = document.getElementById("aiSearchQueryInp");
  searchPanel?.classList.remove("is-hidden");
  if (searchInp && queryText) searchInp.value = queryText;
  searchInp?.focus();
  if (_runSearchFn && (queryText || (searchInp?.value || "").trim())) {
    await _runSearchFn({ deepAi });
  }
}

export async function triggerTopoMatch(queryText = "") {
  const searchPanel = document.getElementById("aiSearchPanel");
  const searchInp = document.getElementById("aiSearchQueryInp");
  searchPanel?.classList.remove("is-hidden");
  if (searchInp && queryText) searchInp.value = queryText;
  searchInp?.focus();
  if (_runTopoFn && (queryText || (searchInp?.value || "").trim() || (document.getElementById("aiPromptInput")?.value || "").trim())) {
    await _runTopoFn({ cycleNext: false });
  }
}

export function initAiRefSearch() {
  const btnAttach = document.getElementById("btnAttachAiRef");
  const inpFile = document.getElementById("aiRefFileInp");
  const btnClear = document.getElementById("btnClearAiRef");
  const btnClearPrev = document.getElementById("btnClearAiRefPrev");
  const btnToggleSearch = document.getElementById("btnToggleAiSearch");
  const searchPanel = document.getElementById("aiSearchPanel");
  const searchInp = document.getElementById("aiSearchQueryInp");
  const btnRunSearch = document.getElementById("btnRunAiSearch");
  const resultsHost = document.getElementById("aiSearchResults");

  btnAttach?.addEventListener("click", () => inpFile?.click());
  inpFile?.addEventListener("change", () => {
    const file = inpFile.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = String(reader.result || "");
      const r = await apiPost("/api/ai/attach-ref", {
        figId: APP.figId,
        fileName: file.name,
        base64Data: dataUrl,
      });
      if (r.ok) {
        APP.aiRefImagePath = r.refImagePath || "";
        APP.aiRefName = r.name || file.name;
        APP.aiRefPreviewUrl = dataUrl;
        renderRefBadge();
        showToast(`已关联参考图：${APP.aiRefName}`);
      } else {
        showToast(humanError(r, "参考图导入失败"));
      }
      inpFile.value = "";
    };
    reader.readAsDataURL(file);
  });

  const doClearRef = async () => {
    await apiPost("/api/ai/attach-ref", { figId: APP.figId, clear: true });
    clearAttachedRef();
    document.getElementById("aiRefCropsHost")?.classList.add("is-hidden");
    showToast("已移除参考图");
  };
  btnClear?.addEventListener("click", doClearRef);
  btnClearPrev?.addEventListener("click", doClearRef);
  document.getElementById("btnCropRef3x")?.addEventListener("click", () => {
    runRefDetailCrop3x({
      onAttachTile: async (tile) => {
        const att = await apiPost("/api/ai/attach-ref", { figId: APP.figId, path: tile.outPath });
        if (!att.ok) { showToast(humanError(att, "切换局部参考图失败")); return; }
        APP.aiRefImagePath = att.refImagePath || tile.outPath;
        APP.aiRefName = `3×切片 #${tile.index} (${tile.label})`;
        APP.aiRefPreviewUrl = tile.previewUrl;
        renderRefBadge();
        showToast(`已锁定 3× 局部切片 #${tile.index}，可先精细雕琢单件`);
      },
    });
  });

  btnToggleSearch?.addEventListener("click", () => {
    document.getElementById("aiToolsMenu")?.classList.remove("open");
    document.getElementById("aiToolsMenu")?.setAttribute("aria-hidden", "true");
    document.getElementById("btnAiToolsMenu")?.setAttribute("aria-expanded", "false");
    searchPanel?.classList.remove("is-hidden");
    searchInp?.focus();
  });
  document.getElementById("btnCloseAiSearch")?.addEventListener("click", () => {
    searchPanel?.classList.add("is-hidden");
  });

  let _lastQuery = "";
  let _batch = 0;
  const _seenUrls = new Set();

  async function insertRefHitOntoCanvas(hit) {
    const fig = getCurFig();
    if (!fig || !hit?.localPath) return;
    const label = `${hit.journal || "参考"} · ${hit.figureLabel || "素材"}`.slice(0, 26);
    const slot = findOpenCanvasSlot(240, 170, fig);
    pushHistory(false);
    const res = await apiPost("/api/ops", {
      figId: fig.id, actor: "human", entryPoint: "ui", note: `放入检索参考图 ${label}`,
      ops: [{ op: "add_image", label, path: hit.localPath, x: slot.x, y: slot.y, w: 240, h: 170, fit: "contain", clip_shape: "roundrect", rx: 6, frame_border: false }],
    });
    if (res.ok) {
      const boot = await apiGet(`/api/inspect?fig=${encodeURIComponent(fig.id)}&versionOnly=1&includeScene=1`);
      if (boot.ok && boot.scene) APP.scenes[fig.id] = boot.scene;
      const nid = res.results?.[0]?.id;
      if (nid) APP.selectedIds = [nid];
      // Auto-persist into Project Assets so other figures in this project can reuse it immediately!
      addItemsToProjectAssets([{
        sourcePath: hit.localPath,
        name: label,
        kind: "image",
        source: hit.journal || "顶刊检索",
        reason: (hit.caption || "").slice(0, 60),
      }], { origin: "search", silent: true });
      commitChange();
      showToast("已放到画布并自动收入本项目素材（可 Ctrl+Z 撤销）");
    } else {
      showToast(humanError(res, "放入画布失败"));
    }
  }

  async function doAcademicSearch({ deepAi = false, nextBatch = false } = {}) {
    const q = (searchInp?.value || "").trim();
    if (!q || !resultsHost) { showToast("请输入要检索的原图主题或期刊关键词"); return; }
    if (!nextBatch || q !== _lastQuery) {
      _batch = 0;
      _seenUrls.clear();
    } else {
      _batch += 1;
    }
    _lastQuery = q;
    if (btnRunSearch) { btnRunSearch.disabled = true; btnRunSearch.textContent = "检索中..."; }
    resultsHost.innerHTML = `<div class="sec-sub" style="padding:8px 2px;">${nextBatch ? `正在换第 ${_batch + 1} 批候选图...` : (deepAi ? "正在联网扩搜顶刊公开原图（最多等待 18 秒）..." : "正在检索开放获取顶刊与维基科研原图...")}</div>`;
    let r = { ok: false };
    try {
      r = await _postWithTimeout("/api/ai/search", {
        query: q,
        maxResults: 6,
        download: true,
        useAiExpand: deepAi,
        useWebFallback: deepAi || nextBatch,
        batch: _batch,
        excludeUrls: nextBatch ? Array.from(_seenUrls) : [],
      }, 18000);
    } finally {
      if (btnRunSearch) { btnRunSearch.disabled = false; btnRunSearch.textContent = "搜原图"; }
    }
    const hits = Array.isArray(r.results) ? r.results : [];
    const withImg = hits.filter((x) => x.localPath);
    const displayHits = withImg.length ? withImg : hits;
    if (r.timedOut && !displayHits.length) {
      resultsHost.innerHTML = `
        <div class="ai-sr-empty">
          <div class="sec-sub">${escAttr(r.notice || r.error || "检索超时，请重试或更换关键词。")}</div>
          <div class="row" style="gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn-sm btn-xs ai" id="btnRetryTimeoutSearch">重试检索</button>
            <button type="button" class="btn-sm btn-xs" id="btnRequeryFocus">换关键词</button>
          </div>
        </div>`;
      document.getElementById("btnRetryTimeoutSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi, nextBatch: false }));
      document.getElementById("btnRequeryFocus")?.addEventListener("click", () => { searchInp?.focus(); searchInp?.select(); });
      return;
    }
    for (const h of displayHits) {
      if (h.imageUrl) _seenUrls.add(h.imageUrl);
      if (h.localPath) _seenUrls.add(h.localPath);
      if (h.pmcid) _seenUrls.add(h.pmcid);
    }
    const altQueries = Array.isArray(r.expandedQueries) ? r.expandedQueries.filter((eq) => eq && eq.toLowerCase() !== q.toLowerCase()).slice(0, 3) : [];
    const altChipsHtml = altQueries.length
      ? `<div class="ai-sr-alt-row"><span class="sec-sub">换词试搜：</span>${altQueries.map((aq) => `<button type="button" class="ai-sr-chip" data-alt-q="${escAttr(aq)}">${escAttr(aq.slice(0, 28))}</button>`).join("")}</div>`
      : "";

    if (!r.ok || !displayHits.length) {
      resultsHost.innerHTML = `
        <div class="ai-sr-empty">
          <div class="sec-sub">${nextBatch ? "这一关键词暂无更多新结果，试试“再找一遍”扩搜或换关键词重搜。" : "未命中公开原图，可点“再找一遍”扩搜或换关键词重搜。"}</div>
          <div class="row" style="gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn-sm btn-xs ai" id="btnDeepAiSearch">再找一遍（扩搜）</button>
            <button type="button" class="btn-sm btn-xs" id="btnRequeryFocus">换关键词重搜</button>
          </div>
          ${altChipsHtml}
        </div>`;
      document.getElementById("btnDeepAiSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi: true, nextBatch: true }));
      document.getElementById("btnRequeryFocus")?.addEventListener("click", () => { searchInp?.focus(); searchInp?.select(); });
      resultsHost.querySelectorAll("[data-alt-q]").forEach((b) => {
        b.onclick = () => { if (searchInp) searchInp.value = b.dataset.altQ; doAcademicSearch({ deepAi: false, nextBatch: false }); };
      });
      return;
    }

    const topoBanner = r.topologyLabel
      ? `<div class="ai-sr-topo-bar"><span class="wf-pill is-panel">${escAttr(r.topologyLabel)}</span><span class="wf-pill">${escAttr(r.domainLabel || "")}</span></div>`
      : "";
    resultsHost.innerHTML = `
      <div class="ai-sr-head">
        <span>命中 ${displayHits.length} 张${_batch > 0 ? ` · 第 ${_batch + 1} 批` : ""}</span>
        <div class="row" style="gap:4px;">
          <button type="button" class="btn-sm btn-xs" id="btnNextBatchSearch">换一批</button>
          <button type="button" class="btn-sm btn-xs" id="btnDeepAiSearch">再找一遍</button>
          <button type="button" class="btn-sm btn-xs" id="btnRequeryFocus">换词</button>
        </div>
      </div>
      ${topoBanner}
      ${altChipsHtml}
      <div class="ai-sr-grid">
        ${displayHits.map((item, idx) => {
          const thumbSrc = item.localPath ? refThumbUrl(item.localPath) : "";
          const journalLbl = `${item.journal || item.source || "公开论文"}${item.year ? ` (${item.year})` : ""}`;
          const fitPct = item.topologyFitPct != null ? `${Math.round(item.topologyFitPct)}%` : "";
          const compatTag = item.domainCompatible === false
            ? `<span class="wf-pill is-warn">跨题材 ${fitPct}</span>`
            : (fitPct ? `<span class="wf-pill is-panel">拓扑契合 ${fitPct}</span>` : "");
          return `<div class="ai-sr-card ${item.domainCompatible === false ? "is-cross-domain" : ""}">
            ${thumbSrc ? `<div class="ai-sr-thumb-wrap"><img class="ai-sr-img" src="${escAttr(thumbSrc)}" alt="${escAttr(item.figureLabel || "参考图")}" loading="lazy"/></div>` : ""}
            <div class="ai-sr-body">
              <div class="ai-sr-title" title="${escAttr(journalLbl)}">${escAttr(journalLbl)} · ${escAttr(item.figureLabel || "Fig")}</div>
              <div class="ai-sr-badges">${compatTag}${item.topologyLabel ? `<span class="wf-pill">${escAttr(item.topologyLabel)}</span>` : ""}</div>
              <div class="ai-sr-cap">${escAttr((item.caption || item.title || "").slice(0, 68))}</div>
              <div class="ai-sr-actions">
                ${item.localPath ? `<button type="button" class="btn-sm btn-xs" data-ins-hit="${idx}">放到画布</button>` : ""}
                ${item.localPath ? `<button type="button" class="btn-sm btn-xs" data-proj-hit="${idx}">收入项目</button>` : ""}
                ${item.localPath ? `<button type="button" class="btn-sm btn-xs ai" data-use-ref="${idx}">设为参考</button>` : ""}
              </div>
            </div>
          </div>`;
        }).join("")}
      </div>`;

    document.getElementById("btnNextBatchSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi, nextBatch: true }));
    document.getElementById("btnDeepAiSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi: true, nextBatch: true }));
    document.getElementById("btnRequeryFocus")?.addEventListener("click", () => { searchInp?.focus(); searchInp?.select(); });
    resultsHost.querySelectorAll("[data-alt-q]").forEach((b) => {
      b.onclick = () => { if (searchInp) searchInp.value = b.dataset.altQ; doAcademicSearch({ deepAi: false, nextBatch: false }); };
    });
    const attachHit = async (hit) => {
      if (!hit?.localPath) return;
      const att = await apiPost("/api/ai/attach-ref", { figId: APP.figId, path: hit.localPath });
      if (!att.ok) { showToast(humanError(att, "绑定参考图失败")); return; }
      APP.aiRefImagePath = att.refImagePath || hit.localPath;
      APP.aiRefName = `${hit.pmcid || "OA"} · ${hit.figureLabel || "参考图"}`;
      APP.aiRefPreviewUrl = refThumbUrl(APP.aiRefImagePath);
      renderRefBadge();
      showToast("已设为 AI 构图参考图");
    };
    resultsHost.querySelectorAll("[data-ins-hit]").forEach((btn) => {
      btn.onclick = () => insertRefHitOntoCanvas(displayHits[Number(btn.dataset.insHit)]);
    });
    resultsHost.querySelectorAll("[data-proj-hit]").forEach((btn) => {
      btn.onclick = async () => {
        const h = displayHits[Number(btn.dataset.projHit)];
        if (!h?.localPath) return;
        const saved = await addItemsToProjectAssets([{
          sourcePath: h.localPath,
          name: `${h.journal || "参考"} · ${h.figureLabel || "素材"}`.slice(0, 28),
          kind: "image",
          source: h.journal || "顶刊检索",
          reason: (h.caption || "").slice(0, 60),
        }], { origin: "search" });
        if (saved.length) {
          _onSwitchToSwapTab();
          showToast("已收入本项目素材并同步至右侧“同型互换”顶部");
        }
      };
    });
    resultsHost.querySelectorAll("[data-use-ref]").forEach((btn) => {
      btn.onclick = () => attachHit(displayHits[Number(btn.dataset.useRef)]);
    });
  }

  let _topoPool = [];
  let _topoOffset = 0;
  let _topoQuery = "";
  let _topoMeta = { topo: "", domain: "" };

  function _renderTopoSlice() {
    if (!resultsHost || !_topoPool.length) return;
    const pageSize = 3;
    const slice = Array.from({ length: Math.min(pageSize, _topoPool.length) }, (_, i) => _topoPool[(_topoOffset + i) % _topoPool.length]);
    const pageIdx = Math.floor(_topoOffset / pageSize) + 1;
    const totalPages = Math.max(1, Math.ceil(_topoPool.length / pageSize));
    resultsHost.innerHTML = `
      <div class="ai-sr-head">
        <span>逻辑拓扑 × 题材族匹配（第 ${pageIdx}/${totalPages} 批）</span>
        <div class="row" style="gap:4px;">
          ${_topoMeta.topo ? `<span class="wf-pill is-panel">${escAttr(_topoMeta.topo)}</span>` : ""}
          <button type="button" class="btn-sm btn-xs" id="btnCycleTopoBatch">换一批</button>
        </div>
      </div>
      <div class="proto-topo-list">
        ${slice.map((m, i) => `
          <div class="proto-topo-card">
            <div class="proto-topo-thumb">${m.thumbSvg && m.thumbSvg.includes("<svg") ? m.thumbSvg : `<span class="sec-sub">${escAttr(m.aspect || "版式")}</span>`}</div>
            <div class="proto-topo-body">
              <div class="ai-sr-title">${escAttr(m.name || m.id)}</div>
              <div class="ai-sr-badges">
                <span class="wf-pill is-panel">拓扑契合 ${Math.round(m.topologyFitPct || 0)}%</span>
                <span class="wf-pill">${escAttr(m.topologyLabel || "")}</span>
                <span class="wf-pill">${escAttr(m.domainLabel || "")}</span>
              </div>
              <div class="ai-sr-cap">${escAttr(String(m.narrativeScene || "").slice(0, 72))}</div>
              <button type="button" class="btn-sm btn-xs active" data-pick-proto="${i}">选定此版式 → 先选素材再画</button>
            </div>
          </div>`).join("")}
      </div>`;
    document.getElementById("btnCycleTopoBatch")?.addEventListener("click", () => {
      if (_topoPool.length > pageSize) {
        _topoOffset = (_topoOffset + pageSize) % _topoPool.length;
        _renderTopoSlice();
      } else {
        doMatchTopoLayouts({ cycleNext: true });
      }
    });
    resultsHost.querySelectorAll("[data-pick-proto]").forEach((b) => {
      b.onclick = () => {
        const picked = slice[Number(b.dataset.pickProto)];
        if (!picked) return;
        APP.lockedLayoutName = picked.name || picked.id || "已定版式";
        APP.lockedLayoutMeta = picked;
        const inp = document.getElementById("aiPromptInput");
        if (inp) {
          inp.value = `我已选定版式参考【${picked.name}】（拓扑：${picked.topologyLabel || ""}，题材：${picked.domainLabel || ""}，画幅 ${picked.aspect || ""}）。请先帮我按此版式的各个槽位检索或推荐统一画风的零件清单，再分步构建。`;
          inp.focus();
        }
        searchPanel?.classList.add("is-hidden");
        setActiveAiStage("retrieve");
        window.dispatchEvent(new CustomEvent("sfs:layout-locked", { detail: { layout: picked } }));
        showToast(`已锁定框架“${picked.name}”，已切换至 2·选素材`);
      };
    });
  }

  async function doMatchTopoLayouts({ cycleNext = false } = {}) {
    const q = (searchInp?.value || document.getElementById("aiPromptInput")?.value || "").trim();
    if (!q || !resultsHost) { showToast("请先输入课题主题或机制描述"); searchInp?.focus(); return; }
    if (cycleNext && q === _topoQuery && _topoPool.length > 3) {
      _topoOffset = (_topoOffset + 3) % _topoPool.length;
      _renderTopoSlice();
      return;
    }
    const topoBtn = document.getElementById("btnMatchTopoLayouts");
    if (topoBtn) { topoBtn.disabled = true; topoBtn.textContent = "匹配中..."; }
    resultsHost.innerHTML = `<div class="sec-sub" style="padding:8px 2px;">正在按“逻辑拓扑 × 题材族”匹配高契合版式...</div>`;
    let r = { ok: false };
    try {
      r = await _postWithTimeout("/api/ai/prototypes", { intent: q, profile: "auto", topK: 9 }, 18000);
    } finally {
      if (topoBtn) { topoBtn.disabled = false; topoBtn.textContent = "拓扑版式"; }
    }
    if (r.timedOut) {
      resultsHost.innerHTML = `<div class="ai-sr-empty"><div class="sec-sub">${escAttr(r.error)}</div><button type="button" class="btn-sm btn-xs ai" id="btnRetryTopo">重试匹配</button></div>`;
      document.getElementById("btnRetryTopo")?.addEventListener("click", () => doMatchTopoLayouts({ cycleNext: false }));
      return;
    }
    const matches = Array.isArray(r.matches) ? r.matches : [];
    if (!r.ok || !matches.length) {
      resultsHost.innerHTML = `<div class="sec-sub" style="padding:8px 2px;">暂未匹配到合适版式，可点“搜原图”联网检索真实期刊参考。</div>`;
      return;
    }
    _topoQuery = q;
    _topoPool = matches;
    _topoOffset = cycleNext && matches.length > 1 ? 1 : 0;
    _topoMeta = { topo: r.queryTopologyLabel || "", domain: r.queryDomainLabel || "" };
    _renderTopoSlice();
  }

  _runSearchFn = doAcademicSearch;
  _runTopoFn = doMatchTopoLayouts;
  document.getElementById("btnMatchTopoLayouts")?.addEventListener("click", () => doMatchTopoLayouts({ cycleNext: false }));
  btnRunSearch?.addEventListener("click", () => doAcademicSearch({ deepAi: false, nextBatch: false }));
  searchInp?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doAcademicSearch({ deepAi: false, nextBatch: false }); } });
}
