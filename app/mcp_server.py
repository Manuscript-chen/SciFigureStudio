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
            fid = _resolve_fig(args.get("fig_id", ""))
            if name == "canvas_inspect":
                out = _http_json(f"{SERVER_URL}/api/inspect?fig={fid}")
            elif name == "canvas_apply_ops":
                out = _http_json(f"{SERVER_URL}/api/ops", {
                    "figId": fid, "actor": "ai",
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
