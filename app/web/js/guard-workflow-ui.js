/* Unified Contextual 4-Stage Workflow Workbench Strip & Inline Guard Switchboard (Operate-Mode) */

import { runInAppAi, runQuickLocalFix } from "/js/ai-copilot.js";
import { triggerAcademicSearch, triggerTopoMatch } from "/js/ai-ref-search.js";
import { getActiveAiStage, setActiveAiStage } from "/js/ai-workflow-cards.js";
import { autoArrangeProjectAssets, getProjectAssetsCache } from "/js/asset-pool-store.js";
import { openIconStudio } from "/js/icon-library.js";
import { openLayoutModal } from "/js/panel-composer.js";
import { triggerProjectAssetUploadPicker } from "/js/personal-assets-ui.js";
import { openSaveLibraryModal } from "/js/save-library-modal.js";
import { APP, apiGet, apiPost, escAttr, getCurFig, getScene, showToast } from "/js/state.js";
import { renderLiveRulers, updateVenueFontWarning } from "/js/studio-collab-ui.js";
import { renderCanvas } from "/js/svg-render.js";
import { openTemplateStudio } from "/js/template-studio.js";
import { setTool } from "/js/wps-commands.js";

const VENUE_SPECS = [
  { id: "nature_1col", label: "89mm", mm: 89 },
  { id: "nsfc_a4", label: "154mm", mm: 154 },
  { id: "nature_2col", label: "183mm", mm: 183 },
];
const VISION_OPTS = [["normal", "正常"], ["grayscale", "黑白"], ["deuteranopia", "绿弱"], ["protanopia", "红弱"]];
const GATE_RULE_ROWS = [
  ["structuralNesting", "封闭框 ≤ 1 层"],
  ["structuralLegibility", "最小字号 ≥ 5pt"],
  ["visualFidelity", "参考图保真 (仅复现生效)"],
];
const MODULE_ROWS = [
  ["guidedWorkflow", "四步阶段引导"],
  ["autoAvoidArrange", "智能摆位避让"],
  ["localSelectionOnly", "选中局部精修"],
];
const RULE_STATES = [["hard", "硬拦"], ["warn", "提示"], ["off", "关"]];
const DEFAULT_PRESETS = [
  {
    id: "free", label: "自由探索",
    rules: { structuralNesting: "off", structuralLegibility: "warn", structuralLineWidth: "off", visualFidelity: "off", structuralContainerArea: "off", singlePartOnly: true },
    modules: { guidedWorkflow: false, autoAvoidArrange: true, localSelectionOnly: true, autoCheckOnDraw: false },
  },
  {
    id: "journal_strict", label: "顶刊规范",
    rules: { structuralNesting: "hard", structuralLegibility: "hard", structuralLineWidth: "hard", visualFidelity: "warn", structuralContainerArea: "warn", singlePartOnly: true },
    modules: { guidedWorkflow: true, autoAvoidArrange: true, localSelectionOnly: true, autoCheckOnDraw: true },
  },
  {
    id: "repro_strict", label: "参考复现严检",
    rules: { structuralNesting: "hard", structuralLegibility: "hard", structuralLineWidth: "hard", visualFidelity: "hard", structuralContainerArea: "warn", singlePartOnly: true },
    modules: { guidedWorkflow: true, autoAvoidArrange: true, localSelectionOnly: true, autoCheckOnDraw: true },
  },
];

let _presets = DEFAULT_PRESETS.map((p) => ({ ...p, rules: { ...p.rules }, modules: { ...p.modules } }));
let _cfg = { preset: "journal_strict", rules: { ...DEFAULT_PRESETS[1].rules }, modules: { ...DEFAULT_PRESETS[1].modules }, columnSpec: "nsfc_a4" };
let _switchOpen = false;
let _inited = false;

function _normRule(v) {
  if (v === true || v === "block") return "hard";
  if (v === false) return "off";
  return ["hard", "warn", "off"].includes(String(v)) ? String(v) : "warn";
}

