/* In-App AI Copilot Drawer, Cancellation, Transparent Context Preview, SSE Sync & Publication Export */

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

export function setAiBusyUi(busy) {
  APP.aiRunning = Boolean(busy);
  document.getElementById("aiDot")?.classList.toggle("busy", APP.aiRunning);
  const runBtn = document.getElementById("btnRunInAppAi");
  const cancelBtn = document.getElementById("btnCancelAi");
  if (runBtn) runBtn.disabled = APP.aiRunning;
  if (cancelBtn) cancelBtn.classList.toggle("is-hidden", !APP.aiRunning);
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
      hint.textContent = `针对“${it?.label || it?.text || APP.selectedIds[0]}”下达指令`;
    } else if (APP.selectedIds.length > 1) {
      hint.textContent = `针对当前选中的 ${APP.selectedIds.length} 个元素下达指令`;
    } else {
      hint.textContent = "针对当前整张图下达指令";
    }
  }

  const hl = document.getElementById("aiHistoryList");
  if (hl) {
    const hist = (sc.aiHistory || []).slice(-5).reverse();
    hl.innerHTML = hist.length
      ? hist.map((h) => `<div class="hist-card"><div><b>${escAttr(h.note)}</b>（${h.opsCount} 项操作）</div><div class="h-meta">${escAttr(h.ts)}</div></div>`).join("")
      : `<div class="sec-sub">暂无 AI 修改记录，输入要求后点上方按钮即可看到画布实时变化。</div>`;
  }

  const ml = document.getElementById("aiMemoryList");
  const pr = APP.memories.projectRules || [];
  const up = APP.memories.userPreferences || [];
  const cnt = document.getElementById("memSummaryCount");
  if (cnt) cnt.textContent = `项目 ${pr.length} · 个人 ${up.length}`;
  if (ml) {
    const merged = [...pr.slice(-3).map((r) => `[项目] ${r.summary}`), ...up.slice(-2).map((r) => `[长期] ${r.summary}`)];
    ml.innerHTML = merged.length
      ? merged.map((t) => `<div class="hist-card">${escAttr(t)}</div>`).join("")
      : `<div class="sec-sub">导出成图后可以花 10 秒记下常用习惯，之后 AI 会自动沿用。</div>`;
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
  if (!res.ok) {
    pre.textContent = humanError(res, "无法加载上下文预览。");
    return;
  }
  if (meta) {
    const modeTxt = APP.boot?.lanMode ? "局域网浏览模式（AI 仍仅限本机执行）" : "本机回环安全模式";
    const cliTxt = APP.boot?.agyAvailable ? "本机 Antigravity 命令行已就绪" : "未找到本机命令行（可复制指令协同）";
    meta.textContent = `${modeTxt} · ${cliTxt} · 附带项目规则 ${res.projectRulesCount || 0} 条、个人偏好 ${res.userPreferencesCount || 0} 条`;
  }
  pre.textContent = res.prompt || "";
}

export async function runInAppAi(instruction) {
  const fig = getCurFig();
  if (!fig) return;
  const txt = (instruction || document.getElementById("aiPromptInput")?.value || "").trim();
  if (!txt) { showToast("请先写一句你想让 AI 怎么修改"); return; }

  await flushSyncScene(false);
  const box = document.getElementById("aiStreamBox");
  if (box) {
    box.classList.remove("is-hidden");
    box.textContent = "正在连接本机助手读取画布...\n";
  }
  setAiBusyUi(true);
  const res = await apiPost("/api/ai/run", { figId: fig.id, instruction: txt, selectedIds: APP.selectedIds });
  if (!res.ok) {
    setAiBusyUi(false);
    const msg = humanError(res, "启动 AI 失败");
    if (box) box.textContent += `\n提示：${msg}`;
    showToast(msg);
  }
}

