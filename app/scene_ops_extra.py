"""Extended atomic canvas operations for SciFigureStudio SceneStore.

Keeps app/scene_engine.py cleanly modular while empowering built-in AI & desktop UI with:
- set_canvas (1:1 aspect ratio resize, clean reset, background tone)
- add_raw_svg (first-class editable custom vector groups with rawViewBox auto-fit)
- add_specimen (insert built-in 98 publication vector specimens or 16 CC0 photos)
- add_image (with built-in SHA-256 anti-cheat guard blocking reference-image pasting)
- update_item / clear_added / batch_delete
- enhanced add_shape / add_text / add_connector (with waypoints) / add_chart (declarative specs)
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import pathlib
import re
import sys
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from storage_guard import atomic_write_json, load_json_checked, validate_safe_path
from svg_sanitizer import sanitize_svg_markup
from optics_primitives import apply_optics_op
from scene_storage import generate_lossless_preview, store_asset_bytes
from svg_exploder import explode_raw_svg_item

LOGGER = logging.getLogger("scifigure.ops_extra")

APP_DIR = pathlib.Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "web" / "assets"
EXPORTERS_DIR = APP_DIR / "exporters"
ALLOWED_ASSET_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}

_SPECIMENS_CACHE: Optional[List[Dict[str, Any]]] = None
_BIOICONS_CACHE: Optional[List[Dict[str, Any]]] = None
_LUCIDE_CACHE: Optional[List[Dict[str, Any]]] = None
_PHOTOS_CACHE: Optional[List[Dict[str, Any]]] = None


def _load_json_pack(fname: str) -> List[Dict[str, Any]]:
    p = ASSETS_DIR / fname
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else raw.get("items", [])
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Failed to load %s: %s", fname, exc)
        return []


def _load_specimens() -> List[Dict[str, Any]]:
    global _SPECIMENS_CACHE
    if _SPECIMENS_CACHE is None:
        _SPECIMENS_CACHE = _load_json_pack("specimens_pro.json")
    return _SPECIMENS_CACHE


def _load_bioicons() -> List[Dict[str, Any]]:
    global _BIOICONS_CACHE
    if _BIOICONS_CACHE is None:
        _BIOICONS_CACHE = _load_json_pack("bioicons_pro.json")
    return _BIOICONS_CACHE


def _load_lucide() -> List[Dict[str, Any]]:
    global _LUCIDE_CACHE
    if _LUCIDE_CACHE is None:
        _LUCIDE_CACHE = _load_json_pack("lucide_pro.json")
    return _LUCIDE_CACHE


def _load_photos() -> List[Dict[str, Any]]:
    global _PHOTOS_CACHE
    if _PHOTOS_CACHE is None:
        _PHOTOS_CACHE = _load_json_pack("photos_cc0.json")
    return _PHOTOS_CACHE


def _persist_figure_dims(store: Any, fig_id: str, w: int, h: int, name: str = "") -> None:
    fig = store.get_figure_meta(fig_id)
    if fig is not None:
        fig["width"] = w
        fig["height"] = h
        fig["viewBox"] = f"0 0 {w} {h}"
        if name:
            fig["name"] = name
    cpath = store.scenes_dir / "_custom_figures.json"
    if cpath.exists():
        items = load_json_checked(cpath, [], LOGGER)
        if isinstance(items, list):
            changed = False
            for it in items:
                if isinstance(it, dict) and it.get("id") == fig_id:
                    it["width"] = w
                    it["height"] = h
                    it["viewBox"] = f"0 0 {w} {h}"
                    if name:
                        it["name"] = name
                    changed = True
            if changed:
                atomic_write_json(cpath, items)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _matches_blocked_dhash(data: bytes, blocked_hashes: Set[str], max_hamming: int = 6) -> bool:
    dhashes = [h[6:] for h in blocked_hashes if isinstance(h, str) and h.startswith("dhash:") and len(h) == 22]
    if not dhashes:
        return False
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data)).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        px = list(im.getdata())
        bits = 0
        for row in range(8):
            off = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
        for hx in dhashes:
            if bin(bits ^ int(hx, 16)).count("1") <= max_hamming:
                return True
    except Exception as exc:  # noqa: BLE001 - non-raster skips perceptual match
        LOGGER.debug("Perceptual dHash check skipped: %s", exc)
    return False


def _sanitize_raw_svg(markup: str) -> Tuple[bool, str]:
    """Validate pure vector SVG via AST XML whitelist, blocking event handlers, foreignObject, scripts & <image>."""
    return sanitize_svg_markup(markup, allow_image=False)


def _prune_groups(store: Any, fig_id: str, sc: Dict[str, Any]) -> None:
    groups = sc.get("groups")
    if not isinstance(groups, list) or not groups:
        return
    live: Set[str] = set()
    fig = store.get_figure_meta(fig_id) or {}
    for blk in fig.get("blocks", []):
        bid = blk.get("id")
        if bid and not (sc.get("blocks", {}).get(bid) or {}).get("hidden"):
            live.add(bid)
    for it in sc.get("addedItems", []):
        iid = it.get("id")
        if iid and not it.get("hidden"):
            live.add(iid)
    cleaned = []
    for g in groups:
        if not isinstance(g, dict):
            continue
        mems = [m for m in (g.get("memberIds") or g.get("ids") or []) if m in live]
        if len(mems) >= 2:
            cleaned.append({**g, "memberIds": mems})
    sc["groups"] = cleaned


def exec_extra_op(
    store: Any,
    fig_id: str,
    sc: Dict[str, Any],
    act: str,
    op: Dict[str, Any],
    blocked_hashes: Optional[Set[str]] = None,
) -> Optional[Dict[str, Any]]:
    """Handle extended canvas ops. Returns result dict if handled, else None."""
    if act == "set_canvas":
        w = max(320, min(2400, int(round(float(op.get("width", 900))))))
        h = max(240, min(2400, int(round(float(op.get("height", 540))))))
        _persist_figure_dims(store, fig_id, w, h, str(op.get("name") or "").strip()[:40])
        if op.get("clear_added"):
            sc["addedItems"] = []
        if op.get("hide_orig_blocks"):
            fig = store.get_figure_meta(fig_id) or {}
            for blk in fig.get("blocks", []):
                store._ensure_bc(sc, blk["id"])["hidden"] = True
        if "bg_hex" in op:
            sc["canvasBgHex"] = str(op.get("bg_hex") or "")
        if "bg_id" in op:
            sc["canvasBgId"] = str(op.get("bg_id") or "pure_white")
        if "palette_id" in op:
            sc["paletteId"] = str(op.get("palette_id") or "original")
        if "transparent" in op:
            sc["canvasTransparent"] = bool(op.get("transparent"))
        return {"ok": True, "width": w, "height": h, "viewBox": f"0 0 {w} {h}"}

    if act == "clear_added":
        keep = set(op.get("keep_ids") or [])
        sc["addedItems"] = [x for x in sc.get("addedItems", []) if x.get("id") in keep]
        _prune_groups(store, fig_id, sc)
        return {"ok": True, "remaining": len(sc["addedItems"])}

    if act == "batch_delete":
        ids = set(op.get("ids") or [])
        before = len(sc.get("addedItems", []))
        sc["addedItems"] = [x for x in sc.get("addedItems", []) if x.get("id") not in ids]
        for bid in ids:
            kind, _ = store._find_item(fig_id, bid)
            if kind == "block":
                store._ensure_bc(sc, bid)["hidden"] = True
        _prune_groups(store, fig_id, sc)
        return {"ok": True, "removedAdded": before - len(sc["addedItems"])}

    if act == "update_item":
        tid = str(op.get("id") or "")
        props = op.get("props") if isinstance(op.get("props"), dict) else op
        kind, it = store._find_item(fig_id, tid)
        if kind != "added" or not it:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Added item not found: {tid}"}
        alias_map = {
            "x": "x", "y": "y", "w": "w", "h": "h", "x1": "x", "y1": "y", "x2": "x2", "y2": "y2",
            "text": "text", "label": "label", "font_family": "fontFamily", "font_size": "fontSize",
            "bold": "bold", "font_weight": "fontWeight", "italic": "italic", "underline": "underline", "align": "textAlign", "vertical": "vertical", "pad_x": "padX", "pad_y": "padY",
            "color": "colorHex", "fill": "fillHex", "fill_hex2": "fillHex2", "fill_mode": "fillMode",
            "grad_angle": "gradAngle", "fill_opacity": "fillOpacity", "stroke": "strokeHex",
            "stroke_mode": "strokeMode", "stroke_width": "strokeWidth", "width": "strokeWidth",
            "dash": "strokeDash", "rx": "rx", "rotate": "rotate", "opacity": "opacity",
            "z_offset": "zOffset", "white_halo": "whiteHalo", "box_fill": "boxFill",
            "box_stroke": "boxStroke", "border_width": "borderWidth", "border_dash": "borderDash",
            "line_height": "lineHeight", "waypoints": "waypoints", "corner_radius": "cornerRadius",
            "curve_offset": "curveOffset", "curve_arch": "curveArch", "ctrl_x": "ctrlX", "ctrl_y": "ctrlY",
            "smooth": "smooth", "mid_ratio": "midRatio",
            "start_marker": "startMarker", "end_marker": "endMarker", "scale": "scale",
            "svg_markup": "svgMarkup", "raw_viewbox": "rawViewBox", "card_border": "cardBorder",
            "style": "connStyle", "conn_style": "connStyle", "shape": "shapeType",
            "clip_shape": "clipShape", "fit": "fit", "soft_edge": "softEdge", "frame_border": "frameBorder",
        }
        updated = []
        for k, dst in alias_map.items():
            if k in props and k != "id" and k != "op":
                val = props[k]
                if k == "align":
                    val = {"left": "start", "center": "middle", "right": "end"}.get(str(val).strip().lower(), str(val))
                if k == "svg_markup":
                    ok_s, clean_s = _sanitize_raw_svg(str(val))
                    if not ok_s:
                        return {"ok": False, "code": "ERR_INVALID_OP", "error": clean_s}
                    val = clean_s.replace("__P__", f"rv_{uuid.uuid4().hex[:6]}_")
                it[dst] = val
                updated.append(dst)
        if any(k in updated for k in ("x", "y", "w", "h", "x2", "y2", "rotate", "fontSize", "text", "scale", "padX", "padY")):
            sc.get("geometry", {}).pop(tid, None)
        return {"ok": True, "id": tid, "updated": updated}

    if act in ("add_raw_svg", "import_svg"):
        raw_markup = str(op.get("svg_markup") or op.get("svgMarkup") or "")
        raw_vb = str(op.get("raw_viewbox") or op.get("rawViewBox") or "")
        svg_file = str(op.get("svg_file") or op.get("svgFile") or op.get("path") or op.get("file") or "").strip()
        if svg_file and not raw_markup:
            ok_sf, code_sf, sfp = validate_safe_path(
                svg_file, must_exist=True, expect_dir=False, allow_extensions={".svg"},
                allowed_roots=store.allowed_asset_roots(),
            )
            if not ok_sf or sfp is None:
                return {"ok": False, "code": code_sf, "error": f"Invalid svg_file: {svg_file}"}
            raw_markup = sfp.read_text(encoding="utf-8", errors="replace")
            if not raw_vb:
                svg_open = re.search(r"<svg\b[^>]*>", raw_markup, flags=re.I)
                head = svg_open.group(0) if svg_open else ""
                vbm = re.search(r'\bviewBox="([^"]+)"', head, flags=re.I)
                if vbm:
                    raw_vb = vbm.group(1)
                else:
                    wm = re.search(r'\bwidth="([0-9.]+)', head, flags=re.I)
                    hm = re.search(r'\bheight="([0-9.]+)', head, flags=re.I)
                    if wm and hm:
                        raw_vb = f"0 0 {wm.group(1)} {hm.group(1)}"
        ok_s, clean_s = _sanitize_raw_svg(raw_markup)
        if not ok_s:
            return {"ok": False, "code": "ERR_INVALID_OP", "error": clean_s}
        if op.get("color"):
            col_c = str(op["color"])
            clean_s = clean_s.replace("currentColor", col_c)
            if op.get("recolor_mono"):
                clean_s = re.sub(r'(\b(?:fill|stroke)=["\'])(?:#000000|#000|black)(["\'])', rf'\g<1>{col_c}\g<2>', clean_s, flags=re.I)
                clean_s = re.sub(r'(\b(?:fill|stroke)\s*:\s*)(?:#000000|#000|black)(?=[;"\'\s])', rf'\g<1>{col_c}', clean_s, flags=re.I)
        nid = str(op.get("id") or f"add_vec_{uuid.uuid4().hex[:7]}")
        x, y = round(float(op.get("x", 120)), 1), round(float(op.get("y", 120)), 1)
        w, h = round(max(8.0, float(op.get("w", 100))), 1), round(max(8.0, float(op.get("h", 80))), 1)
        if op.get("keep_aspect") and raw_vb:
            vb_nums = [float(v) for v in re.split(r"[\s,]+", raw_vb.strip()) if v]
            if len(vb_nums) == 4 and vb_nums[2] > 0 and vb_nums[3] > 0:
                s_fit = min(w / vb_nums[2], h / vb_nums[3])
                nw, nh = round(max(8.0, vb_nums[2] * s_fit), 1), round(max(8.0, vb_nums[3] * s_fit), 1)
                x = round(x + (w - nw) / 2.0, 1)
                y = round(y + (h - nh) / 2.0, 1)
                w, h = nw, nh
        uid_pref = f"rv_{uuid.uuid4().hex[:6]}_"
        clean_s = clean_s.replace("__P__", uid_pref)
        if svg_file:
            # Namespace defs/gradient/clip IDs AND Illustrator <style> classes (.st0/.cls-1) to prevent cross-item clashes
            def_ids = set(re.findall(r'\bid="([^"]+)"', clean_s))
            for oid in sorted(def_ids, key=len, reverse=True):
                if oid.startswith(uid_pref):
                    continue
                clean_s = clean_s.replace(f'id="{oid}"', f'id="{uid_pref}{oid}"')
                clean_s = clean_s.replace(f"url(#{oid})", f"url(#{uid_pref}{oid})")
                clean_s = clean_s.replace(f'href="#{oid}"', f'href="#{uid_pref}{oid}"')
            style_classes = set(re.findall(r"(?<![a-zA-Z0-9_-])\.([a-zA-Z][a-zA-Z0-9_-]{0,24})(?=[\s,{:.])", "".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", clean_s, flags=re.I))))
            for cname in sorted(style_classes, key=len, reverse=True):
                if cname.startswith(uid_pref):
                    continue
                nc = f"{uid_pref}{cname}"
                clean_s = re.sub(rf"(?<![a-zA-Z0-9_-])\.{re.escape(cname)}(?=[\s,{{:.])", f".{nc}", clean_s)
                clean_s = re.sub(rf'\bclass="([^"]*?)"', lambda m, _c=cname, _n=nc: 'class="' + re.sub(rf'(?:(?<=\s)|^){re.escape(_c)}(?=\s|$)', _n, m.group(1)) + '"', clean_s)
        item: Dict[str, Any] = {
            "id": nid, "isAdded": True, "addType": "raw_svg", "kind": str(op.get("kind") or "module"),
            "label": str(op.get("label") or (pathlib.Path(svg_file).stem if svg_file else "矢量图元"))[:28],
            "x": x, "y": y, "origX": x, "origY": y, "w": w, "h": h,
            "rawViewBox": raw_vb,
            "svgMarkup": clean_s,
            "scale": float(op.get("scale", 1.0)),
            "rotate": float(op.get("rotate", 0)),
            "opacity": op.get("opacity"),
            "zOffset": int(op.get("z_offset", 18)),
            "locked": False,
        }
        if op.get("color"):
            item["colorHex"] = str(op["color"])
        if op.get("stroke"):
            item["strokeHex"] = str(op["stroke"])
        if op.get("fill_opacity") is not None:
            item["fillOpacity"] = float(op["fill_opacity"])
        sc.setdefault("addedItems", []).append(item)
        return {"ok": True, "id": nid}

    if act == "add_specimen":
        query = str(op.get("query") or op.get("specimen_id") or op.get("id_query") or "").strip().lower()
        x, y = round(float(op.get("x", 160)), 1), round(float(op.get("y", 140)), 1)
        w, h = round(max(16.0, float(op.get("w", 72))), 1), round(max(16.0, float(op.get("h", 72))), 1)
        specs, bios, lucs, photos = _load_specimens(), _load_bioicons(), _load_lucide(), _load_photos()
        tokens = [t for t in re.split(r"[\s,/_-]+", query) if t]

        # 1. Exact ID lookup across ALL 4 built-in packs first (prevents fuzzy specimens hijacking lu_*/bio_*/ph_* exact IDs)
        hit = next((s for s in specs if str(s.get("id", "")).lower() == query), None)
        bio_hit = None if hit else next((b for b in bios if str(b.get("id", "")).lower() == query), None)
        luc_hit = None if (hit or bio_hit) else next((b for b in lucs if str(b.get("id", "")).lower() == query), None)
        ph_hit = None if (hit or bio_hit or luc_hit) else next((p for p in photos if str(p.get("id", "")).lower() == query), None)

        # 2. Fuzzy keyword fallback only when no exact ID matched any pack
        if not (hit or bio_hit or luc_hit or ph_hit) and tokens:
            best_score, best_item = 0, None
            for s in specs:
                hay = f"{s.get('id','')} {s.get('name', s.get('n',''))} {s.get('tags', s.get('k',''))} {s.get('cat', s.get('c',''))}".lower()
                sc_val = sum(2 if t in hay else 0 for t in tokens)
                if sc_val > best_score:
                    best_score, best_item = sc_val, s
            hit = best_item
            if hit is None:
                bh = max(((sum(2 for t in tokens if t in f"{b.get('id','')} {b.get('n','')} {b.get('k','')} {b.get('c','')}".lower()), b) for b in bios), key=lambda pair: pair[0], default=(0, None))
                bio_hit = bh[1] if bh[0] > 0 else None
            if hit is None and bio_hit is None:
                lh = max(((sum(2 for t in tokens if t in f"{b.get('id','')} {b.get('n','')} {b.get('k','')} {b.get('c','')}".lower()), b) for b in lucs), key=lambda pair: pair[0], default=(0, None))
                luc_hit = lh[1] if lh[0] > 0 else None

        if hit is not None:
            uid_pref = f"sp_{uuid.uuid4().hex[:6]}_"
            raw_svg = str(hit.get("svg") or hit.get("b") or "").replace("__P__", uid_pref)
            vb_explicit = str(hit.get("vb") or hit.get("viewBox") or "").strip()
            vb_m = None if vb_explicit else re.search(r'<svg[^>]*\bviewBox="([^"]+)"', raw_svg, flags=re.I)
            vb = vb_explicit or (vb_m.group(1) if vb_m else "0 0 100 100")
            ok_sp, inner = _sanitize_raw_svg(raw_svg)
            if ok_sp and inner:
                nid = f"add_spec_{uuid.uuid4().hex[:7]}"
                sp_name = str(hit.get("name") or hit.get("n") or "科研标本")
                item = {
                    "id": nid, "isAdded": True, "addType": "raw_svg", "kind": "module",
                    "label": str(op.get("label") or sp_name)[:28],
                    "x": x, "y": y, "origX": x, "origY": y, "w": w, "h": h,
                    "rawViewBox": vb, "svgMarkup": inner, "scale": 1.0,
                    "zOffset": int(op.get("z_offset", 20)), "locked": False,
                }
                if op.get("color"):
                    item["colorHex"] = str(op["color"])
                sc.setdefault("addedItems", []).append(item)
                return {"ok": True, "id": nid, "specimenId": hit.get("id"), "name": sp_name}
        if bio_hit and bio_hit.get("b"):
            nid = f"add_bio_{uuid.uuid4().hex[:7]}"
            item = {
                "id": nid, "isAdded": True, "addType": "raw_svg", "kind": "module",
                "label": str(op.get("label") or bio_hit.get("n") or "科学图标")[:28],
                "x": x, "y": y, "origX": x, "origY": y, "w": w, "h": h,
                "rawViewBox": str(bio_hit.get("vb") or "0 0 100 100"),
                "svgMarkup": str(bio_hit["b"]), "scale": 1.0,
                "zOffset": int(op.get("z_offset", 20)), "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "bioiconId": bio_hit.get("id"), "name": bio_hit.get("n")}
        if luc_hit is None and ph_hit is not None:
            nid = f"add_ph_{uuid.uuid4().hex[:7]}"
            item = {
                "id": nid, "isAdded": True, "addType": "image", "kind": "asset3d",
                "label": str(op.get("label") or ph_hit.get("name") or "实景素材")[:28],
                "dataUri": ph_hit["dataUri"], "x": x, "y": y, "w": w, "h": h,
                "clipRx": float(op.get("clip_rx", 4)), "shadow": bool(op.get("shadow", True)),
                "zOffset": int(op.get("z_offset", 16)), "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "photoId": ph_hit.get("id"), "name": ph_hit.get("name")}
        if luc_hit and luc_hit.get("p"):
            nid = f"add_ico_{uuid.uuid4().hex[:7]}"
            col_l = str(op.get("color") or "#1e3a5f")
            inner_l = f'<g fill="none" stroke="{col_l}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{luc_hit["p"]}</g>'
            item = {
                "id": nid, "isAdded": True, "addType": "raw_svg", "kind": "module",
                "label": str(op.get("label") or luc_hit.get("n") or "图标")[:28],
                "x": x, "y": y, "origX": x, "origY": y, "w": w, "h": h,
                "rawViewBox": "0 0 24 24", "svgMarkup": inner_l, "scale": 1.0,
                "zOffset": int(op.get("z_offset", 20)), "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "lucideId": luc_hit.get("id"), "name": luc_hit.get("n")}
        # Fallback check built-in CC0 photo library
        photos = _load_photos()
        ph = next((p for p in photos if query and query in f"{p.get('id','')} {p.get('name','')} {p.get('tags','')}".lower()), None)
        if ph and ph.get("dataUri"):
            nid = f"add_img_{uuid.uuid4().hex[:7]}"
            item = {
                "id": nid, "isAdded": True, "addType": "image", "kind": "asset3d",
                "label": str(op.get("label") or ph.get("name") or "CC0实拍")[:28],
                "dataUri": ph["dataUri"], "x": x, "y": y, "w": w, "h": h,
                "clipRx": float(op.get("clip_rx", 4)), "shadow": bool(op.get("shadow", True)),
                "zOffset": int(op.get("z_offset", 16)), "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "photoId": ph.get("id"), "name": ph.get("name")}
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"No built-in specimen or photo matched: {query}"}

    if act == "add_image":
        raw_path = str(op.get("path") or op.get("asset_path") or "").strip()
        if not raw_path:
            return {"ok": False, "code": "ERR_INVALID_OP", "error": "add_image requires path"}
        ok_p, code_p, ap = validate_safe_path(
            raw_path, must_exist=True, expect_dir=False, allow_extensions=ALLOWED_ASSET_EXTS,
            allowed_roots=store.allowed_asset_roots(),
        )
        if not ok_p or ap is None:
            return {"ok": False, "code": code_p, "error": f"Blocked or invalid image path: {raw_path}"}
        raw_bytes = ap.read_bytes()
        digest = _sha256_bytes(raw_bytes)
        if blocked_hashes and (digest in blocked_hashes or (ap.suffix.lower() != ".svg" and _matches_blocked_dhash(raw_bytes, blocked_hashes))):
            return {
                "ok": False,
                "code": "ERR_ANTI_CHEAT_REF_PASTE",
                "error": "Blocked: cannot paste target reference image (or re-encoded copy) into canvas. Reproduce using editable layers.",
            }
        if op.get("key_white") and ap.suffix.lower() != ".svg":
            if str(EXPORTERS_DIR) not in sys.path:
                sys.path.insert(0, str(EXPORTERS_DIR))
            from splice_figure_components import key_white_to_transparent
            raw_bytes = key_white_to_transparent(ap)
            mime = "image/png"
        else:
            ext = ap.suffix.lower()
            mime = "image/svg+xml" if ext == ".svg" else ("image/jpeg" if ext in (".jpg", ".jpeg") else ("image/webp" if ext == ".webp" else "image/png"))
        tone = str(op.get("tone") or "").strip().lower()
        nat_w, nat_h = 0, 0
        if ap.suffix.lower() != ".svg":
            from PIL import Image as _PilImg, ImageEnhance as _PilEnh, ImageOps as _PilOps
            _im = _PilImg.open(io.BytesIO(raw_bytes))
            nat_w, nat_h = int(_im.width), int(_im.height)
            # Scientific images NEVER undergo lossy JPEG conversion or destructive downscaling;
            # optional grayscale tone is saved as lossless PNG only.
            if tone in ("grayscale", "gray", "grey"):
                _alpha = _im.getchannel("A") if "A" in _im.getbands() else None
                _g = _PilOps.grayscale(_im.convert("RGB"))
                if op.get("contrast") is not None:
                    _g = _PilEnh.Contrast(_g).enhance(max(0.2, min(3.0, float(op["contrast"]))))
                _im = _g.convert("RGBA") if _alpha is not None else _g.convert("RGB")
                if _alpha is not None:
                    _im.putalpha(_alpha)
                _buf = io.BytesIO()
                _im.save(_buf, format="PNG", optimize=True)
                raw_bytes = _buf.getvalue()
                mime = "image/png"
        ext_store = ".svg" if mime == "image/svg+xml" else (".jpg" if mime == "image/jpeg" else (".webp" if mime == "image/webp" else ".png"))
        stored_orig = store_asset_bytes(store.project_dir, raw_bytes, ext=ext_store, prefix="img")
        prev_info = None
        if mime != "image/svg+xml" and (max(nat_w, nat_h) > 1600 or len(raw_bytes) > 650_000):
            prev_info = generate_lossless_preview(store.project_dir, raw_bytes, stored_orig["sha256"], max_dim=1200)
        uri = f"data:{mime};base64," + base64.b64encode(raw_bytes).decode("ascii")
        nid = f"add_img_{uuid.uuid4().hex[:7]}"
        clip_shape = str(op.get("clip_shape") or op.get("clipShape") or ("roundrect" if float(op.get("clip_rx", op.get("rx", 0))) > 0 else "none")).lower()
        item = {
            "id": nid, "isAdded": True, "addType": "image", "kind": "asset3d",
            "label": str(op.get("label") or ap.stem)[:28],
            "sourcePath": str(ap),
            "dataUri": uri,
            "dataUriRef": stored_orig["assetRef"],
            "originalSha256": stored_orig["sha256"],
            "lossless": True,
            "naturalW": nat_w,
            "naturalH": nat_h,
            "previewAssetRef": prev_info["previewRef"] if prev_info else "",
            "previewUrl": prev_info["previewUrl"] if prev_info else "",
            "x": round(float(op.get("x", 120)), 1), "y": round(float(op.get("y", 100)), 1),
            "w": round(max(24.0, float(op.get("w", 220))), 1), "h": round(max(24.0, float(op.get("h", 160))), 1),
            "rx": float(op.get("rx", op.get("clip_rx", 0))),
            "clipRx": float(op.get("rx", op.get("clip_rx", 0))),
            "clipShape": clip_shape,
            "fit": str(op.get("fit") or "cover").lower(),
            "softEdge": bool(op.get("soft_edge", False)),
            "opacity": op.get("opacity"),
            "frameBorder": bool(op.get("frame_border", False)),
            "strokeHex": str(op.get("stroke") or "#cbd2dc"),
            "strokeWidth": float(op.get("stroke_width", 1.0)),
            "groundedShadow": bool(op.get("shadow", False)),
            "zOffset": int(op.get("z_offset", 15)), "locked": False,
        }
        sc.setdefault("addedItems", []).append(item)
        return {"ok": True, "id": nid}

    if act == "add_connector":
        def _port_pt(b: Dict[str, float], port: str, pad: float = 2.5) -> Tuple[float, float]:
            cx, cy = b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0
            p = port.strip().lower()
            if p == "top":
                return cx, b["y"] - pad
            if p == "bottom":
                return cx, b["y"] + b["h"] + pad
            if p == "left":
                return b["x"] - pad, cy
            if p == "right":
                return b["x"] + b["w"] + pad, cy
            if p == "top_left":
                return b["x"], b["y"]
            if p == "top_right":
                return b["x"] + b["w"], b["y"]
            if p == "bottom_left":
                return b["x"], b["y"] + b["h"]
            if p == "bottom_right":
                return b["x"] + b["w"], b["y"] + b["h"]
            return cx, cy

        nid = f"add_conn_{uuid.uuid4().hex[:7]}"
        x1, y1 = float(op.get("x1", 120)), float(op.get("y1", 120))
        x2, y2 = float(op.get("x2", 260)), float(op.get("y2", 180))
        b1 = store._get_bbox(sc, op["from_id"]) if op.get("from_id") else None
        b2 = store._get_bbox(sc, op["to_id"]) if op.get("to_id") else None
        fp = str(op.get("from_port") or "").strip()
        tp = str(op.get("to_port") or "").strip()
        if b1 and b2:
            c1x, c1y = b1["x"] + b1["w"] / 2.0, b1["y"] + b1["h"] / 2.0
            c2x, c2y = b2["x"] + b2["w"] / 2.0, b2["y"] + b2["h"] / 2.0
            dx, dy = c2x - c1x, c2y - c1y
            if fp:
                x1, y1 = _port_pt(b1, fp)
            elif abs(dx) >= abs(dy):
                x1, y1 = (b1["x"] + b1["w"] + 2.0) if dx >= 0 else (b1["x"] - 2.0), c1y
            else:
                x1, y1 = c1x, (b1["y"] + b1["h"] + 2.0) if dy >= 0 else (b1["y"] - 2.0)
            if tp:
                x2, y2 = _port_pt(b2, tp)
            elif abs(dx) >= abs(dy):
                x2, y2 = (b2["x"] - 2.0) if dx >= 0 else (b2["x"] + b2["w"] + 2.0), c2y
            else:
                x2, y2 = c2x, (b2["y"] - 2.0) if dy >= 0 else (b2["y"] + b2["h"] + 2.0)
        elif b1 and fp:
            x1, y1 = _port_pt(b1, fp)
        elif b2 and tp:
            x2, y2 = _port_pt(b2, tp)
        conn_style = str(op.get("style", "elbow"))
        wps = op.get("waypoints")
        if isinstance(wps, list) and len(wps) >= 2:
            x1, y1 = float(wps[0][0]), float(wps[0][1])
            x2, y2 = float(wps[-1][0]), float(wps[-1][1])
        item = {
            "id": nid, "isAdded": True, "addType": "connector", "kind": "connector",
            "connStyle": conn_style,
            "label": str(op.get("label") or f"连线·{conn_style}"),
            "x": round(x1, 1), "y": round(y1, 1), "x2": round(x2, 1), "y2": round(y2, 1),
            "midRatio": float(op.get("mid_ratio", 0.5)),
            "curveOffset": float(op.get("curve_offset", 32)),
            "curveArch": str(op.get("curve_arch") or ""),
            "smooth": bool(op.get("smooth", conn_style == "spline")),
            "colorHex": str(op.get("color", "#2563eb")),
            "strokeWidth": float(op.get("width", 2.0)),
            "strokeDash": str(op.get("dash", "none")),
            "startMarker": str(op.get("start_marker", "none")),
            "endMarker": str(op.get("end_marker", "arrow")),
            "zOffset": int(op.get("z_offset", 18)),
            "locked": False,
        }
        if op.get("ctrl_x") is not None and op.get("ctrl_y") is not None:
            item["ctrlX"] = round(float(op["ctrl_x"]), 1)
            item["ctrlY"] = round(float(op["ctrl_y"]), 1)
        if op.get("from_id") and b1:
            item["fromBind"] = {"id": str(op["from_id"]), "side": fp or "auto"}
        if op.get("to_id") and b2:
            item["toBind"] = {"id": str(op["to_id"]), "side": tp or "auto"}
        if isinstance(wps, list) and len(wps) >= 2:
            item["waypoints"] = [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in wps]
            item["cornerRadius"] = float(op.get("corner_radius", 6))
        sc.setdefault("addedItems", []).append(item)
        return {"ok": True, "id": nid}

    if act in ("add_optics", "add_geometry", "add_editable_path"):
        return apply_optics_op(sc, op)

    if act == "explode_raw_svg":
        return explode_raw_svg_item(
            sc,
            item_id=str(op.get("id") or ""),
            mode=str(op.get("mode") or "auto"),
            max_atomic=int(op.get("max_atomic", 180)),
        )

    return None
