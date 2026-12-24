"""18 CUMCM / MCM Optimization, Planning, Evaluation & Industrial Control Chart Engines.

Pure offline Matplotlib + NumPy + Python stdlib (zero scipy/seaborn/sklearn dependencies).
Provides:
  pareto_2d, tornado_sens, slope_chart, dumbbell_plot, bland_altman, kaplan_meier,
  spc_control, acf_lag, bullet_kpi, pyramid_mirror, gantt_schedule, grouped_stack_bar,
  diverging_bar, step_band, mc_fan, feasible_region, topsis_rank, qq_residual.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Tuple

import numpy as np

from chart_advanced import _clean_ax, _smooth_spline, _to_f

LOGGER = logging.getLogger("scifigure.chart_opt")
_ERR_KEYS = ("sd", "err", "std", "ci", "sem", "误差", "标准差", "置信", "波动")


def _safe_f(val: str, default: float = 0.0) -> float:
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return default


def _is_num(val: str) -> bool:
    try:
        float(str(val).strip())
        return True
    except (ValueError, TypeError):
        return False


def _init_ax(fig: Any, opts: Dict[str, Any], **kw: Any) -> Tuple[Any, float]:
    ax = fig.add_subplot(111, **kw)
    ax.patch.set_alpha(0.0 if opts["transparent"] else 1.0)
    return ax, float(opts["fontSize"])


def _finish_ax(
    ax: Any, opts: Dict[str, Any], xl: str = "", yl: str = "", gaxis: str = "both",
    leg_loc: str = "", leg_ncol: int = 1, top_leg: bool = False, show_grid: bool | None = None,
) -> None:
    fs = float(opts["fontSize"])
    _clean_ax(ax, fs, clean_spines=opts["cleanSpines"], grid_axis=gaxis, show_grid=opts["showGrid"] if show_grid is None else show_grid)
    if opts["xlabel"] or xl:
        ax.set_xlabel(opts["xlabel"] or xl, fontsize=fs - 0.5, color="#1e293b")
    if opts["ylabel"] or yl:
        ax.set_ylabel(opts["ylabel"] or yl, fontsize=fs - 0.5, color="#1e293b")
    if opts["showLegend"] and (leg_loc or top_leg):
        if top_leg:
            ax.legend(
                frameon=False, ncol=leg_ncol, loc="lower center",
                bbox_to_anchor=(0.5, 1.02), borderaxespad=0.2,
                fontsize=max(6.3, fs - 1.9), columnspacing=0.95,
            )
        else:
            ax.legend(frameon=False, ncol=leg_ncol, loc=leg_loc, fontsize=max(6.4, fs - 1.8))
    if opts["title"]:
        ax.set_title(
            opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827",
            pad=25 if (top_leg and opts["showLegend"]) else 8,
        )


def _nudge_positions(vals: List[float], min_gap: float) -> List[float]:
    """Exact L2-optimal Pool-Adjacent-Violators separation ensuring pos[k] - pos[k-1] >= min_gap."""
    n = len(vals)
    if n <= 1:
        return list(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    shifted = [vals[order[k]] - k * min_gap for k in range(n)]
    blocks: List[List[float]] = []
    for u in shifted:
        blocks.append([u, 1.0])
        while len(blocks) >= 2 and (blocks[-2][0] / blocks[-2][1]) > (blocks[-1][0] / blocks[-1][1]):
            b_last = blocks.pop()
            blocks[-1][0] += b_last[0]
            blocks[-1][1] += b_last[1]
    pos: List[float] = []
    for b_sum, b_cnt in blocks:
        mean_u = b_sum / b_cnt
        for _ in range(int(b_cnt)):
            pos.append(mean_u + len(pos) * min_gap)
    out = [0.0] * n
    for idx, yv in zip(order, pos):
        out[idx] = yv
    return out


def _norm_ppf(p: np.ndarray) -> np.ndarray:
    """Pure-NumPy Beasley-Springer-Moro rational approximation for standard normal inverse CDF."""
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    a = [-3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2, 1.383577518672690e2, -3.066479806614716e1, 2.506628277459239e0]
    b = [-5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2, 6.680131188771972e1, -1.328068155288572e1]
    c = [-7.784894002430293e-3, -3.223964580411365e-1, -2.400758277161838e0, -2.549732539343734e0, 4.374664141464968e0, 2.938163982698783e0]
    d = [7.784695709041462e-3, 3.224671290700398e-1, 2.445134137142996e0, 3.754408661907416e0]
    out, m_lo, m_hi = np.empty_like(p, dtype=float), p < 0.02425, p > 1.0 - 0.02425
    m_md = (~m_lo) & (~m_hi)
    if np.any(m_lo):
        q = np.sqrt(-2.0 * np.log(p[m_lo]))
        out[m_lo] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0)
    if np.any(m_md):
        q = p[m_md] - 0.5
        r = q * q
        out[m_md] = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / ((((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r) + 1.0)
    if np.any(m_hi):
        q = np.sqrt(-2.0 * np.log(1.0 - p[m_hi]))
        out[m_hi] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0)
    return out


def _pareto_mask(xs: np.ndarray, ys: np.ndarray, maximize: bool = False) -> np.ndarray:
    keep = np.ones(len(xs), dtype=bool)
    for i in range(len(xs)):
        dom = ((xs >= xs[i]) & (ys >= ys[i]) & ((xs > xs[i]) | (ys > ys[i]))) if maximize else ((xs <= xs[i]) & (ys <= ys[i]) & ((xs < xs[i]) | (ys < ys[i])))
        if np.any(dom):
            keep[i] = False
    return keep


def _draw_pareto_2d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    variant = opts.get("variant", "classic")
    maximize = variant == "maximize"
    if variant == "multi_front" and len(headers) >= 3:
        groups: Dict[str, Tuple[List[float], List[float]]] = {}
        for r in rows:
            if len(r) >= 3:
                groups.setdefault(r[2], ([], []))[0].append(_to_f(r[0]))
                groups[r[2]][1].append(_to_f(r[1]))
        markers, all_fx, all_fy = ["o", "s", "^", "D"], [], []
        for idx, (gn, (xl, yl)) in enumerate(groups.items()):
            xa, ya = np.asarray(xl, dtype=float), np.asarray(yl, dtype=float)
            oi = np.argsort(xa)
            xa, ya, col = xa[oi], ya[oi], colors[idx % len(colors)]
            ax.plot(xa, ya, color=col, lw=1.8, ls="-" if idx == 0 else "--", zorder=3 + idx)
            ax.scatter(xa, ya, s=36, color=col, marker=markers[idx % len(markers)], edgecolors="#ffffff", lw=0.8, label=gn, zorder=4 + idx)
            all_fx.extend(xa.tolist())
            all_fy.extend(ya.tolist())
        fx, fy = np.asarray(all_fx, dtype=float), np.asarray(all_fy, dtype=float)
        pm = _pareto_mask(fx, fy, maximize=False)
        fx, fy = fx[pm], fy[pm]
    else:
        xs = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
        ys = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 2], dtype=float)
        has_tag = len(headers) >= 3 and any(("前沿" in r[2] or "pareto" in r[2].lower() or "最优" in r[2]) for r in rows if len(r) >= 3)
        is_front = np.asarray([("前沿" in r[2] or "pareto" in r[2].lower() or "最优" in r[2]) for r in rows if len(r) >= 2]) if has_tag else _pareto_mask(xs, ys, maximize)
        dom_x, dom_y, fx, fy = xs[~is_front], ys[~is_front], xs[is_front], ys[is_front]
        oi = np.argsort(fx)
        fx, fy = fx[oi], fy[oi]
        if len(dom_x):
            ax.scatter(dom_x, dom_y, s=26, color="#94a3b8", alpha=0.55, edgecolors="#ffffff", lw=0.5, label="可行非最优解", zorder=2)
        if len(fx) >= 2:
            ax.fill_between(fx, fy, float(np.max(ys)) if not maximize else float(np.min(ys)), color=colors[0], alpha=0.07, zorder=1)
        ax.plot(fx, fy, color=colors[0], lw=2.0, zorder=4)
        ax.scatter(fx, fy, s=42, color=colors[0], edgecolors="#ffffff", lw=0.9, label="帕累托前沿", zorder=5)

    if opts.get("showSig", True) and len(fx) >= 2:
        nx = (fx - fx.min()) / ((fx.max() - fx.min()) or 1.0)
        ny = (fy - fy.min()) / ((fy.max() - fy.min()) or 1.0)
        ut = (1.0, 1.0) if maximize else (0.0, 0.0)
        ki = int(np.argmin((nx - ut[0]) ** 2 + (ny - ut[1]) ** 2))
        kx, ky, cs = float(fx[ki]), float(fy[ki]), colors[2 % len(colors)]
        ax.scatter([kx], [ky], s=145, marker="*", color=cs, edgecolors="#ffffff", lw=0.8, label="膝点均衡解", zorder=7)
        ax.annotate(f"膝点 ({kx:g}, {ky:g})", xy=(kx, ky), xytext=(14, 14), textcoords="offset points",
                    fontsize=max(6.4, fs - 1.8), fontweight="bold", color=cs,
                    bbox={"boxstyle": "round,pad=0.22", "facecolor": "#ffffff", "edgecolor": cs, "lw": 0.75, "alpha": 0.94},
                    arrowprops={"arrowstyle": "->", "color": cs, "lw": 0.95}, zorder=8)
    ax.margins(x=0.10, y=0.14)
    _finish_ax(ax, opts, headers[0], headers[1], "both", "upper right")


def _draw_tornado_sens(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    has_base, base_val, items = len(headers) >= 4, 0.0, []
    for r in rows:
        if len(r) < 3:
            continue
        if has_base:
            base_val = _to_f(r[1])
            lo, hi = _to_f(r[2]) - base_val, _to_f(r[3]) - base_val
        else:
            lo, hi = _to_f(r[1]), _to_f(r[2])
        items.append((r[0], lo, hi, abs(hi - lo)))
    items.sort(key=lambda t: t[3])
    ys = np.arange(len(items), dtype=float)
    c_lo, c_hi = colors[0], colors[2 % len(colors)]
    lo_lbl, hi_lbl = (headers[2], headers[3]) if has_base else (headers[1], headers[2])
    m_abs = max((max(abs(it[1]), abs(it[2])) for it in items), default=1.0) or 1.0
    ax.axvline(base_val, color="#334155", lw=1.0, ls="--", zorder=4)
    for i, (_, lo, hi, _) in enumerate(items):
        ax.barh(ys[i], lo, left=base_val, height=0.56, color=c_lo, alpha=0.88, label=lo_lbl if i == 0 else None, zorder=3)
        ax.barh(ys[i], hi, left=base_val, height=0.56, color=c_hi, alpha=0.88, label=hi_lbl if i == 0 else None, zorder=3)
        for v in (lo, hi):
            if abs(v) >= m_abs * 0.02:
                ax.text(base_val + v + m_abs * 0.035 * (1 if v >= 0 else -1), ys[i], f"{v:+g}",
                        ha="left" if v >= 0 else "right", va="center", fontsize=max(6.4, fs - 1.9), fontweight="bold", color="#1e293b")
    ax.set_yticks(ys)
    ax.set_yticklabels([it[0] for it in items], fontsize=max(6.8, fs - 1.2))
    ax.set_xlim(base_val - m_abs * 1.36, base_val + m_abs * 1.36)
    ax.set_ylim(-0.62, max(0.62, len(items) - 0.35))
    _finish_ax(ax, opts, "目标值敏感性变动", "", "x", top_leg=True, leg_ncol=2)


def _draw_slope_chart(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    lbls = [r[0] for r in rows if len(r) >= 3]
    v0 = [_to_f(r[1]) for r in rows if len(r) >= 3]
    v1 = [_to_f(r[2]) for r in rows if len(r) >= 3]
    vmin, vmax = min(v0 + v1), max(v0 + v1)
    vsp = (vmax - vmin) or 1.0
    min_gap = max(vsp * 0.145, 7.5 if vsp >= 35.0 else vsp * 0.16) if len(lbls) <= 7 else max(vsp * 0.115, vsp / max(len(lbls), 1))
    l_pos, r_pos = _nudge_positions(v0, min_gap), _nudge_positions(v1, min_gap)
    y_lo_all = min(min(l_pos), min(r_pos), vmin)
    y_hi_all = max(max(l_pos), max(r_pos), vmax)
    ysp_eff = (y_hi_all - y_lo_all) or vsp
    top_hdr = y_hi_all + ysp_eff * 0.13
    for xv, hdr in ((0.0, headers[1]), (1.0, headers[2])):
        ax.plot([xv, xv], [y_lo_all - ysp_eff * 0.04, y_hi_all + ysp_eff * 0.03], color="#cbd5e1", lw=1.1, zorder=1)
        ax.text(xv, top_hdr, hdr, ha="center", va="bottom", fontsize=max(7.2, fs - 0.8), fontweight="bold", color="#1e293b")
    for i, (name, y0, y1) in enumerate(zip(lbls, v0, v1)):
        col = colors[1 % len(colors)] if y1 >= y0 else colors[2 % len(colors)]
        ax.plot([0.0, 1.0], [y0, y1], color=col, lw=2.0, alpha=0.88, zorder=3)
        ax.scatter([0.0, 1.0], [y0, y1], s=42, color=col, edgecolors="#ffffff", lw=0.9, zorder=5)
        ax.plot([0.0, -0.045, -0.14], [y0, y0, l_pos[i]], color=col, lw=0.75, alpha=0.58, zorder=2)
        ax.plot([1.0, 1.045, 1.14], [y1, y1, r_pos[i]], color=col, lw=0.75, alpha=0.58, zorder=2)
        ax.text(-0.165, l_pos[i], f"{name}  {y0:g}", ha="right", va="center", fontsize=max(6.2, fs - 2.0), color="#334155", zorder=6)
        ax.text(1.165, r_pos[i], f"{y1:g} ({y1 - y0:+g})", ha="left", va="center", fontsize=max(6.2, fs - 2.0), fontweight="bold", color=col, zorder=6)
    ax.set_xlim(-0.82, 1.88)
    ax.set_ylim(y_lo_all - ysp_eff * 0.10, top_hdr + ysp_eff * 0.13)
    ax.axis("off")
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=8)


def _draw_dumbbell_plot(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    lbls = [r[0] for r in rows if len(r) >= 3]
    av = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 3], dtype=float)
    bv = np.asarray([_to_f(r[2]) for r in rows if len(r) >= 3], dtype=float)
    ys = np.arange(len(lbls), dtype=float)[::-1]
    lo, hi = float(min(av.min(), bv.min())), float(max(av.max(), bv.max()))
    sp = (hi - lo) or 1.0
    c_up, c_dn = colors[1 % len(colors)], colors[2 % len(colors)]
    for i, y in enumerate(ys):
        va, vb = float(av[i]), float(bv[i])
        col = c_up if vb >= va else c_dn
        ax.hlines(y, va, vb, color=col, lw=2.6, alpha=0.72, zorder=2)
        ax.scatter([va], [y], s=54, color="#64748b", edgecolors="#ffffff", lw=0.9, label=headers[1] if i == 0 else None, zorder=4)
        ax.scatter([vb], [y], s=66, color=col, edgecolors="#ffffff", lw=0.9, label=headers[2] if i == 0 else None, zorder=5)
        ax.text(max(va, vb) + sp * 0.055, y, f"Δ{vb - va:+g}", ha="left", va="center", fontsize=max(6.4, fs - 1.8), fontweight="bold", color=col)
    ax.set_yticks(ys)
    ax.set_yticklabels(lbls, fontsize=max(6.8, fs - 1.1))
    ax.set_xlim(lo - sp * 0.12, hi + sp * 0.34)
    _finish_ax(ax, opts, "指标数值", "", "x", top_leg=True, leg_ncol=2)


def _draw_bland_altman(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    a = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
    b = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 2], dtype=float)
    means, diffs = 0.5 * (a + b), a - b
    bias, sd = float(np.mean(diffs)), float(np.std(diffs, ddof=1)) or 1e-6
    hi_l, lo_l = bias + 1.96 * sd, bias - 1.96 * sd
    x_lo, x_hi = float(means.min()), float(means.max())
    xsp, c2 = (x_hi - x_lo) or 1.0, colors[2 % len(colors)]
    lx0, lx1 = x_lo - xsp * 0.06, x_hi + xsp * 0.04
    ax.fill_between([lx0, lx1], lo_l, hi_l, color=colors[0], alpha=0.08, zorder=1)
    ax.plot([lx0, lx1], [bias, bias], color=colors[0], lw=1.5, zorder=3)
    ax.plot([lx0, lx1], [hi_l, hi_l], color=c2, lw=1.25, ls="--", zorder=3)
    ax.plot([lx0, lx1], [lo_l, lo_l], color=c2, lw=1.25, ls="--", zorder=3)
    ax.scatter(means, diffs, s=38, color=colors[0], alpha=0.88, edgecolors="#ffffff", lw=0.85, zorder=5)
    tx = lx1 + xsp * 0.035
    for yv, tag, col in ((hi_l, f"+1.96SD\n{hi_l:+.2f}", c2), (bias, f"Bias\n{bias:+.2f}", colors[0]), (lo_l, f"-1.96SD\n{lo_l:+.2f}", c2)):
        ax.text(tx, yv, tag, ha="left", va="center", fontsize=max(6.2, fs - 2.1), fontweight="bold", color=col)
    ax.set_xlim(x_lo - xsp * 0.08, x_hi + xsp * 0.34)
    ysp = max(hi_l - lo_l, float(diffs.max() - diffs.min()), 0.5)
    ax.set_ylim(min(lo_l, float(diffs.min())) - ysp * 0.18, max(hi_l, float(diffs.max())) + ysp * 0.18)
    _finish_ax(ax, opts, f"两法均值 ({headers[0]} + {headers[1]})/2", f"差值 ({headers[0]} − {headers[1]})")


def _draw_kaplan_meier(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    if len(headers) >= 3 and not _is_num(rows[0][2]):
        groups: Dict[str, List[Tuple[float, int]]] = {}
        for r in rows:
            if len(r) >= 3:
                groups.setdefault(r[2], []).append((_to_f(r[0]), int(round(_safe_f(r[1], 1.0)))))
        for idx, (gn, evs) in enumerate(groups.items()):
            evs.sort(key=lambda t: t[0])
            col, nr, sc, vs = colors[idx % len(colors)], len(evs), 1.0, 0.0
            ts_o, ss_o, lo_o, hi_o, ct, cs = [0.0], [1.0], [1.0], [1.0], [], []
            for ti in sorted({e[0] for e in evs}):
                d = sum(1 for t, ev in evs if t == ti and ev == 1)
                c = sum(1 for t, ev in evs if t == ti and ev == 0)
                if d > 0 and nr > 0:
                    sc *= (1.0 - d / nr)
                    if nr > d:
                        vs += d / (nr * (nr - d))
                se = sc * math.sqrt(max(vs, 0.0))
                ts_o.append(ti); ss_o.append(sc); lo_o.append(max(0.0, sc - 1.96 * se)); hi_o.append(min(1.0, sc + 1.96 * se))
                if c > 0:
                    ct.append(ti); cs.append(sc)
                nr -= (d + c)
            ax.step(ts_o, ss_o, where="post", color=col, lw=2.0, label=gn, zorder=4)
            ax.fill_between(ts_o, lo_o, hi_o, step="post", color=col, alpha=0.14, edgecolor="none", zorder=2)
            if ct:
                ax.scatter(ct, cs, marker="+", s=40, color=col, lw=1.3, zorder=5)
    else:
        ts = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
        ci, si = 1, 0
        while ci < len(headers):
            ys = np.asarray([_to_f(r[ci]) for r in rows if len(r) > ci], dtype=float)
            scl = 100.0 if float(ys.max()) > 1.5 else 1.0
            ys, name = ys / scl, headers[ci]
            err = None
            if ci + 1 < len(headers) and any(k in headers[ci + 1].lower() for k in _ERR_KEYS):
                err = np.asarray([abs(_to_f(r[ci + 1])) / scl for r in rows if len(r) > ci + 1], dtype=float)
                ci += 2
            else:
                ci += 1
            col = colors[si % len(colors)]
            ax.step(ts[:len(ys)], ys, where="post", color=col, lw=2.0, label=name, zorder=4)
            if err is not None:
                ax.fill_between(ts[:len(ys)], np.clip(ys - err, 0, 1), np.clip(ys + err, 0, 1), step="post", color=col, alpha=0.14, zorder=2)
            si += 1
    if opts.get("showSig", True):
        ax.axhline(0.5, color="#94a3b8", lw=0.95, ls="--", zorder=1)
        x0, x1 = ax.get_xlim()
        ax.text(x0 + (x1 - x0) * 0.02, 0.52, "中位生存 / 50% 可靠度", fontsize=max(6.0, fs - 2.3), color="#64748b", va="bottom")
    ax.set_ylim(-0.03, 1.06)
    _finish_ax(ax, opts, headers[0], "生存率 / 可靠度 S(t)", "both", "lower left")


def _draw_spc_control(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    xlbls = [r[0] for r in rows if len(r) >= 2]
    xs, ys = np.arange(len(xlbls), dtype=float), np.asarray([_to_f(r[1]) for r in rows if len(r) >= 2], dtype=float)
    if len(headers) >= 5 and all(_is_num(rows[0][k]) for k in (2, 3, 4)):
        cl, ucl, lcl = _to_f(rows[0][2]), _to_f(rows[0][3]), _to_f(rows[0][4])
        sig = max((ucl - cl) / 3.0, 1e-6)
    else:
        cl = float(np.mean(ys))
        mr = float(np.mean(np.abs(np.diff(ys)))) if len(ys) > 1 else float(np.std(ys, ddof=1))
        sig = max(mr / 1.128, float(np.std(ys, ddof=1)) * 0.65, 1e-6)
        ucl, lcl = cl + 3.0 * sig, cl - 3.0 * sig
    xr = len(xs) - 0.55
    ax.fill_between([-0.45, xr], cl - sig, cl + sig, color=colors[1 % len(colors)], alpha=0.08, zorder=1)
    ax.fill_between([-0.45, xr], lcl, ucl, color=colors[0], alpha=0.05, zorder=0)
    ax.plot([-0.45, xr], [cl, cl], color=colors[1 % len(colors)], lw=1.35, zorder=2)
    ax.plot([-0.45, xr], [ucl, ucl], color="#c83e37", lw=1.25, ls="--", zorder=2)
    ax.plot([-0.45, xr], [lcl, lcl], color="#c83e37", lw=1.25, ls="--", zorder=2)
    ax.plot(xs, ys, color=colors[0], lw=1.65, zorder=3)
    oob = (ys > ucl) | (ys < lcl)
    ax.scatter(xs[~oob], ys[~oob], s=32, color=colors[0], edgecolors="#ffffff", lw=0.8, label="受控样本", zorder=4)
    if np.any(oob):
        ax.scatter(xs[oob], ys[oob], s=58, color="#c83e37", edgecolors="#ffffff", lw=0.95, label="越界失控点", zorder=6)
        for ox, oy in zip(xs[oob], ys[oob]):
            ax.annotate("越界", xy=(ox, oy), xytext=(0, 7 if oy > ucl else -11), textcoords="offset points", ha="center", fontsize=max(6.0, fs - 2.3), fontweight="bold", color="#c83e37")
    for yv, txt, col in ((ucl, f" UCL {ucl:.2f}", "#c83e37"), (cl, f" CL {cl:.2f}", colors[1 % len(colors)]), (lcl, f" LCL {lcl:.2f}", "#c83e37")):
        ax.text(xr + 0.15, yv, txt, ha="left", va="center", fontsize=max(6.2, fs - 2.1), fontweight="bold", color=col)
    step = max(1, math.ceil(len(xlbls) / 7))
    ax.set_xticks(xs[::step]); ax.set_xticklabels(xlbls[::step])
    ax.set_xlim(-0.5, len(xs) + max(2.8, len(xs) * 0.28))
    sp = max(ucl - lcl, float(ys.max() - ys.min()), 1.0)
    ax.set_ylim(min(lcl, float(ys.min())) - sp * 0.18, max(ucl, float(ys.max())) + sp * 0.22)
    _finish_ax(ax, opts, headers[0], headers[1], "y", top_leg=True, leg_ncol=2)


def _draw_acf_lag(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    if len(headers) >= 2 and _is_num(rows[0][0]) and _is_num(rows[0][1]):
        lags = np.asarray([_to_f(r[0]) for r in rows], dtype=float)
        acf = np.asarray([_to_f(r[1]) for r in rows], dtype=float)
        ci = _to_f(rows[0][2]) if len(headers) >= 3 and _is_num(rows[0][2]) else (1.96 / math.sqrt(max(len(lags) * 4, 24)))
    else:
        cidx = 1 if len(headers) >= 2 and _is_num(rows[0][1]) else 0
        seq = np.asarray([_to_f(r[cidx]) for r in rows if len(r) > cidx], dtype=float)
        seq = seq - float(np.mean(seq))
        var = float(np.dot(seq, seq)) or 1.0
        ml = min(16, max(4, len(seq) // 2))
        lags = np.arange(0, ml + 1, dtype=float)
        acf = np.asarray([float(np.dot(seq[:len(seq) - k], seq[k:])) / var if k > 0 else 1.0 for k in range(ml + 1)])
        ci = 1.96 / math.sqrt(max(len(seq), 10))
    ax.axhspan(-ci, ci, color=colors[0], alpha=0.13, label="95% 置信带", zorder=1)
    ax.axhline(ci, color=colors[0], lw=0.95, ls="--", alpha=0.75, zorder=2)
    ax.axhline(-ci, color=colors[0], lw=0.95, ls="--", alpha=0.75, zorder=2)
    ax.axhline(0.0, color="#475569", lw=0.9, zorder=2)
    for lk, av in zip(lags, acf):
        sig = abs(av) > ci and lk > 0
        col = colors[2 % len(colors)] if lk == 0 else (colors[0] if sig else "#94a3b8")
        ax.vlines(lk, 0.0, av, color=col, lw=2.0, zorder=3)
        ax.scatter([lk], [av], s=36 if sig or lk == 0 else 24, color=col, edgecolors="#ffffff", lw=0.7, zorder=4)
    ax.set_ylim(min(-1.05, float(acf.min()) - 0.14), max(1.08, float(acf.max()) + 0.12))
    ax.set_xlim(float(lags.min()) - 0.6, float(lags.max()) + 0.6)
    _finish_ax(ax, opts, "滞后阶数 (Lag)", "自相关系数 (ACF)", "y", "upper right")


def _draw_bullet_kpi(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    lbls = [r[0] for r in rows if len(r) >= 3]
    act = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 3], dtype=float)
    tgt = np.asarray([_to_f(r[2]) for r in rows if len(r) >= 3], dtype=float)
    vlim = np.asarray([_to_f(r[3]) if len(r) >= 4 and _is_num(r[3]) else max(act[i], tgt[i]) * 1.18 for i, r in enumerate(rows) if len(r) >= 3], dtype=float)
    ys = np.arange(len(lbls), dtype=float)[::-1]
    xmax = float(np.max(np.maximum(vlim, np.maximum(act, tgt)))) or 1.0
    for i, y in enumerate(ys):
        lim, a, t = float(vlim[i]), float(act[i]), float(tgt[i])
        ax.barh(y, lim, height=0.58, color="#f1f5f9", zorder=1)
        ax.barh(y, lim * 0.78, height=0.58, color="#e2e8f0", zorder=2)
        ax.barh(y, lim * 0.52, height=0.58, color="#cbd5e1", zorder=3)
        col = colors[1 % len(colors)] if a >= t else colors[0]
        ax.barh(y, a, height=0.28, color=col, alpha=0.95, zorder=4)
        ax.vlines(t, y - 0.30, y + 0.30, color="#111827", lw=2.3, zorder=6)
        ax.text(lim + xmax * 0.03, y, f"{a:g} / {t:g}", ha="left", va="center", fontsize=max(6.4, fs - 1.8), fontweight="bold", color=col)
    ax.set_yticks(ys); ax.set_yticklabels(lbls, fontsize=max(6.8, fs - 1.1))
    ax.set_xlim(0.0, xmax * 1.28)
    _finish_ax(ax, opts, "实际达成值（竖线为目标基准）", "", "x")


def _draw_pyramid_mirror(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.ticker import FuncFormatter

    ax, fs = _init_ax(fig, opts)
    lbls = [r[0] for r in rows if len(r) >= 3]
    lv = np.asarray([abs(_to_f(r[1])) for r in rows if len(r) >= 3], dtype=float)
    rv = np.asarray([abs(_to_f(r[2])) for r in rows if len(r) >= 3], dtype=float)
    ys, vmax = np.arange(len(lbls), dtype=float), float(max(lv.max(), rv.max())) or 1.0
    ax.barh(ys, -lv, height=0.62, color=colors[0], alpha=0.88, edgecolor="#ffffff", lw=0.6, label=headers[1], zorder=3)
    ax.barh(ys, rv, height=0.62, color=colors[2 % len(colors)], alpha=0.88, edgecolor="#ffffff", lw=0.6, label=headers[2], zorder=3)
    ax.axvline(0.0, color="#334155", lw=0.95, zorder=4)
    for y, l_i, r_i in zip(ys, lv, rv):
        ax.text(-l_i - vmax * 0.035, y, f"{l_i:g}", ha="right", va="center", fontsize=max(6.2, fs - 2.0), color="#334155")
        ax.text(r_i + vmax * 0.035, y, f"{r_i:g}", ha="left", va="center", fontsize=max(6.2, fs - 2.0), color="#334155")
    ax.set_yticks(ys); ax.set_yticklabels(lbls, fontsize=max(6.8, fs - 1.2))
    ax.set_xlim(-vmax * 1.26, vmax * 1.26)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):g}"))
    _finish_ax(ax, opts, "双向规模 / 占比对比", "", "x", top_leg=True, leg_ncol=2)


def _draw_gantt_schedule(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    tasks, starts, durs, phases, progs = [], [], [], [], []
    for r in rows:
        if len(r) >= 3:
            tasks.append(r[0]); starts.append(_to_f(r[1])); durs.append(max(0.1, _to_f(r[2])))
            phases.append(r[3] if len(r) >= 4 and r[3] else "主流程")
            progs.append(float(np.clip(_safe_f(r[4], 100.0) if len(r) >= 5 and r[4] else 100.0, 0.0, 100.0)))
    up = list(dict.fromkeys(phases))
    pcol, ys, seen = {p: colors[i % len(colors)] for i, p in enumerate(up)}, np.arange(len(tasks), dtype=float), set()
    max_end = max((s + d for s, d in zip(starts, durs)), default=1.0)
    for i, (st, du, ph, pr) in enumerate(zip(starts, durs, phases, progs)):
        col, lbl = pcol[ph], (ph if ph not in seen else None)
        seen.add(ph)
        ax.barh(ys[i], du, left=st, height=0.54, color=col, alpha=0.32, edgecolor=col, lw=0.9, zorder=2)
        ax.barh(ys[i], du * (pr / 100.0), left=st, height=0.54, color=col, alpha=0.90, label=lbl, zorder=3)
        ax.text(st + du + max_end * 0.025, ys[i], f"{du:g} ({pr:.0f}%)" if len(headers) >= 5 else f"{du:g}",
                ha="left", va="center", fontsize=max(6.2, fs - 2.0), color="#334155")
    if opts.get("showSig", True):
        nx = max_end * 0.62
        ax.axvline(nx, color=colors[2 % len(colors)], lw=1.1, ls="--", zorder=5)
        ax.text(nx - max_end * 0.02, len(tasks) - 0.55, "里程碑", ha="right", va="bottom", fontsize=max(6.0, fs - 2.3), fontweight="bold",
                color=colors[2 % len(colors)], bbox={"boxstyle": "round,pad=0.14", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.88}, zorder=6)
    ax.set_yticks(ys); ax.set_yticklabels(tasks, fontsize=max(6.6, fs - 1.3)); ax.invert_yaxis()
    ax.set_xlim(min(0.0, min(starts)), max_end * 1.24)
    _finish_ax(ax, opts, "时间周期 / 工序节点", "", "x", top_leg=len(up) > 1, leg_ncol=min(4, len(up)))


def _draw_grouped_stack_bar(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    variant = opts.get("variant", "classic")
    if len(headers) >= 4 and not _is_num(rows[0][1]) and variant != "grouped":
        majors, subs, comps = list(dict.fromkeys(r[0] for r in rows)), list(dict.fromkeys(r[1] for r in rows)), headers[2:]
        lk = {(r[0], r[1]): [_safe_f(r[c]) for c in range(2, len(headers))] for r in rows}
        xm, bw, m_tot = np.arange(len(majors), dtype=float), 0.72 / max(1, len(subs)), 0.0
        for si, sg in enumerate(subs):
            off, bot = (si - (len(subs) - 1) / 2.0) * (bw + 0.03), np.zeros(len(majors), dtype=float)
            for ci, comp in enumerate(comps):
                vals = np.asarray([lk.get((mj, sg), [0.0] * len(comps))[ci] for mj in majors], dtype=float)
                ax.bar(xm + off, vals, bottom=bot, width=bw, color=colors[ci % len(colors)], alpha=0.90, edgecolor="#ffffff", lw=0.7, label=comp if si == 0 else None, zorder=3)
                bot += vals
            m_tot = max(m_tot, float(bot.max()))
            for mi, tot in enumerate(bot):
                ax.text(xm[mi] + off, tot + m_tot * 0.025, sg, ha="center", va="bottom", fontsize=max(5.8, fs - 2.5), color="#475569")
        ax.set_xticks(xm); ax.set_xticklabels(majors, fontsize=max(6.8, fs - 1.1)); ax.set_ylim(0, m_tot * 1.24 or 1.0)
        nc = len(comps)
    else:
        cats, snames = [r[0] for r in rows], headers[1:]
        mat = np.asarray([[_safe_f(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
        xs, ns = np.arange(len(cats), dtype=float), len(snames)
        if variant == "grouped":
            bw, ymax = 0.76 / max(1, ns), float(mat.max()) or 1.0
            for si in range(ns):
                off = (si - (ns - 1) / 2.0) * bw
                ax.bar(xs + off, mat[:, si], width=bw * 0.92, color=colors[si % len(colors)], alpha=0.90, edgecolor="#ffffff", lw=0.6, label=snames[si], zorder=3)
                for xi, v in zip(xs + off, mat[:, si]):
                    ax.text(xi, v + ymax * 0.02, f"{v:g}", ha="center", va="bottom", fontsize=max(5.8, fs - 2.5), color="#334155")
            ax.set_ylim(0, ymax * 1.22)
        else:
            bot = np.zeros(len(cats), dtype=float)
            for si in range(ns):
                ax.bar(xs, mat[:, si], bottom=bot, width=0.54, color=colors[si % len(colors)], alpha=0.90, edgecolor="#ffffff", lw=0.7, label=snames[si], zorder=3)
                bot += mat[:, si]
            ax.set_ylim(0, float(bot.max()) * 1.18 or 1.0)
        ax.set_xticks(xs); ax.set_xticklabels(cats, fontsize=max(6.8, fs - 1.1))
        nc = ns
    _finish_ax(ax, opts, headers[0], "指标值", "y", top_leg=True, leg_ncol=min(4, nc))


def _draw_diverging_bar(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    items = [(r[0], _to_f(r[1])) for r in rows if len(r) >= 2]
    items = list(reversed(items)) if opts.get("variant") == "unsorted" else sorted(items, key=lambda t: t[1])
    ys, vals = np.arange(len(items), dtype=float), np.asarray([it[1] for it in items], dtype=float)
    vmax = float(np.max(np.abs(vals))) or 1.0
    bcols = [colors[1 % len(colors)] if v >= 0 else colors[2 % len(colors)] for v in vals]
    ax.axvline(0.0, color="#334155", lw=0.95, zorder=4)
    ax.barh(ys, vals, height=0.58, color=bcols, alpha=0.90, zorder=3)
    for y, v, col in zip(ys, vals, bcols):
        ax.text(v + vmax * 0.035 * (1 if v >= 0 else -1), y, f"{v:+g}", ha="left" if v >= 0 else "right", va="center",
                fontsize=max(6.4, fs - 1.9), fontweight="bold", color=col)
    ax.set_yticks(ys); ax.set_yticklabels([it[0] for it in items], fontsize=max(6.8, fs - 1.2))
    ax.set_xlim(-vmax * 1.32, vmax * 1.32)
    _finish_ax(ax, opts, headers[1], "", "x")


def _draw_step_band(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    xs = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 2], dtype=float)
    ci, si = 1, 0
    while ci < len(headers):
        name, ys = headers[ci], np.asarray([_to_f(r[ci]) for r in rows if len(r) > ci], dtype=float)
        err = None
        if ci + 1 < len(headers) and any(k in headers[ci + 1].lower() for k in _ERR_KEYS):
            err = np.asarray([abs(_to_f(r[ci + 1])) for r in rows if len(r) > ci + 1], dtype=float)
            ci += 2
        else:
            ci += 1
        col, xc = colors[si % len(colors)], xs[:len(ys)]
        ax.step(xc, ys, where="post", color=col, lw=2.0, label=name, zorder=4)
        ax.scatter(xc, ys, s=24, color=col, edgecolors="#ffffff", lw=0.75, zorder=5)
        if err is not None:
            ax.fill_between(xc, ys - err, ys + err, step="post", color=col, alpha=0.17, edgecolor="none", zorder=2)
        si += 1
    ax.margins(x=0.05, y=0.14)
    _finish_ax(ax, opts, headers[0], "阶梯响应值", "both", "upper left")


def _draw_mc_fan(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    xs = np.asarray([_to_f(r[0]) for r in rows if len(r) >= 3], dtype=float)
    med = np.asarray([_to_f(r[1]) for r in rows if len(r) >= 3], dtype=float)
    if len(headers) >= 8:
        p05, p10, p25, p75, p90, p95 = [np.asarray([_to_f(r[c]) for r in rows], dtype=float) for c in range(2, 8)]
        spread = p95 - p05
    else:
        sd = np.asarray([abs(_to_f(r[2])) for r in rows if len(r) >= 3], dtype=float)
        p05, p95, p10, p90, p25, p75, spread = med - 1.96 * sd, med + 1.96 * sd, med - 1.282 * sd, med + 1.282 * sd, med - 0.674 * sd, med + 0.674 * sd, sd
    col, (sx, sm) = colors[0], _smooth_spline(xs, med, 140)
    for lo_a, hi_a, alp, lbl in ((p05, p95, 0.13, "95% CI"), (p10, p90, 0.22, "80% CI"), (p25, p75, 0.35, "50% CI")):
        ax.fill_between(sx, _smooth_spline(xs, lo_a, 140)[1], _smooth_spline(xs, hi_a, 140)[1], color=col, alpha=alp, edgecolor="none", label=lbl, zorder=2)
    ax.plot(sx, sm, color=col, lw=2.1, label="中位预测", zorder=5)
    zi = np.where(spread <= 1e-6)[0]
    if opts.get("showSig", True) and len(zi) and zi[-1] < len(xs) - 1:
        sx0 = float(xs[zi[-1]])
        ax.axvline(sx0, color=colors[2 % len(colors)], lw=1.05, ls="--", zorder=4)
        ylo = float(min(p05.min(), med.min()))
        ax.text(sx0 + (float(xs[-1] - xs[0]) * 0.02), ylo + (float(p95.max()) - ylo) * 0.04, "预测起点", ha="left", va="bottom",
                fontsize=max(6.2, fs - 2.1), fontweight="bold", color=colors[2 % len(colors)])
    ax.margins(x=0.04, y=0.10)
    _finish_ax(ax, opts, headers[0], headers[1], "both", "upper left", 2)


def _draw_feasible_region(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Polygon

    ax, fs = _init_ax(fig, opts)
    constraints, obj_c, xmax, ymax = [], ("max Z", 3.0, 2.0, "max"), 12.0, 12.0
    for r in rows:
        if len(r) < 5:
            continue
        kind, name, a, b, c = r[0].strip().lower(), r[1].strip(), _safe_f(r[2]), _safe_f(r[3]), _safe_f(r[4])
        if "范围" in kind or "bound" in kind:
            xmax, ymax = max(2.0, a), max(2.0, b)
        elif "目标" in kind or "obj" in kind:
            obj_c = (name, a, b, "min" if ("min" in name.lower() or "最小" in name) else "max")
        else:
            constraints.append((name, a, b, c, ">=" if (">=" in kind or ">=" in name or "≥" in name) else "<="))
    planes = [(-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, xmax), (0.0, 1.0, ymax)] + [((-a, -b, -c) if op == ">=" else (a, b, c)) for _, a, b, c, op in constraints]
    verts: List[Tuple[float, float]] = []
    for i in range(len(planes)):
        a1, b1, c1 = planes[i]
        for j in range(i + 1, len(planes)):
            a2, b2, c2 = planes[j]
            det = a1 * b2 - a2 * b1
            if abs(det) < 1e-9:
                continue
            px, py = (c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det
            if all(pa * px + pb * py <= pc + 1e-6 for pa, pb, pc in planes) and not any(abs(px - vx) < 1e-4 and abs(py - vy) < 1e-4 for vx, vy in verts):
                verts.append((px, py))
    xg = np.linspace(0.0, xmax, 160)
    for idx, (name, a, b, c, _) in enumerate(constraints):
        col = colors[idx % len(colors)]
        if abs(b) > 1e-7:
            yv = (c - a * xg) / b
            m = (yv >= -0.05 * ymax) & (yv <= 1.05 * ymax)
            if np.any(m):
                ax.plot(xg[m], yv[m], color=col, lw=1.4, label=name, zorder=3)
        elif abs(a) > 1e-7:
            ax.axvline(c / a, color=col, lw=1.4, label=name, zorder=3)
    if len(verts) >= 3:
        cx, cy = sum(v[0] for v in verts) / len(verts), sum(v[1] for v in verts) / len(verts)
        verts.sort(key=lambda v: math.atan2(v[1] - cy, v[0] - cx))
        ax.add_patch(Polygon(verts, closed=True, facecolor=colors[1 % len(colors)], edgecolor=colors[0], alpha=0.22, lw=1.4, zorder=2))
        ax.text(cx, cy, "可行域", ha="center", va="center", fontsize=max(6.8, fs - 1.3), fontweight="bold", color=colors[0], zorder=4)
        _, oa, ob, sense = obj_c
        scores = [oa * vx + ob * vy for vx, vy in verts]
        oi = int(np.argmax(scores) if sense == "max" else np.argmin(scores))
        ox, oy, oz, cs = verts[oi][0], verts[oi][1], scores[oi], colors[2 % len(colors)]
        for fr in (0.45, 0.72, 1.0):
            if abs(ob) > 1e-7:
                yo = (oz * fr - oa * xg) / ob
                m = (yo >= 0) & (yo <= ymax)
                if np.any(m):
                    ax.plot(xg[m], yo[m], color=cs, lw=1.05 if fr < 1.0 else 1.45, ls="--", alpha=0.72, zorder=4)
        ax.scatter([ox], [oy], s=140, marker="*", color=cs, edgecolors="#ffffff", lw=0.8, zorder=7)
        ax.annotate(f"最优 ({ox:g}, {oy:g})\nZ*={oz:g}", xy=(ox, oy), xytext=(-64 if ox > xmax * 0.6 else 14, -26 if oy > ymax * 0.7 else 14),
                    textcoords="offset points", fontsize=max(6.2, fs - 2.0), fontweight="bold", color=cs,
                    bbox={"boxstyle": "round,pad=0.22", "facecolor": "#ffffff", "edgecolor": cs, "lw": 0.8, "alpha": 0.94},
                    arrowprops={"arrowstyle": "->", "color": cs, "lw": 0.95}, zorder=8)
    ax.set_xlim(0.0, xmax); ax.set_ylim(0.0, ymax)
    _finish_ax(ax, opts, "决策变量 $x_1$", "决策变量 $x_2$")
    if opts["showLegend"] and constraints:
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.92, fontsize=max(6.0, fs - 2.3), loc="upper right")


def _draw_topsis_rank(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    schemes = [r[0] for r in rows if len(r) >= 3]
    has_ci = any(k in headers[-1].lower() for k in ("贴近", "综合", "topsis", "评分", "ci")) and len(headers) >= 4
    bcols = headers[1:-1] if has_ci else headers[1:]
    mat = np.asarray([[_safe_f(r[c]) for c in range(1, 1 + len(bcols))] for r in rows if len(r) >= 3], dtype=float)
    civ = np.asarray([_safe_f(r[-1]) for r in rows if len(r) >= 3], dtype=float) if has_ci else (mat.sum(axis=1) / (float(mat.sum(axis=1).max()) or 1.0))
    xs, bot = np.arange(len(schemes), dtype=float), np.zeros(len(schemes), dtype=float)
    for k, cn in enumerate(bcols):
        ax.bar(xs, mat[:, k], bottom=bot, width=0.50, color=colors[k % len(colors)], alpha=0.84, edgecolor="#ffffff", lw=0.75, label=cn, zorder=3)
        bot += mat[:, k]
    ax2 = ax.twinx()
    cl = colors[2 % len(colors)] if len(bcols) <= 2 else "#111827"
    ax2.plot(xs, civ, color=cl, lw=2.0, zorder=6, label=headers[-1] if has_ci else "贴近度 $C_i$")
    ax2.scatter(xs, civ, s=40, facecolor="#ffffff", edgecolor=cl, lw=1.5, zorder=7)
    bi = int(np.argmax(civ))
    if opts.get("showSig", True):
        ax2.annotate(f"#1 ({civ[bi]:.2f})", xy=(xs[bi], civ[bi]), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=max(6.2, fs - 2.0), fontweight="bold", color=cl)
    ax.set_xticks(xs); ax.set_xticklabels(schemes, fontsize=max(6.6, fs - 1.3))
    ax.set_ylim(0, float(bot.max()) * 1.24 or 1.0); ax2.set_ylim(0, max(1.08, float(civ.max()) * 1.22))
    _clean_ax(ax, fs, clean_spines=False, grid_axis="y", show_grid=opts["showGrid"])
    ax.spines["top"].set_visible(False); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_color(cl)
    ax2.tick_params(axis="y", colors=cl, labelsize=max(6.6, fs - 1.4), width=0.8, length=3.0)
    ax.set_xlabel(opts["xlabel"] or headers[0], fontsize=fs - 0.5, color="#1e293b")
    ax.set_ylabel(opts["ylabel"] or "加权指标贡献", fontsize=fs - 0.5, color="#1e293b")
    ax2.set_ylabel(headers[-1] if has_ci else "贴近度 $C_i$", fontsize=fs - 0.5, color=cl)
    if opts["showLegend"]:
        h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, frameon=False, ncol=min(5, len(l1) + len(l2)), loc="lower center", bbox_to_anchor=(0.5, 1.01),
                  fontsize=max(5.8, fs - 2.5), columnspacing=0.55, handlelength=1.0, handletextpad=0.25)
    if opts["title"]:
        ax.set_title(opts["title"], fontsize=fs + 1.1, fontweight="bold", color="#111827", pad=22 if opts["showLegend"] else 8)


def _draw_qq_residual(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs = _init_ax(fig, opts)
    cidx = 1 if len(headers) >= 2 and _is_num(rows[0][1]) and not _is_num(rows[0][0]) else 0
    vals = np.sort(np.asarray([_to_f(r[cidx]) for r in rows if len(r) > cidx and _is_num(r[cidx])], dtype=float))
    n = len(vals)
    probs = (np.arange(1, n + 1, dtype=float) - 0.5) / n
    theo = _norm_ppf(probs)
    q25t, q75t = float(np.percentile(theo, 25)), float(np.percentile(theo, 75))
    q25s, q75s = float(np.percentile(vals, 25)), float(np.percentile(vals, 75))
    sl = (q75s - q25s) / ((q75t - q25t) or 1.0)
    yfit = sl * theo + (q25s - sl * q25t)
    se = sl * np.sqrt(probs * (1.0 - probs) / n) / np.maximum(np.exp(-0.5 * theo * theo) / math.sqrt(2.0 * math.pi), 1e-4)
    ax.fill_between(theo, yfit - 1.96 * se, yfit + 1.96 * se, color=colors[0], alpha=0.14, label="95% 正态包络", zorder=2)
    ax.plot(theo, yfit, color=colors[2 % len(colors)], lw=1.6, ls="--", label="正态参考线", zorder=3)
    ax.scatter(theo, vals, s=34, color=colors[0], alpha=0.90, edgecolors="#ffffff", lw=0.8, label="样本分位数", zorder=5)
    rv = float(np.corrcoef(theo, vals)[0, 1]) if np.std(vals) > 1e-9 else 1.0
    if opts.get("showSig", True):
        ax.text(0.04, 0.94, f"正态拟合 $R^2 = {rv * rv:.3f}$", transform=ax.transAxes, fontsize=max(6.6, fs - 1.6), fontweight="bold",
                color="#111827", va="top", bbox={"boxstyle": "round,pad=0.24", "facecolor": "#f8fafc", "edgecolor": "#cbd5e1", "lw": 0.7})
    ax.margins(x=0.07, y=0.10)
    _finish_ax(ax, opts, "理论正态分位数", "样本残差分位数", "both", "lower right")


OPT_DRAW_MAP = {
    "pareto_2d": _draw_pareto_2d, "tornado_sens": _draw_tornado_sens, "slope_chart": _draw_slope_chart,
    "dumbbell_plot": _draw_dumbbell_plot, "bland_altman": _draw_bland_altman, "kaplan_meier": _draw_kaplan_meier,
    "spc_control": _draw_spc_control, "acf_lag": _draw_acf_lag, "bullet_kpi": _draw_bullet_kpi,
    "pyramid_mirror": _draw_pyramid_mirror, "gantt_schedule": _draw_gantt_schedule, "grouped_stack_bar": _draw_grouped_stack_bar,
    "diverging_bar": _draw_diverging_bar, "step_band": _draw_step_band, "mc_fan": _draw_mc_fan,
    "feasible_region": _draw_feasible_region, "topsis_rank": _draw_topsis_rank, "qq_residual": _draw_qq_residual,
}

OPT_CUSTOM_LAYOUT: Dict[str, Tuple[float, float, float, float]] = {}
