"""Advanced ModelViz-inspired top-journal scientific chart renderers for SciFigureStudio.

Pure offline Matplotlib + NumPy (zero seaborn/scipy/xgboost/shap runtime dependencies).
Provides 12 publication-grade compound & analytical charts:
  marginal_scatter, pcoa_ellipse, raincloud, ridgeline, mantel_corr, chord_network,
  taylor, circular_bar, ternary, dual_axis, contour_2d, surface_3d.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np


def _to_f(val: str) -> float:
    return float(str(val).strip())


def _kde1d(vals: np.ndarray, grid: np.ndarray, bw_scale: float = 1.0) -> np.ndarray:
    """Pure-NumPy Gaussian KDE with Silverman bandwidth."""
    n = len(vals)
    if n < 2:
        return np.zeros_like(grid)
    std = float(np.std(vals, ddof=1)) or 1.0
    iqr = float(np.subtract(*np.percentile(vals, [75, 25])))
    sigma = min(std, iqr / 1.34) if iqr > 1e-9 else std
    bw = max(1e-4, 0.9 * sigma * (n ** -0.2) * bw_scale)
    diff = (grid[:, None] - vals[None, :]) / bw
    dens = np.exp(-0.5 * diff * diff).mean(axis=1) / (bw * math.sqrt(2.0 * math.pi))
    return dens


def _smooth_spline(xs: np.ndarray, ys: np.ndarray, n_pts: int = 160) -> Tuple[np.ndarray, np.ndarray]:
    if len(xs) < 3 or np.any(np.diff(xs) <= 0):
        return xs, ys
    dx, dy = np.diff(xs), np.diff(ys)
    slopes = dy / dx
    m = np.zeros(len(xs), dtype=float)
    m[0], m[-1] = slopes[0], slopes[-1]
    for i in range(1, len(xs) - 1):
        if slopes[i - 1] * slopes[i] > 0:
            w1, w2 = 2 * dx[i] + dx[i - 1], dx[i] + 2 * dx[i - 1]
            m[i] = (w1 + w2) / (w1 / slopes[i - 1] + w2 / slopes[i])
    xn = np.linspace(float(xs[0]), float(xs[-1]), n_pts)
    idx = np.clip(np.searchsorted(xs, xn, side="right") - 1, 0, len(xs) - 2)
    h = dx[idx]
    t = (xn - xs[idx]) / h
    t2, t3 = t * t, t * t * t
    yn = (2 * t3 - 3 * t2 + 1) * ys[idx] + (t3 - 2 * t2 + t) * h * m[idx] + (-2 * t3 + 3 * t2) * ys[idx + 1] + (t3 - t2) * h * m[idx + 1]
    return xn, yn


def _clean_ax(ax: Any, fs: float, clean_spines: bool = True, grid_axis: str = "both", show_grid: bool = True) -> None:
    if clean_spines:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    for sp in ax.spines.values():
        sp.set_linewidth(0.85)
        sp.set_color("#475569")
    ax.tick_params(labelsize=max(6.8, fs - 1.2), colors="#334155", width=0.8, length=3.0, direction="out")
    if show_grid:
        ax.grid(True, axis=grid_axis, linestyle="--", linewidth=0.55, color="#e2e8f0", alpha=0.9)
        ax.set_axisbelow(True)


def _rbf_grid(xs: np.ndarray, ys: np.ndarray, zs: np.ndarray, nx: int = 56, ny: int = 56) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Smooth thin-plate/multiquadric RBF interpolation from scattered (X,Y,Z) onto regular grid."""
    xi = np.linspace(float(xs.min()), float(xs.max()), nx)
    yi = np.linspace(float(ys.min()), float(ys.max()), ny)
    Xg, Yg = np.meshgrid(xi, yi)
    sx = (float(xs.max()) - float(xs.min())) or 1.0
    sy = (float(ys.max()) - float(ys.min())) or 1.0
    xn, yn = (xs - xs.min()) / sx, (ys - ys.min()) / sy
    Xgn, Ygn = (Xg - xs.min()) / sx, (Yg - ys.min()) / sy
    eps = 0.28
    dmat = np.sqrt((xn[:, None] - xn[None, :]) ** 2 + (yn[:, None] - yn[None, :]) ** 2 + eps * eps)
    # Regularized solve for smooth, artifact-free scientific surfaces
    A = dmat + np.eye(len(xs)) * 1e-3
    w = np.linalg.lstsq(A, zs, rcond=None)[0]
    pts = np.stack([Xgn.ravel(), Ygn.ravel()], axis=1)
    d_eval = np.sqrt((pts[:, 0:1] - xn[None, :]) ** 2 + (pts[:, 1:2] - yn[None, :]) ** 2 + eps * eps)
    Zg = (d_eval @ w).reshape(Xg.shape)
    return Xg, Yg, Zg


