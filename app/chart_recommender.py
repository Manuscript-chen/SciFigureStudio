"""ModelViz-inspired Smart Chart Recommender, CSV/Excel Importer, Reproducible Code Exporter & Image Quality Guard.

Absorbs core workflow mechanisms from ModelViz:
  1. Deterministic weighted intent + dataset-schema chart recommendation with negative-requirement hard exclusions.
  2. Real CSV / TSV / XLSX / XLS tabular file reader & dataset facts profiler (no column hallucination).
  3. One-click reproducible standalone Python script generator (600 DPI PNG + SVG).
  4. Generated PNG technical quality & near-blank risk inspector.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import pathlib
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Tuple

import numpy as np

LOGGER = logging.getLogger("scifigure.chart_rec")

# Canonical 38-chart metadata index aligned with ModelViz 12 scientific visualization categories
CHART_INDEX: List[Dict[str, Any]] = [
    {"id": "marginal_scatter", "name": "边际密度回归散点", "cat": "相关性与回归", "tags": ["相关", "回归", "拟合", "散点", "边际", "分布", "r2", "rmse", "预测"], "schema": "xy_group"},
    {"id": "pcoa_ellipse", "name": "聚类置信椭圆 + 边际", "cat": "聚类降维", "tags": ["聚类", "降维", "pca", "pcoa", "置信椭圆", "分组", "群落", "排序"], "schema": "xy_group"},
    {"id": "rda_biplot", "name": "RDA 冗余双序图", "cat": "聚类降维", "tags": ["rda", "排序", "环境因子", "驱动因子", "箭头", "双序", "聚类"], "schema": "xy_vec"},
    {"id": "raincloud", "name": "云雨秩和检验图", "cat": "分布与显著性", "tags": ["分布", "显著性", "秩和", "差异", "检验", "云雨", "箱线", "小提琴", "对比", "p值"], "schema": "multi_num"},
    {"id": "ridgeline", "name": "山脊密度分布图", "cat": "分布与显著性", "tags": ["分布", "山脊", "核密度", "演变", "多组", "气候", "阶段"], "schema": "multi_num"},
    {"id": "box_jitter", "name": "箱线 + 抖动散点", "cat": "分布与显著性", "tags": ["分布", "箱线", "离群", "对比", "延迟", "误差"], "schema": "multi_num"},
    {"id": "violin", "name": "小提琴分布图", "cat": "分布与显著性", "tags": ["分布", "小提琴", "密度", "对比"], "schema": "multi_num"},
    {"id": "hist_kde", "name": "直方图 + KDE 曲线", "cat": "分布与显著性", "tags": ["分布", "直方", "残差", "单变量", "密度", "频率"], "schema": "single_num"},
    {"id": "mantel_corr", "name": "三角热图 + Mantel 网络", "cat": "关系相关", "tags": ["相关", "热图", "mantel", "网络", "矩阵", "显著性", "环境因子"], "schema": "matrix"},
    {"id": "cluster_heatmap", "name": "层次聚类热图 + 树状图", "cat": "聚类降维", "tags": ["聚类", "热图", "树状图", "相关", "矩阵", "组学", "表达"], "schema": "matrix"},
    {"id": "pair_matrix", "name": "散点回归 + 相关热块矩阵", "cat": "关系相关", "tags": ["矩阵", "散点矩阵", "pairplot", "两两相关", "多变量", "回归"], "schema": "multi_num"},
    {"id": "split_tri_heatmap", "name": "双变量对角分割三角热图", "cat": "关系相关", "tags": ["双变量", "三角", "热图", "同步", "对称", "矩阵"], "schema": "matrix"},
    {"id": "chord_network", "name": "SHAP 特征交互环网", "cat": "敏感性与解释", "tags": ["shap", "交互", "网络", "和弦", "特征重要度", "环形", "模型解释"], "schema": "matrix"},
    {"id": "shap_beeswarm", "name": "SHAP 蜂群特征贡献图", "cat": "敏感性与解释", "tags": ["shap", "蜂群", "特征重要度", "贡献", "模型解释", "机器学习", "敏感性"], "schema": "cat_xy"},
    {"id": "effect_forest", "name": "双向效应气泡 / 森林图", "cat": "敏感性与解释", "tags": ["效应", "森林", "正负", "棒棒糖", "结构方程", "sem", "敏感性", "置信区间"], "schema": "cat_signed"},
    {"id": "heatmap", "name": "相关 / 混淆热力矩阵", "cat": "分类与矩阵", "tags": ["混淆矩阵", "热图", "分类", "相关", "矩阵"], "schema": "matrix"},
    {"id": "radar", "name": "多维性能雷达图", "cat": "综合评价", "tags": ["雷达", "综合评价", "多指标", "能力", "对比"], "schema": "cat_multi"},
    {"id": "taylor", "name": "泰勒模型评估图", "cat": "预测评估", "tags": ["泰勒", "taylor", "模型评估", "标准差", "rmsd", "相关系数", "预测"], "schema": "taylor"},
    {"id": "contour_2d", "name": "2D 响应面等高线热图", "cat": "敏感性与优化", "tags": ["等高线", "响应面", "pdp", "gam", "超参", "敏感性", "优化", "二维"], "schema": "xyz"},
    {"id": "surface_3d", "name": "3D 响应面 + 底投影", "cat": "敏感性与优化", "tags": ["三维", "3d", "响应面", "曲面", "敏感性", "优化", "立体"], "schema": "xyz", "is3d": True},
    {"id": "waterfall_3d", "name": "3D 瀑布频谱切片图", "cat": "三维频谱", "tags": ["三维", "3d", "频谱", "瀑布", "光谱", "多曲线", "切片"], "schema": "x_multi", "is3d": True},
    {"id": "roc", "name": "ROC 评估曲线", "cat": "预测评估", "tags": ["roc", "auc", "二分类", "分类评估", "灵敏度", "特异度"], "schema": "x_multi"},
    {"id": "waveform", "name": "信号 / 门控微图", "cat": "信号与时序", "tags": ["波形", "信号", "门限", "阈值", "触发", "时序"], "schema": "x_multi"},
    {"id": "circular_bar", "name": "270° 环状条形对比", "cat": "比较排序", "tags": ["环状", "环形", "径向", "排名", "对比", "条形"], "schema": "cat_val"},
    {"id": "rose_chart", "name": "南丁格尔玫瑰图", "cat": "比较排序", "tags": ["玫瑰", "南丁格尔", "极坐标", "环形", "占比", "对比"], "schema": "cat_val"},
    {"id": "ternary", "name": "三元相图", "cat": "组成占比", "tags": ["三元", "三相", "配比", "比例", "组分", "三角"], "schema": "ternary"},
    {"id": "alluvial_bar", "name": "流动趋势百分比堆叠图", "cat": "组成占比", "tags": ["流动", "冲积", "百分比", "堆叠", "组成", "占比", "趋势"], "schema": "cat_multi"},
    {"id": "venn_3set", "name": "三集合定量交集韦恩图", "cat": "网络与集合", "tags": ["韦恩", "venn", "交集", "集合", "重叠"], "schema": "cat_val"},
    {"id": "pie", "name": "标准比例饼图", "cat": "组成占比", "tags": ["饼图", "占比", "比例", "构成"], "schema": "cat_val", "isPie": True},
    {"id": "pie_donut", "name": "学术圆环图", "cat": "组成占比", "tags": ["圆环", "环形", "占比", "预算", "分配"], "schema": "cat_val", "isPie": True},
    {"id": "scatter", "name": "散点线性拟合", "cat": "相关性与回归", "tags": ["散点", "回归", "线性", "r2", "拟合"], "schema": "xy_group"},
    {"id": "bubble", "name": "三维度气泡图", "cat": "比较排序", "tags": ["气泡", "三维度", "延迟", "精度", "参数量"], "schema": "xyz"},
    {"id": "bar_err", "name": "误差棒柱状图", "cat": "比较排序", "tags": ["柱状", "误差棒", "消融", "对比", "显著性", "均值"], "schema": "cat_multi"},
    {"id": "hbar", "name": "水平排序条形图", "cat": "比较排序", "tags": ["条形", "排序", "排名", "耗时", "对比"], "schema": "cat_val"},
    {"id": "hbar_lolli", "name": "学术棒棒糖图", "cat": "比较排序", "tags": ["棒棒糖", "排序", "排名", "评分"], "schema": "cat_val"},
    {"id": "dual_axis", "name": "双 Y 轴柱状折线时序", "cat": "趋势与时序", "tags": ["双y轴", "双轴", "时序", "时间序列", "充放", "功率", "趋势", "柱状折线"], "schema": "cat_multi"},
    {"id": "line_band", "name": "置信带折线图", "cat": "趋势与时序", "tags": ["折线", "置信带", "收敛", "训练", "epoch", "趋势", "误差"], "schema": "x_multi"},
    {"id": "area", "name": "平滑面积趋势图", "cat": "趋势与时序", "tags": ["面积", "趋势", "时序", "能耗", "发电"], "schema": "x_multi"},
    {"id": "area_stack", "name": "堆叠面积图", "cat": "趋势与时序", "tags": ["堆叠面积", "构成", "演进", "趋势"], "schema": "x_multi"},
    {"id": "waterfall", "name": "瀑布增减分析图", "cat": "增减与筛选", "tags": ["瀑布", "增益", "增减", "消融", "分解"], "schema": "cat_signed"},
    {"id": "funnel", "name": "漏斗筛选转化图", "cat": "增减与筛选", "tags": ["漏斗", "筛选", "转化", "队列", "收敛"], "schema": "cat_val"},
]


def _is_num(s: str) -> bool:
    try:
        float(str(s).strip())
        return True
    except (ValueError, TypeError):
        return False


def profile_dataset_csv(csv_text: str) -> Dict[str, Any]:
    """ModelViz prepare_dataset_context equivalent: factual schema inspection without hallucination."""
    raw = str(csv_text or "").strip()
    if not raw:
        return {"ok": False, "rows": 0, "cols": 0, "columns": [], "summary": "尚未粘贴或导入数据"}
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if len(lines) < 2:
        return {"ok": False, "rows": 0, "cols": 0, "columns": [], "summary": "至少需要表头与 1 行数据"}
    delim = "\t" if ("\t" in lines[0] and "," not in lines[0]) else ","
    parsed = list(csv.reader(lines, delimiter=delim))
    headers = [c.strip() for c in parsed[0]]
    rows = [[c.strip() for c in r] for r in parsed[1:] if any(c.strip() for c in r)]
    nc = len(headers)
    nr = len(rows)

    col_types: List[str] = []
    has_neg = False
    for c in range(nc):
        vals = [r[c] for r in rows if c < len(r) and r[c] != ""]
        num_cnt = sum(1 for v in vals if _is_num(v))
        if vals and num_cnt / len(vals) >= 0.85:
            col_types.append("numeric")
            if any(float(v) < 0 for v in vals if _is_num(v)):
                has_neg = True
        else:
            col_types.append("categorical")

    num_cols = [headers[i] for i, t in enumerate(col_types) if t == "numeric"]
    cat_cols = [headers[i] for i, t in enumerate(col_types) if t == "categorical"]
    is_square_matrix = (
        nr >= 3 and nc >= 4 and col_types[0] == "categorical"
        and all(t == "numeric" for t in col_types[1:]) and nc - 1 >= nr
    )
    is_ternary = (
        len(num_cols) >= 3 and col_types[0] == "numeric" and col_types[1] == "numeric" and col_types[2] == "numeric"
        and not has_neg and nr >= 4
        and all(abs(sum(float(r[i]) for i in range(3)) - 100.0) <= 5.0 or abs(sum(float(r[i]) for i in range(3)) - 1.0) <= 0.1 for r in rows[:5] if len(r) >= 3 and all(_is_num(r[i]) for i in range(3)))
    )

    return {
        "ok": True, "rows": nr, "cols": nc, "columns": headers,
        "colTypes": col_types, "numCols": num_cols, "catCols": cat_cols,
        "hasNegative": has_neg, "isSquareMatrix": is_square_matrix, "isTernary": is_ternary,
        "summary": f"{nr} 行 × {nc} 列（数值列 {len(num_cols)} 个，分类/标签列 {len(cat_cols)} 个）",
    }


def _extract_negatives(goal: str) -> List[str]:
    negs: List[str] = []
    for m in re.finditer(r"(?:不要|别用|不用|排除|拒绝)([^\s，,。；;、]{1,8})", goal):
        negs.append(m.group(1).strip().lower())
    return negs


def recommend_charts(goal_text: str, csv_text: str = "", top_k: int = 4) -> Dict[str, Any]:
    """ModelViz-style weighted intent + real-dataset schema recommender with hard negative exclusions."""
    goal = str(goal_text or "").strip().lower()
    negs = _extract_negatives(goal)
    prof = profile_dataset_csv(csv_text) if csv_text.strip() else {"ok": False}

    scored: List[Tuple[float, Dict[str, Any], List[str]]] = []
    for item in CHART_INDEX:
        hay = (item["name"] + " " + item["cat"] + " " + " ".join(item["tags"])).lower()
        # Hard negative exclusion (ModelViz rule)
        blocked = False
        for ng in negs:
            if ng in hay or (ng in ("三维", "3d", "立体") and item.get("is3d")) or (ng in ("饼图", "圆环") and item.get("isPie")):
                blocked = True
                break
        if blocked:
            continue

        score = 0.0
        reasons: List[str] = []
        # 1. Intent / keyword match
        if goal:
            hits = [t for t in item["tags"] if t in goal]
            if item["name"].lower() in goal or item["id"] in goal:
                score += 0.65
                reasons.append("直接命中目标图型")
            if hits:
                score += min(0.55, 0.24 * len(hits))
                reasons.append("匹配意图：" + "、".join(hits[:3]))

        # 2. Dataset schema compatibility boost
        if prof.get("ok"):
            sch = item["schema"]
            nc, nr = prof["cols"], prof["rows"]
            n_num, n_cat = len(prof["numCols"]), len(prof["catCols"])
            ct = prof["colTypes"]
            if prof["isTernary"] and sch == "ternary":
                score += 0.62
                reasons.append("前 3 列占比之和恒定，天然契合三元相图")
            elif prof["isSquareMatrix"] and sch == "matrix":
                score += 0.55
                reasons.append(f"检测到 {nr}×{nc - 1} 矩阵结构")
            elif nc >= 3 and ct[0] == "numeric" and ct[1] == "numeric" and ct[2] == "categorical" and sch == "xy_group":
                score += 0.48
                reasons.append("双数值 + 分组列结构，适合带边际分布/置信椭圆展示")
            elif nc == 3 and all(t == "numeric" for t in ct[:3]) and sch == "xyz":
                score += 0.45
                reasons.append("三数值列 (X, Y, Z) 契合响应面或气泡图")
            elif n_cat == 0 and n_num >= 3 and nr >= 6 and sch == "multi_num":
                score += 0.46
                reasons.append(f"{n_num} 组并行样本，适合云雨/山脊/矩阵分布对比")
            elif n_cat == 0 and n_num == 1 and sch == "single_num":
                score += 0.50
                reasons.append("单数值分布样本")
            elif nc == 2 and ct[0] == "categorical" and ct[1] == "numeric":
                if prof["hasNegative"] and sch == "cat_signed":
                    score += 0.50
                    reasons.append("含正负双向数值")
                elif not prof["hasNegative"] and sch == "cat_val":
                    score += 0.36
                    reasons.append("类别 + 数值结构")
            elif nc >= 3 and ct[0] == "categorical" and all(t == "numeric" for t in ct[1:]) and sch == "cat_multi":
                if prof["hasNegative"] and item["id"] == "dual_axis":
                    score += 0.52
                    reasons.append("含正负柱值与第二指标列，契合双 Y 轴时序")
                else:
                    score += 0.34
                    reasons.append("多指标分组结构")
            elif nc >= 2 and ct[0] == "numeric" and all(t == "numeric" for t in ct[1:]) and sch == "x_multi":
                score += 0.32
                reasons.append("自变量 + 多系列数值曲线")

        # Gentle preference for high-information ModelViz compound charts when scores tie
        if item["id"] in ("marginal_scatter", "raincloud", "mantel_corr", "ridgeline", "dual_axis", "taylor", "pcoa_ellipse", "contour_2d"):
            score += 0.04
        if score > 0.05:
            scored.append((score, item, reasons or [f"适合{item['cat']}场景"]))

    scored.sort(key=lambda t: t[0], reverse=True)
    recs = [
        {"id": it["id"], "name": it["name"], "category": it["cat"], "score": round(sc, 2), "reason": "；".join(rs)}
        for sc, it, rs in scored[:max(1, min(6, top_k))]
    ]
    return {"ok": True, "profile": prof, "excluded": negs, "recommendations": recs}


def _read_xlsx_stdlib(raw_bytes: bytes, sheet_name: str = "") -> Tuple[List[str], List[List[str]], List[str]]:
    """Zero-dependency fallback XLSX reader using stdlib zipfile + XML."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        names = zf.namelist()
        shared: List[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            ns = {"s": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
            for si in root.findall(".//s:si" if ns else ".//si", ns):
                txt = "".join(t.text or "" for t in si.findall(".//s:t" if ns else ".//t", ns))
                shared.append(txt)
        sheets = sorted([n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")])
        if not sheets:
            raise ValueError("Excel 文件中未找到有效工作表")
        target = sheets[0]
        sheet_labels = [pathlib.Path(s).stem for s in sheets]
        if sheet_name and sheet_name in sheet_labels:
            target = sheets[sheet_labels.index(sheet_name)]
        sroot = ET.fromstring(zf.read(target))
        ns = {"s": sroot.tag.split("}")[0].strip("{")} if "}" in sroot.tag else {}
        grid: List[List[str]] = []
        for row_el in sroot.findall(".//s:sheetData/s:row" if ns else ".//sheetData/row", ns):
            row_vals: List[str] = []
            for c_el in row_el.findall("s:c" if ns else "c", ns):
                ctype = c_el.attrib.get("t", "")
                v_el = c_el.find("s:v" if ns else "v", ns)
                is_el = c_el.find("s:is/s:t" if ns else "is/t", ns)
                if ctype == "s" and v_el is not None and v_el.text:
                    idx = int(v_el.text)
                    row_vals.append(shared[idx] if 0 <= idx < len(shared) else "")
                elif is_el is not None and is_el.text:
                    row_vals.append(is_el.text)
                elif v_el is not None and v_el.text is not None:
                    row_vals.append(v_el.text)
                else:
                    row_vals.append("")
            if any(v.strip() for v in row_vals):
                grid.append(row_vals)
        if len(grid) < 2:
            raise ValueError("工作表数据不足两行")
        return grid[0], grid[1:], sheet_labels


def import_tabular_file(file_name: str, raw_bytes: bytes, sheet_name: str = "") -> Dict[str, Any]:
    """Import CSV, TSV, or XLSX file bytes into clean CSV text + dataset profile + smart recommendations."""
    ext = pathlib.Path(file_name or "").suffix.lower()
    sheets: List[str] = []
    if ext in (".xlsx", ".xlsm"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
            sheets = list(wb.sheetnames)
            ws = wb[sheet_name] if (sheet_name and sheet_name in sheets) else wb[sheets[0]]
            all_rows = [[("" if v is None else str(v).strip()) for v in row] for row in ws.iter_rows(values_only=True)]
            all_rows = [r for r in all_rows if any(r)]
            wb.close()
            if len(all_rows) < 2:
                return {"ok": False, "error": "工作表数据不足两行"}
            headers, body = all_rows[0], all_rows[1:201]
        except ImportError:
            headers, body, sheets = _read_xlsx_stdlib(raw_bytes, sheet_name)
            body = body[:200]
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(headers)
        for r in body:
            writer.writerow(r[:len(headers)])
        csv_text = buf.getvalue().strip()
    elif ext in (".csv", ".tsv", ".txt"):
        text = None
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError as exc:
                LOGGER.debug("CSV decode fallback (%s): %s", enc, exc)
                continue
        if text is None:
            return {"ok": False, "error": "无法识别文本编码，请另存为 UTF-8 CSV"}
        lines = [ln for ln in text.splitlines() if ln.strip()][:201]
        csv_text = "\n".join(lines)
    else:
        return {"ok": False, "error": f"暂不支持 {ext or '未知'} 格式，请上传 .csv、.tsv 或 .xlsx 文件"}

    rec = recommend_charts("", csv_text, top_k=4)
    return {"ok": True, "fileName": file_name, "sheets": sheets, "csvData": csv_text, "profile": rec["profile"], "recommendations": rec["recommendations"]}


def generate_reproducible_python(spec: Dict[str, Any]) -> str:
    """Generate a self-contained reproducible Python script for thesis/competition appendices."""
    clean_spec = {
        "chartType": spec.get("chartType", "marginal_scatter"),
        "variant": spec.get("variant", "classic"),
        "palette": spec.get("palette", "npg"),
        "title": spec.get("title", ""),
        "xlabel": spec.get("xlabel", ""),
        "ylabel": spec.get("ylabel", ""),
        "width": spec.get("width", 340),
        "height": spec.get("height", 280),
        "cleanSpines": bool(spec.get("cleanSpines", True)),
        "showGrid": bool(spec.get("showGrid", True)),
        "showLegend": bool(spec.get("showLegend", True)),
        "showSig": bool(spec.get("showSig", True)),
        "transparent": bool(spec.get("transparent", False)),
        "csvData": spec.get("csvData", ""),
    }
    spec_json = json.dumps(clean_spec, ensure_ascii=False, indent=2)
    return (
        '"""可复现科研图表脚本（由 SciFigureStudio 自动导出，兼容 600 DPI 出版标准）"""\n'
        "from pathlib import Path\n"
        "import sys\n\n"
        "# 若在仓库外运行，可将下方路径指向 科研配图人机协同工作台/app 目录\n"
        "APP_DIR = Path(__file__).resolve().parent / 'app'\n"
        "if APP_DIR.exists() and str(APP_DIR) not in sys.path:\n"
        "    sys.path.insert(0, str(APP_DIR))\n\n"
        "from chart_renderer import render_chart_svg\n\n"
        f"CHART_SPEC = {spec_json}\n\n"
        "if __name__ == '__main__':\n"
        "    res = render_chart_svg(CHART_SPEC)\n"
        "    if not res.get('ok'):\n"
        "        raise SystemExit(f\"渲染失败: {res.get('error')}\")\n"
        "    out_svg = Path(f\"{CHART_SPEC['chartType']}_repro.svg\")\n"
        "    out_svg.write_text(res['svg'], encoding='utf-8')\n"
        "    print(f'已输出纯矢量科研图: {out_svg.resolve()} (warnings={len(res.get(\"warnings\", []))})')\n"
    )


def inspect_exported_png(image_path: pathlib.Path) -> Dict[str, Any]:
    """ModelViz inspect_generated_image guard: verify readability, size, pixel variance & blank risk."""
    from PIL import Image

    if not image_path.exists():
        return {"ok": False, "blankRisk": True, "issues": ["输出图片不存在"]}
    with Image.open(image_path) as im:
        im.load()
        w, h = im.size
        arr = np.asarray(im.convert("RGBA"))
    rgb = arr[..., :3].astype(float)
    alpha = arr[..., 3].astype(float)
    var = float(np.var(rgb))
    white_ratio = float(np.mean(np.all(rgb > 245, axis=2)))
    alpha_mean = float(np.mean(alpha))
    blank = var < 5.0 or white_ratio > 0.985 or alpha_mean < 5.0
    issues: List[str] = []
    if w < 300 or h < 200:
        issues.append(f"导出分辨率偏小 ({w}x{h})")
    if blank:
        issues.append(f"疑似空白图 (方差={var:.1f}, 白底占比={white_ratio * 100:.1f}%)")
    return {"ok": not blank, "width": w, "height": h, "variance": round(var, 2), "whiteRatio": round(white_ratio, 4), "blankRisk": blank, "issues": issues}
