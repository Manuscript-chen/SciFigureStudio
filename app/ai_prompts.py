"""Versioned, domain-agnostic built-in AI prompt registry for SciFigureStudio (v5.7).

Built on four transferable first principles across all scientific disciplines:
1. Achromatic ink-first canvas (pure white + charcoal ink; bare perimeter labels; neutral #FFFFFF/#F5F7FA
   blocks only when needed; zero pastel web-UI cards or checkmark buttons).
2. Color earns its keep (>=80% monochrome/white; 2-3 high-contrast semantic inks only on data/flows).
3. Hero visual object & word-diet (translate abstract CS/system prose into tangible spatial/matrix/signal
   geometry instead of 1px text spiderwebs; bold a/b/c only, Regular body).
4. Source-first for humans/photos/anatomy (search real photos/specimen libs directly — never hand-code
   cartoon faces/hands in raw SVG) + human-eye & domain-logic verification before mechanical checks.
"""
from __future__ import annotations

import pathlib
import re
import sys
from typing import Any, Dict, List, Optional

from prompt_orchestrator import (
    VALID_STAGES,
    build_staged_prompt_sections,
    extract_figure_style_decisions,
    format_style_decisions_block,
    format_style_profile_short_summary,
    preflight_check_prompt,
)
from style_profile_loader import format_style_profile_block, resolve_style_profile

PROMPT_VERSION = "v5.7"

_POSITIVE_GRAMMAR_CORE = """【正向视觉设计文法（v5.7 消色差墨线、实体主角与“直接找、不硬画”底座）】
1. 消色差墨线默认（远离网页粉彩卡片味）：
   ① 默认白底炭墨：画布纯白（≥ 55%），线条与文字用纯炭墨 `#111827` / `#334155`；说明标注**裸排于图形外围白底**，靠对齐、组距、`0.5–0.75 pt` 细引导线或分隔线分组；
   ② 中性结构块与三档线宽：实体计算块用纯白或极淡中性灰 `#F5F7FA` 配 `0.75 px` 炭灰线（封闭容器 `≤ 1` 层，不铺粉蓝/薄荷/淡杏底色与打勾按钮）；拉开主数据流（`1.6–1.8 px`）、关键闸门（`1.2–1.4 px`）与辅助细线（`0.6 px`）对比；
   ③ 轻盈字重：**全图仅面板标 `a/b/c` 加粗**，其余标题、标注与刻度一律用 Regular 常规细体；锁 `≤ 3` 档字号（正文 ≥ 6 pt、刻度 ≥ 5 pt）与规范数学上下标。
2. 颜色仅做高语义编码（Color Earns Its Keep）：
   全图 ≥ 80% 保持黑白灰与纯白留白；只选 `2–3` 支沉静高对比油墨色（深钴蓝/松青/砖朱/赭金），仅涂在数据曲线、不同流向箭头、状态跃迁或真实科学实体上。
3. 实体主角优先 + 文字减负（根治抽象系统图“细线挂汉字提纲”）：
   ① 先查同域真刊骨架并立 1 个有体量感的**核心视觉主体**，避免左/中方法区退化成满屏 1px 细线挂几百字、反而被右侧图表抢戏；抽象 CS/系统题主动用轻量 2.5D 分层平面、时空切片、真实双极性示波轨、热图/掩码/压缩阵列等图形本体讲机理，大幅砍减冗余解释文字并退居外围；
   ② **人像、手部、生物解剖与实物照片一律“直接找、不硬画”**：优先调 `search --mode asset --kind photo|sci_vector` 或 `list-specimens` 直取高质量真实摄影（按需 `tone:"grayscale"` 统一色调）或专业单家族素材；3D 分子/工程件用 `render-pdb`/`render-3d`，定制洁净物景用 `matting`/`generate-part`；无真源时仅用极简无五官单色剪影，避免手敲僵硬五官、香肠手指或廉价卡通人。
4. 人眼美学 + 学科守恒核验先于机械绿灯：
   出图后先 25% 远观 + 250% 放大对照真刊原图，先用人眼逐条排查：① AI 卡片味/文字过碎/丑卡通人像；② 每根箭头走向、物理流路守恒、矩阵/映射索引与编号口径是否自洽无穿墙错行；③ 错别字、贴边与数学上下标，再验 `overlap=0` 并定向 `--ids` 精修。"""

