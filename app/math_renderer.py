"""Offline pure-vector LaTeX math renderer (matplotlib STIX SVG paths) and 0.1s local
deterministic canvas auto-fixes for SciFigureStudio."""
from __future__ import annotations

from chart_fonts import CJK_CHAIN, ensure_cjk_fonts
import functools
import hashlib
import io
import logging
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.math")
_MPL_LOCK = threading.Lock()
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _normalize_latex(raw: str) -> str:
    txt = str(raw or "").strip()
    if txt.startswith("$$") and txt.endswith("$$") and len(txt) > 4:
        txt = txt[2:-2].strip()
    elif txt.startswith("$") and txt.endswith("$") and len(txt) > 2:
        txt = txt[1:-1].strip()
    # Map common WPS/LaTeX convenience commands to matplotlib STIX equivalents
    txt = re.sub(r"\\text\{([^}]*)\}", r"\\mathrm{\1}", txt)
    txt = re.sub(r"\\operatorname\{([^}]*)\}", r"\\mathrm{\1}", txt)
    txt = re.sub(r"\\le(?![a-zA-Z])", r"\\leq", txt)
    txt = re.sub(r"\\ge(?![a-zA-Z])", r"\\geq", txt)
    txt = re.sub(r"\\land(?![a-zA-Z])", r"\\wedge", txt)
    txt = re.sub(r"\\lor(?![a-zA-Z])", r"\\vee", txt)
    txt = txt.replace(r"\argmax", r"\mathrm{arg\,max}").replace(r"\argmin", r"\mathrm{arg\,min}")
    txt = txt.replace(r"\implies", r"\Rightarrow").replace(r"\iff", r"\Leftrightarrow")
    txt = txt.replace(r"\dots", r"\ldots")
    return txt


def _namespace_svg_ids(svg_body: str, prefix: str) -> str:
    """Prefix every SVG id / href / url(#id) so multiple formulas coexist with zero ID collisions."""
    ids = set(re.findall(r'\bid="([^"]+)"', svg_body))
    if not ids:
        return svg_body
    out = svg_body
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}_{old_id}"
        out = out.replace(f'id="{old_id}"', f'id="{new_id}"')
        out = out.replace(f'href="#{old_id}"', f'href="#{new_id}"')
        out = out.replace(f'xlink:href="#{old_id}"', f'xlink:href="#{new_id}"')
        out = out.replace(f'url(#{old_id})', f'url(#{new_id})')
    return out


