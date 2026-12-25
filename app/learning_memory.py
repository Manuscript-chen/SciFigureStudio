"""Single-owner 3-tier collaboration self-learning memory and human edit-trace extractor.

Tiers:
- Tier 1 (Project): <project>/drafts/project_style_memory.json
- Tier 2 (Personal): <memory_dir>/user_figure_prefs.json (honors SCIFIGURE_MEMORY_DIR for test isolation)
- Tier 3 (Mother Skill Proposal): <memory_dir>/skill_proposals.json
"""
from __future__ import annotations

import datetime
import logging
import os
import pathlib
import re
from typing import Any, Dict, List

from storage_guard import atomic_write_json, load_json_checked

LOGGER = logging.getLogger("scifigure.memory")
APP_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_memory_dir() -> pathlib.Path:
    """Resolve personal memory dir; honors SCIFIGURE_MEMORY_DIR and SCIFIGURE_DATA_DIR."""
    override = os.environ.get("SCIFIGURE_MEMORY_DIR", "").strip()
    if override:
        mem_dir = pathlib.Path(override)
    else:
        data_override = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
        mem_dir = (pathlib.Path(data_override) / "memory") if data_override else (APP_ROOT / "memory")
    mem_dir.mkdir(parents=True, exist_ok=True)
    return mem_dir


def extract_edit_trace(project_dir: pathlib.Path, fig_meta: Dict[str, Any], sc: Dict[str, Any], fig_id: str) -> Dict[str, Any]:
    """Compare human edits & AI rollbacks against original SVG blocks to propose reusable lessons."""
    blocks = sc.get("blocks", {})
    halo_n = 0
    punct_fixes: List[str] = []
    swaps: List[str] = []
    moves_n = 0
    scales_n = 0
    deletes_n = 0
    locks_n = 0
    orig_map = {b["id"]: b for b in fig_meta.get("blocks", [])}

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

    added_items = [a for a in (sc.get("addedItems") or []) if isinstance(a, dict)]
    prov = (sc.get("meta") or {}).get("provenance") if isinstance(sc.get("meta"), dict) else {}
    ai_hist = sc.get("aiHistory") if isinstance(sc.get("aiHistory"), list) else []
    has_ai_build = bool((prov or {}).get("actor") in ("ai", "external_script") or any(isinstance(h, dict) and h.get("actor") in ("ai", "external_script") for h in ai_hist))
    is_pure_ai = bool(has_ai_build and not (prov or {}).get("manualModified") and not any(a.get("createdBy") == "human" for a in added_items))

    def _is_human_added(a: Dict[str, Any]) -> bool:
        cb = str(a.get("createdBy") or "").strip().lower()
        if cb:
            return cb == "human"
        return not is_pure_ai

    added_conns = sum(1 for a in added_items if a.get("addType") == "connector")
    human_added_conns = sum(1 for a in added_items if a.get("addType") == "connector" and _is_human_added(a))
    added_shapes = sum(1 for a in added_items if a.get("addType") == "shape")
    added_texts = sum(1 for a in added_items if a.get("addType") == "text")

    lessons: List[Dict[str, Any]] = []
    if halo_n >= 1:
        lessons.append({
            "id": "lesson_halo", "category": "视觉避线",
            "summary": f"本图你手动给 {halo_n} 处文字开启了“白色挡线光晕”，跨线文字默认应配白底光晕防止连线切字。",
            "suggestedTier": "skill_proposal" if halo_n >= 2 else "project",
        })
    if punct_fixes:
        lessons.append({
            "id": "lesson_punct", "category": "中文标点",
            "summary": f"本图你手动修正了 {len(punct_fixes)} 处空格断词（如 {punct_fixes[0][:34]}），AI 出图应直接使用中文顿号和逗号。",
            "suggestedTier": "skill_proposal",
        })
    if swaps:
        lessons.append({
            "id": "lesson_swaps", "category": "组件偏好",
            "summary": f"本图你手动替换了 {len(swaps)} 处图形组件（{'; '.join(swaps[:2])}），同项目后续图优先沿用选中风格。",
            "suggestedTier": "project",
        })
    if human_added_conns >= 1:
        lessons.append({
            "id": "lesson_conns", "category": "结构联动",
            "summary": f"本图你额外补画了 {human_added_conns} 条连线箭头，AI 初稿需要补全模块之间的指向关系。",
            "suggestedTier": "skill_proposal" if human_added_conns >= 2 else "project",
        })
    if moves_n + scales_n >= 3:
        lessons.append({
            "id": "lesson_layout", "category": "版面微调",
            "summary": f"本图你手动调整了 {moves_n} 处位置和 {scales_n} 处缩放，后续 AI 完稿前应先运行对齐和等距分布。",
            "suggestedTier": "user_pref",
        })
    if not is_pure_ai and (sc.get("paletteId") != "original" or sc.get("canvasBgId") != "pure_white"):
        lessons.append({
            "id": "lesson_palette", "category": "配色与纸底",
            "summary": f"本图选用了配色“{sc.get('paletteId')}”和纸底“{sc.get('canvasBgId')}”，可在同一课题的配图中保持一致。",
            "suggestedTier": "project",
        })
    if sc.get("aiUndoCount", 0) > 0:
        lessons.append({
            "id": "lesson_ai_undo", "category": "AI 协作纠偏",
            "summary": f"本次协作中你撤销了 AI 修改 {sc['aiUndoCount']} 次，AI 批量改动前应缩小单步范围并避开已调好的区域。",
            "suggestedTier": "user_pref",
        })

    trace = {
        "timestamp": _now_iso(),
        "project": project_dir.name,
        "figId": fig_id,
        "figName": fig_meta.get("name", fig_id),
        "pureAiBuilt": is_pure_ai,
        "stats": {
            "white_halos": halo_n, "punct_fixes": len(punct_fixes), "swaps": len(swaps),
            "moves": moves_n, "scales": scales_n, "deletes": deletes_n, "locks": locks_n,
            "added_connectors": added_conns, "human_added_connectors": human_added_conns,
            "added_shapes": added_shapes, "added_texts": added_texts,
            "ai_undo_count": sc.get("aiUndoCount", 0),
        },
        "lessons": lessons,
    }
    trace_path = project_dir / "drafts" / "human_edit_trace.json"
    existing = load_json_checked(trace_path, {"traces": []}, LOGGER)
    existing.setdefault("traces", []).append(trace)
    existing["traces"] = existing["traces"][-40:]
    atomic_write_json(trace_path, existing)
    return trace


