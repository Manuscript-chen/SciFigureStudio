"""Versioned, domain-agnostic built-in AI prompt registry for SciFigureStudio.

Every prompt is strictly generic and reusable across all scientific visualization genres
(math modeling frameworks & plots, multi-panel quantitative figures, layered engineering
and grant architectures, and Nature/Science multi-panel publication figures).
Single-figure hardcoding is strictly prohibited.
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

PROMPT_VERSION = "v4.0"

_CANVAS_OPS_CHEATSHEET = """【SciFigureStudio 可用画布工具原语（全部通过 studio_tools.py 执行，100% 可拆改）】
1. 画布尺寸与背景：`{"op":"set_canvas","width":W,"height":H,"clear_added":true,"hide_orig_blocks":true,"bg_hex":"#ffffff"}`
   - 保持逻辑宽度在 760~1200 px（宽高比严格等于目标参考图 w/h）。
2. 基础形状与区域框：`{"op":"add_shape","shape":"roundrect|rect|dashed_frame|pill|circle|ellipse|diamond|hexagon|cylinder|parallelogram|slab25d|gossamer_diamond|fade_slab_25d|airspace_strata|brace_left|brace_right|header_card|chevron|...","x":...,"y":...,"w":...,"h":...,"fill":"#hex","fill_opacity":0.9,"fill_mode":"solid|gradient|none","fill_hex2":"#hex","grad_angle":90,"stroke":"#hex","stroke_mode":"solid|none","stroke_width":1.4,"dash":"none|6,4","rx":6,"z_offset":0}`
3. 文本与标题：`{"op":"add_text","text":"单行或多行\\n文本","x":...,"y":...,"w":...,"h":...,"font_family":"Times New Roman|Arial|Georgia|Cooper Black|Arial Black|Impact|Segoe UI|Noto Sans SC|STSong|STZhongsong|Microsoft YaHei","font_size":13,"bold":false,"font_weight":700,"italic":false,"align":"middle|start|end","color":"#1e293b","white_halo":false,"box_fill":"","box_stroke":"","border_width":1.0,"border_dash":"none","rx":4,"rotate":0,"line_height":1.28,"z_offset":30}`
4. 原生矢量公式：`{"op":"add_formula","latex":"y = \\\\beta_0 + \\\\beta_1 x + \\\\varepsilon","x":...,"y":...,"color":"#111827","font_size":14,"white_bg":false,"z_offset":32}`
5. 连线与平滑曲线/精准端口衔接：`{"op":"add_connector","x1":...,"y1":...,"x2":...,"y2":...,"from_id":"<可选源节点ID>","from_port":"top|bottom|left|right|top_left|top_right|bottom_left|bottom_right","to_id":"<可选目标ID>","to_port":"top|bottom|left|right|...","style":"straight|elbow|curved|spline|curved_block|block_arrow|solid_block_arrow|double_chevron","waypoints":[[x0,y0],[x1,y1],...],"smooth":false,"corner_radius":6,"curve_offset":36,"curve_arch":"up|down|left|right","ctrl_x":null,"ctrl_y":null,"color":"#334155","width":1.3,"dash":"none|5,3","start_marker":"none|arrow|dot|open_arrow|stealth|diamond|tbar","end_marker":"arrow|stealth|open_arrow|dot|none","z_offset":18}`
   - **弧线曲率与衔接规范**：画对称放射/拱形弧线时**务必传 `style:"curved"` + `curve_arch:"up"|"down"`**（或 `ctrl_x/ctrl_y` 精确指定贝塞尔控制点）防止左右对称弧线反向弯曲；画多段有机平滑曲线/S型轨迹请用 **`style:"spline"` + 3~6 个 `waypoints`**（引擎自动渲染平滑 Catmull-Rom 三次贝塞尔曲线，绝不产生生硬折角）；优先用 `from_id`/`to_id` + `from_port`/`to_port`（或紧贴目标边界 2~3px 坐标）确保每条连线精准衔接，严禁线端悬空或错位穿字；细学术连线用 `width: 1.0~1.4`，宽带弧形箭用 `style:"curved_block"`，实心粗过渡箭用 `style:"solid_block_arrow"`。
6. 可编程声明式科研数据图（可双击编辑参数与 CSV）：`{"op":"add_chart","chart_type":"...","x":...,"y":...,"w":...,"h":...,"title":"...","xlabel":"...","ylabel":"...","palette":"npg|ieee|science|viridis|okabe_ito|...","custom_colors":["#hex1","#hex2"],"csv_data":"col1,col2\\n...","borderless":false,"card_border":false,"transparent":false,"font_family":"Times New Roman|Arial|Noto Sans SC","font_size":10,"style_spec":{...},"z_offset":12}`
   - 内置专业图表类型含：`bar3d`（三维分组柱图）、`area3d_stacked`（三维挤出堆叠面积）、`surface3d_custom`（三维连续曲面+色条+视角 `elev`/`azim`+`invertX`/`invertY`+`cmap:"parula"` 复原 MATLAB 经典蓝绿黄渐变+CSV网格或高斯/波浪基函数）、`contour_annotated`（二维等值线/填色等高线+`cmap:"parula"`+`highlightLevels`/`highlightColor`/`highlightWidth` 红色关键分界等值线+`clabelLevels`/`clabelFontSize` 防重叠标注+支持 `filled:false, levels:65, lineWidth:0.45, lineAlpha:0.7` 超密精细测线/等值线+色条+叠加折线/标记/框）、`scatter_field_2d`（高密彩色二维点阵场+`cmap:"parula"`+色条+CSV点或同心环/网格/簇点阵+圆/线叠加）、`dual_axis_line`（双 Y 轴多系列折线/阶梯图）、`line_gradient`（线性梯度填充折线+数值标签）、`bar_split`（阈值虚线分隔排名柱状图）、`area_layered`（前后叠层面积对比+标注箭头）、`grid_map`（空间/矩阵热力图+支持 `basemapBlend:"multiply"` 保留路网纹理同时维持深饱和冷暖色不发白+`cellNumbers` 密集矩阵配 `cellFontSize:2.8~3.2, cellAlpha:0.48` 柔和不杂碎+支持 `NaN` 留白与 `colorbar`+线路折线）、`field_panel`（地形/标量场 `dem` 支持 2D `csvData` 或 `features` 参数、`streamlines` 流线场、`wind_field` 风场、`wave_field` 波浪场+岸线+研究区框）、`step_timeseries`（高密脉冲/阶梯时序曲线）、`multi_series_custom`（通用组合线/散点/柱/阴影/参考线/标注），以及 `scatter|bar_err|line_band|box_jitter|violin|heatmap|radar|roc|hist_kde|waveform|pie|hbar|area|bubble|waterfall|funnel|sankey_flow|chord_ring` 等 130+ 种纯离线矢量图。
   - **MATLAB/数模色阶提示**：凡原图为典型 MATLAB 风格“深蓝→青绿→明黄”三维曲面、等高线或点阵场，色阶务必选 `cmap: "parula"`（正序高值亮黄低值深蓝；若原图高值深蓝低值亮黄则用 `"parula_r"`），切勿混用偏紫发暗的 `viridis`！