function _ingestServerConfig(res) {
  if (res?.presets) {
    const raw = Array.isArray(res.presets) ? res.presets : Object.entries(res.presets).map(([id, p]) => ({ id, ...(p || {}) }));
    if (raw.length >= 2) {
      _presets = raw.slice(0, 3).map((p, idx) => ({
        id: String(p.id || DEFAULT_PRESETS[idx]?.id || `p${idx}`),
        label: String(p.label || p.name || DEFAULT_PRESETS[idx]?.label || p.id),
        rules: { ...(DEFAULT_PRESETS[idx]?.rules || {}), ...(p.rules || {}) },
        modules: { ...(DEFAULT_PRESETS[idx]?.modules || {}), ...(p.modules || {}) },
      }));
    }
  }
  const c = res?.config;
  if (c && typeof c === "object") {
    const rules = { ..._cfg.rules };
    for (const [k, v] of Object.entries(c.rules || {})) {
      rules[k] = k === "singlePartOnly" ? Boolean(v && v !== "off") : _normRule(v);
    }
    _cfg = {
      preset: String(c.preset || _cfg.preset),
      rules,
      modules: { ..._cfg.modules, ...(c.modules || {}) },
      columnSpec: String(c.columnSpec || _cfg.columnSpec || "nsfc_a4"),
    };
    if (VENUE_SPECS.some((v) => v.id === _cfg.columnSpec)) APP.venueSpec = _cfg.columnSpec;
  }
  APP.guardConfig = _cfg;
}

function _presetLabel() {
  return _presets.find((p) => p.id === _cfg.preset)?.label || "自定义";
}

function _syncHudReadabilityGuard() {
  if (_cfg.rules.structuralLegibility === "off") {
    document.getElementById("btnFontPtWarn")?.classList.add("is-hidden");
    document.getElementById("fontWarnHudSep")?.classList.add("is-hidden");
  } else {
    updateVenueFontWarning();
  }
}

async function _persistGuardConfig(patchPayload) {
  APP.guardConfig = _cfg;
  window.dispatchEvent(new CustomEvent("sfs:guards-updated", { detail: { config: _cfg } }));
  _syncHudReadabilityGuard();
  renderGuardSwitchPanel();
  renderStageWorkbench();
  const res = await apiPost("/api/guards/config", patchPayload || _cfg);
  if (res?.ok && res.config) {
    _ingestServerConfig(res);
    _syncHudReadabilityGuard();
    renderGuardSwitchPanel();
    renderStageWorkbench();
  }
}

function _computeMinPrintPt() {
  const fig = getCurFig(), svg = document.getElementById("mainSvg");
  if (!fig || !svg) return { minPt: null };
  const spec = VENUE_SPECS.find((v) => v.id === (APP.venueSpec || "nsfc_a4")) || VENUE_SPECS[1];
  const ptPerPx = ((spec.mm / 25.4) * 72.0) / Math.max(320, Number(fig.width) || 900);
  let minPt = Infinity;
  svg.querySelectorAll("#contentLayer g.svg-atom").forEach((g) => {
    if (g.getAttribute("data-hidden") === "1") return;
    g.querySelectorAll("text").forEach((t) => {
      if (!(t.textContent || "").trim()) return;
      const fs = parseFloat(t.getAttribute("font-size") || getComputedStyle(t).fontSize || "12") || 12;
      if (fs * ptPerPx < minPt) minPt = fs * ptPerPx;
    });
  });
  return { minPt: Number.isFinite(minPt) ? minPt : null };
}

