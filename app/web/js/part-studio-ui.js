/* High-Craft Single-Part Studio UI (Isolated Text-Free Part Generator + Offline 3D Part Renderer + 3x Ref Detail Slicer) */

import { addItemsToProjectAssets, fetchProjectAssets } from "/js/asset-pool-store.js";
import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { APP, apiGet, apiPost, commitChange, escAttr, getCurFig, getPal, getScene, humanError, pushHistory, showToast } from "/js/state.js";

const STYLE_PRESETS = [
  { id: "nature_editorial", name: "顶刊柔彩" },
  { id: "clean_isometric_3d", name: "干净 3D" },
  { id: "flat_scientific_vector", name: "科研矢量" },
  { id: "watercolor_editorial", name: "学术水彩" },
];

const PARAMETRIC_3D_PRESETS = [
  { id: "chip_stack", name: "3D 堆叠芯片", desc: "硅通孔 + 透明介电层" },
  { id: "optical_prism", name: "3D 光学棱镜", desc: "八面体磨砂玻璃 + 双波通道" },
  { id: "curved_pcb", name: "3D 柔性 PCB", desc: "S 型基底 + 金色蛇形走线" },
  { id: "sensor_cylinder", name: "3D 传感剖面", desc: "柱状光学镜组 + 探测环" },
  { id: "scaffold_lattice", name: "3D 多孔支架", desc: "空间晶格 + 细胞微球" },
];

const _ps = {
  sub: "single_part", // "single_part" | "render_3d"
  prompt: "",
  stylePreset: "nature_editorial",
  shadowMode: "preserve_soft",
  lockPalette: true,
  variant: 0,
  busy: false,
  lastPart: null,
  mode3d: "parametric", // "parametric" | "pdb"
  preset3d: "curved_pcb",
  pdbCode: "7PZB",
  pdbChains: "",
  pdbStyle: "ribbon_spheres",
  azim: 36,
  elev: 24,
  last3d: null,
};

function _currentPaletteLockHex() {
  const fig = getCurFig();
  const sc = fig ? getScene(fig.id) : null;
  const pal = getPal(sc?.paletteId || "nature_ink");
  return [pal.primary, pal.secondary, pal.accent].filter(Boolean).join(",");
}

async function _insertRenderedPartOntoCanvas(res, fallbackName, onInserted) {
  const fig = getCurFig();
  if (!fig || !res?.localPath) return;
  const aspect = Math.max(0.35, Math.min(2.6, (res.width || 240) / Math.max(1, res.height || 180)));
  const bw = aspect >= 1 ? 220 : Math.round(180 * aspect);
  const bh = aspect >= 1 ? Math.round(220 / aspect) : 180;
  const slot = findOpenCanvasSlot(bw, bh, fig);
  const label = String(fallbackName || "高精零件").slice(0, 26);

  pushHistory(false);
  const opRes = await apiPost("/api/ops", {
    figId: fig.id, actor: "human", entryPoint: "ui", note: `放入高精单件零件 ${label}`,
    ops: [{ op: "add_image", path: res.localPath, label, x: slot.x, y: slot.y, w: bw, h: bh, fit: "contain", frame_border: false, rx: 0 }],
  });
  if (opRes.ok) {
    const boot = await apiGet(`/api/inspect?fig=${encodeURIComponent(fig.id)}&versionOnly=1&includeScene=1`);
    if (boot.ok && boot.scene) APP.scenes[fig.id] = boot.scene;
    const nid = opRes.results?.[0]?.id;
    if (nid) APP.selectedIds = [nid];
    await addItemsToProjectAssets([{ sourcePath: res.localPath, name: label, kind: "image", source: "单件生成" }], { origin: "ai", silent: true });
    onInserted?.();
    commitChange();
    showToast(`已将“${label}”放到画布并收入本项目素材（可 Ctrl+Z 撤销）`);
  } else {
    showToast(humanError(opRes, "放到画布失败"));
  }
}

