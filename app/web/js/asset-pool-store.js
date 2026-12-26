/* Unified Project-Level Asset Pool Store (Persisted in <project_dir>/editable/project_assets, shared across ALL figures) */

import { findOpenCanvasSlot } from "/js/canvas-placement.js";
import { keyWhiteFeathered } from "/js/specimen-tools.js";
import {
  APP, apiGet, apiPost, commitChange, findItem, getBc, getCurFig, getScene,
  humanError, pushHistory, showToast,
} from "/js/state.js";

let _projectAssets = [];
let _personalAssets = [];
let _loaded = false;
let _personalLoaded = false;
let _loadedProjectDir = "";

function _extractItems(r) {
  if (Array.isArray(r?.items)) return r.items;
  if (Array.isArray(r?.assets)) return r.assets;
  return [];
}

function _notifyUpdated(detail = {}) {
  window.dispatchEvent(new CustomEvent("sfs:project-assets-updated", { detail }));
}

export function getProjectAssetsCache() {
  return _projectAssets;
}

export function getPersonalAssetsCache() {
  return _personalAssets;
}

export function invalidateProjectAssetsCache() {
  _loaded = false;
  _personalLoaded = false;
  _loadedProjectDir = "";
}

export async function fetchProjectAssets(force = false) {
  const curProj = String(APP.boot?.projectDir || "");
  if (_loaded && !force && (!curProj || _loadedProjectDir === curProj)) {
    return _projectAssets;
  }
  const r = await apiGet("/api/assets/project?scope=all");
  if (r.ok) {
    const raw = _extractItems(r);
    _projectAssets = raw.filter((x) => x && x.scope !== "personal");
    const pers = raw.filter((x) => x && x.scope === "personal");
    if (pers.length || r.personalCount === 0 || force) {
      _personalAssets = pers;
      _personalLoaded = true;
    }
    _loaded = true;
    _loadedProjectDir = String(r.projectDir || curProj);
  }
  return _projectAssets;
}

export async function fetchPersonalAssets(force = false) {
  if (_personalLoaded && !force) return _personalAssets;
  const r = await apiGet("/api/assets/project?scope=personal");
  if (r.ok) {
    _personalAssets = _extractItems(r).map((x) => ({ ...x, scope: "personal" }));
    _personalLoaded = true;
  }
  return _personalAssets;
}

export async function addItemsToProjectAssets(items, { origin = "ai", scope = "project", silent = false } = {}) {
  const list = Array.isArray(items) ? items.filter(Boolean) : (items ? [items] : []);
  if (!list.length) return [];
  const r = await apiPost("/api/assets/project", { items: list, origin, scope });
  if (r.ok) {
    await fetchProjectAssets(true);
    _notifyUpdated({ count: r.savedCount || list.length, origin, scope });
    return r.saved || (r.asset ? [r.asset] : []);
  }
  if (!silent) showToast(humanError(r, "收入素材库失败"));
  return [];
}

export async function saveComponentToAssetLibrary({
  name, svgMarkup = "", viewBox = "", kind = "svg", scope = "project", tags = "", source = "画布组件",
} = {}) {
  const r = await apiPost("/api/assets/project", {
    name, svgMarkup, viewBox, kind, scope, tags, source, origin: "canvas",
  });
  if (!r.ok) {
    showToast(humanError(r, "保存可复用素材失败"));
    return null;
  }
  await fetchProjectAssets(true);
  if (scope === "personal") await fetchPersonalAssets(true);
  _notifyUpdated({ count: 1, origin: "canvas", scope });
  return r.asset || r.saved?.[0] || { ok: true, name, scope };
}

