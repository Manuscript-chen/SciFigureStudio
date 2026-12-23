"""Canonical live-canvas scene state store, 12 WPS-isomorphic AI tool operations,
geometric collision/alignment inspector, human edit-trace extractor, and 3-tier learning memory."""
from __future__ import annotations

import base64
import copy
import datetime
import io
import json
import math
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

APP_ROOT = pathlib.Path(__file__).resolve().parent.parent
MEMORY_DIR = APP_ROOT / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
USER_PREFS_PATH = MEMORY_DIR / "user_figure_prefs.json"
PROPOSALS_PATH = MEMORY_DIR / "skill_proposals.json"

SKILLS_SCRIPTS = pathlib.Path(r"C:\Users\Lenovo\.gemini\config\skills\dachuang-proposal-writer\scripts")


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
        "blocks": {},       # block_id -> override props (dx, dy, scale, rotate, locked, hidden, ...)
        "addedItems": [],   # user/AI added shapes, textboxes, connectors, images
        "groups": [],       # [{id, name, memberIds: [...]}]
        "aiRegions": [],    # [{id, label, rect:{x,y,w,h}}]
        "geometry": {},     # id -> {x, y, w, h, kind, label, text} synced live from browser SVG getBBox()
        "aiUndoCount": 0,   # how many times human rolled back an AI edit batch
        "aiHistory": [],    # [{ts, actor, note, opsCount}]
        "checkpoints": [],  # snapshot history for AI rollback
    }


