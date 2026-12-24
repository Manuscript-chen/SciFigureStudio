/* Dedicated Push-Aside Split & Wide AI Co-Working Workspace with Local Persistent Multi-Session History */

import {
  APP, apiGet, apiPost, escAttr, flushSyncScene, getCurFig, getScene,
  humanError, pushHistory, showToast,
} from "/js/state.js";
import { applyAiConfigSnapshot, getActiveStyleProfile, updateBoundSessionId } from "/js/ai-config-ui.js";
import { getRemoteHost, isOfflineApp, renderSvgToPngBlobOffline } from "/js/offline-runtime.js";
import { serializeCleanSvg } from "/js/svg-render.js";

const CHAT_STORE_PREFIX = "sfs_ai_sessions_v4:";

let _bootApp = async () => {};
let _onFitViewport = () => {};
let _sseSource = null;
let _aiTimer = null;
let _aiStartMs = 0;
let _wideThumbUrl = "";
let _streamState = null; // { runId, modelLabel, stage, text }
let _onCropRegion = () => {};
let _onSearchSimilar = () => {};

export function registerCopilotCallbacks(cbs) {
  if (cbs.bootApp) _bootApp = cbs.bootApp;
  if (cbs.onFitViewport) _onFitViewport = cbs.onFitViewport;
  if (cbs.onCropRegion) _onCropRegion = cbs.onCropRegion;
  if (cbs.onSearchSimilar) _onSearchSimilar = cbs.onSearchSimilar;
}

function storeKey(figId = APP.figId) {
  return `${CHAT_STORE_PREFIX}${figId || "default"}`;
}

function loadStore(figId = APP.figId) {
  const def = { activeId: "s1", sessions: [{ id: "s1", title: "会话 1", msgs: [] }] };
  try {
    const raw = localStorage.getItem(storeKey(figId));
    if (!raw) return def;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed?.sessions) || !parsed.sessions.length) return def;
    return parsed;
  } catch (err) {
    void err;
    return def;
  }
}

function saveStore(store, figId = APP.figId) {
  try {
    localStorage.setItem(storeKey(figId), JSON.stringify(store));
  } catch (err) {
    void err;
  }
}

function getActiveSession(store) {
  return store.sessions.find((s) => s.id === store.activeId) || store.sessions[0];
}

function refreshWideFigureThumb() {
  const host = document.getElementById("aiWideThumbHost");
  const nameEl = document.getElementById("aiWideFigName");
  const infoEl = document.getElementById("aiWideFigInfo");
  const fig = getCurFig();
  if (!host || !fig) return;
  if (nameEl) nameEl.textContent = fig.name || "当前图稿";
  if (infoEl) {
    const n = APP.selectedIds.length;
    infoEl.textContent = n ? `已关联画布中 ${n} 项元素 · 实时联动` : `${Math.round(fig.width || 900)} × ${Math.round(fig.height || 540)} · 整图实时联动`;
  }
  const svgStr = serializeCleanSvg();
  if (!svgStr) return;
  if (_wideThumbUrl) setTimeout(() => URL.revokeObjectURL(_wideThumbUrl), 2500);
  _wideThumbUrl = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
  host.innerHTML = `<img src="${_wideThumbUrl}" alt="当前画布实时预览" />`;
}

export function toggleAiDrawer(force) {
  APP.aiDrawerOpen = typeof force === "boolean" ? force : !APP.aiDrawerOpen;
  const dr = document.getElementById("aiDrawer");
  const ws = document.getElementById("workspaceGrid");
  const btn = document.getElementById("btnToggleAiDrawer");
  if (!APP.aiDrawerOpen) toggleAiChatWide(false);
  ws?.classList.toggle("ai-split-open", APP.aiDrawerOpen);
  dr?.classList.toggle("open", APP.aiDrawerOpen);
  dr?.setAttribute("aria-hidden", String(!APP.aiDrawerOpen));
  btn?.classList.toggle("active", APP.aiDrawerOpen);
  btn?.setAttribute("aria-expanded", String(APP.aiDrawerOpen));
  if (APP.aiDrawerOpen) {
    renderAiChatFeed();
    renderAiDrawerMeta();
    document.getElementById("aiPromptInput")?.focus();
    if (APP.figId) apiGet(`/api/ai/config?fig=${encodeURIComponent(APP.figId)}&warmup=1`).catch((err) => { void err; });
  }
  requestAnimationFrame(() => _onFitViewport());
}

