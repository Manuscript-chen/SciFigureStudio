/* Unified Tier-Free AI Model Family Selector & Effort Sync (Composer Popover + Settings Modal share one identical list) */

import { APP, apiGet, apiPost, escAttr, humanError, isLatestSeq, nextSeq, showToast } from "/js/state.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

const DEFAULT_MODELS = [{ id: "", label: "跟随默认" }];
const DEFAULT_EFFORTS = [
  { value: "", label: "自动（随模型默认）" },
  { value: "low", label: "低 · 快速响应" },
  { value: "medium", label: "中 · 均衡推理" },
  { value: "high", label: "高 · 深度规划" },
  { value: "xhigh", label: "极高 · 复杂重构" },
  { value: "max", label: "最高 · 极限思考" },
  { value: "none", label: "关闭思考" },
];
const SHORT_EFFORT_TAG = { low: "低", medium: "中", high: "高", xhigh: "极高", max: "最高", none: "关" };
const PROFILE_LABEL_MAP = { auto: "自动风格", mcm: "美赛", cumcm: "国赛", nsfc: "基金/大创", nature_science: "Nature·Science" };
const PROFILE_STORE_KEY = "sfs_ai_style_profile_v1";

let _setModelDrop = null;
let _setEffortDrop = null;
let _refreshing = false;

export function getActiveStyleProfile() {
  const v = String(APP.aiStyleProfile || localStorage.getItem(PROFILE_STORE_KEY) || "auto").trim();
  return PROFILE_LABEL_MAP[v] ? v : "auto";
}

export function setStyleProfile(val) {
  syncProfileUi(val);
}

function syncProfileUi(val) {
  const clean = PROFILE_LABEL_MAP[val] ? val : "auto";
  APP.aiStyleProfile = clean;
  try { localStorage.setItem(PROFILE_STORE_KEY, clean); } catch (err) { void err; }
  const pill = document.getElementById("aiStyleProfilePill");
  if (pill) pill.textContent = PROFILE_LABEL_MAP[clean];
  document.querySelectorAll("#aiProfileSeg [data-ai-profile]").forEach((b) => {
    b.classList.toggle("active", (b.dataset.aiProfile || "auto") === clean);
  });
}

function normalizeFamilyId(id) {
  return String(id || "").trim().replace(/-(low|medium|high|xhigh|max)$/i, "");
}

function cleanFamilyLabel(label, id = "") {
  if (!id) return "跟随默认";
  return String(label || id).replace(/\s*\((High|Medium|Low|XHigh|Max)\)\s*$/i, "").trim() || id;
}

export function getUnifiedModelFamilies(models) {
  const raw = Array.isArray(models) && models.length ? models : DEFAULT_MODELS;
  const out = [];
  const seen = new Set();
  for (const m of raw) {
    const famId = normalizeFamilyId(m.id ?? "");
    if (seen.has(famId)) continue;
    seen.add(famId);
    out.push({ id: famId, label: cleanFamilyLabel(m.label, famId) });
  }
  if (!seen.has("")) out.unshift({ id: "", label: "跟随默认" });
  return out;
}

function shortCid(cid) {
  const s = String(cid || "").trim();
  if (!s) return "";
  return s.length <= 16 ? s : `${s.slice(0, 8)}…${s.slice(-4)}`;
}

function modelLabelFor(modelId, models) {
  const famId = normalizeFamilyId(modelId);
  if (!famId) return "跟随默认";
  const found = getUnifiedModelFamilies(models).find((m) => m.id === famId);
  return found ? found.label : cleanFamilyLabel(famId, famId);
}

function toModelOptions(models) {
  return getUnifiedModelFamilies(models).map((m) => ({ value: m.id, label: m.label }));
}

function toEffortOptions(efforts) {
  const list = Array.isArray(efforts) && efforts.length ? efforts : DEFAULT_EFFORTS;
  return list.map((e) => ({ value: e.value ?? "", label: String(e.label || e.value || "自动").replace(/\s*\((low|medium|high|xhigh|max|none)\)\s*$/i, "") }));
}

