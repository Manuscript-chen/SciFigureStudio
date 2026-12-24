#!/usr/bin/env python3
"""Executable SVG Component Validation, White-Background Feathering, Studio Brief Parsing,
and Exact-Z-Order In-Place Splicing Toolkit for dachuang-proposal-writer.

Empowers AI agents to cleanly complete the post-studio workflow:
  1. Validate candidate replacement assets before splicing (`validate_candidate_asset`):
     rejects low-res images, dark/muddy backgrounds that clash with white publication figures,
     or broken files; optionally feathers pure-white backgrounds to transparent RGBA PNGs
     (`key_white_to_transparent`) so 3D cutouts blend seamlessly onto translucent slabs.
  2. Parse exported constraints from the Web Studio (`parse_studio_export`): extracts
     global constraints, text edits, in-place restyles, asset swaps, AI search tasks,
     and AI creation tasks into structured executable queues.
  3. Splice replacements into a true-vector SVG at exact original DOM z-order (`splice_svg_file`):
     inserts images/SVGs immediately BEFORE the replaced target inside its parent group,
     hides ONLY non-text geometry (never vanishing <text> labels), applies optional vertical
     safety margins to prevent bumping adjacent labels, and recolors dynamic <marker> arrowheads.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import pathlib
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def _tag(el: ET.Element) -> str:
    return el.tag.split("}", 1)[-1] if "}" in el.tag else el.tag


def _num(val: str, default: float = 0.0) -> float:
    m = re.search(r"-?\d+(?:\.\d+)?", str(val or ""))
    return float(m.group(0)) if m else default


def validate_candidate_asset(img_path: pathlib.Path, min_side: int = 120) -> Dict[str, object]:
    """Audit a candidate raster/SVG asset for publication-grade white-paper splicing readiness."""
    p = pathlib.Path(img_path)
    issues: List[str] = []
    if not p.exists():
        return {"ok": False, "path": str(p), "issues": ["File does not exist"]}
    if p.suffix.lower() == ".svg":
        try:
            root = ET.parse(p).getroot()
            if _tag(root) != "svg":
                issues.append("Root element is not <svg>")
        except Exception as exc:
            issues.append(f"Invalid SVG XML: {exc}")
        return {"ok": len(issues) == 0, "path": str(p), "kind": "svg", "issues": issues}

    try:
        im = Image.open(p).convert("RGBA")
    except Exception as exc:
        return {"ok": False, "path": str(p), "issues": [f"Cannot decode image: {exc}"]}

    w, h = im.size
    if min(w, h) < min_side:
        issues.append(f"Resolution too low ({w}x{h} < {min_side}px min side)")

    arr = np.array(im, dtype=np.float32)
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    alpha = border[:, 3]
    transparent_ratio = float(np.mean(alpha < 25))
    opaque_border = border[alpha >= 25]
    if len(opaque_border) > 0:
        lum = 0.299 * opaque_border[:, 0] + 0.587 * opaque_border[:, 1] + 0.114 * opaque_border[:, 2]
        bright_ratio = float(np.mean(lum >= 228.0))
        mean_lum = float(np.mean(lum))
    else:
        bright_ratio = 1.0
        mean_lum = 255.0

    # Reject dark-box / heavy-colored-backdrop stickers that clash with pure-white journal figures
    clean_bg = transparent_ratio >= 0.35 or bright_ratio >= 0.72
    if not clean_bg:
        issues.append(
            f"Border backdrop is not clean white/transparent (transparent={transparent_ratio*100:.0f}%, "
            f"bright_white={bright_ratio*100:.0f}%, mean_lum={mean_lum:.0f}); key out background or regenerate on pure #FFFFFF"
        )

    return {
        "ok": len(issues) == 0,
        "path": str(p),
        "kind": "raster",
        "size": [w, h],
        "transparent_border_ratio": round(transparent_ratio, 3),
        "bright_border_ratio": round(bright_ratio, 3),
        "issues": issues,
    }


def key_white_to_transparent(img_path: pathlib.Path, out_png: Optional[pathlib.Path] = None, max_dim: int = 900) -> bytes:
    """Flood-fill outer near-white background into smooth feathered transparency so 3D cutouts blend cleanly."""
    im = Image.open(img_path).convert("RGBA")
    if max(im.size) > max_dim:
        im.thumbnail((max_dim, max_dim), Image.LANCZOS)
    arr = np.array(im, dtype=np.int16)
    rgb = arr[:, :, :3]
    min_c = rgb.min(axis=2)
    max_c = rgb.max(axis=2)
    bg_cand = ((max_c - min_c) < 26) & (min_c >= 224)
    h_px, w_px = min_c.shape
    visited = np.zeros((h_px, w_px), dtype=bool)
    stack: List[Tuple[int, int]] = []
    for r in range(h_px):
        if bg_cand[r, 0]:
            visited[r, 0] = True
            stack.append((r, 0))
        if bg_cand[r, w_px - 1]:
            visited[r, w_px - 1] = True
            stack.append((r, w_px - 1))
    for c in range(w_px):
        if bg_cand[0, c] and not visited[0, c]:
            visited[0, c] = True
            stack.append((0, c))
        if bg_cand[h_px - 1, c] and not visited[h_px - 1, c]:
            visited[h_px - 1, c] = True
            stack.append((h_px - 1, c))
    while stack:
        cr, cc = stack.pop()
        for nr, nc in ((cr - 1, cc), (cr + 1, cc), (cr, cc - 1), (cr, cc + 1)):
            if 0 <= nr < h_px and 0 <= nc < w_px and not visited[nr, nc] and bg_cand[nr, nc]:
                visited[nr, nc] = True
                stack.append((nr, nc))

    alpha = arr[:, :, 3].astype(np.float32)
    ramp = np.clip((244.0 - min_c.astype(np.float32)) / 20.0, 0.0, 1.0)
    alpha = np.where(visited, alpha * ramp, alpha)
    out_arr = np.dstack([rgb.clip(0, 255).astype(np.uint8), alpha.clip(0, 255).astype(np.uint8)])
    out_im = Image.fromarray(out_arr, mode="RGBA")
    bb = out_im.getbbox()
    if bb:
        out_im = out_im.crop(bb)
    buf = io.BytesIO()
    out_im.save(buf, format="PNG")
    data = buf.getvalue()
    if out_png is not None:
        out_png.parent.mkdir(parents=True, exist_ok=True)
        out_png.write_bytes(data)
    return data


def parse_studio_export(brief_path: pathlib.Path) -> dict:
    """Parse an exported Desktop JSON (`*_style_constraints.json`) or Mobile Chinese text brief into action queues."""
    p = pathlib.Path(brief_path)
    raw = p.read_text(encoding="utf-8", errors="ignore").strip()
    if raw.startswith("{"):
        data = json.loads(raw)
        return {
            "format": "desktop_json",
            "schema": data.get("schema", "v3"),
            "figure": data.get("figure_name") or data.get("figure", ""),
            "global": data.get("global_constraints") or data.get("global", {}),
            "text_edits": [x for x in (data.get("style_constraints") or []) if x.get("category") == "text"],
            "style_and_swaps": [x for x in (data.get("style_constraints") or []) if x.get("category") != "text"],
            "added_elements": data.get("added_elements") or [],
            "ai_search_tasks": data.get("ai_search_tasks") or [],
            "ai_create_tasks": data.get("ai_create_tasks") or [],
        }

    # Plain Chinese mobile export brief
    queues: Dict[str, List[str]] = {
        "global_lines": [],
        "text_edits": [],
        "icon_swaps": [],
        "part_swaps": [],
        "ai_tasks": [],
    }
    section = "global_lines"
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("一、"):
            section = "text_edits"; continue
        if s.startswith("二、"):
            section = "icon_swaps"; continue
        if s.startswith("三、"):
            section = "part_swaps"; continue
        if s.startswith("四、"):
            section = "ai_tasks"; continue
        if s.startswith("- "):
            queues[section].append(s[2:].strip())
    return {"format": "mobile_text", **queues}


def _approx_bbox(el: ET.Element) -> Optional[Tuple[float, float, float, float]]:
    t = _tag(el)
    if t in ("rect", "image"):
        x, y = _num(el.attrib.get("x")), _num(el.attrib.get("y"))
        w, h = _num(el.attrib.get("width")), _num(el.attrib.get("height"))
        return (x, y, x + w, y + h) if (w > 0 or h > 0) else None
    if t == "circle":
        cx, cy, r = _num(el.attrib.get("cx")), _num(el.attrib.get("cy")), _num(el.attrib.get("r"))
        return (cx - r, cy - r, cx + r, cy + r)
    if t == "ellipse":
        cx, cy = _num(el.attrib.get("cx")), _num(el.attrib.get("cy"))
        rx, ry = _num(el.attrib.get("rx")), _num(el.attrib.get("ry"))
        return (cx - rx, cy - ry, cx + rx, cy + ry)
    if t in ("polygon", "polyline"):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", el.attrib.get("points", ""))]
        if len(nums) >= 4:
            xs, ys = nums[0::2], nums[1::2]
            return (min(xs), min(ys), max(xs), max(ys))
    if t == "g":
        bbs = [b for ch in el if _tag(ch) != "text" and (b := _approx_bbox(ch)) is not None]
        if bbs:
            return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))
    return None


def _ensure_marker(root: ET.Element, hex_color: str, is_start: bool = False) -> str:
    safe = re.sub(r"[^a-zA-Z0-9]", "", hex_color or "#2563eb")
    mid = f"spl_arr_{'s_' if is_start else ''}{safe}"
    defs = None
    for ch in root:
        if _tag(ch) == "defs":
            defs = ch
            break
    if defs is None:
        defs = ET.Element(f"{{{SVG_NS}}}defs")
        root.insert(0, defs)
    for ch in defs:
        if ch.attrib.get("id") == mid:
            return f"url(#{mid})"
    mk = ET.SubElement(defs, f"{{{SVG_NS}}}marker", {
        "id": mid,
        "viewBox": "0 0 14 12",
        "refX": "2" if is_start else "11.5",
        "refY": "6",
        "markerUnits": "userSpaceOnUse",
        "markerWidth": "13",
        "markerHeight": "11",
        "orient": "auto",
    })
    d = "M 12 1 L 1 6 L 12 11 z" if is_start else "M 0 1 L 12 6 L 0 11 z"
    ET.SubElement(mk, f"{{{SVG_NS}}}path", {"d": d, "fill": hex_color})
    return f"url(#{mid})"


def _find_parent_and_el(root: ET.Element, target_id: str) -> Tuple[Optional[ET.Element], Optional[ET.Element]]:
    for parent in root.iter():
        for ch in parent:
            if ch.attrib.get("id") == target_id or ch.attrib.get("data-aid") == target_id:
                return parent, ch
    return None, None


def splice_svg_file(svg_path: pathlib.Path, ops: List[dict], out_svg: pathlib.Path) -> Dict[str, int]:
    """Execute exact-z-order in-place splicing ops onto a true-vector SVG while preserving ALL <text> nodes.

    Supported op dicts:
      - {"op": "text_edit", "match_text": "旧字", "new_text": "新字", "color": "#...", "bold": True, "fs_delta": 2}
      - {"op": "restyle", "target_id": "slab_01", "fill": "#dbeafe", "fill_opacity": "0.52", "edge_fill": "#2563eb", "stroke": "#60a5fa", "dash": "6 4"}
      - {"op": "line_style", "target_id": "flow_01", "color": "#dc2626", "dash": "7 4", "width": "2.4", "bidir": True}
      - {"op": "swap_image", "target_id": "dual_track_isolation", "asset_path": "...", "key_white": True, "pad_y_ratio": 0.08}
      - {"op": "swap_svg", "target_id": "ico_1", "asset_path": "...svg", "pad_y_ratio": 0.0}
    """
    tree = ET.parse(svg_path)
    root = tree.getroot()
    stats = {"text_edits": 0, "restyles": 0, "line_edits": 0, "swaps": 0}

    for idx, op in enumerate(ops, 1):
        kind = op.get("op", "")
        if kind == "text_edit":
            match_txt = op.get("match_text", "")
            target_id = op.get("target_id", "")
            for el in root.iter():
                if _tag(el) != "text":
                    continue
                cur_txt = " ".join("".join(el.itertext()).split()).strip()
                hit = (target_id and el.attrib.get("id") == target_id) or (match_txt and cur_txt == match_txt)
                if not hit:
                    continue
                if "new_text" in op and op["new_text"] is not None:
                    for c in list(el):
                        el.remove(c)
                    el.text = str(op["new_text"])
                if op.get("color"):
                    el.attrib["fill"] = str(op["color"])
                if op.get("bold") is not None:
                    el.attrib["font-weight"] = "bold" if op["bold"] else "normal"
                if op.get("fs_delta"):
                    base_fs = _num(el.attrib.get("font-size"), 12.0)
                    el.attrib["font-size"] = f"{max(7.0, base_fs + float(op['fs_delta'])):g}"
                stats["text_edits"] += 1
                break

        elif kind == "move_scale":
            _, target = _find_parent_and_el(root, op.get("target_id", ""))
            if target is None:
                continue
            dx, dy = float(op.get("dx", 0) or 0), float(op.get("dy", 0) or 0)
            sc = float(op.get("scale", 1.0) or 1.0)
            bb = _approx_bbox(target)
            parts = []
            if dx or dy:
                parts.append(f"translate({dx:g},{dy:g})")
            if bb and abs(sc - 1.0) > 0.002:
                cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                parts.append(f"translate({cx:g},{cy:g}) scale({sc:g}) translate({-cx:g},{-cy:g})")
            if parts:
                old_xf = target.attrib.get("transform", "").strip()
                target.attrib["transform"] = f"{' '.join(parts)} {old_xf}".strip()
                stats["restyles"] += 1

        elif kind == "delete":
            parent, target = _find_parent_and_el(root, op.get("target_id", ""))
            if parent is not None and target is not None:
                parent.remove(target)
                stats["restyles"] += 1

        elif kind == "add_text":
            t_el = ET.SubElement(root, f"{{{SVG_NS}}}text", {
                "x": str(op.get("x", 100)), "y": str(op.get("y", 100)),
                "font-family": "Noto Sans SC, Microsoft YaHei, sans-serif",
                "font-size": str(op.get("font_size", 13)),
                "font-weight": "bold" if op.get("bold", True) else "normal",
                "text-anchor": str(op.get("align", "middle")),
                "fill": str(op.get("color", "#0f172a")),
            })
            if op.get("white_halo", True):
                t_el.attrib.update({"stroke": "#ffffff", "stroke-width": "4.5", "paint-order": "stroke", "data-halo": "true"})
            t_el.text = str(op.get("text", ""))
            stats["text_edits"] += 1

        elif kind == "add_arrow":
            col = str(op.get("color", "#2563eb"))
            ln = ET.SubElement(root, f"{{{SVG_NS}}}line", {
                "x1": str(op.get("x1", 50)), "y1": str(op.get("y1", 50)),
                "x2": str(op.get("x2", 150)), "y2": str(op.get("y2", 50)),
                "stroke": col, "stroke-width": str(op.get("width", 2)), "stroke-linecap": "round",
            })
            if op.get("dash") and str(op["dash"]).lower() != "none":
                ln.attrib["stroke-dasharray"] = str(op["dash"])
            mode = str(op.get("arrow_mode", "end"))
            if mode in ("end", "both"):
                ln.attrib["marker-end"] = _ensure_marker(root, col, False)
            if mode in ("start", "both"):
                ln.attrib["marker-start"] = _ensure_marker(root, col, True)
            stats["line_edits"] += 1

        elif kind == "restyle":
            _, target = _find_parent_and_el(root, op.get("target_id", ""))
            if target is None:
                continue
            shapes = [target] if _tag(target) != "g" else [c for c in target.iter() if _tag(c) in ("rect", "polygon", "path", "ellipse")]
            for si, sh in enumerate(shapes):
                if op.get("fill") and sh.attrib.get("fill", "").lower() != "none":
                    use_edge = op.get("edge_fill") and si == len(shapes) - 1 and len(shapes) >= 2
                    sh.attrib["fill"] = str(op["edge_fill"] if use_edge else op["fill"])
                    if op.get("fill_opacity") and not use_edge:
                        sh.attrib["fill-opacity"] = str(op["fill_opacity"])
                if op.get("stroke"):
                    sh.attrib["stroke"] = str(op["stroke"])
                if op.get("dash") == "none":
                    sh.attrib.pop("stroke-dasharray", None)
                elif op.get("dash"):
                    sh.attrib["stroke-dasharray"] = str(op["dash"])
                if op.get("rx") is not None and _tag(sh) == "rect":
                    sh.attrib["rx"] = str(op["rx"])
            stats["restyles"] += 1

        elif kind == "line_style":
            _, target = _find_parent_and_el(root, op.get("target_id", ""))
            if target is None:
                continue
            lns = [target] if _tag(target) != "g" else [c for c in target.iter() if _tag(c) in ("path", "line", "polyline")]
            col = op.get("color", "")
            for sh in lns:
                if col:
                    sh.attrib["stroke"] = col
                    if sh.attrib.get("marker-end"):
                        sh.attrib["marker-end"] = _ensure_marker(root, col, False)
                    if sh.attrib.get("marker-start"):
                        sh.attrib["marker-start"] = _ensure_marker(root, col, True)
                if op.get("width"):
                    sh.attrib["stroke-width"] = str(op["width"])
                if op.get("dash") == "none":
                    sh.attrib.pop("stroke-dasharray", None)
                elif op.get("dash"):
                    sh.attrib["stroke-dasharray"] = str(op["dash"])
                if op.get("bidir"):
                    mk_c = col or sh.attrib.get("stroke") or "#2563eb"
                    sh.attrib["marker-start"] = _ensure_marker(root, mk_c, True)
                    sh.attrib["marker-end"] = _ensure_marker(root, mk_c, False)
            stats["line_edits"] += 1

        elif kind in ("swap_image", "swap_svg"):
            parent, target = _find_parent_and_el(root, op.get("target_id", ""))
            asset_p = pathlib.Path(op.get("asset_path", ""))
            if parent is None or target is None or not asset_p.exists():
                continue
            bb = op.get("bbox") or _approx_bbox(target)
            if not bb:
                continue
            x0, y0, x1, y1 = bb
            bw, bh = max(x1 - x0, 4.0), max(y1 - y0, 4.0)
            pad_y = bh * float(op.get("pad_y_ratio", 0.0))
            ny, nh = y0 + pad_y, max(4.0, bh - pad_y * 2)

            # Insert replacement RIGHT BEFORE target in exact original DOM z-order!
            t_idx = list(parent).index(target)
            if kind == "swap_image":
                if op.get("key_white", True) and asset_p.suffix.lower() != ".svg":
                    png_bytes = key_white_to_transparent(asset_p)
                    uri = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
                else:
                    mime = "image/webp" if asset_p.suffix.lower() == ".webp" else "image/png"
                    uri = f"data:{mime};base64," + base64.b64encode(asset_p.read_bytes()).decode("ascii")
                rep = ET.Element(f"{{{SVG_NS}}}image", {
                    "x": f"{x0:.2f}", "y": f"{ny:.2f}", "width": f"{bw:.2f}", "height": f"{nh:.2f}",
                    "href": uri, "preserveAspectRatio": "xMidYMid meet",
                    "data-spliced-for": op.get("target_id", ""),
                })
                parent.insert(t_idx, rep)
            else:
                sub_root = ET.parse(asset_p).getroot()
                vb = sub_root.attrib.get("viewBox") or "0 0 100 100"
                pfx = f"sp{idx}_"
                raw_inner = "".join(ET.tostring(c, encoding="unicode") for c in sub_root)
                # Namespace any internal IDs to prevent collisions
                ids = re.findall(r'\bid="([^"]+)"', raw_inner)
                for oid in set(ids):
                    raw_inner = raw_inner.replace(f'id="{oid}"', f'id="{pfx}{oid}"').replace(f"url(#{oid})", f"url(#{pfx}{oid})")
                rep = ET.fromstring(
                    f'<svg xmlns="{SVG_NS}" x="{x0:.2f}" y="{ny:.2f}" width="{bw:.2f}" height="{nh:.2f}" '
                    f'viewBox="{vb}" preserveAspectRatio="xMidYMid meet" data-spliced-for="{op.get("target_id","")}">{raw_inner}</svg>'
                )
                parent.insert(t_idx, rep)

            # Preserve ALL <text> descendants of target; remove ONLY non-text replaced geometry!
            if _tag(target) == "g" and any(_tag(c) == "text" for c in target.iter()):
                for ch in list(target):
                    if _tag(ch) != "text" and not any(_tag(sub) == "text" for sub in ch.iter()):
                        target.remove(ch)
            else:
                parent.remove(target)
            stats["swaps"] += 1

    out_svg.parent.mkdir(parents=True, exist_ok=True)
    tree.write(out_svg, encoding="utf-8", xml_declaration=True)
    return stats


def audit_swap_bank(assets_dir: pathlib.Path, manifest_path: Optional[pathlib.Path] = None) -> Tuple[int, int]:
    """Validate all candidate assets in a swap_bank directory AND optional slot_manifest.json geometry/quality."""
    ok_n = fail_n = 0
    ar_by_stem: Dict[str, float] = {}
    for f in sorted(assets_dir.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
            continue
        rep = validate_candidate_asset(f)
        if rep["ok"]:
            ok_n += 1
            if rep.get("size"):
                w, h = rep["size"]
                if h > 0:
                    ar_by_stem[f.stem.lower()] = w / h
        else:
            fail_n += 1
            print(f"  [FAIL] {f.name}: {'; '.join(rep['issues'])}")

    mf = manifest_path or (assets_dir / "slot_manifest.json")
    if mf.exists():
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
            slot_ars: Dict[str, List[Tuple[str, float]]] = {}
            for stem, meta in (data.get("assets") or {}).items():
                sl = (meta or {}).get("slot", "")
                ar = ar_by_stem.get(stem.lower(), 0.0)
                if sl and ar > 0:
                    slot_ars.setdefault(sl, []).append((meta.get("zh") or stem, ar))
            for sl, vecs in (data.get("vectors") or {}).items():
                for v in (vecs or []):
                    sxml = v.get("svg", "")
                    try:
                        vr = ET.fromstring(sxml)
                        prims = [el for el in vr.iter() if _tag(el) in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line")]
                        if len(prims) < 4:
                            fail_n += 1
                            print(f"  [FAIL MANIFEST_VEC_STUB] {sl}/{v.get('id')}: only {len(prims)} SVG primitives (crude empty box/stub rejected)")
                        vb = (vr.attrib.get("viewBox") or "").split()
                        if len(vb) == 4 and float(vb[3]) > 0:
                            slot_ars.setdefault(sl, []).append((v.get("label") or v.get("id", ""), float(vb[2]) / float(vb[3])))
                    except Exception as exc:
                        fail_n += 1
                        print(f"  [FAIL MANIFEST_VEC_XML] {sl}/{v.get('id')}: {exc}")
            for sl, pairs in slot_ars.items():
                if len(pairs) >= 2:
                    ars = [x[1] for x in pairs]
                    if max(ars) / max(min(ars), 0.05) > 2.4:
                        fail_n += 1
                        desc = ", ".join(f"{n}(AR={a:.2f})" for n, a in pairs)
                        print(f"  [FAIL SLOT_ASPECT_CLASH] slot '{sl}' mixes incompatible orientations/granularity: {desc}")
        except Exception as exc:
            fail_n += 1
            print(f"  [FAIL MANIFEST] {mf}: {exc}")

    print(f"Swap bank audit: {ok_n} passed, {fail_n} failed in {assets_dir}")
    return ok_n, fail_n


def verify_studio_interactive(studio_html: pathlib.Path) -> List[str]:
    """Run headless Chromium live click-test on a generated figure_studio.html to verify:
      - Zero console / page errors
      - Zero cutout_asset / 3D scenes misclassified as microplot
      - Every matched slot's click-to-swap (especially manifest vectors!) genuinely updates SVG DOM."""
    _exp_dir = str(pathlib.Path(__file__).resolve().parent)
    if _exp_dir not in sys.path:
        sys.path.insert(0, _exp_dir)
    from browser_helper import launch_headless_chromium
    from playwright.sync_api import sync_playwright

    errs: List[str] = []
    with sync_playwright() as p:
        b = launch_headless_chromium(p)
        page = b.new_page(viewport={"width": 1366, "height": 820})
        page.on("pageerror", lambda e: errs.append(f"[STUDIO_PAGEERR] {e}"))
        page.on("console", lambda m: errs.append(f"[STUDIO_CONSOLE_ERR] {m.text}") if m.type == "error" else None)
        page.goto(studio_html.resolve().as_uri(), wait_until="domcontentloaded")
        page.wait_for_timeout(350)

        rep = page.evaluate("""() => {
          const issues = [];
          const figs = STUDIO_DATA.figures || [];
          if (!figs.length) issues.push("[STUDIO_EMPTY] Zero figures loaded in studio.");
          let testedSwaps = 0;
          for (const fig of figs) {
            STATE.figId = fig.id;
            renderCanvas();
            for (const blk of fig.blocks) {
              if (blk.svg && blk.svg.includes('data-component="cutout_asset"') && blk.kind === 'microplot') {
                issues.push(`[MISCLASSIFIED_3D_AS_MICROPLOT] ${fig.name}/${blk.label} is a cutout_asset tagged as microplot.`);
              }
            }
            const matched = fig.blocks.filter(b => b.kind !== 'text' && b.kind !== 'plate' && b.kind !== 'connector' && inferStrictSemanticSlot(b, b.kind));
            for (const blk of matched.slice(0, 6)) {
              selectTarget({type: 'block', id: blk.id}, true);
              const cells = Array.from(document.querySelectorAll('#sideBody .a-cell'));
              if (!cells.length) continue;
              const gBefore = document.querySelector(`.svg-atom[data-bid="${blk.id}"]`)?.innerHTML || "";
              // Prioritize testing a manifest vector cell (historically easiest to silently break!)
              const targetCell = cells.find(c => getManifestVecSvg(c.dataset.aid || "")) || cells[0];
              targetCell.click();
              const gAfter = document.querySelector(`.svg-atom[data-bid="${blk.id}"]`)?.innerHTML || "";
              testedSwaps++;
              if (gAfter === gBefore) {
                issues.push(`[DEAD_SWAP_CLICK] ${fig.name}/${blk.label} clicked '${targetCell.dataset.aid}' but SVG DOM did NOT change!`);
              }
              // Restore cleanly
              targetCell.click();
            }
          }
          // Direct-editing smoke checks (v4 studio: text edit in AI brief, move/scale, undo/redo, clean SVG export)
          if (figs.length && typeof serializeCleanSvg === 'function' && typeof undo === 'function') {
            STATE.figId = figs[0].id;
            renderCanvas();
            const tBlk = figs[0].blocks.find(b => b.kind === 'text');
            if (tBlk) {
              selectTarget({type: 'block', id: tBlk.id}, true);
              pushHistory();
              getBc(figs[0].id, tBlk.id).textEdit = '实测直改校验文字';
              commitChange();
              const brief = buildConstraintSpec()?.ai_fusion_prompt || '';
              if (!brief.includes('实测直改校验文字')) {
                issues.push('[MISSING_TEXT_EDIT_IN_BRIEF] Edited text did NOT appear in ai_fusion_prompt!');
              }
              const cleanXml = serializeCleanSvg();
              if (cleanXml.includes('overlayLayer') || cleanXml.includes('data-hit-pad')) {
                issues.push('[DIRTY_SVG_EXPORT] serializeCleanSvg() leaked overlayLayer or data-hit-pad!');
              }
              undo();
              if (getBc(figs[0].id, tBlk.id).textEdit === '实测直改校验文字') {
                issues.push('[BROKEN_UNDO] undo() failed to revert text edit!');
              }
            }
          }
          return { issues, testedSwaps, figCount: figs.length };
        }""")
        errs.extend(rep["issues"])
        print(f"Studio interactive audit ({studio_html.name}): {rep['figCount']} figs, {rep['testedSwaps']} live swaps tested, {len(errs)} error(s)")
        for e in errs:
            print(" ", e)
        b.close()
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate, feather, parse briefs, audit studio live, and splice SVG figure components.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_aud = sub.add_parser("audit-bank", help="Validate all candidate graphics in a swap_bank folder and optional slot_manifest.json")
    p_aud.add_argument("assets_dir", help="Directory containing candidate PNG/WebP/SVG assets")
    p_aud.add_argument("--manifest", default=None, help="Optional slot_manifest.json for vector stub & aspect-ratio checks")

    p_ver = sub.add_parser("verify-studio", help="Run headless Chromium live click-test on generated figure_studio.html")
    p_ver.add_argument("studio_html", help="Path to generated editable/figure_studio.html")

    p_parse = sub.add_parser("parse-brief", help="Parse exported Web Studio JSON or mobile text brief")
    p_parse.add_argument("brief_path", help="Path to exported *_style_constraints.json or text brief")

    p_spl = sub.add_parser("splice", help="Apply exact-z-order in-place splicing ops JSON to an SVG")
    p_spl.add_argument("svg_in", help="Input editable SVG")
    p_spl.add_argument("ops_json", help="JSON file containing list of splicing ops")
    p_spl.add_argument("--out", required=True, help="Output spliced SVG path")

    args = ap.parse_args()
    if args.cmd == "audit-bank":
        _, fails = audit_swap_bank(pathlib.Path(args.assets_dir), pathlib.Path(args.manifest) if args.manifest else None)
        return 1 if fails > 0 else 0
    if args.cmd == "verify-studio":
        errs = verify_studio_interactive(pathlib.Path(args.studio_html))
        return 1 if errs else 0
    if args.cmd == "parse-brief":
        print(json.dumps(parse_studio_export(pathlib.Path(args.brief_path)), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "splice":
        ops = json.loads(pathlib.Path(args.ops_json).read_text(encoding="utf-8"))
        stats = splice_svg_file(pathlib.Path(args.svg_in), ops, pathlib.Path(args.out))
        print("Spliced SVG:", args.out, stats)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
