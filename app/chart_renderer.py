"""Offline pure-vector publication-grade scientific chart renderer for SciFigureStudio.

Renders 16 academic chart types (Nature / Science / GraphPad Prism / Economist styling) via
thread-safe OO matplotlib + numpy into self-contained flat <g> SVG paths (zero nested <svg>,
zero global <style> pollution, vector glyph outlines for crisp 600 DPI PNG & native PPTX).
"""
from __future__ import annotations

from chart_data_utils import (
    gaussian_kde as _gaussian_kde,
    is_dark_hex as _is_dark_hex,
    is_serif_family,
    namespace_svg_ids as _namespace_svg_ids,
    parse_rows as _parse_rows,
    resolve_verified_bar_sig,
    smooth_curve as _smooth_curve,
    to_float as _to_float,
)
from chart_fonts import enforce_figure_font_tiers, ensure_cjk_fonts, family_chain, resolve_locked_font_tiers
import csv
import hashlib
import io
import logging
import math
import re
import threading
import warnings
from typing import Any, Dict, List, Tuple

import numpy as np

from chart_advanced import ADVANCED_CHART_TYPES, apply_advanced_layout, render_advanced_into_figure
from chart_pro_types import PRO_CHART_TYPES, render_pro_chart_into_figure
from chart_realistic_data import apply_realistic_preset, apply_signal_overlays, draw_dumbbell_chart

LOGGER = logging.getLogger("scifigure.chart")
_CHART_LOCK = threading.Lock()

PALETTES: Dict[str, List[str]] = {
    "npg": ["#264873", "#2D7268", "#C05A3A", "#5A829E", "#C4923E", "#6B7686"],
    "modelviz": ["#5B7E84", "#B8955A", "#A86C62", "#748C6F", "#6F6C8A", "#566678"],
    "earth_teal": ["#2A4A58", "#357E75", "#C7A256", "#C97D4F", "#B55842", "#6A5D74"],
    "warm_rose": ["#B8686E", "#CA915B", "#568E7E", "#5A82AD", "#7F6D94", "#7C8694"],
    "okabe_ito": ["#1D6396", "#238064", "#BD5924", "#C98D26", "#5895BE", "#A16686"],
    "ieee": ["#1F3C63", "#2D7268", "#B85D3B", "#526070", "#4A6F94", "#B88438"],
    "science": ["#33486B", "#3B6E5C", "#A8443A", "#685874", "#47787C", "#B87A4E"],
    "viridis": ["#2B697C", "#3A8870", "#4C4E74", "#79A258", "#50648C", "#B89A42"],
}

CMAPS: Dict[str, str] = {
    "npg": "YlGnBu", "modelviz": "BrBG", "earth_teal": "BrBG", "warm_rose": "coolwarm",
    "okabe_ito": "cividis", "ieee": "Blues", "science": "RdBu_r", "viridis": "viridis",
}

VALID_CHART_TYPES = {
    "scatter", "bar_err", "line_band", "box_jitter", "violin", "heatmap", "radar",
    "roc", "hist_kde", "waveform", "pie", "hbar", "area", "bubble", "waterfall", "funnel", "dumbbell",
} | ADVANCED_CHART_TYPES | PRO_CHART_TYPES

_ERR_KEYS = ("sd", "err", "std", "ci", "sem", "误差", "标准差", "置信", "波动")
_THR_KEYS = ("thr", "threshold", "limit", "门限", "阈值")
_WIN_KEYS = ("highlight", "window", "gate", "mask", "高亮", "窗口", "区间")


def _style_axes(ax: Any, title: str, xlabel: str, ylabel: str, *, clean_spines: bool, show_grid: bool, font_size: float, grid_axis: str = "y") -> None:
    if title:
        ax.set_title(title, fontsize=font_size + 1.4, fontweight="bold", color="#111827", pad=10)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=font_size - 0.2, color="#334155", labelpad=5, fontweight="medium")
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=font_size - 0.2, color="#334155", labelpad=5, fontweight="medium")
    ax.tick_params(colors="#475569", labelsize=max(7.4, font_size - 1.1), width=0.8, length=3.0, direction="out")
    for sp_name, sp in ax.spines.items():
        sp.set_color("#64748b")
        sp.set_linewidth(0.85)
        if clean_spines and sp_name in ("top", "right"):
            sp.set_visible(False)
    if show_grid:
        ax.grid(True, axis=grid_axis, linestyle="-", linewidth=0.55, color="#e2e8f0", alpha=0.95)
        ax.set_axisbelow(True)


