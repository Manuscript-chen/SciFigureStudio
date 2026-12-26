/* 4-Step Human-AI Co-Creation Workflow UI: Stage Selector, Interactive Plan Cards & Direct Import Asset Shortlist */

import { addItemsToProjectAssets, autoArrangeProjectAssets, getProjectAssetsCache } from "/js/asset-pool-store.js";
import { BIOICON_CATALOG, ICON_CATALOG, SPECIMEN_CATALOG } from "/js/icon-library.js";
import { APP, escAttr, showToast } from "/js/state.js";

const STAGE_META = {
  auto: { label: "智能", placeholder: "描述你想如何修改这张图（可直接提问或框选局部区域）..." },
  plan: { label: "1·规划", placeholder: "输入论文逻辑、数据与表达目标，AI 先输出 1–3 套候选框架方案..." },
  retrieve: { label: "2·选素材", placeholder: "说明需要的生物/仪器/实景/底图素材，AI 返回可勾选一键导入的清单..." },
  draw: { label: "3·绘制", placeholder: "按选定框架与已导入素材执行原生矢量分层绘制..." },
  review: { label: "4·自检", placeholder: "独立审稿视角核查构图、字号可读性与信息层级（不带历史偏见）..." },
};

const LIB_LABELS = {
  bioicons: "Bioicons",
  sci_vector: "科研矢量",
  specimen: "标本库",
  photo: "实景照片",
  map_tile: "地理底图",
};

const FALLBACK_SVG_URI = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3Crect x='2' y='2' width='36' height='36' rx='6' fill='%23eef2f7' stroke='%23cbd5e1'/%3E%3Cpath d='M12 24l6-6 4 4 6-7' fill='none' stroke='%23475569' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='15' cy='14' r='2.5' fill='%23264873'/%3E%3C/svg%3E";

let _activeStage = "auto";
let _stageInited = false;
const _planSelectionByMsg = new Map();
const _shortlistStateByMsg = new Map();

export function getActiveAiStage() {
  return _activeStage;
}

export function setActiveAiStage(stage) {
  const prev = _activeStage;
  const next = STAGE_META[stage] ? stage : "auto";
  _activeStage = next;
  const seg = document.getElementById("aiStageSeg");
  seg?.querySelectorAll("[data-ai-stage]").forEach((btn) => {
    const on = btn.dataset.aiStage === next;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", String(on));
  });
  const inp = document.getElementById("aiPromptInput");
  if (inp && STAGE_META[next]) inp.placeholder = STAGE_META[next].placeholder;
  window.dispatchEvent(new CustomEvent("sfs:ai-stage-changed", { detail: { stage: next, prev } }));
}

export function initAiStageSelector() {
  if (_stageInited) return;
  const seg = document.getElementById("aiStageSeg");
  if (!seg) return;
  _stageInited = true;
  seg.querySelectorAll("[data-ai-stage]").forEach((btn) => {
    btn.addEventListener("click", () => setActiveAiStage(btn.dataset.aiStage || "auto"));
  });
  setActiveAiStage(_activeStage);
}

function extractJsonBlocks(text) {
  const blocks = [];
  const src = String(text || "");
  const fenceRe = /```(?:json)?\s*([\s\S]*?)```/gi;
  let m;
  while ((m = fenceRe.exec(src)) !== null) {
    blocks.push(m[1].trim());
  }
  const arrMatch = src.match(/\[\s*\{[\s\S]*?"asset_id"[\s\S]*?\}\s*\]/);
  if (arrMatch) blocks.push(arrMatch[0].trim());
  const objMatch = src.match(/\{\s*"(?:schemes|options|frameworks|plans)"[\s\S]*?\}/);
  if (objMatch) blocks.push(objMatch[0].trim());
  return blocks;
}

