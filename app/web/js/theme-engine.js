/* Semantic Publication Theme Engine: Harmonizes both original blocks & addedItems/templates
 * by preserving tonal weight (white paper, dark ink, soft tints, mid strokes, bold accents)
 * instead of blindly overwriting every border with a single flat color.
 */

function _parseHex(raw) {
  if (!raw) return null;
  const s = String(raw).trim().toLowerCase();
  if (!s || s === "none" || s === "transparent" || s.startsWith("url(")) return null;
  if (s.startsWith("#")) {
    let h = s.slice(1);
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    if (!/^[0-9a-f]{6}$/.test(h)) return null;
    const n = parseInt(h, 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255, a: 1 };
  }
  const m = s.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)/);
  if (!m) return null;
  return { r: Number(m[1]), g: Number(m[2]), b: Number(m[3]), a: m[4] != null ? Number(m[4]) : 1 };
}

function _rgbToHsl(r, g, b) {
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const max = Math.max(rn, gn, bn), min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  const d = max - min;
  let h = 0, s = 0;
  if (d > 1e-5) {
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === rn) h = ((gn - bn) / d + (gn < bn ? 6 : 0)) * 60;
    else if (max === gn) h = ((bn - rn) / d + 2) * 60;
    else h = ((rn - gn) / d + 4) * 60;
  }
  return { h, s, l };
}

function _mixWithWhite(hex, whiteRatio) {
  const rgb = _parseHex(hex) || { r: 30, g: 58, b: 95 };
  const w = Math.max(0, Math.min(1, whiteRatio));
  const r = Math.round(rgb.r * (1 - w) + 255 * w);
  const g = Math.round(rgb.g * (1 - w) + 255 * w);
  const b = Math.round(rgb.b * (1 - w) + 255 * w);
  return `#${r.toString(16).padStart(2, "0")}${g.toString(16).padStart(2, "0")}${b.toString(16).padStart(2, "0")}`.toUpperCase();
}

function _formatOut(hex, alpha) {
  if (alpha == null || alpha >= 0.995) return hex;
  const rgb = _parseHex(hex);
  if (!rgb) return hex;
  return `rgba(${rgb.r},${rgb.g},${rgb.b},${Number(alpha.toFixed(3))})`;
}

export function remapSemanticColor(rawColor, pal, role = "fill") {
  if (!pal || pal.id === "original") return rawColor;
  const rgb = _parseHex(rawColor);
  if (!rgb) return rawColor;
  const { h, s, l } = _rgbToHsl(rgb.r, rgb.g, rgb.b);

  // Preserve pure white paper & near-white surfaces cleanly
  if (l >= 0.975) return _formatOut("#FFFFFF", rgb.a);

  // Monochrome publication mode converts chromatic channels cleanly by luminance weight
  const isMono = pal.id === "print_mono";

  // Neutral grayscale / cool-warm slate stays neutral so structural borders stay calm!
  if (s < 0.14 || (l < 0.19 && s < 0.28)) {
    if (l < 0.24) return _formatOut(pal.ink || "#1B2028", rgb.a);
    if (l < 0.62) return _formatOut(pal.neutralStroke || "#6B7686", rgb.a);
    if (l < 0.85) return _formatOut(_mixWithWhite(pal.neutralStroke || "#6B7686", 0.56), rgb.a);
    return _formatOut(pal.neutralFill || "#F4F6F9", rgb.a);
  }

  // Classify chromatic hue into 3 clean semantic publication channels
  let targetHex = pal.primary || "#1F3C63";
  if (h >= 105 && h < 198) {
    targetHex = pal.secondary || "#3B7A75";
  } else if (h < 105 || h >= 280) {
    targetHex = pal.accent || "#C05A3A";
  } else {
    targetHex = pal.primary || "#1F3C63";
  }

  // Preserve tonal band so light pastel card fills stay soft paper tints, never neon blocks
  let mapped = targetHex;
  if (l >= 0.86) {
    mapped = _mixWithWhite(targetHex, isMono ? 0.92 : 0.89);
  } else if (l >= 0.72) {
    mapped = _mixWithWhite(targetHex, isMono ? 0.80 : 0.72);
  } else if (l >= 0.56 && role === "fill") {
    mapped = _mixWithWhite(targetHex, 0.34);
  }
  return _formatOut(mapped, rgb.a);
}