export function renderPartStudioTab({ tabsHost, gridHost, onInserted = () => {} }) {
  if (!tabsHost || !gridHost) return;
  tabsHost.innerHTML = `
    <button type="button" class="ic-tab ${_ps.sub === "single_part" ? "active" : ""}" data-pssub="single_part">单件无字零件生成 + 物理抠底</button>
    <button type="button" class="ic-tab ${_ps.sub === "render_3d" ? "active" : ""}" data-pssub="render_3d">离线 3D 结构渲染（工程件 / PDB）</button>`;
  tabsHost.querySelectorAll("[data-pssub]").forEach((b) => {
    b.onclick = () => {
      _ps.sub = b.dataset.pssub;
      renderPartStudioTab({ tabsHost, gridHost, onInserted });
    };
  });

  if (_ps.sub === "single_part") {
    const lp = _ps.lastPart;
    const audit = lp?.audit || null;
    const auditText = audit
      ? `白边率 ${(audit.whiteFringeRatio * 100).toFixed(2)}% · 边缘平滑 ${(audit.edgeSmoothness * 100).toFixed(0)}% · ${lp.width}×${lp.height}px`
      : "";
    const provMap = { gemini: "Gemini 图像生成", openai: "图像接口生成", agy: "本地模型生成", builtin_catalog: "内置高精件离线匹配", builtin_procedural: "程序化离线零件" };
    gridHost.innerHTML = `<div class="part-studio-wrap" style="grid-column:1/-1;">
      <div class="part-studio-note">仅生成单个无字独立视觉物体（严禁整图/多面板/数据图 AI 生图）；排版、连线、数据微图与全部标注均在画布原生可编辑。</div>
      <div class="row" style="gap:8px;">
        <input type="text" class="in-text" id="psPromptInp" value="${escAttr(_ps.prompt)}" placeholder="描述单个独立物体（如：七格洁净分装药盒、铝质边缘隐私主机、双目深度视觉相机）..." style="flex:1;" />
        <button type="button" class="tb-btn ai-submit" id="btnPsGenerate" ${_ps.busy ? "disabled" : ""}>${_ps.busy ? "生成抠底中..." : "生成单件零件"}</button>
      </div>
      <div class="part-studio-opts">
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <span class="sec-sub">画风</span>
          ${STYLE_PRESETS.map((s) => `<button type="button" class="ic-tab ${_ps.stylePreset === s.id ? "active" : ""}" data-psstyle="${s.id}">${s.name}</button>`).join("")}
        </div>
        <div class="row" style="gap:6px;flex-wrap:wrap;">
          <span class="sec-sub">透明抠底</span>
          <button type="button" class="ic-tab ${_ps.shadowMode === "preserve_soft" ? "active" : ""}" data-pssh="preserve_soft">保留柔和投影</button>
          <button type="button" class="ic-tab ${_ps.shadowMode === "remove" ? "active" : ""}" data-pssh="remove">纯净透明底</button>
          <button type="button" class="ic-tab ${_ps.lockPalette ? "active" : ""}" id="btnPsLockPal">${_ps.lockPalette ? "已锁当前画布配色" : "自由配色"}</button>
        </div>
      </div>
      ${lp ? `
        <div class="part-result-box">
          <div class="part-checker-stage">
            <img src="${escAttr(lp.previewUrl)}" alt="单件透明预览" />
          </div>
          <div class="part-result-meta">
            <div class="row" style="justify-content:space-between;gap:8px;flex-wrap:wrap;">
              <strong>${escAttr((lp.catalogItem?.name || _ps.prompt || "单件透明零件").slice(0, 28))}</strong>
              <span class="wf-pill">${escAttr(provMap[lp.provider] || lp.provider || "已完成")} · 方案 #${lp.variant + 1}</span>
            </div>
            <div class="sec-sub">${escAttr(auditText)}</div>
            ${lp.notice ? `<div class="sec-sub" style="color:var(--ink-2);">${escAttr(lp.notice)}</div>` : ""}
            <div class="row" style="gap:6px;flex-wrap:wrap;margin-top:4px;">
              <button type="button" class="tb-btn primary" id="btnPsInsert">放到画布</button>
              <button type="button" class="btn-sm" id="btnPsSaveProj">收入本项目素材</button>
              <button type="button" class="btn-sm" id="btnPsRegen">不满意 · 换一版</button>
              <button type="button" class="btn-sm" id="btnPsToggleSh">切换${_ps.shadowMode === "preserve_soft" ? "纯净透明" : "保留柔影"}</button>
            </div>
          </div>
        </div>` : `<div class="wps-empty-hint" style="padding:26px;">输入单个无字物体描述后点“生成单件零件”，系统将自动隔离白底、物理去白溢抠底，并支持一键“换一版”或“放到画布”。</div>`}
    </div>`;

    const pInp = document.getElementById("psPromptInp");
    pInp?.addEventListener("input", () => { _ps.prompt = pInp.value; });
    const runGen = async (nextVar) => {
      const q = (pInp?.value || _ps.prompt || "").trim();
      if (!q) { showToast("请先输入单个零件的画面描述"); pInp?.focus(); return; }
      _ps.prompt = q;
      _ps.variant = nextVar;
      _ps.busy = true;
      renderPartStudioTab({ tabsHost, gridHost, onInserted });
      try {
        const res = await apiPost("/api/assets/generate-part", {
          prompt: q,
          styleLock: _ps.lockPalette ? _currentPaletteLockHex() : "",
          stylePreset: _ps.stylePreset,
          shadowMode: _ps.shadowMode,
          feather: 1.0,
          trim: true,
          variant: nextVar,
        });
        if (!res.ok) {
          showToast(humanError(res, "生成单件零件失败"), { ms: 4200 });
          return;
        }
        _ps.lastPart = res;
      } finally {
        _ps.busy = false;
        renderPartStudioTab({ tabsHost, gridHost, onInserted });
      }
    };
    document.getElementById("btnPsGenerate")?.addEventListener("click", () => runGen(0));
    pInp?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); runGen(0); } });
    document.getElementById("btnPsRegen")?.addEventListener("click", () => runGen(_ps.variant + 1));
    document.getElementById("btnPsToggleSh")?.addEventListener("click", () => {
      _ps.shadowMode = _ps.shadowMode === "preserve_soft" ? "remove" : "preserve_soft";
      runGen(_ps.variant);
    });
    gridHost.querySelectorAll("[data-psstyle]").forEach((b) => { b.onclick = () => { _ps.stylePreset = b.dataset.psstyle; renderPartStudioTab({ tabsHost, gridHost, onInserted }); }; });
    gridHost.querySelectorAll("[data-pssh]").forEach((b) => { b.onclick = () => { _ps.shadowMode = b.dataset.pssh; renderPartStudioTab({ tabsHost, gridHost, onInserted }); }; });
    document.getElementById("btnPsLockPal")?.addEventListener("click", () => { _ps.lockPalette = !_ps.lockPalette; renderPartStudioTab({ tabsHost, gridHost, onInserted }); });
    document.getElementById("btnPsInsert")?.addEventListener("click", () => _insertRenderedPartOntoCanvas(_ps.lastPart, _ps.lastPart?.catalogItem?.name || _ps.prompt, onInserted));
    document.getElementById("btnPsSaveProj")?.addEventListener("click", async () => {
      if (!_ps.lastPart?.localPath) return;
      const nm = (_ps.lastPart.catalogItem?.name || _ps.prompt || "单件零件").slice(0, 28);
      const saved = await addItemsToProjectAssets([{ sourcePath: _ps.lastPart.localPath, name: nm, kind: "image", source: "单件生成" }], { origin: "ai" });
      if (saved.length) showToast(`已将“${nm}”收入本项目素材（所有画布与同型互换可用）`);
    });
    return;
  }

  // Sub-mode 2: Offline 3D Scientific Structure Renderer (Parametric Engineering + PDB Molecular)
  const r3 = _ps.last3d;
  gridHost.innerHTML = `<div class="part-studio-wrap" style="grid-column:1/-1;">
    <div class="row" style="gap:6px;flex-wrap:wrap;">
      <button type="button" class="ic-tab ${_ps.mode3d === "parametric" ? "active" : ""}" data-m3d="parametric">3D 工程/物理结构件</button>
      <button type="button" class="ic-tab ${_ps.mode3d === "pdb" ? "active" : ""}" data-m3d="pdb">3D 蛋白/分子结构 (PDB)</button>
      <span class="sec-sub" style="margin-left:auto;">2× 超采样离线光影 · 纯净透明底</span>
    </div>
    ${_ps.mode3d === "parametric" ? `
      <div class="part-3d-grid">
        ${PARAMETRIC_3D_PRESETS.map((pr) => `
          <button type="button" class="part-3d-card ${_ps.preset3d === pr.id ? "active" : ""}" data-p3d="${pr.id}">
            <strong>${pr.name}</strong>
            <span>${pr.desc}</span>
          </button>`).join("")}
      </div>` : `
      <div class="row" style="gap:8px;flex-wrap:wrap;">
        <input type="text" class="in-text" id="pdbCodeInp" value="${escAttr(_ps.pdbCode)}" placeholder="4位 PDB 编号（如 7PZB / 1CRN）或本地 .pdb 路径" style="flex:1;min-width:180px;" />
        <input type="text" class="in-text" id="pdbChainsInp" value="${escAttr(_ps.pdbChains)}" placeholder="链筛选（可选，如 A,B）" style="width:140px;" />
        <div class="seg">
          ${[["ribbon_spheres", "丝带+配体"], ["cartoon_tube", "管状"], ["spheres", "球棍"]].map(([k, lb]) => `<button type="button" class="${_ps.pdbStyle === k ? "active" : ""}" data-pdbst="${k}">${lb}</button>`).join("")}
        </div>
      </div>`}
    <div class="row" style="gap:12px;flex-wrap:wrap;">
      <div class="slider-row" style="flex:1;min-width:160px;"><label>方位角</label><input type="range" id="sl3dAzim" min="-180" max="180" value="${_ps.azim}"/><span class="val">${_ps.azim}°</span></div>
      <div class="slider-row" style="flex:1;min-width:160px;"><label>俯仰角</label><input type="range" id="sl3dElev" min="-60" max="80" value="${_ps.elev}"/><span class="val">${_ps.elev}°</span></div>
      <button type="button" class="tb-btn ai-submit" id="btnRunRender3d" ${_ps.busy ? "disabled" : ""}>${_ps.busy ? "3D 渲染中..." : "生成 3D 透明零件"}</button>
    </div>
    ${r3 ? `
      <div class="part-result-box">
        <div class="part-checker-stage"><img src="${escAttr(r3.previewUrl)}" alt="3D 结构预览" /></div>
        <div class="part-result-meta">
          <strong>${escAttr(_ps.mode3d === "pdb" ? `PDB ${_ps.pdbCode}` : (PARAMETRIC_3D_PRESETS.find((x) => x.id === _ps.preset3d)?.name || _ps.preset3d))}</strong>
          <div class="sec-sub">${r3.width}×${r3.height}px · 纯透明 RGBA</div>
          <div class="row" style="gap:6px;margin-top:6px;">
            <button type="button" class="tb-btn primary" id="btn3dInsert">放到画布</button>
            <button type="button" class="btn-sm" id="btn3dSaveProj">收入本项目素材</button>
          </div>
        </div>
      </div>` : `<div class="wps-empty-hint" style="padding:22px;">选择 3D 工程件预设或输入 PDB 编号后点“生成 3D 透明零件”，1 秒离线输出带光影的透明 PNG 零件。</div>`}
  </div>`;

  gridHost.querySelectorAll("[data-m3d]").forEach((b) => { b.onclick = () => { _ps.mode3d = b.dataset.m3d; renderPartStudioTab({ tabsHost, gridHost, onInserted }); }; });
  gridHost.querySelectorAll("[data-p3d]").forEach((b) => { b.onclick = () => { _ps.preset3d = b.dataset.p3d; renderPartStudioTab({ tabsHost, gridHost, onInserted }); }; });
  gridHost.querySelectorAll("[data-pdbst]").forEach((b) => { b.onclick = () => { _ps.pdbStyle = b.dataset.pdbst; renderPartStudioTab({ tabsHost, gridHost, onInserted }); }; });
  document.getElementById("pdbCodeInp")?.addEventListener("input", (e) => { _ps.pdbCode = e.target.value; });
  document.getElementById("pdbChainsInp")?.addEventListener("input", (e) => { _ps.pdbChains = e.target.value; });
  document.getElementById("sl3dAzim")?.addEventListener("input", (e) => { _ps.azim = Number(e.target.value); const v = e.target.parentElement?.querySelector(".val"); if (v) v.textContent = `${_ps.azim}°`; });
  document.getElementById("sl3dElev")?.addEventListener("input", (e) => { _ps.elev = Number(e.target.value); const v = e.target.parentElement?.querySelector(".val"); if (v) v.textContent = `${_ps.elev}°`; });
  document.getElementById("btnRunRender3d")?.addEventListener("click", async () => {
    _ps.busy = true;
    renderPartStudioTab({ tabsHost, gridHost, onInserted });
    try {
      const payload = _ps.mode3d === "pdb"
        ? { mode: "pdb", pdb: _ps.pdbCode.trim(), chains: _ps.pdbChains.trim(), style: _ps.pdbStyle, azim: _ps.azim, elev: _ps.elev }
        : { mode: "parametric", preset: _ps.preset3d, azim: _ps.azim, elev: _ps.elev };
      const res = await apiPost("/api/assets/render-3d", payload);
      if (!res.ok) { showToast(humanError(res, "3D 结构渲染失败"), { ms: 4000 }); return; }
      _ps.last3d = res;
    } finally {
      _ps.busy = false;
      renderPartStudioTab({ tabsHost, gridHost, onInserted });
    }
  });
  document.getElementById("btn3dInsert")?.addEventListener("click", () => {
    const nm = _ps.mode3d === "pdb" ? `PDB_${_ps.pdbCode}` : (PARAMETRIC_3D_PRESETS.find((x) => x.id === _ps.preset3d)?.name || "3D零件");
    _insertRenderedPartOntoCanvas(_ps.last3d, nm, onInserted);
  });
  document.getElementById("btn3dSaveProj")?.addEventListener("click", async () => {
    if (!_ps.last3d?.localPath) return;
    const nm = _ps.mode3d === "pdb" ? `PDB_${_ps.pdbCode}` : (PARAMETRIC_3D_PRESETS.find((x) => x.id === _ps.preset3d)?.name || "3D零件");
    const saved = await addItemsToProjectAssets([{ sourcePath: _ps.last3d.localPath, name: nm, kind: "image", source: "3D 渲染" }], { origin: "ai" });
    if (saved.length) showToast(`已将“${nm}”收入本项目素材`);
  });
}

