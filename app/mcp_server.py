#!/usr/bin/env python3
"""Zero-dependency stdio MCP Server (JSON-RPC 2.0) exposing SciFigureStudio's live canvas
basic tools directly to Antigravity (`agy mcp add sci-figure-studio ...`) or any MCP client!

Zero extra API keys: uses your existing Antigravity/IDE agent to operate the open desktop window live."""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from typing import Any, Dict

SERVER_URL = os.environ.get("SCI_STUDIO_URL", "http://127.0.0.1:8788").rstrip("/")

TOOLS = [
    {
        "name": "canvas_inspect",
        "description": "Inspect the live open SciFigureStudio figure: all elements, exact bboxes, human locks, queued AI tasks, geometric collision/punctuation diagnostics, and remembered project/user preferences.",
        "inputSchema": {
            "type": "object",
            "properties": {"fig_id": {"type": "string", "description": "Optional figure ID (defaults to active figure in open app)."}},
        },
    },
    {
        "name": "canvas_apply_ops",
        "description": "Apply one or more WPS-isomorphic basic canvas operations live on the open desktop window (move, place_near, resize, edit_text, add_text, add_shape, add_connector, align_distribute, format_paint, group, ungroup, z_order, swap_asset, restyle, delete, clear_ai_task, rollback). Respects human-locked items and creates a single Ctrl+Z undo checkpoint for the user.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fig_id": {"type": "string", "description": "Optional figure ID (defaults to active figure)."},
                "note": {"type": "string", "description": "Short Chinese summary shown in the user's undo history."},
                "ops": {"type": "array", "items": {"type": "object"}, "description": "List of atomic canvas op dicts."},
            },
            "required": ["ops"],
        },
    },
    {
        "name": "canvas_match_prototypes",
        "description": "Match a scientific expression intent against SciFigureStudio's Scene-Structure Design Prototype Library using one on-demand style profile (mcm, cumcm, nsfc, nature_science, or auto).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "intent": {"type": "string", "description": "Scientific narrative logic or figure goal."},
                "profile": {"type": "string", "enum": ["auto", "mcm", "cumcm", "nsfc", "nature_science"], "default": "auto"},
                "top_k": {"type": "integer", "default": 3},
            },
            "required": ["intent"],
        },
    },
    {
        "name": "canvas_search_refs",
        "description": "Search open-access paper reference figures (dual-channel OA + web fallback), open-licensed icons/photos (mode='asset'), or georeferenced map tiles (mode='map_tile') inside SciFigureStudio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["paper", "asset", "map_tile"], "default": "paper"},
                "query": {"type": "string"},
                "kind": {"type": "string", "enum": ["all", "icon", "photo", "svg"], "default": "all"},
                "journal": {"type": "string"},
                "fig_type": {"type": "string"},
                "bbox": {"type": "string", "description": "lon0,lat0,lon1,lat1 for map_tile mode"},
                "style": {"type": "string", "default": "street_nolabels"},
                "max_results": {"type": "integer", "default": 4},
            },
            "required": ["query"],
        },
    },
    {
        "name": "canvas_create_blind",
        "description": "Invoke SciFigureStudio's zero-reference autonomous figure creation loop (anchor -> design plan -> native editable build -> 6-dim aesthetic self-audit) with a single lightweight on-demand style profile (mcm, cumcm, nsfc, nature_science, or auto). Designed for external writing skills (mcm-paper-writer, cumcm-paper-writer, dachuang-proposal-writer).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "instruction": {"type": "string", "description": "Single-figure logic, paper excerpt, or raw CSV data brief (no target reference image needed)."},
                "profile": {"type": "string", "enum": ["auto", "mcm", "cumcm", "nsfc", "nature_science"], "default": "auto"},
                "fig_id": {"type": "string", "description": "Optional existing figure ID; creates a blank figure if omitted."},
                "name": {"type": "string", "default": "原创科研配图"},
                "width": {"type": "integer", "default": 960},
                "height": {"type": "integer", "default": 580},
                "effort": {"type": "string", "enum": ["low", "medium", "high"], "default": "medium"},
                "out_png": {"type": "string", "description": "Optional output PNG path after completion."},
            },
            "required": ["instruction"],
        },
    },
    {
        "name": "canvas_render_audit",
        "description": "Render live SciFigureStudio figure to high-DPI PNG/SVG and return all 6 geometric/realism audit metrics (overlapCount, textLineHitCount, textBorderHitCount, oobCount, stickFigureCount, placeholderDotCount).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fig_id": {"type": "string"},
                "out_path": {"type": "string"},
                "compare_ref": {"type": "string"},
                "scale": {"type": "number", "default": 2.0},
            },
        },
    },
]


