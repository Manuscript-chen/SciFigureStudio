#!/usr/bin/env python3
"""CLI Canvas Toolset for AI Agents (agy, gemini, claude, codex) to inspect and directly
manipulate the live SciFigureStudio desktop canvas using WPS-isomorphic basic tools!

Every call updates the running desktop window in real time and pushes an undoable checkpoint
onto the user's Ctrl+Z stack. Zero external API keys required.

Examples:
  python studio_tools.py --server http://127.0.0.1:8788 inspect --fig fig_1
  python studio_tools.py --server http://127.0.0.1:8788 apply --fig fig_1 --note "对齐并加折线箭" --ops '[...]'
  python studio_tools.py --server http://127.0.0.1:8788 move --fig fig_1 --id f1_el_17 --dx 12 --dy -6
  python studio_tools.py --server http://127.0.0.1:8788 align --fig fig_1 --mode distribute_v --ids f1_a f1_b f1_c
  python studio_tools.py --server http://127.0.0.1:8788 add-connector --fig fig_1 --from f1_a --to f1_b --style elbow --dash 6,3
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List


def _http_json(url: str, payload: Any = None, timeout: int = 30) -> Dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return {"ok": False, "http_status": exc.code, "error": body}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _resolve_fig(server: str, fig: str) -> str:
    if fig:
        return fig
    st = _http_json(f"{server}/api/bootstrap?metaOnly=1")
    figs = (st.get("payload") or {}).get("figures") or []
    return st.get("activeFigId") or (figs[0]["id"] if figs else "")


def main() -> int:
    ap = argparse.ArgumentParser(description="AI Basic Canvas Toolset for SciFigureStudio")
    ap.add_argument("--server", default=os.environ.get("SCIFIGURE_SERVER", "http://127.0.0.1:8788"), help="Running SciFigureStudio server URL (or SCIFIGURE_SERVER env)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Inspect scene graph, exact bboxes, AI tasks, and collision diagnostics")
    p_ins.add_argument("--fig", default="", help="Figure ID (defaults to active figure)")
    p_ins.add_argument("--ids", default="", help="Comma-separated element IDs to inspect full editable properties (strips heavy base64/chartSvg)")
    p_ins.add_argument("--full", action="store_true", help="Output verbose indented JSON instead of compact element table")

    p_app = sub.add_parser("apply", help="Apply a batch of JSON canvas ops atomically (creates 1 Undo checkpoint)")
    p_app.add_argument("--fig", default="")
    p_app.add_argument("--note", default="AI 协助修改")
    p_app.add_argument("--ops", default="", help="JSON array string of ops")
    p_app.add_argument("--ops-file", default="", help="Path to JSON file containing ops array")

    p_mv = sub.add_parser("move", help="Move an element by dx, dy")
    p_mv.add_argument("--fig", default="")
    p_mv.add_argument("--id", required=True)
    p_mv.add_argument("--dx", type=float, default=0)
    p_mv.add_argument("--dy", type=float, default=0)

    p_al = sub.add_parser("align", help="Align or evenly distribute elements")
    p_al.add_argument("--fig", default="")
    p_al.add_argument("--mode", required=True, choices=["left", "hcenter", "right", "top", "vcenter", "bottom", "distribute_h", "distribute_v"])
    p_al.add_argument("--ids", nargs="+", required=True)

    p_tx = sub.add_parser("edit-text", help="Edit text content, halo, bold, or color")
    p_tx.add_argument("--fig", default="")
    p_tx.add_argument("--id", required=True)
    p_tx.add_argument("--text", default=None)
    p_tx.add_argument("--color", default=None)
    p_tx.add_argument("--bold", action="store_true", default=None)
    p_tx.add_argument("--white-halo", action="store_true", default=None)

    p_cn = sub.add_parser("add-connector", help="Add straight/elbow/curved arrow connecting two elements or coords")
    p_cn.add_argument("--fig", default="")
    p_cn.add_argument("--from-id", dest="from_id", default="")
    p_cn.add_argument("--to-id", dest="to_id", default="")
    p_cn.add_argument("--x1", type=float, default=120)
    p_cn.add_argument("--y1", type=float, default=120)
    p_cn.add_argument("--x2", type=float, default=260)
    p_cn.add_argument("--y2", type=float, default=180)
    p_cn.add_argument("--style", default="elbow", choices=["straight", "elbow", "curved", "block_arrow", "double_chevron"])
    p_cn.add_argument("--color", default="#2563eb")
    p_cn.add_argument("--width", type=float, default=2.0)
    p_cn.add_argument("--dash", default="none")
    p_cn.add_argument("--start-marker", default="none")
    p_cn.add_argument("--end-marker", default="arrow")

    p_sh = sub.add_parser("add-shape", help="Add a scientific shape or wrap existing elements")
    p_sh.add_argument("--fig", default="")
    p_sh.add_argument("--shape", default="roundrect")
    p_sh.add_argument("--x", type=float, default=140)
    p_sh.add_argument("--y", type=float, default=120)
    p_sh.add_argument("--w", type=float, default=140)
    p_sh.add_argument("--h", type=float, default=64)
    p_sh.add_argument("--wrap-ids", nargs="*", default=[])
    p_sh.add_argument("--fill", default="#2563eb")
    p_sh.add_argument("--stroke", default="#2563eb")
    p_sh.add_argument("--dash", default="none")

    p_fp = sub.add_parser("format-paint", help="Copy style from source element to target elements")
    p_fp.add_argument("--fig", default="")
    p_fp.add_argument("--source", required=True)
    p_fp.add_argument("--targets", nargs="+", required=True)

    p_sw = sub.add_parser("swap-asset", help="Swap an element with a manifest asset or local image file")
    p_sw.add_argument("--fig", default="")
    p_sw.add_argument("--id", required=True)
    p_sw.add_argument("--asset-id", default="")
    p_sw.add_argument("--asset-path", default="")
    p_sw.add_argument("--name", default="")

    p_rb = sub.add_parser("rollback", help="Roll back the last AI edit batch")
    p_rb.add_argument("--fig", default="")

    p_rn = sub.add_parser("render", help="Render live canvas via SciFigureStudio to PNG (+ optional side-by-side compare)")
    p_rn.add_argument("--fig", default="")
    p_rn.add_argument("--out", default="", help="Output PNG path")
    p_rn.add_argument("--compare", default="", help="Target reference image path for side-by-side comparison PNG")
    p_rn.add_argument("--compare-out", default="", help="Optional output path for comparison PNG")
    p_rn.add_argument("--compare-crop", default="", help="Optional x,y,w,h crop (0..1 normalized or px) applied to reference image before compare/diff (e.g. body-only crop)")
    p_rn.add_argument("--scale", type=float, default=2.0)

    p_sr = sub.add_parser("search", help="Run SciFigureStudio built-in search (paper OA figures, open visual assets/icons, or real map basemaps)")
    p_sr.add_argument("--mode", default="paper", choices=["paper", "asset", "map_tile"])
    p_sr.add_argument("--query", default="")
    p_sr.add_argument("--kind", default="all", choices=["all", "sci_vector", "icon", "photo", "svg", "illustration"])
    p_sr.add_argument("--bbox", default="", help="lon_min,lat_min,lon_max,lat_max for map_tile mode")
    p_sr.add_argument("--style", default="positron_nolabels", help="Basemap style for map_tile mode")
    p_sr.add_argument("--zoom", type=int, default=None)
    p_sr.add_argument("--journal", default="")
    p_sr.add_argument("--fig-type", default="")
    p_sr.add_argument("--max-results", type=int, default=6)
    p_sr.add_argument("--no-download", action="store_true")
    p_sr.add_argument("--no-ai-expand", action="store_true")
    p_sr.add_argument("--no-web-fallback", action="store_true")
    p_sr.add_argument("--channel", default="auto", choices=["auto", "oa", "web"])

    p_nf = sub.add_parser("new-figure", help="Create a new blank canvas figure inside SciFigureStudio")
    p_nf.add_argument("--name", default="新建科研画布")
    p_nf.add_argument("--width", type=int, default=900)
    p_nf.add_argument("--height", type=int, default=540)

    p_st = sub.add_parser("save-template", help="Save a verified editable figure into SciFigureStudio template library")
    p_st.add_argument("--fig", default="")
    p_st.add_argument("--id", default="")
    p_st.add_argument("--name", required=True)
    p_st.add_argument("--category", default="custom")
    p_st.add_argument("--venue", default="顶刊复现")
    p_st.add_argument("--desc", default="")
    p_st.add_argument("--source-ref", default="")
    p_st.add_argument("--reusable-slots", default="")
    p_st.add_argument("--tags", default="")
    p_st.add_argument("--builtin", action="store_true", help="Also write verified benchmark template into repo app/web/assets/templates_benchmark.json")
    p_st.add_argument("--allow-draft", action="store_true", help="Allow saving with status=pending_review even if geometric audit has non-zero hits")

    p_zm = sub.add_parser("zoom", help="Microscope 3x crop strip (Target | Live | 50/50 Overlay) or near-white contrast stretch")
    p_zm.add_argument("--fig", default="")
    p_zm.add_argument("--compare", required=True, help="Reference image path")
    p_zm.add_argument("--compare-crop", default="", help="Optional x,y,w,h crop applied to reference image before resizing to canvas")
    p_zm.add_argument("--region", default="", help="Canvas region x,y,w,h (empty = full image)")
    p_zm.add_argument("--zoom", type=float, default=3.0, help="Zoom factor (default 3.0)")
    p_zm.add_argument("--stretch-bg", action="store_true", help="Stretch near-white 210..255 to 0..255 to reveal subtle gradients")
    p_zm.add_argument("--live-png", default="", help="Optional existing live render PNG to reuse instead of launching headless Chromium again")
    p_zm.add_argument("--out", default="", help="Output PNG path")

    p_ls = sub.add_parser("list-specimens", help="Browse built-in local specimen library by category or keyword")
    p_ls.add_argument("--query", default="")
    p_ls.add_argument("--cat", default="")
    p_ls.add_argument("--limit", type=int, default=250)

    p_as = sub.add_parser("assist", help="Ask SciFigureStudio built-in AI assistant to polish selected elements or a region")
    p_as.add_argument("--fig", default="")
    p_as.add_argument("--instruction", default="")
    p_as.add_argument("--instruction-file", default="", help="UTF-8 file containing instruction (avoids PowerShell quote splitting)")
    p_as.add_argument("--ids", default="", help="Comma-separated selected element IDs")
    p_as.add_argument("--ref", default="", help="Optional reference image path")
    p_as.add_argument("--profile", default="auto", choices=["auto", "mcm", "cumcm", "nsfc", "nature_science"])
    p_as.add_argument("--effort", default="medium")
    p_as.add_argument("--timeout", type=int, default=1560)
    p_as.add_argument("--reset-session", action="store_true")

    p_mp = sub.add_parser("match-prototypes", help="Match scientific expression intent against the Scene-Structure Design Prototype Library")
    p_mp.add_argument("--intent", required=True, help="Scientific narrative logic or figure goal")
    p_mp.add_argument("--profile", default="auto", choices=["auto", "mcm", "cumcm", "nsfc", "nature_science"])
    p_mp.add_argument("--top-k", type=int, default=3)

    p_cr = sub.add_parser("create", help="Zero-reference autonomous figure creation via SciFigureStudio built-in AI with a single on-demand Style Profile")
    p_cr.add_argument("--fig", default="", help="Optional existing figure ID (creates blank figure if omitted)")
    p_cr.add_argument("--name", default="原创科研配图")
    p_cr.add_argument("--width", type=int, default=960)
    p_cr.add_argument("--height", type=int, default=580)
    p_cr.add_argument("--profile", default="auto", choices=["auto", "mcm", "cumcm", "nsfc", "nature_science"])
    p_cr.add_argument("--instruction", default="", help="Figure logic, paper excerpt, or raw data brief (no target reference image)")
    p_cr.add_argument("--instruction-file", default="", help="UTF-8 file containing instruction")
    p_cr.add_argument("--effort", default="medium")
    p_cr.add_argument("--timeout", type=int, default=1560)
    p_cr.add_argument("--out-png", default="", help="Optional output PNG path")
    p_cr.add_argument("--out-pptx", default="", help="Optional native editable PPTX export path")

    p_ex = sub.add_parser("export", help="Export live SciFigureStudio figure to high-DPI PNG and/or native editable PPTX")
    p_ex.add_argument("--fig", default="")
    p_ex.add_argument("--out-png", default="")
    p_ex.add_argument("--out-pptx", default="")
    p_ex.add_argument("--scale", type=float, default=3.0)

    raw_argv = list(sys.argv[1:])
    norm_argv: List[str] = []
    i_arg = 0
    while i_arg < len(raw_argv):
        if raw_argv[i_arg] == "--bbox" and i_arg + 1 < len(raw_argv) and raw_argv[i_arg + 1].startswith("-"):
            norm_argv.append(f"--bbox={raw_argv[i_arg + 1]}")
            i_arg += 2
        else:
            norm_argv.append(raw_argv[i_arg])
            i_arg += 1
    args = ap.parse_args(norm_argv)
    srv = args.server.rstrip("/")

    if args.cmd == "list-specimens":
        assets_dir = pathlib.Path(__file__).resolve().parent / "web" / "assets"
        sp_path = assets_dir / "specimens_pro.json"
        bio_path = assets_dir / "bioicons_pro.json"
        specs = json.loads(sp_path.read_text(encoding="utf-8")) if sp_path.exists() else []
        bios = json.loads(bio_path.read_text(encoding="utf-8")) if bio_path.exists() else []
        all_specs = list(specs) + [{"id": b.get("id"), "c": b.get("cat") or "bioicons", "n": b.get("name"), "k": b.get("tags") or "", "vb": b.get("vb") or b.get("viewBox") or ""} for b in bios if isinstance(b, dict)]
        q_toks = [t for t in args.query.lower().split() if t]
        cat_f = args.cat.strip().lower()
        hits = []
        for s in all_specs:
            c = str(s.get("c") or s.get("cat") or "").lower()
            if cat_f and c != cat_f:
                continue
            hay = f"{s.get('id','')} {s.get('n', s.get('name',''))} {s.get('k', s.get('tags',''))} {c}".lower()
            if q_toks and not all(t in hay for t in q_toks):
                continue
            hits.append({"id": s.get("id"), "cat": c, "name": s.get("n") or s.get("name"), "vb": s.get("vb") or s.get("viewBox")})
        print(json.dumps({"ok": True, "total": len(all_specs), "matched": len(hits), "items": hits[:args.limit]}, ensure_ascii=False, indent=1))
        return 0

    if args.cmd == "search":
        payload_s: Dict[str, Any] = {
            "mode": args.mode, "query": args.query, "kind": args.kind,
            "bbox": args.bbox, "style": args.style,
            "journal": args.journal, "figType": args.fig_type,
            "maxResults": args.max_results, "download": not args.no_download, "useAiExpand": not args.no_ai_expand,
            "useWebFallback": not args.no_web_fallback, "channel": args.channel,
        }
        if args.zoom is not None:
            payload_s["zoom"] = args.zoom
        res = _http_json(f"{srv}/api/ai/search", payload_s, timeout=240)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "new-figure":
        res = _http_json(f"{srv}/api/figures/new", {"name": args.name, "width": args.width, "height": args.height})
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "match-prototypes":
        res = _http_json(f"{srv}/api/ai/prototypes", {"intent": args.intent, "profile": args.profile, "topK": args.top_k}, timeout=30)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    fig_id = _resolve_fig(srv, getattr(args, "fig", ""))

    if args.cmd == "render":
        res = _http_json(f"{srv}/api/render", {
            "figId": fig_id, "outPath": args.out, "compareRef": args.compare,
            "compareOut": args.compare_out, "compareCrop": args.compare_crop, "scale": args.scale,
        }, timeout=90)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "zoom":
        from PIL import Image, ImageDraw
        import numpy as np
        if args.live_png and pathlib.Path(args.live_png).exists():
            boot_z = _http_json(f"{srv}/api/bootstrap?metaOnly=1")
            fm_z = next((f for f in ((boot_z.get("payload") or {}).get("figures") or []) if f.get("id") == fig_id), {})
            vw, vh = int(fm_z.get("width") or 900), int(fm_z.get("height") or 540)
            ren = {"ok": True, "pngPath": args.live_png, "width": vw, "height": vh}
        else:
            ren = _http_json(f"{srv}/api/render", {"figId": fig_id, "scale": 2.0}, timeout=90)
            if not ren.get("ok"):
                print(json.dumps(ren, ensure_ascii=False, indent=2))
                return 1
            vw, vh = int(ren.get("width") or 900), int(ren.get("height") or 540)
        ref_raw = Image.open(args.compare).convert("RGB")
        if args.compare_crop:
            vals = [float(v.strip()) for v in args.compare_crop.split(",") if v.strip()]
            if len(vals) >= 4:
                cx, cy, cw, ch = vals[:4]
                iw, ih = ref_raw.width, ref_raw.height
                if max(cx, cy, cw, ch) <= 1.05:
                    x0, y0 = max(0, int(round(cx * iw))), max(0, int(round(cy * ih)))
                    x1, y1 = min(iw, int(round((cx + cw) * iw))), min(ih, int(round((cy + ch) * ih)))
                else:
                    x0, y0 = max(0, int(round(cx))), max(0, int(round(cy)))
                    x1, y1 = min(iw, int(round(cx + cw))), min(ih, int(round(cy + ch)))
                ref_raw = ref_raw.crop((x0, y0, max(x0 + 8, x1), max(y0 + 8, y1)))
        ref_im = ref_raw.resize((vw, vh), Image.Resampling.LANCZOS)
        live_im = Image.open(ren["pngPath"]).convert("RGB").resize((vw, vh), Image.Resampling.LANCZOS)
        if args.region:
            rx, ry, rw, rh = [int(round(float(v))) for v in args.region.split(",")[:4]]
            rx, ry = max(0, min(vw - 8, rx)), max(0, min(vh - 8, ry))
            rw, rh = max(8, min(vw - rx, rw)), max(8, min(vh - ry, rh))
        else:
            rx, ry, rw, rh = 0, 0, vw, vh
        rc, lc = ref_im.crop((rx, ry, rx + rw, ry + rh)), live_im.crop((rx, ry, rx + rw, ry + rh))
        ra, la = np.asarray(rc, dtype=np.float32), np.asarray(lc, dtype=np.float32)
        loc_mae = float(np.abs(ra - la).mean())
        ga, gb = ra.mean(axis=2).ravel(), la.mean(axis=2).ravel()
        loc_corr = float(np.corrcoef(ga, gb)[0, 1]) if (float(ga.std()) > 1e-4 and float(gb.std()) > 1e-4) else 0.0
        if args.stretch_bg:
            def _stretch(im: Image.Image) -> Image.Image:
                arr = np.asarray(im, dtype=np.float32)
                st = np.clip((arr - 210.0) * (255.0 / 45.0), 0.0, 255.0).astype(np.uint8)
                return Image.fromarray(st, mode="RGB")
            rc, lc = _stretch(rc), _stretch(lc)
        zf = max(1.0, min(5.0, float(args.zoom or 3.0)))
        zw, zh = max(60, int(round(rw * zf))), max(60, int(round(rh * zf)))
        rc_z = rc.resize((zw, zh), Image.Resampling.LANCZOS)
        lc_z = lc.resize((zw, zh), Image.Resampling.LANCZOS)
        ov_z = Image.blend(rc_z, lc_z, 0.5)
        gap, pad, hdr = 14, 12, 28
        strip = Image.new("RGB", (pad * 2 + zw * 3 + gap * 2, pad * 2 + hdr + zh), (244, 246, 249))
        dr = ImageDraw.Draw(strip)
        tag = "STRETCH 210-255" if args.stretch_bg else f"{zf:.1f}x"
        for i, (lbl, im_p) in enumerate([(f"TARGET ({rx},{ry},{rw}x{rh}) {tag}", rc_z), ("SCIFIGURESTUDIO LIVE", lc_z), (f"50/50 OVERLAY (MAE={loc_mae:.1f} Corr={loc_corr:.3f})", ov_z)]):
            ox = pad + i * (zw + gap)
            dr.text((ox + 2, pad + 5), lbl, fill=(30, 41, 59))
            strip.paste(im_p, (ox, pad + hdr))
            # Subtle 20px canvas coordinate ticks along top & left
            for tx in range(0, rw, 20):
                px = ox + int(round(tx * zf))
                dr.line([(px, pad + hdr), (px, pad + hdr + 5)], fill=(148, 163, 184), width=1)
            for ty in range(0, rh, 20):
                py = pad + hdr + int(round(ty * zf))
                dr.line([(ox, py), (ox + 5, py)], fill=(148, 163, 184), width=1)
        out_p = pathlib.Path(args.out) if args.out else pathlib.Path(ren["pngPath"]).with_name(f"{fig_id}_zoom_{rx}_{ry}_{rw}x{rh}{'_st' if args.stretch_bg else ''}.png")
        out_p.parent.mkdir(parents=True, exist_ok=True)
        strip.save(out_p, format="PNG")
        print(json.dumps({"ok": True, "zoomPath": str(out_p), "region": [rx, ry, rw, rh], "zoom": zf, "stretchBg": bool(args.stretch_bg), "localMae": round(loc_mae, 2), "localCorr": round(loc_corr, 4)}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "create":
        import time as _t
        instr_c = pathlib.Path(args.instruction_file).read_text(encoding="utf-8-sig").strip() if args.instruction_file else args.instruction
        fid_c = args.fig
        if not fid_c:
            nf = _http_json(f"{srv}/api/figures/new", {"name": args.name, "width": args.width, "height": args.height})
            if not nf.get("ok"):
                print(json.dumps(nf, ensure_ascii=False, indent=2))
                return 1
            fid_c = nf["figure"]["id"]
        run = _http_json(f"{srv}/api/ai/run", {
            "figId": fid_c, "instruction": instr_c, "selectedIds": [],
            "refImagePath": "", "resetSession": True, "effort": args.effort,
            "styleProfile": args.profile, "blindCreate": True,
        }, timeout=30)
        if not run.get("ok"):
            print(json.dumps({**run, "figId": fid_c}, ensure_ascii=False, indent=2))
            return 1
        rid = run["runId"]
        t0 = _t.monotonic()
        st: Dict[str, Any] = {}
        last_stage = ""
        while _t.monotonic() - t0 < max(60, int(args.timeout or 1560)):
            _t.sleep(4)
            st = _http_json(f"{srv}/api/ai/status?runId={rid}", timeout=30)
            stg = str(st.get("stage") or "")
            if stg and stg != last_stage:
                last_stage = stg
                print(f"[{int(_t.monotonic() - t0)}s] {stg}", file=sys.stderr, flush=True)
            if not st.get("running"):
                break
        ren = _http_json(f"{srv}/api/render", {"figId": fid_c, "outPath": args.out_png, "scale": 2.5}, timeout=120)
        pptx_out = ""
        if args.out_pptx and ren.get("svgPath") and pathlib.Path(ren["svgPath"]).exists():
            svg_txt = pathlib.Path(ren["svgPath"]).read_text(encoding="utf-8")
            ex = _http_json(f"{srv}/api/export/pptx", {"figId": fid_c, "svg": svg_txt}, timeout=120)
            ex_path = ex.get("pptxPath") or ex.get("path") or ""
            if ex.get("ok") and ex_path:
                import shutil as _sh
                pathlib.Path(args.out_pptx).parent.mkdir(parents=True, exist_ok=True)
                _sh.copy2(ex_path, args.out_pptx)
                pptx_out = args.out_pptx
        out_obj = {"ok": bool(st.get("ok") and ren.get("ok") and int(ren.get("elementCount") or 0) > 0), "figId": fid_c, "runId": rid, "profile": args.profile, "elapsedSec": round(_t.monotonic() - t0, 1), "ai": st, "render": ren, "pptxPath": pptx_out}
        print(json.dumps(out_obj, ensure_ascii=False, indent=2))
        return 0 if out_obj["ok"] else 1

    if args.cmd == "export":
        fid_e = _resolve_fig(srv, args.fig)
        ren = _http_json(f"{srv}/api/render", {"figId": fid_e, "outPath": args.out_png, "scale": args.scale}, timeout=120)
        pptx_out = ""
        if args.out_pptx and ren.get("svgPath") and pathlib.Path(ren["svgPath"]).exists():
            svg_txt = pathlib.Path(ren["svgPath"]).read_text(encoding="utf-8")
            ex = _http_json(f"{srv}/api/export/pptx", {"figId": fid_e, "svg": svg_txt}, timeout=120)
            ex_path = ex.get("pptxPath") or ex.get("path") or ""
            if ex.get("ok") and ex_path:
                import shutil as _sh
                pathlib.Path(args.out_pptx).parent.mkdir(parents=True, exist_ok=True)
                _sh.copy2(ex_path, args.out_pptx)
                pptx_out = args.out_pptx
        print(json.dumps({"ok": bool(ren.get("ok")), "figId": fid_e, "pngPath": ren.get("pngPath", ""), "svgPath": ren.get("svgPath", ""), "pptxPath": pptx_out}, ensure_ascii=False, indent=2))
        return 0 if ren.get("ok") else 1

    if args.cmd == "assist":
        import time as _t
        instr_a = pathlib.Path(args.instruction_file).read_text(encoding="utf-8-sig").strip() if args.instruction_file else args.instruction
        sel = [x.strip() for x in args.ids.split(",") if x.strip()]
        run = _http_json(f"{srv}/api/ai/run", {
            "figId": fig_id, "instruction": instr_a, "selectedIds": sel,
            "refImagePath": args.ref, "resetSession": args.reset_session, "effort": args.effort,
            "styleProfile": args.profile,
        }, timeout=30)
        if not run.get("ok"):
            print(json.dumps(run, ensure_ascii=False, indent=2))
            return 1
        rid = run["runId"]
        t0 = _t.monotonic()
        last_stage = ""
        while _t.monotonic() - t0 < max(60, int(args.timeout or 1560)):
            _t.sleep(3)
            st = _http_json(f"{srv}/api/ai/status?runId={rid}", timeout=30)
            stg = str(st.get("stage") or "")
            if stg and stg != last_stage:
                last_stage = stg
                print(f"[{int(_t.monotonic() - t0)}s] {stg}", file=sys.stderr, flush=True)
            if not st.get("running"):
                print(json.dumps(st, ensure_ascii=False, indent=2))
                return 0 if st.get("ok") else 1
        print(json.dumps({"ok": False, "error": "assist timeout", "runId": rid}, ensure_ascii=False))
        return 1

    if args.cmd == "save-template":
        gate_ren: Dict[str, Any] = {}
        if args.builtin:
            gate_ren = _http_json(f"{srv}/api/render", {"figId": fig_id, "scale": 1.5}, timeout=90)
            fails = {
                k: int(gate_ren.get(k) or 0)
                for k in ("overlapCount", "textLineHitCount", "textBorderHitCount", "oobCount", "stickFigureCount", "placeholderDotCount")
                if int(gate_ren.get(k) or 0) > 0
            }
            if fails and not args.allow_draft:
                print(json.dumps({"ok": False, "code": "ERR_TEMPLATE_GATE", "error": "Built-in template gate blocked: fix all visual/geometric defects first.", "metrics": fails}, ensure_ascii=False, indent=2))
                return 2
        boot = _http_json(f"{srv}/api/bootstrap?fig={fig_id}")
        sc = (boot.get("scenes") or {}).get(fig_id) or {}
        fig_meta = next((f for f in ((boot.get("payload") or {}).get("figures") or []) if f.get("id") == fig_id), {})
        items = sc.get("addedItems") or []
        tpl_payload = {
            "id": args.id, "name": args.name, "category": args.category, "venue": args.venue,
            "desc": args.desc, "sourceRef": args.source_ref, "reusableSlots": args.reusable_slots,
            "tags": args.tags, "width": fig_meta.get("width", 900), "height": fig_meta.get("height", 540),
            "items": items,
        }
        res = _http_json(f"{srv}/api/templates", tpl_payload)
        if args.builtin and res.get("ok"):
            bp = pathlib.Path(__file__).resolve().parent / "web" / "assets" / "templates_benchmark.json"
            cur_list = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else []
            cat_map = {"mcm_framework": "flowchart", "mcm_plot": "mcm_cumcm", "cumcm_plot": "mcm_cumcm", "nsfc_arch": "roadmap", "journal_fig": "architecture"}
            entry = dict(res.get("template") or tpl_payload)
            entry["cat"] = cat_map.get(args.category, args.category if args.category in ("isometric", "flowchart", "architecture", "mcm_cumcm", "roadmap", "radial", "pathway", "lens", "diagram") else "mcm_cumcm")
            entry["benchmark"] = True
            entry["status"] = "pending_review" if args.allow_draft else "verified"
            cur_list = [t for t in cur_list if str(t.get("id")) != str(entry.get("id"))]
            cur_list.append(entry)
            bp.write_text(json.dumps(cur_list, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(json.dumps({"ok": res.get("ok"), "id": (res.get("template") or {}).get("id"), "builtinSynced": bool(args.builtin and res.get("ok")), "status": "pending_review" if args.allow_draft else "verified", "totalCustom": len(res.get("templates") or [])}, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "inspect":
        res = _http_json(f"{srv}/api/inspect?fig={fig_id}")
        if args.full or "error" in res:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if "error" not in res else 1
        boot = _http_json(f"{srv}/api/bootstrap?fig={fig_id}")
        added_map = {
            str(it.get("id") or ""): it
            for it in (((boot.get("scenes") or {}).get(fig_id) or {}).get("addedItems") or [])
            if isinstance(it, dict)
        }
        if args.ids:
            want = [x.strip() for x in args.ids.replace(" ", ",").split(",") if x.strip()]
            items_out = []
            for wid in want:
                it = added_map.get(wid)
                if not it:
                    continue
                cleaned = {}
                for k, v in it.items():
                    if k in ("dataUri", "chartSvg", "mathSvg", "svg"):
                        continue
                    if k == "svgMarkup" and isinstance(v, str) and len(v) > 3200:
                        cleaned[k] = v[:3200] + "...(truncated)"
                    else:
                        cleaned[k] = v
                items_out.append(cleaned)
            print(json.dumps({"ok": True, "figId": fig_id, "count": len(items_out), "items": items_out}, ensure_ascii=False, indent=2))
            return 0
        els = res.get("elements") or []
        rows = []
        for e in els:
            eid = str(e.get("id") or "")
            kind = str(e.get("addType") or e.get("kind") or "")
            lbl = (e.get("label") or e.get("text") or "")[:24].replace("\n", " ")
            bb = e.get("bbox") or {}
            extra = ""
            it = added_map.get(eid) or {}
            if kind == "text":
                extra = f"|fs={it.get('fontSize','')} fw={it.get('fontWeight','')} ff={it.get('fontFamily','')} col={it.get('colorHex','')} rot={it.get('rotate',0)}"
            elif kind == "connector":
                extra = f"|st={it.get('connStyle',it.get('style',''))} sw={it.get('strokeWidth','')} col={it.get('strokeHex',it.get('colorHex',''))} dash={it.get('strokeDash',it.get('dash','none'))}"
            elif kind == "chart":
                cspec = it.get("chartSpec") if isinstance(it.get("chartSpec"), dict) else {}
                extra = f"|ct={cspec.get('chartType', it.get('chartType', ''))} bl={cspec.get('borderless', it.get('borderless', False))}"
            elif kind == "shape":
                extra = f"|sh={it.get('shapeType',it.get('shape',''))} fill={it.get('fillHex','')} sm={it.get('strokeMode','solid')} st={it.get('strokeHex','')} sw={it.get('strokeWidth','')} dash={it.get('dash','none')}"
            elif kind == "image":
                extra = f"|op={it.get('opacity',1)} clip={it.get('clipShape','none')} soft={it.get('softEdge',False)}"
            elif kind == "raw_svg":
                extra = f"|col={it.get('colorHex','')} op={it.get('fillOpacity',1)}"
            elif kind == "formula":
                extra = f"|fs={it.get('fontSize','')} tex={str(it.get('latex',''))[:28]}"
            rows.append(
                f"{eid}|{kind}|{lbl}|xywh=({round(bb.get('x', 0))},{round(bb.get('y', 0))},{round(bb.get('w', 0))},{round(bb.get('h', 0))}){extra}"
            )
        summary = {
            "ok": res.get("ok"), "figId": res.get("figId"), "figName": res.get("figName"),
            "size": f"{res.get('width')}x{res.get('height')}", "elementCount": len(els),
            "diagnostics": res.get("diagnostics") or [],
            "elements": rows,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return 0

    ops: List[Dict[str, Any]] = []
    note = "AI 调用画布工具"
    if args.cmd == "apply":
        note = args.note
        if args.ops_file:
            ops = json.loads(pathlib.Path(args.ops_file).read_text(encoding="utf-8-sig"))
        elif args.ops:
            try:
                ops = json.loads(args.ops)
            except json.JSONDecodeError as exc:
                print(json.dumps({"ok": False, "error": f"Invalid --ops JSON ({exc}). Always write ops to a JSON file and pass --ops-file on Windows PowerShell."}, ensure_ascii=False))
                return 1
    elif args.cmd == "move":
        note = f"AI 移动 {args.id}"
        ops = [{"op": "move", "id": args.id, "dx": args.dx, "dy": args.dy}]
    elif args.cmd == "align":
        note = f"AI 对齐分布 ({args.mode})"
        ops = [{"op": "align_distribute", "mode": args.mode, "ids": args.ids}]
    elif args.cmd == "edit-text":
        note = f"AI 修改文字 {args.id}"
        op: Dict[str, Any] = {"op": "edit_text", "id": args.id}
        if args.text is not None:
            op["text"] = args.text
        if args.color is not None:
            op["color"] = args.color
        if args.bold is not None:
            op["bold"] = args.bold
        if args.white_halo is not None:
            op["white_halo"] = args.white_halo
        ops = [op]
    elif args.cmd == "add-connector":
        note = f"AI 添加{args.style}连线"
        ops = [{
            "op": "add_connector", "from_id": args.from_id, "to_id": args.to_id,
            "x1": args.x1, "y1": args.y1, "x2": args.x2, "y2": args.y2,
            "style": args.style, "color": args.color, "width": args.width,
            "dash": args.dash, "start_marker": args.start_marker, "end_marker": args.end_marker,
        }]
    elif args.cmd == "add-shape":
        note = f"AI 添加形状 {args.shape}"
        ops = [{
            "op": "add_shape", "shape": args.shape, "x": args.x, "y": args.y, "w": args.w, "h": args.h,
            "wrap_ids": args.wrap_ids, "fill": args.fill, "stroke": args.stroke, "dash": args.dash,
        }]
    elif args.cmd == "format-paint":
        note = f"AI 格式刷同步 {len(args.targets)} 项"
        ops = [{"op": "format_paint", "source_id": args.source, "target_ids": args.targets}]
    elif args.cmd == "swap-asset":
        note = f"AI 替换素材 {args.id}"
        ops = [{"op": "swap_asset", "id": args.id, "asset_id": args.asset_id, "asset_path": args.asset_path, "asset_name": args.name}]
    elif args.cmd == "rollback":
        note = "AI 回滚上一步"
        ops = [{"op": "rollback"}]

    res = _http_json(f"{srv}/api/ops", {"figId": fig_id, "actor": "ai", "note": note, "ops": ops})
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
