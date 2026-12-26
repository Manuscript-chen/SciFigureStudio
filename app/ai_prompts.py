"""Versioned, domain-agnostic built-in AI prompt registry for SciFigureStudio (v5.5).

Built on topology-matched real-paper layout discovery (Nature/Science originals first -> adapt),
pure-2D editorial unity (zero glossy 3D plastic renders; 2D line-and-wash only for real scenes
with independent aesthetic integration; abstract mechanisms hand-crafted as crisp pure-2D vectors),
luminous palette (>=92% charcoal-black text), per-module 300% zoom craft, and 4-step co-creation.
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

PROMPT_VERSION = "v5.5"

_POSITIVE_GRAMMAR_CORE = """【正向视觉设计文法（v5.5 纯 2D 真刊审美与逐模块精抠底座）】
1. 真刊版式、明快色彩与纯 2D 媒介统一 5 原则：
   ① 拓扑匹配真刊骨架：先 `search --mode paper` 查 2~3 张同域且逻辑拓扑同构的真实 *Nature/Science/顶刊* 原图目视拆解，锁定 1 套优雅真刊骨架按课题因果改造，不按表面词硬套跨类模板；
   ② 纯白留白与视觉主导：纯白画布占比 ≥ 55%，**具象视觉几何占比 ≥ 65%**（洁净 2D 场景/精细纯 2D 机理矢量/高密真 `add_chart` 曲线与散点直接承载信息），文字仅作 2~6 字短标贴附图元，淘汰浅底色条 PPT 文本墙；
   ③ Nature 级清雅配色与纯黑字铁律：**≥ 92% 标题与正文用纯炭黑 `#1A202C`**；采用高明度清雅低饱和色（清澄天蓝/薄荷青绿/柔和珊瑚杏/淡薰衣草）配极浅平涂或轻柔微渐变与 `0.75–1.0 px` 同色细轮廓，远离暗沉泥浊棕绿与粗黑硬边；
   ④ 包含/层级 5 法：横/纵向分区、留白对齐无框分组、0.5–0.75 pt 浅灰细线、主副面板并列、外置放大；视觉封闭面 ≤ 1 层，浅底带仅用于极少数物理/规程泳道且内部零子卡；
   ⑤ 因果保真与纯 2D 顶刊统一：并行因子直连上下游；定量微图用 `add_chart` 真绘真实高密机理曲线；实景/人物可用明亮洁净实拍或纯 2D 线稿淡彩插画（并作自主审美修饰融入）；抽象系统/算法/硬件机理一律精绘纯 2D 科研矢量，彻底摒弃塑料反光 3D 渲染与廉价雕塑隐喻。