function _computeClosedBoxNestingDepth() {
  const fig = getCurFig();
  if (!fig) return 0;
  const sc = getScene(fig.id);
  const maxArea = Math.max(200, Number(fig.width) || 900) * Math.max(200, Number(fig.height) || 540) * 0.92;
  const frameShapes = new Set(["rect", "roundrect", "dashed_frame", "double_frame", "divider_frame", "header_card", "subroutine"]);
  const boxes = [];
  for (const it of (sc.addedItems || [])) {
    if (it.hidden || it.isPanelContainer || it.isPanelLabel || it.addType !== "shape" || !frameShapes.has(it.shapeType)) continue;
    if (it.strokeMode === "none" && it.fillMode === "none") continue;
    const bb = APP.bboxMap[it.id] || { x: Number(it.x) || 0, y: Number(it.y) || 0, width: Number(it.w) || 0, height: Number(it.h) || 0 };
    if (bb.width >= 54 && bb.height >= 34 && bb.width * bb.height <= maxArea) {
      boxes.push({ x: bb.x, y: bb.y, r: bb.x + bb.width, b: bb.y + bb.height, area: bb.width * bb.height });
    }
  }
  for (const blk of (fig.blocks || [])) {
    if (sc.blocks?.[blk.id]?.hidden || blk.kind !== "plate") continue;
    const bb = APP.bboxMap[blk.id];
    if (bb && bb.width >= 54 && bb.height >= 34 && bb.width * bb.height <= maxArea) {
      boxes.push({ x: bb.x, y: bb.y, r: bb.x + bb.width, b: bb.y + bb.height, area: bb.width * bb.height });
    }
  }
  if (!boxes.length) return 0;
  boxes.sort((a, b) => b.area - a.area);
  const depth = new Array(boxes.length).fill(1);
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (b.area < a.area * 0.92 && b.x >= a.x - 4 && b.y >= a.y - 4 && b.r <= a.r + 4 && b.b <= a.b + 4) {
        if (depth[i] + 1 > depth[j]) depth[j] = depth[i] + 1;
      }
    }
  }
  return Math.max(...depth);
}

export function renderGuardSwitchPanel() {
  const panel = document.getElementById("aiGuardSwitchPanel");
  const btn = document.getElementById("btnOpenGuardSwitches");
  if (!panel) return;
  panel.classList.toggle("is-hidden", !_switchOpen);
  btn?.classList.toggle("active", _switchOpen);
  btn?.setAttribute("aria-expanded", String(_switchOpen));
  if (!_switchOpen) return;

  panel.innerHTML = `
    <div class="gw-presets" role="group" aria-label="规则预设">
      ${_presets.map((p) => `<button type="button" class="gw-preset-btn ${_cfg.preset === p.id ? "active" : ""}" data-gw-preset="${escAttr(p.id)}">${escAttr(p.label)}</button>`).join("")}
    </div>
    <div class="gw-group">
      <div class="gw-group-title">质量与模块限制</div>
      ${GATE_RULE_ROWS.map(([key, label]) => {
        const cur = _normRule(_cfg.rules[key]);
        return `<div class="gw-row"><span class="gw-row-lbl">${escAttr(label)}</span><div class="gw-tri-seg" role="group" aria-label="${escAttr(label)}">${RULE_STATES.map(([id, lb]) => `<button type="button" class="gw-tri-btn ${cur === id ? `active is-${id}` : ""}" data-gw-rule="${key}" data-gw-val="${id}">${lb}</button>`).join("")}</div></div>`;
      }).join("")}
      <div class="gw-row"><span class="gw-row-lbl">单件禁整图保护</span><label class="sfs-switch"><input type="checkbox" data-gw-brule="singlePartOnly" ${_cfg.rules.singlePartOnly !== false ? "checked" : ""}/><span class="sfs-switch-track"></span></label></div>
    </div>
    <div class="gw-group">
      <div class="gw-group-title">协同工作流模块</div>
      ${MODULE_ROWS.map(([key, label]) => `<div class="gw-row"><span class="gw-row-lbl">${escAttr(label)}</span><label class="sfs-switch"><input type="checkbox" data-gw-mod="${key}" ${_cfg.modules[key] ? "checked" : ""}/><span class="sfs-switch-track"></span></label></div>`).join("")}
    </div>`;

  panel.querySelectorAll("[data-gw-preset]").forEach((b) => {
    b.onclick = () => {
      const p = _presets.find((x) => x.id === b.dataset.gwPreset);
      if (!p) return;
      _cfg = { ..._cfg, preset: p.id, rules: { ..._cfg.rules, ...p.rules }, modules: { ..._cfg.modules, ...p.modules } };
      _persistGuardConfig({ preset: p.id });
      showToast(`已切换规则预设：${p.label}`);
    };
  });
  panel.querySelectorAll("[data-gw-rule]").forEach((b) => {
    b.onclick = () => { _cfg = { ..._cfg, preset: "custom", rules: { ..._cfg.rules, [b.dataset.gwRule]: b.dataset.gwVal } }; _persistGuardConfig({ rules: _cfg.rules, modules: _cfg.modules }); };
  });
  panel.querySelectorAll("[data-gw-brule]").forEach((inp) => {
    inp.onchange = () => { _cfg = { ..._cfg, preset: "custom", rules: { ..._cfg.rules, [inp.dataset.gwBrule]: Boolean(inp.checked) } }; _persistGuardConfig({ rules: _cfg.rules, modules: _cfg.modules }); };
  });
  panel.querySelectorAll("[data-gw-mod]").forEach((inp) => {
    inp.onchange = () => { _cfg = { ..._cfg, preset: "custom", modules: { ..._cfg.modules, [inp.dataset.gwMod]: Boolean(inp.checked) } }; _persistGuardConfig({ rules: _cfg.rules, modules: _cfg.modules }); };
  });
}

