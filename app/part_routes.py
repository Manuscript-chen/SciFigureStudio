"""HTTP Route Handlers for High-Craft Single-Part Workflow:
- POST /api/assets/matte (physical white-spill decontamination matting + optional project save)
- POST /api/assets/generate-part (strictly isolated text-free single part + auto-matting)
- POST /api/assets/render-3d (offline 3D PDB & parametric engineering part rendering)
- POST /api/ai/crop-ref (3x local detail magnifier & overlapping grid reference slicer)
"""
from __future__ import annotations

import base64
import hashlib
import logging
import pathlib
import urllib.parse
from typing import Any, Dict, Optional, Tuple

from part_generator import generate_single_part, get_image_gen_status
from part_matting import crop_reference_image, matte_white_background
from project_assets import get_project_asset_file, save_project_asset
from render_3d_part import render_3d_parametric_part, render_pdb_structure
from storage_guard import validate_safe_path

LOGGER = logging.getLogger("scifigure.part_routes")
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


def _preview_url_for(project_dir: pathlib.Path, out_path: pathlib.Path) -> str:
    try:
        out_path.resolve().relative_to((project_dir / "drafts").resolve())
        return f"/api/assets/preview?path={urllib.parse.quote(str(out_path))}"
    except ValueError:
        return f"/api/assets/preview?path={urllib.parse.quote(str(out_path))}"