2. 微尺度逐模块精抠与四轨分流 4 法：
   ① 印幅与微标尺：`px=ceil(pt×W_canvas/W_print_pt)`（89/154/183 mm 对 252/437/519 pt），锁 ≤ 3 档现代无衬线字号（W=860–960 用 `17/13/11`，W≥1100 用 `20/15/13`，正文 ≥ 6 pt/刻度 ≥ 5 pt）及 3 档线宽（≥ 0.25 pt）；精细矢量用 `<path>`/`<polygon>` 避内部叠 `<rect>`；
   ② 实体四轨分流与纯 2D 精雕：轨 1 真实 3D 分子/空间坐标数据；轨 2 单家族素材或洁净 2D 线稿淡彩（仅限真实人物/物景，须核身份明度并自主修饰融入）；轨 3 抽象算法/系统/机理三层纯 2D 矢量解剖（外廓+内部状态/数据流+关键闸口，0.75–1.0 px 细线与微刻度，告别廉价 3D 玻璃块与火柴人）；轨 4 辅标简绘；
   ③ 先骨架后逐模块精抠：先落盘真刊骨架与高密真数据图，再按单模块 `--ids` 分配独立迭代逐一精雕小细节，避免一次潦草堆完；
   ④ 自主审美与 300% 抠细节闭环：先 25% 远观对标真实 *Nature/Science* 原图审色、留白与版式（暗沉、像 PPT 文本墙或现丑陋 3D 块即刻推翻），再对每个关键微区做 250%–350% 放大逐像素抠真值、线宽层次、对齐与净空，自主定向 `--ids` 精修。"""

_COMPACT_GRAMMAR_REMINDER = (
    "【纯2D真刊审美】① ≥92% 纯炭黑无衬线字 + Nature 高明度清雅平涂与 0.75–1.0 px 细轮廓，≥65% 具象几何 + ≥55% 纯白留白，封闭面 ≤ 1 层；"
    "② 锁 ≤ 3 档字号；③ 定量用 `add_chart` 高密真绘、真实人物/物景限洁净 2D 线稿淡彩、抽象机理逐模块精抠纯 2D 矢量（彻底弃用 3D 反光塑料图），先 25% 验版式再 300% 抠细节。"
)

_CANVAS_OPS_CHEATSHEET = """【原生画布工具（均经 studio_tools.py 执行，100% 可拆改）】
1. 画布：`{"op":"set_canvas","width":W,"height":H,"clear_added":true,"hide_orig_blocks":true,"bg_hex":"#ffffff"}`（优先逻辑宽 860~960 px，复杂宽图 ≤ 1140 px，匹配目标宽高比）。
2. 形状/底板：`{"op":"add_shape","shape":"roundrect|rect|dashed_frame|circle|ellipse|diamond|hexagon|slab25d|fade_slab_25d|brace_left|brace_right|chevron","x":...,"y":...,"w":...,"h":...,"fill":"#hex","fill_opacity":0.9,"fill_mode":"solid|gradient|none","fill_hex2":"#hex","stroke":"#hex","stroke_mode":"solid|none","stroke_width":1.2,"dash":"none|6,4","rx":6,"z_offset":0}`（柔底分区设 `stroke_mode:"none"`、`fill_opacity:0.12~0.24`）。
3. 文本/公式：`add_text`（`text,x,y,w,h,font_family,font_size,bold,font_weight,italic,align,color,white_halo,rotate,line_height,z_offset:32`）；`add_formula`（`latex,x,y,color,font_size,white_bg,z_offset:34`）。
4. 连线：`{"op":"add_connector","x1":...,"y1":...,"x2":...,"y2":...,"from_id":"","from_port":"top|bottom|left|right","to_id":"","to_port":"...","style":"straight|elbow|curved|spline|curved_block|solid_block_arrow","waypoints":[[x,y],...],"curve_arch":"up|down|left|right","ctrl_x":null,"ctrl_y":null,"color":"#334155","width":1.2,"dash":"none|5,3","end_marker":"arrow|stealth|open_arrow|dot|none","z_offset":20}`。
5. 参数化光学/几何：`{"op":"add_optics"|"add_geometry"|"add_editable_path","kind":"opt_reflection|opt_mirror|opt_optical_axis|opt_ray_beam|opt_lens|geo_angle_arc|geo_normal_line|geo_dimension|geo_constraint|geo_editable_path","x":...,"y":...,"w":...,"h":...,"tiltDeg":...,"incidentDeg":...,"points":[[x,y],...],"smooth":true,"z_offset":22}`。
6. 科研图表：`{"op":"add_chart","chart_type":"...","x":...,"y":...,"w":...,"h":...,"title":"","xlabel":"","ylabel":"","palette":"npg|ieee|science|okabe_ito|viridis","custom_colors":[],"csv_data":"","borderless":false,"card_border":false,"transparent":false,"font_family":"Arial","font_size":12,"style_spec":{},"z_offset":12}`。
   类型：`bar3d|area3d_stacked|surface3d_custom|contour_annotated|scatter_field_2d|dual_axis_line|line_gradient|bar_split|area_layered|grid_map|field_panel|step_timeseries|multi_series_custom|scatter|bar_err|line_band|box_jitter|violin|heatmap|radar|roc|hist_kde|sankey_flow|chord_ring`。紧凑微图设 `card_border:false`（缩略微图加 `borderless:true`、`style_spec.colorbar:false`）；MATLAB 场图用 `cmap:"parula"`。
