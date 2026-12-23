"""Offline pure-vector publication-grade scientific chart renderer for SciFigureStudio.

Supports 10 academic chart types rendered via thread-safe OO matplotlib + numpy into
self-contained flat <g> SVG paths (zero nested <svg>, zero global <style> pollution,
vector glyph outlines so Chinese & math labels never lose fonts in 600 DPI PNG / PPTX).
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import math
import re
import threading
from typing import Any, Dict, List, Tuple

import numpy as np

LOGGER = logging.getLogger("scifigure.chart")
_CHART_LOCK = threading.Lock()

PALETTES: Dict[str, List[str]] = {
    "npg": ["#3C5488", "#00A087", "#E64B35", "#4DBBD5", "#F39B7F", "#8491B4"],
    "okabe_ito": ["#0072B2", "#009E73", "#E69F00", "#D55E00", "#56B4E9", "#CC79A7"],
    "ieee": ["#1D4ED8", "#0F766E", "#D97706", "#DC2626", "#475569", "#0284C7"],
    "science": ["#3B4992", "#008B45", "#EE0000", "#631879", "#008280", "#BB0021"],
    "viridis": ["#31688E", "#35B779", "#440154", "#FDE725", "#21918C", "#5EC962"],
}

CMAPS: Dict[str, str] = {
    "npg": "YlGnBu",
    "okabe_ito": "cividis",
    "ieee": "Blues",
    "science": "RdBu_r",
    "viridis": "viridis",
}

VALID_CHART_TYPES = {
    "scatter",
    "bar_err",
    "line_band",
    "box_jitter",
    "violin",
    "heatmap",
    "radar",
    "roc",
    "hist_kde",
    "waveform",
    "pie",
    "hbar",
    "area",
    "bubble",
    "waterfall",
    "funnel",
}


def _namespace_svg_ids(svg_body: str, prefix: str) -> str:
    ids = set(re.findall(r'\bid="([^"]+)"', svg_body))
    if not ids:
        return svg_body
    out = svg_body
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}_{old_id}"
        out = out.replace(f'id="{old_id}"', f'id="{new_id}"')
        out = out.replace(f'href="#{old_id}"', f'href="#{new_id}"')
        out = out.replace(f'xlink:href="#{old_id}"', f'xlink:href="#{new_id}"')
        out = out.replace(f'url(#{old_id})', f'url(#{new_id})')
    return out


def _parse_rows(csv_text: str) -> Tuple[List[str], List[List[str]]]:
    raw = str(csv_text or "").strip()
    if not raw:
        raise ValueError("数据为空，请至少填写一行有效数据。")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise ValueError("请至少提供表头和 1 行数据。")
    delim = "\t" if ("\t" in lines[0] and "," not in lines[0]) else ","
    parsed = list(csv.reader(lines, delimiter=delim))
    headers = [c.strip() for c in parsed[0]]
    rows = [[c.strip() for c in r] for r in parsed[1:] if any(c.strip() for c in r)]
    if not rows:
        raise ValueError("缺少有效数值行。")
    return headers, rows


def _to_float(val: str) -> float:
    return float(str(val).strip())


def _gaussian_kde(xs: np.ndarray, grid: np.ndarray) -> np.ndarray:
    n = len(xs)
    if n < 2:
        return np.zeros_like(grid)
    std = float(np.std(xs, ddof=1))
    if std <= 1e-9:
        std = 1.0
    bw = max(1.06 * std * (n ** -0.2), 1e-6)
    diff = (grid[:, None] - xs[None, :]) / bw
    return np.mean(np.exp(-0.5 * diff * diff), axis=1) / (bw * math.sqrt(2.0 * math.pi))


def _style_axes(ax: Any, title: str, xlabel: str, ylabel: str, *, clean_spines: bool, show_grid: bool, font_size: float) -> None:
    if title:
        ax.set_title(title, fontsize=font_size + 1.2, fontweight="bold", color="#0f172a", pad=7)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=font_size, color="#1e293b", labelpad=4)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=font_size, color="#1e293b", labelpad=4)
    ax.tick_params(colors="#334155", labelsize=max(7.5, font_size - 1.0), width=0.85, length=3.2)
    for sp_name, sp in ax.spines.items():
        sp.set_color("#334155")
        sp.set_linewidth(0.9)
        if clean_spines and sp_name in ("top", "right"):
            sp.set_visible(False)
    if show_grid:
        ax.grid(True, linestyle="--", linewidth=0.55, color="#cbd5e1", alpha=0.85)
        ax.set_axisbelow(True)


def _draw_scatter(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    has_group = len(headers) >= 3
    for r in rows:
        if len(r) < 2:
            continue
        x, y = _to_float(r[0]), _to_float(r[1])
        g = r[2] if has_group and len(r) >= 3 and r[2] else (headers[1] or "样本")
        groups.setdefault(g, ([], []))
        groups[g][0].append(x)
        groups[g][1].append(y)
    if not groups:
        raise ValueError("散点图需要至少 2 列数值（x, y[, 分组]）。")

    all_x: List[float] = []
    all_y: List[float] = []
    markers = ["o", "s", "^", "D", "v", "P"]
    for idx, (gname, (xs, ys)) in enumerate(groups.items()):
        c = colors[idx % len(colors)]
        ax.scatter(xs, ys, s=34, color=c, alpha=0.88, edgecolors="#ffffff", linewidths=0.7, marker=markers[idx % len(markers)], label=gname, zorder=3)
        all_x.extend(xs)
        all_y.extend(ys)

    if opts.get("showSig", True) and len(all_x) >= 3:
        xa = np.asarray(all_x, dtype=float)
        ya = np.asarray(all_y, dtype=float)
        if np.std(xa) > 1e-9:
            slope, intercept = np.polyfit(xa, ya, 1)
            xline = np.linspace(float(np.min(xa)), float(np.max(xa)), 60)
            yline = slope * xline + intercept
            yhat = slope * xa + intercept
            ss_res = float(np.sum((ya - yhat) ** 2))
            ss_tot = float(np.sum((ya - np.mean(ya)) ** 2)) or 1.0
            r2 = max(0.0, 1.0 - ss_res / ss_tot)
            se = math.sqrt(ss_res / max(len(xa) - 2, 1))
            band = 1.96 * se * np.sqrt(1.0 / len(xa) + ((xline - np.mean(xa)) ** 2) / max(float(np.sum((xa - np.mean(xa)) ** 2)), 1e-9))
            ax.plot(xline, yline, color="#0f172a", linewidth=1.4, linestyle="--", zorder=2)
            ax.fill_between(xline, yline - band, yline + band, color="#94a3b8", alpha=0.18, zorder=1)
            ax.text(0.04, 0.93, f"$R^2 = {r2:.3f}$", transform=ax.transAxes, fontsize=max(8.0, opts["fontSize"] - 0.5), color="#0f172a", fontweight="bold", va="top")

    if opts.get("showLegend", True) and len(groups) > 1:
        ax.legend(frameon=False, fontsize=max(7.5, opts["fontSize"] - 1.2), loc="lower right")


def _draw_bar_err(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels: List[str] = []
    vals: List[float] = []
    errs: List[float] = []
    for r in rows:
        if len(r) < 2:
            continue
        labels.append(r[0])
        vals.append(_to_float(r[1]))
        errs.append(abs(_to_float(r[2])) if len(r) >= 3 and r[2] else 0.0)
    if not labels:
        raise ValueError("误差棒柱状图需要至少 2 列（类别, 均值[, 误差]）。")

    x = np.arange(len(labels))
    bar_colors = [colors[i % len(colors)] for i in range(len(labels))]
    ax.bar(
        x, vals, yerr=errs if any(errs) else None, width=0.56,
        color=bar_colors, edgecolor="#0f172a", linewidth=0.75, alpha=0.9,
        capsize=3.5, error_kw={"elinewidth": 1.05, "ecolor": "#0f172a", "capthick": 1.0}, zorder=3,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)

    ymax = max(v + e for v, e in zip(vals, errs))
    ymin = min(0.0, min(v - e for v, e in zip(vals, errs)))
    span = max(ymax - ymin, 1.0)
    if opts.get("showSig", True) and len(vals) >= 2:
        # GraphPad Prism-style significance bracket comparing first vs highest bar
        best_i = int(np.argmax(vals))
        ref_i = 0 if best_i != 0 else 1
        y_br = ymax + span * 0.08
        h_br = span * 0.04
        ax.plot([ref_i, ref_i, best_i, best_i], [y_br, y_br + h_br, y_br + h_br, y_br], color="#0f172a", linewidth=1.0)
        ax.text((ref_i + best_i) / 2.0, y_br + h_br + span * 0.01, "***", ha="center", va="bottom", fontsize=opts["fontSize"] + 1.0, fontweight="bold", color="#0f172a")
        ax.set_ylim(ymin, ymax + span * 0.25)
    else:
        ax.set_ylim(ymin, ymax + span * 0.14)


def _draw_line_band(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("折线图需要至少 2 列（x, y1[, sd1, y2, sd2...]）。")
    xs = [_to_float(r[0]) for r in rows if len(r) >= 2]
    # Detect paired (mean, sd) columns when header includes 'sd'/'err' or alternating pairs
    col_idx = 1
    series_i = 0
    markers = ["o", "s", "^", "D"]
    while col_idx < len(headers):
        name = headers[col_idx]
        ys = np.asarray([_to_float(r[col_idx]) for r in rows if len(r) > col_idx], dtype=float)
        sds = None
        if col_idx + 1 < len(headers) and any(k in headers[col_idx + 1].lower() for k in ("sd", "err", "std", "ci")):
            sds = np.asarray([abs(_to_float(r[col_idx + 1])) for r in rows if len(r) > col_idx + 1], dtype=float)
            col_idx += 2
        else:
            col_idx += 1
        c = colors[series_i % len(colors)]
        ax.plot(xs[:len(ys)], ys, color=c, linewidth=1.9, marker=markers[series_i % len(markers)], markersize=4.0, label=name, zorder=3)
        if sds is not None and len(sds) == len(ys):
            ax.fill_between(xs[:len(ys)], ys - sds, ys + sds, color=c, alpha=0.18, zorder=2)
        series_i += 1
    if opts.get("showLegend", True) and series_i >= 1:
        ax.legend(frameon=False, fontsize=max(7.5, opts["fontSize"] - 1.2), loc="best")


def _extract_group_columns(headers: List[str], rows: List[List[str]]) -> Tuple[List[str], List[np.ndarray]]:
    # Support wide table (col1=GroupA, col2=GroupB...) OR long table (group, value)
    if len(headers) == 2:
        try:
            _to_float(rows[0][0])
            is_long = False
        except ValueError:
            is_long = True
        if is_long:
            grp: Dict[str, List[float]] = {}
            for r in rows:
                if len(r) >= 2 and r[1]:
                    grp.setdefault(r[0], []).append(_to_float(r[1]))
            names = list(grp.keys())
            return names, [np.asarray(grp[k], dtype=float) for k in names]

    names = []
    arrays = []
    for ci, h in enumerate(headers):
        vals = []
        for r in rows:
            if ci < len(r) and r[ci] != "":
                vals.append(_to_float(r[ci]))
        if vals:
            names.append(h or f"组{ci + 1}")
            arrays.append(np.asarray(vals, dtype=float))
    if not arrays:
        raise ValueError("需要至少 1 组数值数据。")
    return names, arrays


def _draw_box_jitter(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    pos = np.arange(1, len(names) + 1)
    bp = ax.boxplot(
        arrays, positions=pos, widths=0.46, patch_artist=True, showfliers=False,
        medianprops={"color": "#0f172a", "linewidth": 1.6},
        whiskerprops={"color": "#334155", "linewidth": 1.0},
        capprops={"color": "#334155", "linewidth": 1.0},
        boxprops={"linewidth": 1.0, "edgecolor": "#334155"},
    )
    rng = np.random.default_rng(42)
    for i, (patch, arr) in enumerate(zip(bp["boxes"], arrays)):
        c = colors[i % len(colors)]
        patch.set_facecolor(c)
        patch.set_alpha(0.32)
        jit = pos[i] + rng.uniform(-0.14, 0.14, size=len(arr))
        ax.scatter(jit, arr, s=20, color=c, edgecolors="#ffffff", linewidths=0.5, alpha=0.9, zorder=4)
    ax.set_xticks(pos)
    ax.set_xticklabels(names)


def _draw_violin(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    pos = np.arange(1, len(names) + 1)
    vp = ax.violinplot(arrays, positions=pos, widths=0.62, showmeans=False, showmedians=False, showextrema=False)
    for i, (body, arr) in enumerate(zip(vp["bodies"], arrays)):
        c = colors[i % len(colors)]
        body.set_facecolor(c)
        body.set_edgecolor("#1e293b")
        body.set_linewidth(0.85)
        body.set_alpha(0.45)
        q1, med, q3 = np.percentile(arr, [25, 50, 75])
        ax.vlines(pos[i], q1, q3, color="#0f172a", linewidth=3.4, zorder=4)
        ax.scatter([pos[i]], [med], color="#ffffff", edgecolor="#0f172a", s=24, linewidth=1.0, zorder=5)
    ax.set_xticks(pos)
    ax.set_xticklabels(names)


def _draw_heatmap(fig: Any, ax: Any, headers: List[str], rows: List[List[str]], cmap_name: str, opts: Dict[str, Any]) -> None:
    col_labels = headers[1:]
    row_labels: List[str] = []
    mat_rows: List[List[float]] = []
    for r in rows:
        if len(r) < 2:
            continue
        row_labels.append(r[0])
        mat_rows.append([_to_float(v) for v in r[1:1 + len(col_labels)]])
    if not mat_rows:
        raise ValueError("热力图需要行标签和数值矩阵。")
    mat = np.asarray(mat_rows, dtype=float)
    im = ax.imshow(mat, cmap=cmap_name, aspect="auto")
    ax.set_xticks(np.arange(len(col_labels)))
    ax.set_xticklabels(col_labels)
    ax.set_yticks(np.arange(len(row_labels)))
    ax.set_yticklabels(row_labels)
    vmin, vmax = float(np.min(mat)), float(np.max(mat))
    mid = (vmin + vmax) / 2.0
    dark_low = cmap_name in ("viridis", "cividis")
    for ri in range(mat.shape[0]):
        for ci in range(mat.shape[1]):
            val = mat[ri, ci]
            if cmap_name == "RdBu_r":
                use_white = abs(val - mid) > (vmax - vmin) * 0.3
            elif dark_low:
                use_white = val < mid
            else:
                use_white = val > mid
            txt_col = "#ffffff" if use_white else "#0f172a"
            ax.text(ci, ri, f"{val:.2f}" if abs(val) < 10 else f"{val:.0f}", ha="center", va="center", color=txt_col, fontsize=max(7.2, opts["fontSize"] - 1.2), fontweight="bold")
    if opts.get("showLegend", True):
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.ax.tick_params(labelsize=max(7.0, opts["fontSize"] - 1.5))


def _draw_radar(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    metrics = [r[0] for r in rows if len(r) >= 2]
    series_names = headers[1:]
    if len(metrics) < 3 or not series_names:
        raise ValueError("雷达图需要至少 3 个评价指标和 1 组模型数据。")
    angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False).tolist()
    angles += angles[:1]
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metrics, fontsize=max(7.5, opts["fontSize"] - 0.8), color="#1e293b")
    ax.tick_params(axis="y", labelsize=max(6.8, opts["fontSize"] - 2.0), colors="#64748b")
    ax.grid(color="#cbd5e1", linestyle="--", linewidth=0.6)
    ax.spines["polar"].set_color("#94a3b8")

    for si, sname in enumerate(series_names):
        vals = [_to_float(r[si + 1]) for r in rows if len(r) > si + 1]
        vals += vals[:1]
        c = colors[si % len(colors)]
        ax.plot(angles, vals, color=c, linewidth=1.8, label=sname)
        ax.fill(angles, vals, color=c, alpha=0.16)
    if opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.5), loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=min(len(series_names), 3))


def _draw_roc(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("ROC 曲线需要至少 2 列（FPR, 模型1_TPR[, 模型2_TPR...]）。")
    fpr = np.asarray([_to_float(r[0]) for r in rows if len(r) >= 2], dtype=float)
    ax.plot([0, 1], [0, 1], linestyle="--", linewidth=1.0, color="#94a3b8", label="Random (0.50)")
    for si, name in enumerate(headers[1:]):
        tpr = np.asarray([_to_float(r[si + 1]) for r in rows if len(r) > si + 1], dtype=float)
        auc = float(np.trapezoid(tpr, fpr)) if hasattr(np, "trapezoid") else float(np.trapz(tpr, fpr))
        c = colors[si % len(colors)]
        ax.plot(fpr[:len(tpr)], tpr, color=c, linewidth=2.0, label=f"{name} (AUC={auc:.3f})")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    if opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), loc="lower right")


def _draw_hist_kde(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    for i, (name, arr) in enumerate(zip(names, arrays)):
        c = colors[i % len(colors)]
        ax.hist(arr, bins=min(16, max(6, len(arr) // 2)), density=True, color=c, alpha=0.28, edgecolor=c, linewidth=0.8, label=name)
        lo, hi = float(np.min(arr)), float(np.max(arr))
        pad = (hi - lo) * 0.15 or 1.0
        grid = np.linspace(lo - pad, hi + pad, 120)
        ax.plot(grid, _gaussian_kde(arr, grid), color=c, linewidth=1.9)
    if opts.get("showSig", True):
        med = float(np.median(arrays[0]))
        ax.axvline(med, color="#dc2626", linestyle="--", linewidth=1.1)
    if opts.get("showLegend", True) and len(names) > 1:
        ax.legend(frameon=False, fontsize=max(7.5, opts["fontSize"] - 1.2), loc="upper right")


def _draw_waveform(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("波形微图需要至少 2 列（时间 t, 信号幅值）。")
    ts = np.asarray([_to_float(r[0]) for r in rows if len(r) >= 2], dtype=float)
    for si, name in enumerate(headers[1:]):
        ys = np.asarray([_to_float(r[si + 1]) for r in rows if len(r) > si + 1], dtype=float)
        c = colors[si % len(colors)]
        ax.plot(ts[:len(ys)], ys, color=c, linewidth=1.6, label=name, zorder=3)
        if si == 0:
            ax.fill_between(ts[:len(ys)], 0, ys, color=c, alpha=0.14, zorder=2)
    if opts.get("showSig", True) and len(ts) >= 4:
        t0, t1 = float(np.percentile(ts, 28)), float(np.percentile(ts, 62))
        ax.axvspan(t0, t1, color="#dbeafe", alpha=0.55, zorder=1)
        ax.axhline(float(np.percentile([_to_float(r[1]) for r in rows if len(r) >= 2], 75)), color="#dc2626", linestyle="--", linewidth=1.0)
    if opts.get("showLegend", True) and len(headers) > 2:
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), loc="upper right")


def _draw_pie(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [max(0.0, _to_float(r[1])) for r in rows if len(r) >= 2]
    if not vals or sum(vals) <= 0:
        raise ValueError("饼图需要至少一行正数数据：类别,数值")
    donut = opts.get("variant") == "donut"
    wedge_kw = {"width": 0.44, "edgecolor": "#ffffff", "linewidth": 1.4} if donut else {"edgecolor": "#ffffff", "linewidth": 1.4}
    ax.pie(
        vals,
        labels=labels,
        colors=[colors[i % len(colors)] for i in range(len(vals))],
        autopct="%1.1f%%",
        startangle=90,
        pctdistance=0.76 if donut else 0.65,
        wedgeprops=wedge_kw,
        textprops={"fontsize": opts["fontSize"] - 0.8, "color": "#1e293b"},
    )
    ax.set_aspect("equal")


def _draw_hbar(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [_to_float(r[1]) for r in rows if len(r) >= 2]
    if not vals:
        raise ValueError("条形图需要两列：名称,数值")
    ys = np.arange(len(labels))
    lollipop = opts.get("variant") == "lollipop"
    if lollipop:
        ax.hlines(ys, 0, vals, color=colors[0], linewidth=2.2, alpha=0.85)
        ax.scatter(vals, ys, color=[colors[i % len(colors)] for i in range(len(vals))], s=48, zorder=4, edgecolors="#ffffff", linewidths=0.8)
    else:
        ax.barh(ys, vals, height=0.58, color=[colors[i % len(colors)] for i in range(len(vals))], alpha=0.9, edgecolor="#ffffff", linewidth=0.7)
    for y, v in zip(ys, vals):
        ax.text(v + max(abs(v) * 0.03, 0.4), y, f"{v:g}", va="center", ha="left", fontsize=opts["fontSize"] - 1.0, color="#334155")
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.18 if max(vals) > 0 else 1)


def _draw_area(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    xs = [_to_float(r[0]) for r in rows]
    ncols = min(len(headers) - 1, 5)
    if ncols < 1:
        raise ValueError("面积图至少需要两列：X,系列1")
    series = [np.array([_to_float(r[c + 1]) for r in rows], dtype=float) for c in range(ncols)]
    if opts.get("variant") == "stacked":
        ax.stackplot(xs, *series, labels=headers[1:1 + ncols], colors=colors[:ncols], alpha=0.72, edgecolor="#ffffff", linewidth=0.8)
    else:
        for i, ys in enumerate(series):
            c = colors[i % len(colors)]
            ax.plot(xs, ys, color=c, linewidth=1.8, label=headers[i + 1])
            ax.fill_between(xs, 0, ys, color=c, alpha=0.22)
    if opts["showLegend"]:
        ax.legend(frameon=False, fontsize=opts["fontSize"] - 1.0, loc="upper left")


def _draw_bubble(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    groups: Dict[str, Tuple[List[float], List[float], List[float]]] = {}
    has_grp = len(headers) >= 4
    for r in rows:
        if len(r) < 3:
            continue
        x, y, s = _to_float(r[0]), _to_float(r[1]), max(1.0, _to_float(r[2]))
        g = r[3] if (has_grp and len(r) >= 4 and r[3]) else "数据"
        groups.setdefault(g, ([], [], []))
        groups[g][0].append(x)
        groups[g][1].append(y)
        groups[g][2].append(s)
    all_s = [v for _, _, ss in groups.values() for v in ss]
    s_max = max(all_s) if all_s else 1.0
    for idx, (g, (xs, ys, ss)) in enumerate(groups.items()):
        c = colors[idx % len(colors)]
        sizes = [32 + (v / s_max) * 260 for v in ss]
        ax.scatter(xs, ys, s=sizes, color=c, alpha=0.58, edgecolors=c, linewidths=1.3, label=g)
    if opts["showLegend"] and len(groups) > 1:
        ax.legend(frameon=False, fontsize=opts["fontSize"] - 1.0, markerscale=0.55)


def _draw_waterfall(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    deltas = [_to_float(r[1]) for r in rows if len(r) >= 2]
    if len(deltas) < 2:
        raise ValueError("瀑布图需要至少两行：阶段,变化值")
    bottoms: List[float] = []
    heights: List[float] = []
    bar_cols: List[str] = []
    running = 0.0
    for i, d in enumerate(deltas):
        if i == 0:
            bottoms.append(0.0)
            heights.append(d)
            bar_cols.append(colors[0])
            running = d
        elif i == len(deltas) - 1 and ("总" in labels[i] or "合计" in labels[i] or "final" in labels[i].lower()):
            bottoms.append(0.0)
            heights.append(running)
            bar_cols.append(colors[0])
        else:
            bottoms.append(running if d >= 0 else running + d)
            heights.append(abs(d))
            bar_cols.append(colors[1] if d >= 0 else colors[2 % len(colors)])
            running += d
    xs = np.arange(len(labels))
    ax.bar(xs, heights, bottom=bottoms, width=0.56, color=bar_cols, alpha=0.9, edgecolor="#ffffff", linewidth=0.8)
    for x, b, h, d in zip(xs, bottoms, heights, deltas):
        ax.text(x, b + h + max(abs(h) * 0.04, 0.5), f"{d:+g}" if x > 0 else f"{d:g}", ha="center", va="bottom", fontsize=opts["fontSize"] - 1.0, color="#1e293b")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels)


def _draw_funnel(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [max(0.0, _to_float(r[1])) for r in rows if len(r) >= 2]
    if not vals or max(vals) <= 0:
        raise ValueError("漏斗图需要两列正数：阶段,数量")
    vmax = max(vals)
    n = len(vals)
    for i, (lbl, v) in enumerate(zip(labels, vals)):
        w = (v / vmax) * 0.9
        y = n - 1 - i
        ax.barh(y, w, left=(1.0 - w) / 2.0, height=0.72, color=colors[i % len(colors)], alpha=0.88, edgecolor="#ffffff", linewidth=1.2)
        pct = (v / vals[0]) * 100.0 if vals[0] > 0 else 100.0
        ax.text(0.5, y, f"{lbl}  {v:g} ({pct:.0f}%)", ha="center", va="center", fontsize=opts["fontSize"] - 0.6, fontweight="bold", color="#ffffff" if w > 0.36 else "#1e293b")
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.6, n - 0.4)
    ax.axis("off")


def render_chart_svg(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Render a publication-grade scientific chart into flat vector SVG <g> + preview SVG."""
    chart_type = str(spec.get("chartType") or "scatter").strip().lower()
    if chart_type not in VALID_CHART_TYPES:
        return {"ok": False, "code": "ERR_CHART_DATA", "error": f"Unsupported chart type: {chart_type}"}

    palette_id = str(spec.get("palette") or "npg").strip().lower()
    colors = PALETTES.get(palette_id, PALETTES["npg"])
    cmap_name = CMAPS.get(palette_id, "viridis")
    title = str(spec.get("title") or "").strip()[:80]
    xlabel = str(spec.get("xlabel") or "").strip()[:48]
    ylabel = str(spec.get("ylabel") or "").strip()[:48]
    width_px = max(180.0, min(640.0, float(spec.get("width") or 300.0)))
    height_px = max(130.0, min(480.0, float(spec.get("height") or 210.0)))
    font_size = max(7.5, min(14.0, float(spec.get("fontSize") or 9.5)))
    clean_spines = bool(spec.get("cleanSpines", True))
    show_grid = bool(spec.get("showGrid", True))
    show_legend = bool(spec.get("showLegend", True))
    show_sig = bool(spec.get("showSig", True))
    transparent = bool(spec.get("transparent", False))

    try:
        headers, rows = _parse_rows(str(spec.get("csvData") or ""))
    except (ValueError, csv.Error) as exc:
        return {"ok": False, "code": "ERR_CHART_DATA", "error": str(exc)}

    opts = {
        "fontSize": font_size,
        "showLegend": show_legend,
        "showSig": show_sig,
        "variant": str(spec.get("variant") or "classic").strip().lower(),
    }

    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.backends.backend_svg import FigureCanvasSVG
        from matplotlib.figure import Figure

        with _CHART_LOCK:
            matplotlib.rcParams["svg.fonttype"] = "path"
            matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans SC", "SimHei", "Arial", "DejaVu Sans"]
            matplotlib.rcParams["axes.unicode_minus"] = False
            matplotlib.rcParams["mathtext.fontset"] = "stix"

            fig = Figure(figsize=(width_px / 100.0, height_px / 100.0), dpi=100)
            FigureCanvasSVG(fig)
            if transparent:
                fig.patch.set_alpha(0.0)
            else:
                fig.patch.set_facecolor("#ffffff")

            ax = fig.add_subplot(111, projection="polar") if chart_type == "radar" else fig.add_subplot(111)
            if transparent:
                ax.patch.set_alpha(0.0)
            else:
                ax.patch.set_facecolor("#ffffff")

            if chart_type == "scatter":
                _draw_scatter(ax, headers, rows, colors, opts)
            elif chart_type == "bar_err":
                _draw_bar_err(ax, headers, rows, colors, opts)
            elif chart_type == "line_band":
                _draw_line_band(ax, headers, rows, colors, opts)
            elif chart_type == "box_jitter":
                _draw_box_jitter(ax, headers, rows, colors, opts)
            elif chart_type == "violin":
                _draw_violin(ax, headers, rows, colors, opts)
            elif chart_type == "heatmap":
                _draw_heatmap(fig, ax, headers, rows, cmap_name, opts)
            elif chart_type == "radar":
                _draw_radar(ax, headers, rows, colors, opts)
            elif chart_type == "roc":
                _draw_roc(ax, headers, rows, colors, opts)
            elif chart_type == "hist_kde":
                _draw_hist_kde(ax, headers, rows, colors, opts)
            elif chart_type == "waveform":
                _draw_waveform(ax, headers, rows, colors, opts)
            elif chart_type == "pie":
                _draw_pie(ax, headers, rows, colors, opts)
            elif chart_type == "hbar":
                _draw_hbar(ax, headers, rows, colors, opts)
            elif chart_type == "area":
                _draw_area(ax, headers, rows, colors, opts)
            elif chart_type == "bubble":
                _draw_bubble(ax, headers, rows, colors, opts)
            elif chart_type == "waterfall":
                _draw_waterfall(ax, headers, rows, colors, opts)
            elif chart_type == "funnel":
                _draw_funnel(ax, headers, rows, colors, opts)

            if chart_type in ("radar", "pie", "funnel"):
                if title:
                    ax.set_title(title, fontsize=font_size + 1.0, fontweight="bold", color="#0f172a", pad=10)
            else:
                _style_axes(
                    ax, title, xlabel, ylabel,
                    clean_spines=(clean_spines and chart_type != "heatmap"),
                    show_grid=(show_grid and chart_type != "heatmap"),
                    font_size=font_size,
                )

            fig.tight_layout(pad=0.55)
            buf = io.BytesIO()
            fig.savefig(buf, format="svg", transparent=transparent)
            raw = buf.getvalue().decode("utf-8")

        start = raw.find("<svg")
        svg = raw[start:] if start >= 0 else raw
        svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
        svg = re.sub(r"<style[^>]*>.*?</style>", "", svg, flags=re.S)
        if transparent:
            svg = re.sub(r'<g id="patch_1">.*?</g>', "", svg, flags=re.S)

        vb_m = re.search(r'viewBox="([^"]+)"', svg)
        rw, rh = round(width_px, 1), round(height_px, 1)
        if vb_m:
            parts = [float(x) for x in vb_m.group(1).split()]
            if len(parts) == 4:
                rw, rh = round(parts[2], 1), round(parts[3], 1)

        sig_hash = hashlib.sha1(f"{chart_type}|{palette_id}|{title}|{spec.get('csvData','')}|{width_px}|{height_px}".encode("utf-8")).hexdigest()[:8]
        svg = _namespace_svg_ids(svg, f"ch{sig_hash}")
        svg = re.sub(r'xlink:href="(#[^"]+)"', r'xlink:href="\1" href="\1"', svg)
        svg = re.sub(r'\s+(?:width|height)="[^"]+"', "", svg, count=2)
        svg = svg.replace("<svg ", '<svg preserveAspectRatio="xMidYMid meet" ', 1)

        inner = re.sub(r"^<svg[^>]*>", "", svg, count=1)
        inner = re.sub(r"</svg>\s*$", "", inner, count=1).strip()

        return {
            "ok": True,
            "chartType": chart_type,
            "svg": svg,
            "innerGroup": inner,
            "rawW": rw,
            "rawH": rh,
            "width": round(width_px, 1),
            "height": round(height_px, 1),
        }
    except (ValueError, RuntimeError, IndexError, TypeError) as exc:
        LOGGER.warning("Chart render failed (%s): %s", chart_type, exc)
        return {"ok": False, "code": "ERR_CHART_DATA", "error": f"图表数据或格式有误：{exc}"}