export function parseRetrieveShortlist(text) {
  const blocks = extractJsonBlocks(text);
  for (const raw of blocks) {
    try {
      const parsed = JSON.parse(raw);
      const arr = Array.isArray(parsed)
        ? parsed
        : (Array.isArray(parsed?.items) ? parsed.items : (Array.isArray(parsed?.shortlist) ? parsed.shortlist : null));
      if (!arr || !arr.length) continue;
      const clean = arr
        .filter((x) => x && typeof x === "object" && (x.asset_id || x.assetId || x.id))
        .slice(0, 32)
        .map((x, i) => ({
          asset_id: String(x.asset_id || x.assetId || x.id || "").trim(),
          source_lib: String(x.source_lib || x.sourceLib || x.kind || "specimen").trim().toLowerCase(),
          target_panel: String(x.target_panel || x.targetPanel || "").trim(),
          recommended_size: Array.isArray(x.recommended_size || x.recommendedSize)
            ? (x.recommended_size || x.recommendedSize).slice(0, 2).map((n) => Number(n) || 100)
            : [110, 96],
          color_semantic: String(x.color_semantic || x.colorSemantic || "primary").trim().toLowerCase(),
          local_path: String(x.local_path || x.localPath || "").trim(),
          style_consistency: String(x.style_consistency || x.styleConsistency || "").trim(),
          reason: String(x.reason || x.desc || "").trim(),
          _idx: i,
        }));
      if (clean.length) return clean;
    } catch (err) {
      void err;
    }
  }
  return [];
}

