"""ModelViz-inspired Smart Chart Recommender (120-Preset Catalog Single Source of Truth),
CSV/Excel Importer, Reproducible Python Code Exporter & PNG Quality Guard.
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
CATALOG_PATH = pathlib.Path(__file__).resolve().parent / "web" / "assets" / "charts_catalog.json"

_CACHE_MTIME: float = -1.0
_CACHE_INDEX: List[Dict[str, Any]] = []

_FALLBACK_INDEX: List[Dict[str, Any]] = [
    {"id": "marginal_scatter", "chartType": "marginal_scatter", "name": "边际密度回归散点", "cat": "顶刊复合与聚类", "tags": ["相关", "回归", "散点", "边际"], "schema": "xy_group"},
    {"id": "pareto_2d", "chartType": "pareto_2d", "name": "帕累托最优前沿 + 膝点", "cat": "国赛优化决策", "tags": ["帕累托", "多目标", "优化", "膝点"], "schema": "xy_group"},
    {"id": "raincloud", "chartType": "raincloud", "name": "云雨秩和检验图", "cat": "分布与云雨山脊", "tags": ["分布", "显著性", "云雨", "对比"], "schema": "multi_num"},
    {"id": "bar_err", "chartType": "bar_err", "name": "误差棒柱状图", "cat": "比较排序与消融", "tags": ["柱状", "误差棒", "消融", "对比"], "schema": "cat_multi"},
]

_BOOST_HIGH_INFO = {
    "marginal_scatter", "raincloud", "mantel_corr", "ridgeline", "dual_axis", "taylor",
    "pcoa_ellipse", "contour_2d", "pareto_2d", "tornado_sens", "sankey_flow", "mc_fan",
    "feasible_region", "phase_portrait", "loss_dual_panel", "topsis_rank",
    "spec_fading_3d", "spec_padp_heatmap", "spec_geo_ellipsoid", "spec_svm_boundary",
}


def load_chart_index() -> List[Dict[str, Any]]:
    """Load the 120-preset index directly from app/web/assets/charts_catalog.json (single source of truth)."""
    global _CACHE_MTIME, _CACHE_INDEX
    if not CATALOG_PATH.exists():
        LOGGER.warning("Chart catalog JSON not found at %s; using fallback index.", CATALOG_PATH)
        return list(_FALLBACK_INDEX)
    try:
        mt = CATALOG_PATH.stat().st_mtime
        if _CACHE_INDEX and mt == _CACHE_MTIME:
            return _CACHE_INDEX
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        cat_names = {c["id"]: c["name"] for c in (raw.get("categories") or []) if isinstance(c, dict)}
        out: List[Dict[str, Any]] = []
        for p in raw.get("presets") or []:
            if not isinstance(p, dict) or not p.get("id"):
                continue
            out.append({
                "id": str(p["id"]),
                "chartType": str(p.get("chartType") or p["id"]),
                "variant": str(p.get("variant") or "classic"),
                "name": str(p.get("name") or p["id"]),
                "tag": str(p.get("tag") or ""),
                "cat": cat_names.get(str(p.get("cat") or ""), str(p.get("cat") or "综合科研")),
                "tags": [str(t).lower() for t in (p.get("tags") or [])],
                "schema": str(p.get("schema") or "cat_multi"),
                "is3d": bool(p.get("is3d", False)),
                "isPie": bool(p.get("isPie", False)),
            })
        if out:
            _CACHE_INDEX = out
            _CACHE_MTIME = mt
            return _CACHE_INDEX
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        LOGGER.warning("Failed to parse %s (%s); using fallback index.", CATALOG_PATH, exc)
    return list(_FALLBACK_INDEX)


def _is_num(s: str) -> bool:
    try:
        float(str(s).strip())
        return True
    except (ValueError, TypeError):
        return False


def profile_dataset_csv(csv_text: str) -> Dict[str, Any]:
    """Factual CSV/TSV schema inspection without column hallucination."""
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
    nc, nr = len(headers), len(rows)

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
    is_edge_list = (
        nc >= 3 and col_types[0] == "categorical" and col_types[1] == "categorical" and col_types[2] == "numeric"
        and any(k in (headers[0] + headers[1]).lower() for k in ("源", "来源", "目标", "去向", "src", "from", "to", "node"))
    )
    is_hier_cat = (
        nc == 3 and col_types[0] == "categorical" and col_types[1] == "categorical" and col_types[2] == "numeric"
        and not is_edge_list
    )
    is_ternary = (
        len(num_cols) >= 3 and all(t == "numeric" for t in col_types[:3]) and not has_neg and nr >= 4
        and all(
            abs(sum(float(r[i]) for i in range(3)) - 100.0) <= 5.0 or abs(sum(float(r[i]) for i in range(3)) - 1.0) <= 0.1
            for r in rows[:5] if len(r) >= 3 and all(_is_num(r[i]) for i in range(3))
        )
    )

    return {
        "ok": True, "rows": nr, "cols": nc, "columns": headers,
        "colTypes": col_types, "numCols": num_cols, "catCols": cat_cols,
        "hasNegative": has_neg, "isSquareMatrix": is_square_matrix,
        "isTernary": is_ternary, "isEdgeList": is_edge_list, "isHierCat": is_hier_cat,
        "summary": f"{nr} 行 × {nc} 列（数值列 {len(num_cols)} 个，分类/标签列 {len(cat_cols)} 个）",
    }


def _extract_negatives(goal: str) -> List[str]:
    negs: List[str] = []
    for m in re.finditer(r"(?:不要|别用|不用|排除|拒绝)([^\s，,。；;、]{1,8})", goal):
        negs.append(m.group(1).strip().lower())
    return negs


def recommend_charts(goal_text: str, csv_text: str = "", top_k: int = 4) -> Dict[str, Any]:
    """Weighted intent + dataset-schema recommender across all 120 presets with hard negative exclusions."""
    goal = str(goal_text or "").strip().lower()
    negs = _extract_negatives(goal)
    prof = profile_dataset_csv(csv_text) if csv_text.strip() else {"ok": False}
    chart_index = load_chart_index()

    scored: List[Tuple[float, Dict[str, Any], List[str]]] = []
    for item in chart_index:
        hay = (item["name"] + " " + item["cat"] + " " + item.get("tag", "") + " " + " ".join(item["tags"])).lower()
        blocked = False
        for ng in negs:
            if ng in hay or (ng in ("三维", "3d", "立体") and item.get("is3d")) or (ng in ("饼图", "圆环", "旭日") and item.get("isPie")):
                blocked = True
                break
        if blocked:
            continue

        score = 0.0
        reasons: List[str] = []
        if goal:
            hits = [t for t in item["tags"] if t and t in goal]
            if item["name"].lower() in goal or item["id"] in goal or item["chartType"] in goal:
                score += 0.70
                reasons.append("直接命中目标图型")
            if hits:
                score += min(0.62, 0.25 * len(hits))
                reasons.append("匹配意图：" + "、".join(hits[:3]))
            elif item["cat"].lower() in goal:
                score += 0.28
                reasons.append(f"匹配分类：{item['cat']}")

        if prof.get("ok"):
            sch = item["schema"]
            nc, nr = prof["cols"], prof["rows"]
            n_num, n_cat = len(prof["numCols"]), len(prof["catCols"])
            ct = prof["colTypes"]
            if prof["isTernary"] and sch == "ternary":
                score += 0.62; reasons.append("前 3 列占比之和恒定，契合三元相图")
            elif prof["isEdgeList"] and sch == "edge_list":
                score += 0.60; reasons.append("检测到源-目标-权重流向/连边结构")
            elif prof["isHierCat"] and sch == "hier_cat":
                score += 0.56; reasons.append("检测到双层级分类+数值结构")
            elif prof["isSquareMatrix"] and sch == "matrix":
                score += 0.55; reasons.append(f"检测到 {nr}×{nc - 1} 矩阵结构")
            elif nc >= 3 and ct[0] == "numeric" and ct[1] == "numeric" and ct[2] == "categorical" and sch == "xy_group":
                score += 0.48; reasons.append("双数值 + 分组列，契合边际回归/帕累托/置信椭圆")
            elif nc == 3 and all(t == "numeric" for t in ct[:3]) and sch == "xyz":
                score += 0.45; reasons.append("三数值列 (X, Y, Z) 契合响应面或三维气泡")
            elif n_cat == 0 and n_num >= 3 and nr >= 6 and sch == "multi_num":
                score += 0.46; reasons.append(f"{n_num} 组并行样本，适合云雨/山脊/ECDF/矩阵分布对比")
            elif n_cat == 0 and n_num == 1 and sch == "single_num":
                score += 0.50; reasons.append("单数值分布样本，适合直方 KDE 或正态 Q-Q 诊断")
            elif nc == 2 and ct[0] == "categorical" and ct[1] == "numeric":
                if prof["hasNegative"] and sch == "cat_signed":
                    score += 0.50; reasons.append("含正负双向数值，适合发散条形或瀑布分解")
                elif not prof["hasNegative"] and sch == "cat_val":
                    score += 0.36; reasons.append("类别 + 数值排序结构")
            elif nc >= 3 and ct[0] == "categorical" and all(t == "numeric" for t in ct[1:]) and sch == "cat_multi":
                if prof["hasNegative"] and item["chartType"] in ("dual_axis", "tornado_sens"):
                    score += 0.52; reasons.append("含正负多指标列，契合双 Y 轴或龙卷风敏感性")
                else:
                    score += 0.34; reasons.append("多指标分组/对比结构")
            elif nc >= 2 and ct[0] == "numeric" and all(t == "numeric" for t in ct[1:]) and sch == "x_multi":
                score += 0.33; reasons.append("自变量 + 多系列数值曲线")

        if item["id"] in _BOOST_HIGH_INFO:
            score += 0.04
        if score > 0.05:
            scored.append((score, item, reasons or [f"适合{item['cat']}场景"]))

    scored.sort(key=lambda t: t[0], reverse=True)
    limit = max(1, min(6, top_k))
    recs: List[Dict[str, Any]] = []
    seen_types: set = set()
    for sc, it, rs in scored:
        ct = it["chartType"]
        # Favor diverse chart engines unless we still need to fill top_k
        if ct in seen_types and len(scored) > limit * 2:
            continue
        seen_types.add(ct)
        recs.append({"id": it["id"], "name": it["name"], "category": it["cat"], "score": round(sc, 2), "reason": "；".join(rs)})
        if len(recs) >= limit:
            break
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
                shared.append("".join(t.text or "" for t in si.findall(".//s:t" if ns else ".//t", ns)))
        sheets = sorted([n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")])
        if not sheets:
            raise ValueError("Excel 文件中未找到有效工作表")
        sheet_labels = [pathlib.Path(s).stem for s in sheets]
        target = sheets[sheet_labels.index(sheet_name)] if (sheet_name and sheet_name in sheet_labels) else sheets[0]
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
    """Import CSV, TSV, or XLSX bytes into clean CSV text + profile + smart recommendations."""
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
        if text is None:
            return {"ok": False, "error": "无法识别文本编码，请另存为 UTF-8 CSV"}
        csv_text = "\n".join([ln for ln in text.splitlines() if ln.strip()][:201])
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
        "borderless": bool(spec.get("borderless", False)),
        "csvData": spec.get("csvData", ""),
    }
    spec_json = json.dumps(clean_spec, ensure_ascii=False, indent=2)
    return (
        '"""可复现科研图表脚本（由 SciFigureStudio 自动导出，兼容 120 套科研与数模纯矢量引擎）"""\n'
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
        "    out_svg = Path(f\"{CHART_SPEC['chartType']}_{CHART_SPEC.get('variant', 'classic')}_repro.svg\")\n"
        "    out_svg.write_text(res['svg'], encoding='utf-8')\n"
        "    print(f'已输出纯矢量科研图: {out_svg.resolve()} (warnings={len(res.get(\"warnings\", []))})')\n"
    )


def inspect_exported_png(image_path: pathlib.Path) -> Dict[str, Any]:
    """Verify exported PNG readability, dimensions, pixel variance & near-blank risk."""
    from PIL import Image

    if not image_path.exists():
        return {"ok": False, "blankRisk": True, "issues": ["输出图片不存在"]}
    with Image.open(image_path) as im:
        im.load()
        w, h = im.size
        arr = np.asarray(im.convert("RGBA"))
    rgb = arr[..., :3].astype(float)
    var = float(np.var(rgb))
    white_ratio = float(np.mean(np.all(rgb > 245, axis=2)))
    alpha_mean = float(np.mean(arr[..., 3].astype(float)))
    blank = var < 5.0 or white_ratio > 0.985 or alpha_mean < 5.0
    issues: List[str] = []
    if w < 300 or h < 200:
        issues.append(f"导出分辨率偏小 ({w}x{h})")
    if blank:
        issues.append(f"疑似空白图 (方差={var:.1f}, 白底占比={white_ratio * 100:.1f}%)")
    return {"ok": not blank, "width": w, "height": h, "variance": round(var, 2), "whiteRatio": round(white_ratio, 4), "blankRisk": blank, "issues": issues}
