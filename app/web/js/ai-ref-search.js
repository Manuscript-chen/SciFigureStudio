/* In-App AI Reference Image Attachment & Fast Visual Academic Reference Search Controller */

import { APP, apiPost, escAttr, humanError, showToast } from "/js/state.js";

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
}

export function clearAttachedRef() {
  APP.aiRefImagePath = "";
  APP.aiRefName = "";
  APP.aiRefPreviewUrl = "";
  renderRefBadge();
}

let _runSearchFn = null;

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
    showToast("已移除参考图");
  };
  btnClear?.addEventListener("click", doClearRef);
  btnClearPrev?.addEventListener("click", doClearRef);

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

  async function doAcademicSearch({ deepAi = false } = {}) {
    const q = (searchInp?.value || "").trim();
    if (!q || !resultsHost) { showToast("请输入要检索的原图主题或期刊关键词"); return; }
    if (btnRunSearch) { btnRunSearch.disabled = true; btnRunSearch.textContent = "检索中..."; }
    resultsHost.innerHTML = `<div class="sec-sub" style="padding:8px 2px;">${deepAi ? "正在联网扩搜顶刊公开原图（约 15 秒）..." : "正在检索开放获取顶刊与维基科研原图..."}</div>`;
    const r = await apiPost("/api/ai/search", {
      query: q,
      maxResults: 6,
      download: true,
      useAiExpand: deepAi,
      useWebFallback: deepAi,
    });
    if (btnRunSearch) { btnRunSearch.disabled = false; btnRunSearch.textContent = "搜原图"; }
    const hits = Array.isArray(r.results) ? r.results : [];
    const withImg = hits.filter((x) => x.localPath);
    const displayHits = withImg.length ? withImg : hits;
    if (!r.ok || !displayHits.length) {
      resultsHost.innerHTML = `
        <div class="sec-sub" style="padding:8px 2px;display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <span>未命中公开原图，可换英文关键词或开启 AI 扩搜。</span>
          ${!deepAi ? `<button type="button" class="btn-sm btn-xs ai" id="btnDeepAiSearch">AI 深度扩搜</button>` : ""}
        </div>`;
      document.getElementById("btnDeepAiSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi: true }));
      return;
    }

    resultsHost.innerHTML = `
      <div class="ai-sr-head">
        <span>命中 ${displayHits.length} 张公开参考图</span>
        ${!deepAi ? `<button type="button" class="btn-sm btn-xs" id="btnDeepAiSearch">AI 扩搜更多</button>` : ""}
      </div>
      <div class="ai-sr-grid">
        ${displayHits.map((item, idx) => {
          const thumbSrc = item.localPath ? refThumbUrl(item.localPath) : "";
          const journalLbl = `${item.journal || item.source || "公开论文"}${item.year ? ` (${item.year})` : ""}`;
          return `<div class="ai-sr-card">
            ${thumbSrc ? `<div class="ai-sr-thumb-wrap"><img class="ai-sr-img" src="${escAttr(thumbSrc)}" alt="${escAttr(item.figureLabel || "参考图")}" loading="lazy"/></div>` : ""}
            <div class="ai-sr-body">
              <div class="ai-sr-title" title="${escAttr(journalLbl)}">${escAttr(journalLbl)} · ${escAttr(item.figureLabel || "Fig")}</div>
              <div class="ai-sr-cap">${escAttr((item.caption || item.title || "").slice(0, 74))}</div>
              <div class="ai-sr-actions">
                ${item.localPath ? `<button type="button" class="btn-sm btn-xs" data-use-ref="${idx}">设为参考</button>` : ""}
                ${item.localPath ? `<button type="button" class="btn-sm btn-xs ai" data-follow-ref="${idx}">照这张改</button>` : ""}
              </div>
            </div>
          </div>`;
        }).join("")}
      </div>`;

    document.getElementById("btnDeepAiSearch")?.addEventListener("click", () => doAcademicSearch({ deepAi: true }));
    const attachHit = async (hit, fillPrompt) => {
      if (!hit?.localPath) return;
      const att = await apiPost("/api/ai/attach-ref", { figId: APP.figId, path: hit.localPath });
      if (!att.ok) { showToast(humanError(att, "绑定参考图失败")); return; }
      APP.aiRefImagePath = att.refImagePath || hit.localPath;
      APP.aiRefName = `${hit.pmcid || "OA"} · ${hit.figureLabel || "参考图"}`;
      APP.aiRefPreviewUrl = refThumbUrl(APP.aiRefImagePath);
      renderRefBadge();
      if (fillPrompt) {
        const inp = document.getElementById("aiPromptInput");
        if (inp) {
          inp.value = `请参考这张 ${hit.journal || "顶刊"} 原图的视觉布局、层次配色与构图比例，优化当前画布（所有文字和图形保持可拆改）。`;
          inp.focus();
        }
        searchPanel?.classList.add("is-hidden");
      }
      showToast("已将公开原图设为 AI 参考图");
    };
    resultsHost.querySelectorAll("[data-use-ref]").forEach((btn) => {
      btn.onclick = () => attachHit(displayHits[Number(btn.dataset.useRef)], false);
    });
    resultsHost.querySelectorAll("[data-follow-ref]").forEach((btn) => {
      btn.onclick = () => attachHit(displayHits[Number(btn.dataset.followRef)], true);
    });
  }

  _runSearchFn = doAcademicSearch;
  btnRunSearch?.addEventListener("click", () => doAcademicSearch({ deepAi: false }));
  searchInp?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doAcademicSearch({ deepAi: false }); } });
}
