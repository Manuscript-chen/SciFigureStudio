/* First-Class Same-Type Component & Style Swap Panel (Strict 3-Tier Order: ① 本项目素材 ② 通用科研高频件 ③ 严格同类内置素材) */

import { CONNECTOR_STYLES, PLATE_STYLES, SHAPES_CATALOG } from "/js/catalogs.js";
import { openChartModal } from "/js/chart-modal.js";
import { BIOICON_CATALOG, ICON_CATALOG, SPECIMEN_CATALOG, buildBioiconInnerGroup, openIconStudio } from "/js/icon-library.js";
import { bindProjectSwapTier, renderProjectSwapTierHtml } from "/js/personal-assets-ui.js";
import { FULL_SHAPE_SECTIONS } from "/js/shapes-extended.js";
import { APP, commitChange, escAttr, findItem, getBc, pushHistory, showToast } from "/js/state.js";
import { getSlotCandidates, keyWhiteDataUri } from "/js/svg-shapes.js";
import { renderWordArtSwatchSvg, TEXTBOX_PRESETS, WORDART_PRESETS } from "/js/textbox-wordart.js";

let _onAskAiSwap = () => {};
let _onOpenSaveModal = () => {};
let _genericBatch = 0;

export function registerSwapCallbacks(cbs) {
  if (cbs.onAskAiSwap) _onAskAiSwap = cbs.onAskAiSwap;
  if (cbs.onOpenSaveModal) _onOpenSaveModal = cbs.onOpenSaveModal;
}

function findShapeSection(shapeType) {
  for (const sec of FULL_SHAPE_SECTIONS) {
    if (sec.kind === "shape" && sec.items.some((x) => x.id === shapeType)) return sec;
  }
  return FULL_SHAPE_SECTIONS.find((s) => s.id === "basic") || FULL_SHAPE_SECTIONS[1];
}

function shapeIconHtml(shapeId) {
  for (const sec of FULL_SHAPE_SECTIONS) {
    const found = sec.items.find((x) => x.id === shapeId);
    if (found?.icon) return found.icon;
  }
  const cat = SHAPES_CATALOG.find((x) => x.id === shapeId);
  if (cat?.icon) return cat.icon;
  return `<svg viewBox="0 0 32 22"><rect x="5" y="4" width="22" height="14" rx="3" fill="#eef4ff" stroke="#1e56c5" stroke-width="1.4"/></svg>`;
}

