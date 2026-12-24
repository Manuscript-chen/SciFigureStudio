#!/usr/bin/env python3
"""Generate an offline, desktop-grade Fine-Grained Figure Style & AI-Task Studio
(`editable/figure_studio.html`) for dachuang-proposal-writer projects.

Key capabilities:
  - Recursive fine-grained SVG decomposition: drills into coarse panel/layer/stack
    groups (e.g., wafer-stack, edge_step_stack, butterfly-wings, center-axis-spine,
    panel-a-taxonomy, evidence_pod_shields, layer_plates/shapes/arrows) to expose
    every distinct frame, card, step, 3D scene/device, icon, microplot, mini-table,
    and connector as an individually clickable atomic element organized in a
    collapsible hierarchy tree with breadcrumb navigation.
  - Custom marquee region tool: drag over any local detail on the canvas to mark
    an arbitrary sub-region as an independent fine-grained element.
  - Authentic pro desktop UI chrome: flat 42px toolbar, 280px dual-tab inspector
    (图层结构 + 属性与风格), unobstructed drafting canvas, thin 26px status bar,
    crisp monochrome stroke icons, hairline dividers, zero AI-demo clutter.
  - Granularity-driven 3-mode control per element:
      1. 样式 (Style): switch tailored visual styles, color, or local assets
      2. AI 检索 (Search): queue external search tasks (open SVG, open 3D, journal
         microplot ref, real photo) with editable keywords for the AI to fetch
      3. AI 创造 (Create): queue custom creation tasks (1:1 Python microplot,
         reference-anchored 3D cutout, custom vector sculpture, mini-table)
  - One-click export: outputs `*_style_constraints.json` (containing global size,
    direction, palette, canvas background, per-element styles, `ai_search_tasks`,
    and `ai_create_tasks`), visual preview PNG/SVG, and a crisp Chinese AI brief.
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

IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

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
        except ValueError:
            pass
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


def load_external_svg_icon(svg_path: pathlib.Path, idx: int) -> Optional[dict]:
    """Load an externally retrieved open-source .svg icon."""
    try:
        raw = svg_path.read_text(encoding="utf-8", errors="ignore")
        root = ET.fromstring(raw)
    except Exception:
        return None
    vx, vy, w, h = _parse_svg_dims(root)
    if max(w, h) > 360:
        return None
    prefix = f"ico{idx}"
    id_map: Dict[str, str] = {}
    inner_parts: List[str] = []
    for ch in root:
        s = _clean_el_to_str(ch, id_prefix=prefix, id_map=id_map)
        if s:
            inner_parts.append(s)
    inner_xml = _rewrite_id_refs("".join(inner_parts), id_map)
    if not inner_xml.strip():
        return None
    return {
        "id": f"ext_svg_{idx}",
        "name": svg_path.stem,
        "category": "icon",
        "viewBox": f"{vx:g} {vy:g} {w:g} {h:g}",
        "w": w,
        "h": h,
        "innerSvg": inner_xml,
    }


def _encode_image_asset(img_path: pathlib.Path, key_white: bool = False, max_dim: int = 520) -> Optional[Tuple[str, int, int]]:
    """Encode PNG/JPG as compact data URI, optionally keying near-white background for 3D assets."""
    try:
        from PIL import Image
        import numpy as np

        im = Image.open(img_path).convert("RGBA")
        if max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.LANCZOS)
        if key_white:
            arr = np.array(im, dtype=np.int16)
            rgb = arr[:, :, :3]
            min_c = rgb.min(axis=2)
            max_c = rgb.max(axis=2)
            bg_cand = ((max_c - min_c) < 24) & (min_c >= 224)
            h_px, w_px = min_c.shape
            visited = np.zeros((h_px, w_px), dtype=bool)
            stack = []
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
            ramp = np.clip((242.0 - min_c.astype(np.float32)) / 18.0, 0.0, 1.0)
            alpha = np.where(visited, alpha * ramp, alpha)
            out_arr = np.dstack([rgb.clip(0, 255).astype(np.uint8), alpha.clip(0, 255).astype(np.uint8)])
            im = Image.fromarray(out_arr, mode="RGBA")
            bb = im.getbbox()
            if bb:
                im = im.crop(bb)
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=84, method=4)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/webp;base64,{b64}", im.width, im.height
    except Exception:
        try:
            ext = img_path.suffix.lower().lstrip(".")
            mime = "image/jpeg" if ext in {"jpg", "jpeg"} else "image/png"
            b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{b64}", 320, 220
        except Exception:
            return None


def collect_project_payload(
    project_dir: pathlib.Path,
    extra_svg_dirs: List[pathlib.Path],
    extra_icon_dirs: List[pathlib.Path],
    extra_asset_dirs: List[pathlib.Path],
    max_figs: int = 16,
    max_icons: int = 48,
    max_assets: int = 64,
    slot_manifest_path: Optional[pathlib.Path] = None,
) -> dict:
    """Scan project and optional directories for SVG figures, open-source SVG icons, 3D assets, and microplots."""
    svg_files: List[pathlib.Path] = []
    seen_paths = set()

    def add_svgs(folder: pathlib.Path, recursive: bool = False):
        if not folder.exists():
            return
        it = sorted(folder.rglob("*.svg")) if recursive else sorted(folder.glob("*.svg"))
        for f in it:
            if any(skip in f.parts for skip in ("drafts", "refs", "__pycache__")) and folder == project_dir:
                continue
            if "_parts" in str(f.parent):
                continue
            rp = str(f.resolve())
            if rp not in seen_paths:
                seen_paths.add(rp)
                svg_files.append(f)

    add_svgs(project_dir / "editable", recursive=False)
    for d in extra_svg_dirs:
        add_svgs(d, recursive=True)

    figures: List[dict] = []
    for idx, sf in enumerate(svg_files[:max_figs], 1):
        parsed = parse_figure_svg(sf, idx)
        if parsed and parsed["blocks"]:
            figures.append(parsed)

    icon_paths: List[pathlib.Path] = []
    seen_icons = set()

    def scan_icons(folder: pathlib.Path):
        if not folder.exists():
            return
        for f in sorted(folder.rglob("*.svg")):
            if any(skip in f.parts for skip in ("editable", "drafts")) and "visual" not in f.parts and "_parts" not in str(f.parent):
                continue
            rp = str(f.resolve())
            if rp not in seen_icons:
                seen_icons.add(rp)
                icon_paths.append(f)

    refs_dir = project_dir / "drafts" / "refs"
    if refs_dir.exists():
        for vdir in sorted(refs_dir.rglob("visual")):
            if vdir.is_dir():
                scan_icons(vdir)
    for d in extra_icon_dirs:
        scan_icons(d)

    ext_icons: List[dict] = []
    for idx, ip in enumerate(icon_paths, 1):
        if len(ext_icons) >= max_icons:
            break
        rec = load_external_svg_icon(ip, idx)
        if rec:
            ext_icons.append(rec)

    raster_assets: List[dict] = []
    seen_assets = set()
    seen_stems = set()

    def scan_assets(folder: pathlib.Path, default_cat: str):
        if not folder.exists():
            return
        for f in sorted(folder.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in IMG_EXTS:
                continue
            low = f.name.lower()
            stem_low = f.stem.lower()
            if low.endswith("_gray.png") or "thumb" in low or "sheet" in low or "compare" in low:
                continue
            if f.stat().st_size < 300:
                continue
            rp = str(f.resolve())
            if rp in seen_assets or stem_low in seen_stems or len(raster_assets) >= max(max_assets, 64):
                continue
            seen_assets.add(rp)
            seen_stems.add(stem_low)
            is_plot = default_cat == "microplot" or any(k in low for k in ("plot_", "micro", "chart", "curve", "phase", "dumbbell", "vad", "pulse", "bargein"))
            is_3d = not is_plot
            encoded = _encode_image_asset(f, key_white=False, max_dim=720)
            if encoded:
                data_uri, iw, ih = encoded
                raster_assets.append({
                    "id": f"rast_{len(raster_assets) + 1}",
                    "name": f.stem,
                    "category": "microplot" if is_plot else "asset3d",
                    "dataUri": data_uri,
                    "w": iw,
                    "h": ih,
                })

    for cand, cat in (
        (project_dir / "figures" / "assets_3d", "asset3d"),
        (project_dir / "editable" / "assets_3d", "asset3d"),
        (project_dir / "editable" / "swap_bank", "asset3d"),
        (project_dir / "figures" / "micro_plots", "microplot"),
        (project_dir / "editable" / "micro_plots", "microplot"),
    ):
        scan_assets(cand, cat)
    # Also discover concrete component cutouts & plots in drafts/*_assets, drafts/refs/*/visual, editable/*_parts
    for pat, cat in (("drafts/*_assets", "asset3d"), ("drafts/refs/*/visual", "asset3d"), ("editable/*_parts", "asset3d")):
        for d in sorted(project_dir.glob(pat)):
            if d.is_dir():
                scan_assets(d, cat)
    for d in extra_asset_dirs:
        cat_guess = "microplot" if "plot" in d.name.lower() or "micro" in d.name.lower() else "asset3d"
        scan_assets(d, cat_guess)

    slot_manifest: dict = {"slotTitles": {}, "assets": {}, "slotRules": [], "vectors": {}}
    manifest_candidates = [project_dir / "editable" / "slot_manifest.json"] + [d / "slot_manifest.json" for d in extra_asset_dirs]
    if slot_manifest_path is not None:
        manifest_candidates.append(slot_manifest_path)
    seen_manifests = set()
    for mp in manifest_candidates:
        if not mp.exists() or not mp.is_file():
            continue
        rmp = str(mp.resolve())
        if rmp in seen_manifests:
            continue
        seen_manifests.add(rmp)
        try:
            loaded = json.loads(mp.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                slot_manifest["slotTitles"].update(loaded.get("slotTitles") or {})
                slot_manifest["assets"].update(loaded.get("assets") or {})
                if loaded.get("slotRules"):
                    slot_manifest["slotRules"].extend(loaded.get("slotRules") or [])
                for sk, sv in (loaded.get("vectors") or {}).items():
                    slot_manifest["vectors"].setdefault(sk, []).extend(sv or [])
        except Exception:
            pass

    return {
        "projectName": project_dir.name,
        "figures": figures,
        "externalIcons": ext_icons,
        "rasterAssets": raster_assets,
        "slotManifest": slot_manifest,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
<meta name="color-scheme" content="light" />
<title>__STUDIO_TITLE__</title>
<style>
  :root {
    --chrome: #ffffff;
    --panel: #fafbfc;
    --surface: #ffffff;
    --mat: #e9edf2;
    --line: #e2e8f0;
    --line-strong: #cbd5e1;
    --ink: #0f172a;
    --ink-2: #334155;
    --ink-3: #64748b;
    --accent: #2563eb;
    --accent-hover: #1d4ed8;
    --accent-bg: #eff6ff;
    --accent-bd: #bfdbfe;
    --ai: #7c3aed;
    --ai-bg: #f5f3ff;
    --ai-bd: #ddd6fe;
    --danger: #dc2626;
    --danger-bg: #fef2f2;
    --hover: #f1f5f9;
    --shadow-sm: 0 2px 8px rgba(15, 23, 42, 0.08);
    --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.14);
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%;
    height: 100dvh; overflow: hidden; color-scheme: light;
    -webkit-text-size-adjust: 100%;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Noto Sans SC", "Microsoft YaHei", sans-serif;
    background: var(--mat); color: var(--ink); font-size: 12.5px;
    -webkit-font-smoothing: antialiased; user-select: none;
  }
  button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {
    outline: 2px solid var(--accent); outline-offset: 1px;
  }
  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 3px; }
  ::-webkit-scrollbar-track { background: transparent; }

  .app {
    display: grid; grid-template-rows: 44px 1fr 26px;
    width: 100vw; height: 100dvh; overflow: hidden;
  }

  /* ===== Top Toolbar: 3 Clean Zones ===== */
  .toolbar {
    background: var(--chrome); border-bottom: 1px solid var(--line);
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 10px; gap: 8px; z-index: 30;
  }
  .tb-zone { display: flex; align-items: center; gap: 4px; min-width: 0; }
  .tb-sep { width: 1px; height: 18px; background: var(--line); margin: 0 4px; flex-shrink: 0; }
  .tb-select {
    height: 30px; max-width: 195px; padding: 0 24px 0 9px;
    border: 1px solid var(--line-strong); border-radius: 6px;
    background: #f8fafc; color: var(--ink); font-family: inherit;
    font-size: 12px; font-weight: 600; cursor: pointer;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .tb-btn {
    height: 30px; padding: 0 9px; border: 1px solid transparent; border-radius: 6px;
    background: transparent; color: var(--ink-2); font-family: inherit;
    font-size: 12px; font-weight: 500; cursor: pointer; white-space: nowrap;
    display: inline-flex; align-items: center; gap: 5px;
    transition: background 0.14s, color 0.14s, border-color 0.14s;
  }
  .tb-btn svg {
    width: 14px; height: 14px; stroke: currentColor; fill: none;
    stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; flex-shrink: 0;
  }
  .tb-btn:hover:not(:disabled) { background: var(--hover); color: var(--ink); }
  .tb-btn:disabled { opacity: 0.36; cursor: not-allowed; }
  .tb-btn.active {
    background: var(--accent-bg); border-color: var(--accent-bd);
    color: var(--accent); font-weight: 600;
  }
  .tb-btn.ai-tool.active {
    background: var(--ai-bg); border-color: var(--ai-bd); color: var(--ai);
  }
  .tb-btn.outlined { border-color: var(--line-strong); background: var(--surface); color: var(--ink); }
  .tb-btn.outlined:hover:not(:disabled) { border-color: #94a3b8; background: #f8fafc; }
  .tb-btn.ai-pill {
    border-color: var(--ai-bd); background: var(--ai-bg); color: var(--ai); font-weight: 600;
  }
  .tb-btn.ai-pill:hover { background: #ede9fe; }
  .tb-btn.primary {
    background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; padding: 0 12px;
  }
  .tb-btn.primary:hover { background: var(--accent-hover); }
  .tb-icon-only { padding: 0 7px; }
  .tb-zoom {
    min-width: 40px; text-align: center; font-size: 11.5px; font-weight: 600;
    color: var(--ink-2); font-variant-numeric: tabular-nums;
  }
  .ai-badge {
    min-width: 16px; height: 16px; padding: 0 4px; border-radius: 99px;
    background: var(--ai); color: #fff; font-size: 10px; font-weight: 700;
    display: inline-flex; align-items: center; justify-content: center;
  }

  /* Dropdown Popovers */
  .pop-wrap { position: relative; }
  .drop-menu {
    display: none; position: absolute; top: 36px; right: 0; min-width: 224px;
    background: var(--surface); border: 1px solid var(--line-strong); border-radius: 8px;
    box-shadow: var(--shadow-md); padding: 6px; z-index: 60;
  }
  .drop-menu.open { display: block; }
  .drop-item {
    width: 100%; border: none; background: transparent; border-radius: 6px;
    padding: 8px 10px; text-align: left; cursor: pointer; font-family: inherit;
    display: flex; flex-direction: column; gap: 2px; color: var(--ink);
  }
  .drop-item:hover { background: var(--hover); }
  .drop-item strong { font-size: 12px; font-weight: 600; display: flex; align-items: center; gap: 6px; }
  .drop-item span { font-size: 11px; color: var(--ink-3); }
  .drop-item.danger strong { color: var(--danger); }
  .drop-sep { height: 1px; background: var(--line); margin: 4px 0; }

  /* ===== Main 2-Pane Workspace ===== */
  .workspace {
    display: grid; grid-template-columns: 300px 1fr;
    min-height: 0; overflow: hidden; position: relative;
  }

  /* Left Sidebar: 3 Clean Functional Tabs */
  .sidebar {
    background: var(--panel); border-right: 1px solid var(--line);
    display: flex; flex-direction: column; min-height: 0; overflow: hidden;
  }
  .side-tabs {
    display: grid; grid-template-columns: 1fr 1fr 1fr;
    height: 36px; background: var(--chrome); border-bottom: 1px solid var(--line);
    flex-shrink: 0;
  }
  .side-tab {
    border: none; background: transparent; color: var(--ink-3);
    font-family: inherit; font-size: 12px; font-weight: 500; cursor: pointer;
    border-bottom: 2px solid transparent; display: inline-flex; align-items: center; justify-content: center; gap: 5px;
    transition: color 0.14s, border-color 0.14s;
  }
  .side-tab:hover { color: var(--ink); }
  .side-tab.active { color: var(--accent); font-weight: 700; border-bottom-color: var(--accent); background: #fff; }
  .side-tab.ai-tab.active { color: var(--ai); border-bottom-color: var(--ai); }

  .side-body {
    flex: 1; overflow-y: auto; padding: 12px;
    display: flex; flex-direction: column; gap: 14px;
  }

  /* Clean Section Blocks (No Nested Card Soup) */
  .sec { display: flex; flex-direction: column; gap: 8px; }
  .sec + .sec { padding-top: 12px; border-top: 1px solid var(--line); }
  .sec-hd {
    display: flex; align-items: center; justify-content: space-between; gap: 6px;
    font-size: 11.5px; font-weight: 700; color: var(--ink-2);
  }
  .sec-sub { font-size: 11px; font-weight: 400; color: var(--ink-3); }

  .sel-header {
    display: flex; align-items: center; justify-content: space-between; gap: 6px;
    padding-bottom: 8px; border-bottom: 1px solid var(--line);
  }
  .sel-pill {
    font-size: 10.5px; font-weight: 700; padding: 2px 6px; border-radius: 4px;
    background: var(--accent-bg); color: var(--accent); flex-shrink: 0;
  }
  .sel-pill.p-text { background: #ecfdf5; color: #047857; }
  .sel-pill.p-arrow { background: #fff7ed; color: #c2410c; }
  .sel-pill.p-ai { background: var(--ai-bg); color: var(--ai); }
  .sel-name {
    flex: 1; min-width: 0; font-size: 12.5px; font-weight: 700; color: var(--ink);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }

  /* Controls */
  .in-text, .in-sel, .in-area {
    width: 100%; border: 1px solid var(--line-strong); border-radius: 6px;
    padding: 6px 9px; font-family: inherit; font-size: 12px;
    color: var(--ink); background: var(--surface); user-select: text;
  }
  .in-area { min-height: 60px; resize: vertical; line-height: 1.5; }
  .in-text:focus, .in-sel:focus, .in-area:focus { border-color: var(--accent); outline: none; }

  .row { display: flex; align-items: center; gap: 6px; }
  .row-between { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .seg {
    display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 2px;
    background: #eef2f6; padding: 2px; border-radius: 6px; border: 1px solid var(--line);
  }
  .seg button {
    height: 26px; border: none; background: transparent; border-radius: 4px; padding: 0 3px;
    font-family: inherit; font-size: 11px; font-weight: 500; color: var(--ink-2); cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; gap: 2px; white-space: nowrap;
  }
  .seg button:hover { color: var(--ink); }
  .seg button.active {
    background: #fff; color: var(--accent); font-weight: 700;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
  }

  .btn-sm {
    height: 27px; padding: 0 9px; border-radius: 6px;
    border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink);
    font-family: inherit; font-size: 11.5px; font-weight: 500; cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; gap: 4px; white-space: nowrap;
  }
  .btn-sm:hover { background: var(--hover); border-color: #94a3b8; }
  .btn-sm.active { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); font-weight: 600; }
  .btn-sm.danger { color: var(--danger); border-color: #fecaca; background: var(--danger-bg); }
  .btn-sm.danger:hover { background: #fee2e2; }
  .btn-sm.ai { color: var(--ai); border-color: var(--ai-bd); background: var(--ai-bg); font-weight: 600; }
  .btn-sm.ai:hover { background: #ede9fe; }
  .btn-full { width: 100%; height: 32px; font-weight: 600; }

  .slider-row { display: flex; align-items: center; gap: 8px; }
  .slider-row label { font-size: 11.5px; color: var(--ink-2); min-width: 44px; }
  .slider-row input[type="range"] { flex: 1; accent-color: var(--accent); cursor: pointer; }
  .slider-row .val {
    min-width: 38px; text-align: right; font-size: 11.5px; font-weight: 600;
    color: var(--ink); font-variant-numeric: tabular-nums;
  }

  /* Swatches */
  .sw-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .sw-btn {
    width: 22px; height: 22px; border-radius: 5px; border: 1px solid rgba(15, 23, 42, 0.18);
    cursor: pointer; padding: 0; transition: transform 0.1s;
  }
  .sw-btn:hover { transform: scale(1.1); }
  .sw-btn.active { outline: 2px solid var(--accent); outline-offset: 1.5px; }
  .sw-btn.reset {
    background: linear-gradient(135deg, #fff 44%, #dc2626 48%, #dc2626 52%, #fff 56%);
  }

  /* Spacious 2-Col Image Swap & Style Grids (Readable Thumbnails!) */
  .swap-grid {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;
  }
  .swap-card {
    border: 1.5px solid var(--line); border-radius: 7px; background: #fff;
    padding: 6px; cursor: pointer; display: flex; flex-direction: column; gap: 5px;
    transition: border-color 0.14s, background 0.14s;
  }
  .swap-card:hover { border-color: #93c5fd; background: #f8fbff; }
  .swap-card.active { border-color: var(--accent); background: var(--accent-bg); }
  .swap-thumb {
    width: 100%; height: 64px; border-radius: 5px; background: #ffffff;
    border: 1px solid #eef2f6; display: flex; align-items: center; justify-content: center;
    overflow: hidden; padding: 4px;
  }
  .swap-thumb img, .swap-thumb svg { max-width: 100%; max-height: 100%; object-fit: contain; display: block; }
  .swap-lbl {
    font-size: 11px; font-weight: 500; color: var(--ink); text-align: center;
    line-height: 1.3; overflow: hidden; display: -webkit-box;
    -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  }
  .swap-card.active .swap-lbl { color: var(--accent); font-weight: 700; }

  .style-grid {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px;
  }
  .st-card {
    border: 1px solid var(--line); border-radius: 6px; background: #fff;
    padding: 5px; cursor: pointer; display: flex; flex-direction: column; gap: 4px;
  }
  .st-card:hover { border-color: var(--line-strong); background: #f8fafc; }
  .st-card.active { border-color: var(--accent); background: var(--accent-bg); }
  .st-thumb {
    height: 40px; background: #f8fafc; border-radius: 4px;
    display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 2px;
  }
  .st-thumb svg { max-width: 100%; max-height: 100%; }
  .st-name { font-size: 11px; text-align: center; color: var(--ink); font-weight: 500; }
  .st-card.active .st-name { color: var(--accent); font-weight: 700; }

  /* Layer Tree */
  .filter-pills { display: flex; gap: 4px; flex-wrap: wrap; }
  .f-pill {
    height: 24px; padding: 0 8px; border-radius: 99px; border: 1px solid var(--line);
    background: #fff; color: var(--ink-2); font-family: inherit; font-size: 11px; cursor: pointer;
  }
  .f-pill.active { background: var(--ink); border-color: var(--ink); color: #fff; font-weight: 600; }
  .layer-list { display: flex; flex-direction: column; gap: 2px; }
  .layer-row {
    display: flex; align-items: center; gap: 6px; height: 29px; padding: 0 7px;
    border-radius: 5px; cursor: pointer; border: 1px solid transparent;
  }
  .layer-row:hover { background: var(--hover); }
  .layer-row.active { background: var(--accent-bg); border-color: var(--accent-bd); color: var(--accent); }
  .layer-row.is-hidden { opacity: 0.45; }
  .layer-ico { width: 14px; height: 14px; color: var(--ink-3); flex-shrink: 0; display: flex; align-items: center; }
  .layer-row.active .layer-ico { color: var(--accent); }
  .layer-name { flex: 1; min-width: 0; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .layer-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); flex-shrink: 0; }
  .layer-dot.ai { background: var(--ai); }
  .layer-eye {
    width: 22px; height: 22px; border: none; background: transparent; color: var(--ink-3);
    border-radius: 4px; cursor: pointer; display: flex; align-items: center; justify-content: center;
  }
  .layer-eye:hover { background: #e2e8f0; color: var(--ink); }

  /* AI Delegation Lane */
  .ai-note {
    padding: 8px 10px; border-radius: 6px; background: var(--ai-bg);
    border: 1px solid var(--ai-bd); color: #5b21b6; font-size: 11.5px; line-height: 1.5;
  }
  .chip-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
  .ai-chip {
    padding: 6px 8px; border-radius: 6px; border: 1px solid var(--line-strong);
    background: #fff; color: var(--ink-2); font-family: inherit; font-size: 11.5px;
    cursor: pointer; text-align: left;
  }
  .ai-chip.active { border-color: var(--ai); background: var(--ai-bg); color: var(--ai); font-weight: 600; }
  .ai-task-card {
    padding: 8px 9px; border-radius: 6px; background: #fff; border: 1px solid var(--line);
    display: flex; align-items: flex-start; justify-content: space-between; gap: 6px; cursor: pointer;
  }
  .ai-task-card:hover { border-color: var(--ai-bd); }
  .ai-task-card .t-title { font-size: 11.5px; font-weight: 700; color: var(--ink); }
  .ai-task-card .t-desc { font-size: 11px; color: var(--ink-3); margin-top: 2px; line-height: 1.4; }
  .ai-del {
    border: none; background: transparent; color: var(--ink-3); cursor: pointer;
    font-size: 13px; padding: 0 4px; border-radius: 4px;
  }
  .ai-del:hover { background: var(--danger-bg); color: var(--danger); }

  /* ===== Canvas Stage ===== */
  .stage {
    position: relative; overflow: hidden; background: var(--mat);
    display: flex; align-items: center; justify-content: center;
    touch-action: none;
  }
  .stage.tool-crosshair { cursor: crosshair; }
  .stage.tool-text { cursor: text; }
  .stage.panning { cursor: grabbing; }
  .canvas-pan {
    width: 0; height: 0; overflow: visible;
    transform-origin: center center; will-change: transform;
    display: flex; align-items: center; justify-content: center;
  }
  .artboard {
    background: #fff; border-radius: 3px;
    box-shadow: 0 6px 24px rgba(15, 23, 42, 0.09), 0 1px 3px rgba(15, 23, 42, 0.06);
    line-height: 0; position: relative;
  }
  .artboard.grayscale { filter: grayscale(100%); }
  #mainSvg { display: block; }
  .svg-atom { cursor: grab; }
  .svg-atom:active { cursor: grabbing; }
  .svg-atom.kind-text { cursor: move; }
  .sel-handle { cursor: nwse-resize; }
  .sel-handle[data-corner="ne"], .sel-handle[data-corner="sw"] { cursor: nesw-resize; }
  .arrow-handle { cursor: move; }

  /* Floating Contextual Quick-Bar on Canvas */
  .float-bar {
    position: absolute; z-index: 35; display: none;
    background: #ffffff; border: 1px solid var(--line-strong); border-radius: 8px;
    box-shadow: var(--shadow-md); padding: 4px 5px;
    align-items: center; gap: 3px; white-space: nowrap;
  }
  .float-bar.show { display: flex; }
  .fb-btn {
    height: 26px; padding: 0 7px; border: none; border-radius: 5px;
    background: transparent; color: var(--ink-2); font-family: inherit;
    font-size: 11.5px; font-weight: 600; cursor: pointer;
    display: inline-flex; align-items: center; gap: 3px;
  }
  .fb-btn:hover { background: var(--hover); color: var(--ink); }
  .fb-btn.active { background: var(--accent-bg); color: var(--accent); }
  .fb-btn.ai { color: var(--ai); }
  .fb-btn.ai:hover { background: var(--ai-bg); }
  .fb-btn.danger:hover { background: var(--danger-bg); color: var(--danger); }
  .fb-sep { width: 1px; height: 15px; background: var(--line); margin: 0 2px; }

  /* Inline Double-Click Text Editor Overlay */
  .inline-editor {
    position: fixed; z-index: 65; display: none;
    background: #ffffff; border: 2px solid var(--accent); border-radius: 5px;
    box-shadow: var(--shadow-md); padding: 2px 6px;
    font-family: "Noto Sans SC", "Microsoft YaHei", sans-serif;
    color: var(--ink); outline: none; user-select: text;
    min-width: 80px; text-align: center;
  }

  /* Hover Preview Pop for Large Swap Card View */
  .hover-tag {
    position: fixed; pointer-events: none; z-index: 55; display: none;
    background: rgba(15, 23, 42, 0.88); color: #fff; font-size: 11px;
    padding: 3px 8px; border-radius: 5px; white-space: nowrap;
  }
  .orig-banner {
    position: absolute; top: 12px; left: 50%; transform: translateX(-50%); z-index: 40;
    background: rgba(15, 23, 42, 0.86); color: #fff; padding: 5px 14px;
    border-radius: 99px; font-size: 12px; font-weight: 600; display: none; pointer-events: none;
  }
  .orig-banner.show { display: block; }

  /* ===== Bottom Status Bar ===== */
  .statusbar {
    background: var(--chrome); border-top: 1px solid var(--line);
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 12px; font-size: 11px; color: var(--ink-3);
  }
  .sb-group { display: flex; align-items: center; gap: 10px; }
  .sb-toggle {
    border: none; background: transparent; color: var(--ink-2); font-family: inherit;
    font-size: 11px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; padding: 2px 6px; border-radius: 4px;
  }
  .sb-toggle:hover { background: var(--hover); }
  .sb-toggle.on { color: var(--ai); font-weight: 600; background: var(--ai-bg); }

  /* ===== Clean Modal (Export Brief / AI Prompt) ===== */
  .modal-mask {
    display: none; position: fixed; inset: 0; background: rgba(15, 23, 42, 0.42);
    z-index: 80; align-items: center; justify-content: center; padding: 16px;
  }
  .modal-mask.open { display: flex; }
  .modal {
    width: 640px; max-width: 100%; max-height: 84dvh;
    background: #fff; border-radius: 10px; box-shadow: var(--shadow-md);
    display: flex; flex-direction: column; overflow: hidden;
  }
  .modal-hd {
    padding: 12px 16px; border-bottom: 1px solid var(--line);
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }
  .modal-hd strong { font-size: 13.5px; color: var(--ink); }
  .modal-bd { padding: 14px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
  .export-ta {
    width: 100%; height: 270px; border: 1px solid var(--line-strong); border-radius: 6px;
    padding: 10px; font-family: "Consolas", "Noto Sans SC", monospace;
    font-size: 12px; line-height: 1.55; color: var(--ink); background: #f8fafc;
    resize: vertical; user-select: text;
  }
  .modal-ft {
    padding: 10px 16px; border-top: 1px solid var(--line); background: var(--panel);
    display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
  }

  .toast {
    position: fixed; bottom: 38px; left: 50%; transform: translateX(-50%);
    background: #0f172a; color: #fff; padding: 6px 14px; border-radius: 99px;
    font-size: 12px; font-weight: 500; opacity: 0; pointer-events: none;
    transition: opacity 0.16s; z-index: 90; white-space: nowrap;
  }
  .toast.show { opacity: 1; }

  /* ===== Unified Responsive Mobile Layout (<= 820px) ===== */
  @media (max-width: 820px) {
    .app { grid-template-rows: 44px 1fr; }
    .statusbar { display: none; }
    .tb-hide-m { display: none !important; }
    .toolbar { padding: 0 6px; gap: 4px; }
    .tb-zone { gap: 2px; }
    .tb-sep { margin: 0 2px; }
    .tb-select { max-width: 102px; font-size: 11.5px; padding: 0 18px 0 6px; }
    .tb-btn { height: 29px; padding: 0 6px; font-size: 11.5px; }
    .tb-btn.primary { padding: 0 9px; }
    .workspace {
      grid-template-columns: 1fr;
      grid-template-rows: minmax(40dvh, 1fr) minmax(240px, 48dvh);
    }
    .stage { order: 1; }
    .sidebar {
      order: 2; border-right: none; border-top: 1px solid var(--line-strong);
      box-shadow: 0 -4px 14px rgba(15, 23, 42, 0.06);
    }
    .float-bar { display: none !important; }
    .side-body { padding: 10px; gap: 10px; }
    .swap-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .swap-thumb { height: 52px; }
  }
</style>
</head>
<body>
<div class="app">
  <!-- ===== Top Toolbar: 3 Clean Functional Zones ===== -->
  <header class="toolbar">
    <!-- Zone 1: Figure & Undo/Redo -->
    <div class="tb-zone">
      <select class="tb-select" id="figureSelect" title="切换图稿"></select>
      <span class="tb-sep"></span>
      <button class="tb-btn tb-icon-only" id="btnUndo" type="button" title="撤销 (Ctrl+Z)" disabled>
        <svg viewBox="0 0 16 16"><path d="M4.5 6.5H10a3.5 3.5 0 1 1 0 7H7.5"/><path d="M6.5 4 4 6.5 6.5 9"/></svg>
      </button>
      <button class="tb-btn tb-icon-only" id="btnRedo" type="button" title="重做 (Ctrl+Y)" disabled>
        <svg viewBox="0 0 16 16"><path d="M11.5 6.5H6a3.5 3.5 0 1 0 0 7h2.5"/><path d="M9.5 4 12 6.5 9.5 9"/></svg>
      </button>
    </div>

    <!-- Zone 2: 5 Direct Canvas Tools -->
    <div class="tb-zone">
      <button class="tb-btn active" data-tool="select" type="button" title="点选、拖动、缩放、双击改字 (V)">
        <svg viewBox="0 0 16 16"><path d="M3 2l4.5 11.5 1.8-4.2L13.5 7.5 3 2z"/></svg>
        <span class="tb-hide-m">选择</span>
      </button>
      <button class="tb-btn" data-tool="text" type="button" title="点击画布新增文字 (T)">
        <svg viewBox="0 0 16 16"><path d="M3 3.5h10M8 3.5v9M5.5 12.5h5"/></svg>
        <span class="tb-hide-m">加字</span>
      </button>
      <button class="tb-btn" data-tool="arrow" type="button" title="拖拽画出新箭头连线 (A)">
        <svg viewBox="0 0 16 16"><path d="M3 12.5 12.5 3m0 0H7.5m5 0v5"/></svg>
        <span class="tb-hide-m">加箭头</span>
      </button>
      <button class="tb-btn tb-hide-m" data-tool="box" type="button" title="拖拽画出圆角框或标注框 (R)">
        <svg viewBox="0 0 16 16"><rect x="2.5" y="3.5" width="11" height="9" rx="2"/></svg>
        <span>加框</span>
      </button>
      <button class="tb-btn ai-tool tb-hide-m" data-tool="ai_region" type="button" title="圈出区域交给 AI 找图或重画 (M)">
        <svg viewBox="0 0 16 16"><rect x="2.5" y="2.5" width="11" height="11" rx="1.5" stroke-dasharray="2.5 2"/></svg>
        <span>圈给 AI</span>
      </button>
    </div>

    <!-- Zone 3: View, AI Queue & Direct Export -->
    <div class="tb-zone">
      <button class="tb-btn tb-hide-m" id="btnCompare" type="button" title="按住查看未修改原图">看原图</button>
      <button class="tb-btn tb-hide-m" id="btnGray" type="button" title="黑白打印预览">黑白</button>
      <span class="tb-sep tb-hide-m"></span>
      <button class="tb-btn tb-icon-only tb-hide-m" id="btnZoomOut" type="button" title="缩小">−</button>
      <span class="tb-zoom tb-hide-m" id="zoomVal">100%</span>
      <button class="tb-btn tb-icon-only tb-hide-m" id="btnZoomIn" type="button" title="放大">+</button>
      <button class="tb-btn tb-hide-m" id="btnZoomFit" type="button" title="适配窗口">适配</button>
      <span class="tb-sep tb-hide-m"></span>
      <button class="tb-btn ai-pill tb-hide-m" id="btnOpenAiTab" type="button" title="查看交给 AI 的待办任务">
        <span>交给 AI</span>
        <span class="ai-badge" id="topAiBadge" style="display:none;">0</span>
      </button>
      <div class="pop-wrap">
        <button class="tb-btn primary" id="btnExportMenu" type="button">
          <svg viewBox="0 0 16 16"><path d="M8 2.5v7.5m0 0-3-3m3 3 3-3M2.5 13h11"/></svg>
          <span>导出 ▾</span>
        </button>
        <div class="drop-menu" id="exportMenu">
          <button type="button" class="drop-item" id="miPng600">
            <strong>直接存 600 DPI 高清 PNG</strong>
            <span>改完直接插进 Word / 申报书，4 倍高清无损</span>
          </button>
          <button type="button" class="drop-item" id="miSvg">
            <strong>直接存真矢量 SVG</strong>
            <span>保留全部改字/位移/换图/新箭头，可一键转 PPT</span>
          </button>
          <div class="drop-sep"></div>
          <button type="button" class="drop-item" id="miAiBrief">
            <strong style="color:var(--ai);">导出 / 复制“发给 AI”修改单</strong>
            <span>含画布修改记录与 AI 找图/重画待办，直接粘回对话</span>
          </button>
          <div class="drop-sep"></div>
          <button type="button" class="drop-item danger" id="miResetFig">
            <strong>还原当前图全部修改</strong>
            <span>清除本图改动并恢复初始稿（可用撤销找回）</span>
          </button>
        </div>
      </div>
    </div>
  </header>

  <!-- ===== Workspace: 3-Tab Clean Sidebar + Live Direct-Manipulation Canvas ===== -->
  <div class="workspace">
    <aside class="sidebar">
      <div class="side-tabs">
        <button class="side-tab active" data-stab="edit" type="button">编辑</button>
        <button class="side-tab" data-stab="layers" type="button">图层</button>
        <button class="side-tab ai-tab" data-stab="ai" type="button">交给 AI <span class="ai-badge" id="tabAiBadge" style="display:none;">0</span></button>
      </div>
      <div class="side-body" id="sideBody"></div>
    </aside>

    <main class="stage" id="canvasStage">
      <div class="orig-banner" id="origBanner">正在对比未修改原图（松开恢复）</div>
      <div class="float-bar" id="floatBar"></div>
      <div class="canvas-pan" id="canvasPan">
        <div class="artboard" id="artboard">
          <svg id="mainSvg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540"></svg>
        </div>
      </div>
    </main>
  </div>

  <!-- ===== Bottom Status Bar ===== -->
  <footer class="statusbar">
    <div class="sb-group">
      <span id="sbDims">900 × 540</span>
      <span>|</span>
      <span id="sbTip">单击选中 · 拖拽移动 · 拉 4 角缩放 · 双击文字直接改 · Shift 多选 · 空格拖动画布</span>
    </div>
    <div class="sb-group">
      <button type="button" class="sb-toggle on" id="btnToggleAiMarks">显示 AI 标记</button>
      <span id="sbSaved">已自动保存</span>
    </div>
  </footer>
</div>

<!-- Export / AI Brief Modal -->
<div class="modal-mask" id="exportModal">
  <div class="modal">
    <div class="modal-hd">
      <strong>发给 AI 的修改单（直接复制粘回对话即可）</strong>
      <div class="tb-zone">
        <button class="tb-btn active" id="mTabPrompt" type="button">中文修改单</button>
        <button class="tb-btn" id="mTabJson" type="button">JSON 配置</button>
        <button class="tb-btn tb-icon-only" id="btnCloseModal" type="button">✕</button>
      </div>
    </div>
    <div class="modal-bd">
      <textarea class="export-ta" id="exportText" readonly></textarea>
    </div>
    <div class="modal-ft">
      <div class="tb-zone">
        <button class="btn-sm" id="btnModalPng" type="button">存 600 DPI PNG</button>
        <button class="btn-sm" id="btnModalSvg" type="button">存真矢量 SVG</button>
        <button class="btn-sm" id="btnModalJson" type="button">存 JSON</button>
      </div>
      <div class="tb-zone">
        <button class="btn-sm" id="btnOneClickBundle" type="button">打包下载</button>
        <button class="tb-btn primary" id="btnCopyBrief" type="button">一键复制，发给 AI</button>
      </div>
    </div>
  </div>
</div>

<input type="text" class="inline-editor" id="inlineEditor" />
<div class="hover-tag" id="hoverTag"></div>
<div class="toast" id="toast"></div>
<input id="assetUploadInput" type="file" accept="image/*" style="display:none;" />

<script>
const STUDIO_DATA = __STUDIO_DATA_JSON__;

// =========================================================================
// Curated Presets (Zero Fake / Ugly Filters!)
// =========================================================================
const GLOBAL_PALETTES = [
  { id: "original", name: "原图配色", dots: ["#3b82f6", "#10b981", "#f59e0b"], primary: "#2563eb", secondary: "#14968e", accent: "#e07a32", ink: "#17202e" },
  { id: "sky_clear", name: "清朗空天", dots: ["#3368c6", "#58b368", "#f0a030"], primary: "#3368c6", secondary: "#4da362", accent: "#e68a2e", ink: "#17202e" },
  { id: "pearl_glass", name: "珍珠通透", dots: ["#39387a", "#4da86b", "#d97a7e"], primary: "#39387a", secondary: "#4da86b", accent: "#d97a7e", ink: "#1b1d33" },
  { id: "mineral_quad", name: "清润彩韵", dots: ["#4d9a86", "#e46c63", "#e5a83b"], primary: "#4d9a86", secondary: "#e46c63", accent: "#e5a83b", ink: "#1f2933" },
  { id: "cobalt_editorial", name: "期刊钴蓝", dots: ["#2563eb", "#475569", "#94a3b8"], primary: "#2563eb", secondary: "#475569", accent: "#0284c7", ink: "#181e26" },
  { id: "warm_ink", name: "暖米墨灰", dots: ["#9f3a38", "#2d7a78", "#c28b42"], primary: "#9f3a38", secondary: "#2d7a78", accent: "#c28b42", ink: "#241f1c" },
];

const SWATCHES = [
  { hex: "", name: "原色" },
  { hex: "#0f172a", name: "深墨" },
  { hex: "#2563eb", name: "钴蓝" },
  { hex: "#0284c7", name: "天蓝" },
  { hex: "#14968e", name: "青碧" },
  { hex: "#16a34a", name: "翠绿" },
  { hex: "#d97706", name: "杏金" },
  { hex: "#dc2626", name: "朱红" },
  { hex: "#7c3aed", name: "雅紫" },
  { hex: "#64748b", name: "岩灰" },
];

const STYLE_CATALOG = {
  canvas: [
    { id: "pure_white", name: "纯白纸底", bg: "#ffffff", frame: "none", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#fff" stroke="#cbd5e1"/></svg>` },
    { id: "warm_paper", name: "浅暖米纸", bg: "#faf7f1", frame: "none", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#faf7f1" stroke="#d8ccb4"/></svg>` },
    { id: "ice_mist", name: "极淡冰蓝", bg: "#f5f9ff", frame: "none", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#f5f9ff" stroke="#cbdcf4"/></svg>` },
    { id: "open_corners", name: "开放四角标", bg: "#ffffff", frame: "corners", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#fff"/><path d="M12,15V9h8M70,9h8v6M12,29v6h8M70,35h8v-6" fill="none" stroke="#2563eb" stroke-width="1.8"/></svg>` },
    { id: "journal_topbar", name: "期刊顶细线", bg: "#ffffff", frame: "journal_rule", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#fff" stroke="#e2e8f0"/><line x1="12" y1="10" x2="78" y2="10" stroke="#0f172a" stroke-width="2"/><line x1="12" y1="34" x2="78" y2="34" stroke="#cbd5e1"/></svg>` },
    { id: "blueprint_grid", name: "淡点阵纸", bg: "#ffffff", frame: "dotgrid", thumb: `<svg viewBox="0 0 90 44"><rect x="6" y="5" width="78" height="34" fill="#fff" stroke="#e2e8f0"/><g fill="#94a3b8"><circle cx="22" cy="16" r="1.2"/><circle cx="45" cy="16" r="1.2"/><circle cx="68" cy="16" r="1.2"/><circle cx="22" cy="28" r="1.2"/><circle cx="45" cy="28" r="1.2"/><circle cx="68" cy="28" r="1.2"/></g></svg>` },
  ],
  plate: [
    { id: "keep", name: "保持原样", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="7" width="66" height="28" rx="4" fill="#f1f5f9" stroke="#94a3b8" stroke-dasharray="3 2"/></svg>` },
    { id: "slab_25d", name: "2.5D 融白托台", thumb: `<svg viewBox="0 0 90 42"><polygon points="16,13 74,13 82,30 8,30" fill="#bfdbfe" opacity="0.8"/><rect x="8" y="30" width="74" height="4" fill="#2563eb" opacity="0.75"/></svg>` },
    { id: "soft_dashed_quad", name: "柔彩虚线框", thumb: `<svg viewBox="0 0 90 42"><rect x="10" y="6" width="70" height="30" rx="10" fill="#ecfdf5" stroke="#10b981" stroke-width="1.8" stroke-dasharray="5 3"/></svg>` },
    { id: "open_bracket", name: "开放四角标", thumb: `<svg viewBox="0 0 90 42"><path d="M12,16V7h10M68,7h10v9M12,26v9h10M68,35h10v-9" fill="none" stroke="#2563eb" stroke-width="2"/></svg>` },
    { id: "pastel_ribbon", name: "无框柔彩带", thumb: `<svg viewBox="0 0 90 42"><rect x="10" y="9" width="70" height="24" rx="12" fill="#e0f2fe"/></svg>` },
    { id: "hairline_card", name: "白底细线框", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="7" width="66" height="28" rx="4" fill="#fff" stroke="#94a3b8" stroke-width="1.2"/></svg>` },
    { id: "frameless", name: "彻底去框", thumb: `<svg viewBox="0 0 90 42"><rect x="14" y="8" width="62" height="26" fill="none" stroke="#cbd5e1" stroke-dasharray="2 3"/><line x1="20" y1="30" x2="70" y2="12" stroke="#94a3b8"/></svg>` },
  ],
  module: [
    { id: "keep", name: "保持原样", thumb: `<svg viewBox="0 0 90 42"><rect x="14" y="7" width="62" height="28" rx="4" fill="#f1f5f9" stroke="#94a3b8" stroke-dasharray="3 2"/></svg>` },
    { id: "matte_card", name: "哑光白底卡", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="7" width="66" height="28" rx="5" fill="#fff" stroke="#2563eb" stroke-width="1.3"/></svg>` },
    { id: "top_accent_mod", name: "顶彩标带卡", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="7" width="66" height="28" rx="4" fill="#fff" stroke="#cbd5e1"/><rect x="12" y="7" width="66" height="5" rx="2" fill="#2563eb"/></svg>` },
    { id: "soft_pill", name: "柔和浅胶囊", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="10" width="66" height="22" rx="11" fill="#dbeafe" stroke="#60a5fa"/></svg>` },
    { id: "frosted_block", name: "磨砂玻璃块", thumb: `<svg viewBox="0 0 90 42"><rect x="12" y="7" width="66" height="28" rx="6" fill="#e0f2fe" fill-opacity="0.72" stroke="#38bdf8"/></svg>` },
    { id: "frameless", name: "去边框留字", thumb: `<svg viewBox="0 0 90 42"><line x1="22" y1="18" x2="68" y2="18" stroke="#334155" stroke-width="2.2"/><line x1="30" y1="26" x2="60" y2="26" stroke="#94a3b8" stroke-width="1.8"/></svg>` },
  ],
  connector: [
    { id: "solid", name: "实线", dash: "none" },
    { id: "dash_long", name: "长虚", dash: "7,4" },
    { id: "dash_short", name: "短虚", dash: "4,3" },
    { id: "dashdot", name: "点划", dash: "8,3,2,3" },
    { id: "dotted", name: "圆点", dash: "2,4" },
  ],
};

const AI_INTENTS = [
  { id: "search_img", mode: "search", src: "open_svg", label: "找高清替换图", ph: "描述想找的设备、图标或参考素材（例如：白色圆润语音一体机，30°等轴测）" },
  { id: "redraw_3d", mode: "create", track: "anchored_3d", label: "重画 3D / 换视角", ph: "写清要重画成什么物体或视角（例如：改为 30° 左等轴测磨砂铝主机，纯白无字）" },
  { id: "redraw_plot", mode: "create", track: "py_microplot", label: "重绘科学微图", ph: "写清想改的数据图样式（例如：改成双线置信带或三线对照表）" },
  { id: "relayout", mode: "create", track: "custom_vector", label: "重排这一块结构", ph: "写清想怎么调整排版或视觉表达（例如：去掉方框改成无框花括号列表）" },
];

const AI_DIRECTIONS = ["保持原方向", "自下而上叠层", "从左到右推进", "左右镜像对照", "四象限矩阵", "中心环形辐射"];
const AI_SIZES = ["保持原比例", "16:10 标准横版", "16:9 宽屏横版", "1.85:1 超宽通栏", "4:3 充实横版"];

const KIND_ICONS = {
  text: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 3.5h10M8 3.5v9M5.5 12.5h5"/></svg>`,
  asset3d: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 2l5.2 2.8v6.4L8 14l-5.2-2.8V4.8z"/><path d="M8 7.8v6.2M8 7.8L2.8 4.8M8 7.8l5.2-3"/></svg>`,
  plate: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="3" width="12" height="10" rx="1.5" stroke-dasharray="2.5 1.5"/></svg>`,
  module: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/></svg>`,
  microplot: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2.5 2.5v11h11"/><path d="M5 10l2.5-3 2.5 1.8L13 5"/></svg>`,
  connector: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2.5 12L13 4m0 0H8.5m4.5 0v4.5"/></svg>`,
  region: `<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2.5" y="2.5" width="11" height="11" stroke-dasharray="2.5 2"/></svg>`,
};

// =========================================================================
// State, Undo/Redo History & LocalStorage Persistence
// =========================================================================
const STATE = {
  figId: "",
  zoom: 1.0,
  panX: 0,
  panY: 0,
  grayscale: false,
  compareOrig: false,
  showAiMarks: true,
  tool: "select", // select | text | arrow | box | ai_region
  sideTab: "edit", // edit | layers | ai
  layerFilter: "all",
  layerSearch: "",
  selectedIds: [], // array of block/added/region IDs (supports Shift multi-select!)
  aiIntentId: "search_img",
  exportTab: "prompt",
  configs: {}, // figId -> { paletteId, canvasBgId, aiDirection, aiSize, blocks: {}, addedItems: [], aiRegions: [] }
  history: {}, // figId -> { past: [], future: [] }
};

function getCurFig() { return STUDIO_DATA.figures.find(f => f.id === STATE.figId) || null; }
function emptyCfg() {
  return {
    paletteId: "original", canvasBgId: "pure_white",
    aiDirection: "保持原方向", aiSize: "保持原比例",
    blocks: {}, addedItems: [], aiRegions: [],
  };
}
function getCfg(figId) {
  if (!STATE.configs[figId]) {
    const saved = loadSavedCfg(figId);
    STATE.configs[figId] = saved || emptyCfg();
  }
  return STATE.configs[figId];
}
function getHist(figId) {
  if (!STATE.history[figId]) STATE.history[figId] = { past: [], future: [] };
  return STATE.history[figId];
}
function storageKey(figId) { return `agy_figstudio_v4_${STUDIO_DATA.projectName || "proj"}_${figId}`; }
function loadSavedCfg(figId) {
  try {
    const raw = localStorage.getItem(storageKey(figId));
    if (!raw) return null;
    const obj = JSON.parse(raw);
    if (obj && typeof obj === "object" && obj.blocks) return Object.assign(emptyCfg(), obj);
  } catch (e) {}
  return null;
}
function saveCfgNow(figId) {
  try {
    localStorage.setItem(storageKey(figId), JSON.stringify(getCfg(figId)));
    const el = document.getElementById("sbSaved");
    if (el) el.textContent = "已自动保存";
  } catch (e) {}
}
function pushHistory() {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  h.past.push(JSON.stringify(getCfg(fig.id)));
  if (h.past.length > 50) h.past.shift();
  h.future = [];
  updateHistoryButtons();
}
function commitChange(skipRender = false) {
  const fig = getCurFig();
  if (!fig) return;
  saveCfgNow(fig.id);
  updateHistoryButtons();
  updateAiBadges();
  if (!skipRender) { renderCanvas(); renderSidebar(); }
}
function undo() {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  if (!h.past.length) return;
  h.future.push(JSON.stringify(getCfg(fig.id)));
  STATE.configs[fig.id] = JSON.parse(h.past.pop());
  saveCfgNow(fig.id);
  updateHistoryButtons();
  renderCanvas(); renderSidebar(); updateAiBadges();
  showToast("已撤销");
}
function redo() {
  const fig = getCurFig();
  if (!fig) return;
  const h = getHist(fig.id);
  if (!h.future.length) return;
  h.past.push(JSON.stringify(getCfg(fig.id)));
  STATE.configs[fig.id] = JSON.parse(h.future.pop());
  saveCfgNow(fig.id);
  updateHistoryButtons();
  renderCanvas(); renderSidebar(); updateAiBadges();
  showToast("已重做");
}
function updateHistoryButtons() {
  const fig = getCurFig();
  const h = fig ? getHist(fig.id) : { past: [], future: [] };
  document.getElementById("btnUndo").disabled = !h.past.length;
  document.getElementById("btnRedo").disabled = !h.future.length;
}

function getAllItems(fig) {
  if (!fig) return [];
  const cfg = getCfg(fig.id);
  return [...fig.blocks, ...(cfg.addedItems || []), ...(cfg.aiRegions || [])];
}
function findItem(fig, id) { return getAllItems(fig).find(x => x.id === id) || null; }
function getBc(figId, bid) {
  const cfg = getCfg(figId);
  if (!cfg.blocks[bid]) {
    cfg.blocks[bid] = {
      dx: 0, dy: 0, scale: 1, flipX: false, opacity: null, zOffset: 0, hidden: false,
      styleId: "keep", colorHex: "", strokeHex: "", fillOpacity: null, rx: null,
      strokeDash: "", strokeWidth: 0, arrowMode: "keep",
      rasterTone: "orig",
      assetId: "", assetName: "", customAssetUri: "",
      textEdit: null, fontDelta: 0, boldToggle: null, textAlign: "", whiteHalo: false,
      aiSearch: { enabled: false, source: "open_svg", keywords: "", detail: "" },
      aiCreate: { enabled: false, track: "custom_vector", detail: "" },
    };
  }
  return cfg.blocks[bid];
}
function isEdited(bc) {
  if (!bc) return false;
  return Boolean(
    bc.dx || bc.dy || (bc.scale && Math.abs(bc.scale - 1) > 0.005) || bc.flipX || bc.opacity !== null ||
    bc.zOffset || bc.hidden || (bc.styleId && bc.styleId !== "keep") || bc.colorHex || bc.strokeHex ||
    bc.fillOpacity !== null || bc.rx !== null || bc.strokeDash || bc.strokeWidth ||
    (bc.arrowMode && bc.arrowMode !== "keep") || (bc.rasterTone && bc.rasterTone !== "orig") ||
    bc.assetId || bc.customAssetUri || bc.textEdit !== null || bc.fontDelta || bc.boldToggle !== null ||
    bc.textAlign || bc.whiteHalo
  );
}
function hasAiTask(bc) {
  return Boolean(bc && ((bc.aiSearch && bc.aiSearch.enabled) || (bc.aiCreate && bc.aiCreate.enabled)));
}
function getPal(pid) { return GLOBAL_PALETTES.find(p => p.id === pid) || GLOBAL_PALETTES[0]; }
function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => t.classList.remove("show"), 1800);
}
function hexRgba(hex, a) {
  if (!hex || !hex.startsWith("#")) return `rgba(37,99,235,${a})`;
  let h = hex.slice(1);
  if (h.length === 3) h = h.split("").map(c => c + c).join("");
  const n = parseInt(h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
function escAttr(s) { return String(s || "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;"); }

// Backward-compatible target selection API (used by verify-studio & internal handlers)
function selectTarget(target, switchToEdit = false) {
  if (!target || target.type === "canvas") {
    STATE.selectedIds = [];
  } else if (target.type === "block" && target.id) {
    STATE.selectedIds = [target.id];
  }
  if (switchToEdit) STATE.sideTab = "edit";
  renderCanvas();
  renderSidebar();
}
function toggleSelectId(id, additive) {
  if (!id) { STATE.selectedIds = []; }
  else if (additive) {
    const idx = STATE.selectedIds.indexOf(id);
    if (idx >= 0) STATE.selectedIds.splice(idx, 1);
    else STATE.selectedIds.push(id);
  } else {
    STATE.selectedIds = [id];
  }
  if (STATE.sideTab !== "ai") STATE.sideTab = "edit";
  renderCanvas();
  renderSidebar();
}

// =========================================================================
// Strict Manifest Semantic Slot Matching & Aspect-Ratio Guard
// =========================================================================
function getManifestVecSvg(vid) {
  if (!vid) return "";
  const vecs = (STUDIO_DATA.slotManifest && STUDIO_DATA.slotManifest.vectors) || {};
  const cleanId = vid.startsWith("vec:") ? vid.slice(4) : vid;
  for (const list of Object.values(vecs)) {
    for (const v of (list || [])) {
      if (v && (v.id === vid || v.id === cleanId) && v.svg) return v.svg;
    }
  }
  return "";
}
function getSvgAspectRatio(sxml) {
  const m = String(sxml || "").match(/viewBox=["']([^"']+)["']/);
  if (!m) return 0;
  const p = m[1].trim().split(/[\s,]+/).map(Number);
  return (p.length >= 4 && p[2] > 0 && p[3] > 0) ? (p[2] / p[3]) : 0;
}
function isAspectCompatible(blkAR, candAR) {
  if (!(blkAR > 0 && candAR > 0)) return true;
  if ((blkAR < 0.45 && candAR > 1.25) || (blkAR > 2.2 && candAR < 0.65)) return false;
  const ratio = Math.max(blkAR / candAR, candAR / blkAR);
  return ratio <= 2.6;
}
function tokenizeStrictTerms(text) {
  const stop = new Set(["the","and","for","with","fig","svg","png","jpg","webp","img","icon","layer","group","box","card","step","module","block","plate","text","line","arrow","micro","plot","asset","part","01","02","03","04","05","元件","模块","卡片","图标","微图","底框","连线","步骤","图"]);
  const out = new Set();
  for (const tk of String(text || "").toLowerCase().split(/[^a-z0-9\u4e00-\u9fff]+/)) {
    if (tk.length >= 2 && !stop.has(tk)) out.add(tk);
  }
  return out;
}
function inferStrictSemanticSlot(blk, effKind) {
  if (!blk || blk.isAdded || blk.isAiRegion) return "";
  if (effKind === "text" || effKind === "plate" || effKind === "connector") return "";
  const raw = `${blk.label || ""} ${blk.group || ""} ${blk.id || ""}`;
  if (/^(?:step\s*\d|0[1-9]\s|规则\s*\d)/i.test((blk.label || "").trim())) return "";
  const rules = (STUDIO_DATA.slotManifest && STUDIO_DATA.slotManifest.slotRules) || [];
  for (const r of rules) {
    if (!r || !r.slot || !r.pattern) continue;
    try { if (new RegExp(r.pattern, "i").test(raw)) return r.slot; } catch (e) {}
  }
  return "";
}
function getStrictSlotCandidates(slotOrBlk, blkMaybe, effKindMaybe) {
  let slot = "", blk = null, effKind = "";
  if (typeof slotOrBlk === "string") { slot = slotOrBlk; blk = blkMaybe; effKind = effKindMaybe || (blk && blk.kind) || ""; }
  else { blk = slotOrBlk; effKind = blkMaybe || (blk && blk.kind) || ""; slot = inferStrictSemanticSlot(blk, effKind); }
  const out = [], seen = new Set();
  if (!blk || effKind === "text" || effKind === "plate" || effKind === "connector") return out;
  const manifest = STUDIO_DATA.slotManifest || {};
  const assetMeta = {};
  for (const [k, v] of Object.entries(manifest.assets || {})) assetMeta[k.toLowerCase()] = v;
  const slotVecs = manifest.vectors || {};
  let blkAR = 0;
  try {
    const bb = _bboxMap[blk.id];
    if (bb && bb.width > 2 && bb.height > 2) blkAR = bb.width / bb.height;
  } catch (e) {}

  if (slot) {
    for (const a of (STUDIO_DATA.rasterAssets || [])) {
      const m = assetMeta[(a.name || "").toLowerCase()];
      if (!m) continue;
      const hit = m.slot === slot || (Array.isArray(m.alsoSlots) && m.alsoSlots.includes(slot));
      const lbl = m.zh || a.name;
      const candAR = (a.w > 0 && a.h > 0) ? (a.w / a.h) : 0;
      if (hit && isAspectCompatible(blkAR, candAR) && !seen.has(a.id) && !seen.has(lbl)) {
        seen.add(a.id); seen.add(lbl);
        out.push({ id: a.id, label: lbl, aname: `实图:${lbl}`, preview: `<img src="${a.dataUri}"/>` });
      }
    }
    for (const v of (slotVecs[slot] || [])) {
      if (v && v.id && v.svg && !seen.has(v.id)) {
        if (!isAspectCompatible(blkAR, getSvgAspectRatio(v.svg))) continue;
        seen.add(v.id);
        out.push({ id: v.id, label: v.label || v.id, aname: `矢量:${v.label || v.id}`, preview: v.svg });
      }
    }
    const rule = (manifest.slotRules || []).find(r => r.slot === slot);
    if (rule && rule.iconPattern) {
      try {
        const rx = new RegExp(rule.iconPattern, "i");
        for (const ic of (STUDIO_DATA.externalIcons || [])) {
          if (rx.test(ic.name || "") && !seen.has(ic.id)) {
            seen.add(ic.id);
            out.push({ id: ic.id, label: ic.name, aname: `SVG:${ic.name}`, preview: `<svg viewBox="${ic.viewBox}" color="#2563eb">${ic.innerSvg}</svg>` });
            if (out.length >= 8) break;
          }
        }
      } catch (e) {}
    }
    return out;
  }

  const blkTokens = tokenizeStrictTerms(`${blk.label || ""} ${blk.group || ""}`);
  if (!blkTokens.size) return out;
  for (const a of (STUDIO_DATA.rasterAssets || [])) {
    const key = (a.name || "").toLowerCase();
    if (key.includes("real_ui") || assetMeta[key]) continue;
    let hits = 0;
    for (const tk of tokenizeStrictTerms(a.name)) if (blkTokens.has(tk)) hits++;
    if (hits > 0 && !seen.has(a.id)) {
      seen.add(a.id);
      out.push({ id: a.id, label: a.name, aname: `实图:${a.name}`, preview: `<img src="${a.dataUri}"/>` });
    }
  }
  for (const ic of (STUDIO_DATA.externalIcons || [])) {
    let hits = 0;
    for (const tk of tokenizeStrictTerms(ic.name)) if (blkTokens.has(tk)) hits++;
    if (hits > 0 && !seen.has(ic.id)) {
      seen.add(ic.id);
      out.push({ id: ic.id, label: ic.name, aname: `SVG:${ic.name}`, preview: `<svg viewBox="${ic.viewBox}" color="#2563eb">${ic.innerSvg}</svg>` });
    }
  }
  return out;
}

// =========================================================================
// Browser-Side White-Background Keying (Feather pure white -> transparent!)
// =========================================================================
function keyWhiteDataUri(dataUri, cb) {
  const img = new Image();
  img.onload = () => {
    const w = Math.min(img.naturalWidth || 400, 900);
    const h = Math.round((img.naturalHeight || 400) * (w / Math.max(img.naturalWidth || 1, 1)));
    const cv = document.createElement("canvas");
    cv.width = w; cv.height = h;
    const ctx = cv.getContext("2d");
    ctx.drawImage(img, 0, 0, w, h);
    const idata = ctx.getImageData(0, 0, w, h);
    const d = idata.data;
    const isWhite = (idx) => {
      const r = d[idx], g = d[idx + 1], b = d[idx + 2], a = d[idx + 3];
      if (a < 20) return true;
      const mn = Math.min(r, g, b), mx = Math.max(r, g, b);
      return (mx - mn) < 28 && mn >= 224;
    };
    const vis = new Uint8Array(w * h);
    const stack = [];
    for (let x = 0; x < w; x++) {
      if (isWhite(x * 4)) { vis[x] = 1; stack.push(x); }
      const b0 = (h - 1) * w + x;
      if (isWhite(b0 * 4)) { vis[b0] = 1; stack.push(b0); }
    }
    for (let y = 0; y < h; y++) {
      const l0 = y * w, r0 = y * w + (w - 1);
      if (!vis[l0] && isWhite(l0 * 4)) { vis[l0] = 1; stack.push(l0); }
      if (!vis[r0] && isWhite(r0 * 4)) { vis[r0] = 1; stack.push(r0); }
    }
    while (stack.length) {
      const p = stack.pop();
      d[p * 4 + 3] = 0;
      const x = p % w, y = (p - x) / w;
      const nbs = [x > 0 ? p - 1 : -1, x + 1 < w ? p + 1 : -1, y > 0 ? p - w : -1, y + 1 < h ? p + w : -1];
      for (const np of nbs) {
        if (np >= 0 && !vis[np] && isWhite(np * 4)) { vis[np] = 1; stack.push(np); }
      }
    }
    // Soft feather 1px edge halo
    for (let y = 1; y < h - 1; y++) {
      for (let x = 1; x < w - 1; x++) {
        const p = y * w + x;
        if (vis[p]) continue;
        if (vis[p - 1] || vis[p + 1] || vis[p - w] || vis[p + w]) {
          const i = p * 4;
          const lum = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
          if (lum > 210) d[i + 3] = Math.round(d[i + 3] * Math.max(0.15, (255 - lum) / 55));
        }
      }
    }
    ctx.putImageData(idata, 0, 0);
    cb(cv.toDataURL("image/png"));
  };
  img.src = dataUri;
}

// =========================================================================
// SVG Style Helpers (Clean, Real WYSIWYG — Zero Ugly Fake Overlays!)
// =========================================================================
function ensureArrowMarker(svgRoot, color, isStart) {
  const safe = (color || "#2563eb").replace(/[^a-zA-Z0-9]/g, "");
  const mid = `st_arr_${isStart ? "s_" : ""}${safe}`;
  let defs = svgRoot.querySelector("defs");
  if (!defs) {
    defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    svgRoot.insertBefore(defs, svgRoot.firstChild);
  }
  if (!defs.querySelector(`#${mid}`)) {
    const mk = document.createElementNS("http://www.w3.org/2000/svg", "marker");
    mk.setAttribute("id", mid);
    mk.setAttribute("viewBox", "0 0 12 10");
    mk.setAttribute("refX", isStart ? "1.8" : "9.8");
    mk.setAttribute("refY", "5");
    mk.setAttribute("markerUnits", "userSpaceOnUse");
    mk.setAttribute("markerWidth", "11");
    mk.setAttribute("markerHeight", "9");
    mk.setAttribute("orient", "auto");
    mk.innerHTML = `<path d="${isStart ? "M 10 1 L 1 5 L 10 9 z" : "M 0 1 L 10 5 L 0 9 z"}" fill="${color}"/>`;
    defs.appendChild(mk);
  }
  return `url(#${mid})`;
}

function applyPaletteDom(g, pal) {
  g.querySelectorAll("rect, path, polygon, circle, ellipse, line, polyline").forEach(el => {
    if (el.closest("text") || el.getAttribute("data-hit-pad") === "1") return;
    const f = (el.getAttribute("fill") || "").trim().toLowerCase();
    const s = (el.getAttribute("stroke") || "").trim().toLowerCase();
    if (s && s !== "none" && !["#fff","#ffffff","white","#000","#0f172a","#111827","#17202e","#181e26"].includes(s)) {
      el.setAttribute("stroke", pal.primary);
    }
    if (f && f !== "none" && !f.startsWith("url(") && !["#fff","#ffffff","white","#000","#0f172a","#111827","#17202e","#181e26"].includes(f)) {
      el.setAttribute("fill", hexRgba(pal.primary, 0.18));
    }
  });
}

function applyVectorColor(g, fillHex, strokeHex, kind, fillOp) {
  const shapes = Array.from(g.querySelectorAll("rect, path, polygon, circle, ellipse, line, polyline"))
    .filter(s => !s.closest("text") && s.getAttribute("data-hit-pad") !== "1");
  shapes.forEach((sh, idx) => {
    const f = (sh.getAttribute("fill") || "").trim().toLowerCase();
    const s = (sh.getAttribute("stroke") || "").trim().toLowerCase();
    if (strokeHex && s && s !== "none") {
      sh.setAttribute("stroke", strokeHex);
      sh.style.stroke = "";
    }
    if (fillHex && f && f !== "none" && !["#fff", "#ffffff", "white"].includes(f)) {
      const isEdge = kind === "plate" && idx === shapes.length - 1 && shapes.length >= 2;
      const op = fillOp !== null && fillOp !== undefined ? fillOp : (kind === "plate" ? 0.28 : 0.24);
      sh.setAttribute("fill", isEdge ? fillHex : hexRgba(fillHex, op));
      sh.style.fill = "";
    }
  });
}

function buildPlateReplacement(sid, bb, col, fillOp) {
  const op = fillOp !== null && fillOp !== undefined ? fillOp : 0.22;
  const x = bb.x, y = bb.y, w = bb.width, h = bb.height;
  if (sid === "frameless") return "";
  if (sid === "slab_25d") {
    const dx = Math.min(18, w * 0.05);
    const slabFill = hexRgba(col, Math.min(0.95, op + 0.08));
    return `<polygon points="${x + dx},${y} ${x + w - dx},${y} ${x + w},${y + h - 5} ${x},${y + h - 5}" fill="${slabFill}" stroke="none"/>
      <rect x="${x}" y="${y + h - 5}" width="${w}" height="5" rx="2" fill="${hexRgba(col, 0.72)}"/>`;
  }
  if (sid === "soft_dashed_quad") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="18" fill="${hexRgba(col, op * 0.45)}" stroke="${col}" stroke-width="2" stroke-dasharray="7 4"/>`;
  }
  if (sid === "open_bracket") {
    const k = Math.min(20, w * 0.14, h * 0.22);
    return `<path d="M${x},${y + k}V${y}h${k} M${x + w - k},${y}h${k}v${k} M${x},${y + h - k}v${k}h${k} M${x + w - k},${y + h}h${k}v${-k}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linecap="round"/>`;
  }
  if (sid === "pastel_ribbon") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(18, h / 2)}" fill="${hexRgba(col, op)}"/>`;
  }
  if (sid === "hairline_card") {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#ffffff" stroke="${col}" stroke-width="1.2"/>`;
  }
  return "";
}

function applyModuleStyle(g, sid, col, bb) {
  const shapes = Array.from(g.querySelectorAll("rect, polygon, path, circle, ellipse"))
    .filter(s => !s.closest("text") && s.getAttribute("data-hit-pad") !== "1");
  if (!shapes.length) return;
  if (sid === "frameless") {
    shapes.forEach(sh => { sh.setAttribute("fill", "none"); sh.setAttribute("stroke", "none"); });
    return;
  }
  if (sid === "matte_card") {
    shapes.forEach((sh, i) => {
      sh.setAttribute("fill", i === 0 ? "#ffffff" : hexRgba(col, 0.12));
      sh.setAttribute("stroke", col); sh.setAttribute("stroke-width", "1.3"); sh.removeAttribute("stroke-dasharray");
      if (sh.tagName.toLowerCase() === "rect") { sh.setAttribute("rx", "6"); sh.setAttribute("ry", "6"); }
    });
    return;
  }
  if (sid === "soft_pill") {
    shapes.forEach(sh => {
      sh.setAttribute("fill", hexRgba(col, 0.18)); sh.setAttribute("stroke", col); sh.setAttribute("stroke-width", "1.4");
      if (sh.tagName.toLowerCase() === "rect") { sh.setAttribute("rx", "18"); sh.setAttribute("ry", "18"); }
    });
    return;
  }
  if (sid === "frosted_block") {
    shapes.forEach(sh => {
      sh.setAttribute("fill", hexRgba(col, 0.14)); sh.setAttribute("fill-opacity", "0.85");
      sh.setAttribute("stroke", hexRgba(col, 0.65)); sh.setAttribute("stroke-width", "1.3");
      if (sh.tagName.toLowerCase() === "rect") { sh.setAttribute("rx", "8"); sh.setAttribute("ry", "8"); }
    });
    return;
  }
  if (sid === "top_accent_mod") {
    shapes.forEach((sh, i) => {
      sh.setAttribute("fill", i === 0 ? "#ffffff" : hexRgba(col, 0.14));
      sh.setAttribute("stroke", hexRgba(col, 0.45)); sh.setAttribute("stroke-width", "1.1");
    });
    if (bb) {
      const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      bar.setAttribute("x", bb.x); bar.setAttribute("y", bb.y); bar.setAttribute("width", bb.width); bar.setAttribute("height", "4.5");
      bar.setAttribute("rx", "2"); bar.setAttribute("fill", col); bar.setAttribute("pointer-events", "none");
      const ft = g.querySelector("text");
      if (ft) g.insertBefore(bar, ft); else g.appendChild(bar);
    }
  }
}

function applyRasterTone(g, tone) {
  const fMap = {
    orig: "",
    bright: "brightness(1.07) contrast(1.04)",
    clay: "grayscale(1) brightness(1.08) contrast(0.96)",
    crisp: "contrast(1.12) saturate(1.06)",
  };
  const fv = fMap[tone] || "";
  g.querySelectorAll("image").forEach(im => { im.style.filter = fv; });
}

function composeElementTransform(bb, bc) {
  if (!bb || !bc) return "";
  const dx = bc.dx || 0, dy = bc.dy || 0;
  const sc = bc.scale || 1, fx = bc.flipX ? -1 : 1;
  if (!dx && !dy && Math.abs(sc - 1) < 0.002 && fx === 1) return "";
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const parts = [];
  if (dx || dy) parts.push(`translate(${dx.toFixed(2)},${dy.toFixed(2)})`);
  if (Math.abs(sc - 1) >= 0.002 || fx !== 1) {
    parts.push(`translate(${cx.toFixed(2)},${cy.toFixed(2)}) scale(${(sc * fx).toFixed(4)},${sc.toFixed(4)}) translate(${(-cx).toFixed(2)},${(-cy).toFixed(2)})`);
  }
  return parts.join(" ");
}

// =========================================================================
// Canvas Rendering (Zero Ghost Overlays, Crisp Direct-Manipulation Handles!)
// =========================================================================
let _bboxMap = {};
let _rawBboxMap = {};

function renderCanvas() {
  const svg = document.getElementById("mainSvg");
  const fig = getCurFig();
  if (!fig) {
    svg.setAttribute("viewBox", "0 0 900 540");
    svg.innerHTML = `<rect width="900" height="540" fill="#fff"/><text x="450" y="270" text-anchor="middle" font-size="14" fill="#64748b">未载入图稿</text>`;
    return;
  }

  const cfg = getCfg(fig.id);
  const pal = getPal(cfg.paletteId);
  const bgObj = STYLE_CATALOG.canvas.find(c => c.id === cfg.canvasBgId) || STYLE_CATALOG.canvas[0];
  const vb = fig.viewBox.split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;

  svg.setAttribute("viewBox", fig.viewBox || `0 0 ${vw} ${vh}`);
  svg.setAttribute("width", String(vw));
  svg.setAttribute("height", String(vh));

  let bgDecor = "";
  if (!STATE.compareOrig) {
    if (bgObj.frame === "corners") {
      bgDecor = `<path d="M12,34V12h22 M${vw - 34},12h22v22 M12,${vh - 34}v22h22 M${vw - 34},${vh - 12}h22v-22" fill="none" stroke="${pal.primary}" stroke-width="1.8" opacity="0.65"/>`;
    } else if (bgObj.frame === "journal_rule") {
      bgDecor = `<line x1="16" y1="10" x2="${vw - 16}" y2="10" stroke="${pal.ink}" stroke-width="2"/><line x1="16" y1="${vh - 10}" x2="${vw - 16}" y2="${vh - 10}" stroke="#cbd5e1"/>`;
    } else if (bgObj.frame === "dotgrid") {
      bgDecor = `<rect width="${vw}" height="${vh}" fill="url(#v4_dotgrid)"/>`;
    }
  }

  svg.innerHTML = `
    <defs>
      <pattern id="v4_dotgrid" width="18" height="18" patternUnits="userSpaceOnUse">
        <circle cx="9" cy="9" r="0.9" fill="#cbd5e1" opacity="0.75"/>
      </pattern>
      ${fig.defs || ""}
    </defs>
    <g id="backdropLayer">
      <rect x="0" y="0" width="${vw}" height="${vh}" fill="${STATE.compareOrig ? "#ffffff" : bgObj.bg}"/>
      ${bgDecor}
    </g>
    <g id="contentLayer">
      <g id="passiveUnderLayer" pointer-events="none">${fig.passiveUnder || ""}</g>
      <g id="atomsLayer"></g>
      <g id="passiveOverLayer" pointer-events="none">${fig.passiveOver || ""}</g>
      <g id="addedLayer"></g>
    </g>
    <g id="aiMarkersLayer" pointer-events="none"></g>
    <g id="overlayLayer"></g>
    <g id="draftLayer" pointer-events="none"></g>
  `;

  document.getElementById("backdropLayer").addEventListener("pointerdown", (e) => {
    if (STATE.tool !== "select" || e.button !== 0) return;
    if (STATE.selectedIds.length) { STATE.selectedIds = []; renderCanvas(); renderSidebar(); }
  });

  const ns = "http://www.w3.org/2000/svg";
  const atomsHost = document.getElementById("atomsLayer");
  const addedHost = document.getElementById("addedLayer");
  const aiHost = document.getElementById("aiMarkersLayer");
  const ovHost = document.getElementById("overlayLayer");

  _bboxMap = {};
  _rawBboxMap = {};

  // Layer ordering: plates -> graphics/modules/connectors -> texts, adjusted by user zOffset
  const baseRank = (b) => (b.kind === "plate" ? 0 : (b.kind === "text" ? 200 : 100));
  const ordered = [...fig.blocks].sort((a, b) => {
    const za = STATE.compareOrig ? 0 : ((cfg.blocks[a.id] && cfg.blocks[a.id].zOffset) || 0);
    const zb = STATE.compareOrig ? 0 : ((cfg.blocks[b.id] && cfg.blocks[b.id].zOffset) || 0);
    return (baseRank(a) + za * 10) - (baseRank(b) + zb * 10);
  });

  for (const blk of ordered) {
    const bc = STATE.compareOrig ? null : (cfg.blocks[blk.id] || null);
    const g = document.createElementNS(ns, "g");
    g.setAttribute("class", `svg-atom kind-${blk.kind}`);
    g.setAttribute("data-bid", blk.id);
    g.innerHTML = blk.svg;
    atomsHost.appendChild(g);

    let rawBb = null;
    try { rawBb = g.getBBox(); } catch (e) {}
    if (rawBb) _rawBboxMap[blk.id] = { x: rawBb.x, y: rawBb.y, width: rawBb.width, height: rawBb.height };

    if (!STATE.compareOrig && cfg.paletteId !== "original") applyPaletteDom(g, pal);

    if (bc) {
      if (bc.hidden) {
        g.setAttribute("data-hidden", "1");
        g.setAttribute("opacity", "0");
        g.style.pointerEvents = "none";
      } else {
        const col = bc.colorHex || pal.primary;
        if (bc.opacity !== null && bc.opacity !== undefined) g.setAttribute("opacity", String(bc.opacity));
        const customUri = bc.customAssetUri || "";

        if (blk.kind === "text") {
          const tn = g.querySelector("text") || g;
          if (bc.textEdit !== null) {
            const lines = String(bc.textEdit).split(/\r?\n/);
            if (lines.length === 1) {
              tn.textContent = lines[0];
            } else {
              const tx = tn.getAttribute("x") || (rawBb ? rawBb.x : 0);
              const fs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
              tn.innerHTML = lines.map((ln, idx) => `<tspan x="${tx}" dy="${idx === 0 ? 0 : Math.round(fs * 1.32)}">${escAttr(ln)}</tspan>`).join("");
            }
          }
          if (bc.fontDelta) {
            const bfs = parseFloat(tn.getAttribute("font-size") || "12") || 12;
            tn.setAttribute("font-size", String(Math.max(7, Math.round(bfs + bc.fontDelta))));
          }
          if (bc.boldToggle !== null) tn.setAttribute("font-weight", bc.boldToggle ? "700" : "400");
          if (bc.textAlign) tn.setAttribute("text-anchor", bc.textAlign);
          if (bc.colorHex) tn.setAttribute("fill", bc.colorHex);
          if (bc.whiteHalo) {
            tn.setAttribute("stroke", "#ffffff");
            tn.setAttribute("stroke-width", "4.5");
            tn.setAttribute("stroke-linejoin", "round");
            tn.setAttribute("paint-order", "stroke");
            tn.setAttribute("data-halo", "true");
          }
        } else if ((customUri || bc.assetId) && rawBb && rawBb.width > 4) {
          const ra = STUDIO_DATA.rasterAssets.find(a => a.id === bc.assetId);
          const ic = STUDIO_DATA.externalIcons.find(i => i.id === bc.assetId);
          const vecXml = bc.assetId ? (getManifestVecSvg(bc.assetId) || "") : "";
          const uri = customUri || (ra ? ra.dataUri : "");
          const savedTexts = Array.from(g.querySelectorAll("text")).map(t => t.cloneNode(true));
          if (uri) {
            g.innerHTML = `<image href="${uri}" x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" preserveAspectRatio="xMidYMid meet"/>`;
            if (bc.rasterTone && bc.rasterTone !== "orig") applyRasterTone(g, bc.rasterTone);
            savedTexts.forEach(t => g.appendChild(t));
          } else if (vecXml) {
            const vbM = vecXml.match(/viewBox="([^"]+)"/);
            const inner = vecXml.replace(/^<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
            g.innerHTML = `<svg x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" viewBox="${vbM ? vbM[1] : "0 0 120 100"}" preserveAspectRatio="xMidYMid meet">${inner}</svg>`;
            if (bc.colorHex || bc.strokeHex) applyVectorColor(g, bc.colorHex, bc.strokeHex || bc.colorHex, blk.kind, bc.fillOpacity);
            savedTexts.forEach(t => g.appendChild(t));
          } else if (ic) {
            g.innerHTML = `<svg x="${rawBb.x}" y="${rawBb.y}" width="${rawBb.width}" height="${rawBb.height}" viewBox="${ic.viewBox}" color="${col}">${ic.innerSvg}</svg>`;
            savedTexts.forEach(t => g.appendChild(t));
          }
        } else if (blk.kind === "connector") {
          const lns = Array.from(g.querySelectorAll("line, path, polyline")).filter(el => el.getAttribute("data-hit-pad") !== "1");
          lns.forEach(ln => {
            if (bc.colorHex) { ln.setAttribute("stroke", bc.colorHex); ln.style.stroke = ""; }
            if (bc.strokeWidth > 0) ln.setAttribute("stroke-width", String(bc.strokeWidth));
            if (bc.strokeDash === "none") ln.removeAttribute("stroke-dasharray");
            else if (bc.strokeDash) ln.setAttribute("stroke-dasharray", bc.strokeDash);
            const mkCol = bc.colorHex || ln.getAttribute("stroke") || "#2563eb";
            if (bc.arrowMode === "none") { ln.removeAttribute("marker-start"); ln.removeAttribute("marker-end"); }
            else if (bc.arrowMode === "end") { ln.removeAttribute("marker-start"); ln.setAttribute("marker-end", ensureArrowMarker(svg, mkCol, false)); }
            else if (bc.arrowMode === "start") { ln.setAttribute("marker-start", ensureArrowMarker(svg, mkCol, true)); ln.removeAttribute("marker-end"); }
            else if (bc.arrowMode === "both") { ln.setAttribute("marker-start", ensureArrowMarker(svg, mkCol, true)); ln.setAttribute("marker-end", ensureArrowMarker(svg, mkCol, false)); }
            else if (bc.colorHex) {
              if (ln.getAttribute("marker-end")) ln.setAttribute("marker-end", ensureArrowMarker(svg, mkCol, false));
              if (ln.getAttribute("marker-start")) ln.setAttribute("marker-start", ensureArrowMarker(svg, mkCol, true));
            }
          });
        } else if (blk.kind === "asset3d") {
          if (bc.rasterTone && bc.rasterTone !== "orig") applyRasterTone(g, bc.rasterTone);
          if (!g.querySelector("image") && (bc.colorHex || bc.strokeHex)) {
            applyVectorColor(g, bc.colorHex, bc.strokeHex || bc.colorHex, "asset3d", bc.fillOpacity);
          }
        } else if (blk.kind === "plate") {
          if (bc.styleId && bc.styleId !== "keep" && rawBb) {
            // Hide old plate geometry cleanly (zero ghost double-borders!) while preserving any <text>
            g.querySelectorAll("rect, polygon, path, ellipse").forEach(el => {
              if (!el.closest("text")) el.setAttribute("display", "none");
            });
            const rep = buildPlateReplacement(bc.styleId, rawBb, col, bc.fillOpacity);
            if (rep) {
              const pg = document.createElementNS(ns, "g");
              pg.innerHTML = rep;
              g.insertBefore(pg, g.firstChild);
            }
          } else {
            if (bc.colorHex || bc.strokeHex || bc.fillOpacity !== null) {
              applyVectorColor(g, bc.colorHex || pal.primary, bc.strokeHex || bc.colorHex, "plate", bc.fillOpacity);
            }
            if (bc.rx !== null) g.querySelectorAll("rect").forEach(r => { r.setAttribute("rx", String(bc.rx)); r.setAttribute("ry", String(bc.rx)); });
            if (bc.strokeDash === "none") g.querySelectorAll("rect,path,polygon").forEach(r => r.removeAttribute("stroke-dasharray"));
            else if (bc.strokeDash) g.querySelectorAll("rect,path,polygon").forEach(r => r.setAttribute("stroke-dasharray", bc.strokeDash));
          }
        } else if (blk.kind === "module") {
          if (bc.styleId && bc.styleId !== "keep" && rawBb) applyModuleStyle(g, bc.styleId, col, rawBb);
          if (bc.colorHex || bc.strokeHex) applyVectorColor(g, bc.colorHex, bc.strokeHex || bc.colorHex, "module", bc.fillOpacity);
        }

        // Apply live move / scale / flip transform
        const xf = composeElementTransform(rawBb, bc);
        if (xf) g.setAttribute("transform", xf);
      }
    }

    // Wide invisible click hit-pad for thin connectors
    if (blk.kind === "connector" && !(bc && bc.hidden)) {
      g.querySelectorAll("line, path, polyline").forEach(ln => {
        if (ln.getAttribute("data-hit-pad") === "1") return;
        const hit = ln.cloneNode(false);
        hit.setAttribute("data-hit-pad", "1");
        hit.setAttribute("stroke", "transparent");
        hit.setAttribute("stroke-width", "16");
        hit.setAttribute("fill", "none");
        hit.removeAttribute("marker-start"); hit.removeAttribute("marker-end");
        hit.style.pointerEvents = "stroke";
        g.appendChild(hit);
      });
    }

    // Compute transformed visual bbox for selection box & hit logic
    if (rawBb) {
      const dx = (bc && !bc.hidden) ? (bc.dx || 0) : 0;
      const dy = (bc && !bc.hidden) ? (bc.dy || 0) : 0;
      const sc = (bc && !bc.hidden) ? (bc.scale || 1) : 1;
      const cx = rawBb.x + rawBb.width / 2 + dx, cy = rawBb.y + rawBb.height / 2 + dy;
      const nw = rawBb.width * sc, nh = rawBb.height * sc;
      _bboxMap[blk.id] = { x: cx - nw / 2, y: cy - nh / 2, width: nw, height: nh };
    }
    bindElementPointer(g, blk);
  }

  // Render user-added elements (texts, arrows, boxes!) unless comparing original
  if (!STATE.compareOrig) {
    for (const item of (cfg.addedItems || [])) {
      const g = document.createElementNS(ns, "g");
      g.setAttribute("class", `svg-atom kind-${item.kind}`);
      g.setAttribute("data-bid", item.id);
      if (item.addType === "text") {
        const lines = String(item.text || "双击改字").split(/\r?\n/);
        const halo = item.whiteHalo ? `stroke="#ffffff" stroke-width="4.5" stroke-linejoin="round" paint-order="stroke" data-halo="true"` : "";
        const tspans = lines.length > 1
          ? lines.map((ln, idx) => `<tspan x="${item.x}" dy="${idx === 0 ? 0 : Math.round((item.fontSize || 13) * 1.32)}">${escAttr(ln)}</tspan>`).join("")
          : escAttr(lines[0]);
        g.innerHTML = `<text x="${item.x}" y="${item.y}" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="${item.fontSize || 13}" font-weight="${item.bold ? "700" : "500"}" text-anchor="${item.textAlign || "middle"}" fill="${item.colorHex || "#0f172a"}" ${halo}>${tspans}</text>`;
      } else if (item.addType === "arrow") {
        const col = item.colorHex || "#2563eb";
        const dash = item.strokeDash && item.strokeDash !== "none" ? `stroke-dasharray="${item.strokeDash}"` : "";
        const mEnd = (item.arrowMode === "end" || item.arrowMode === "both") ? `marker-end="${ensureArrowMarker(svg, col, false)}"` : "";
        const mStart = (item.arrowMode === "start" || item.arrowMode === "both") ? `marker-start="${ensureArrowMarker(svg, col, true)}"` : "";
        g.innerHTML = `<line x1="${item.x}" y1="${item.y}" x2="${item.x2}" y2="${item.y2}" stroke="${col}" stroke-width="${item.strokeWidth || 2}" stroke-linecap="round" ${dash} ${mStart} ${mEnd}/>
          <line data-hit-pad="1" x1="${item.x}" y1="${item.y}" x2="${item.x2}" y2="${item.y2}" stroke="transparent" stroke-width="16"/>`;
      } else if (item.addType === "box") {
        const dash = item.strokeDash && item.strokeDash !== "none" ? `stroke-dasharray="${item.strokeDash}"` : "";
        g.innerHTML = `<rect x="${item.x}" y="${item.y}" width="${item.w}" height="${item.h}" rx="${item.rx ?? 6}" fill="${item.fillHex ? hexRgba(item.fillHex, item.fillOpacity ?? 0.14) : "none"}" stroke="${item.strokeHex || "#2563eb"}" stroke-width="${item.strokeWidth || 1.6}" ${dash}/>`;
      }
      addedHost.appendChild(g);
      try {
        const bb = g.getBBox();
        _rawBboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
        _bboxMap[item.id] = { x: bb.x, y: bb.y, width: bb.width, height: bb.height };
      } catch (e) {}
      bindElementPointer(g, item);
    }

    // Subtle AI region / AI task markers (toggleable, NEVER exported into clean PNG/SVG!)
    if (STATE.showAiMarks) {
      for (const reg of (cfg.aiRegions || [])) {
        const rg = document.createElementNS(ns, "g");
        rg.setAttribute("class", "svg-atom");
        rg.setAttribute("data-bid", reg.id);
        rg.style.pointerEvents = "all";
        rg.innerHTML = `<rect x="${reg.rect.x}" y="${reg.rect.y}" width="${reg.rect.w}" height="${reg.rect.h}" rx="4" fill="rgba(124,58,237,0.08)" stroke="#7c3aed" stroke-width="1.5" stroke-dasharray="5 3"/>`;
        aiHost.appendChild(rg);
        _bboxMap[reg.id] = { x: reg.rect.x, y: reg.rect.y, width: reg.rect.w, height: reg.rect.h };
        bindElementPointer(rg, reg);
      }
      for (const blk of fig.blocks) {
        const bc = cfg.blocks[blk.id];
        if (!hasAiTask(bc)) continue;
        const bb = _bboxMap[blk.id];
        if (!bb) continue;
        const mg = document.createElementNS(ns, "rect");
        mg.setAttribute("x", String(bb.x - 2)); mg.setAttribute("y", String(bb.y - 2));
        mg.setAttribute("width", String(bb.width + 4)); mg.setAttribute("height", String(bb.height + 4));
        mg.setAttribute("rx", "4"); mg.setAttribute("fill", "rgba(124,58,237,0.05)");
        mg.setAttribute("stroke", "#7c3aed"); mg.setAttribute("stroke-width", "1.4"); mg.setAttribute("stroke-dasharray", "4 3");
        aiHost.appendChild(mg);
      }
    }
  }

  // First mount: enrich generic labels via proximity text
  if (!fig._labelsEnriched) enrichGenericLabels(fig);

  // Render crisp interactive selection box + REAL 4-corner scale handles (or 2 arrow endpoints!)
  if (!STATE.compareOrig && STATE.selectedIds.length) {
    renderSelectionOverlay(ovHost, fig, cfg);
  }

  document.getElementById("artboard").classList.toggle("grayscale", STATE.grayscale);
  document.getElementById("btnGray").classList.toggle("active", STATE.grayscale);
  document.getElementById("origBanner").classList.toggle("show", STATE.compareOrig);
  document.getElementById("sbDims").textContent = `${vw} × ${vh} · 横版`;
  applyCanvasTransform();
  updateFloatBar();
  updateAiBadges();
}

function renderSelectionOverlay(ovHost, fig, cfg) {
  const ns = "http://www.w3.org/2000/svg";
  const ids = STATE.selectedIds.filter(id => _bboxMap[id]);
  if (!ids.length) return;

  // Single added arrow: show live draggable START & END dots!
  if (ids.length === 1) {
    const it = findItem(fig, ids[0]);
    if (it && it.addType === "arrow") {
      const g = document.createElementNS(ns, "g");
      g.innerHTML = `
        <circle class="arrow-handle" data-end="start" cx="${it.x}" cy="${it.y}" r="5.5" fill="#fff" stroke="#2563eb" stroke-width="2"/>
        <circle class="arrow-handle" data-end="end" cx="${it.x2}" cy="${it.y2}" r="5.5" fill="#fff" stroke="#2563eb" stroke-width="2"/>
      `;
      ovHost.appendChild(g);
      g.querySelectorAll(".arrow-handle").forEach(dot => {
        dot.addEventListener("pointerdown", (e) => startArrowEndpointDrag(e, it, dot.dataset.end));
      });
      return;
    }
  }

  // Compute union selection bbox
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const id of ids) {
    const b = _bboxMap[id];
    x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y);
    x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
  }
  const pad = 3;
  const rx = x0 - pad, ry = y0 - pad, rw = Math.max(x1 - x0 + pad * 2, 12), rh = Math.max(y1 - y0 + pad * 2, 12);
  const g = document.createElementNS(ns, "g");
  g.setAttribute("id", "selBoxG");
  const isAiOnly = ids.length === 1 && findItem(fig, ids[0])?.isAiRegion;
  const sc = isAiOnly ? "#7c3aed" : "#2563eb";
  g.innerHTML = `<rect x="${rx.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" fill="none" stroke="${sc}" stroke-width="1.5" pointer-events="none"/>`;
  // 4 REAL resize handles for single selection!
  if (ids.length === 1) {
    const corners = [
      { c: "nw", x: rx, y: ry }, { c: "ne", x: rx + rw, y: ry },
      { c: "sw", x: rx, y: ry + rh }, { c: "se", x: rx + rw, y: ry + rh },
    ];
    for (const pt of corners) {
      const h = document.createElementNS(ns, "rect");
      h.setAttribute("class", "sel-handle");
      h.setAttribute("data-corner", pt.c);
      h.setAttribute("x", (pt.x - 4.5).toFixed(1));
      h.setAttribute("y", (pt.y - 4.5).toFixed(1));
      h.setAttribute("width", "9"); h.setAttribute("height", "9");
      h.setAttribute("rx", "2"); h.setAttribute("fill", "#ffffff");
      h.setAttribute("stroke", sc); h.setAttribute("stroke-width", "1.6");
      h.addEventListener("pointerdown", (e) => startCornerResize(e, ids[0], pt.c));
      g.appendChild(h);
    }
  }
  ovHost.appendChild(g);
}

function enrichGenericLabels(fig) {
  const texts = Array.from(document.querySelectorAll("#atomsLayer text, #passiveOverLayer text"));
  const tboxes = [];
  for (const t of texts) {
    const txt = (t.textContent || "").trim();
    if (txt.length < 2 || /^[0-9.\-:%]+$/.test(txt)) continue;
    try { const bb = t.getBBox(); if (bb.width > 2) tboxes.push({ txt: txt.slice(0, 14), cx: bb.x + bb.width / 2, cy: bb.y + bb.height / 2 }); } catch (e) {}
  }
  for (const blk of fig.blocks) {
    if (!blk.genericLabel) continue;
    const bb = _rawBboxMap[blk.id];
    if (!bb) continue;
    const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
    let best = null, bestD = 75;
    for (const tb of tboxes) {
      const d = Math.hypot((tb.cx - cx) * 0.7, tb.cy - cy);
      if (d < bestD) { bestD = d; best = tb.txt; }
    }
    if (best) { blk.label = best; blk.genericLabel = false; }
  }
  fig._labelsEnriched = true;
}

// =========================================================================
// Direct Manipulation: Drag Move, 4-Corner Scale, Arrow Endpoint Drag, Double-Click Text, Create Tools
// =========================================================================
function clientToSvg(clientX, clientY) {
  const svg = document.getElementById("mainSvg");
  const r = svg.getBoundingClientRect();
  const vb = (svg.getAttribute("viewBox") || "0 0 900 540").split(/[\s,]+/).map(Number);
  return {
    x: (vb[0] || 0) + (clientX - r.left) * ((vb[2] || 900) / Math.max(r.width, 1)),
    y: (vb[1] || 0) + (clientY - r.top) * ((vb[3] || 540) / Math.max(r.height, 1)),
  };
}

function bindElementPointer(g, item) {
  g.addEventListener("mousemove", (e) => {
    if (STATE.tool !== "select" || _dragMode) return;
    const tag = document.getElementById("hoverTag");
    const kn = { text: "文字", asset3d: "3D 件", plate: "底框", module: "元件", microplot: "微图", connector: "连线", region: "AI 圈选区" }[item.kind] || "元件";
    tag.textContent = `${item.label || item.text || "元件"} · ${kn}`;
    tag.style.left = `${e.clientX + 12}px`; tag.style.top = `${e.clientY - 26}px`;
    tag.style.display = "block";
  });
  g.addEventListener("mouseleave", () => { document.getElementById("hoverTag").style.display = "none"; });

  g.addEventListener("dblclick", (e) => {
    if (item.kind !== "text") return;
    e.stopPropagation();
    openInlineTextEditor(item);
  });

  g.addEventListener("pointerdown", (e) => {
    if (STATE.tool !== "select" || STATE.compareOrig) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (_spacePressed) return;
    e.stopPropagation();
    document.getElementById("hoverTag").style.display = "none";

    if (e.shiftKey) {
      toggleSelectId(item.id, true);
      return;
    }
    if (!STATE.selectedIds.includes(item.id)) {
      STATE.selectedIds = [item.id];
      if (STATE.sideTab !== "ai") STATE.sideTab = "edit";
      renderCanvas();
      renderSidebar();
    }
    startMoveDrag(e);
  });
}

let _dragMode = null; // null | "move" | "resize" | "arrow_end" | "pan" | "create"
let _spacePressed = false;

function startMoveDrag(e) {
  const fig = getCurFig();
  if (!fig || !STATE.selectedIds.length) return;
  const cfg = getCfg(fig.id);
  const startSvg = clientToSvg(e.clientX, e.clientY);
  const ids = [...STATE.selectedIds];
  const snap = ids.map(id => {
    const it = findItem(fig, id);
    if (!it) return null;
    if (it.isAdded) return { id, kind: "added", it, x: it.x, y: it.y, x2: it.x2, y2: it.y2 };
    if (it.isAiRegion) return { id, kind: "reg", it, x: it.rect.x, y: it.rect.y };
    const bc = getBc(fig.id, id);
    return { id, kind: "orig", bc, dx0: bc.dx || 0, dy0: bc.dy || 0, rawBb: _rawBboxMap[id] };
  }).filter(Boolean);

  let moved = false;
  _dragMode = "move";
  document.getElementById("floatBar").classList.remove("show");

  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    const ddx = pt.x - startSvg.x, ddy = pt.y - startSvg.y;
    if (!moved && Math.hypot(ddx, ddy) < 2.2) return;
    if (!moved) { pushHistory(); moved = true; }
    for (const s of snap) {
      const node = document.querySelector(`.svg-atom[data-bid="${s.id}"]`);
      if (s.kind === "orig") {
        s.bc.dx = Math.round((s.dx0 + ddx) * 10) / 10;
        s.bc.dy = Math.round((s.dy0 + ddy) * 10) / 10;
        if (node) node.setAttribute("transform", composeElementTransform(s.rawBb, s.bc));
      } else if (s.kind === "added") {
        s.it.x = Math.round(s.x + ddx); s.it.y = Math.round(s.y + ddy);
        if (s.it.addType === "arrow") { s.it.x2 = Math.round(s.x2 + ddx); s.it.y2 = Math.round(s.y2 + ddy); }
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      } else if (s.kind === "reg") {
        s.it.rect.x = Math.round(s.x + ddx); s.it.rect.y = Math.round(s.y + ddy);
        if (node) node.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
      }
    }
    const selG = document.getElementById("selBoxG");
    if (selG) selG.setAttribute("transform", `translate(${ddx.toFixed(1)},${ddy.toFixed(1)})`);
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    _dragMode = null;
    if (moved) commitChange();
    else updateFloatBar();
  }
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function startCornerResize(e, id, corner) {
  e.stopPropagation();
  const fig = getCurFig();
  if (!fig) return;
  const it = findItem(fig, id);
  const bb = _bboxMap[id];
  if (!it || !bb) return;
  const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
  const startPt = clientToSvg(e.clientX, e.clientY);
  const startDist = Math.max(Math.hypot(startPt.x - cx, startPt.y - cy), 8);
  const isAddedBox = it.addType === "box";
  const isAiReg = it.isAiRegion;
  const origBox = isAddedBox ? { x: it.x, y: it.y, w: it.w, h: it.h }
    : (isAiReg ? { ...it.rect } : null);
  const bc = (!it.isAdded && !it.isAiRegion) ? getBc(fig.id, id) : null;
  const origScale = bc ? (bc.scale || 1) : 1;
  const origFs = it.addType === "text" ? (it.fontSize || 13) : 13;

  let changed = false;
  _dragMode = "resize";
  document.getElementById("floatBar").classList.remove("show");

  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    if (!changed) { pushHistory(); changed = true; }
    if (isAddedBox || isAiReg) {
      const target = isAddedBox ? it : it.rect;
      const ox0 = origBox.x, oy0 = origBox.y, ox1 = origBox.x + origBox.w, oy1 = origBox.y + origBox.h;
      let nx0 = ox0, ny0 = oy0, nx1 = ox1, ny1 = oy1;
      if (corner.includes("w")) nx0 = Math.min(pt.x, ox1 - 12);
      if (corner.includes("e")) nx1 = Math.max(pt.x, ox0 + 12);
      if (corner.includes("n")) ny0 = Math.min(pt.y, oy1 - 12);
      if (corner.includes("s")) ny1 = Math.max(pt.y, oy0 + 12);
      target.x = Math.round(nx0); target.y = Math.round(ny0);
      target.w = Math.round(nx1 - nx0); target.h = Math.round(ny1 - ny0);
      renderCanvas();
    } else if (it.addType === "text") {
      const ratio = Math.max(0.5, Math.min(2.6, Math.hypot(pt.x - cx, pt.y - cy) / startDist));
      it.fontSize = Math.max(8, Math.min(42, Math.round(origFs * ratio)));
      renderCanvas();
    } else if (bc) {
      const ratio = Math.max(0.35, Math.min(2.4, Math.hypot(pt.x - cx, pt.y - cy) / startDist));
      bc.scale = Math.round(origScale * ratio * 100) / 100;
      const node = document.querySelector(`.svg-atom[data-bid="${id}"]`);
      if (node) node.setAttribute("transform", composeElementTransform(_rawBboxMap[id], bc));
      renderCanvas();
    }
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    _dragMode = null;
    if (changed) commitChange();
  }
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function startArrowEndpointDrag(e, item, endWhich) {
  e.stopPropagation();
  let changed = false;
  _dragMode = "arrow_end";
  document.getElementById("floatBar").classList.remove("show");
  function onMove(ev) {
    const pt = clientToSvg(ev.clientX, ev.clientY);
    if (!changed) { pushHistory(); changed = true; }
    if (endWhich === "start") { item.x = Math.round(pt.x); item.y = Math.round(pt.y); }
    else { item.x2 = Math.round(pt.x); item.y2 = Math.round(pt.y); }
    renderCanvas();
  }
  function onUp() {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    _dragMode = null;
    if (changed) commitChange();
  }
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function openInlineTextEditor(item) {
  const fig = getCurFig();
  if (!fig) return;
  const node = document.querySelector(`.svg-atom[data-bid="${item.id}"] text`);
  if (!node) return;
  const r = node.getBoundingClientRect();
  const inp = document.getElementById("inlineEditor");
  const bc = item.isAdded ? null : getBc(fig.id, item.id);
  const curVal = item.isAdded ? item.text : (bc.textEdit !== null ? bc.textEdit : (item.origText || item.label));

  inp.value = curVal;
  inp.style.left = `${Math.max(8, r.left - 14)}px`;
  inp.style.top = `${Math.max(8, r.top - 6)}px`;
  inp.style.width = `${Math.max(110, r.width + 36)}px`;
  inp.style.fontSize = `${Math.max(12, Math.min(22, Math.round(r.height * 0.85)))}px`;
  inp.style.display = "block";
  inp.focus(); inp.select();

  function finish(commit) {
    inp.style.display = "none";
    inp.onkeydown = null; inp.onblur = null;
    if (commit && inp.value !== curVal) {
      pushHistory();
      if (item.isAdded) { item.text = inp.value; item.label = inp.value.slice(0, 14) || "新增文字"; }
      else { bc.textEdit = inp.value; }
      commitChange();
    }
  }
  inp.onkeydown = (ev) => {
    if (ev.key === "Enter") { ev.preventDefault(); finish(true); }
    else if (ev.key === "Escape") { ev.preventDefault(); finish(false); }
  };
  inp.onblur = () => finish(true);
}

// =========================================================================
// Creation Tools (Add Text, Add Arrow, Add Box, AI Region) + Pan & Zoom
// =========================================================================
function initCanvasInteractions() {
  const stage = document.getElementById("canvasStage");

  // Ctrl+Wheel smooth zoom
  stage.addEventListener("wheel", (e) => {
    if (e.ctrlKey || e.metaKey || true) {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.1 : 0.91;
      STATE.zoom = Math.max(0.25, Math.min(3.5, STATE.zoom * factor));
      applyCanvasTransform();
      updateFloatBar();
    }
  }, { passive: false });

  // Pinch-zoom & 2-finger pan on touchscreens + Space-drag pan on desktop
  let activePointers = new Map();
  let pinchStartDist = 0, pinchStartZoom = 1;

  stage.addEventListener("pointerdown", (e) => {
    activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (activePointers.size === 2) {
      const pts = Array.from(activePointers.values());
      pinchStartDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      pinchStartZoom = STATE.zoom;
      return;
    }

    // Middle click or Space+Left click -> Pan canvas
    if (e.button === 1 || (_spacePressed && e.button === 0)) {
      e.preventDefault();
      _dragMode = "pan";
      stage.classList.add("panning");
      const sx = e.clientX, sy = e.clientY, px0 = STATE.panX, py0 = STATE.panY;
      function onMove(ev) {
        STATE.panX = px0 + (ev.clientX - sx);
        STATE.panY = py0 + (ev.clientY - sy);
        applyCanvasTransform(); updateFloatBar();
      }
      function onUp() {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        _dragMode = null; stage.classList.remove("panning");
      }
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      return;
    }

    if (STATE.tool === "select" || e.button !== 0) return;
    const svg = document.getElementById("mainSvg");
    if (!svg.contains(e.target)) return;
    const fig = getCurFig();
    if (!fig) return;
    const cfg = getCfg(fig.id);
    const startPt = clientToSvg(e.clientX, e.clientY);

    // Tool: Add Text (single click!)
    if (STATE.tool === "text") {
      e.preventDefault();
      pushHistory();
      const nid = `add_txt_${Date.now().toString(36)}`;
      const item = {
        id: nid, isAdded: true, addType: "text", kind: "text", label: "新增标注",
        x: Math.round(startPt.x), y: Math.round(startPt.y),
        text: "新标注文字", fontSize: 13, bold: true, textAlign: "middle",
        colorHex: "#0f172a", whiteHalo: true,
      };
      cfg.addedItems.push(item);
      setTool("select");
      STATE.selectedIds = [nid];
      STATE.sideTab = "edit";
      commitChange();
      setTimeout(() => openInlineTextEditor(item), 30);
      return;
    }

    // Drag tools: Arrow, Box, AI Region
    e.preventDefault();
    _dragMode = "create";
    let curPt = startPt;
    const draft = document.getElementById("draftLayer");

    function onMove(ev) {
      curPt = clientToSvg(ev.clientX, ev.clientY);
      if (!draft) return;
      if (STATE.tool === "arrow") {
        draft.innerHTML = `<line x1="${startPt.x.toFixed(1)}" y1="${startPt.y.toFixed(1)}" x2="${curPt.x.toFixed(1)}" y2="${curPt.y.toFixed(1)}" stroke="#2563eb" stroke-width="2.2" stroke-dasharray="4 2"/>`;
      } else {
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const w = Math.abs(curPt.x - startPt.x), h = Math.abs(curPt.y - startPt.y);
        const col = STATE.tool === "ai_region" ? "#7c3aed" : "#2563eb";
        draft.innerHTML = `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="5" fill="${hexRgba(col, 0.1)}" stroke="${col}" stroke-width="1.6" stroke-dasharray="5 3"/>`;
      }
    }
    function onUp() {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      _dragMode = null;
      if (draft) draft.innerHTML = "";
      const dist = Math.hypot(curPt.x - startPt.x, curPt.y - startPt.y);
      if (dist < 10) return;

      pushHistory();
      if (STATE.tool === "arrow") {
        const nid = `add_arr_${Date.now().toString(36)}`;
        cfg.addedItems.push({
          id: nid, isAdded: true, addType: "arrow", kind: "connector", label: `新增箭头 ${cfg.addedItems.length + 1}`,
          x: Math.round(startPt.x), y: Math.round(startPt.y),
          x2: Math.round(curPt.x), y2: Math.round(curPt.y),
          colorHex: "#2563eb", strokeWidth: 2, strokeDash: "none", arrowMode: "end",
        });
        setTool("select"); STATE.selectedIds = [nid]; STATE.sideTab = "edit";
        commitChange(); showToast("已添加箭头（拖动端点蓝点可调方向）");
      } else if (STATE.tool === "box") {
        const nid = `add_box_${Date.now().toString(36)}`;
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        cfg.addedItems.push({
          id: nid, isAdded: true, addType: "box", kind: "plate", label: `新增框 ${cfg.addedItems.length + 1}`,
          x: Math.round(x), y: Math.round(y),
          w: Math.round(Math.abs(curPt.x - startPt.x)), h: Math.round(Math.abs(curPt.y - startPt.y)),
          rx: 6, fillHex: "#2563eb", fillOpacity: 0.08, strokeHex: "#2563eb", strokeWidth: 1.5, strokeDash: "none",
        });
        setTool("select"); STATE.selectedIds = [nid]; STATE.sideTab = "edit";
        commitChange(); showToast("已添加外框");
      } else if (STATE.tool === "ai_region") {
        const nid = `ai_reg_${Date.now().toString(36)}`;
        const x = Math.min(startPt.x, curPt.x), y = Math.min(startPt.y, curPt.y);
        const reg = {
          id: nid, isAiRegion: true, kind: "region", label: `圈选区域 ${(cfg.aiRegions || []).length + 1}`,
          rect: { x: Math.round(x), y: Math.round(y), w: Math.round(Math.abs(curPt.x - startPt.x)), h: Math.round(Math.abs(curPt.y - startPt.y)) },
        };
        cfg.aiRegions.push(reg);
        const bc = getBc(fig.id, nid);
        bc.aiSearch.enabled = true; bc.aiSearch.keywords = reg.label;
        setTool("select"); STATE.selectedIds = [nid]; STATE.sideTab = "ai";
        commitChange(); showToast("已圈选交给 AI，请在左侧写明要求");
      }
    }
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  });

  stage.addEventListener("pointermove", (e) => {
    if (!activePointers.has(e.pointerId)) return;
    activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (activePointers.size === 2 && pinchStartDist > 0) {
      const pts = Array.from(activePointers.values());
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      STATE.zoom = Math.max(0.3, Math.min(3.5, pinchStartZoom * (dist / pinchStartDist)));
      applyCanvasTransform();
    }
  });
  const endPtr = (e) => activePointers.delete(e.pointerId);
  stage.addEventListener("pointerup", endPtr);
  stage.addEventListener("pointercancel", endPtr);
}

function setTool(tool) {
  STATE.tool = tool;
  document.querySelectorAll("[data-tool]").forEach(b => b.classList.toggle("active", b.dataset.tool === tool));
  const st = document.getElementById("canvasStage");
  st.classList.toggle("tool-crosshair", ["arrow", "box", "ai_region"].includes(tool));
  st.classList.toggle("tool-text", tool === "text");
}

function applyCanvasTransform() {
  const pan = document.getElementById("canvasPan");
  if (pan) pan.style.transform = `translate(${STATE.panX.toFixed(1)}px, ${STATE.panY.toFixed(1)}px) scale(${STATE.zoom.toFixed(4)})`;
  document.getElementById("zoomVal").textContent = `${Math.round(STATE.zoom * 100)}%`;
}
function fitViewport() {
  const fig = getCurFig();
  const st = document.getElementById("canvasStage");
  if (!fig || !st) return;
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const pad = window.innerWidth <= 820 ? 20 : 56;
  STATE.zoom = Math.min((st.clientWidth - pad) / vw, (st.clientHeight - pad) / vh, 1.05);
  STATE.panX = 0; STATE.panY = 0;
  applyCanvasTransform();
  updateFloatBar();
}

// =========================================================================
// Floating Contextual Quick-Bar (Right Above Selected Element!)
// =========================================================================
function updateFloatBar() {
  const fb = document.getElementById("floatBar");
  const fig = getCurFig();
  if (!fig || STATE.compareOrig || !STATE.selectedIds.length || window.innerWidth <= 820 || _dragMode) {
    fb.classList.remove("show"); return;
  }
  const stageR = document.getElementById("canvasStage").getBoundingClientRect();
  const id0 = STATE.selectedIds[0];
  const node = document.querySelector(`.svg-atom[data-bid="${id0}"]`);
  if (!node) { fb.classList.remove("show"); return; }
  const nr = node.getBoundingClientRect();
  const it = findItem(fig, id0);
  if (!it) { fb.classList.remove("show"); return; }

  let html = "";
  if (STATE.selectedIds.length > 1) {
    html = `<span style="font-size:11px;font-weight:700;color:var(--accent);padding:0 6px;">已选 ${STATE.selectedIds.length} 项</span>
      <span class="fb-sep"></span>
      <button class="fb-btn danger" data-fb="del" type="button">批量删除</button>`;
  } else if (it.kind === "text") {
    const bc = it.isAdded ? it : getBc(fig.id, it.id);
    const haloOn = Boolean(bc.whiteHalo);
    html = `<button class="fb-btn" data-fb="dbltext" type="button">改字</button>
      <span class="fb-sep"></span>
      <button class="fb-btn" data-fb="fsdn" type="button">A-</button>
      <button class="fb-btn" data-fb="fsup" type="button">A+</button>
      <button class="fb-btn ${bc.boldToggle || bc.bold ? "active" : ""}" data-fb="bold" type="button">B</button>
      <button class="fb-btn ${haloOn ? "active" : ""}" data-fb="halo" type="button" title="给文字加白底挡住下方虚线">挡线白底</button>
      <span class="fb-sep"></span>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  } else if (it.kind === "connector") {
    html = `<button class="fb-btn" data-fb="toggle_dash" type="button">实/虚线</button>
      <button class="fb-btn" data-fb="toggle_arrow" type="button">单/双箭</button>
      <span class="fb-sep"></span>
      <button class="fb-btn ai" data-fb="to_ai" type="button">交给 AI</button>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  } else if (it.isAiRegion) {
    html = `<button class="fb-btn ai" data-fb="to_ai" type="button">编辑 AI 要求</button>
      <button class="fb-btn danger" data-fb="del" type="button">移除圈选</button>`;
  } else {
    const hasRaster = Boolean(node.querySelector("image"));
    const bc = it.isAdded ? null : getBc(fig.id, it.id);
    const pct = bc ? Math.round((bc.scale || 1) * 100) : 100;
    html = `<button class="fb-btn" data-fb="sc_dn" type="button">−</button>
      <span style="font-size:11px;font-weight:600;color:var(--ink-2);padding:0 2px;">${pct}%</span>
      <button class="fb-btn" data-fb="sc_up" type="button">+</button>
      ${hasRaster ? `<span class="fb-sep"></span><button class="fb-btn" data-fb="keywhite" type="button">去白底</button>` : ""}
      <span class="fb-sep"></span>
      <button class="fb-btn ai" data-fb="to_ai" type="button">交给 AI</button>
      <button class="fb-btn danger" data-fb="del" type="button">删</button>`;
  }

  fb.innerHTML = html;
  fb.classList.add("show");
  const fw = fb.offsetWidth || 200, fh = fb.offsetHeight || 34;
  let left = (nr.left - stageR.left) + nr.width / 2 - fw / 2;
  let top = (nr.top - stageR.top) - fh - 10;
  if (top < 8) top = (nr.bottom - stageR.top) + 10;
  left = Math.max(8, Math.min(stageR.width - fw - 8, left));
  top = Math.max(8, Math.min(stageR.height - fh - 8, top));
  fb.style.left = `${left.toFixed(0)}px`;
  fb.style.top = `${top.toFixed(0)}px`;

  fb.querySelectorAll("[data-fb]").forEach(btn => {
    btn.onclick = () => handleQuickAction(btn.dataset.fb, it);
  });
}

function handleQuickAction(act, it) {
  const fig = getCurFig();
  if (!fig) return;
  const cfg = getCfg(fig.id);
  if (act === "dbltext") { openInlineTextEditor(it); return; }
  if (act === "to_ai") { STATE.sideTab = "ai"; renderSidebar(); return; }
  if (act === "del") { deleteSelected(); return; }
  if (act === "keywhite") { triggerKeyWhiteOnSelected(it); return; }

  pushHistory();
  if (it.isAdded) {
    if (act === "fsdn") it.fontSize = Math.max(8, (it.fontSize || 13) - 1);
    else if (act === "fsup") it.fontSize = Math.min(40, (it.fontSize || 13) + 1);
    else if (act === "bold") it.bold = !it.bold;
    else if (act === "halo") it.whiteHalo = !it.whiteHalo;
    else if (act === "toggle_dash") it.strokeDash = it.strokeDash === "7,4" ? "none" : "7,4";
    else if (act === "toggle_arrow") it.arrowMode = it.arrowMode === "both" ? "end" : "both";
  } else {
    const bc = getBc(fig.id, it.id);
    if (act === "fsdn") bc.fontDelta = (bc.fontDelta || 0) - 1;
    else if (act === "fsup") bc.fontDelta = (bc.fontDelta || 0) + 1;
    else if (act === "bold") bc.boldToggle = !bc.boldToggle;
    else if (act === "halo") bc.whiteHalo = !bc.whiteHalo;
    else if (act === "sc_dn") bc.scale = Math.max(0.4, Math.round(((bc.scale || 1) - 0.1) * 100) / 100);
    else if (act === "sc_up") bc.scale = Math.min(2.2, Math.round(((bc.scale || 1) + 0.1) * 100) / 100);
    else if (act === "toggle_dash") bc.strokeDash = bc.strokeDash === "7,4" ? "none" : "7,4";
    else if (act === "toggle_arrow") bc.arrowMode = bc.arrowMode === "both" ? "end" : "both";
  }
  commitChange();
}

function deleteSelected() {
  const fig = getCurFig();
  if (!fig || !STATE.selectedIds.length) return;
  const cfg = getCfg(fig.id);
  pushHistory();
  for (const id of STATE.selectedIds) {
    const it = findItem(fig, id);
    if (!it) continue;
    if (it.isAdded) cfg.addedItems = cfg.addedItems.filter(x => x.id !== id);
    else if (it.isAiRegion) { cfg.aiRegions = cfg.aiRegions.filter(x => x.id !== id); delete cfg.blocks[id]; }
    else getBc(fig.id, id).hidden = true;
  }
  STATE.selectedIds = [];
  commitChange();
  showToast("已删除（Ctrl+Z 可撤销）");
}

function triggerKeyWhiteOnSelected(it) {
  const fig = getCurFig();
  if (!fig || !it) return;
  const node = document.querySelector(`.svg-atom[data-bid="${it.id}"] image`);
  const srcUri = node ? (node.getAttribute("href") || node.getAttribute("xlink:href") || "") : "";
  if (!srcUri) { showToast("该元素不含位图"); return; }
  keyWhiteDataUri(srcUri, (pngUri) => {
    pushHistory();
    const bc = getBc(fig.id, it.id);
    bc.customAssetUri = pngUri;
    bc.assetName = bc.assetName || `${it.label}(透明抠底)`;
    commitChange();
    showToast("已一键去除白色背景");
  });
}

// =========================================================================
// Sidebar Rendering: 3 Clean Functional Tabs (编辑 / 图层 / 交给 AI)
// =========================================================================
function renderSidebar() {
  document.querySelectorAll("[data-stab]").forEach(t => t.classList.toggle("active", t.dataset.stab === STATE.sideTab));
  const body = document.getElementById("sideBody");
  const fig = getCurFig();
  if (!fig) { body.innerHTML = ""; return; }
  const cfg = getCfg(fig.id);

  if (STATE.sideTab === "edit") renderEditTab(body, fig, cfg);
  else if (STATE.sideTab === "layers") renderLayersTab(body, fig, cfg);
  else renderAiTab(body, fig, cfg);
}

function renderEditTab(body, fig, cfg) {
  // Case A: Nothing selected -> Clean Global Paper & Palette
  if (!STATE.selectedIds.length) {
    body.innerHTML = `
      <div class="sec">
        <div class="sec-hd"><span>整图纸底与边框</span><span class="sec-sub">点击即生效</span></div>
        <div class="style-grid">
          ${STYLE_CATALOG.canvas.map(st => `
            <div class="st-card ${cfg.canvasBgId === st.id ? "active" : ""}" data-cbg="${st.id}">
              <div class="st-thumb">${st.thumb}</div>
              <div class="st-name">${st.name}</div>
            </div>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>整图配色方案</span><span class="sec-sub">矢量与框同步</span></div>
        <div class="style-grid">
          ${GLOBAL_PALETTES.map(p => `
            <div class="st-card ${cfg.paletteId === p.id ? "active" : ""}" data-pal="${p.id}">
              <div class="st-thumb"><svg viewBox="0 0 80 34"><rect x="4" y="5" width="21" height="24" rx="3" fill="${p.dots[0]}"/><rect x="30" y="5" width="21" height="24" rx="3" fill="${p.dots[1]}"/><rect x="56" y="5" width="20" height="24" rx="3" fill="${p.dots[2]}"/></svg></div>
              <div class="st-name">${p.name}</div>
            </div>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>快捷上手</span></div>
        <div style="font-size:11.5px;color:var(--ink-3);line-height:1.65;">
          • 点中画布任意元素即可拖动位置、拉 4 角缩放<br/>
          • 双击文字直接在图上改字<br/>
          • 按住 <b>Shift</b> 可多选批量改色与对齐<br/>
          • 改完点右上角 <b>导出</b> 直接存 600 DPI 高清图
        </div>
      </div>`;
    body.querySelectorAll("[data-cbg]").forEach(el => {
      el.onclick = () => { pushHistory(); cfg.canvasBgId = el.dataset.cbg; commitChange(); };
    });
    body.querySelectorAll("[data-pal]").forEach(el => {
      el.onclick = () => { pushHistory(); cfg.paletteId = el.dataset.pal; commitChange(); };
    });
    return;
  }

  // Case B: Multi-selection -> Batch Color & Alignment
  if (STATE.selectedIds.length > 1) {
    body.innerHTML = `
      <div class="sel-header">
        <span class="sel-pill">多选</span>
        <span class="sel-name">已选中 ${STATE.selectedIds.length} 个元素</span>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>批量对齐</span></div>
        <div class="seg">
          <button type="button" data-align="left">左对齐</button>
          <button type="button" data-align="hcenter">水平居中</button>
          <button type="button" data-align="top">顶对齐</button>
          <button type="button" data-align="vcenter">垂直居中</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>批量统一颜色</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-bhex="${sw.hex}" title="${sw.name}"></button>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm" id="btnBatchReset" style="flex:1;">全部还原</button>
          <button type="button" class="btn-sm danger" id="btnBatchDel" style="flex:1;">批量删除</button>
        </div>
      </div>`;
    body.querySelectorAll("[data-align]").forEach(b => {
      b.onclick = () => alignSelected(b.dataset.align);
    });
    body.querySelectorAll("[data-bhex]").forEach(b => {
      b.onclick = () => {
        pushHistory();
        for (const id of STATE.selectedIds) {
          const it = findItem(fig, id);
          if (!it) continue;
          if (it.isAdded) { it.colorHex = b.dataset.bhex || it.colorHex; it.strokeHex = b.dataset.bhex || it.strokeHex; }
          else if (!it.isAiRegion) getBc(fig.id, id).colorHex = b.dataset.bhex;
        }
        commitChange();
      };
    });
    document.getElementById("btnBatchReset").onclick = () => {
      pushHistory();
      for (const id of STATE.selectedIds) delete cfg.blocks[id];
      commitChange();
    };
    document.getElementById("btnBatchDel").onclick = deleteSelected;
    return;
  }

  // Case C: Single Item Selected
  const it = findItem(fig, STATE.selectedIds[0]);
  if (!it) { STATE.selectedIds = []; renderEditTab(body, fig, cfg); return; }

  // If user selected an AI Region -> route cleanly to AI Tab!
  if (it.isAiRegion) { STATE.sideTab = "ai"; renderSidebar(); return; }

  const bc = it.isAdded ? null : getBc(fig.id, it.id);
  const pillCls = it.kind === "text" ? "p-text" : (it.kind === "connector" ? "p-arrow" : "");
  const kindZh = { text: "文字", asset3d: "3D 件", plate: "底框", module: "元件", microplot: "微图", connector: "连线" }[it.kind] || "元件";
  const hdr = `<div class="sel-header">
    <span class="sel-pill ${pillCls}">${kindZh}</span>
    <span class="sel-name" title="${escAttr(it.label || it.text)}">${escAttr(it.label || it.text)}</span>
    ${!it.isAdded ? `<button class="btn-sm" id="btnResetOne" type="button" style="height:23px;font-size:11px;padding:0 7px;">还原</button>` : ""}
  </div>`;

  // ---- C1: TEXT ----
  if (it.kind === "text") {
    const txtVal = it.isAdded ? it.text : (bc.textEdit !== null ? bc.textEdit : (it.origText || it.label));
    const colHex = it.isAdded ? (it.colorHex || "#0f172a") : (bc.colorHex || "");
    const boldOn = it.isAdded ? Boolean(it.bold) : Boolean(bc.boldToggle);
    const haloOn = it.isAdded ? Boolean(it.whiteHalo) : Boolean(bc.whiteHalo);
    const alignVal = it.isAdded ? (it.textAlign || "middle") : (bc.textAlign || "");
    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>文字内容</span><span class="sec-sub">画布双击也能改</span></div>
        <textarea class="in-area" id="edText" style="min-height:54px;">${escAttr(txtVal)}</textarea>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>字号与排版</span></div>
        <div class="row">
          <button type="button" class="btn-sm" id="edFsDn" style="flex:1;">A−</button>
          <button type="button" class="btn-sm" id="edFsUp" style="flex:1;">A+</button>
          <button type="button" class="btn-sm ${boldOn ? "active" : ""}" id="edBold" style="flex:1;">加粗</button>
          <button type="button" class="btn-sm ${haloOn ? "active" : ""}" id="edHalo" style="flex:1.3;" title="白底挡住下方连线">挡线白底</button>
        </div>
        <div class="seg">
          <button type="button" data-ta="start" class="${alignVal === "start" ? "active" : ""}">左对齐</button>
          <button type="button" data-ta="middle" class="${alignVal === "middle" ? "active" : ""}">居中</button>
          <button type="button" data-ta="end" class="${alignVal === "end" ? "active" : ""}">右对齐</button>
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>文字颜色</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${colHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" title="${sw.name}"></button>`).join("")}
          <input type="color" id="edPickHex" value="${colHex || "#0f172a"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm" id="edDup" style="flex:1;">复制文字</button>
          <button type="button" class="btn-sm danger" id="edDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindCommonHeader(fig, cfg, it);
    document.getElementById("edText").oninput = (e) => {
      if (!document.getElementById("edText")._histPushed) { pushHistory(); document.getElementById("edText")._histPushed = true; }
      if (it.isAdded) { it.text = e.target.value; it.label = e.target.value.slice(0, 14) || "新增文字"; }
      else bc.textEdit = e.target.value;
      commitChange(true); renderCanvas();
    };
    document.getElementById("edFsDn").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.max(8, (it.fontSize || 13) - 1); else bc.fontDelta = (bc.fontDelta || 0) - 1; commitChange(); };
    document.getElementById("edFsUp").onclick = () => { pushHistory(); if (it.isAdded) it.fontSize = Math.min(42, (it.fontSize || 13) + 1); else bc.fontDelta = (bc.fontDelta || 0) + 1; commitChange(); };
    document.getElementById("edBold").onclick = () => { pushHistory(); if (it.isAdded) it.bold = !it.bold; else bc.boldToggle = !bc.boldToggle; commitChange(); };
    document.getElementById("edHalo").onclick = () => { pushHistory(); if (it.isAdded) it.whiteHalo = !it.whiteHalo; else bc.whiteHalo = !bc.whiteHalo; commitChange(); };
    body.querySelectorAll("[data-ta]").forEach(b => {
      b.onclick = () => { pushHistory(); if (it.isAdded) it.textAlign = b.dataset.ta; else bc.textAlign = b.dataset.ta; commitChange(); };
    });
    bindColorSwatches(body, (hex) => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#0f172a"; else bc.colorHex = hex; commitChange(); });
    document.getElementById("edDup").onclick = () => {
      pushHistory();
      const bb = _bboxMap[it.id] || { x: 200, y: 200 };
      const nid = `add_txt_${Date.now().toString(36)}`;
      cfg.addedItems.push({ id: nid, isAdded: true, addType: "text", kind: "text", label: txtVal.slice(0, 14), x: Math.round(bb.x + 20), y: Math.round(bb.y + 24), text: txtVal, fontSize: 13, bold: boldOn, textAlign: alignVal || "middle", colorHex: colHex || "#0f172a", whiteHalo: haloOn });
      STATE.selectedIds = [nid]; commitChange();
    };
    document.getElementById("edDel").onclick = deleteSelected;
    return;
  }

  // ---- C2: CONNECTOR / ARROW ----
  if (it.kind === "connector") {
    const dashVal = it.isAdded ? (it.strokeDash || "none") : (bc.strokeDash || "");
    const arrowVal = it.isAdded ? (it.arrowMode || "end") : (bc.arrowMode || "keep");
    const widthVal = it.isAdded ? (it.strokeWidth || 2) : (bc.strokeWidth || 1.8);
    const colHex = it.isAdded ? (it.colorHex || "#2563eb") : (bc.colorHex || "");
    body.innerHTML = hdr + `
      <div class="sec">
        <div class="sec-hd"><span>线型</span></div>
        <div class="seg">
          ${STYLE_CATALOG.connector.map(c => `<button type="button" data-dash="${c.dash}" class="${dashVal === c.dash ? "active" : ""}">${c.name}</button>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>箭头方向</span></div>
        <div class="seg">
          <button type="button" data-arr="none" class="${arrowVal === "none" ? "active" : ""}">无箭</button>
          <button type="button" data-arr="end" class="${arrowVal === "end" ? "active" : ""}">单向 →</button>
          <button type="button" data-arr="start" class="${arrowVal === "start" ? "active" : ""}">反向 ←</button>
          <button type="button" data-arr="both" class="${arrowVal === "both" ? "active" : ""}">双向 ↔</button>
        </div>
      </div>
      <div class="sec">
        <div class="slider-row">
          <label>粗细</label>
          <input type="range" id="edLw" min="0.8" max="4.5" step="0.2" value="${widthVal}"/>
          <span class="val">${Number(widthVal).toFixed(1)}px</span>
        </div>
        <div class="sec-hd"><span>线箭颜色</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${colHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" title="${sw.name}"></button>`).join("")}
          <input type="color" id="edPickHex" value="${colHex || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>
      ${it.isAdded ? `<div style="font-size:11px;color:var(--ink-3);">提示：直接拖动图上箭头的起止蓝点可随时改变指向。</div>` : ""}
      <div class="sec">
        <div class="row">
          <button type="button" class="btn-sm ai" id="edToAi" style="flex:1;">交给 AI 重绘</button>
          <button type="button" class="btn-sm danger" id="edDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindCommonHeader(fig, cfg, it);
    body.querySelectorAll("[data-dash]").forEach(b => { b.onclick = () => { pushHistory(); if (it.isAdded) it.strokeDash = b.dataset.dash; else bc.strokeDash = b.dataset.dash; commitChange(); }; });
    body.querySelectorAll("[data-arr]").forEach(b => { b.onclick = () => { pushHistory(); if (it.isAdded) it.arrowMode = b.dataset.arr; else bc.arrowMode = b.dataset.arr; commitChange(); }; });
    document.getElementById("edLw").oninput = (e) => {
      if (!e.target._hp) { pushHistory(); e.target._hp = true; }
      const v = parseFloat(e.target.value);
      if (it.isAdded) it.strokeWidth = v; else bc.strokeWidth = v;
      e.target.nextElementSibling.textContent = `${v.toFixed(1)}px`;
      commitChange(true); renderCanvas();
    };
    bindColorSwatches(body, (hex) => { pushHistory(); if (it.isAdded) it.colorHex = hex || "#2563eb"; else bc.colorHex = hex; commitChange(); });
    document.getElementById("edToAi").onclick = () => { STATE.sideTab = "ai"; renderSidebar(); };
    document.getElementById("edDel").onclick = deleteSelected;
    return;
  }

  // ---- C3: PLATE / BOX ----
  if (it.kind === "plate") {
    const colHex = it.isAdded ? (it.strokeHex || "#2563eb") : (bc.colorHex || "");
    const fOp = it.isAdded ? Math.round((it.fillOpacity ?? 0.1) * 100) : Math.round((bc.fillOpacity ?? 0.25) * 100);
    const rxVal = it.isAdded ? (it.rx ?? 6) : (bc.rx ?? 6);
    const stId = it.isAdded ? "keep" : (bc.styleId || "keep");
    body.innerHTML = hdr + `
      ${!it.isAdded ? `<div class="sec">
        <div class="sec-hd"><span>底框样式</span></div>
        <div class="style-grid">
          ${STYLE_CATALOG.plate.map(st => `<div class="st-card ${stId === st.id ? "active" : ""}" data-sid="${st.id}"><div class="st-thumb">${st.thumb}</div><div class="st-name">${st.name}</div></div>`).join("")}
        </div>
      </div>` : ""}
      <div class="sec">
        <div class="sec-hd"><span>颜色与材质</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${colHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" title="${sw.name}"></button>`).join("")}
          <input type="color" id="edPickHex" value="${colHex || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
        <div class="slider-row">
          <label>透明度</label>
          <input type="range" id="edOp" min="0" max="100" step="5" value="${fOp}"/>
          <span class="val">${fOp}%</span>
        </div>
        <div class="slider-row">
          <label>圆角</label>
          <input type="range" id="edRx" min="0" max="24" step="2" value="${rxVal}"/>
          <span class="val">${rxVal}px</span>
        </div>
      </div>
      <div class="sec">
        <div class="row">
          ${!it.isAdded ? `<button type="button" class="btn-sm" id="edZDown" style="flex:1;">下移一层</button><button type="button" class="btn-sm" id="edZUp" style="flex:1;">上移一层</button>` : ""}
          <button type="button" class="btn-sm danger" id="edDel" style="flex:1;">删除</button>
        </div>
      </div>`;
    bindCommonHeader(fig, cfg, it);
    body.querySelectorAll("[data-sid]").forEach(c => { c.onclick = () => { pushHistory(); bc.styleId = c.dataset.sid; commitChange(); }; });
    bindColorSwatches(body, (hex) => {
      pushHistory();
      if (it.isAdded) { it.strokeHex = hex || "#2563eb"; it.fillHex = hex || "#2563eb"; }
      else bc.colorHex = hex;
      commitChange();
    });
    document.getElementById("edOp").oninput = (e) => {
      if (!e.target._hp) { pushHistory(); e.target._hp = true; }
      const v = parseInt(e.target.value, 10) / 100;
      if (it.isAdded) it.fillOpacity = v; else bc.fillOpacity = v;
      e.target.nextElementSibling.textContent = `${e.target.value}%`;
      commitChange(true); renderCanvas();
    };
    document.getElementById("edRx").oninput = (e) => {
      if (!e.target._hp) { pushHistory(); e.target._hp = true; }
      const v = parseInt(e.target.value, 10);
      if (it.isAdded) it.rx = v; else bc.rx = v;
      e.target.nextElementSibling.textContent = `${v}px`;
      commitChange(true); renderCanvas();
    };
    const zd = document.getElementById("edZDown"), zu = document.getElementById("edZUp");
    if (zd) zd.onclick = () => { pushHistory(); bc.zOffset = (bc.zOffset || 0) - 1; commitChange(); };
    if (zu) zu.onclick = () => { pushHistory(); bc.zOffset = (bc.zOffset || 0) + 1; commitChange(); };
    document.getElementById("edDel").onclick = deleteSelected;
    return;
  }

  // ---- C4: GRAPHIC / 3D / MICROPLOT / MODULE ----
  const semSlot = inferStrictSemanticSlot(it, it.kind);
  const cands = getStrictSlotCandidates(semSlot, it, it.kind);
  const domNode = document.querySelector(`.svg-atom[data-bid="${it.id}"]`);
  const hasRaster = Boolean(domNode && domNode.querySelector("image"));
  const scPct = Math.round((bc.scale || 1) * 100);
  const opPct = Math.round((bc.opacity ?? 1) * 100);

  let swapSec = `
    <div class="sec">
      <div class="sec-hd">
        <span>换同义图${cands.length ? `（${cands.length} 项）` : ""}</span>
        <div class="row">
          <button class="btn-sm" id="btnUploadLocal" type="button" style="height:23px;font-size:11px;padding:0 7px;">+ 传本地图</button>
          ${(bc.assetId || bc.customAssetUri) ? `<button class="btn-sm" id="btnClrSwap" type="button" style="height:23px;font-size:11px;padding:0 7px;">还原原图</button>` : ""}
        </div>
      </div>
      ${cands.length ? `
        <div class="swap-grid">
          ${cands.map(c => `<div class="swap-card a-cell ${bc.assetId === c.id && !bc.customAssetUri ? "active" : ""}" data-aid="${escAttr(c.id)}" data-aname="${escAttr(c.aname)}"><div class="swap-thumb">${c.preview}</div><div class="swap-lbl">${escAttr(c.label)}</div></div>`).join("")}
        </div>` : `
        <div style="padding:8px 10px;border:1px dashed var(--line-strong);border-radius:6px;background:#fff;font-size:11.5px;color:var(--ink-3);line-height:1.5;">
          当前位置暂无预置替换图，可直接点右上 <b>+ 传本地图</b>，或点下方 <b>交给 AI 找图/重画</b>。
        </div>`}
    </div>`;

  let lookSec = "";
  if (hasRaster && it.kind !== "microplot") {
    lookSec = `
      <div class="sec">
        <div class="sec-hd"><span>图像调节</span></div>
        <div class="seg">
          <button type="button" data-tone="orig" class="${bc.rasterTone === "orig" ? "active" : ""}">原图</button>
          <button type="button" data-tone="bright" class="${bc.rasterTone === "bright" ? "active" : ""}">清透</button>
          <button type="button" data-tone="clay" class="${bc.rasterTone === "clay" ? "active" : ""}">白模灰</button>
          <button type="button" data-tone="crisp" class="${bc.rasterTone === "crisp" ? "active" : ""}">锐利</button>
        </div>
        <button type="button" class="btn-sm btn-full" id="btnKeyWhite">一键去除白底（融入底板）</button>
      </div>`;
  } else if (!hasRaster && it.kind === "module") {
    lookSec = `
      <div class="sec">
        <div class="sec-hd"><span>卡片样式</span></div>
        <div class="style-grid">
          ${STYLE_CATALOG.module.map(st => `<div class="st-card ${(bc.styleId || "keep") === st.id ? "active" : ""}" data-sid="${st.id}"><div class="st-thumb">${st.thumb}</div><div class="st-name">${st.name}</div></div>`).join("")}
        </div>
      </div>
      <div class="sec">
        <div class="sec-hd"><span>颜色</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${bc.colorHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" title="${sw.name}"></button>`).join("")}
          <input type="color" id="edPickHex" value="${bc.colorHex || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>`;
  } else if (!hasRaster && it.kind !== "microplot") {
    lookSec = `
      <div class="sec">
        <div class="sec-hd"><span>矢量颜色</span></div>
        <div class="sw-row">
          ${SWATCHES.map(sw => `<button type="button" class="sw-btn ${sw.hex ? "" : "reset"} ${bc.colorHex === sw.hex ? "active" : ""}" style="${sw.hex ? `background:${sw.hex}` : ""}" data-hex="${sw.hex}" title="${sw.name}"></button>`).join("")}
          <input type="color" id="edPickHex" value="${bc.colorHex || "#2563eb"}" style="width:22px;height:22px;border:1px solid var(--line-strong);border-radius:4px;padding:0;cursor:pointer;"/>
        </div>
      </div>`;
  }

  const canSplit = canSplitBlockSvg(it.svg);
  body.innerHTML = hdr + swapSec + `
    <div class="sec">
      <div class="sec-hd"><span>大小与位置</span><span class="sec-sub">画布直接可拖可拉</span></div>
      <div class="slider-row">
        <label>缩放</label>
        <input type="range" id="edScale" min="40" max="200" step="5" value="${scPct}"/>
        <span class="val">${scPct}%</span>
      </div>
      <div class="slider-row">
        <label>透明度</label>
        <input type="range" id="edOp" min="20" max="100" step="5" value="${opPct}"/>
        <span class="val">${opPct}%</span>
      </div>
      <div class="row">
        <button type="button" class="btn-sm ${bc.flipX ? "active" : ""}" id="edFlip" style="flex:1;">水平翻转</button>
        <button type="button" class="btn-sm" id="edZDown" style="flex:1;">下移层</button>
        <button type="button" class="btn-sm" id="edZUp" style="flex:1;">上移层</button>
      </div>
    </div>` + lookSec + `
    <div class="sec">
      <div class="row">
        ${canSplit ? `<button type="button" class="btn-sm" id="edSplit" style="flex:1;">拆分内部</button>` : ""}
        <button type="button" class="btn-sm ai" id="edToAi" style="flex:1.4;">搞不定？交给 AI →</button>
        <button type="button" class="btn-sm danger" id="edDel" style="flex:0.8;">删除</button>
      </div>
    </div>`;

  bindCommonHeader(fig, cfg, it);
  body.querySelectorAll(".swap-card").forEach(card => {
    card.onclick = () => {
      pushHistory();
      if (bc.assetId === card.dataset.aid && !bc.customAssetUri) { bc.assetId = ""; bc.assetName = ""; }
      else { bc.assetId = card.dataset.aid; bc.assetName = card.dataset.aname; bc.customAssetUri = ""; }
      commitChange();
    };
  });
  document.getElementById("btnUploadLocal").onclick = () => {
    const inp = document.getElementById("assetUploadInput");
    inp.value = "";
    inp.onchange = (ev) => {
      const f = ev.target.files && ev.target.files[0];
      if (!f) return;
      const rd = new FileReader();
      rd.onload = () => {
        pushHistory();
        bc.customAssetUri = String(rd.result || "");
        bc.assetId = "local_" + f.name;
        bc.assetName = "本地图:" + f.name;
        commitChange();
        showToast("已替换，可点「一键去除白底」透明融入");
      };
      rd.readAsDataURL(f);
    };
    inp.click();
  };
  const clrBtn = document.getElementById("btnClrSwap");
  if (clrBtn) clrBtn.onclick = () => { pushHistory(); bc.assetId = ""; bc.assetName = ""; bc.customAssetUri = ""; commitChange(); };
  document.getElementById("edScale").oninput = (e) => {
    if (!e.target._hp) { pushHistory(); e.target._hp = true; }
    bc.scale = parseInt(e.target.value, 10) / 100;
    e.target.nextElementSibling.textContent = `${e.target.value}%`;
    commitChange(true); renderCanvas();
  };
  document.getElementById("edOp").oninput = (e) => {
    if (!e.target._hp) { pushHistory(); e.target._hp = true; }
    bc.opacity = parseInt(e.target.value, 10) / 100;
    e.target.nextElementSibling.textContent = `${e.target.value}%`;
    commitChange(true); renderCanvas();
  };
  document.getElementById("edFlip").onclick = () => { pushHistory(); bc.flipX = !bc.flipX; commitChange(); };
  document.getElementById("edZDown").onclick = () => { pushHistory(); bc.zOffset = (bc.zOffset || 0) - 1; commitChange(); };
  document.getElementById("edZUp").onclick = () => { pushHistory(); bc.zOffset = (bc.zOffset || 0) + 1; commitChange(); };
  body.querySelectorAll("[data-tone]").forEach(b => { b.onclick = () => { pushHistory(); bc.rasterTone = b.dataset.tone; commitChange(); }; });
  const kwBtn = document.getElementById("btnKeyWhite");
  if (kwBtn) kwBtn.onclick = () => triggerKeyWhiteOnSelected(it);
  body.querySelectorAll("[data-sid]").forEach(c => { c.onclick = () => { pushHistory(); bc.styleId = c.dataset.sid; commitChange(); }; });
  bindColorSwatches(body, (hex) => { pushHistory(); bc.colorHex = hex; commitChange(); });
  const spBtn = document.getElementById("edSplit");
  if (spBtn) spBtn.onclick = () => splitBlockInPlace(fig, it);
  document.getElementById("edToAi").onclick = () => { STATE.sideTab = "ai"; renderSidebar(); };
  document.getElementById("edDel").onclick = deleteSelected;
}

function bindCommonHeader(fig, cfg, it) {
  const rb = document.getElementById("btnResetOne");
  if (rb) rb.onclick = () => { pushHistory(); delete cfg.blocks[it.id]; commitChange(); showToast("已还原该元素"); };
}
function bindColorSwatches(body, onColor) {
  body.querySelectorAll("[data-hex]").forEach(b => { b.onclick = () => onColor(b.dataset.hex); });
  const pk = document.getElementById("edPickHex");
  if (pk) pk.onchange = (e) => onColor(e.target.value);
}

function alignSelected(mode) {
  const fig = getCurFig();
  if (!fig || STATE.selectedIds.length < 2) return;
  const boxes = STATE.selectedIds.map(id => ({ id, it: findItem(fig, id), bb: _bboxMap[id] })).filter(x => x.it && x.bb);
  if (boxes.length < 2) return;
  pushHistory();
  const minX = Math.min(...boxes.map(b => b.bb.x));
  const minY = Math.min(...boxes.map(b => b.bb.y));
  const avgCx = boxes.reduce((s, b) => s + b.bb.x + b.bb.width / 2, 0) / boxes.length;
  const avgCy = boxes.reduce((s, b) => s + b.bb.y + b.bb.height / 2, 0) / boxes.length;
  for (const b of boxes) {
    let ddx = 0, ddy = 0;
    if (mode === "left") ddx = minX - b.bb.x;
    else if (mode === "top") ddy = minY - b.bb.y;
    else if (mode === "hcenter") ddx = avgCx - (b.bb.x + b.bb.width / 2);
    else if (mode === "vcenter") ddy = avgCy - (b.bb.y + b.bb.height / 2);
    if (b.it.isAdded) {
      b.it.x = Math.round(b.it.x + ddx); b.it.y = Math.round(b.it.y + ddy);
      if (b.it.addType === "arrow") { b.it.x2 = Math.round(b.it.x2 + ddx); b.it.y2 = Math.round(b.it.y2 + ddy); }
    } else if (!b.it.isAiRegion) {
      const bc = getBc(fig.id, b.id);
      bc.dx = Math.round(((bc.dx || 0) + ddx) * 10) / 10;
      bc.dy = Math.round(((bc.dy || 0) + ddy) * 10) / 10;
    }
  }
  commitChange();
  showToast("已对齐");
}

function canSplitBlockSvg(svgStr) {
  if (!svgStr) return false;
  const doc = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${svgStr}</svg>`, "image/svg+xml");
  const rootG = doc.documentElement.firstElementChild;
  if (!rootG || rootG.tagName.toLowerCase() !== "g") return false;
  const kids = Array.from(rootG.children).filter(el => !["title", "desc", "defs"].includes(el.tagName.toLowerCase()));
  return kids.length >= 2 && kids.length <= 45;
}
function splitBlockInPlace(fig, blk) {
  const doc = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${blk.svg}</svg>`, "image/svg+xml");
  const rootG = doc.documentElement.firstElementChild;
  if (!rootG) return;
  const xf = rootG.getAttribute("transform") || "";
  const kids = Array.from(rootG.children).filter(el => !["title", "desc", "defs"].includes(el.tagName.toLowerCase()));
  if (kids.length < 2) return;
  const ser = new XMLSerializer();
  const newBlocks = kids.map((ch, idx) => {
    const tag = ch.tagName.toLowerCase();
    const raw = ser.serializeToString(ch);
    const wrapped = xf ? `<g transform="${xf}">${raw}</g>` : raw;
    const txt = (ch.textContent || "").trim().slice(0, 14);
    const kind = tag === "text" ? "text" : (["line", "polyline"].includes(tag) ? "connector" : (tag === "image" ? "asset3d" : blk.kind));
    return { id: `${blk.id}_sub_${idx + 1}`, label: txt || `${blk.label}·子件${idx + 1}`, genericLabel: !txt, kind, group: blk.label, svg: wrapped };
  });
  const pos = fig.blocks.findIndex(b => b.id === blk.id);
  if (pos >= 0) {
    fig.blocks.splice(pos, 1, ...newBlocks);
    STATE.selectedIds = [newBlocks[0].id];
    renderCanvas(); renderSidebar();
    showToast(`已拆分为 ${newBlocks.length} 个子元素`);
  }
}

function renderLayersTab(body, fig, cfg) {
  const all = getAllItems(fig);
  const filters = [
    { id: "all", lbl: "全部" }, { id: "text", lbl: "文字" }, { id: "graphic", lbl: "图形与3D" },
    { id: "plate", lbl: "底框" }, { id: "connector", lbl: "连线" }, { id: "added", lbl: "新增" },
  ];
  const kw = (STATE.layerSearch || "").trim().toLowerCase();
  const items = all.filter(it => {
    if (STATE.layerFilter === "text" && it.kind !== "text") return false;
    if (STATE.layerFilter === "graphic" && !["asset3d", "module", "microplot"].includes(it.kind)) return false;
    if (STATE.layerFilter === "plate" && it.kind !== "plate") return false;
    if (STATE.layerFilter === "connector" && it.kind !== "connector") return false;
    if (STATE.layerFilter === "added" && !it.isAdded && !it.isAiRegion) return false;
    if (kw && !String(it.label || it.text || "").toLowerCase().includes(kw)) return false;
    return true;
  });

  body.innerHTML = `
    <input type="text" class="in-text" id="inLayerSearch" placeholder="搜索文字或元件名称..." value="${escAttr(STATE.layerSearch)}" />
    <div class="filter-pills">
      ${filters.map(f => `<button type="button" class="f-pill ${STATE.layerFilter === f.id ? "active" : ""}" data-lf="${f.id}">${f.lbl}</button>`).join("")}
    </div>
    <div class="layer-list" id="layerList">
      ${items.map(it => {
        const bc = it.isAdded ? null : cfg.blocks[it.id];
        const hidden = Boolean(bc && bc.hidden);
        const active = STATE.selectedIds.includes(it.id);
        const edited = it.isAdded || isEdited(bc);
        const aiOn = it.isAiRegion || hasAiTask(bc);
        return `<div class="layer-row ${active ? "active" : ""} ${hidden ? "is-hidden" : ""}" data-lid="${escAttr(it.id)}">
          <span class="layer-ico">${KIND_ICONS[it.kind] || KIND_ICONS.module}</span>
          <span class="layer-name">${escAttr(it.label || it.text || it.id)}</span>
          ${aiOn ? `<span class="layer-dot ai" title="已派给 AI"></span>` : (edited ? `<span class="layer-dot" title="已修改"></span>` : "")}
          ${!it.isAdded && !it.isAiRegion ? `<button type="button" class="layer-eye" data-eye="${escAttr(it.id)}" title="${hidden ? "显示" : "隐藏"}">${hidden ? "◌" : "◉"}</button>` : ""}
        </div>`;
      }).join("")}
    </div>`;

  document.getElementById("inLayerSearch").oninput = (e) => { STATE.layerSearch = e.target.value; renderLayersTab(body, fig, cfg); };
  body.querySelectorAll("[data-lf]").forEach(b => { b.onclick = () => { STATE.layerFilter = b.dataset.lf; renderLayersTab(body, fig, cfg); }; });
  body.querySelectorAll("[data-lid]").forEach(r => {
    r.onclick = (e) => {
      if (e.target.closest("[data-eye]")) return;
      toggleSelectId(r.dataset.lid, e.shiftKey);
    };
  });
  body.querySelectorAll("[data-eye]").forEach(btn => {
    btn.onclick = (e) => {
      e.stopPropagation();
      pushHistory();
      const bc = getBc(fig.id, btn.dataset.eye);
      bc.hidden = !bc.hidden;
      commitChange();
    };
  });
  const actEl = body.querySelector(".layer-row.active");
  if (actEl) actEl.scrollIntoView({ block: "nearest" });
}

function renderAiTab(body, fig, cfg) {
  const selItem = STATE.selectedIds.length === 1 ? findItem(fig, STATE.selectedIds[0]) : null;
  const selBc = selItem && !selItem.isAdded ? getBc(fig.id, selItem.id) : null;
  const intent = AI_INTENTS.find(x => x.id === STATE.aiIntentId) || AI_INTENTS[0];
  const curDetail = selBc ? (intent.mode === "search" ? (selBc.aiSearch.detail || selBc.aiSearch.keywords || "") : (selBc.aiCreate.detail || "")) : "";

  const tasks = collectAiTasks(fig, cfg);
  body.innerHTML = `
    <div class="ai-note">
      搞不定的找新图、重画 3D 视角、重绘数据微图或整图重排，写在这里不会弄乱当前画布，复制修改单发回对话由 AI 统一完成。
    </div>
    <div class="sec">
      <div class="sec-hd">
        <span>${selItem ? `给「${escAttr(selItem.label || selItem.text)}」下达 AI 任务` : "先点选一个元素，或用顶部「圈给 AI」框选"}</span>
      </div>
      ${selItem && !selItem.isAdded ? `
        <div class="chip-grid">
          ${AI_INTENTS.map(it => `<button type="button" class="ai-chip ${STATE.aiIntentId === it.id ? "active" : ""}" data-aiint="${it.id}">${it.label}</button>`).join("")}
        </div>
        <textarea class="in-area" id="aiReqInput" placeholder="${escAttr(intent.ph)}">${escAttr(curDetail)}</textarea>
        <div class="row">
          <button type="button" class="btn-sm ai" id="btnSaveAiTask" style="flex:1;">加入 AI 待办</button>
          ${hasAiTask(selBc) ? `<button type="button" class="btn-sm danger" id="btnClrAiTask">取消</button>` : ""}
        </div>` : `
        <button type="button" class="btn-sm ai btn-full" id="btnStartAiRegion">在画布上框选一处交给 AI</button>`}
    </div>
    <div class="sec">
      <div class="sec-hd"><span>整图重排要求</span><span class="sec-sub">仅记入 AI 指令</span></div>
      <div class="row">
        <span style="font-size:11.5px;color:var(--ink-2);min-width:52px;">构图方向</span>
        <select class="in-sel" id="selAiDir">${AI_DIRECTIONS.map(d => `<option ${cfg.aiDirection === d ? "selected" : ""}>${d}</option>`).join("")}</select>
      </div>
      <div class="row">
        <span style="font-size:11.5px;color:var(--ink-2);min-width:52px;">目标画幅</span>
        <select class="in-sel" id="selAiSize">${AI_SIZES.map(s => `<option ${cfg.aiSize === s ? "selected" : ""}>${s}</option>`).join("")}</select>
      </div>
    </div>
    <div class="sec">
      <div class="sec-hd"><span>AI 待办清单（${tasks.length} 条）</span></div>
      ${tasks.length ? tasks.map(t => `
        <div class="ai-task-card" data-jump="${escAttr(t.id)}">
          <div style="min-width:0;">
            <div class="t-title">${escAttr(t.label)} · <span style="color:var(--ai);">${escAttr(t.tag)}</span></div>
            <div class="t-desc">${escAttr(t.desc)}</div>
          </div>
          <button type="button" class="ai-del" data-rmai="${escAttr(t.id)}" title="移除">×</button>
        </div>`).join("") : `<div style="font-size:11.5px;color:var(--ink-3);">暂无待办，画布上直接改好的可直接导出 600 DPI 成图。</div>`}
      <button type="button" class="tb-btn primary btn-full" id="btnOpenBriefFromAi" style="justify-content:center;background:var(--ai);border-color:var(--ai);">生成并复制“发给 AI”修改单</button>
    </div>`;

  body.querySelectorAll("[data-aiint]").forEach(b => { b.onclick = () => { STATE.aiIntentId = b.dataset.aiint; renderSidebar(); }; });
  const saveBtn = document.getElementById("btnSaveAiTask");
  if (saveBtn && selBc) {
    saveBtn.onclick = () => {
      const txt = (document.getElementById("aiReqInput").value || "").trim();
      pushHistory();
      if (intent.mode === "search") {
        selBc.aiSearch = { enabled: true, source: intent.src, keywords: selItem.label || "", detail: txt || intent.label };
        selBc.aiCreate.enabled = false;
      } else {
        selBc.aiCreate = { enabled: true, track: intent.track, detail: txt || intent.label };
        selBc.aiSearch.enabled = false;
      }
      commitChange();
      showToast("已加入 AI 待办清单");
    };
  }
  const clrAi = document.getElementById("btnClrAiTask");
  if (clrAi && selBc) {
    clrAi.onclick = () => { pushHistory(); selBc.aiSearch.enabled = false; selBc.aiCreate.enabled = false; commitChange(); };
  }
  const stReg = document.getElementById("btnStartAiRegion");
  if (stReg) stReg.onclick = () => { setTool("ai_region"); showToast("在右侧画布上拖出紫色框即可"); };
  document.getElementById("selAiDir").onchange = (e) => { pushHistory(); cfg.aiDirection = e.target.value; commitChange(); };
  document.getElementById("selAiSize").onchange = (e) => { pushHistory(); cfg.aiSize = e.target.value; commitChange(); };
  body.querySelectorAll("[data-jump]").forEach(c => {
    c.onclick = (e) => { if (e.target.closest("[data-rmai]")) return; STATE.selectedIds = [c.dataset.jump]; renderCanvas(); renderSidebar(); };
  });
  body.querySelectorAll("[data-rmai]").forEach(btn => {
    btn.onclick = (e) => {
      e.stopPropagation();
      pushHistory();
      const id = btn.dataset.rmai;
      if (cfg.blocks[id]) { cfg.blocks[id].aiSearch.enabled = false; cfg.blocks[id].aiCreate.enabled = false; }
      cfg.aiRegions = (cfg.aiRegions || []).filter(r => r.id !== id);
      commitChange();
    };
  });
  document.getElementById("btnOpenBriefFromAi").onclick = openExportModal;
}

function collectAiTasks(fig, cfg) {
  const out = [];
  for (const it of [...fig.blocks, ...(cfg.aiRegions || [])]) {
    const bc = cfg.blocks[it.id];
    if (!bc) continue;
    if (bc.aiSearch && bc.aiSearch.enabled) {
      out.push({ id: it.id, label: it.label, tag: "AI 找图", desc: bc.aiSearch.detail || bc.aiSearch.keywords || "搜索替换素材" });
    }
    if (bc.aiCreate && bc.aiCreate.enabled) {
      out.push({ id: it.id, label: it.label, tag: "AI 重画", desc: bc.aiCreate.detail || "定制绘制" });
    }
  }
  return out;
}

function updateAiBadges() {
  const fig = getCurFig();
  if (!fig) return;
  const cfg = getCfg(fig.id);
  const n = collectAiTasks(fig, cfg).length + (cfg.aiDirection !== "保持原方向" ? 1 : 0) + (cfg.aiSize !== "保持原比例" ? 1 : 0);
  ["topAiBadge", "tabAiBadge"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = String(n);
    el.style.display = n > 0 ? "inline-flex" : "none";
  });
}

// =========================================================================
// Clean Publication-Ready Export (600 DPI PNG, Clean SVG, Complete AI Spec v4)
// =========================================================================
function serializeCleanSvg() {
  const clone = document.getElementById("mainSvg").cloneNode(true);
  ["overlayLayer", "draftLayer", "aiMarkersLayer"].forEach(id => {
    const el = clone.querySelector(`#${id}`); if (el) el.remove();
  });
  clone.querySelectorAll('[data-hit-pad="1"], [data-hidden="1"]').forEach(el => el.remove());
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
}
function dlBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}
function exportSvg() {
  const fig = getCurFig();
  if (!fig) return;
  dlBlob(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }), `${fig.name}_已编辑.svg`);
  showToast("已导出真矢量 SVG（可直接转 PPT）");
}
function exportPng(scaleFactor = 4) {
  const fig = getCurFig();
  if (!fig) return;
  const vb = (fig.viewBox || "0 0 900 540").split(/[\s,]+/).map(Number);
  const vw = vb[2] || fig.width || 900, vh = vb[3] || fig.height || 540;
  const url = URL.createObjectURL(new Blob([serializeCleanSvg()], { type: "image/svg+xml;charset=utf-8" }));
  const img = new Image();
  img.onload = () => {
    const cv = document.createElement("canvas");
    cv.width = Math.round(vw * scaleFactor); cv.height = Math.round(vh * scaleFactor);
    const ctx = cv.getContext("2d");
    ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, cv.width, cv.height);
    if (STATE.grayscale) ctx.filter = "grayscale(100%)";
    ctx.drawImage(img, 0, 0, cv.width, cv.height);
    URL.revokeObjectURL(url);
    cv.toBlob(b => { if (b) { dlBlob(b, `${fig.name}_600dpi.png`); showToast(`已导出 ${cv.width}×${cv.height} 高清 PNG`); } }, "image/png");
  };
  img.onerror = () => { URL.revokeObjectURL(url); exportSvg(); };
  img.src = url;
}

function buildConstraintSpec() {
  const fig = getCurFig();
  if (!fig) return null;
  const cfg = getCfg(fig.id);
  const pal = getPal(cfg.paletteId);
  const bgObj = STYLE_CATALOG.canvas.find(c => c.id === cfg.canvasBgId) || STYLE_CATALOG.canvas[0];

  const directEdits = [];
  const aiSearchTasks = [];
  const aiCreateTasks = [];

  for (const blk of [...fig.blocks, ...(cfg.aiRegions || [])]) {
    const bc = cfg.blocks[blk.id];
    if (!bc) continue;
    const loc = blk.group ? `${blk.group} / ${blk.label}` : blk.label;
    if (!blk.isAiRegion && isEdited(bc)) {
      const segs = [];
      if (bc.hidden) segs.push("删除该元素");
      if (bc.textEdit !== null) segs.push(`改字为「${bc.textEdit}」`);
      if (bc.fontDelta) segs.push(`字号 ${bc.fontDelta > 0 ? "+" : ""}${bc.fontDelta}px`);
      if (bc.boldToggle !== null) segs.push(bc.boldToggle ? "加粗" : "取消加粗");
      if (bc.whiteHalo) segs.push("加白色挡线光晕");
      if (bc.assetName) segs.push(`换图：${bc.assetName}`);
      if (bc.styleId && bc.styleId !== "keep") segs.push(`样式：${bc.styleId}`);
      if (bc.colorHex) segs.push(`颜色：${bc.colorHex}`);
      if (bc.strokeDash) segs.push(`线型：${bc.strokeDash}`);
      if (bc.arrowMode && bc.arrowMode !== "keep") segs.push(`箭头：${bc.arrowMode}`);
      if (bc.dx || bc.dy) segs.push(`位移(${bc.dx}, ${bc.dy})`);
      if (bc.scale && Math.abs(bc.scale - 1) > 0.005) segs.push(`缩放 ${Math.round(bc.scale * 100)}%`);
      directEdits.push({
        element_id: blk.id, element_label: loc, category: blk.kind,
        hidden: bc.hidden, text_edit: bc.textEdit, font_delta: bc.fontDelta, bold: bc.boldToggle, white_halo: bc.whiteHalo,
        dx: bc.dx, dy: bc.dy, scale: bc.scale, flip_x: bc.flipX, opacity: bc.opacity,
        style_id: bc.styleId, color_hex: bc.colorHex, stroke_dash: bc.strokeDash, arrow_mode: bc.arrowMode,
        linked_asset: bc.assetName, summary: segs.join("；"),
      });
    }
    if (bc.aiSearch && bc.aiSearch.enabled) {
      aiSearchTasks.push({ element_id: blk.id, element_label: loc, source_type: bc.aiSearch.source, keywords: bc.aiSearch.keywords || blk.label, requirements: bc.aiSearch.detail || "", region_bbox: blk.rect || _bboxMap[blk.id] || null });
    }
    if (bc.aiCreate && bc.aiCreate.enabled) {
      aiCreateTasks.push({ element_id: blk.id, element_label: loc, create_track: bc.aiCreate.track, requirements: bc.aiCreate.detail || "", region_bbox: blk.rect || _bboxMap[blk.id] || null });
    }
  }

  const lines = [
    `请依据以下科研配图修改单完成同步与融合输出（600 DPI 彩稿/灰度稿 + 真矢量 SVG + 原生可拆改 PPT）：`,
    ``,
    `【一、整图设置】`,
    `- 目标图稿：${fig.name}（${fig.fileName}）`,
    `- 纸底与配色：${bgObj.name} ｜ ${pal.name}`,
    ...(cfg.aiDirection !== "保持原方向" ? [`- AI 重排方向要求：${cfg.aiDirection}`] : []),
    ...(cfg.aiSize !== "保持原比例" ? [`- AI 目标画幅要求：${cfg.aiSize}`] : []),
  ];
  if (directEdits.length) {
    lines.push(``, `【二、画布已直接完成的修改（${directEdits.length} 项）】`);
    directEdits.forEach((d, i) => lines.push(`${i + 1}. ${d.element_label} → ${d.summary}`));
  }
  if ((cfg.addedItems || []).length) {
    lines.push(``, `【三、画布新添加的元素（${cfg.addedItems.length} 项）】`);
    cfg.addedItems.forEach((a, i) => {
      if (a.addType === "text") lines.push(`${i + 1}. 新增文字「${a.text}」位于 (${a.x}, ${a.y})，字号 ${a.fontSize}px，颜色 ${a.colorHex}`);
      else if (a.addType === "arrow") lines.push(`${i + 1}. 新增箭头 (${a.x},${a.y}) → (${a.x2},${a.y2})，颜色 ${a.colorHex}，线型 ${a.strokeDash}`);
      else lines.push(`${i + 1}. 新增外框 (${a.x},${a.y}, ${a.w}×${a.h})，边框 ${a.strokeHex}`);
    });
  }
  if (aiSearchTasks.length) {
    lines.push(``, `【四、交给 AI 检索替换的素材（${aiSearchTasks.length} 项）】`);
    aiSearchTasks.forEach((t, i) => lines.push(`${i + 1}. ${t.element_label} → 关键词「${t.keywords}」${t.requirements ? `；要求：${t.requirements}` : ""}`));
  }
  if (aiCreateTasks.length) {
    lines.push(``, `【五、交给 AI 定制重画的元件（${aiCreateTasks.length} 项）】`);
    aiCreateTasks.forEach((t, i) => lines.push(`${i + 1}. ${t.element_label} → ${t.requirements || t.create_track}`));
  }

  return {
    schema: "dachuang-figure-style-constraints-v4",
    project: STUDIO_DATA.projectName, figure_name: fig.name, source_file: fig.fileName,
    global_constraints: {
      palette_id: pal.id, palette_name: pal.name, canvas_bg_id: bgObj.id, canvas_bg_label: bgObj.name,
      ai_direction: cfg.aiDirection, ai_size: cfg.aiSize,
    },
    style_constraints: directEdits,
    added_elements: cfg.addedItems || [],
    ai_search_tasks: aiSearchTasks,
    ai_create_tasks: aiCreateTasks,
    ai_fusion_prompt: lines.join("\n"),
  };
}

function exportJson() {
  const spec = buildConstraintSpec();
  if (!spec) return null;
  dlBlob(new Blob([JSON.stringify(spec, null, 2)], { type: "application/json;charset=utf-8" }), `${spec.figure_name}_style_constraints.json`);
  return spec;
}
function exportConstraintBundle() {
  exportJson();
  exportSvg();
  exportPng(4);
  showToast("已打包导出 JSON + 真矢量 SVG + 600 DPI PNG");
}
function openExportModal() {
  refreshExportModal();
  document.getElementById("exportModal").classList.add("open");
}
function refreshExportModal() {
  const spec = buildConstraintSpec();
  if (!spec) return;
  document.getElementById("mTabPrompt").classList.toggle("active", STATE.exportTab === "prompt");
  document.getElementById("mTabJson").classList.toggle("active", STATE.exportTab === "json");
  document.getElementById("exportText").value = STATE.exportTab === "prompt" ? spec.ai_fusion_prompt : JSON.stringify(spec, null, 2);
}

// =========================================================================
// Boot & Keyboard Shortcuts
// =========================================================================
function init() {
  const sel = document.getElementById("figureSelect");
  sel.innerHTML = STUDIO_DATA.figures.map(f => `<option value="${f.id}">${f.name}</option>`).join("");
  if (STUDIO_DATA.figures.length) STATE.figId = STUDIO_DATA.figures[0].id;
  sel.value = STATE.figId;
  sel.onchange = () => {
    STATE.figId = sel.value; STATE.selectedIds = [];
    updateHistoryButtons(); renderCanvas(); renderSidebar(); requestAnimationFrame(fitViewport);
  };

  document.getElementById("btnUndo").onclick = undo;
  document.getElementById("btnRedo").onclick = redo;
  document.querySelectorAll("[data-tool]").forEach(b => { b.onclick = () => setTool(b.dataset.tool); });

  const cmp = document.getElementById("btnCompare");
  const startCmp = () => { STATE.compareOrig = true; renderCanvas(); };
  const endCmp = () => { if (!STATE.compareOrig) return; STATE.compareOrig = false; renderCanvas(); };
  cmp.addEventListener("pointerdown", startCmp);
  window.addEventListener("pointerup", endCmp);
  cmp.addEventListener("pointerleave", endCmp);

  document.getElementById("btnGray").onclick = () => { STATE.grayscale = !STATE.grayscale; renderCanvas(); };
  document.getElementById("btnZoomOut").onclick = () => { STATE.zoom = Math.max(0.25, STATE.zoom - 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomIn").onclick = () => { STATE.zoom = Math.min(3.5, STATE.zoom + 0.12); applyCanvasTransform(); updateFloatBar(); };
  document.getElementById("btnZoomFit").onclick = fitViewport;

  document.getElementById("btnOpenAiTab").onclick = () => { STATE.sideTab = "ai"; renderSidebar(); };
  document.querySelectorAll("[data-stab]").forEach(t => { t.onclick = () => { STATE.sideTab = t.dataset.stab; renderSidebar(); }; });

  const expMenu = document.getElementById("exportMenu");
  document.getElementById("btnExportMenu").onclick = (e) => { e.stopPropagation(); expMenu.classList.toggle("open"); };
  document.addEventListener("click", (e) => { if (!e.target.closest(".pop-wrap")) expMenu.classList.remove("open"); });
  document.getElementById("miPng600").onclick = () => { expMenu.classList.remove("open"); exportPng(4); };
  document.getElementById("miSvg").onclick = () => { expMenu.classList.remove("open"); exportSvg(); };
  document.getElementById("miAiBrief").onclick = () => { expMenu.classList.remove("open"); openExportModal(); };
  document.getElementById("miResetFig").onclick = () => {
    expMenu.classList.remove("open");
    const fig = getCurFig(); if (!fig) return;
    pushHistory();
    STATE.configs[fig.id] = emptyCfg();
    STATE.selectedIds = [];
    commitChange();
    showToast("已还原当前图（Ctrl+Z 可找回）");
  };

  document.getElementById("btnToggleAiMarks").onclick = (e) => {
    STATE.showAiMarks = !STATE.showAiMarks;
    e.currentTarget.classList.toggle("on", STATE.showAiMarks);
    renderCanvas();
  };

  document.getElementById("btnCloseModal").onclick = () => document.getElementById("exportModal").classList.remove("open");
  document.getElementById("exportModal").onclick = (e) => { if (e.target.id === "exportModal") e.target.classList.remove("open"); };
  document.getElementById("mTabPrompt").onclick = () => { STATE.exportTab = "prompt"; refreshExportModal(); };
  document.getElementById("mTabJson").onclick = () => { STATE.exportTab = "json"; refreshExportModal(); };
  document.getElementById("btnModalPng").onclick = () => exportPng(4);
  document.getElementById("btnModalSvg").onclick = exportSvg;
  document.getElementById("btnModalJson").onclick = () => { exportJson(); showToast("已下载 JSON 配置"); };
  document.getElementById("btnOneClickBundle").onclick = exportConstraintBundle;
  document.getElementById("btnCopyBrief").onclick = () => {
    const txt = document.getElementById("exportText").value;
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(() => showToast("已复制修改单，直接发回对话即可"));
    else { const ta = document.getElementById("exportText"); ta.select(); document.execCommand("copy"); showToast("已复制修改单"); }
  };

  window.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); return; }
    if (e.code === "Space") { _spacePressed = true; document.getElementById("canvasStage").classList.add("panning"); return; }
    if (e.key === "Escape") {
      document.getElementById("exportModal").classList.remove("open");
      expMenu.classList.remove("open"); setTool("select");
      if (STATE.selectedIds.length) { STATE.selectedIds = []; renderCanvas(); renderSidebar(); }
      return;
    }
    if (e.key === "Delete" || e.key === "Backspace") { if (STATE.selectedIds.length) { e.preventDefault(); deleteSelected(); } return; }
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key) && STATE.selectedIds.length) {
      e.preventDefault();
      const step = e.shiftKey ? 5 : 1;
      const ddx = e.key === "ArrowLeft" ? -step : (e.key === "ArrowRight" ? step : 0);
      const ddy = e.key === "ArrowUp" ? -step : (e.key === "ArrowDown" ? step : 0);
      const fig = getCurFig(); if (!fig) return;
      pushHistory();
      for (const id of STATE.selectedIds) {
        const it = findItem(fig, id); if (!it) continue;
        if (it.isAdded) { it.x += ddx; it.y += ddy; if (it.addType === "arrow") { it.x2 += ddx; it.y2 += ddy; } }
        else if (it.isAiRegion) { it.rect.x += ddx; it.rect.y += ddy; }
        else { const bc = getBc(fig.id, id); bc.dx = (bc.dx || 0) + ddx; bc.dy = (bc.dy || 0) + ddy; }
      }
      commitChange(); return;
    }
    const k = e.key.toLowerCase();
    if (k === "v") setTool("select");
    else if (k === "t") setTool("text");
    else if (k === "a") setTool("arrow");
    else if (k === "r") setTool("box");
    else if (k === "m") setTool("ai_region");
  });
  window.addEventListener("keyup", (e) => {
    if (e.code === "Space") { _spacePressed = false; document.getElementById("canvasStage").classList.remove("panning"); }
  });
  window.addEventListener("resize", fitViewport);

  initCanvasInteractions();
  updateHistoryButtons();
  renderCanvas();
  renderSidebar();
  requestAnimationFrame(fitViewport);
}

init();
</script>
</body>
</html>
"""