_COMPACT_GRAMMAR_REMINDER = (
    "【v5.7 核心】① 白底炭墨，标注退居外围裸排（不铺粉彩卡片与打勾按钮），封闭层 ≤ 1；② 仅 `a/b/c` 加粗，其余 Regular 细体；"
    "③ 抽象系统用空间/矩阵/波形等有体量图形本体替代满屏细线汉字；④ 人像/手部/实拍直接搜真图或用无五官剪影（不手敲卡通人）；⑤ 先人眼查箭头逻辑守恒与美感，再验零碰撞。"
)

_CANVAS_OPS_CHEATSHEET = """【原生画布与微尺度工具（经 studio_tools.py 执行，100% 可拆改）】
1. 画布：`{"op":"set_canvas","width":W,"height":H,"clear_added":true,"hide_orig_blocks":true,"bg_hex":"#ffffff"}`（常规宽 860~1060 px，复杂宽图 ≤ 1140 px）。
2. 形状/中性块：`{"op":"add_shape","shape":"roundrect|rect|dashed_frame|circle|ellipse|diamond|hexagon|slab25d|brace_left|brace_right|chevron","x":...,"y":...,"w":...,"h":...,"fill":"#ffffff","fill_opacity":1,"stroke":"#334155","stroke_mode":"solid|none","stroke_width":0.8,"dash":"none|5,3","rx":4,"z_offset":0}`。
3. 文本/公式：`add_text`（`text,x,y,w,h,font_family,font_size,bold,font_weight,italic,align,color,white_halo,rotate,line_height,z_offset:32`）；`add_formula`（`latex,x,y,color,font_size,white_bg,z_offset:34`）。
4. 连线/引导线：`{"op":"add_connector","x1":...,"y1":...,"x2":...,"y2":...,"from_id":"","from_port":"top|bottom|left|right","to_id":"","to_port":"...","style":"straight|elbow|curved|spline","waypoints":[[x,y],...],"color":"#1e293b","width":1.0,"dash":"none|5,3","end_marker":"arrow|stealth|open_arrow|dot|none","z_offset":20}`。
5. 光学/几何/路径：`add_optics|add_geometry|add_editable_path`（`opt_reflection|opt_lens|opt_ray_beam|geo_angle_arc|geo_dimension|geo_editable_path`，`points,smooth`）。
6. 科研图表：`{"op":"add_chart","chart_type":"...","x":...,"y":...,"w":...,"h":...,"title":"","xlabel":"","ylabel":"","palette":"npg|ieee|science|okabe_ito|viridis","custom_colors":[],"csv_data":"","borderless":false,"card_border":false,"transparent":false,"font_family":"Arial","font_size":11,"style_spec":{},"z_offset":12}`（支持 `line_band|multi_series_custom|bar_err|bar_split|scatter_field_2d|heatmap|contour_annotated|surface3d_custom|box_jitter|violin|roc|hist_kde|step_timeseries|dual_axis_line|sankey_flow` 等）。
7. 真源素材与微尺度子命令：`crop-ref`（3× 拆原图微区）、`render-pdb` / `render-3d`（离线真 3D 分子/工程件）、`matting` / `generate-part`（白底物理抠底/单件洁净实景）、`list-specimens` + `add_specimen`、`search --mode paper|asset|map_tile`，置入用 `add_image`（`path,clip_shape,fit,key_white,tone,z_offset:10`）或纯几何无 `<text>` 的 `add_raw_svg`（`svg_file`）。
8. 增量编辑：`update_item|move|resize|edit_text|restyle|align_distribute|z_order|delete`，批量写入 `drafts/tmp_ops_<fig>.json` 后调 `apply --ops-file`。"""

_COMPACT_OPS_GUIDE = (
    "【原语】add_shape/add_text/add_formula/add_connector/add_optics/add_chart/add_specimen/add_image/add_raw_svg/"
    "update_item/move/resize/edit_text/restyle/align_distribute/z_order/delete/set_canvas。"
)

