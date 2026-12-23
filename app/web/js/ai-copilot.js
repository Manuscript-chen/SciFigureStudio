/* In-App AI Copilot (0.1s Local Quick Fixes + Slow CLI Agent), Context Preview, SSE Sync & Publication Export */

import { renderSidebar } from "/js/inspector.js";
import {
  APP,
  apiPost,
  escAttr,
  findItem,
  flushSyncScene,
  getCurFig,
  getScene,
  humanError,
  isLatestSeq,
  nextSeq,
  pushHistory,
  showToast,
} from "/js/state.js";
import { renderCanvas, serializeCleanSvg } from "/js/svg-render.js";

let _eventSource = null;
let _bootApp = () => {};
let _modalReturnFocus = null;

export function registerCopilotCallbacks(cbs) {
  if (cbs.bootApp) _bootApp = cbs.bootApp;
}

export function setAiBusyUi(busy, stageText = "") {
  APP.aiRunning = Boolean(busy);
  document.getElementById("aiDot")?.classList.toggle("busy", APP.aiRunning);
  const runBtn = document.getElementById("btnRunInAppAi");
  const cancelBtn = document.getElementById("btnCancelAi");
  const prog = document.getElementById("aiProgressPill");
  if (runBtn) runBtn.disabled = APP.aiRunning;
  if (cancelBtn) cancelBtn.classList.toggle("is-hidden", !APP.aiRunning);
  if (prog) {
    prog.classList.toggle("is-hidden", !APP.aiRunning && !stageText);
    if (stageText) prog.textContent = stageText;
  }
}

export function showAiSummaryCard(summary, details = [], isError = false) {
  const card = document.getElementById("aiResultCard");
  if (!card) return;
  card.classList.remove("is-hidden");
  card.classList.toggle("is-err", isError);
  const itemsHtml = (details || []).length
    ? `<ul class="ai-res-list">${details.map((d) => `<li>${escAttr(d)}</li>`).join("")}</ul>`
    : "";
  card.innerHTML = `<div class="ai-res-title">${escAttr(summary)}</div>${itemsHtml}`;
}

export function toggleAiDrawer(forceState) {
  APP.aiDrawerOpen = forceState !== undefined ? Boolean(forceState) : !APP.aiDrawerOpen;
  const drawer = document.getElementById("aiDrawer");
  const btn = document.getElementById("btnToggleAiDrawer");
  drawer?.classList.toggle("open", APP.aiDrawerOpen);
  drawer?.setAttribute("aria-hidden", String(!APP.aiDrawerOpen));
  btn?.classList.toggle("active", APP.aiDrawerOpen);
  btn?.setAttribute("aria-expanded", String(APP.aiDrawerOpen));
  if (APP.aiDrawerOpen) {
    renderAiDrawerMeta();
    const det = document.getElementById("aiContextDetails");
    if (det && det.open) refreshAiContextPreview();
  }
}

export function renderAiDrawerMeta() {
  const fig = getCurFig();
  if (!fig) return;
  const sc = getScene(fig.id);
  const hint = document.getElementById("aiTargetHint");
  if (hint) {
    if (APP.selectedIds.length === 1) {
      const it = findItem(APP.selectedIds[0], fig);
      hint.textContent = `改选中项：${(it?.label || it?.text || APP.selectedIds[0]).slice(0, 14)}`;
    } else if (APP.selectedIds.length > 1) {
      hint.textContent = `改选中 ${APP.selectedIds.length} 项`;
    } else {
      hint.textContent = "改当前整图";
    }
  }

  const hl = document.getElementById("aiHistoryList");
  const histSec = document.getElementById("aiHistorySec");
  const hist = (sc.aiHistory || []).slice(-4).reverse();
  if (histSec) histSec.classList.toggle("is-hidden", hist.length === 0);
  if (hl && hist.length) {
    hl.innerHTML = hist.map((h) => `<div class="hist-card"><b>${escAttr(h.note)}</b><span>${h.opsCount} 项 · ${escAttr(h.ts.slice(11, 16))}</span></div>`).join("");
  }

  const ml = document.getElementById("aiMemoryList");
  const memSec = document.getElementById("aiMemorySec");
  const pr = APP.memories.projectRules || [];
  const up = APP.memories.userPreferences || [];
  const cnt = document.getElementById("memSummaryCount");
  if (cnt) cnt.textContent = `${pr.length + up.length}`;
  const merged = [...pr.slice(-3).map((r) => `[项目] ${r.summary}`), ...up.slice(-2).map((r) => `[个人] ${r.summary}`)];
  if (memSec) memSec.classList.toggle("is-hidden", merged.length === 0);
  if (ml && merged.length) {
    ml.innerHTML = merged.map((t) => `<div class="hist-card">${escAttr(t)}</div>`).join("");
  }

  const det = document.getElementById("aiContextDetails");
  if (APP.aiDrawerOpen && det && det.open) refreshAiContextPreview();
}

