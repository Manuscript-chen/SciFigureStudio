"""Canonical live-canvas scene state store, 12 WPS-isomorphic AI tool operations,
geometric collision/alignment inspector, human edit-trace extractor, and 3-tier learning memory."""
from __future__ import annotations

import base64
import copy
import datetime
import hashlib
import logging
import os
import pathlib
import re
import shutil
import sys
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

from acceptance_gate import normalize_provenance
from ai_prompts import build_canvas_ai_prompt
from figure_manager import apply_figure_registry_filters
from learning_memory import extract_edit_trace as _extract_edit_trace, get_relevant_memories as _get_relevant_memories, save_learning_decisions as _save_learning_decisions
from math_renderer import render_latex_svg
from scene_inspector import inspect_scene_impl, save_back_original_svg_impl, sync_bound_connectors_impl
from scene_ops_extra import _prune_groups, exec_extra_op
from scene_storage import compact_scene_for_disk, hydrate_scene_from_disk, reconstruct_checkpoint_state
from svg_sanitizer import sanitize_loaded_svg_fragment
from storage_guard import append_custom_figure, atomic_write_json, load_custom_figures, load_json_checked, validate_safe_path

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
        "meta": {"provenance": normalize_provenance(actor="human", entry_point="ui")},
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
        self._lock = threading.RLock()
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
        self.payload["figures"] = apply_figure_registry_filters(self.scenes_dir, self.payload.get("figures") or [])
        if not self.payload["figures"]:
            self.payload["figures"] = [{"id": "fig_blank_1", "name": "新建科研画布", "fileName": "blank_figure.svg", "viewBox": "0 0 900 540", "width": 900, "height": 540, "defs": "", "passiveUnder": "", "passiveOver": "", "blocks": []}]
        with self._lock:
            self.scenes = {}
            for fig in self.payload["figures"]:
                fid = fig["id"]
                for key in ("defs", "passiveUnder", "passiveOver"):
                    if fig.get(key):
                        fig[key] = sanitize_loaded_svg_fragment(str(fig[key]))
                for blk in fig.get("blocks") or []:
                    if isinstance(blk, dict) and blk.get("svg"):
                        blk["svg"] = sanitize_loaded_svg_fragment(str(blk["svg"]))
                src_p = self.project_dir / "editable" / str(fig.get("fileName") or "")
                if src_p.is_file():
                    fig["sourceSha256"] = hashlib.sha256(src_p.read_bytes()).hexdigest()[:16]
                self.scenes[fid] = self._load_scene(fid)
            return self.payload

    def allowed_asset_roots(self) -> List[pathlib.Path]:
        roots = [self.project_dir, APP_ROOT]
        env_mem = os.environ.get("SCIFIGURE_MEMORY_DIR", "").strip()
        if env_mem:
            roots.append(pathlib.Path(env_mem))
        env_data = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
        if env_data:
            roots.append(pathlib.Path(env_data))
        return roots

    def create_blank_figure(self, name: str = "新建科研画布", width: int = 900, height: int = 540) -> Dict[str, Any]:
        with self._lock:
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
        return hydrate_scene_from_disk(self.project_dir, base)

    def get_scene(self, fig_id: str) -> Dict[str, Any]:
        with self._lock:
            if fig_id not in self.scenes:
                self.scenes[fig_id] = self._load_scene(fig_id)
            return self.scenes[fig_id]

    def save_scene(self, fig_id: str, new_scene: Dict[str, Any], bump_version: bool = True, expected_version: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            cur = self.get_scene(fig_id)
            cur_ver = int(cur.get("version", 1))
            if expected_version is not None and int(expected_version) > 0 and int(expected_version) < cur_ver:
                return {"_conflict": True, "version": cur_ver, "scene": copy.deepcopy(cur)}
            merged = empty_scene(fig_id)
            merged.update(cur)
            if isinstance(new_scene, dict):
                keep_cps = cur.get("checkpoints", [])
                merged.update(new_scene)
                if not new_scene.get("checkpoints") and keep_cps:
                    merged["checkpoints"] = keep_cps
            merged["figId"] = fig_id
            if bump_version:
                merged["version"] = cur_ver + 1
            else:
                merged["version"] = cur_ver
            merged["updatedAt"] = _now_iso()
            compacted = compact_scene_for_disk(self.project_dir, merged)
            merged["checkpoints"] = compacted.get("checkpoints", [])
            merged["_storage"] = compacted.get("_storage", {})
            self.scenes[fig_id] = merged
            atomic_write_json(self._scene_path(fig_id), compacted)
            return merged

    def capture_checkpoint_snapshot(self, fig_id: str) -> Dict[str, Any]:
        with self._lock:
            sc = self.get_scene(fig_id)
            return copy.deepcopy({k: sc.get(k) for k in ("paletteId", "canvasBgId", "blocks", "addedItems", "groups", "aiRegions")})

    def create_turn_checkpoint(self, fig_id: str, run_id: str, note: str = "AI 修改前快照", pre_state: Optional[Dict[str, Any]] = None) -> str:
        with self._lock:
            sc = self.get_scene(fig_id)
            snap = copy.deepcopy(pre_state) if isinstance(pre_state, dict) else self.capture_checkpoint_snapshot(fig_id)
            cps = sc.setdefault("checkpoints", [])
            cps.append({"ts": _now_iso(), "actor": "turn", "runId": run_id, "version": sc.get("version", 1), "note": note, "state": snap})
            if len(cps) > 30:
                del cps[:-30]
            compacted = compact_scene_for_disk(self.project_dir, sc)
            sc["checkpoints"] = compacted.get("checkpoints", [])
            sc["_storage"] = compacted.get("_storage", {})
            atomic_write_json(self._scene_path(fig_id), compacted)
            return run_id

    def save_back_original_svg(self, fig_id: str, svg_text: str) -> Dict[str, Any]:
        return save_back_original_svg_impl(self, fig_id, svg_text)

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
    def build_ai_prompt(self, fig_id: str, instruction: str, selected_ids: List[str], server_url: str, ref_image_path: str = "", is_followup: bool = False, style_profile: str = "auto", blind_create: bool = False, stage: str = "auto") -> Dict[str, Any]:
        fig = self.get_figure_meta(fig_id) or {"id": fig_id, "name": fig_id}
        return build_canvas_ai_prompt(fig, self.get_scene(fig_id), instruction, selected_ids, server_url, APP_ROOT / "app" / "studio_tools.py", self.get_relevant_memories(), ref_image_path=ref_image_path, is_followup=is_followup, style_profile=style_profile, blind_create=blind_create, stage=stage)

    # ------------------------------------------------------------------
    # AI Perception: inspect_scene (Exact Geometry + Collision/Alignment Diagnostics)
    # ------------------------------------------------------------------
    def inspect_scene(self, fig_id: str) -> Dict[str, Any]:
        return inspect_scene_impl(self, fig_id)

    # ------------------------------------------------------------------
    # 12 WPS-Isomorphic Atomic Canvas Operations
    # ------------------------------------------------------------------
    def apply_ops(
        self,
        fig_id: str,
        ops: List[Dict[str, Any]],
        actor: str = "ai",
        note: str = "",
        force: bool = False,
        entry_point: str = "",
        external_script_ops: bool = False,
        source_script: str = "",
    ) -> Dict[str, Any]:
        with self._lock:
            sc = self.get_scene(fig_id)
            is_pure_rollback = len(ops) == 1 and str(ops[0].get("op") or "").strip().lower() == "rollback"
            if not is_pure_rollback:
                snap = copy.deepcopy({k: sc.get(k) for k in ("paletteId", "canvasBgId", "blocks", "addedItems", "groups", "aiRegions")})
                cps = sc.setdefault("checkpoints", [])
                cps.append({"ts": _now_iso(), "actor": actor, "version": sc.get("version", 1), "note": note or f"{actor} 批量修改", "state": snap})
                if len(cps) > 30:
                    del cps[:-30]

            pre_added_ids = {str(x.get("id") or "") for x in (sc.get("addedItems") or []) if isinstance(x, dict)}
            results: List[Dict[str, Any]] = []
            for idx, op in enumerate(ops):
                act = (op.get("op") or "").strip().lower()
                try:
                    res = self._exec_single_op(fig_id, sc, act, op, force=force)
                    results.append({"index": idx, "op": act, **res})
                except (KeyError, TypeError, ValueError, OSError) as exc:
                    LOGGER.warning("Op %s failed at index %d: %s", act, idx, exc)
                    results.append({"index": idx, "op": act, "ok": False, "code": "ERR_INVALID_OP", "error": str(exc)})
            for it_new in sc.get("addedItems") or []:
                if isinstance(it_new, dict) and str(it_new.get("id") or "") not in pre_added_ids and not it_new.get("createdBy"):
                    it_new["createdBy"] = actor

            if not is_pure_rollback and any(r.get("ok") for r in results):
                sync_bound_connectors_impl(self, sc)
            prev_prov = (sc.get("meta") or {}).get("provenance") if isinstance(sc.get("meta"), dict) else {}
            eff_entry = entry_point or ("ui" if actor == "human" else ("external_script" if external_script_ops else "cli"))
            manual_mod = bool((prev_prov or {}).get("manualModified")) or (actor == "human")
            sc.setdefault("meta", {})["provenance"] = normalize_provenance(
                prev_prov, actor=actor, entry_point=eff_entry, manual_modified=manual_mod,
                external_script_ops=(bool((prev_prov or {}).get("externalScriptOps")) or bool(external_script_ops)),
                source_script=source_script,
            )
            sc.setdefault("aiHistory", []).append({
                "ts": _now_iso(), "actor": actor, "entryPoint": eff_entry,
                "externalScriptOps": bool(external_script_ops), "note": note or f"{len(ops)} 项操作", "opsCount": len(ops),
            })
            saved = self.save_scene(fig_id, sc, bump_version=True)
            return {"ok": all(r.get("ok") for r in results), "version": saved["version"], "note": note, "provenance": saved["meta"]["provenance"], "results": results}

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
                    if isinstance(it.get("waypoints"), list):
                        it["waypoints"] = [[round(float(p[0]) + dx, 1), round(float(p[1]) + dy, 1)] for p in it["waypoints"]]
                    if it.get("ctrlX") is not None:
                        it["ctrlX"] = round(float(it["ctrlX"]) + dx, 1)
                    if it.get("ctrlY") is not None:
                        it["ctrlY"] = round(float(it["ctrlY"]) + dy, 1)
                sc.get("geometry", {}).pop(tid, None)
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                bc["dx"] = round(float(bc.get("dx", 0)) + dx, 1)
                bc["dy"] = round(float(bc.get("dy", 0)) + dy, 1)
                sc.get("geometry", {}).pop(tid, None)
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
                if "rotate" in op:
                    it["rotate"] = float(op["rotate"])
                if "scale" in op and it.get("addType") == "text":
                    it["fontSize"] = max(8, round(it.get("fontSize", 13) * float(op["scale"])))
                sc.get("geometry", {}).pop(tid, None)
                return {"ok": True, "id": tid}
            if kind == "block":
                bc = self._ensure_bc(sc, tid)
                if "scale" in op:
                    bc["scale"] = round(float(op["scale"]), 3)
                if "scale_x" in op:
                    bc["scaleX"] = round(float(op["scale_x"]), 3)
                if "scale_y" in op:
                    bc["scaleY"] = round(float(op["scale_y"]), 3)
                if "rotate" in op:
                    bc["rotate"] = float(op["rotate"])
                sc.get("geometry", {}).pop(tid, None)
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
            raw_align = str(op.get("align") or op.get("text_align") or op.get("anchor") or "middle").strip().lower()
            item = {
                "id": nid, "isAdded": True, "addType": "text", "kind": "text",
                "label": str(op.get("label") or op.get("text", "新文本框"))[:28],
                "x": round(x, 1), "y": round(y, 1),
                "w": w, "h": h,
                "text": str(op.get("text", "新文本框")),
                "fontFamily": str(op.get("font_family", "Noto Sans SC")),
                "fontSize": float(op.get("font_size", 12.5)),
                "bold": bool(op.get("bold", False)), "fontWeight": op.get("font_weight"),
                "italic": bool(op.get("italic", False)),
                "underline": bool(op.get("underline", False)),
                "textAlign": {"left": "start", "center": "middle", "right": "end"}.get(raw_align, raw_align),
                "colorHex": str(op.get("color", "#0f172a")),
                "whiteHalo": bool(op.get("white_halo", False)),
                "boxFill": str(op.get("box_fill", "")),
                "boxStroke": str(op.get("box_stroke", "")),
                "borderWidth": float(op.get("border_width", 1.1)),
                "borderDash": str(op.get("border_dash", "none")),
                "lineHeight": float(op.get("line_height", 1.28)),
                "rx": float(op.get("rx", 5)),
                "rotate": float(op.get("rotate", 0)),
                "vertical": bool(op.get("vertical", False)),
                "zOffset": int(op.get("z_offset", 28)),
                "locked": False,
            }
            if op.get("pad_x") is not None:
                item["padX"] = float(op["pad_x"])
            if op.get("pad_y") is not None:
                item["padY"] = float(op["pad_y"])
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
            _rp = str(op.get("realistic_preset") or op.get("realisticPreset") or op.get("preset") or "")
            spec = {
                "chartType": str(op.get("chart_type") or op.get("chartType") or ("" if _rp else "scatter")),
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
                "fontTiers": op.get("font_tiers") or op.get("fontTiers"),
                "lockFontTiers": bool(op.get("lock_font_tiers", op.get("lockFontTiers", False))),
                "cleanSpines": bool(op.get("clean_spines", True)),
                "showGrid": bool(op.get("show_grid", True)),
                "showLegend": bool(op.get("show_legend", True)),
                "showSig": bool(op.get("show_sig", False)),
                "transparent": bool(op.get("transparent", False)),
                "borderless": bool(op.get("borderless", False)),
                "realisticPreset": _rp,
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
            raw_ga = op.get("grad_angle", 90)
            grad_angle: Any = "radial" if str(raw_ga).strip().lower() == "radial" else float(raw_ga)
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
                "gradAngle": grad_angle,
                "fillOpacity": float(op.get("fill_opacity", 0.12)),
                "gradient": bool(op.get("gradient", False)),
                "strokeMode": str(op.get("stroke_mode", "solid")),
                "strokeHex": str(op.get("stroke", "#2563eb")),
                "strokeWidth": float(op.get("stroke_width", 1.6)),
                "strokeDash": str(op.get("dash", "none")),
                "innerText": str(op.get("innerText") or op.get("text") or ""),
                "text": str(op.get("text") or op.get("innerText") or ""),
                "opacity": op.get("opacity"),
                "zOffset": int(op.get("z_offset", -1 if op.get("wrap_ids") else 4)),
                "locked": False,
            }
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
            kind, tit = self._find_item(fig_id, tid)
            if op.get("asset_id"):
                aid = str(op["asset_id"])
                aname = str(op.get("asset_name") or aid)
                if kind == "added" and tit is not None:
                    tit["assetId"] = aid
                    tit["label"] = aname[:28]
                    return {"ok": True, "id": tid, "assetId": aid}
                bc = self._ensure_bc(sc, tid)
                bc["assetId"] = aid
                bc["assetName"] = aname
                bc["customAssetUri"] = ""
                return {"ok": True, "id": tid, "assetId": bc["assetId"]}
            if op.get("asset_path"):
                ok_p, code_p, ap = validate_safe_path(
                    op["asset_path"],
                    must_exist=True,
                    expect_dir=False,
                    allow_extensions=ALLOWED_ASSET_EXTS,
                    allowed_roots=self.allowed_asset_roots(),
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
                if kind == "added" and tit is not None:
                    tit["addType"] = "image"
                    tit["dataUri"] = uri
                    tit["label"] = str(op.get("asset_name") or ap.stem)[:28]
                    return {"ok": True, "id": tid, "assetName": tit["label"]}
                bc = self._ensure_bc(sc, tid)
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
                _prune_groups(self, fig_id, sc)
                return {"ok": True, "id": tid}
            if kind == "region":
                sc["aiRegions"] = [x for x in sc.get("aiRegions", []) if x.get("id") != tid]
                sc.get("blocks", {}).pop(tid, None)
                return {"ok": True, "id": tid}
            if kind == "block":
                self._ensure_bc(sc, tid)["hidden"] = True
                _prune_groups(self, fig_id, sc)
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
            if not cps:
                return {"ok": False, "code": "ERR_NOT_FOUND", "error": "No prior checkpoint to rollback."}
            target_rid = str(op.get("run_id") or "").strip()
            if target_rid:
                hit_idx = next((i for i, c in enumerate(cps) if c.get("runId") == target_rid), -1)
                if hit_idx >= 0:
                    prev = reconstruct_checkpoint_state(self.project_dir, sc, cps[hit_idx])
                    del cps[hit_idx:]
                    sc.update(prev)
                    return {"ok": True, "restored": True, "runId": target_rid}
            prev = reconstruct_checkpoint_state(self.project_dir, sc, cps.pop())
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
