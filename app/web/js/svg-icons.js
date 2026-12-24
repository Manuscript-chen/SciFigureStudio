/* 24 Scientific Vector Icons (BioRender / IEEE CVPR style) + Academic 3-Line Table, Scale Bar & Legend Strip.
 * Pure flat <g> vector paths (zero nested <svg>) so 600 DPI PNG and native PPTX render cleanly.
 */

import { hexRgba } from "/js/state.js";

const ICON_PATHS = {
  // ---- Hardware & Sensing Modalities (12) ----
  icon_camera: (fill, st, sw) =>
    `<rect x="6" y="13" width="36" height="26" rx="5" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M16 13 L19.5 8 H28.5 L32 13" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`
    + `<circle cx="24" cy="26" r="8" fill="#ffffff" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="26" r="3.2" fill="${st}"/><circle cx="36" cy="18.5" r="1.8" fill="${st}"/>`,

  icon_mic: (fill, st, sw) =>
    `<rect x="18" y="6" width="12" height="21" rx="6" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M12 22 C12 29.5 17 34 24 34 C31 34 36 29.5 36 22" fill="none" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`
    + `<line x1="24" y1="34" x2="24" y2="42" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`
    + `<line x1="16" y1="42" x2="32" y2="42" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`,

  icon_wave: (fill, st, sw) =>
    `<rect x="4" y="8" width="40" height="32" rx="6" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M9 24 H13 L16 14 L20 34 L24 12 L28 32 L32 18 L35 24 H39" fill="none" stroke="${st}" stroke-width="${sw * 1.15}" stroke-linecap="round" stroke-linejoin="round"/>`,

  icon_sensor: (fill, st, sw) =>
    `<circle cx="24" cy="26" r="6" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M15 17 A13 13 0 0 1 33 17 M10 12 A20 20 0 0 1 38 12" fill="none" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`
    + `<path d="M19 36 L24 32 L29 36 M24 32 V42" fill="none" stroke="${st}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`,

  icon_chip: (fill, st, sw) =>
    `<rect x="12" y="12" width="24" height="24" rx="4" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="18" y="18" width="12" height="12" rx="2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.9}"/>`
    + `<path d="M17 6V12 M24 6V12 M31 6V12 M17 36V42 M24 36V42 M31 36V42 M6 17H12 M6 24H12 M6 31H12 M36 17H42 M36 24H42 M36 31H42" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`,

  icon_server: (fill, st, sw) =>
    `<rect x="8" y="7" width="32" height="10" rx="3" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="8" y="19" width="32" height="10" rx="3" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="8" y="31" width="32" height="10" rx="3" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="14" cy="12" r="1.6" fill="${st}"/><circle cx="14" cy="24" r="1.6" fill="${st}"/><circle cx="14" cy="36" r="1.6" fill="${st}"/>`
    + `<path d="M22 12 H34 M22 24 H34 M22 36 H34" stroke="${st}" stroke-width="${sw * 0.9}" stroke-linecap="round"/>`,

  icon_phone: (fill, st, sw) =>
    `<rect x="13" y="5" width="22" height="38" rx="4.5" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="16" y="10" width="16" height="25" rx="1.5" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.7}"/>`
    + `<line x1="21" y1="39" x2="27" y2="39" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`,

  icon_robot: (fill, st, sw) =>
    `<line x1="24" y1="6" x2="24" y2="12" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`
    + `<circle cx="24" cy="5.5" r="2" fill="${st}"/>`
    + `<rect x="9" y="12" width="30" height="24" rx="6" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="18" cy="22" r="2.6" fill="${st}"/><circle cx="30" cy="22" r="2.6" fill="${st}"/>`
    + `<path d="M18 30 H30 M6 20 V28 M42 20 V28 M17 36 V42 M31 36 V42" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`,

  icon_uav: (fill, st, sw) =>
    `<rect x="17" y="19" width="14" height="10" rx="3" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M17 21 L10 14 M31 21 L38 14 M17 27 L10 34 M31 27 L38 34" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`
    + `<ellipse cx="10" cy="13" rx="6" ry="2.2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.85}"/>`
    + `<ellipse cx="38" cy="13" rx="6" ry="2.2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.85}"/>`
    + `<ellipse cx="10" cy="35" rx="6" ry="2.2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.85}"/>`
    + `<ellipse cx="38" cy="35" rx="6" ry="2.2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.85}"/>`,

  icon_solar: (fill, st, sw) =>
    `<polygon points="10,12 38,12 43,32 5,32" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`
    + `<path d="M19 12 L16 32 M29 12 L32 32 M7.5 22 H40.5 M24 32 V40 M16 40 H32" stroke="${st}" stroke-width="${sw * 0.9}" stroke-linecap="round"/>`,

  icon_battery: (fill, st, sw) =>
    `<rect x="7" y="14" width="31" height="20" rx="4" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="38" y="19" width="4" height="10" rx="1.5" fill="${st}"/>`
    + `<polygon points="24,17 18,25 23,25 21,31 28,23 23,23" fill="${st}"/>`,

  icon_user: (fill, st, sw) =>
    `<circle cx="24" cy="15" r="7.5" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M9 41 C9 32 15.5 27 24 27 C32.5 27 39 32 39 41 Z" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`,

  // ---- AI, Algorithms & Scientific Elements (12) ----
  icon_brain: (fill, st, sw) =>
    `<circle cx="11" cy="15" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="11" cy="33" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="10" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="24" r="3.5" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="38" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="37" cy="17" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="37" cy="31" r="3.2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M14 14 L21 11 M14 16 L21 23 M14 32 L21 25 M14 34 L21 37 M27 11 L34 16 M27 23 L34 18 M27 25 L34 30 M27 37 L34 32" stroke="${st}" stroke-width="${sw * 0.8}"/>`,

  icon_tensor: (fill, st, sw) =>
    `<rect x="16" y="7" width="22" height="22" rx="2" fill="${fill}" stroke="${st}" stroke-width="${sw * 0.9}"/>`
    + `<rect x="12" y="12" width="22" height="22" rx="2" fill="#ffffff" stroke="${st}" stroke-width="${sw * 0.9}"/>`
    + `<rect x="8" y="17" width="22" height="22" rx="2" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M15 17 V39 M23 17 V39 M8 24 H30 M8 32 H30" stroke="${st}" stroke-width="${sw * 0.7}"/>`,

  icon_matrix: (fill, st, sw) =>
    `<rect x="8" y="8" width="32" height="32" rx="3" fill="#ffffff" stroke="${st}" stroke-width="${sw}"/>`
    + `<rect x="8" y="8" width="10.6" height="10.6" fill="${st}" opacity="0.82"/>`
    + `<rect x="18.6" y="18.6" width="10.8" height="10.8" fill="${st}" opacity="0.72"/>`
    + `<rect x="29.4" y="29.4" width="10.6" height="10.6" fill="${st}" opacity="0.85"/>`
    + `<rect x="18.6" y="8" width="10.8" height="10.6" fill="${fill}"/><rect x="8" y="18.6" width="10.6" height="10.8" fill="${fill}"/>`
    + `<path d="M18.6 8 V40 M29.4 8 V40 M8 18.6 H40 M8 29.4 H40" stroke="${st}" stroke-width="${sw * 0.7}"/>`,

  icon_lock: (fill, st, sw) =>
    `<path d="M16 21 V15 A8 8 0 0 1 32 15 V21" fill="none" stroke="${st}" stroke-width="${sw * 1.1}" stroke-linecap="round"/>`
    + `<rect x="10" y="21" width="28" height="20" rx="4" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="29.5" r="2.6" fill="${st}"/><line x1="24" y1="32" x2="24" y2="36" stroke="${st}" stroke-width="${sw}" stroke-linecap="round"/>`,

  icon_shield: (fill, st, sw) =>
    `<path d="M24 5 L39 11 V23 C39 33 32 39.5 24 43 C16 39.5 9 33 9 23 V11 Z" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`
    + `<path d="M17.5 24 L22 28.5 L31 19" fill="none" stroke="${st}" stroke-width="${sw * 1.15}" stroke-linecap="round" stroke-linejoin="round"/>`,

  icon_clock: (fill, st, sw) =>
    `<circle cx="24" cy="24" r="17" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M24 13 V24 L31.5 28.5" fill="none" stroke="${st}" stroke-width="${sw * 1.1}" stroke-linecap="round" stroke-linejoin="round"/>`,

  icon_filter: (fill, st, sw) =>
    `<polygon points="7,9 41,9 28,25 28,39 20,35 20,25" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`,

  icon_gear: (fill, st, sw) =>
    `<circle cx="24" cy="24" r="11" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="24" cy="24" r="4.5" fill="#ffffff" stroke="${st}" stroke-width="${sw}"/>`
    + `<path d="M24 7 V12 M24 36 V41 M7 24 H12 M36 24 H41 M12 12 L15.8 15.8 M32.2 32.2 L36 36 M36 12 L32.2 15.8 M15.8 32.2 L12 36" stroke="${st}" stroke-width="${sw * 1.15}" stroke-linecap="round"/>`,

  icon_doc: (fill, st, sw) =>
    `<path d="M11 6 H29 L37 14 V42 H11 Z" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linejoin="round"/>`
    + `<path d="M29 6 V14 H37 M16 22 H32 M16 28 H32 M16 34 H26" fill="none" stroke="${st}" stroke-width="${sw * 0.9}" stroke-linecap="round"/>`,

  icon_image: (fill, st, sw) =>
    `<rect x="7" y="9" width="34" height="30" rx="4" fill="${fill}" stroke="${st}" stroke-width="${sw}"/>`
    + `<circle cx="17" cy="18" r="3" fill="${st}"/>`
    + `<path d="M8 35 L18 24 L25 31 L31 25 L40 35" fill="none" stroke="${st}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`,

  icon_flask: (fill, st, sw) =>
    `<path d="M18 7 H30 M20 7 V17 L10 35 C8.8 37.5 10.6 41 13.5 41 H34.5 C37.4 41 39.2 37.5 38 35 L28 17 V7" fill="${fill}" stroke="${st}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`
    + `<line x1="14" y1="30" x2="34" y2="30" stroke="${st}" stroke-width="${sw * 0.9}"/>`,

  icon_dna: (fill, st, sw) =>
    `<path d="M14 7 C14 16, 34 16, 34 24 C34 32, 14 32, 14 41" fill="none" stroke="${st}" stroke-width="${sw * 1.1}" stroke-linecap="round"/>`
    + `<path d="M34 7 C34 16, 14 16, 14 24 C14 32, 34 32, 34 41" fill="none" stroke="${st}" stroke-width="${sw * 1.1}" stroke-linecap="round" stroke-dasharray="none"/>`
    + `<path d="M16 12 H32 M18 18 H30 M18 30 H30 M16 36 H32" stroke="${st}" stroke-width="${sw * 0.85}" stroke-linecap="round"/>`,
};

