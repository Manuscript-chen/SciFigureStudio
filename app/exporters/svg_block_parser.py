"""Recursive SVG figure decomposition into fine-grained atomic elements."""

from __future__ import annotations

import base64
import io
import logging
import pathlib
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.svg_block_parser")

LAYER_WRAPPER_HINTS = {
    "layer_plates": "plate",
    "plates": "plate",
    "backgrounds": "plate",
    "layer_shapes": "module",
    "layer-graphics": "module",
    "layer_graphics": "module",
    "graphics": "module",
    "shapes": "module",
    "modules": "module",
    "layer_arrows": "connector",
    "arrows": "connector",
    "connectors": "connector",
    "ribbons_main": "connector",
    "ribbons_back": "connector",
    "leader-lines": "connector",
    "leaders": "connector",
    "layer_labels": "text",
    "layer-labels": "text",
    "labels": "text",
    "annotations": "text",
}

CONTAINER_KEYWORDS = (
    "stack", "wings", "spine", "panel", "taxonomy", "volumes", "states",
    "shields", "annotations", "node_bars", "headers", "callouts", "plateaus",
    "matrix", "grid", "list", "rows", "steps", "cluster", "group",
)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _clean_el_node(el: ET.Element, id_prefix: str = "", id_map: Optional[Dict[str, str]] = None) -> Optional[ET.Element]:
    tag = _strip_ns(el.tag)
    if tag in {"title", "desc", "metadata"}:
        return None
    new_el = ET.Element(tag)
    for k, v in el.attrib.items():
        ck = _strip_ns(k)
        if ck.startswith("xmlns"):
            continue
        if ck == "id" and id_prefix:
            nid = f"{id_prefix}_{v}"
            if id_map is not None:
                id_map[v] = nid
            v = nid
        new_el.attrib[ck] = v
    if el.text:
        new_el.text = el.text
    for ch in el:
        cnode = _clean_el_node(ch, id_prefix, id_map)
        if cnode is not None:
            new_el.append(cnode)
    if el.tail:
        new_el.tail = el.tail
    return new_el


def _clean_el_to_str(el: ET.Element, id_prefix: str = "", id_map: Optional[Dict[str, str]] = None) -> Optional[str]:
    node = _clean_el_node(el, id_prefix, id_map)
    if node is None:
        return None
    return ET.tostring(node, encoding="unicode")


def _rewrite_id_refs(xml_str: str, id_map: Dict[str, str]) -> str:
    if not id_map:
        return xml_str
    for old_id, new_id in sorted(id_map.items(), key=lambda kv: -len(kv[0])):
        xml_str = xml_str.replace(f"url(#{old_id})", f"url(#{new_id})")
        xml_str = xml_str.replace(f'"#{old_id}"', f'"#{new_id}"')
        xml_str = xml_str.replace(f"'#{old_id}'", f"'#{new_id}'")
    return xml_str


def _parse_svg_dims(root: ET.Element) -> Tuple[float, float, float, float]:
    vb = root.attrib.get("viewBox", "").strip()
    if vb:
        parts = [float(x) for x in re.split(r"[\s,]+", vb) if x]
        if len(parts) == 4:
            return parts[0], parts[1], max(parts[2], 1.0), max(parts[3], 1.0)
    w_s = re.sub(r"[^0-9.]", "", root.attrib.get("width", "900")) or "900"
    h_s = re.sub(r"[^0-9.]", "", root.attrib.get("height", "540")) or "540"
    return 0.0, 0.0, max(float(w_s), 1.0), max(float(h_s), 1.0)


def _is_full_canvas_bg_rect(el: ET.Element, w: float, h: float) -> bool:
    if _strip_ns(el.tag) != "rect":
        return False
    try:
        rw = float(re.sub(r"[^0-9.]", "", el.attrib.get("width", "0")) or 0)
        rh = float(re.sub(r"[^0-9.]", "", el.attrib.get("height", "0")) or 0)
        fill = el.attrib.get("fill", "").strip().lower()
        return rw >= w * 0.95 and rh >= h * 0.95 and fill in {
            "#fff", "#ffffff", "white", "#faf7f1", "#fcfbf8", "#fbfaf7", "#f8fafc",
        }
    except ValueError:
        return False