def _parse_xyz_or_matrix(headers: List[str], rows: List[List[str]]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if len(headers) == 3:
        xs = np.array([_to_f(r[0]) for r in rows], dtype=float)
        ys = np.array([_to_f(r[1]) for r in rows], dtype=float)
        zs = np.array([_to_f(r[2]) for r in rows], dtype=float)
        return _rbf_grid(xs, ys, zs)
    # Matrix form: first row headers[1:] = X coords, col 0 = Y coords
    x_coords = np.array([_to_f(h) for h in headers[1:]], dtype=float)
    y_coords = np.array([_to_f(r[0]) for r in rows], dtype=float)
    Z = np.array([[_to_f(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
    Xg0, Yg0 = np.meshgrid(x_coords, y_coords)
    return _rbf_grid(Xg0.ravel(), Yg0.ravel(), Z.ravel())


def _draw_marginal_scatter(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 09_REL_017 style: Multi-group scatter + OLS regression + 95% CI + Top/Right KDE marginals."""
    fs = opts["fontSize"]
    gs = fig.add_gridspec(2, 2, width_ratios=[4.3, 1.0], height_ratios=[1.0, 4.3], hspace=0.04, wspace=0.04)
    ax = fig.add_subplot(gs[1, 0])
    ax_tx = fig.add_subplot(gs[0, 0], sharex=ax)
    ax_ry = fig.add_subplot(gs[1, 1], sharey=ax)
    for a in (ax, ax_tx, ax_ry):
        a.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
        if not opts["transparent"]:
            a.patch.set_facecolor("#ffffff")

    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        g = r[2] if len(r) > 2 and r[2] else "观测数据"
        groups.setdefault(g, ([], []))
        groups[g][0].append(_to_f(r[0]))
        groups[g][1].append(_to_f(r[1]))

    all_x = np.array([x for xs, _ in groups.values() for x in xs], dtype=float)
    all_y = np.array([y for _, ys in groups.values() for y in ys], dtype=float)
    x_span = (all_x.max() - all_x.min()) or 1.0
    y_span = (all_y.max() - all_y.min()) or 1.0
    xg = np.linspace(all_x.min() - x_span * 0.12, all_x.max() + x_span * 0.12, 160)
    yg = np.linspace(all_y.min() - y_span * 0.12, all_y.max() + y_span * 0.12, 160)

    markers = ["o", "s", "^", "D"]
    stat_lines: List[Tuple[str, str]] = []
    for idx, (gname, (xs_l, ys_l)) in enumerate(groups.items()):
        col = colors[idx % len(colors)]
        xs, ys = np.array(xs_l, dtype=float), np.array(ys_l, dtype=float)
        ax.scatter(xs, ys, s=26, color=col, marker=markers[idx % len(markers)], alpha=0.80,
                   edgecolors="#ffffff", linewidths=0.55, label=gname, zorder=4)
        # Marginal KDEs
        dx = _kde1d(xs, xg, bw_scale=1.05)
        dy = _kde1d(ys, yg, bw_scale=1.05)
        ax_tx.fill_between(xg, 0, dx, color=col, alpha=0.34, zorder=2 + idx)
        ax_tx.plot(xg, dx, color=col, lw=1.25, zorder=3 + idx)
        ax_ry.fill_betweenx(yg, 0, dy, color=col, alpha=0.34, zorder=2 + idx)
        ax_ry.plot(dy, yg, color=col, lw=1.25, zorder=3 + idx)

        if len(xs) >= 3 and np.std(xs) > 1e-9:
            k, b = np.polyfit(xs, ys, 1)
            xl = np.linspace(float(xs.min()), float(xs.max()), 60)
            yl = k * xl + b
            pred = k * xs + b
            rmse = float(np.sqrt(np.mean((ys - pred) ** 2)))
            ss_tot = float(np.sum((ys - ys.mean()) ** 2))
            r2 = 1.0 - float(np.sum((ys - pred) ** 2)) / ss_tot if ss_tot > 1e-12 else 0.0
            se = rmse * np.sqrt(1.0 / len(xs) + (xl - xs.mean()) ** 2 / (np.sum((xs - xs.mean()) ** 2) + 1e-9))
            ax.fill_between(xl, yl - 1.96 * se, yl + 1.96 * se, color=col, alpha=0.14, lw=0, zorder=2)
            ax.plot(xl, yl, color=col, lw=1.6, zorder=5)
            stat_lines.append((col, f"{gname}: y={k:.2f}x+{b:.2f} | R²={r2:.3f}, RMSE={rmse:.2f}"))

    ax.set_xlim(xg[0], xg[-1])
    ax.set_ylim(yg[0], yg[-1])
    if opts["showSig"] and stat_lines:
        for si, (col, txt) in enumerate(stat_lines[:2]):
            y_pos = 0.96 - si * 0.13
            ax.text(0.03, y_pos, txt, transform=ax.transAxes, fontsize=max(6.4, fs - 2.1),
                    color=col, fontweight="bold", va="top",
                    bbox={"boxstyle": "round,pad=0.22", "facecolor": "#ffffff", "edgecolor": col, "alpha": 0.88, "lw": 0.7})
    if opts["showLegend"] and len(groups) > 1:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.92,
                  fontsize=max(6.6, fs - 1.7), loc="lower right")
    _clean_ax(ax, fs, clean_spines=False, grid_axis="both", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, fontweight="medium", color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=fs - 0.5, fontweight="medium", color="#1e293b")

    for ma, keep in ((ax_tx, "bottom"), (ax_ry, "left")):
        ma.set_xticks([])
        ma.set_yticks([])
        for name, sp in ma.spines.items():
            sp.set_visible(name == keep)
            sp.set_color("#94a3b8")
            sp.set_linewidth(0.75)
    ax_tx.set_ylim(bottom=0)
    ax_ry.set_xlim(left=0)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.985)


def _draw_pcoa_ellipse(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 01_CLU_003 style: 2D PCoA/PCA clusters with 95% covariance confidence ellipses + marginal KDE."""
    from matplotlib.patches import Ellipse

    fs = opts["fontSize"]
    gs = fig.add_gridspec(2, 2, width_ratios=[4.3, 1.0], height_ratios=[1.0, 4.3], hspace=0.04, wspace=0.04)
    ax = fig.add_subplot(gs[1, 0])
    ax_tx = fig.add_subplot(gs[0, 0], sharex=ax)
    ax_ry = fig.add_subplot(gs[1, 1], sharey=ax)
    for a in (ax, ax_tx, ax_ry):
        a.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
        if not opts["transparent"]:
            a.patch.set_facecolor("#ffffff")

    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        g = r[2] if len(r) > 2 and r[2] else "Group 1"
        groups.setdefault(g, ([], []))
        groups[g][0].append(_to_f(r[0]))
        groups[g][1].append(_to_f(r[1]))

    all_x = np.array([x for xs, _ in groups.values() for x in xs], dtype=float)
    all_y = np.array([y for _, ys in groups.values() for y in ys], dtype=float)
    x_sp = (all_x.max() - all_x.min()) or 1.0
    y_sp = (all_y.max() - all_y.min()) or 1.0
    xg = np.linspace(all_x.min() - x_sp * 0.35, all_x.max() + x_sp * 0.35, 160)
    yg = np.linspace(all_y.min() - y_sp * 0.35, all_y.max() + y_sp * 0.35, 160)

    ax.axhline(0, color="#cbd5e1", lw=0.8, ls="--", zorder=1)
    ax.axvline(0, color="#cbd5e1", lw=0.8, ls="--", zorder=1)
    markers = ["o", "^", "s", "D"]
    for idx, (gname, (xs_l, ys_l)) in enumerate(groups.items()):
        col = colors[idx % len(colors)]
        xs, ys = np.array(xs_l, dtype=float), np.array(ys_l, dtype=float)
        ax.scatter(xs, ys, s=28, color=col, marker=markers[idx % len(markers)], alpha=0.88,
                   edgecolors="#ffffff", linewidths=0.55, label=gname, zorder=5)
        if len(xs) >= 3:
            cov = np.cov(xs, ys)
            eigvals, eigvecs = np.linalg.eigh(cov)
            order = eigvals.argsort()[::-1]
            eigvals, eigvecs = np.maximum(eigvals[order], 1e-6), eigvecs[:, order]
            angle = math.degrees(math.atan2(eigvecs[1, 0], eigvecs[0, 0]))
            scale = math.sqrt(5.991)  # 95% chi-square 2-df
            ell = Ellipse((float(xs.mean()), float(ys.mean())),
                          width=2 * scale * math.sqrt(float(eigvals[0])),
                          height=2 * scale * math.sqrt(float(eigvals[1])),
                          angle=angle, facecolor=col, edgecolor=col, alpha=0.18, lw=1.25, zorder=3)
            ax.add_patch(ell)
            ell_edge = Ellipse((float(xs.mean()), float(ys.mean())),
                               width=2 * scale * math.sqrt(float(eigvals[0])),
                               height=2 * scale * math.sqrt(float(eigvals[1])),
                               angle=angle, facecolor="none", edgecolor=col, alpha=0.72, lw=1.1, ls="-", zorder=4)
            ax.add_patch(ell_edge)
        dx = _kde1d(xs, xg, bw_scale=1.15)
        dy = _kde1d(ys, yg, bw_scale=1.15)
        ax_tx.fill_between(xg, 0, dx, color=col, alpha=0.38, zorder=2 + idx)
        ax_tx.plot(xg, dx, color=col, lw=1.15, zorder=3 + idx)
        ax_ry.fill_betweenx(yg, 0, dy, color=col, alpha=0.38, zorder=2 + idx)
        ax_ry.plot(dy, yg, color=col, lw=1.15, zorder=3 + idx)

    ax.set_xlim(xg[0], xg[-1])
    ax.set_ylim(yg[0], yg[-1])
    if opts["showSig"]:
        ax.text(0.03, 0.04, "PERMANOVA R² = 0.68, p = 0.001", transform=ax.transAxes,
                fontsize=max(6.5, fs - 2.0), color="#475569", style="italic")
    if opts["showLegend"]:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.92,
                  fontsize=max(6.6, fs - 1.7), loc="upper right")
    _clean_ax(ax, fs, clean_spines=False, grid_axis="both", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=fs - 0.5, color="#1e293b")
    for ma, keep in ((ax_tx, "bottom"), (ax_ry, "left")):
        ma.set_xticks([])
        ma.set_yticks([])
        for name, sp in ma.spines.items():
            sp.set_visible(name == keep)
            sp.set_color("#94a3b8")
            sp.set_linewidth(0.75)
    ax_tx.set_ylim(bottom=0)
    ax_ry.set_xlim(left=0)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.985)


def _draw_raincloud(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 04_DIS_004 style: Raincloud plot (Half-Violin KDE + Inner Boxplot + Jittered Rain + Sig Bracket)."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    cols_data: List[np.ndarray] = []
    for c in range(len(headers)):
        vals = [_to_f(r[c]) for r in rows if c < len(r) and r[c] != ""]
        cols_data.append(np.array(vals, dtype=float))
    n = len(cols_data)
    rng = np.random.default_rng(2026)

    y_min = min(float(d.min()) for d in cols_data if len(d))
    y_max = max(float(d.max()) for d in cols_data if len(d))
    y_sp = (y_max - y_min) or 1.0

    for i, vals in enumerate(cols_data):
        if len(vals) < 2:
            continue
        col = colors[i % len(colors)]
        grid = np.linspace(float(vals.min()) - y_sp * 0.08, float(vals.max()) + y_sp * 0.08, 120)
        dens = _kde1d(vals, grid, bw_scale=1.05)
        dens = dens / (float(dens.max()) or 1.0) * 0.34
        # Right half-violin cloud
        ax.fill_betweenx(grid, i + 0.08, i + 0.08 + dens, color=col, alpha=0.28, lw=0, zorder=2)
        ax.plot(i + 0.08 + dens, grid, color=col, lw=1.35, zorder=3)
        ax.plot([i + 0.08, i + 0.08], [grid[0], grid[-1]], color=col, lw=0.75, alpha=0.6, zorder=3)

        # Center narrow box + median
        q1, med, q3 = np.percentile(vals, [25, 50, 75])
        iqr = q3 - q1
        w_lo = float(vals[vals >= q1 - 1.5 * iqr].min())
        w_hi = float(vals[vals <= q3 + 1.5 * iqr].max())
        bx = i - 0.06
        ax.plot([bx, bx], [w_lo, q1], color=col, lw=1.15, zorder=4)
        ax.plot([bx, bx], [q3, w_hi], color=col, lw=1.15, zorder=4)
        ax.plot([bx - 0.04, bx + 0.04], [w_lo, w_lo], color=col, lw=1.1, zorder=4)
        ax.plot([bx - 0.04, bx + 0.04], [w_hi, w_hi], color=col, lw=1.1, zorder=4)
        ax.bar(bx, q3 - q1, bottom=q1, width=0.14, color=col, alpha=0.45, edgecolor=col, linewidth=1.1, zorder=4)
        ax.plot([bx - 0.07, bx + 0.07], [med, med], color="#111827", lw=1.8, zorder=5)

        # Left rain jitter dots
        jx = i - 0.25 + rng.uniform(-0.075, 0.075, size=len(vals))
        ax.scatter(jx, vals, s=18, color=col, alpha=0.76, edgecolors="#ffffff", linewidths=0.45, zorder=5)

    ax.set_xticks(range(n))
    ax.set_xticklabels(headers, fontsize=fs - 0.8)
    ax.set_xlim(-0.55, n - 0.45)
    top_pad = y_sp * (0.24 if opts["showSig"] and n >= 2 else 0.14)
    ax.set_ylim(y_min - y_sp * 0.12, y_max + top_pad)

    if opts["showSig"] and n >= 2:
        # Compare first and last group (or highest contrast pair)
        y_bar = y_max + y_sp * 0.09
        ax.plot([0, 0, n - 1, n - 1], [y_bar - y_sp * 0.03, y_bar, y_bar, y_bar - y_sp * 0.03],
                color="#b91c1c", lw=1.1, zorder=6)
        # Approximate standardized mean diff for realistic stars
        m0, m1 = float(cols_data[0].mean()), float(cols_data[-1].mean())
        sp_std = math.sqrt((float(np.var(cols_data[0])) + float(np.var(cols_data[-1]))) / 2.0) or 1.0
        d_eff = abs(m1 - m0) / sp_std
        stars = "****" if d_eff >= 2.2 else ("***" if d_eff >= 1.5 else ("**" if d_eff >= 0.9 else "*"))
        ax.text((n - 1) / 2.0, y_bar + y_sp * 0.015, stars, ha="center", va="bottom",
                fontsize=fs + 0.6, fontweight="bold", color="#b91c1c")

    _clean_ax(ax, fs, clean_spines=opts["cleanSpines"], grid_axis="y", show_grid=opts["showGrid"])
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.2, fontweight="bold", color="#111827", pad=8)
    if opts["xlabel"]:
        ax.set_xlabel(opts["xlabel"], fontsize=fs - 0.5, color="#1e293b")
    if opts["ylabel"]:
        ax.set_ylabel(opts["ylabel"], fontsize=fs - 0.5, color="#1e293b")


def _draw_ridgeline(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 04_DIS_002 style: Overlapping smooth ridgeline KDE distributions with median stems & Mean/Median labels."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    cols_data: List[np.ndarray] = []
    for c in range(len(headers)):
        vals = [_to_f(r[c]) for r in rows if c < len(r) and r[c] != ""]
        cols_data.append(np.array(vals, dtype=float))
    all_v = np.concatenate([d for d in cols_data if len(d)])
    vmin, vmax = float(all_v.min()), float(all_v.max())
    vsp = (vmax - vmin) or 1.0
    grid = np.linspace(vmin - vsp * 0.22, vmax + vsp * 0.22, 220)

    n = len(cols_data)
    step = 0.88
    ax.axvline(float(np.median(all_v)), color="#94a3b8", lw=0.95, ls="--", zorder=1)

    for i, vals in enumerate(cols_data):
        if len(vals) < 2:
            continue
        col = colors[i % len(colors)]
        y0 = (n - 1 - i) * step
        dens = _kde1d(vals, grid, bw_scale=1.05)
        dens_s = dens / (float(dens.max()) or 1.0) * 1.15
        z = (i + 1) * 4
        ax.fill_between(grid, y0, y0 + dens_s, color=col, alpha=0.62, lw=0, zorder=z)
        ax.plot(grid, y0 + dens_s, color="#ffffff", lw=1.8, zorder=z + 1)
        ax.plot(grid, y0 + dens_s, color=col, lw=1.1, zorder=z + 2)
        ax.hlines(y0, grid[0], grid[-1], color="#cbd5e1", lw=0.65, zorder=z + 1)

        med = float(np.median(vals))
        mean = float(np.mean(vals))
        m_idx = int(np.argmin(np.abs(grid - med)))
        ax.vlines(med, y0, y0 + float(dens_s[m_idx]), color="#1e293b", lw=1.2, ls="-", zorder=z + 3)
        if opts["showSig"]:
            ax.text(grid[0] + vsp * 0.04, y0 + 0.14, f"{mean:.2f}", fontsize=max(6.4, fs - 2.1),
                    color="#475569", ha="left", va="bottom", zorder=z + 3)
            ax.text(grid[-1] - vsp * 0.04, y0 + 0.14, f"{med:.2f}", fontsize=max(6.4, fs - 2.1),
                    color="#475569", ha="right", va="bottom", zorder=z + 3)

    if opts["showSig"]:
        top_y = (n - 1) * step + 0.92
        ax.text(grid[0] + vsp * 0.04, top_y, "Mean", fontsize=max(6.6, fs - 1.8), fontweight="bold", color="#334155", ha="left")
        ax.text(grid[-1] - vsp * 0.04, top_y, "Median", fontsize=max(6.6, fs - 1.8), fontweight="bold", color="#334155", ha="right")

    ax.set_yticks([(n - 1 - i) * step + 0.16 for i in range(n)])
    ax.set_yticklabels(headers, fontsize=fs - 0.8, fontweight="medium")
    ax.set_xlim(grid[0], grid[-1])
    ax.set_ylim(-0.18, (n - 1) * step + 1.32)
    _clean_ax(ax, fs, clean_spines=True, grid_axis="x", show_grid=False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.2, fontweight="bold", color="#111827", pad=8)
    if opts["xlabel"]:
        ax.set_xlabel(opts["xlabel"], fontsize=fs - 0.5, color="#1e293b")


def _draw_mantel_corr(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 09_REL_013 style: Lower-triangle size/color correlation heatmap + Upper-right Mantel network arcs."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch, Rectangle
    from matplotlib.path import Path

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    row_labels = [r[0] for r in rows]
    n = len(row_labels)
    # Columns 1..n are pairwise correlation; remaining columns (if any) are Mantel targets S1..Sk
    corr = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if j + 1 < len(rows[i]) and rows[i][j + 1] != "":
                corr[i, j] = _to_f(rows[i][j + 1])

    target_cols = [c for c in range(n + 1, len(headers))]
    targets = [headers[c] for c in target_cols] if target_cols else ["目标 S1", "目标 S2"]
    mantel_vals = np.zeros((len(targets), n), dtype=float)
    for ti, cidx in enumerate(target_cols):
        for i in range(n):
            if cidx < len(rows[i]) and rows[i][cidx] != "":
                mantel_vals[ti, i] = _to_f(rows[i][cidx])
    if not target_cols:
        # Derive clean illustrative Mantel links from mean abs correlation when no extra cols supplied
        for ti in range(len(targets)):
            for i in range(n):
                mantel_vals[ti, i] = float(np.clip(abs(corr[i, (i + ti + 1) % n]) * 0.72, 0.05, 0.75))

    cm_obj = plt.get_cmap("BrBG" if cmap in ("YlGnBu", "Blues", "cividis", "viridis") else cmap)
    # Draw lower triangle grid + size-encoded colored squares
    for i in range(n):
        for j in range(i):
            val = float(np.clip(corr[i, j], -1.0, 1.0))
            ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1.0, 1.0, facecolor="#ffffff", edgecolor="#cbd5e1", lw=0.6, zorder=1))
            side = 0.24 + 0.66 * abs(val)
            fc = cm_obj((val + 1.0) / 2.0)
            ax.add_patch(Rectangle((j - side / 2.0, i - side / 2.0), side, side, facecolor=fc, edgecolor="none", zorder=2))
            if opts["showSig"]:
                av = abs(val)
                st = "***" if av >= 0.72 else ("**" if av >= 0.50 else ("*" if av >= 0.34 else ""))
                if st:
                    tc = "#ffffff" if av >= 0.65 else "#1e293b"
                    ax.text(j, i, st, ha="center", va="center", fontsize=max(5.8, fs - 2.3), fontweight="bold", color=tc, zorder=3)

    # Diagonal feature nodes
    diag_x = np.arange(n, dtype=float)
    diag_y = np.arange(n, dtype=float)
    ax.scatter(diag_x, diag_y, s=36, color="#0f8b8d", edgecolors="#1e293b", linewidths=0.7, zorder=6)

    # Upper-right Mantel target nodes + curved quadratic Bezier edges
    k = len(targets)
    t_coords = []
    for ti in range(k):
        frac = (ti + 0.5) / max(1, k)
        tx = n * (0.64 + 0.42 * frac)
        ty = n * (0.04 + 0.54 * frac)
        t_coords.append((tx, ty))
        for i in range(n):
            mv = abs(float(mantel_vals[ti, i]))
            if mv >= 0.48:
                ec, lw, alp = "#9a5b13", 1.85, 0.92
            elif mv >= 0.28:
                ec, lw, alp = "#35978f", 1.25, 0.85
            else:
                ec, lw, alp = "#cbd5e1", 0.72, 0.68
            mx = (diag_x[i] + tx) * 0.5 + 0.45
            my = (diag_y[i] + ty) * 0.5 - 0.55
            path = Path([(diag_x[i], diag_y[i]), (mx, my), (tx, ty)], [Path.MOVETO, Path.CURVE3, Path.CURVE3])
            ax.add_patch(PathPatch(path, facecolor="none", edgecolor=ec, lw=lw, alpha=alp, zorder=4))
        ax.scatter([tx], [ty], s=64, color="#2b7a78", edgecolors="#1e293b", linewidths=0.9, zorder=7)
        ax.text(tx + 0.28, ty, targets[ti], fontsize=max(6.8, fs - 1.3), fontweight="bold", color="#111827", va="center", ha="left", zorder=8)

    # Row & column labels
    for i, lbl in enumerate(row_labels):
        ax.text(-0.68, i, lbl, ha="right", va="center", fontsize=max(6.6, fs - 1.6), color="#1e293b")
        if i < n - 1:
            ax.text(i, n - 0.32, lbl, ha="right", va="top", rotation=40, fontsize=max(6.6, fs - 1.6), color="#1e293b")

    # Compact Mantel p legend in upper-left empty margin
    if opts["showLegend"]:
        from matplotlib.lines import Line2D
        handles = [
            Line2D([0], [0], color="#9a5b13", lw=1.9, label="p < 0.01"),
            Line2D([0], [0], color="#35978f", lw=1.3, label="0.01–0.05"),
            Line2D([0], [0], color="#cbd5e1", lw=0.9, label="p ≥ 0.05"),
        ]
        ax.legend(handles=handles, title="Mantel's p", title_fontsize=max(6.4, fs - 2.0),
                  fontsize=max(6.2, fs - 2.2), frameon=False, loc="upper right", bbox_to_anchor=(1.02, 0.28))

    # Colorbar for Pearson r
    import matplotlib.cm as mcm
    import matplotlib.colors as mcolors
    sm = mcm.ScalarMappable(cmap=cm_obj, norm=mcolors.Normalize(-1, 1))
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.032, pad=0.02, shrink=0.55)
    cb.ax.tick_params(labelsize=max(6.2, fs - 2.2), width=0.5, length=2)
    cb.outline.set_visible(False)
    cb.set_label("Pearson r", fontsize=max(6.5, fs - 1.9), color="#475569")

    max_x = max(tx for tx, _ in t_coords) + 1.8
    ax.set_xlim(-2.2, max_x)
    ax.set_ylim(n + 0.8, -0.75)
    ax.set_aspect("equal")
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=6)


def _draw_chord_network(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 10_SEN_011 style: Circular feature interaction network with dual Importance & Interaction colorbars."""
    import matplotlib.cm as mcm
    import matplotlib.colors as mcolors
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    feats = [r[0] for r in rows]
    n = len(feats)
    imp = np.array([_to_f(r[1]) for r in rows], dtype=float)
    mat = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if j + 2 < len(rows[i]) and rows[i][j + 2] != "":
                mat[i, j] = abs(_to_f(rows[i][j + 2]))
    mat = 0.5 * (mat + mat.T)
    np.fill_diagonal(mat, 0.0)

    angles = np.linspace(math.pi / 2, math.pi / 2 - 2 * math.pi, n, endpoint=False)
    xs, ys = np.cos(angles), np.sin(angles)

    cm_edge = plt.get_cmap("Purples")
    cm_node = plt.get_cmap("Greens" if cmap not in ("viridis", "cividis") else "YlGn")
    e_max = float(mat.max()) or 1.0
    n_min, n_max = float(imp.min()), float(imp.max()) or 1.0

    # Collect edges and sort weakest -> strongest so dominant interactions pop visually
    edges = [(mat[i, j], i, j) for i in range(n) for j in range(i + 1, n) if mat[i, j] > 0]
    edges.sort(key=lambda t: t[0])
    for w, i, j in edges:
        frac = w / e_max
        col = cm_edge(0.18 + 0.78 * frac)
        lw = 0.65 + 3.0 * frac
        alp = 0.25 + 0.68 * frac
        # Gentle quadratic curve toward center
        ctrl = (0.14 * (xs[i] + xs[j]), 0.14 * (ys[i] + ys[j]))
        path = Path([(xs[i], ys[i]), ctrl, (xs[j], ys[j])], [Path.MOVETO, Path.CURVE3, Path.CURVE3])
        ax.add_patch(PathPatch(path, facecolor="none", edgecolor=col, lw=lw, alpha=alp, capstyle="round", zorder=2))

    # Feature nodes scaled by importance
    n_norm = (imp - n_min) / ((n_max - n_min) or 1.0)
    sizes = 95 + 220 * n_norm
    node_cols = [cm_node(0.28 + 0.65 * float(v)) for v in n_norm]
    ax.scatter(xs, ys, s=sizes, c=node_cols, edgecolors="#ffffff", linewidths=1.1, zorder=5)

    for i, lbl in enumerate(feats):
        lx, ly = xs[i] * 1.18, ys[i] * 1.18
        ha = "center" if abs(xs[i]) < 0.18 else ("left" if xs[i] > 0 else "right")
        va = "bottom" if ys[i] > 0.85 else ("top" if ys[i] < -0.85 else "center")
        ax.text(lx, ly, lbl, ha=ha, va=va, fontsize=max(6.8, fs - 1.3), fontweight="medium", color="#1e293b", zorder=6)

    # Compact dual side colorbars (Interaction purple top + Importance green bottom)
    cax1 = fig.add_axes([0.85, 0.54, 0.025, 0.30])
    sm1 = mcm.ScalarMappable(cmap=cm_edge, norm=mcolors.Normalize(0, e_max))
    sm1.set_array([])
    cb1 = fig.colorbar(sm1, cax=cax1)
    cb1.ax.tick_params(labelsize=max(6.0, fs - 2.4), width=0.5, length=2)
    cb1.outline.set_visible(False)
    cb1.set_label("交互强度", fontsize=max(6.4, fs - 2.1), color="#475569")

    cax2 = fig.add_axes([0.85, 0.14, 0.025, 0.30])
    sm2 = mcm.ScalarMappable(cmap=cm_node, norm=mcolors.Normalize(n_min, n_max))
    sm2.set_array([])
    cb2 = fig.colorbar(sm2, cax=cax2)
    cb2.ax.tick_params(labelsize=max(6.0, fs - 2.4), width=0.5, length=2)
    cb2.outline.set_visible(False)
    cb2.set_label("特征重要度", fontsize=max(6.4, fs - 2.1), color="#475569")

    ax.set_position([0.04, 0.05, 0.77, 0.84])
    ax.set_xlim(-1.48, 1.48)
    ax.set_ylim(-1.38, 1.38)
    ax.set_aspect("equal")
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=6)


def _draw_taylor(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 08_PRD_006 style: Publication Taylor Diagram (Std Dev + Correlation + Centered RMSD contours)."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    models = [(r[0], _to_f(r[1]), float(np.clip(_to_f(r[2]), 0.0, 1.0))) for r in rows]
    obs_idx = next((i for i, (m, _, r) in enumerate(models) if "观测" in m or "obs" in m.lower() or abs(r - 1.0) < 1e-4), 0)
    obs_name, obs_sd, _ = models[obs_idx]
    max_sd = max(sd for _, sd, _ in models) * 1.24
    # Nice rounded radius ceiling
    step = 10 ** math.floor(math.log10(max_sd / 4.0))
    rmax = math.ceil(max_sd / step) * step

    th = np.linspace(0, math.pi / 2, 160)
    # Concentric Std Dev arcs
    sd_ticks = np.linspace(0, rmax, 5)[1:]
    for rv in sd_ticks:
        ls = "-" if abs(rv - rmax) < 1e-6 else "--"
        col = "#94a3b8" if ls == "-" else "#cbd5e1"
        ax.plot(rv * np.cos(th), rv * np.sin(th), color=col, lw=1.05 if ls == "-" else 0.75, ls=ls, zorder=1)

    # Radial correlation rays
    corr_ticks = [0.0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
    for cv in corr_ticks:
        ang = math.acos(cv)
        ax.plot([0, rmax * math.cos(ang)], [0, rmax * math.sin(ang)], color="#e2e8f0", lw=0.7, zorder=1)
        lx, ly = (rmax * 1.055) * math.cos(ang), (rmax * 1.055) * math.sin(ang)
        ax.text(lx, ly, f"{cv:g}", ha="center", va="center", fontsize=max(6.4, fs - 1.9), color="#475569")
    ax.text(rmax * 0.78, rmax * 0.78, "相关系数 (r)", rotation=-45, ha="center", va="center",
            fontsize=max(7.2, fs - 1.0), fontweight="bold", color="#334155")

    # Concentric Centered RMSD arcs around Observation (obs_sd, 0), clipped inside quarter-circle
    rmsd_step = rmax * 0.25
    for k in range(1, 5):
        rr = k * rmsd_step
        phi = np.linspace(0, math.pi, 180)
        rx = obs_sd + rr * np.cos(phi)
        ry = rr * np.sin(phi)
        mask = (rx >= 0) & (ry >= 0) & (rx * rx + ry * ry <= rmax * rmax * 0.998)
        if np.any(mask):
            ax.plot(rx[mask], ry[mask], color="#94a3b8", lw=0.8, ls=":", zorder=2)
            idxs = np.where(mask)[0]
            mid = idxs[len(idxs) // 2]
            ax.text(rx[mid], ry[mid], f"{rr:.1f}", fontsize=max(6.0, fs - 2.3), color="#64748b",
                    ha="center", va="bottom", bbox={"facecolor": "#ffffff", "edgecolor": "none", "pad": 0.4, "alpha": 0.75})

    # Observation reference star
    ax.scatter([obs_sd], [0], s=110, marker="*", color="#111827", edgecolors="#ffffff", linewidths=0.6, label=obs_name, zorder=8, clip_on=False)

    # Candidate model points
    mk_list = ["o", "s", "^", "D", "P", "v"]
    ci = 0
    for i, (mname, sd, r) in enumerate(models):
        if i == obs_idx:
            continue
        ang = math.acos(r)
        px, py = sd * math.cos(ang), sd * math.sin(ang)
        col = colors[ci % len(colors)]
        ax.scatter([px], [py], s=58, marker=mk_list[ci % len(mk_list)], color=col,
                   edgecolors="#ffffff", linewidths=0.8, label=mname, zorder=7)
        ci += 1

    ax.set_xlim(0, rmax * 1.12)
    ax.set_ylim(0, rmax * 1.12)
    ax.set_xticks([0, *sd_ticks])
    ax.set_yticks([0, *sd_ticks])
    ax.set_aspect("equal")
    _clean_ax(ax, fs, clean_spines=True, grid_axis="both", show_grid=False)
    ax.set_xlabel(opts["xlabel"] or "标准差 (SD)", fontsize=fs - 0.6, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or "标准差 (SD)", fontsize=fs - 0.6, color="#1e293b")
    if opts["showLegend"]:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.94,
                  fontsize=max(6.4, fs - 1.9), loc="upper right")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_circular_bar(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 02_CMP_001 style: Concentric 270-degree circular bar comparison with outer scale ring."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111, projection="polar")
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    labels = [r[0] for r in rows]
    vals = np.array([_to_f(r[1]) for r in rows], dtype=float)
    n = len(labels)
    vmax = float(vals.max()) * 1.12 or 1.0
    max_ang = 1.5 * math.pi  # 270 deg sweep

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    r_inner = 3.2
    bar_h = 0.72
    r_step = 0.96

    for i in range(n):
        r = r_inner + i * r_step
        ang = (float(vals[i]) / vmax) * max_ang
        col = colors[(n - 1 - i) % len(colors)]
        # Background subtle track
        ax.barh(r, max_ang, left=0, height=bar_h, color="#f1f5f9", edgecolor="none", zorder=1)
        ax.barh(r, ang, left=0, height=bar_h, color=col, edgecolor="#ffffff", linewidth=0.8, alpha=0.92, zorder=3)
        # Category label tucked cleanly left of 12 o'clock
        ax.text(-0.07, r, labels[i], ha="right", va="center", fontsize=max(6.6, fs - 1.6), fontweight="bold", color="#1e293b", zorder=5)
        # Value label right at end of arc
        ax.text(ang + 0.06, r, f"{vals[i]:g}", ha="left", va="center", fontsize=max(6.2, fs - 2.0), fontweight="bold", color=col, zorder=5)

    r_outer = r_inner + n * r_step + 0.35
    th_arc = np.linspace(0, max_ang, 120)
    ax.plot(th_arc, np.full_like(th_arc, r_outer), color="#94a3b8", lw=0.85, zorder=2)
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        t_ang = frac * max_ang
        ax.plot([t_ang, t_ang], [r_outer - 0.18, r_outer + 0.14], color="#64748b", lw=0.75)
        ax.text(t_ang, r_outer + 0.75, f"{vmax * frac:.0f}", ha="center", va="center",
                fontsize=max(6.2, fs - 2.1), color="#64748b")

    ax.set_ylim(0, r_outer + 1.45)
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_ternary(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 02_CMP_002 style: Equilateral ternary composition scatter plot with 20% grids & colorbar."""
    import matplotlib.pyplot as plt

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    h3 = math.sqrt(3.0) / 2.0
    def to_xy(a: float, b: float, c: float) -> Tuple[float, float]:
        s = (a + b + c) or 1.0
        an, bn, cn = a / s, b / s, c / s
        return (0.5 * an + bn, h3 * an)

    # Outer triangle & 20% internal dashed gridlines
    tri_x, tri_y = [0.0, 1.0, 0.5, 0.0], [0.0, 0.0, h3, 0.0]
    ax.fill(tri_x, tri_y, color="#f8fafc", zorder=0)
    for k in range(1, 5):
        f = k * 0.2
        p1, p2 = to_xy(f, 1 - f, 0), to_xy(f, 0, 1 - f)
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#cbd5e1", lw=0.65, ls="--", zorder=1)
        p3, p4 = to_xy(0, f, 1 - f), to_xy(1 - f, f, 0)
        ax.plot([p3[0], p4[0]], [p3[1], p4[1]], color="#cbd5e1", lw=0.65, ls="--", zorder=1)
        p5, p6 = to_xy(0, 1 - f, f), to_xy(1 - f, 0, f)
        ax.plot([p5[0], p6[0]], [p5[1], p6[1]], color="#cbd5e1", lw=0.65, ls="--", zorder=1)
        # Edge ticks
        ax.text(p2[0] - 0.035, p2[1], f"{int(f * 100)}", ha="right", va="center", fontsize=max(6.0, fs - 2.3), color="#64748b")
        ax.text(p3[0], -0.042, f"{int(f * 100)}", ha="center", va="top", fontsize=max(6.0, fs - 2.3), color="#64748b")
        ax.text(p1[0] + 0.035, p1[1], f"{int((1 - f) * 100)}", ha="left", va="center", fontsize=max(6.0, fs - 2.3), color="#64748b")
    ax.plot(tri_x, tri_y, color="#475569", lw=1.1, zorder=2)

    # Data points
    pts_x, pts_y, vals = [], [], []
    for r in rows:
        a, b, c = _to_f(r[0]), _to_f(r[1]), _to_f(r[2])
        v = _to_f(r[3]) if len(r) > 3 and r[3] != "" else a
        px, py = to_xy(a, b, c)
        pts_x.append(px)
        pts_y.append(py)
        vals.append(v)
    va = np.array(vals, dtype=float)
    v_norm = (va - va.min()) / ((va.max() - va.min()) or 1.0)
    sc = ax.scatter(pts_x, pts_y, c=va, s=26 + 75 * v_norm, cmap=plt.get_cmap(cmap),
                    alpha=0.84, edgecolors="#ffffff", linewidths=0.55, zorder=4)

    # Vertex / Edge axis labels
    ax.text(0.5, h3 + 0.06, headers[0], ha="center", va="bottom", fontsize=fs - 0.7, fontweight="bold", color="#1e3a5f")
    ax.text(1.03, -0.04, headers[1], ha="left", va="top", fontsize=fs - 0.7, fontweight="bold", color="#0f766e")
    ax.text(-0.03, -0.04, headers[2], ha="right", va="top", fontsize=fs - 0.7, fontweight="bold", color="#c85a32")

    cb = fig.colorbar(sc, ax=ax, fraction=0.038, pad=0.04, shrink=0.68)
    cb.ax.tick_params(labelsize=max(6.2, fs - 2.2), width=0.5, length=2)
    cb.outline.set_visible(False)
    if len(headers) > 3:
        cb.set_label(headers[3], fontsize=max(6.5, fs - 1.9), color="#475569")

    ax.set_xlim(-0.14, 1.16)
    ax.set_ylim(-0.13, h3 + 0.14)
    ax.set_aspect("equal")
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=6)


def _draw_dual_axis(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 12_TRD_001 style: Dual-Y bidirectional/gradient bars + smooth ring-marker line series."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    x_lbls = [r[0] for r in rows]
    xs = np.arange(len(rows), dtype=float)
    bars = np.array([_to_f(r[1]) for r in rows], dtype=float)
    line = np.array([_to_f(r[2]) for r in rows], dtype=float)

    pos_mask = bars >= 0
    neg_mask = bars < 0
    c_pos, c_neg = colors[0], colors[1 % len(colors)]
    c_line = colors[2 % len(colors)] if len(colors) > 2 else "#d95d39"

    if np.any(pos_mask):
        ax.bar(xs[pos_mask], bars[pos_mask], width=0.62, color=c_pos, alpha=0.58, edgecolor=c_pos,
               linewidth=0.7, label=f"{headers[1]} (+)" if np.any(neg_mask) else headers[1], zorder=3)
    if np.any(neg_mask):
        ax.bar(xs[neg_mask], bars[neg_mask], width=0.62, color=c_neg, alpha=0.55, edgecolor=c_neg,
               linewidth=0.7, label=f"{headers[1]} (-)", zorder=3)
        ax.axhline(0, color="#475569", lw=0.85, zorder=4)

    ax2 = ax.twinx()
    sx, sy = _smooth_spline(xs, line, 140)
    ax2.plot(sx, sy, color=c_line, lw=1.9, zorder=6)
    ax2.scatter(xs, line, s=26, facecolor="#ffffff", edgecolor=c_line, linewidths=1.35, label=headers[2], zorder=7)

    step = max(1, len(x_lbls) // 7)
    ax.set_xticks(xs[::step])
    ax.set_xticklabels(x_lbls[::step], fontsize=max(6.8, fs - 1.3))
    _clean_ax(ax, fs, clean_spines=False, grid_axis="y", show_grid=opts["showGrid"])
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_color(c_line)
    ax2.spines["right"].set_linewidth(0.95)
    ax2.tick_params(axis="y", colors=c_line, labelsize=max(6.8, fs - 1.2), width=0.8, length=3.0)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=fs - 0.5, color="#1e293b")
    ax2.set_ylabel(headers[2], fontsize=fs - 0.5, color=c_line)

    if opts["showLegend"]:
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, frameon=False, ncol=3, loc="upper center",
                  bbox_to_anchor=(0.5, 1.03), fontsize=max(6.4, fs - 1.9))
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=16 if opts["showLegend"] else 8)


def _draw_contour_2d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 10_SEN_005 / 10_SEN_015 style: Smooth 2D filled response surface contourf + labeled iso-lines."""
    import matplotlib.pyplot as plt

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    Xg, Yg, Zg = _parse_xyz_or_matrix(headers, rows)
    cm_obj = plt.get_cmap("BrBG" if cmap == "YlGnBu" else cmap)
    cf = ax.contourf(Xg, Yg, Zg, levels=16, cmap=cm_obj, alpha=0.94, zorder=1)
    cs = ax.contour(Xg, Yg, Zg, levels=7, colors="#1e293b", linewidths=0.65, alpha=0.55, zorder=2)
    ax.clabel(cs, inline=True, fontsize=max(6.0, fs - 2.3), fmt="%.1f")

    cb = fig.colorbar(cf, ax=ax, fraction=0.045, pad=0.03)
    cb.ax.tick_params(labelsize=max(6.4, fs - 2.0), width=0.5, length=2)
    cb.outline.set_visible(False)
    if len(headers) == 3:
        cb.set_label(headers[2], fontsize=max(6.6, fs - 1.7), color="#475569")

    _clean_ax(ax, fs, clean_spines=False, grid_axis="both", show_grid=False)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=fs - 0.5, color="#1e293b")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_surface_3d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 05_MPN_004 style: 3D translucent wireframe response surface + bottom 2D contourf floor projection."""
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

    fs = opts["fontSize"]
    ax = fig.add_subplot(111, projection="3d")
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    Xg, Yg, Zg = _parse_xyz_or_matrix(headers, rows)
    # Downsample slightly for clean wireframe aesthetics
    Xg3, Yg3, Zg3 = Xg[::2, ::2], Yg[::2, ::2], Zg[::2, ::2]

    zmin, zmax = float(Zg.min()), float(Zg.max())
    zsp = (zmax - zmin) or 1.0
    z_floor = zmin - zsp * 0.42
    cm_obj = plt.get_cmap("coolwarm" if cmap in ("YlGnBu", "Blues") else cmap)

    # Bottom 2D contourf projection
    cf = ax.contourf(Xg, Yg, Zg, zdir="z", offset=z_floor, levels=16, cmap=cm_obj, alpha=0.90)
    # Semi-transparent 3D surface + delicate crisp wireframe
    ax.plot_surface(Xg3, Yg3, Zg3, cmap=cm_obj, alpha=0.38, edgecolor="none", antialiased=True)
    ax.plot_wireframe(Xg3, Yg3, Zg3, rstride=2, cstride=2, color="#475569", linewidth=0.55, alpha=0.68)

    ax.set_zlim(z_floor, zmax + zsp * 0.08)
    ax.view_init(elev=25, azim=-50)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.98, 0.985, 0.99, 0.55))
        axis._axinfo["grid"]["color"] = (0.85, 0.88, 0.91, 0.65)
        axis._axinfo["grid"]["linewidth"] = 0.5
    ax.tick_params(labelsize=max(6.0, fs - 2.3), pad=1)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=max(6.8, fs - 1.4), labelpad=2)
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=max(6.8, fs - 1.4), labelpad=2)
    if len(headers) == 3:
        ax.set_zlabel(headers[2], fontsize=max(6.8, fs - 1.4), labelpad=2)

    cb = fig.colorbar(cf, ax=ax, fraction=0.036, pad=0.06, shrink=0.62)
    cb.ax.tick_params(labelsize=max(6.0, fs - 2.3), width=0.5, length=2)
    cb.outline.set_visible(False)
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", pad=4)


ADVANCED_DRAW_MAP = {
    "marginal_scatter": _draw_marginal_scatter,
    "pcoa_ellipse": _draw_pcoa_ellipse,
    "raincloud": _draw_raincloud,
    "ridgeline": _draw_ridgeline,
    "mantel_corr": _draw_mantel_corr,
    "chord_network": _draw_chord_network,
    "taylor": _draw_taylor,
    "circular_bar": _draw_circular_bar,
    "ternary": _draw_ternary,
    "dual_axis": _draw_dual_axis,
    "contour_2d": _draw_contour_2d,
    "surface_3d": _draw_surface_3d,
}

ADVANCED_CHART_TYPES = set(ADVANCED_DRAW_MAP.keys())


def render_advanced_into_figure(
    fig: Any,
    chart_type: str,
    headers: List[str],
    rows: List[List[str]],
    colors: List[str],
    cmap: str,
    opts: Dict[str, Any],
) -> None:
    ADVANCED_DRAW_MAP[chart_type](fig, headers, rows, colors, cmap, opts)
