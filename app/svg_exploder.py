"""Server-Side Lossless Large-SVG Breakdown into Editable Scene Elements (Task E3).

Allows both AI agents (via `explode_raw_svg` op) and CLI tools to decompose large `raw_svg`
items into independent editable text and vector layers without dropping elements or losing
inherited styles/defs.
"""
from __future__ import annotations

import copy
import logging
import re
import uuid
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.svg_exploder")


_SKIP_TAGS = {
    "defs", "title", "desc", "metadata", "style", "clippath", "mask",
    "lineargradient", "radialgradient", "filter", "marker", "symbol", "pattern",
}
_ATOM_TAGS = {"rect", "path", "polygon", "circle", "ellipse", "line", "polyline", "text", "image", "use"}
_INHERITED_STYLE_ATTRS = (
    "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity",
    "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "opacity", "color",
)


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _parse_viewbox(vb_str: str, fallback_w: float, fallback_h: float) -> Tuple[float, float, float, float]:
    parts = [p for p in re.split(r"[\s,]+", str(vb_str or "").strip()) if p]
    if len(parts) >= 4:
        try:
            vx, vy, vw, vh = float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])
            if vw > 0 and vh > 0:
                return vx, vy, vw, vh
        except ValueError as exc:
            LOGGER.debug("Fallback viewBox for %r: %s", vb_str, exc)
    return 0.0, 0.0, max(1.0, fallback_w), max(1.0, fallback_h)


def _merge_style_dict(parent: Dict[str, str], elem: ET.Element) -> Dict[str, str]:
    cur = dict(parent)
    for k in _INHERITED_STYLE_ATTRS:
        v = elem.attrib.get(k)
        if v is not None and v.strip() and v.strip().lower() != "inherit":
            cur[k] = v.strip()
    st = elem.attrib.get("style") or ""
    for decl in st.split(";"):
        if ":" in decl:
            pk, pv = decl.split(":", 1)
            pk, pv = pk.strip().lower(), pv.strip()
            if pk in _INHERITED_STYLE_ATTRS and pv and pv.lower() != "inherit":
                cur[pk] = pv
    return cur


def _bake_inherited(elem: ET.Element, inherited: Dict[str, str]) -> None:
    tag = _local_tag(elem.tag)
    cur = _merge_style_dict(inherited, elem)
    if tag in _ATOM_TAGS and tag != "image":
        for k, v in cur.items():
            if k not in elem.attrib:
                elem.set(k, v)
    for child in list(elem):
        _bake_inherited(child, cur)


def _collect_defs_xml(root: ET.Element) -> str:
    defs_chunks: List[str] = []
    for elem in root.iter():
        if _local_tag(elem.tag) == "defs":
            for child in list(elem):
                defs_chunks.append(ET.tostring(child, encoding="unicode"))
    return f"<defs>{''.join(defs_chunks)}</defs>" if defs_chunks else ""


def _scope_xml_ids(xml_str: str, prefix: str) -> str:
    ids = set(re.findall(r'\bid\s*=\s*"([^"]+)"', xml_str))
    out = xml_str
    for oid in ids:
        nid = f"{prefix}_{oid}"
        esc = re.escape(oid)
        out = re.sub(rf'\bid="{esc}"', f'id="{nid}"', out)
        out = re.sub(rf'url\(\s*#{esc}\s*\)', f'url(#{nid})', out)
        out = re.sub(rf'(xlink:)?href="#{esc}"', rf'\1href="#{nid}"', out)
    return out


def _strip_ns(elem: ET.Element) -> None:
    if "}" in elem.tag:
        elem.tag = elem.tag.split("}", 1)[1]
    clean_attr: Dict[str, str] = {}
    for k, v in elem.attrib.items():
        if "}" in k:
            ns_part, local = k.split("}", 1)
            if "xlink" in ns_part:
                clean_attr[f"xlink:{local}"] = v
            else:
                clean_attr[local] = v
        else:
            clean_attr[k] = v
    elem.attrib.clear()
    elem.attrib.update(clean_attr)
    for ch in list(elem):
        _strip_ns(ch)


def _find_breakdown_nodes(root: ET.Element, mode: str, max_atomic: int) -> Tuple[List[Tuple[ET.Element, List[str], Dict[str, str]]], str]:
    """Return list of (node, ancestor_transforms, inherited_styles) and effective mode."""
    # Gather atomic leaves first to decide between atomic vs group breakdown
    atoms: List[Tuple[ET.Element, List[str], Dict[str, str]]] = []

    def walk_atoms(node: ET.Element, xforms: List[str], styles: Dict[str, str]) -> None:
        cur_styles = _merge_style_dict(styles, node)
        cur_xforms = list(xforms)
        xf = (node.attrib.get("transform") or "").strip()
        if xf:
            cur_xforms.append(xf)
        for ch in list(node):
            tag = _local_tag(ch.tag)
            if tag in _SKIP_TAGS or ch.attrib.get("display") == "none":
                continue
            if tag in _ATOM_TAGS:
                atoms.append((ch, cur_xforms, cur_styles))
            elif tag in ("g", "svg"):
                walk_atoms(ch, cur_xforms, cur_styles)

    walk_atoms(root, [], {})
    if mode != "groups" and 2 <= len(atoms) <= max_atomic:
        return atoms, "atomic"

    # Hierarchical group-first breakdown (descend single-wrapper <g> chains until >=2 visual children)
    cur = root
    xforms: List[str] = []
    styles: Dict[str, str] = {}
    for _ in range(10):
        styles = _merge_style_dict(styles, cur)
        xf = (cur.attrib.get("transform") or "").strip()
        if xf:
            xforms.append(xf)
        kids = [ch for ch in list(cur) if _local_tag(ch.tag) not in _SKIP_TAGS and ch.attrib.get("display") != "none"]
        if len(kids) == 1 and _local_tag(kids[0].tag) in ("g", "svg"):
            cur = kids[0]
            continue
        if len(kids) >= 2:
            return [(k, xforms, styles) for k in kids], "groups"
        break
    return atoms, "atomic"


