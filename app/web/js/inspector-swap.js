/* First-Class Same-Type Component & Style Swap Panel (Semantic Match, Zero Text/Layout Loss) */

import { CONNECTOR_STYLES, PLATE_STYLES, SHAPES_CATALOG } from "/js/catalogs.js";
import { openChartModal } from "/js/chart-modal.js";
import { BIOICON_CATALOG, ICON_CATALOG, buildBioiconInnerGroup, openIconStudio } from "/js/icon-library.js";
import { FULL_SHAPE_SECTIONS } from "/js/shapes-extended.js";
import { APP, commitChange, escAttr, findItem, getBc, getCurFig, pushHistory, showToast } from "/js/state.js";
import { getSlotCandidates, keyWhiteDataUri } from "/js/svg-shapes.js";
import { renderWordArtSwatchSvg, TEXTBOX_PRESETS, WORDART_PRESETS } from "/js/textbox-wordart.js";

let _onAskAiSwap = () => {};
export function registerSwapCallbacks(cbs) {
  if (cbs.onAskAiSwap) _onAskAiSwap = cbs.onAskAiSwap;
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

export function renderSameTypeSwapTab(body, fig) {
  if (!APP.selectedIds.length) {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>同类型精准互换</span><span class="sec-sub">保字保位</span></div>
        <p class="sec-sub">点选画布上任意元素，这里会自动筛选严格同类的候选样式或素材，一键替换且保留原有文字与位置。</p>
        <div class="swap-guide-list">
          <div class="swap-guide-card"><strong>3D 硬件与插图</strong><span>按槽位语义互换，支持去白底上传</span></div>
          <div class="swap-guide-card"><strong>矢量图标</strong><span>在 251 枚同分类图标中直接替换</span></div>
          <div class="swap-guide-card"><strong>形状与流程框</strong><span>同家族互换，保留内嵌文字与配色</span></div>
          <div class="swap-guide-card"><strong>文本框与标题</strong><span>一键切换横竖框、标注卡与学术标题</span></div>
          <div class="swap-guide-card"><strong>数据图表</strong><span>保持原数据切换 104 套顶刊与数模图型</span></div>
          <div class="swap-guide-card"><strong>连线与箭头</strong><span>端点不变，一键改直线、折线或曲线</span></div>
        </div>
      </div>`;
    return;
  }

  const id = APP.selectedIds[0];
  const it = findItem(id, fig);
  if (!it) return;
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
  const lbl = it.label || it.text || id;

  // 1a. Bioicons Colored Scientific Vector -> Same-category Bioicons swap
  if (it.isAdded && it.addType === "raw_svg" && it.bioId) {
    const sameCat = BIOICON_CATALOG.filter((x) => x.c === (it.bioCat || "ai")).slice(0, 12);
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>同类顶刊彩色科研插图互换</span><span class="sec-sub">${sameCat.length} 项</span></div>
        <div class="swap-grid">${sameCat.map((b) => `
          <button type="button" class="swap-card ${it.bioId === b.id ? "active" : ""}" data-swap-bio="${escAttr(b.id)}">
            <div class="swap-thumb"><svg viewBox="${escAttr(b.vb)}" aria-hidden="true">${String(b.b || "").replace(/__P__/g, `sw_${b.id}_`)}</svg></div>
            <div class="swap-lbl">${escAttr(b.n)}</div>
          </button>`).join("")}</div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnSwapOpenBioLib" style="flex:1;min-width:0;padding:0 6px;">全部矢量库</button>
          <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;min-width:0;padding:0 6px;">AI 生成插图</button>
        </div>
      </div>`;
    body.querySelectorAll("[data-swap-bio]").forEach((btn) => {
      btn.onclick = () => {
        const nb = BIOICON_CATALOG.find((x) => x.id === btn.dataset.swapBio);
        if (!nb) return;
        const uid = `bi_${Date.now().toString(36).slice(-5)}`;
        pushHistory();
        it.svgMarkup = `<g transform="translate(${Math.round(it.origX || it.x)},${Math.round(it.origY || it.y)})">${buildBioiconInnerGroup(nb, uid, it.w || 136, it.h || 112)}</g>`;
        it.bioId = nb.id; it.bioCat = nb.c; it.label = nb.n;
        commitChange();
        showToast(`已互换为彩色科研插图“${nb.n}”`);
      };
    });
    document.getElementById("btnSwapOpenBioLib")?.addEventListener("click", () => openIconStudio({ swapTargetId: it.id, mode: "bio" }));
    document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请为当前选中的科研插图“${lbl}”生成一个更贴合语义的纯矢量科研插图，保持原位置与比例。`));
    return;
  }

  // 1b. Catalog Vector Icon (Lucide / Legacy) -> Same-category icon swap
  if (it.isAdded && it.addType === "shape" && (String(it.shapeType || "").startsWith("lu_") || String(it.shapeType || "").startsWith("ic_"))) {
    const curIc = ICON_CATALOG.find((x) => x.id === it.shapeType);
    const sameCat = ICON_CATALOG.filter((x) => x.c === (curIc?.c || "featured")).slice(0, 16);
    const col = it.strokeHex || it.fillHex || "#18181b";
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>同分类矢量图标互换</span><span class="sec-sub">${sameCat.length} 枚</span></div>
        <div class="swap-ic-grid">${sameCat.map((ic) => `
          <button type="button" class="swap-ic-tile ${it.shapeType === ic.id ? "active" : ""}" data-swap-ic="${ic.id}">
            <svg viewBox="0 0 24 24" style="color:${col}" fill="none" stroke="${col}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${ic.p}</svg>
            <span>${escAttr(ic.n)}</span>
          </button>`).join("")}</div>
        <div class="row">
          <button type="button" class="btn-sm" id="btnSwapOpenIconLib" style="flex:1;min-width:0;padding:0 6px;">全部图标库</button>
          <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;min-width:0;padding:0 6px;">AI 生成图标</button>
        </div>
      </div>`;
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
    document.getElementById("btnSwapOpenIconLib")?.addEventListener("click", () => openIconStudio({ swapTargetId: it.id, mode: "lucide", category: curIc?.c, tint: col }));
    document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请为选中的图标“${lbl}”生成一个更贴合语义的同类型纯矢量图标，保持原位置与尺寸。`));
    return;
  }

  // 2. Added Shape -> Same shape family swap (preserving size, color, gradient, effects, inner text!)
  if (it.isAdded && it.addType === "shape") {
    const sec = findShapeSection(it.shapeType);
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>同家族形状互换（${escAttr(sec.name)}）</span><span class="sec-sub">保留文字与配色</span></div>
        <div class="pop-grid-4">${sec.items.slice(0, 24).map((s) => `
          <button type="button" class="pick-tile ${it.shapeType === s.id ? "active" : ""}" data-swap-sh="${s.id}">
            ${s.icon || shapeIconHtml(s.id)}
            <span>${escAttr(s.name)}</span>
          </button>`).join("")}</div>
        <button type="button" class="btn-sm ai btn-full" id="btnSwapAiGen">AI 按语义替换同类型图形</button>
      </div>`;
    body.querySelectorAll("[data-swap-sh]").forEach((b) => {
      b.onclick = () => {
        pushHistory();
        it.shapeType = b.dataset.swapSh;
        commitChange();
        showToast("已完成同类型形状互换（保留原有文字与颜色）");
      };
    });
    document.getElementById("btnSwapAiGen")?.addEventListener("click", () => _onAskAiSwap(`请将当前选中的形状“${lbl}”优化或替换为更贴合语义的同类型矢量组件，保留文字与尺寸。`));
    return;
  }

  // 3. Textbox / WordArt -> Swap between 6 Textbox templates & 12 WordArt styles (ZERO text loss!)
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
          bc.boxFill = c.boxFill ?? "";
          bc.boxStroke = c.boxStroke ?? "";
          bc.borderWidth = c.borderWidth ?? 1.2;
          bc.borderDash = c.borderDash || "none";
          bc.rx = c.rx ?? 6;
          bc.effect = c.effect || "none";
          bc.boldToggle = Boolean(c.bold);
          bc.textStrokeHex = "";
          bc.textStrokeWidth = 0;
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
          bc.wordArtId = wa.id;
          bc.colorHex = wa.fill;
          bc.boldToggle = true;
          bc.boxFill = wa.boxFill || "";
          bc.boxStroke = wa.boxStroke || "";
          bc.borderWidth = wa.boxStroke ? 1.2 : 0;
          bc.borderDash = "none";
          bc.rx = wa.rx ?? 6;
          bc.textStrokeHex = wa.stroke || "";
          bc.textStrokeWidth = wa.sw || 0;
          bc.effect = wa.effect || "none";
        }
        commitChange();
        showToast(`已套用学术标题“${wa.name}”`);
      };
    });
    return;
  }

  // 4. Connector -> Same-type connector style swap (preserves exact endpoints!)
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
        it.connStyle = c.id;
        it.strokeDash = c.dash || "none";
        it.startMarker = c.startM || "none";
        it.endMarker = c.endM || "arrow";
        commitChange();
        showToast(`已切换为“${c.name}”`);
      };
    });
    return;
  }

  // 5. Chart -> Re-open Chart Gallery to swap visualization type while keeping data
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

  // 6. Original 3D Asset / Plate / Module -> Strict Semantic Slot Candidates + Custom Upload + AI Semantic Swap
  const cands = getSlotCandidates(it);
  body.innerHTML = `
    <div class="sec">
      <div class="sec-hd"><span>同语义槽位素材互换</span><span class="sec-sub">精准匹配 ${cands.length} 项</span></div>
      ${cands.length ? `<div class="swap-grid">
        <button type="button" class="swap-card ${!bc?.assetId && !bc?.customAssetUri ? "active" : ""}" data-sw-orig="1">
          <div class="swap-thumb"><span class="sec-sub">保留原图</span></div>
          <div class="swap-lbl">原稿素材</div>
        </button>
        ${cands.map((c) => `
          <button type="button" class="swap-card ${bc?.assetId === c.id ? "active" : ""}" data-sw-aid="${escAttr(c.id)}">
            <div class="swap-thumb">${c.preview || (c.dataUri ? `<img src="${c.dataUri}" alt=""/>` : (c.svg || ""))}</div>
            <div class="swap-lbl">${escAttr(c.label || c.name || c.id)}</div>
          </button>`).join("")}
      </div>` : `<div class="sec-sub">当前模块暂无本地同槽位候选，可上传本地图片或让 AI 按语义生成</div>`}
      <div class="row">
        <button type="button" class="btn-sm" id="btnSwapUpload" style="flex:1;">本地换图（自动去白底）</button>
        <button type="button" class="btn-sm ai" id="btnSwapAiGen" style="flex:1;">AI 搜/生同型图</button>
      </div>
    </div>
    ${(it.kind === "plate" || it.kind === "module") ? `
      <div class="sec">
        <div class="sec-hd"><span>同类型底框风格互换</span></div>
        <div class="style-grid">${PLATE_STYLES.map((s) => `
          <button type="button" class="st-card ${(bc?.styleId || "keep") === s.id ? "active" : ""}" data-sw-pst="${s.id}">
            <div class="st-name">${s.name}</div>
          </button>`).join("")}</div>
      </div>` : ""}`;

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
  body.querySelectorAll("[data-sw-pst]").forEach((el) => {
    el.onclick = () => { if (!bc) return; pushHistory(); bc.styleId = el.dataset.swPst; commitChange(); };
  });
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
    _onAskAiSwap(`请为当前选中的“${lbl}”寻找或生成一张语义高度匹配、风格与整图一致的同类型替代图（保留原有文字与位置，避免遮挡）。`);
  });
}
