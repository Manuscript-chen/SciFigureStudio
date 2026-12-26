/* Top-Paper Scientific Specimen & Atmospheric Tools:
 * 1. Soft-feathered white-key cutout + grounded contact shadow
 * 2. Real-pixel ROI zoom callout generator (100% pixel-exact crop from source photo)
 * 3. Multi-waypoint corridor routing & underlay wire-net layering
 * 4. One-click Scholarly Serif / Frameless Typography Mode (NSFC / Nature aesthetic)
 * 5. Gossamer spatial primitives (#51 feathered diamond, #69 fade slab, #63 ellipsoid, #47 bus tree)
 */

import { APP, apiPost, commitChange, escAttr, getCurFig, getScene, hexRgba, pushHistory, showToast } from "/js/state.js";

export function keyWhiteFeathered(dataUri, threshold = 224) {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const w = Math.min(img.naturalWidth || 480, 960);
      const h = Math.round((img.naturalHeight || 360) * (w / Math.max(img.naturalWidth || 1, 1)));
      const cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      const ctx = cv.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);
      const idata = ctx.getImageData(0, 0, w, h);
      const d = idata.data;
      const isBg = (i) => {
        if (d[i + 3] < 20) return true;
        const r = d[i], g = d[i + 1], b = d[i + 2];
        const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
        return (mx - mn) < 30 && mn >= threshold;
      };
      const vis = new Uint8Array(w * h);
      const st = [];
      for (let x = 0; x < w; x++) {
        if (isBg(x * 4)) { vis[x] = 1; st.push(x); }
        const b0 = (h - 1) * w + x;
        if (isBg(b0 * 4)) { vis[b0] = 1; st.push(b0); }
      }
      for (let y = 0; y < h; y++) {
        const l0 = y * w, r0 = y * w + w - 1;
        if (!vis[l0] && isBg(l0 * 4)) { vis[l0] = 1; st.push(l0); }
        if (!vis[r0] && isBg(r0 * 4)) { vis[r0] = 1; st.push(r0); }
      }
      while (st.length) {
        const idx = st.pop();
        d[idx * 4 + 3] = 0;
        const x = idx % w, y = (idx / w) | 0;
        if (x > 0 && !vis[idx - 1] && isBg((idx - 1) * 4)) { vis[idx - 1] = 1; st.push(idx - 1); }
        if (x + 1 < w && !vis[idx + 1] && isBg((idx + 1) * 4)) { vis[idx + 1] = 1; st.push(idx + 1); }
        if (y > 0 && !vis[idx - w] && isBg((idx - w) * 4)) { vis[idx - w] = 1; st.push(idx - w); }
        if (y + 1 < h && !vis[idx + w] && isBg((idx + w) * 4)) { vis[idx + w] = 1; st.push(idx + w); }
      }
      // 2px soft alpha feather on foreground pixels touching removed background
      for (let y = 1; y < h - 1; y++) {
        for (let x = 1; x < w - 1; x++) {
          const idx = y * w + x;
          if (vis[idx]) continue;
          const nBg = vis[idx - 1] + vis[idx + 1] + vis[idx - w] + vis[idx + w];
          if (nBg > 0) {
            const p = idx * 4;
            const lum = (d[p] + d[p + 1] + d[p + 2]) / 3;
            d[p + 3] = Math.round(d[p + 3] * (lum > 205 ? 0.35 : 0.72));
          }
        }
      }
      ctx.putImageData(idata, 0, 0);
      resolve(cv.toDataURL("image/png"));
    };
    img.onerror = () => resolve(dataUri);
    img.src = dataUri;
  });
}

function _ensureShadowFilter(svgRoot) {
  if (!svgRoot) return "";
  const ns = "http://www.w3.org/2000/svg";
  let defs = svgRoot.querySelector("defs");
  if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
  if (!defs.querySelector("#sfs_ground_blur")) {
    const f = document.createElementNS(ns, "filter");
    f.setAttribute("id", "sfs_ground_blur");
    f.setAttribute("x", "-30%"); f.setAttribute("y", "-60%");
    f.setAttribute("width", "160%"); f.setAttribute("height", "220%");
    f.innerHTML = `<feGaussianBlur stdDeviation="4.5"/>`;
    defs.appendChild(f);
  }
  return "url(#sfs_ground_blur)";
}