def explode_raw_svg_item(
    sc: Dict[str, Any],
    item_id: str,
    mode: str = "auto",
    max_atomic: int = 180,
) -> Dict[str, Any]:
    """Explode a `raw_svg` scene item into independent editable elements without dropping parts."""
    added = sc.get("addedItems") or []
    target = next((it for it in added if it.get("id") == item_id), None)
    if not target or target.get("addType") != "raw_svg":
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"raw_svg item not found: {item_id}"}

    markup = str(target.get("svgMarkup") or "").strip()
    if not markup:
        return {"ok": False, "code": "ERR_INVALID_OP", "error": "raw_svg has empty svgMarkup"}

    wrapped = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">{markup}</svg>'
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError as exc:
        return {"ok": False, "code": "ERR_INVALID_OP", "error": f"Cannot parse raw_svg markup: {exc}"}

    _strip_ns(root)
    ix = float(target.get("x") or 0.0)
    iy = float(target.get("y") or 0.0)
    iw = max(8.0, float(target.get("w") or 100.0))
    ih = max(8.0, float(target.get("h") or 100.0))
    vx, vy, vw, vh = _parse_viewbox(str(target.get("rawViewBox") or ""), iw, ih)
    sx, sy = iw / vw, ih / vh

    nodes, used_mode = _find_breakdown_nodes(root, mode, max(20, int(max_atomic)))
    if len(nodes) < 2:
        return {"ok": False, "code": "ERR_INVALID_OP", "error": "SVG has fewer than 2 visual layers to explode"}

    defs_xml = _collect_defs_xml(root)
    base_z = int(target.get("zOffset") or 15)
    base_lbl = str(target.get("label") or "矢量")[:10]
    ts = uuid.uuid4().hex[:5]
    created_ids: List[str] = []

    for idx, (node, anc_xforms, anc_styles) in enumerate(nodes):
        tag = _local_tag(node.tag)
        if tag == "text" and not anc_xforms:
            txt = "".join(node.itertext()).strip()
            if txt:
                tx_raw = float(re.sub(r"[^\d.+-]", "", str(node.attrib.get("x") or "0")) or 0)
                ty_raw = float(re.sub(r"[^\d.+-]", "", str(node.attrib.get("y") or "0")) or 0)
                fs_raw = float(re.sub(r"[^\d.]", "", str(node.attrib.get("font-size") or "12")) or 12)
                st = _merge_style_dict(anc_styles, node)
                fs_scaled = max(8.0, round(fs_raw * sy, 1))
                nid = f"exp_txt_{ts}_{idx}"
                added.append({
                    "id": nid, "isAdded": True, "addType": "text", "kind": "text",
                    "label": txt[:14],
                    "x": round(ix + (tx_raw - vx) * sx, 1),
                    "y": round(iy + (ty_raw - vy) * sy - fs_scaled, 1),
                    "w": max(36.0, round(len(txt) * fs_scaled * 0.72 + 16.0, 1)),
                    "h": max(20.0, round(fs_scaled * 1.45, 1)),
                    "text": txt,
                    "fontFamily": node.attrib.get("font-family") or "Arial, Noto Sans SC, sans-serif",
                    "fontSize": fs_scaled,
                    "bold": str(node.attrib.get("font-weight") or "").lower() in ("bold", "700", "800", "900"),
                    "italic": str(node.attrib.get("font-style") or "").lower() == "italic",
                    "textAlign": node.attrib.get("text-anchor") or "start",
                    "colorHex": st.get("fill") if st.get("fill") not in (None, "", "none") else "#0f172a",
                    "zOffset": base_z + 3, "locked": False,
                })
                created_ids.append(nid)
                continue

        clone = copy.deepcopy(node)
        _bake_inherited(clone, anc_styles)
        node_xml = ET.tostring(clone, encoding="unicode")
        if anc_xforms:
            node_xml = f'<g transform="{" ".join(anc_xforms)}">{node_xml}</g>'
        part_xml = _scope_xml_ids(f"{defs_xml}{node_xml}", f"ex{ts}_{idx}")
        nid = f"exp_part_{ts}_{idx}"
        added.append({
            "id": nid, "isAdded": True, "addType": "raw_svg",
            "kind": "connector" if tag in ("line", "polyline") else "module",
            "label": f"{base_lbl}·层{idx + 1}",
            "rawViewBox": f"{vx} {vy} {vw} {vh}",
            "svgMarkup": part_xml,
            "origX": ix, "origY": iy, "origW": iw, "origH": ih,
            "x": ix, "y": iy, "w": iw, "h": ih,
            "scale": 1, "rotate": float(target.get("rotate") or 0),
            "zOffset": base_z + 1, "locked": False,
        })
        created_ids.append(nid)

    if not created_ids:
        return {"ok": False, "code": "ERR_INVALID_OP", "error": "No visible layers produced from raw_svg"}

    sc["addedItems"] = [it for it in added if it.get("id") != item_id]
    return {
        "ok": True,
        "explodedFrom": item_id,
        "mode": used_mode,
        "createdCount": len(created_ids),
        "createdIds": created_ids,
    }
