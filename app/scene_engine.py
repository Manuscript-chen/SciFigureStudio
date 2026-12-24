"""Canonical live-canvas scene state store, 12 WPS-isomorphic AI tool operations,
geometric collision/alignment inspector, human edit-trace extractor, and 3-tier learning memory."""
from __future__ import annotations

import base64
import copy
import datetime
import logging
import os
import pathlib
import re
import sys
import uuid
from typing import Any, Dict, List, Optional, Tuple

from ai_prompts import build_canvas_ai_prompt
from learning_memory import (
    extract_edit_trace as _extract_edit_trace,
    get_relevant_memories as _get_relevant_memories,
    save_learning_decisions as _save_learning_decisions,
)
from math_renderer import render_latex_svg
from scene_ops_extra import exec_extra_op
from storage_guard import (
    append_custom_figure,
    atomic_write_json,
    load_custom_figures,
    load_json_checked,
    validate_safe_path,
)

LOGGER = logging.getLogger("scifigure.scene")

APP_ROOT = pathlib.Path(__file__).resolve().parent.parent
EXPORTERS_DIR = pathlib.Path(__file__).resolve().parent / "exporters"
ALLOWED_ASSET_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}


def _now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def empty_scene(fig_id: str) -> Dict[str, Any]:
    return {
        "schema": "sci-figure-studio-scene-v1",
        "figId": fig_id,
        "version": 1,
        "updatedAt": _now_iso(),
        "paletteId": "original",
        "canvasBgId": "pure_white",
        "aiDirection": "保持原方向",
        "aiSize": "保持原比例",
        "blocks": {},
        "addedItems": [],
        "groups": [],
        "aiRegions": [],
        "geometry": {},
        "aiUndoCount": 0,
        "aiHistory": [],
        "checkpoints": [],
    }


def default_block_state() -> Dict[str, Any]:
    return {
        "dx": 0, "dy": 0, "scale": 1.0, "rotate": 0, "flipX": False,
        "opacity": None, "zOffset": 0, "hidden": False, "locked": False,
        "styleId": "keep", "colorHex": "", "strokeHex": "", "fillOpacity": None,
        "rx": None, "strokeDash": "", "strokeWidth": 0,
        "startMarker": "keep", "endMarker": "keep", "arrowMode": "keep",
        "rasterTone": "orig", "crop": None,
        "assetId": "", "assetName": "", "customAssetUri": "",
        "textEdit": None, "fontFamily": "", "fontDelta": 0,
        "boldToggle": None, "italicToggle": None, "underlineToggle": None,
        "textAlign": "", "lineHeight": None, "whiteHalo": False,
        "boxFill": "", "boxStroke": "",
        "aiSearch": {"enabled": False, "source": "open_svg", "keywords": "", "detail": ""},
        "aiCreate": {"enabled": False, "track": "custom_vector", "detail": ""},
    }