def handle_part_matte(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Physically matte a white-background image (dataUri / project asset / file path)."""
    shadow_mode = str(body.get("shadowMode") or body.get("shadow") or "preserve_soft").strip().lower()
    feather = float(body.get("feather", 1.0) if body.get("feather") is not None else 1.0)
    trim = bool(body.get("trim", True))
    pad = int(body.get("pad", 4) if body.get("pad") is not None else 4)
    save_proj = bool(body.get("saveToProject", False))
    return_uri = bool(body.get("returnDataUri", True))

    src_input: Any = None
    src_stem = str(body.get("name") or "matted_part").strip()[:36] or "matted_part"
    raw_b64 = str(body.get("base64Data") or body.get("dataUri") or "").strip()
    asset_id = str(body.get("assetId") or body.get("projectAssetId") or "").strip()
    raw_path = str(body.get("path") or body.get("sourcePath") or "").strip()

    # Resolve /api/assets/project/file?id=... or /api/assets/preview?path=... URLs transparently
    if raw_b64.startswith("/api/assets/project/file"):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_b64).query)
        asset_id = (qs.get("id") or [""])[0]
        raw_b64 = ""
    elif raw_b64.startswith("/api/assets/preview"):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_b64).query)
        raw_path = (qs.get("path") or [""])[0]
        raw_b64 = ""

    if raw_b64:
        b64_clean = raw_b64.split(",", 1)[1] if ("," in raw_b64 and raw_b64.lstrip().lower().startswith("data:")) else raw_b64
        try:
            src_input = base64.b64decode(b64_clean)
        except (ValueError, TypeError):
            return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "图片 Base64 解码失败。"}
    elif asset_id:
        fp, _ = get_project_asset_file(rt.store.project_dir, asset_id)
        if fp is None or not fp.is_file():
            return 404, {"ok": False, "code": "ERR_NOT_FOUND", "error": f"找不到项目素材文件：{asset_id}"}
        src_input = fp
        src_stem = fp.stem
    elif raw_path:
        ok_p, code_p, rp = validate_safe_path(
            raw_path, must_exist=True, expect_dir=False,
            allow_extensions=_IMG_EXTS, allowed_roots=rt.store.allowed_asset_roots(),
        )
        if not ok_p or rp is None:
            return 400, {"ok": False, "code": code_p, "error": f"无效的图片路径：{raw_path}"}
        src_input = rp
        src_stem = rp.stem
    else:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "缺少待抠底的图片路径、项目素材 ID 或图像数据。"}

    out_dir = rt.store.project_dir / "drafts" / "parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    sig = hashlib.sha1(f"{src_stem}|{shadow_mode}|{feather}|{trim}".encode("utf-8")).hexdigest()[:10]
    out_file = out_dir / f"matte_{sig}.png"

    res = matte_white_background(
        src_input, out_file, shadow_mode=shadow_mode, feather=feather, trim=trim, pad=pad,
    )
    if not res.get("ok"):
        return 400, {"ok": False, "code": "ERR_MATTING_FAILED", "error": res.get("error", "高精抠底失败")}

    out_bytes = out_file.read_bytes()
    resp: Dict[str, Any] = {
        **res,
        "localPath": str(out_file),
        "previewUrl": _preview_url_for(rt.store.project_dir, out_file),
    }
    if return_uri:
        resp["dataUri"] = "data:image/png;base64," + base64.b64encode(out_bytes).decode("ascii")
    if save_proj:
        saved = save_project_asset(
            rt.store.project_dir,
            {"sourcePath": str(out_file), "name": src_stem, "origin": "upload", "source": "高精抠底"},
            allowed_roots=rt.store.allowed_asset_roots(),
        )
        if saved.get("ok") and saved.get("asset"):
            resp["asset"] = saved["asset"]
            resp["previewUrl"] = saved["asset"].get("previewUrl") or resp["previewUrl"]
            rt.hub.broadcast("project_assets_updated", {"id": saved["asset"].get("id", "")})
    return 200, resp


def handle_generate_part(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Generate ONE isolated text-free visual part, matte it cleanly, and optionally save to project pool."""
    if body.get("statusOnly"):
        return 200, {"ok": True, **get_image_gen_status()}
    prompt = str(body.get("prompt") or "").strip()
    style_lock = str(body.get("styleLock") or body.get("style_lock") or "").strip()
    style_preset = str(body.get("stylePreset") or body.get("style_preset") or "nature_editorial").strip()
    shadow_mode = str(body.get("shadowMode") or body.get("shadow") or "preserve_soft").strip()
    feather = float(body.get("feather", 1.0) if body.get("feather") is not None else 1.0)
    trim = bool(body.get("trim", True))
    variant = int(body.get("variant", 0) or 0)
    backend = str(body.get("backend") or "auto").strip()
    save_proj = bool(body.get("saveToProject", False))

    res = generate_single_part(
        rt.store.project_dir, prompt,
        style_lock=style_lock, style_preset=style_preset,
        shadow_mode=shadow_mode, feather=feather, trim=trim,
        variant=variant, backend=backend, agy_bin=getattr(rt, "agy_bin", ""),
    )
    if not res.get("ok"):
        code = str(res.get("code") or "ERR_IMAGE_GEN_FAILED")
        st = 400 if code in ("ERR_EMPTY_PROMPT", "ERR_PART_SCOPE_BLOCKED", "ERR_NO_OUTPUT_TARGET") else 500
        return st, res

    out_p = pathlib.Path(res["outPath"])
    resp = {
        **res,
        "localPath": str(out_p),
        "previewUrl": _preview_url_for(rt.store.project_dir, out_p),
    }
    if save_proj:
        disp_name = str(body.get("name") or (res.get("catalogItem") or {}).get("name") or prompt[:22]).strip()[:36]
        saved = save_project_asset(
            rt.store.project_dir,
            {"sourcePath": str(out_p), "name": disp_name, "origin": "ai", "source": f"单件生成({res.get('provider', 'auto')})"},
            allowed_roots=rt.store.allowed_asset_roots(),
        )
        if saved.get("ok") and saved.get("asset"):
            resp["asset"] = saved["asset"]
            resp["previewUrl"] = saved["asset"].get("previewUrl") or resp["previewUrl"]
            rt.hub.broadcast("project_assets_updated", {"id": saved["asset"].get("id", "")})
    return 200, resp


def handle_render_3d_part(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Render an offline 3D molecular PDB or parametric engineering structure to transparent RGBA PNG."""
    mode = str(body.get("mode") or ("pdb" if body.get("pdb") else "parametric")).strip().lower()
    out_dir = rt.store.project_dir / "drafts" / "parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    azim = float(body.get("azim", 36.0) if body.get("azim") is not None else 36.0)
    elev = float(body.get("elev", 24.0) if body.get("elev") is not None else 24.0)
    width = max(240, min(1440, int(body.get("width", 720) or 720)))
    height = max(180, min(1080, int(body.get("height", 540) or 540)))
    save_proj = bool(body.get("saveToProject", False))

    if mode == "pdb":
        pdb_src = str(body.get("pdb") or "").strip()
        if not pdb_src:
            return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "请提供 4 位 PDB 编号（如 7PZB）或本地 .pdb 文件路径。"}
        chains_raw = body.get("chains")
        chains = [c.strip() for c in str(chains_raw).split(",") if c.strip()] if isinstance(chains_raw, str) and chains_raw.strip() else (chains_raw if isinstance(chains_raw, list) else None)
        style = str(body.get("style") or "ribbon_spheres").strip()
        slug = hashlib.sha1(f"pdb|{pdb_src}|{chains}|{style}|{azim}|{elev}".encode("utf-8")).hexdigest()[:10]
        out_file = out_dir / f"pdb3d_{slug}.png"
        res = render_pdb_structure(pdb_src, out_file, chains=chains, style=style, width=width, height=height, azim=azim, elev=elev)
        disp_name = str(body.get("name") or f"3D结构_{pathlib.Path(pdb_src).stem}").strip()[:36]
    else:
        preset = str(body.get("preset") or "chip_stack").strip().lower()
        obj_path = str(body.get("objPath") or "").strip()
        if obj_path:
            ok_o, code_o, rp = validate_safe_path(obj_path, must_exist=True, expect_dir=False, allow_extensions={".obj"}, allowed_roots=rt.store.allowed_asset_roots())
            if not ok_o or rp is None:
                return 400, {"ok": False, "code": code_o, "error": f"无效的 OBJ 网格路径：{obj_path}"}
            obj_path = str(rp)
        slug = hashlib.sha1(f"param|{preset}|{obj_path}|{azim}|{elev}".encode("utf-8")).hexdigest()[:10]
        out_file = out_dir / f"part3d_{preset}_{slug}.png"
        res = render_3d_parametric_part(preset, out_file, width=width, height=height, azim=azim, elev=elev, obj_path=obj_path)
        preset_zh = {"chip_stack": "3D堆叠芯片", "optical_prism": "3D光学棱镜", "curved_pcb": "3D柔性PCB", "sensor_cylinder": "3D传感剖面", "scaffold_lattice": "3D多孔支架", "obj_mesh": "3D网格模型"}
        disp_name = str(body.get("name") or preset_zh.get(preset, f"3D零件_{preset}")).strip()[:36]

    if not res.get("ok"):
        return 400, {"ok": False, "code": "ERR_RENDER_FAILED", "error": res.get("error", "3D 渲染失败")}

    resp: Dict[str, Any] = {
        **res,
        "mode": mode,
        "localPath": str(out_file),
        "previewUrl": _preview_url_for(rt.store.project_dir, out_file),
    }
    if save_proj:
        saved = save_project_asset(
            rt.store.project_dir,
            {"sourcePath": str(out_file), "name": disp_name, "origin": "ai", "source": "3D 渲染"},
            allowed_roots=rt.store.allowed_asset_roots(),
        )
        if saved.get("ok") and saved.get("asset"):
            resp["asset"] = saved["asset"]
            resp["previewUrl"] = saved["asset"].get("previewUrl") or resp["previewUrl"]
            rt.hub.broadcast("project_assets_updated", {"id": saved["asset"].get("id", "")})
    return 200, resp


def handle_crop_ref(rt: Any, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Magnify a local region or auto-slice an overlapping detail grid (default 2x2 @ 3x) of the active reference image."""
    fid = str(body.get("figId") or rt.active_fig_id).strip()
    raw_path = str(body.get("path") or body.get("refPath") or "").strip() or rt.refs.get_ref(fid)
    if not raw_path:
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "当前图稿尚未关联参考图，请先上传或检索参考图。"}
    ok_p, code_p, rp = validate_safe_path(
        raw_path, must_exist=True, expect_dir=False,
        allow_extensions=_IMG_EXTS, allowed_roots=rt.store.allowed_asset_roots(),
    )
    if not ok_p or rp is None:
        return 400, {"ok": False, "code": code_p, "error": f"参考图路径无效或不可访问：{raw_path}"}

    region = body.get("region") or ""
    grid = str(body.get("grid") or ("2x2" if not region else "")).strip()
    scale = float(body.get("scale", 3.0) if body.get("scale") is not None else 3.0)
    out_dir = rt.store.project_dir / "drafts" / "ref_crops" / rp.stem
    res = crop_reference_image(rp, region=region, grid=grid, scale=scale, out_dir=out_dir)
    if not res.get("ok"):
        return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": res.get("error", "局部放大裁切失败")}

    crops_with_urls = []
    for c in res.get("crops") or []:
        cp = pathlib.Path(c["outPath"])
        crops_with_urls.append({**c, "previewUrl": _preview_url_for(rt.store.project_dir, cp)})
    ov_p = pathlib.Path(res["overviewPath"]) if res.get("overviewPath") else None
    return 200, {
        **res,
        "crops": crops_with_urls,
        "overviewUrl": _preview_url_for(rt.store.project_dir, ov_p) if ov_p else "",
    }