function _bindCommonBench(host) {
  host.querySelector("#btnBenchOpenGuard")?.addEventListener("click", () => { _switchOpen = !_switchOpen; renderGuardSwitchPanel(); });
  host.querySelector("#btnClearLockedLayout")?.addEventListener("click", () => { APP.lockedLayoutName = ""; APP.lockedLayoutMeta = null; renderStageWorkbench(); });
}

export function renderStageWorkbench() {
  const host = document.getElementById("aiStageBench");
  if (!host) return;
  const stage = getActiveAiStage();
  const projAssets = getProjectAssetsCache();
  const projCnt = projAssets.length, selCnt = (APP.selectedIds || []).length;
  const lockedName = String(APP.lockedLayoutName || "").trim();
  const presetChip = `<button type="button" class="gw-status-chip" id="btnBenchOpenGuard">规则：${escAttr(_presetLabel())}</button>`;

  if (!_cfg.modules.guidedWorkflow || stage === "auto") {
    host.classList.add("is-minimal");
    host.innerHTML = `<div class="gw-min-bar">${presetChip}${lockedName ? `<span class="gw-lock-chip">框架：${escAttr(lockedName.slice(0, 14))}<button type="button" class="gw-chip-x" id="btnClearLockedLayout" aria-label="清除锁定框架">×</button></span>` : ""}</div>`;
    _bindCommonBench(host);
    return;
  }

  host.classList.remove("is-minimal");
  if (stage === "plan") {
    host.innerHTML = `<div class="gw-bench-hd"><strong>1. 先定框架与拓扑</strong>${presetChip}</div>
      ${lockedName ? `<div class="gw-bench-info">已定框架：<strong>${escAttr(lockedName)}</strong><button type="button" class="btn-sm btn-xs ai" id="btnBenchToRetrieve">去 2·选素材</button></div>` : ""}
      <div class="gw-bench-acts">
        <button type="button" class="btn-sm btn-xs" id="btnBenchTopo">拓扑版式</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchRefSearch">搜顶刊原图</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchTemplates">选模板起步</button>
      </div>`;
    _bindCommonBench(host);
    document.getElementById("btnBenchTopo")?.addEventListener("click", () => triggerTopoMatch());
    document.getElementById("btnBenchRefSearch")?.addEventListener("click", () => triggerAcademicSearch());
    document.getElementById("btnBenchTemplates")?.addEventListener("click", () => openTemplateStudio("all"));
    document.getElementById("btnBenchToRetrieve")?.addEventListener("click", () => setActiveAiStage("retrieve"));
    return;
  }

  if (stage === "retrieve") {
    host.innerHTML = `<div class="gw-bench-hd"><strong>2. 本项目已备素材 ${projCnt} 件</strong>${presetChip}</div>
      ${lockedName ? `<div class="gw-bench-info"><span class="gw-lbl">当前框架：</span><strong>${escAttr(lockedName)}</strong></div>` : ""}
      <div class="gw-bench-acts">
        <button type="button" class="btn-sm btn-xs" id="btnBenchRefSearch">搜顶刊原图</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchBio2829">生物医学 2829</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchPartGen">非生物件 / 单件生成</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchUpload">+ 上传素材</button>
      </div>
      ${projCnt > 0 ? `<button type="button" class="tb-btn ai-submit gw-full-cta" id="btnBenchPlaceToDraw">一键摆好 → 去 3·绘制</button>` : ""}`;
    _bindCommonBench(host);
    document.getElementById("btnBenchRefSearch")?.addEventListener("click", () => {
      const sp = document.getElementById("aiSearchPanel");
      const si = document.getElementById("aiSearchQueryInp");
      sp?.classList.remove("is-hidden");
      si?.focus();
      si?.select();
    });
    document.getElementById("btnBenchBio2829")?.addEventListener("click", () => openIconStudio({ mode: "sci_vector" }));
    document.getElementById("btnBenchPartGen")?.addEventListener("click", () => openIconStudio({ mode: "part_gen" }));
    document.getElementById("btnBenchUpload")?.addEventListener("click", () => triggerProjectAssetUploadPicker({ onDone: () => renderStageWorkbench() }));
    document.getElementById("btnBenchPlaceToDraw")?.addEventListener("click", async () => {
      const relayoutAll = !_cfg.modules.autoAvoidArrange;
      await autoArrangeProjectAssets(projAssets.slice(0, 6), { relayoutAll, addFlowArrows: !relayoutAll });
      setActiveAiStage("draw");
    });
    return;
  }

  if (stage === "draw") {
    host.innerHTML = `<div class="gw-bench-hd"><strong>3. 原生矢量分层绘制</strong>${presetChip}</div>
      <div class="gw-bench-info">已定框架：${escAttr(lockedName || "自由构图")} · 已备素材 ${projCnt} 件 · 已选 ${selCnt} 项</div>
      <div class="gw-bench-acts">
        <button type="button" class="btn-sm btn-xs" id="btnBenchStitch">多图拼版</button>
        <button type="button" class="btn-sm btn-xs" id="btnBenchRegion">框选局部改</button>
        <button type="button" class="btn-sm btn-xs ai" id="btnBenchToReview">去 4·自检</button>
      </div>`;
    _bindCommonBench(host);
    document.getElementById("btnBenchStitch")?.addEventListener("click", openLayoutModal);
    document.getElementById("btnBenchRegion")?.addEventListener("click", () => { setTool("ai_region"); showToast("在左侧画布拖出虚线框即可框选局部修改"); });
    document.getElementById("btnBenchToReview")?.addEventListener("click", () => setActiveAiStage("review"));
    return;
  }

  // Stage 4: Instant Live Deterministic Checks (Zero LLM Wait)
  const ovCnt = (APP.overlapPairs || []).length;
  const { minPt } = _computeMinPrintPt();
  const maxDepth = _computeClosedBoxNestingDepth();
  const curVenue = APP.venueSpec || "nsfc_a4";
  const curVision = APP.grayscale ? "grayscale" : (APP.visionMode || "normal");
  const hasRef = Boolean(APP.aiRefImagePath || APP.aiRefName);
  const legRule = _normRule(_cfg.rules.structuralLegibility);
  const nestRule = _normRule(_cfg.rules.structuralNesting);
  const fidRule = _normRule(_cfg.rules.visualFidelity);
  const fidLbl = { hard: "硬拦", warn: "提示", off: "已关" }[fidRule] || "提示";
  const ptOk = legRule === "off" || minPt == null || minPt >= 5.0;
  const nestOk = nestRule === "off" || maxDepth <= 1;

  host.innerHTML = `<div class="gw-bench-hd"><strong>4. 即时出版自检</strong>${presetChip}</div>
    <div class="gw-checks">
      <div class="gw-chk-row"><span>① 文字/矢量重叠</span><div class="row" style="gap:5px;"><span class="gw-badge ${ovCnt === 0 ? "is-ok" : "is-warn"}">${ovCnt === 0 ? "0 处通过" : `${ovCnt} 处重叠`}</span>${ovCnt > 0 ? `<button type="button" class="btn-sm btn-xs" id="btnBenchFixOv">散开重叠</button>` : ""}</div></div>
      <div class="gw-chk-row"><span>② 最小印刷字号</span><div class="row" style="gap:4px;"><span class="gw-badge ${ptOk ? "is-ok" : "is-warn"}">${minPt == null ? "无文字" : `${minPt.toFixed(1)}pt`}${legRule === "off" ? " (已关)" : ""}</span><div class="gw-mini-seg">${VENUE_SPECS.map((v) => `<button type="button" class="${curVenue === v.id ? "active" : ""}" data-gw-venue="${v.id}">${v.label}</button>`).join("")}</div></div></div>
      <div class="gw-chk-row"><span>③ 封闭边框嵌套</span><span class="gw-badge ${nestOk ? "is-ok" : "is-warn"}">${maxDepth === 0 ? "无嵌套" : `最大 ${maxDepth} 层`}${nestRule === "off" ? " (已关)" : (nestOk ? " ≤ 1层" : " 超上限")}</span></div>
      <div class="gw-chk-row"><span>④ 黑白 / 色盲校验</span><div class="gw-mini-seg">${VISION_OPTS.map(([id, lb]) => `<button type="button" class="${curVision === id ? "active" : ""}" data-gw-vis="${id}">${lb}</button>`).join("")}</div></div>
      <div class="gw-chk-row"><span>⑤ 参考图保真</span><span class="gw-badge ${hasRef && fidRule === "hard" ? "is-warn" : "is-ok"}">${hasRef ? `已绑参考图 · ${fidLbl}` : "无参考图 · 不误拦"}</span></div>
    </div>
    <div class="gw-bench-acts">
      <button type="button" class="btn-sm btn-xs" id="btnBenchSaveOpts">带选项保存</button>
      <button type="button" class="btn-sm btn-xs ai" id="btnBenchAiReview">让 AI 独立审稿</button>
    </div>`;

  _bindCommonBench(host);
  document.getElementById("btnBenchFixOv")?.addEventListener("click", () => runQuickLocalFix("fix_overlap"));
  host.querySelectorAll("[data-gw-venue]").forEach((b) => {
    b.onclick = () => {
      APP.venueSpec = b.dataset.gwVenue; _cfg.columnSpec = APP.venueSpec;
      document.querySelectorAll("#exportVenueSeg [data-venue]").forEach((x) => x.classList.toggle("active", x.dataset.venue === APP.venueSpec));
      _syncHudReadabilityGuard(); renderLiveRulers(); renderStageWorkbench();
    };
  });
  host.querySelectorAll("[data-gw-vis]").forEach((b) => {
    b.onclick = () => { APP.visionMode = b.dataset.gwVis; APP.grayscale = b.dataset.gwVis === "grayscale"; renderCanvas(); renderStageWorkbench(); };
  });
  document.getElementById("btnBenchSaveOpts")?.addEventListener("click", () => openSaveLibraryModal({ figId: APP.figId }));
  document.getElementById("btnBenchAiReview")?.addEventListener("click", () => {
    const inp = document.getElementById("aiPromptInput");
    if (inp) inp.value = "请以独立期刊审稿人视角核查当前画布构图层级、印刷可读性、封闭嵌套冗余与学术视觉清晰度，给出具体可落地的修订建议。";
    runInAppAi({ stage: "review" });
  });
}