export async function promoteAssetToPersonal(asset) {
  if (!asset) return false;
  let full = asset;
  if (asset.id && !asset.svgMarkup && asset.kind === "svg") {
    const rFull = await apiGet(`/api/assets/project?id=${encodeURIComponent(asset.id)}&scope=${encodeURIComponent(asset.scope || "project")}`);
    if (rFull.ok && rFull.asset) full = { ...asset, ...rFull.asset };
  }
  const payload = {
    scope: "personal",
    name: full.name || "个人素材",
    kind: full.kind || "image",
    source: full.source || "跨项目收藏",
    origin: "personal",
  };
  if (full.kind === "svg" && full.svgMarkup) {
    payload.svgMarkup = full.svgMarkup;
    payload.viewBox = full.viewBox || "0 0 120 120";
  } else if (full.localPath) {
    payload.sourcePath = full.localPath;
  } else if (full.assetId) {
    payload.assetId = full.assetId;
    payload.sourceLib = full.sourceLib || full.kind || "specimen";
  }
  const r = await apiPost("/api/assets/project", payload);
  if (r.ok) {
    await fetchPersonalAssets(true);
    _notifyUpdated({ count: 1, origin: "personal", scope: "personal" });
    showToast(`已存到个人跨项目库：《${payload.name}》`);
    return true;
  }
  showToast(humanError(r, "存到个人库失败"));
  return false;
}

export async function deleteProjectAssetById(id, scope = "project") {
  const r = await apiPost("/api/assets/project/delete", { id, scope });
  if (r.ok) {
    if (scope === "personal") {
      _personalAssets = _personalAssets.filter((x) => x.id !== id);
    } else {
      const next = _extractItems(r);
      _projectAssets = next.length || r.items ? next.filter((x) => x.scope !== "personal") : _projectAssets.filter((x) => x.id !== id);
    }
    _notifyUpdated({ deletedId: id, scope });
    showToast(scope === "personal" ? "已从个人跨项目库移出" : "已从本项目素材中移除");
    return true;
  }
  showToast(humanError(r, "移除失败"));
  return false;
}

export function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("读取文件失败"));
    reader.readAsDataURL(file);
  });
}

function _probeImageSize(dataUri) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve({ w: img.naturalWidth || 240, h: img.naturalHeight || 180 });
    img.onerror = () => resolve({ w: 240, h: 180 });
    img.src = dataUri;
  });
}

export async function uploadFilesToProjectAssets(files, { origin = "upload", scope = "project", silent = false } = {}) {
  const list = Array.from(files || []);
  const saved = [];
  for (const f of list) {
    const ext = (String(f.name || "").split(".").pop() || "").toLowerCase();
    const mimeExt = f.type === "image/svg+xml" ? "svg" : (f.type === "image/jpeg" ? "jpg" : (f.type === "image/webp" ? "webp" : (f.type === "image/png" ? "png" : "")));
    const effExt = ["svg", "png", "jpg", "jpeg", "webp", "gif"].includes(ext) ? ext : mimeExt;
    if (!effExt) {
      if (!silent) showToast(`已跳过不支持的文件：${f.name || "未知文件"}`);
      continue;
    }
    const b64 = await fileToDataUrl(f);
    const fname = f.name && f.name.includes(".") ? f.name : `素材_${Date.now().toString(36).slice(-4)}.${effExt}`;
    const stem = fname.replace(/\.[^.]+$/, "").slice(0, 40) || "项目素材";
    const r = await apiPost("/api/assets/project", {
      name: stem,
      fileName: fname,
      base64Data: b64,
      origin,
      scope,
      source: origin === "paste" ? "画布粘贴" : (origin === "drop" ? "拖入画布" : "本地导入"),
    });
    if (r.ok && r.asset) saved.push(r.asset);
    else if (!silent) showToast(humanError(r, `保存 ${fname} 失败`));
  }
  if (saved.length) {
    await fetchProjectAssets(true);
    if (scope === "personal") await fetchPersonalAssets(true);
    _notifyUpdated({ count: saved.length, origin, scope });
    if (!silent) showToast(scope === "personal" ? `已收入 ${saved.length} 项到个人跨项目库` : `已收入 ${saved.length} 项到本项目素材（所有画布共享）`);
  }
  return saved;
}

