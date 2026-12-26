"""Unified Project & Personal Asset Pool for SciFigureStudio.

Supports two scopes with identical crash-safe manifest + file storage:
- `scope="project"` (default): `<project_dir>/editable/project_assets/` shared across figures in a project.
- `scope="personal"`: `<get_memory_dir()>/personal_assets/` reusable across all projects.
"""
from __future__ import annotations

import base64
import hashlib
import io
import logging
import pathlib
import re
import threading
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

from learning_memory import get_memory_dir
from storage_guard import atomic_write_json, load_json_checked, validate_safe_path
from svg_sanitizer import sanitize_svg_markup

LOGGER = logging.getLogger("scifigure.project_assets")
MAX_PROJECT_ASSETS = 400
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_EXTS = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"}

ORIGIN_LABELS = {
    "ai": "AI 同意",
    "canvas": "画布组件",
    "paste": "画布粘贴",
    "drop": "拖入画布",
    "upload": "本地导入",
    "search": "检索收入",
    "bioicons": "科研矢量",
    "project": "项目素材",
    "personal": "个人素材",
}
_LOCK = threading.RLock()


def _normalize_scope(scope: Any, *, allow_all: bool = False) -> str:
    s = str(scope or "project").strip().lower()
    if allow_all and s == "all":
        return "all"
    return "personal" if s == "personal" else "project"


def _assets_dir(project_dir: pathlib.Path, scope: str = "project") -> pathlib.Path:
    if _normalize_scope(scope) == "personal":
        d = get_memory_dir() / "personal_assets"
    else:
        d = project_dir / "editable" / "project_assets"
    (d / "files").mkdir(parents=True, exist_ok=True)
    return d


def _manifest_path(project_dir: pathlib.Path, scope: str = "project") -> pathlib.Path:
    return _assets_dir(project_dir, scope) / "manifest.json"


def _load_manifest(project_dir: pathlib.Path, scope: str = "project") -> List[Dict[str, Any]]:
    raw = load_json_checked(_manifest_path(project_dir, scope), [], LOGGER)
    return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []


def _save_manifest(project_dir: pathlib.Path, items: List[Dict[str, Any]], scope: str = "project") -> None:
    atomic_write_json(_manifest_path(project_dir, scope), items[:MAX_PROJECT_ASSETS])


def _strip_outer_svg(markup: str) -> str:
    out = str(markup or "").strip()
    for _ in range(3):
        m = re.match(r"^\s*<svg\b[^>]*>([\s\S]*)</svg>\s*$", out, flags=re.I)
        if not m:
            break
        out = m.group(1).strip()
    return out


