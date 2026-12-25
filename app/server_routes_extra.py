"""Extra HTTP route handlers for SciFigureStudio (Bioicons 2,829 catalog, project asset store,
lossless externalized scene assets, and unified benchmark/prompt state inspection)."""
from __future__ import annotations

import logging
import pathlib
from typing import Any, Dict, Optional, Tuple

from bioicons_catalog import (
    fetch_bioicon_editable,
    get_bioicon_preview_bytes,
    list_project_saved_assets,
    query_bioicons,
    resolve_preview_asset_file,
    save_asset_to_project,
)
import re
from figure_manager import (
    delete_figure_impl, duplicate_figure_impl, import_figure_impl,
    list_trash_figures_impl, rename_figure_impl, restore_figure_impl,
)
from storage_guard import validate_safe_path

LOGGER = logging.getLogger("scifigure.routes_extra")


def handle_bioicons_index(rt: Any, qs: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    q = (qs.get("q") or [""])[0]
    cat = (qs.get("cat") or ["all"])[0]
    try:
        page = int((qs.get("page") or ["1"])[0])
        page_size = int((qs.get("pageSize") or ["48"])[0])
    except ValueError:
        page, page_size = 1, 48
    return 200, query_bioicons(rt.store.project_dir, q=q, cat=cat, page=page, page_size=page_size)


def handle_bioicons_preview(rt: Any, qs: Dict[str, Any]) -> Tuple[int, Optional[bytes], str]:
    icon_id = (qs.get("id") or [""])[0]
    raw, err = get_bioicon_preview_bytes(rt.store.project_dir, icon_id)
    if not raw:
        return 404, None, err or "Bioicon preview not found."
    return 200, raw, "image/svg+xml"


def handle_bioicons_fetch(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    icon_id = str(body.get("id") or "").strip()
    save_proj = bool(body.get("saveToProject", True))
    res = fetch_bioicon_editable(rt.store.project_dir, icon_id, save_to_project=save_proj)
    return (200 if res.get("ok") else 404), res


def handle_project_assets_list(rt: Any) -> Tuple[int, Dict[str, Any]]:
    return 200, list_project_saved_assets(rt.store.project_dir)


def handle_save_asset_to_project(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    raw_path = str(body.get("path") or body.get("localPath") or "").strip()
    if not raw_path:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing asset path."}
    res = save_asset_to_project(
        rt.store.project_dir,
        raw_path,
        title=str(body.get("title") or ""),
        kind=str(body.get("kind") or "photo"),
        source=str(body.get("source") or "Online Asset"),
        license_str=str(body.get("license") or "Open"),
        allowed_roots=rt.store.allowed_asset_roots(),
    )
    return (200 if res.get("ok") else 400), res


def handle_asset_preview_file(rt: Any, qs: Dict[str, Any]) -> Tuple[Optional[pathlib.Path], str]:
    spec_id = str((qs.get("specimenId") or [""])[0]).strip()
    if spec_id:
        import hashlib
        from scene_ops_extra import _load_bioicons, _load_lucide, _load_specimens
        ql = spec_id.lower()
        hit = next((s for s in _load_specimens() if str(s.get("id", "")).lower() == ql), None)
        if hit:
            raw_s = str(hit.get("svg") or hit.get("b") or "").replace("__P__", "spv_")
            vb = str(hit.get("vb") or hit.get("viewBox") or "0 0 100 100")
            svg_out = raw_s if raw_s.lstrip().lower().startswith("<svg") else f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{raw_s}</svg>'
        else:
            bh = next((b for b in _load_bioicons() if str(b.get("id", "")).lower() == ql), None)
            if bh and bh.get("b"):
                svg_out = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{bh.get("vb") or "0 0 100 100"}">{bh["b"]}</svg>'
            else:
                lh = next((l for l in _load_lucide() if str(l.get("id", "")).lower() == ql), None)
                svg_out = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#264873" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{lh["p"]}</svg>' if (lh and lh.get("p")) else ""
        if svg_out:
            pdir = rt.store.project_dir / "drafts" / "ai_search_cache" / "spec_prev"
            pdir.mkdir(parents=True, exist_ok=True)
            pf = pdir / f"sp_{hashlib.sha1(ql.encode('utf-8')).hexdigest()[:12]}.svg"
            if not pf.exists():
                pf.write_text(svg_out, encoding="utf-8")
            return pf, "image/svg+xml"
        return None, ""
    raw_path = (qs.get("path") or [""])[0]
    rp, mime = resolve_preview_asset_file(rt.store.project_dir, raw_path)
    if rp is not None and mime == "image/svg+xml":
        try:
            txt = rp.read_text(encoding="utf-8", errors="replace")
            if "inkscape:" in txt or "sodipodi:" in txt or "xmlns=" not in txt[:220]:
                import hashlib
                from svg_sanitizer import sanitize_svg_markup
                vb_m = re.search(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', txt[:1200], flags=re.I)
                vb = vb_m.group(1) if vb_m else "0 0 100 100"
                ok_s, clean_inner = sanitize_svg_markup(txt, allow_image=True)
                if ok_s:
                    pdir = rt.store.project_dir / "drafts" / "ai_search_cache" / "spec_prev"
                    pdir.mkdir(parents=True, exist_ok=True)
                    pf = pdir / f"clean_{hashlib.sha1(str(rp).encode('utf-8')).hexdigest()[:12]}.svg"
                    pf.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{clean_inner}</svg>', encoding="utf-8")
                    return pf, "image/svg+xml"
        except OSError as exc:
            LOGGER.debug("SVG preview clean skipped: %s", exc)
    return rp, mime


def handle_studio_asset_file(rt: Any, qs: Dict[str, Any]) -> Tuple[Optional[pathlib.Path], str]:
    """Serve externalized lossless project assets stored under editable/.studio_assets/."""
    name = pathlib.Path(str((qs.get("name") or [""])[0])).name
    if not name:
        return None, ""
    assets_dir = (rt.store.project_dir / "editable" / ".studio_assets").resolve()
    ok_p, _, rp = validate_safe_path(
        assets_dir / name, must_exist=True, expect_dir=False,
        allow_extensions={".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".tif", ".tiff"},
        allowed_roots=[assets_dir],
    )
    if not ok_p or rp is None:
        return None, ""
    mime = {
        ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
        ".tif": "image/tiff", ".tiff": "image/tiff",
    }.get(rp.suffix.lower(), "application/octet-stream")
    return rp, mime


def handle_figure_delete(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    fid = str(body.get("figId") or "").strip()
    res = delete_figure_impl(rt.store, fid)
    if res.get("ok"):
        rt.active_fig_id = res["activeFigId"]
        rt.hub.broadcast("project_changed", {"projectDir": str(rt.store.project_dir), "activeFigId": rt.active_fig_id})
        return 200, res
    return (404 if res.get("code") == "ERR_NOT_FOUND" else 400), res


def handle_figure_duplicate(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    res = duplicate_figure_impl(rt.store, str(body.get("figId") or ""))
    if res.get("ok"):
        rt.active_fig_id = res["activeFigId"]
        rt.hub.broadcast("project_changed", {"projectDir": str(rt.store.project_dir), "activeFigId": rt.active_fig_id})
        return 200, res
    return (404 if res.get("code") == "ERR_NOT_FOUND" else 400), res


def handle_figure_trash_list(rt: Any) -> Tuple[int, Dict[str, Any]]:
    return 200, list_trash_figures_impl(rt.store)


def handle_figure_restore(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    res = restore_figure_impl(rt.store, str(body.get("trashId") or ""))
    if res.get("ok"):
        rt.active_fig_id = res["activeFigId"]
        rt.hub.broadcast("project_changed", {"projectDir": str(rt.store.project_dir), "activeFigId": rt.active_fig_id})
        return 200, res
    return (404 if res.get("code") == "ERR_NOT_FOUND" else 400), res


def handle_figure_rename(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    res = rename_figure_impl(rt.store, str(body.get("figId") or ""), str(body.get("name") or ""))
    if res.get("ok"):
        rt.hub.broadcast("project_changed", {"projectDir": str(rt.store.project_dir), "activeFigId": rt.active_fig_id})
        return 200, res
    return (404 if res.get("code") == "ERR_NOT_FOUND" else 400), res


def handle_figure_import(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    mode = str(body.get("mode") or "figure").strip().lower()
    target_fid = str(body.get("figId") or rt.active_fig_id).strip()
    res = import_figure_impl(
        rt.store,
        file_name=str(body.get("fileName") or ""),
        base64_data=str(body.get("base64Data") or ""),
        mode="canvas" if mode == "canvas" else "figure",
        target_fig_id=target_fid,
    )
    if res.get("ok"):
        if res.get("mode") == "figure" and isinstance(res.get("figure"), dict):
            rt.active_fig_id = res["figure"]["id"]
            rt.hub.broadcast("project_changed", {"projectDir": str(rt.store.project_dir), "activeFigId": rt.active_fig_id})
        elif res.get("mode") == "canvas":
            rt.hub.broadcast("scene_update", {"figId": target_fid, "actor": "human", "note": "导入本地素材", "scene": res.get("scene")})
        return 200, res
    return 400, res


_SEMANTIC_PALETTE = {
    "primary": "#264873",
    "secondary": "#2D7268",
    "neutral": "#475569",
    "accent": "#C05A3A",
}


def _norm_panel_key(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if not s:
        return ""
    s = re.sub(r"^(?:panel|面板|子图)[\s_\-:：]*", "", s)
    return s.strip("()[] ")


def handle_import_shortlist(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Batch-import stage='retrieve' Direct Import JSON shortlist into target panels in 1 atomic Undo step."""
    fid = str(body.get("figId") or rt.active_fig_id).strip()
    fig = rt.store.get_figure_meta(fid)
    if not fig:
        return 404, {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown figId: {fid}"}
    raw_items = body.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "items must be a non-empty list."}
    raw_items = raw_items[:32]

    cw = max(320.0, float(fig.get("width") or 900.0))
    ch = max(240.0, float(fig.get("height") or 540.0))
    sc = rt.store.get_scene(fid)

    # Discover existing panel containers so shortlisted assets land directly inside their target_panel
    panels: Dict[str, Dict[str, Any]] = {}
    for it in sc.get("addedItems") or []:
        if not isinstance(it, dict) or it.get("hidden"):
            continue
        is_pan = bool(it.get("isPanelContainer") or str(it.get("id") or "").startswith("add_panel_box_"))
        pkey = _norm_panel_key(it.get("panelKey") or "")
        if not pkey and is_pan:
            pkey = _norm_panel_key(it.get("label") or "")
        if is_pan and pkey:
            panels[pkey] = {
                "id": str(it.get("id") or ""),
                "x": float(it.get("x", 0)), "y": float(it.get("y", 0)),
                "w": max(48.0, float(it.get("w", 200))), "h": max(48.0, float(it.get("h", 160))),
                "placed": 0,
            }

    # Count items per panel first so multiple imports into one panel lay out cleanly side-by-side
    panel_totals: Dict[str, int] = {}
    unassigned_total = 0
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        pk = _norm_panel_key(entry.get("target_panel") or entry.get("targetPanel") or "")
        if pk and pk in panels:
            panel_totals[pk] = panel_totals.get(pk, 0) + 1
        else:
            unassigned_total += 1

    ops: list[Dict[str, Any]] = []
    op_meta: list[Dict[str, Any]] = []
    skipped: list[Dict[str, Any]] = []
    allowed_roots = rt.store.allowed_asset_roots()
    unassigned_idx = 0

    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            continue
        asset_id = str(entry.get("asset_id") or entry.get("assetId") or entry.get("id") or "").strip()
        src_lib = str(entry.get("source_lib") or entry.get("sourceLib") or entry.get("kind") or "specimen").strip().lower()
        local_path = str(entry.get("local_path") or entry.get("localPath") or "").strip()
        pk = _norm_panel_key(entry.get("target_panel") or entry.get("targetPanel") or "")
        sem_key = str(entry.get("color_semantic") or entry.get("colorSemantic") or "").strip().lower()
        sem_hex = _SEMANTIC_PALETTE.get(sem_key, "")
        rec_sz = entry.get("recommended_size") or entry.get("recommendedSize") or [110, 96]
        try:
            req_w = max(28.0, min(cw * 0.85, float(rec_sz[0])))
            req_h = max(28.0, min(ch * 0.85, float(rec_sz[1])))
        except (TypeError, ValueError, IndexError):
            req_w, req_h = 110.0, 96.0

        panel_id = ""
        if pk and pk in panels:
            pan = panels[pk]
            panel_id = pan["id"]
            n_in_pan = max(1, panel_totals.get(pk, 1))
            slot_i = pan["placed"]
            pan["placed"] += 1
            pad_x, pad_top, pad_bot = 14.0, 26.0, 12.0
            inner_w = max(36.0, pan["w"] - pad_x * 2.0)
            inner_h = max(36.0, pan["h"] - pad_top - pad_bot)
            cols = min(n_in_pan, max(1, int(round(inner_w / max(req_w, 84.0))) or 1))
            rows = max(1, (n_in_pan + cols - 1) // cols)
            cell_w = inner_w / cols
            cell_h = inner_h / rows
            fit_s = min((cell_w - 8.0) / max(req_w, 1.0), (cell_h - 8.0) / max(req_h, 1.0), 1.0)
            w = round(max(24.0, req_w * fit_s), 1)
            h = round(max(24.0, req_h * fit_s), 1)
            c_idx, r_idx = slot_i % cols, slot_i // cols
            x = round(pan["x"] + pad_x + c_idx * cell_w + (cell_w - w) / 2.0, 1)
            y = round(pan["y"] + pad_top + r_idx * cell_h + (cell_h - h) / 2.0, 1)
        else:
            cols = max(1, min(4, unassigned_total))
            rows = max(1, (max(1, unassigned_total) + cols - 1) // cols)
            pad = 32.0
            cell_w = max(80.0, (cw - pad * 2.0) / cols)
            cell_h = max(72.0, (ch - pad * 2.0) / rows)
            fit_s = min((cell_w - 16.0) / max(req_w, 1.0), (cell_h - 16.0) / max(req_h, 1.0), 1.0)
            w = round(max(28.0, req_w * fit_s), 1)
            h = round(max(28.0, req_h * fit_s), 1)
            c_idx, r_idx = unassigned_idx % cols, unassigned_idx // cols
            unassigned_idx += 1
            x = round(pad + c_idx * cell_w + (cell_w - w) / 2.0, 1)
            y = round(pad + r_idx * cell_h + (cell_h - h) / 2.0, 1)

        label = str(entry.get("label") or entry.get("title") or asset_id.split("/")[-1] or f"素材{idx + 1}")[:26]
        op: Optional[Dict[str, Any]] = None

        # 1. Existing local file path (cached search photo/map_tile/svg)
        if local_path:
            ok_lp, _, rp = validate_safe_path(
                local_path, must_exist=True, expect_dir=False,
                allow_extensions={".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"},
                allowed_roots=allowed_roots,
            )
            if ok_lp and rp is not None:
                if rp.suffix.lower() == ".svg":
                    op = {"op": "add_raw_svg", "svg_file": str(rp), "x": x, "y": y, "w": w, "h": h, "keep_aspect": True, "label": label}
                    if sem_hex:
                        op["color"] = sem_hex
                else:
                    op = {"op": "add_image", "path": str(rp), "x": x, "y": y, "w": w, "h": h, "fit": "contain", "label": label}

        # 2. Bioicons 2,829 full catalog lookup
        if op is None and (src_lib in ("bioicons", "sci_vector") or asset_id.startswith("biofull:")):
            bio_id = asset_id if asset_id.startswith("biofull:") else (local_path if local_path.startswith("biofull:") else "")
            if not bio_id and asset_id:
                qres = query_bioicons(rt.store.project_dir, q=asset_id, page=1, page_size=1)
                if qres.get("items"):
                    bio_id = str(qres["items"][0].get("id") or "")
            if bio_id:
                fetched = fetch_bioicon_editable(rt.store.project_dir, bio_id, save_to_project=True)
                if fetched.get("ok") and fetched.get("svgMarkup"):
                    op = {
                        "op": "add_raw_svg",
                        "svg_markup": fetched["svgMarkup"],
                        "raw_viewbox": fetched.get("viewBox") or "0 0 100 100",
                        "x": x, "y": y, "w": w, "h": h, "keep_aspect": True,
                        "label": str(fetched.get("name") or label)[:26],
                    }
                    if sem_hex:
                        op["color"] = sem_hex

        # 3. Built-in specimen / bioicons_pro / lucide / photos_cc0 fallback
        if op is None and asset_id:
            op = {"op": "add_specimen", "query": asset_id, "x": x, "y": y, "w": w, "h": h, "label": label}
            if sem_hex:
                op["color"] = sem_hex

        if op is None:
            skipped.append({"index": idx, "asset_id": asset_id, "reason": "未找到对应本地文件或内置素材 ID"})
            continue
        ops.append(op)
        op_meta.append({"asset_id": asset_id, "source_lib": src_lib, "target_panel": pk, "panelId": panel_id, "x": x, "y": y, "w": w, "h": h, "label": label})

    if not ops:
        return 400, {"ok": False, "code": "ERR_NOT_FOUND", "error": "清单中没有任何可导入的有效素材。", "skipped": skipped}

    note = str(body.get("note") or f"批量导入 {len(ops)} 项 AI 候选素材")
    res = rt.store.apply_ops(fid, ops, actor="human", entry_point="ui", note=note)
    imported: list[Dict[str, Any]] = []
    panel_links: list[Tuple[str, str, str]] = []
    for meta_i, r_op in zip(op_meta, res.get("results") or []):
        if r_op.get("ok") and r_op.get("id"):
            imported.append({**meta_i, "id": r_op["id"]})
            if meta_i.get("panelId") or meta_i.get("target_panel"):
                panel_links.append((str(r_op["id"]), str(meta_i.get("panelId") or ""), str(meta_i.get("target_panel") or "")))
        else:
            skipped.append({"asset_id": meta_i["asset_id"], "reason": str(r_op.get("error") or "导入失败")})

    sc_final = rt.store.get_scene(fid)
    if panel_links:
        with rt.store._lock:
            sc_mut = rt.store.get_scene(fid)
            by_id = {str(it.get("id") or ""): it for it in (sc_mut.get("addedItems") or []) if isinstance(it, dict)}
            for item_id, pan_id, pkey in panel_links:
                it_obj = by_id.get(item_id)
                if it_obj is not None:
                    if pkey:
                        it_obj["targetPanel"] = pkey
                    if pan_id:
                        it_obj["panelId"] = pan_id
                        pan_obj = by_id.get(pan_id)
                        if pan_obj is not None:
                            cids = list(pan_obj.get("panelContentIds") or [])
                            if item_id not in cids:
                                cids.append(item_id)
                                pan_obj["panelContentIds"] = cids
            sc_final = rt.store.save_scene(fid, sc_mut, bump_version=False)

    rt.hub.broadcast("scene_update", {"figId": fid, "actor": "human", "note": note, "scene": sc_final})
    return 200, {
        "ok": len(imported) > 0,
        "figId": fid,
        "importedCount": len(imported),
        "imported": imported,
        "skipped": skipped,
        "version": sc_final.get("version", 1),
        "scene": sc_final,
    }