/** 3x Local Reference Detail Slicer inside AI Drawer (#aiRefCropsHost). */
export async function runRefDetailCrop3x({ onAttachTile = () => {} } = {}) {
  const host = document.getElementById("aiRefCropsHost");
  if (!host) return;
  if (!APP.aiRefImagePath) { showToast("请先关联一张参考图"); return; }
  host.classList.remove("is-hidden");
  host.innerHTML = `<div class="sec-sub" style="padding:6px 4px;">正在将参考图按 2×2 网格放大 3× 切片，便于看清微观零件细节...</div>`;
  const res = await apiPost("/api/ai/crop-ref", { figId: APP.figId, path: APP.aiRefImagePath, grid: "2x2", scale: 3.0 });
  if (!res.ok || !(res.crops || []).length) {
    host.innerHTML = `<div class="sec-sub" style="padding:6px 4px;">${escAttr(humanError(res, "局部放大切片失败"))}</div>`;
    return;
  }
  const crops = res.crops;
  host.innerHTML = `
    <div class="row" style="justify-content:space-between;margin-bottom:4px;">
      <span class="sec-sub">参考图 3× 局部细节切片（先看清单件再精雕）</span>
      <button type="button" class="btn-sm btn-xs" id="btnCloseRefCrops">收起</button>
    </div>
    <div class="ai-ref-crop-grid">
      ${crops.map((c, idx) => `
        <button type="button" class="ai-ref-crop-tile" data-crop-idx="${idx}">
          <img src="${escAttr(c.previewUrl)}" alt="${escAttr(c.label)}" loading="lazy"/>
          <span>#${c.index} ${escAttr(c.label)}</span>
        </button>`).join("")}
    </div>`;
  document.getElementById("btnCloseRefCrops")?.addEventListener("click", () => host.classList.add("is-hidden"));
  host.querySelectorAll("[data-crop-idx]").forEach((b) => {
    b.onclick = async () => {
      const tile = crops[Number(b.dataset.cropIdx)];
      if (!tile?.outPath) return;
      await onAttachTile(tile);
    };
  });
}