@functools.lru_cache(maxsize=256)
def _render_cached(expr: str, color: str, font_size: float) -> Tuple[str, float, float]:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.backends.backend_svg import FigureCanvasSVG
    from matplotlib.figure import Figure

    has_cjk = bool(_CJK_RE.search(expr))
    with _MPL_LOCK:
        matplotlib.rcParams["svg.fonttype"] = "path"
        if has_cjk:
            ensure_cjk_fonts()
            from matplotlib import font_manager as fm
            known = {f.name for f in fm.fontManager.ttflist}
            cjk_fam = next((n for n in CJK_CHAIN if n in known), "Microsoft YaHei")
            matplotlib.rcParams["font.sans-serif"] = [cjk_fam, "DejaVu Sans"]
            matplotlib.rcParams["mathtext.fontset"] = "custom"
            matplotlib.rcParams["mathtext.rm"] = cjk_fam
            matplotlib.rcParams["mathtext.sf"] = cjk_fam
            matplotlib.rcParams["mathtext.it"] = "STIXGeneral:italic"
            matplotlib.rcParams["mathtext.bf"] = "STIXGeneral:bold"
            matplotlib.rcParams["mathtext.cal"] = "STIXGeneral:italic"
            try:
                matplotlib.rcParams["mathtext.fallback"] = "stix"
            except (KeyError, ValueError) as exc:
                LOGGER.debug("mathtext.fallback skipped: %s", exc)
        else:
            matplotlib.rcParams["mathtext.fontset"] = "stix"
        fig = Figure(figsize=(0.01, 0.01), dpi=100)
        FigureCanvasSVG(fig)
        fig.patch.set_alpha(0.0)
        fig.text(0.0, 0.0, f"${expr}$", fontsize=font_size, color=color)
        buf = io.BytesIO()
        fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.04, transparent=True)
        raw = buf.getvalue().decode("utf-8")

    # Strip XML/DOCTYPE prolog, matplotlib's global <style> (which would affect parent SVG!), and background patch
    start = raw.find("<svg")
    svg = raw[start:] if start >= 0 else raw
    svg = re.sub(r'<g id="patch_1">.*?</g>', "", svg, flags=re.S)
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = re.sub(r"<style[^>]*>.*?</style>", "", svg, flags=re.S)

    vb_m = re.search(r'viewBox="([^"]+)"', svg)
    w, h = 120.0, 32.0
    if vb_m:
        parts = [float(x) for x in vb_m.group(1).split()]
        if len(parts) == 4:
            w, h = round(parts[2], 1), round(parts[3], 1)

    prefix = "m" + hashlib.sha1(f"{expr}|{color}|{font_size}".encode("utf-8")).hexdigest()[:7]
    svg = _namespace_svg_ids(svg, prefix)
    # Mirror xlink:href with standard SVG2 href for maximum renderer compatibility
    svg = re.sub(r'xlink:href="(#[^"]+)"', r'xlink:href="\1" href="\1"', svg)
    svg = re.sub(r'\s+(?:width|height)="[^"]+"', "", svg, count=2)
    svg = svg.replace("<svg ", '<svg preserveAspectRatio="xMidYMid meet" ', 1)

    # Extract pure inner content (no nested <svg>!) for clean embedding into parent figure SVG
    inner = re.sub(r"^<svg[^>]*>", "", svg, count=1)
    inner = re.sub(r"</svg>\s*$", "", inner, count=1).strip()
    return svg, inner, w, h


_ENV_RE = re.compile(r"\\begin\{(pmatrix|bmatrix|vmatrix|Bmatrix|matrix|cases|aligned|align\*?)\}([\s\S]*?)\\end\{\1\}")


def _split_top_level_newlines(expr: str) -> List[str]:
    """Split on LaTeX linebreaks \\\\ ONLY at environment nesting depth 0."""
    lines: List[str] = []
    depth = 0
    i = 0
    start = 0
    n = len(expr)
    while i < n:
        if expr.startswith(r"\begin{", i):
            depth += 1
            i += 7
            continue
        if expr.startswith(r"\end{", i):
            depth = max(0, depth - 1)
            i += 5
            continue
        if depth == 0 and expr.startswith(r"\\", i) and not expr.startswith(r"\\[", i):
            seg = expr[start:i].strip()
            if seg:
                lines.append(seg)
            i += 2
            start = i
            continue
        i += 1
    tail = expr[start:].strip()
    if tail:
        lines.append(tail)
    return lines


