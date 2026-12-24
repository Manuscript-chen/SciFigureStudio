"""Polar, Ternary, Dual-Y & Response Surface (2D/3D) ModelViz scientific chart renderers.

Pure offline Matplotlib + NumPy (companion to chart_advanced.py & chart_modelviz_extra.py).
Provides: taylor, circular_bar, ternary, dual_axis, contour_2d, surface_3d.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np


def _to_f(val: str) -> float:
    return float(str(val).strip())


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
    xi = np.linspace(float(xs.min()), float(xs.max()), nx)
    yi = np.linspace(float(ys.min()), float(ys.max()), ny)
    Xg, Yg = np.meshgrid(xi, yi)
    sx = (float(xs.max()) - float(xs.min())) or 1.0
    sy = (float(ys.max()) - float(ys.min())) or 1.0
    xn, yn = (xs - xs.min()) / sx, (ys - ys.min()) / sy
    Xgn, Ygn = (Xg - xs.min()) / sx, (Yg - ys.min()) / sy
    eps = 0.28
    dmat = np.sqrt((xn[:, None] - xn[None, :]) ** 2 + (yn[:, None] - yn[None, :]) ** 2 + eps * eps)
    w = np.linalg.lstsq(dmat + np.eye(len(xs)) * 1e-3, zs, rcond=None)[0]
    pts = np.stack([Xgn.ravel(), Ygn.ravel()], axis=1)
    d_eval = np.sqrt((pts[:, 0:1] - xn[None, :]) ** 2 + (pts[:, 1:2] - yn[None, :]) ** 2 + eps * eps)
    return Xg, Yg, (d_eval @ w).reshape(Xg.shape)


def _parse_xyz_or_matrix(headers: List[str], rows: List[List[str]]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if len(headers) == 3:
        xs = np.array([_to_f(r[0]) for r in rows], dtype=float)
        ys = np.array([_to_f(r[1]) for r in rows], dtype=float)
        zs = np.array([_to_f(r[2]) for r in rows], dtype=float)
        return _rbf_grid(xs, ys, zs)
    x_coords = np.array([_to_f(h) for h in headers[1:]], dtype=float)
    y_coords = np.array([_to_f(r[0]) for r in rows], dtype=float)
    Z = np.array([[_to_f(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
    Xg0, Yg0 = np.meshgrid(x_coords, y_coords)
    return _rbf_grid(Xg0.ravel(), Yg0.ravel(), Z.ravel())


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
    max_sd = max(sd for _, sd, _ in models) * 1.18
    raw_step = max_sd / 3.0
    mag = 10 ** math.floor(math.log10(raw_step))
    nice_step = min((s * mag for s in (1, 2, 2.5, 4, 5, 10) if s * mag >= raw_step), default=raw_step)
    rmax = nice_step * 3.0
    if rmax < max_sd:
        rmax = nice_step * 4.0
        sd_ticks = [nice_step * k for k in range(1, 5)]
    else:
        sd_ticks = [nice_step * k for k in range(1, 4)]

    th = np.linspace(0, math.pi / 2, 160)
    for rv in sd_ticks:
        ls = "-" if abs(rv - rmax) < 1e-6 else "--"
        col = "#94a3b8" if ls == "-" else "#cbd5e1"
        ax.plot(rv * np.cos(th), rv * np.sin(th), color=col, lw=1.05 if ls == "-" else 0.75, ls=ls, zorder=1)

    corr_ticks = [0.0, 0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 0.99]
    for cv in corr_ticks:
        ang = math.acos(cv)
        ax.plot([0, rmax * math.cos(ang)], [0, rmax * math.sin(ang)], color="#e2e8f0", lw=0.7, zorder=1)
        lx, ly = (rmax * 1.065) * math.cos(ang), (rmax * 1.065) * math.sin(ang)
        ax.text(lx, ly, f"{cv:g}", ha="center", va="center", fontsize=max(6.2, fs - 2.0), color="#475569")
    ax.text(rmax * 1.17 * math.cos(math.radians(60)), rmax * 1.17 * math.sin(math.radians(60)), "相关系数 r",
            rotation=-30, ha="center", va="center", fontsize=max(6.6, fs - 1.6), fontweight="bold", color="#334155")

    for k in range(1, 4):
        rr = k * nice_step
        phi = np.linspace(0, math.pi, 180)
        rx = obs_sd + rr * np.cos(phi)
        ry = rr * np.sin(phi)
        mask = (rx >= 0) & (ry >= 0) & (rx * rx + ry * ry <= rmax * rmax * 0.998)
        if np.any(mask):
            ax.plot(rx[mask], ry[mask], color="#94a3b8", lw=0.8, ls=":", zorder=2)
            idxs = np.where(mask)[0]
            mid = idxs[int(len(idxs) * 0.68)]
            ax.text(rx[mid], ry[mid], f"{rr:g}", fontsize=max(5.8, fs - 2.5), color="#64748b",
                    ha="center", va="bottom", bbox={"facecolor": "#ffffff", "edgecolor": "none", "pad": 0.3, "alpha": 0.8})

    ax.scatter([obs_sd], [0], s=105, marker="*", color="#111827", edgecolors="#ffffff", linewidths=0.6, label=obs_name, zorder=8, clip_on=False)
    mk_list = ["o", "s", "^", "D", "P", "v"]
    ci = 0
    for i, (mname, sd, r) in enumerate(models):
        if i == obs_idx:
            continue
        ang = math.acos(r)
        px, py = sd * math.cos(ang), sd * math.sin(ang)
        col = colors[ci % len(colors)]
        ax.scatter([px], [py], s=54, marker=mk_list[ci % len(mk_list)], color=col,
                   edgecolors="#ffffff", linewidths=0.8, label=mname, zorder=7)
        ci += 1

    ax.set_xlim(0, rmax * 1.22)
    ax.set_ylim(0, rmax * 1.22)
    ax.set_xticks([0, *sd_ticks])
    ax.set_yticks([0, *sd_ticks])
    ax.set_aspect("equal")
    _clean_ax(ax, fs, clean_spines=True, grid_axis="both", show_grid=False)
    ax.set_xlabel(opts["xlabel"] or "标准差 (SD)", fontsize=fs - 0.6, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or "标准差 (SD)", fontsize=fs - 0.6, color="#1e293b")
    if opts["showLegend"]:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.95,
                  fontsize=max(6.0, fs - 2.3), loc="upper right", bbox_to_anchor=(1.05, 1.03), handletextpad=0.35)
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
    max_ang = 1.5 * math.pi

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    r_inner = 4.6 if n <= 6 else 4.0
    r_step = 2.65 if n <= 6 else max(1.95, 15.5 / max(n, 1))
    bar_h = r_step * 0.62
    lbl_fs = max(5.6, min(6.4, fs - 2.7))
    val_fs = max(5.2, min(5.8, fs - 3.2))
    x_off = 0.85

    for i in range(n):
        r = r_inner + i * r_step
        ang = (float(vals[i]) / vmax) * max_ang
        col = colors[(n - 1 - i) % len(colors)]
        ax.barh(r, max_ang, left=0, height=bar_h, color="#f1f5f9", edgecolor="none", zorder=1)
        ax.barh(r, ang, left=0, height=bar_h, color=col, edgecolor="#ffffff", linewidth=0.9, alpha=0.94, zorder=3)
        th_lbl = -math.atan2(x_off, r)
        r_lbl = math.hypot(x_off, r)
        ax.text(th_lbl, r_lbl, labels[i], ha="right", va="center", fontsize=lbl_fs, fontweight="bold", color="#1e293b", zorder=5)
        val_txt = f"{vals[i]:g}"
        arc_inset = (1.65 + 0.55 * max(0, len(val_txt) - 2)) / r
        th_val = max(0.24, ang - arc_inset)
        rot = (-math.degrees(th_val) + 180.0) % 360.0 - 180.0
        if rot > 90.0:
            rot -= 180.0
        elif rot < -90.0:
            rot += 180.0
        ax.text(th_val, r, val_txt, ha="center", va="center", rotation=rot, rotation_mode="anchor",
                fontsize=val_fs, fontweight="bold", color="#ffffff", zorder=5)

    r_outer = r_inner + max(0, n - 1) * r_step + bar_h * 0.5 + 0.95
    th_arc = np.linspace(0, max_ang, 120)
    ax.plot(th_arc, np.full_like(th_arc, r_outer), color="#94a3b8", lw=0.85, zorder=2)
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        t_ang = frac * max_ang
        ax.plot([t_ang, t_ang], [r_outer - 0.30, r_outer + 0.28], color="#64748b", lw=0.75)
        ax.text(t_ang, r_outer + 1.45, f"{vmax * frac:.0f}", ha="center", va="center", fontsize=max(5.8, fs - 2.5), color="#64748b")

    ax.set_ylim(0, r_outer + 2.35)
    ax.axis("off")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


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
        return (0.5 * (a / s) + (b / s), h3 * (a / s))

    tri_x, tri_y = [0.0, 1.0, 0.5, 0.0], [0.0, 0.0, h3, 0.0]
    ax.fill(tri_x, tri_y, color="#f8fafc", zorder=0)
    for k in range(1, 5):
        f = k * 0.2
        p1, p2 = to_xy(f, 1 - f, 0), to_xy(f, 0, 1 - f)
        p3, p4 = to_xy(0, f, 1 - f), to_xy(1 - f, f, 0)
        p5, p6 = to_xy(0, 1 - f, f), to_xy(1 - f, 0, f)
        for q1, q2 in ((p1, p2), (p3, p4), (p5, p6)):
            ax.plot([q1[0], q2[0]], [q1[1], q2[1]], color="#cbd5e1", lw=0.65, ls="--", zorder=1)
        ax.text(p2[0] - 0.035, p2[1], f"{round(f * 100)}", ha="right", va="center", fontsize=max(6.0, fs - 2.3), color="#64748b")
        ax.text(p3[0], -0.042, f"{round(f * 100)}", ha="center", va="top", fontsize=max(6.0, fs - 2.3), color="#64748b")
        ax.text(p1[0] + 0.035, p1[1], f"{round((1 - f) * 100)}", ha="left", va="center", fontsize=max(6.0, fs - 2.3), color="#64748b")
    ax.plot(tri_x, tri_y, color="#475569", lw=1.1, zorder=2)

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

    ax.text(0.5, h3 + 0.06, headers[0], ha="center", va="bottom", fontsize=fs - 0.7, fontweight="bold", color="#1e3a5f")
    ax.text(1.03, -0.04, headers[1], ha="left", va="top", fontsize=fs - 0.7, fontweight="bold", color="#0f766e")
    ax.text(-0.03, -0.04, headers[2], ha="right", va="top", fontsize=fs - 0.7, fontweight="bold", color="#c85a32")

    cb = fig.colorbar(sc, ax=ax, fraction=0.038, pad=0.04, shrink=0.68)
    cb.ax.tick_params(labelsize=max(6.2, fs - 2.2), width=0.5, length=2)
    cb.outline.set_visible(False)
    if len(headers) > 3:
        cb.set_label(headers[3], fontsize=max(6.5, fs - 1.9), color="#475569")

    ax.set_xlim(-0.14, 1.16)
    ax.set_ylim(-0.13, h3 + 0.18)
    ax.set_aspect("equal")
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=12)


def _draw_dual_axis(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 12_TRD_001 style: Dual-Y bidirectional bars + smooth ring-marker line series."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    x_lbls = [r[0] for r in rows]
    xs = np.arange(len(rows), dtype=float)
    bars = np.array([_to_f(r[1]) for r in rows], dtype=float)
    line = np.array([_to_f(r[2]) for r in rows], dtype=float)

    pos_mask, neg_mask = bars >= 0, bars < 0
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

    step = max(1, math.ceil(len(x_lbls) / 6))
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

    b_lo, b_hi = float(bars.min()), float(bars.max())
    ax.set_ylim(b_lo * 1.18 if b_lo < 0 else 0, b_hi * 1.24 if b_hi > 0 else 1)
    l_lo, l_hi = float(line.min()), float(line.max())
    l_sp = (l_hi - l_lo) or 1.0
    ax2.set_ylim(l_lo - l_sp * 0.12, l_hi + l_sp * 0.18)

    if opts["showLegend"]:
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, frameon=False, ncol=3, loc="lower center",
                  bbox_to_anchor=(0.5, 1.01), fontsize=max(6.3, fs - 2.0), columnspacing=1.0, handletextpad=0.4)
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=22 if opts["showLegend"] else 8)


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
    Xg3, Yg3, Zg3 = Xg[::2, ::2], Yg[::2, ::2], Zg[::2, ::2]

    zmin, zmax = float(Zg.min()), float(Zg.max())
    zsp = (zmax - zmin) or 1.0
    z_floor = zmin - zsp * 0.42
    cm_obj = plt.get_cmap("coolwarm" if cmap in ("YlGnBu", "Blues") else cmap)

    cf = ax.contourf(Xg, Yg, Zg, zdir="z", offset=z_floor, levels=16, cmap=cm_obj, alpha=0.90)
    ax.plot_surface(Xg3, Yg3, Zg3, cmap=cm_obj, alpha=0.38, edgecolor="none", antialiased=True)
    ax.plot_wireframe(Xg3, Yg3, Zg3, rstride=2, cstride=2, color="#475569", linewidth=0.55, alpha=0.68)

    ax.set_zlim(z_floor, zmax + zsp * 0.08)
    ax.view_init(elev=25, azim=-50)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.98, 0.985, 0.99, 0.55))
        axis._axinfo["grid"]["color"] = (0.85, 0.88, 0.91, 0.65)
        axis._axinfo["grid"]["linewidth"] = 0.5
    ax.tick_params(labelsize=max(6.0, fs - 2.4), pad=1)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=max(6.6, fs - 1.6), labelpad=2)
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=max(6.6, fs - 1.6), labelpad=2)
    ax.set_position([0.02, 0.04, 0.77, 0.84])

    cax = fig.add_axes([0.84, 0.18, 0.028, 0.58])
    cb = fig.colorbar(cf, cax=cax)
    cb.ax.tick_params(labelsize=max(6.0, fs - 2.4), width=0.5, length=2)
    cb.outline.set_visible(False)
    if len(headers) == 3:
        cb.set_label(headers[2], fontsize=max(6.5, fs - 1.9), color="#475569")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


POLAR_3D_DRAW_MAP = {
    "taylor": _draw_taylor,
    "circular_bar": _draw_circular_bar,
    "ternary": _draw_ternary,
    "dual_axis": _draw_dual_axis,
    "contour_2d": _draw_contour_2d,
    "surface_3d": _draw_surface_3d,
}