export function isSciSpecialShape(shapeType) {
  return Boolean(ICON_PATHS[shapeType]) || ["table3", "scalebar", "legend_strip", "subfig_badge"].includes(shapeType);
}

export function renderSciSpecialMarkup(shapeType, x, y, w, h, f, op, st, sw, customText = "") {
  const fill = hexRgba(f || "#2563eb", Math.max(op ?? 0.14, 0.12));
  const stroke = st || "#2563eb";
  const width = Math.max(w || 48, 16);
  const height = Math.max(h || 48, 16);

  if (ICON_PATHS[shapeType]) {
    const sx = width / 48, sy = height / 48;
    const adjSw = Math.max(1.2, sw || 1.7);
    const body = ICON_PATHS[shapeType](fill, stroke, adjSw)
      .replace(/<(path|circle|rect|line|polyline|polygon|ellipse)\b/g, '<$1 vector-effect="non-scaling-stroke"');
    return `<rect data-hit-pad="1" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${width.toFixed(1)}" height="${height.toFixed(1)}" fill="transparent"/>`
      + `<g transform="translate(${x.toFixed(1)},${y.toFixed(1)}) scale(${sx.toFixed(4)},${sy.toFixed(4)})">${body}</g>`;
  }

  if (shapeType === "table3") {
    const r1 = y + height * 0.28;
    const r2 = y + height * 0.64;
    const fs = Math.max(6, Math.min(12, height * 0.14, width * 0.066));
    return `<g>
      <rect x="${x}" y="${y}" width="${width}" height="${height}" fill="#ffffff" fill-opacity="0.96"/>
      <line x1="${x}" y1="${y + 1}" x2="${x + width}" y2="${y + 1}" stroke="#0f172a" stroke-width="1.8"/>
      <line x1="${x}" y1="${r1.toFixed(1)}" x2="${x + width}" y2="${r1.toFixed(1)}" stroke="#0f172a" stroke-width="0.9"/>
      <line x1="${x}" y1="${(y + height - 1).toFixed(1)}" x2="${x + width}" y2="${(y + height - 1).toFixed(1)}" stroke="#0f172a" stroke-width="1.8"/>
      <text x="${(x + width * 0.18).toFixed(1)}" y="${(y + height * 0.19).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="#0f172a">方法</text>
      <text x="${(x + width * 0.54).toFixed(1)}" y="${(y + height * 0.19).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="#0f172a">指标 A</text>
      <text x="${(x + width * 0.84).toFixed(1)}" y="${(y + height * 0.19).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="#0f172a">指标 B</text>
      <text x="${(x + width * 0.18).toFixed(1)}" y="${(r1 + (r2 - r1) * 0.62).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" fill="#334155">基线</text>
      <text x="${(x + width * 0.54).toFixed(1)}" y="${(r1 + (r2 - r1) * 0.62).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" fill="#334155">82.4%</text>
      <text x="${(x + width * 0.84).toFixed(1)}" y="${(r1 + (r2 - r1) * 0.62).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" fill="#334155">18.2ms</text>
      <text x="${(x + width * 0.18).toFixed(1)}" y="${(r2 + (y + height - r2) * 0.58).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="${stroke}">本文</text>
      <text x="${(x + width * 0.54).toFixed(1)}" y="${(r2 + (y + height - r2) * 0.58).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="${stroke}">93.6%</text>
      <text x="${(x + width * 0.84).toFixed(1)}" y="${(r2 + (y + height - r2) * 0.58).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="${stroke}">11.4ms</text>
    </g>`;
  }

  if (shapeType === "scalebar") {
    const by = y + height * 0.68;
    const tick = Math.min(8, height * 0.25);
    const fs = Math.max(8, Math.min(12, height * 0.34));
    return `<g>
      <rect x="${x}" y="${y}" width="${width}" height="${height}" rx="4" fill="#ffffff" fill-opacity="0.88"/>
      <line x1="${x + 8}" y1="${by.toFixed(1)}" x2="${x + width - 8}" y2="${by.toFixed(1)}" stroke="${stroke}" stroke-width="2.2"/>
      <line x1="${x + 8}" y1="${(by - tick).toFixed(1)}" x2="${x + 8}" y2="${(by + tick * 0.5).toFixed(1)}" stroke="${stroke}" stroke-width="1.6"/>
      <line x1="${x + width - 8}" y1="${(by - tick).toFixed(1)}" x2="${x + width - 8}" y2="${(by + tick * 0.5).toFixed(1)}" stroke="${stroke}" stroke-width="1.6"/>
      <text x="${(x + width / 2).toFixed(1)}" y="${(by - 5).toFixed(1)}" text-anchor="middle" font-size="${fs.toFixed(1)}" font-weight="700" fill="#0f172a">50 μm</text>
    </g>`;
  }

  if (shapeType === "legend_strip") {
    const seg = width / 3;
    const swBox = Math.max(6, Math.min(11, seg * 0.18, height * 0.34));
    const fs = Math.max(5.8, Math.min(11.5, height * 0.42, (seg - swBox - 8) / 3.2));
    const cy = y + height * 0.5;
    const cols = ["#3C5488", "#00A087", "#E64B35"];
    const lbls = ["控制流", "数据流", "反馈流"];
    const parts = cols.map((c, i) => {
      const sx = x + i * seg + Math.max(4, seg * 0.08);
      return `<rect x="${sx.toFixed(1)}" y="${(cy - swBox * 0.42).toFixed(1)}" width="${swBox.toFixed(1)}" height="${(swBox * 0.84).toFixed(1)}" rx="2" fill="${c}"/>`
        + `<text x="${(sx + swBox + 3).toFixed(1)}" y="${(cy + fs * 0.34).toFixed(1)}" font-size="${fs.toFixed(1)}" font-weight="600" fill="#0f172a">${lbls[i]}</text>`;
    }).join("");
    return `<g><rect x="${x}" y="${y}" width="${width}" height="${height}" rx="6" fill="#ffffff" fill-opacity="0.94" stroke="#cbd5e1" stroke-width="1"/>${parts}</g>`;
  }

  // subfig_badge: crisp bold Nature/IEEE panel label (a), (b), (c)...
  const fs = Math.max(12, Math.min(24, height * 0.62));
  const safeLbl = String(customText || "(a)").replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return `<g>
    <rect x="${x}" y="${y}" width="${width}" height="${height}" rx="6" fill="#ffffff" fill-opacity="0.94" stroke="${stroke}" stroke-width="1.2"/>
    <text x="${(x + width / 2).toFixed(1)}" y="${(y + height / 2 + fs * 0.34).toFixed(1)}" text-anchor="middle" font-family="Arial, Noto Sans SC, sans-serif" font-size="${fs.toFixed(1)}" font-weight="700" fill="#0f172a">${safeLbl}</text>
  </g>`;
}
