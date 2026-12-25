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
    raw_path = (qs.get("path") or [""])[0]
    return resolve_preview_asset_file(rt.store.project_dir, raw_path)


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