export function openAiChatWithPrompt(presetText) {
  toggleAiDrawer(true);
  const inp = document.getElementById("aiPromptInput");
  if (inp && presetText) {
    inp.value = presetText;
    inp.focus();
  }
}

export function toggleAiChatWide(force) {
  const dr = document.getElementById("aiDrawer");
  const ws = document.getElementById("workspaceGrid");
  if (!dr) return;
  const next = typeof force === "boolean" ? force : !dr.classList.contains("is-wide");
  dr.classList.toggle("is-wide", next);
  ws?.classList.toggle("ai-wide-active", next);
  document.body.classList.toggle("ai-wide-open", next);
  const btn = document.getElementById("btnAiWideToggle");
  if (btn) {
    btn.classList.toggle("active", next);
    btn.title = next ? "回到分屏对照" : "切换宽屏对话";
    btn.setAttribute("aria-label", next ? "回到分屏对照" : "切换宽屏对话");
  }
  if (next) refreshWideFigureThumb();
  else requestAnimationFrame(() => _onFitViewport());
}

function appendChatMsg(role, text, meta = {}) {
  const store = loadStore();
  const sess = getActiveSession(store);
  sess.msgs.push({ id: `m_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, role, text, ...meta });
  if (sess.msgs.length > 50) sess.msgs.shift();
  if (role === "user" && sess.title.startsWith("会话 ") && text.trim()) {
    sess.title = text.trim().slice(0, 10);
  }
  saveStore(store);
  renderAiChatFeed();
}

export function createNewLocalAiSession() {
  const st = loadStore();
  const n = st.sessions.length + 1;
  const id = `s_${Date.now().toString(36)}`;
  st.sessions.push({ id, title: `会话 ${n}`, msgs: [] });
  if (st.sessions.length > 8) st.sessions.shift();
  st.activeId = id;
  saveStore(st);
  renderAiChatFeed();
  showToast("已新建本地对话");
}

export function clearCurrentLocalAiSession() {
  const st = loadStore();
  const cur = getActiveSession(st);
  cur.msgs = [];
  saveStore(st);
  renderAiChatFeed();
  showToast("已清空当前对话");
}

function renderSessionBar(store) {
  const bar = document.getElementById("aiSessionsBar");
  if (!bar) return;
  bar.innerHTML = store.sessions.map((s) => `<button type="button" class="ai-sess-item ${s.id === store.activeId ? "active" : ""}" data-aisess="${escAttr(s.id)}"><span>${escAttr(s.title)}</span><span>${(s.msgs || []).length} 条</span></button>`).join("");
  bar.querySelectorAll("[data-aisess]").forEach((b) => {
    b.onclick = () => {
      const st = loadStore();
      st.activeId = b.dataset.aisess;
      saveStore(st);
      renderAiChatFeed();
      document.getElementById("aiMoreMenu")?.classList.remove("open");
      document.getElementById("aiMoreMenu")?.setAttribute("aria-hidden", "true");
      document.getElementById("btnAiMoreMenu")?.setAttribute("aria-expanded", "false");
    };
  });
}

export function renderAiChatFeed() {
  const host = document.getElementById("aiChatFeed");
  if (!host) return;
  const store = loadStore();
  renderSessionBar(store);
  const msgs = getActiveSession(store).msgs || [];

  if (!msgs.length && !_streamState) {
    host.innerHTML = `
      <div class="chat-welcome">
        <div class="chat-w-title">描述你想怎么改这张图</div>
        <p>直接读取当前画布坐标、选中元素或框选截图，在左侧实时修改，每步改动均可撤回。</p>
        <div class="chat-suggests">
          <button type="button" class="chat-sug-btn" data-chat-act="crop_region">截取当前选中/画布区域让 AI 改</button>
          <button type="button" class="chat-sug-btn" data-chat-act="search_sim">按当前内容检索类似顶刊公开参考图</button>
          <button type="button" class="chat-sug-btn" data-chat-q="fix_overlap">自动散开重叠文字与公式</button>
          <button type="button" class="chat-sug-btn" data-chat-p="请按 Nature 与 IEEE 顶刊克制风格优化当前图：统一深海蓝、松青与暖陶配色，清理多余杂框，确保零压线零重叠。">按顶刊风格统一配色与排版</button>
        </div>
      </div>`;
    host.querySelectorAll("[data-chat-q]").forEach((b) => b.onclick = () => runQuickLocalFix(b.dataset.chatQ));
    host.querySelectorAll("[data-chat-act]").forEach((b) => b.onclick = () => {
      if (b.dataset.chatAct === "crop_region") _onCropRegion();
      else if (b.dataset.chatAct === "search_sim") _onSearchSimilar();
    });
    host.querySelectorAll("[data-chat-p]").forEach((b) => b.onclick = () => {
      const inp = document.getElementById("aiPromptInput");
      if (inp) { inp.value = b.dataset.chatP; inp.focus(); }
    });
    return;
  }

  const streamHtml = _streamState ? `
    <div class="chat-msg is-ai is-streaming" id="aiStreamMsg">
      <div class="chat-bubble">
        <div class="chat-ai-hd">
          <span>${escAttr(_streamState.stage || "正在执行...")}</span>
          ${_streamState.modelLabel ? `<span class="chat-model-badge">${escAttr(_streamState.modelLabel)}</span>` : ""}
        </div>
        <div class="chat-body-pre">${escAttr(_streamState.text || "正在连接 Antigravity 模型并读取画布...")}<span class="chat-streaming-cursor"></span></div>
      </div>
    </div>` : "";

  host.innerHTML = msgs.map((m) => {
    if (m.role === "user") {
      return `<div class="chat-msg is-user">
        ${m.target ? `<span class="chat-ctx-pill">${escAttr(m.target)}</span>` : ""}
        <div class="chat-bubble">${escAttr(m.text)}</div>
      </div>`;
    }
    const bullets = Array.isArray(m.bullets) && m.bullets.length
      ? `<ul class="chat-bullets">${m.bullets.map((x) => `<li>${escAttr(x)}</li>`).join("")}</ul>` : "";
    const rb = m.canRollback ? `<div class="chat-msg-acts"><button type="button" class="btn-sm btn-xs" data-chat-rb="1">撤回此轮改动</button></div>` : "";
    const metaTag = [m.modelLabel, m.durationSec ? `${m.durationSec}s` : ""].filter(Boolean).join(" · ");
    return `<div class="chat-msg is-ai ${m.isErr ? "is-err" : ""}">
      <div class="chat-bubble">
        <div class="chat-ai-hd">
          <span>${escAttr(m.title || "AI 共绘助手")}</span>
          ${metaTag ? `<span class="chat-model-badge">${escAttr(metaTag)}</span>` : ""}
        </div>
        <div class="chat-body-pre">${escAttr(m.text)}</div>
        ${bullets}${rb}
      </div>
    </div>`;
  }).join("") + streamHtml;
  host.querySelectorAll("[data-chat-rb]").forEach((b) => {
    b.onclick = async () => {
      const r = await apiPost("/api/ops", { figId: APP.figId, actor: "human", note: "撤回 AI 改动", ops: [{ op: "rollback" }] });
      if (r.ok) { await _bootApp(); appendChatMsg("ai", "已撤回上一轮 AI 画布改动。", { title: "已撤回" }); }
      else showToast("没有可撤回的 AI 改动");
    };
  });
  host.scrollTop = host.scrollHeight;
}

export function setAiBusyUi(busy, stage = "") {
  APP.aiRunning = busy;
  document.getElementById("aiDot")?.classList.toggle("busy", busy);
  const runBtn = document.getElementById("btnRunInAppAi");
  const stopBtn = document.getElementById("btnCancelAi");
  const prog = document.getElementById("aiProgressPill");
  if (runBtn) { runBtn.disabled = busy; runBtn.textContent = busy ? "修改中..." : "发送"; }
  if (stopBtn) stopBtn.classList.toggle("is-hidden", !busy);
  if (busy) {
    _aiStartMs = Date.now();
    if (prog) { prog.classList.remove("is-hidden"); prog.textContent = stage || "正在分析画布并执行修改（0s）"; }
    clearInterval(_aiTimer);
    _aiTimer = setInterval(() => {
      if (!APP.aiRunning || !prog) return;
      const sec = Math.floor((Date.now() - _aiStartMs) / 1000);
      prog.textContent = `${stage || "正在修改画布"}（已用 ${sec}s）`;
    }, 1000);
  } else {
    clearInterval(_aiTimer);
    if (prog) prog.classList.add("is-hidden");
  }
}

export function renderAiDrawerMeta() {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const tgt = document.getElementById("aiTargetHint");
  const n = APP.selectedIds.length;
  const targetStr = n ? `已选 ${n} 项` : ((sc.aiRegions || []).length ? `已圈选 ${sc.aiRegions.length} 处` : "整图");
  if (tgt) tgt.textContent = targetStr;

  if (APP.aiConfig) applyAiConfigSnapshot(APP.aiConfig);
  const memCount = (APP.memories?.projectRules?.length || 0) + (APP.memories?.userPreferences?.length || 0);
  const memEl = document.getElementById("settingsMemCount");
  if (memEl) memEl.textContent = `${memCount} 条`;
  if (APP.aiDrawerOpen) {
    renderAiChatFeed();
    if (document.getElementById("aiDrawer")?.classList.contains("is-wide")) refreshWideFigureThumb();
  }
}

export async function refreshAiContextPreview() {
  const fig = getCurFig();
  if (!fig) return;
  const inst = (document.getElementById("aiPromptInput")?.value || "").trim();
  const r = await apiPost("/api/ai/preview", { figId: fig.id, instruction: inst, selectedIds: APP.selectedIds, refImagePath: APP.aiRefImagePath || "", styleProfile: getActiveStyleProfile() });
  const pre = document.getElementById("aiContextPreview");
  const meta = document.getElementById("aiTechMeta");
  if (!r.ok) {
    if (pre) pre.textContent = humanError(r, "暂无法读取上下文");
    return;
  }
  const sum = r.summary || {};
  const blkCnt = sum.blockCount ?? ((fig.blocks || []).length + (getScene(fig.id).addedItems || []).length);
  const mCnt = sum.memoryCount ?? ((r.projectRulesCount || 0) + (r.userPreferencesCount || 0));
  if (meta) meta.textContent = `模式：本机回环安全连接 · 元件 ${blkCnt} 个 · 记忆 ${mCnt} 条`;
  if (pre) pre.textContent = r.prompt || "";
}

export async function runQuickLocalFix(action) {
  await flushSyncScene(false);
  const labels = { fix_punct: "修标点", fix_halo: "挡线白底", fix_align: "对齐选中元件", fix_overlap: "散开重叠文字与公式" };
  appendChatMsg("user", labels[action] || action, { target: "本地瞬时整理" });
  const r = await apiPost("/api/ai/quick", {
    figId: APP.figId,
    action,
    selectedIds: APP.selectedIds,
    clientBboxes: action === "fix_overlap" ? APP.bboxMap : undefined,
    clientOverlaps: action === "fix_overlap" ? APP.overlapPairs : undefined,
  });
  if (!r.ok) {
    appendChatMsg("ai", humanError(r, "快捷优化失败"), { title: "未执行", isErr: true });
    showToast(humanError(r, "快捷优化失败"));
    return;
  }
  if (r.changed > 0) {
    await _bootApp();
    appendChatMsg("ai", r.summary || `已完成：${r.note || "画布优化"}（共调整 ${r.changed} 处）。`, {
      title: "整理完成",
      bullets: Array.isArray(r.details) ? r.details.slice(0, 6) : [],
      canRollback: true,
    });
    showToast(r.summary || r.note || "已优化");
  } else {
    appendChatMsg("ai", r.summary || "当前画布已经整洁，未检测到需要调整的碰撞。", { title: "检查通过" });
    showToast(r.summary || "当前无需修改");
  }
}

export async function runInAppAi() {
  const inp = document.getElementById("aiPromptInput");
  const req = (inp?.value || "").trim();
  if (!req) { showToast("请先输入想让 AI 修改的内容"); inp?.focus(); return; }
  await flushSyncScene(false);
  const tgt = APP.aiRefName
    ? `${APP.aiRefName}`
    : (APP.selectedIds.length ? `选中 ${APP.selectedIds.length} 项` : "当前整图");
  appendChatMsg("user", req, { target: tgt });
  if (inp) inp.value = "";
  const curModelLbl = document.getElementById("aiModelBtnLabel")?.textContent?.trim() || "默认模型";
  _streamState = { runId: "", modelLabel: curModelLbl, stage: "正在连接 Antigravity...", text: "" };
  renderAiChatFeed();
  setAiBusyUi(true, `正在调用 ${curModelLbl}...`);
  const r = await apiPost("/api/ai/run", {
    figId: APP.figId,
    instruction: req,
    selectedIds: APP.selectedIds,
    refImagePath: APP.aiRefImagePath || "",
    styleProfile: getActiveStyleProfile(),
    model: APP.aiConfig?.model || "",
    effort: APP.aiConfig?.effort || "",
    clientBboxes: APP.bboxMap,
    clientOverlaps: APP.overlapPairs,
  });
  if (!r.ok) {
    _streamState = null;
    setAiBusyUi(false);
    const msg = humanError(r, "启动 AI 助手失败");
    appendChatMsg("ai", msg, { title: "未启动", isErr: true });
    showToast(msg);
  } else if (_streamState && !r.instant) {
    _streamState.runId = r.runId || "";
    if (r.modelLabel) _streamState.modelLabel = r.modelLabel;
    renderAiChatFeed();
  }
}

export async function cancelInAppAi() {
  const r = await apiPost("/api/ai/cancel", {});
  if (r.ok) showToast("正在停止本次 AI 操作...");
}

export function connectLiveEvents() {
  if (_sseSource) _sseSource.close();
  if (isOfflineApp() && !getRemoteHost()) {
    const live = document.getElementById("sbLiveStatus");
    if (live) { live.textContent = "离线模式"; live.classList.remove("is-hidden"); }
    return;
  }
  _sseSource = new EventSource(`${getRemoteHost()}/api/events`);
  const live = document.getElementById("sbLiveStatus");
  _sseSource.onopen = () => { if (live) live.classList.add("is-hidden"); };
  _sseSource.onerror = () => { if (live) { live.textContent = "连接中断"; live.classList.remove("is-hidden"); } };
  _sseSource.addEventListener("scene_update", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      if (d.actor === "ai" && d.figId === APP.figId && d.scene) {
        pushHistory(true);
        APP.scenes[d.figId] = d.scene;
        _bootApp();
        showToast(`AI 已更新：${d.note || "画布修改"}`);
      }
    } catch (err) { void err; }
  });
  _sseSource.addEventListener("ai_status", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      if (d.sessionId) updateBoundSessionId(d.figId, d.sessionId);
      setAiBusyUi(Boolean(d.running), d.stage || "");
      if (d.running) {
        _streamState = {
          runId: d.runId || _streamState?.runId || "",
          modelLabel: d.modelLabel || _streamState?.modelLabel || "",
          stage: d.stage || _streamState?.stage || "正在处理...",
          text: _streamState?.text || "",
        };
        renderAiChatFeed();
      }
    } catch (err) { void err; }
  });
  _sseSource.addEventListener("ai_stream", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      const prevTxt = _streamState?.text || "";
      const nextTxt = d.fullText || (d.delta ? prevTxt + d.delta : prevTxt);
      _streamState = {
        runId: d.runId || _streamState?.runId || "",
        modelLabel: d.modelLabel || _streamState?.modelLabel || "",
        stage: "正在回复...",
        text: nextTxt,
      };
      renderAiChatFeed();
    } catch (err) { void err; }
  });
  _sseSource.addEventListener("ai_done", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      if (d.sessionId) updateBoundSessionId(d.figId, d.sessionId);
      _streamState = null;
      setAiBusyUi(false);
      const reply = (d.reply || "").trim() || (d.ok ? "已完成画布修改。" : "本次修改未完成。");
      appendChatMsg("ai", reply, {
        title: d.cancelled ? "已停止" : (d.ok ? "AI 回复" : "执行遇到问题"),
        modelLabel: d.modelLabel || "",
        durationSec: d.durationSec || 0,
        isErr: !d.ok && !d.cancelled,
        canRollback: Boolean(d.ok),
      });
      if (d.ok) _bootApp();
    } catch (err) { void err; }
  });
}

export function disconnectLiveEvents() {
  if (_sseSource) { _sseSource.close(); _sseSource = null; }
}

export function dlBlob(blob, filename) {
  if (window.SciFigureAndroid && typeof window.SciFigureAndroid.saveFileBase64 === "function") {
    const reader = new FileReader();
    reader.onloadend = () => {
      const dataUrl = String(reader.result || "");
      const b64 = dataUrl.includes(",") ? dataUrl.split(",", 2)[1] : "";
      const saved = window.SciFigureAndroid.saveFileBase64(filename, blob.type || "application/octet-stream", b64);
      if (saved) showToast(`已保存到手机下载目录：${saved}`);
    };
    reader.readAsDataURL(blob);
    return;
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

export async function doExportFastPng() {
  showToast("正在本地渲染高清 PNG...");
  if (isOfflineApp() && !getRemoteHost()) {
    try {
      const blob = await renderSvgToPngBlobOffline(serializeCleanSvg(), 3);
      if (!blob) { showToast("PNG 渲染失败"); return; }
      dlBlob(blob, `${getCurFig()?.name || "fig"}_hd.png`);
      showToast("高清 PNG 已生成");
    } catch (err) {
      void err;
      showToast("离线 PNG 渲染失败");
    }
    return;
  }
  try {
    const resp = await fetch(`${getRemoteHost()}/api/export/fast_png`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ svg: serializeCleanSvg(), scale: 3.0 }),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      showToast(humanError(err, "PNG 导出失败")); return;
    }
    const blob = await resp.blob();
    dlBlob(blob, `${getCurFig()?.name || "fig"}_hd.png`);
    showToast("高清 PNG 已保存");
  } catch (err) {
    void err;
    showToast("PNG 导出连接中断");
  }
}

export async function doExportPublication(mode) {
  await flushSyncScene(false);
  showToast(mode === "pptx" ? "正在生成原生可拆改 PPTX..." : "正在渲染 600 DPI 彩稿与灰稿...");
  const r = await apiPost(mode === "pptx" ? "/api/export/pptx" : "/api/export/png", { figId: APP.figId, svg: serializeCleanSvg() });
  if (!r.ok) { showToast(humanError(r, "导出失败")); return; }
  APP.lastExportDir = r.pptxPath || r.pngPath || r.svgPath || r.outDir || "";
  APP.lastLessons = (r.trace && r.trace.lessons) || [];
  const lines = [];
  if (r.pngPath) lines.push(`600 DPI 彩稿：${r.pngPath}`);
  if (r.grayPath) lines.push(`600 DPI 灰度稿：${r.grayPath}`);
  if (r.pptxPath) lines.push(`原生可拆改 PPTX：${r.pptxPath}（校验错误：${(r.auditErrors || []).length}）`);
  if (r.svgPath) lines.push(`矢量 SVG：${r.svgPath}`);
  const summaryHtml = lines.length ? lines.map(escAttr).join("<br/>") : escAttr(APP.lastExportDir);
  openLearningReviewModal(mode === "pptx" ? "原生 PPTX 导出完成" : "600 DPI 出版稿导出完成",
    `<div class="export-result-box"><strong>已写入工程输出目录：</strong><br/>${summaryHtml}</div>`);
}

export function isReviewModalOpen() {
  return Boolean(document.getElementById("reviewModal")?.classList.contains("open"));
}

export function closeLearningReviewModal() {
  const m = document.getElementById("reviewModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

export function openLearningReviewModal(title, exportBannerHtml) {
  const m = document.getElementById("reviewModal");
  if (!m) return;
  document.getElementById("reviewTitle").textContent = title;
  document.getElementById("btnOpenExportDir")?.classList.toggle("is-hidden", !APP.lastExportDir);
  const lessons = APP.lastLessons || [];
  const listHtml = lessons.length
    ? lessons.map((ls, idx) => `
      <div class="lesson-card" data-lidx="${idx}">
        <div class="l-cat">${escAttr(ls.category || "绘图偏好")}</div>
        <div class="l-txt">${escAttr(ls.summary || "")}</div>
        <div class="seg">
          <button type="button" data-tier="skip">忽略</button>
          <button type="button" class="active" data-tier="project">仅本项目</button>
          <button type="button" data-tier="user_pref">个人默认</button>
          <button type="button" data-tier="skill_proposal">写入 Skill</button>
        </div>
      </div>`).join("")
    : `<div class="sec-sub">本次暂无新的可复用排版偏好。</div>`;
  document.getElementById("reviewBody").innerHTML = (exportBannerHtml || "") + listHtml;
  document.querySelectorAll("[data-lidx] .seg button").forEach((b) => {
    b.onclick = () => {
      b.parentElement.querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    };
  });
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}