def init_slot_manifest(
    project_dir: str,
    svg_dirs: Optional[List[str]] = None,
    asset_dirs: Optional[List[str]] = None,
    out_path: Optional[str] = None,
    max_figs: int = 16,
) -> str:
    """Inspect project SVGs & candidate assets and scaffold a clean editable/slot_manifest.json skeleton."""
    root = pathlib.Path(project_dir).resolve()
    target = pathlib.Path(out_path).resolve() if out_path else (root / "editable" / "slot_manifest.json")
    payload = collect_project_payload(
        project_dir=root,
        extra_svg_dirs=[pathlib.Path(d).resolve() for d in (svg_dirs or [])],
        extra_icon_dirs=[],
        extra_asset_dirs=[pathlib.Path(d).resolve() for d in (asset_dirs or [])],
        max_figs=max_figs,
    )
    discovered_slots: List[dict] = []
    seen_labels = set()
    for fig in payload["figures"]:
        for blk in fig["blocks"]:
            if blk["kind"] in ("asset3d", "microplot", "module"):
                lbl = blk["label"]
                if lbl and lbl not in seen_labels and not re.match(r"^step\s*\d+", lbl, re.I):
                    seen_labels.add(lbl)
                    discovered_slots.append({"figure": fig["name"], "kind": blk["kind"], "label": lbl, "group": blk.get("group", "")})

    skeleton = {
        "slotTitles": {},
        "assets": {a["name"]: {"slot": "FILL_SLOT_ID", "zh": a["name"]} for a in payload["rasterAssets"]},
        "slotRules": [
            {"slot": f"slot_{i+1:02d}", "pattern": re.escape(s["label"]), "note": f"{s['figure']} ({s['kind']})"}
            for i, s in enumerate(discovered_slots[:24])
        ],
        "vectors": {},
        "_discovered_candidates": discovered_slots,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(skeleton, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Scaffolded slot_manifest.json ({len(discovered_slots)} candidate slots, {len(payload['rasterAssets'])} assets): {target}")
    return str(target)


def build_studio(
    project_dir: str,
    out_path: Optional[str] = None,
    svg_dirs: Optional[List[str]] = None,
    icon_dirs: Optional[List[str]] = None,
    asset_dirs: Optional[List[str]] = None,
    slot_manifest: Optional[str] = None,
    title: str = "科研配图约束工作台",
    max_figs: int = 16,
) -> str:
    root = pathlib.Path(project_dir).resolve()
    target = pathlib.Path(out_path).resolve() if out_path else (root / "editable" / "figure_studio.html")
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = collect_project_payload(
        project_dir=root,
        extra_svg_dirs=[pathlib.Path(d).resolve() for d in (svg_dirs or [])],
        extra_icon_dirs=[pathlib.Path(d).resolve() for d in (icon_dirs or [])],
        extra_asset_dirs=[pathlib.Path(d).resolve() for d in (asset_dirs or [])],
        max_figs=max_figs,
        slot_manifest_path=pathlib.Path(slot_manifest).resolve() if slot_manifest else None,
    )
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</script>", "<\\/script>")
    html_out = HTML_TEMPLATE.replace("__STUDIO_TITLE__", title).replace("__STUDIO_DATA_JSON__", payload_json)
    target.write_text(html_out, encoding="utf-8")
    total_blocks = sum(len(f["blocks"]) for f in payload["figures"])
    print(
        f"Built Pro Fine-Grained Figure Studio: {target}\n"
        f"  Figures: {len(payload['figures'])} | Fine-grained atomic elements: {total_blocks} "
        f"| Open-source SVG icons: {len(payload['externalIcons'])} | 3D & microplot assets: {len(payload['rasterAssets'])}"
    )
    return str(target)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build an offline pro desktop Fine-Grained Figure Style & AI-Task Studio.")
    ap.add_argument("project_dir", help="Project root directory containing editable/ and drafts/refs/")
    ap.add_argument("--out", default=None, help="Output HTML path (default: <project_dir>/editable/figure_studio.html)")
    ap.add_argument("--svg-dir", action="append", default=[], help="Additional directory of editable .svg figures")
    ap.add_argument("--icons-dir", action="append", default=[], help="Additional directory of open-source .svg icons")
    ap.add_argument("--assets-dir", action="append", default=[], help="Additional directory of 3D cutouts or microplots")
    ap.add_argument("--slot-manifest", default=None, help="Optional slot_manifest.json mapping assets & vectors to semantic slots")
    ap.add_argument("--init-manifest", default=None, nargs="?", const="AUTO", help="Scaffold editable/slot_manifest.json skeleton and exit")
    ap.add_argument("--title", default="科研配图约束工作台", help="Window title")
    ap.add_argument("--max-figs", type=int, default=16, help="Maximum figures to include (default 16)")
    args = ap.parse_args()
    if args.init_manifest is not None:
        init_slot_manifest(
            project_dir=args.project_dir,
            svg_dirs=args.svg_dir,
            asset_dirs=args.assets_dir,
            out_path=None if args.init_manifest == "AUTO" else args.init_manifest,
            max_figs=args.max_figs,
        )
        return 0
    build_studio(
        project_dir=args.project_dir,
        out_path=args.out,
        svg_dirs=args.svg_dir,
        icon_dirs=args.icons_dir,
        asset_dirs=args.assets_dir,
        slot_manifest=args.slot_manifest,
        title=args.title,
        max_figs=args.max_figs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
