"""Prompt Preflight Length/Token Gate, Stage-Isolated Context & Followup Style Continuity (Task G2-G5).

Provides purely structural orchestration around `app/ai_prompts.py` and `app/style_profiles/*.json`
without rewriting their aesthetic prose:
- Configurable character & token hard limits (`app/prompt_limits.json`), using exact formula
  `ceil(cjk_chars * 0.8 + other_chars / 4)`.
- Stage-isolated context assembly (`plan`, `retrieve`, `draw`, `review`, `auto`), where `review`
  runs in an independent context (`independentContext=True`).
- Followup injection of compact single style-profile summary + figure's established style
  decisions (palette, fonts, line widths, panel structure).
- Strict single style-pack isolation and top-k (<=3) structured prototype summaries.
"""
from __future__ import annotations

import collections
import json
import logging
import math
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

from style_profile_loader import (
    format_style_profile_block,
    match_design_prototypes,
    resolve_style_profile,
)

LOGGER = logging.getLogger("scifigure.prompt_orch")

APP_DIR = pathlib.Path(__file__).resolve().parent
LIMITS_PATH = APP_DIR / "prompt_limits.json"

_CJK_RE = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")

DEFAULT_LIMITS: Dict[str, Any] = {
    "version": "5.5",
    "enforce": True,
    "mainRulesMaxChars": 5550,
    "styleProfileMaxChars": 950,
    "styleProfileJsonMaxChars": 1600,
    "systemMaxChars": 6800,
    "totalPromptMaxChars": 8200,
    "totalPromptMaxTokens": 4000,
    "prototypesTopKMax": 3,
    "stageLimits": {
        "plan": {"mainRulesMaxChars": 2100, "systemMaxChars": 3400, "maxChars": 4400, "maxTokens": 2700},
        "retrieve": {"mainRulesMaxChars": 1650, "systemMaxChars": 1750, "maxChars": 2900, "maxTokens": 1600},
        "draw": {"mainRulesMaxChars": 4800, "systemMaxChars": 7200, "maxChars": 8200, "maxTokens": 3800},
        "review": {"mainRulesMaxChars": 1100, "systemMaxChars": 2600, "maxChars": 3600, "maxTokens": 2100},
    },
}

VALID_STAGES = ("auto", "plan", "retrieve", "draw", "review")


