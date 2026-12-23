"""Offline pure-vector LaTeX math renderer (matplotlib STIX SVG paths) and 0.1s local
deterministic canvas auto-fixes for SciFigureStudio."""
from __future__ import annotations

import functools
import hashlib
import io
import logging
import re
import threading
from typing import Any, Dict, List, Tuple

LOGGER = logging.getLogger("scifigure.math")
_MPL_LOCK = threading.Lock()


def _normalize_latex(raw: str) -> str:
    txt = str(raw or "").strip()
    if txt.startswith("$$") and txt.endswith("$$") and len(txt) > 4:
        txt = txt[2:-2].strip()
    elif txt.startswith("$") and txt.endswith("$") and len(txt) > 2:
        txt = txt[1:-1].strip()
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

    with _MPL_LOCK:
        matplotlib.rcParams["svg.fonttype"] = "path"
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


def render_latex_svg(latex: str, color: str = "#0f172a", font_size: float = 16.0) -> Dict[str, Any]:
    """Render any LaTeX math expression into pure self-contained vector SVG paths offline."""
    expr = _normalize_latex(latex)
    if not expr:
        return {"ok": False, "code": "ERR_MATH_SYNTAX", "error": "Empty LaTeX expression."}
    if len(expr) > 400:
        return {"ok": False, "code": "ERR_MATH_SYNTAX", "error": "Formula exceeds 400 characters."}
    safe_color = color if re.match(r"^#[0-9a-fA-F]{3,8}$", str(color or "")) else "#0f172a"
    safe_fs = max(8.0, min(48.0, float(font_size or 16.0)))
    try:
        svg, inner, w, h = _render_cached(expr, safe_color, safe_fs)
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


def run_fast_local_fix(store: Any, fig_id: str, action: str, selected_ids: List[str]) -> Dict[str, Any]:
    """Execute instant deterministic canvas cleanups locally in <100ms, pushing 1 undo checkpoint."""
    insp = store.inspect_scene(fig_id)
    if not insp.get("ok"):
        return insp

    elements = insp.get("elements") or []
    el_map = {e["id"]: e for e in elements}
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
            # Auto-snap near-aligned unlocked modules in rows within 12px vertical tolerance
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
        diags = [d for d in insp.get("diagnostics", []) if d.get("code") == "TEXT_OVERLAP"]
        nudged: Dict[str, Tuple[float, float]] = {}
        for d in diags:
            pair = d.get("ids") or []
            if len(pair) != 2:
                continue
            e1, e2 = el_map.get(pair[0]), el_map.get(pair[1])
            if not e1 or not e2 or not e1.get("bbox") or not e2.get("bbox"):
                continue
            b1, b2 = e1["bbox"], e2["bbox"]
            ox, oy = _boxes_overlap(b1, b2, pad=3.0)
            if ox <= 0 or oy <= 0:
                continue
            mover = e2 if not e2.get("locked") else (e1 if not e1.get("locked") else None)
            if mover is None:
                continue
            sign = 1.0 if mover is e2 else -1.0
            if oy <= ox:
                dy = sign * (oy + 3.0) * (1.0 if (b2["y"] >= b1["y"]) else -1.0)
                dx = 0.0
            else:
                dx = sign * (ox + 4.0) * (1.0 if (b2["x"] >= b1["x"]) else -1.0)
                dy = 0.0
            prev = nudged.get(mover["id"], (0.0, 0.0))
            nudged[mover["id"]] = (round(prev[0] + dx, 1), round(prev[1] + dy, 1))
        for tid, (dx, dy) in nudged.items():
            if abs(dx) > 0.1 or abs(dy) > 0.1:
                ops.append({"op": "move", "id": tid, "dx": dx, "dy": dy})
                details.append(f"避让移动 {str(el_map[tid].get('text') or tid)[:12]}")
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