7. 内置矢量标本与图标（200+ 高精离线科研标本 + 40 Bioicons + 211 Lucide + 16 CC0实拍，优先直用免联网）：
   - 先可调用 `studio_tools.py list-specimens --query "<关键词>"` 浏览精准 ID，再用 `{"op":"add_specimen","query":"精准ID或中英文关键词","x":...,"y":...,"w":...,"h":...,"color":"","z_offset":25}` 一键置入（禁止自己手绘粗糙火柴人或简笔几何敷衍专业设备/拓扑/算法图标！）。
8. 软件内置专业科研素材/实景图/真实地理底图检索（必须通过 `studio_tools.py search` 获取，下载后自带许可与缓存路径）：
   - **Bioicons 2,829 枚开源科研 Illustrator 级矢量图（优先于普通网页小图标！）**：`python "<tools_py>" --server <url> search --mode asset --kind sci_vector --query "q1|q2|q3" --max-results 2`（自动直连 Bioicons 生物/医学/化学/仪器/分子/物理专业多色矢量 + Commons 科研 SVG；多主题用 `|` 合并成 1 条批量命令秒拉齐，配合 `add_raw_svg(svg_file=...)` 无缝导入且引擎自动隔离渐变 ID！）
   - **Wikipedia 专家精选实景/工程图 + Openverse 高清 CC/PD 实景**：`python "<tools_py>" --server <url> search --mode asset --kind photo --query "q1|q2|q3" --max-results 2`（优先命中维基百科词条专家精选的真实电站/工程剖面/湿地海堤/显微切片/人文场景实拍与图示，零摇滚乐队/杂图干扰！）
   - **轻量图标回退（仅用于纯辅助小徽标，严禁拿 16px 网页细线图标当科研主视觉）**：`--mode asset --kind icon`
   - 真实地理底图瓦片获取（全免 Key）：`python "<tools_py>" --server <url> search --mode map_tile --bbox lon0,lat0,lon1,lat1 --style street_nolabels|light_gray|dark_gray|ocean_bathymetry|world_physical|satellite|street_gray|osm`（城市路网热力图优先 `street_nolabels`；海岸/海洋/地形研究区用 `ocean_bathymetry`/`satellite`/`world_physical`，直接传入 `add_image` 或 `grid_map`/`field_panel` 的 `style_spec.basemapPath`！）
   - 公开素材合成入画布：`{"op":"add_image","path":"<search返回的ai_search_cache本地路径>","x":...,"y":...,"w":...,"h":...,"clip_shape":"none|circle|ellipse|roundrect","rx":8,"fit":"cover|contain","key_white":false,"tone":"none|grayscale","contrast":1.0,"soft_edge":false,"opacity":1.0,"frame_border":false,"z_offset":10}`（严禁传入参考原图路径，系统 SHA-256 + dHash 强制拦截；灰度组织显微图可用 `tone:"grayscale"`，白底分子/设备实拍可用 `key_white:true` 干净去底）
9. 自定义可编辑矢量微插画/导入开源图标 SVG：`{"op":"add_raw_svg","label":"名称","svg_file":"<可选：search返回的.svg路径>","raw_viewbox":"0 0 100 100","svg_markup":"<path .../>","color":"#hex","x":...,"y":...,"w":...,"h":...,"z_offset":20}`
   - 严禁在 `add_raw_svg` 内嵌 `<image>` 粘贴参考原图；当需要专业学科图标、精致地理轮廓或徽章时，优先用 `add_specimen` 或 `search --mode asset --kind icon|svg` + `svg_file` 导入精细开源矢量，严禁用粗糙简笔几何图形敷衍！
