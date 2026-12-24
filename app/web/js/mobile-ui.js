/* Mobile Companion PWA UI: Bottom Touch Dock, Collapsible Sheet, QR Pairing Modal & 6-Digit PIN Claim */

import { openChartModal } from "/js/chart-modal.js";
import { openContextMenu } from "/js/context-menu.js";
import { openIconStudio } from "/js/icon-library.js";
import { openMathModal } from "/js/math-modal.js";
import { getRemoteHost, setRemoteConnection, testAndConnectRemote } from "/js/offline-runtime.js";
import { APP, apiGet, apiPost, escAttr, findItem, getCurFig, humanError, showToast } from "/js/state.js";
import { openTemplateStudio } from "/js/template-studio.js";

let _cb = {
  togglePopover: () => {},
  closeAllPopovers: () => {},
  renderShapePicker: () => {},
  setTool: () => {},
  openInlineTextEditor: () => {},
  deleteSelected: () => {},
  fitViewport: () => {},
  bootApp: () => {},
};
let _pairReturnFocus = null;
let _lastPairUrl = "";

export function registerMobileUiCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

export function isMobileViewport() {
  return window.innerWidth <= 820;
}

export function isPairModalOpen() {
  return Boolean(document.getElementById("pairModal")?.classList.contains("open"));
}

export function registerPwaSupport() {
  if ("serviceWorker" in navigator && window.location.protocol.startsWith("http")) {
    navigator.serviceWorker.register("/sw.js").catch((err) => {
      console.warn("SW registration skipped:", err);
    });
  }
  window.addEventListener("beforeinstallprompt", (ev) => {
    ev.preventDefault();
    APP.mobileInstallPrompt = ev;
  });
}

export function setMobileSheetOpen(open) {
  APP.mobileSheetOpen = Boolean(open);
  const ws = document.getElementById("workspaceGrid");
  const toggleBtn = document.getElementById("btnMobileSheetToggle");
  const dockBtn = document.getElementById("mBtnSheet");
  ws?.classList.toggle("mobile-sheet-open", APP.mobileSheetOpen);
  toggleBtn?.setAttribute("aria-expanded", String(APP.mobileSheetOpen));
  dockBtn?.classList.toggle("active", APP.mobileSheetOpen);
  updateMobileSelectionBar();
  if (isMobileViewport()) {
    setTimeout(() => _cb.fitViewport(), 180);
  }
}

export function syncMobileDockTool() {
  document.querySelectorAll("[data-mtool]").forEach((b) => {
    b.classList.toggle("active", b.dataset.mtool === APP.tool);
  });
  document.getElementById("mBtnShape")?.classList.toggle("active", APP.tool === "shape");
  document.getElementById("mBtnConn")?.classList.toggle("active", APP.tool === "connector");
}

export function updateMobileSelectionBar() {
  const sum = document.getElementById("mobileSelSummary");
  const editBtn = document.getElementById("btnMobileEditText");
  const delBtn = document.getElementById("btnMobileDelete");
  if (!sum) return;

  const fig = getCurFig();
  if (!APP.selectedIds.length) {
    sum.textContent = APP.mobileSheetOpen ? "画布设置 · 点此收起" : "画布设置 · 上拉属性";
    editBtn?.classList.add("is-hidden");
    delBtn?.classList.add("is-hidden");
    return;
  }

  if (APP.selectedIds.length === 1) {
    const it = findItem(APP.selectedIds[0], fig);
    const title = (it?.label || it?.text || APP.selectedIds[0]).slice(0, 14);
    sum.textContent = `${title}${APP.mobileSheetOpen ? " · 收起" : " · 调属性"}`;
    const canEditText = Boolean(it && (it.kind === "text" || it.addType === "formula" || it.addType === "chart"));
    editBtn?.classList.toggle("is-hidden", !canEditText);
    if (editBtn && it) editBtn.textContent = it.addType === "formula" ? "改公式" : (it.addType === "chart" ? "改图表" : "改字");
  } else {
    sum.textContent = `已选 ${APP.selectedIds.length} 项${APP.mobileSheetOpen ? " · 收起" : " · 调属性"}`;
    editBtn?.classList.add("is-hidden");
  }
  delBtn?.classList.remove("is-hidden");
}