def _draw_delim(kind: str, side: str, x: float, y: float, h: float, color: str) -> Tuple[str, float]:
    """Return crisp scalable vector SVG delimiter path and its width."""
    sw = max(1.15, min(2.0, h * 0.025))
    y0, y1, ym = y, y + h, y + h / 2.0
    if kind == "vmatrix":
        return f'<line x1="{x + 3:.1f}" y1="{y0:.1f}" x2="{x + 3:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="{sw:.2f}" stroke-linecap="round"/>', 6.5
    if kind == "bmatrix":
        w = 6.5
        if side == "L":
            d = f"M{x + w:.1f},{y0:.1f} H{x + 1.5:.1f} V{y1:.1f} H{x + w:.1f}"
        else:
            d = f"M{x:.1f},{y0:.1f} H{x + w - 1.5:.1f} V{y1:.1f} H{x:.1f}"
        return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw:.2f}" stroke-linecap="square" stroke-linejoin="miter"/>', w + 2.0
    if kind == "pmatrix":
        w = min(10.0, max(6.5, h * 0.14))
        if side == "L":
            d = f"M{x + w:.1f},{y0:.1f} C{x + 1.2:.1f},{y0 + h * 0.25:.1f} {x + 1.2:.1f},{y1 - h * 0.25:.1f} {x + w:.1f},{y1:.1f}"
        else:
            d = f"M{x:.1f},{y0:.1f} C{x + w - 1.2:.1f},{y0 + h * 0.25:.1f} {x + w - 1.2:.1f},{y1 - h * 0.25:.1f} {x:.1f},{y1:.1f}"
        return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw:.2f}" stroke-linecap="round"/>', w + 1.5
    if kind in ("Bmatrix", "cases"):
        w = min(11.0, max(7.5, h * 0.16))
        if side == "L":
            mx = x + w * 0.52
            d = (
                f"M{x + w:.1f},{y0:.1f} Q{mx:.1f},{y0:.1f} {mx:.1f},{y0 + h * 0.22:.1f} "
                f"L{mx:.1f},{ym - h * 0.08:.1f} Q{mx:.1f},{ym:.1f} {x + 1.0:.1f},{ym:.1f} "
                f"Q{mx:.1f},{ym:.1f} {mx:.1f},{ym + h * 0.08:.1f} "
                f"L{mx:.1f},{y1 - h * 0.22:.1f} Q{mx:.1f},{y1:.1f} {x + w:.1f},{y1:.1f}"
            )
            return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw:.2f}" stroke-linecap="round"/>', w + 2.5
        if kind == "Bmatrix":
            mx = x + w * 0.48
            d = (
                f"M{x:.1f},{y0:.1f} Q{mx:.1f},{y0:.1f} {mx:.1f},{y0 + h * 0.22:.1f} "
                f"L{mx:.1f},{ym - h * 0.08:.1f} Q{mx:.1f},{ym:.1f} {x + w - 1.0:.1f},{ym:.1f} "
                f"Q{mx:.1f},{ym:.1f} {mx:.1f},{ym + h * 0.08:.1f} "
                f"L{mx:.1f},{y1 - h * 0.22:.1f} Q{mx:.1f},{y1:.1f} {x:.1f},{y1:.1f}"
            )
            return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw:.2f}" stroke-linecap="round"/>', w + 2.5
    return "", 0.0


def _wrap_composed_svg(inner: str, w: float, h: float) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {w:.1f} {h:.1f}" preserveAspectRatio="xMidYMid meet">{inner}</svg>'
    )