def _has_marker_or_arrow(el: ET.Element) -> bool:
    for node in el.iter():
        for k, v in node.attrib.items():
            ck = _strip_ns(k).lower()
            if "marker" in ck and v and v != "none":
                return True
    return False


def _classify_block(el: ET.Element, parent_hint: str = "") -> str:
    tag = _strip_ns(el.tag)
    comp = el.attrib.get("data-component", "").lower()
    cid = el.attrib.get("id", "").lower()
    if tag == "text":
        return "text"
    if comp in {"arrow", "block_arrow", "hollow_arrow", "bidir_block_arrow", "double_chevron", "bus_line", "curly_brace"}:
        return "connector"
    if any(k in cid for k in ("arrow", "chevron", "ribbon", "leader", "connector", "link", "flow", "bus", "brace")):
        return "connector"
    if tag in {"line", "polyline"} or (tag == "path" and _has_marker_or_arrow(el)):
        return "connector"
    if comp in {"cutout_asset", "3d_asset"} or (tag == "image" and not any(k in cid for k in ("micro", "plot", "chart", "curve", "vad", "pulse"))):
        return "asset3d"
    if comp in {"microplot", "table", "chart", "coverage_bar"} or (
        any(k in cid for k in ("micro", "matrix", "chart", "plot", "wave", "legend", "plateau", "benchmark", "cov_", "curve"))
        or (re.search(r"(?:^|[_-])table(?:$|[_-])", cid) is not None)
    ):
        return "microplot"
    if any(k in cid for k in ("3d", "iso_", "room", "server", "orb", "sphere", "hemisphere", "volume", "planes", "pod", "tabletop_scene")):
        return "asset3d"
    if comp in {"atmospheric_slab", "isometric_diamond", "quadrant_frame", "soft_plate", "zone"} or any(
        k in cid for k in ("slab", "plate", "wafer", "zone", "frame", "wing", "domain", "quad", "backdrop", "strip-")
    ):
        return "plate"
    if parent_hint in {"plate", "connector", "microplot", "module", "asset3d"}:
        return parent_hint
    if comp in {"icon", "external_icon", "scene", "box"} or any(
        k in cid for k in ("asset", "icon", "loupe", "node", "box", "scene", "track", "step", "hero", "pillar", "shield", "medallion", "row-", "state", "vane")
    ):
        return "module"
    if tag == "rect":
        try:
            rw = float(re.sub(r"[^0-9.]", "", el.attrib.get("width", "0")) or 0)
            rh = float(re.sub(r"[^0-9.]", "", el.attrib.get("height", "0")) or 0)
            if rw >= 160 and rh >= 70:
                return "plate"
        except ValueError as exc:
            LOGGER.debug("Skipping non-numeric rect dims in _classify_block: %s", exc)
    return "module"