7. 素材库：`list-specimens --query "<词>"` + `add_specimen`；`search --mode asset --kind sci_vector|photo --query "q1|q2" --max-results 2`（Bioicons 2829 / 公开实景）；`search --mode map_tile --bbox lon0,lat0,lon1,lat1 --style street_nolabels|ocean_bathymetry|satellite`。置入用 `add_image`（`path,clip_shape,fit,key_white,tone:"none|grayscale",soft_edge,opacity,z_offset:10`）或 `add_raw_svg`（`svg_file`）。
8. 增量编辑：`update_item`/`move`/`resize`/`edit_text`/`restyle`/`align_distribute`/`z_order`/`delete`。批量 ops 写入 `drafts/tmp_ops_<fig>.json` 再用 `apply --ops-file` 提交。"""

_COMPACT_OPS_GUIDE = (
    "【原语】add_shape/add_text/add_formula/add_connector/add_optics/add_chart/add_specimen/add_image/add_raw_svg/"
    "update_item/move/resize/edit_text/restyle/align_distribute/z_order/delete/set_canvas。"
)

_STAGE_PLAN_EXTRA = (
    "【第一步：拓扑匹配真刊与框架先行（Topology-First Layout）】\n"
    "先调 `search --mode paper` 查 2~3 张同域且逻辑拓扑同构的真实 *Nature/Science/顶刊* 原图目视拆解，输出 1~3 套候选架构（≤ 1,800 字），写明：① 借鉴的真刊拓扑（纯白 ≥ 55%、视觉几何 ≥ 65%，不套跨类模板与 PPT 文本墙）及改造点；"
    "② 画布宽（860~960 或 1080~1140 px）与 3 档字号/线宽标尺；③ 因果拓扑与封闭面 ≤ 1 层方案；"
    "④ 纯 2D 媒介分工（真实人物/物景限洁净 2D 线稿淡彩，抽象机理一律纯 2D 逐模块精绘，弃用 3D 反光塑料图）。\n"
)

_STAGE_RETRIEVE_EXTRA = (
    "【第二步与第三步：候选素材梳理与直接导入协议（Curated Asset Shortlist -> Direct Import）】\n"
    "按已定框架检索 Bioicons 2829、离线标本、CC0 实景或底图，锁单家族画风并目视核对实体真值与朝向（非仅凭文件名），输出精炼清单与 JSON（≤ 1,800 字）：\n"
    '[{"asset_id":"id","source_lib":"bioicons|specimen|photo|map_tile","target_panel":"a","recommended_size":[w,h],'
    '"color_semantic":"primary|secondary|neutral","local_path":"<缓存路径或ID>","style_consistency":"...","reason":"..."}]\n'
)

_STAGE_REVIEW_EXTRA = (
    "【独立审稿核验清单（纯 2D 审美 + 拓扑版式 + 300% 抠细节三门复核）】\n"
    "1. 纯 2D 顶刊统一与色彩门禁（首要）：① ≥92% 文字是否为纯炭黑无衬线体？色系是否高明度清雅（无暗沉泥浊与粗黑硬边）？② 25% 远观纯白留白 ≥55%、具象几何 ≥65%？若出现反光 3D 塑料/玻璃雕塑、PPT 文本墙、简笔火柴人或脏照片，直接判退重构！\n"
    "2. 250%–350% 局部放大逐模块抠细节（`overlap=0` 无法替代）：逐区审视核心微区——① 实体真值与结构语义清晰可读（非装饰摆设）；② 抽象机理区用纯 2D 细线/平涂/微刻度雕琢出三层深度；③ 定量图用 `add_chart` 高密真绘无伪造正弦/稀疏折线；④ 线宽对齐统一、矢量内零压线。\n"
    "3. 物理印幅与构图：正文 ≥ 6 pt、刻度 ≥ 5 pt、线宽 ≥ 0.25 pt、字号 ≤ 3 档、封闭面 ≤ 1 层、零孤岛拓扑全达标。\n"
    "4. 门禁：6 项机械指标清零、visualFidelityWarnings 与 structuralAudit 零告警。\n"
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
        step1 = f"1. 对照参考图 `{ref_image_path}` 核对选中项细节；\n" if ref_image_path else "1. 按下方快照与需求精修选中项，保持未选中项不变；\n"
        main_txt = (
            f"你是 SciFigureStudio（{PROMPT_VERSION}）局部精修助手，仅针对 `selected_ids={selected_ids}` 做外科增量微调（以结构/解剖/净空升级替代空壳加阴影润色）。\n"
            f"{step1}"
            f"2. 如需细属性，调 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} inspect --fig {fig_id} --ids {','.join(selected_ids[:10])}`（跳过读 `*_scene.json`）；\n"
            f"3. 修改写入 `drafts/tmp_ops_{fig_id}.json` 调 1 次 `apply --ops-file`，必要时 `zoom --region` 200% 复核后 2 句中文汇报。\n"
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
            f"你是 SciFigureStudio（{PROMPT_VERSION}）科研配图视觉复现专家，请在画布内完成 1:1 高保真、100% 原生可拆改复现。\n\n"
            "【底线与原则】\n"
            "- 全元素通过 `studio_tools.py` 写入原生分层画布；严禁贴参考原图、严禁软件外脚本代画，严禁用单个巨型 `add_raw_svg` 打包整图。\n"
            "- 仅复现图件本体（保留子图标号 a/b/c、图内标题与图例，忽略页底双栏长图注与水印）；对比裁切自动遵循固定口径配置。\n\n"
            "【四步复现闭环】\n"
            f"1. 读图测绘：高分辨率查看参考图 `{ref_image_path}`，量化宽高比、主/次/辅骨架、精确色板（含浅色分区底板 RGB）、字族字号、连线曲率与数据图类型。\n"
            f"2. 分层构建：先调 1 次 `inspect`（细查用 `inspect --ids`，严禁直读 `*_scene.json`），将完整 ops 写入 `drafts/tmp_ops_{fig_id}.json` 并用 `apply --ops-file` 提交。按 Z 序带构建：底板/实景 `z=1~8` → 图表/底图 `10~15` → 容器 `16~19` → 连线 `20~24` → 标本/图标/光学件 `25~30` → 文本/公式 `32~40`；替换旧层时同步 `delete`。\n"
            "   - 四轨取材：3D 分子/晶格取真实实验坐标与单坐标系渲染；实景/显微查 `photo`（灰度用 `tone:\"grayscale\"`）；生物/器官从单家族 `list-specimens`/`sci_vector` 取材并目视核真值；机理/无实拍仪器按三层解剖用 `<path>`/`<polygon>` 精绘；底图用 `map_tile`；定量用 `add_chart`；光学/几何用原生原语。\n"
            f"3. 渲染与 200%+ 放大诊断：调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id} --compare \"{ref_image_path}\"` 查热区与告警，对高残差或核心微区调 `zoom --region x,y,w,h` 做 200%+ 核验（真值/三层深度/微标尺/净空）。\n"
            "4. 分批外科精修：按 ID 用 `update_item/move/resize` 分批修真实结构病灶，直至 6 项机械指标、视觉保真与结构审计全绿且 200% 局部经得起推敲，用 3~5 句中文汇报。\n\n"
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
            f"你是 SciFigureStudio（{PROMPT_VERSION}）出版级原创科研配图设计师。当前无参考原图，请基于论文上下文与正向设计文法，通过原生画布完成高审美原创可编辑科研图（严禁软件外脚本代画与 AI 生图伪造实拍）。\n\n"
            f"{_POSITIVE_GRAMMAR_CORE}\n\n"
            "【无原图四步原创闭环】\n"
            f"1. 真刊版式寻锚与标尺：先调 `search --mode paper` 查 2~3 张同域真实发表的 *Nature/Science/顶刊* 原图并目视拆解（辅以 `match-prototypes --intent \"<10~20字>\" --profile {prof_id}`），锁定 1 套优雅真刊几何骨架（纯白 ≥ 55%、视觉几何 ≥ 65%，以图元+2~6 字短标替代浅底文字卡片墙），同步锁 3 档字号/线宽标尺与四轨实体分工。\n"
            "2. 四轨寻源与三层解剖：单家族检索 `list-specimens`/`sci_vector` 并目视核真值与朝向；3D 结构用真实坐标与单坐标系渲染；实景/底图用 `photo`/`map_tile`；机理/微界面/无实拍仪器按三层解剖以 `<path>`/`<polygon>` 精绘；定量用 `add_chart` 构造非理想机理纹理。\n"
            f"3. 按真刊骨架分层落盘：完整 ops 写入 `drafts/tmp_ops_{fig_id}.json` 调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"原创构图\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"`（Z 序：底板 `1~8` → 图表/底图 `10~15` → 连线 `16~20` → 标本/实景/光学件 `22~28` → 文字/公式 `32~40`）。\n"
            f"4. 25% 版式审美 + 200%+ 放大外科闭环：调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id}` 先 25% 远观自审是否像真刊原图（若退化成浅底色条文本墙即重做几何布局），再对 2~3 个核心微区调 `zoom --region x,y,w,h` 做 200%+ 放大审视，揪出空壳简笔、克隆贴纸、画风割裂、内部压线或回声标题，用 1 轮聚焦 `--ids` 增量 `apply` 修平并复验，简报所参考真刊版式与自检结论。"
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
            f"纯咨询直接中文答复；局部修改写 `drafts/tmp_ops_{fig_id}.json` 调 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"局部迭代\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"`（跳过读 `*_scene.json`），大改后再调 `render` 复核。"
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
            "纯问答直接回复；局部修改直接基于快照写 `drafts/tmp_ops_" + fig_id + ".json` 调 1 次 `apply --ops-file`（跳过直读 `*_scene.json`）；大重构后调 `render` 核验。\n"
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
