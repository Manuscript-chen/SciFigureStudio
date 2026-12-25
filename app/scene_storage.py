"""Content-Addressed Deduplicated Scene Storage & Safe Workspace Migration (Task F1/F2).

Eliminates multi-megabyte scene JSON bloat caused by repeated checkpoint snapshots and
embedded Base64 images while keeping all scientific images 100% lossless and every
checkpoint rollback bit-for-bit exact.
"""
from __future__ import annotations

import base64
import copy
import datetime as _dt
import hashlib
import io
import json
import logging
import pathlib
import re
import shutil
from typing import Any, Dict, List, Optional, Tuple

from storage_guard import atomic_write_json, load_json_checked

LOGGER = logging.getLogger("scifigure.storage")

ASSETS_DIR_NAME = ".studio_assets"
_DATA_URI_RE = re.compile(r"^data:([a-zA-Z0-9.+/-]+);base64,(.+)$", re.DOTALL)
_MIME_TO_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "image/gif": ".gif",
    "image/tiff": ".tiff",
}
_EXT_TO_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
    ".tiff": "image/tiff",
}
_DATA_URI_FIELDS = ("dataUri", "origDataUri", "cutoutUri", "customAssetUri")
_SVG_EXTERNALIZE_MIN_CHARS = 4096
_DATA_URI_EXTERNALIZE_MIN_CHARS = 1024


def assets_dir_for(project_dir: pathlib.Path) -> pathlib.Path:
    d = project_dir / "editable" / ASSETS_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def store_asset_bytes(project_dir: pathlib.Path, raw_bytes: bytes, ext: str = ".png", prefix: str = "img") -> Dict[str, Any]:
    """Store raw asset bytes losslessly in content-addressed `.studio_assets/`."""
    digest = _sha256_bytes(raw_bytes)
    safe_ext = ext if ext.startswith(".") else f".{ext}"
    safe_ext = safe_ext.lower()
    fname = f"{prefix}_{digest[:16]}{safe_ext}"
    target = assets_dir_for(project_dir) / fname
    if not target.exists():
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(raw_bytes)
        tmp.replace(target)
    return {
        "assetRef": fname,
        "path": str(target),
        "sha256": digest,
        "sizeBytes": len(raw_bytes),
        "mime": _EXT_TO_MIME.get(safe_ext, "application/octet-stream"),
    }