def _render_composite_expr(expr: str, color: str, font_size: float, _depth: int = 0) -> Tuple[str, str, float, float]:
    """Render matrices (incl. multiple multiplied matrices), piecewise cases, aligned systems, and multi-line formulas."""
    top_lines = _split_top_level_newlines(expr) if _depth == 0 else [expr]
    if len(top_lines) >= 2:
        rendered = []
        for idx, ln in enumerate(top_lines):
            _, l_in, lw, lh = _render_composite_expr(ln, color, font_size, _depth + 1)
            rendered.append((_namespace_svg_ids(l_in, f"ln{idx}"), lw, lh))
        gap = max(6.0, font_size * 0.42)
        total_w = round(max(r[1] for r in rendered) + 6.0, 1)
        total_h = round(sum(r[2] for r in rendered) + gap * max(0, len(rendered) - 1) + 4.0, 1)
        parts_ln = []
        cy = 2.0
        for l_in, _lw, lh in rendered:
            parts_ln.append(f'<g transform="translate(3.0,{cy:.1f})">{l_in}</g>')
            cy += lh + gap
        inner_ln = "".join(parts_ln)
        return _wrap_composed_svg(inner_ln, total_w, total_h), inner_ln, total_w, total_h

    m = _ENV_RE.search(expr)
    if m and _depth <= 6:
        env = m.group(1)
        is_aligned = env.startswith("align")
        prefix = expr[:m.start()].strip()
        body = m.group(2).strip()
        suffix = expr[m.end():].strip()

        raw_rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
        if not raw_rows:
            raise ValueError("Empty matrix, cases, or aligned environment.")
        grid: List[List[Tuple[str, float, float]]] = []
        max_cols = 1
        for r_idx, row_str in enumerate(raw_rows):
            cells = [c.strip() for c in row_str.split("&")]
            max_cols = max(max_cols, len(cells))
            row_rendered: List[Tuple[str, float, float]] = []
            for c_idx, cell_expr in enumerate(cells):
                if not cell_expr:
                    row_rendered.append(("", 6.0, font_size))
                else:
                    if is_aligned and c_idx % 2 == 1 and cell_expr.startswith(("=", "<", ">", r"\le", r"\ge", r"\approx", r"\equiv")):
                        cell_expr = r"\;" + cell_expr
                    _, c_in, cw, ch = _render_cached(cell_expr, color, font_size)
                    c_in = _namespace_svg_ids(c_in, f"d{_depth}r{r_idx}c{c_idx}")
                    row_rendered.append((c_in, cw, ch))
            grid.append(row_rendered)

        for row in grid:
            while len(row) < max_cols:
                row.append(("", 6.0, font_size))

        col_w = [max(row[c][1] for row in grid) for c in range(max_cols)]
        row_h = [max(cell[2] for cell in row) for row in grid]
        col_gap = 3.5 if is_aligned else max(10.0, font_size * 0.72)
        row_gap = max(5.0, font_size * 0.38)
        mat_w = sum(col_w) + col_gap * max(0, max_cols - 1)
        mat_h = sum(row_h) + row_gap * max(0, len(grid) - 1) + 6.0

        pref_in, pw, ph = ("", 0.0, 0.0)
        if prefix:
            _, pref_in, pw, ph = _render_cached(prefix, color, font_size)
            pref_in = _namespace_svg_ids(pref_in, f"pre{_depth}")
        suff_in, sw, sh = ("", 0.0, 0.0)
        if suffix:
            _, suff_in, sw, sh = _render_composite_expr(suffix, color, font_size, _depth + 1)
            suff_in = _namespace_svg_ids(suff_in, f"suf{_depth}")

        total_h = max(mat_h, ph, sh) + 4.0
        parts: List[str] = []
        cur_x = 2.0
        if pref_in:
            py = (total_h - ph) / 2.0
            parts.append(f'<g transform="translate({cur_x:.1f},{py:.1f})">{pref_in}</g>')
            cur_x += pw + 5.0

        mat_y = (total_h - mat_h) / 2.0
        ld_svg, ld_w = ("", 0.0) if is_aligned else _draw_delim(env, "L", cur_x, mat_y + 1.0, mat_h - 2.0, color)
        if ld_svg:
            parts.append(ld_svg)
            cur_x += ld_w + 3.0

        cell_y = mat_y + 3.0
        for r_idx, row in enumerate(grid):
            cx = cur_x
            rh = row_h[r_idx]
            for c_idx, (c_in, cw, ch) in enumerate(row):
                if c_in:
                    if env == "cases" or (is_aligned and c_idx % 2 == 1):
                        align_x = cx
                    elif is_aligned and c_idx % 2 == 0:
                        align_x = cx + (col_w[c_idx] - cw)
                    else:
                        align_x = cx + (col_w[c_idx] - cw) / 2.0
                    align_y = cell_y + (rh - ch) / 2.0
                    parts.append(f'<g transform="translate({align_x:.1f},{align_y:.1f})">{c_in}</g>')
                cx += col_w[c_idx] + col_gap
            cell_y += rh + row_gap
        cur_x += mat_w + (0.0 if is_aligned else 3.0)

        rd_svg, rd_w = ("", 0.0) if is_aligned else _draw_delim(env, "R", cur_x, mat_y + 1.0, mat_h - 2.0, color)
        if rd_svg:
            parts.append(rd_svg)
            cur_x += rd_w + 2.0

        if suff_in:
            cur_x += 3.5
            sy = (total_h - sh) / 2.0
            parts.append(f'<g transform="translate({cur_x:.1f},{sy:.1f})">{suff_in}</g>')
            cur_x += sw

        total_w = round(cur_x + 3.0, 1)
        total_h = round(total_h, 1)
        inner = "".join(parts)
        return _wrap_composed_svg(inner, total_w, total_h), inner, total_w, total_h

    return _render_cached(expr, color, font_size)