export function updateMobilePairBanner() {
  const card = document.getElementById("aiPairCard");
  const subbar = document.getElementById("aiSubbar");
  const boot = APP.boot;
  if (!boot) return;

  const needsPin = Boolean(boot.lanMode && !boot.isLoopback && !boot.aiAuthorized);
  card?.classList.toggle("is-hidden", !needsPin);

  if (subbar) {
    if (needsPin) {
      subbar.textContent = "未配对 · 输入电脑 6 位配对码解锁 AI";
    } else if (!boot.isLoopback && boot.mobilePaired) {
      subbar.textContent = boot.agyAvailable ? "已配对本机 AI · 零额外 API" : "已配对 · 可用瞬时快修工具";
    } else {
      subbar.textContent = boot.agyAvailable ? "本机助手就绪 · 零额外 API" : "离线模式 · 可用下方快捷工具或复制指令";
    }
  }

  // Handle redirect status query params (?paired=1 or ?pair_err=1) cleanly once
  const url = new URL(window.location.href);
  if (url.searchParams.has("paired")) {
    showToast("手机已配对本机 AI，可添加到主屏幕全屏使用");
    url.searchParams.delete("paired");
    window.history.replaceState({}, "", url.pathname + url.search);
  } else if (url.searchParams.has("pair_err")) {
    showToast("二维码已过期，请核对电脑最新二维码或 6 位配对码");
    url.searchParams.delete("pair_err");
    window.history.replaceState({}, "", url.pathname + url.search);
  }
}

export function closePairModal() {
  const m = document.getElementById("pairModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  if (_pairReturnFocus && typeof _pairReturnFocus.focus === "function") {
    _pairReturnFocus.focus();
  }
  _pairReturnFocus = null;
}