export function initGuardWorkflowUi() {
  if (_inited) return;
  _inited = true;
  document.getElementById("btnOpenGuardSwitches")?.addEventListener("click", () => { _switchOpen = !_switchOpen; renderGuardSwitchPanel(); });
  window.addEventListener("sfs:ai-stage-changed", (ev) => {
    const st = ev?.detail?.stage || "";
    if (st === "plan" && _cfg.modules.guidedWorkflow) document.getElementById("aiSearchPanel")?.classList.remove("is-hidden");
    else if (st === "draw" || st === "review") {
      document.getElementById("aiSearchPanel")?.classList.add("is-hidden");
      if (_switchOpen) { _switchOpen = false; renderGuardSwitchPanel(); }
    }
    renderStageWorkbench();
  });
  ["sfs:ai-meta-updated", "sfs:project-assets-updated", "sfs:layout-locked", "sfs:ref-updated", "sfs:guards-updated"].forEach((evt) => {
    window.addEventListener(evt, () => renderStageWorkbench());
  });
  renderStageWorkbench();
  apiGet("/api/guards/config").then((res) => {
    if (res?.ok) { _ingestServerConfig(res); _syncHudReadabilityGuard(); renderGuardSwitchPanel(); renderStageWorkbench(); }
  }).catch((err) => { void err; });
}