def load_json_safe(path: pathlib.Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return copy.deepcopy(default)


def save_json_safe(path: pathlib.Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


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
        self.reload_project()

    def reload_project(self) -> Dict[str, Any]:
        import sys
        if str(SKILLS_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SKILLS_SCRIPTS))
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
        # Ensure at least one blank canvas exists if project has no SVGs yet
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
        self.scenes = {}
        for fig in self.payload["figures"]:
            fid = fig["id"]
            self.scenes[fid] = self._load_scene(fid)
        return self.payload

    def _scene_path(self, fig_id: str) -> pathlib.Path:
        safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", fig_id)
        return self.scenes_dir / f"{safe}_scene.json"

    def _load_scene(self, fig_id: str) -> Dict[str, Any]:
        p = self._scene_path(fig_id)
        sc = load_json_safe(p, empty_scene(fig_id))
        base = empty_scene(fig_id)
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
        merged.update(new_scene)
        merged["figId"] = fig_id
        if bump_version:
            merged["version"] = int(cur.get("version", 1)) + 1
        merged["updatedAt"] = _now_iso()
        self.scenes[fig_id] = merged
        save_json_safe(self._scene_path(fig_id), merged)
        return merged

    def get_figure_meta(self, fig_id: str) -> Optional[Dict[str, Any]]:
        for f in self.payload.get("figures", []):
            if f["id"] == fig_id:
                return f
        return None

    def _find_item(self, fig_id: str, item_id: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        """Return ('added'|'region'|'block'|'none', item_dict)."""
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
                    return {"x": float(x0), "y": float(y0), "w": float(abs(it.get("x2", 0) - it.get("x", 0)) or 4), "h": float(abs(it.get("y2", 0) - it.get("y", 0)) or 4)}
                return {"x": float(it.get("x", 0)), "y": float(it.get("y", 0)), "w": float(it.get("w", 100)), "h": float(it.get("h", 36))}
        for reg in sc.get("aiRegions", []):
            if reg.get("id") == item_id and reg.get("rect"):
                r = reg["rect"]
                return {"x": float(r["x"]), "y": float(r["y"]), "w": float(r["w"]), "h": float(r["h"])}
        return None

    # ------------------------------------------------------------------
    # AI Perception: inspect_scene (Exact Geometry + Collision/Alignment Diagnostics)
    # ------------------------------------------------------------------
    def inspect_scene(self, fig_id: str) -> Dict[str, Any]:
        fig = self.get_figure_meta(fig_id)
        if not fig:
            return {"error": f"Unknown figId: {fig_id}"}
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

        # Automatic geometric diagnostics for AI
        issues: List[Dict[str, Any]] = []
        for i in range(len(text_boxes)):
            id1, t1, b1 = text_boxes[i]
            # Check space-separated CJK punctuation issue (e.g. "沿交互 记忆与视觉" or "目标更新生效 且无关服务")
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
    # 12 WPS-Isomorphic Atomic Canvas Operations (Used by AI Tools & MCP!)
    # ------------------------------------------------------------------
    def apply_ops(self, fig_id: str, ops: List[Dict[str, Any]], actor: str = "ai", note: str = "", force: bool = False) -> Dict[str, Any]:
        sc = self.get_scene(fig_id)
        # Save rollback checkpoint BEFORE mutating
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
            except Exception as exc:
                results.append({"index": idx, "op": act, "ok": False, "error": str(exc)})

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
        # Guard human-locked items
        check_ids = []
        for k in ("id", "target_id"):
            if op.get(k):
                check_ids.append(op[k])
        for k in ("ids", "target_ids"):
            if isinstance(op.get(k), list):
                check_ids.extend(op[k])
        if not force and act not in ("lock", "unlock", "rollback"):
            locked_hits = [cid for cid in check_ids if self._is_locked(sc, cid)]
            if locked_hits:
                return {"ok": False, "error": f"[LOCKED_BY_HUMAN] Cannot modify human-locked item(s): {locked_hits}"}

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
            return {"ok": False, "error": f"Item not found: {tid}"}

        if act == "place_near":
            tid, ref_id = op["id"], op["ref_id"]
            side = op.get("side", "right")
            gap = float(op.get("gap", 12))
            tb, rb = self._get_bbox(sc, tid), self._get_bbox(sc, ref_id)
            if not tb or not rb:
                return {"ok": False, "error": f"Missing bbox for {tid} or {ref_id}"}
            if side == "right":
                nx, ny = rb["x"] + rb["w"] + gap, rb["y"] + (rb["h"] - tb["h"]) / 2
            elif side == "left":
                nx, ny = rb["x"] - tb["w"] - gap, rb["y"] + (rb["h"] - tb["h"]) / 2
            elif side == "top":
                nx, ny = rb["x"] + (rb["w"] - tb["w"]) / 2, rb["y"] - tb["h"] - gap
            else:  # bottom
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
            return {"ok": False, "error": f"Item not found: {tid}"}

        if act == "edit_text":
            tid = op["id"]
            kind, it = self._find_item(fig_id, tid)
            if kind == "added" and it:
                if "text" in op:
                    it["text"] = str(op["text"])
                    it["label"] = it["text"][:16] or "文本框"
                for k, dst in [("font_size", "fontSize"), ("font_family", "fontFamily"), ("bold", "bold"), ("italic", "italic"), ("underline", "underline"), ("color", "colorHex"), ("align", "textAlign"), ("white_halo", "whiteHalo"), ("box_fill", "boxFill"), ("box_stroke", "boxStroke"), ("rotate", "rotate")]:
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
            return {"ok": False, "error": f"Text item not found: {tid}"}

        if act == "add_text":
            nid = f"add_txt_{uuid.uuid4().hex[:7]}"
            x, y = float(op.get("x", 180)), float(op.get("y", 120))
            if op.get("near_id"):
                rb = self._get_bbox(sc, op["near_id"])
                if rb:
                    side = op.get("side", "top")
                    x = rb["x"] + rb["w"] / 2
                    y = (rb["y"] - 10) if side == "top" else (rb["y"] + rb["h"] + 16)
            item = {
                "id": nid, "isAdded": True, "addType": "text", "kind": "text",
                "label": str(op.get("text", "新文本框"))[:16],
                "x": round(x, 1), "y": round(y, 1),
                "w": float(op.get("w", 140)), "h": float(op.get("h", 30)),
                "text": str(op.get("text", "新文本框")),
                "fontFamily": str(op.get("font_family", "Noto Sans SC")),
                "fontSize": float(op.get("font_size", 12.5)),
                "bold": bool(op.get("bold", False)),
                "italic": bool(op.get("italic", False)),
                "underline": bool(op.get("underline", False)),
                "textAlign": str(op.get("align", "middle")),
                "colorHex": str(op.get("color", "#0f172a")),
                "whiteHalo": bool(op.get("white_halo", True)),
                "boxFill": str(op.get("box_fill", "")),
                "boxStroke": str(op.get("box_stroke", "")),
                "rx": float(op.get("rx", 5)),
                "rotate": float(op.get("rotate", 0)),
                "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid}

        if act == "add_shape":
            nid = f"add_shp_{uuid.uuid4().hex[:7]}"
            x, y, w, h = float(op.get("x", 160)), float(op.get("y", 140)), float(op.get("w", 140)), float(op.get("h", 70))
            if isinstance(op.get("wrap_ids"), list) and op["wrap_ids"]:
                bbs = [self._get_bbox(sc, wid) for wid in op["wrap_ids"]]
                bbs = [b for b in bbs if b]
                if bbs:
                    pad = float(op.get("padding", 10))
                    x0 = min(b["x"] for b in bbs) - pad
                    y0 = min(b["y"] for b in bbs) - pad
                    x1 = max(b["x"] + b["w"] for b in bbs) + pad
                    y1 = max(b["y"] + b["h"] for b in bbs) + pad
                    x, y, w, h = x0, y0, x1 - x0, y1 - y0
            shape_type = str(op.get("shape", "roundrect"))
            item = {
                "id": nid, "isAdded": True, "addType": "shape", "kind": "plate" if shape_type in ("rect", "roundrect", "dashed_frame", "corners", "slab25d") else "module",
                "shapeType": shape_type,
                "label": str(op.get("label") or f"形状·{shape_type}"),
                "x": round(x, 1), "y": round(y, 1), "w": round(max(w, 16), 1), "h": round(max(h, 16), 1),
                "rx": float(op.get("rx", 8)), "rotate": float(op.get("rotate", 0)),
                "fillHex": str(op.get("fill", "#2563eb")),
                "fillOpacity": float(op.get("fill_opacity", 0.12)),
                "gradient": bool(op.get("gradient", False)),
                "strokeHex": str(op.get("stroke", "#2563eb")),
                "strokeWidth": float(op.get("stroke_width", 1.6)),
                "strokeDash": str(op.get("dash", "none")),
                "zOffset": int(op.get("z_offset", -1 if op.get("wrap_ids") else 0)),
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
            conn_style = str(op.get("style", "elbow"))  # straight | elbow | curved | block_arrow | double_chevron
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
                "locked": False,
            }
            sc.setdefault("addedItems", []).append(item)
            return {"ok": True, "id": nid}

        if act == "align_distribute":
            ids = list(op.get("ids") or [])
            mode = str(op.get("mode", "left"))
            items = [(iid, self._get_bbox(sc, iid)) for iid in ids]
            items = [(iid, b) for iid, b in items if b]
            if len(items) < 2:
                return {"ok": False, "error": "Need >= 2 items with valid bboxes to align/distribute."}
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
                x_min = items[0][1]["x"]
                x_max = items[-1][1]["x"] + items[-1][1]["w"]
                total_w = sum(b["w"] for _, b in items)
                gap = (x_max - x_min - total_w) / (len(items) - 1)
                cur_x = x_min
                for iid, b in items:
                    self._exec_single_op(fig_id, sc, "move", {"id": iid, "dx": cur_x - b["x"], "dy": 0}, force)
                    cur_x += b["w"] + gap
            elif mode == "distribute_v" and len(items) >= 3:
                items.sort(key=lambda pair: pair[1]["y"])
                y_min = items[0][1]["y"]
                y_max = items[-1][1]["y"] + items[-1][1]["h"]
                total_h = sum(b["h"] for _, b in items)
                gap = (y_max - y_min - total_h) / (len(items) - 1)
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
                return {"ok": False, "error": f"Source has no style: {src_id}"}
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
            return {"ok": False, "error": f"Item not found: {tid}"}

        if act == "swap_asset":
            tid = op["id"]
            bc = self._ensure_bc(sc, tid)
            if op.get("asset_id"):
                bc["assetId"] = str(op["asset_id"])
                bc["assetName"] = str(op.get("asset_name") or op["asset_id"])
                bc["customAssetUri"] = ""
                return {"ok": True, "id": tid, "assetId": bc["assetId"]}
            if op.get("asset_path"):
                ap = pathlib.Path(op["asset_path"])
                if not ap.exists():
                    return {"ok": False, "error": f"Asset file not found: {ap}"}
                if op.get("key_white", True) and ap.suffix.lower() != ".svg":
                    import sys
                    if str(SKILLS_SCRIPTS) not in sys.path:
                        sys.path.insert(0, str(SKILLS_SCRIPTS))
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
            return {"ok": False, "error": "Need asset_id or asset_path"}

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
            return {"ok": False, "error": f"Item not found: {tid}"}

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
            return {"ok": False, "error": f"Item not found: {tid}"}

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
                return {"ok": False, "error": "No prior checkpoint to rollback."}
            # Current apply_ops pushed one; pop it + restore the one before
            cps.pop()
            prev = cps.pop()["state"]
            sc.update(prev)
            return {"ok": True, "restored": True}

        return {"ok": False, "error": f"Unsupported op: {act}"}

    # ------------------------------------------------------------------
    # Collaboration Self-Learning: Edit-Trace Extraction & 3-Tier Memory
    # ------------------------------------------------------------------
    def extract_edit_trace(self, fig_id: str) -> Dict[str, Any]:
        fig = self.get_figure_meta(fig_id) or {}
        sc = self.get_scene(fig_id)
        blocks = sc.get("blocks", {})

        halo_n = 0
        punct_fixes: List[str] = []
        swaps: List[str] = []
        moves_n = 0
        scales_n = 0
        deletes_n = 0
        locks_n = 0
        orig_map = {b["id"]: b for b in fig.get("blocks", [])}

        for bid, bc in blocks.items():
            if not isinstance(bc, dict):
                continue
            ob = orig_map.get(bid, {})
            if bc.get("whiteHalo"):
                halo_n += 1
            if bc.get("textEdit") is not None:
                old_t = ob.get("origText") or ob.get("label", "")
                new_t = str(bc["textEdit"])
                if re.search(r"[\u4e00-\u9fff]\s+[\u4e00-\u9fff]", old_t) and ("、" in new_t or "，" in new_t):
                    punct_fixes.append(f"{old_t} -> {new_t}")
            if bc.get("assetName"):
                swaps.append(f"{ob.get('label', bid)} -> {bc['assetName']}")
            if bc.get("dx") or bc.get("dy"):
                moves_n += 1
            if bc.get("scale") and abs(float(bc["scale"]) - 1.0) > 0.02:
                scales_n += 1
            if bc.get("hidden"):
                deletes_n += 1
            if bc.get("locked"):
                locks_n += 1

        added_conns = sum(1 for a in sc.get("addedItems", []) if a.get("addType") == "connector")
        added_shapes = sum(1 for a in sc.get("addedItems", []) if a.get("addType") == "shape")
        added_texts = sum(1 for a in sc.get("addedItems", []) if a.get("addType") == "text")

        lessons: List[Dict[str, Any]] = []
        if halo_n >= 1:
            lessons.append({
                "id": "lesson_halo", "category": "视觉避线",
                "summary": f"本图你手动给 {halo_n} 处文字开启了「白色挡线光晕」，说明跨线文字默认应配白底光晕防连线切字。",
                "suggestedTier": "skill_proposal" if halo_n >= 2 else "project",
            })
        if punct_fixes:
            lessons.append({
                "id": "lesson_punct", "category": "中文标点",
                "summary": f"本图你手动修正了 {len(punct_fixes)} 处空格断词为中文顿号/逗号（如：{punct_fixes[0][:34]}），AI 出图应直接使用「、」「，」。",
                "suggestedTier": "skill_proposal",
            })
        if swaps:
            lessons.append({
                "id": "lesson_swaps", "category": "组件偏好",
                "summary": f"本图你手动替换了 {len(swaps)} 处图形组件（{'; '.join(swaps[:2])}），同项目后续图优先复用选中风格。",
                "suggestedTier": "project",
            })
        if added_conns >= 1:
            lessons.append({
                "id": "lesson_conns", "category": "结构联动",
                "summary": f"本图你额外补画了 {added_conns} 条连线/箭头，说明 AI 初稿存在模块间缺少显式视觉指向的问题。",
                "suggestedTier": "skill_proposal" if added_conns >= 2 else "project",
            })
        if moves_n + scales_n >= 3:
            lessons.append({
                "id": "lesson_layout", "category": "版面微调",
                "summary": f"本图你手动调整了 {moves_n} 处位置与 {scales_n} 处缩放，建议后续 AI 完稿前自动调用对齐与等距分布工具。",
                "suggestedTier": "user_pref",
            })
        if sc.get("paletteId") != "original" or sc.get("canvasBgId") != "pure_white":
            lessons.append({
                "id": "lesson_palette", "category": "配色与纸底",
                "summary": f"本图选用了配色「{sc.get('paletteId')}」与纸底「{sc.get('canvasBgId')}」，可在同课题全篇统一沿用。",
                "suggestedTier": "project",
            })
        if sc.get("aiUndoCount", 0) > 0:
            lessons.append({
                "id": "lesson_ai_undo", "category": "AI 协同纠偏",
                "summary": f"本次协作中你撤销了 AI 操作 {sc['aiUndoCount']} 次，说明 AI 批量改图前应先锁定你已调好的区域并缩小单步幅度。",
                "suggestedTier": "user_pref",
            })

        trace = {
            "timestamp": _now_iso(),
            "project": self.project_dir.name,
            "figId": fig_id,
            "figName": fig.get("name", fig_id),
            "stats": {
                "white_halos": halo_n, "punct_fixes": len(punct_fixes), "swaps": len(swaps),
                "moves": moves_n, "scales": scales_n, "deletes": deletes_n, "locks": locks_n,
                "added_connectors": added_conns, "added_shapes": added_shapes, "added_texts": added_texts,
                "ai_undo_count": sc.get("aiUndoCount", 0),
            },
            "lessons": lessons,
        }
        trace_path = self.project_dir / "drafts" / "human_edit_trace.json"
        existing = load_json_safe(trace_path, {"traces": []})
        existing.setdefault("traces", []).append(trace)
        existing["traces"] = existing["traces"][-40:]
        save_json_safe(trace_path, existing)
        return trace

    def save_learning_decisions(self, fig_id: str, decisions: List[Dict[str, str]]) -> Dict[str, int]:
        """Route user-confirmed lessons cleanly into Tier 1 (project), Tier 2 (user), or Tier 3 (mother skill)."""
        counts = {"project": 0, "user_pref": 0, "skill_proposal": 0}
        proj_mem_path = self.project_dir / "drafts" / "project_style_memory.json"
        proj_mem = load_json_safe(proj_mem_path, {"project": self.project_dir.name, "rules": []})
        user_mem = load_json_safe(USER_PREFS_PATH, {"preferences": []})
        proposals = load_json_safe(PROPOSALS_PATH, {"proposals": []})

        for d in decisions:
            tier = d.get("tier", "skip")
            summary = (d.get("summary") or "").strip()
            cat = (d.get("category") or "通用").strip()
            if not summary or tier == "skip":
                continue
            entry = {"ts": _now_iso(), "project": self.project_dir.name, "figId": fig_id, "category": cat, "summary": summary}
            if tier == "project":
                if not any(r.get("summary") == summary for r in proj_mem["rules"]):
                    proj_mem["rules"].append(entry)
                    counts["project"] += 1
            elif tier == "user_pref":
                if not any(r.get("summary") == summary for r in user_mem["preferences"]):
                    user_mem["preferences"].append(entry)
                    counts["user_pref"] += 1
            elif tier == "skill_proposal":
                if not any(r.get("summary") == summary for r in proposals["proposals"]):
                    proposals["proposals"].append({**entry, "status": "pending_mother_review"})
                    counts["skill_proposal"] += 1

        if counts["project"]:
            save_json_safe(proj_mem_path, proj_mem)
        if counts["user_pref"]:
            save_json_safe(USER_PREFS_PATH, user_mem)
        if counts["skill_proposal"]:
            save_json_safe(PROPOSALS_PATH, proposals)
        return counts

    def get_relevant_memories(self) -> Dict[str, Any]:
        proj_mem = load_json_safe(self.project_dir / "drafts" / "project_style_memory.json", {"rules": []})
        user_mem = load_json_safe(USER_PREFS_PATH, {"preferences": []})
        proposals = load_json_safe(PROPOSALS_PATH, {"proposals": []})
        return {
            "projectRules": proj_mem.get("rules", [])[-12:],
            "userPreferences": user_mem.get("preferences", [])[-12:],
            "pendingSkillProposals": len([p for p in proposals.get("proposals", []) if p.get("status") == "pending_mother_review"]),
        }