export function renderImageItemMarkup(svgRoot, item) {
  const x = Number(item.x) || 0, y = Number(item.y) || 0;
  const w = Math.max(20, Number(item.w) || 180), h = Math.max(20, Number(item.h) || 120);
  const rx = Math.max(0, Number(item.rx ?? item.clipRx ?? 6));
  const clipShape = String(item.clipShape || (rx > 0 ? "roundrect" : "none")).toLowerCase();
  const fitAttr = String(item.fit || "cover").toLowerCase() === "contain" ? "xMidYMid meet" : "xMidYMid slice";
  const uri = item.cutoutActive && item.cutoutUri ? item.cutoutUri : (item.dataUri || "");
  let clipAttr = "";
  let maskAttr = "";
  if (svgRoot && !item.cutoutActive) {
    const ns = "http://www.w3.org/2000/svg";
    let defs = svgRoot.querySelector("defs");
    if (!defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
    if (clipShape === "circle" || clipShape === "ellipse" || (clipShape === "roundrect" && rx > 0)) {
      const cid = `imgclip_${item.id}`;
      defs.querySelector(`#${cid}`)?.remove();
      const cp = document.createElementNS(ns, "clipPath");
      cp.setAttribute("id", cid);
      if (clipShape === "circle") {
        const r = Math.min(w, h) / 2;
        cp.innerHTML = `<circle cx="${(x + w / 2).toFixed(1)}" cy="${(y + h / 2).toFixed(1)}" r="${r.toFixed(1)}"/>`;
      } else if (clipShape === "ellipse") {
        cp.innerHTML = `<ellipse cx="${(x + w / 2).toFixed(1)}" cy="${(y + h / 2).toFixed(1)}" rx="${(w / 2).toFixed(1)}" ry="${(h / 2).toFixed(1)}"/>`;
      } else {
        cp.innerHTML = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${rx}"/>`;
      }
      defs.appendChild(cp);
      clipAttr = `clip-path="url(#${cid})"`;
    }
    if (item.softEdge) {
      const gid = `imgrad_${item.id}`, mid = `imgmask_${item.id}`;
      defs.querySelector(`#${gid}`)?.remove();
      defs.querySelector(`#${mid}`)?.remove();
      const rg = document.createElementNS(ns, "radialGradient");
      rg.setAttribute("id", gid);
      rg.setAttribute("cx", "50%"); rg.setAttribute("cy", "50%"); rg.setAttribute("r", "50%");
      rg.innerHTML = `<stop offset="0%" stop-color="#ffffff" stop-opacity="1"/><stop offset="82%" stop-color="#ffffff" stop-opacity="1"/><stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>`;
      defs.appendChild(rg);
      const mk = document.createElementNS(ns, "mask");
      mk.setAttribute("id", mid);
      mk.innerHTML = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" fill="url(#${gid})"/>`;
      defs.appendChild(mk);
      maskAttr = `mask="url(#${mid})"`;
    }
  }
  const shFilter = item.groundedShadow ? _ensureShadowFilter(svgRoot) : "";
  const shadowEl = item.groundedShadow
    ? `<ellipse cx="${(x + w / 2).toFixed(1)}" cy="${(y + h - 3).toFixed(1)}" rx="${(w * 0.42).toFixed(1)}" ry="${Math.max(4, h * 0.065).toFixed(1)}" fill="#1c2026" fill-opacity="0.14" filter="${shFilter}"/>`
    : "";
  let borderEl = "";
  if (item.frameBorder !== false && !item.cutoutActive) {
    const sw = item.strokeWidth || 1, sc = item.strokeHex || "#cbd2dc";
    if (clipShape === "circle") {
      borderEl = `<circle cx="${(x + w / 2).toFixed(1)}" cy="${(y + h / 2).toFixed(1)}" r="${(Math.min(w, h) / 2).toFixed(1)}" fill="none" stroke="${sc}" stroke-width="${sw}"/>`;
    } else if (clipShape === "ellipse") {
      borderEl = `<ellipse cx="${(x + w / 2).toFixed(1)}" cy="${(y + h / 2).toFixed(1)}" rx="${(w / 2).toFixed(1)}" ry="${(h / 2).toFixed(1)}" fill="none" stroke="${sc}" stroke-width="${sw}"/>`;
    } else {
      borderEl = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${rx}" fill="none" stroke="${sc}" stroke-width="${sw}"/>`;
    }
  }
  return `${shadowEl}<image href="${escAttr(uri)}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" preserveAspectRatio="${fitAttr}" ${clipAttr} ${maskAttr}/>${borderEl}`;
}

export function insertPhotoOntoCanvas(photoMeta, opts = {}) {
  const fig = getCurFig();
  if (!fig || !photoMeta?.dataUri) return null;
  const sc = getScene(fig.id);
  const vw = fig.width || 900, vh = fig.height || 540;
  const ar = (photoMeta.w && photoMeta.h) ? photoMeta.w / photoMeta.h : 1.5;
  const w = Math.round(opts.w || 220);
  const h = Math.round(w / ar);
  const id = `add_img_${Date.now().toString(36).slice(-5)}`;
  const item = {
    id, isAdded: true, addType: "image", kind: "asset3d",
    label: photoMeta.n || photoMeta.label || "实景图",
    photoSrc: photoMeta.src || "", photoLic: photoMeta.lic || "",
    dataUri: photoMeta.dataUri, cutoutUri: "", cutoutActive: Boolean(opts.cutoutActive),
    groundedShadow: Boolean(opts.groundedShadow), frameBorder: opts.frameBorder !== false,
    rx: opts.cutoutActive ? 0 : 6, strokeHex: "#cbd2dc", strokeWidth: 1,
    x: Math.round(vw / 2 - w / 2), y: Math.round(vh / 2 - h / 2), w, h, zOffset: 10, locked: false,
  };
  pushHistory();
  sc.addedItems.push(item);
  APP.selectedIds = [id];
  commitChange();
  showToast(`已插入实景图“${item.label}”`);
  return item;
}

export async function applyPhysicalMatting(item, shadowMode = "preserve_soft") {
  if (!item || item.addType !== "image") return false;
  if (shadowMode === "orig") {
    pushHistory();
    item.cutoutActive = false;
    item.cutoutShadowMode = "";
    item.frameBorder = true;
    commitChange();
    showToast("已恢复原始实景图");
    return true;
  }
  showToast("正在物理去白溢抠底...", { sticky: true });
  let outUri = "";
  let auditMsg = "";
  const r = await apiPost("/api/assets/matte", {
    dataUri: item.dataUri || "",
    assetId: item.projectAssetId || "",
    path: item.assetFile || "",
    name: item.label || "part",
    shadowMode,
    feather: 1.0,
    trim: true,
    returnDataUri: true,
  });
  if (r.ok && r.dataUri) {
    outUri = r.dataUri;
    const fr = r.audit?.whiteFringeRatio != null ? `（白边率 ${(r.audit.whiteFringeRatio * 100).toFixed(1)}%）` : "";
    auditMsg = fr;
  } else {
    outUri = await keyWhiteFeathered(item.dataUri);
  }
  pushHistory();
  item.cutoutUri = outUri;
  item.cutoutActive = true;
  item.cutoutShadowMode = shadowMode;
  item.groundedShadow = false;
  item.frameBorder = false;
  commitChange();
  showToast(shadowMode === "remove" ? `已完成纯净透明抠底${auditMsg}，可 Ctrl+Z 撤销` : `已完成物理抠底并保留柔和投影${auditMsg}，可 Ctrl+Z 撤销`);
  return true;
}

export async function togglePhotoCutout(item, mode = "") {
  if (!item || item.addType !== "image") return;
  if (mode) { await applyPhysicalMatting(item, mode); return; }
  if (item.cutoutActive) { await applyPhysicalMatting(item, "orig"); return; }
  await applyPhysicalMatting(item, "preserve_soft");
}

export function cropRealPixelRoiCallout(photoItem, roi = { rx: 0.2, ry: 0.24, rw: 0.34, rh: 0.38 }, labelText = "目标 ROI 0.94") {
  if (!photoItem || photoItem.addType !== "image") return;
  const fig = getCurFig();
  if (!fig) return;
  const img = new Image();
  img.crossOrigin = "anonymous";
  img.onload = () => {
    const nw = img.naturalWidth || 400, nh = img.naturalHeight || 300;
    const sx = Math.round(nw * roi.rx), sy = Math.round(nh * roi.ry);
    const sw = Math.max(24, Math.round(nw * roi.rw)), sh = Math.max(24, Math.round(nh * roi.rh));
    const cv = document.createElement("canvas");
    cv.width = sw; cv.height = sh;
    cv.getContext("2d").drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
    const cropUri = cv.toDataURL("image/png");

    const sc = getScene(fig.id);
    const ts = Date.now().toString(36).slice(-4);
    const bx = Math.round(photoItem.x + photoItem.w * roi.rx);
    const by = Math.round(photoItem.y + photoItem.h * roi.ry);
    const bw = Math.round(photoItem.w * roi.rw);
    const bh = Math.round(photoItem.h * roi.rh);
    const vw = fig.width || 900;
    const placeRight = (photoItem.x + photoItem.w + 130) < vw;
    const zoomW = Math.max(76, Math.round(bw * 1.35));
    const zoomH = Math.round(zoomW * (sh / sw));
    const zx = placeRight ? Math.round(photoItem.x + photoItem.w + 26) : Math.max(16, Math.round(photoItem.x - zoomW - 26));
    const zy = Math.max(16, Math.round(by + bh / 2 - zoomH / 2));

    pushHistory();
    const boxId = `add_roi_box_${ts}`, imgId = `add_roi_img_${ts}`, lblId = `add_roi_lbl_${ts}`;
    const c1Id = `add_roi_c1_${ts}`, c2Id = `add_roi_c2_${ts}`;
    sc.addedItems.push(
      {
        id: boxId, isAdded: true, addType: "shape", kind: "module", shapeType: "rect",
        label: "ROI 检测框", x: bx, y: by, w: bw, h: bh, rx: 1,
        fillMode: "none", fillHex: "#2d7268", fillOpacity: 0, strokeMode: "solid", strokeHex: "#2d7268", strokeWidth: 1.8, zOffset: 16, locked: false,
      },
      {
        id: imgId, isAdded: true, addType: "image", kind: "asset3d",
        label: "ROI 真像素特写", dataUri: cropUri, cutoutUri: "", cutoutActive: false,
        groundedShadow: false, frameBorder: true, rx: 3, strokeHex: "#2d7268", strokeWidth: 1.6,
        x: zx, y: zy, w: zoomW, h: zoomH, zOffset: 16, locked: false,
      },
      {
        id: c1Id, isAdded: true, addType: "connector", kind: "connector", connStyle: "straight", label: "ROI 放大线1",
        x: placeRight ? bx + bw : bx, y: by, x2: placeRight ? zx : zx + zoomW, y2: zy,
        colorHex: "#2d7268", strokeWidth: 1.1, strokeDash: "4,3", startMarker: "none", endMarker: "none", zOffset: 15, locked: false,
      },
      {
        id: c2Id, isAdded: true, addType: "connector", kind: "connector", connStyle: "straight", label: "ROI 放大线2",
        x: placeRight ? bx + bw : bx, y: by + bh, x2: placeRight ? zx : zx + zoomW, y2: zy + zoomH,
        colorHex: "#2d7268", strokeWidth: 1.1, strokeDash: "4,3", startMarker: "none", endMarker: "none", zOffset: 15, locked: false,
      },
      {
        id: lblId, isAdded: true, addType: "text", kind: "text", label: labelText, text: labelText,
        x: zx, y: zy + zoomH + 4, w: zoomW + 18, h: 20, fontSize: 10.5, bold: true,
        fontFamily: "STZhongsong, STSong, Noto Serif SC, Times New Roman, serif",
        colorHex: "#2d7268", textAlign: "middle", boxFill: "", boxStroke: "", borderWidth: 0, zOffset: 18, locked: false,
      },
    );
    APP.selectedIds = [imgId];
    commitChange();
    showToast("已按原图真实像素生成 ROI 局部放大特写");
  };
  img.src = photoItem.dataUri;
}

export function convertConnectorToCorridor(item) {
  if (!item || item.addType !== "connector") return;
  pushHistory();
  if (Array.isArray(item.waypoints) && item.waypoints.length >= 2) {
    // Insert a new midpoint waypoint on the longest segment
    let bestI = 0, bestD = -1;
    for (let i = 0; i < item.waypoints.length - 1; i++) {
      const d = Math.hypot(item.waypoints[i + 1][0] - item.waypoints[i][0], item.waypoints[i + 1][1] - item.waypoints[i][1]);
      if (d > bestD) { bestD = d; bestI = i; }
    }
    const a = item.waypoints[bestI], b = item.waypoints[bestI + 1];
    item.waypoints.splice(bestI + 1, 0, [Math.round((a[0] + b[0]) / 2), Math.round((a[1] + b[1]) / 2) - 18]);
  } else {
    const x1 = Number(item.x) || 0, y1 = Number(item.y) || 0, x2 = Number(item.x2) || 0, y2 = Number(item.y2) || 0;
    const mx = Math.round((x1 + x2) / 2);
    item.waypoints = [[x1, y1], [mx, y1], [mx, y2], [x2, y2]];
  }
  commitChange();
  showToast("已添加可拖拽拐点（拖动琥珀菱形绕开模块）");
}

export function sendConnectorsToUnderlay(fig = getCurFig(), onlySelected = false) {
  if (!fig) return;
  const sc = getScene(fig.id);
  let n = 0;
  pushHistory();
  for (const it of (sc.addedItems || [])) {
    if (it.addType === "connector" && (!onlySelected || APP.selectedIds.includes(it.id))) {
      it.zOffset = -14;
      n++;
    }
  }
  for (const blk of (fig.blocks || [])) {
    if (blk.kind === "connector" && (!onlySelected || APP.selectedIds.includes(blk.id))) {
      const bc = sc.blocks[blk.id] || (sc.blocks[blk.id] = {});
      bc.zOffset = -14;
      n++;
    }
  }
  commitChange();
  showToast(n ? `已将 ${n} 条连线置入底层线网（上层实体自动遮挡线端）` : "当前图稿暂无可置底连线");
}

export function applyScholarlyTypographyMode(fig = getCurFig()) {
  if (!fig) return;
  const sc = getScene(fig.id);
  const SERIF = "STZhongsong, STSong, Noto Serif SC, Times New Roman, serif";
  let n = 0;
  pushHistory();
  for (const it of (sc.addedItems || [])) {
    if (it.locked) continue;
    if (it.addType === "text") {
      it.fontFamily = SERIF;
      if (it.colorHex && it.colorHex.toLowerCase() !== "#ffffff" && !it.boxFill) {
        it.colorHex = "#3A3636";
      }
      if (!it.isWordArt && it.boxStroke && (!it.boxFill || it.boxFill.toLowerCase() === "#ffffff")) {
        it.boxFill = "";
        it.boxStroke = "";
        it.borderWidth = 0;
      }
      n++;
    } else if (it.addType === "shape" && (it.innerText || it.text)) {
      it.fontFamily = SERIF;
      if (!it.textColor || it.textColor.toLowerCase() === "#0f172a") it.textColor = "#3A3636";
      n++;
    }
  }
  for (const blk of (fig.blocks || [])) {
    if (blk.kind === "text") {
      const bc = sc.blocks[blk.id] || (sc.blocks[blk.id] = {});
      if (bc.locked) continue;
      bc.fontFamily = SERIF;
      n++;
    }
  }
  APP.scholarlyMode = true;
  commitChange();
  showToast(`已切换国自然书卷体（精修 ${n} 处文字与无框裸标）`);
}

export function renderAtmosphericShape(svgRoot, item) {
  const { x, y, shapeType, fillHex, strokeHex } = item;
  const w = item.w ?? item.width ?? 220;
  const h = item.h ?? item.height ?? 90;
  const fCol = fillHex || "#4a6f94";
  const sCol = strokeHex || fCol;
  const op = item.fillOpacity ?? 0.24;
  const ns = "http://www.w3.org/2000/svg";
  const ensureDefs = () => {
    let defs = svgRoot?.querySelector("defs");
    if (svgRoot && !defs) { defs = document.createElementNS(ns, "defs"); svgRoot.prepend(defs); }
    return defs;
  };
  const uid = `atm_${(item.id || "s").replace(/[^a-zA-Z0-9]/g, "")}`;

  if (shapeType === "gossamer_diamond") {
    const defs = ensureDefs();
    if (defs) {
      defs.querySelector(`#${uid}_gd`)?.remove();
      const rg = document.createElementNS(ns, "radialGradient");
      rg.setAttribute("id", `${uid}_gd`);
      rg.setAttribute("cx", "50%"); rg.setAttribute("cy", "50%"); rg.setAttribute("r", "54%");
      rg.innerHTML = `<stop offset="0%" stop-color="${fCol}" stop-opacity="${Math.min(0.48, op + 0.10)}"/><stop offset="68%" stop-color="${fCol}" stop-opacity="${Math.max(0.20, op * 0.82)}"/><stop offset="100%" stop-color="${fCol}" stop-opacity="${Math.max(0.14, op * 0.56)}"/>`;
      defs.appendChild(rg);
    }
    const cx = x + w / 2, cy = y + h / 2;
    return `<polygon points="${cx},${y} ${x + w},${cy} ${cx},${y + h} ${x},${cy}" fill="url(#${uid}_gd)" stroke="${hexRgba(sCol, 0.18)}" stroke-width="0.7"/>`;
  }
  if (shapeType === "fade_slab_25d") {
    const defs = ensureDefs();
    if (defs) {
      defs.querySelector(`#${uid}_fs`)?.remove();
      const lg = document.createElementNS(ns, "linearGradient");
      lg.setAttribute("id", `${uid}_fs`);
      lg.setAttribute("x1", "50%"); lg.setAttribute("y1", "0%"); lg.setAttribute("x2", "50%"); lg.setAttribute("y2", "100%");
      lg.innerHTML = `<stop offset="0%" stop-color="${fCol}" stop-opacity="${Math.max(0.15, op * 0.50)}"/><stop offset="65%" stop-color="${fCol}" stop-opacity="${Math.min(0.48, op + 0.10)}"/><stop offset="100%" stop-color="${fCol}" stop-opacity="${Math.min(0.64, op + 0.22)}"/>`;
      defs.appendChild(lg);
    }
    const dx = Math.min(34, w * 0.11);
    const lip = Math.max(3, Math.min(6, h * 0.09));
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - lip} ${x},${y + h - lip}" fill="url(#${uid}_fs)" stroke="none"/>
      <rect x="${x}" y="${y + h - lip}" width="${w}" height="${lip}" rx="1.5" fill="${hexRgba(fCol, Math.min(0.7, op + 0.25))}"/>`;
  }
  if (shapeType === "airspace_strata") {
    const cx = x + w / 2, rx = w * 0.46, ry = h * 0.18;
    const ys = [y + h * 0.22, y + h * 0.5, y + h * 0.78];
    const ops = [0.22, 0.15, 0.26];
    return ys.map((cy, i) => `<ellipse cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" rx="${(rx * (0.94 + i * 0.03)).toFixed(1)}" ry="${ry.toFixed(1)}" fill="${hexRgba(fCol, ops[i])}" stroke="${hexRgba(sCol, 0.32)}" stroke-width="0.9" stroke-dasharray="${i === 1 ? "4 3" : "none"}"/>`).join("")
      + `<line x1="${(cx - rx * 0.45).toFixed(1)}" y1="${ys[0].toFixed(1)}" x2="${(cx - rx * 0.55).toFixed(1)}" y2="${ys[2].toFixed(1)}" stroke="${hexRgba(sCol, 0.45)}" stroke-width="0.9" stroke-dasharray="3 2"/>`
      + `<line x1="${(cx + rx * 0.45).toFixed(1)}" y1="${ys[0].toFixed(1)}" x2="${(cx + rx * 0.55).toFixed(1)}" y2="${ys[2].toFixed(1)}" stroke="${hexRgba(sCol, 0.45)}" stroke-width="0.9" stroke-dasharray="3 2"/>`;
  }
  if (shapeType === "geo_ellipsoid_3d") {
    const cx = x + w / 2, cy = y + h / 2, rx = w * 0.42, ry = h * 0.34;
    return `<line x1="${x + 6}" y1="${cy}" x2="${x + w - 6}" y2="${cy}" stroke="#5a6472" stroke-width="0.9" stroke-dasharray="3 2"/>
      <line x1="${cx}" y1="${y + 4}" x2="${cx}" y2="${y + h - 4}" stroke="#5a6472" stroke-width="0.9" stroke-dasharray="3 2"/>
      <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${hexRgba(fCol, Math.max(0.12, op * 0.65))}" stroke="${sCol}" stroke-width="1.2"/>
      <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${(ry * 0.32).toFixed(1)}" fill="none" stroke="${sCol}" stroke-width="0.9" stroke-dasharray="4 3"/>
      <ellipse cx="${cx}" cy="${cy}" rx="${(rx * 0.36).toFixed(1)}" ry="${ry}" fill="none" stroke="${sCol}" stroke-width="0.85" stroke-dasharray="4 3"/>
      <circle cx="${(cx - rx * 0.52).toFixed(1)}" cy="${cy}" r="3.2" fill="#b85d3b"/>
      <circle cx="${(cx + rx * 0.52).toFixed(1)}" cy="${cy}" r="3.2" fill="#1f3c63"/>`;
  }
  if (shapeType === "soft_wide_arrow_up" || shapeType === "soft_wide_arrow_down") {
    const cx = x + w / 2, up = shapeType === "soft_wide_arrow_up";
    const pts = up
      ? `${cx},${y} ${x + w},${y + h * 0.42} ${x + w * 0.72},${y + h * 0.42} ${x + w * 0.72},${y + h} ${x + w * 0.28},${y + h} ${x + w * 0.28},${y + h * 0.42} ${x},${y + h * 0.42}`
      : `${x + w * 0.28},${y} ${x + w * 0.72},${y} ${x + w * 0.72},${y + h * 0.58} ${x + w},${y + h * 0.58} ${cx},${y + h} ${x},${y + h * 0.58} ${x + w * 0.28},${y + h * 0.58}`;
    return `<polygon points="${pts}" fill="${hexRgba(fCol, Math.max(0.55, op + 0.32))}" stroke="none"/>`;
  }
  if (shapeType === "bus_branch_3") {
    const mx = x + w * 0.36, ys = [y + h * 0.16, y + h * 0.5, y + h * 0.84];
    const sw = Math.max(1.4, item.strokeWidth || 1.8);
    return `<path d="M${x},${ys[1]} H${mx} M${mx},${ys[0]} V${ys[2]} M${mx},${ys[0]} H${x + w - 6} M${mx},${ys[1]} H${x + w - 6} M${mx},${ys[2]} H${x + w - 6}" fill="none" stroke="${sCol}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`
      + ys.map((yy) => `<polygon points="${x + w},${yy} ${x + w - 7},${yy - 3.5} ${x + w - 7},${yy + 3.5}" fill="${sCol}"/>`).join("");
  }
  return "";
}
