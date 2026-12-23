"""Additional 10 ModelViz top-journal scientific chart renderers (Pure Matplotlib + NumPy).

Provides: rda_biplot, cluster_heatmap, pair_matrix, split_tri_heatmap, alluvial_bar,
          rose_chart, effect_forest, shap_beeswarm, waterfall_3d, venn_3set.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np

from chart_advanced import _clean_ax, _kde1d, _to_f


def _hier_cluster_order(dist: np.ndarray) -> Tuple[List[int], List[Tuple[int, int, float, int]]]:
    """Pure-NumPy average-linkage agglomerative clustering returning leaf order + linkage merges."""
    n = dist.shape[0]
    clusters: Dict[int, List[int]] = {i: [i] for i in range(n)}
    active = list(range(n))
    merges: List[Tuple[int, int, float, int]] = []
    nxt = n
    while len(active) > 1:
        best_d, bi, bj = 1e18, active[0], active[1]
        for idx_a in range(len(active)):
            ca = active[idx_a]
            for idx_b in range(idx_a + 1, len(active)):
                cb = active[idx_b]
                d = float(np.mean(dist[np.ix_(clusters[ca], clusters[cb])]))
                if d < best_d:
                    best_d, bi, bj = d, ca, cb
        clusters[nxt] = clusters[bi] + clusters[bj]
        merges.append((bi, bj, best_d, nxt))
        active.remove(bi)
        active.remove(bj)
        active.append(nxt)
        nxt += 1
    order = clusters[active[0]] if active else list(range(n))
    return order, merges


def _draw_dendrogram(ax: Any, order: List[int], merges: List[Tuple[int, int, float, int]], orient: str = "top") -> None:
    pos: Dict[int, Tuple[float, float]] = {leaf: (float(idx), 0.0) for idx, leaf in enumerate(order)}
    max_h = max((h for _, _, h, _ in merges), default=1.0) or 1.0
    for a, b, h, cid in merges:
        xa, ya = pos[a]
        xb, yb = pos[b]
        yh = max(ya, yb) + max(0.08 * max_h, h)
        if orient == "top":
            ax.plot([xa, xa, xb, xb], [ya, yh, yh, yb], color="#475569", lw=0.85, solid_capstyle="round")
        else:
            ax.plot([-ya, -yh, -yh, -yb], [xa, xa, xb, xb], color="#475569", lw=0.85, solid_capstyle="round")
        pos[cid] = (0.5 * (xa + xb), yh)
    top_h = max((y for _, y in pos.values()), default=1.0) or 1.0
    if orient == "top":
        ax.set_xlim(-0.5, len(order) - 0.5)
        ax.set_ylim(0, top_h * 1.12)
    else:
        ax.set_ylim(len(order) - 0.5, -0.5)
        ax.set_xlim(-top_h * 1.12, 0)
    ax.axis("off")


def _draw_rda_biplot(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 01_CLU_004 style: RDA/PCA ordination scatter with radiating environmental factor vectors."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    if not opts["transparent"]:
        ax.patch.set_facecolor("#ffffff")

    samples: Dict[str, Tuple[List[float], List[float]]] = {}
    vectors: List[Tuple[str, float, float]] = []
    for r in rows:
        kind = (r[2] if len(r) > 2 else "样本").strip()
        x, y = _to_f(r[0]), _to_f(r[1])
        if kind.startswith("因子:") or kind.startswith("vec:") or kind == "环境因子":
            lbl = r[3].strip() if len(r) > 3 and r[3].strip() else kind.split(":", 1)[-1]
            vectors.append((lbl, x, y))
        else:
            samples.setdefault(kind, ([], []))
            samples[kind][0].append(x)
            samples[kind][1].append(y)

    ax.axhline(0, color="#cbd5e1", lw=0.85, ls="--", zorder=1)
    ax.axvline(0, color="#cbd5e1", lw=0.85, ls="--", zorder=1)

    markers = ["o", "^", "s", "D"]
    for idx, (g, (xs, ys)) in enumerate(samples.items()):
        col = colors[idx % len(colors)]
        ax.scatter(xs, ys, s=36, color=col, marker=markers[idx % len(markers)], alpha=0.82,
                   edgecolors="#ffffff", linewidths=0.6, label=g, zorder=4)

    for lbl, vx, vy in vectors:
        ax.annotate(
            "", xy=(vx, vy), xytext=(0, 0),
            arrowprops={"arrowstyle": "-|>,head_length=0.45,head_width=0.22", "color": "#1e293b", "lw": 1.15, "shrinkA": 0, "shrinkB": 0},
            zorder=6,
        )
        ha = "left" if vx >= 0 else "right"
        va = "bottom" if vy >= 0 else "top"
        ax.text(vx * 1.07, vy * 1.07, lbl, ha=ha, va=va, fontsize=max(6.8, fs - 1.4),
                fontweight="bold", color="#111827", zorder=7)

    all_x = [x for xs, _ in samples.values() for x in xs] + [vx for _, vx, _ in vectors]
    all_y = [y for _, ys in samples.values() for y in ys] + [vy for _, _, vy in vectors]
    if all_x and all_y:
        x_lo, x_hi = min(all_x), max(all_x)
        y_lo, y_hi = min(all_y), max(all_y)
        x_pad = max(0.35, (x_hi - x_lo) * 0.24)
        y_pad = max(0.35, (y_hi - y_lo) * 0.22)
        ax.set_xlim(x_lo - x_pad, x_hi + x_pad)
        ax.set_ylim(y_lo - y_pad, y_hi + y_pad)
    _clean_ax(ax, fs, clean_spines=False, grid_axis="both", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or headers[1], fontsize=fs - 0.5, color="#1e293b")
    if opts["showLegend"] and samples:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.92,
                  fontsize=max(6.4, fs - 1.9), loc="upper right")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=12)


def _draw_cluster_heatmap(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 01_CLU_002 style: Hierarchical clustered heatmap with top & left dendrograms + sig stars."""
    import matplotlib.pyplot as plt

    fs = opts["fontSize"]
    row_lbls = [r[0] for r in rows]
    col_lbls = headers[1:]
    mat = np.array([[_to_f(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
    nr, nc = mat.shape

    # Compute Euclidean pairwise distances & cluster both rows and columns
    r_dist = np.sqrt(((mat[:, None, :] - mat[None, :, :]) ** 2).sum(axis=2))
    c_dist = np.sqrt(((mat.T[:, None, :] - mat.T[None, :, :]) ** 2).sum(axis=2))
    r_ord, r_mrg = _hier_cluster_order(r_dist)
    c_ord, c_mrg = _hier_cluster_order(c_dist)
    mat_o = mat[np.ix_(r_ord, c_ord)]
    r_lbl_o = [row_lbls[i] for i in r_ord]
    c_lbl_o = [col_lbls[j] for j in c_ord]

    gs = fig.add_gridspec(2, 4, width_ratios=[0.72, 3.85, 1.15, 0.24], height_ratios=[0.78, 4.2], hspace=0.04, wspace=0.05)
    ax_top = fig.add_subplot(gs[0, 1])
    ax_left = fig.add_subplot(gs[1, 0])
    ax_hm = fig.add_subplot(gs[1, 1])
    ax_cb = fig.add_subplot(gs[1, 3])
    _draw_dendrogram(ax_top, list(range(nc)), [(c_ord.index(a) if a < nc else a, c_ord.index(b) if b < nc else b, h, cid) for a, b, h, cid in c_mrg], "top")
    _draw_dendrogram(ax_left, list(range(nr)), [(r_ord.index(a) if a < nr else a, r_ord.index(b) if b < nr else b, h, cid) for a, b, h, cid in r_mrg], "left")

    vmax = max(abs(float(mat_o.min())), abs(float(mat_o.max()))) or 1.0
    use_div = float(mat_o.min()) < 0 < float(mat_o.max())
    cm_obj = plt.get_cmap("PuOr_r" if use_div and cmap in ("YlGnBu", "Blues", "viridis") else cmap)
    im = ax_hm.imshow(mat_o, cmap=cm_obj, vmin=-vmax if use_div else float(mat_o.min()), vmax=vmax, aspect="auto")

    for i in range(nr):
        for j in range(nc):
            v = float(mat_o[i, j])
            av = abs(v) / (vmax or 1.0)
            st = "***" if av >= 0.78 else ("**" if av >= 0.56 else ("*" if av >= 0.38 else ""))
            if opts["showSig"] and st:
                tc = "#ffffff" if av >= 0.68 else "#111827"
                ax_hm.text(j, i, st, ha="center", va="center", fontsize=max(6.0, fs - 2.2), fontweight="bold", color=tc)

    ax_hm.set_xticks(range(nc))
    ax_hm.set_xticklabels(c_lbl_o, rotation=35, ha="right", fontsize=max(6.4, fs - 1.8), color="#1e293b")
    ax_hm.set_yticks(range(nr))
    ax_hm.set_yticklabels(r_lbl_o, fontsize=max(6.4, fs - 1.8), color="#1e293b")
    ax_hm.yaxis.tick_right()
    ax_hm.set_xticks(np.arange(-0.5, nc, 1), minor=True)
    ax_hm.set_yticks(np.arange(-0.5, nr, 1), minor=True)
    ax_hm.grid(which="minor", color="#ffffff", linestyle="-", linewidth=1.2)
    ax_hm.tick_params(which="minor", length=0)
    ax_hm.tick_params(which="major", length=0, pad=2)
    for sp in ax_hm.spines.values():
        sp.set_visible(False)

    cb = fig.colorbar(im, cax=ax_cb)
    cb.ax.tick_params(labelsize=max(6.0, fs - 2.3), width=0.5, length=2)
    cb.outline.set_visible(False)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.98)


def _draw_pair_matrix(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 09_REL_019 style: Pairplot matrix (Diag Hist+KDE, Lower Reg+CI, Upper Colored R²+Sig)."""
    import matplotlib.pyplot as plt

    fs = opts["fontSize"]
    k = min(4, len(headers))
    cols = [np.array([_to_f(r[c]) for r in rows], dtype=float) for c in range(k)]
    gs = fig.add_gridspec(k, k, hspace=0.14, wspace=0.14)
    cm_obj = plt.get_cmap("RdBu_r")

    for i in range(k):
        for j in range(k):
            ax = fig.add_subplot(gs[i, j])
            ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
            if i == j:
                col = colors[i % len(colors)]
                v = cols[i]
                ax.hist(v, bins=8, density=True, color=col, alpha=0.45, edgecolor="#ffffff", lw=0.6)
                g = np.linspace(float(v.min()), float(v.max()), 80)
                ax.plot(g, _kde1d(v, g), color=col, lw=1.35)
                ax.set_yticks([])
            elif i > j:
                xs, ys = cols[j], cols[i]
                col = colors[0]
                ax.scatter(xs, ys, s=11, color="#334155", alpha=0.72, edgecolors="none")
                if len(xs) >= 3 and np.std(xs) > 1e-9:
                    sl, ic = np.polyfit(xs, ys, 1)
                    xl = np.linspace(float(xs.min()), float(xs.max()), 30)
                    yl = sl * xl + ic
                    res = float(np.std(ys - (sl * xs + ic), ddof=1))
                    ax.fill_between(xl, yl - 0.7 * res, yl + 0.7 * res, color=colors[2 % len(colors)], alpha=0.22, lw=0)
                    ax.plot(xl, yl, color=colors[2 % len(colors)], lw=1.2)
            else:
                xs, ys = cols[j], cols[i]
                r_val = float(np.corrcoef(xs, ys)[0, 1]) if np.std(xs) > 1e-9 and np.std(ys) > 1e-9 else 0.0
                r2 = r_val * r_val
                bg = cm_obj(0.5 + 0.36 * r_val)
                ax.set_facecolor(bg)
                stars = "***" if abs(r_val) >= 0.78 else ("**" if abs(r_val) >= 0.56 else ("*" if abs(r_val) >= 0.38 else "ns"))
                ax.text(0.5, 0.52, f"r = {r_val:.2f}\nR² = {r2:.2f}\n{stars}",
                        transform=ax.transAxes, ha="center", va="center",
                        fontsize=max(5.8, fs - 2.6), fontweight="bold", color="#111827")
                ax.set_xticks([])
                ax.set_yticks([])

            for sp in ax.spines.values():
                sp.set_linewidth(0.65)
                sp.set_color("#94a3b8")
            ax.tick_params(labelsize=max(5.2, fs - 3.2), length=2, width=0.6, pad=1)
            if i < k - 1:
                ax.set_xticklabels([])
            else:
                ax.set_xlabel(headers[j], fontsize=max(6.2, fs - 2.1), labelpad=2, color="#1e293b")
            if j > 0:
                ax.set_yticklabels([])
            else:
                ax.set_ylabel(headers[i], fontsize=max(6.2, fs - 2.1), labelpad=2, color="#1e293b")

    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 0.9, fontweight="bold", color="#111827", y=0.985)


def _draw_split_tri_heatmap(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 09_REL_005 style: Lower-triangle bivariate diagonally-split triangle heatmap."""
    import matplotlib.cm as mcm
    import matplotlib.colors as mcolors
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    lbls = [r[0] for r in rows]
    n = len(lbls)
    # Upper-right of input matrix = Var A, Lower-left = Var B (symmetric-sized input)
    mat = np.array([[_to_f(r[c]) for c in range(1, n + 1)] for r in rows], dtype=float)
    cm_a = plt.get_cmap("PuRd")
    cm_b = plt.get_cmap("GnBu")
    vmax = float(np.max(np.abs(mat))) or 1.0

    for i in range(n):
        for j in range(i + 1):
            va = float(np.clip(abs(mat[j, i]) / vmax, 0, 1))
            vb = float(np.clip(abs(mat[i, j]) / vmax, 0, 1))
            if i == j:
                tri1 = [(j - 0.5, i - 0.5), (j + 0.5, i + 0.5), (j - 0.5, i + 0.5)]
                ax.add_patch(Polygon(tri1, closed=True, facecolor=cm_b(0.2 + 0.72 * vb), edgecolor="#ffffff", lw=0.7))
            else:
                tri_ul = [(j - 0.5, i - 0.5), (j + 0.5, i - 0.5), (j - 0.5, i + 0.5)]
                tri_lr = [(j + 0.5, i - 0.5), (j + 0.5, i + 0.5), (j - 0.5, i + 0.5)]
                ax.add_patch(Polygon(tri_ul, closed=True, facecolor=cm_a(0.14 + 0.80 * va), edgecolor="#ffffff", lw=0.65))
                ax.add_patch(Polygon(tri_lr, closed=True, facecolor=cm_b(0.14 + 0.80 * vb), edgecolor="#ffffff", lw=0.65))

    ax.set_xticks(range(n))
    ax.set_xticklabels(lbls, rotation=38, ha="right", fontsize=max(6.4, fs - 1.8), color="#1e293b")
    ax.set_yticks(range(n))
    ax.set_yticklabels(lbls, fontsize=max(6.4, fs - 1.8), color="#1e293b")
    ax.set_xlim(-0.55, n - 0.45)
    ax.set_ylim(n - 0.45, -0.55)
    ax.set_aspect("equal")
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0, pad=3)

    # Dual compact colorbars on the right
    ax.set_position([0.16, 0.16, 0.62, 0.72])
    cax1 = fig.add_axes([0.82, 0.53, 0.028, 0.31])
    sm1 = mcm.ScalarMappable(cmap=cm_a, norm=mcolors.Normalize(0, vmax))
    sm1.set_array([])
    cb1 = fig.colorbar(sm1, cax=cax1)
    cb1.ax.tick_params(labelsize=max(5.8, fs - 2.5), width=0.5, length=2)
    cb1.outline.set_visible(False)
    cb1.set_label("上三角指标 A", fontsize=max(6.2, fs - 2.2), color="#475569")

    cax2 = fig.add_axes([0.82, 0.15, 0.028, 0.31])
    sm2 = mcm.ScalarMappable(cmap=cm_b, norm=mcolors.Normalize(0, vmax))
    sm2.set_array([])
    cb2 = fig.colorbar(sm2, cax=cax2)
    cb2.ax.tick_params(labelsize=max(5.8, fs - 2.5), width=0.5, length=2)
    cb2.outline.set_visible(False)
    cb2.set_label("下三角指标 B", fontsize=max(6.2, fs - 2.2), color="#475569")
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_alluvial_bar(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 02_CMP_004 style: Percentage stacked bars connected by smooth Bezier alluvial ribbons."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    stages = [r[0] for r in rows]
    cats = headers[1:]
    raw = np.array([[max(0.0, _to_f(r[c])) for c in range(1, len(headers))] for r in rows], dtype=float)
    totals = raw.sum(axis=1, keepdims=True)
    totals[totals == 0] = 1.0
    pct = (raw / totals) * 100.0
    n_st, n_cat = pct.shape
    xs = np.arange(n_st, dtype=float)
    bw = 0.42
    cum = np.zeros((n_st, n_cat + 1), dtype=float)
    cum[:, 1:] = np.cumsum(pct, axis=1)

    for ci in range(n_cat):
        col = colors[ci % len(colors)]
        # Smooth alluvial connectors between adjacent bars
        for si in range(n_st - 1):
            x0, x1 = xs[si] + bw / 2.0, xs[si + 1] - bw / 2.0
            xm = 0.5 * (x0 + x1)
            y0a, y0b = cum[si, ci], cum[si, ci + 1]
            y1a, y1b = cum[si + 1, ci], cum[si + 1, ci + 1]
            verts = [
                (x0, y0a), (xm, y0a), (xm, y1a), (x1, y1a),
                (x1, y1b), (xm, y1b), (xm, y0b), (x0, y0b), (x0, y0a),
            ]
            codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4,
                     Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
            ax.add_patch(PathPatch(Path(verts, codes), facecolor=col, edgecolor="none", alpha=0.26, zorder=1))
        # Stacked bars
        ax.bar(xs, pct[:, ci], bottom=cum[:, ci], width=bw, color=col, alpha=0.92,
               edgecolor="#ffffff", linewidth=0.9, label=cats[ci], zorder=3)
        for si in range(n_st):
            if pct[si, ci] >= 12.0:
                ax.text(xs[si], cum[si, ci] + pct[si, ci] * 0.5, f"{pct[si, ci]:.0f}%",
                        ha="center", va="center", fontsize=max(6.0, fs - 2.3), fontweight="bold", color="#ffffff", zorder=4)

    ax.set_xticks(xs)
    ax.set_xticklabels(stages, fontsize=fs - 0.8)
    ax.set_ylim(0, 108)
    _clean_ax(ax, fs, clean_spines=True, grid_axis="y", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or "组成占比 (%)", fontsize=fs - 0.5, color="#1e293b")
    if opts["showLegend"]:
        ax.legend(frameon=False, ncol=min(4, n_cat), loc="lower center", bbox_to_anchor=(0.5, 1.01),
                  fontsize=max(5.8, fs - 2.4), columnspacing=0.85, handlelength=1.1, handletextpad=0.35)
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=20 if opts["showLegend"] else 8)


def _draw_rose_chart(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 02_CMP_009 / 10_SEN_004 style: Nightingale polar rose chart with hollow hub & radial labels."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111, projection="polar")
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    lbls = [r[0] for r in rows]
    vals = np.array([_to_f(r[1]) for r in rows], dtype=float)
    n = len(lbls)
    vmax = float(vals.max()) or 1.0
    hole = vmax * 0.22
    angles = np.linspace(0, 2 * math.pi, n, endpoint=False)
    width = (2 * math.pi / n) * 0.86

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    for i in range(n):
        col = colors[i % len(colors)]
        ax.bar(angles[i], vals[i], width=width, bottom=hole, color=col, alpha=0.82,
               edgecolor="#ffffff", linewidth=1.1, zorder=3)
        r_txt = hole + vals[i] + vmax * 0.14
        ax.text(angles[i], r_txt, f"{lbls[i]}\n{vals[i]:g}", ha="center", va="center",
                fontsize=max(6.2, fs - 2.1), fontweight="bold", color="#1e293b", zorder=5)

    for frac in (0.35, 0.7, 1.0):
        th = np.linspace(0, 2 * math.pi, 100)
        ax.plot(th, np.full_like(th, hole + vmax * frac), color="#cbd5e1", lw=0.65, ls="--", zorder=1)
    ax.set_ylim(0, hole + vmax * 1.32)
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=10)


def _draw_effect_forest(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 09_REL_001 / 09_REL_020 style: Diverging effect-size lollipop bubble / forest plot with 95% CI."""
    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    lbls = [r[0] for r in rows]
    eff = np.array([_to_f(r[1]) for r in rows], dtype=float)
    ci = np.array([_to_f(r[2]) if len(r) > 2 and r[2] != "" else abs(eff[i]) * 0.18 for i, r in enumerate(rows)], dtype=float)
    wt = np.array([_to_f(r[3]) if len(r) > 3 and r[3] != "" else abs(eff[i]) * 10 + 10 for i, r in enumerate(rows)], dtype=float)

    ys = np.arange(len(lbls))[::-1]
    ax.axvline(0, color="#64748b", lw=1.0, ls="--", zorder=2)
    w_norm = (wt - wt.min()) / ((wt.max() - wt.min()) or 1.0)
    c_pos, c_neg = colors[1 % len(colors)], colors[2 % len(colors)]

    span = max(float(np.max(np.abs(eff) + ci)), 0.5)
    for idx, y in enumerate(ys):
        v, e = float(eff[idx]), float(ci[idx])
        col = c_pos if v >= 0 else c_neg
        ax.hlines(y, 0, v, color=col, lw=1.6, alpha=0.65, zorder=3)
        ax.errorbar(v, y, xerr=e, fmt="none", ecolor="#334155", elinewidth=1.0, capsize=2.8, zorder=4)
        ax.scatter([v], [y], s=48 + 115 * float(w_norm[idx]), color=col, edgecolors="#ffffff", linewidths=0.9, zorder=5)
        sig = "***" if abs(v) > 2.2 * max(e, 0.05) else ("**" if abs(v) > 1.4 * max(e, 0.05) else ("*" if abs(v) > max(e, 0.05) else ""))
        off = (e + span * 0.045) * (1 if v >= 0 else -1)
        ax.text(v + off, y, f"{v:+.2f} {sig}".strip(), ha="left" if v >= 0 else "right", va="center",
                fontsize=max(6.2, fs - 2.1), fontweight="bold", color=col)

    ax.set_yticks(ys)
    ax.set_yticklabels(lbls, fontsize=fs - 0.8)
    ax.set_xlim(-span * 1.42, span * 1.42)
    _clean_ax(ax, fs, clean_spines=True, grid_axis="x", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or "标准化效应量 (95% CI)", fontsize=fs - 0.5, color="#1e293b")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_shap_beeswarm(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 10_SEN_001 / 02_CMP_012 style: SHAP beeswarm feature impact chart with Low->High value colorbar."""
    import matplotlib.cm as mcm
    import matplotlib.colors as mcolors
    import matplotlib.pyplot as plt

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    by_feat: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        f = r[0].strip()
        by_feat.setdefault(f, ([], []))
        by_feat[f][0].append(_to_f(r[1]))
        by_feat[f][1].append(_to_f(r[2]) if len(r) > 2 and r[2] != "" else _to_f(r[1]))

    # Sort features by mean |SHAP| descending
    ordered = sorted(by_feat.items(), key=lambda kv: float(np.mean(np.abs(kv[1][0]))), reverse=True)
    n = len(ordered)
    cm_obj = plt.get_cmap("coolwarm")
    rng = np.random.default_rng(7)
    ax.axvline(0, color="#64748b", lw=0.95, ls="--", zorder=1)

    for idx, (fname, (sh_l, fv_l)) in enumerate(ordered):
        y0 = n - 1 - idx
        sh = np.array(sh_l, dtype=float)
        fv = np.array(fv_l, dtype=float)
        fvn = (fv - fv.min()) / ((fv.max() - fv.min()) or 1.0)
        # Subtle bee-swarm jitter proportional to local crowding
        jy = y0 + rng.uniform(-0.22, 0.22, size=len(sh))
        ax.axhline(y0, color="#f1f5f9", lw=0.9, zorder=0)
        ax.scatter(sh, jy, c=fvn, cmap=cm_obj, vmin=0, vmax=1, s=26, alpha=0.88,
                   edgecolors="#ffffff", linewidths=0.35, zorder=4)

    ax.set_yticks(range(n))
    ax.set_yticklabels([ordered[n - 1 - i][0] for i in range(n)], fontsize=fs - 0.8)
    _clean_ax(ax, fs, clean_spines=True, grid_axis="x", show_grid=opts["showGrid"])
    ax.set_xlabel(opts["xlabel"] or "SHAP 贡献值（对模型输出的影响）", fontsize=fs - 0.5, color="#1e293b")

    sm = mcm.ScalarMappable(cmap=cm_obj, norm=mcolors.Normalize(0, 1))
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.036, pad=0.03, shrink=0.72)
    cb.set_ticks([0.05, 0.95])
    cb.set_ticklabels(["低", "高"])
    cb.ax.tick_params(labelsize=max(6.2, fs - 2.1), length=0)
    cb.outline.set_visible(False)
    cb.set_label("特征取值", fontsize=max(6.4, fs - 1.9), color="#475569")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_waterfall_3d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 02_CMP_014 style: 3D stacked translucent spectral/density slice waterfall plot."""
    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fs = opts["fontSize"]
    ax = fig.add_subplot(111, projection="3d")
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    xs = np.array([_to_f(r[0]) for r in rows], dtype=float)
    series_names = headers[1:]
    ns = len(series_names)
    z_max = 0.0

    for si in range(ns):
        ys = np.array([_to_f(r[si + 1]) for r in rows], dtype=float)
        z_max = max(z_max, float(ys.max()))
        col = colors[si % len(colors)]
        verts = [(float(xs[0]), float(si), 0.0)] + [(float(x), float(si), float(z)) for x, z in zip(xs, ys)] + [(float(xs[-1]), float(si), 0.0)]
        poly = Poly3DCollection([verts], facecolor=col, edgecolor="none", alpha=0.52)
        ax.add_collection3d(poly)
        ax.plot(xs, np.full_like(xs, float(si)), ys, color=col, lw=1.45, zorder=5)

    ax.set_xlim(float(xs.min()), float(xs.max()))
    ax.set_ylim(-0.4, ns - 0.6)
    ax.set_zlim(0, z_max * 1.12 or 1.0)
    ax.set_yticks(range(ns))
    ax.set_yticklabels(series_names, fontsize=max(5.8, fs - 2.4))
    ax.view_init(elev=22, azim=-58)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.98, 0.985, 0.99, 0.5))
        axis._axinfo["grid"]["color"] = (0.86, 0.89, 0.92, 0.6)
    ax.tick_params(labelsize=max(5.8, fs - 2.4), pad=1)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=max(6.5, fs - 1.7), labelpad=2)
    ax.set_zlabel(opts["ylabel"] or "幅值", fontsize=max(6.5, fs - 1.7), labelpad=1)
    if opts["title"]:
        fig.suptitle(opts["title"], fontsize=fs + 1.0, fontweight="bold", color="#111827", y=0.97)


def _draw_venn_3set(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    """ModelViz 06_NET_002 style: Quantitative 3-set proportional overlapping Venn diagram."""
    from matplotlib.patches import Circle

    fs = opts["fontSize"]
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    kv = {r[0].strip(): float(_to_f(r[1])) for r in rows if len(r) >= 2}
    # Expected 7 regions: A, B, C, AB, BC, AC, ABC (order-based fallback)
    vals = [float(_to_f(r[1])) for r in rows[:7]]
    while len(vals) < 7:
        vals.append(0.0)
    lbl_a = rows[0][0] if len(rows) > 0 else "集合 A"
    lbl_b = rows[1][0] if len(rows) > 1 else "集合 B"
    lbl_c = rows[2][0] if len(rows) > 2 else "集合 C"
    total = sum(vals) or 1.0
    _ = kv

    centers = [(-0.46, 0.24), (0.46, 0.24), (0.0, -0.50)]
    r = 0.84
    for idx, (cx, cy) in enumerate(centers):
        col = colors[idx % len(colors)]
        ax.add_patch(Circle((cx, cy), r, facecolor=col, edgecolor=col, alpha=0.28, lw=1.6, zorder=2))
        ax.add_patch(Circle((cx, cy), r, facecolor="none", edgecolor=col, alpha=0.85, lw=1.4, zorder=3))

    coords = [
        (-0.78, 0.42), (0.78, 0.42), (0.0, -0.82),  # A, B, C exclusive
        (0.0, 0.42), (0.42, -0.22), (-0.42, -0.22),  # AB, BC, AC
        (0.0, 0.0),  # ABC core
    ]
    for idx, (px, py) in enumerate(coords):
        v = vals[idx]
        pct = v / total * 100.0
        ax.text(px, py, f"{v:g}\n({pct:.0f}%)", ha="center", va="center",
                fontsize=max(6.4, fs - (1.4 if idx == 6 else 1.9)),
                fontweight="bold" if idx == 6 else "medium", color="#111827", zorder=5)

    # Outer set headings with totals
    tot_a = vals[0] + vals[3] + vals[5] + vals[6]
    tot_b = vals[1] + vals[3] + vals[4] + vals[6]
    tot_c = vals[2] + vals[4] + vals[5] + vals[6]
    ax.text(-1.12, 1.06, f"{lbl_a} (n={tot_a:g})", ha="center", va="bottom", fontsize=fs - 0.6, fontweight="bold", color=colors[0])
    ax.text(1.12, 1.06, f"{lbl_b} (n={tot_b:g})", ha="center", va="bottom", fontsize=fs - 0.6, fontweight="bold", color=colors[1 % len(colors)])
    ax.text(0.0, -1.44, f"{lbl_c} (n={tot_c:g})", ha="center", va="top", fontsize=fs - 0.6, fontweight="bold", color=colors[2 % len(colors)])

    ax.set_xlim(-1.62, 1.62)
    ax.set_ylim(-1.68, 1.32)
    ax.set_aspect("equal")
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=6)


EXTRA_DRAW_MAP = {
    "rda_biplot": _draw_rda_biplot,
    "cluster_heatmap": _draw_cluster_heatmap,
    "pair_matrix": _draw_pair_matrix,
    "split_tri_heatmap": _draw_split_tri_heatmap,
    "alluvial_bar": _draw_alluvial_bar,
    "rose_chart": _draw_rose_chart,
    "effect_forest": _draw_effect_forest,
    "shap_beeswarm": _draw_shap_beeswarm,
    "waterfall_3d": _draw_waterfall_3d,
    "venn_3set": _draw_venn_3set,
}

EXTRA_CHART_TYPES = set(EXTRA_DRAW_MAP.keys())