def _extract_svg_viewbox(svg_text: str) -> Tuple[str, float, float]:
    head = svg_text[:2000]
    m = re.search(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', head, flags=re.I)
    if m:
        nums = [float(v) for v in re.split(r"[\s,]+", m.group(1).strip()) if v]
        if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
            return m.group(1).strip(), nums[2], nums[3]
    wm = re.search(r'\bwidth\s*=\s*["\']([0-9.]+)', head, flags=re.I)
    hm = re.search(r'\bheight\s*=\s*["\']([0-9.]+)', head, flags=re.I)
    if wm and hm:
        w, h = max(8.0, float(wm.group(1))), max(8.0, float(hm.group(1)))
        return f"0 0 {w:g} {h:g}", w, h
    return "0 0 120 120", 120.0, 120.0


def resolve_catalog_display_name(asset_id: str, fallback: str = "") -> str:
    """Resolve human-readable Chinese display names for built-in specimen/bioicon/lucide IDs."""
    aid = str(asset_id or "").strip()
    if not aid:
        return fallback or "项目素材"
    try:
        from scene_ops_extra import _load_bioicons, _load_lucide, _load_specimens
        ql = aid.lower()
        for loader in (_load_specimens, _load_bioicons, _load_lucide):
            hit = next((x for x in loader() if str(x.get("id") or "").lower() == ql), None)
            if hit and hit.get("n"):
                return str(hit["n"]).strip()
    except Exception as exc:
        LOGGER.debug("Catalog name lookup skipped: %s", exc)
    if aid.startswith("biofull:"):
        tail = aid.split("/")[-1].replace("-", " ").replace("_", " ").strip()
        return fallback or tail or aid
    return fallback or aid


def _resolve_entry_file(project_dir: pathlib.Path, entry: Dict[str, Any], scope: str = "project") -> Optional[pathlib.Path]:
    sc = _normalize_scope(scope or entry.get("scope"))
    base = _assets_dir(project_dir, sc)
    rel = str(entry.get("relPath") or "").strip()
    if rel:
        candidates = [(project_dir / rel).resolve(), (base / rel).resolve()] if sc == "project" else [(base / rel).resolve()]
        for p in candidates:
            if p.is_file():
                return p
    fn = str(entry.get("fileName") or "").strip()
    if fn:
        p = (base / "files" / pathlib.Path(fn).name).resolve()
        if p.is_file():
            return p
    return None


def _summarize(project_dir: pathlib.Path, entry: Dict[str, Any], scope: str = "project") -> Optional[Dict[str, Any]]:
    aid = str(entry.get("id") or "").strip()
    if not aid:
        return None
    sc = _normalize_scope(scope or entry.get("scope"))
    kind = str(entry.get("kind") or "image").strip().lower()
    src_lib = str(entry.get("sourceLib") or entry.get("source_lib") or (sc if kind in ("svg", "image") else kind)).strip().lower()
    ref_id = str(entry.get("assetId") or entry.get("asset_id") or aid).strip()
    fp = _resolve_entry_file(project_dir, entry, scope=sc)

    is_virtual = kind in ("specimen", "bioicon", "lucide") or ref_id.startswith("biofull:") or bool(re.match(r"^(?:sp_|bio_|lu_)", ref_id, re.I))
    if fp is None and not is_virtual:
        return None

    preview_url = ""
    if fp is not None:
        preview_url = f"/api/assets/project/file?id={urllib.parse.quote(aid)}&scope={sc}"
    elif ref_id.startswith("biofull:"):
        preview_url = f"/api/bioicons/preview?id={urllib.parse.quote(ref_id)}"
    elif is_virtual:
        preview_url = f"/api/assets/preview?specimenId={urllib.parse.quote(ref_id)}"

    origin = str(entry.get("origin") or ("bioicons" if ref_id.startswith("biofull:") else sc)).strip().lower()
    raw_name = str(entry.get("name") or entry.get("title") or "").strip()
    if not raw_name or raw_name == ref_id or re.match(r"^(?:sp_|bio_|lu_|pa_)", raw_name, re.I):
        raw_name = resolve_catalog_display_name(ref_id, raw_name or ("个人素材" if sc == "personal" else "项目素材"))

    out: Dict[str, Any] = {
        "id": aid,
        "assetId": ref_id,
        "scope": sc,
        "name": raw_name[:48],
        "title": raw_name[:48],
        "kind": kind,
        "sourceLib": src_lib,
        "origin": origin,
        "originLabel": ORIGIN_LABELS.get(origin, str(entry.get("source") or ("个人素材" if sc == "personal" else "项目素材"))[:12]),
        "source": str(entry.get("source") or ORIGIN_LABELS.get(origin, "个人素材" if sc == "personal" else "项目素材")),
        "width": float(entry.get("width") or 120),
        "height": float(entry.get("height") or 120),
        "viewBox": str(entry.get("viewBox") or ""),
        "targetPanel": str(entry.get("targetPanel") or entry.get("target_panel") or ""),
        "recommendedSize": entry.get("recommendedSize") if isinstance(entry.get("recommendedSize"), list) else [130, 110],
        "colorSemantic": str(entry.get("colorSemantic") or entry.get("color_semantic") or ""),
        "reason": str(entry.get("reason") or "")[:80],
        "previewUrl": preview_url,
        "createdAt": int(entry.get("createdAt") or entry.get("savedAt") or 0),
        "updatedAt": int(entry.get("updatedAt") or entry.get("createdAt") or entry.get("savedAt") or 0),
    }
    if fp is not None:
        out["localPath"] = str(fp)
    return out


def list_project_assets(project_dir: pathlib.Path, *, query: str = "", scope: str = "project") -> Dict[str, Any]:
    req_scope = _normalize_scope(scope, allow_all=True)
    scopes = ("project", "personal") if req_scope == "all" else (req_scope,)
    q_f = str(query or "").strip().lower()
    assets: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str]] = set()
    counts = {"project": 0, "personal": 0}
    for sc in scopes:
        with _LOCK:
            raw_items = _load_manifest(project_dir, scope=sc)
        for it in raw_items:
            summ = _summarize(project_dir, it, scope=sc)
            if not summ or (sc, summ["id"]) in seen:
                continue
            seen.add((sc, summ["id"]))
            if q_f:
                hay = f"{summ['name']} {summ['assetId']} {summ['originLabel']} {summ['source']} {summ['reason']}".lower()
                if q_f not in hay:
                    continue
            counts[sc] += 1
            assets.append(summ)
    return {
        "ok": True,
        "scope": req_scope,
        "projectDir": str(project_dir),
        "projectCount": counts["project"],
        "personalCount": counts["personal"],
        "total": len(assets),
        "count": len(assets),
        "assets": assets,
    }


