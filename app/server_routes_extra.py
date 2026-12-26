"""Extra HTTP route handlers for SciFigureStudio (Bioicons 2,829 catalog, project asset store,
lossless externalized scene assets, and unified benchmark/prompt state inspection)."""
from __future__ import annotations

import logging
import pathlib
from typing import Any, Dict, Optional, Tuple

from bioicons_catalog import (
    fetch_bioicon_editable,
    get_bioicon_preview_bytes,
    query_bioicons,
    resolve_preview_asset_file,
)
import re
from figure_manager import (
    delete_figure_impl, duplicate_figure_impl, import_figure_impl,
    list_trash_figures_impl, rename_figure_impl, restore_figure_impl,
)
from project_assets import (
    delete_project_asset, get_project_asset_file, get_project_asset_item,
    list_project_assets, resolve_catalog_display_name, save_project_asset,
    save_project_assets_batch,
)
from storage_guard import validate_safe_path

LOGGER = logging.getLogger("scifigure.routes_extra")


def handle_bioicons_index(rt: Any, qs: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    q = (qs.get("q") or [""])[0]
    cat = (qs.get("cat") or ["all"])[0]
    off_raw = str((qs.get("offlineOnly") or qs.get("offline_only") or [""])[0]).strip().lower()
    offline_only = off_raw in ("1", "true", "yes", "on")
    try:
        page = int((qs.get("page") or ["1"])[0])
        page_size = int((qs.get("pageSize") or ["48"])[0])
    except ValueError:
        page, page_size = 1, 48
    return 200, query_bioicons(rt.store.project_dir, q=q, cat=cat, page=page, page_size=page_size, offline_only=offline_only)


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


def handle_project_assets_list(rt: Any, qs: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
    qs = qs or {}
    scope = str((qs.get("scope") or ["project"])[0]).strip().lower() or "project"
    aid = str((qs.get("id") or [""])[0]).strip()
    if aid:
        res = get_project_asset_item(rt.store.project_dir, aid, scope=scope if scope in ("project", "personal") else "all")
        return (200 if res.get("ok") else 404), res
    q = str((qs.get("q") or [""])[0]).strip()
    return 200, list_project_assets(rt.store.project_dir, query=q, scope=scope)


def handle_project_asset_file(rt: Any, qs: Dict[str, Any]) -> Tuple[Optional[pathlib.Path], str]:
    aid = str((qs.get("id") or [""])[0]).strip()
    scope = str((qs.get("scope") or ["project"])[0]).strip().lower() or "project"
    return get_project_asset_file(rt.store.project_dir, aid, scope=scope)


handle_project_assets_file = handle_project_asset_file


def handle_project_assets_save(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    scope = str(body.get("scope") or "project").strip().lower() or "project"
    items = body.get("items")
    if isinstance(items, list) and items:
        res = save_project_assets_batch(
            rt.store.project_dir, items,
            origin=str(body.get("origin") or "ai"),
            allowed_roots=rt.store.allowed_asset_roots(),
            scope=scope,
        )
        if res.get("ok"):
            rt.hub.broadcast("project_assets_updated", {"count": res.get("savedCount", 0), "scope": res.get("scope", scope)})
            return 200, res
        return 400, res
    res = save_project_asset(rt.store.project_dir, body, allowed_roots=rt.store.allowed_asset_roots(), scope=scope)
    if res.get("ok"):
        rt.hub.broadcast("project_assets_updated", {"id": (res.get("asset") or {}).get("id", ""), "scope": res.get("scope", scope)})
        return 200, res
    return 400, res


def handle_project_assets_delete(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    aid = str(body.get("id") or "").strip()
    scope = str(body.get("scope") or "project").strip().lower() or "project"
    res = delete_project_asset(rt.store.project_dir, aid, scope=scope)
    if res.get("ok"):
        rt.hub.broadcast("project_assets_updated", {"deletedId": aid, "scope": res.get("scope", scope)})
        return 200, res
    return 404, res


def handle_save_asset_to_project(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    raw_path = str(body.get("path") or body.get("localPath") or "").strip()
    if not raw_path:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Missing asset path."}
    scope = str(body.get("scope") or "project").strip().lower() or "project"
    res = save_project_asset(
        rt.store.project_dir,
        {"sourcePath": raw_path, "name": str(body.get("title") or body.get("name") or ""), "kind": str(body.get("kind") or "photo"), "origin": str(body.get("origin") or "search"), "source": str(body.get("source") or "检索收入"), "scope": scope},
        allowed_roots=rt.store.allowed_asset_roots(),
        scope=scope,
    )
    if res.get("ok"):
        rt.hub.broadcast("project_assets_updated", {"id": (res.get("asset") or {}).get("id", ""), "scope": res.get("scope", scope)})
        return 200, res
    return 400, res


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


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return (ax < bx + bw + pad) and (ax + aw + pad > bx) and (ay < by + bh + pad) and (ay + ah + pad > by)


def _collect_existing_boxes(fig: Dict[str, Any], sc: Dict[str, Any], cw: float, ch: float) -> list[Tuple[float, float, float, float]]:
    """Collect visible non-background element bounding boxes on the active canvas."""
    boxes: list[Tuple[float, float, float, float]] = []
    geom = sc.get("geometry") if isinstance(sc.get("geometry"), dict) else {}
    blocks_cfg = sc.get("blocks") if isinstance(sc.get("blocks"), dict) else {}
    for blk in fig.get("blocks") or []:
        if not isinstance(blk, dict):
            continue
        bid = str(blk.get("id") or "")
        bc = blocks_cfg.get(bid) if isinstance(blocks_cfg.get(bid), dict) else {}
        if bc.get("hidden"):
            continue
        g = geom.get(bid) if isinstance(geom.get(bid), dict) else None
        if g and float(g.get("w") or 0) > 2 and float(g.get("h") or 0) > 2:
            bx, by, bw, bh = float(g["x"]), float(g["y"]), float(g["w"]), float(g["h"])
        elif isinstance(blk.get("bbox"), list) and len(blk["bbox"]) >= 4:
            bx, by, bw, bh = [float(v) for v in blk["bbox"][:4]]
            bx += float(bc.get("dx") or 0)
            by += float(bc.get("dy") or 0)
        else:
            continue
        if bw >= cw * 0.90 and bh >= ch * 0.90:
            continue
        boxes.append((bx, by, max(8.0, bw), max(8.0, bh)))

    for it in sc.get("addedItems") or []:
        if not isinstance(it, dict) or it.get("hidden"):
            continue
        iid = str(it.get("id") or "")
        g = geom.get(iid) if isinstance(geom.get(iid), dict) else None
        if g and float(g.get("w") or 0) > 2 and float(g.get("h") or 0) > 2:
            bx, by, bw, bh = float(g["x"]), float(g["y"]), float(g["w"]), float(g["h"])
        elif it.get("addType") == "connector":
            x1, y1 = float(it.get("x") or 0), float(it.get("y") or 0)
            x2, y2 = float(it.get("x2") or x1), float(it.get("y2") or y1)
            bx, by = min(x1, x2) - 4, min(y1, y2) - 4
            bw, bh = abs(x2 - x1) + 8, abs(y2 - y1) + 8
        else:
            bx, by = float(it.get("x") or 0), float(it.get("y") or 0)
            bw, bh = max(24.0, float(it.get("w") or 80)), max(18.0, float(it.get("h") or 40))
        if bw >= cw * 0.90 and bh >= ch * 0.90:
            continue
        boxes.append((bx, by, bw, bh))
    return boxes


def _find_free_canvas_region(
    existing_boxes: list[Tuple[float, float, float, float]],
    cw: float,
    ch: float,
    n_items: int,
) -> Tuple[float, float, float, float, float, float, bool]:
    """Find the largest non-overlapping canvas region for new auto-arranged assets.

    Returns (rx, ry, rw, rh, out_cw, out_ch, resized_canvas).
    """
    margin_x, margin_y = 28.0, 32.0
    if not existing_boxes:
        return margin_x, margin_y, max(160.0, cw - margin_x * 2.0), max(120.0, ch - margin_y * 2.0), cw, ch, False

    ux1 = min(b[0] for b in existing_boxes)
    uy1 = min(b[1] for b in existing_boxes)
    ux2 = max(b[0] + b[2] for b in existing_boxes)
    uy2 = max(b[1] + b[3] for b in existing_boxes)
    gap = 22.0

    candidates = [
        (ux2 + gap, margin_y, cw - margin_x - (ux2 + gap), ch - margin_y * 2.0),         # Right of existing
        (margin_x, uy2 + gap, cw - margin_x * 2.0, ch - margin_y - (uy2 + gap)),         # Below existing
        (margin_x, margin_y, ux1 - gap - margin_x, ch - margin_y * 2.0),                 # Left of existing
        (margin_x, margin_y, cw - margin_x * 2.0, uy1 - gap - margin_y),                 # Above existing
    ]
    # Also probe quadrant halves in case content occupies only one corner (e.g. L-shaped canvas)
    mid_x, mid_y = cw * 0.5, ch * 0.5
    candidates.extend([
        (mid_x + 12.0, margin_y, cw - margin_x - (mid_x + 12.0), mid_y - margin_y - 12.0),
        (mid_x + 12.0, mid_y + 12.0, cw - margin_x - (mid_x + 12.0), ch - margin_y - (mid_y + 12.0)),
        (margin_x, mid_y + 12.0, mid_x - margin_x - 12.0, ch - margin_y - (mid_y + 12.0)),
        (margin_x, margin_y, mid_x - margin_x - 12.0, mid_y - margin_y - 12.0),
    ])

    min_w = max(160.0, min(cw * 0.36, 120.0 * min(max(1, n_items), 3)))
    min_h = 128.0
    min_area = max(20000.0, n_items * 9000.0)
    best: Optional[Tuple[float, float, float, float]] = None
    best_area = 0.0
    for rx, ry, rw, rh in candidates:
        if rw < min_w or rh < min_h:
            continue
        if any(_boxes_overlap((rx, ry, rw, rh), eb, pad=10.0) for eb in existing_boxes):
            continue
        area = rw * rh
        if area >= min_area and area > best_area:
            best_area = area
            best = (round(rx, 1), round(ry, 1), round(rw, 1), round(rh, 1))

    if best is not None:
        return best[0], best[1], best[2], best[3], cw, ch, False

    # Existing figure occupies most of canvas: cleanly expand canvas right or down to guarantee zero overlap!
    if cw <= ch * 1.65:
        add_w = max(240.0, min(520.0, 170.0 * min(max(1, n_items), 3)))
        rx = round(max(margin_x, ux2 + gap), 1)
        new_cw = round(max(cw, rx + add_w + margin_x), 1)
        return rx, margin_y, round(new_cw - rx - margin_x, 1), round(ch - margin_y * 2.0, 1), new_cw, ch, True
    add_h = max(210.0, min(360.0, 230.0))
    ry = round(max(margin_y, uy2 + gap), 1)
    new_ch = round(max(ch, ry + add_h + margin_y), 1)
    return margin_x, ry, round(cw - margin_x * 2.0, 1), round(new_ch - ry - margin_y, 1), cw, new_ch, True


def handle_import_shortlist(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Batch-import shortlist or project assets with canvas-aware collision avoidance (1 atomic Undo step)."""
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

    auto_arrange = bool(body.get("autoArrange", False))
    arrange_mode = str(body.get("arrangeMode") or ("relayout_all" if body.get("relayoutAll") else "avoid_existing")).strip().lower()
    if arrange_mode not in ("avoid_existing", "relayout_all"):
        arrange_mode = "avoid_existing"
    create_panels = bool(body.get("createPanelsIfMissing", auto_arrange))
    add_flow_arrows = bool(body.get("addFlowArrows", False))

    existing_boxes = _collect_existing_boxes(fig, sc, cw, ch)
    has_existing_content = len(existing_boxes) > 0

    # Discover existing panel containers so targeted imports land inside empty sub-slots
    panels: Dict[str, Dict[str, Any]] = {}
    used_panel_letters: set[str] = set()
    for it in sc.get("addedItems") or []:
        if not isinstance(it, dict) or it.get("hidden"):
            continue
        is_pan = bool(it.get("isPanelContainer") or str(it.get("id") or "").startswith("add_panel_box_"))
        pkey = _norm_panel_key(it.get("panelKey") or "")
        if not pkey and is_pan:
            pkey = _norm_panel_key(it.get("label") or "")
        if is_pan and pkey:
            used_panel_letters.add(pkey)
            panels[pkey] = {
                "id": str(it.get("id") or ""),
                "x": float(it.get("x", 0)), "y": float(it.get("y", 0)),
                "w": max(48.0, float(it.get("w", 200))), "h": max(48.0, float(it.get("h", 160))),
                "placed": len(it.get("panelContentIds") or []),
            }

    ops: list[Dict[str, Any]] = []
    op_meta: list[Dict[str, Any]] = []
    relayout_move_ids: list[str] = []

    if auto_arrange and arrange_mode == "relayout_all":
        # Full-figure relayout: clear existing panels dictionary and re-grid existing movable items + new items cleanly
        panels = {}
        reg_x, reg_y, reg_w, reg_h = 28.0, 34.0, max(200.0, cw - 56.0), max(160.0, ch - 68.0)
        movable = [
            it for it in (sc.get("addedItems") or [])
            if isinstance(it, dict) and not it.get("hidden") and not it.get("locked")
            and not it.get("isPanelContainer") and it.get("addType") != "connector"
            and not str(it.get("label") or "").startswith("标号 ")
        ]
        total_slots = len(movable) + len(raw_items)
        cols_r = min(4, max(2, int(round(total_slots ** 0.5 + 0.3)))) if total_slots >= 2 else 1
        rows_r = max(1, (total_slots + cols_r - 1) // cols_r)
        cell_w = reg_w / cols_r
        cell_h = reg_h / rows_r
        for mi, mit in enumerate(movable):
            ci, ri = mi % cols_r, mi // cols_r
            mw = max(28.0, min(cell_w - 20.0, float(mit.get("w") or 120.0)))
            mh = max(24.0, min(cell_h - 20.0, float(mit.get("h") or 90.0)))
            nx = round(reg_x + ci * cell_w + (cell_w - mw) / 2.0, 1)
            ny = round(reg_y + ri * cell_h + (cell_h - mh) / 2.0, 1)
            dx_m = round(nx - float(mit.get("x") or 0), 1)
            dy_m = round(ny - float(mit.get("y") or 0), 1)
            if abs(dx_m) > 0.5 or abs(dy_m) > 0.5:
                ops.append({"op": "move", "id": str(mit["id"]), "dx": dx_m, "dy": dy_m})
                op_meta.append({"_kind": "relayout_move"})
                relayout_move_ids.append(str(mit["id"]))
        # Reserve remaining grid cells for newly imported items
        reg_slots: list[Tuple[float, float, float, float]] = []
        for ni in range(len(raw_items)):
            si = len(movable) + ni
            ci, ri = si % cols_r, si // cols_r
            reg_slots.append((reg_x + ci * cell_w, reg_y + ri * cell_h, cell_w, cell_h))
        out_cw, out_ch, canvas_resized = cw, ch, False
    else:
        reg_slots = []
        reg_x, reg_y, reg_w, reg_h, out_cw, out_ch, canvas_resized = _find_free_canvas_region(
            existing_boxes if auto_arrange else [], cw, ch, len(raw_items)
        )
        if auto_arrange and canvas_resized:
            ops.append({"op": "set_canvas", "width": out_cw, "height": out_ch})
            op_meta.append({"_kind": "set_canvas"})
            cw, ch = out_cw, out_ch

        # Synthesize balanced panels inside the non-overlapping free region when autoArrange is on and no existing panels match
        if auto_arrange and create_panels and not panels and len(raw_items) >= 2:
            explicit_keys: list[str] = []
            for entry in raw_items:
                if isinstance(entry, dict):
                    pk0 = _norm_panel_key(entry.get("target_panel") or entry.get("targetPanel") or "")
                    if pk0 and pk0 not in explicit_keys and pk0 not in used_panel_letters:
                        explicit_keys.append(pk0)
            if not explicit_keys:
                next_ord = ord("a")
                n_pan = min(6, len(raw_items))
                while len(explicit_keys) < n_pan and next_ord <= ord("z"):
                    cand_k = chr(next_ord)
                    next_ord += 1
                    if cand_k not in used_panel_letters:
                        explicit_keys.append(cand_k)
            else:
                explicit_keys.sort()
            n_p = len(explicit_keys)
            # Pick horizontal vs vertical layout to best match the free region's aspect ratio
            if reg_h > reg_w * 1.15 and n_p <= 3:
                cols_p, rows_p = 1, n_p
            else:
                cols_p = min(3, n_p) if n_p <= 3 else (2 if n_p == 4 else 3)
                rows_p = max(1, (n_p + cols_p - 1) // cols_p)
            gap_x, gap_y = 18.0, 16.0
            pw = round(max(80.0, (reg_w - gap_x * (cols_p - 1)) / cols_p), 1)
            ph = round(max(80.0, (reg_h - gap_y * (rows_p - 1)) / rows_p), 1)
            for pi, pk_new in enumerate(explicit_keys):
                ci, ri = pi % cols_p, pi // cols_p
                px = round(reg_x + ci * (pw + gap_x), 1)
                py = round(reg_y + ri * (ph + gap_y), 1)
                panels[pk_new] = {"id": "", "x": px, "y": py, "w": pw, "h": ph, "placed": 0, "autoCreated": True}
                ops.append({
                    "op": "add_shape", "shape": "roundrect", "label": f"面板 {pk_new}",
                    "x": px, "y": py, "w": pw, "h": ph, "rx": 8,
                    "fill": "#f8fafc", "fill_opacity": 0.96, "stroke": "#cbd5e1", "stroke_width": 1.1, "z_offset": -6,
                })
                op_meta.append({"_kind": "panel_box", "panelKey": pk_new})
                ops.append({
                    "op": "add_text", "text": f"({pk_new})", "label": f"标号 {pk_new}",
                    "x": round(px + 10, 1), "y": round(py + 9, 1), "font_size": 12.5, "bold": True, "color": "#1e293b", "z_offset": 8,
                })
                op_meta.append({"_kind": "panel_badge", "panelKey": pk_new})
            if add_flow_arrows and rows_p == 1 and cols_p >= 2:
                for pi in range(cols_p - 1):
                    p_left = panels[explicit_keys[pi]]
                    p_right = panels[explicit_keys[pi + 1]]
                    cy_mid = round(p_left["y"] + p_left["h"] / 2.0, 1)
                    ops.append({
                        "op": "add_connector", "style": "straight", "label": f"流向 {explicit_keys[pi]}→{explicit_keys[pi + 1]}",
                        "x1": round(p_left["x"] + p_left["w"] + 3, 1), "y1": cy_mid,
                        "x2": round(p_right["x"] - 3, 1), "y2": cy_mid,
                        "color": "#475569", "width": 1.6, "end_marker": "arrow", "z_offset": 12,
                    })
                    op_meta.append({"_kind": "flow_arrow"})
            elif add_flow_arrows and cols_p == 1 and rows_p >= 2:
                for pi in range(rows_p - 1):
                    p_top = panels[explicit_keys[pi]]
                    p_bot = panels[explicit_keys[pi + 1]]
                    cx_mid = round(p_top["x"] + p_top["w"] / 2.0, 1)
                    ops.append({
                        "op": "add_connector", "style": "straight", "label": f"流向 {explicit_keys[pi]}→{explicit_keys[pi + 1]}",
                        "x1": cx_mid, "y1": round(p_top["y"] + p_top["h"] + 3, 1),
                        "x2": cx_mid, "y2": round(p_bot["y"] - 3, 1),
                        "color": "#475569", "width": 1.6, "end_marker": "arrow", "z_offset": 12,
                    })
                    op_meta.append({"_kind": "flow_arrow"})

    # Count items per panel first (round-robin fallback when autoArrange is on and target_panel omitted)
    panel_keys_order = list(panels.keys())
    resolved_pks: list[str] = []
    panel_totals: Dict[str, int] = {}
    unassigned_total = 0
    for idx_e, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            resolved_pks.append("")
            continue
        pk = _norm_panel_key(entry.get("target_panel") or entry.get("targetPanel") or "")
        if pk and pk in panels:
            resolved_pks.append(pk)
            panel_totals[pk] = panel_totals.get(pk, 0) + 1
        elif auto_arrange and panel_keys_order:
            pk_auto = panel_keys_order[idx_e % len(panel_keys_order)]
            resolved_pks.append(pk_auto)
            panel_totals[pk_auto] = panel_totals.get(pk_auto, 0) + 1
        else:
            resolved_pks.append("")
            unassigned_total += 1

    from learning_memory import get_memory_dir
    skipped: list[Dict[str, Any]] = []
    allowed_roots = list(rt.store.allowed_asset_roots()) + [get_memory_dir() / "personal_assets"]
    unassigned_idx = 0

    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            continue
        asset_id = str(entry.get("asset_id") or entry.get("assetId") or entry.get("id") or "").strip()
        src_lib = str(entry.get("source_lib") or entry.get("sourceLib") or entry.get("kind") or "specimen").strip().lower()
        local_path = str(entry.get("local_path") or entry.get("localPath") or "").strip()
        pk = resolved_pks[idx] if idx < len(resolved_pks) else ""
        sem_key = str(entry.get("color_semantic") or entry.get("colorSemantic") or "").strip().lower()
        sem_hex = _SEMANTIC_PALETTE.get(sem_key, "")
        rec_sz = entry.get("recommended_size") or entry.get("recommendedSize") or [130, 110]
        try:
            req_w = max(28.0, min(cw * 0.85, float(rec_sz[0])))
            req_h = max(28.0, min(ch * 0.85, float(rec_sz[1])))
        except (TypeError, ValueError, IndexError):
            req_w, req_h = 130.0, 110.0

        panel_id = ""
        if reg_slots and idx < len(reg_slots):
            sx, sy, sw_c, sh_c = reg_slots[idx]
            fit_s = min((sw_c - 16.0) / max(req_w, 1.0), (sh_c - 16.0) / max(req_h, 1.0), 1.25)
            w = round(max(28.0, req_w * fit_s), 1)
            h = round(max(28.0, req_h * fit_s), 1)
            x = round(sx + (sw_c - w) / 2.0, 1)
            y = round(sy + (sh_c - h) / 2.0, 1)
        elif pk and pk in panels:
            pan = panels[pk]
            panel_id = pan["id"]
            n_in_pan = max(1, panel_totals.get(pk, 1) + (0 if pan.get("autoCreated") else pan["placed"]))
            slot_i = pan["placed"]
            pan["placed"] += 1
            pad_x, pad_top, pad_bot = 14.0, 30.0, 16.0
            inner_w = max(36.0, pan["w"] - pad_x * 2.0)
            inner_h = max(36.0, pan["h"] - pad_top - pad_bot)
            cols = min(n_in_pan, max(1, int(round(inner_w / max(req_w, 84.0))) or 1))
            rows = max(1, (n_in_pan + cols - 1) // cols)
            cell_w = inner_w / cols
            cell_h = inner_h / rows
            fit_s = min((cell_w - 8.0) / max(req_w, 1.0), (cell_h - 8.0) / max(req_h, 1.0), 1.35 if auto_arrange else 1.0)
            w = round(max(28.0, req_w * fit_s), 1)
            h = round(max(28.0, req_h * fit_s), 1)
            c_idx, r_idx = slot_i % cols, slot_i // cols
            x = round(pan["x"] + pad_x + c_idx * cell_w + (cell_w - w) / 2.0, 1)
            y = round(pan["y"] + pad_top + r_idx * cell_h + (cell_h - h) / 2.0, 1)
        else:
            cols = max(1, min(4, unassigned_total))
            rows = max(1, (max(1, unassigned_total) + cols - 1) // cols)
            cell_w = max(72.0, reg_w / cols)
            cell_h = max(68.0, reg_h / rows)
            fit_s = min((cell_w - 14.0) / max(req_w, 1.0), (cell_h - 14.0) / max(req_h, 1.0), 1.2 if auto_arrange else 1.0)
            w = round(max(28.0, req_w * fit_s), 1)
            h = round(max(28.0, req_h * fit_s), 1)
            c_idx, r_idx = unassigned_idx % cols, unassigned_idx // cols
            unassigned_idx += 1
            x = round(reg_x + c_idx * cell_w + (cell_w - w) / 2.0, 1)
            y = round(reg_y + r_idx * cell_h + (cell_h - h) / 2.0, 1)

        raw_lbl = str(entry.get("label") or entry.get("title") or entry.get("name") or "").strip()
        label = resolve_catalog_display_name(asset_id, raw_lbl or (asset_id.split("/")[-1] if asset_id else f"素材{idx + 1}"))[:26]
        is_project_asset = src_lib in ("project", "personal", "custom") or asset_id.startswith("pa_")
        op: Optional[Dict[str, Any]] = None

        # 0. Project-level asset pool lookup (pa_*)
        if is_project_asset or asset_id:
            pa_res = get_project_asset_item(rt.store.project_dir, asset_id, scope=str(entry.get("scope") or "all"))
            if pa_res.get("ok") and isinstance(pa_res.get("asset"), dict):
                pa_obj = pa_res["asset"]
                if pa_obj.get("localPath"):
                    local_path = str(pa_obj["localPath"])
                    is_project_asset = True
                if pa_obj.get("assetId") and pa_obj["assetId"] != asset_id:
                    asset_id = str(pa_obj["assetId"])
                    src_lib = str(pa_obj.get("sourceLib") or src_lib)
                label = str(pa_obj.get("name") or label)[:26]

        # 1. Existing local file path (project asset / cached search image or SVG)
        if local_path:
            ok_lp, _, rp = validate_safe_path(
                local_path, must_exist=True, expect_dir=False,
                allow_extensions={".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"},
                allowed_roots=allowed_roots,
            )
            if ok_lp and rp is not None:
                if rp.suffix.lower() == ".svg":
                    op = {"op": "add_raw_svg", "svg_file": str(rp), "x": x, "y": y, "w": w, "h": h, "keep_aspect": True, "label": label}
                    # Preserve user's multi-color project SVGs faithfully; only tint monochrome external SVGs
                    if sem_hex and not is_project_asset:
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

        # 3. Built-in specimen / bioicons_pro / lucide fallback
        if op is None and asset_id:
            op = {"op": "add_specimen", "query": asset_id, "x": x, "y": y, "w": w, "h": h, "label": label}
            if sem_hex and asset_id.startswith("lu_"):
                op["color"] = sem_hex

        if op is None:
            skipped.append({"index": idx, "asset_id": asset_id, "reason": "未找到对应本地文件或内置素材 ID"})
            continue
        ops.append(op)
        op_meta.append({"_kind": "asset", "asset_id": asset_id, "source_lib": src_lib, "target_panel": pk, "panelId": panel_id, "x": x, "y": y, "w": w, "h": h, "label": label})

    if not any(m.get("_kind") == "asset" for m in op_meta):
        return 400, {"ok": False, "code": "ERR_NOT_FOUND", "error": "清单中没有任何可导入的有效素材。", "skipped": skipped}

    n_assets = sum(1 for m in op_meta if m.get("_kind") == "asset")
    note = str(body.get("note") or (
        f"全图重排 {n_assets} 项素材" if arrange_mode == "relayout_all"
        else (f"避让已有内容并摆好 {n_assets} 项素材" if (auto_arrange and has_existing_content) else f"一键智能摆位 {n_assets} 项素材")
    ))
    res = rt.store.apply_ops(fid, ops, actor="human", entry_point="ui", note=note)
    imported: list[Dict[str, Any]] = []
    panel_links: list[Tuple[str, str, str]] = []
    created_panel_ids: Dict[str, str] = {}
    for meta_i, r_op in zip(op_meta, res.get("results") or []):
        mk = meta_i.get("_kind")
        if mk == "panel_box" and r_op.get("ok") and r_op.get("id"):
            created_panel_ids[str(meta_i["panelKey"])] = str(r_op["id"])
        elif mk == "asset":
            if r_op.get("ok") and r_op.get("id"):
                eff_pan_id = str(meta_i.get("panelId") or created_panel_ids.get(str(meta_i.get("target_panel") or ""), ""))
                imported.append({k: v for k, v in meta_i.items() if k != "_kind"} | {"id": r_op["id"], "panelId": eff_pan_id})
                if eff_pan_id or meta_i.get("target_panel"):
                    panel_links.append((str(r_op["id"]), eff_pan_id, str(meta_i.get("target_panel") or "")))
            else:
                skipped.append({"asset_id": meta_i["asset_id"], "reason": str(r_op.get("error") or "导入失败")})

    sc_final = rt.store.get_scene(fid)
    if panel_links or created_panel_ids:
        with rt.store._lock:
            sc_mut = rt.store.get_scene(fid)
            by_id = {str(it.get("id") or ""): it for it in (sc_mut.get("addedItems") or []) if isinstance(it, dict)}
            for pk_c, pid_c in created_panel_ids.items():
                p_obj = by_id.get(pid_c)
                if p_obj is not None:
                    p_obj["isPanelContainer"] = True
                    p_obj["panelKey"] = pk_c
                    p_obj["panelContentIds"] = list(p_obj.get("panelContentIds") or [])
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

    fig_after = rt.store.get_figure_meta(fid) or fig
    rt.hub.broadcast("scene_update", {"figId": fid, "actor": "human", "note": note, "scene": sc_final})
    return 200, {
        "ok": len(imported) > 0,
        "figId": fid,
        "arrangeMode": arrange_mode,
        "avoidedExisting": bool(auto_arrange and arrange_mode == "avoid_existing" and has_existing_content),
        "canvasResized": bool(canvas_resized),
        "canvasWidth": float(fig_after.get("width") or cw),
        "canvasHeight": float(fig_after.get("height") or ch),
        "importedCount": len(imported),
        "imported": imported,
        "skipped": skipped,
        "version": sc_final.get("version", 1),
        "scene": sc_final,
    }


def handle_save_template(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Save custom/built-in template with honest lastRender metrics, gate evaluation, and optional hard gate."""
    from acceptance_gate import evaluate_acceptance_gate, normalize_provenance
    payload = dict(body) if isinstance(body, dict) else {}
    fid = str(payload.get("figId") or getattr(rt, "active_fig_id", "") or "").strip()
    sc = rt.store.get_scene(fid) if fid and fid in getattr(rt.store, "scenes", {}) else {}
    sc_meta = sc.get("meta") if isinstance(sc.get("meta"), dict) else {}
    require_gate = bool(payload.get("requireGate") or payload.get("builtin"))
    last_ren = sc_meta.get("lastRender") if isinstance(sc_meta.get("lastRender"), dict) else {}
    if not last_ren and not require_gate and isinstance(payload.get("lastRender"), dict):
        last_ren = dict(payload["lastRender"])
    allow_draft = bool(payload.get("allowDraft", not require_gate))
    exc_rec = payload.get("exception") if isinstance(payload.get("exception"), dict) else None

    gate_eval: Optional[Dict[str, Any]] = None
    if last_ren:
        try:
            from guard_prefs import effective_gate_enforcement
            enf_ov = effective_gate_enforcement(builtin=bool(payload.get("builtin")))
        except ImportError:
            enf_ov = None
        gate_eval = evaluate_acceptance_gate(last_ren, exception=exc_rec, allow_draft=allow_draft, require_fixed_crop=require_gate, enforcement_override=enf_ov)
    elif require_gate:
        return 400, {"ok": False, "code": "ERR_TEMPLATE_GATE", "status": "rejected", "error": "入库门禁要求先完成渲染与质量验收（缺少 scene.meta.lastRender 指标）。", "blockingReasons": ["Missing scene.meta.lastRender metrics for hard gate verification."]}
    if require_gate and gate_eval is not None and not gate_eval.get("passed"):
        return 400, {"ok": False, "code": gate_eval.get("code") or "ERR_TEMPLATE_GATE", "status": gate_eval.get("status") or "rejected", "error": "模板未通过硬验收门禁，已阻止入库。", "gateEvaluation": gate_eval, "blockingReasons": gate_eval.get("blockingReasons") or []}

    status = str(gate_eval.get("status") or "draft_custom") if gate_eval is not None else "draft_custom"
    prev_prov = sc_meta.get("provenance") if isinstance(sc_meta.get("provenance"), dict) else {}
    payload.setdefault("provenance", normalize_provenance(prev_prov, actor="human", entry_point="ui"))
    if last_ren and not payload.get("structuralAudit") and isinstance(last_ren.get("structuralAudit"), dict):
        payload["structuralAudit"] = last_ren["structuralAudit"]
    payload["status"], payload["renderMetrics"] = status, dict(last_ren)
    payload["gateEvaluation"] = gate_eval or {"passed": False, "status": status, "reason": "未运行渲染验收，保存为个人草稿模板。"}

    res = rt.templates.save_template(payload)
    if not res.get("ok"):
        return 400, res
    tpl = res.get("template")
    if isinstance(tpl, dict):
        tpl.setdefault("status", status)
        tpl.setdefault("renderMetrics", payload["renderMetrics"])
        tpl.setdefault("gateEvaluation", payload["gateEvaluation"])
    res["status"], res["renderMetrics"], res["gateEvaluation"] = status, payload["renderMetrics"], payload["gateEvaluation"]
    if getattr(rt, "hub", None) is not None:
        rt.hub.broadcast("templates_updated", {"id": (tpl or {}).get("id", ""), "updatedAt": (tpl or {}).get("updatedAt", 0), "status": status})
    return 200, res


def handle_guards_config_get(rt: Any) -> Tuple[int, Dict[str, Any]]:
    from guard_prefs import get_guard_prefs_payload
    return 200, get_guard_prefs_payload()


def handle_guards_config_post(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    from guard_prefs import get_guard_prefs_payload, save_guard_prefs
    saved = save_guard_prefs(body if isinstance(body, dict) else {})
    payload = get_guard_prefs_payload()
    if isinstance(saved, dict) and not payload.get("config"):
        payload["config"] = saved
    if getattr(rt, "hub", None) is not None:
        rt.hub.broadcast("guards_config_updated", {"config": payload.get("config") or saved})
    return 200, payload
