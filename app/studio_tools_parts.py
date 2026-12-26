"""CLI Subcommands for High-Craft Single-Part Matting, Part Generation, 3D Structure Rendering & Reference Detail Cropping."""
from __future__ import annotations

import json
import pathlib
from typing import Any, Callable, Dict, Optional

from part_generator import generate_single_part
from part_matting import crop_reference_image, matte_white_background
from render_3d_part import render_3d_parametric_part, render_pdb_structure

PART_SUBCMDS = ("matting", "generate-part", "render-pdb", "render-3d", "crop-ref")


def register_part_subparsers(sub: Any) -> None:
    p_mt = sub.add_parser("matting", help="Physically matte a white-background part image with zero white halos")
    p_mt.add_argument("--in", dest="in_path", required=True, help="Input white-bg PNG/JPG (or dirty pre-keyed RGBA)")
    p_mt.add_argument("--out", dest="out_path", required=True, help="Output transparent RGBA PNG path")
    p_mt.add_argument("--shadow", default="preserve_soft", choices=["preserve_soft", "remove"])
    p_mt.add_argument("--feather", type=float, default=1.0)
    p_mt.add_argument("--trim", action="store_true", default=True)
    p_mt.add_argument("--no-trim", dest="trim", action="store_false")
    p_mt.add_argument("--pad", type=int, default=4)
    p_mt.add_argument("--fig", default="", help="Optional figure ID to also insert matted part onto live canvas")
    p_mt.add_argument("--x", type=float, default=100)
    p_mt.add_argument("--y", type=float, default=100)
    p_mt.add_argument("--w", type=float, default=220)
    p_mt.add_argument("--h", type=float, default=160)

    p_gp = sub.add_parser("generate-part", help="Generate ONE isolated text-free scientific part + auto physical matting")
    p_gp.add_argument("--prompt", required=True, help="Single isolated object description (no whole figures or charts)")
    p_gp.add_argument("--style-lock", default="", help="Optional hex palette lock, e.g. '#5B8FD9,#4CA89A,#E0866B'")
    p_gp.add_argument("--style-preset", default="nature_editorial", choices=["nature_editorial", "clean_isometric_3d", "flat_scientific_vector", "watercolor_editorial"])
    p_gp.add_argument("--shadow", default="preserve_soft", choices=["preserve_soft", "remove"])
    p_gp.add_argument("--feather", type=float, default=1.0)
    p_gp.add_argument("--variant", type=int, default=0, help="Increment (0,1,2...) to re-generate an alternate candidate")
    p_gp.add_argument("--backend", default="auto", choices=["auto", "gemini", "openai", "agy", "builtin_fallback"])
    p_gp.add_argument("--out", dest="out_path", required=True, help="Output matted transparent PNG path")
    p_gp.add_argument("--fig", default="", help="Optional live figure ID to insert onto canvas")
    p_gp.add_argument("--x", type=float, default=100)
    p_gp.add_argument("--y", type=float, default=100)
    p_gp.add_argument("--w", type=float, default=220)
    p_gp.add_argument("--h", type=float, default=160)

    p_pdb = sub.add_parser("render-pdb", help="Render 3D molecular PDB structure to transparent RGBA PNG offline")
    p_pdb.add_argument("--pdb", required=True, help="4-char RCSB PDB ID (e.g. 7PZB) or local .pdb file")
    p_pdb.add_argument("--chains", default="", help="Comma-separated chain IDs (e.g. A,B)")
    p_pdb.add_argument("--style", default="ribbon_spheres", choices=["ribbon_spheres", "cartoon_tube", "spheres"])
    p_pdb.add_argument("--azim", type=float, default=38.0)
    p_pdb.add_argument("--elev", type=float, default=22.0)
    p_pdb.add_argument("--width", type=int, default=720)
    p_pdb.add_argument("--height", type=int, default=540)
    p_pdb.add_argument("--out", dest="out_path", required=True)
    p_pdb.add_argument("--fig", default="", help="Optional live figure ID to insert onto canvas")

    p_3d = sub.add_parser("render-3d", help="Render parametric 3D engineering/scientific part or .obj mesh to transparent PNG")
    p_3d.add_argument("--preset", default="chip_stack", choices=["chip_stack", "optical_prism", "curved_pcb", "sensor_cylinder", "scaffold_lattice", "obj_mesh"])
    p_3d.add_argument("--obj", default="", help="Local .obj file path when --preset obj_mesh")
    p_3d.add_argument("--azim", type=float, default=35.0)
    p_3d.add_argument("--elev", type=float, default=24.0)
    p_3d.add_argument("--width", type=int, default=720)
    p_3d.add_argument("--height", type=int, default=540)
    p_3d.add_argument("--out", dest="out_path", required=True)
    p_3d.add_argument("--fig", default="", help="Optional live figure ID to insert onto canvas")

    p_cr = sub.add_parser("crop-ref", help="Magnify local reference region (3x) or auto-slice overlapping grid for micro-detail inspection")
    p_cr.add_argument("--ref", required=True, help="Reference image path")
    p_cr.add_argument("--region", default="", help="Normalized (0..1) or pixel x,y,w,h box")
    p_cr.add_argument("--grid", default="", help="Auto-slice overlapping grid, e.g. '2x2' or '3x2'")
    p_cr.add_argument("--scale", type=float, default=3.0)
    p_cr.add_argument("--out", dest="out_path", default="", help="Output path for single region crop")
    p_cr.add_argument("--out-dir", default="", help="Output directory for grid slices")


