/* Shape, Connector & Textbox/Academic-Title Dock Popover Renderers */

import { SHAPES_CATALOG } from "/js/catalogs.js";
import { setMobileSheetOpen } from "/js/mobile-ui.js";
import { FULL_SHAPE_SECTIONS, SMARTART_PRESETS, insertSmartArt } from "/js/shapes-extended.js";
import { APP, escAttr, showToast } from "/js/state.js";
import { TEXTBOX_PRESETS, WORDART_PRESETS, insertTextboxPreset, insertWordArtPreset, renderWordArtSwatchSvg } from "/js/textbox-wordart.js";
import { setTool } from "/js/wps-commands.js";

let _shapeCatFilter = "all";
let _cb = { closeAllPopovers: () => {}, positionPopover: () => {} };

export function registerDockPopoverCallbacks(cbs) {
  _cb = { ..._cb, ...cbs };
}

function getShapeCellIcon(item) {
  if (item.icon) return item.icon;
  const found = SHAPES_CATALOG.find((x) => x.id === item.id);
  if (found?.icon) return found.icon.replace(/#2563eb/gi, "#334155").replace(/#eff6ff|#dbeafe|#bfdbfe|#93c5fd/gi, "#f1f5f9");
  return `<svg viewBox="0 0 32 22"><rect x="5" y="4" width="22" height="14" rx="2" fill="#f1f5f9" stroke="#334155" stroke-width="1.3"/></svg>`;
}

export function renderShapePicker() {
  const host = document.getElementById("shapeGalleryHost");
  const saHost = document.getElementById("smartArtHost");
  const pillsHost = document.getElementById("shapeCatPills");
  if (!host) return;

  if (pillsHost) {
    const cats = [{ id: "all", name: "全部" }, ...FULL_SHAPE_SECTIONS.map((s) => ({ id: s.name, name: s.name }))];
    pillsHost.innerHTML = cats.map((c) => `<button type="button" class="ic-tab ${_shapeCatFilter === c.id ? "active" : ""}" data-shcat="${escAttr(c.id)}">${escAttr(c.name)}</button>`).join("");
    pillsHost.querySelectorAll("[data-shcat]").forEach((b) => {
      b.onclick = (ev) => { ev.stopPropagation(); _shapeCatFilter = b.dataset.shcat; renderShapePicker(); };
    });
  }

  const q = (document.getElementById("shapeSearchInp")?.value || "").trim().toLowerCase();
  const visibleSections = FULL_SHAPE_SECTIONS.map((sec) => {
    if (_shapeCatFilter !== "all" && sec.name !== _shapeCatFilter) return null;
    const items = q ? sec.items.filter((it) => (it.name + " " + it.id + " " + sec.name).toLowerCase().includes(q)) : sec.items;
    return items.length ? { ...sec, items } : null;
  }).filter(Boolean);

  host.innerHTML = visibleSections.length
    ? visibleSections.map((sec) => `
      <div class="sh-sec">
        <div class="sh-sec-title">${escAttr(sec.name)}（${sec.items.length}）</div>
        <div class="sh-dense-grid">
          ${sec.items.map((it) => `<button type="button" class="sh-cell ${sec.kind === "shape" && APP.activeShape === it.id ? "active" : ""}" data-shkind="${sec.kind}" data-shid="${escAttr(it.id)}" aria-label="${escAttr(it.name)}">
            ${getShapeCellIcon(it)}
            <span class="sh-cell-lbl">${escAttr(it.name)}</span>
          </button>`).join("")}
        </div>
      </div>`).join("")
    : `<div class="sec-sub" style="padding:18px;text-align:center;">未找到匹配形状，换个关键词试试</div>`;

  host.querySelectorAll(".sh-cell").forEach((b) => {
    b.onclick = () => {
      const kind = b.dataset.shkind, id = b.dataset.shid;
      const lbl = b.getAttribute("aria-label") || "形状";
      _cb.closeAllPopovers();
      if (APP.mobileSheetOpen) setMobileSheetOpen(false);
      if (kind === "connector") {
        const sec = FULL_SHAPE_SECTIONS[0];
        const cObj = sec.items.find((x) => x.id === id) || {};
        const baseConn = cObj.conn || "straight";
        APP.activeConn = baseConn;
        APP.activeConnCfg = {
          conn: baseConn === "bi_arrow" || baseConn === "dashed_arrow" ? "straight" : baseConn,
          startM: cObj.startM || (baseConn === "bi_arrow" ? "arrow" : "none"),
          endM: cObj.endM ?? "arrow",
          dash: cObj.dash || (baseConn === "dashed_arrow" ? "6,4" : "none"),
          name: cObj.name || lbl,
        };
        setTool("connector");
        showToast(`已选“${APP.activeConnCfg.name}”，在画布拖拽绘制`);
      } else {
        APP.activeShape = id;
        setTool("shape");
        showToast(`已选“${lbl}”，点击或拖拽画布绘制`);
      }
    };
  });

  if (saHost) {
    const saItems = q ? SMARTART_PRESETS.filter((p) => (p.name + " 智能图形 结构").toLowerCase().includes(q)) : SMARTART_PRESETS;
    saHost.classList.toggle("is-hidden", !saItems.length);
    saHost.innerHTML = `<div class="sa-hd">智能图形（一键生成可拆改结构）</div>
      <div class="sa-grid">${saItems.map((p) => `<button type="button" class="sa-btn" data-sa="${p.id}">${p.icon}<span>${p.name}</span></button>`).join("")}</div>`;
    saHost.querySelectorAll("[data-sa]").forEach((b) => {
      b.onclick = () => { _cb.closeAllPopovers(); insertSmartArt(b.dataset.sa); };
    });
  }
  const shapeMenuEl = document.getElementById("shapeMenu");
  const shapeBtnEl = document.getElementById("btnShapeTool");
  if (shapeMenuEl?.classList.contains("open") && shapeBtnEl) {
    requestAnimationFrame(() => _cb.positionPopover(shapeMenuEl, shapeBtnEl, true));
  }
}

export function renderTextboxDropdown() {
  const tbHost = document.getElementById("textboxPresetGrid");
  const waHost = document.getElementById("wordArtPresetGrid");
  if (tbHost) {
    tbHost.innerHTML = TEXTBOX_PRESETS.map((p) => `<button type="button" class="tb-preset-card" data-ins-tb="${p.id}"><strong>${escAttr(p.name)}</strong><span>${escAttr(p.desc)}</span></button>`).join("");
    tbHost.querySelectorAll("[data-ins-tb]").forEach((b) => {
      b.onclick = () => { _cb.closeAllPopovers(); insertTextboxPreset(b.dataset.insTb); };
    });
  }
  if (waHost) {
    waHost.innerHTML = WORDART_PRESETS.map((w) => `<button type="button" class="wa-card" data-ins-wa="${w.id}">
      ${renderWordArtSwatchSvg(w, "drop")}
      <span class="wa-lbl">${escAttr(w.name)}</span>
    </button>`).join("");
    waHost.querySelectorAll("[data-ins-wa]").forEach((b) => {
      b.onclick = () => { _cb.closeAllPopovers(); insertWordArtPreset(b.dataset.insWa); };
    });
  }
}