def get_project_asset_item(project_dir: pathlib.Path, asset_id: str, *, scope: str = "all") -> Dict[str, Any]:
    aid = str(asset_id or "").strip()
    if not aid:
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": "Missing project asset ID."}
    req_scope = _normalize_scope(scope, allow_all=True)
    scopes = ("project", "personal") if req_scope == "all" else (req_scope,)
    hit: Optional[Dict[str, Any]] = None
    hit_scope = "project"
    for sc in scopes:
        with _LOCK:
            items = _load_manifest(project_dir, scope=sc)
        found = next((x for x in items if str(x.get("id") or "") == aid or str(x.get("assetId") or "") == aid), None)
        if found:
            hit, hit_scope = found, sc
            break
    if not hit:
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Project asset not found: {aid}"}
    summ = _summarize(project_dir, hit, scope=hit_scope)
    if not summ:
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Project asset file missing: {aid}"}
    out = dict(summ)
    fp = _resolve_entry_file(project_dir, hit, scope=hit_scope)
    if fp is not None and fp.suffix.lower() == ".svg":
        svg_txt = fp.read_text(encoding="utf-8", errors="replace")
        ok_s, clean = sanitize_svg_markup(svg_txt, allow_image=True)
        if ok_s:
            out["svgMarkup"] = _strip_outer_svg(clean)
    return {"ok": True, "asset": out}


def get_project_asset_file(project_dir: pathlib.Path, asset_id: str, *, scope: str = "project") -> Tuple[Optional[pathlib.Path], str]:
    aid = str(asset_id or "").strip()
    if not aid:
        return None, ""
    req_scope = _normalize_scope(scope, allow_all=True)
    scopes = ("project", "personal") if req_scope == "all" else (req_scope,)
    for sc in scopes:
        with _LOCK:
            items = _load_manifest(project_dir, scope=sc)
        hit = next((x for x in items if str(x.get("id") or "") == aid), None)
        if not hit:
            continue
        fp = _resolve_entry_file(project_dir, hit, scope=sc)
        if fp is None:
            continue
        pa_root = _assets_dir(project_dir, sc).resolve()
        ok_p, _, rp = validate_safe_path(
            fp, must_exist=True, expect_dir=False, allow_extensions=ALLOWED_EXTS, allowed_roots=[pa_root],
        )
        if ok_p and rp is not None:
            mime = {
                ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
            }.get(rp.suffix.lower(), "application/octet-stream")
            return rp, mime
    return None, ""


resolve_project_asset_file = get_project_asset_file