def _http_json(url: str, payload: Any = None) -> Dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json; charset=utf-8"} if data else {},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _resolve_fig(fid: str) -> str:
    if fid:
        return fid
    boot = _http_json(f"{SERVER_URL}/api/bootstrap")
    figs = (boot.get("payload") or {}).get("figures") or []
    return boot.get("activeFigId") or (figs[0]["id"] if figs else "")


def _handle(msg: Dict[str, Any]) -> Dict[str, Any] | None:
    mid = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "sci-figure-studio-mcp", "version": "1.0.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            if name == "canvas_match_prototypes":
                out = _http_json(f"{SERVER_URL}/api/ai/prototypes", {
                    "intent": args.get("intent", ""), "profile": args.get("profile", "auto"), "topK": int(args.get("top_k") or 3),
                })
            elif name == "canvas_search_refs":
                out = _http_json(f"{SERVER_URL}/api/ai/search", {
                    "mode": args.get("mode", "paper"), "query": args.get("query", ""), "kind": args.get("kind", "all"),
                    "journal": args.get("journal", ""), "figType": args.get("fig_type", ""),
                    "bbox": args.get("bbox", ""), "style": args.get("style", "street_nolabels"),
                    "maxResults": int(args.get("max_results") or 4), "download": True,
                })
            elif name == "canvas_create_blind":
                import time as _t
                fid_c = str(args.get("fig_id") or "").strip()
                if not fid_c:
                    nf = _http_json(f"{SERVER_URL}/api/figures/new", {
                        "name": args.get("name") or "原创科研配图",
                        "width": int(args.get("width") or 960), "height": int(args.get("height") or 580),
                    })
                    fid_c = (nf.get("figure") or {}).get("id", "")
                run = _http_json(f"{SERVER_URL}/api/ai/run", {
                    "figId": fid_c, "instruction": args.get("instruction", ""), "selectedIds": [],
                    "refImagePath": "", "resetSession": True, "effort": args.get("effort") or "medium",
                    "styleProfile": args.get("profile") or "auto", "blindCreate": True,
                })
                if run.get("ok"):
                    rid = run["runId"]
                    t0 = _t.monotonic()
                    st = {}
                    while _t.monotonic() - t0 < 1500:
                        _t.sleep(4)
                        st = _http_json(f"{SERVER_URL}/api/ai/status?runId={rid}")
                        if not st.get("running"):
                            break
                    ren = _http_json(f"{SERVER_URL}/api/render", {"figId": fid_c, "outPath": args.get("out_png", ""), "scale": 2.5})
                    out = {"ok": bool(st.get("ok") and ren.get("ok")), "figId": fid_c, "profile": args.get("profile", "auto"), "ai": st, "render": ren}
                else:
                    out = run
            elif name == "canvas_render_audit":
                fid = _resolve_fig(args.get("fig_id", ""))
                out = _http_json(f"{SERVER_URL}/api/render", {
                    "figId": fid, "outPath": args.get("out_path", ""), "compareRef": args.get("compare_ref", ""),
                    "scale": float(args.get("scale") or 2.0),
                })
            else:
                fid = _resolve_fig(args.get("fig_id", ""))
                if name == "canvas_inspect":
                    out = _http_json(f"{SERVER_URL}/api/inspect?fig={fid}")
                elif name == "canvas_apply_ops":
                    out = _http_json(f"{SERVER_URL}/api/ops", {
                        "figId": fid, "actor": "ai", "entryPoint": "mcp",
                        "note": args.get("note") or "AI 协助修改",
                        "ops": args.get("ops") or [],
                    })
                else:
                    out = {"error": f"Unknown tool: {name}"}
            return {
                "jsonrpc": "2.0", "id": mid,
                "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0", "id": mid,
                "result": {"isError": True, "content": [{"type": "text", "text": f"SciFigureStudio server unreachable at {SERVER_URL}: {exc}"}]},
            }
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main() -> int:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stderr.write(f"[mcp] ignored invalid JSON line: {exc}\n")
            continue
        resp = _handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
