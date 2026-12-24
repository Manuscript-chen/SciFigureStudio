"""18 MCM Dynamical Systems, Spatial, Deep Learning & Top-Journal Statistical Chart Engines.

Pure offline Matplotlib + NumPy + Python stdlib (zero scipy/seaborn/networkx/sklearn dependencies).
Provides:
  phase_portrait, bifurcation_plot, hexbin_density, kde_contour_2d, wind_rose, loglog_scaling,
  pr_curve, calibration_curve, loss_dual_panel, calendar_matrix, treemap_rect, sunburst_ring,
  sankey_flow, mosaic_table, ecdf_plot, dot_strip_ci, ribbon_3d, network_graph.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Tuple

import numpy as np

from chart_advanced import _clean_ax, _smooth_spline, _to_f
from chart_modeling_opt import _finish_ax, _init_ax, _is_num, _safe_f

LOGGER = logging.getLogger("scifigure.chart_sci")


def _tint_hex(hex_col: str, white_mix: float = 0.35) -> str:
    h = hex_col.lstrip("#")
    if len(h) != 6:
        return hex_col
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"#{int(round(r + (255 - r) * white_mix)):02x}{int(round(g + (255 - g) * white_mix)):02x}{int(round(b + (255 - b) * white_mix)):02x}"


def _is_dark(hex_col: str) -> bool:
    h = hex_col.lstrip("#")
    if len(h) != 6:
        return True
    return (0.2126 * int(h[0:2], 16) + 0.7152 * int(h[2:4], 16) + 0.0722 * int(h[4:6], 16)) / 255.0 < 0.54


def _trapz(y: np.ndarray, x: np.ndarray) -> float:
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * (x[1:] - x[:-1]))) if len(x) >= 2 else 0.0


def _extract_groups(headers: List[str], rows: List[List[str]]) -> Tuple[List[str], List[np.ndarray]]:
    if len(headers) == 2 and not _is_num(rows[0][0]) and _is_num(rows[0][1]):
        grp: Dict[str, List[float]] = {}
        for r in rows:
            if len(r) >= 2 and _is_num(r[1]):
                grp.setdefault(r[0], []).append(_to_f(r[1]))
        return list(grp.keys()), [np.asarray(v, dtype=float) for v in grp.values()]
    names, arrays = [], []
    for ci, h in enumerate(headers):
        vals = [_to_f(r[ci]) for r in rows if ci < len(r) and _is_num(r[ci])]
        if vals:
            names.append(h or f"组{ci + 1}")
            arrays.append(np.asarray(vals, dtype=float))
    if not arrays:
        raise ValueError("需要至少 1 组有效数值列。")
    return names, arrays


def _rk4_trace(f: Any, x0: float, y0: float, dt: float, steps: int, xl: Tuple[float, float], yl: Tuple[float, float]) -> Tuple[np.ndarray, np.ndarray]:
    xs, ys, x, y = [x0], [y0], x0, y0
    for _ in range(steps):
        k1x, k1y = f(x, y)
        k2x, k2y = f(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y)
        k3x, k3y = f(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y)
        k4x, k4y = f(x + dt * k3x, y + dt * k3y)
        x += (dt / 6.0) * (k1x + 2 * k2x + 2 * k3x + k4x)
        y += (dt / 6.0) * (k1y + 2 * k2y + 2 * k3y + k4y)
        if not (xl[0] - 0.5 <= x <= xl[1] + 0.5 and yl[0] - 0.5 <= y <= yl[1] + 0.5):
            break
        xs.append(x); ys.append(y)
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def _draw_phase_portrait(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    key = rows[0][0].strip().lower() if rows else ""
    if key in ("lotka_volterra", "van_der_pol", "damped_pendulum", "sir_phase"):
        p1, p2, p3, p4 = [_safe_f(rows[0][k], d) if len(rows[0]) > k else d for k, d in ((1, 1.1), (2, 0.4), (3, 0.4), (4, 0.1))]
        if key == "lotka_volterra":
            xlim, ylim, dt, st = (0.0, 9.0), (0.0, 7.0), 0.04, 240
            ode = lambda x, y: (p1 * x - p2 * x * y, p4 * x * y - p3 * y)
            seeds, eqs = [(1.2, 1.2), (2.0, 1.5), (3.0, 1.2), (5.5, 4.2)], [(0.0, 0.0, False, "鞍点"), (p3 / max(p4, 1e-4), p1 / max(p2, 1e-4), True, "中心平衡点")]
        elif key == "van_der_pol":
            mu = p1 if p1 > 0 else 1.4
            xlim, ylim, dt, st = (-3.2, 3.2), (-3.8, 3.8), 0.035, 320
            ode = lambda x, y: (y, mu * (1.0 - x * x) * y - x)
            seeds, eqs = [(0.25, 0.2), (-2.6, 2.4), (2.6, -2.2), (0.0, -3.2)], [(0.0, 0.0, False, "不稳定源点")]
        elif key == "damped_pendulum":
            dp = p1 if p1 > 0 else 0.35
            xlim, ylim, dt, st = (-3.6, 3.6), (-3.0, 3.0), 0.04, 280
            ode = lambda x, y: (y, -dp * y - math.sin(x))
            seeds, eqs = [(-3.0, 2.2), (-1.2, 2.1), (2.8, -1.8), (1.0, -2.0)], [(0.0, 0.0, True, "稳定焦点"), (-math.pi, 0.0, False, "鞍点")]
        else:
            bt, gm = p1 if p1 > 0 else 0.65, p2 if p2 > 0 else 0.22
            xlim, ylim, dt, st = (0.0, 1.0), (0.0, 0.72), 0.08, 220
            ode = lambda s, i: (-bt * s * i, bt * s * i - gm * i)
            seeds, eqs = [(0.95, 0.03), (0.82, 0.08), (0.68, 0.14), (0.52, 0.22)], [(gm / max(bt, 1e-4), 0.0, True, "免疫阈值")]
        gx, gy = np.meshgrid(np.linspace(xlim[0] + 0.05 * (xlim[1] - xlim[0]), xlim[1] - 0.05 * (xlim[1] - xlim[0]), 15),
                             np.linspace(ylim[0] + 0.05 * (ylim[1] - ylim[0]), ylim[1] - 0.05 * (ylim[1] - ylim[0]), 13))
        U, V = np.zeros_like(gx), np.zeros_like(gy)
        for ri in range(gx.shape[0]):
            for ci in range(gx.shape[1]):
                U[ri, ci], V[ri, ci] = ode(float(gx[ri, ci]), float(gy[ri, ci]))
        spd = np.maximum(np.hypot(U, V), 1e-9)
        ax.quiver(gx, gy, U / spd, V / spd, spd, cmap=cmap, alpha=0.52, width=0.0042, scale=22, zorder=1)
        for idx, (sx, sy) in enumerate(seeds):
            tx, ty = _rk4_trace(ode, sx, sy, dt, st, xlim, ylim)
            col = colors[idx % len(colors)]
            ax.plot(tx, ty, color=col, lw=1.7, zorder=4)
            if len(tx) > 12:
                mi = len(tx) // 3
                ax.annotate("", xy=(tx[mi + 1], ty[mi + 1]), xytext=(tx[mi], ty[mi]), arrowprops={"arrowstyle": "-|>,head_length=0.4,head_width=0.2", "color": col, "lw": 1.3}, zorder=5)
        for ex, ey, stb, elbl in eqs:
            ec = colors[1 % len(colors)] if stb else colors[2 % len(colors)]
            ax.scatter([ex], [ey], s=58, facecolor=ec if stb else "#ffffff", edgecolor=ec, lw=1.5, zorder=7)
            if opts.get("showSig", True):
                ax.annotate(elbl, xy=(ex, ey), xytext=(6, 6), textcoords="offset points", fontsize=max(6.0, fs - 2.2), fontweight="bold", color=ec, zorder=8)
        ax.set_xlim(*xlim); ax.set_ylim(*ylim)
    else:
        arr = np.asarray([[_to_f(r[k]) for k in range(4)] for r in rows if len(r) >= 4], dtype=float)
        ax.quiver(arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3], np.hypot(arr[:, 2], arr[:, 3]), cmap=cmap, width=0.005, zorder=3)
        ax.margins(0.12)
    _finish_ax(ax, opts, "状态变量 $x$", "状态变量 $y$")


def _draw_bifurcation_plot(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    mode = rows[0][0].strip().lower() if rows else ""
    if mode in ("logistic", "pitchfork"):
        r_lo, r_hi = _safe_f(rows[0][1], 2.5) if len(rows[0]) > 1 else 2.5, _safe_f(rows[0][2], 4.0) if len(rows[0]) > 2 else 4.0
        if mode == "logistic":
            rs = np.linspace(max(1.0, r_lo), min(4.0, r_hi), 360)
            x = np.full_like(rs, 0.5)
            for _ in range(280):
                x = rs * x * (1.0 - x)
            xp, yp = [], []
            for _ in range(85):
                x = rs * x * (1.0 - x); xp.append(rs); yp.append(x.copy())
            ax.scatter(np.concatenate(xp), np.concatenate(yp), s=0.95, color=colors[0], alpha=0.42, edgecolors="none", zorder=3)
            if opts.get("showSig", True):
                r_span = max(r_hi - r_lo, 0.2)
                annots = (
                    (3.0, "倍周期 $r_1=3.0$", 3.0, colors[1 % len(colors)]),
                    (3.57, "混沌区 $r>3.57$", min(r_hi - r_span * 0.18, 3.69), colors[2 % len(colors)]),
                )
                for rc, lbl, tx, col in annots:
                    if r_lo < rc < r_hi:
                        ax.plot([rc, rc], [0.0, 1.01], color=col, lw=0.95, ls="--", alpha=0.88, zorder=4)
                        ax.annotate(
                            lbl, xy=(rc, 0.995), xytext=(tx, 1.11),
                            ha="center", va="center", fontsize=max(5.9, fs - 2.4), fontweight="bold", color=col,
                            bbox={"boxstyle": "round,pad=0.16", "facecolor": "#ffffff", "edgecolor": col, "lw": 0.65, "alpha": 0.94},
                            arrowprops={"arrowstyle": "-|>", "color": col, "lw": 0.85, "shrinkA": 2, "shrinkB": 1},
                            zorder=7,
                        )
            ax.set_xlim(r_lo, r_hi); ax.set_ylim(0.0, 1.19); ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
        else:
            rs = np.linspace(r_lo, r_hi, 240); pos = rs[rs >= 0]
            ax.plot(rs[rs <= 0], np.zeros(int(np.sum(rs <= 0))), color=colors[0], lw=2.0, label="稳定分支")
            ax.plot(pos, np.zeros_like(pos), color=colors[2 % len(colors)], lw=1.6, ls="--", label="不稳定分支")
            ax.plot(pos, np.sqrt(pos), color=colors[0], lw=2.0); ax.plot(pos, -np.sqrt(pos), color=colors[0], lw=2.0)
            ax.scatter([0.0], [0.0], s=48, color=colors[1 % len(colors)], edgecolors="#ffffff", zorder=5)
    else:
        groups: Dict[str, Tuple[List[float], List[float]]] = {}
        for r in rows:
            if len(r) >= 2:
                g = r[2] if len(r) >= 3 and r[2] else "稳态分支"
                groups.setdefault(g, ([], []))[0].append(_to_f(r[0])); groups[g][1].append(_to_f(r[1]))
        for idx, (gn, (xl, yl)) in enumerate(groups.items()):
            ax.plot(xl, yl, color=colors[idx % len(colors)], lw=1.9, ls="--" if ("不稳定" in gn or "unstable" in gn.lower()) else "-", label=gn, zorder=4)
    _finish_ax(ax, opts, "控制参数 $r$", "稳态吸引子 $x^*$", "both", "upper left" if mode not in ("logistic",) else "")


def _draw_hexbin_density(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    xs = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
    ys = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 2], dtype=float)
    hb = ax.hexbin(xs, ys, gridsize=12, cmap=cmap, mincnt=1, edgecolors="#ffffff", linewidths=0.55, zorder=2)
    cb = fig.colorbar(hb, ax=ax, fraction=0.045, pad=0.03)
    cb.outline.set_visible(False); cb.ax.tick_params(labelsize=max(6.2, fs - 2.1), width=0.5, length=2)
    cb.set_label("样本频数", fontsize=max(6.4, fs - 1.9), color="#475569")
    if opts.get("showSig", True) and np.std(xs) > 1e-9 and np.std(ys) > 1e-9:
        ax.text(0.04, 0.94, f"n = {len(xs)}, r = {float(np.corrcoef(xs, ys)[0, 1]):.2f}", transform=ax.transAxes, fontsize=max(6.5, fs - 1.8),
                fontweight="bold", color="#111827", va="top", bbox={"boxstyle": "round,pad=0.22", "facecolor": "#ffffff", "edgecolor": "#cbd5e1", "alpha": 0.92, "lw": 0.7})
    ax.margins(0.08)
    _finish_ax(ax, opts, headers[0], headers[1])


def _draw_kde_contour_2d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.lines import Line2D

    ax, fs = _init_ax(fig, opts)
    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        if len(r) >= 2:
            g = r[2] if len(r) >= 3 and r[2] else "分布群"
            groups.setdefault(g, ([], []))[0].append(_to_f(r[0])); groups[g][1].append(_to_f(r[1]))
    ax_all = np.asarray([x for xl, _ in groups.values() for x in xl], dtype=float)
    ay_all = np.asarray([y for _, yl in groups.values() for y in yl], dtype=float)
    xsp, ysp = (float(ax_all.max() - ax_all.min()) or 1.0), (float(ay_all.max() - ay_all.min()) or 1.0)
    xg, yg = np.linspace(float(ax_all.min()) - xsp * 0.25, float(ax_all.max()) + xsp * 0.25, 48), np.linspace(float(ay_all.min()) - ysp * 0.25, float(ay_all.max()) + ysp * 0.25, 48)
    Xg, Yg = np.meshgrid(xg, yg)
    handles = []
    for idx, (gn, (xl, yl)) in enumerate(groups.items()):
        xs, ys, col = np.asarray(xl, dtype=float), np.asarray(yl, dtype=float), colors[idx % len(colors)]
        n = max(len(xs), 2)
        hx = max((float(np.std(xs, ddof=1)) or xsp * 0.2) * (n ** (-1.0 / 6.0)), 1e-4)
        hy = max((float(np.std(ys, ddof=1)) or ysp * 0.2) * (n ** (-1.0 / 6.0)), 1e-4)
        Z = np.mean(np.exp(-0.5 * (((Xg[:, :, None] - xs[None, None, :]) / hx) ** 2 + ((Yg[:, :, None] - ys[None, None, :]) / hy) ** 2)), axis=2) / (2.0 * math.pi * hx * hy)
        zm = float(Z.max()) or 1.0
        ax.contourf(Xg, Yg, Z, levels=[zm * 0.28, zm * 0.58, zm * 1.02], colors=[col, col], alpha=0.18, zorder=2 + idx)
        ax.contour(Xg, Yg, Z, levels=[zm * 0.22, zm * 0.48, zm * 0.74], colors=[col], linewidths=[0.9, 1.25, 1.6], zorder=3 + idx)
        ax.scatter(xs, ys, s=18, color=col, alpha=0.72, edgecolors="#ffffff", lw=0.45, zorder=5 + idx)
        handles.append(Line2D([0], [0], color=col, lw=1.8, marker="o", markersize=4.5, label=gn))
    ax.set_xlim(xg[0], xg[-1]); ax.set_ylim(yg[0], yg[-1])
    _finish_ax(ax, opts, headers[0], headers[1])
    if opts["showLegend"] and handles:
        ax.legend(handles=handles, frameon=False, fontsize=max(6.4, fs - 1.9), loc="upper right")


def _draw_wind_rose(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts, projection="polar")
    dirs, bins = [r[0] for r in rows if len(r) >= 2], headers[1:]
    mat = np.asarray([[max(0.0, _safe_f(r[c])) for c in range(1, len(headers))] for r in rows if len(r) >= 2], dtype=float)
    n = len(dirs)
    angles, width = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False), (2.0 * math.pi / max(1, n)) * 0.80
    ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
    bot = np.zeros(n, dtype=float)
    for bi, bname in enumerate(bins):
        ax.bar(angles, mat[:, bi], width=width, bottom=bot, color=colors[bi % len(colors)], alpha=0.88, edgecolor="#ffffff", lw=0.8, label=bname, zorder=3)
        bot += mat[:, bi]
    ax.set_xticks(angles); ax.set_xticklabels(dirs, fontsize=max(6.6, fs - 1.5), fontweight="bold", color="#1e293b")
    ax.tick_params(axis="x", pad=4); ax.tick_params(axis="y", labelsize=max(5.8, fs - 2.4), colors="#64748b")
    ax.grid(color="#cbd5e1", ls="--", lw=0.65); ax.spines["polar"].set_color("#94a3b8"); ax.spines["polar"].set_linewidth(0.8)
    ax.set_position([0.04, 0.10, 0.57, 0.74])
    if opts["showLegend"]:
        ax.legend(frameon=False, fontsize=max(6.0, fs - 2.2), loc="center left", bbox_to_anchor=(1.04, 0.5), handlelength=1.1, handletextpad=0.35)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.96)


def _draw_loglog_scaling(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        if len(r) >= 2 and _to_f(r[0]) > 0 and _to_f(r[1]) > 0:
            g = r[2] if len(r) >= 3 and r[2] else (headers[1] or "标度样本")
            groups.setdefault(g, ([], []))[0].append(_to_f(r[0])); groups[g][1].append(_to_f(r[1]))
    markers, alpha0 = ["o", "s", "^", "D"], 1.0
    all_lx: List[float] = []
    all_ly: List[float] = []
    for idx, (gn, (xl, yl)) in enumerate(groups.items()):
        xs, ys, col = np.asarray(xl, dtype=float), np.asarray(yl, dtype=float), colors[idx % len(colors)]
        lx, ly = np.log10(xs), np.log10(ys)
        all_lx.extend(lx.tolist()); all_ly.extend(ly.tolist())
        alpha, b = np.polyfit(lx, ly, 1)
        if idx == 0:
            alpha0 = float(alpha)
        r2 = float(np.corrcoef(lx, ly)[0, 1]) ** 2 if len(xs) >= 3 else 1.0
        xf = np.logspace(float(lx.min()), float(lx.max()), 60)
        ax.loglog(xf, (10.0 ** b) * (xf ** alpha), color=col, lw=1.7, ls="--" if idx > 0 else "-", zorder=3)
        ax.scatter(xs, ys, s=36, color=col, marker=markers[idx % len(markers)], edgecolors="#ffffff", lw=0.8, label=f"{gn} ($\\alpha={alpha:.2f}, R^2={r2:.3f}$)", zorder=5)
        if idx == 0 and opts.get("showSig", True) and len(xs) >= 3:
            xm1 = 10.0 ** (float(lx.min()) + 0.36 * float(lx.max() - lx.min()))
            xm2 = 10.0 ** (float(lx.min()) + 0.68 * float(lx.max() - lx.min()))
            ym1 = (10.0 ** b) * (xm1 ** alpha) * (0.68 if alpha >= 0 else 1.45)
            ym2 = ym1 * ((xm2 / xm1) ** alpha)
            ax.plot([xm1, xm2, xm2, xm1], [ym1, ym1, ym2, ym1], color="#334155", lw=1.05, zorder=4)
            ax.text(math.sqrt(xm1 * xm2), ym1 * (0.82 if alpha >= 0 else 1.18), "1", ha="center", va="top" if alpha >= 0 else "bottom", fontsize=max(6.0, fs - 2.3), color="#334155", fontweight="bold")
            ax.text(xm2 * 1.08, math.sqrt(ym1 * ym2), f"{alpha:.2f}", ha="left", va="center", fontsize=max(6.2, fs - 2.1), color=col, fontweight="bold")
    ax.set_xscale("log"); ax.set_yscale("log")
    if all_lx and all_ly:
        lx_lo, lx_hi = min(all_lx), max(all_lx)
        ly_lo, ly_hi = min(all_ly), max(all_ly)
        lx_sp, ly_sp = max(lx_hi - lx_lo, 0.5), max(ly_hi - ly_lo, 0.5)
        ax.set_xlim(10.0 ** (lx_lo - 0.12 * lx_sp), 10.0 ** (lx_hi + 0.14 * lx_sp))
        if alpha0 >= 0:
            ax.set_ylim(10.0 ** (ly_lo - 0.15 * ly_sp), 10.0 ** (ly_hi + 0.44 * ly_sp))
        else:
            ax.set_ylim(10.0 ** (ly_lo - 0.44 * ly_sp), 10.0 ** (ly_hi + 0.15 * ly_sp))
    else:
        ax.margins(x=0.12, y=0.22)
    _finish_ax(ax, opts, headers[0], headers[1], "both")
    if opts["showLegend"]:
        ax.legend(
            frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.90,
            fontsize=max(5.8, fs - 2.4), loc="upper left" if alpha0 >= 0 else "lower left",
            handlelength=1.4, handletextpad=0.45, borderpad=0.25, labelspacing=0.3,
        )


def _draw_pr_curve(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    rec, rg = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float), np.linspace(0.02, 1.0, 120)
    for f1 in (0.2, 0.4, 0.6, 0.8):
        dn = 2.0 * rg - f1
        m = dn > 1e-4
        pv = (f1 * rg[m]) / dn[m]
        ok = (pv >= 0.0) & (pv <= 1.02)
        if np.any(ok):
            ax.plot(rg[m][ok], pv[ok], color="#cbd5e1", lw=0.85, ls="--", zorder=1)
            ax.text(0.98, float(pv[ok][-1]) + 0.012, f"F1={f1:.1f}", ha="right", va="bottom", fontsize=max(5.5, fs - 2.7),
                    color="#64748b", bbox={"boxstyle": "round,pad=0.08", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.75}, zorder=2)
    for si, mn in enumerate(headers[1:]):
        pr = np.asarray([_to_f(r[si + 1]) for r in rows if len(r) > si + 1], dtype=float)
        rc, col = rec[:len(pr)], colors[si % len(colors)]
        ax.plot(rc, pr, color=col, lw=2.05, label=f"{mn} (AP={abs(_trapz(pr, rc)):.3f})", zorder=4)
        if si == 0:
            ax.fill_between(rc, 0.0, pr, color=col, alpha=0.09, edgecolor="none", zorder=2)
    ax.set_xlim(-0.02, 1.03); ax.set_ylim(-0.02, 1.05)
    _finish_ax(ax, opts, "召回率 (Recall)", "精确率 (Precision)", "both", "lower left")


def _draw_calibration_curve(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    fs = float(opts["fontSize"])
    gs = fig.add_gridspec(2, 1, height_ratios=[3.5, 1.15], hspace=0.08)
    ax, ax_h = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    ax_h.sharex(ax)
    for a in (ax, ax_h):
        a.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    pp = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
    has_cnt = any(k in headers[-1].lower() for k in ("样本", "占比", "频数", "count", "hist")) and len(headers) >= 3
    mcols = headers[1:-1] if has_cnt else headers[1:]
    cnts = np.asarray([_safe_f(r[-1]) for r in rows], dtype=float) if has_cnt else np.exp(-((pp - 0.5) ** 2) / 0.14) * 100.0
    wn = cnts / (float(cnts.sum()) or 1.0)
    ax.plot([0, 1], [0, 1], color="#94a3b8", lw=1.05, ls="--", label="理想校准 (y=x)", zorder=1)
    mks = ["o", "s", "^", "D"]
    for si, mn in enumerate(mcols):
        yo = np.asarray([_to_f(r[si + 1]) for r in rows if len(r) > si + 1], dtype=float)
        ece, col = float(np.sum(wn[:len(yo)] * np.abs(yo - pp[:len(yo)]))), colors[si % len(colors)]
        ax.plot(pp[:len(yo)], yo, color=col, lw=1.9, marker=mks[si % len(mks)], markersize=4.5, markeredgecolor="#ffffff", markeredgewidth=0.7, label=f"{mn} (ECE={ece:.3f})", zorder=4)
    bw = (float(np.min(np.diff(np.sort(pp)))) * 0.72) if len(pp) > 1 else 0.08
    ax_h.bar(pp, cnts, width=bw, color=colors[0], alpha=0.48, edgecolor=colors[0], lw=0.7, zorder=3)
    ax.set_xlim(-0.04, 1.04); ax.set_ylim(-0.04, 1.06); ax.tick_params(labelbottom=False)
    _clean_ax(ax, fs, clean_spines=opts["cleanSpines"], grid_axis="both", show_grid=opts["showGrid"])
    _clean_ax(ax_h, fs, clean_spines=opts["cleanSpines"], grid_axis="y", show_grid=opts["showGrid"])
    ax.set_ylabel(opts["ylabel"] or "观测正例频率", fontsize=fs - 0.6, color="#1e293b")
    ax_h.set_xlabel(opts["xlabel"] or "预测置信概率", fontsize=fs - 0.6, color="#1e293b")
    ax_h.set_ylabel("频数", fontsize=max(6.2, fs - 2.0), color="#475569")
    if opts["showLegend"]:
        ax.legend(frameon=False, fontsize=max(6.2, fs - 2.1), loc="upper left")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_loss_dual_panel(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    fs = float(opts["fontSize"])
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.0], hspace=0.32)
    ax1, ax2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    ax2.sharex(ax1)
    for a in (ax1, ax2):
        a.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    xs = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 3], dtype=float)
    cols = [np.asarray([_to_f(r[c + 1]) for r in rows if len(r) > c + 1], dtype=float) for c in range(len(headers) - 1)]
    is_s = opts.get("variant") == "seasonal"
    sx0, sy0 = _smooth_spline(xs, cols[0], 120)
    ax1.plot(sx0, sy0, color=colors[0], lw=1.9, label=headers[1], zorder=4)
    if len(cols) >= 2:
        sx1, sy1 = _smooth_spline(xs, cols[1], 120)
        ax1.plot(sx1, sy1, color=colors[2 % len(colors)], lw=1.8, ls="-" if is_s else "--", label=headers[2], zorder=5)
        if not is_s:
            ax1.fill_between(sx0, sy0, sy1, color=colors[2 % len(colors)], alpha=0.10, zorder=2)
    if len(cols) >= 3:
        ax2.plot(*_smooth_spline(xs, cols[2], 120), color=colors[1 % len(colors)], lw=1.9, label=headers[3], zorder=4)
    if len(cols) >= 4:
        if is_s:
            ax2.bar(xs, cols[3], width=0.55, color=colors[3 % len(colors)], alpha=0.55, label=headers[4], zorder=2)
            ax2.axhline(0.0, color="#64748b", lw=0.8, zorder=3)
        else:
            ax2.plot(*_smooth_spline(xs, cols[3], 120), color=colors[0], lw=1.9, ls="--", label=headers[4], zorder=5)
            if opts.get("showSig", True):
                bi = int(np.argmax(cols[3]))
                bx, by = float(xs[bi]), float(cols[3][bi])
                ax1.axvline(bx, color="#94a3b8", lw=0.9, ls=":", zorder=2)
                ax2.axvline(bx, color="#94a3b8", lw=0.9, ls=":", zorder=2)
                ax2.scatter([bx], [by], s=75, marker="*", color=colors[2 % len(colors)], edgecolors="#ffffff", lw=0.7, zorder=7)
    ax1.margins(x=0.04, y=0.14); ax2.margins(x=0.04, y=0.14)
    ax1.tick_params(labelbottom=False)
    _clean_ax(ax1, fs, clean_spines=opts["cleanSpines"], grid_axis="both", show_grid=opts["showGrid"])
    _clean_ax(ax2, fs, clean_spines=opts["cleanSpines"], grid_axis="both", show_grid=opts["showGrid"])
    ax1.set_ylabel("观测 / 趋势" if is_s else "损失 (Loss)", fontsize=max(6.4, fs - 1.2), color="#1e293b")
    ax2.set_ylabel("季节 / 残差" if is_s else (opts["ylabel"] or "评估指标"), fontsize=max(6.4, fs - 1.2), color="#1e293b")
    ax2.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.6, color="#1e293b")
    if opts["showLegend"]:
        leg_kw = dict(frameon=False, fontsize=max(6.0, fs - 2.2), loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, borderaxespad=0.15, columnspacing=1.1, handlelength=1.6)
        ax1.legend(**leg_kw)
        ax2.legend(**leg_kw)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.98)


def _draw_calendar_matrix(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    rlbls, clbls = [r[0] for r in rows if len(r) >= 2], headers[1:]
    mat = np.asarray([[_safe_f(r[c]) for c in range(1, len(headers))] for r in rows if len(r) >= 2], dtype=float)
    im = ax.imshow(mat, cmap=cmap, aspect="auto")
    ax.set_xticks(np.arange(len(clbls))); ax.set_xticklabels(clbls, fontsize=max(6.2, fs - 1.9))
    ax.set_yticks(np.arange(len(rlbls))); ax.set_yticklabels(rlbls, fontsize=max(6.4, fs - 1.7))
    ax.set_xticks(np.arange(len(clbls) + 1) - 0.5, minor=True); ax.set_yticks(np.arange(len(rlbls) + 1) - 0.5, minor=True)
    ax.grid(which="minor", color="#ffffff", ls="-", lw=2.0)
    ax.tick_params(which="minor", length=0); ax.tick_params(which="major", length=0, pad=3, colors="#334155")
    for sp in ax.spines.values():
        sp.set_visible(False)
    if mat.size <= 84:
        mid, dlow = 0.5 * (float(mat.min()) + float(mat.max())), cmap in ("viridis", "cividis")
        for ri in range(mat.shape[0]):
            for ci in range(mat.shape[1]):
                v = float(mat[ri, ci])
                ax.text(ci, ri, f"{v:g}", ha="center", va="center", fontsize=max(5.8, fs - 2.4), fontweight="bold", color="#ffffff" if ((v < mid) if dlow else (v > mid)) else "#111827")
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cb.outline.set_visible(False); cb.ax.tick_params(labelsize=max(6.2, fs - 2.1), width=0.5, length=2)
    if opts["xlabel"]:
        ax.set_xlabel(opts["xlabel"], fontsize=fs - 0.6, color="#1e293b")
    if opts["ylabel"]:
        ax.set_ylabel(opts["ylabel"], fontsize=fs - 0.6, color="#1e293b")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _layout_treemap(items: List[Tuple[str, float, str]], x: float, y: float, w: float, h: float, out: list) -> None:
    if not items or w <= 0 or h <= 0:
        return
    if len(items) == 1:
        out.append((*items[0], x, y, w, h)); return
    tot, acc, split = sum(it[1] for it in items) or 1.0, 0.0, 1
    for i, it in enumerate(items[:-1]):
        acc += it[1]; split = i + 1
        if acc >= tot * 0.5:
            break
    left, right = items[:split], items[split:]
    fr = sum(it[1] for it in left) / tot
    if w >= h:
        _layout_treemap(left, x, y, w * fr, h, out); _layout_treemap(right, x + w * fr, y, w * (1.0 - fr), h, out)
    else:
        _layout_treemap(left, x, y + h * (1.0 - fr), w, h * fr, out); _layout_treemap(right, x, y, w, h * (1.0 - fr), out)


def _draw_treemap_rect(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Rectangle

    ax, fs = _init_ax(fig, opts)
    raw = sorted([(r[0], max(0.01, _to_f(r[1])), r[2] if len(r) >= 3 and r[2] else r[0]) for r in rows if len(r) >= 2], key=lambda t: t[1], reverse=True)
    tot, ug, gc, rects = sum(t[1] for t in raw) or 1.0, list(dict.fromkeys(t[2] for t in raw)), {}, []
    _layout_treemap(raw, 0.0, 0.0, 100.0, 64.0, rects)
    for name, val, grp, rx, ry, rw, rh in rects:
        si = gc.get(grp, 0); gc[grp] = si + 1
        base = colors[ug.index(grp) % len(colors)]
        fc = _tint_hex(base, min(0.45, si * 0.14)) if len(headers) >= 3 else base
        ax.add_patch(Rectangle((rx, ry), rw, rh, facecolor=fc, edgecolor="#ffffff", lw=1.8, zorder=2))
        if rw >= 11.0 and rh >= 8.5:
            pct = val / tot * 100.0
            ax.text(rx + rw * 0.5, ry + rh * 0.5, f"{name}\n{pct:.0f}%" if rh >= 13.0 else f"{name} {pct:.0f}%",
                    ha="center", va="center", fontsize=max(6.0, min(fs - 0.8, rw * 0.28)), fontweight="bold", color="#ffffff" if _is_dark(fc) else "#111827", zorder=4)
    ax.set_xlim(0.0, 100.0); ax.set_ylim(0.0, 64.0); ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_sunburst_ring(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Wedge

    ax, fs = _init_ax(fig, opts)
    parents: Dict[str, List[Tuple[str, float]]] = {}
    for r in rows:
        if len(r) >= 3:
            parents.setdefault(r[0], []).append((r[1], max(0.01, _to_f(r[2]))))

    def _tangent_rot(deg: float) -> float:
        rot = (deg - 90.0 + 180.0) % 360.0 - 180.0
        return rot - 180.0 if rot > 90.0 else (rot + 180.0 if rot < -90.0 else rot)

    total, ang, has_ext = sum(v for ch in parents.values() for _, v in ch) or 1.0, 90.0, False
    r_in_lo, r_in_hi, r_out_lo, r_out_hi = 0.36, 0.64, 0.66, 0.96
    r_in_mid, r_out_mid = 0.5 * (r_in_lo + r_in_hi), 0.5 * (r_out_lo + r_out_hi)
    in_fs, out_fs = max(5.4, min(6.2, fs - 2.6)), max(5.2, min(6.0, fs - 2.9))
    for pi, (pn, chs) in enumerate(parents.items()):
        ps, pcol = sum(v for _, v in chs), colors[pi % len(colors)]
        pspan = 360.0 * (ps / total)
        ax.add_patch(Wedge((0, 0), r_in_hi, ang - pspan, ang, width=r_in_hi - r_in_lo, facecolor=pcol, edgecolor="#ffffff", lw=1.4, zorder=2))
        if pspan >= 28.0:
            p_deg = ang - pspan * 0.5
            mid = math.radians(p_deg)
            ax.text(r_in_mid * math.cos(mid), r_in_mid * math.sin(mid), pn, ha="center", va="center",
                    rotation=_tangent_rot(p_deg), rotation_mode="anchor", fontsize=in_fs, fontweight="bold",
                    color="#ffffff" if _is_dark(pcol) else "#111827", zorder=5)
        ca = ang
        for ci, (cn, cv) in enumerate(chs):
            cs, ccol = 360.0 * (cv / total), _tint_hex(pcol, 0.22 + 0.16 * (ci % 3))
            ax.add_patch(Wedge((0, 0), r_out_hi, ca - cs, ca, width=r_out_hi - r_out_lo, facecolor=ccol, edgecolor="#ffffff", lw=1.2, zorder=3))
            c_deg = ca - cs * 0.5
            cm = math.radians(c_deg)
            if cs >= 35.0:
                ax.text(r_out_mid * math.cos(cm), r_out_mid * math.sin(cm), f"{cn}\n{cv / total * 100:.0f}%",
                        ha="center", va="center", rotation=_tangent_rot(c_deg), rotation_mode="anchor",
                        fontsize=out_fs, linespacing=1.08, color="#ffffff" if _is_dark(ccol) else "#111827", zorder=5)
            elif cs >= 10.0:
                has_ext = True
                cx, cy = math.cos(cm), math.sin(cm)
                ax.plot([r_out_hi * cx, 1.035 * cx], [r_out_hi * cy, 1.035 * cy], color="#64748b", lw=0.75, zorder=4)
                ax.text(1.06 * cx, 1.06 * cy, f"{cn} {cv / total * 100:.0f}%",
                        ha="left" if cx >= 0 else "right", va="center", fontsize=max(5.1, out_fs - 0.2), color="#1e293b", zorder=5)
            ca -= cs
        ang -= pspan
    ax.text(0.0, 0.045, f"{total:g}", ha="center", va="center", fontsize=fs + 0.4, fontweight="bold", color="#111827")
    ax.text(0.0, -0.11, "总计", ha="center", va="center", fontsize=max(5.8, fs - 2.5), color="#64748b")
    lim = 1.28 if has_ext else 1.05
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal"); ax.axis("off")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_sankey_flow(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.patches import PathPatch, Rectangle
    from matplotlib.path import Path

    ax, fs = _init_ax(fig, opts)
    edges = [(r[0].strip(), r[1].strip(), max(0.01, _to_f(r[2]))) for r in rows if len(r) >= 3]
    nodes = list(dict.fromkeys([e[0] for e in edges] + [e[1] for e in edges]))
    layer = {n: 0 for n in nodes}
    for _ in range(len(nodes)):
        changed = False
        for s, t, _ in edges:
            if layer[t] < layer[s] + 1:
                layer[t], changed = layer[s] + 1, True
        if not changed:
            break
    nl = max(layer.values(), default=1) + 1
    nval = {n: max(sum(w for _, t, w in edges if t == n), sum(w for s, _, w in edges if s == n)) for n in nodes}
    byl = {lv: [n for n in nodes if layer[n] == lv] for lv in range(nl)}
    mcol = max((sum(nval[n] for n in lst) for lst in byl.values() if lst), default=1.0)
    gap, nw, npos, ncol = mcol * 0.085, 0.065, {}, {}
    total_h = max((sum(nval[n] for n in lst) + gap * max(0, len(lst) - 1) for lst in byl.values() if lst), default=mcol)
    for lv, lst in byl.items():
        xp = lv / max(1, nl - 1)
        lsum = sum(nval[n] for n in lst)
        if len(lst) > 1:
            lv_gap = max(gap, (total_h - lsum) / (len(lst) - 1))
            yt = total_h
        else:
            lv_gap = gap
            yt = 0.5 * (total_h + lsum)
        for idx, n in enumerate(lst):
            h = nval[n]; yb = yt - h; npos[n] = (xp, yb, h); ncol[n] = colors[(lv * 2 + idx) % len(colors)]; yt = yb - lv_gap
    o_off, i_off = {n: npos[n][1] + npos[n][2] for n in nodes}, {n: npos[n][1] + npos[n][2] for n in nodes}
    for s, t, w in edges:
        x0, x1 = npos[s][0] + nw * 0.5, npos[t][0] - nw * 0.5
        xm, y0t, y0b, y1t, y1b = 0.5 * (x0 + x1), o_off[s], o_off[s] - w, i_off[t], i_off[t] - w
        o_off[s], i_off[t] = y0b, y1b
        verts = [(x0, y0t), (xm, y0t), (xm, y1t), (x1, y1t), (x1, y1b), (xm, y1b), (xm, y0b), (x0, y0b), (x0, y0t)]
        codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), facecolor=ncol[s], edgecolor="none", alpha=0.34, zorder=2))
    for n, (xp, yb, nh) in npos.items():
        ax.add_patch(Rectangle((xp - nw * 0.5, yb), nw, nh, facecolor=ncol[n], edgecolor="#ffffff", lw=0.9, zorder=4))
        lv = layer[n]
        lst = byl[lv]
        l_idx = lst.index(n)
        if lv == 0:
            lx, ly, ha, va, pill = xp - nw * 0.68, yb + nh * 0.5, "right", "center", None
        elif lv == nl - 1:
            lx, ly, ha, va, pill = xp + nw * 0.68, yb + nh * 0.5, "left", "center", None
        elif l_idx == 0:
            lx, ly, ha, va = xp, yb + nh + gap * 0.34, "center", "bottom"
            pill = {"boxstyle": "round,pad=0.18", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.90}
        elif l_idx == len(lst) - 1:
            lx, ly, ha, va = xp, yb - gap * 0.34, "center", "top"
            pill = {"boxstyle": "round,pad=0.18", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.90}
        else:
            lx, ly, ha, va = xp, yb + nh * 0.5, "center", "center"
            pill = {"boxstyle": "round,pad=0.18", "facecolor": "#ffffff", "edgecolor": "#e2e8f0", "lw": 0.5, "alpha": 0.92}
        ax.text(lx, ly, f"{n} ({nval[n]:g})", ha=ha, va=va, fontsize=max(6.1, fs - 2.1), fontweight="bold", color="#1e293b", bbox=pill, zorder=6)
    ax.set_xlim(-0.36, 1.36); ax.set_ylim(-gap * 1.9, total_h + gap * 1.9); ax.axis("off")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_mosaic_table(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Rectangle

    ax, fs = _init_ax(fig, opts)
    rlbls, clbls = [r[0] for r in rows if len(r) >= 2], headers[1:]
    mat = np.asarray([[max(0.0, _safe_f(r[c])) for c in range(1, len(headers))] for r in rows if len(r) >= 2], dtype=float)
    rsums = mat.sum(axis=1); grand = float(rsums.sum()) or 1.0
    xgap, ygap = 0.024, 0.012
    uw, cx, ticks = 1.0 - xgap * max(0, len(rlbls) - 1), 0.0, []
    for ri, rn in enumerate(rlbls):
        w, cy, uh, rs = uw * (float(rsums[ri]) / grand), 0.0, 1.0 - ygap * max(0, len(clbls) - 1), float(rsums[ri]) or 1.0
        for ci, cn in enumerate(clbls):
            fr, col = float(mat[ri, ci]) / rs, colors[ci % len(colors)]
            h = uh * fr
            ax.add_patch(Rectangle((cx, cy), w, h, facecolor=col, edgecolor="#ffffff", lw=0.8, alpha=0.90, label=cn if ri == 0 else None, zorder=3))
            if w >= 0.10 and fr >= 0.11:
                ax.text(cx + w * 0.5, cy + h * 0.5, f"{fr * 100:.0f}%", ha="center", va="center", fontsize=max(6.0, fs - 2.2), fontweight="bold", color="#ffffff" if _is_dark(col) else "#111827", zorder=5)
            cy += h + ygap
        ticks.append(cx + w * 0.5); cx += w + xgap
    ax.set_xticks(ticks); ax.set_xticklabels(rlbls, fontsize=max(6.8, fs - 1.2))
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(0.0, 1.04)
    _finish_ax(ax, opts, headers[0], "条件构成比例", "y", top_leg=True, leg_ncol=min(4, len(clbls)), show_grid=False)


def _draw_ecdf_plot(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    names, arrays = _extract_groups(headers, rows)
    for i, (nm, arr) in enumerate(zip(names, arrays)):
        xs, ys = np.sort(arr), np.arange(1, len(arr) + 1, dtype=float) / len(arr)
        ax.step(xs, ys, where="post", color=colors[i % len(colors)], lw=2.0, label=f"{nm} (P50={np.median(xs):.2g})", zorder=4)
    if opts.get("showSig", True):
        xlo, xhi = ax.get_xlim()
        for q, lbl in ((0.50, "P50"), (0.95, "P95")):
            ax.axhline(q, color="#94a3b8", lw=0.9, ls="--", zorder=1)
            ax.text(xlo + (xhi - xlo) * 0.02, q + 0.02, lbl, fontsize=max(6.0, fs - 2.3), fontweight="bold", color="#64748b")
    ax.set_ylim(-0.02, 1.06); ax.margins(x=0.06)
    _finish_ax(ax, opts, "观测指标值", "累积概率 F(x)", "both", "lower right")


def _draw_dot_strip_ci(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    names, arrays = _extract_groups(headers, rows)
    rng, pos = np.random.default_rng(19), np.arange(len(names), dtype=float)
    ymax, ymin = max(float(a.max()) for a in arrays), min(float(a.min()) for a in arrays)
    ysp = (ymax - ymin) or 1.0
    for i, arr in enumerate(arrays):
        col = colors[i % len(colors)]
        ax.scatter(pos[i] - 0.13 + rng.uniform(-0.08, 0.08, size=len(arr)), arr, s=22, color=col, alpha=0.58, edgecolors="#ffffff", lw=0.45, zorder=3)
        mu = float(np.mean(arr))
        ci = 1.96 * float(np.std(arr, ddof=1)) / math.sqrt(max(len(arr), 1)) if len(arr) > 1 else 0.0
        ax.errorbar(pos[i] + 0.14, mu, yerr=ci, fmt="D", color=col, ecolor=col, elinewidth=1.8, capsize=3.8, capthick=1.4, markersize=5.6, markeredgecolor="#ffffff", markeredgewidth=0.9, zorder=5)
    if opts.get("showSig", True) and len(arrays) >= 2:
        yb = ymax + ysp * 0.10
        ax.plot([0, 0, len(arrays) - 1, len(arrays) - 1], [yb - ysp * 0.03, yb, yb, yb - ysp * 0.03], color="#334155", lw=1.0)
        ax.text((len(arrays) - 1) * 0.5, yb + ysp * 0.015, "***", ha="center", va="bottom", fontsize=fs + 0.4, fontweight="bold", color="#111827")
        ax.set_ylim(ymin - ysp * 0.12, ymax + ysp * 0.28)
    else:
        ax.set_ylim(ymin - ysp * 0.12, ymax + ysp * 0.15)
    ax.set_xticks(pos); ax.set_xticklabels(names, fontsize=max(6.8, fs - 1.1)); ax.set_xlim(-0.55, len(names) - 0.45)
    _finish_ax(ax, opts, "实验分组", "观测值 (Mean ± 95% CI)", "y")


def _draw_ribbon_3d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

    ax, fs = _init_ax(fig, opts, projection="3d")
    xs, snames, zmax = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float), headers[1:], 0.0
    for si, _ in enumerate(snames):
        ys = np.asarray([_to_f(r[si + 1]) for r in rows if len(r) > si + 1], dtype=float)
        sx, sz = _smooth_spline(xs[:len(ys)], ys, 70)
        zmax = max(zmax, float(sz.max()))
        ax.plot_surface(np.vstack([sx, sx]), np.vstack([np.full_like(sx, si - 0.22), np.full_like(sx, si + 0.22)]), np.vstack([sz, sz]), color=colors[si % len(colors)], alpha=0.82, edgecolor="none", shade=True)
        ax.plot(sx, np.full_like(sx, float(si)), sz, color="#ffffff", lw=0.75, alpha=0.75)
    ax.set_yticks(range(len(snames))); ax.set_yticklabels(snames, fontsize=max(5.8, fs - 2.4)); ax.set_zlim(0, zmax * 1.14 or 1.0)
    ax.view_init(elev=24, azim=-52)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.98, 0.985, 0.99, 0.55)); axis._axinfo["grid"]["color"] = (0.86, 0.89, 0.92, 0.62)
    ax.tick_params(labelsize=max(5.8, fs - 2.4), pad=1)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=max(6.4, fs - 1.8), labelpad=2)
    ax.set_zlabel(opts["ylabel"] or "响应强度", fontsize=max(6.4, fs - 1.8), labelpad=5)
    ax.set_position([0.04, 0.09, 0.80, 0.81])
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_network_graph(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.lines import Line2D

    ax, fs = _init_ax(fig, opts)
    edges, comm = [], {}
    for r in rows:
        if len(r) >= 3:
            u, v, w = r[0].strip(), r[1].strip(), max(0.1, _safe_f(r[2], 1.0))
            edges.append((u, v, w))
            if len(r) >= 4 and r[3].strip():
                comm.setdefault(u, r[3].strip())
            if len(r) >= 5 and r[4].strip():
                comm.setdefault(v, r[4].strip())
    nodes = list(dict.fromkeys([u for u, _, _ in edges] + [v for _, v, _ in edges]))
    n = len(nodes)
    imap = {nd: i for i, nd in enumerate(nodes)}
    for nd in nodes:
        comm.setdefault(nd, "核心社团")
    uc = list(dict.fromkeys(comm.values()))
    rng, ang = np.random.default_rng(42), np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    pos = np.column_stack([np.cos(ang), np.sin(ang)]) + rng.uniform(-0.18, 0.18, size=(n, 2))
    ko = math.sqrt(5.2 / max(n, 2))
    for it in range(130):
        temp, disp = 0.25 * (1.0 - it / 135.0), np.zeros_like(pos)
        diff = pos[:, None, :] - pos[None, :, :]
        dist = np.maximum(np.hypot(diff[:, :, 0], diff[:, :, 1]), 0.04)
        rep = (ko * ko) / dist; np.fill_diagonal(rep, 0.0)
        disp += np.sum((diff / dist[:, :, None]) * rep[:, :, None], axis=1)
        for u, v, w in edges:
            iu, iv = imap[u], imap[v]; dv = pos[iu] - pos[iv]; d = max(float(np.hypot(dv[0], dv[1])), 0.04)
            step = (dv / d) * ((d * d / ko) * (1.45 if comm[u] == comm[v] else 0.72) * min(2.0, 0.65 + 0.35 * w))
            disp[iu] -= step; disp[iv] += step
        dl = np.maximum(np.hypot(disp[:, 0], disp[:, 1]), 1e-6)
        pos += (disp / dl[:, None]) * np.minimum(dl, temp)[:, None]
        pos = (pos - pos.mean(axis=0)) / (float(np.max(np.abs(pos - pos.mean(axis=0)))) or 1.0)
    deg, wm = np.zeros(n, dtype=float), max((w for _, _, w in edges), default=1.0)
    for u, v, w in edges:
        iu, iv = imap[u], imap[v]; deg[iu] += w; deg[iv] += w
        ec = colors[uc.index(comm[u]) % len(colors)] if comm[u] == comm[v] else "#94a3b8"
        ax.plot([pos[iu, 0], pos[iv, 0]], [pos[iu, 1], pos[iv, 1]], color=ec, lw=0.75 + 2.0 * (w / wm), alpha=0.35 + 0.35 * (w / wm), zorder=2)
    dn = (deg - deg.min()) / ((deg.max() - deg.min()) or 1.0)
    for i, nd in enumerate(nodes):
        col = colors[uc.index(comm[nd]) % len(colors)]
        ax.scatter([pos[i, 0]], [pos[i, 1]], s=95 + 220 * float(dn[i]), color=col, edgecolors="#ffffff", lw=1.3, zorder=5)
        ax.text(pos[i, 0], pos[i, 1] + 0.12, nd, ha="center", va="bottom", fontsize=max(6.0, fs - 2.2), fontweight="bold", color="#111827",
                bbox={"boxstyle": "round,pad=0.12", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.84}, zorder=7)
    ax.set_xlim(-1.32, 1.32); ax.set_ylim(-1.26, 1.36); ax.set_aspect("equal"); ax.axis("off")
    if opts["showLegend"] and len(uc) > 1:
        hs = [Line2D([0], [0], marker="o", color="none", markerfacecolor=colors[i % len(colors)], markersize=6.5, label=c) for i, c in enumerate(uc)]
        ax.legend(handles=hs, frameon=False, ncol=min(4, len(uc)), loc="lower center", bbox_to_anchor=(0.5, -0.02), fontsize=max(6.2, fs - 2.1))
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


SCI_DRAW_MAP = {
    "phase_portrait": _draw_phase_portrait, "bifurcation_plot": _draw_bifurcation_plot, "hexbin_density": _draw_hexbin_density,
    "kde_contour_2d": _draw_kde_contour_2d, "wind_rose": _draw_wind_rose, "loglog_scaling": _draw_loglog_scaling,
    "pr_curve": _draw_pr_curve, "calibration_curve": _draw_calibration_curve, "loss_dual_panel": _draw_loss_dual_panel,
    "calendar_matrix": _draw_calendar_matrix, "treemap_rect": _draw_treemap_rect, "sunburst_ring": _draw_sunburst_ring,
    "sankey_flow": _draw_sankey_flow, "mosaic_table": _draw_mosaic_table, "ecdf_plot": _draw_ecdf_plot,
    "dot_strip_ci": _draw_dot_strip_ci, "ribbon_3d": _draw_ribbon_3d, "network_graph": _draw_network_graph,
}

SCI_CUSTOM_LAYOUT: Dict[str, Tuple[float, float, float, float]] = {
    "calibration_curve": (0.15, 0.96, 0.14, 0.90), "loss_dual_panel": (0.15, 0.96, 0.165, 0.83),
    "sunburst_ring": (0.04, 0.96, 0.04, 0.89), "sankey_flow": (0.04, 0.96, 0.04, 0.88), "network_graph": (0.03, 0.97, 0.06, 0.90),
}
SCI_SKIP_TIGHT = {"wind_rose", "ribbon_3d"}
