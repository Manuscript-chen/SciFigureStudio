/* In-App AI Reference Image Attachment & Built-In Academic Reference Search Controller */

import { APP, apiPost, escAttr, humanError, showToast } from "/js/state.js";

function renderRefBadge() {
  const pill = document.getElementById("aiRefPill");
  const clearBtn = document.getElementById("btnClearAiRef");
  if (!pill) return;
  const name = APP.aiRefName || "";
  if (name) {
    pill.textContent = `参考图：${name.slice(0, 18)}`;
    pill.classList.remove("is-hidden");
    clearBtn?.classList.remove("is-hidden");
  } else {
    pill.textContent = "";
    pill.classList.add("is-hidden");
    clearBtn?.classList.add("is-hidden");
  }
}

export function clearAttachedRef() {
  APP.aiRefImagePath = "";
  APP.aiRefName = "";
  renderRefBadge();
}

export function initAiRefSearch() {
  const btnAttach = document.getElementById("btnAttachAiRef");
  const inpFile = document.getElementById("aiRefFileInp");
  const btnClear = document.getElementById("btnClearAiRef");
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
      const r = await apiPost("/api/ai/attach-ref", {
        figId: APP.figId,
        fileName: file.name,
        base64Data: String(reader.result || ""),
      });
      if (r.ok) {
        APP.aiRefImagePath = r.refImagePath || "";
        APP.aiRefName = r.name || file.name;
        renderRefBadge();
        showToast(`已关联参考图：${APP.aiRefName}`);
      } else {
        showToast(humanError(r, "参考图导入失败"));
      }
      inpFile.value = "";
    };
    reader.readAsDataURL(file);
  });

  btnClear?.addEventListener("click", async () => {
    await apiPost("/api/ai/attach-ref", { figId: APP.figId, clear: true });
    clearAttachedRef();
    showToast("已移除参考图");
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

  async function doAcademicSearch() {
    const q = (searchInp?.value || "").trim();
    if (!q || !resultsHost) { showToast("请输入要检索的原图主题或期刊关键词"); return; }
    if (btnRunSearch) { btnRunSearch.disabled = true; btnRunSearch.textContent = "检索中..."; }
    resultsHost.innerHTML = `<div class="sec-sub" style="padding:6px 2px;">正在调用内置 AI 检索开放获取顶刊原图...</div>`;
    const r = await apiPost("/api/ai/search", { query: q, maxResults: 5, download: true, useAiExpand: true });
    if (btnRunSearch) { btnRunSearch.disabled = false; btnRunSearch.textContent = "搜原图"; }
    if (!r.ok || !Array.isArray(r.results) || !r.results.length) {
      resultsHost.innerHTML = `<div class="sec-sub" style="padding:6px 2px;">未命中公开原图，请尝试换关键词。</div>`;
      return;
    }
    resultsHost.innerHTML = r.results.map((item, idx) => `
      <div class="ai-sr-card">
        <div class="ai-sr-title">${escAttr((item.journal || item.source || "") + (item.year ? ` (${item.year})` : ""))} · ${escAttr(item.figureLabel || "Fig")}</div>
        <div class="ai-sr-cap">${escAttr((item.caption || item.title || "").slice(0, 90))}</div>
        <div class="ai-sr-meta">
          <span>${escAttr(item.pmcid || item.doi || item.license || "")}</span>
          ${item.localPath ? `<button type="button" class="btn-sm btn-xs" data-use-ref="${idx}">设为参考图</button>` : ""}
        </div>
      </div>`).join("");
    resultsHost.querySelectorAll("[data-use-ref]").forEach((btn) => {
      btn.onclick = async () => {
        const hit = r.results[Number(btn.dataset.useRef)];
        if (!hit?.localPath) return;
        const att = await apiPost("/api/ai/attach-ref", { figId: APP.figId, path: hit.localPath });
        if (att.ok) {
          APP.aiRefImagePath = att.refImagePath || hit.localPath;
          APP.aiRefName = `${hit.pmcid || "OA"}_${hit.figureLabel || "fig"}`;
          renderRefBadge();
          showToast(`已将检索原图设为参考图`);
        }
      };
    });
  }

  btnRunSearch?.addEventListener("click", doAcademicSearch);
  searchInp?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doAcademicSearch(); } });
}
