"""Non-destructive figure management for SciFigureStudio:
- Soft-archive figure removal (archives scene/custom entry to editable/.studio_trash/, never destroys original SVGs)
- Persistent figure rename (works for both custom figures and original project SVGs)
- Local SVG & lossless raster (PNG/JPG/WEBP) import into the project figure gallery OR onto the active canvas
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import io
import logging
import pathlib
import re
import shutil
import sys
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image

from storage_guard import append_custom_figure, atomic_write_json, load_custom_figures, load_json_checked
from svg_sanitizer import sanitize_loaded_svg_fragment, sanitize_svg_markup

LOGGER = logging.getLogger("scifigure.figures")

ALLOWED_IMPORT_EXTS = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
MAX_IMPORT_BYTES = 25 * 1024 * 1024


def _safe_stem(name: str, fallback: str = "imported_fig") -> str:
    stem = pathlib.Path(str(name or fallback)).stem.strip()
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", stem).strip(" ._")
    return (clean or fallback)[:40]


def load_hidden_figures(scenes_dir: pathlib.Path) -> Set[str]:
    data = load_json_checked(scenes_dir / "_hidden_figures.json", [], LOGGER)
    return {str(x) for x in data} if isinstance(data, list) else set()


def save_hidden_figures(scenes_dir: pathlib.Path, hidden: Set[str]) -> None:
    atomic_write_json(scenes_dir / "_hidden_figures.json", sorted(hidden))


def load_name_overrides(scenes_dir: pathlib.Path) -> Dict[str, str]:
    data = load_json_checked(scenes_dir / "_figure_names.json", {}, LOGGER)
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def save_name_overrides(scenes_dir: pathlib.Path, overrides: Dict[str, str]) -> None:
    atomic_write_json(scenes_dir / "_figure_names.json", overrides)


def apply_figure_registry_filters(scenes_dir: pathlib.Path, figures: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    hidden = load_hidden_figures(scenes_dir)
    names = load_name_overrides(scenes_dir)
    out: List[Dict[str, Any]] = []
    for f in figures:
        if not isinstance(f, dict) or not f.get("id"):
            continue
        fid = str(f["id"])
        if fid in hidden:
            continue
        if fid in names and names[fid].strip():
            f["name"] = names[fid].strip()[:48]
        out.append(f)
    return out


def _trash_root(store: Any) -> pathlib.Path:
    d = store.project_dir / "editable" / ".studio_trash"
    d.mkdir(parents=True, exist_ok=True)
    return d


def list_trash_figures_impl(store: Any) -> Dict[str, Any]:
    root = store.project_dir / "editable" / ".studio_trash"
    if not root.is_dir():
        return {"ok": True, "count": 0, "items": []}
    items: List[Dict[str, Any]] = []
    for sub in sorted(root.iterdir(), key=lambda p: p.name, reverse=True):
        if not sub.is_dir():
            continue
        meta = load_json_checked(sub / "trash_meta.json", None, LOGGER)
        if not isinstance(meta, dict):
            cmeta = load_json_checked(sub / "custom_figure_meta.json", None, LOGGER)
            scenes = list(sub.glob("*_scene.json"))
            fid = str((cmeta or {}).get("id") or (scenes[0].name[:-11] if scenes else sub.name))
            meta = {
                "trashId": sub.name,
                "figId": fid,
                "name": str((cmeta or {}).get("name") or fid),
                "deletedAt": sub.name[:15].replace("_", " "),
                "isCustom": isinstance(cmeta, dict),
                "width": int((cmeta or {}).get("width") or 900),
                "height": int((cmeta or {}).get("height") or 540),
                "sceneFile": scenes[0].name if scenes else "",
            }
        else:
            meta = {**meta, "trashId": sub.name}
        items.append(meta)
    return {"ok": True, "count": len(items), "items": items}


def delete_figure_impl(store: Any, fig_id: str) -> Dict[str, Any]:
    fid = str(fig_id or "").strip()
    if not fid:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing figId."}
    with store._lock:
        figs = store.payload.get("figures") or []
        del_idx = next((i for i, f in enumerate(figs) if f.get("id") == fid), -1)
        if del_idx < 0:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Figure not found: {fid}"}
        target = figs[del_idx]

        # Non-destructive archive backup under editable/.studio_trash/
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:4]
        safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", fid)
        trash_id = f"{ts}_{uid}_{safe_id}"
        trash_dir = _trash_root(store) / trash_id
        trash_dir.mkdir(parents=True, exist_ok=True)

        # Ensure latest in-memory scene is flushed into trash backup
        cur_sc = store.scenes.get(fid)
        scene_file = store._scene_path(fid)
        scene_fname = ""
        if cur_sc is not None:
            scene_fname = scene_file.name
            atomic_write_json(trash_dir / scene_fname, cur_sc)
        if scene_file.is_file():
            if not scene_fname:
                scene_fname = scene_file.name
                shutil.copy2(scene_file, trash_dir / scene_fname)
            try:
                scene_file.unlink()
            except OSError as exc:
                LOGGER.warning("Could not unlink scene file %s after archive: %s", scene_file, exc)

        custom_figs = load_custom_figures(store.scenes_dir)
        is_custom = any(isinstance(c, dict) and c.get("id") == fid for c in custom_figs)
        if is_custom:
            atomic_write_json(trash_dir / "custom_figure_meta.json", target)
            kept = [c for c in custom_figs if not (isinstance(c, dict) and c.get("id") == fid)]
            atomic_write_json(store.scenes_dir / "_custom_figures.json", kept)
        else:
            # Original project SVG stays untouched on disk; hide from active studio list
            hidden = load_hidden_figures(store.scenes_dir)
            hidden.add(fid)
            save_hidden_figures(store.scenes_dir, hidden)

        atomic_write_json(trash_dir / "trash_meta.json", {
            "trashId": trash_id,
            "figId": fid,
            "name": str(target.get("name") or fid),
            "deletedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "isCustom": is_custom,
            "width": int(target.get("width") or 900),
            "height": int(target.get("height") or 540),
            "sceneFile": scene_fname,
            "deletedIndex": del_idx,
        })

        remaining = [f for f in figs if f.get("id") != fid]
        store.payload["figures"] = remaining
        store.scenes.pop(fid, None)

        if not remaining:
            fresh = store.create_blank_figure(name="新建科研画布", width=900, height=540)
            next_fid = fresh["id"]
        else:
            adj_idx = min(del_idx, len(remaining) - 1)
            next_fid = remaining[adj_idx]["id"]

        trash_count = len(list_trash_figures_impl(store).get("items") or [])
        return {
            "ok": True,
            "deletedId": fid,
            "deletedName": str(target.get("name") or fid),
            "trashId": trash_id,
            "trashCount": trash_count,
            "archivedTo": str(trash_dir),
            "figures": store.payload["figures"],
            "activeFigId": next_fid,
            "scene": store.get_scene(next_fid),
        }


def duplicate_figure_impl(store: Any, fig_id: str) -> Dict[str, Any]:
    fid = str(fig_id or "").strip()
    if not fid:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing figId."}
    with store._lock:
        figs = store.payload.get("figures") or []
        src_idx = next((i for i, f in enumerate(figs) if f.get("id") == fid), -1)
        if src_idx < 0:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Figure not found: {fid}"}
        src_fig = figs[src_idx]
        src_sc = store.get_scene(fid)
        base_name = str(src_fig.get("name") or "图稿").strip()[:38]
        copy_name = f"{base_name} 副本"[:48]
        uid = uuid.uuid4().hex[:6]

        # Copy original SVG file when figure comes from an editable SVG with blocks
        src_svg_path = pathlib.Path(str(src_fig.get("svgPath") or "")) if src_fig.get("svgPath") else None
        new_fig: Optional[Dict[str, Any]] = None
        if src_svg_path and src_svg_path.is_file():
            exporters_dir = pathlib.Path(__file__).resolve().parent / "exporters"
            if str(exporters_dir) not in sys.path:
                sys.path.insert(0, str(exporters_dir))
            import build_figure_studio as bfs
            editable_dir = store.project_dir / "editable"
            editable_dir.mkdir(parents=True, exist_ok=True)
            dst_svg = editable_dir / f"{_safe_stem(src_svg_path.stem, 'fig')}_copy_{uid}.svg"
            shutil.copy2(src_svg_path, dst_svg)
            parsed = bfs.parse_figure_svg(dst_svg, len(figs) + 1)
            if parsed:
                parsed["name"] = copy_name
                for key in ("defs", "passiveUnder", "passiveOver"):
                    if parsed.get(key):
                        parsed[key] = sanitize_loaded_svg_fragment(str(parsed[key]))
                for blk in parsed.get("blocks") or []:
                    if isinstance(blk, dict) and blk.get("svg"):
                        blk["svg"] = sanitize_loaded_svg_fragment(str(blk["svg"]))
                parsed["sourceSha256"] = hashlib.sha256(dst_svg.read_bytes()).hexdigest()[:16]
                new_fig = parsed

        if new_fig is None:
            cw = int(src_fig.get("width") or 900)
            ch = int(src_fig.get("height") or 540)
            new_fig = append_custom_figure(store.scenes_dir, name=copy_name, width=cw, height=ch)

        import copy as _copy
        cloned_sc = _copy.deepcopy(src_sc)
        cloned_sc["figId"] = new_fig["id"]
        cloned_sc["version"] = 1
        cloned_sc["checkpoints"] = []
        cloned_sc["aiHistory"] = []

        # Map original block IDs when SVG file was duplicated under a new figure index
        if src_fig.get("blocks") and new_fig.get("blocks") and len(src_fig["blocks"]) == len(new_fig["blocks"]):
            old_blocks = cloned_sc.get("blocks") or {}
            remapped: Dict[str, Any] = {}
            for ob, nb in zip(src_fig["blocks"], new_fig["blocks"]):
                if ob.get("id") in old_blocks:
                    remapped[nb["id"]] = old_blocks[ob["id"]]
            cloned_sc["blocks"] = remapped

        store.payload["figures"].insert(src_idx + 1, new_fig)
        store.scenes[new_fig["id"]] = cloned_sc
        saved = store.save_scene(new_fig["id"], cloned_sc, bump_version=False)
        return {
            "ok": True,
            "figure": new_fig,
            "figures": store.payload["figures"],
            "activeFigId": new_fig["id"],
            "scene": saved,
        }


def restore_figure_impl(store: Any, trash_id: str) -> Dict[str, Any]:
    tid = pathlib.Path(str(trash_id or "").strip()).name
    if not tid or tid in (".", ".."):
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing trashId."}
    with store._lock:
        tdir = (store.project_dir / "editable" / ".studio_trash" / tid).resolve()
        troot = (store.project_dir / "editable" / ".studio_trash").resolve()
        if tdir.parent != troot or not tdir.is_dir():
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": "回收站中未找到该图稿。"}

        meta = load_json_checked(tdir / "trash_meta.json", {}, LOGGER) or {}
        cmeta = load_json_checked(tdir / "custom_figure_meta.json", None, LOGGER)
        fid = str(meta.get("figId") or (cmeta or {}).get("id") or "").strip()
        is_custom = bool(meta.get("isCustom")) or isinstance(cmeta, dict)
        scene_fname = str(meta.get("sceneFile") or "")
        scene_src = (tdir / scene_fname) if scene_fname and (tdir / scene_fname).is_file() else next(iter(tdir.glob("*_scene.json")), None)
        archived_sc = load_json_checked(scene_src, None, LOGGER) if scene_src else None

        existing_ids = {f.get("id") for f in (store.payload.get("figures") or [])}
        restored_fig: Optional[Dict[str, Any]] = None

        if is_custom and isinstance(cmeta, dict):
            if not fid or fid in existing_ids:
                fid = f"fig_blank_{uuid.uuid4().hex[:6]}"
                cmeta = {**cmeta, "id": fid}
            custom_figs = load_custom_figures(store.scenes_dir)
            if not any(isinstance(c, dict) and c.get("id") == fid for c in custom_figs):
                custom_figs.append(cmeta)
                atomic_write_json(store.scenes_dir / "_custom_figures.json", custom_figs)
            restored_fig = cmeta
        else:
            hidden = load_hidden_figures(store.scenes_dir)
            if fid in hidden:
                hidden.discard(fid)
                save_hidden_figures(store.scenes_dir, hidden)
            # Re-parse project figures to recover the original SVG figure cleanly
            exporters_dir = pathlib.Path(__file__).resolve().parent / "exporters"
            if str(exporters_dir) not in sys.path:
                sys.path.insert(0, str(exporters_dir))
            import build_figure_studio as bfs
            fresh_payload = bfs.build_payload(store.project_dir)
            cand = next((f for f in (fresh_payload.get("figures") or []) if f.get("id") == fid), None)
            if cand:
                for key in ("defs", "passiveUnder", "passiveOver"):
                    if cand.get(key):
                        cand[key] = sanitize_loaded_svg_fragment(str(cand[key]))
                for blk in cand.get("blocks") or []:
                    if isinstance(blk, dict) and blk.get("svg"):
                        blk["svg"] = sanitize_loaded_svg_fragment(str(blk["svg"]))
                names = load_name_overrides(store.scenes_dir)
                if fid in names and names[fid].strip():
                    cand["name"] = names[fid].strip()[:48]
                restored_fig = cand
            elif isinstance(archived_sc, dict):
                restored_fig = append_custom_figure(
                    store.scenes_dir,
                    name=str(meta.get("name") or fid or "恢复图稿"),
                    width=int(meta.get("width") or 900),
                    height=int(meta.get("height") or 540),
                )
                fid = restored_fig["id"]

        if not restored_fig:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": "原图稿文件已不存在，无法恢复。"}

        ins_idx = int(meta.get("deletedIndex") or len(store.payload.get("figures") or []))
        figs = store.payload.setdefault("figures", [])
        if restored_fig["id"] not in existing_ids:
            figs.insert(max(0, min(ins_idx, len(figs))), restored_fig)

        if isinstance(archived_sc, dict):
            archived_sc["figId"] = restored_fig["id"]
            store.scenes[restored_fig["id"]] = archived_sc
            saved_sc = store.save_scene(restored_fig["id"], archived_sc, bump_version=False)
        else:
            store.scenes[restored_fig["id"]] = store._load_scene(restored_fig["id"])
            saved_sc = store.get_scene(restored_fig["id"])

        shutil.rmtree(tdir, ignore_errors=True)
        trash_count = len(list_trash_figures_impl(store).get("items") or [])
        return {
            "ok": True,
            "figId": restored_fig["id"],
            "figure": restored_fig,
            "figures": store.payload["figures"],
            "activeFigId": restored_fig["id"],
            "scene": saved_sc,
            "trashCount": trash_count,
        }


def rename_figure_impl(store: Any, fig_id: str, new_name: str) -> Dict[str, Any]:
    fid = str(fig_id or "").strip()
    clean = str(new_name or "").strip()[:48]
    if not fid or not clean:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Figure ID and non-empty name required."}
    with store._lock:
        target = store.get_figure_meta(fid)
        if not target:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Figure not found: {fid}"}
        target["name"] = clean

        custom_figs = load_custom_figures(store.scenes_dir)
        updated_custom = False
        for c in custom_figs:
            if isinstance(c, dict) and c.get("id") == fid:
                c["name"] = clean
                updated_custom = True
        if updated_custom:
            atomic_write_json(store.scenes_dir / "_custom_figures.json", custom_figs)
        else:
            names = load_name_overrides(store.scenes_dir)
            names[fid] = clean
            save_name_overrides(store.scenes_dir, names)
        return {"ok": True, "figId": fid, "name": clean}


def _extract_svg_viewbox_dims(svg_text: str) -> Tuple[str, float, float]:
    m_vb = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', svg_text, flags=re.I)
    if m_vb:
        parts = [float(x) for x in re.split(r"[\s,]+", m_vb.group(1).strip()) if x]
        if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
            return m_vb.group(1).strip(), parts[2], parts[3]
    mw = re.search(r'\bwidth\s*=\s*["\']([\d.]+)', svg_text, flags=re.I)
    mh = re.search(r'\bheight\s*=\s*["\']([\d.]+)', svg_text, flags=re.I)
    w = float(mw.group(1)) if mw else 900.0
    h = float(mh.group(1)) if mh else 540.0
    return f"0 0 {w:g} {h:g}", max(w, 16.0), max(h, 16.0)


def _strip_outer_svg(svg_text: str) -> str:
    txt = re.sub(r"<\?xml[^>]*\?>", "", svg_text, flags=re.I)
    txt = re.sub(r"<!DOCTYPE[^>]*>", "", txt, flags=re.I).strip()
    m_open = re.search(r"<svg\b[^>]*>", txt, flags=re.I)
    if m_open:
        txt = txt[m_open.end():]
    txt = re.sub(r"</svg>\s*$", "", txt, flags=re.I).strip()
    return txt


def import_figure_impl(
    store: Any,
    file_name: str,
    base64_data: str,
    mode: str = "figure",
    target_fig_id: str = "",
) -> Dict[str, Any]:
    raw_name = str(file_name or "imported.png").strip()
    ext = pathlib.Path(raw_name).suffix.lower()
    if ext not in ALLOWED_IMPORT_EXTS:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"仅支持导入 SVG / PNG / JPG / WEBP 文件（当前：{ext or '无后缀'}）"}
    b64 = str(base64_data or "")
    if "," in b64 and b64.lstrip().lower().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(b64)
    except (ValueError, TypeError):
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "文件解码失败，请重新选择文件。"}
    if not raw_bytes or len(raw_bytes) > MAX_IMPORT_BYTES:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "文件为空或超过 25 MB 限制。"}

    stem = _safe_stem(raw_name, "导入图稿")
    uid = uuid.uuid4().hex[:6]
    assets_dir = store.project_dir / "editable" / "project_assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Mode 1: Insert directly onto an existing canvas (drag-and-drop or "导入到当前画布")
    if mode == "canvas":
        fid = str(target_fig_id or "").strip()
        fig = store.get_figure_meta(fid)
        if not fig:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Target figure not found: {fid}"}
        cw, ch = float(fig.get("width") or 900), float(fig.get("height") or 540)
        if ext == ".svg":
            svg_txt = raw_bytes.decode("utf-8", errors="replace")
            vb, sw, sh = _extract_svg_viewbox_dims(svg_txt)
            ok_s, clean_s = sanitize_svg_markup(svg_txt, allow_image=True)
            if not ok_s:
                return {"ok": False, "code": "ERR_BAD_REQUEST", "error": clean_s}
            fit = min((cw * 0.58) / max(sw, 1), (ch * 0.58) / max(sh, 1), 1.0)
            tw, th = max(48, round(sw * fit)), max(48, round(sh * fit))
            inner = _strip_outer_svg(clean_s)
            scoped = re.sub(r'\bid="([^"]+)"', rf'id="imp_{uid}_\1"', inner)
            scoped = re.sub(r'url\(#([^)]+)\)', rf'url(#imp_{uid}_\1)', scoped)
            sc = store.get_scene(fid)
            nid = f"add_imp_svg_{uid}"
            sc.setdefault("addedItems", []).append({
                "id": nid, "isAdded": True, "addType": "raw_svg", "kind": "asset",
                "label": stem[:24], "rawViewBox": vb, "svgMarkup": scoped,
                "origX": round((cw - tw) / 2, 1), "origY": round((ch - th) / 2, 1),
                "origW": tw, "origH": th,
                "x": round((cw - tw) / 2, 1), "y": round((ch - th) / 2, 1),
                "w": tw, "h": th, "scale": 1, "rotate": 0, "zOffset": 14, "locked": False,
            })
            saved = store.save_scene(fid, sc, bump_version=True)
            return {"ok": True, "mode": "canvas", "figId": fid, "itemId": nid, "scene": saved}
        # Raster lossless insert onto canvas
        saved_path = assets_dir / f"imp_{uid}_{stem}{ext}"
        saved_path.write_bytes(raw_bytes)
        try:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                nw, nh = im.size
        except OSError as exc:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"图片无法解析：{exc}"}
        fit = min((cw * 0.65) / max(nw, 1), (ch * 0.65) / max(nh, 1), 1.0)
        tw, th = max(64, round(nw * fit)), max(64, round(nh * fit))
        res = store.apply_ops(
            fid,
            [{
                "op": "add_image", "label": stem[:24], "path": str(saved_path),
                "x": round((cw - tw) / 2, 1), "y": round((ch - th) / 2, 1),
                "w": tw, "h": th, "clip_shape": "none", "rx": 0, "frame_border": False,
            }],
            actor="human", entry_point="ui", note=f"导入本地图片 {stem}",
        )
        item_id = (res.get("results") or [{}])[0].get("id", "")
        return {"ok": bool(res.get("ok")), "mode": "canvas", "figId": fid, "itemId": item_id, "scene": store.get_scene(fid)}

    # Mode 2: Import as a new editable figure slide in the left sidebar
    if ext == ".svg":
        svg_txt = raw_bytes.decode("utf-8", errors="replace")
        vb, sw, sh = _extract_svg_viewbox_dims(svg_txt)
        ok_s, clean_s = sanitize_svg_markup(svg_txt, allow_image=True)
        if not ok_s:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": clean_s}
        editable_dir = store.project_dir / "editable"
        editable_dir.mkdir(parents=True, exist_ok=True)
        out_svg = editable_dir / f"{stem}_{uid}.svg"
        full_svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{vb}" width="{sw:g}" height="{sh:g}">{clean_s}</svg>'
        out_svg.write_text(full_svg, encoding="utf-8")

        exporters_dir = pathlib.Path(__file__).resolve().parent / "exporters"
        if str(exporters_dir) not in sys.path:
            sys.path.insert(0, str(exporters_dir))
        import build_figure_studio as bfs

        with store._lock:
            idx = len(store.payload.get("figures") or []) + 1
            parsed = bfs.parse_figure_svg(out_svg, idx)
            if parsed and parsed.get("blocks"):
                parsed["name"] = stem
                for key in ("defs", "passiveUnder", "passiveOver"):
                    if parsed.get(key):
                        parsed[key] = sanitize_loaded_svg_fragment(str(parsed[key]))
                for blk in parsed.get("blocks") or []:
                    if isinstance(blk, dict) and blk.get("svg"):
                        blk["svg"] = sanitize_loaded_svg_fragment(str(blk["svg"]))
                parsed["sourceSha256"] = hashlib.sha256(out_svg.read_bytes()).hexdigest()[:16]
                store.payload.setdefault("figures", []).append(parsed)
                store.scenes[parsed["id"]] = store._load_scene(parsed["id"])
                return {"ok": True, "mode": "figure", "figure": parsed, "scene": store.get_scene(parsed["id"])}
            # Fallback if SVG had no top-level block groups: wrap into a custom figure with editable raw_svg
            cw = max(360, min(1600, int(round(sw))))
            ch = max(260, min(1600, int(round(sh))))
            fig = append_custom_figure(store.scenes_dir, name=stem, width=cw, height=ch)
            store.payload.setdefault("figures", []).append(fig)
            sc = store._load_scene(fig["id"])
            inner = _strip_outer_svg(clean_s)
            sc.setdefault("addedItems", []).append({
                "id": f"add_imp_svg_{uid}", "isAdded": True, "addType": "raw_svg", "kind": "asset",
                "label": stem[:24], "rawViewBox": vb, "svgMarkup": inner,
                "origX": 0, "origY": 0, "origW": cw, "origH": ch,
                "x": 0, "y": 0, "w": cw, "h": ch, "scale": 1, "rotate": 0, "zOffset": 4, "locked": False,
            })
            saved = store.save_scene(fig["id"], sc, bump_version=True)
            return {"ok": True, "mode": "figure", "figure": fig, "scene": saved}

    # Raster image imported as a new figure slide (100% lossless bytes, native aspect ratio!)
    saved_path = assets_dir / f"imp_{uid}_{stem}{ext}"
    saved_path.write_bytes(raw_bytes)
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            nw, nh = im.size
    except OSError as exc:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"图片无法解析：{exc}"}
    max_w, max_h = 1080.0, 760.0
    scale = min(max_w / max(nw, 1), max_h / max(nh, 1), 1.0)
    if nw * scale < 420 and nh * scale < 320:
        scale = min(640.0 / max(nw, 1), 480.0 / max(nh, 1))
    cw = max(320, min(2000, int(round(nw * scale))))
    ch = max(240, min(1800, int(round(nh * scale))))
    with store._lock:
        fig = append_custom_figure(store.scenes_dir, name=stem, width=cw, height=ch)
        store.payload.setdefault("figures", []).append(fig)
        store.scenes[fig["id"]] = store._load_scene(fig["id"])
        store.apply_ops(
            fig["id"],
            [{
                "op": "add_image", "label": stem[:24], "path": str(saved_path),
                "x": 0, "y": 0, "w": cw, "h": ch, "clip_shape": "none", "rx": 0, "frame_border": False,
            }],
            actor="human", entry_point="ui", note=f"导入图稿 {stem}",
        )
        return {"ok": True, "mode": "figure", "figure": fig, "scene": store.get_scene(fig["id"])}