def save_learning_decisions(project_dir: pathlib.Path, fig_id: str, decisions: List[Dict[str, str]]) -> Dict[str, int]:
    """Route user-confirmed lessons cleanly into Tier 1 (project), Tier 2 (user), or Tier 3 (skill)."""
    counts = {"project": 0, "user_pref": 0, "skill_proposal": 0}
    mem_dir = get_memory_dir()
    user_prefs_path = mem_dir / "user_figure_prefs.json"
    proposals_path = mem_dir / "skill_proposals.json"
    proj_mem_path = project_dir / "drafts" / "project_style_memory.json"

    proj_mem = load_json_checked(proj_mem_path, {"project": project_dir.name, "rules": []}, LOGGER)
    user_mem = load_json_checked(user_prefs_path, {"preferences": []}, LOGGER)
    proposals = load_json_checked(proposals_path, {"proposals": []}, LOGGER)

    for d in decisions:
        tier = d.get("tier", "skip")
        summary = (d.get("summary") or "").strip()
        cat = (d.get("category") or "通用").strip()
        if not summary or tier == "skip":
            continue
        entry = {"ts": _now_iso(), "project": project_dir.name, "figId": fig_id, "category": cat, "summary": summary}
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
        atomic_write_json(proj_mem_path, proj_mem)
    if counts["user_pref"]:
        atomic_write_json(user_prefs_path, user_mem)
    if counts["skill_proposal"]:
        atomic_write_json(proposals_path, proposals)
    return counts


def get_relevant_memories(project_dir: pathlib.Path) -> Dict[str, Any]:
    mem_dir = get_memory_dir()
    proj_mem = load_json_checked(project_dir / "drafts" / "project_style_memory.json", {"rules": []}, LOGGER)
    user_mem = load_json_checked(mem_dir / "user_figure_prefs.json", {"preferences": []}, LOGGER)
    proposals = load_json_checked(mem_dir / "skill_proposals.json", {"proposals": []}, LOGGER)
    return {
        "projectRules": proj_mem.get("rules", [])[-12:],
        "userPreferences": user_mem.get("preferences", [])[-12:],
        "pendingSkillProposals": len([p for p in proposals.get("proposals", []) if p.get("status") == "pending_mother_review"]),
    }