/** Zero-modal canvas paste (Ctrl+V) or drag-drop: inserts onto active canvas AND persists into Project Assets in background. */
export async function pasteOrDropFilesOntoCanvas(files, { origin = "paste", dropPt = null } = {}) {
  const fig = getCurFig();
  if (!fig) return false;
  const list = Array.from(files || []).filter((f) => {
    const ext = (String(f.name || "").split(".").pop() || "").toLowerCase();
    return ["svg", "png", "jpg", "jpeg", "webp", "gif"].includes(ext) || String(f.type || "").startsWith("image/");
  });
  if (!list.length) return false;

  const savedAssets = await uploadFilesToProjectAssets(list, { origin, silent: true });
  if (!savedAssets.length) {
    showToast("导入图片到画布失败，请检查文件格式");
    return false;
  }

  const sc = getScene(fig.id);
  const newIds = [];
  let lastRasterItem = null;
  let lastRasterDataUri = "";
  pushHistory();

  for (let i = 0; i < savedAssets.length; i++) {
    const asset = savedAssets[i];
    const isSvg = asset.kind === "svg" || String(asset.localPath || "").toLowerCase().endsWith(".svg");
    if (isSvg) {
      const fullRes = await apiGet(`/api/assets/project?id=${encodeURIComponent(asset.id)}`);
      const full = fullRes.ok ? fullRes.asset : asset;
      const bw = Math.max(48, Math.min(220, Math.round(full.width || 110)));
      const bh = Math.max(48, Math.min(200, Math.round(full.height || 100)));
      const slot = dropPt
        ? { x: Math.max(12, Math.round(dropPt.x - bw / 2 + i * 24)), y: Math.max(12, Math.round(dropPt.y - bh / 2 + i * 24)) }
        : findOpenCanvasSlot(bw, bh, fig);
      const item = {
        id: `add_pa_${Date.now().toString(36).slice(-5)}_${i}`,
        isAdded: true,
        addType: "raw_svg",
        kind: "asset",
        projectAssetId: asset.id,
        label: String(asset.name || "项目矢量").slice(0, 26),
        rawViewBox: full.viewBox || "0 0 120 120",
        svgMarkup: full.svgMarkup || "",
        origX: slot.x, origY: slot.y, origW: bw, origH: bh,
        x: slot.x, y: slot.y, w: bw, h: bh,
        scale: 1, rotate: 0, zOffset: 16, locked: false,
      };
      sc.addedItems.push(item);
      newIds.push(item.id);
    } else {
      const dataUrl = await fileToDataUrl(list[i] || list[0]).catch((err) => { console.warn("file preview fallback:", err); return asset.previewUrl; });
      const sz = await _probeImageSize(dataUrl || asset.previewUrl);
      const maxW = 280, maxH = 220;
      const scFit = Math.min(maxW / Math.max(1, sz.w), maxH / Math.max(1, sz.h), 1.0);
      const bw = Math.max(64, Math.round(sz.w * scFit));
      const bh = Math.max(48, Math.round(sz.h * scFit));
      const slot = dropPt
        ? { x: Math.max(12, Math.round(dropPt.x - bw / 2 + i * 24)), y: Math.max(12, Math.round(dropPt.y - bh / 2 + i * 24)) }
        : findOpenCanvasSlot(bw, bh, fig);
      const item = {
        id: `add_pa_${Date.now().toString(36).slice(-5)}_${i}`,
        isAdded: true,
        addType: "image",
        kind: "asset",
        projectAssetId: asset.id,
        assetFile: asset.localPath || "",
        label: String(asset.name || "项目图片").slice(0, 26),
        dataUri: asset.previewUrl || dataUrl,
        fit: "contain",
        clipShape: "roundrect",
        rx: 4,
        frameBorder: false,
        x: slot.x, y: slot.y, w: bw, h: bh,
        scale: 1, rotate: 0, zOffset: 16, locked: false,
      };
      sc.addedItems.push(item);
      newIds.push(item.id);
      lastRasterItem = item;
      lastRasterDataUri = dataUrl || asset.previewUrl;
    }
  }

  if (!newIds.length) return false;
  APP.selectedIds = newIds;
  commitChange();

  const verb = origin === "paste" ? "粘贴" : "拖入";
  if (lastRasterItem && savedAssets.length === 1) {
    showToast(`已${verb}画布并收入本项目素材（所有画布共享）`, {
      actionLabel: "顺手去白底",
      ms: 6000,
      onAction: async () => {
        const live = findItem(lastRasterItem.id, getCurFig());
        if (!live) return;
        const mRes = await apiPost("/api/assets/matte", {
          assetId: live.projectAssetId || "",
          dataUri: lastRasterDataUri,
          shadowMode: "preserve_soft",
          feather: 1.0,
          trim: true,
          returnDataUri: true,
        });
        const cut = (mRes.ok && mRes.dataUri) ? mRes.dataUri : await keyWhiteFeathered(lastRasterDataUri);
        pushHistory();
        live.cutoutUri = cut;
        live.cutoutActive = true;
        live.cutoutShadowMode = "preserve_soft";
        live.frameBorder = false;
        commitChange();
        showToast("已完成物理去白溢抠底（保留柔影，可 Ctrl+Z 撤销）");
      },
    });
  } else {
    showToast(`已${verb} ${newIds.length} 项到画布并自动收入本项目素材`);
  }
  return true;
}