def _friendly_block_label(el: ET.Element, kind: str, idx: int) -> Tuple[str, bool]:
    """Return (label, is_generic_fallback) so client can refine generic labels via nearby SVG text."""
    custom = el.attrib.get("data-label", "").strip()
    if custom:
        return custom[:20], False
    cid = el.attrib.get("id", "").strip()
    raw_txt = " ".join("".join(el.itertext()).split()).strip()
    txt = re.sub(r"^[a-dA-D]\s+", "", raw_txt)
    if txt:
        first_chunk = re.split(r"[·|｜：:;；。，,]", txt)[0].strip()
        short = (first_chunk if len(first_chunk) >= 2 else txt)[:16]
        return short, False

    cid_low = cid.lower()
    explicit_map = [
        ("header", "标题栏"),
        ("title", "标题区"),
        ("footer", "图底脚注"),
        ("footnote", "图底脚注"),
        ("legend", "图例区"),
        ("room", "桌面交互场景"),
        ("edge_server", "边缘主机立体件"),
        ("fusion", "多模态融合核"),
        ("orb", "融合核心球体"),
        ("neuro", "双时间特征平面"),
        ("dual_track", "双轨隔离机制"),
        ("persona", "陪伴画像阶梯"),
        ("evidence", "证据溯源与护盾"),
        ("zero-upload", "零上传隔离盾"),
        ("loupe", "局部放大镜剖面"),
        ("left-hemisphere", "左半对照球核"),
        ("right-hemisphere", "右半创新球核"),
        ("hero-volume", "主立体圆柱核心"),
        ("mini-states", "四态演进子图"),
        ("p3-coral", "隔断风向翼板"),
    ]
    for kw, name in explicit_map:
        if kw in cid_low:
            return name, False

    # Check wafer-P1 / strip-perception / row-01 / medallion-01
    if cid_low.startswith("wafer-"):
        return f"玻璃叠层 {cid.split('-', 1)[1].upper()}", False
    if cid_low.startswith("strip-"):
        return f"谱系条带 · {cid.split('-', 1)[1]}", False
    if cid_low.startswith("row-"):
        return f"镜像对照行 {cid.split('-', 1)[1]}", False
    if cid_low.startswith("medallion-"):
        return f"中轴维度 {cid.split('-', 1)[1]}", False
    if "brace" in cid_low:
        return f"花括号引注 {idx}", True
    if "chevron" in cid_low:
        return f"层间跃迁箭 {idx}", True
    if "slab" in cid_low:
        return f"层板背景框 {idx}", True
    if "plate" in cid_low:
        return f"分区底板 {idx}", True
    if "micro" in cid_low or "plot" in cid_low:
        return f"科研微图 {idx}", True
    if "arrow" in cid_low or "ribbon" in cid_low or "leader" in cid_low:
        return f"连线箭头 {idx}", True
    if "icon" in cid_low:
        return f"小图标 {idx}", True
    if "3d" in cid_low or "iso" in cid_low:
        return f"3D 立体件 {idx}", True

    prefix_map = {
        "plate": "背景框",
        "module": "子元件",
        "microplot": "微图/样表",
        "connector": "连线箭头",
    }
    return f"{prefix_map.get(kind, '元件')} {idx}", True


def _clean_figure_display_name(stem: str) -> str:
    cleaned = re.sub(r"^[0-9]+[_-]", "", stem)
    return cleaned or stem


def _should_decompose_group(el: ET.Element, depth: int, total_top: int) -> bool:
    """Decide whether a <g> is a multi-unit container that should be unpacked for finer granularity."""
    if _strip_ns(el.tag) != "g" or depth >= 2:
        return False
    cid_low = el.attrib.get("id", "").lower()
    comp = el.attrib.get("data-component", "").lower()
    if comp in {"atmospheric_slab", "isometric_diamond", "microplot", "curly_brace", "double_chevron", "cutout_asset", "widget"}:
        return False
    if el.attrib.get("data-atomic") == "1" or (el.attrib.get("data-label") and "widget" in cid_low):
        return False
    if "shadow" in cid_low:
        return False
    if cid_low in LAYER_WRAPPER_HINTS:
        return LAYER_WRAPPER_HINTS[cid_low] != "text"

    children = [c for c in el if _strip_ns(c.tag) not in {"title", "desc", "metadata"}]
    if len(children) < 2:
        return False

    sub_gs = [c for c in children if _strip_ns(c.tag) == "g"]
    named_sub_gs = [c for c in sub_gs if c.attrib.get("id", "").strip()]
    sub_imgs = [c for c in children if _strip_ns(c.tag) == "image"]

    # Always decompose if it holds >= 2 named semantic sub-groups (e.g. wafer-P1..P4, row-01..05, strip-*)
    if len(named_sub_gs) >= 2:
        return True
    # Decompose multi-image holders (e.g. multiple embedded microplots or 3D cutouts inside one <g>)
    if len(sub_imgs) >= 2:
        return True
    # Decompose multi-part composite groups (e.g. edge_step_stack, evidence_pod_shields, fig6/fig7 graphics)
    if len(sub_gs) >= 3:
        return True
    if sub_imgs and len(sub_gs) >= 1:
        return True
    # Decompose coarse structural panels when figure has few top-level groups
    if total_top <= 8 and any(k in cid_low for k in CONTAINER_KEYWORDS) and len(sub_gs) >= 2:
        return True
    return False