def _maybe_insert_image(http_json: Callable[..., Dict[str, Any]], srv: str, fig: str, img_path: str, label: str, x: float = 100, y: float = 100, w: float = 220, h: float = 160) -> Optional[Dict[str, Any]]:
    if not fig:
        return None
    return http_json(f"{srv}/api/ops", {
        "figId": fig, "actor": "ai", "entryPoint": "cli", "note": f"导入单件透明零件 {label}",
        "ops": [{"op": "add_image", "path": img_path, "label": label[:26], "x": x, "y": y, "w": w, "h": h, "fit": "contain", "frame_border": False, "rx": 0}],
    })


def dispatch_part_subcmd(args: Any, srv: str, http_json: Callable[..., Dict[str, Any]]) -> Optional[int]:
    cmd = str(getattr(args, "cmd", "") or "")
    if cmd not in PART_SUBCMDS:
        return None

    if cmd == "matting":
        res = matte_white_background(
            args.in_path, args.out_path,
            shadow_mode=args.shadow, feather=args.feather, trim=bool(args.trim), pad=args.pad,
        )
        if res.get("ok") and args.fig:
            res["canvasInsert"] = _maybe_insert_image(http_json, srv, args.fig, res["outPath"], pathlib.Path(args.out_path).stem, args.x, args.y, args.w, args.h)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "generate-part":
        out_p = pathlib.Path(args.out_path)
        res = generate_single_part(
            out_p.parent, args.prompt,
            style_lock=args.style_lock, style_preset=args.style_preset,
            shadow_mode=args.shadow, feather=args.feather,
            out_path=out_p, variant=args.variant, backend=args.backend,
        )
        if res.get("ok") and args.fig:
            res["canvasInsert"] = _maybe_insert_image(http_json, srv, args.fig, res["outPath"], args.prompt[:22], args.x, args.y, args.w, args.h)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "render-pdb":
        chains = [c.strip() for c in str(args.chains or "").split(",") if c.strip()] or None
        res = render_pdb_structure(
            args.pdb, args.out_path, chains=chains, style=args.style,
            width=args.width, height=args.height, azim=args.azim, elev=args.elev,
        )
        if res.get("ok") and args.fig:
            res["canvasInsert"] = _maybe_insert_image(http_json, srv, args.fig, res["outPath"], f"PDB_{pathlib.Path(args.pdb).stem}")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "render-3d":
        res = render_3d_parametric_part(
            args.preset, args.out_path, width=args.width, height=args.height,
            azim=args.azim, elev=args.elev, obj_path=args.obj,
        )
        if res.get("ok") and args.fig:
            res["canvasInsert"] = _maybe_insert_image(http_json, srv, args.fig, res["outPath"], f"3D_{args.preset}")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "crop-ref":
        res = crop_reference_image(
            args.ref, region=args.region, grid=args.grid, scale=args.scale,
            out_path=(args.out_path or None), out_dir=(args.out_dir or None),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    return None