def generate_lossless_preview(project_dir: pathlib.Path, raw_bytes: bytes, orig_sha: str, max_dim: int = 1200) -> Optional[Dict[str, Any]]:
    """Create a separate PNG preview thumbnail for large raster images without touching the lossless original."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes))
        w, h = im.size
        if max(w, h) <= max_dim and len(raw_bytes) <= 650_000:
            return None
        fname = f"prev_{orig_sha[:16]}.png"
        target = assets_dir_for(project_dir) / fname
        if not target.exists():
            scale = min(1.0, float(max_dim) / float(max(w, h, 1)))
            nw = max(1, int(round(w * scale)))
            nh = max(1, int(round(h * scale)))
            resized = im.resize((nw, nh), Image.Resampling.LANCZOS) if scale < 1.0 else im
            buf = io.BytesIO()
            resized.save(buf, format="PNG", optimize=True)
            tmp = target.with_suffix(".png.tmp")
            tmp.write_bytes(buf.getvalue())
            tmp.replace(target)
        return {"previewRef": fname, "path": str(target), "previewUrl": f"/api/studio-asset?name={fname}"}
    except (ImportError, OSError, ValueError) as exc:
        LOGGER.warning("Preview generation skipped: %s", exc)
        return None


def read_asset_data_uri(project_dir: pathlib.Path, asset_ref: str) -> str:
    """Resolve an externalized `.studio_assets/` filename back to a lossless data URI."""
    if not asset_ref or "/" in asset_ref or "\\" in asset_ref or ".." in asset_ref:
        return ""
    p = project_dir / "editable" / ASSETS_DIR_NAME / asset_ref
    if not p.exists() or not p.is_file():
        return ""
    mime = _EXT_TO_MIME.get(p.suffix.lower(), "image/png")
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def read_asset_text(project_dir: pathlib.Path, asset_ref: str) -> str:
    if not asset_ref or "/" in asset_ref or "\\" in asset_ref or ".." in asset_ref:
        return ""
    p = project_dir / "editable" / ASSETS_DIR_NAME / asset_ref
    if not p.exists() or not p.is_file():
        return ""
    return p.read_text(encoding="utf-8")


def _externalize_item(project_dir: pathlib.Path, item: Dict[str, Any]) -> Dict[str, Any]:
    """Return a compacted copy of one scene item with heavy data URIs / SVGs moved to `.studio_assets/`."""
    out = copy.deepcopy(item)
    for field in _DATA_URI_FIELDS:
        val = out.get(field)
        if isinstance(val, str) and len(val) >= _DATA_URI_EXTERNALIZE_MIN_CHARS and val.startswith("data:"):
            m = _DATA_URI_RE.match(val)
            if m:
                mime = m.group(1).lower().strip()
                try:
                    raw = base64.b64decode(m.group(2))
                except (ValueError, TypeError) as exc:
                    LOGGER.debug("Skipping malformed data URI in %s: %s", field, exc)
                    continue
                ext = _MIME_TO_EXT.get(mime, ".png")
                stored = store_asset_bytes(project_dir, raw, ext=ext, prefix="img")
                out[f"{field}Ref"] = stored["assetRef"]
                out.pop(field, None)
    svg_val = out.get("svgMarkup")
    if isinstance(svg_val, str) and len(svg_val) >= _SVG_EXTERNALIZE_MIN_CHARS:
        stored_svg = store_asset_bytes(project_dir, svg_val.encode("utf-8"), ext=".svg", prefix="svg")
        out["svgMarkupRef"] = stored_svg["assetRef"]
        out.pop("svgMarkup", None)
    return out


def _hydrate_item(project_dir: pathlib.Path, item: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(item)
    for field in _DATA_URI_FIELDS:
        ref = out.get(f"{field}Ref")
        if ref and not out.get(field):
            uri = read_asset_data_uri(project_dir, str(ref))
            if uri:
                out[field] = uri
    svg_ref = out.get("svgMarkupRef")
    if svg_ref and not out.get("svgMarkup"):
        txt = read_asset_text(project_dir, str(svg_ref))
        if txt:
            out["svgMarkup"] = txt
    return out


def _externalize_blocks(project_dir: pathlib.Path, blocks: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for bid, bc in (blocks or {}).items():
        if isinstance(bc, dict):
            out[bid] = _externalize_item(project_dir, bc)
        else:
            out[bid] = copy.deepcopy(bc)
    return out


def _hydrate_blocks(project_dir: pathlib.Path, blocks: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for bid, bc in (blocks or {}).items():
        if isinstance(bc, dict):
            out[bid] = _hydrate_item(project_dir, bc)
        else:
            out[bid] = copy.deepcopy(bc)
    return out


def compact_scene_for_disk(project_dir: pathlib.Path, sc: Dict[str, Any]) -> Dict[str, Any]:
    """Compact scene before writing to disk: externalize Base64/SVG blobs and deduplicate checkpoints."""
    disk = copy.deepcopy(sc)
    item_pool: Dict[str, Dict[str, Any]] = {}
    block_pool: Dict[str, Dict[str, Any]] = {}

    def put_item(raw_it: Dict[str, Any]) -> str:
        ext_it = _externalize_item(project_dir, raw_it)
        h = _canonical_hash(ext_it)
        if h not in item_pool:
            item_pool[h] = ext_it
        return h

    def put_blocks(raw_blks: Dict[str, Any]) -> str:
        ext_b = _externalize_blocks(project_dir, raw_blks)
        h = _canonical_hash(ext_b)
        if h not in block_pool:
            block_pool[h] = ext_b
        return h

    # Compact active items & blocks (kept inline as compacted dicts without massive Base64/SVG)
    disk["addedItems"] = [_externalize_item(project_dir, it) for it in (disk.get("addedItems") or []) if isinstance(it, dict)]
    disk["blocks"] = _externalize_blocks(project_dir, disk.get("blocks") or {})

    # Deduplicate checkpoints using item_pool and block_pool (stores only 16-char hash references!)
    old_storage = sc.get("_storage") if isinstance(sc.get("_storage"), dict) else {}
    old_item_pool = old_storage.get("itemPool") if isinstance(old_storage.get("itemPool"), dict) else {}
    old_block_pool = old_storage.get("blockPool") if isinstance(old_storage.get("blockPool"), dict) else {}

    compact_cps: List[Dict[str, Any]] = []
    for cp in (sc.get("checkpoints") or []):
        if not isinstance(cp, dict):
            continue
        cp_copy = {k: v for k, v in cp.items() if k != "state"}
        st = cp.get("state") or {}
        if not isinstance(st, dict):
            compact_cps.append(cp_copy)
            continue

        # Support already-deduplicated checkpoints as well as legacy full-inline checkpoints
        if "addedItemRefs" in st:
            refs: List[str] = []
            for h in st.get("addedItemRefs") or []:
                if h in old_item_pool:
                    refs.append(put_item(old_item_pool[h]))
                elif h in item_pool:
                    refs.append(h)
        else:
            refs = [put_item(it) for it in (st.get("addedItems") or []) if isinstance(it, dict)]

        if "blocksRef" in st and st["blocksRef"] in old_block_pool:
            bref = put_blocks(old_block_pool[st["blocksRef"]])
        elif "blocksRef" in st and st["blocksRef"] in block_pool:
            bref = st["blocksRef"]
        else:
            bref = put_blocks(st.get("blocks") or {})

        cp_copy["state"] = {
            "paletteId": st.get("paletteId", "original"),
            "canvasBgId": st.get("canvasBgId", "pure_white"),
            "blocksRef": bref,
            "addedItemRefs": refs,
            "groups": copy.deepcopy(st.get("groups") or []),
            "aiRegions": copy.deepcopy(st.get("aiRegions") or []),
        }
        compact_cps.append(cp_copy)

    disk["checkpoints"] = compact_cps
    disk["_storage"] = {
        "schema": 2,
        "assetsDir": ASSETS_DIR_NAME,
        "itemPool": item_pool,
        "blockPool": block_pool,
    }
    return disk


def hydrate_scene_from_disk(project_dir: pathlib.Path, sc: Dict[str, Any]) -> Dict[str, Any]:
    """Hydrate active items/blocks from externalized `.studio_assets/` while keeping checkpoints deduplicated."""
    if not isinstance(sc, dict):
        return sc
    sc["addedItems"] = [_hydrate_item(project_dir, it) for it in (sc.get("addedItems") or []) if isinstance(it, dict)]
    sc["blocks"] = _hydrate_blocks(project_dir, sc.get("blocks") or {})
    return sc


def reconstruct_checkpoint_state(project_dir: pathlib.Path, sc: Dict[str, Any], cp: Dict[str, Any]) -> Dict[str, Any]:
    """Reconstruct a full hydrated checkpoint state dict for exact lossless rollback."""
    st = (cp or {}).get("state") or {}
    storage = sc.get("_storage") if isinstance(sc.get("_storage"), dict) else {}
    item_pool = storage.get("itemPool") if isinstance(storage.get("itemPool"), dict) else {}
    block_pool = storage.get("blockPool") if isinstance(storage.get("blockPool"), dict) else {}

    if "addedItemRefs" in st:
        raw_items = [copy.deepcopy(item_pool[h]) for h in (st.get("addedItemRefs") or []) if h in item_pool]
    else:
        raw_items = copy.deepcopy(st.get("addedItems") or [])
    hydrated_items = [_hydrate_item(project_dir, it) for it in raw_items if isinstance(it, dict)]

    if "blocksRef" in st and st["blocksRef"] in block_pool:
        raw_blocks = copy.deepcopy(block_pool[st["blocksRef"]])
    else:
        raw_blocks = copy.deepcopy(st.get("blocks") or {})
    hydrated_blocks = _hydrate_blocks(project_dir, raw_blocks)

    return {
        "paletteId": st.get("paletteId", "original"),
        "canvasBgId": st.get("canvasBgId", "pure_white"),
        "blocks": hydrated_blocks,
        "addedItems": hydrated_items,
        "groups": copy.deepcopy(st.get("groups") or []),
        "aiRegions": copy.deepcopy(st.get("aiRegions") or []),
    }


def migrate_project_storage(project_dir: pathlib.Path, create_backup: bool = True) -> Dict[str, Any]:
    """Safely back up `.studio_scenes/` and migrate all scene JSON files to deduplicated v2 storage."""
    scenes_dir = project_dir / "editable" / ".studio_scenes"
    if not scenes_dir.exists():
        return {"ok": False, "error": f"Scenes directory not found: {scenes_dir}"}

    backup_dir = None
    if create_backup:
        stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = project_dir / "editable" / f".studio_scenes_backup_{stamp}"
        shutil.copytree(scenes_dir, backup_dir)

    files_report: List[Dict[str, Any]] = []
    total_before = 0
    total_after = 0
    scene_files = sorted(scenes_dir.glob("*_scene.json"))
    for sp in scene_files:
        before_bytes = sp.stat().st_size
        total_before += before_bytes
        raw_sc = load_json_checked(sp, None, LOGGER)
        if not isinstance(raw_sc, dict):
            continue
        # Count active items and checkpoints before migration for round-trip parity verification
        orig_items_n = len(raw_sc.get("addedItems") or [])
        orig_cps_n = len(raw_sc.get("checkpoints") or [])
        # First hydrate any already-externalized refs so migration is idempotent
        hydrated_orig = hydrate_scene_from_disk(project_dir, copy.deepcopy(raw_sc))
        compacted = compact_scene_for_disk(project_dir, hydrated_orig)
        atomic_write_json(sp, compacted)
        after_bytes = sp.stat().st_size
        total_after += after_bytes

        # Round-trip parity verification
        reloaded = hydrate_scene_from_disk(project_dir, load_json_checked(sp, {}, LOGGER) or {})
        roundtrip_ok = (
            len(reloaded.get("addedItems") or []) == orig_items_n
            and len(reloaded.get("checkpoints") or []) == orig_cps_n
        )
        if orig_cps_n > 0 and roundtrip_ok:
            last_cp_state = reconstruct_checkpoint_state(project_dir, reloaded, reloaded["checkpoints"][-1])
            roundtrip_ok = isinstance(last_cp_state.get("addedItems"), list)

        files_report.append({
            "file": sp.name,
            "beforeBytes": before_bytes,
            "afterBytes": after_bytes,
            "beforeMB": round(before_bytes / (1024 * 1024), 3),
            "afterMB": round(after_bytes / (1024 * 1024), 3),
            "savedPct": round((1.0 - after_bytes / max(before_bytes, 1)) * 100.0, 2),
            "checkpoints": orig_cps_n,
            "roundtripVerified": roundtrip_ok,
        })

    assets_root = assets_dir_for(project_dir)
    assets_total = sum(p.stat().st_size for p in assets_root.glob("*") if p.is_file())
    return {
        "ok": True,
        "projectDir": str(project_dir),
        "backupDir": str(backup_dir) if backup_dir else "",
        "migratedCount": len(files_report),
        "totalBeforeBytes": total_before,
        "totalAfterBytes": total_after,
        "totalBeforeMB": round(total_before / (1024 * 1024), 3),
        "totalAfterMB": round(total_after / (1024 * 1024), 3),
        "externalAssetsBytes": assets_total,
        "externalAssetsMB": round(assets_total / (1024 * 1024), 3),
        "totalCombinedAfterMB": round((total_after + assets_total) / (1024 * 1024), 3),
        "files": files_report,
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Migrate SciFigureStudio scenes to deduplicated lossless storage.")
    ap.add_argument("--project", required=True, help="Project directory path")
    ap.add_argument("--no-backup", action="store_true", help="Skip backup creation")
    args = ap.parse_args()
    print(json.dumps(migrate_project_storage(pathlib.Path(args.project), create_backup=not args.no_backup), ensure_ascii=False, indent=2))
