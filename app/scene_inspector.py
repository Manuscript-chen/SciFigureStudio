"""Scene inspection diagnostics and safe original-SVG write-back with timestamped backups."""
from __future__ import annotations

import datetime
import hashlib
import pathlib
import re
import shutil
from typing import Any, Dict, List, Tuple

from storage_guard import atomic_write_text


def inspect_scene_impl(store: Any, fig_id: str) -> Dict[str, Any]:
    with store._lock:
        fig = store.get_figure_meta(fig_id)
        if not fig:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown figId: {fig_id}"}
        sc = store.get_scene(fig_id)
        vw, vh = float(fig.get("width", 900)), float(fig.get("height", 540))

        elements: List[Dict[str, Any]] = []
        text_boxes: List[Tuple[str, str, Dict[str, float]]] = []
        ai_tasks: List[Dict[str, Any]] = []

        for blk in fig.get("blocks", []):
            bid = blk["id"]
            bc = sc.get("blocks", {}).get(bid) or {}
            if bc.get("hidden"):
                continue
            bb = store._get_bbox(sc, bid)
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
            bb = store._get_bbox(sc, it["id"])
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
            if re.search(r"[\u4e00-\u9fff]{2,}[ \t]+[\u4e00-\u9fff]{2,}", t1) and len(t1) >= 8:
                issues.append({"code": "SPACE_PUNCT_ZH", "id": id1, "text": t1, "hint": "Use Chinese '、' or '，' instead of spaces."})
            if b1["x"] < -4 or b1["y"] < -4 or b1["x"] + b1["w"] > vw + 4 or b1["y"] + b1["h"] > vh + 4:
                issues.append({"code": "OUT_OF_BOUNDS", "id": id1, "text": t1, "bbox": b1})
            for j in range(i + 1, len(text_boxes)):
                id2, t2, b2 = text_boxes[j]
                ox = min(b1["x"] + b1["w"], b2["x"] + b2["w"]) - max(b1["x"], b2["x"])
                oy = min(b1["y"] + b1["h"], b2["y"] + b2["h"]) - max(b1["y"], b2["y"])
                if ox > 2.5 and oy > 2.5:
                    issues.append({"code": "TEXT_OVERLAP", "ids": [id1, id2], "texts": [t1[:16], t2[:16]], "overlap": [round(ox, 1), round(oy, 1)]})

        src_changed = False
        src_p = store.project_dir / "editable" / str(fig.get("fileName") or "")
        if src_p.is_file() and fig.get("sourceSha256"):
            cur_sha = hashlib.sha256(src_p.read_bytes()).hexdigest()[:16]
            src_changed = cur_sha != fig.get("sourceSha256")

        return {
            "ok": True,
            "project": str(store.project_dir),
            "figId": fig_id, "figName": fig.get("name"), "viewBox": fig.get("viewBox"),
            "width": vw, "height": vh, "version": sc.get("version", 1),
            "sourceChangedOnDisk": src_changed,
            "aiDirection": sc.get("aiDirection"), "aiSize": sc.get("aiSize"),
            "elementCount": len(elements),
            "elements": elements,
            "groups": sc.get("groups", []),
            "aiTasks": ai_tasks,
            "diagnostics": issues,
            "memories": store.get_relevant_memories(),
        }


def save_back_original_svg_impl(store: Any, fig_id: str, svg_text: str) -> Dict[str, Any]:
    with store._lock:
        fig = store.get_figure_meta(fig_id)
        if not fig:
            return {"ok": False, "code": "ERR_NOT_FOUND", "error": f"Unknown figId: {fig_id}"}
        if not svg_text or "<svg" not in svg_text:
            return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Empty or invalid SVG content."}
        ed_dir = store.project_dir / "editable"
        ed_dir.mkdir(parents=True, exist_ok=True)
        fname = pathlib.Path(str(fig.get("fileName") or f"{fig_id}.svg")).name
        if not fname.lower().endswith(".svg"):
            fname += ".svg"
        target = ed_dir / fname
        bak_path = ""
        if target.is_file():
            bak_dir = ed_dir / ".studio_backups"
            bak_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            bak = bak_dir / f"{target.stem}.{stamp}.bak.svg"
            shutil.copy2(target, bak)
            bak_path = str(bak)
        atomic_write_text(target, svg_text)
        fig["sourceSha256"] = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
        return {"ok": True, "svgPath": str(target), "backupPath": bak_path, "outDir": str(ed_dir)}


def _port_xy(box: Dict[str, float], side: str, other: Dict[str, float] | None = None, gap: float = 4.0) -> Tuple[float, float]:
    cx, cy = box["x"] + box["w"] / 2.0, box["y"] + box["h"] / 2.0
    s = str(side or "auto").lower()
    if s == "auto" and other:
        ocx, ocy = other["x"] + other["w"] / 2.0, other["y"] + other["h"] / 2.0
        dx, dy = ocx - cx, ocy - cy
        s = ("right" if dx >= 0 else "left") if abs(dx) >= abs(dy) else ("bottom" if dy >= 0 else "top")
    if s == "top":
        return round(cx, 1), round(box["y"] - gap, 1)
    if s == "bottom":
        return round(cx, 1), round(box["y"] + box["h"] + gap, 1)
    if s == "left":
        return round(box["x"] - gap, 1), round(cy, 1)
    if s == "right":
        return round(box["x"] + box["w"] + gap, 1), round(cy, 1)
    return round(cx, 1), round(cy, 1)


def _update_ortho_endpoint(wps: List[List[float]], idx: int, adj: int, nx: float, ny: float) -> None:
    ox, oy = float(wps[idx][0]), float(wps[idx][1])
    ax, ay = float(wps[adj][0]), float(wps[adj][1])
    if len(wps) >= 3:
        if abs(ox - ax) <= 1.5 and abs(oy - ay) > 1.5:
            wps[adj] = [nx, ay]
        elif abs(oy - ay) <= 1.5 and abs(ox - ax) > 1.5:
            wps[adj] = [ax, ny]
    wps[idx] = [nx, ny]


def sync_bound_connectors_impl(store: Any, sc: Dict[str, Any]) -> None:
    """Keep connectors bound via fromBind/toBind attached after backend move/resize/align ops."""
    for it in sc.get("addedItems") or []:
        if not isinstance(it, dict) or it.get("hidden") or it.get("addType") != "connector":
            continue
        fb_ref = it.get("fromBind") if isinstance(it.get("fromBind"), dict) else None
        tb_ref = it.get("toBind") if isinstance(it.get("toBind"), dict) else None
        if not fb_ref and not tb_ref:
            continue
        fb = store._get_bbox(sc, str(fb_ref.get("id") or "")) if fb_ref else None
        tb = store._get_bbox(sc, str(tb_ref.get("id") or "")) if tb_ref else None
        wps = it.get("waypoints") if isinstance(it.get("waypoints"), list) and len(it["waypoints"]) >= 2 else None
        if fb and fb.get("w", 0) > 2:
            nx, ny = _port_xy(fb, str(fb_ref.get("side") or "auto"), tb)
            it["x"], it["y"] = nx, ny
            if wps is not None:
                _update_ortho_endpoint(wps, 0, 1, nx, ny)
        if tb and tb.get("w", 0) > 2:
            nx, ny = _port_xy(tb, str(tb_ref.get("side") or "auto"), fb)
            it["x2"], it["y2"] = nx, ny
            if wps is not None:
                _update_ortho_endpoint(wps, len(wps) - 1, len(wps) - 2, nx, ny)