def render_latex_svg(latex: str, color: str = "#0f172a", font_size: float = 16.0) -> Dict[str, Any]:
    """Render any LaTeX math expression (including WPS matrices, cases & multi-line) into pure vector SVG."""
    expr = _normalize_latex(latex)
    if not expr:
        return {"ok": False, "code": "ERR_MATH_SYNTAX", "error": "Empty LaTeX expression."}
    if len(expr) > 700:
        return {"ok": False, "code": "ERR_MATH_SYNTAX", "error": "Formula exceeds 700 characters."}
    safe_color = color if re.match(r"^#[0-9a-fA-F]{3,8}$", str(color or "")) else "#0f172a"
    safe_fs = max(8.0, min(48.0, float(font_size or 16.0)))
    try:
        svg, inner, w, h = _render_composite_expr(expr, safe_color, safe_fs)
        return {
            "ok": True, "latex": expr, "svg": svg, "innerGroup": inner,
            "width": w, "height": h, "color": safe_color, "fontSize": safe_fs,
        }
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        LOGGER.warning("LaTeX math render failed for %r: %s", expr, exc)
        return {"ok": False, "code": "ERR_MATH_SYNTAX", "error": str(exc)}


# ---------------------------------------------------------------------------
# Fast 0.1s Deterministic Local Fixes (No slow CLI roundtrip for routine polish!)
# ---------------------------------------------------------------------------
def _boxes_overlap(a: Dict[str, float], b: Dict[str, float], pad: float = 1.5) -> Tuple[float, float]:
    ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) + pad
    oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) + pad
    return ox, oy