def _draw_scatter(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    has_group = len(headers) >= 3
    for r in rows:
        if len(r) < 2:
            continue
        g = r[2] if has_group and len(r) >= 3 and r[2] else (headers[1] or "样本")
        groups.setdefault(g, ([], []))
        groups[g][0].append(_to_float(r[0]))
        groups[g][1].append(_to_float(r[1]))
    if not groups:
        raise ValueError("散点图需要至少 2 列数值（x, y[, 分组]）。")
    all_x, all_y, markers = [], [], ["o", "s", "^", "D", "v", "P"]
    spec = opts.get("styleSpec") if isinstance(opts.get("styleSpec"), dict) else {}
    ms = float(spec.get("markerSize", 24 if len(rows) >= 80 else 42))
    for idx, (gname, (xs, ys)) in enumerate(groups.items()):
        c = colors[idx % len(colors)]
        ax.scatter(xs, ys, s=ms, color=c, alpha=0.88, edgecolors="#ffffff", linewidths=0.75, marker=markers[idx % len(markers)], label=gname, zorder=4)
        all_x.extend(xs)
        all_y.extend(ys)
    if spec.get("identityLine") and len(all_x) >= 2:
        lo_id = min(float(np.min(all_x)), float(np.min(all_y)))
        hi_id = max(float(np.max(all_x)), float(np.max(all_y)))
        ax.plot([lo_id, hi_id], [lo_id, hi_id], color=str(spec.get("identityColor", "#64748b")), linewidth=1.4, linestyle="--", label=str(spec.get("identityLabel", "Identity (y = x)")), zorder=2)
    if spec.get("statsText"):
        ax.text(0.04, 0.94, str(spec["statsText"]), transform=ax.transAxes, fontsize=max(8.0, opts["fontSize"] - 0.5), color="#111827", fontweight="bold", va="top")
    if opts.get("showSig", True) and len(all_x) >= 3:
        xa, ya = np.asarray(all_x, dtype=float), np.asarray(all_y, dtype=float)
        if np.std(xa) > 1e-9:
            slope, intercept = np.polyfit(xa, ya, 1)
            xline = np.linspace(float(np.min(xa)), float(np.max(xa)), 80)
            yline, yhat = slope * xline + intercept, slope * xa + intercept
            ss_res = float(np.sum((ya - yhat) ** 2))
            ss_tot = float(np.sum((ya - np.mean(ya)) ** 2)) or 1.0
            r2 = max(0.0, 1.0 - ss_res / ss_tot)
            se = math.sqrt(ss_res / max(len(xa) - 2, 1))
            band = 1.96 * se * np.sqrt(1.0 / len(xa) + ((xline - np.mean(xa)) ** 2) / max(float(np.sum((xa - np.mean(xa)) ** 2)), 1e-9))
            ax.plot(xline, yline, color="#1e293b", linewidth=1.45, linestyle="--", zorder=3)
            ax.fill_between(xline, yline - band, yline + band, color=colors[0], alpha=0.12, edgecolor="none", zorder=2)
            ax.text(0.04, 0.94, f"$R^2 = {r2:.3f}$", transform=ax.transAxes, fontsize=max(8.0, opts["fontSize"] - 0.6), color="#111827", fontweight="bold", va="top",
                    bbox={"boxstyle": "round,pad=0.28", "facecolor": "#f8fafc", "edgecolor": "#e2e8f0", "linewidth": 0.7})
    ax.margins(x=0.08, y=0.10)
    if opts.get("showLegend", True) and not opts.get("borderless") and (1 < len(groups) <= 10 or spec.get("identityLine")):
        ax.legend(frameon=False, fontsize=max(7.4, opts["fontSize"] - 1.3), loc=str(spec.get("legendLoc", "lower right")), handletextpad=0.35)


def _draw_bar_err(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    spec = opts.get("styleSpec") if isinstance(opts.get("styleSpec"), dict) else {}
    labels: List[str] = []
    vals: List[float] = []
    errs_lo: List[float] = []
    errs_hi: List[float] = []
    asym = bool(spec.get("asymmetricErr"))
    for r in rows:
        if len(r) < 2:
            continue
        labels.append(r[0])
        vals.append(_to_float(r[1]))
        lo = abs(_to_float(r[2])) if len(r) >= 3 and r[2] else 0.0
        hi = abs(_to_float(r[3])) if (asym and len(r) >= 4 and r[3]) else lo
        errs_lo.append(lo)
        errs_hi.append(hi)
    if not labels:
        raise ValueError("误差棒柱状图需要至少 2 列（类别, 均值[, 误差]）。")

    x = np.arange(len(labels))
    custom_bar_cols = spec.get("barColors") if isinstance(spec.get("barColors"), list) else []
    bar_colors = [str(custom_bar_cols[i]) if i < len(custom_bar_cols) else colors[i % len(colors)] for i in range(len(labels))]
    has_err = any(errs_lo) or any(errs_hi)
    yerr_arg = [errs_lo, errs_hi] if (has_err and asym) else (errs_lo if has_err else None)
    cap_sz = float(spec.get("capsize", 3.2))
    ax.bar(
        x, vals, yerr=yerr_arg, width=float(spec.get("barWidth", 0.52)),
        color=bar_colors, edgecolor="none", alpha=float(spec.get("barAlpha", 0.90)),
        capsize=cap_sz, error_kw={"elinewidth": float(spec.get("errLw", 1.0)), "ecolor": str(spec.get("errColor", "#334155")), "capthick": 0.95 if cap_sz > 0 else 0.0}, zorder=3,
    )
    ymax = max(v + e for v, e in zip(vals, errs_hi))
    ymin = min(0.0, min(v - e for v, e in zip(vals, errs_lo)))
    span = max(ymax - ymin, 1.0)
    if not opts.get("borderless") and spec.get("showBarValues", True):
        for xi, v, e in zip(x, vals, errs_hi):
            ax.text(xi, v + e + span * 0.025, f"{v:g}", ha="center", va="bottom", fontsize=max(7.2, opts["fontSize"] - 1.5), color="#334155", fontweight="bold")
    ax.set_xticks(x)
    xrot = float(spec.get("xtickRotation", 0))
    ax.set_xticklabels(labels, rotation=xrot, ha="right" if 15 <= xrot < 80 else "center")

    sig_hit = resolve_verified_bar_sig(headers, rows, vals, errs_hi, spec) if (opts.get("showSig", False) and len(vals) >= 2) else None
    if sig_hit is not None:
        ref_i, best_i, sig_lbl = sig_hit
        y_br = ymax + span * 0.13
        h_br = span * 0.035
        ax.plot([ref_i, ref_i, best_i, best_i], [y_br, y_br + h_br, y_br + h_br, y_br], color="#475569", linewidth=0.95)
        ax.text((ref_i + best_i) / 2.0, y_br + h_br + span * 0.008, sig_lbl, ha="center", va="bottom", fontsize=opts["fontSize"] + 0.2, fontweight="bold", color="#111827")
        ax.set_ylim(ymin, ymax + span * 0.30)
    else:
        if opts.get("showSig", False) and len(vals) >= 2:
            warnings.warn("汇总柱状图未提供样本量 n 或 p 值列，已跳过显著性星号绘制以确保统计真实性。")
        ax.set_ylim(ymin, ymax + span * (0.10 if not spec.get("showBarValues", True) else 0.18))
    if spec.get("ylim") and len(spec["ylim"]) == 2:
        ax.set_ylim(float(spec["ylim"][0]), float(spec["ylim"][1]))
    if "yticks" in spec and spec["yticks"] is not None:
        ax.set_yticks(spec["yticks"])


def _draw_line_band(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("折线图需要至少 2 列（x, y1[, 误差1, y2, 误差2...]）。")
    xs = np.asarray([_to_float(r[0]) for r in rows if len(r) >= 2], dtype=float)
    col_idx = 1
    series_i = 0
    markers = ["o", "s", "^", "D"]
    while col_idx < len(headers):
        raw_name = headers[col_idx]
        clean_name = re.sub(r"(均值|平均|mean)$", "", raw_name, flags=re.I).strip() or raw_name
        ys = np.asarray([_to_float(r[col_idx]) for r in rows if len(r) > col_idx], dtype=float)
        sds = None
        if col_idx + 1 < len(headers) and any(k in headers[col_idx + 1].lower() for k in _ERR_KEYS):
            sds = np.asarray([abs(_to_float(r[col_idx + 1])) for r in rows if len(r) > col_idx + 1], dtype=float)
            col_idx += 2
        else:
            col_idx += 1
        c = colors[series_i % len(colors)]
        x_cur = xs[:len(ys)]
        variant = opts.get("variant", "classic")
        if variant == "errbar" and sds is not None and len(sds) == len(ys):
            ax.errorbar(x_cur, ys, yerr=sds, color=c, lw=1.9, marker=markers[series_i % len(markers)], markersize=5.0,
                        markeredgecolor="#ffffff", markeredgewidth=0.7, capsize=3.0, elinewidth=1.1, label=clean_name, zorder=4)
        else:
            sx, sy = _smooth_curve(x_cur, ys, 140)
            ax.plot(sx, sy, color=c, linewidth=2.1, label=clean_name, zorder=3)
            ax.scatter(x_cur, ys, s=28, color=c, marker=markers[series_i % len(markers)], edgecolors="#ffffff", linewidths=0.85, zorder=4)
            if sds is not None and len(sds) == len(ys):
                _, s_lo = _smooth_curve(x_cur, ys - sds, 140)
                _, s_hi = _smooth_curve(x_cur, ys + sds, 140)
                ax.fill_between(sx, np.maximum(s_lo, 1e-6) if variant == "logy" else s_lo, s_hi, color=c, alpha=0.16, edgecolor="none", zorder=2)
        series_i += 1
    if opts.get("variant") == "logy":
        ax.set_yscale("log")
    ax.margins(x=0.05, y=0.10)
    if opts.get("showLegend", True) and series_i >= 1:
        leg_loc = "upper right" if opts.get("variant") == "logy" else ("lower left" if opts.get("variant") == "errbar" else "lower right")
        ax.legend(frameon=False, fontsize=max(7.4, opts["fontSize"] - 1.2), loc=leg_loc)


def _extract_group_columns(headers: List[str], rows: List[List[str]]) -> Tuple[List[str], List[np.ndarray]]:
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
    names: List[str] = []
    arrays: List[np.ndarray] = []
    for ci, h in enumerate(headers):
        vals = [_to_float(r[ci]) for r in rows if ci < len(r) and r[ci] != ""]
        if vals:
            names.append(h or f"组{ci + 1}")
            arrays.append(np.asarray(vals, dtype=float))
    if not arrays:
        raise ValueError("需要至少 1 组数值数据。")
    return names, arrays


def _draw_box_jitter(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    pos = np.arange(1, len(names) + 1)
    horiz = opts.get("variant") == "horizontal"
    bp = ax.boxplot(
        arrays, positions=pos, widths=0.44, vert=not horiz, patch_artist=True, showfliers=horiz,
        flierprops={"marker": "D", "markersize": 4.5, "markerfacecolor": colors[2 % len(colors)], "markeredgecolor": "#ffffff", "markeredgewidth": 0.6},
        medianprops={"color": "#111827", "linewidth": 1.8},
        whiskerprops={"color": "#64748b", "linewidth": 1.0},
        capprops={"color": "#64748b", "linewidth": 1.0},
        boxprops={"linewidth": 1.1},
    )
    rng = np.random.default_rng(42)
    for i, (patch, arr) in enumerate(zip(bp["boxes"], arrays)):
        c = colors[i % len(colors)]
        patch.set_facecolor(c)
        patch.set_edgecolor(c)
        patch.set_alpha(0.24)
        jit = pos[i] + rng.uniform(-0.13, 0.13, size=len(arr))
        ax.scatter(arr if horiz else jit, jit if horiz else arr, s=22, color=c, edgecolors="#ffffff", linewidths=0.65, alpha=0.90, zorder=4)
    if horiz:
        ax.set_yticks(pos)
        ax.set_yticklabels(names)
        ax.margins(x=0.10)
    else:
        ax.set_xticks(pos)
        ax.set_xticklabels(names)
        ax.margins(y=0.12)


def _draw_violin(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    pos = np.arange(1, len(names) + 1)
    vp = ax.violinplot(arrays, positions=pos, widths=0.62, showmeans=False, showmedians=False, showextrema=False)
    rng = np.random.default_rng(7)
    for i, (body, arr) in enumerate(zip(vp["bodies"], arrays)):
        c = colors[i % len(colors)]
        body.set_facecolor(c)
        body.set_edgecolor(c)
        body.set_linewidth(1.1)
        body.set_alpha(0.30)
        q1, med, q3 = np.percentile(arr, [25, 50, 75])
        ax.vlines(pos[i], q1, q3, color="#1e293b", linewidth=3.4, capstyle="round", zorder=4)
        ax.scatter([pos[i]], [med], color="#ffffff", edgecolor="#1e293b", s=28, linewidth=1.2, zorder=5)
        jit = pos[i] + rng.uniform(-0.08, 0.08, size=len(arr))
        ax.scatter(jit, arr, s=11, color=c, alpha=0.55, edgecolors="none", zorder=3)
    ax.set_xticks(pos)
    ax.set_xticklabels(names)
    ax.margins(y=0.12)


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
    all_int = bool(np.all(np.abs(mat - np.round(mat)) < 1e-6))
    im = ax.imshow(mat, cmap=cmap_name, aspect="auto")
    ax.set_xticks(np.arange(len(col_labels)))
    ax.set_xticklabels(col_labels)
    ax.set_yticks(np.arange(len(row_labels)))
    ax.set_yticklabels(row_labels)
    ax.set_xticks(np.arange(len(col_labels) + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(len(row_labels) + 1) - 0.5, minor=True)
    ax.grid(which="minor", color="#ffffff", linestyle="-", linewidth=1.8)
    ax.tick_params(which="minor", bottom=False, left=False)
    for sp in ax.spines.values():
        sp.set_visible(False)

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
            txt_col = "#ffffff" if use_white else "#111827"
            fmt = f"{int(round(val))}" if all_int else f"{val:.2f}"
            ax.text(ci, ri, fmt, ha="center", va="center", color=txt_col, fontsize=max(7.4, opts["fontSize"] - 1.1), fontweight="bold")
    if opts.get("showLegend", True):
        cbar = fig.colorbar(im, ax=ax, fraction=0.044, pad=0.04)
        cbar.outline.set_visible(False)
        cbar.ax.tick_params(labelsize=max(7.0, opts["fontSize"] - 1.6), width=0.6, length=2.5, colors="#475569")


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
    ax.set_xticklabels(metrics, fontsize=max(7.5, opts["fontSize"] - 0.9), color="#1e293b", fontweight="medium")
    ax.tick_params(axis="x", pad=5)
    ax.set_yticklabels([])
    ax.grid(color="#e2e8f0", linestyle="-", linewidth=0.75)
    ax.spines["polar"].set_color("#cbd5e1")
    ax.spines["polar"].set_linewidth(0.85)

    all_vals: List[float] = []
    for si, sname in enumerate(series_names):
        vals = [_to_float(r[si + 1]) for r in rows if len(r) > si + 1]
        all_vals.extend(vals)
        vals += vals[:1]
        c = colors[si % len(colors)]
        ax.plot(angles, vals, color=c, linewidth=2.0, marker="o", markersize=4.2, markeredgecolor="#ffffff", markeredgewidth=0.7, label=sname, zorder=3)
        ax.fill(angles, vals, color=c, alpha=0.14, zorder=2)
    if all_vals:
        hi = max(all_vals)
        top = math.ceil(hi / 20.0) * 20.0 if hi > 20 else hi * 1.15
        ax.set_ylim(0, top)
        ax.set_yticks([top * 0.25, top * 0.50, top * 0.75, top])
    if opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=min(len(series_names), 3))


def _draw_roc(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("ROC 曲线需要至少 2 列（FPR, 模型1_TPR[, 模型2_TPR...]）。")
    spec = opts.get("styleSpec") if isinstance(opts.get("styleSpec"), dict) else {}
    auc_labels = spec.get("aucLabels") if isinstance(spec.get("aucLabels"), list) else []
    styles = spec.get("lineStyles") if isinstance(spec.get("lineStyles"), list) else []
    for si, name in enumerate(headers[1:]):
        xs_s, ys_s = [], []
        for r in rows:
            if len(r) > si + 1 and str(r[0]).strip() != "" and str(r[si + 1]).strip() != "":
                try:
                    xs_s.append(_to_float(r[0]))
                    ys_s.append(_to_float(r[si + 1]))
                except ValueError as exc:
                    LOGGER.debug("Skipping non-numeric ROC row (%s): %s", name, exc)
                    continue
        if len(xs_s) < 2:
            continue
        fpr_s, tpr_s = np.asarray(xs_s, dtype=float), np.asarray(ys_s, dtype=float)
        auc = float(np.trapezoid(tpr_s, fpr_s)) if hasattr(np, "trapezoid") else float(np.trapz(tpr_s, fpr_s))
        c = colors[si % len(colors)]
        ls = str(styles[si]) if si < len(styles) else "-"
        lbl = str(auc_labels[si]) if si < len(auc_labels) and auc_labels[si] else f"{name} (AUC = {auc:.3f})"
        ax.plot(fpr_s, tpr_s, color=c, linewidth=2.1, linestyle=ls, label=lbl, zorder=4)
        if si == 0 and spec.get("fillFirst", True):
            ax.fill_between(fpr_s, 0, tpr_s, color=c, alpha=0.09, edgecolor="none", zorder=1)
    # Plot random diagonal last so legend lists models from best to Chance (Nature/Science convention)
    ax.plot([0, 1], [0, 1], linestyle="--", linewidth=0.95, color="#94a3b8", label=str(spec.get("chanceLabel", "Chance (AUC = 0.500)")), zorder=2)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    if opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), loc=str(spec.get("legendLoc", "lower right")))


def _draw_hist_kde(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    names, arrays = _extract_group_columns(headers, rows)
    for i, (name, arr) in enumerate(zip(names, arrays)):
        c = colors[i % len(colors)]
        nbins = min(14, max(6, int(round(math.sqrt(len(arr)) * 1.6))))
        ax.hist(arr, bins=nbins, density=True, color=c, alpha=0.30, edgecolor="#ffffff", linewidth=1.1, label=name, zorder=2)
        lo, hi = float(np.min(arr)), float(np.max(arr))
        pad = (hi - lo) * 0.16 or 1.0
        grid = np.linspace(lo - pad, hi + pad, 160)
        kde = _gaussian_kde(arr, grid)
        ax.plot(grid, kde, color=c, linewidth=2.1, zorder=4)
    if opts.get("showSig", True):
        med = float(np.median(arrays[0]))
        ax.axvline(med, color=colors[2 % len(colors)], linestyle="--", linewidth=1.25, zorder=5)
        ax.text(
            med, ax.get_ylim()[1] * 0.94, f" 中位 {med:.2f}", ha="left", va="top",
            fontsize=max(7.2, opts["fontSize"] - 1.5), color=colors[2 % len(colors)], fontweight="bold",
        )
    ax.margins(x=0.05, y=0.10)
    if opts.get("showLegend", True) and len(names) > 1:
        ax.legend(frameon=False, fontsize=max(7.4, opts["fontSize"] - 1.2), loc="upper right")


def _draw_waveform(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    if len(headers) < 2:
        raise ValueError("波形微图需要至少 2 列（时间 t, 信号幅值）。")
    ts = np.asarray([_to_float(r[0]) for r in rows if len(r) >= 2], dtype=float)
    thr_vals: np.ndarray | None = None
    win_vals: np.ndarray | None = None
    sig_cols: List[Tuple[str, np.ndarray]] = []
    for ci, name in enumerate(headers[1:], start=1):
        arr = np.asarray([_to_float(r[ci]) for r in rows if len(r) > ci], dtype=float)
        low = name.lower()
        if any(k in low for k in _THR_KEYS):
            thr_vals = arr
        elif any(k in low for k in _WIN_KEYS):
            win_vals = arr
        else:
            sig_cols.append((name, arr))
    if not sig_cols:
        sig_cols.append((headers[1], np.asarray([_to_float(r[1]) for r in rows if len(r) >= 2], dtype=float)))

    # Shade contiguous trigger highlight intervals cleanly
    if opts.get("showSig", True):
        if win_vals is not None and len(win_vals) == len(ts):
            in_win = False
            w_start = ts[0]
            labeled = False
            for idx, flag in enumerate(win_vals):
                if flag > 0.5 and not in_win:
                    in_win = True
                    w_start = ts[idx] - (ts[1] - ts[0]) * 0.25 if len(ts) > 1 else ts[idx]
                elif flag <= 0.5 and in_win:
                    in_win = False
                    w_end = ts[idx - 1] + (ts[1] - ts[0]) * 0.25 if len(ts) > 1 else ts[idx - 1]
                    ax.axvspan(w_start, w_end, color=colors[1], alpha=0.13, label=None if labeled else "触发窗", zorder=1)
                    labeled = True
            if in_win:
                ax.axvspan(w_start, ts[-1], color=colors[1], alpha=0.13, label=None if labeled else "触发窗", zorder=1)
        elif len(ts) >= 4:
            ax.axvspan(float(np.percentile(ts, 28)), float(np.percentile(ts, 60)), color=colors[1], alpha=0.12, label="触发窗", zorder=1)

    spec_w = opts.get("styleSpec") if isinstance(opts.get("styleSpec"), dict) else {}
    for si, (name, ys) in enumerate(sig_cols):
        c = colors[si % len(colors)]
        sx, sy = (ts[:len(ys)], ys) if len(ys) >= 140 else _smooth_curve(ts[:len(ys)], ys, 180)
        ax.plot(sx, sy, color=c, linewidth=float(spec_w.get("lineWidth", 1.15 if len(ys) >= 200 else 2.0)), label=name, zorder=4)
        if si == 0:
            ax.fill_between(sx, 0, sy, color=c, alpha=0.14, edgecolor="none", zorder=2)

    if opts.get("showSig", True) and not spec_w.get("hideAutoThreshold"):
        thr = float(np.mean(thr_vals)) if thr_vals is not None and len(thr_vals) else float(np.percentile(sig_cols[0][1], 75))
        ax.axhline(thr, color=colors[2 % len(colors)], linestyle="--", linewidth=1.25, label=f"门限 ({thr:.2f})", zorder=3)
    apply_signal_overlays(ax, spec_w, opts["fontSize"])
    ax.margins(x=0.04, y=0.14)
    if opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), loc=str(spec_w.get("legendLoc", "upper right")))


def _draw_pie(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [max(0.0, _to_float(r[1])) for r in rows if len(r) >= 2]
    if not vals or sum(vals) <= 0:
        raise ValueError("饼图需要至少一行正数数据：类别,数值")
    donut = opts.get("variant") == "donut"
    slice_cols = [colors[i % len(colors)] for i in range(len(vals))]
    wedge_kw = {"width": 0.38, "edgecolor": "#ffffff", "linewidth": 1.8} if donut else {"edgecolor": "#ffffff", "linewidth": 1.8}
    wedges, texts, autotexts = ax.pie(
        vals,
        labels=labels,
        colors=slice_cols,
        autopct=lambda p: f"{p:.0f}%" if p >= 8 else "",
        startangle=90,
        counterclock=False,
        labeldistance=1.14,
        pctdistance=0.80 if donut else 0.62,
        wedgeprops=wedge_kw,
        textprops={"fontsize": max(7.4, opts["fontSize"] - 1.2), "color": "#334155"},
    )
    for idx, at in enumerate(autotexts):
        at.set_color("#ffffff" if _is_dark_hex(slice_cols[idx]) else "#111827")
        at.set_fontweight("bold")
        at.set_fontsize(max(7.0, opts["fontSize"] - 1.5))
    if donut:
        tot = sum(vals)
        ax.text(0, 0.05, f"{tot:g}", ha="center", va="center", fontsize=opts["fontSize"] + 2.4, fontweight="bold", color="#111827")
        ax.text(0, -0.18, "总计", ha="center", va="center", fontsize=max(7.0, opts["fontSize"] - 1.8), color="#64748b")
    ax.set_aspect("equal")


def _draw_hbar(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [_to_float(r[1]) for r in rows if len(r) >= 2]
    if not vals:
        raise ValueError("条形图需要两列：名称,数值")
    ys = np.arange(len(labels))
    vmax = max(vals) if max(vals) > 0 else 1.0
    lollipop = opts.get("variant") == "lollipop"
    if lollipop:
        for yi, v in zip(ys, vals):
            c = colors[int(yi) % len(colors)]
            ax.hlines(yi, 0, v, color=c, linewidth=2.2, alpha=0.55, zorder=2)
            ax.scatter([v], [yi], color=c, s=56, zorder=4, edgecolors="#ffffff", linewidths=1.0)
            ax.text(v + vmax * 0.055, yi, f"{v:g}", va="center", ha="left", fontsize=max(7.4, opts["fontSize"] - 1.1), color="#1e293b", fontweight="bold")
        ax.set_xlim(0, vmax * 1.24)
    else:
        ax.barh(ys, vals, height=0.52, color=[colors[i % len(colors)] for i in range(len(vals))], alpha=0.90, edgecolor="none", zorder=3)
        for yi, v in zip(ys, vals):
            ax.text(v + vmax * 0.03, yi, f"{v:g}", va="center", ha="left", fontsize=max(7.4, opts["fontSize"] - 1.1), color="#1e293b", fontweight="bold")
        ax.set_xlim(0, vmax * 1.20)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()


def _draw_area(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    xs = np.asarray([_to_float(r[0]) for r in rows], dtype=float)
    ncols = min(len(headers) - 1, 5)
    if ncols < 1:
        raise ValueError("面积图至少需要两列：X,系列1")
    series = [np.asarray([_to_float(r[c + 1]) for r in rows], dtype=float) for c in range(ncols)]
    if opts.get("variant") == "stacked":
        sx_list, sy_list = [], []
        for ys in series:
            sx, sy = _smooth_curve(xs, ys, 140)
            sx_list.append(sx)
            sy_list.append(np.maximum(0.0, sy))
        ax.stackplot(sx_list[0], *sy_list, labels=headers[1:1 + ncols], colors=colors[:ncols], alpha=0.76, edgecolor="#ffffff", linewidth=1.0)
    else:
        for i, ys in enumerate(series):
            c = colors[i % len(colors)]
            sx, sy = _smooth_curve(xs, ys, 160)
            ax.plot(sx, sy, color=c, linewidth=2.1, label=headers[i + 1], zorder=3)
            ax.fill_between(sx, 0, sy, color=c, alpha=0.18, edgecolor="none", zorder=2)
    ax.margins(x=0.03, y=0.10)
    if opts["showLegend"]:
        ax.legend(frameon=False, fontsize=max(7.4, opts["fontSize"] - 1.2), loc="upper left")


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
        sizes = [45 + (v / s_max) * 260 for v in ss]
        ax.scatter(xs, ys, s=sizes, color=c, alpha=0.54, edgecolors=c, linewidths=1.4, label=g, zorder=3)
    ax.margins(x=0.16, y=0.22)
    if opts["showLegend"] and len(groups) > 1:
        ax.legend(
            frameon=False, fontsize=max(7.2, opts["fontSize"] - 1.4), markerscale=0.45,
            loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=min(len(groups), 3), handletextpad=0.3, columnspacing=0.9,
        )


def _draw_waterfall(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    labels = [r[0] for r in rows if len(r) >= 2]
    deltas = [_to_float(r[1]) for r in rows if len(r) >= 2]
    if len(deltas) < 2:
        raise ValueError("瀑布图需要至少两行：阶段,变化值")
    bottoms: List[float] = []
    heights: List[float] = []
    bar_cols: List[str] = []
    is_total: List[bool] = []
    tops: List[float] = []
    running = 0.0
    for i, d in enumerate(deltas):
        tot_flag = i == len(deltas) - 1 and ("总" in labels[i] or "合计" in labels[i] or "final" in labels[i].lower())
        is_total.append(tot_flag)
        if i == 0:
            bottoms.append(0.0)
            heights.append(d)
            bar_cols.append("#64748b")
            running = d
            tops.append(running)
        elif tot_flag:
            bottoms.append(0.0)
            heights.append(running)
            bar_cols.append(colors[0])
            tops.append(running)
        else:
            bottoms.append(running if d >= 0 else running + d)
            heights.append(abs(d))
            bar_cols.append(colors[1] if d >= 0 else colors[2 % len(colors)])
            running += d
            tops.append(running)

    xs = np.arange(len(labels))
    w = 0.50
    ax.bar(xs, heights, bottom=bottoms, width=w, color=bar_cols, alpha=0.90, edgecolor="none", zorder=3)
    for i in range(len(labels) - 1):
        ax.plot([xs[i] + w / 2, xs[i + 1] - w / 2], [tops[i], tops[i]], color="#94a3b8", linestyle=":", linewidth=1.0, zorder=2)
    ymax = max(b + h for b, h in zip(bottoms, heights))
    for i, (x, b, h, d) in enumerate(zip(xs, bottoms, heights, deltas)):
        lbl_txt = f"{tops[i]:g}" if (i == 0 or is_total[i]) else f"{d:+g}"
        ax.text(x, b + h + ymax * 0.03, lbl_txt, ha="center", va="bottom", fontsize=max(7.2, opts["fontSize"] - 1.3), color="#1e293b", fontweight="bold")
    ax.set_xticks(xs)
    short_lbls = [lb[:2] + "\n" + lb[2:] if len(lb) >= 4 and len(labels) >= 5 else lb for lb in labels]
    ax.set_xticklabels(short_lbls, fontsize=max(7.0, opts["fontSize"] - 1.5))
    ax.set_ylim(0, ymax * 1.18)


def _draw_funnel(ax: Any, headers: List[str], rows: List[List[str]], colors: List[str], opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Polygon

    labels = [r[0] for r in rows if len(r) >= 2]
    vals = [max(0.0, _to_float(r[1])) for r in rows if len(r) >= 2]
    if not vals or max(vals) <= 0:
        raise ValueError("漏斗图需要两列正数：阶段,数量")
    vmax = max(vals)
    n = len(vals)
    cx = 0.38
    max_w = 0.68
    widths = [max(0.18, (v / vmax) * max_w) for v in vals]
    seg_h = 0.84
    for i, (lbl, v) in enumerate(zip(labels, vals)):
        y_top = n - i
        y_bot = y_top - seg_h
        w_top = widths[i]
        w_bot = widths[i + 1] if i + 1 < n else max(0.12, w_top * 0.72)
        poly = Polygon(
            [(cx - w_top / 2, y_top), (cx + w_top / 2, y_top), (cx + w_bot / 2, y_bot), (cx - w_bot / 2, y_bot)],
            closed=True, facecolor=colors[i % len(colors)], edgecolor="#ffffff", linewidth=1.6, alpha=0.90, zorder=3,
        )
        ax.add_patch(poly)
        ym = (y_top + y_bot) / 2.0
        pct = (v / vals[0]) * 100.0 if vals[0] > 0 else 100.0
        txt_col = "#ffffff" if _is_dark_hex(colors[i % len(colors)]) else "#111827"
        ax.text(cx, ym, f"{v:g}", ha="center", va="center", fontsize=max(7.4, opts["fontSize"] - 1.0), fontweight="bold", color=txt_col, zorder=5)
        edge_r = cx + (w_top + w_bot) / 4.0 + 0.015
        ax.plot([edge_r, 0.74], [ym, ym], color="#cbd5e1", linewidth=0.9, zorder=2)
        ax.text(0.76, ym, f"{lbl} ({pct:.0f}%)", ha="left", va="center", fontsize=max(7.2, opts["fontSize"] - 1.3), color="#1e293b", fontweight="medium", zorder=5)
    ax.set_xlim(0.0, 1.08)
    ax.set_ylim(0.05, n + 0.15)
    ax.axis("off")


def render_chart_svg(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Render a publication-grade scientific chart into flat vector SVG <g> + preview SVG."""
    spec = apply_realistic_preset(spec)
    chart_type = str(spec.get("chartType") or "scatter").strip().lower()
    if chart_type not in VALID_CHART_TYPES:
        return {"ok": False, "code": "ERR_CHART_DATA", "error": f"Unsupported chart type: {chart_type}"}

    palette_id = str(spec.get("palette") or "npg").strip().lower()
    custom_cols = [str(c) for c in (spec.get("customColors") or []) if isinstance(c, str) and c.startswith("#")]
    colors = custom_cols if custom_cols else PALETTES.get(palette_id, PALETTES["npg"])
    cmap_name = CMAPS.get(palette_id, "viridis")
    title = str(spec.get("title") or "").strip()[:120]
    xlabel = str(spec.get("xlabel") or "").strip()[:64]
    ylabel = str(spec.get("ylabel") or "").strip()[:64]
    width_px = max(64.0, min(1200.0, float(spec.get("width") or 300.0)))
    height_px = max(42.0, min(1200.0, float(spec.get("height") or 210.0)))
    font_size = max(5.5, min(16.0, float(spec.get("fontSize") or 9.5)))
    clean_spines, show_grid = bool(spec.get("cleanSpines", True)), bool(spec.get("showGrid", True))
    show_legend, show_sig, transparent = bool(spec.get("showLegend", True)), bool(spec.get("showSig", False)), bool(spec.get("transparent", False))
    try:
        headers, rows = _parse_rows(str(spec.get("csvData") or ""), keep_empty_rows=(chart_type == "grid_map")) if str(spec.get("csvData") or "").strip() else (["x", "y"], [["0", "0"], ["1", "1"]])
    except (ValueError, csv.Error) as exc:
        return {"ok": False, "code": "ERR_CHART_DATA", "error": str(exc)}
    is_bl = bool(spec.get("borderless", False))
    locked_tiers = resolve_locked_font_tiers(spec, font_size)
    if locked_tiers:
        font_size = float(locked_tiers["body"])
    opts = {
        "fontSize": font_size, "fontFamily": str(spec.get("fontFamily") or "").strip(),
        "fontTiers": locked_tiers,
        "showLegend": show_legend and not is_bl, "showSig": show_sig and not is_bl,
        "variant": str(spec.get("variant") or "classic").strip().lower(), "borderless": is_bl,
        "styleSpec": spec.get("styleSpec") if isinstance(spec.get("styleSpec"), dict) else {},
        "title": title, "xlabel": xlabel, "ylabel": ylabel,
        "cleanSpines": clean_spines, "showGrid": show_grid, "transparent": transparent,
    }

    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.backends.backend_svg import FigureCanvasSVG
        from matplotlib.figure import Figure

        with _CHART_LOCK:
            matplotlib.rcParams["svg.fonttype"] = "none" if spec.get("editableText") else "path"
            ensure_cjk_fonts()
            fchain = family_chain(opts["fontFamily"])
            if is_serif_family(opts["fontFamily"]):
                matplotlib.rcParams["font.family"] = "serif"
                matplotlib.rcParams["font.serif"] = fchain
            else:
                matplotlib.rcParams["font.family"] = "sans-serif"
                matplotlib.rcParams["font.sans-serif"] = fchain
            matplotlib.rcParams["axes.unicode_minus"] = False
            matplotlib.rcParams["mathtext.fontset"] = "stix"

            fig = Figure(figsize=(width_px / 100.0, height_px / 100.0), dpi=100)
            FigureCanvasSVG(fig)
            if transparent:
                fig.patch.set_alpha(0.0)
            else:
                fig.patch.set_facecolor("#ffffff")

            plot_warnings: List[str] = []
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                if chart_type in PRO_CHART_TYPES:
                    render_pro_chart_into_figure(fig, chart_type, headers, rows, colors, cmap_name, opts)
                elif chart_type in ADVANCED_CHART_TYPES:
                    adv_opts = {
                        **opts, "title": title, "xlabel": xlabel, "ylabel": ylabel,
                        "cleanSpines": clean_spines, "showGrid": show_grid, "transparent": transparent,
                    }
                    render_advanced_into_figure(fig, chart_type, headers, rows, colors, cmap_name, adv_opts)
                    apply_advanced_layout(fig, chart_type, title, borderless=opts["borderless"])
                else:
                    ax = fig.add_subplot(111, projection="polar") if chart_type == "radar" else fig.add_subplot(111)
                    ax.patch.set_alpha(0.0 if transparent else 1.0)
                    if not transparent:
                        ax.patch.set_facecolor("#ffffff")
                    draw_map = {
                        "scatter": _draw_scatter, "bar_err": _draw_bar_err, "line_band": _draw_line_band,
                        "box_jitter": _draw_box_jitter, "violin": _draw_violin, "radar": _draw_radar,
                        "roc": _draw_roc, "hist_kde": _draw_hist_kde, "waveform": _draw_waveform,
                        "pie": _draw_pie, "hbar": _draw_hbar, "area": _draw_area,
                        "bubble": _draw_bubble, "waterfall": _draw_waterfall, "funnel": _draw_funnel, "dumbbell": draw_dumbbell_chart,
                    }
                    if chart_type == "heatmap":
                        _draw_heatmap(fig, ax, headers, rows, cmap_name, opts)
                    else:
                        draw_map[chart_type](ax, headers, rows, colors, opts)
                    eff_title = "" if opts["borderless"] else title
                    if chart_type in ("radar", "pie", "funnel"):
                        if eff_title:
                            ax.set_title(eff_title, fontsize=font_size + 1.2, fontweight="bold", color="#111827", pad=12 if chart_type == "radar" else 8)
                    else:
                        g_axis = "both" if chart_type in ("scatter", "bubble", "roc") else ("x" if chart_type in ("hbar", "dumbbell") else "y")
                        _style_axes(
                            ax, eff_title if chart_type not in ("bubble", "dumbbell") else "", "" if opts["borderless"] else xlabel, "" if opts["borderless"] else ylabel,
                            clean_spines=(clean_spines and chart_type != "heatmap"),
                            show_grid=(show_grid and chart_type != "heatmap"),
                            font_size=font_size, grid_axis=g_axis,
                        )
                        if chart_type in ("bubble", "dumbbell") and eff_title:
                            ax.set_title(eff_title, fontsize=font_size + 1.4, fontweight="bold", color="#111827", pad=22)
                    if opts["borderless"]:
                        ax.set_xticks([]); ax.set_yticks([])
                        for sp in ax.spines.values():
                            sp.set_visible(False)
                        fig.subplots_adjust(left=0.02, right=0.98, bottom=0.03, top=0.97)
                    else:
                        enforce_figure_font_tiers(fig, locked_tiers)
                        fig.tight_layout(pad=0.65)
                if locked_tiers:
                    enforce_figure_font_tiers(fig, locked_tiers)
                buf = io.BytesIO()
                fig.savefig(buf, format="svg", transparent=transparent)
                raw = buf.getvalue().decode("utf-8")
                for w in caught:
                    msg = str(w.message).strip()
                    if msg and ("Glyph" in msg or "Tight layout" in msg or "divide" in msg.lower() or "统计真实性" in msg):
                        if msg not in plot_warnings:
                            plot_warnings.append(msg[:120])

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

        sig_hash = hashlib.sha1(f"{chart_type}|{palette_id}|{title}|{spec.get('csvData','')}|{width_px}|{height_px}|{opts['borderless']}|{locked_tiers}".encode("utf-8")).hexdigest()[:8]
        svg = _namespace_svg_ids(svg, f"ch{sig_hash}")
        svg = re.sub(r'xlink:href="(#[^"]+)"', r'xlink:href="\1" href="\1"', svg)
        svg = re.sub(r'\s+(?:width|height)="[^"]+"', "", svg, count=2)
        svg = svg.replace("<svg ", '<svg preserveAspectRatio="xMidYMid meet" ', 1)

        inner = re.sub(r"^<svg[^>]*>", "", svg, count=1)
        inner = re.sub(r"</svg>\s*$", "", inner, count=1).strip()

        return {
            "ok": True, "chartType": chart_type, "svg": svg, "innerGroup": inner, "nPoints": int(spec.get("_presetNPoints") or len(rows)),
            "rawW": rw, "rawH": rh, "width": round(width_px, 1), "height": round(height_px, 1),
            "fontTiers": locked_tiers,
            "warnings": plot_warnings, "qualityPass": len(plot_warnings) == 0,
        }
    except (ValueError, RuntimeError, IndexError, TypeError) as exc:
        LOGGER.warning("Chart render failed (%s): %s", chart_type, exc)
        return {"ok": False, "code": "ERR_CHART_DATA", "error": f"图表数据或格式有误：{exc}"}