export async function cancelInAppAi() {
  const res = await apiPost("/api/ai/cancel", {});
  setAiBusyUi(false);
  showToast(res.cancelled ? "已停止本次 AI 修改" : "当前没有正在运行的 AI 任务");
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
        showToast(`AI 已实时更新画布：${d.note || "完成"}（按 Ctrl+Z 可撤回）`);
      }
    } catch (err) {
      console.warn("Malformed SSE scene_update:", err);
    }
  });
  es.addEventListener("ai_status", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      setAiBusyUi(Boolean(d.running));
      if (d.stage) {
        const b = document.getElementById("aiStreamBox");
        if (b) { b.classList.remove("is-hidden"); b.textContent += d.stage + "\n"; b.scrollTop = b.scrollHeight; }
      }
    } catch (err) {
      console.warn("Malformed SSE ai_status:", err);
    }
  });
  es.addEventListener("ai_stream", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      const b = document.getElementById("aiStreamBox");
      if (b) { b.classList.remove("is-hidden"); b.textContent += d.text + "\n"; b.scrollTop = b.scrollHeight; }
    } catch (err) {
      console.warn("Malformed SSE ai_stream:", err);
    }
  });
  es.addEventListener("ai_done", (ev) => {
    try {
      const d = JSON.parse(ev.data);
      setAiBusyUi(false);
      const b = document.getElementById("aiStreamBox");
      if (b) {
        b.classList.remove("is-hidden");
        const prefix = d.ok ? "完成：" : (d.cancelled ? "已停止：" : "提示：");
        b.textContent += `\n${prefix}${d.reply || ""}`;
        b.scrollTop = b.scrollHeight;
      }
    } catch (err) {
      console.warn("Malformed SSE ai_done:", err);
    }
  });
  es.addEventListener("project_changed", () => _bootApp());
  es.onerror = () => {
    const st = document.getElementById("sbLiveStatus");
    if (st) st.textContent = "○ 正在重连本地协同服务...";
  };
  es.onopen = () => {
    const st = document.getElementById("sbLiveStatus");
    if (st) st.textContent = "● 实时协同已连接";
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

export async function doExportPublication(kind) {
  const fig = getCurFig();
  if (!fig) return;
  const seq = nextSeq("export");
  showToast(kind === "pptx" ? "正在生成原生可拆改 PPTX..." : "正在渲染 600 DPI 彩稿与灰度稿...");
  await flushSyncScene(false);
  const svgStr = serializeCleanSvg();
  const res = await apiPost(kind === "pptx" ? "/api/export/pptx" : "/api/export/png", { figId: fig.id, svg: svgStr });
  if (!isLatestSeq("export", seq)) return;
  if (!res.ok) {
    showToast(humanError(res, "导出未能完成"));
    return;
  }
  APP.lastExportDir = res.pptxPath || res.pngPath || res.svgPath || "";
  openLearningReviewModal(kind === "pptx" ? "原生可拆改 PPTX 已生成" : "600 DPI 出版彩稿和灰度稿已生成", res);
}

function handleModalFocusTrap(ev) {
  if (ev.key !== "Tab") return;
  const modal = document.getElementById("reviewModal");
  if (!modal || !modal.classList.contains("open")) return;
  const focusables = Array.from(modal.querySelectorAll('button:not(:disabled):not(.is-hidden), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'))
    .filter((el) => el.offsetParent !== null);
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (ev.shiftKey && document.activeElement === first) {
    ev.preventDefault();
    last.focus();
  } else if (!ev.shiftKey && document.activeElement === last) {
    ev.preventDefault();
    first.focus();
  }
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
  if (_modalReturnFocus && typeof _modalReturnFocus.focus === "function") {
    _modalReturnFocus.focus();
  }
  _modalReturnFocus = null;
}

export function openLearningReviewModal(title, exportRes = null) {
  _modalReturnFocus = document.activeElement;
  document.getElementById("reviewTitle").textContent = `${title} · 10 秒协作经验微复盘`;
  const body = document.getElementById("reviewBody");
  const openBtn = document.getElementById("btnOpenExportDir");
  openBtn.classList.toggle("is-hidden", !exportRes);

  let html = "";
  if (exportRes) {
    const lines = [];
    if (exportRes.pngPath) lines.push(`600 DPI 彩稿：${exportRes.pngPath}`);
    if (exportRes.grayPath) lines.push(`600 DPI 灰度稿：${exportRes.grayPath}`);
    if (exportRes.pptxPath) lines.push(`原生可拆改 PPTX：${exportRes.pptxPath}（校验错误：${(exportRes.auditErrors || []).length}）`);
    if (exportRes.svgPath) lines.push(`纯净矢量 SVG：${exportRes.svgPath}`);
    html += `<div class="export-result-box"><strong>本地出版文件已导出：</strong><br/>${lines.map(escAttr).join("<br/>")}</div>`;
  }

  const lessons = (exportRes && exportRes.trace && exportRes.trace.lessons) || APP.lastLessons || [];
  APP.lastLessons = lessons;
  if (lessons.length) {
    html += `<div style="font-size:12px;color:var(--ink-2);font-weight:600;margin-top:4px;">对比 AI 初稿和你的手修记录，整理出 ${lessons.length} 条可复用习惯，按需勾选保存位置：</div>`;
    lessons.forEach((ls, idx) => {
      const def = ls.suggestedTier || "project";
      html += `<div class="lesson-card" data-lidx="${idx}">
        <div class="l-cat">${escAttr(ls.category)}</div>
        <div class="l-txt">${escAttr(ls.summary)}</div>
        <div class="seg" data-lseg="${idx}">
          <button type="button" data-tier="skip">本次特例不记</button>
          <button type="button" data-tier="project" class="${def === "project" ? "active" : ""}">仅本项目记住</button>
          <button type="button" data-tier="user_pref" class="${def === "user_pref" ? "active" : ""}">长期个人偏好</button>
          <button type="button" data-tier="skill_proposal" class="${def === "skill_proposal" ? "active" : ""}">提报升级 Skill</button>
        </div>
      </div>`;
    });
  } else {
    html += `<div class="sec-sub" style="padding:10px 0;">本次没有新增的重复手修规律，可直接关闭继续改图。</div>`;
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