export async function refreshAiContextPreview() {
  const fig = getCurFig();
  const pre = document.getElementById("aiContextPreview");
  const meta = document.getElementById("aiTechMeta");
  if (!fig || !pre) return;
  const seq = nextSeq("aiPreview");
  const inst = (document.getElementById("aiPromptInput")?.value || "").trim();
  const res = await apiPost("/api/ai/preview", { figId: fig.id, instruction: inst, selectedIds: APP.selectedIds });
  if (!isLatestSeq("aiPreview", seq)) return;
  if (!res.ok) { pre.textContent = humanError(res); return; }
  if (meta) {
    const modeTxt = APP.boot?.lanMode ? "局域网浏览（AI 仅限本机）" : "本机回环安全模式";
    meta.textContent = `${modeTxt} · 项目规则 ${res.projectRulesCount || 0} · 个人偏好 ${res.userPreferencesCount || 0}`;
  }
  pre.textContent = res.prompt || "";
}

/* 0.1s Instant Local Deterministic Fix (No slow CLI wait!) */
export async function runQuickLocalFix(action) {
  const fig = getCurFig();
  if (!fig) return;
  await flushSyncScene(false);
  const res = await apiPost("/api/ai/quick", { figId: fig.id, action, selectedIds: APP.selectedIds });
  if (!res.ok) {
    showAiSummaryCard(humanError(res), [], true);
    showToast(humanError(res));
    return;
  }
  showAiSummaryCard(res.summary || "已完成", res.details || [], false);
  showToast(res.summary || "已完成");
}

export async function runInAppAi(instruction) {
  const fig = getCurFig();
  if (!fig) return;
  const txt = (instruction || document.getElementById("aiPromptInput")?.value || "").trim();
  if (!txt) { showToast("请先输入修改要求"); return; }

  await flushSyncScene(false);
  const box = document.getElementById("aiStreamBox");
  const logDet = document.getElementById("aiRawLogDetails");
  if (box) box.textContent = "已发送指令至本机助手...\n";
  if (logDet) logDet.classList.remove("is-hidden");
  setAiBusyUi(true, "本机 AI 正在读取画布并执行修改...");
  const res = await apiPost("/api/ai/run", { figId: fig.id, instruction: txt, selectedIds: APP.selectedIds });
  if (!res.ok) {
    setAiBusyUi(false);
    const msg = humanError(res, "启动 AI 失败");
    showAiSummaryCard(msg, [], true);
    showToast(msg);
  }
}

export async function cancelInAppAi() {
  const res = await apiPost("/api/ai/cancel", {});
  setAiBusyUi(false);
  showToast(res.cancelled ? "已停止 AI" : "当前无运行任务");
}

export function disconnectLiveEvents() {
  if (_eventSource) {
    _eventSource.close();
    _eventSource = null;
  }
}

export function connectLiveEvents() {
  disconnectLiveEvents();
  const es = new EventSource("/api/events");
  _eventSource = es;

  es.addEventListener("scene_update", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      if (d.actor === "ai" && d.scene) {
        if (d.figId === APP.figId) pushHistory(true);
        APP.scenes[d.figId] = d.scene;
        if (d.figId === APP.figId) { renderCanvas(); renderSidebar(); renderAiDrawerMeta(); }
        showToast(`AI 已更新：${d.note || "完成"}（Ctrl+Z 可撤回）`);
      }
    } catch (err) {
      console.warn("Malformed SSE scene_update:", err);
    }
  });
  es.addEventListener("ai_status", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      setAiBusyUi(Boolean(d.running), d.stage || "");
      if (d.stage) {
        const b = document.getElementById("aiStreamBox");
        if (b) { b.textContent += d.stage + "\n"; b.scrollTop = b.scrollHeight; }
      }
    } catch (err) {
      console.warn("Malformed SSE ai_status:", err);
    }
  });
  es.addEventListener("ai_stream", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      const b = document.getElementById("aiStreamBox");
      if (b) { b.textContent += d.text + "\n"; b.scrollTop = b.scrollHeight; }
    } catch (err) {
      console.warn("Malformed SSE ai_stream:", err);
    }
  });
  es.addEventListener("ai_done", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      setAiBusyUi(false);
      const reply = (d.reply || "").trim() || (d.ok ? "修改完成" : "已结束");
      showAiSummaryCard(d.ok ? "AI 修改完成" : (d.cancelled ? "已停止本次修改" : "AI 返回提示"), [reply.slice(0, 180)], !d.ok && !d.cancelled);
      const b = document.getElementById("aiStreamBox");
      if (b) { b.textContent += `\n${reply}`; b.scrollTop = b.scrollHeight; }
    } catch (err) {
      console.warn("Malformed SSE ai_done:", err);
    }
  });
  es.addEventListener("project_changed", () => _bootApp());
  es.onerror = () => {
    const st = document.getElementById("sbLiveStatus");
    if (st) st.textContent = "○ 重连中";
  };
  es.onopen = () => {
    const st = document.getElementById("sbLiveStatus");
    if (st) st.textContent = "● 已连接";
  };
}

export function dlBlob(blob, name) {
  const u = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = u; a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 1200);
}