function renderFlatModelPicker() {
  const host = document.getElementById("aiModelDropHost");
  if (!host) return;
  const cfg = APP.aiConfig || {};
  const rows = getUnifiedModelFamilies(cfg.models);
  const curVal = normalizeFamilyId(cfg.model || "");

  const checkSvg = `<svg class="ai-m-chk" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3.5 8.5 6.5 11.5 12.5 4.5"/></svg>`;
  host.innerHTML = `<div class="ai-model-list" role="listbox" aria-label="选择模型">
      ${rows.map((m) => {
        const isAct = m.id === curVal;
        return `<button type="button" class="ai-model-opt ${isAct ? "active" : ""}" data-pick-model="${escAttr(m.id)}" role="option" aria-selected="${isAct}">
          <span class="ai-m-name">${escAttr(m.label)}</span>
          ${isAct ? checkSvg : ""}
        </button>`;
      }).join("")}
    </div>`;

  host.querySelectorAll("[data-pick-model]").forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      const val = btn.dataset.pickModel ?? "";
      const lbl = modelLabelFor(val, APP.aiConfig?.models);
      saveAiConfigPatch({ model: val }, `已切换模型：${lbl}`);
    };
  });
}

function renderSessionDisplays() {
  const cfg = APP.aiConfig || {};
  const cid = String(cfg.sessionId || "").trim();
  const shortId = shortCid(cid);

  const triggerLbl = document.getElementById("aiModelBtnLabel");
  if (triggerLbl) {
    const base = modelLabelFor(cfg.model || "", cfg.models);
    const effTag = SHORT_EFFORT_TAG[cfg.effort || ""];
    triggerLbl.textContent = effTag ? `${base} · ${effTag}` : base;
  }

  document.querySelectorAll("#aiEffortSeg [data-ai-effort]").forEach((b) => {
    b.classList.toggle("active", (b.dataset.aiEffort || "") === (cfg.effort || ""));
  });

  renderFlatModelPicker();

  const badge = document.getElementById("aiAgySessionBadge");
  if (badge) {
    badge.textContent = cid ? shortId : "未绑定（首轮自动创建）";
    badge.classList.toggle("is-bound", Boolean(cid));
  }
  document.getElementById("aiCidActions")?.classList.toggle("is-hidden", !cid);

  const setText = document.getElementById("setAiSessionText");
  if (setText) {
    setText.textContent = cid
      ? `已绑定：${cid}`
      : "未绑定（发送首条指令后自动关联）";
  }
  document.getElementById("btnSetCopyCid")?.classList.toggle("is-hidden", !cid);
  document.getElementById("btnSetResetCid")?.classList.toggle("is-hidden", !cid);
}

export function applyAiConfigSnapshot(cfg) {
  if (!cfg || typeof cfg !== "object") return;
  const prev = APP.aiConfig || {};
  const unifiedModels = getUnifiedModelFamilies(Array.isArray(cfg.models) && cfg.models.length ? cfg.models : (prev.models || DEFAULT_MODELS));
  APP.aiConfig = {
    ...prev,
    ...cfg,
    model: normalizeFamilyId(cfg.model ?? prev.model ?? ""),
    models: unifiedModels,
    efforts: Array.isArray(cfg.efforts) && cfg.efforts.length ? cfg.efforts : (prev.efforts || DEFAULT_EFFORTS),
  };
  const mOpts = toModelOptions(APP.aiConfig.models);
  const eOpts = toEffortOptions(APP.aiConfig.efforts);
  _setModelDrop?.setOptions(mOpts, APP.aiConfig.model);
  _setEffortDrop?.setOptions(eOpts, String(APP.aiConfig.effort || ""));
  renderSessionDisplays();
}

export function updateBoundSessionId(figId, sessionId) {
  if (!sessionId || (figId && APP.figId && figId !== APP.figId)) return;
  APP.aiConfig = { ...(APP.aiConfig || {}), figId: figId || APP.figId, sessionId: String(sessionId).trim() };
  renderSessionDisplays();
}

async function saveAiConfigPatch(patch, toastMsg) {
  const seq = nextSeq("ai_cfg");
  if ("model" in patch || "effort" in patch) {
    applyAiConfigSnapshot({ ...(APP.aiConfig || {}), ...patch });
  }
  const r = await apiPost("/api/ai/config", { figId: APP.figId, ...patch });
  if (!r.ok) {
    showToast(humanError(r, "保存 AI 配置失败"));
    return;
  }
  if (!isLatestSeq("ai_cfg", seq)) return;
  applyAiConfigSnapshot(r);
  if (toastMsg) showToast(toastMsg);
}

