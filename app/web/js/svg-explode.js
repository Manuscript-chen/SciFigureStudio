/* Lossless Color-Preserving SVG Block Exploder (Baked Inherited Styles + Transitive Unique-ID Defs) */

import { APP, commitChange, findItem, getBc, getCurFig, getScene, isLocked, pushHistory, showToast } from "/js/state.js";

const SKIP_TAGS = new Set(["defs", "title", "desc", "metadata", "style", "clippath", "mask", "lineargradient", "radialgradient", "filter", "marker", "symbol", "pattern"]);
const ATOM_TAGS = new Set(["rect", "path", "polygon", "circle", "ellipse", "line", "polyline", "text", "image", "use"]);

function _collectAtomicChildren(rootG) {
  const out = [];
  function walk(node) {
    for (const ch of Array.from(node.children || [])) {
      const tag = ch.tagName.toLowerCase();
      if (SKIP_TAGS.has(tag)) continue;
      if (ch.getAttribute("data-hit-pad") === "1" || ch.getAttribute("display") === "none") continue;
      if (ATOM_TAGS.has(tag)) out.push(ch);
      else if (tag === "g" || tag === "svg") walk(ch);
    }
  }
  walk(rootG);
  return out;
}

function _normUrl(val) {
  const s = String(val || "").trim();
  if (!s) return "";
  const m = s.match(/^url\(\s*["']?[^"'#]*#([^"')]+)["']?\s*\)$/i);
  return m ? `url(#${m[1]})` : s;
}

function _rgbToHex(val) {
  const s = String(val || "").trim();
  if (!s || s === "none" || s.startsWith("#") || s.startsWith("url(")) return s;
  const m = s.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)$/i);
  if (!m) return s;
  const a = m[4] != null ? parseFloat(m[4]) : 1;
  if (a <= 0.001) return "none";
  const h = (n) => Math.max(0, Math.min(255, Math.round(Number(n)))).toString(16).padStart(2, "0");
  const hex = `#${h(m[1])}${h(m[2])}${h(m[3])}`;
  return a < 0.995 ? `rgba(${Math.round(Number(m[1]))},${Math.round(Number(m[2]))},${Math.round(Number(m[3]))},${Number(a.toFixed(3))})` : hex;
}

function _resolveColor(el, rootG) {
  for (let cur = el; cur; cur = cur.parentElement) {
    const c = (cur.style?.color || cur.getAttribute?.("color") || "").trim();
    if (c && c !== "inherit" && c.toLowerCase() !== "currentcolor") return _rgbToHex(c);
    if (cur === rootG) break;
  }
  return _rgbToHex(getComputedStyle(el).color || "#1c2026");
}

function _resolveAttr(el, rootG, attr, cssProp) {
  // Computed style already folds in CSS classes, inherited group paints and currentColor, so trust it first
  const csVal = el.isConnected ? String(getComputedStyle(el)?.[cssProp] || "").trim() : "";
  if (csVal && csVal !== "inherit") {
    if (csVal.toLowerCase() === "currentcolor") return _resolveColor(el, rootG);
    return _normUrl(csVal);
  }
  for (let cur = el; cur; cur = cur.parentElement) {
    const raw = (cur.style?.[cssProp] || cur.getAttribute?.(attr) || "").trim();
    if (raw && raw.toLowerCase() !== "inherit") {
      if (raw.toLowerCase() === "currentcolor") return _resolveColor(cur, rootG);
      return _normUrl(raw);
    }
    if (cur === rootG) break;
  }
  return "";
}

function _resolveOpacity(el, rootG) {
  let prod = 1;
  for (let cur = el; cur; cur = cur.parentElement) {
    const raw = (cur.style?.opacity || cur.getAttribute?.("opacity") || "").trim();
    if (raw) {
      const n = parseFloat(raw);
      if (Number.isFinite(n)) prod *= Math.max(0, Math.min(1, n));
    } else if (cur === el) {
      const csn = parseFloat(getComputedStyle(cur).opacity);
      if (Number.isFinite(csn) && csn < 0.999) prod *= Math.max(0, Math.min(1, csn));
    }
    if (cur === rootG) break;
  }
  return prod;
}