export async function doExportFastPng() {
  const fig = getCurFig();
  if (!fig) return;
  const seq = nextSeq("fastPng");
  showToast("正在渲染高清 PNG...");
  await flushSyncScene(false);
  try {
    const r = await fetch("/api/export/fast_png", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ svg: serializeCleanSvg(), scale: 3.0 }),
    });
    if (!isLatestSeq("fastPng", seq)) return;
    if (!r.ok) {
      const err = await r.json().catch(() => ({ code: "ERR_EXPORT_FAILED" }));
      showToast(humanError(err, "高清 PNG 渲染失败"));
      return;
    }
    const blob = await r.blob();
    dlBlob(blob, `${fig.name}_高清.png`);
    showToast("已下载高清 PNG");
  } catch (err) {
    showToast(humanError({ code: "ERR_NETWORK" }));
  }
}

export async function doExportPublication(kind) {
  const fig = getCurFig();
  if (!fig) return;
  const seq = nextSeq("export");
  showToast(kind === "pptx" ? "正在生成原生 PPTX..." : "正在渲染 600 DPI 彩/灰稿...");
  await flushSyncScene(false);
  const svgStr = serializeCleanSvg();
  const res = await apiPost(kind === "pptx" ? "/api/export/pptx" : "/api/export/png", { figId: fig.id, svg: svgStr });
  if (!isLatestSeq("export", seq)) return;
  if (!res.ok) { showToast(humanError(res, "导出失败")); return; }
  APP.lastExportDir = res.pptxPath || res.pngPath || res.svgPath || "";
  openLearningReviewModal(kind === "pptx" ? "原生 PPTX 已生成" : "600 DPI 彩/灰稿已生成", res);
}

function handleModalFocusTrap(ev) {
  if (ev.key !== "Tab") return;
  const modal = document.getElementById("reviewModal");
  if (!modal || !modal.classList.contains("open")) return;
  const focusables = Array.from(modal.querySelectorAll('button:not(:disabled):not(.is-hidden), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled)'))
    .filter((el) => el.offsetParent !== null);
  if (!focusables.length) return;
  const first = focusables[0], last = focusables[focusables.length - 1];
  if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
}

export function isReviewModalOpen() {
  return Boolean(document.getElementById("reviewModal")?.classList.contains("open"));
}

export function closeLearningReviewModal() {
  const modal = document.getElementById("reviewModal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  modal.removeEventListener("keydown", handleModalFocusTrap);
  if (_modalReturnFocus && typeof _modalReturnFocus.focus === "function") _modalReturnFocus.focus();
  _modalReturnFocus = null;
}

export function openLearningReviewModal(title, exportRes = null) {
  _modalReturnFocus = document.activeElement;
  document.getElementById("reviewTitle").textContent = title;
  const body = document.getElementById("reviewBody");
  document.getElementById("btnOpenExportDir").classList.toggle("is-hidden", !exportRes);

  let html = "";
  if (exportRes) {
    const lines = [];
    if (exportRes.pngPath) lines.push(`600 DPI 彩稿：${exportRes.pngPath}`);
    if (exportRes.grayPath) lines.push(`600 DPI 灰度稿：${exportRes.grayPath}`);
    if (exportRes.pptxPath) lines.push(`原生可拆改 PPTX：${exportRes.pptxPath}（校验错误：${(exportRes.auditErrors || []).length}）`);
    if (exportRes.svgPath) lines.push(`矢量 SVG：${exportRes.svgPath}`);
    html += `<div class="export-result-box">${lines.map(escAttr).join("<br/>")}</div>`;
  }

  const lessons = (exportRes && exportRes.trace && exportRes.trace.lessons) || APP.lastLessons || [];
  APP.lastLessons = lessons;
  if (lessons.length) {
    lessons.forEach((ls, idx) => {
      const def = ls.suggestedTier || "project";
      html += `<div class="lesson-card" data-lidx="${idx}">
        <div class="l-cat">${escAttr(ls.category)}</div>
        <div class="l-txt">${escAttr(ls.summary)}</div>
        <div class="seg" data-lseg="${idx}">
          <button type="button" data-tier="skip">不记</button>
          <button type="button" data-tier="project" class="${def === "project" ? "active" : ""}">本项目</button>
          <button type="button" data-tier="user_pref" class="${def === "user_pref" ? "active" : ""}">个人偏好</button>
          <button type="button" data-tier="skill_proposal" class="${def === "skill_proposal" ? "active" : ""}">提报 Skill</button>
        </div>
      </div>`;
    });
  } else {
    html += `<div class="sec-sub">本次无新增重复规律，可直接关闭。</div>`;
  }

  body.innerHTML = html;
  body.querySelectorAll("[data-lseg]").forEach((seg) => {
    seg.querySelectorAll("button").forEach((b) => b.onclick = () => {
      seg.querySelectorAll("button").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
    });
  });

  const modal = document.getElementById("reviewModal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  modal.addEventListener("keydown", handleModalFocusTrap);
  requestAnimationFrame(() => {
    (document.getElementById("btnSaveLearn") || document.getElementById("btnCloseReview"))?.focus();
  });
}