export async function fetchAiConfig({ figId = APP.figId, refresh = false } = {}) {
  if (refresh && _refreshing) return;
  const seq = nextSeq("ai_cfg");
  const refreshBtns = [
    document.getElementById("btnRefreshAiModels"),
    document.getElementById("btnSetRefreshModels"),
  ].filter(Boolean);
  if (refresh) {
    _refreshing = true;
    refreshBtns.forEach((b) => { b.disabled = true; b.classList.add("is-spinning"); });
  }
  try {
    const q = new URLSearchParams();
    if (figId) q.set("fig", figId);
    if (refresh) q.set("refresh", "1");
    const r = await apiGet(`/api/ai/config?${q.toString()}`);
    if (!isLatestSeq("ai_cfg", seq)) return;
    if (r && r.ok) {
      applyAiConfigSnapshot(r);
      if (refresh && r.modelsNote) showToast(r.modelsNote);
    } else if (refresh) {
      showToast(humanError(r, "同步模型列表失败"));
    }
  } finally {
    if (refresh) {
      _refreshing = false;
      refreshBtns.forEach((b) => { b.disabled = false; b.classList.remove("is-spinning"); });
    }
  }
}

function copyBoundSessionId() {
  const cid = String(APP.aiConfig?.sessionId || "").trim();
  if (!cid) { showToast("当前图稿尚未绑定会话"); return; }
  navigator.clipboard?.writeText(cid)
    .then(() => showToast("已复制会话 ID"))
    .catch((err) => { void err; showToast(`会话 ID：${cid}`); });
}

async function resetBoundSessionId() {
  await saveAiConfigPatch(
    { resetSessionFigId: APP.figId },
    "已解绑旧会话，下一条指令将开启全新会话",
  );
}

export function initAiConfigUi() {
  const mOpts = toModelOptions(APP.aiConfig?.models);
  const eOpts = toEffortOptions(APP.aiConfig?.efforts);
  const mVal = normalizeFamilyId(APP.aiConfig?.model || "");
  const eVal = String(APP.aiConfig?.effort || "");

  const onModelChange = (val) => {
    const lbl = modelLabelFor(val, APP.aiConfig?.models);
    saveAiConfigPatch({ model: val }, `已切换默认模型：${lbl}`);
  };
  const onEffortChange = (val) => {
    const tag = SHORT_EFFORT_TAG[val] || val;
    saveAiConfigPatch({ effort: val }, val ? `已设置思考强度：${tag}` : "思考强度已设为自动");
  };

  _setModelDrop = mountCustomDropdown(document.getElementById("setAiModelDropHost"), {
    id: "setAiModelDropBtn",
    ariaLabel: "默认调用模型",
    options: mOpts,
    value: mVal,
    onChange: onModelChange,
  });
  _setEffortDrop = mountCustomDropdown(document.getElementById("setAiEffortDropHost"), {
    id: "setAiEffortDropBtn",
    ariaLabel: "推理思考强度",
    options: eOpts,
    value: eVal,
    onChange: onEffortChange,
  });

  document.querySelectorAll("#aiEffortSeg [data-ai-effort]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      onEffortChange(b.dataset.aiEffort || "");
    };
  });

  syncProfileUi(getActiveStyleProfile());
  document.querySelectorAll("#aiProfileSeg [data-ai-profile]").forEach((b) => {
    b.onclick = (e) => {
      e.stopPropagation();
      const pid = b.dataset.aiProfile || "auto";
      syncProfileUi(pid);
      showToast(`已切换场景风格包：${PROFILE_LABEL_MAP[pid]}`);
    };
  });
  document.getElementById("aiStyleProfilePill")?.addEventListener("click", (e) => {
    e.stopPropagation();
    document.getElementById("aiModelPopoverBtn")?.click();
  });

  document.getElementById("btnRefreshAiModels")?.addEventListener("click", (e) => {
    e.stopPropagation();
    fetchAiConfig({ refresh: true });
  });
  document.getElementById("btnSetRefreshModels")?.addEventListener("click", () => fetchAiConfig({ refresh: true }));
  document.getElementById("btnCopyAgyCid")?.addEventListener("click", copyBoundSessionId);
  document.getElementById("btnSetCopyCid")?.addEventListener("click", copyBoundSessionId);
  document.getElementById("btnResetAgyCid")?.addEventListener("click", resetBoundSessionId);
  document.getElementById("btnSetResetCid")?.addEventListener("click", resetBoundSessionId);
  document.getElementById("btnRegisterMcp")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    btn.textContent = "连接中...";
    const r = await apiPost("/api/ai/mcp-register", {});
    btn.disabled = false;
    btn.textContent = r.ok ? "已连接" : "一键连接";
    showToast(r.ok ? (r.message || "已连接到本机 Antigravity") : humanError(r, "连接失败，请确认本机已安装 Antigravity"));
  });
  renderSessionDisplays();
}
