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
import logging
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.build_figure_studio")
_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from svg_block_parser import (  # noqa: E402
    _clean_el_to_str,
    _parse_svg_dims,
    _rewrite_id_refs,
    parse_figure_svg,
)

IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _load_html_template() -> str:
    return (_HERE / "studio_standalone.html").read_text(encoding="utf-8")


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
        except Exception as exc:
            LOGGER.warning("Failed to load slot_manifest %s: %s", mp, exc)

    return {
        "projectName": project_dir.name,
        "figures": figures,
        "externalIcons": ext_icons,
        "rasterAssets": raster_assets,
        "slotManifest": slot_manifest,
    }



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
    html_out = _load_html_template().replace("__STUDIO_TITLE__", title).replace("__STUDIO_DATA_JSON__", payload_json)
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