def _pair_step_children(children: List[ET.Element]) -> List[Tuple[ET.Element, Optional[str]]]:
    """Keep adjacent <g> + <text> pairs (like Step cards in edge_step_stack) cleanly bound together."""
    paired: List[Tuple[ET.Element, Optional[str]]] = []
    i = 0
    while i < len(children):
        cur = children[i]
        ctag = _strip_ns(cur.tag)
        # Pattern: <g> (card bg) immediately followed by <text> (card label)
        if ctag == "g" and not "".join(cur.itertext()).strip() and i + 1 < len(children) and _strip_ns(children[i + 1].tag) == "text":
            wrapper = ET.Element("g")
            wrapper.append(cur)
            wrapper.append(children[i + 1])
            lbl = " ".join("".join(children[i + 1].itertext()).split()).strip()
            paired.append((wrapper, lbl or None))
            i += 2
            continue
        # Pattern: <rect> immediately followed by <text> inside a step stack
        if ctag == "rect" and i + 1 < len(children) and _strip_ns(children[i + 1].tag) == "text":
            wrapper = ET.Element("g")
            wrapper.append(cur)
            wrapper.append(children[i + 1])
            lbl = " ".join("".join(children[i + 1].itertext()).split()).strip()
            paired.append((wrapper, lbl or None))
            i += 2
            continue
        paired.append((cur, None))
        i += 1
    return paired


def _compress_embedded_data_uris(xml_str: str, max_dim: int = 720) -> str:
    """Downscale oversized embedded base64 PNGs inside SVGs so mobile studio loads swiftly."""
    if "data:image/" not in xml_str:
        return xml_str
    try:
        from PIL import Image
    except Exception:
        return xml_str

    def _repl(m: re.Match) -> str:
        raw_b64 = m.group(2)
        if len(raw_b64) < 60000:
            return m.group(0)
        try:
            im = Image.open(io.BytesIO(base64.b64decode(raw_b64)))
            if max(im.size) > max_dim:
                im.thumbnail((max_dim, max_dim), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="WEBP", quality=82, method=4)
            new_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/webp;base64,{new_b64}"
        except Exception:
            return m.group(0)

    return re.sub(r"data:image/(png|jpeg|jpg);base64,([A-Za-z0-9+/=\s]+)", _repl, xml_str)


