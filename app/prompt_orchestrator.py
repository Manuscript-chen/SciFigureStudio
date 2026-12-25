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
    "enforce": True,
    "mainRulesMaxChars": 8000,
    "styleProfileMaxChars": 3000,
    "totalPromptMaxChars": 16000,
    "totalPromptMaxTokens": 9000,
    "prototypesTopKMax": 3,
    "stageLimits": {
        "plan": {"maxChars": 5000, "maxTokens": 3200},
        "retrieve": {"maxChars": 4500, "maxTokens": 2800},
        "draw": {"maxChars": 12000, "maxTokens": 7000},
        "review": {"maxChars": 5500, "maxTokens": 3500},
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
    main_max = int(cfg.get("mainRulesMaxChars", 8000))
    prof_max = int(cfg.get("styleProfileMaxChars", 3000))
    st_lim = (cfg.get("stageLimits") or {}).get(stage) if stage != "auto" else None
    total_max_chars = int((st_lim or {}).get("maxChars") or cfg.get("totalPromptMaxChars", 16000))
    total_max_tokens = int((st_lim or {}).get("maxTokens") or cfg.get("totalPromptMaxTokens", 9000))

    sec_stats: List[Dict[str, Any]] = []
    main_chars = 0
    prof_chars = 0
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

    full_text = "\n".join(full_chunks)
    tot = count_chars_and_tokens(full_text)
    violations: List[Dict[str, Any]] = []
    offending: List[Dict[str, Any]] = []

    if main_chars > main_max:
        main_secs = sorted([s for s in sec_stats if s["category"] == "main_rules"], key=lambda x: x["chars"], reverse=True)
        violations.append({
            "rule": "mainRulesMaxChars",
            "actual": main_chars,
            "limit": main_max,
            "message": f"主分支规则合计 {main_chars} 字符超过上限 {main_max} 字符",
        })
        offending.extend(main_secs)

    if prof_chars > prof_max:
        prof_secs = sorted([s for s in sec_stats if s["category"] == "style_profile"], key=lambda x: x["chars"], reverse=True)
        violations.append({
            "rule": "styleProfileMaxChars",
            "actual": prof_chars,
            "limit": prof_max,
            "message": f"单风格包 {prof_chars} 字符超过上限 {prof_max} 字符",
        })
        offending.extend(prof_secs)

    if tot["chars"] > total_max_chars:
        violations.append({
            "rule": "totalPromptMaxChars",
            "actual": tot["chars"],
            "limit": total_max_chars,
            "message": f"提示词总长 {tot['chars']} 字符超过上限 {total_max_chars} 字符",
        })
        top_heavy = sorted(sec_stats, key=lambda x: x["chars"], reverse=True)[:3]
        for s in top_heavy:
            if s not in offending:
                offending.append(s)

    if tot["estTokens"] > total_max_tokens:
        violations.append({
            "rule": "totalPromptMaxTokens",
            "actual": tot["estTokens"],
            "limit": total_max_tokens,
            "message": f"估算 Token {tot['estTokens']} 超过上限 {total_max_tokens}",
        })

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
        "cjkChars": tot["cjkChars"],
        "otherChars": tot["otherChars"],
        "estTokens": tot["estTokens"],
        "mainRulesChars": main_chars,
        "styleProfileChars": prof_chars,
        "limits": {
            "mainRulesMaxChars": main_max,
            "styleProfileMaxChars": prof_max,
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
