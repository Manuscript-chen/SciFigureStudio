/* Antigravity Model/Effort Selector & Live Bound Session ID Sync (Composer Popover + Settings Modal) */

import { APP, apiGet, apiPost, humanError, isLatestSeq, nextSeq, showToast } from "/js/state.js";
import { mountCustomDropdown } from "/js/ui-dropdown.js";

const DEFAULT_MODELS = [{ id: "", label: "跟随 Antigravity 默认" }];
const DEFAULT_EFFORTS = [
  { value: "", label: "自动（随模型默认）" },
  { value: "low", label: "低 · 快速响应 (low)" },
  { value: "medium", label: "中 · 均衡推理 (medium)" },
  { value: "high", label: "高 · 深度规划 (high)" },
  { value: "xhigh", label: "极高 · 复杂重构 (xhigh)" },
  { value: "max", label: "最高 · 极限思考 (max)" },
  { value: "none", label: "关闭思考 (none)" },
];
const SHORT_EFFORT_TAG = { low: "低", medium: "中", high: "高", xhigh: "极高", max: "最高", none: "关" };

let _drawerModelDrop = null;
let _setModelDrop = null;
let _setEffortDrop = null;
let _refreshing = false;

function shortCid(cid) {
  const s = String(cid || "").trim();
  if (!s) return "";
  return s.length <= 16 ? s : `${s.slice(0, 8)}…${s.slice(-4)}`;
}

function modelLabelFor(modelId, models) {
  if (!modelId) return "默认模型";
  const found = (models || []).find((m) => m.id === modelId);
  return found ? found.label : modelId;
}

function toModelOptions(models) {
  const list = Array.isArray(models) && models.length ? models : DEFAULT_MODELS;
  return list.map((m) => ({ value: m.id ?? "", label: m.label || m.id || "跟随 Antigravity 默认" }));
}

function toEffortOptions(efforts) {
  const list = Array.isArray(efforts) && efforts.length ? efforts : DEFAULT_EFFORTS;
  return list.map((e) => ({ value: e.value ?? "", label: e.label || e.value || "自动" }));
}

function renderSessionDisplays() {
  const cfg = APP.aiConfig || {};
  const cid = String(cfg.sessionId || "").trim();
  const shortId = shortCid(cid);

  const triggerLbl = document.getElementById("aiModelBtnLabel");
  if (triggerLbl) {
    let base = modelLabelFor(cfg.model || "", cfg.models);
    const effTag = SHORT_EFFORT_TAG[cfg.effort || ""];
    if (effTag) base = base.replace(/\s*\((High|Medium|Low|XHigh|Max)\)\s*$/i, "").trim();
    triggerLbl.textContent = effTag ? `${base} (${effTag})` : base;
  }

  document.querySelectorAll("#aiEffortSeg [data-ai-effort]").forEach((b) => {
    b.classList.toggle("active", (b.dataset.aiEffort || "") === (cfg.effort || ""));
  });

  const badge = document.getElementById("aiAgySessionBadge");
  if (badge) {
    badge.textContent = cid ? shortId : "未绑定（首轮自动创建）";
    badge.title = cid
      ? `完整会话 ID：${cid}（可在 Antigravity 会话列表中按此 ID 查找）`
      : "发送首条 AI 指令后自动生成并绑定当前图稿的 Antigravity 会话 ID";
    badge.classList.toggle("is-bound", Boolean(cid));
  }
  document.getElementById("aiCidActions")?.classList.toggle("is-hidden", !cid);

  const setText = document.getElementById("setAiSessionText");
  if (setText) {
    setText.textContent = cid
      ? `已绑定：${cid}（可在 Antigravity 中按此 ID 查看记录）`
      : "未绑定（发送首条指令后自动关联，可在 Antigravity 会话列表查看）";
  }
  document.getElementById("btnSetCopyCid")?.classList.toggle("is-hidden", !cid);
  document.getElementById("btnSetResetCid")?.classList.toggle("is-hidden", !cid);
}

export function applyAiConfigSnapshot(cfg) {
  if (!cfg || typeof cfg !== "object") return;
  const prev = APP.aiConfig || {};
  APP.aiConfig = {
    ...prev,
    ...cfg,
    models: Array.isArray(cfg.models) && cfg.models.length ? cfg.models : (prev.models || DEFAULT_MODELS),
    efforts: Array.isArray(cfg.efforts) && cfg.efforts.length ? cfg.efforts : (prev.efforts || DEFAULT_EFFORTS),
  };
  const mOpts = toModelOptions(APP.aiConfig.models);
  const eOpts = toEffortOptions(APP.aiConfig.efforts);
  const mVal = String(APP.aiConfig.model || "");
  const eVal = String(APP.aiConfig.effort || "");

  _drawerModelDrop?.setOptions(mOpts, mVal);
  _setModelDrop?.setOptions(mOpts, mVal);
  _setEffortDrop?.setOptions(eOpts, eVal);
  renderSessionDisplays();
}

export function updateBoundSessionId(figId, sessionId) {
  if (!sessionId || (figId && APP.figId && figId !== APP.figId)) return;
  APP.aiConfig = { ...(APP.aiConfig || {}), figId: figId || APP.figId, sessionId: String(sessionId).trim() };
  renderSessionDisplays();
}

async function saveAiConfigPatch(patch, toastMsg) {
  const r = await apiPost("/api/ai/config", { figId: APP.figId, ...patch });
  if (!r.ok) {
    showToast(humanError(r, "保存 AI 配置失败"));
    return;
  }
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
  if (!cid) { showToast("当前图稿尚未绑定 Antigravity 会话"); return; }
  navigator.clipboard?.writeText(cid)
    .then(() => showToast("已复制 Antigravity 会话 ID，可在 Antigravity 会话列表中检索"))
    .catch((err) => { void err; showToast(`会话 ID：${cid}`); });
}

async function resetBoundSessionId() {
  await saveAiConfigPatch(
    { resetSessionFigId: APP.figId },
    "已解绑旧会话，下一条指令将在 Antigravity 开启全新会话",
  );
}

export function initAiConfigUi() {
  const mOpts = toModelOptions(APP.aiConfig?.models);
  const eOpts = toEffortOptions(APP.aiConfig?.efforts);
  const mVal = String(APP.aiConfig?.model || "");
  const eVal = String(APP.aiConfig?.effort || "");

  const onModelChange = (val) => {
    const lbl = modelLabelFor(val, APP.aiConfig?.models);
    saveAiConfigPatch({ model: val }, `已切换默认模型：${lbl}`);
  };
  const onEffortChange = (val) => {
    saveAiConfigPatch({ effort: val }, val ? `已设置思考强度：${val}` : "思考强度已设为自动");
  };

  _drawerModelDrop = mountCustomDropdown(document.getElementById("aiModelDropHost"), {
    id: "aiModelDropBtn",
    ariaLabel: "选择 Antigravity 模型",
    options: mOpts,
    value: mVal,
    onChange: onModelChange,
  });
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
    btn.textContent = "注册中...";
    const r = await apiPost("/api/ai/mcp-register", {});
    btn.disabled = false;
    btn.textContent = r.ok ? "已注册 MCP" : "一键注册 MCP";
    showToast(r.ok ? (r.message || "已注册到 Antigravity MCP") : humanError(r, "MCP 注册失败"));
  });
  renderSessionDisplays();
}