export function applySemanticPaletteToGroup(g, pal, svgRoot = null) {
  if (!g || !pal || pal.id === "original") return;
  const markerCache = new Map();

  const remapMarkerAttr = (el, attr) => {
    const val = el.getAttribute(attr);
    if (!val || !val.startsWith("url(#") || !svgRoot) return;
    const origId = val.slice(5, -1);
    const strokeCol = el.getAttribute("stroke") || pal.primary;
    const key = `${origId}__${strokeCol.replace(/[^a-zA-Z0-9]/g, "")}`;
    if (markerCache.has(key)) {
      el.setAttribute(attr, `url(#${markerCache.get(key)})`);
      return;
    }
    const defs = svgRoot.querySelector("defs");
    const origMk = defs?.querySelector(`#${CSS.escape(origId)}`);
    if (!origMk) return;
    const newId = `pt_${key}`;
    if (!defs.querySelector(`#${CSS.escape(newId)}`)) {
      const clone = origMk.cloneNode(true);
      clone.setAttribute("id", newId);
      clone.querySelectorAll("path, polygon, circle, line").forEach((n) => {
        const nf = n.getAttribute("fill");
        const ns = n.getAttribute("stroke");
        if (nf && nf !== "none" && nf.toLowerCase() !== "#ffffff" && nf.toLowerCase() !== "white") n.setAttribute("fill", strokeCol);
        if (ns && ns !== "none") n.setAttribute("stroke", strokeCol);
      });
      defs.appendChild(clone);
    }
    markerCache.set(key, newId);
    el.setAttribute(attr, `url(#${newId})`);
  };

  g.querySelectorAll("rect, path, polygon, circle, ellipse, line, polyline").forEach((el) => {
    if (el.getAttribute("data-hit-pad") === "1" || el.closest("text")) return;
    const f = el.getAttribute("fill") || el.style?.fill;
    const s = el.getAttribute("stroke") || el.style?.stroke;
    if (f && f !== "none" && !f.startsWith("url(")) {
      const nf = remapSemanticColor(f, pal, "fill");
      if (nf && nf !== f) { el.setAttribute("fill", nf); el.style.fill = ""; }
    }
    if (s && s !== "none" && !s.startsWith("url(")) {
      const ns = remapSemanticColor(s, pal, "stroke");
      if (ns && ns !== s) { el.setAttribute("stroke", ns); el.style.stroke = ""; }
    }
    if (el.hasAttribute("marker-start")) remapMarkerAttr(el, "marker-start");
    if (el.hasAttribute("marker-end")) remapMarkerAttr(el, "marker-end");
  });

  // Harmonize colored titles/labels while keeping dark ink readable & white-on-dark untouched
  g.querySelectorAll("text, tspan").forEach((tn) => {
    const tf = tn.getAttribute("fill") || tn.style?.fill;
    if (!tf || tf === "none" || tf.startsWith("url(")) return;
    const rgb = _parseHex(tf);
    if (!rgb) return;
    const { s, l } = _rgbToHsl(rgb.r, rgb.g, rgb.b);
    if (l >= 0.92) return; // keep white text on dark badges untouched
    if (s >= 0.18 && l < 0.72) {
      const nt = remapSemanticColor(tf, pal, "stroke");
      if (nt && nt !== tf) { tn.setAttribute("fill", nt); tn.style.fill = ""; }
    } else if (l < 0.25 && pal.ink) {
      tn.setAttribute("fill", pal.ink);
    }
  });
}