def _upsert_entry(project_dir: pathlib.Path, entry: Dict[str, Any], dedupe_keys: Tuple[str, ...], scope: str = "project") -> Dict[str, Any]:
    sc = _normalize_scope(scope or entry.get("scope"))
    entry["scope"] = sc
    with _LOCK:
        manifest = _load_manifest(project_dir, scope=sc)
        kept: List[Dict[str, Any]] = []
        existing_id = ""
        for it in manifest:
            it_keys = {str(it.get("id") or ""), str(it.get("sha256") or ""), str(it.get("assetId") or "")}
            it_keys.discard("")
            if any(k and k in it_keys for k in dedupe_keys):
                if not existing_id:
                    existing_id = str(it.get("id") or "")
                    if not entry.get("relPath") and it.get("relPath"):
                        entry["relPath"] = it["relPath"]
                    if not entry.get("fileName") and it.get("fileName"):
                        entry["fileName"] = it["fileName"]
                continue
            kept.append(it)
        if existing_id and entry.get("id", "").startswith("pa_"):
            entry["id"] = existing_id
        kept.insert(0, entry)
        _save_manifest(project_dir, kept, scope=sc)
    return _summarize(project_dir, entry, scope=sc) or entry


def save_project_asset(
    project_dir: pathlib.Path,
    payload: Dict[str, Any],
    *,
    allowed_roots: Optional[List[pathlib.Path]] = None,
    scope: str = "",
) -> Dict[str, Any]:
    """Save an upload/paste/drop file, inline SVG markup, local path, or catalog asset into project or personal scope."""
    now_ts = int(time.time())
    eff_scope = _normalize_scope(scope or payload.get("scope") or "project")
    svg_inline = str(payload.get("svgMarkup") or payload.get("svg_markup") or "").strip()
    default_origin = "canvas" if svg_inline else ("personal" if eff_scope == "personal" else "upload")
    origin = str(payload.get("origin") or default_origin).strip().lower()
    if origin not in ORIGIN_LABELS:
        origin = eff_scope
    base_dir = _assets_dir(project_dir, eff_scope)
    files_dir = base_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    b64 = str(payload.get("base64Data") or "").strip()
    src_path_str = str(payload.get("sourcePath") or payload.get("local_path") or payload.get("localPath") or payload.get("path") or "").strip()
    ref_asset_id = str(payload.get("asset_id") or payload.get("assetId") or payload.get("id") or "").strip()
    src_lib = str(payload.get("source_lib") or payload.get("sourceLib") or payload.get("kind") or "").strip().lower()

    # Mode 1: File content from base64Data, inline svgMarkup, OR existing allowed local path
    raw_bytes = b""
    ext = ""
    orig_stem = ""
    if b64:
        fname = str(payload.get("fileName") or "pasted_image.png").strip()
        ext = pathlib.Path(fname).suffix.lower() or ".png"
        orig_stem = pathlib.Path(fname).stem
        if ext not in ALLOWED_EXTS:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"仅支持 SVG / PNG / JPG / WEBP / GIF 格式（当前：{ext}）"}
        if "," in b64 and b64.lstrip().lower().startswith("data:"):
            b64 = b64.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(b64)
        except (ValueError, TypeError):
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "素材文件解码失败，请重试。"}
    elif svg_inline:
        ext = ".svg"
        orig_stem = str(payload.get("name") or payload.get("title") or "canvas_vector").strip() or "canvas_vector"
        vb_hint = str(payload.get("viewBox") or payload.get("rawViewBox") or payload.get("raw_viewbox") or "").strip()
        if not vb_hint and payload.get("width") and payload.get("height"):
            try:
                vb_hint = f"0 0 {max(8.0, float(payload['width'])):g} {max(8.0, float(payload['height'])):g}"
            except (TypeError, ValueError):
                vb_hint = ""
        full_svg = svg_inline if svg_inline.lstrip().lower().startswith("<svg") else f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb_hint or "0 0 120 120"}">{svg_inline}</svg>'
        raw_bytes = full_svg.encode("utf-8")
    elif src_path_str and not src_path_str.startswith("biofull:"):
        eff_roots = list(allowed_roots or [project_dir]) + [
            _assets_dir(project_dir, "project"),
            _assets_dir(project_dir, "personal"),
        ]
        ok_p, code_p, rp = validate_safe_path(
            src_path_str, must_exist=True, expect_dir=False,
            allow_extensions=ALLOWED_EXTS, allowed_roots=eff_roots,
        )
        if ok_p and rp is not None:
            ext = rp.suffix.lower()
            orig_stem = rp.stem
            raw_bytes = rp.read_bytes()
        elif not ref_asset_id:
            return {"ok": False, "code": code_p, "error": f"无效或被拦截的素材路径：{src_path_str}"}

    if raw_bytes:
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "素材文件超过 20 MB 限制。"}
        sha = hashlib.sha256(raw_bytes).hexdigest()[:16]
        uid = ref_asset_id if ref_asset_id.startswith("pa_") else f"pa_{sha[:10]}"
        safe_file = f"{uid}_{sha[:8]}{ext}"
        dest = files_dir / safe_file
        default_nm = "个人素材" if eff_scope == "personal" else "项目素材"
        name = str(payload.get("name") or payload.get("title") or orig_stem or default_nm).strip()[:48] or default_nm
        rel_path = str(dest.relative_to(project_dir)).replace("\\", "/") if eff_scope == "project" else f"files/{safe_file}"

        if ext == ".svg":
            svg_txt = raw_bytes.decode("utf-8", errors="replace")
            vb, sw, sh = _extract_svg_viewbox(svg_txt)
            ok_s, clean_svg = sanitize_svg_markup(svg_txt, allow_image=True)
            if not ok_s:
                return {"ok": False, "code": "ERR_SVG_UNSAFE", "error": clean_svg or "SVG 含不安全标签，已拦截。"}
            clean_inner = _strip_outer_svg(clean_svg)
            dest.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{sw:g}" height="{sh:g}">{clean_inner}</svg>',
                encoding="utf-8",
            )
            entry = {
                "id": uid, "assetId": uid, "scope": eff_scope, "name": name, "title": name, "kind": "svg",
                "sourceLib": eff_scope, "origin": origin, "source": str(payload.get("source") or ORIGIN_LABELS.get(origin, default_nm))[:40],
                "fileName": safe_file, "relPath": rel_path, "sha256": sha,
                "width": round(sw, 1), "height": round(sh, 1), "viewBox": vb,
                "targetPanel": str(payload.get("target_panel") or payload.get("targetPanel") or ""),
                "recommendedSize": payload.get("recommended_size") or payload.get("recommendedSize") or [round(sw, 1), round(sh, 1)],
                "colorSemantic": str(payload.get("color_semantic") or payload.get("colorSemantic") or ""),
                "reason": str(payload.get("reason") or "")[:80],
                "createdAt": now_ts, "updatedAt": now_ts,
            }
        else:
            w, h = 240.0, 180.0
            try:
                from PIL import Image
                with Image.open(io.BytesIO(raw_bytes)) as im:
                    w, h = float(im.width), float(im.height)
            except Exception as exc:
                LOGGER.debug("Image size probe skipped: %s", exc)
            if not dest.exists():
                dest.write_bytes(raw_bytes)
            entry = {
                "id": uid, "assetId": uid, "scope": eff_scope, "name": name, "title": name, "kind": "image",
                "sourceLib": eff_scope, "origin": origin, "source": str(payload.get("source") or ORIGIN_LABELS.get(origin, default_nm))[:40],
                "fileName": safe_file, "relPath": rel_path, "sha256": sha,
                "width": round(w, 1), "height": round(h, 1), "viewBox": "",
                "targetPanel": str(payload.get("target_panel") or payload.get("targetPanel") or ""),
                "recommendedSize": payload.get("recommended_size") or payload.get("recommendedSize") or [min(240.0, w), min(180.0, h)],
                "colorSemantic": str(payload.get("color_semantic") or payload.get("colorSemantic") or ""),
                "reason": str(payload.get("reason") or "")[:80],
                "createdAt": now_ts, "updatedAt": now_ts,
            }
        saved = _upsert_entry(project_dir, entry, (uid, sha), scope=eff_scope)
        return {"ok": True, "scope": eff_scope, "asset": saved}

    # Mode 2: Built-in Specimen / Bioicons 2829 / Lucide reference approved by AI or user
    if ref_asset_id:
        is_bio = ref_asset_id.startswith("biofull:") or src_lib in ("bioicons", "sci_vector")
        kind = "bioicon" if is_bio else "specimen"
        uid = f"pa_{hashlib.sha1(ref_asset_id.encode('utf-8')).hexdigest()[:10]}"
        raw_nm = str(payload.get("name") or payload.get("title") or "").strip()
        disp_name = raw_nm if (raw_nm and raw_nm != ref_asset_id and not re.match(r"^(?:sp_|bio_|lu_)", raw_nm, re.I)) else resolve_catalog_display_name(ref_asset_id, raw_nm)
        rec_sz = payload.get("recommended_size") or payload.get("recommendedSize") or [130, 110]
        entry = {
            "id": uid, "assetId": ref_asset_id, "scope": eff_scope, "name": disp_name[:48], "title": disp_name[:48],
            "kind": kind, "sourceLib": "bioicons" if is_bio else (src_lib or "specimen"),
            "origin": origin, "source": str(payload.get("source") or ORIGIN_LABELS.get(origin, "AI 同意"))[:40],
            "width": float(rec_sz[0]) if isinstance(rec_sz, list) and len(rec_sz) >= 2 else 130.0,
            "height": float(rec_sz[1]) if isinstance(rec_sz, list) and len(rec_sz) >= 2 else 110.0,
            "targetPanel": str(payload.get("target_panel") or payload.get("targetPanel") or ""),
            "recommendedSize": rec_sz[:2] if isinstance(rec_sz, list) and len(rec_sz) >= 2 else [130, 110],
            "colorSemantic": str(payload.get("color_semantic") or payload.get("colorSemantic") or ""),
            "reason": str(payload.get("reason") or "")[:80],
            "createdAt": now_ts, "updatedAt": now_ts,
        }
        saved = _upsert_entry(project_dir, entry, (uid, ref_asset_id), scope=eff_scope)
        return {"ok": True, "scope": eff_scope, "asset": saved}

    return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "缺少可保存的素材内容、路径或素材 ID。"}