/** Insert OR in-place swap a project asset onto the active canvas (preserving text, position & aspect ratio). */
export async function insertProjectAssetOntoCanvas(asset, { swapTargetId = "", onDone = () => {} } = {}) {
  const fig = getCurFig();
  if (!fig || !asset) return false;
  const sc = getScene(fig.id);
  const target = swapTargetId ? findItem(swapTargetId, fig) : null;
  const targetBb = swapTargetId ? (APP.bboxMap[swapTargetId] || null) : null;

  // Resolve full asset detail (sanitized svgMarkup / localPath / viewBox)
  let full = asset;
  if (asset.id && (asset.id.startsWith("pa_") || asset.scope === "personal")) {
    const rFull = await apiGet(`/api/assets/project?id=${encodeURIComponent(asset.id)}&scope=${encodeURIComponent(asset.scope || "project")}`);
    if (rFull.ok && rFull.asset) full = { ...asset, ...rFull.asset };
  }

  const label = String(full.name || full.title || "项目素材").slice(0, 26);

  // Swap in-place preserving exact position, bounding size, rotation & aspect ratio!
  if (target) {
    const bc = (!target.isAdded && !target.isAiRegion) ? getBc(fig.id, target.id) : null;
    if (full.kind === "svg" && full.svgMarkup) {
      pushHistory();
      if (target.isAdded) {
        const ow = Math.max(24, Number(target.w) || targetBb?.width || 110);
        const oh = Math.max(24, Number(target.h) || targetBb?.height || 100);
        const cx = (Number(target.x) || 0) + ow / 2;
        const cy = (Number(target.y) || 0) + oh / 2;
        const fw = Math.max(1, Number(full.width) || 100);
        const fh = Math.max(1, Number(full.height) || 100);
        const s = Math.min(ow / fw, oh / fh);
        const nw = Math.max(24, Math.round(fw * s * 10) / 10);
        const nh = Math.max(24, Math.round(fh * s * 10) / 10);
        target.addType = "raw_svg";
        target.kind = "asset";
        target.shapeType = "";
        target.rawViewBox = full.viewBox || `0 0 ${fw} ${fh}`;
        target.svgMarkup = full.svgMarkup;
        target.projectAssetId = full.id;
        target.colorHex = "";
        target.fillHex = "";
        target.fillHex2 = "";
        target.fillMode = "";
        target.fillOpacity = null;
        target.strokeHex = "";
        target.strokeMode = "";
        target.strokeWidth = 0;
        target.x = Math.round((cx - nw / 2) * 10) / 10;
        target.y = Math.round((cy - nh / 2) * 10) / 10;
        target.origX = target.x;
        target.origY = target.y;
        target.w = nw;
        target.h = nh;
        target.origW = nw;
        target.origH = nh;
        if (!target.text) target.label = label;
      } else if (bc) {
        const svgDoc = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${full.viewBox || "0 0 120 120"}">${full.svgMarkup}</svg>`;
        bc.customAssetUri = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgDoc)}`;
        bc.assetId = "";
        bc.assetName = label;
      }
      onDone();
      commitChange();
      showToast(`已替换为“${label}”（保留原位与比例）`);
      return true;
    }

    if (full.kind === "image" && full.previewUrl) {
      pushHistory();
      if (target.isAdded) {
        target.addType = "image";
        target.kind = "asset";
        target.shapeType = "";
        target.dataUri = full.previewUrl;
        target.assetFile = full.localPath || "";
        target.projectAssetId = full.id;
        target.fit = "contain";
        target.cutoutActive = false;
        target.fillMode = "";
        target.strokeMode = "";
        target.strokeHex = "";
        if (!target.text) target.label = label;
      } else if (bc) {
        bc.customAssetUri = full.previewUrl;
        bc.assetId = "";
        bc.assetName = label;
      }
      onDone();
      commitChange();
      showToast(`已替换为“${label}”（保留原位与比例）`);
      return true;
    }

    // Virtual Bioicon / Specimen in project pool -> swap via backend fetch or specimen lookup
    if (String(full.assetId || "").startsWith("biofull:")) {
      const bf = await apiPost("/api/bioicons/fetch", { id: full.assetId, saveToProject: true });
      if (bf.ok && bf.svgMarkup) {
        pushHistory();
        if (target.isAdded) {
          target.addType = "raw_svg";
          target.rawViewBox = bf.viewBox || "0 0 100 100";
          target.svgMarkup = bf.svgMarkup;
          target.bioId = bf.id;
          target.colorHex = "";
          target.fillHex = "";
          if (!target.text) target.label = label;
        } else if (bc) {
          const svgDoc = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${bf.viewBox || "0 0 100 100"}">${bf.svgMarkup}</svg>`;
          bc.customAssetUri = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgDoc)}`;
          bc.assetId = "";
          bc.assetName = label;
        }
        onDone();
        commitChange();
        showToast(`已替换为“${label}”`);
        return true;
      }
    }

    if (full.assetId) {
      // Fallback: place via import-shortlist at exact target bbox and hide old target in 1 Undo step
      pushHistory(false);
      const bx = targetBb ? targetBb.x : (Number(target.x) || 60);
      const by = targetBb ? targetBb.y : (Number(target.y) || 60);
      const bw = Math.max(36, targetBb ? targetBb.width : (Number(target.w) || 110));
      const bh = Math.max(36, targetBb ? targetBb.height : (Number(target.h) || 100));
      const res = await apiPost("/api/ops", {
        figId: fig.id, actor: "human", entryPoint: "ui", note: `同型互换 ${label}`,
        ops: [
          { op: "add_specimen", query: full.assetId, x: bx, y: by, w: bw, h: bh, label },
          { op: "delete", id: target.id },
        ],
      });
      if (res.ok && res.scene) {
        APP.scenes[fig.id] = res.scene;
        const nid = res.results?.[0]?.id;
        if (nid) APP.selectedIds = [nid];
        onDone();
        commitChange();
        showToast(`已替换为“${label}”（保留原位与比例）`);
        return true;
      }
    }
  }

  // Insert mode (no swap target)
  const bw = Math.max(48, Math.min(220, Math.round(full.width || 120)));
  const bh = Math.max(48, Math.min(180, Math.round(full.height || 100)));
  const slot = findOpenCanvasSlot(bw, bh, fig);

  if (full.kind === "svg" && full.svgMarkup) {
    pushHistory();
    const item = {
      id: `add_pa_${Date.now().toString(36).slice(-5)}`,
      isAdded: true, addType: "raw_svg", kind: "asset", projectAssetId: full.id, label,
      rawViewBox: full.viewBox || "0 0 120 120", svgMarkup: full.svgMarkup,
      origX: slot.x, origY: slot.y, origW: bw, origH: bh,
      x: slot.x, y: slot.y, w: bw, h: bh, scale: 1, rotate: 0, zOffset: 16, locked: false,
    };
    sc.addedItems.push(item);
    APP.selectedIds = [item.id];
    onDone();
    commitChange();
    showToast(`已插入“${label}”`);
    return true;
  }
  if (full.kind === "image" && full.previewUrl) {
    pushHistory();
    const item = {
      id: `add_pa_${Date.now().toString(36).slice(-5)}`,
      isAdded: true, addType: "image", kind: "asset", projectAssetId: full.id,
      assetFile: full.localPath || "", label, dataUri: full.previewUrl,
      fit: "contain", clipShape: "roundrect", rx: 4, frameBorder: false,
      x: slot.x, y: slot.y, w: bw, h: bh, scale: 1, rotate: 0, zOffset: 16, locked: false,
    };
    sc.addedItems.push(item);
    APP.selectedIds = [item.id];
    onDone();
    commitChange();
    showToast(`已插入“${label}”`);
    return true;
  }

  pushHistory(false);
  const res = await apiPost("/api/assets/import-shortlist", {
    figId: fig.id,
    items: [{
      asset_id: full.assetId || full.id,
      source_lib: full.sourceLib || full.kind || "specimen",
      local_path: full.localPath || "",
      label,
      recommended_size: full.recommendedSize || [bw, bh],
    }],
    autoArrange: false,
    note: `插入项目素材 ${label}`,
  });
  if (res.ok && res.scene) {
    APP.scenes[fig.id] = res.scene;
    const nid = res.imported?.[0]?.id;
    if (nid) {
      const added = (res.scene.addedItems || []).find((x) => x.id === nid);
      if (added) { added.x = slot.x; added.y = slot.y; }
      APP.selectedIds = [nid];
    }
    onDone();
    commitChange();
    showToast(`已插入“${label}”`);
    return true;
  }
  showToast(humanError(res, "插入素材失败"));
  return false;
}

/** One-click canvas-aware smart arrangement (avoid-existing by default, optional full relayout, 1 atomic Undo step). */
export async function autoArrangeProjectAssets(items, { relayoutAll = false, addFlowArrows = true, onSceneUpdate = null } = {}) {
  const fig = getCurFig();
  if (!fig || !Array.isArray(items) || !items.length) return null;
  const payloadItems = items.slice(0, 12).map((it, i) => ({
    asset_id: it.asset_id || it.assetId || it.id || "",
    source_lib: it.source_lib || it.sourceLib || it.kind || "project",
    local_path: it.local_path || it.localPath || "",
    target_panel: it.target_panel || it.targetPanel || "",
    recommended_size: it.recommended_size || it.recommendedSize || [130, 110],
    color_semantic: it.color_semantic || it.colorSemantic || "",
    label: it.label || it.name || it.title || `素材${i + 1}`,
  }));

  pushHistory(false);
  const res = await apiPost("/api/assets/import-shortlist", {
    figId: fig.id,
    items: payloadItems,
    autoArrange: true,
    arrangeMode: relayoutAll ? "relayout_all" : "avoid_existing",
    createPanelsIfMissing: true,
    addFlowArrows,
    note: relayoutAll ? `全图重排 ${payloadItems.length} 项素材` : `一键智能摆位 ${payloadItems.length} 项素材`,
  });
  if (!res.ok) {
    showToast(humanError(res, "一键智能摆位失败"));
    return null;
  }
  if (res.canvasResized && res.canvasWidth && res.canvasHeight) {
    fig.width = res.canvasWidth;
    fig.height = res.canvasHeight;
    fig.viewBox = `0 0 ${fig.width} ${fig.height}`;
  }
  if (res.scene) {
    if (typeof onSceneUpdate === "function") onSceneUpdate(fig.id, res.scene);
    else { APP.scenes[fig.id] = res.scene; commitChange(); }
  }
  if (res.canvasResized) {
    requestAnimationFrame(() => window.dispatchEvent(new CustomEvent("sfs:fit-viewport")));
  }
  const msg = relayoutAll
    ? `已完成全图重排（含 ${res.importedCount || payloadItems.length} 项素材），可 Ctrl+Z 完整撤销`
    : (res.avoidedExisting
      ? `已避开已有内容并在空白区摆好 ${res.importedCount || payloadItems.length} 项素材，可 Ctrl+Z 撤销`
      : `已一键摆好 ${res.importedCount || payloadItems.length} 项素材，可 Ctrl+Z 撤销`);
  showToast(msg);
  return res;
}