10. 局部微调：`update_item`（按 `id` 更新任意属性）、`move`、`resize`、`edit_text`、`restyle`、`align_distribute`、`z_order`、`delete`、`clear_added`。"""


_COMPACT_OPS_GUIDE = (
    "【快捷画布原语】add_shape / add_text / add_formula / add_connector / add_chart / add_specimen / add_raw_svg / "
    "update_item / move / resize / edit_text / restyle / align_distribute / z_order / delete / set_canvas。"
)


def _build_compact_canvas_snapshot(fig_meta: Dict[str, Any], sc: Dict[str, Any], selected_ids: List[str]) -> str:
    """Build a compact inline canvas summary (<1.1KB) so AI skips slow inspect roundtrips on routine edits."""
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
        txt = str(bc.get("textEdit") if bc.get("textEdit") is not None else (blk.get("origText") or blk.get("label") or ""))[:22]
        line = f"{bid}|orig:{blk.get('kind','')}|{'L' if bc.get('locked') else ''}|{txt}"
        if bid in sel_set:
            sel_rows.append(line)
        elif len(rows) < 24:
            rows.append(line)
    for it in (sc.get("addedItems") or []):
        if it.get("hidden"):
            continue
        iid = str(it.get("id") or "")
        x, y = int(it.get("x") or 0), int(it.get("y") or 0)
        w, h = int(it.get("w") or it.get("width") or 0), int(it.get("h") or it.get("height") or 0)
        txt = str(it.get("text") or it.get("innerText") or it.get("label") or "")[:22]
        col = str(it.get("fillHex") or it.get("colorHex") or "")
        line = f"{iid}|{it.get('addType','')}:{it.get('shapeType') or it.get('kind','')}|{x},{y},{w}x{h}|{col}|{txt}"
        if iid in sel_set:
            sel_rows.append(line)
        elif len(rows) < 32:
            rows.append(line)
    regs = [f"{r.get('id')}:{r.get('rect')}" for r in (sc.get("aiRegions") or [])[:4]]
    total = len(fig_meta.get("blocks") or []) + len(sc.get("addedItems") or [])
    parts = [f"画布 {vw}x{vh}（共 {total} 项）"]
    if sel_rows:
        parts.append("选中详情:\n" + "\n".join(sel_rows[:10]))
    if regs:
        parts.append("圈选区域: " + "; ".join(regs))
    if rows:
        parts.append("画布元素摘要(id|类型|位置|色|文本):\n" + "\n".join(rows[:26]))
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
    """Build transparent, versioned generic system prompt for in-app SciFigureStudio AI."""
    fig_id = fig_meta.get("id", "fig_1")
    py_exe = sys.executable or "python"
    proj_rules = [r.get("summary", "") for r in memories.get("projectRules", [])[-4:] if r.get("summary")]
    user_prefs = [p.get("summary", "") for p in memories.get("userPreferences", [])[-4:] if p.get("summary")]
    resolved_prof = resolve_style_profile(style_profile, instruction)
    prof_id = resolved_prof["id"] if resolved_prof else "auto"
    prof_block = format_style_profile_block(resolved_prof)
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

    sel_note = (
        f"当前用户选中的元素 ID：{selected_ids}"
        if selected_ids
        else "用户未单独锁定单个元素，针对整图或已圈选区域处理。"
    )
    mem_lines: List[str] = []
    if proj_rules:
        mem_lines.append("本项目已确认风格规则：\n" + "\n".join(f"- {s}" for s in proj_rules))
    if user_prefs:
        mem_lines.append("用户长期偏好：\n" + "\n".join(f"- {s}" for s in user_prefs))
    mem_block = ("\n\n" + "\n\n".join(mem_lines)) if mem_lines else ""

    independent_ctx = False
    matched_protos: List[Dict[str, Any]] = []
    sections: List[Dict[str, Any]] = []
    local_refine = bool(selected_ids) and not bool(blind_create)

    if eff_stage != "auto":
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids)
        sections, independent_ctx, matched_protos = build_staged_prompt_sections(
            stage=eff_stage, fig_meta=fig_meta, sc=sc, instruction=instruction,
            selected_ids=selected_ids, server_url=server_url, tools_py=tools_py,
            py_exe=py_exe, resolved_prof=resolved_prof, mem_block=mem_block,
            snap=snap, ops_cheatsheet=_CANVAS_OPS_CHEATSHEET, prompt_version=PROMPT_VERSION,
        )
        prompt = "\n".join(s["text"] for s in sections if s.get("text"))
    elif local_refine:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids)
        step1_line = (
            f"1. 查看参考图：`{ref_image_path}`（仅对照选中元素的字号、对齐、颜色、位置或标注细节）；\n"
            if ref_image_path
            else "1. 当前未附加参考图，直接依据选中元素快照与用户要求执行局部精修（严禁改动任何未选中元素）；\n"
        )
        prompt = (
            f"你是 SciFigureStudio（v{PROMPT_VERSION}）局部精修专家。用户已在现有成熟画布（{cur_elem_count} 个元素）上框选了特定元素 `selected_ids={selected_ids}`，要求对照参考图仅做【局部微调】，**严禁推倒重建或修改未选中元素**！\n"
            "【硬性工具预算上限（防循环超时）】全流程最多调用 `1 次读参考图 + 1 次 inspect --ids + 1 次 write_file + 1 次 apply --ops-file` 即收尾，**严禁在选区微调中跑多轮 render/zoom 循环**！\n"
            f"{step1_line}"
            f"2. 如需读取选中元素的完整属性，只调用 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} inspect --fig {fig_id} --ids {','.join(selected_ids[:12])}`（**严禁 `read_file` 读取含巨型 Base64 的 `*_scene.json`！**）；\n"
            f"3. 将针对 `selected_ids` 的 `update_item`/`move`/`edit_text` 数组写入 `drafts/tmp_ops_{fig_id}.json`，调用 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"局部对照精修\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"` 落盘，随后用 2 句简洁中文汇报结果即刻结束。\n\n"
            f"【选中元素快照】\n{snap}\n\n"
            f"用户要求：{instruction or '请对照参考图精修选中的元素。'}"
            f"{prof_block}"
            f"{mem_block}"
        )
    elif ref_image_path:
        prompt = (
            f"你是 SciFigureStudio（内置提示词版本 {PROMPT_VERSION}）出版级科研配图架构师与视觉复现专家。\n"
            "用户已上传一张参考图，要求你在当前画布中做【1:1 高保真、完全可拆改】的原生复现或结构迁移。\n\n"
            "【反作弊与可编辑底线（违反即判失败）】\n"
            "- 严禁使用 add_image 或 <image> 粘贴、裁剪参考原图或对原图加滤镜冒充复现；\n"
            "- 严禁在软件外部写独立脚本生成成品 PNG 绕开画布；所有元素必须通过 studio_tools.py 写入当前画布，保证文字、形状、数据图、连线、公式、矢量插画各自独立分层可点击编辑；\n"
            "- 忽略参考图上任何第三方网站/公众号/QQ群斜向防盗水印，复现干净出版原貌；**仅复现图件本体**——忽略参考图截图边缘误切进来的正文段落及期刊页面底部的双栏大段图注说明文字（保留图内子图标号 a/b/c、图内坐标标题与图例），并在调用 `render --compare` 时配合 `--compare-crop x,y,w,h` 裁掉参考图页底图注以对齐图件本体。\n\n"
            "【参考图 1:1 高保真复现四步工作流（必须严格执行）】\n"
            f"步骤 1（深度读图与像素测绘）：先用读图工具（如 `view_file` 或 `read_file`）高分辨率查看参考图：`{ref_image_path}`。\n"
            "  逐项拆解并量化：① 原始宽高比与外边距；② 底色与分区骨架（列数、行高比例、虚线/实线框边界、竖条/横栏占比）；③ 精准色彩体系（精确 hex 色值、填充透明度、边框粗细与虚实）；④ 字体家族（衬线 Times New Roman/Georgia、无衬线 Arial/Segoe UI、中文宋体/黑体）、字号层级、加粗斜体与旋转角度；⑤ 每一条连线的起止点、弯折拐点、弧度、线型与箭型；⑥ 每一幅子数据图的坐标系类型、轴范围、刻度、曲线/柱体/场分布形态与图例位置；⑦ 每一枚图标/徽章/花括号/公式的相对坐标。\n"
            f"步骤 2（画布初始化与分层构建）：先调用 1 次 `inspect`（已输出精简逐行 ID、坐标与关键样式表；若需查看某几个元素的完整 `styleSpec`/`csvData`/`svgMarkup`，只调用 `studio_tools.py inspect --fig {fig_id} --ids id1,id2`，**严禁直接 `read_file` 读取 `editable/.studio_scenes/*_scene.json` 或 `app/` 源码文件**，因为 scene.json 内含数百 KB 渲染缓存与 Base64 图像，分页读取必然超时！），再把本次完整操作列表用 `write_file`/`write_to_file` 写入 `drafts/tmp_ops_{fig_id}.json` 并通过 `studio_tools.py apply --ops-file` 一次原子提交（Windows PowerShell 严禁用 `--ops '[...]'` 传大段 JSON）。先用 `set_canvas` 匹配参考图宽高比，并严格按 6 档标准 Z 序带分层搭建：【底层纸面/实景基底 `z=1~8` → 科研图表/地理底图 `z=10~15` → 分区框与卡片形状 `z=16~19` → 连线箭头 `z=20~24` → 前景图标/标本/矢量徽章 `z=25~30` → 顶层文字 `add_text` 与公式 `add_formula` `z=32~40`】；局部换底或替换旧元素时必须同步 `delete`/`batch_delete` 清除被替代的旧层，严禁新旧层互压发灰。\n"
            "  - 严格模拟真人在软件内拼装：把每个独立方框、标题、标注、连线、子图表、独立小图标拆分成各自独立可点击编辑的画布元素（禁止把整张图或整个大区块打包成单一巨型 `add_raw_svg`）；`add_raw_svg` 仅用于单个局部小图标/徽章/花括号/手绘特殊轮廓等非标准几何装饰。\n"
            "  - **材质与精细度铁律（严禁将写实内容降级为简笔画/圆点拼图/火柴人）**：严格对齐原图的媒介质感——① 若原图包含真实照片、**H&E 病理切片/显微实拍、低空城市航拍/夜景实景、写实水彩生态/珊瑚礁场景或实物装备照片**，**严禁用纯色嫩绿矩形、火柴人、简笔几何块或几十个紫色圆点拼盘敷衍**（引擎 `render` 已开启 `stickFigureCount` 与 `placeholderDotCount` 自动校验并拦截入库！），必须先调用 `search --mode asset --kind photo`（直连 Wikimedia Commons 高清 CC/PD 实景与科学插画库）获取对应写实素材并用 `add_image`（配 `clip_shape:\"circle|roundrect\"`、`soft_edge`、`opacity`）与上层矢量精细叠合；**嵌入多幅微缩子图时，每一幅的语义主题与数量必须 1:1 忠实对齐原图（例如原图第 4 行有 2 张对比微图必须画 2 张，底行 6 张微图必须各自匹配真实内容，严禁拿无关图偷换）**；② 若原图包含真实城市路网或真实海岸线/海底地形经纬图，应先调用 `search --mode map_tile --bbox ...` 拉取真实开放地理底图并传给 `grid_map`/`field_panel` 的 `style_spec.basemapPath`；③ 若原图含专业图标、人群队列、沙漏、无人机、摄像头、账本、拓扑网或生物结构，优先直用本地 149+ `add_specimen`（或 `search --mode asset --kind icon|svg` + `add_raw_svg(svg_file=...)`）精准配色置入；④ 字体必须严格还原字重与对比度（浅底一律配深炭墨 `#1e293b`，严禁在浅蓝/浅粉底上用看不清的白字；重磅展示体用 `font_weight: 800~900`）。\n"
            "  - **顶刊与国自然克制审美铁律（去 AI 味 PPT 框）**：若原图采用无重描边柔色泳道/淡雾分区（如 Nature Protocols、Nature Machine Intelligence、PMC 顶刊综述），分区底板务必设 `stroke_mode:\"none\"` + 低饱和微浅底色（`fill_opacity: 0.14~0.28`），**严禁给每个局部文字强加粗黑圆角矩形 PPT 框**；短距过渡实心箭（`solid_block_arrow`）保持 `width: 3~6` 克制纤巧；微型字母块/碱基块/序号徽章可直接传紧凑尺寸 `w: 11~18, h: 11~18`（引擎精准渲染不强撑大）。\n"
            "  - 对定量数据图/统计图/三维图/场图/热力地图：优先使用软件内置 `add_chart` 的可编程声明式参数精确还原坐标轴、刻度、颜色、图例与数据趋势，切忌用几个粗糙矩形敷衍代替数据图。\n"
            "  - 对嵌入框架内部的紧凑微图（`w < 240` 或 `h < 120`）：务必传 `card_border:false`；若为纯缩略热图/3D微图/散点微图（`< 140px`），**必须传 `borderless:true` 且 `style_spec.colorbar:false`**，引擎将彻底隐藏 3D/2D 坐标刻度与图例并严格视口裁切，杜绝刻度数字或图例溢界污染邻近文字！\n"
            "  - 对流程框架/架构图/卡片/概念图/手绘决策树：逐一还原每一个节点文字、子图微件、连接方向、特殊图形与排版对齐，确保文字绝不截断、绝不重叠、绝不压线；**长图例与长标签 `add_text` 必须留足 +25% 宽度余量且右缘缩进在图表边框内侧 >=10px（绝不跨框截字），纵排图例每行 `h` 必须小于行距至少 3px 以防相邻行盒重叠**。\n"
            f"步骤 3（软件内实景渲染 + 显微镜叠图残差诊断——强制执行）：执行渲染与并排对比命令：\n"
            f"  \"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id} --compare \"{ref_image_path}\"\n"
            "  该命令会自动返回 `comparePath`（并排图）、**`diffPath`（50/50 叠图 + 残差热图）**、`mae`、`grayCorr`、**`colorHistCorr`（色阶保真度，`<0.65` 告警色带漂移）**、**`textureRatio`（高频纹理能量比，`<0.45` 告警曲面/地图/热图被抹平或过稀）**、`visualFidelityWarnings` 以及 **`topHotspots`（Top-5 高偏差画布坐标 `[x,y,w,h]`）**。请先用读图工具查看 `comparePath` 与 `diffPath`；对任何高残差区、密集连线弧度区、小字区或淡色渐变边界，调用内置 3× 显微镜切片命令：\n"
            f"  \"{py_exe}\" \"{tools_py}\" --server {server_url} zoom --fig {fig_id} --compare \"{ref_image_path}\" --region x,y,w,h [--compare-crop ...] [--stretch-bg]\n"
            "  （`--stretch-bg` 可一键显影淡粉/淡灰/淡米渐变边界防渐变空白洞），凑近以**出版级审稿人零容忍眼光**逐块核验（**严禁把 2D 机械指标 `0/0/0/0/0/0` 当作达标证明！凡 `colorHistCorr` 偏低、地图/等值线高频纹理被抹平、热图过稀、蛋白/显微/实物设备被简笔退化或杂背景照掉包，一律不准放行！**）：\n"
            "  检查清单：① 构图与各区宽高比例、留白均衡是否 1:1 对齐；② **3D 图表（`bar3d`/`area3d_stacked`/`surface3d_custom`）的前后排深度遮挡关系、柱宽间距、视角 `elev/azim`、立体纵深与坐标轴标签贴合度**；③ 地理热力/物理场图底图是否干净无地名杂讯、流线/风场/波浪是否被海岸线干净裁切；④ **配色与渐变完整性（杜绝边缘发白空洞，中文基金图正文字体优先真矢量 `STSong`/`STZhongsong` 配暖炭墨 `#3E3E3E`，侧边连线竖标注意核查是否为 `-90°` 旋转）**；⑤ 字体家族、字重、字号落差、加粗/斜体与换行是否精准；⑥ **连线曲率与端点衔接精准度（原图拱形大弧线必须用 `curve_arch`/`ctrl_x,ctrl_y`/`spline` 保持真实曲率与拱向，底层连线网垫在实体零件之下藏端衔接，绝不悬空错位或穿越文字）**；⑦ **子图与图标逐项清点（优先调用 `list-specimens` + `add_specimen` 置入高精内置科研标本，绝不允许缺漏空缺或简笔敷衍）**。\n"
            "步骤 4（显微镜热点迭代精修与收敛）：\n"
            "  - 根据 `diffPath` 与 `zoom` 3× 显微镜发现的 Top 残差热点逐区一次性批量提交修正（必须把 `render` 返回的 `overlapCount`、`textLineHitCount`、`textBorderHitCount`、`oobCount`、`stickFigureCount`、`placeholderDotCount` **全部清零**，同时把 `diffPath` 叠图重影与高红斑明显收敛），随后再次 `render --compare` 复验；\n"
            "  - **高效节奏与资产原则**：外部素材/底图检索用 `|` 合并批量拉取；高精离线标本优先用 `list-specimens` + `add_specimen`（0 秒直插）；单层圆角外框只需 1 个 `roundrect` 配柔和色 `stroke`（严禁叠画双环套娃外框）；第 2~3 轮局部精修优先按热点 ID 调用 `update_item` / `move` / `resize` 增量微调（禁止轻易 `clear_added` 推倒全量重建拖慢耗时）；一旦 6 项指标全 0 且叠图/目视均高度还原即立刻收尾，用 3~5 句简洁中文汇报完成情况、MAE/Corr 与可编辑层数。\n\n"
            f"{_CANVAS_OPS_CHEATSHEET}\n\n"
            "命令示例：\n"
            f"  \"{py_exe}\" \"{tools_py}\" --server {server_url} inspect --fig {fig_id}\n"
            f"  \"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"简短中文摘要\" --ops-file \"ops.json\"\n"
            f"  \"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id} --compare \"{ref_image_path}\"\n\n"
            f"参考图路径：{ref_image_path}\n"
            f"选中范围：{sel_note}\n"
            f"用户要求：{instruction or '请1:1高保真复现参考图，保持所有元素可拆改编辑。'}"
            f"{prof_block}"
            f"{mem_block}"
        )
    elif wants_new_fig:
        prompt = (
            f"你是 SciFigureStudio（通用审美底座 {PROMPT_VERSION}）出版级原创科研配图设计师与架构师。\n"
            "用户当前**未提供目标参考原图**，仅给出科研逻辑、论文段落或原始数据。严禁直接堆砌廉价“AI 味 PPT 方框图”，必须严格走完【先寻锚规划 → 后软件内分层出图 → 再六维审稿自检】四步原创闭环：\n\n"
            "【通用硬审美底线（v4.0 破模板化 + 出版级构图铁律，跨场景永久生效）】\n"
            "- **零重叠、零压线、零压框、零越界、零火柴人、零圆点拼盘**（6 项硬指标必须全为 0）；\n"
            "- **彻底破除“三等分淡色圆角框 + 底部橙虚线”与“稀疏 2.5D 小图标层板”新模板病！**严禁不同题材都默认画成“三等分淡蓝/淡绿/米灰圆角框 + 橙色虚线回路”或“三层稀疏莫兰迪层板摆几个微型小图标”！必须先确立**1 个占画幅 45%~60% 的非对称视觉重心主角**（例如：左侧大幅跨层实景/解剖/工程机理主视窗 + 右侧紧凑分析模块；或顶部大幅全景主结构 + 底部紧凑定量验证轨；或强主体中心焦点 + 紧凑外围调用），让整张图一眼拥有鲜明体量落差与焦点锚点，**严禁把所有元素缩成同样大小的小图标散落在空荡荡的画布或层板上**！\n"
            "- **按题材赋予专属色彩性格，打破万年淡蓝/淡绿/米灰 PPT 配方**：依据具体科学题材设计差异化出版色系（如海洋/气候用深海蓝+苔青+礁岩金，能源/热工用钢蓝+熔琥珀+暖炭灰，医学/病理用绛红/深靛+青碧+象牙纸白，系统工程用深 slate+铬青+暖砖红），避免把所有论文图都涂成同一套柔和浅蓝绿网页底块；实景照入画须统一构图裁幅、去杂乱背景（`key_white` 或干净圆角裁剪）并与矢量色温呼应，消除“实景硬拼扁平图标”的割裂感。\n"
            "- **彻底封杀“框套框（套娃描边）”、“网页粗彩条白卡片”、“瘦长多米诺胶囊条”与“2.5D 层板叠满白大卡片”**：外层分区 `(a)/(b)/(c)`、物理/几何剖面图、三维坐标系与独立公式块**一律不得套外层描边框**（直接落在纯白画布上靠留白与清晰标题分栏！整张机理图带描边方框严控在 `<= 3` 个）；严禁“白底矩形左侧贴粗竖彩条”网页组件，严禁并排立等高瘦长空胶囊条，**严禁在 2.5D 透视层板内部铺满大面积白底圆角卡片把透视层板盖死**；容器高度紧贴内容（内边距 `10~18px`），杜绝 `>25%` 框内死白空洞；\n"
            "- **无情裁减多余小灰字与冗余公式盒（图主字辅）**：严禁在画布里塞入大片偏小、偏灰的解释说明段落和重复的装饰性公式框！每个构件仅保留 1 条清晰高对比度短标题（必要时配 1 行关键数值/指标），把视觉面积还给大尺幅科学主图、实景与定量曲线！\n"
            "- **真实科研数据纹理（禁默认规则同心圆/稀疏 4 团点）**：当用户未给 CSV 需构造示意性定量面板时，**严禁画教科书式对称同心圆/同心椭圆等高线或仅 4 团稀疏散点的假 UMAP**；必须通过多中心叠加、偏态各向异性脊线、地形/物理约束梯度或高密度聚类纹理（`levels >= 14`、`>= 160` 散点或高密矩阵热图）还原真实顶刊数据质感，杜绝默认 Matplotlib 教学示例味。\n"
            "- **精准媒介边界（科学实景 vs 杂乱生活快照），杜绝画风断层**：先确定 1~2 个真正有科学视觉密度的主角；**真实实拍照片（`--kind photo`）仅用于真实地理/工程设施/显微切片/科学实验或单一极简干净环境锚点**，**严禁在高层交互/服务/人文逻辑层乱抓多张光线杂乱、背景繁杂的日常快照（如杂乱室外人物照、杂物特写、强色偏室内照）把学术架构拉低成宣传册**；高层系统服务模块与底层硬件应统一选用 201 库高精 2.5D 立体标本或 Bioicons 科研矢量保持全图画风高度一致，同时严禁拿 16px 扁平网页细线 UI 图标充当主角，且必须通过“去文字盲测”！\n"
            "- **分场景物理合理性、器件尺度一致性与精准 CAD 级几何铁律**：概念架构/分子通路图可使用清晰示意比例；但凡属于**共处同一物理空间的光学、力学、工程装备或剖面机理图**（光线反射、阴影/挡光、受力、流场），① **严禁把百米级宏观设施与米级局部硬塞成失真卡通比例，即使画了断轴线也不得在局部放大图同一地平线上硬塞一个“袖珍玩具模型”**（局部放大剖面只画精准局部构件与出射方向引导标，宏观设施交给真实精选实景照片或 Python 三维仿真渲染）；② **器件形态尺度必须与所属载体自洽**（例如可穿戴贴片/植入芯片的模拟前端用片上 `TIA/ADC` 微电路框图表达，严禁把台式大型示波器或机房机柜图标塞进贴片或微芯片内部！）；③ **严禁使用粗黑描边（`stroke_width >= 1.5`）配扁平死色矩形或儿童贴纸式小图标硬画物理/工程器件**，几何构件须采用精细浅灰/细线 CAD 工程剖面质感（`0.7~1.0px` 细线配柔和金属/玻璃渐层，平行入射光束替代贴纸光源）；④ **仅当图件本身属于几何光学反射/镜面光路机理图时**，才在反射面精确用三角函数算出法线垂直（$\\mathbf{n}\\perp$ 表面）与反射等角（$\\theta_i=\\theta_r$）端点坐标再写入 JSON；**严禁把光学法线公式跨领域误画到生物皮肤、组织切片或非几何光学机理图中**！\n"
            "- **连线精准衔接、微图清晰度与顶刊排版惯例铁律**：底层连线网（`z=11~14`）垫在实体零件（`z=25`）之下自然藏端衔接，源/目标端点距边界控制在 `6~14px`（杜绝 `>30px` 悬空断档），多路分叉汇合圆点共用同一精确整数 `(x,y)` 坐标；有色底板上的定量微图垫淡白半透明背板（`#ffffff`, `fill_opacity: 0.78`, `stroke_mode:\"none\"`），微图图例必须置于曲线空白象限（绝不压曲线尾部）；英文子图与坐标标题遵循 Nature/Science **Sentence case** 惯例（仅首字母及专有名词大写），ROC 曲线图例按 AUC 从高到低排列并将 `Chance (AUC = 0.500)` 置于最末位；渐变形体绝不边缘发白形成渐变白洞；\n"
            "- **100% 软件内原生可拆改**：所有元素通过 `studio_tools.py` 写入当前画布，文字、形状、数据图、连线、公式、标本、实景各自独立可点击编辑；禁止调用任何外部生图模型或软件外独立绘图脚本。\n\n"
            "【无原图原创配图四步强制闭环】\n"
            f"步骤 1（强制寻锚与专业图素寻源 — 严禁偷懒空手硬画！）：\n"
            f"  1) 先匹配最契合当前科研表达意图的结构原型（学习叙事骨架与密度上限，严禁死套固定坐标）：\n"
            f"     \"{py_exe}\" \"{tools_py}\" --server {server_url} match-prototypes --intent \"<用10~20字概括本图核心逻辑与图型>\" --profile {prof_id}\n"
            f"  2) 检索 1~2 张同域顶刊参考图作为审美锚点：\n"
            f"     \"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode paper --query \"<英文图型与学科检索词>\" --max-results 3\n"
            "  3) **强制专业视觉寻源（针对每个具象科研对象必做，绝不手敲 20 行简陋 SVG 或空文字框敷衍！）**：\n"
            f"     - 凡涉及真实工程设施、自然场景、显微切片、硬件或人文场景 → 必调 `\"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode asset --kind photo --query \"<英文专业词1|专业词2>\" --max-results 2` 拉取 Wikipedia 专家精选实景/专业图示；\n"
            f"     - 凡涉及生物/医学/化学/仪器/分子/科研对象 → 必调 `list-specimens` + `\"{py_exe}\" \"{tools_py}\" --server {server_url} search --mode asset --kind sci_vector --query \"<英文专业词1|专业词2>\" --max-results 2` 获取 Bioicons 2,829 枚专业科研 Illustrator 矢量图；\n"
            f"     - 凡涉及海岸/城市/流域/区域地理空间 → 必调 `search --mode map_tile --bbox ... --style ocean_bathymetry|satellite|street_nolabels` 拉取真实地理底图！\n"
            "     - 下载后请用读图工具快速目视挑选最清晰、画风统一的高质量素材入画（剔除不贴题或低清杂图）。\n"
            "步骤 2（内部视觉设计规划 + 去文字盲测 — 严禁只输出规划就结束！）：在脑中快速锁定 5 项设计决策（严禁在调用 `apply` 之前单独输出一段纯文字规划并结束本轮对话！）：① 视觉主角与空间骨架（去文字盲测：遮掉所有字后读者能看到什么具象科研画面？）；② 主动减法与反网页卡片策略（绝不用左竖粗彩条白卡片或瘦长空胶囊）；③ 克制配色盘（主/辅/强调/墨色 hex 与面积比）；④ 字体层级与单块字数上限；⑤ 真实专业媒介分工（选用实景/底图/Bioicons/201 标本/Matplotlib 图表，保持器件与场景尺度自洽）。\n"
            f"步骤 3（软件内分层出图 — 强制落盘）：立刻把完整 JSON 操作数组写入 `drafts/tmp_ops_{fig_id}.json`，并**在同一执行流内立刻执行** `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"原创构图初稿\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"` 一次性落盘（**强制铁律：只要画布元素数仍为 0 就绝不允许结束回复！**先 `set_canvas` 定好合适画幅与纯白/淡雅纸底，按 `底层底板 z=1~8 → 数据图/地理底图 z=10~15 → 连线弧网 z=12~18 → 前景高精标本/实拍 z=22~28 → 顶层文字与公式 z=32~40` 分层构建）。\n"
            f"步骤 4（六维出版级审美自检与精修）：执行 `\"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id}`，立刻用读图工具高分辨率打开返回的 `pngPath`，从六个维度以顶刊/国奖审稿人零容忍眼光自查：\n"
            "  ① **构图平衡与视觉主角**：主次是否一眼分明、是否歪斜或头重脚轻？\n"
            "  ② **视觉引导与逻辑因果**：顺着箭头或面板标号能否不看正文就读懂完整科学逻辑？\n"
            "  ③ **色彩克制、跨子图同组一致与灰度辨识**：色相是否克制和谐、同一组别/方案在多幅关联子图中的颜色是否完全绑定一致、黑白打印后是否仍层次分明？\n"
            "  ④ **字体层级与对比度**：标题/面板标号/正文/微注字号落差是否清晰、有无淡字或截断？\n"
            "  ⑤ **留白呼吸感与去 AI 味**：有无多余 PPT 粗框、空洞装饰图标、大块失衡白洞或拥挤窒息？\n"
            "  ⑥ **6 项硬指标 + `inspect` 启发式诊断全清零**：`overlapCount / textLineHitCount / textBorderHitCount / oobCount / stickFigureCount / placeholderDotCount` 必须全部清零，且 `inspect` 无残留 `TEXT_OVERLAP / OUT_OF_BOUNDS` 告警！\n"
            "  针对发现的审美或几何问题提交 1~2 轮批量 `apply` 精修并再次 `render` 目视复核确认，收尾时用简洁中文汇报你的设计规划、参考锚点、可编辑层数与 6 项自检结果。\n\n"
            f"{_CANVAS_OPS_CHEATSHEET}\n"
            f"{prof_block}"
            f"{mem_block}\n"
            f"当前画布 ID：{fig_id}\n"
            f"用户原创配图需求：{instruction}"
        )
    elif is_followup:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids)
        prof_short = format_style_profile_short_summary(resolved_prof)
        dec_block = format_style_decisions_block(style_decisions)
        prompt = (
            f"【当前最新画布快照（fig={fig_id}）】\n{snap}\n\n"
            f"{prof_short}"
            f"{dec_block}\n"
            f"选中范围：{sel_note}\n"
            f"用户新要求：{instruction}\n\n"
            "【极速响应要求】纯咨询/提问请直接用简洁中文回答（不调用任何命令）；**严禁直接 `read_file` 读取 `editable/.studio_scenes/*_scene.json`（内含巨型 Base64 缓存必阻塞）**；"
            f"常规局部修改请直接根据上方 ID 写入 `drafts/tmp_ops_{fig_id}.json` 并调 1 次 `\"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"...\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"` 完成（跳过 inspect 与 render），再用 1~2 句中文回复；"
            "仅整图大重构时才调用 `inspect --ids ...` 或 `render`。"
        )
    else:
        snap = _build_compact_canvas_snapshot(fig_meta, sc, selected_ids)
        prompt = (
            f"你是 SciFigureStudio（v{PROMPT_VERSION}）科研配图助手，通过实时画布工具与用户协同编辑（不改 locked=true 对象）。\n"
            "【极速执行策略】\n"
            "1. 纯问答/排版建议：直接简洁中文回复，不要调用任何命令行工具；\n"
            "2. **严禁直接 `read_file` 读取 `editable/.studio_scenes/*_scene.json`**（内含巨型 Base64 图元必然挂死，如需看细节请调 `inspect --ids ...`）；\n"
            "3. 常规局部修改（改字/换色/调位置大小/增删少量元素/连线）：直接利用下方内联快照中的精确 ID 与坐标，写入 `drafts/tmp_ops_{fig_id}.json` 执行 1 次 `apply --ops-file` 即可完成（**无需先 inspect，也无需 render**），改完用 1~2 句中文汇报；\n"
            "4. 整图大幅重构/复杂多面板搭建：必要时才调用 `inspect` 读取完整细节，并在最后 `render` 自查。\n\n"
            f"【命令】\n  apply: \"{py_exe}\" \"{tools_py}\" --server {server_url} apply --fig {fig_id} --note \"简短摘要\" --ops-file \"drafts/tmp_ops_{fig_id}.json\"\n"
            f"  inspect(按需): \"{py_exe}\" \"{tools_py}\" --server {server_url} inspect --fig {fig_id}\n"
            f"  render(仅大改): \"{py_exe}\" \"{tools_py}\" --server {server_url} render --fig {fig_id}\n"
            f"{_COMPACT_OPS_GUIDE}\n\n"
            f"【当前画布快照】\n{snap}\n\n"
            f"选中范围：{sel_note}\n"
            f"用户要求：{instruction or '（尚未填写具体修改内容）'}"
            f"{prof_block}"
            f"{mem_block}"
        )

    if not sections:
        # Tag auto-branch sections cleanly for preflight length/token auditing without altering prose
        body_wo_prof = prompt.replace(prof_block, "") if prof_block else prompt
        body_wo_mem = body_wo_prof.replace(mem_block, "") if mem_block else body_wo_prof
        has_ops = _CANVAS_OPS_CHEATSHEET in body_wo_mem
        main_rules_txt = body_wo_mem.replace(_CANVAS_OPS_CHEATSHEET, "") if has_ops else body_wo_mem
        sections = [{"id": "main_branch_rules", "label": "主分支规则与工作流", "category": "main_rules", "text": main_rules_txt}]
        if has_ops:
            sections.append({"id": "canvas_ops_cheatsheet", "label": "画布原语速查表", "category": "main_rules", "text": _CANVAS_OPS_CHEATSHEET})
        if prof_block:
            sections.append({"id": "style_profile", "label": f"风格包({prof_id})", "category": "style_profile", "text": prof_block})
        if mem_block:
            sections.append({"id": "memories", "label": "项目与用户记忆", "category": "memories", "text": mem_block})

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
        f"你是 SciFigureStudio（内置搜索提示词版本 {PROMPT_VERSION}）科研原图文献检索专家。\n"
        "请把用户的中文或英文配图主题转化为精准的开放获取（Open Access）学术文献检索词，用于 Europe PMC 与 OpenAlex 检索含高质量对应图件的论文。\n"
        "严格仅输出一个 JSON 对象，不要包含 Markdown 代码块或任何多余文字：\n"
        '{"english_queries":["query1","query2","query3"],"journal_filters":["Journal Name 1"],"structural_keywords":["exact visual form 1","exact visual form 2"],"figure_keywords":["keyword1","keyword2","keyword3","keyword4"],"commons_queries":["wikimedia diagram query 1"]}\n'
        "要求：\n"
        "- `english_queries`：3 条由精准到宽泛的英文学术检索词（紧扣**目标图示形态词**如 Sankey diagram / 3D stacked chip / butterfly mirrored plot / decision tree / four-quadrant matrix / optical cross-section / circular chord diagram / cell cross-section / metro transit map roadmap）；\n"
        "- `journal_filters`：1~3 个标准英文期刊全称（优先包含 Nature Communications, Science Advances, Nature Methods, Cell Reports, npj 等 OA 顶刊）；\n"
        "- `structural_keywords`：3~6 个必须出现在图注中的**核心视觉形态词**（用于过滤跑题的 PCA/热图/会议摘要，严禁填宽泛词如 model/system/analysis）；\n"
        "- `figure_keywords`：4~8 个辅助匹配图注的视觉英文关键词；\n"
        "- `commons_queries`：1~2 条适合 Wikimedia Commons 精准检索开放科研示意图/结构的英文词。\n\n"
        f"目标主题：{topic}\n"
        f"期刊提示：{journal_hint or '自动推断'}\n"
        f"图示类型提示：{fig_type_hint or '自动推断'}"
    )


def build_search_rerank_prompt(topic: str, fig_type_hint: str, candidates_json: str) -> str:
    """Built-in prompt to rerank downloaded figure candidates by true visual-structure relevance."""
    return (
        f"你是 SciFigureStudio（内置检索引擎 {PROMPT_VERSION}）科研图示相关性重排专家。\n"
        "请根据目标配图的【视觉结构与版式形态】（而非仅仅论文领域字面相近），把下方已下载候选图按真实贴题度从高到低排序，把跑题的通用曲线/热图/PCA/摘要排到末尾。\n"
        '严格仅输出一个 JSON 对象：{"ranked_indices":[最贴题idx, 次贴题idx, ...],"reason":"一句话说明为何首选项最贴合视觉结构"}\n\n'
        f"目标主题：{topic}\n"
        f"目标视觉形态：{fig_type_hint}\n"
        f"候选图列表：{candidates_json}"
    )


def build_web_search_fallback_prompt(topic: str, journal_hint: str = "", fig_type_hint: str = "") -> str:
    """Built-in Channel-2 fallback prompt invoking Antigravity web search for non-OA / elusive figures."""
    return (
        f"你是 SciFigureStudio（内置双通道搜索提示词 {PROMPT_VERSION}）科研原图联网检索助手。\n"
        "主通道 Open Access 接口命中不足，请使用你的联网搜索能力，为下列科研配图主题寻找 2~4 篇真实公开发表的对应顶刊/基金/学术参考论文及其可公开访问的配图来源。\n"
        "严格仅输出一个 JSON 对象，不要包含 Markdown 代码块或多余文字：\n"
        '{"candidates":[{"title":"论文标题","journal":"期刊或来源名","year":"年份","doi":"10.xxxx/...","pmcid":"PMCxxxxxxx或空","pageUrl":"论文或图件页面URL","imageUrl":"直接图片URL(若有，否则留空)","license":"CC-BY/OA/Reference","figureLabel":"Fig. 1","caption":"图注摘要"}]}\n'
        "要求：\n"
        "1. 优先返回带 `pmcid`（如 PMC10499318）或 Wikimedia Commons / Nature Communications / Science Advances / npj / Cell Reports / PLOS / eLife 等可直链拉取高分辨率原图的真实公开论文；\n"
        "2. 严禁编造 DOI、PMCID 或 URL，所有字段必须来自真实检索结果；\n"
        "3. 优先匹配目标视觉结构（如 Sankey flow、3D stacked chip、mirrored comparison、decision tree、four-quadrant matrix、optical cross-section、circular chord、cell cross-section、metro roadmap）。\n\n"
        f"目标主题：{topic}\n"
        f"期刊提示：{journal_hint or '自动推断'}\n"
        f"图示类型提示：{fig_type_hint or '自动推断'}"
    )