def save_project_assets_batch(
    project_dir: pathlib.Path,
    items: List[Dict[str, Any]],
    *,
    origin: str = "ai",
    allowed_roots: Optional[List[pathlib.Path]] = None,
    scope: str = "project",
) -> Dict[str, Any]:
    eff_scope = _normalize_scope(scope)
    saved_list: List[Dict[str, Any]] = []
    skipped = 0
    for raw in items[:48]:
        if not isinstance(raw, dict):
            continue
        merged = dict(raw)
        merged.setdefault("origin", origin)
        merged.setdefault("scope", eff_scope)
        r = save_project_asset(project_dir, merged, allowed_roots=allowed_roots, scope=eff_scope)
        if r.get("ok") and r.get("asset"):
            saved_list.append(r["asset"])
        else:
            skipped += 1
    full = list_project_assets(project_dir, scope=eff_scope)
    return {
        "ok": len(saved_list) > 0, "scope": eff_scope, "savedCount": len(saved_list),
        "skipped": skipped, "saved": saved_list, "assets": full["assets"], "total": full["total"],
    }


def delete_project_asset(project_dir: pathlib.Path, asset_id: str, *, scope: str = "project") -> Dict[str, Any]:
    aid = str(asset_id or "").strip()
    if not aid:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "缺少素材 ID。"}
    eff_scope = _normalize_scope(scope)
    with _LOCK:
        manifest = _load_manifest(project_dir, scope=eff_scope)
        kept = [x for x in manifest if str(x.get("id") or "") != aid]
        if len(kept) == len(manifest):
            lbl = "个人素材" if eff_scope == "personal" else "本项目素材"
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"未找到{lbl}：{aid}"}
        removed = next((x for x in manifest if str(x.get("id") or "") == aid), None)
        _save_manifest(project_dir, kept, scope=eff_scope)
    if removed:
        fp = _resolve_entry_file(project_dir, removed, scope=eff_scope)
        still_used = fp is not None and any(_resolve_entry_file(project_dir, x, scope=eff_scope) == fp for x in kept)
        if fp is not None and not still_used:
            try:
                fp.unlink(missing_ok=True)
            except OSError as exc:
                LOGGER.debug("Asset file cleanup skipped: %s", exc)
    full = list_project_assets(project_dir, scope=eff_scope)
    return {"ok": True, "deletedId": aid, "scope": eff_scope, "total": full["total"], "assets": full["assets"]}