def run_fast_local_fix(
    store: Any,
    fig_id: str,
    action: str,
    selected_ids: List[str],
    *,
    client_bboxes: Optional[Dict[str, Dict[str, Any]]] = None,
    client_overlaps: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """Execute instant deterministic canvas cleanups locally in <100ms, pushing 1 undo checkpoint."""
    insp = store.inspect_scene(fig_id)
    if not insp.get("ok"):
        return insp

    elements = insp.get("elements") or []
    el_map = {e["id"]: e for e in elements}
    fig_w = float((insp.get("canvas") or {}).get("width") or 960)
    fig_h = float((insp.get("canvas") or {}).get("height") or 600)
    ops: List[Dict[str, Any]] = []
    details: List[str] = []
    note = "本地瞬时优化"

    if action == "fix_punct":
        note = "一键修中文标点"
        pat = re.compile(r"([\u4e00-\u9fff]{2,})\s+([\u4e00-\u9fff]{2,})")
        for el in elements:
            if el.get("kind") != "text" or el.get("locked"):
                continue
            txt = str(el.get("text") or "")
            if len(txt) < 6 or not pat.search(txt):
                continue
            fixed = txt
            while pat.search(fixed):
                fixed = pat.sub(r"\1、\2", fixed)
            if fixed != txt:
                ops.append({"op": "edit_text", "id": el["id"], "text": fixed})
                details.append(f"{txt[:12]} → {fixed[:12]}")

    elif action == "fix_halo":
        note = "一键加挡线白底"
        connectors = [e for e in elements if e.get("kind") == "connector" and e.get("bbox")]
        targets = [el_map[i] for i in selected_ids if i in el_map and el_map[i].get("kind") == "text"]
        if not targets:
            for el in elements:
                if el.get("kind") != "text" or el.get("locked") or el.get("whiteHalo") or not el.get("bbox"):
                    continue
                for cn in connectors:
                    ox, oy = _boxes_overlap(el["bbox"], cn["bbox"], pad=4.0)
                    if ox > 0 and oy > 0:
                        targets.append(el)
                        break
        for el in targets:
            if el.get("locked"):
                continue
            ops.append({"op": "edit_text", "id": el["id"], "white_halo": True})
            details.append(str(el.get("text") or el.get("label") or el["id"])[:14])

    elif action == "fix_align":
        note = "一键对齐分布"
        ids = [i for i in selected_ids if i in el_map and not el_map[i].get("locked") and el_map[i].get("bbox")]
        if len(ids) >= 2:
            bbs = [el_map[i]["bbox"] for i in ids]
            span_x = max(b["x"] + b["w"] for b in bbs) - min(b["x"] for b in bbs)
            span_y = max(b["y"] + b["h"] for b in bbs) - min(b["y"] for b in bbs)
            if span_x >= span_y:
                ops.append({"op": "align_distribute", "mode": "vcenter", "ids": ids})
                if len(ids) >= 3:
                    ops.append({"op": "align_distribute", "mode": "distribute_h", "ids": ids})
                details.append(f"横向居中对齐 {len(ids)} 项")
            else:
                ops.append({"op": "align_distribute", "mode": "hcenter", "ids": ids})
                if len(ids) >= 3:
                    ops.append({"op": "align_distribute", "mode": "distribute_v", "ids": ids})
                details.append(f"纵向居中对齐 {len(ids)} 项")
        else:
            mods = [e for e in elements if e.get("kind") in ("module", "asset3d", "microplot") and not e.get("locked") and e.get("bbox")]
            mods.sort(key=lambda e: e["bbox"]["y"])
            rows: List[List[Dict[str, Any]]] = []
            for m in mods:
                cy = m["bbox"]["y"] + m["bbox"]["h"] / 2
                placed = False
                for row in rows:
                    rcy = row[0]["bbox"]["y"] + row[0]["bbox"]["h"] / 2
                    if abs(cy - rcy) <= 14:
                        row.append(m)
                        placed = True
                        break
                if not placed:
                    rows.append([m])
            for row in rows:
                if len(row) >= 2:
                    rids = [m["id"] for m in row]
                    ops.append({"op": "align_distribute", "mode": "vcenter", "ids": rids})
                    details.append(f"对齐同排 {len(rids)} 个模块")

    elif action == "fix_overlap":
        note = "一键散开重叠"
        work_bb: Dict[str, Dict[str, float]] = {}
        for el in elements:
            if el.get("kind") not in ("text", "formula"):
                continue
            eid = el["id"]
            cb = (client_bboxes or {}).get(eid) if isinstance(client_bboxes, dict) else None
            if isinstance(cb, dict) and cb.get("w", cb.get("width", 0)) > 1 and cb.get("h", cb.get("height", 0)) > 1:
                work_bb[eid] = {
                    "x": float(cb.get("x", 0)),
                    "y": float(cb.get("y", 0)),
                    "w": float(cb.get("w", cb.get("width", 10))),
                    "h": float(cb.get("h", cb.get("height", 10))),
                }
            elif el.get("bbox"):
                b = el["bbox"]
                work_bb[eid] = {"x": float(b["x"]), "y": float(b["y"]), "w": float(b["w"]), "h": float(b["h"])}

        nudged: Dict[str, List[float]] = {}
        text_ids = list(work_bb.keys())

        for pass_idx in range(6):
            pairs: List[Tuple[str, str]] = []
            seen_pairs: set[Tuple[str, str]] = set()
            if pass_idx == 0 and isinstance(client_overlaps, list):
                for item in client_overlaps:
                    ids_p = item.get("ids") if isinstance(item, dict) else (item if isinstance(item, list) else [])
                    if isinstance(ids_p, list) and len(ids_p) == 2 and ids_p[0] in work_bb and ids_p[1] in work_bb:
                        key = (min(ids_p[0], ids_p[1]), max(ids_p[0], ids_p[1]))
                        if key not in seen_pairs:
                            seen_pairs.add(key)
                            pairs.append((ids_p[0], ids_p[1]))
            for i in range(len(text_ids)):
                for j in range(i + 1, len(text_ids)):
                    id1, id2 = text_ids[i], text_ids[j]
                    key = (min(id1, id2), max(id1, id2))
                    if key in seen_pairs:
                        continue
                    ox, oy = _boxes_overlap(work_bb[id1], work_bb[id2], pad=0.0)
                    if ox > 2.5 and oy > 2.5:
                        seen_pairs.add(key)
                        pairs.append((id1, id2))
            if not pairs:
                break
            moved_any = False
            for id1, id2 in pairs:
                e1, e2 = el_map.get(id1), el_map.get(id2)
                if not e1 or not e2:
                    continue
                b1, b2 = work_bb[id1], work_bb[id2]
                ox, oy = _boxes_overlap(b1, b2, pad=0.0)
                if ox <= 2.0 or oy <= 2.0:
                    continue
                l1, l2 = bool(e1.get("locked")), bool(e2.get("locked"))
                if l1 and l2:
                    continue
                # Prefer vertical separation when vertical overlap is small or comparable so reading rows stay neat
                prefer_y = oy <= ox * 1.45
                if prefer_y:
                    push = oy + 4.0
                    c1, c2 = b1["y"] + b1["h"] / 2.0, b2["y"] + b2["h"] / 2.0
                    dir_sign = 1.0 if c2 >= c1 else -1.0
                    if not l1 and not l2:
                        d1y, d2y = -dir_sign * (push * 0.45), dir_sign * (push * 0.55)
                        d1x, d2x = 0.0, 0.0
                    elif not l2:
                        d1x, d1y, d2x, d2y = 0.0, 0.0, 0.0, dir_sign * push
                    else:
                        d1x, d1y, d2x, d2y = 0.0, -dir_sign * push, 0.0, 0.0
                else:
                    push = ox + 5.0
                    c1, c2 = b1["x"] + b1["w"] / 2.0, b2["x"] + b2["w"] / 2.0
                    dir_sign = 1.0 if c2 >= c1 else -1.0
                    if not l1 and not l2:
                        d1x, d2x = -dir_sign * (push * 0.45), dir_sign * (push * 0.55)
                        d1y, d2y = 0.0, 0.0
                    elif not l2:
                        d1x, d1y, d2x, d2y = 0.0, 0.0, dir_sign * push, 0.0
                    else:
                        d1x, d1y, d2x, d2y = -dir_sign * push, 0.0, 0.0, 0.0

                for tid, ddx, ddy in ((id1, d1x, d1y), (id2, d2x, d2y)):
                    if abs(ddx) < 0.1 and abs(ddy) < 0.1:
                        continue
                    bb = work_bb[tid]
                    nx = max(6.0, min(fig_w - bb["w"] - 6.0, bb["x"] + ddx))
                    ny = max(6.0, min(fig_h - bb["h"] - 6.0, bb["y"] + ddy))
                    adx, ady = nx - bb["x"], ny - bb["y"]
                    if abs(adx) < 0.1 and abs(ady) < 0.1:
                        continue
                    bb["x"], bb["y"] = nx, ny
                    acc = nudged.setdefault(tid, [0.0, 0.0])
                    acc[0] = round(acc[0] + adx, 1)
                    acc[1] = round(acc[1] + ady, 1)
                    moved_any = True
            if not moved_any:
                break

        for tid, (dx, dy) in nudged.items():
            if abs(dx) >= 0.5 or abs(dy) >= 0.5:
                ops.append({"op": "move", "id": tid, "dx": round(dx, 1), "dy": round(dy, 1)})
                details.append(f"散开 {str(el_map[tid].get('text') or el_map[tid].get('label') or tid)[:12]}")
    else:
        return {"ok": False, "code": "ERR_UNSUPPORTED_OP", "error": f"Unknown quick action: {action}"}

    if not ops:
        return {"ok": True, "changed": 0, "note": note, "summary": "当前画布这项检查已很干净，无需调整。", "details": []}

    res = store.apply_ops(fig_id, ops, actor="ai", note=note)
    return {
        "ok": bool(res.get("ok")),
        "changed": len(ops),
        "note": note,
        "summary": f"{note}完成，已调整 {len(ops)} 处。",
        "details": details[:8],
        "version": res.get("version"),
    }