function _applyVectorSwapPreserveBox(it, bc, picked) {
  const uid = `su_${Date.now().toString(36).slice(-5)}`;
  const vbStr = picked.vb || "0 0 100 100";
  const scoped = String(picked.b || "").replace(/__P__/g, `${uid}_`);
  pushHistory();
  if (it.isAdded) {
    const ow = Math.max(24, Number(it.w) || 110);
    const oh = Math.max(24, Number(it.h) || 100);
    const cx = (Number(it.x) || 0) + ow / 2;
    const cy = (Number(it.y) || 0) + oh / 2;
    const vb = vbStr.trim().split(/[\s,]+/).map(Number);
    const vw = Math.max(1, vb[2] || 100), vh = Math.max(1, vb[3] || 100);
    const scFit = Math.min(ow / vw, oh / vh);
    const nw = Math.max(24, Math.round(vw * scFit * 10) / 10);
    const nh = Math.max(24, Math.round(vh * scFit * 10) / 10);
    it.addType = "raw_svg";
    it.kind = "asset";
    it.shapeType = "";
    it.rawViewBox = vbStr;
    it.svgMarkup = scoped;
    it.bioId = picked.id;
    it.bioCat = picked.c;
    if (!it.text) it.label = picked.n;
    it.colorHex = "";
    it.fillHex = "";
    it.fillHex2 = "";
    it.fillMode = "";
    it.fillOpacity = null;
    it.strokeHex = "";
    it.strokeMode = "";
    it.strokeWidth = 0;
    it.x = Math.round((cx - nw / 2) * 10) / 10;
    it.y = Math.round((cy - nh / 2) * 10) / 10;
    it.origX = it.x;
    it.origY = it.y;
    it.w = nw;
    it.h = nh;
    it.origW = nw;
    it.origH = nh;
  } else if (bc) {
    const svgStr = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vbStr}">${scoped}</svg>`;
    bc.customAssetUri = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgStr)}`;
    bc.assetId = "";
    bc.assetName = picked.n;
  }
  commitChange();
  showToast(`已替换为“${picked.n}”（保位、保字、保比例）`);
}

function _buildUniversalTierHtml(it, bc, universalPool) {
  const cands = getSlotCandidates(it);
  const pageSize = 6;
  const pageStart = universalPool.length ? ((_genericBatch * pageSize) % universalPool.length) : 0;
  const slice = universalPool.length
    ? Array.from({ length: Math.min(pageSize, universalPool.length) }, (_, i) => universalPool[(pageStart + i) % universalPool.length])
    : [];
  return {
    cands,
    slice,
    html: `
      <div class="sec">
        <div class="sec-hd">
          <span>② 通用科研高频件</span>
          <button type="button" class="btn-sm btn-xs" id="btnSwapNextBatch">换一批</button>
        </div>
        ${cands.length ? `<div class="swap-grid" style="margin-bottom:6px;">
          <button type="button" class="swap-card ${!bc?.assetId && !bc?.customAssetUri ? "active" : ""}" data-sw-orig="1">
            <div class="swap-thumb"><span class="sec-sub">保留原图</span></div>
            <div class="swap-lbl">原稿素材</div>
          </button>
          ${cands.map((c) => `
            <button type="button" class="swap-card ${bc?.assetId === c.id ? "active" : ""}" data-sw-aid="${escAttr(c.id)}">
              <div class="swap-thumb">${c.preview || (c.dataUri ? `<img src="${c.dataUri}" alt=""/>` : (c.svg || ""))}</div>
              <div class="swap-lbl">${escAttr(c.label || c.name || c.id)}</div>
            </button>`).join("")}
        </div>` : ""}
        ${slice.length ? `<div class="swap-grid">
          ${slice.map((u) => `
            <button type="button" class="swap-card" data-sw-uni="${escAttr(u.id)}">
              <div class="swap-thumb"><svg viewBox="${escAttr(u.vb || "0 0 100 100")}" aria-hidden="true">${String(u.b || "").replace(/__P__/g, `su_${u.id}_`)}</svg></div>
              <div class="swap-lbl">${escAttr(u.n || u.id)}</div>
            </button>`).join("")}
        </div>` : `<div class="sec-sub">正在加载科研高频素材库...</div>`}
      </div>`,
  };
}

function _bindUniversalTier(body, it, bc, cands, universalPool, refreshSelf) {
  document.getElementById("btnSwapNextBatch")?.addEventListener("click", () => {
    _genericBatch += 1;
    refreshSelf();
  });
  body.querySelectorAll("[data-sw-uni]").forEach((btn) => {
    btn.onclick = () => {
      const picked = universalPool.find((x) => x.id === btn.dataset.swUni);
      if (picked) _applyVectorSwapPreserveBox(it, bc, picked);
    };
  });
  body.querySelector("[data-sw-orig]")?.addEventListener("click", () => {
    if (!bc) return;
    pushHistory(); bc.assetId = ""; bc.assetName = ""; bc.customAssetUri = ""; commitChange();
  });
  body.querySelectorAll("[data-sw-aid]").forEach((el) => {
    el.onclick = () => {
      if (!bc) return;
      const cand = cands.find((x) => x.id === el.dataset.swAid);
      pushHistory(); bc.assetId = el.dataset.swAid; bc.assetName = cand?.aname || cand?.label || cand?.name || ""; bc.customAssetUri = ""; commitChange();
      showToast(`已精准互换为“${cand?.label || cand?.name || "同型素材"}”`);
    };
  });
}

export function renderSameTypeSwapTab(body, fig) {
  const refreshSelf = () => renderSameTypeSwapTab(body, fig);
  const universalPool = [...SPECIMEN_CATALOG, ...BIOICON_CATALOG];

  if (!APP.selectedIds.length) {
    body.innerHTML = `
      ${renderProjectSwapTierHtml(fig, { isSwapMode: false })}
      <div class="sec">
        <div class="sec-hd"><span>同型互换说明</span><span class="sec-sub">点选元素激活</span></div>
        <p class="sec-sub">点选画布上任意图片、图标、形状、文本框、图表或连线，右侧将按“本项目与个人库 → 通用科研高频件 → 严格同类内置素材”三层列出替换项，保字、保位、保比例。</p>
        <button type="button" class="btn-sm btn-full" id="btnSwapSaveWholeFig">带选项保存（模板 / 素材）</button>
      </div>`;
    bindProjectSwapTier(body, fig, {
      swapTargetId: "",
      onRefresh: refreshSelf,
      onAskAiArrange: (prompt) => _onAskAiSwap(prompt, { stage: "draw" }),
      onOpenProjLib: () => openIconStudio({ mode: "used" }),
    });
    document.getElementById("btnSwapSaveWholeFig")?.addEventListener("click", () => _onOpenSaveModal({ figId: fig?.id }));
    return;
  }

  const id = APP.selectedIds[0];
  const it = findItem(id, fig);
  if (!it) return;
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
  const lbl = it.label || it.text || id;

  // Textbox / WordArt -> Strict text style swap (preserves text!)
  if (it.kind === "text") {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>文本框样式一键互换</span><span class="sec-sub">不丢原字</span></div>
        <div class="grid-2">${TEXTBOX_PRESETS.map((p) => `<button type="button" class="btn-sm" data-swap-tb="${p.id}">${escAttr(p.name)}</button>`).join("")}</div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>学术标题与徽章互换（12 款）</span></div>
        <div class="wa-grid">${WORDART_PRESETS.map((w) => `
          <button type="button" class="wa-card ${(it.wordArtId || bc?.wordArtId) === w.id ? "active" : ""}" data-swap-wa="${w.id}">
            ${renderWordArtSwatchSvg(w, "side")}
            <span class="wa-lbl">${w.name}</span>
          </button>`).join("")}</div>
      </div>`;
    body.querySelectorAll("[data-swap-tb]").forEach((b) => {
      b.onclick = () => {
        const pr = TEXTBOX_PRESETS.find((p) => p.id === b.dataset.swapTb);
        if (!pr) return;
        pushHistory();
        const c = pr.cfg;
        if (it.isAdded) {
          it.vertical = Boolean(c.vertical); it.boxFill = c.boxFill ?? ""; it.boxStroke = c.boxStroke ?? "";
          it.borderWidth = c.borderWidth ?? 1.2; it.borderDash = c.borderDash || "none";
          it.rx = c.rx ?? 5; it.padX = c.padX ?? 10; it.padY = c.padY ?? 7; it.effect = c.effect || "none";
          if (c.colorHex) it.colorHex = c.colorHex;
          it.wordArtFill2 = ""; it.wordArtId = "";
        } else if (bc) {
          bc.boxFill = c.boxFill ?? ""; bc.boxStroke = c.boxStroke ?? "";
          bc.borderWidth = c.borderWidth ?? 1.2; bc.borderDash = c.borderDash || "none";
          bc.rx = c.rx ?? 6; bc.effect = c.effect || "none"; bc.boldToggle = Boolean(c.bold);
          bc.textStrokeHex = ""; bc.textStrokeWidth = 0;
          if (c.colorHex) bc.colorHex = c.colorHex;
        }
        commitChange();
        showToast(`已切换为“${pr.name}”`);
      };
    });
    body.querySelectorAll("[data-swap-wa]").forEach((b) => {
      b.onclick = () => {
        const wa = WORDART_PRESETS.find((w) => w.id === b.dataset.swapWa);
        if (!wa) return;
        pushHistory();
        if (it.isAdded) {
          it.isWordArt = true; it.wordArtId = wa.id; it.colorHex = wa.fill; it.wordArtFill2 = wa.fill2 || "";
          it.textStrokeHex = wa.stroke || ""; it.textStrokeWidth = wa.sw || 0;
          it.boxFill = wa.boxFill || ""; it.boxStroke = wa.boxStroke || "";
          it.borderWidth = wa.boxStroke ? 1.1 : 0; it.rx = wa.rx ?? 6;
          it.effect = wa.effect || "none"; it.bold = true;
          if (wa.fs) it.fontSize = wa.fs;
        } else if (bc) {
          bc.wordArtId = wa.id; bc.colorHex = wa.fill; bc.boldToggle = true;
          bc.boxFill = wa.boxFill || ""; bc.boxStroke = wa.boxStroke || "";
          bc.borderWidth = wa.boxStroke ? 1.2 : 0; bc.borderDash = "none";
          bc.rx = wa.rx ?? 6; bc.textStrokeHex = wa.stroke || ""; bc.textStrokeWidth = wa.sw || 0;
          bc.effect = wa.effect || "none";
        }
        commitChange();
        showToast(`已套用学术标题“${wa.name}”`);
      };
    });
    return;
  }

  // Connector -> Strict connector style swap (preserves endpoints!)
  if (it.addType === "connector") {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>连线形态互换</span><span class="sec-sub">端点位置不变</span></div>
        <div class="pop-grid-2">${CONNECTOR_STYLES.map((c) => `
          <button type="button" class="pick-tile ${it.connStyle === c.id ? "active" : ""}" data-swap-conn="${c.id}">
            ${c.icon}<span>${escAttr(c.name)}</span>
          </button>`).join("")}</div>
      </div>`;
    body.querySelectorAll("[data-swap-conn]").forEach((b) => {
      b.onclick = () => {
        const c = CONNECTOR_STYLES.find((x) => x.id === b.dataset.swapConn);
        if (!c) return;
        pushHistory();
        it.connStyle = c.id; it.strokeDash = c.dash || "none";
        it.startMarker = c.startM || "none"; it.endMarker = c.endM || "arrow";
        commitChange();
        showToast(`已切换为“${c.name}”`);
      };
    });
    return;
  }

  // Chart -> Chart Gallery swap (preserves data!)
  if (it.addType === "chart") {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>图表形态互换</span></div>
        <p class="sec-sub">保留当前 CSV 数据，一键切到散点、气泡、柱图、折线、面积、箱线、小提琴、饼环、瀑布或漏斗图。</p>
        <button type="button" class="btn-sm active btn-full" id="btnSwapChart">打开 38 类图表画廊互换</button>
      </div>`;
    document.getElementById("btnSwapChart")?.addEventListener("click", () => openChartModal(it));
    return;
  }

  // ALL Visual / Icon / Shape / Image / RawSVG / Plate / Module Elements -> Strict 3-Tier Order!
  // ① 本项目素材  ② 通用科研高频件 (with 换一批)  ③ 严格同类内置素材
  const tier1Html = renderProjectSwapTierHtml(fig, { isSwapMode: true });
  const tier2 = _buildUniversalTierHtml(it, bc, universalPool);
  let tier3Html = "";
  let bindTier3 = () => {};

  const isLucideIcon = it.isAdded && it.addType === "shape" && (String(it.shapeType || "").startsWith("lu_") || String(it.shapeType || "").startsWith("ic_"));
  const isBioOrSpecimen = it.isAdded && it.addType === "raw_svg" && Boolean(it.bioId);
  const isPlainShape = it.isAdded && it.addType === "shape" && !isLucideIcon;

  if (isBioOrSpecimen) {
    const sameSpec = SPECIMEN_CATALOG.filter((x) => x.c === it.bioCat);
    const sameBio = BIOICON_CATALOG.filter((x) => x.c === (it.bioCat || "ai"));
    const sameCat = (sameSpec.length ? sameSpec : sameBio).slice(0, 12);
    tier3Html = `
      <div class="sec">
        <div class="sec-hd"><span>③ 严格同类内置素材</span><span class="sec-sub">${sameCat.length} 项</span></div>
        <div class="swap-grid">${sameCat.map((b) => `
          <button type="button" class="swap-card ${it.bioId === b.id ? "active" : ""}" data-swap-bio="${escAttr(b.id)}">
            <div class="swap-thumb"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${String(b.b || "").replace(/__P__/g, `sw_${b.id}_`)}</svg></div>
            <div class="swap-lbl">${escAttr(b.n)}</div>
          </button>`).join("")}</div>
        <div class="row" style="gap:6px;">
          <button type="button" class="btn-sm" id="btnSwapOpenLib" style="flex:1;min-width:0;padding:0 6px;">全部素材库</button>
          <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;min-width:0;padding:0 6px;">AI 搜/生同型图</button>
        </div>
      </div>`;
    bindTier3 = () => {
      body.querySelectorAll("[data-swap-bio]").forEach((btn) => {
        btn.onclick = () => {
          const nb = sameCat.find((x) => x.id === btn.dataset.swapBio);
          if (!nb) return;
          const uid = `bi_${Date.now().toString(36).slice(-5)}`;
          pushHistory();
          it.rawViewBox = nb.vb || "0 0 100 100";
          it.svgMarkup = buildBioiconInnerGroup(nb, uid, it.w || 120, it.h || 100);
          it.bioId = nb.id; it.bioCat = nb.c;
          if (!it.text) it.label = nb.n;
          commitChange();
          showToast(`已互换为“${nb.n}”`);
        };
      });
      document.getElementById("btnSwapOpenLib")?.addEventListener("click", () => openIconStudio({ swapTargetId: it.id, mode: "all_lib" }));
      document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请为当前选中的“${lbl}”寻找或生成一个风格一致的同类型矢量素材，保留原位置与比例。`));
    };
  } else if (isLucideIcon) {
    const curIc = ICON_CATALOG.find((x) => x.id === it.shapeType);
    const sameCat = ICON_CATALOG.filter((x) => x.c === (curIc?.c || "featured")).slice(0, 16);
    const col = it.strokeHex || it.fillHex || "#18181b";
    tier3Html = `
      <div class="sec">
        <div class="sec-hd"><span>③ 严格同类线性图标</span><span class="sec-sub">${sameCat.length} 枚</span></div>
        <div class="swap-ic-grid">${sameCat.map((ic) => `
          <button type="button" class="swap-ic-tile ${it.shapeType === ic.id ? "active" : ""}" data-swap-ic="${ic.id}">
            <svg viewBox="0 0 24 24" style="color:${col}" fill="none" stroke="${col}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
            <span>${escAttr(ic.n)}</span>
          </button>`).join("")}</div>
        <div class="row" style="gap:6px;">
          <button type="button" class="btn-sm" id="btnSwapOpenLib" style="flex:1;min-width:0;padding:0 6px;">全部图标库</button>
          <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;min-width:0;padding:0 6px;">AI 生成同型图标</button>
        </div>
      </div>`;
    bindTier3 = () => {
      body.querySelectorAll("[data-swap-ic]").forEach((b) => {
        b.onclick = () => {
          const nic = ICON_CATALOG.find((x) => x.id === b.dataset.swapIc);
          if (!nic) return;
          pushHistory();
          it.shapeType = nic.id; it.label = nic.n;
          commitChange();
          showToast(`已互换为“${nic.n}”`);
        };
      });
      document.getElementById("btnSwapOpenLib")?.addEventListener("click", () => openIconStudio({ swapTargetId: it.id, mode: "lucide", category: curIc?.c, tint: col }));
      document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请为选中的图标“${lbl}”生成一个更贴合语义的同类型纯矢量图标，保持原位置与尺寸。`));
    };
  } else if (isPlainShape) {
    const sec = findShapeSection(it.shapeType);
    tier3Html = `
      <div class="sec">
        <div class="sec-hd"><span>③ 严格同类形状（${escAttr(sec.name)}）</span><span class="sec-sub">保留文字与配色</span></div>
        <div class="pop-grid-4">${sec.items.slice(0, 20).map((s) => `
          <button type="button" class="pick-tile ${it.shapeType === s.id ? "active" : ""}" data-swap-sh="${s.id}">
            ${s.icon || shapeIconHtml(s.id)}
            <span>${escAttr(s.name)}</span>
          </button>`).join("")}</div>
        <button type="button" class="btn-sm ai btn-full" id="btnSwapAiGen">AI 按语义替换同类型图形</button>
      </div>`;
    bindTier3 = () => {
      body.querySelectorAll("[data-swap-sh]").forEach((b) => {
        b.onclick = () => {
          pushHistory();
          it.shapeType = b.dataset.swapSh;
          commitChange();
          showToast("已完成同类型形状互换（保留原有文字与颜色）");
        };
      });
      document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请将当前选中的形状“${lbl}”替换为更贴合语义的同类型矢量组件，保留文字与尺寸。`));
    };
  } else {
    // Original 3D Asset / Added Image / Generic raw_svg / Plate / Module
    tier3Html = `
      <div class="sec">
        <div class="sec-hd"><span>③ 严格同类内置与本地换图</span></div>
        ${(it.kind === "plate" || it.kind === "module") && bc ? `
          <div class="style-grid" style="margin-bottom:6px;">${PLATE_STYLES.map((s) => `
            <button type="button" class="st-card ${(bc?.styleId || "keep") === s.id ? "active" : ""}" data-sw-pst="${s.id}">
              <div class="st-name">${s.name}</div>
            </button>`).join("")}</div>` : ""}
        <div class="row" style="gap:6px;">
          <button type="button" class="btn-sm" id="btnSwapOpenLib" style="flex:1;min-width:0;padding:0 6px;">打开全部素材库</button>
          <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;min-width:0;padding:0 6px;">AI 搜/生同型图</button>
        </div>
        ${bc ? `<button type="button" class="btn-sm btn-full" id="btnSwapUpload" style="margin-top:6px;">本地换图（自动去白底）</button>` : ""}
      </div>`;
    bindTier3 = () => {
      body.querySelectorAll("[data-sw-pst]").forEach((el) => {
        el.onclick = () => { if (!bc) return; pushHistory(); bc.styleId = el.dataset.swPst; commitChange(); };
      });
      document.getElementById("btnSwapOpenLib")?.addEventListener("click", () => openIconStudio({ swapTargetId: it.id, mode: "all_lib" }));
      document.getElementById("btnSwapUpload")?.addEventListener("click", () => {
        const inp = document.getElementById("assetUploadInput");
        if (!inp || !bc) return;
        inp.onchange = async () => {
          const f = inp.files?.[0]; inp.value = "";
          if (!f) return;
          const reader = new FileReader();
          reader.onload = async () => {
            const clean = await keyWhiteDataUri(String(reader.result || ""));
            pushHistory(); bc.customAssetUri = clean; bc.assetId = ""; bc.assetName = f.name; commitChange();
            showToast("已替换并自动去除白底");
          };
          reader.readAsDataURL(f);
        };
        inp.click();
      });
      document.getElementById("btnSwapAiGen")?.addEventListener("click", () => {
        _onAskAiSwap(`请为当前选中的“${lbl}”寻找或生成一张语义匹配、风格与整图一致的同类型替代图（保留原有文字与位置，避免遮挡）。`);
      });
    };
  }

  body.innerHTML = tier1Html + tier2.html + tier3Html;
  bindProjectSwapTier(body, fig, {
    swapTargetId: it.id,
    onRefresh: refreshSelf,
    onAskAiArrange: (prompt) => _onAskAiSwap(prompt, { stage: "draw" }),
    onOpenProjLib: () => openIconStudio({ swapTargetId: it.id, mode: "used" }),
  });
  _bindUniversalTier(body, it, bc, tier2.cands, universalPool, refreshSelf);
  bindTier3();
}