function renderPairModalBody(data) {
  const body = document.getElementById("pairModalBody");
  const rotBtn = document.getElementById("btnRotatePair");
  const copyBtn = document.getElementById("btnCopyPairUrl");
  if (!body) return;

  if (data.offlineApp) {
    _lastPairUrl = "";
    rotBtn?.classList.add("is-hidden");
    copyBtn?.classList.add("is-hidden");
    const curHost = data.remoteHost || getRemoteHost();
    body.innerHTML = `<div class="pair-off-card">
      <strong>${curHost ? "已连接电脑端（混合增强模式）" : "手机离线独立模式"}</strong>
      <p>${curHost
        ? `当前已连接到 <code>${escAttr(curHost)}</code>，可直接调用电脑端的 104 套 Python 图表、LaTeX 公式、AI 共绘与 600 DPI 和 PPTX 导出。`
        : "离线模式下已完整支持画布编辑、104 套顶刊模板、251 枚开源图库、91 种形状、文本框、同型互换与 SVG 和高清 PNG 导出。如需联动电脑端高级能力，在下方填入同一 Wi-Fi 下的电脑局域网地址即可。"}</p>
      <div class="col-gap" style="margin-top:10px">
        <input id="apkRemoteHostInput" class="inp" type="text" placeholder="例如 http://192.168.1.8:8788" value="${escAttr(curHost)}" />
        <input id="apkRemotePinInput" class="inp" type="text" inputmode="numeric" maxlength="6" placeholder="可选：电脑端 6 位配对码（用于解锁 AI）" />
        <div class="row-gap">
          <button type="button" class="btn btn-primary" id="btnApkConnectPc">测试并连接电脑</button>
          ${curHost ? '<button type="button" class="btn" id="btnApkDisconnectPc">切回离线独立模式</button>' : ""}
        </div>
      </div>
    </div>`;
    document.getElementById("btnApkConnectPc")?.addEventListener("click", async () => {
      const h = document.getElementById("apkRemoteHostInput")?.value || "";
      const p = document.getElementById("apkRemotePinInput")?.value || "";
      showToast("正在连接电脑端...");
      const res = await testAndConnectRemote(h, p);
      if (!res.ok) { showToast(res.error || "连接失败"); return; }
      showToast(res.partialPinError || "已连接电脑端，正在同步画布...");
      closePairModal();
      _cb.bootApp();
    });
    document.getElementById("btnApkDisconnectPc")?.addEventListener("click", () => {
      setRemoteConnection("", "");
      showToast("已切回手机离线独立模式");
      closePairModal();
      _cb.bootApp();
    });
    return;
  }

  if (!data.lanMode) {
    _lastPairUrl = "";
    rotBtn?.classList.add("is-hidden");
    copyBtn?.classList.add("is-hidden");
    body.innerHTML = `<div class="pair-off-card">
      <strong>当前为本机安全模式</strong>
      <p>默认仅允许本机桌面访问。需要手机或平板扫码同连时，点下方按钮即可即时开启，无需重启软件或单独运行脚本。</p>
      <div style="margin-top:12px;">
        <button type="button" class="tb-btn primary" id="btnEnableLanMode">一键开启局域网手机同连</button>
      </div>
    </div>`;
    document.getElementById("btnEnableLanMode")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      btn.textContent = "正在开启...";
      const res = await apiPost("/api/mobile/lan", { enabled: true });
      if (!res.ok) {
        btn.disabled = false;
        btn.textContent = "一键开启局域网手机同连";
        showToast(humanError(res, "开启局域网同连失败"));
        return;
      }
      showToast("已开启局域网手机同连，用手机扫码即可连接");
      renderPairModalBody(res);
    });
    return;
  }

  _lastPairUrl = data.pairUrl || data.lanUrl || "";
  rotBtn?.classList.remove("is-hidden");
  copyBtn?.classList.remove("is-hidden");
  const pin = String(data.pairPin || "000000");
  const spacedPin = `${pin.slice(0, 3)} ${pin.slice(3)}`;

  body.innerHTML = `<div class="pair-layout">
    <div class="pair-qr-box">${data.qrSvg || ""}</div>
    <div class="pair-info">
      <div class="pair-pin-label">6 位安全配对码</div>
      <div class="pair-pin-val">${escAttr(spacedPin)}</div>
      <div class="pair-url-line">${escAttr(data.lanUrl || "")}</div>
      <div class="pair-meta">已配对手机：<b>${data.pairedCount || 0}</b> 台 · 仅同 Wi-Fi 生效</div>
      <div class="pair-tips">手机扫码或装好 Android 版后填上方地址即可同步改图；用完可随时点下方按钮关闭局域网访问。</div>
      ${data.dynamicLan ? `<div style="margin-top:10px;"><button type="button" class="btn-sm" id="btnDisableLanMode">关闭局域网同连</button></div>` : ""}
    </div>
  </div>`;
  document.getElementById("btnDisableLanMode")?.addEventListener("click", async () => {
    const res = await apiPost("/api/mobile/lan", { enabled: false });
    if (res.ok) {
      showToast("已关闭局域网同连，恢复仅本机安全访问");
      renderPairModalBody(res);
    }
  });
}

export async function openPairModal() {
  const m = document.getElementById("pairModal");
  if (!m) return;
  _pairReturnFocus = document.activeElement;
  const res = await apiGet("/api/mobile/pairing");
  if (!res.ok) {
    showToast(humanError(res, "无法读取配对信息"));
    return;
  }
  renderPairModalBody(res);
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
}

