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
            if b1["x"] < 2 or b1["y"] < 2 or b1["x"] + b1["w"] > vw - 2 or b1["y"] + b1["h"] > vh - 2:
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