def load_prompt_limits(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_LIMITS))
    if LIMITS_PATH.exists():
        try:
            loaded = json.loads(LIMITS_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update({k: v for k, v in loaded.items() if k != "stageLimits"})
                if isinstance(loaded.get("stageLimits"), dict):
                    for sk, sv in loaded["stageLimits"].items():
                        if isinstance(sv, dict):
                            cfg["stageLimits"].setdefault(sk, {}).update(sv)
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("Failed to load prompt_limits.json: %s", exc)
    if isinstance(override, dict):
        cfg.update(override)
    return cfg


def count_chars_and_tokens(text: str) -> Dict[str, int]:
    """Count total chars, CJK chars, non-CJK chars, and estimated tokens (CJK*0.8 + other/4)."""
    s = str(text or "")
    total = len(s)
    cjk = len(_CJK_RE.findall(s))
    other = total - cjk
    est_tokens = int(math.ceil(cjk * 0.8 + other / 4.0))
    return {"chars": total, "cjkChars": cjk, "otherChars": other, "estTokens": est_tokens}


def preflight_check_prompt(
    sections: List[Dict[str, Any]],
    *,
    stage: str = "auto",
    injected_profiles: Optional[List[str]] = None,
    limits_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run hard length/token and single-profile-isolation preflight checks before model dispatch."""
    cfg = load_prompt_limits(limits_override)
    enforce = bool(cfg.get("enforce", True))
    st_lim = (cfg.get("stageLimits") or {}).get(stage) if stage != "auto" else None
    main_max = int((st_lim or {}).get("mainRulesMaxChars") or cfg.get("mainRulesMaxChars", 5550))
    prof_max = int(cfg.get("styleProfileMaxChars", 950))
    sys_max = int((st_lim or {}).get("systemMaxChars") or cfg.get("systemMaxChars", 6800))
    total_max_chars = int((st_lim or {}).get("maxChars") or cfg.get("totalPromptMaxChars", 8200))
    total_max_tokens = int((st_lim or {}).get("maxTokens") or cfg.get("totalPromptMaxTokens", 4000))

    sec_stats: List[Dict[str, Any]] = []
    main_chars = 0
    prof_chars = 0
    user_chars = 0
    full_chunks: List[str] = []

    for sec in sections:
        sid = str(sec.get("id") or "section")
        label = str(sec.get("label") or sid)
        cat = str(sec.get("category") or "other")
        content = str(sec.get("text") or "")
        if not content:
            continue
        full_chunks.append(content)
        st = count_chars_and_tokens(content)
        sec_stats.append({"id": sid, "label": label, "category": cat, **st})
        if cat == "main_rules":
            main_chars += st["chars"]
        elif cat == "style_profile":
            prof_chars += st["chars"]
        elif cat == "user_input":
            user_chars += st["chars"]

    full_text = "\n".join(full_chunks)
    tot = count_chars_and_tokens(full_text)
    system_chars = max(0, tot["chars"] - user_chars)
    violations: List[Dict[str, Any]] = []
    offending: List[Dict[str, Any]] = []

    def _add_offending(items: List[Dict[str, Any]]) -> None:
        seen_ids = {s["id"] for s in offending}
        for s in items:
            if s["id"] not in seen_ids:
                offending.append(s)
                seen_ids.add(s["id"])

    if main_chars > main_max:
        main_secs = sorted([s for s in sec_stats if s["category"] == "main_rules"], key=lambda x: x["chars"], reverse=True)
        violations.append({
            "rule": "mainRulesMaxChars",
            "actual": main_chars,
            "limit": main_max,
            "message": f"主分支规则合计 {main_chars} 字符超过上限 {main_max} 字符",
        })
        _add_offending(main_secs)

    if prof_chars > prof_max:
        prof_secs = sorted([s for s in sec_stats if s["category"] == "style_profile"], key=lambda x: x["chars"], reverse=True)
        violations.append({
            "rule": "styleProfileMaxChars",
            "actual": prof_chars,
            "limit": prof_max,
            "message": f"单风格包 {prof_chars} 字符超过上限 {prof_max} 字符",
        })
        _add_offending(prof_secs)

    if system_chars > sys_max:
        sys_secs = sorted([s for s in sec_stats if s["category"] != "user_input"], key=lambda x: x["chars"], reverse=True)[:3]
        violations.append({
            "rule": "systemMaxChars",
            "actual": system_chars,
            "limit": sys_max,
            "message": f"系统提示词(不含用户输入) {system_chars} 字符超过上限 {sys_max} 字符",
        })
        _add_offending(sys_secs)

    if tot["chars"] > total_max_chars:
        violations.append({
            "rule": "totalPromptMaxChars",
            "actual": tot["chars"],
            "limit": total_max_chars,
            "message": f"提示词总长 {tot['chars']} 字符超过上限 {total_max_chars} 字符",
        })
        _add_offending(sorted(sec_stats, key=lambda x: x["chars"], reverse=True)[:3])

    if tot["estTokens"] > total_max_tokens:
        violations.append({
            "rule": "totalPromptMaxTokens",
            "actual": tot["estTokens"],
            "limit": total_max_tokens,
            "message": f"估算 Token {tot['estTokens']} 超过上限 {total_max_tokens}",
        })
        _add_offending(sorted(sec_stats, key=lambda x: x["estTokens"], reverse=True)[:3])

    profs = [p for p in (injected_profiles or []) if p and p != "auto"]
    if len(set(profs)) > 1:
        violations.append({
            "rule": "singleStyleProfileIsolation",
            "actual": len(set(profs)),
            "limit": 1,
            "message": f"禁止同时注入多个风格包：{sorted(set(profs))}",
        })

    blocked = enforce and bool(violations)
    return {
        "ok": not blocked,
        "code": "ERR_PROMPT_OVER_LIMIT" if blocked else "",
        "enforce": enforce,
        "stage": stage,
        "totalChars": tot["chars"],
        "systemChars": system_chars,
        "userInputChars": user_chars,
        "cjkChars": tot["cjkChars"],
        "otherChars": tot["otherChars"],
        "estTokens": tot["estTokens"],
        "mainRulesChars": main_chars,
        "styleProfileChars": prof_chars,
        "limits": {
            "mainRulesMaxChars": main_max,
            "styleProfileMaxChars": prof_max,
            "systemMaxChars": sys_max,
            "totalPromptMaxChars": total_max_chars,
            "totalPromptMaxTokens": total_max_tokens,
        },
        "sections": sec_stats,
        "offendingSections": offending,
        "violations": violations,
    }


def extract_figure_style_decisions(fig_meta: Dict[str, Any], sc: Dict[str, Any]) -> Dict[str, Any]:
    """Extract established palette, fonts, line widths, and panel structure from a live scene (Task G4)."""
    color_counts: collections.Counter[str] = collections.Counter()
    font_counts: collections.Counter[str] = collections.Counter()
    font_sizes: List[float] = []
    line_widths: collections.Counter[float] = collections.Counter()
    panels: List[str] = []

    for it in (sc.get("addedItems") or []):
        if not isinstance(it, dict) or it.get("hidden"):
            continue
        for ck in ("fillHex", "strokeHex", "colorHex"):
            hv = str(it.get(ck) or "").strip().lower()
            if re.match(r"^#[0-9a-f]{6}$", hv) and hv not in ("#ffffff", "#f8fafc", "#000000"):
                color_counts[hv] += 1
        ff = str(it.get("fontFamily") or "").strip()
        if ff:
            font_counts[ff.split(",")[0].strip()] += 1
        if it.get("fontSize") is not None:
            try:
                font_sizes.append(float(it["fontSize"]))
            except (TypeError, ValueError) as exc:
                LOGGER.debug("Skip invalid fontSize %r: %s", it.get("fontSize"), exc)
        if it.get("strokeWidth") is not None and it.get("strokeMode") != "none":
            try:
                sw = round(float(it["strokeWidth"]), 2)
                if sw > 0:
                    line_widths[sw] += 1
            except (TypeError, ValueError) as exc:
                LOGGER.debug("Skip invalid strokeWidth %r: %s", it.get("strokeWidth"), exc)
        if it.get("isPanelContainer") or str(it.get("id") or "").startswith("add_panel_box_"):
            panels.append(str(it.get("panelKey") or it.get("label") or it.get("id")))

    pm = sc.get("panelMeta") if isinstance(sc.get("panelMeta"), dict) else {}
    cap = sc.get("captionArea") if isinstance(sc.get("captionArea"), dict) else {}
    return {
        "canvasSize": f"{int(fig_meta.get('width') or 900)}x{int(fig_meta.get('height') or 540)}",
        "paletteId": sc.get("paletteId") or "original",
        "paletteHexes": [c for c, _ in color_counts.most_common(6)],
        "fonts": [f for f, _ in font_counts.most_common(3)],
        "fontSizeRangePx": [round(min(font_sizes), 1), round(max(font_sizes), 1)] if font_sizes else [],
        "lineWidthsPx": [w for w, _ in line_widths.most_common(4)],
        "panelStructure": {
            "count": len(panels),
            "keys": panels[:12],
            "grid": f"{pm.get('rows')}x{pm.get('cols')}" if pm.get("rows") and pm.get("cols") else "",
            "captionEnabled": bool(cap.get("enabled")),
        },
    }


def format_style_decisions_block(decisions: Dict[str, Any]) -> str:
    pal = ", ".join(decisions.get("paletteHexes") or []) or decisions.get("paletteId") or "original"
    fonts = ", ".join(decisions.get("fonts") or []) or "默认"
    fs_rng = decisions.get("fontSizeRangePx") or []
    fs_str = f"{fs_rng[0]}~{fs_rng[1]}px" if len(fs_rng) == 2 else "未定"
    lws = ", ".join(f"{w}px" for w in (decisions.get("lineWidthsPx") or [])) or "1.4px"
    ps = decisions.get("panelStructure") or {}
    pan_str = f"{ps['count']} 面板 ({'/'.join(ps.get('keys') or [])})" if ps.get("count") else "单画幅"
    if ps.get("grid"):
        pan_str += f" [{ps['grid']}]"
    return (
        "【本图已确定风格决定（追问务必沿用，禁止擅自改换色系与字体）】\n"
        f"- 画幅：{decisions.get('canvasSize')} | 色板：{pal}\n"
        f"- 字体：{fonts}（字号 {fs_str}）| 常用线宽：{lws}\n"
        f"- 面板结构：{pan_str}{' · 含底部图注区' if ps.get('captionEnabled') else ''}\n"
    )


def format_style_profile_short_summary(profile: Optional[Dict[str, Any]]) -> str:
    """Compact <=260-char summary of ONE active style profile for followup turns (Task G4/G5)."""
    if not profile:
        return ""
    pal = profile.get("palette") or {}
    fonts = profile.get("preferredFonts") or {}
    dl = profile.get("densityLimit") or {}
    return (
        f"【当前风格包摘要：{profile.get('label', profile.get('id'))}（单包隔离）】"
        f"字体 `{fonts.get('heading','')}`/`{fonts.get('body','')}`；"
        f"主/辅/强调色 `{pal.get('primary','')}`/`{pal.get('secondary','')}`/`{pal.get('accent','')}`；"
        f"单框 <= {dl.get('maxWordsPerBox', 14)} 词，带框数 <= {dl.get('maxBorderedBoxes', 8)}。\n"
    )


def format_prototypes_topk_summary(intent: str, profile_id: str, top_k: int = 3) -> Tuple[str, List[Dict[str, Any]]]:
    """Fetch top-k (<=3) structured design prototype summaries without dumping full template payloads (Task G5)."""
    k = max(1, min(3, int(top_k)))
    res = match_design_prototypes(intent or "科研示意图", profile=profile_id or "auto", top_k=k)
    matches = (res.get("matches") or [])[:k]
    if not matches:
        return "", []
    lines = ["【按需检索原型摘要（Top-3 结构化摘要，严禁死抄坐标）】"]
    for i, m in enumerate(matches, 1):
        lines.append(
            f"{i}. {m.get('name')} [{m.get('profile') or 'universal'} | {m.get('aspect')}]："
            f"场景={str(m.get('narrativeScene') or '')[:60]}；槽位={str(m.get('reusableSlots') or '')[:55]}"
        )
    return "\n".join(lines) + "\n", matches


def build_staged_prompt_sections(
    *,
    stage: str,
    fig_meta: Dict[str, Any],
    sc: Dict[str, Any],
    instruction: str,
    selected_ids: List[str],
    server_url: str,
    tools_py: pathlib.Path,
    py_exe: str,
    resolved_prof: Optional[Dict[str, Any]],
    mem_block: str,
    snap: str,
    ops_cheatsheet: str,
    prompt_version: str,
) -> Tuple[List[Dict[str, Any]], bool, List[Dict[str, Any]]]:
    """Build stage-isolated prompt sections for `plan`, `retrieve`, `draw`, or `review` (Task G3).

    Returns (sections, independent_context, matched_prototypes).
    """
    fig_id = fig_meta.get("id", "fig_1")
    prof_id = resolved_prof["id"] if resolved_prof else "auto"
    prof_block = format_style_profile_block(resolved_prof)
    decisions = extract_figure_style_decisions(fig_meta, sc)
    dec_block = format_style_decisions_block(decisions)
    sections: List[Dict[str, Any]] = []
    matched_protos: List[Dict[str, Any]] = []
    independent_ctx = False

    if stage == "plan":
        proto_txt, matched_protos = format_prototypes_topk_summary(instruction, prof_id, top_k=3)
        sections.append({
            "id": "stage_plan_header",
            "label": "规划阶段指令",
            "category": "main_rules",
            "text": (
                f"你是 SciFigureStudio（v{prompt_version}）科研配图【规划阶段】架构师。当前阶段仅输出结构化构图方案，不执行绘制操作。\n"
                "请输出：① 核心视觉主角与画幅比例；② 面板/分区骨架；③ 色板与字体方案；④ 需要检索的素材/底图/数据图清单。\n"
            ),
        })
        if proto_txt:
            sections.append({"id": "prototypes_topk", "label": "Top-3 原型摘要", "category": "stage_header", "text": proto_txt})
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
        sections.append({"id": "user_input", "label": "用户需求", "category": "user_input", "text": f"目标画布：{fig_id}\n用户需求：{instruction}"})
        return sections, False, matched_protos

    if stage == "retrieve":
        hints = ", ".join((resolved_prof or {}).get("searchJournalHints") or ["Nature Communications", "Science Advances"])
        sections.append({
            "id": "stage_retrieve_header",
            "label": "检索阶段指令",
            "category": "main_rules",
            "text": (
                f"你是 SciFigureStudio（v{prompt_version}）科研配图【素材检索阶段】助手。仅检索并缓存所需矢量/实景/地理底图/参考图，不执行绘制。\n"
                f"可用命令：\n"
                f"- 离线标本：`\"{py_exe}\" \"{tools_py}\" --server {server_url} list-specimens --query \"<词>\"`\n"
                f"- Bioicons 2829 科研矢量：`\"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode asset --kind sci_vector --query \"q1|q2\" --max-results 2`\n"
                f"- 公开科研实景：`\"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode asset --kind photo --query \"q1|q2\" --max-results 2`\n"
                f"- 地理底图：`\"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode map_tile --bbox lon0,lat0,lon1,lat1 --style street_nolabels|ocean_bathymetry|satellite`\n"
                f"- 优先期刊参考源：{hints}\n"
            ),
        })
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": format_style_profile_short_summary(resolved_prof)})
        sections.append({"id": "user_input", "label": "检索需求", "category": "user_input", "text": f"当前画布：{fig_id}\n检索目标：{instruction}"})
        return sections, False, []

    if stage == "draw":
        sections.append({
            "id": "stage_draw_header",
            "label": "绘制阶段指令",
            "category": "main_rules",
            "text": (
                f"你是 SciFigureStudio（v{prompt_version}）科研配图【绘制阶段】执行器。仅依据已确定的规划与已缓存素材，用原生可编辑 ops 一次性写入画布。\n"
                f"写入命令：`\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"绘制提交\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"`\n"
                f"选中元素：{selected_ids}\n"
            ),
        })
        sections.append({"id": "ops_cheatsheet", "label": "画布工具原语", "category": "main_rules", "text": ops_cheatsheet})
        sections.append({"id": "style_decisions", "label": "已确定风格决定", "category": "style_decisions", "text": dec_block})
        sections.append({"id": "canvas_snapshot", "label": "当前画布快照", "category": "canvas_snapshot", "text": f"【当前画布快照】\n{snap}\n"})
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
        if mem_block:
            sections.append({"id": "memories", "label": "项目与用户记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "绘制任务", "category": "user_input", "text": f"用户要求：{instruction}"})
        return sections, False, []

    # stage == "review" -> Independent review/audit context (no drawing-session confirmation bias!)
    independent_ctx = True
    raw_lr = (sc.get("meta") or {}).get("lastRender") if isinstance(sc.get("meta"), dict) else None
    last_ren = raw_lr if isinstance(raw_lr, dict) else {}
    audit_brief = json.dumps({
        "overlapCount": last_ren.get("overlapCount"),
        "textLineHitCount": last_ren.get("textLineHitCount"),
        "textBorderHitCount": last_ren.get("textBorderHitCount"),
        "oobCount": last_ren.get("oobCount"),
        "colorHistCorr": last_ren.get("colorHistCorr"),
        "textureRatio": last_ren.get("textureRatio"),
        "grayCorr": last_ren.get("grayCorr"),
        "visualFidelityWarnings": last_ren.get("visualFidelityWarnings") or [],
        "structuralAudit": last_ren.get("structuralAudit") or {},
        "pngPath": last_ren.get("pngPath") or "",
    }, ensure_ascii=False, indent=1)
    sections.append({
        "id": "stage_review_header",
        "label": "独立审稿自检指令",
        "category": "main_rules",
        "text": (
            f"你是 SciFigureStudio（v{prompt_version}）科研配图【独立审稿自检】审稿人（独立上下文，不继承绘制会话偏见）。\n"
            f"1. 执行渲染获取最新成图与指标：`\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id}`；\n"
            "2. 查看成图及结构审计指标，逐项列出阻塞缺陷（文字重叠/压线/越界、容器嵌套过深、字号线宽过小、色彩与视觉失真告警）；\n"
            "3. 给出明确的最小增量修补 ops 建议或判定通过/打回。\n"
        ),
    })
    sections.append({"id": "audit_snapshot", "label": "渲染与结构指标快照", "category": "canvas_snapshot", "text": f"【最近一次渲染指标】\n{audit_brief}\n"})
    sections.append({"id": "style_decisions", "label": "已确定风格决定", "category": "style_decisions", "text": dec_block})
    if prof_block:
        sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
    sections.append({"id": "user_input", "label": "审稿要求", "category": "user_input", "text": f"审稿目标：{instruction or '请执行出版级独立审稿检查'}"})
    return sections, independent_ctx, []


def run_offline_prompt_audit(limits_override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Offline sweep across all 9 prompt branches x 4 style profiles + raw JSON sizes + isolation."""
    from ai_prompts import PROMPT_VERSION, build_canvas_ai_prompt

    cfg = load_prompt_limits(limits_override)
    prof_json_max = int(cfg.get("styleProfileJsonMaxChars", 1600))
    profiles = ("mcm", "cumcm", "nsfc", "nature_science")
    prof_dir = APP_DIR / "style_profiles"
    failures: List[str] = []
    profile_json_sizes: Dict[str, int] = {}
    profile_labels: Dict[str, str] = {}

    for pid in profiles:
        pfile = prof_dir / f"{pid}.json"
        if not pfile.exists():
            failures.append(f"Missing style profile file: {pfile.name}")
            continue
        raw_txt = pfile.read_text(encoding="utf-8")
        sz = len(raw_txt)
        profile_json_sizes[pid] = sz
        if sz > prof_json_max:
            failures.append(f"style_profiles/{pid}.json has {sz} chars > styleProfileJsonMaxChars({prof_json_max})")
        try:
            parsed = json.loads(raw_txt)
            profile_labels[pid] = str(parsed.get("label") or pid)
        except json.JSONDecodeError as exc:
            failures.append(f"style_profiles/{pid}.json invalid JSON: {exc}")

    sample_fig = {"id": "fig_audit_1", "name": "AuditFigure", "width": 960, "height": 580, "blocks": []}
    sample_items = [
        {"id": "add_panel_box_a", "addType": "shape", "shapeType": "rect", "x": 20, "y": 20, "w": 440, "h": 500, "isPanelContainer": True, "panelKey": "a", "fillHex": "#ffffff", "strokeHex": "#334155", "strokeWidth": 0.8},
        {"id": "add_node_1", "addType": "shape", "shapeType": "roundrect", "x": 60, "y": 100, "w": 150, "h": 64, "fillHex": "#f5f7fa", "strokeHex": "#1d4e89", "strokeWidth": 0.8},
        {"id": "add_text_1", "addType": "text", "x": 68, "y": 118, "w": 134, "h": 28, "text": "Signal Encoder", "fontFamily": "Arial", "fontSize": 12, "colorHex": "#111827"},
        {"id": "add_conn_1", "addType": "connector", "x": 210, "y": 132, "w": 80, "h": 2, "strokeHex": "#157a6e", "strokeWidth": 1.2},
    ]
    sc_nonempty = {"addedItems": sample_items, "blocks": {}, "meta": {"lastRender": {"overlapCount": 0, "oobCount": 0}}}
    sc_blank = {"addedItems": [], "blocks": {}, "meta": {}}
    memories = {
        "projectRules": [{"summary": "保持纯白底与炭墨标注"}],
        "userPreferences": [{"summary": "中文字体优先常规细体"}],
    }
    tools_py = APP_DIR / "studio_tools.py"

    branches = [
        ("plan", "plan", False, "", False, [], sc_nonempty, "请规划多面板科研机理图"),
        ("retrieve", "retrieve", False, "", False, [], sc_nonempty, "检索显微与矢量图标素材"),
        ("draw", "draw", False, "", False, [], sc_nonempty, "绘制定量曲线与流程图"),
        ("review", "review", False, "", False, [], sc_nonempty, "执行出版级独立审稿检查"),
        ("auto:blind", "auto", True, "", False, [], sc_blank, "从零绘制一张双面板物理机理与定量图"),
        ("auto:repro", "auto", False, "drafts/ref_sample.png", False, [], sc_nonempty, "高保真复现目标参考图"),
        ("auto:local_refine", "auto", False, "", False, ["add_node_1", "add_text_1"], sc_nonempty, "微调选中节点对齐与字号"),
        ("auto:followup", "auto", False, "", True, [], sc_nonempty, "把图例移到右上角并微调间距"),
        ("auto:default_edit", "auto", False, "", False, [], sc_nonempty, "优化模块排布并检查文字清晰度"),
    ]

    branch_max: Dict[str, Dict[str, int]] = {}
    isolation_ok = True
    passed_cases = 0
    total_cases = 0

    for bname, stg, blind, ref, fol, sel, sc_use, instr in branches:
        bstat = {"maxMainChars": 0, "maxProfChars": 0, "maxSystemChars": 0, "maxTotalChars": 0, "maxTokens": 0}
        for pid in profiles:
            total_cases += 1
            res = build_canvas_ai_prompt(
                sample_fig, sc_use, instr, sel, "http://127.0.0.1:8788", tools_py, memories,
                ref_image_path=ref, is_followup=fol, style_profile=pid, blind_create=blind,
                stage=stg, limits_override=limits_override,
            )
            pf = res.get("preflight") or {}
            bstat["maxMainChars"] = max(bstat["maxMainChars"], int(pf.get("mainRulesChars") or 0))
            bstat["maxProfChars"] = max(bstat["maxProfChars"], int(pf.get("styleProfileChars") or 0))
            bstat["maxSystemChars"] = max(bstat["maxSystemChars"], int(pf.get("systemChars") or 0))
            bstat["maxTotalChars"] = max(bstat["maxTotalChars"], int(pf.get("totalChars") or 0))
            bstat["maxTokens"] = max(bstat["maxTokens"], int(pf.get("estTokens") or 0))

            case_ok = True
            if not pf.get("ok"):
                case_ok = False
                vmsgs = "; ".join(v.get("message", v.get("rule", "")) for v in (pf.get("violations") or []))
                failures.append(f"[{bname}|{pid}] preflight blocked: {vmsgs}")
            inj = [p for p in (res.get("injectedProfiles") or []) if p and p != "auto"]
            if len(set(inj)) != 1 or res.get("styleProfileInjected") != pid:
                case_ok = False
                isolation_ok = False
                failures.append(f"[{bname}|{pid}] single-profile isolation violated: injected={inj}")
            prompt_txt = str(res.get("prompt") or "")
            for other_pid, other_lbl in profile_labels.items():
                if other_pid != pid and (f"场景风格包：{other_lbl}" in prompt_txt or f"风格包摘要：{other_lbl}" in prompt_txt):
                    case_ok = False
                    isolation_ok = False
                    failures.append(f"[{bname}|{pid}] leaked foreign style profile header: {other_pid}")
            if case_ok:
                passed_cases += 1
        branch_max[bname] = bstat

    return {
        "ok": len(failures) == 0,
        "promptVersion": PROMPT_VERSION,
        "limitsVersion": str(cfg.get("version") or "5.5"),
        "branchCount": len(branches),
        "profileCount": len(profiles),
        "totalCases": total_cases,
        "passedCases": passed_cases,
        "failedCases": total_cases - passed_cases,
        "profileJsonSizes": profile_json_sizes,
        "profileJsonMaxChars": prof_json_max,
        "singleProfileIsolationOk": isolation_ok,
        "branchMaxSummary": branch_max,
        "failures": failures,
    }