export function initMobileUI() {
  registerPwaSupport();

  document.querySelectorAll("[data-mtool]").forEach((b) => {
    b.onclick = () => {
      _cb.closeAllPopovers();
      _cb.setTool(b.dataset.mtool);
      syncMobileDockTool();
      if (b.dataset.mtool !== "select" && APP.mobileSheetOpen) setMobileSheetOpen(false);
    };
  });

  document.getElementById("mBtnShape")?.addEventListener("click", (e) => {
    e.stopPropagation();
    _cb.renderShapePicker();
    _cb.togglePopover("shapeMenu", "btnShapeTool");
  });

  document.getElementById("mBtnIcon")?.addEventListener("click", () => {
    _cb.closeAllPopovers();
    openIconStudio();
  });

  document.getElementById("mBtnTpl")?.addEventListener("click", () => {
    _cb.closeAllPopovers();
    openTemplateStudio("all");
  });

  document.getElementById("mBtnConn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    _cb.togglePopover("connMenu", "btnConnTool");
  });

  document.getElementById("mBtnMath")?.addEventListener("click", () => {
    _cb.closeAllPopovers();
    openMathModal(null);
  });

  document.getElementById("mBtnChart")?.addEventListener("click", () => {
    _cb.closeAllPopovers();
    openChartModal(null);
  });

  document.getElementById("mBtnSheet")?.addEventListener("click", () => {
    _cb.closeAllPopovers();
    setMobileSheetOpen(!APP.mobileSheetOpen);
  });

  document.getElementById("btnMobileSheetToggle")?.addEventListener("click", () => {
    setMobileSheetOpen(!APP.mobileSheetOpen);
  });

  document.getElementById("btnMobileLayersPick")?.addEventListener("click", (e) => {
    e.stopPropagation();
    const fig = getCurFig();
    const selId = APP.selectedIds[0];
    const bb = selId ? APP.bboxMap[selId] : null;
    const svgPt = bb
      ? { x: bb.x + bb.width / 2, y: bb.y + bb.height / 2 }
      : { x: (fig?.width || 900) / 2, y: (fig?.height || 540) / 2 };
    openContextMenu(Math.round(window.innerWidth / 2 - 110), 72, svgPt);
  });

  document.getElementById("btnMobileEditText")?.addEventListener("click", () => {
    const it = findItem(APP.selectedIds[0]);
    if (!it) return;
    if (it.addType === "formula") openMathModal(it);
    else if (it.addType === "chart") openChartModal(it);
    else if (it.kind === "text") _cb.openInlineTextEditor(it);
  });

  document.getElementById("btnMobileDelete")?.addEventListener("click", () => _cb.deleteSelected());

  // Phone 6-digit PIN unlock inside AI drawer
  const pinInp = document.getElementById("mobilePinInput");
  const claimPin = async () => {
    const pin = (pinInp?.value || "").replace(/\D/g, "");
    if (pin.length !== 6) { showToast("请输入 6 位数字配对码"); return; }
    const res = await apiPost("/api/mobile/claim", { pin });
    if (!res.ok) { showToast(humanError(res, "配对失败")); return; }
    if (pinInp) pinInp.value = "";
    if (APP.boot) {
      APP.boot.mobilePaired = true;
      APP.boot.aiAuthorized = true;
    }
    updateMobilePairBanner();
    showToast("配对成功，已解锁本机 AI 助手");
  };
  document.getElementById("btnClaimPin")?.addEventListener("click", claimPin);
  pinInp?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") { ev.preventDefault(); claimPin(); }
  });

  // Desktop QR Pairing Modal events
  document.getElementById("btnClosePair")?.addEventListener("click", closePairModal);
  document.getElementById("btnPairDone")?.addEventListener("click", closePairModal);
  document.getElementById("pairModal")?.addEventListener("click", (e) => {
    if (e.target.id === "pairModal") closePairModal();
  });
  document.getElementById("btnCopyPairUrl")?.addEventListener("click", () => {
    if (!_lastPairUrl) return;
    navigator.clipboard?.writeText(_lastPairUrl).then(() => showToast("已复制手机配对链接"));
  });
  document.getElementById("btnRotatePair")?.addEventListener("click", async () => {
    const res = await apiPost("/api/mobile/revoke", {});
    if (!res.ok) { showToast(humanError(res)); return; }
    renderPairModalBody(res);
    showToast("已刷新配对码并断开旧设备");
  });
}
