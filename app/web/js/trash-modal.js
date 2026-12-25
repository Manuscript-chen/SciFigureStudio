/* Reusable Confirmation Dialog, Figure Context Menu (Rename / Duplicate / Delete) & Trash Restore Modal */

import { APP, apiGet, apiPost, escAttr, humanError, showToast } from "/js/state.js";

let _confirmResolve = null;
let _trashCount = 0;
let _onRestoreCb = async () => {};

export function getTrashCount() {
  return _trashCount;
}

export function setTrashCount(n) {
  _trashCount = Math.max(0, Number(n) || 0);
  const badge = document.getElementById("trashCountBadge");
  if (badge) {
    badge.textContent = String(_trashCount);
    badge.classList.toggle("is-hidden", _trashCount <= 0);
  }
}

export function registerTrashCallbacks(cbs) {
  if (cbs.onRestore) _onRestoreCb = cbs.onRestore;
}

export async function refreshTrashCount() {
  const r = await apiGet("/api/figures/trash");
  if (r?.ok) setTrashCount(r.count ?? (r.items || []).length);
  return _trashCount;
}

export function isConfirmModalOpen() {
  return Boolean(document.getElementById("confirmModal")?.classList.contains("open"));
}

export function closeConfirmModal(accepted = false) {
  const m = document.getElementById("confirmModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
  const fn = _confirmResolve;
  _confirmResolve = null;
  if (fn) fn(Boolean(accepted));
}

export function openConfirmModal({ title = "确认操作", message = "", confirmText = "确认", cancelText = "取消", danger = true } = {}) {
  const m = document.getElementById("confirmModal");
  if (!m) return Promise.resolve(false);
  if (_confirmResolve) closeConfirmModal(false);
  const tEl = document.getElementById("confirmModalTitle");
  const bEl = document.getElementById("confirmModalBody");
  const okBtn = document.getElementById("btnConfirmOk");
  const noBtn = document.getElementById("btnConfirmCancel");
  if (tEl) tEl.textContent = title;
  if (bEl) bEl.textContent = message;
  if (okBtn) {
    okBtn.textContent = confirmText;
    okBtn.classList.toggle("danger", Boolean(danger));
    okBtn.classList.toggle("primary", !danger);
  }
  if (noBtn) noBtn.textContent = cancelText;
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  return new Promise((resolve) => {
    _confirmResolve = resolve;
    requestAnimationFrame(() => okBtn?.focus());
  });
}

export function isTrashModalOpen() {
  return Boolean(document.getElementById("trashModal")?.classList.contains("open"));
}

export function closeTrashModal() {
  const m = document.getElementById("trashModal");
  if (!m) return;
  m.classList.remove("open");
  m.setAttribute("aria-hidden", "true");
}

export async function restoreTrashById(trashId) {
  const res = await apiPost("/api/figures/restore", { trashId });
  if (!res.ok) {
    showToast(humanError(res, "恢复图稿失败"));
    return false;
  }
  setTrashCount(res.trashCount ?? Math.max(0, _trashCount - 1));
  await _onRestoreCb(res);
  showToast(`已恢复《${res.figure?.name || "图稿"}》`);
  return true;
}

export async function openTrashModal() {
  const m = document.getElementById("trashModal");
  const host = document.getElementById("trashModalBody");
  if (!m || !host) return;
  host.innerHTML = `<div class="sec-sub" style="padding:18px;text-align:center;">正在读取回收站...</div>`;
  m.classList.add("open");
  m.setAttribute("aria-hidden", "false");
  const res = await apiGet("/api/figures/trash");
  if (!res.ok) {
    host.innerHTML = `<div class="sec-sub" style="padding:18px;text-align:center;">${escAttr(humanError(res, "读取回收站失败"))}</div>`;
    return;
  }
  const items = res.items || [];
  setTrashCount(items.length);
  if (!items.length) {
    host.innerHTML = `<div class="trash-empty">回收站为空。删除的图稿会自动备份到这里，随时可恢复。</div>`;
    return;
  }
  host.innerHTML = `<div class="trash-list">${items.map((it) => `<div class="trash-row">
    <div class="trash-info">
      <strong>${escAttr(it.name || it.figId)}</strong>
      <span>${Math.round(it.width || 900)}×${Math.round(it.height || 540)} · 删除于 ${escAttr(it.deletedAt || "")}</span>
    </div>
    <button type="button" class="btn-sm btn-xs" data-restore-trash="${escAttr(it.trashId)}">恢复</button>
  </div>`).join("")}</div>`;
  host.querySelectorAll("[data-restore-trash]").forEach((btn) => {
    btn.onclick = async () => {
      btn.disabled = true;
      const ok = await restoreTrashById(btn.dataset.restoreTrash);
      if (ok) {
        if (isTrashModalOpen()) openTrashModal();
      } else {
        btn.disabled = false;
      }
    };
  });
}

export function openFigureActionMenu(clientX, clientY, figId, { onRename, onDuplicate, onSaveLib, onDelete }) {
  const menu = document.getElementById("ctxMenu");
  const fig = (APP.payload?.figures || []).find((f) => f.id === figId);
  if (!menu || !fig) return;
  menu.innerHTML = `
    <div class="ctx-sec-title">${escAttr(fig.name || "图稿")}</div>
    <button type="button" class="ctx-item" data-fact="rename"><span class="ctx-lbl">重命名</span></button>
    <button type="button" class="ctx-item" data-fact="duplicate"><span class="ctx-lbl">复制图稿</span></button>
    <button type="button" class="ctx-item" data-fact="save_lib"><span class="ctx-lbl">保存为我的模板</span></button>
    <div class="drop-sep"></div>
    <button type="button" class="ctx-item danger" data-fact="delete"><span class="ctx-lbl">删除</span></button>`;
  menu.style.left = `${Math.min(clientX, window.innerWidth - 190)}px`;
  menu.style.top = `${Math.min(clientY, window.innerHeight - 190)}px`;
  menu.classList.add("open");
  menu.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => {
    const r = menu.getBoundingClientRect();
    if (r.right > window.innerWidth - 8) menu.style.left = `${Math.max(8, window.innerWidth - r.width - 8)}px`;
    if (r.bottom > window.innerHeight - 8) menu.style.top = `${Math.max(8, window.innerHeight - r.height - 8)}px`;
  });
  menu.querySelectorAll("[data-fact]").forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      menu.classList.remove("open");
      menu.setAttribute("aria-hidden", "true");
      const act = btn.dataset.fact;
      if (act === "rename") onRename?.(figId);
      else if (act === "duplicate") onDuplicate?.(figId);
      else if (act === "save_lib") onSaveLib?.(figId);
      else if (act === "delete") onDelete?.(figId);
    };
  });
}

export function initTrashAndConfirmModals() {
  document.getElementById("btnCloseConfirm")?.addEventListener("click", () => closeConfirmModal(false));
  document.getElementById("btnConfirmCancel")?.addEventListener("click", () => closeConfirmModal(false));
  document.getElementById("btnConfirmOk")?.addEventListener("click", () => closeConfirmModal(true));
  document.getElementById("confirmModal")?.addEventListener("click", (e) => {
    if (e.target.id === "confirmModal") closeConfirmModal(false);
  });
  document.getElementById("btnCloseTrash")?.addEventListener("click", closeTrashModal);
  document.getElementById("btnTrashDone")?.addEventListener("click", closeTrashModal);
  document.getElementById("trashModal")?.addEventListener("click", (e) => {
    if (e.target.id === "trashModal") closeTrashModal();
  });
}
