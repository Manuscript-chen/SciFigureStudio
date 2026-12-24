"""Crash-safe persistence for user custom diagram templates and favorite icons.

Honors SCIFIGURE_MEMORY_DIR when set (isolated QA/preflight runs never touch user data).
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import time
import uuid
from typing import Any, Dict, List

from storage_guard import atomic_write_text

LOGGER = logging.getLogger("scifigure.templates")

MAX_TEMPLATES = 300
MAX_FAVORITES = 200


def _store_dir() -> pathlib.Path:
    env_dir = os.environ.get("SCIFIGURE_MEMORY_DIR", "").strip()
    if env_dir:
        base = pathlib.Path(env_dir)
    else:
        data_dir = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
        base = (pathlib.Path(data_dir) / "memory") if data_dir else (pathlib.Path(__file__).resolve().parent.parent / "memory")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _load_json(path: pathlib.Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Failed reading %s: %s", path.name, exc)
        return default


class TemplatesStore:
    def __init__(self) -> None:
        self._base = _store_dir()

    @property
    def _tpl_path(self) -> pathlib.Path:
        return self._base / "custom_templates.json"

    @property
    def _fav_path(self) -> pathlib.Path:
        return self._base / "icon_favorites.json"

    def list_all(self) -> Dict[str, Any]:
        tpls = _load_json(self._tpl_path, [])
        favs = _load_json(self._fav_path, [])
        if not isinstance(tpls, list):
            tpls = []
        if not isinstance(favs, list):
            favs = []
        return {"ok": True, "templates": tpls, "favorites": favs}

    def save_template(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        name = str(payload.get("name") or "").strip()[:48]
        if not name:
            return {"ok": False, "code": "ERR_INVALID_TEMPLATE", "error": "模板名称不能为空"}
        category = str(payload.get("category") or "custom").strip()[:24]
        items = payload.get("items")
        if not isinstance(items, list) or not items:
            return {"ok": False, "code": "ERR_INVALID_TEMPLATE", "error": "当前画布没有可保存的可编辑元素"}
        if len(items) > 500:
            items = items[:500]

        thumb_svg = str(payload.get("thumbSvg") or "")
        if len(thumb_svg) > 120_000:
            thumb_svg = ""

        tpls = _load_json(self._tpl_path, [])
        if not isinstance(tpls, list):
            tpls = []
        tags = payload.get("tags")
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        elif not isinstance(tags, list):
            tags = []
        entry = {
            "id": str(payload.get("id") or f"utpl_{uuid.uuid4().hex[:8]}"),
            "name": name,
            "category": category,
            "venue": str(payload.get("venue") or "自定义").strip()[:28],
            "desc": str(payload.get("desc") or "").strip()[:160],
            "sourceRef": str(payload.get("sourceRef") or "").strip()[:120],
            "reusableSlots": str(payload.get("reusableSlots") or "").strip()[:220],
            "tags": [str(t)[:24] for t in tags[:8]],
            "width": float(payload.get("width") or 900),
            "height": float(payload.get("height") or 540),
            "items": items,
            "thumbSvg": thumb_svg,
            "createdAt": int(time.time()),
        }
        tpls = [t for t in tpls if str(t.get("id")) != entry["id"]]
        tpls.insert(0, entry)
        tpls = tpls[:MAX_TEMPLATES]
        atomic_write_text(self._tpl_path, json.dumps(tpls, ensure_ascii=False, indent=2))
        return {"ok": True, "template": entry, "templates": tpls}

    def delete_template(self, tpl_id: str) -> Dict[str, Any]:
        tid = str(tpl_id or "").strip()
        tpls = _load_json(self._tpl_path, [])
        if not isinstance(tpls, list):
            tpls = []
        new_tpls = [t for t in tpls if str(t.get("id")) != tid]
        atomic_write_text(self._tpl_path, json.dumps(new_tpls, ensure_ascii=False, indent=2))
        return {"ok": True, "deleted": len(new_tpls) < len(tpls), "templates": new_tpls}

    def toggle_favorite(self, icon_id: str) -> Dict[str, Any]:
        iid = str(icon_id or "").strip()[:64]
        if not iid:
            return {"ok": False, "code": "ERR_INVALID_ICON", "error": "无效图标编号"}
        favs: List[str] = _load_json(self._fav_path, [])
        if not isinstance(favs, list):
            favs = []
        if iid in favs:
            favs = [x for x in favs if x != iid]
            is_fav = False
        else:
            favs.insert(0, iid)
            favs = favs[:MAX_FAVORITES]
            is_fav = True
        atomic_write_text(self._fav_path, json.dumps(favs, ensure_ascii=False, indent=2))
        return {"ok": True, "iconId": iid, "favorited": is_fav, "favorites": favs}