def parse_figure_svg(svg_path: pathlib.Path, fig_index: int) -> Optional[dict]:
    """Recursively decompose a figure SVG into fine-grained atomic elements + collapsible group metadata."""
    try:
        raw = svg_path.read_text(encoding="utf-8", errors="ignore")
        root = ET.fromstring(raw)
    except Exception:
        return None

    vx, vy, w, h = _parse_svg_dims(root)
    prefix = f"f{fig_index}"
    id_map: Dict[str, str] = {}
    defs_chunks: List[str] = []

    for ch in root:
        if _strip_ns(ch.tag) == "defs":
            for dch in ch:
                s = _clean_el_to_str(dch, id_prefix=prefix, id_map=id_map)
                if s:
                    defs_chunks.append(s)

    top_drawables = []
    for ch in root:
        tag = _strip_ns(ch.tag)
        if tag in {"defs", "style", "title", "desc", "metadata"}:
            continue
        if _is_full_canvas_bg_rect(ch, w, h):
            continue
        top_drawables.append(ch)

    if not top_drawables:
        return None

    # Recursive unpack preserving parent group transform & semantic group label
    atomic_entries: List[Tuple[ET.Element, str, str, str, Optional[str]]] = []
    # Tuple: (element, kind_hint, group_name, transform_chain, forced_label)

    def walk(el: ET.Element, depth: int, parent_hint: str, group_name: str, xform: str):
        tag = _strip_ns(el.tag)
        if tag in {"title", "desc", "metadata", "defs", "style"}:
            return
        cur_xform = " ".join(x for x in (xform, el.attrib.get("transform", "").strip()) if x)
        cid_low = el.attrib.get("id", "").lower()

        if _should_decompose_group(el, depth, len(top_drawables)):
            hint = LAYER_WRAPPER_HINTS.get(cid_low, parent_hint)
            first_direct_txt = ""
            for dc in el:
                if _strip_ns(dc.tag) == "text":
                    ft = " ".join("".join(dc.itertext()).split()).strip()
                    if len(ft) >= 2:
                        first_direct_txt = re.split(r"[·|｜：:;；。，,]", ft)[0].strip()[:14]
                        break
            grp_lbl, _ = _friendly_block_label(el, _classify_block(el, hint), depth + 1)
            if first_direct_txt and cid_low not in LAYER_WRAPPER_HINTS:
                grp_lbl = first_direct_txt
            elif cid_low in LAYER_WRAPPER_HINTS:
                grp_lbl = ""
            next_group = grp_lbl if depth == 0 else group_name
            raw_children = [c for c in el if _strip_ns(c.tag) not in {"title", "desc", "metadata"}]
            paired = _pair_step_children(raw_children)

            loose_in_group: List[ET.Element] = []
            for child, forced_lbl in paired:
                ctag = _strip_ns(child.tag)
                ccid = child.attrib.get("id", "").strip()
                if _should_decompose_group(child, depth + 1, len(top_drawables)):
                    walk(child, depth + 1, hint, next_group, cur_xform)
                elif ctag == "g" and (ccid or forced_lbl or len(list(child)) >= 2 or len(paired) <= 18):
                    atomic_entries.append((child, hint, next_group, cur_xform, forced_lbl))
                elif ctag == "image":
                    img_lbl = forced_lbl or (f"{next_group} · 3D图" if next_group else None)
                    atomic_entries.append((child, "asset3d", next_group, cur_xform, img_lbl))
                elif ctag == "rect":
                    try:
                        rw = float(re.sub(r"[^0-9.]", "", child.attrib.get("width", "0")) or 0)
                        rh = float(re.sub(r"[^0-9.]", "", child.attrib.get("height", "0")) or 0)
                    except ValueError:
                        rw, rh = 0.0, 0.0
                    if rw >= 70 and rh >= 32:
                        atomic_entries.append((child, "plate" if rw >= 160 and rh >= 70 else "module", next_group, cur_xform, forced_lbl))
                    else:
                        loose_in_group.append(child)
                elif ctag == "text":
                    atomic_entries.append((child, "text", next_group, cur_xform, None))
                elif ctag in {"line", "polyline", "path"} and _classify_block(child, hint) == "connector":
                    atomic_entries.append((child, "connector", next_group, cur_xform, forced_lbl))
                else:
                    loose_in_group.append(child)

            if loose_in_group:
                bundle = ET.Element("g")
                for lc in loose_in_group:
                    bundle.append(lc)
                b_kind = hint if hint in {"plate", "connector", "microplot", "module"} else "plate"
                b_lbl = f"{next_group} · 辅助图形" if next_group else "辅助底图结构"
                atomic_entries.append((bundle, b_kind, next_group, cur_xform, b_lbl))
        else:
            atomic_entries.append((el, parent_hint, group_name, xform, None))

    for top_el in top_drawables:
        walk(top_el, 0, "", "", "")

    blocks_raw: List[dict] = []
    passive_under: List[str] = []
    passive_over: List[str] = []
    loose_conns: List[str] = []

    # Keep EVERY connector line/arrow individually clickable & editable (never lump into one uneditable group)
    group_loose_conns = False

    kind_counters = {"plate": 0, "module": 0, "microplot": 0, "connector": 0}
    block_seq = 0

    for el, hint, grp_name, xform, forced_lbl in atomic_entries:
        tag = _strip_ns(el.tag)
        cid_low = el.attrib.get("id", "").lower()
        kind = _classify_block(el, hint)
        xml_str = _clean_el_to_str(el, id_prefix=prefix, id_map=id_map)
        if not xml_str:
            continue
        if xform:
            xml_str = f'<g transform="{xform}">{xml_str}</g>'

        if "shadow" in cid_low and tag == "g":
            passive_under.append(xml_str)
            continue
        if kind == "text":
            txt_clean = " ".join("".join(el.itertext()).split()).strip()
            if not txt_clean:
                continue
            block_seq += 1
            blocks_raw.append({
                "id": f"{prefix}_el_{block_seq}",
                "label": txt_clean[:18],
                "origText": txt_clean,
                "genericLabel": False,
                "kind": "text",
                "group": grp_name or "图中文字",
                "svg": xml_str,
            })
            continue
        if kind == "connector" and group_loose_conns and tag != "g" and not forced_lbl:
            loose_conns.append(xml_str)
            continue
        if tag in {"circle", "ellipse"} and not cid_low and not forced_lbl:
            try:
                rr = max(float(re.sub(r"[^0-9.]", "", el.attrib.get("r", "0")) or 0),
                         float(re.sub(r"[^0-9.]", "", el.attrib.get("rx", "0")) or 0))
            except ValueError:
                rr = 0.0
            if rr < 5.0:
                passive_under.append(xml_str)
                continue

        block_seq += 1
        kind_counters[kind] = kind_counters.get(kind, 0) + 1
        if forced_lbl:
            label, is_generic = forced_lbl[:18], False
        else:
            label, is_generic = _friendly_block_label(el, kind, kind_counters[kind])

        blocks_raw.append({
            "id": f"{prefix}_el_{block_seq}",
            "label": label,
            "genericLabel": is_generic,
            "kind": kind,
            "group": grp_name or "",
            "svg": xml_str,
        })

    if loose_conns:
        block_seq += 1
        blocks_raw.append({
            "id": f"{prefix}_el_{block_seq}",
            "label": "辅助连线组",
            "genericLabel": False,
            "kind": "connector",
            "group": "",
            "svg": f'<g data-grouped-connectors="1">{"".join(loose_conns)}</g>',
        })

    if not blocks_raw and (passive_over or passive_under):
        blocks_raw.append({
            "id": f"{prefix}_el_1",
            "label": "主体图形区",
            "genericLabel": False,
            "kind": "module",
            "group": "",
            "svg": f'<g>{"".join(passive_under)}{"".join(passive_over)}</g>',
        })
        passive_over = []
        passive_under = []

    defs_xml = _rewrite_id_refs("\n".join(defs_chunks), id_map)
    for b in blocks_raw:
        b["svg"] = _compress_embedded_data_uris(_rewrite_id_refs(b["svg"], id_map))

    return {
        "id": f"fig_{fig_index}",
        "name": _clean_figure_display_name(svg_path.stem),
        "fileName": svg_path.name,
        "width": round(w, 1),
        "height": round(h, 1),
        "viewBox": f"{vx:g} {vy:g} {w:g} {h:g}",
        "defs": defs_xml,
        "passiveUnder": _rewrite_id_refs("\n".join(passive_under), id_map),
        "passiveOver": _rewrite_id_refs("\n".join(passive_over), id_map),
        "blocks": blocks_raw,
    }