class SceneStore:
    """Manages one active project's figures, live scenes, atomic AI ops, and 3-tier learning memory."""

    def __init__(self, project_dir: pathlib.Path):
        self.project_dir = project_dir.resolve()
        self.scenes_dir = self.project_dir / "editable" / ".studio_scenes"
        self.scenes_dir.mkdir(parents=True, exist_ok=True)
        self.payload: Dict[str, Any] = {}
        self.scenes: Dict[str, Dict[str, Any]] = {}
        self.blocked_ref_hashes: set[str] = set()
        self.reload_project()

    def reload_project(self) -> Dict[str, Any]:
        if str(EXPORTERS_DIR) not in sys.path:
            sys.path.insert(0, str(EXPORTERS_DIR))
        import build_figure_studio as bfs

        manifest_p = self.project_dir / "editable" / "slot_manifest.json"
        extra_assets = []
        swap_bank = self.project_dir / "editable" / "swap_bank"
        if swap_bank.exists():
            extra_assets.append(swap_bank)
        self.payload = bfs.collect_project_payload(
            project_dir=self.project_dir,
            extra_svg_dirs=[],
            extra_icon_dirs=[],
            extra_asset_dirs=extra_assets,
            max_figs=24,
            slot_manifest_path=manifest_p if manifest_p.exists() else None,
        )
        if not self.payload.get("figures"):
            self.payload["figures"] = [{
                "id": "fig_blank_1",
                "name": "新建科研画布",
                "fileName": "blank_figure.svg",
                "viewBox": "0 0 900 540",
                "width": 900,
                "height": 540,
                "defs": "",
                "passiveUnder": "",
                "passiveOver": "",
                "blocks": [],
            }]
        for cfig in load_custom_figures(self.scenes_dir):
            if isinstance(cfig, dict) and cfig.get("id") and not any(f.get("id") == cfig["id"] for f in self.payload["figures"]):
                self.payload["figures"].append(cfig)
        self.scenes = {}
        for fig in self.payload["figures"]:
            fid = fig["id"]
            self.scenes[fid] = self._load_scene(fid)
        return self.payload

    def create_blank_figure(self, name: str = "新建科研画布", width: int = 900, height: int = 540) -> Dict[str, Any]:
        fig = append_custom_figure(self.scenes_dir, name=name, width=width, height=height)
        self.payload.setdefault("figures", []).append(fig)
        self.scenes[fig["id"]] = self._load_scene(fig["id"])
        return fig

    def _scene_path(self, fig_id: str) -> pathlib.Path:
        safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", fig_id)
        return self.scenes_dir / f"{safe}_scene.json"

    def _load_scene(self, fig_id: str) -> Dict[str, Any]:
        sc = load_json_checked(self._scene_path(fig_id), empty_scene(fig_id), LOGGER)
        base = empty_scene(fig_id)
        if isinstance(sc, dict):
            base.update(sc)
        base["figId"] = fig_id
        return base

    def get_scene(self, fig_id: str) -> Dict[str, Any]:
        if fig_id not in self.scenes:
            self.scenes[fig_id] = self._load_scene(fig_id)
        return self.scenes[fig_id]

    def save_scene(self, fig_id: str, new_scene: Dict[str, Any], bump_version: bool = True) -> Dict[str, Any]:
        cur = self.get_scene(fig_id)
        merged = empty_scene(fig_id)
        merged.update(cur)
        if isinstance(new_scene, dict):
            merged.update(new_scene)
        merged["figId"] = fig_id
        if bump_version:
            merged["version"] = int(cur.get("version", 1)) + 1
        merged["updatedAt"] = _now_iso()
        self.scenes[fig_id] = merged
        atomic_write_json(self._scene_path(fig_id), merged)
        return merged

    def get_figure_meta(self, fig_id: str) -> Optional[Dict[str, Any]]:
        for f in self.payload.get("figures", []):
            if f["id"] == fig_id:
                return f
        return None

    def _find_item(self, fig_id: str, item_id: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        sc = self.get_scene(fig_id)
        for it in sc.get("addedItems", []):
            if it.get("id") == item_id:
                return "added", it
        for reg in sc.get("aiRegions", []):
            if reg.get("id") == item_id:
                return "region", reg
        fig = self.get_figure_meta(fig_id)
        if fig:
            for blk in fig.get("blocks", []):
                if blk.get("id") == item_id:
                    return "block", blk
        return "none", None

    def _is_locked(self, sc: Dict[str, Any], item_id: str) -> bool:
        for it in sc.get("addedItems", []):
            if it.get("id") == item_id:
                return bool(it.get("locked", False))
        bc = sc.get("blocks", {}).get(item_id)
        return bool(bc and bc.get("locked", False))

    def _get_bbox(self, sc: Dict[str, Any], item_id: str) -> Optional[Dict[str, float]]:
        g = sc.get("geometry", {}).get(item_id)
        if g and g.get("w", 0) > 0:
            return {"x": float(g["x"]), "y": float(g["y"]), "w": float(g["w"]), "h": float(g["h"])}
        for it in sc.get("addedItems", []):
            if it.get("id") == item_id:
                if it.get("addType") == "connector":
                    x0 = min(it.get("x", 0), it.get("x2", 0))
                    y0 = min(it.get("y", 0), it.get("y2", 0))
                    return {
                        "x": float(x0), "y": float(y0),
                        "w": float(abs(it.get("x2", 0) - it.get("x", 0)) or 4),
                        "h": float(abs(it.get("y2", 0) - it.get("y", 0)) or 4),
                    }
                return {"x": float(it.get("x", 0)), "y": float(it.get("y", 0)), "w": float(it.get("w", 100)), "h": float(it.get("h", 36))}
        for reg in sc.get("aiRegions", []):
            if reg.get("id") == item_id and reg.get("rect"):
                r = reg["rect"]
                return {"x": float(r["x"]), "y": float(r["y"]), "w": float(r["w"]), "h": float(r["h"])}
        return None

    # ------------------------------------------------------------------
    # Single-Owner Transparent AI Context Builder (Used by both /api/ai/run and /api/ai/preview)
    # ------------------------------------------------------------------
    def build_ai_prompt(
        self,
        fig_id: str,
        instruction: str,
        selected_ids: List[str],
        server_url: str,
        ref_image_path: str = "",
    ) -> Dict[str, Any]:
        fig = self.get_figure_meta(fig_id) or {"id": fig_id, "name": fig_id}
        tools_py = APP_ROOT / "app" / "studio_tools.py"
        return build_canvas_ai_prompt(
            fig, self.get_scene(fig_id), instruction, selected_ids, server_url, tools_py,
            self.get_relevant_memories(), ref_image_path=ref_image_path,
        )

    # ------------------------------------------------------------------
    # AI Perception: inspect_scene (Exact Geometry + Collision/Alignment Diagnostics)
    # ------------------------------------------------------------------
    def inspect_scene(self, fig_id: str) -> Dict[str, Any]:
        fig = self.get_figure_meta(fig_id)
        if not fig:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown figId: {fig_id}"}
        sc = self.get_scene(fig_id)
        vw, vh = float(fig.get("width", 900)), float(fig.get("height", 540))

        elements: List[Dict[str, Any]] = []
        text_boxes: List[Tuple[str, str, Dict[str, float]]] = []
        ai_tasks: List[Dict[str, Any]] = []

        for blk in fig.get("blocks", []):
            bid = blk["id"]
            bc = sc.get("blocks", {}).get(bid) or {}
            if bc.get("hidden"):
                continue
            bb = self._get_bbox(sc, bid)
            cur_text = bc.get("textEdit") if bc.get("textEdit") is not None else blk.get("origText") or blk.get("label", "")
            rec = {
                "id": bid, "source": "orig", "kind": blk.get("kind"),
                "label": blk.get("label", ""), "group": blk.get("group", ""),
                "text": cur_text if blk.get("kind") == "text" else "",
                "bbox": bb, "locked": bool(bc.get("locked")),
                "whiteHalo": bool(bc.get("whiteHalo")),
                "dx": bc.get("dx", 0), "dy": bc.get("dy", 0), "scale": bc.get("scale", 1.0),
            }
            elements.append(rec)
            if blk.get("kind") == "text" and bb:
                text_boxes.append((bid, cur_text, bb))
            if (bc.get("aiSearch") or {}).get("enabled"):
                ai_tasks.append({"id": bid, "label": blk.get("label"), "type": "search", **bc["aiSearch"], "bbox": bb})
            if (bc.get("aiCreate") or {}).get("enabled"):
                ai_tasks.append({"id": bid, "label": blk.get("label"), "type": "create", **bc["aiCreate"], "bbox": bb})

        for it in sc.get("addedItems", []):
            if it.get("hidden"):
                continue
            bb = self._get_bbox(sc, it["id"])
            rec = {
                "id": it["id"], "source": "added", "kind": it.get("kind"), "addType": it.get("addType"),
                "label": it.get("label", ""), "text": it.get("text", ""),
                "bbox": bb, "locked": bool(it.get("locked")),
            }
            elements.append(rec)
            if it.get("addType") == "text" and bb:
                text_boxes.append((it["id"], it.get("text", ""), bb))

        for reg in sc.get("aiRegions", []):
            bc = sc.get("blocks", {}).get(reg["id"]) or {}
            ai_tasks.append({
                "id": reg["id"], "label": reg.get("label"), "type": "region",
                "bbox": reg.get("rect"),
                "search": bc.get("aiSearch"), "create": bc.get("aiCreate"),
            })

        issues: List[Dict[str, Any]] = []
        for i in range(len(text_boxes)):
            id1, t1, b1 = text_boxes[i]
            if re.search(r"[\u4e00-\u9fff]{2,}\s+[\u4e00-\u9fff]{2,}", t1) and len(t1) >= 8:
                issues.append({"code": "SPACE_PUNCT_ZH", "id": id1, "text": t1, "hint": "Use Chinese '、' or '，' instead of spaces."})
            if b1["x"] < 2 or b1["y"] < 2 or b1["x"] + b1["w"] > vw - 2 or b1["y"] + b1["h"] > vh - 2:
                issues.append({"code": "OUT_OF_BOUNDS", "id": id1, "text": t1, "bbox": b1})
            for j in range(i + 1, len(text_boxes)):
                id2, t2, b2 = text_boxes[j]
                ox = min(b1["x"] + b1["w"], b2["x"] + b2["w"]) - max(b1["x"], b2["x"])
                oy = min(b1["y"] + b1["h"], b2["y"] + b2["h"]) - max(b1["y"], b2["y"])
                if ox > 2.5 and oy > 2.5:
                    issues.append({"code": "TEXT_OVERLAP", "ids": [id1, id2], "texts": [t1[:16], t2[:16]], "overlap": [round(ox, 1), round(oy, 1)]})

        return {
            "ok": True,
            "project": str(self.project_dir),
            "figId": fig_id, "figName": fig.get("name"), "viewBox": fig.get("viewBox"),
            "width": vw, "height": vh, "version": sc.get("version", 1),
            "aiDirection": sc.get("aiDirection"), "aiSize": sc.get("aiSize"),
            "elementCount": len(elements),
            "elements": elements,
            "groups": sc.get("groups", []),
            "aiTasks": ai_tasks,
            "diagnostics": issues,
            "memories": self.get_relevant_memories(),
        }

    # ------------------------------------------------------------------
    # 12 WPS-Isomorphic Atomic Canvas Operations
    # ------------------------------------------------------------------
    def apply_ops(self, fig_id: str, ops: List[Dict[str, Any]], actor: str = "ai", note: str = "", force: bool = False) -> Dict[str, Any]:
        sc = self.get_scene(fig_id)
        snap = copy.deepcopy({k: sc[k] for k in ("paletteId", "canvasBgId", "blocks", "addedItems", "groups", "aiRegions")})
        cps = sc.setdefault("checkpoints", [])
        cps.append({"ts": _now_iso(), "actor": actor, "note": note or f"{actor} 批量修改", "state": snap})
        if len(cps) > 25:
            del cps[:-25]

        results: List[Dict[str, Any]] = []
        for idx, op in enumerate(ops):
            act = (op.get("op") or "").strip().lower()
            try:
                res = self._exec_single_op(fig_id, sc, act, op, force=force)
                results.append({"index": idx, "op": act, **res})
            except (KeyError, TypeError, ValueError, OSError) as exc:
                LOGGER.warning("Op %s failed at index %d: %s", act, idx, exc)
                results.append({"index": idx, "op": act, "ok": False, "code": "ERR_INVALID_OP", "error": str(exc)})

        sc.setdefault("aiHistory", []).append({
            "ts": _now_iso(), "actor": actor, "note": note or f"{len(ops)} 项操作", "opsCount": len(ops),
        })
        saved = self.save_scene(fig_id, sc, bump_version=True)
        return {"ok": all(r.get("ok") for r in results), "version": saved["version"], "note": note, "results": results}

    def _ensure_bc(self, sc: Dict[str, Any], bid: str) -> Dict[str, Any]:
        bcs = sc.setdefault("blocks", {})
        if bid not in bcs:
            bcs[bid] = default_block_state()
        return bcs[bid]

    def _exec_single_op(self, fig_id: str, sc: Dict[str, Any], act: str, op: Dict[str, Any], force: bool) -> Dict[str, Any]:
        check_ids: List[str] = []
        for k in ("id", "target_id"):
            if op.get(k):
                check_ids.append(op[k])
        for k in ("ids", "target_ids"):
            if isinstance(op.get(k), list):
                check_ids.extend(op[k])
        if not force and act not in ("lock", "unlock", "rollback"):
            locked_hits = [cid for cid in check_ids if self._is_locked(sc, cid)]
            if locked_hits:
                return {
                    "ok": False,
                    "code": "ERR_LOCKED_BY_HUMAN",
                    "error": f"[LOCKED_BY_HUMAN] Cannot modify human-locked item(s): {locked_hits}",
                }

        extra_res = exec_extra_op(self, fig_id, sc, act, op, blocked_hashes=self.blocked_ref_hashes)
        if extra_res is not None:
            return extra_res

        if act == "move":
            tid = op["id"]
            dx, dy = float(op.get("dx", 0)), float(op.get("dy", 0))
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                it["x"] = round(it.get("x", 0) + dx, 1)
                it["y"] = round(it.get("y", 0) + dy, 1)
                if it.get("addType") == "connector":
                    it["x2"] = round(it.get("x2", 0) + dx, 1)
                    it["y2"] = round(it.get("y2", 0) + dy, 1)
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                bc["dx"] = round(float(bc.get("dx", 0)) + dx, 1)
                bc["dy"] = round(float(bc.get("dy", 0)) + dy, 1)
                return {"ok": True, "id": tid, "dx": bc["dx"], "dy": bc["dy"]}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Item not found: {tid}"}

        if act == "place_near":
            tid, ref_id = op["id"], op["ref_id"]
            side = op.get("side", "right")
            gap = float(op.get("gap", 12))
            tb, rb = self._get_bbox(sc, tid), self._get_bbox(sc, ref_id)
            if not tb or not rb:
                return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Missing bbox for {tid} or {ref_id}"}
            if side == "right":
                nx, ny = rb["x"] + rb["w"] + gap, rb["y"] + (rb["h"] - tb["h"]) / 2
            elif side == "left":
                nx, ny = rb["x"] - tb["w"] - gap, rb["y"] + (rb["h"] - tb["h"]) / 2
            elif side == "top":
                nx, ny = rb["x"] + (rb["w"] - tb["w"]) / 2, rb["y"] - tb["h"] - gap
            else:
                nx, ny = rb["x"] + (rb["w"] - tb["w"]) / 2, rb["y"] + rb["h"] + gap
            return self._exec_single_op(fig_id, sc, "move", {"id": tid, "dx": nx - tb["x"], "dy": ny - tb["y"]}, force)

        if act == "resize":
            tid = op["id"]
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                if "w" in op:
                    it["w"] = float(op["w"])
                if "h" in op:
                    it["h"] = float(op["h"])
                if "scale" in op and it.get("addType") == "text":
                    it["fontSize"] = max(8, round(it.get("fontSize", 13) * float(op["scale"])))
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                if "scale" in op:
                    bc["scale"] = round(float(op["scale"]), 3)
                if "rotate" in op:
                    bc["rotate"] = float(op["rotate"])
                return {"ok": True, "id": tid, "scale": bc["scale"]}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Item not found: {tid}"}

        if act == "edit_text":
            tid = op["id"]
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                if "text" in op:
                    it["text"] = str(op["text"])
                    it["label"] = it["text"][:16] or "文本框"
                for k, dst in [
                    ("font_size", "fontSize"), ("font_family", "fontFamily"),
                    ("bold", "bold"), ("italic", "italic"), ("underline", "underline"),
                    ("color", "colorHex"), ("align", "textAlign"), ("white_halo", "whiteHalo"),
                    ("box_fill", "boxFill"), ("box_stroke", "boxStroke"), ("rotate", "rotate"),
                ]:
                    if k in op:
                        it[dst] = op[k]
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                if "text" in op:
                    bc["textEdit"] = str(op["text"])
                if "font_delta" in op:
                    bc["fontDelta"] = int(op["font_delta"])
                if "font_family" in op:
                    bc["fontFamily"] = str(op["font_family"])
                if "bold" in op:
                    bc["boldToggle"] = bool(op["bold"])
                if "italic" in op:
                    bc["italicToggle"] = bool(op["italic"])
                if "underline" in op:
                    bc["underlineToggle"] = bool(op["underline"])
                if "color" in op:
                    bc["colorHex"] = str(op["color"])
                if "align" in op:
                    bc["textAlign"] = str(op["align"])
                if "white_halo" in op:
                    bc["whiteHalo"] = bool(op["white_halo"])
                return {"ok": True, "id": tid}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Text item not found: {tid}"}

        if act == "add_text":
            nid = f"add_txt_{uuid.uuid4().hex[:7]}"
            w, h = float(op.get("w", 140)), float(op.get("h", 30))
            x, y = float(op.get("x", 180)), float(op.get("y", 120))
            if op.get("near_id"):
                rb = self._get_bbox(sc, op["near_id"])
                if rb:
                    side = op.get("side", "top")
                    x = rb["x"] + rb["w"] / 2 - w / 2
                    y = (rb["y"] - h - 4) if side == "top" else (rb["y"] + rb["h"] + 4)
            item = {
                "id": nid, "isAdded": True, "addType": "text", "kind": "text",
                "label": str(op.get("text", "新文本框"))[:16],
                "x": round(x, 1), "y": round(y, 1),
                "w": w, "h": h,
                "text": str(op.get("text", "新文本框")),
                "fontFamily": str(op.get("font_family", "Noto Sans SC")),
                "fontSize": float(op.get("font_size", 12.5)),
                "bold": bool(op.get("bold", False)), "fontWeight": op.get("font_weight"),
                "italic": bool(op.get("italic", False)),
                "underline": bool(op.get("underline", False)),
                "textAlign": str(op.get("align", "middle")),
                "colorHex": str(op.get("color", "#0f172a")),
                "whiteHalo": bool(op.get("white_halo", False)),
                "boxFill": str(op.get("box_fill", "")),
                "boxStroke": str(op.get("box_stroke", "")),
                "borderWidth": float(op.get("border_width", 1.1)),
                "borderDash": str(op.get("border_dash", "none")),
                "lineHeight": float(op.get("line_height", 1.28)),
                "rx": float(op.get("rx", 5)),
                "rotate": float(op.get("rotate", 0)),
                "zOffset": int(op.get("z_offset", 28)),
                "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid}

        if act == "add_formula":
            latex = str(op.get("latex", "")).strip()
            col = str(op.get("color", "#0f172a"))
            fs = float(op.get("font_size", 16.0))
            rendered = render_latex_svg(latex, color=col, font_size=fs)
            if not rendered.get("ok"):
                return rendered
            nid = f"add_math_{uuid.uuid4().hex[:7]}"
            item = {
                "id": nid, "isAdded": True, "addType": "formula", "kind": "formula",
                "label": f"公式·{rendered['latex'][:14]}",
                "latex": rendered["latex"],
                "svgMarkup": rendered["innerGroup"],
                "origW": rendered["width"],
                "origH": rendered["height"],
                "x": round(float(op.get("x", 220)), 1),
                "y": round(float(op.get("y", 140)), 1),
                "w": rendered["width"],
                "h": rendered["height"],
                "whiteBg": bool(op.get("white_bg", True)),
                "colorHex": col,
                "fontSize": fs,
                "rotate": float(op.get("rotate", 0)),
                "zOffset": int(op.get("z_offset", 10)),
                "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "w": item["w"], "h": item["h"]}

        if act == "add_chart":
            from chart_renderer import render_chart_svg
            nid = f"add_chart_{uuid.uuid4().hex[:7]}"
            spec = {
                "chartType": str(op.get("chart_type") or op.get("chartType") or "scatter"),
                "title": str(op.get("title") or ""),
                "xlabel": str(op.get("xlabel") or ""),
                "ylabel": str(op.get("ylabel") or ""),
                "palette": str(op.get("palette") or "npg"),
                "customColors": op.get("custom_colors") or op.get("customColors") or [],
                "csvData": str(op.get("csv_data") or op.get("csvData") or ""),
                "width": float(op.get("w") or op.get("width") or 280),
                "height": float(op.get("h") or op.get("height") or 195),
                "fontSize": float(op.get("font_size") or op.get("fontSize") or 9.5),
                "fontFamily": str(op.get("font_family") or op.get("fontFamily") or ""),
                "cleanSpines": bool(op.get("clean_spines", True)),
                "showGrid": bool(op.get("show_grid", True)),
                "showLegend": bool(op.get("show_legend", True)),
                "showSig": bool(op.get("show_sig", False)),
                "transparent": bool(op.get("transparent", False)),
                "borderless": bool(op.get("borderless", False)),
                "styleSpec": op.get("style_spec") or op.get("styleSpec") or {},
            }
            rendered = render_chart_svg(spec)
            if not rendered.get("ok"):
                return {"ok": False, "code": rendered.get("code", "ERR_CHART_DATA"), "error": rendered.get("error", "")}
            item = {
                "id": nid, "isAdded": True, "addType": "chart", "kind": "microplot",
                "label": f"图表·{spec['title'] or spec['chartType']}",
                "chartSpec": spec,
                "svgMarkup": rendered["innerGroup"],
                "origW": rendered["rawW"], "origH": rendered["rawH"],
                "x": round(float(op.get("x", 200)), 1), "y": round(float(op.get("y", 130)), 1),
                "w": rendered["width"], "h": rendered["height"],
                "whiteBg": not spec["transparent"],
                "cardBorder": bool(op.get("card_border", False)),
                "rotate": float(op.get("rotate", 0)), "zOffset": int(op.get("z_offset", 12)), "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid, "w": item["w"], "h": item["h"]}

        if act == "add_shape":
            nid = f"add_shp_{uuid.uuid4().hex[:7]}"
            x, y, w, h = float(op.get("x", 160)), float(op.get("y", 140)), float(op.get("w", 140)), float(op.get("h", 70))
            if isinstance(op.get("wrap_ids"), list) and op["wrap_ids"]:
                bbs = [b for b in (self._get_bbox(sc, wid) for wid in op["wrap_ids"]) if b]
                if bbs:
                    pad = float(op.get("padding", 10))
                    x0 = min(b["x"] for b in bbs) - pad
                    y0 = min(b["y"] for b in bbs) - pad
                    x1 = max(b["x"] + b["w"] for b in bbs) + pad
                    y1 = max(b["y"] + b["h"] for b in bbs) + pad
                    x, y, w, h = x0, y0, x1 - x0, y1 - y0
            shape_type = str(op.get("shape", "roundrect"))
            item = {
                "id": nid, "isAdded": True, "addType": "shape",
                "kind": "plate" if shape_type in ("rect", "roundrect", "dashed_frame", "corners", "slab25d", "gossamer_diamond", "fade_slab_25d") else "module",
                "shapeType": shape_type,
                "label": str(op.get("label") or f"形状·{shape_type}"),
                "x": round(x, 1), "y": round(y, 1), "w": round(max(w, 8), 1), "h": round(max(h, 8), 1),
                "rx": float(op.get("rx", 8)), "rotate": float(op.get("rotate", 0)),
                "fillMode": str(op.get("fill_mode", "solid")),
                "fillHex": str(op.get("fill", "#2563eb")),
                "fillHex2": str(op.get("fill_hex2", "")),
                "gradAngle": float(op.get("grad_angle", 90)),
                "fillOpacity": float(op.get("fill_opacity", 0.12)),
                "gradient": bool(op.get("gradient", False)),
                "strokeMode": str(op.get("stroke_mode", "solid")),
                "strokeHex": str(op.get("stroke", "#2563eb")),
                "strokeWidth": float(op.get("stroke_width", 1.6)),
                "strokeDash": str(op.get("dash", "none")),
                "opacity": op.get("opacity"),
                "zOffset": int(op.get("z_offset", -1 if op.get("wrap_ids") else 4)),
                "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid}

        if act == "add_connector":
            nid = f"add_conn_{uuid.uuid4().hex[:7]}"
            x1, y1 = float(op.get("x1", 120)), float(op.get("y1", 120))
            x2, y2 = float(op.get("x2", 260)), float(op.get("y2", 180))
            if op.get("from_id") and op.get("to_id"):
                b1, b2 = self._get_bbox(sc, op["from_id"]), self._get_bbox(sc, op["to_id"])
                if b1 and b2:
                    c1x, c1y = b1["x"] + b1["w"] / 2, b1["y"] + b1["h"] / 2
                    c2x, c2y = b2["x"] + b2["w"] / 2, b2["y"] + b2["h"] / 2
                    dx, dy = c2x - c1x, c2y - c1y
                    if abs(dx) >= abs(dy):
                        x1 = (b1["x"] + b1["w"] + 2) if dx >= 0 else (b1["x"] - 2)
                        y1 = c1y
                        x2 = (b2["x"] - 2) if dx >= 0 else (b2["x"] + b2["w"] + 2)
                        y2 = c2y
                    else:
                        x1 = c1x
                        y1 = (b1["y"] + b1["h"] + 2) if dy >= 0 else (b1["y"] - 2)
                        x2 = c2x
                        y2 = (b2["y"] - 2) if dy >= 0 else (b2["y"] + b2["h"] + 2)
            conn_style = str(op.get("style", "elbow"))
            wps = op.get("waypoints")
            if isinstance(wps, list) and len(wps) >= 2:
                x1, y1 = float(wps[0][0]), float(wps[0][1])
                x2, y2 = float(wps[-1][0]), float(wps[-1][1])
            item = {
                "id": nid, "isAdded": True, "addType": "connector", "kind": "connector",
                "connStyle": conn_style,
                "label": str(op.get("label") or f"连线·{conn_style}"),
                "x": round(x1, 1), "y": round(y1, 1), "x2": round(x2, 1), "y2": round(y2, 1),
                "midRatio": float(op.get("mid_ratio", 0.5)),
                "curveOffset": float(op.get("curve_offset", 32)),
                "colorHex": str(op.get("color", "#2563eb")),
                "strokeWidth": float(op.get("width", 2.0)),
                "strokeDash": str(op.get("dash", "none")),
                "startMarker": str(op.get("start_marker", "none")),
                "endMarker": str(op.get("end_marker", "arrow")),
                "zOffset": int(op.get("z_offset", 18)),
                "locked": False,
            }
            if isinstance(wps, list) and len(wps) >= 2:
                item["waypoints"] = [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in wps]
                item["cornerRadius"] = float(op.get("corner_radius", 6))
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid}

        if act == "align_distribute":
            ids = list(op.get("ids") or [])
            mode = str(op.get("mode", "left"))
            items = [(iid, b) for iid, b in ((i, self._get_bbox(sc, i)) for i in ids) if b]
            if len(items) < 2:
                return {"ok": False, "code": "ERR_INVALID_OP", "error": "Need >= 2 items with valid bboxes to align/distribute."}
            if mode == "left":
                ref = min(b["x"] for _, b in items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": ref - b["x"], "dy": 0}, force)
            elif mode == "right":
                ref = max(b["x"] + b["w"] for _, b in items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": ref - (b["x"] + b["w"]), "dy": 0}, force)
            elif mode == "hcenter":
                ref = sum(b["x"] + b["w"] / 2 for _, b in items) / len(items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": ref - (b["x"] + b["w"] / 2), "dy": 0}, force)
            elif mode == "top":
                ref = min(b["y"] for _, b in items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": 0, "dy": ref - b["y"]}, force)
            elif mode == "bottom":
                ref = max(b["y"] + b["h"] for _, b in items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": 0, "dy": ref - (b["y"] + b["h"])}, force)
            elif mode == "vcenter":
                ref = sum(b["y"] + b["h"] / 2 for _, b in items) / len(items)
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": 0, "dy": ref - (b["y"] + b["h"] / 2)}, force)
            elif mode == "distribute_h" and len(items) >= 3:
                items.sort(key=lambda pair: pair[1]["x"])
                x_min, x_max = items[0][1]["x"], items[-1][1]["x"] + items[-1][1]["w"]
                gap = (x_max - x_min - sum(b["w"] for _, b in items)) / (len(items) - 1)
                cur_x = x_min
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": cur_x - b["x"], "dy": 0}, force)
                    cur_x += b["w"] + gap
            elif mode == "distribute_v" and len(items) >= 3:
                items.sort(key=lambda pair: pair[1]["y"])
                y_min, y_max = items[0][1]["y"], items[-1][1]["y"] + items[-1][1]["h"]
                gap = (y_max - y_min - sum(b["h"] for _, b in items)) / (len(items) - 1)
                cur_y = y_min
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": 0, "dy": cur_y - b["y"]}, force)
                    cur_y += b["h"] + gap
            return {"ok": True, "mode": mode, "count": len(items)}

        if act == "format_paint":
            src_id = op["source_id"]
            targets = list(op.get("target_ids") or [])
            s_kind, s_it = self._find_item(fig_id, src_id)
            s_bc = sc.get("blocks", {}).get(src_id) if s_kind == "block" else s_it
            if not s_bc:
                return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Source has no style: {src_id}"}
            copy_keys = ("colorHex", "strokeHex", "fillOpacity", "rx", "strokeDash", "strokeWidth", "startMarker", "endMarker", "fontFamily", "boldToggle", "italicToggle", "whiteHalo", "styleId")
            for tid in targets:
                tk, tit = self._find_item(fig_id, tid)
                if tk == "added" and tit:
                    for ck in ("colorHex", "strokeHex", "fillOpacity", "rx", "strokeDash", "strokeWidth", "startMarker", "endMarker", "fontFamily", "whiteHalo"):
                        if s_bc.get(ck) not in (None, "", "keep"):
                            tit[ck] = s_bc[ck]
                elif tk == "block":
                    tbc = self._ensure_bc(sc, tid)
                    for ck in copy_keys:
                        if s_bc.get(ck) not in (None, "", "keep"):
                            tbc[ck] = s_bc[ck]
            return {"ok": True, "painted": len(targets)}

        if act == "group":
            ids = list(op.get("ids") or [])
            gid = f"grp_{uuid.uuid4().hex[:6]}"
            sc.setdefault("groups", []).append({"id": gid, "name": op.get("name") or f"组合 {len(sc['groups']) + 1}", "memberIds": ids})
            return {"ok": True, "groupId": gid}

        if act == "ungroup":
            gid = op.get("group_id")
            sc["groups"] = [g for g in sc.get("groups", []) if g.get("id") != gid]
            return {"ok": True}

        if act == "z_order":
            tid = op["id"]
            pos = str(op.get("position", "front"))
            zval = 50 if pos == "front" else (-50 if pos == "back" else (1 if pos == "up" else -1))
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                it["zOffset"] = zval if pos in ("front", "back") else int(it.get("zOffset", 0)) + zval
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                bc["zOffset"] = zval if pos in ("front", "back") else int(bc.get("zOffset", 0)) + zval
                return {"ok": True, "id": tid}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Item not found: {tid}"}

        if act == "swap_asset":
            tid = op["id"]
            bc = self._ensure_bc(sc, tid)
            if op.get("asset_id"):
                bc["assetId"] = str(op["asset_id"])
                bc["assetName"] = str(op.get("asset_name") or op["asset_id"])
                bc["customAssetUri"] = ""
                return {"ok": True, "id": tid, "assetId": bc["assetId"]}
            if op.get("asset_path"):
                ok_p, code_p, ap = validate_safe_path(
                    op["asset_path"],
                    must_exist=True,
                    expect_dir=False,
                    allow_extensions=ALLOWED_ASSET_EXTS,
                )
                if not ok_p or ap is None:
                    return {"ok": False, "code": code_p, "error": f"Blocked or invalid asset path: {op['asset_path']}"}
                if op.get("key_white", True) and ap.suffix.lower() != ".svg":
                    if str(EXPORTERS_DIR) not in sys.path:
                        sys.path.insert(0, str(EXPORTERS_DIR))
                    from splice_figure_components import key_white_to_transparent
                    png_b = key_white_to_transparent(ap)
                    uri = "data:image/png;base64," + base64.b64encode(png_b).decode("ascii")
                else:
                    mime = "image/svg+xml" if ap.suffix.lower() == ".svg" else ("image/webp" if ap.suffix.lower() == ".webp" else "image/png")
                    uri = f"data:{mime};base64," + base64.b64encode(ap.read_bytes()).decode("ascii")
                bc["customAssetUri"] = uri
                bc["assetId"] = "file_" + ap.stem
                bc["assetName"] = str(op.get("asset_name") or ap.stem)
                return {"ok": True, "id": tid, "assetName": bc["assetName"]}
            return {"ok": False, "code": "ERR_INVALID_OP", "error": "Need asset_id or asset_path"}

        if act == "restyle":
            tid = op["id"]
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                for k, dst in [("color", "colorHex"), ("fill", "fillHex"), ("stroke", "strokeHex"), ("fill_opacity", "fillOpacity"), ("width", "strokeWidth"), ("dash", "strokeDash"), ("rx", "rx"), ("start_marker", "startMarker"), ("end_marker", "endMarker")]:
                    if k in op:
                        it[dst] = op[k]
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                for k, dst in [("style_id", "styleId"), ("color", "colorHex"), ("stroke", "strokeHex"), ("fill_opacity", "fillOpacity"), ("opacity", "opacity"), ("width", "strokeWidth"), ("dash", "strokeDash"), ("rx", "rx"), ("start_marker", "startMarker"), ("end_marker", "endMarker"), ("raster_tone", "rasterTone")]:
                    if k in op:
                        bc[dst] = op[k]
                return {"ok": True, "id": tid}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Item not found: {tid}"}

        if act == "delete":
            tid = op["id"]
            kind, _ = self._find_item(fig_id, tid)
            if kind == "added":
                sc["addedItems"] = [x for x in sc.get("addedItems", []) if x.get("id") != tid]
                return {"ok": True, "id": tid}
            if kind == "region":
                sc["aiRegions"] = [x for x in sc.get("aiRegions", []) if x.get("id") != tid]
                sc.get("blocks", {}).pop(tid, None)
                return {"ok": True, "id": tid}
            if kind == "block":
                self._ensure_bc(sc, tid)["hidden"] = True
                return {"ok": True, "id": tid}
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Item not found: {tid}"}

        if act == "clear_ai_task":
            tid = op["id"]
            bc = sc.get("blocks", {}).get(tid)
            if bc:
                bc["aiSearch"]["enabled"] = False
                bc["aiCreate"]["enabled"] = False
            sc["aiRegions"] = [r for r in sc.get("aiRegions", []) if r.get("id") != tid]
            return {"ok": True, "id": tid}

        if act == "rollback":
            cps = sc.get("checkpoints", [])
            if len(cps) < 2:
                return {"ok": False, "code": "ERR_NOT_FOUND", "error": "No prior checkpoint to rollback."}
            cps.pop()
            prev = cps.pop()["state"]
            sc.update(prev)
            return {"ok": True, "restored": True}

        return {"ok": False, "code": "ERR_UNSUPPORTED_OP", "error": f"Unsupported op: {act}"}

    # ------------------------------------------------------------------
    # Collaboration Self-Learning (Delegated to Single-Owner learning_memory.py)
    # ------------------------------------------------------------------
    def extract_edit_trace(self, fig_id: str) -> Dict[str, Any]:
        return _extract_edit_trace(self.project_dir, self.get_figure_meta(fig_id) or {}, self.get_scene(fig_id), fig_id)

    def save_learning_decisions(self, fig_id: str, decisions: List[Dict[str, str]]) -> Dict[str, int]:
        return _save_learning_decisions(self.project_dir, fig_id, decisions)

    def get_relevant_memories(self) -> Dict[str, Any]:
        return _get_relevant_memories(self.project_dir)