_STAGE_PLAN_EXTRA = (
    "【第一步：拓扑匹配真刊与消色差框架先行（Framework First）】\n"
    "先 `search --mode paper` 查 2~3 张同域同拓扑真刊原图并目视拆解，输出 1~3 套候选骨架（≤ 1,500 字）："
    "① 主视觉锚点与真刊借鉴拓扑（纯白 ≥ 55%，解释文字裸排白底，拒绝粉彩圆角卡片墙）；"
    "② 画布宽与 3 档字号（仅 `a/b/c` 加粗，其余 Regular）；③ 2–3 支高对比油墨色的唯一语义分工；④ 核心实体真源路径（PDB/3D/实拍/矢量/高密图表）。\n"
)

_STAGE_RETRIEVE_EXTRA = (
    "【第二步与第三步：直接找真源（人像/手部/实拍/标本不手画）与导入协议】\n"
    "对人像、手部、实物照片、器官与生物标本，优先 `search --mode asset --kind photo|sci_vector` 与 `list-specimens` 直取高质量真图（无真源时用无五官极简剪影，不手敲卡通人），目视核真值后输出清单（≤ 1,500 字）：\n"
    '[{"asset_id":"id","source_lib":"bioicons|specimen|photo|map_tile","target_panel":"a","recommended_size":[w,h],'
    '"color_semantic":"primary|secondary|neutral","local_path":"<路径或ID>","style_consistency":"...","reason":"..."}]\n'
)

_STAGE_REVIEW_EXTRA = (
    "【独立人眼美学与逻辑守恒审稿清单（先人眼后机械）】\n"
    "1. 去 AI 味与主角体量（首要）：有无粉彩卡片墙、打勾按钮、满屏 1px 细线挂数百汉字、或手敲僵硬五官/香肠手指卡通人像？方法区是否有清晰体量感（不被右侧图表抢戏）？\n"
    "2. 250% 逻辑守恒与微尺度核查：逐条追踪箭头（零穿墙/错行/悬空/反向）、核对物理质量守恒与矩阵/页表索引、排查错别字/贴边/原始下划线与非真上下标。\n"
    "3. 机械兜底：6 项机械碰撞清零、印幅最小字号 ≥ 5 pt、封闭容器 ≤ 1 层、structuralAudit 零告警。\n"
)


def _build_compact_canvas_snapshot(
    fig_meta: Dict[str, Any], sc: Dict[str, Any], selected_ids: List[str], max_rows: int = 22
) -> str:
    """Build a compact inline canvas summary so AI skips slow inspect roundtrips on routine edits."""
    vw = int(fig_meta.get("width") or 900)
    vh = int(fig_meta.get("height") or 540)
    sel_set = set(selected_ids or [])
    rows: List[str] = []
    sel_rows: List[str] = []
    for blk in (fig_meta.get("blocks") or []):
        bid = str(blk.get("id") or "")
        bc = (sc.get("blocks") or {}).get(bid) or {}
        if bc.get("hidden"):
            continue
        txt = str(bc.get("textEdit") if bc.get("textEdit") is not None else (blk.get("origText") or blk.get("label") or ""))[:18]
        line = f"{bid}|orig:{blk.get('kind','')}|{'L' if bc.get('locked') else ''}|{txt}"
        if bid in sel_set:
            sel_rows.append(line)
        elif len(rows) < max_rows:
            rows.append(line)
    for it in (sc.get("addedItems") or []):
        if it.get("hidden"):
            continue
        iid = str(it.get("id") or "")
        x, y = int(it.get("x") or 0), int(it.get("y") or 0)
        w, h = int(it.get("w") or it.get("width") or 0), int(it.get("h") or it.get("height") or 0)
        txt = str(it.get("text") or it.get("innerText") or it.get("label") or "")[:18]
        col = str(it.get("fillHex") or it.get("colorHex") or "")
        line = f"{iid}|{it.get('addType','')}:{it.get('shapeType') or it.get('kind','')}|{x},{y},{w}x{h}|{col}|{txt}"
        if iid in sel_set:
            sel_rows.append(line)
        elif len(rows) < max_rows:
            rows.append(line)
    regs = [f"{r.get('id')}:{r.get('rect')}" for r in (sc.get("aiRegions") or [])[:4]]
    total = len(fig_meta.get("blocks") or []) + len(sc.get("addedItems") or [])
    parts = [f"画布 {vw}x{vh}（共 {total} 项）"]
    if sel_rows:
        parts.append("选中:\n" + "\n".join(sel_rows[:8]))
    if regs:
        parts.append("圈选: " + "; ".join(regs))
    if rows and not sel_rows:
        parts.append("摘要(id|类型|xywh|色|字):\n" + "\n".join(rows[:max_rows]))
    elif rows:
        parts.append("邻近参考:\n" + "\n".join(rows[:6]))
    return "\n".join(parts)


