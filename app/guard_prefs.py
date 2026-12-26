"""User-configurable Quality Guard Presets & Gate Enforcement Policy for SciFigureStudio.

Persists per-user rule & workflow module preferences atomically in `<memory_dir>/guard_prefs.json`.
Built-in template promotion ALWAYS enforces the strict hard floor regardless of user toggles.
"""
from __future__ import annotations

import copy
import datetime
import json
import logging
import pathlib
from typing import Any, Dict, List

from learning_memory import get_memory_dir
from storage_guard import atomic_write_text, load_json_checked

LOGGER = logging.getLogger("scifigure.guard_prefs")

DEFAULT_PRESET_ID = "journal_strict"
VALID_RULE_MODES = ("hard", "warn", "off")
GATE_RULE_KEYS = ("structuralNesting", "structuralLegibility", "structuralLineWidth", "visualFidelity", "structuralContainerArea")
BOOL_RULE_KEYS = ("singlePartOnly",)
MODULE_KEYS = ("guidedWorkflow", "autoAvoidArrange", "localSelectionOnly", "autoCheckOnDraw")

BUILTIN_STRICT_ENFORCEMENT: Dict[str, str] = {
    "structuralNesting": "hard",
    "structuralLegibility": "hard",
    "structuralLineWidth": "hard",
    "structuralContainerArea": "warn",
    "visualFidelity": "hard",
}

GUARD_PRESETS: Dict[str, Dict[str, Any]] = {
    "free": {
        "id": "free",
        "label": "自由探索",
        "desc": "放开边框嵌套与参考图保真限制，仅保留文字重叠/出界提示，适合快速草图探索",
        "rules": {
            "structuralNesting": "off", "structuralLegibility": "warn", "structuralLineWidth": "off",
            "visualFidelity": "off", "structuralContainerArea": "off", "singlePartOnly": True,
        },
        "modules": {"guidedWorkflow": False, "autoAvoidArrange": True, "localSelectionOnly": True, "autoCheckOnDraw": False},
    },
    "journal_strict": {
        "id": "journal_strict",
        "label": "顶刊规范 · 推荐",
        "desc": "开启封闭框≤1层、最小字号≥5pt、raw_svg碰撞硬检；参考图色板/纹理仅在关联参考图时启用",
        "rules": {
            "structuralNesting": "hard", "structuralLegibility": "hard", "structuralLineWidth": "hard",
            "visualFidelity": "warn", "structuralContainerArea": "warn", "singlePartOnly": True,
        },
        "modules": {"guidedWorkflow": True, "autoAvoidArrange": True, "localSelectionOnly": True, "autoCheckOnDraw": True},
    },
    "repro_strict": {
        "id": "repro_strict",
        "label": "参考复现严检",
        "desc": "全部机械、结构与参考图色板/纹理保真指标均按硬门禁验收，未通过禁止标为 verified",
        "rules": {
            "structuralNesting": "hard", "structuralLegibility": "hard", "structuralLineWidth": "hard",
            "visualFidelity": "hard", "structuralContainerArea": "warn", "singlePartOnly": True,
        },
        "modules": {"guidedWorkflow": True, "autoAvoidArrange": True, "localSelectionOnly": True, "autoCheckOnDraw": True},
    },
}


def _now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _prefs_path() -> pathlib.Path:
    return get_memory_dir() / "guard_prefs.json"


def _default_config(preset_id: str = DEFAULT_PRESET_ID) -> Dict[str, Any]:
    pid = preset_id if preset_id in GUARD_PRESETS else DEFAULT_PRESET_ID
    base = GUARD_PRESETS[pid]
    return {"version": 1, "preset": pid, "rules": copy.deepcopy(base["rules"]), "modules": copy.deepcopy(base["modules"]), "updatedAt": ""}


def _infer_preset(rules: Dict[str, Any], modules: Dict[str, Any]) -> str:
    for pid, preset in GUARD_PRESETS.items():
        if preset["rules"] == rules and preset["modules"] == modules:
            return pid
    return "custom"


def _apply_rules_and_modules(cfg: Dict[str, Any], raw: Dict[str, Any]) -> None:
    raw_rules = raw.get("rules")
    if isinstance(raw_rules, dict):
        for rk in GATE_RULE_KEYS:
            if rk in raw_rules:
                val = str(raw_rules.get(rk) or "").strip().lower()
                if val in VALID_RULE_MODES:
                    cfg["rules"][rk] = val
        for bk in BOOL_RULE_KEYS:
            if bk in raw_rules:
                cfg["rules"][bk] = bool(raw_rules[bk])
    raw_mods = raw.get("modules")
    if isinstance(raw_mods, dict):
        for mk in MODULE_KEYS:
            if mk in raw_mods:
                cfg["modules"][mk] = bool(raw_mods[mk])


def _normalize_config(raw: Any) -> Dict[str, Any]:
    base_pid = str(raw.get("preset") or DEFAULT_PRESET_ID) if isinstance(raw, dict) else DEFAULT_PRESET_ID
    cfg = _default_config(base_pid)
    if not isinstance(raw, dict):
        return cfg
    _apply_rules_and_modules(cfg, raw)
    cfg["preset"] = _infer_preset(cfg["rules"], cfg["modules"])
    if isinstance(raw.get("updatedAt"), str):
        cfg["updatedAt"] = raw["updatedAt"]
    return cfg


def load_guard_prefs() -> Dict[str, Any]:
    """Load and validate user guard preferences, falling back to journal_strict defaults."""
    return _normalize_config(load_json_checked(_prefs_path(), _default_config(), LOGGER))


def save_guard_prefs(patch: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a preset or partial rules/modules patch and persist atomically."""
    cur = load_guard_prefs()
    if isinstance(patch, dict):
        req_preset = str(patch.get("preset") or "").strip()
        if req_preset in GUARD_PRESETS:
            cur["rules"] = copy.deepcopy(GUARD_PRESETS[req_preset]["rules"])
            cur["modules"] = copy.deepcopy(GUARD_PRESETS[req_preset]["modules"])
            cur["preset"] = req_preset
        _apply_rules_and_modules(cur, patch)
    cur["preset"] = _infer_preset(cur["rules"], cur["modules"])
    cur["updatedAt"] = _now_iso()
    atomic_write_text(_prefs_path(), json.dumps(cur, ensure_ascii=False, indent=2))
    return cur


def get_guard_prefs_payload() -> Dict[str, Any]:
    """Return UI/API payload with active config and ordered preset definitions."""
    presets_out: List[Dict[str, Any]] = []
    for pid in ("free", "journal_strict", "repro_strict"):
        p = GUARD_PRESETS[pid]
        presets_out.append({
            "id": p["id"], "label": p["label"], "name": p["label"], "desc": p["desc"],
            "rules": copy.deepcopy(p["rules"]), "modules": copy.deepcopy(p["modules"]),
        })
    return {"ok": True, "config": load_guard_prefs(), "presets": presets_out}


def effective_gate_enforcement(builtin: bool = False) -> Dict[str, str]:
    """Return effective gate enforcement modes; built-in promotion ALWAYS uses strict hard floor."""
    if builtin:
        return dict(BUILTIN_STRICT_ENFORCEMENT)
    rules = load_guard_prefs().get("rules") or {}
    return {
        rk: (str(rules.get(rk) or BUILTIN_STRICT_ENFORCEMENT[rk]).strip().lower()
             if str(rules.get(rk) or "").strip().lower() in VALID_RULE_MODES else BUILTIN_STRICT_ENFORCEMENT[rk])
        for rk in GATE_RULE_KEYS
    }