function _bakePresentation(ch, clone, rootG) {
  const tag = ch.tagName.toLowerCase();
  if (tag === "image") return;
  const fillRaw = tag === "line" ? "none" : _resolveAttr(ch, rootG, "fill", "fill");
  const fillVal = fillRaw ? _rgbToHex(fillRaw) : "none";
  clone.setAttribute("fill", fillVal);

  const strokeRaw = _resolveAttr(ch, rootG, "stroke", "stroke");
  const strokeVal = strokeRaw && strokeRaw !== "none" ? _rgbToHex(strokeRaw) : "none";
  clone.setAttribute("stroke", strokeVal);

  if (strokeVal !== "none") {
    const sw = _resolveAttr(ch, rootG, "stroke-width", "strokeWidth");
    if (sw && sw !== "0" && sw !== "0px") clone.setAttribute("stroke-width", sw.replace(/px$/i, ""));
    for (const [a, p, def] of [
      ["stroke-linecap", "strokeLinecap", "butt"],
      ["stroke-linejoin", "strokeLinejoin", "miter"],
      ["stroke-dasharray", "strokeDasharray", "none"],
      ["stroke-opacity", "strokeOpacity", "1"],
      ["vector-effect", "vectorEffect", "none"],
    ]) {
      const v = _resolveAttr(ch, rootG, a, p);
      if (v && v !== def) clone.setAttribute(a, v);
    }
  }
  const fOp = _resolveAttr(ch, rootG, "fill-opacity", "fillOpacity");
  if (fOp && parseFloat(fOp) < 0.999) clone.setAttribute("fill-opacity", fOp);
  const fRule = _resolveAttr(ch, rootG, "fill-rule", "fillRule");
  if (fRule && fRule !== "nonzero") clone.setAttribute("fill-rule", fRule);
  const pOrd = _resolveAttr(ch, rootG, "paint-order", "paintOrder");
  if (pOrd && pOrd !== "normal") clone.setAttribute("paint-order", pOrd);

  const effOp = _resolveOpacity(ch, rootG);
  if (effOp < 0.999) clone.setAttribute("opacity", String(Math.round(effOp * 1000) / 1000));
  else clone.removeAttribute("opacity");

  clone.removeAttribute("class");
  if (clone.style) {
    ["fill", "stroke", "strokeWidth", "fillOpacity", "strokeOpacity", "opacity", "fillRule", "strokeLinecap", "strokeLinejoin", "strokeDasharray", "color", "paintOrder", "vectorEffect"].forEach((p) => { clone.style[p] = ""; });
    if (!clone.getAttribute("style")?.trim()) clone.removeAttribute("style");
  }
}

function _extractRefs(xml) {
  const ids = new Set();
  const reUrl = /url\(\s*["']?#([^"')]+)["']?\s*\)/gi;
  const reHref = /(?:xlink:)?href\s*=\s*["']#([^"']+)["']/gi;
  let m;
  while ((m = reUrl.exec(xml))) ids.add(m[1]);
  while ((m = reHref.exec(xml))) ids.add(m[1]);
  return Array.from(ids);
}