export function parsePlanOptions(text) {
  const src = String(text || "").trim();
  if (!src) return [];
  // 1. Structured JSON plan candidates
  for (const raw of extractJsonBlocks(src)) {
    try {
      const parsed = JSON.parse(raw);
      const arr = Array.isArray(parsed?.schemes) ? parsed.schemes
        : (Array.isArray(parsed?.options) ? parsed.options
          : (Array.isArray(parsed?.frameworks) ? parsed.frameworks
            : (Array.isArray(parsed?.plans) ? parsed.plans : null)));
      if (arr && arr.length) {
        return arr.slice(0, 3).map((x, i) => ({
          key: String(x.key || x.id || String.fromCharCode(65 + i)).toUpperCase().slice(0, 4),
          title: String(x.title || x.name || `候选方案 ${String.fromCharCode(65 + i)}`).trim(),
          layout: String(x.layout || x.grid || x.structure || "").trim(),
          summary: String(x.summary || x.description || x.rationale || "").trim(),
          raw: `${x.title || x.name || ""}${x.layout ? `（${x.layout}）` : ""}：${x.summary || x.description || ""}`,
        }));
      }
    } catch (err) {
      void err;
    }
  }

  // 2. Markdown / numbered Chinese or English plan sections (方案 A / 方案 B / 方案 C / Option 1..3)
  const headingRe = /(?:^|\n)\s*(?:#{1,4}\s*|\*{2})?(?:方案|框架|候选方案|Option|Plan|Scheme)\s*([A-C1-3])(?:\s*[:：\-—·）)】\]]|\s+)(.+)/gi;
  const hits = [];
  let match;
  while ((match = headingRe.exec(src)) !== null) {
    hits.push({ idx: match.index, end: match.index + match[0].length, key: match[1], rawTitle: match[2] });
  }
  if (!hits.length) return [];
  const options = [];
  const seenKeys = new Set();
  for (let i = 0; i < hits.length && options.length < 3; i++) {
    const h = hits[i];
    const keyNorm = ({ "1": "A", "2": "B", "3": "C" }[h.key.toUpperCase()] || h.key.toUpperCase());
    if (seenKeys.has(keyNorm)) continue;
    seenKeys.add(keyNorm);
    const nextStart = i + 1 < hits.length ? hits[i + 1].idx : src.length;
    const body = src.slice(h.end, nextStart).trim();
    const title = h.rawTitle.replace(/\*{1,2}/g, "").replace(/[：:]\s*$/, "").trim().slice(0, 48);
    const lines = body.split("\n").map((l) => l.replace(/^[\-\*•\d.]+\s*/, "").replace(/\*{1,2}/g, "").trim()).filter(Boolean);
    const layoutLine = lines.find((l) => /布局|面板|栏|网格|panel|layout|grid|canvas|尺寸|\d+x\d+|\d+×\d+/i.test(l)) || "";
    const summaryLines = lines.filter((l) => l !== layoutLine).slice(0, 3);
    options.push({
      key: keyNorm,
      title: title || `候选框架 ${keyNorm}`,
      layout: layoutLine.slice(0, 56),
      summary: (summaryLines.join(" · ") || body.replace(/\s+/g, " ")).slice(0, 180),
      raw: `方案 ${keyNorm}（${title}）${layoutLine ? `：${layoutLine}` : ""}。${summaryLines.join("；")}`.slice(0, 420),
    });
  }
  return options;
}

function resolveShortlistDisplayName(item) {
  const aid = String(item.asset_id || "").trim();
  const paHit = getProjectAssetsCache().find((x) => x.id === aid || x.assetId === aid);
  if (paHit?.name) return paHit.name;
  const catHit = SPECIMEN_CATALOG.find((x) => x.id === aid)
    || BIOICON_CATALOG.find((x) => x.id === aid)
    || ICON_CATALOG.find((x) => x.id === aid);
  if (catHit?.n) return catHit.n;
  return aid.includes("/") ? aid.split("/").pop() : (aid || "候选素材");
}

function resolveShortlistThumbUrl(item) {
  const aid = String(item.asset_id || "").trim();
  if (aid.startsWith("pa_")) {
    return `/api/assets/project/file?id=${encodeURIComponent(aid)}`;
  }
  if (aid.startsWith("biofull:") || String(item.local_path || "").startsWith("biofull:")) {
    const bid = aid.startsWith("biofull:") ? aid : item.local_path;
    return `/api/bioicons/preview?id=${encodeURIComponent(bid)}`;
  }
  if (item.local_path) {
    return `/api/assets/preview?path=${encodeURIComponent(item.local_path)}`;
  }
  if (item.source_lib === "specimen" || /^(?:sp_|bio_|lu_)/i.test(aid)) {
    return `/api/assets/preview?specimenId=${encodeURIComponent(aid)}`;
  }
  return FALLBACK_SVG_URI;
}

export function formatWorkflowDisplayText(msg) {
  const txt = String(msg?.text || "");
  if (!msg || msg.role !== "ai" || msg.isErr) return txt;
  const stage = String(msg.stage || "").toLowerCase();
  if ((stage === "retrieve" || txt.includes('"asset_id"')) && parseRetrieveShortlist(txt).length) {
    const stripped = txt
      .replace(/```(?:json)?\s*[\s\S]*?```/gi, "")
      .replace(/\[\s*\{[\s\S]*?"asset_id"[\s\S]*?\}\s*\]/, "")
      .trim();
    return stripped || "已整理以下候选素材清单，请勾选后一键导入目标面板：";
  }
  return txt;
}

export function renderWorkflowCardHtml(msg) {
  if (!msg || msg.role !== "ai" || msg.isErr) return "";
  const msgId = String(msg.id || "");
  const stage = String(msg.stage || "").toLowerCase();

  // Retrieve shortlist card (Direct Import JSON)
  const shortlist = (stage === "retrieve" || String(msg.text || "").includes('"asset_id"'))
    ? parseRetrieveShortlist(msg.text)
    : [];
  if (shortlist.length) {
    let selSet = _shortlistStateByMsg.get(msgId);
    if (!selSet) {
      selSet = new Set(shortlist.map((_, i) => i));
      _shortlistStateByMsg.set(msgId, selSet);
    }
    const rowsHtml = shortlist.map((it, idx) => {
      const checked = selSet.has(idx);
      const libLbl = LIB_LABELS[it.source_lib] || it.source_lib || "素材";
      const sz = `${Math.round(it.recommended_size[0] || 100)}×${Math.round(it.recommended_size[1] || 96)}`;
      const shortName = resolveShortlistDisplayName(it);
      const thumb = resolveShortlistThumbUrl(it);
      return `<div class="wf-sl-row ${checked ? "is-checked" : ""}" data-wf-sl-row="${idx}">
        <button type="button" class="wf-chk" role="checkbox" aria-checked="${checked}" aria-label="选择素材 ${escAttr(shortName)}" data-wf-chk="${idx}"></button>
        <div class="wf-sl-thumb"><img src="${escAttr(thumb)}" alt="${escAttr(shortName)}" loading="lazy" data-wf-fallback="1" /></div>
        <div class="wf-sl-meta">
          <div class="wf-sl-top">
            <strong class="wf-sl-name">${escAttr(shortName)}</strong>
            <span class="wf-pill">${escAttr(libLbl)}</span>
            ${it.target_panel ? `<span class="wf-pill is-panel">面板 ${escAttr(it.target_panel)}</span>` : ""}
            <span class="wf-pill">${escAttr(sz)}</span>
          </div>
          ${it.reason ? `<div class="wf-sl-reason">${escAttr(it.reason)}</div>` : ""}
        </div>
      </div>`;
    }).join("");
    return `<div class="wf-card-wrap" data-wf-type="retrieve" data-wf-msg="${escAttr(msgId)}">
      <div class="wf-hd">
        <span class="wf-hd-title">候选素材清单（已选 <strong data-wf-sel-cnt>${selSet.size}</strong> / ${shortlist.length}）</span>
        <div class="wf-hd-acts">
          <button type="button" class="btn-sm btn-xs" data-wf-sel-all>全选</button>
          <button type="button" class="btn-sm btn-xs" data-wf-sel-inv>反选</button>
          <button type="button" class="btn-sm btn-xs" data-wf-next-batch>换一批</button>
          <button type="button" class="btn-sm btn-xs" data-wf-retry-search>再找一遍</button>
        </div>
      </div>
      <div class="wf-shortlist">${rowsHtml}</div>
      <div class="wf-requery-row">
        <input type="text" class="in-text wf-requery-inp" data-wf-requery-inp placeholder="不满意？换关键词重搜（如：换更扁平的细胞器矢量）..." aria-label="换关键词重新检索素材" />
        <button type="button" class="btn-sm btn-xs" data-wf-requery-go>换词重搜</button>
      </div>
      <div class="wf-acts">
        <button type="button" class="tb-btn ai-submit wf-primary-btn" data-wf-import>同意并一键摆好</button>
        <button type="button" class="btn-sm btn-xs" data-wf-to-proj>收入项目</button>
        <button type="button" class="btn-sm btn-xs" data-wf-relayout>全图重排</button>
        <button type="button" class="btn-sm btn-xs" data-wf-go-draw>去 3·绘制</button>
      </div>
    </div>`;
  }

  // Plan candidate framework cards (1-3 options)
  const plans = (stage === "plan" || /(?:^|\n)\s*(?:#{1,4}\s*|\*{2})?(?:方案|框架|Option|Plan)\s*[A1]/i.test(String(msg.text || "")))
    ? parsePlanOptions(msg.text)
    : [];
  if (plans.length) {
    const picked = _planSelectionByMsg.get(msgId) ?? 0;
    const cardsHtml = plans.map((pl, idx) => {
      const active = idx === picked;
      return `<button type="button" class="wf-plan-card ${active ? "is-selected" : ""}" data-wf-plan-idx="${idx}" aria-pressed="${active}">
        <div class="wf-plan-top">
          <span class="wf-plan-key">方案 ${escAttr(pl.key)}</span>
          <strong class="wf-plan-title">${escAttr(pl.title)}</strong>
        </div>
        ${pl.layout ? `<div class="wf-plan-layout">${escAttr(pl.layout)}</div>` : ""}
        <div class="wf-plan-sum">${escAttr(pl.summary)}</div>
      </button>`;
    }).join("");
    return `<div class="wf-card-wrap" data-wf-type="plan" data-wf-msg="${escAttr(msgId)}">
      <div class="wf-hd">
        <span class="wf-hd-title">点选候选框架方案（共 ${plans.length} 套）</span>
      </div>
      <div class="wf-plan-grid">${cardsHtml}</div>
      <div class="wf-acts">
        <button type="button" class="tb-btn ai-submit wf-primary-btn" data-wf-plan-next="retrieve">选定框架 → 检索素材</button>
        <button type="button" class="btn-sm btn-xs" data-wf-plan-next="draw">直接按此框架绘制</button>
      </div>
    </div>`;
  }
  return "";
}

export function bindWorkflowCards(host, msgs, callbacks) {
  if (!host) return;
  const byId = new Map((msgs || []).map((m) => [String(m.id || ""), m]));

  host.querySelectorAll("img[data-wf-fallback]").forEach((img) => {
    img.onerror = () => {
      if (img.src !== FALLBACK_SVG_URI) img.src = FALLBACK_SVG_URI;
    };
  });

  // Bind interactive plan cards
  host.querySelectorAll('.wf-card-wrap[data-wf-type="plan"]').forEach((wrap) => {
    const msgId = wrap.dataset.wfMsg || "";
    const msg = byId.get(msgId);
    const plans = parsePlanOptions(msg?.text || "");
    if (!plans.length) return;
    wrap.querySelectorAll("[data-wf-plan-idx]").forEach((card) => {
      card.onclick = () => {
        const idx = Number(card.dataset.wfPlanIdx || 0);
        _planSelectionByMsg.set(msgId, idx);
        wrap.querySelectorAll("[data-wf-plan-idx]").forEach((c) => {
          const on = Number(c.dataset.wfPlanIdx || 0) === idx;
          c.classList.toggle("is-selected", on);
          c.setAttribute("aria-pressed", String(on));
        });
      };
    });
    wrap.querySelectorAll("[data-wf-plan-next]").forEach((btn) => {
      btn.onclick = () => {
        const nextStage = btn.dataset.wfPlanNext || "retrieve";
        const idx = _planSelectionByMsg.get(msgId) ?? 0;
        const chosen = plans[idx] || plans[0];
        APP.lockedLayoutName = chosen.title || `方案 ${chosen.key}`;
        setActiveAiStage(nextStage);
        const prompt = nextStage === "retrieve"
          ? `我已选定【方案 ${chosen.key}：${chosen.title}】（${chosen.raw}）。请按此方案逐面板检索所需素材，并输出 Direct Import JSON 候选清单。`
          : `我已选定【方案 ${chosen.key}：${chosen.title}】（${chosen.raw}）。请严格按该方案在画布上执行原生分层绘制并完成自检。`;
        callbacks?.onTriggerStage?.(nextStage, prompt);
      };
    });
  });

  // Bind retrieve Direct Import thumbnail checkbox shortlist
  host.querySelectorAll('.wf-card-wrap[data-wf-type="retrieve"]').forEach((wrap) => {
    const msgId = wrap.dataset.wfMsg || "";
    const msg = byId.get(msgId);
    const shortlist = parseRetrieveShortlist(msg?.text || "");
    if (!shortlist.length) return;
    let selSet = _shortlistStateByMsg.get(msgId);
    if (!selSet) {
      selSet = new Set(shortlist.map((_, i) => i));
      _shortlistStateByMsg.set(msgId, selSet);
    }
    const syncRows = () => {
      const cntEl = wrap.querySelector("[data-wf-sel-cnt]");
      if (cntEl) cntEl.textContent = String(selSet.size);
      wrap.querySelectorAll("[data-wf-sl-row]").forEach((row) => {
        const i = Number(row.dataset.wfSlRow || 0);
        const on = selSet.has(i);
        row.classList.toggle("is-checked", on);
        row.querySelector("[data-wf-chk]")?.setAttribute("aria-checked", String(on));
      });
    };
    wrap.querySelectorAll("[data-wf-chk]").forEach((chk) => {
      chk.onclick = () => {
        const i = Number(chk.dataset.wfChk || 0);
        if (selSet.has(i)) selSet.delete(i);
        else selSet.add(i);
        syncRows();
      };
    });
    wrap.querySelector("[data-wf-sel-all]")?.addEventListener("click", () => {
      shortlist.forEach((_, i) => selSet.add(i));
      syncRows();
    });
    wrap.querySelector("[data-wf-sel-inv]")?.addEventListener("click", () => {
      shortlist.forEach((_, i) => {
        if (selSet.has(i)) selSet.delete(i);
        else selSet.add(i);
      });
      syncRows();
    });
    wrap.querySelector("[data-wf-next-batch]")?.addEventListener("click", () => {
      const rejected = shortlist.filter((_, i) => !selSet.has(i));
      const excludeList = (rejected.length ? rejected : shortlist).map((x) => x.asset_id).filter(Boolean);
      const keepList = rejected.length ? shortlist.filter((_, i) => selSet.has(i)).map((x) => x.asset_id) : [];
      setActiveAiStage("retrieve");
      const prompt = keepList.length
        ? `保留我勾选的素材（${keepList.join("、")}），但对未勾选的素材（${excludeList.join("、")}）不满意。请换一批风格更匹配的新候选，排除上述已看过的 ID，重新输出完整 Direct Import JSON 清单。`
        : `这批候选素材（${excludeList.join("、")}）不太满意，请排除它们并换一批不同视觉风格/来源的新候选，输出 Direct Import JSON 清单。`;
      callbacks?.onTriggerStage?.("retrieve", prompt);
    });
    wrap.querySelector("[data-wf-retry-search]")?.addEventListener("click", () => {
      const seenIds = shortlist.map((x) => x.asset_id).filter(Boolean);
      setActiveAiStage("retrieve");
      callbacks?.onTriggerStage?.(
        "retrieve",
        `请再找一遍候选素材：拓展更多检索词与开源库（Bioicons 2829、内置标本与开源实景图），不要重复上一批（${seenIds.join("、")}），输出全新 Direct Import JSON 清单。`,
      );
    });
    const runRequery = () => {
      const qInp = wrap.querySelector("[data-wf-requery-inp]");
      const kw = (qInp?.value || "").trim();
      if (!kw) { showToast("请先输入新的检索关键词或风格要求"); qInp?.focus(); return; }
      const seenIds = shortlist.map((x) => x.asset_id).filter(Boolean);
      setActiveAiStage("retrieve");
      callbacks?.onTriggerStage?.(
        "retrieve",
        `请按新关键词与要求重新检索素材：“${kw}”（排除上一批不满意项：${seenIds.join("、")}），输出新的 Direct Import JSON 清单。`,
      );
    };
    wrap.querySelector("[data-wf-requery-go]")?.addEventListener("click", runRequery);
    wrap.querySelector("[data-wf-requery-inp]")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); runRequery(); }
    });
    wrap.querySelector("[data-wf-to-proj]")?.addEventListener("click", async () => {
      const chosen = shortlist.filter((_, i) => selSet.has(i));
      if (!chosen.length) { showToast("请至少勾选 1 项素材"); return; }
      const saved = await addItemsToProjectAssets(chosen.map((it) => ({ ...it, name: resolveShortlistDisplayName(it) })), { origin: "ai" });
      if (saved.length) {
        callbacks?.onSwitchToSwapTab?.();
        showToast(`已将 ${saved.length} 项收入本项目素材（所有画布与右侧“同型互换”顶部立即可用）`);
      }
    });
    const runBatchPlace = async (btn, relayoutAll) => {
      const chosen = shortlist.filter((_, i) => selSet.has(i));
      if (!chosen.length) { showToast("请至少勾选 1 项素材"); return; }
      btn.disabled = true;
      const oldTxt = btn.textContent;
      btn.textContent = relayoutAll ? "全图重排中..." : "摆位中...";
      try {
        const enriched = chosen.map((it) => ({ ...it, name: resolveShortlistDisplayName(it) }));
        await addItemsToProjectAssets(enriched, { origin: "ai", silent: true });
        await autoArrangeProjectAssets(enriched, {
          relayoutAll,
          addFlowArrows: !relayoutAll,
          onSceneUpdate: (fid, sc) => callbacks?.applyLiveRemoteScene?.(fid, sc),
        });
      } finally {
        btn.disabled = false;
        btn.textContent = oldTxt;
      }
    };
    wrap.querySelector("[data-wf-import]")?.addEventListener("click", (ev) => runBatchPlace(ev.currentTarget, false));
    wrap.querySelector("[data-wf-relayout]")?.addEventListener("click", (ev) => runBatchPlace(ev.currentTarget, true));
    wrap.querySelector("[data-wf-go-draw]")?.addEventListener("click", async () => {
      const chosen = shortlist.filter((_, i) => selSet.has(i));
      if (chosen.length) {
        const enriched = chosen.map((it) => ({ ...it, name: resolveShortlistDisplayName(it) }));
        await addItemsToProjectAssets(enriched, { origin: "ai", silent: true });
        await autoArrangeProjectAssets(enriched, {
          relayoutAll: false,
          addFlowArrows: false,
          onSceneUpdate: (fid, sc) => callbacks?.applyLiveRemoteScene?.(fid, sc),
        });
      }
      setActiveAiStage("draw");
      callbacks?.onTriggerStage?.("draw", "已将同意的项目素材放入画布空白区，请帮我精调排版、补充学术标题、标注文字与指向连线，并完成版面自检。");
    });
  });
}