def build_canvas_ai_prompt(
    fig_meta: Dict[str, Any],
    sc: Dict[str, Any],
    instruction: str,
    selected_ids: List[str],
    server_url: str,
    tools_py: pathlib.Path,
    memories: Dict[str, Any],
    ref_image_path: str = "",
    is_followup: bool = False,
    style_profile: str = "auto",
    blind_create: bool = False,
    stage: str = "auto",
    limits_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build lean, positive-grammar, preflight-verified prompt for SciFigureStudio built-in AI."""
    fig_id = fig_meta.get("id", "fig_1")
    py_exe = sys.executable or "python"
    proj_rules = [r.get("summary", "") for r in memories.get("projectRules", [])[-3:] if r.get("summary")]
    user_prefs = [p.get("summary", "") for p in memories.get("userPreferences", [])[-3:] if p.get("summary")]
    resolved_prof = resolve_style_profile(style_profile, instruction)
    prof_id = resolved_prof["id"] if resolved_prof else "auto"
    prof_block = format_style_profile_block(resolved_prof)
    prof_short = format_style_profile_short_summary(resolved_prof)
    injected_profiles = [prof_id] if prof_id != "auto" else []
    eff_stage = str(stage or "auto").strip().lower()
    if eff_stage not in VALID_STAGES:
        eff_stage = "auto"
    style_decisions = extract_figure_style_decisions(fig_meta, sc)
    cur_elem_count = len(fig_meta.get("blocks") or []) + len(sc.get("addedItems") or [])
    wants_new_fig = bool(blind_create) or (
        not ref_image_path and not is_followup and (
            cur_elem_count <= 2 or bool(re.search(r"从零|原创|无原图|新建|绘制一张|画一张|生成一张|设计一张|create a|draw a|design a|generate a", str(instruction or ""), re.I))
        )
    )

    sel_note = f"选中 ID：{selected_ids}" if selected_ids else "针对整图或已圈选区域。"
    mem_lines: List[str] = []
    if proj_rules:
        mem_lines.append("项目规则：" + "；".join(proj_rules))
    if user_prefs:
        mem_lines.append("用户偏好：" + "；".join(user_prefs))
    mem_block = ("\n" + "\n".join(mem_lines) + "\n") if mem_lines else ""

    independent_ctx = False
    matched_protos: List[Dict[str, Any]] = []
    sections: List[Dict[str, Any]] = []
    local_refine = bool(selected_ids) and not bool(blind_create)

    if eff_stage != "auto":
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids, max_rows=18)
        sc_meta_orig = sc.get("meta") if isinstance(sc.get("meta"), dict) else {}
        sc_safe = {**sc, "meta": {**sc_meta_orig, "lastRender": sc_meta_orig.get("lastRender") or {}}}
        sections, independent_ctx, matched_protos = build_staged_prompt_sections(
            stage=eff_stage, fig_meta=fig_meta, sc=sc_safe, instruction=instruction,
            selected_ids=selected_ids, server_url=server_url, tools_py=tools_py,
            py_exe=py_exe, resolved_prof=resolved_prof, mem_block=mem_block,
            snap=snap, ops_cheatsheet=_CANVAS_OPS_CHEATSHEET, prompt_version=PROMPT_VERSION,
        )
        if eff_stage == "plan":
            sections.insert(1, {"id": "framework_first_protocol", "label": "框架先行协议", "category": "main_rules", "text": _STAGE_PLAN_EXTRA + _POSITIVE_GRAMMAR_CORE + "\n"})
        elif eff_stage == "retrieve":
            sections.insert(1, {"id": "asset_shortlist_protocol", "label": "候选素材与导入契约", "category": "main_rules", "text": _STAGE_RETRIEVE_EXTRA})
        elif eff_stage == "draw":
            sections.insert(1, {"id": "positive_grammar", "label": "正向视觉设计文法", "category": "main_rules", "text": _POSITIVE_GRAMMAR_CORE + "\n"})
        elif eff_stage == "review":
            sections.insert(1, {"id": "independent_review_checklist", "label": "独立审稿清单", "category": "main_rules", "text": _STAGE_REVIEW_EXTRA})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    elif local_refine:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids, max_rows=8)
        step1 = f"1. 对照参考图 `{ref_image_path}` 核对选中项微尺度细节；\n" if ref_image_path else "1. 按快照与需求精修选中项，保持未选中项不变；\n"
        main_txt = (
            f"你是 SciFigureStudio（{PROMPT_VERSION}）局部精修助手，仅针对 `selected_ids={selected_ids}` 做外科增量微调。\n"
            f"{step1}"
            f"2. 如需细属性，调 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} inspect --fig {fig_id} --ids {','.join(selected_ids[:10])}`；\n"
            f"3. 修改写入 `drafts/tmp_ops_{fig_id}.json` 调 1 次 `apply --ops-file`，必要时 `zoom --region` 250% 复核后 2 句中文汇报。\n"
            f"{_COMPACT_GRAMMAR_REMINDER}\n"
            f"【选区快照】\n{snap}"
        )
        sections = [{"id": "local_refine_main", "label": "局部精修指令", "category": "main_rules", "text": main_txt}]
        if prof_short:
            sections.append({"id": "style_profile", "label": f"风格摘要({prof_id})", "category": "style_profile", "text": prof_short})
        if mem_block:
            sections.append({"id": "memories", "label": "记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "用户要求", "category": "user_input", "text": f"要求：{instruction or '精修选中元素。'}"})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    elif ref_image_path:
        main_txt = (
            f"你是 SciFigureStudio（{PROMPT_VERSION}）科研配图高保真复现专家，请在原生分层画布内完成 1:1 可拆改复现（不贴原图、不走外部脚本、不用巨型单 `add_raw_svg` 包整图；仅画图件本体，保留固定裁切口径）。\n\n"
            "【四步微尺度复现闭环】\n"
            f"1. 读图与 3× 拆微区：查看参考图 `{ref_image_path}` 量化宽高比、骨架、精确 RGB 色板与字号，并对复杂微尺度区域调 `crop-ref` 做 3× 放大读清真实几何、朝向与数据密度。\n"
            f"2. 真源分层构建：调 1 次 `inspect`，按 Z 序（底面 `1~8` → 图表/实景 `10~15` → 中性模块 `16~19` → 连线 `20~24` → 精细零件 `25~30` → 文本/公式 `32~40`）将完整 ops 写入 `drafts/tmp_ops_{fig_id}.json` 并 `apply --ops-file`（3D 分子/工程用 `render-pdb`/`render-3d`，定量用 `add_chart`，精细矢量保持 `add_raw_svg` 零 `<text>`）。\n"
            f"3. 渲染与 3× 偏差对照：调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id} --compare \"{ref_image_path}\"` 并对高残差微区调 `zoom --region x,y,w,h`，逐处记录与原图的微尺度几何/材质/密度偏差。\n"
            "4. 外科精修：按 ID 分批修平真实视觉偏差与机械指标，直至人眼对照原图经得起推敲且门禁全绿，3~5 句中文汇报。\n\n"
            f"{_POSITIVE_GRAMMAR_CORE}"
        )
        sections = [
            {"id": "repro_main_rules", "label": "复现主分支规则", "category": "main_rules", "text": main_txt},
            {"id": "canvas_ops_cheatsheet", "label": "画布原语速查表", "category": "main_rules", "text": _CANVAS_OPS_CHEATSHEET},
        ]
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
        if mem_block:
            sections.append({"id": "memories", "label": "记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "参考与需求", "category": "user_input", "text": f"参考图：{ref_image_path}\n{sel_note}\n用户要求：{instruction or '1:1 高保真原生复现参考图。'}"})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    elif wants_new_fig:
        main_txt = (
            f"你是 SciFigureStudio（{PROMPT_VERSION}）出版级科研配图设计师。当前无参考原图，请基于论文语境与消色差正向设计文法，通过原生画布独立完成顶刊级原创可编辑科研图（不走软件外脚本代画）。\n\n"
            f"{_POSITIVE_GRAMMAR_CORE}\n\n"
            "【无原图四步原创闭环】\n"
            f"1. 拓扑寻锚与标尺：先 `search --mode paper` 查 2~3 张同域同拓扑真实顶刊原图（辅以 `match-prototypes --intent \"<10~20字>\" --profile {prof_id}`），锁定 1 个主视觉锚点、纯白高留白骨架（解释文字裸排白底、仅 `a/b/c` 加粗）与 `2–3` 支高对比语义油墨色。\n"
            "2. 真源筹备：按题材选用真实 3D (`render-pdb`/`render-3d`)、洁净实拍/`matting`、单家族矢量或高密真实 `add_chart`，所有机制区放具体微实例或真实解剖层，避免空洞 `===` 线框与粉彩卡片墙。\n"
            f"3. 分层落盘：完整 ops 写入 `drafts/tmp_ops_{fig_id}.json` 并调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"原创构图\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"`。\n"
            f"4. 人眼审美 + 250% 放大精修：调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id}` 与 `zoom --region`，先以人眼对照真刊原图揪出 AI 粉彩卡片味、弱对比、粗糙细节、错别字或贴边，做 1 轮聚焦 `--ids` 精修并简报自检结论。"
        )
        sections = [
            {"id": "blind_main_rules", "label": "盲画主分支规则", "category": "main_rules", "text": main_txt},
            {"id": "canvas_ops_cheatsheet", "label": "画布原语速查表", "category": "main_rules", "text": _CANVAS_OPS_CHEATSHEET},
        ]
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
        if mem_block:
            sections.append({"id": "memories", "label": "记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "原创配图需求", "category": "user_input", "text": f"当前画布：{fig_id}\n原创配图需求：{instruction}"})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    elif is_followup:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids, max_rows=14)
        dec_block = format_style_decisions_block(style_decisions)
        main_txt = (
            f"【画布快照 fig={fig_id}】\n{snap}\n"
            f"{dec_block}"
            f"{_COMPACT_GRAMMAR_REMINDER}\n"
            f"纯咨询直接中文答复；局部修改写 `drafts/tmp_ops_{fig_id}.json` 调 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"局部迭代\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"`，大改后再 `render` 复核。"
        )
        sections = [{"id": "followup_main", "label": "追问增量指令", "category": "main_rules", "text": main_txt}]
        if prof_short:
            sections.append({"id": "style_profile", "label": f"风格摘要({prof_id})", "category": "style_profile", "text": prof_short})
        if mem_block:
            sections.append({"id": "memories", "label": "记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "追问要求", "category": "user_input", "text": f"{sel_note}\n新要求：{instruction}"})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    else:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids, max_rows=16)
        main_txt = (
            f"你是 SciFigureStudio（{PROMPT_VERSION}）科研配图协同助手（保留 locked=true 对象）。\n"
            "纯问答直接回复；局部修改写 `drafts/tmp_ops_" + fig_id + ".json` 调 1 次 `apply --ops-file`；大重构后调 `render` 核验。\n"
            f"{_COMPACT_GRAMMAR_REMINDER}\n"
            f"命令：`\"{py_exe}\" \"{tools_py}\" --server {server_url} apply|inspect|render --fig {fig_id}`\n"
            f"{_COMPACT_OPS_GUIDE}\n"
            f"【快照】\n{snap}"
        )
        sections = [{"id": "default_edit_main", "label": "常规协同指令", "category": "main_rules", "text": main_txt}]
        if prof_short:
            sections.append({"id": "style_profile", "label": f"风格摘要({prof_id})", "category": "style_profile", "text": prof_short})
        if mem_block:
            sections.append({"id": "memories", "label": "记忆", "category": "memories", "text": mem_block})
        sections.append({"id": "user_input", "label": "用户要求", "category": "user_input", "text": f"{sel_note}\n用户要求：{instruction or '（未填写）'}"})
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))

    preflight = preflight_check_prompt(
        sections, stage=eff_stage, injected_profiles=injected_profiles, limits_override=limits_override,
    )

    return {
        "promptVersion": PROMPT_VERSION,
        "figId": fig_id,
        "figName": fig_meta.get("name", fig_id),
        "selectedIds": list(selected_ids),
        "refImagePath": ref_image_path,
        "stage": eff_stage,
        "independentContext": independent_ctx,
        "styleProfile": prof_id,
        "styleProfileInjected": prof_id,
        "injectedProfiles": injected_profiles,
        "styleDecisions": style_decisions,
        "matchedPrototypes": matched_protos,
        "preflight": preflight,
        "localRefineMode": local_refine,
        "blindCreate": wants_new_fig,
        "projectRulesCount": len(proj_rules),
        "userPreferencesCount": len(user_prefs),
        "summary": {
            "blockCount": cur_elem_count,
            "memoryCount": len(proj_rules) + len(user_prefs),
            "promptVersion": PROMPT_VERSION,
            "stage": eff_stage,
            "independentContext": independent_ctx,
            "hasRefImage": bool(ref_image_path),
            "styleProfile": prof_id,
            "styleProfileInjected": prof_id,
            "localRefineMode": local_refine,
            "blindCreate": wants_new_fig,
            "totalChars": preflight["totalChars"],
            "estTokens": preflight["estTokens"],
            "preflightOk": preflight["ok"],
        },
        "prompt": prompt,
    }


def build_search_expansion_prompt(topic: str, journal_hint: str = "", fig_type_hint: str = "") -> str:
    """Built-in generic prompt for expanding Chinese/English figure search intents into OA queries."""
    return (
        f"你是 SciFigureStudio（{PROMPT_VERSION}）科研原图检索专家，请将配图主题转化为精准的开放获取文献检索词（Europe PMC / OpenAlex / Wikimedia Commons）。\n"
        '仅输出单个 JSON 对象（无代码块与额外文字）：'
        '{"english_queries":["q1","q2","q3"],"journal_filters":["Journal 1"],"structural_keywords":["visual form 1"],"figure_keywords":["kw1","kw2"],"commons_queries":["wikimedia query"]}\n'
        "要求：`english_queries` 由精准到宽泛扣紧目标视觉形态；`journal_filters` 优先 OA 顶刊（Nature Communications/Science Advances/Nature Methods/Cell Reports/npj）；"
        "`structural_keywords` 填 3~6 个具象图型词（过滤泛词 model/analysis）；`figure_keywords` 填 4~6 个图注辅词；`commons_queries` 填 1~2 条开放图示词。\n"
        f"主题：{topic} | 期刊：{journal_hint or '自动'} | 图型：{fig_type_hint or '自动'}"
    )


def build_search_rerank_prompt(topic: str, fig_type_hint: str, candidates_json: str) -> str:
    """Built-in prompt to rerank downloaded figure candidates by true visual-structure relevance."""
    return (
        f"你是 SciFigureStudio（{PROMPT_VERSION}）科研图示结构相关性重排专家。\n"
        "按【视觉结构与版式形态】贴合度对候选图降序排序，将泛化跑题图排至末尾。\n"
        '仅输出单个 JSON 对象：{"ranked_indices":[idx1,idx2,...],"reason":"一句话说明首选项结构贴合理由"}\n'
        f"主题：{topic} | 目标形态：{fig_type_hint}\n候选：{candidates_json}"
    )


def build_web_search_fallback_prompt(topic: str, journal_hint: str = "", fig_type_hint: str = "") -> str:
    """Built-in Channel-2 fallback prompt invoking web search for non-OA / elusive figures."""
    return (
        f"你是 SciFigureStudio（{PROMPT_VERSION}）科研原图联网检索助手。主通道命中不足，请联网检索 2~4 篇真实公开发表的对应顶刊/基金参考论文及公开配图来源。\n"
        '仅输出单个 JSON 对象（无代码块与额外文字）：'
        '{"candidates":[{"title":"标题","journal":"期刊","year":"年份","doi":"10.xxxx/...","pmcid":"PMCxxxx或空","pageUrl":"URL","imageUrl":"图片URL或空","license":"CC-BY/OA","figureLabel":"Fig. 1","caption":"图注摘要"}]}\n'
        "要求：优先带 `pmcid` 或 Wikimedia/Nature Comm/Science Adv/npj/Cell Reports/PLOS/eLife 可直链原图的真实文献；全部字段须来自真实检索，匹配目标视觉结构。\n"
        f"主题：{topic} | 期刊：{journal_hint or '自动'} | 图型：{fig_type_hint or '自动'}"
    )