function _escapeRe(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function _rewriteIds(xml, idMap) {
  let out = xml;
  for (const [oldId, newId] of idMap.entries()) {
    const e = _escapeRe(oldId);
    out = out
      .replace(new RegExp(`url\\(\\s*(["']?)#${e}\\1\\s*\\)`, "gi"), `url(#${newId})`)
      .replace(new RegExp(`((?:xlink:)?href\\s*=\\s*["'])#${e}(["'])`, "gi"), `$1#${newId}$2`)
      .replace(new RegExp(`(\\bid\\s*=\\s*["'])${e}(["'])`, "g"), `$1${newId}$2`);
  }
  return out;
}

function _collectScopedDefs(bodyXml, rootG, svgRoot, prefix, ser) {
  const queue = _extractRefs(bodyXml);
  const seen = new Set();
  const idMap = new Map();
  const defXmls = [];

  while (queue.length) {
    const refId = queue.shift();
    if (!refId || seen.has(refId)) continue;
    seen.add(refId);
    const esc = typeof CSS !== "undefined" && CSS.escape ? CSS.escape(refId) : refId.replace(/([^\w-])/g, "\\$1");
    const src = rootG.querySelector(`#${esc}`) || svgRoot.querySelector(`#${esc}`);
    if (!src) continue;
    const defCopy = src.cloneNode(true);
    // Bake CSS-inherited stop-color/stop-opacity on gradient stops so detached defs never lose styling
    const origStops = Array.from(src.querySelectorAll("stop"));
    const copyStops = Array.from(defCopy.querySelectorAll("stop"));
    origStops.forEach((os, si) => {
      const cs = os.isConnected ? getComputedStyle(os) : null;
      const dst = copyStops[si];
      if (!cs || !dst) return;
      if (!dst.getAttribute("stop-color") && cs.stopColor) dst.setAttribute("stop-color", _rgbToHex(cs.stopColor));
      if (!dst.getAttribute("stop-opacity") && cs.stopOpacity && parseFloat(cs.stopOpacity) < 0.999) dst.setAttribute("stop-opacity", cs.stopOpacity);
      dst.removeAttribute("class");
    });
    const rawXml = ser.serializeToString(defCopy);
    idMap.set(refId, `${prefix}_${refId}`);
    defXmls.push(rawXml);
    for (const sub of _extractRefs(rawXml)) {
      if (!seen.has(sub)) queue.push(sub);
    }
  }
  if (!idMap.size) return { defsHtml: "", bodyHtml: bodyXml };
  const defsHtml = `<defs>${defXmls.map((x) => _rewriteIds(x, idMap)).join("")}</defs>`;
  return { defsHtml, bodyHtml: _rewriteIds(bodyXml, idMap) };
}

export function canExplodeBlock(id) {
  const fig = getCurFig();
  if (!fig || !id) return false;
  const it = findItem(id, fig);
  if (!it || it.isAiRegion || it.kind === "text") return false;
  if (it.addType === "shape" && String(it.innerText || it.text || "").trim()) return true;
  const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
  if (!node) return false;
  return _collectAtomicChildren(node).length >= 2;
}

function _collectGroupBreakdown(rootG) {
  let cur = rootG;
  for (let depth = 0; depth < 8; depth++) {
    const kids = Array.from(cur.children || []).filter((ch) => {
      const tag = ch.tagName.toLowerCase();
      return !SKIP_TAGS.has(tag) && ch.getAttribute("data-hit-pad") !== "1" && ch.getAttribute("display") !== "none";
    });
    if (kids.length === 1 && ["g", "svg"].includes(kids[0].tagName.toLowerCase())) {
      cur = kids[0];
      continue;
    }
    if (kids.length >= 2) return kids;
    break;
  }
  return [];
}

function _bakeTreePresentation(origNode, cloneNode, rootG) {
  const tag = origNode.tagName.toLowerCase();
  if (ATOM_TAGS.has(tag)) {
    _bakePresentation(origNode, cloneNode, rootG);
    return;
  }
  const oKids = Array.from(origNode.children || []);
  const cKids = Array.from(cloneNode.children || []);
  oKids.forEach((ok, idx) => {
    if (cKids[idx]) _bakeTreePresentation(ok, cKids[idx], rootG);
  });
}

export function explodeSelectedBlock(id = APP.selectedIds[0]) {
  const fig = getCurFig();
  if (!fig || !id) return false;
  const it = findItem(id, fig);
  if (!it || it.isAiRegion || isLocked(id, fig)) {
    showToast("当前对象不支持打散或已锁定");
    return false;
  }
  const sc = getScene(fig.id);
  if (it.addType === "shape" && String(it.innerText || it.text || "").trim()) {
    const txt = String(it.innerText || it.text || "").trim();
    const nid = `exp_txt_${Date.now().toString(36)}`;
    pushHistory();
    it.innerText = "";
    it.text = "";
    sc.addedItems.push({
      id: nid, isAdded: true, addType: "text", kind: "text", label: txt.slice(0, 14),
      x: Math.round((it.x || 0) + 4), y: Math.round((it.y || 0) + Math.max(2, ((it.h || 40) - 24) / 2)),
      w: Math.max(40, Math.round((it.w || 120) - 8)), h: Math.max(24, Math.min(it.h || 40, 32)),
      text: txt, fontFamily: it.fontFamily || "Noto Sans SC, Microsoft YaHei, sans-serif",
      fontSize: it.fontSize || 12.5, bold: Boolean(it.bold), italic: false, underline: false,
      textAlign: "middle", valign: "middle", colorHex: it.textColor || "#111827", whiteHalo: false,
      boxFill: "", boxStroke: "", rx: 4, rotate: it.rotate || 0, zOffset: (it.zOffset || 10) + 2, locked: false,
    });
    APP.selectedIds = [nid];
    commitChange();
    showToast("已将图形与文字拆分为 2 个独立元件（Ctrl+Z 可复原）");
    return true;
  }

  const svg = document.getElementById("mainSvg");
  const rootG = document.querySelector(`.svg-atom[data-bid="${id}"]`);
  if (!svg || !rootG) return false;
  const children = _collectAtomicChildren(rootG);
  if (children.length < 2) {
    showToast("该对象已是最小单件，无需打散");
    return false;
  }

  const rctm = svg.getCTM();
  const baseZ = ((it.isAdded ? it.zOffset : sc.blocks[id]?.zOffset) || 0) + 1;
  const createdIds = [];
  const ser = new XMLSerializer();
  const ts = Date.now().toString(36).slice(-5);

  // Lossless breakdown: <=240 atomic parts explode directly; >240 large SVGs explode cleanly by top visual sub-groups first (zero silent truncation!)
  let targets = children;
  let usedGroupMode = false;
  if (children.length > 240) {
    const grpKids = _collectGroupBreakdown(rootG);
    if (grpKids.length >= 2) {
      targets = grpKids;
      usedGroupMode = true;
    }
  }

  pushHistory();
  targets.forEach((ch, idx) => {
    const cs = getComputedStyle(ch);
    if (cs.display === "none" || cs.visibility === "hidden") return;
    let bb = null;
    try { bb = ch.getBBox(); } catch (err) { bb = null; }
    if (!bb || (bb.width < 0.6 && bb.height < 0.6)) return;
    const tag = ch.tagName.toLowerCase();
    const ctm = ch.getCTM();
    let matrixAttr = "";
    let rx = bb.x, ry = bb.y, rw = bb.width, rh = bb.height;
    if (rctm && ctm) {
      const m = rctm.inverse().multiply(ctm);
      const isId = Math.abs(m.a - 1) < 1e-4 && Math.abs(m.b) < 1e-4 && Math.abs(m.c) < 1e-4 && Math.abs(m.d - 1) < 1e-4 && Math.abs(m.e) < 0.05 && Math.abs(m.f) < 0.05;
      if (!isId) matrixAttr = `matrix(${m.a.toFixed(4)} ${m.b.toFixed(4)} ${m.c.toFixed(4)} ${m.d.toFixed(4)} ${m.e.toFixed(2)} ${m.f.toFixed(2)})`;
      const pt = (px, py) => ({ x: m.a * px + m.c * py + m.e, y: m.b * px + m.d * py + m.f });
      const pts = [pt(bb.x, bb.y), pt(bb.x + bb.width, bb.y), pt(bb.x, bb.y + bb.height), pt(bb.x + bb.width, bb.y + bb.height)];
      const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
      rx = Math.min(...xs); ry = Math.min(...ys);
      rw = Math.max(...xs) - rx; rh = Math.max(...ys) - ry;
    }

    if (tag === "text") {
      const txt = (ch.textContent || "").trim();
      if (!txt) return;
      const tCol = _rgbToHex(_resolveAttr(ch, rootG, "fill", "fill")) || "#0f172a";
      const nid = `exp_txt_${ts}_${idx}`;
      sc.addedItems.push({
        id: nid, isAdded: true, addType: "text", kind: "text", label: txt.slice(0, 14),
        x: Math.round(rx - 4), y: Math.round(ry - 2), w: Math.round(rw + 10), h: Math.round(rh + 4),
        text: txt, fontFamily: ch.getAttribute("font-family") || "Noto Sans SC, Microsoft YaHei, sans-serif",
        fontSize: parseFloat(ch.getAttribute("font-size") || cs.fontSize || "12") || 12,
        bold: parseInt(ch.getAttribute("font-weight") || cs.fontWeight || "400", 10) >= 600,
        italic: (ch.getAttribute("font-style") || cs.fontStyle || "") === "italic",
        underline: false, textAlign: "middle", colorHex: tCol === "none" ? "#0f172a" : tCol, whiteHalo: false,
        boxFill: "", boxStroke: "", rx: 4, rotate: 0, zOffset: baseZ + 2,
        explodedFrom: String(it.label || "原组件").slice(0, 18),
        explodedPaletteId: sc.paletteId || "original", locked: false,
      });
      createdIds.push(nid);
      return;
    }

    const clone = ch.cloneNode(true);
    clone.removeAttribute("transform");
    clone.removeAttribute("id");
    if (tag === "g" || tag === "svg") _bakeTreePresentation(ch, clone, rootG);
    else _bakePresentation(ch, clone, rootG);
    // Re-create ancestor clip-path / mask wrappers (in their own coordinate spaces) so clipped artwork never spills out after exploding
    const chain = [];
    for (let a = ch.parentElement; a && a !== rootG; a = a.parentElement) {
      const cp = a.getAttribute("clip-path") || "", mk = a.getAttribute("mask") || "";
      if (cp.includes("url(") || mk.includes("url(")) chain.unshift(a);
    }
    const toAttr = (m) => `matrix(${m.a.toFixed(4)} ${m.b.toFixed(4)} ${m.c.toFixed(4)} ${m.d.toFixed(4)} ${m.e.toFixed(2)} ${m.f.toFixed(2)})`;
    let fullXml = ser.serializeToString(clone);
    if (chain.length && rctm && ctm) {
      const rootInv = rctm.inverse();
      let prev = null;
      let open = "", close = "";
      for (const a of chain) {
        const ma = rootInv.multiply(a.getCTM());
        const rel = prev ? prev.inverse().multiply(ma) : ma;
        const cp = a.getAttribute("clip-path"), mk = a.getAttribute("mask");
        open += `<g transform="${toAttr(rel)}"${cp ? ` clip-path="${cp}"` : ""}${mk ? ` mask="${mk}"` : ""}>`;
        close = `</g>${close}`;
        prev = ma;
      }
      const relChild = prev.inverse().multiply(rootInv.multiply(ctm));
      fullXml = `${open}<g transform="${toAttr(relChild)}">${fullXml}</g>${close}`;
    } else if (matrixAttr) {
      fullXml = `<g transform="${matrixAttr}">${fullXml}</g>`;
    }
    const { defsHtml, bodyHtml } = _collectScopedDefs(fullXml, rootG, svg, `e${ts}_${idx}`, ser);
    const wrapped = `${defsHtml}${bodyHtml}`;
    const nid = `exp_part_${ts}_${idx}`;
    const tagZh = { rect: "小框", path: "路径", polygon: "多边形", circle: "圆点", ellipse: "椭圆", line: "线段", polyline: "折线", image: "图片", use: "符号" }[tag] || "零件";
    sc.addedItems.push({
      id: nid, isAdded: true, addType: "raw_svg",
      kind: tag === "line" || tag === "polyline" ? "connector" : "module",
      label: `${(it.label || "模块").slice(0, 8)}·${tagZh}${idx + 1}`,
      svgMarkup: wrapped,
      origX: Math.round(rx * 10) / 10, origY: Math.round(ry * 10) / 10,
      origW: Math.max(4, Math.round(rw * 10) / 10), origH: Math.max(4, Math.round(rh * 10) / 10),
      x: Math.round(rx * 10) / 10, y: Math.round(ry * 10) / 10,
      w: Math.max(4, Math.round(rw * 10) / 10), h: Math.max(4, Math.round(rh * 10) / 10),
      scale: 1, rotate: 0, opacity: null, colorHex: "", fillHex: "", strokeHex: "", fillOpacity: null,
      explodedFrom: String(it.label || "原组件").slice(0, 18),
      explodedPaletteId: sc.paletteId || "original", zOffset: baseZ, locked: false,
    });
    createdIds.push(nid);
  });

  if (!createdIds.length) return false;
  if (it.isAdded) sc.addedItems = sc.addedItems.filter((x) => x.id !== id);
  else getBc(fig.id, id).hidden = true;
  APP.selectedIds = [createdIds[0]];
  commitChange();
  showToast(usedGroupMode
    ? `大型矢量已按图层拆分为 ${createdIds.length} 个独立子组（零丢件，可再次点选继续拆解）`
    : `已打散为 ${createdIds.length} 个独立小零件（色彩已原样保留，Ctrl+Z 可复原）`);
  return true;
}
