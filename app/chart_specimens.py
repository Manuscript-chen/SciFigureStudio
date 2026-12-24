"""16 Embedded Borderless Scientific Micro-Specimen Chart Engines for SciFigureStudio v4.0.0.

Pure offline OO Matplotlib + NumPy (OO Figure/Axes API only, zero scipy/sklearn, zero banned neon colors).
Provides compact publication-grade embedded micro-specimens for architecture figures & standalone charts:
  spec_fading_3d, spec_doppler_stft, spec_padp_heatmap, spec_lidar_dem, spec_ir_thermal,
  spec_dual_motion, spec_geo_ellipsoid, spec_svm_boundary, spec_fuzzy_membership,
  spec_attention_map, spec_tsne_clusters, spec_pareto_3d_surf, spec_kalman_track,
  spec_bode_freq, spec_ecg_eeg_multi, spec_field_streamlines.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Tuple

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Ellipse, Rectangle
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
import numpy as np

from chart_advanced import _rbf_grid, _smooth_spline

LOGGER = logging.getLogger("scifigure.chart_specimens")

# Muted publication-safe scientific colormaps (zero neon / jet / rainbow glare)
_CMAPS: Dict[str, LinearSegmentedColormap] = {
    k: LinearSegmentedColormap.from_list(f"sf_{k}", stops)
    for k, stops in {
        "fading": ["#1e3557", "#2e6487", "#48918e", "#a4b88c", "#dfbf7c", "#c86d4d"],
        "stft": ["#16243b", "#224668", "#2d7273", "#659c7a", "#c8b26a", "#e8d294"],
        "radar": ["#172844", "#244d73", "#317b84", "#7ba688", "#d6b56e", "#c96a48"],
        "dem": ["#264b63", "#2e736b", "#64966e", "#b5aa6b", "#c98553", "#a85442"],
        "thermal": ["#1c1536", "#462357", "#7d3560", "#b24c50", "#da7d47", "#efc174", "#f7e3ad"],
        "attn": ["#f5f7fa", "#d4e3ee", "#8bb5cc", "#467fa3", "#264873", "#182f4e"],
        "field": ["#f7fafc", "#e1edf5", "#bfd9e8", "#8cb9cf", "#5b93b0", "#3a6d8c"],
        "svm": ["#d3e2ef", "#eef3f7", "#f4dfd5"],
    }.items()
}


def _sf(val: Any, default: float = 0.0) -> float:
    try:
        return float(str(val).strip())
    except (ValueError, TypeError) as exc:
        LOGGER.debug("Numeric coercion fallback for %r: %s", val, exc)
        return default


def _pick_cmap(key: str, user_cmap: str) -> Any:
    return _CMAPS[key] if user_cmap in ("YlGnBu", "Blues", "BrBG") else mpl.colormaps[user_cmap]


def _upsample_2d(mat: np.ndarray, nx: int = 64, ny: int = 48) -> np.ndarray:
    nr, nc = mat.shape
    xo, yo = np.linspace(0.0, 1.0, nc), np.linspace(0.0, 1.0, nr)
    xn, yn = np.linspace(0.0, 1.0, nx), np.linspace(0.0, 1.0, ny)
    tmp = np.array([np.interp(xn, xo, mat[r]) for r in range(nr)], dtype=float)
    return np.array([np.interp(yn, yo, tmp[:, c]) for c in range(nx)], dtype=float).T


def _parse_grid(headers: List[str], rows: List[List[str]], nx: int = 44, ny: int = 44) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if len(headers) == 3:
        xs = np.array([_sf(r[0]) for r in rows if len(r) >= 3], dtype=float)
        ys = np.array([_sf(r[1]) for r in rows if len(r) >= 3], dtype=float)
        zs = np.array([_sf(r[2]) for r in rows if len(r) >= 3], dtype=float)
        return _rbf_grid(xs, ys, zs, nx=nx, ny=ny)
    xc = np.array([_sf(h, float(i)) for i, h in enumerate(headers[1:])], dtype=float)
    yc = np.array([_sf(r[0], float(i)) for i, r in enumerate(rows)], dtype=float)
    Z = np.array([[_sf(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
    Xg, Yg = np.meshgrid(np.linspace(float(xc.min()), float(xc.max()), nx), np.linspace(float(yc.min()), float(yc.max()), ny))
    return Xg, Yg, _upsample_2d(Z, nx=nx, ny=ny)


def _init_2d(fig: Any, opts: Dict[str, Any]) -> Tuple[Any, float, bool]:
    ax = fig.add_subplot(111)
    ax.patch.set_alpha(0.0 if opts.get("transparent") else 1.0)
    if not opts.get("transparent"):
        ax.patch.set_facecolor("#ffffff")
    return ax, min(float(opts.get("fontSize") or 9.0), 8.6), bool(opts.get("borderless", False))


def _init_3d(fig: Any, opts: Dict[str, Any]) -> Tuple[Any, float, bool]:
    ax = fig.add_subplot(111, projection="3d")
    ax.patch.set_alpha(0.0 if opts.get("transparent") else 1.0)
    return ax, min(float(opts.get("fontSize") or 9.0), 8.6), bool(opts.get("borderless", False))


def _pill(ax: Any, x: float, y: float, text: str, fs: float, color: str = "#1e293b",
          ha: str = "left", va: str = "top", edge: str = "#cbd5e1", alpha: float = 0.88) -> None:
    ax.text(
        x, y, text, transform=ax.transAxes, fontsize=fs, fontweight="bold", color=color, ha=ha, va=va, zorder=9,
        bbox={"boxstyle": "round,pad=0.17", "facecolor": "#ffffff", "edgecolor": edge, "lw": 0.6, "alpha": alpha},
    )


def _cbar(fig: Any, mappable: Any, ax: Any, fs: float, label: str = "", cax_rect: List[float] | None = None) -> None:
    cb = fig.colorbar(mappable, cax=fig.add_axes(cax_rect)) if cax_rect else fig.colorbar(mappable, ax=ax, fraction=0.048, pad=0.032)
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=max(5.8, fs - 2.3), width=0.5, length=2.0, colors="#475569")
    if label:
        cb.set_label(label, fontsize=max(6.0, fs - 2.1), color="#475569", labelpad=2)


def _finish_2d(
    ax: Any, opts: Dict[str, Any], fs: float, bdl: bool,
    xl: str = "", yl: str = "", show_grid: bool = True, clean_spines: bool = True, corner_tag: str = "",
) -> None:
    if bdl:
        for sp in ax.spines.values():
            sp.set_visible(True); sp.set_linewidth(0.7); sp.set_color("#cbd5e1")
        ax.tick_params(axis="both", which="both", direction="in", length=2.2, width=0.6,
                       colors="#64748b", labelbottom=False, labelleft=False, top=False, right=False)
        if show_grid and opts.get("showGrid", True):
            ax.grid(True, linestyle="--", linewidth=0.45, color="#cbd5e1", alpha=0.55); ax.set_axisbelow(True)
        if corner_tag:
            _pill(ax, 0.97, 0.04, corner_tag, max(5.5, fs - 2.6), ha="right", va="bottom", alpha=0.84)
        return
    if clean_spines and opts.get("cleanSpines", True):
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    for sp in ax.spines.values():
        sp.set_linewidth(0.8); sp.set_color("#475569")
    ax.tick_params(labelsize=max(6.2, fs - 1.7), colors="#334155", width=0.75, length=2.6, direction="out")
    if show_grid and opts.get("showGrid", True):
        ax.grid(True, linestyle="--", linewidth=0.5, color="#e2e8f0", alpha=0.9); ax.set_axisbelow(True)
    if opts.get("xlabel") or xl:
        ax.set_xlabel(opts.get("xlabel") or xl, fontsize=max(6.8, fs - 1.0), color="#1e293b", labelpad=3)
    if opts.get("ylabel") or yl:
        ax.set_ylabel(opts.get("ylabel") or yl, fontsize=max(6.8, fs - 1.0), color="#1e293b", labelpad=3)
    if opts.get("title"):
        ax.set_title(opts["title"], fontsize=fs + 0.6, fontweight="bold", color="#111827", pad=6)


def _finish_3d(fig: Any, ax: Any, mappable: Any, headers: List[str], opts: Dict[str, Any], fs: float, bdl: bool, cbl: str) -> None:
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.975, 0.982, 0.99, 0.55))
        axis._axinfo["grid"]["color"] = (0.84, 0.87, 0.91, 0.62)
        axis._axinfo["grid"]["linewidth"] = 0.45
    if bdl:
        ax.set_xticklabels([]); ax.set_yticklabels([]); ax.set_zticklabels([])
        ax.tick_params(length=0, pad=0)
        ax.set_position([-0.05, -0.06, 1.10, 1.12])
        return
    ax.tick_params(labelsize=max(5.6, fs - 2.6), pad=-3)
    ax.set_box_aspect((1.0, 1.0, 0.78), zoom=0.84)
    ax.set_position([-0.02, 0.08, 0.82, 0.80])
    ax.set_xlabel(opts.get("xlabel") or headers[0], fontsize=max(5.9, fs - 2.2), labelpad=-4)
    ax.set_ylabel(opts.get("ylabel") or headers[1], fontsize=max(5.9, fs - 2.2), labelpad=-4)
    _cbar(fig, mappable, ax, fs, cbl, [0.84, 0.20, 0.030, 0.54])
    if opts.get("title"):
        fig.suptitle(opts["title"], fontsize=fs + 0.6, fontweight="bold", color="#111827", y=0.97)


# 1. 3D Wireless Channel Multipath Fading Surface (#69)
def _draw_spec_fading_3d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_3d(fig, opts)
    Xg, Yg, Zg = _parse_grid(headers, rows, nx=42, ny=42)
    zmin, zmax = float(Zg.min()), float(Zg.max())
    zsp = (zmax - zmin) or 1.0
    z_floor = zmin - zsp * 0.34
    cm = _pick_cmap("fading", cmap)
    ax.contourf(Xg, Yg, Zg, zdir="z", offset=z_floor, levels=14, cmap=cm, alpha=0.72)
    surf = ax.plot_surface(Xg, Yg, Zg, cmap=cm, alpha=0.90, rstride=1, cstride=1,
                           edgecolor=(0.18, 0.28, 0.40, 0.14), linewidth=0.22, antialiased=True)
    ax.set_zlim(z_floor, zmax + zsp * 0.08)
    ax.view_init(elev=27, azim=-48)
    _finish_3d(fig, ax, surf, headers, opts, fs, bdl, headers[2] if len(headers) == 3 else "dB")


# 2. Doppler / Speech STFT Time-Frequency Spectrogram (#69 / R6)
def _draw_spec_doppler_stft(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    Xg, Yg, Zg = _parse_grid(headers, rows, nx=72, ny=52)
    cf = ax.contourf(Xg, Yg, Zg, levels=24, cmap=_pick_cmap("stft", cmap), zorder=1)
    if opts.get("showSig", True):
        # Smooth energy-weighted peak ridge trajectory (avoids discrete stair-stepping)
        w_peak = np.exp((Zg - np.max(Zg, axis=0, keepdims=True)) / 3.2)
        ry = np.sum(Yg * w_peak, axis=0) / np.maximum(np.sum(w_peak, axis=0), 1e-9)
        kern = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
        ry_s = np.convolve(np.pad(ry, 2, mode="edge"), kern, mode="valid")
        ax.plot(Xg[0], ry_s, color="#f8fafc", lw=1.25, ls="--", alpha=0.92, zorder=3)
    if not bdl:
        _cbar(fig, cf, ax, fs, "PSD (dB)")
    _finish_2d(ax, opts, fs, bdl, "时间 (s)", "频率 (kHz)", show_grid=False, clean_spines=False, corner_tag="STFT (f-t)")


# 3. PADP Angle-Range Sensing Channel Heatmap (#64)
def _draw_spec_padp_heatmap(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    pts = [(_sf(r[0]), _sf(r[1]), _sf(r[2]), r[3].strip() if len(r) > 3 else "") for r in rows if len(r) >= 3]
    rs, angs, pwrs = (np.array([p[i] for p in pts], dtype=float) for i in range(3))
    r_lo, r_hi = max(0.0, float(rs.min()) - 8.0), float(rs.max()) + 9.0
    a_lo, a_hi = min(-45.0, float(angs.min()) - 14.0), max(45.0, float(angs.max()) + 14.0)
    Xg, Yg = np.meshgrid(np.linspace(r_lo, r_hi, 64), np.linspace(a_lo, a_hi, 60))
    floor = float(pwrs.min()) - 14.0
    field = np.full_like(Xg, floor) + np.random.default_rng(64).normal(0.0, 0.55, size=Xg.shape)
    r_sig, a_sig = (r_hi - r_lo) * 0.085, (a_hi - a_lo) * 0.095
    for rx, ax0, pw, _ in pts:
        amp = max(2.0, pw - floor)
        dx, dy = (Xg - rx) / r_sig, (Yg - ax0) / a_sig
        r2 = dx * dx + dy * dy
        lobe = amp * np.exp(-0.5 * r2) + np.maximum(0.0, 0.12 * amp * np.exp(-0.18 * r2) * np.cos(1.7 * dx) * np.cos(1.5 * dy))
        field = np.maximum(field, floor + lobe)
    cf = ax.contourf(Xg, Yg, field, levels=22, cmap=_pick_cmap("radar", cmap), zorder=1)
    targets = [p for p in pts if p[3] and "杂" not in p[3] and "噪" not in p[3]] or sorted(pts, key=lambda p: p[2], reverse=True)[:2]
    bw, bh = (r_hi - r_lo) * 0.17, (a_hi - a_lo) * 0.21
    for idx, (rx, ax0, _, lbl) in enumerate(targets[:3]):
        ax.add_patch(Rectangle((rx - bw * 0.5, ax0 - bh * 0.5), bw, bh, fill=False, edgecolor="#ffffff", lw=1.25, ls="--", zorder=5))
        ax.scatter([rx], [ax0], s=18, color="#ffffff", edgecolor="#1e293b", lw=0.6, zorder=6)
        if opts.get("showSig", True):
            ly = ax0 + bh * 0.62 if ax0 < (a_lo + a_hi) * 0.5 + (a_hi - a_lo) * 0.18 else ax0 - bh * 0.65
            ax.text(rx, ly, lbl or f"T{idx + 1}", ha="center", va="bottom" if ly > ax0 else "top",
                    fontsize=max(5.8, fs - 2.3), fontweight="bold", color="#111827", zorder=7,
                    bbox={"boxstyle": "round,pad=0.14", "facecolor": "#ffffff", "edgecolor": "#334155", "lw": 0.6, "alpha": 0.90})
    if not bdl:
        _cbar(fig, cf, ax, fs, "dB")
    _finish_2d(ax, opts, fs, bdl, headers[0], headers[1], show_grid=False, clean_spines=False, corner_tag="PADP")


# 4. LiDAR 3D Point-Cloud Terrain DEM (#69)
def _draw_spec_lidar_dem(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_3d(fig, opts)
    Xg, Yg, Zg = _parse_grid(headers, rows, nx=32, ny=32)
    rng = np.random.default_rng(2026)
    zmin, zmax = float(Zg.min()), float(Zg.max())
    zsp = (zmax - zmin) or 1.0
    z_floor = zmin - zsp * 0.30
    cm = _pick_cmap("dem", cmap)
    ax.contour(Xg, Yg, Zg, zdir="z", offset=z_floor, levels=8, cmap=cm, linewidths=0.7, alpha=0.55)
    gx, gy, gz = Xg[:, ::2].ravel(), Yg[:, ::2].ravel(), Zg[:, ::2].ravel()
    px = gx + rng.normal(0.0, (float(Xg.max() - Xg.min()) or 1.0) * 0.012, size=gx.size)
    py = gy + rng.normal(0.0, (float(Yg.max() - Yg.min()) or 1.0) * 0.012, size=gy.size)
    pz = gz + rng.normal(0.0, zsp * 0.014, size=gz.size)
    sc = ax.scatter(px, py, pz, c=pz, cmap=cm, s=7.5 if bdl else 6.8, alpha=0.88, depthshade=True, edgecolors="none")
    ax.set_zlim(z_floor, zmax + zsp * 0.08)
    ax.view_init(elev=30, azim=-52)
    _finish_3d(fig, ax, sc, headers, opts, fs, bdl, headers[2] if len(headers) == 3 else "m")


# 5. Infrared Thermal Pseudo-Color Field (Soft Magma + Isotherms)
def _draw_spec_ir_thermal(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    pts = [(_sf(r[0]), _sf(r[1]), _sf(r[2])) for r in rows if len(r) >= 3]
    xs, ys, ts = (np.array([p[i] for p in pts], dtype=float) for i in range(3))
    xsp, ysp = (float(xs.max() - xs.min()) or 40.0), (float(ys.max() - ys.min()) or 30.0)
    x0, x1, y0, y1 = float(xs.min()) - xsp * 0.25, float(xs.max()) + xsp * 0.25, float(ys.min()) - ysp * 0.25, float(ys.max()) + ysp * 0.25
    Xg, Yg = np.meshgrid(np.linspace(x0, x1, 64), np.linspace(y0, y1, 52))
    t_amb = float(ts.min()) - 4.0
    field = np.full_like(Xg, t_amb)
    for hx, hy, ht in pts:
        field = np.maximum(field, t_amb + (ht - t_amb) * np.exp(-0.55 * (((Xg - hx) / (xsp * 0.24)) ** 2 + ((Yg - hy) / (ysp * 0.26)) ** 2)))
    cf = ax.contourf(Xg, Yg, field, levels=22, cmap=_CMAPS["thermal"], zorder=1)
    ax.contour(Xg, Yg, field, levels=6, colors="#ffffff", linewidths=0.55, alpha=0.42, zorder=2)
    if opts.get("showSig", True):
        px, py, pt = pts[int(np.argmax(ts))]
        ax.scatter([px], [py], marker="+", s=52, color="#ffffff", lw=1.2, zorder=5)
        ox = px + xsp * 0.10 if px < (x0 + x1) * 0.55 else px - xsp * 0.10
        ax.text(ox, py, f"{pt:.1f}°C", ha="left" if ox > px else "right", va="center",
                fontsize=max(5.8, fs - 2.2), fontweight="bold", color="#111827", zorder=6,
                bbox={"boxstyle": "round,pad=0.14", "facecolor": "#ffffff", "edgecolor": "#b24c50", "lw": 0.65, "alpha": 0.90})
    if not bdl:
        _cbar(fig, cf, ax, fs, "°C")
    _finish_2d(ax, opts, fs, bdl, headers[0], headers[1], show_grid=False, clean_spines=False, corner_tag="IR Thermal")


# 6. Dual-Stream Motion Energy & Gated Wake-Up Envelope (P95 / P10 + Dwell Window)
def _draw_spec_dual_motion(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    ts = np.array([_sf(r[0]) for r in rows], dtype=float)
    low_e = np.array([_sf(r[1]) for r in rows], dtype=float)
    hi_e = np.array([_sf(r[2]) if len(r) > 2 else _sf(r[1]) * 1.25 for r in rows], dtype=float)
    gate = np.array([_sf(r[3]) for r in rows], dtype=float) if len(headers) >= 4 else (hi_e >= np.percentile(hi_e, 72)).astype(float)
    dt = float(ts[1] - ts[0]) * 0.4 if len(ts) > 1 else 0.2
    in_w, w0, labeled = False, float(ts[0]), False
    for idx, g in enumerate(gate):
        if g > 0.5 and not in_w:
            in_w, w0 = True, float(ts[idx]) - dt
        elif g <= 0.5 and in_w:
            in_w = False
            ax.axvspan(w0, float(ts[idx - 1]) + dt, color=colors[1], alpha=0.15, label=None if labeled else "驻留窗", zorder=1)
            labeled = True
    if in_w:
        ax.axvspan(w0, float(ts[-1]), color=colors[1], alpha=0.15, label=None if labeled else "驻留窗", zorder=1)
    sx1, sy1 = _smooth_spline(ts, low_e, 160)
    sx2, sy2 = _smooth_spline(ts, hi_e, 160)
    ax.fill_between(sx1, 0, sy1, color=colors[0], alpha=0.14, zorder=2)
    ax.plot(sx1, sy1, color=colors[0], lw=1.35, ls="--", label=headers[1], zorder=3)
    ax.plot(sx2, sy2, color=colors[2 % len(colors)], lw=1.85, label=headers[2] if len(headers) > 2 else "包络", zorder=4)
    p95, p10 = float(np.percentile(hi_e, 95)), float(np.percentile(hi_e, 10))
    ymax = max(float(hi_e.max()), p95) * (1.22 if bdl else 1.42) or 1.0
    if opts.get("showSig", True):
        ax.axhline(p95, color="#b45309", lw=1.0, ls="--", zorder=3)
        ax.axhline(p10, color="#64748b", lw=0.95, ls=":", zorder=3)
        t_sp = float(ts[-1] - ts[0]) or 1.0
        ax.text(float(ts[-1]) - t_sp * 0.01, p95 + ymax * 0.02, f"P95={p95:.2f}",
                ha="right", va="bottom", fontsize=max(5.5, fs - 2.6), fontweight="bold", color="#b45309", zorder=6)
        ax.text(float(ts[0]) + t_sp * 0.02, p10 + ymax * 0.035, f"P10={p10:.2f}",
                ha="left", va="bottom", fontsize=max(5.5, fs - 2.6), color="#475569", zorder=6,
                bbox={"boxstyle": "round,pad=0.08", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.78})
    ax.set_xlim(float(ts[0]), float(ts[-1])); ax.set_ylim(0, ymax)
    if not bdl and opts.get("showLegend", True):
        ax.legend(frameon=False, fontsize=max(5.4, fs - 2.6), loc="upper left", ncol=3, handlelength=1.1, columnspacing=0.55)
    _finish_2d(ax, opts, fs, bdl, headers[0], "运动能量", show_grid=True, clean_spines=True, corner_tag="")


# 7. 3D Stochastic Geometry Scattering Ellipsoid (#63)
def _draw_spec_geo_ellipsoid(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_3d(fig, opts)
    a, b, c = 2.6, 1.55, 1.35
    tx, rx, scats = np.array([-1.65, 0.0, 0.0]), np.array([1.65, 0.0, 0.0]), []
    for r in rows:
        if len(r) < 4:
            continue
        tag, pt = r[0].strip().lower(), np.array([_sf(r[1]), _sf(r[2]), _sf(r[3])], dtype=float)
        if any(k in tag for k in ("axis", "半轴", "ellip")):
            a, b, c = max(0.5, abs(pt[0])), max(0.5, abs(pt[1])), max(0.5, abs(pt[2]))
        elif "tx" in tag or "发" in tag:
            tx = pt
        elif "rx" in tag or "收" in tag:
            rx = pt
        else:
            scats.append(pt)
    u, v, th = np.linspace(0, 2 * np.pi, 36), np.linspace(0, np.pi, 22), np.linspace(0, 2 * np.pi, 90)
    ax.plot_surface(a * np.outer(np.cos(u), np.sin(v)), b * np.outer(np.sin(u), np.sin(v)),
                    c * np.outer(np.ones_like(u), np.cos(v)), color=colors[3 % len(colors)], alpha=0.20, edgecolor="none")
    ax.plot(a * np.cos(th), b * np.sin(th), np.zeros_like(th), color="#2d547a", lw=0.95, alpha=0.72)
    ax.plot(a * np.cos(th), np.zeros_like(th), c * np.sin(th), color="#3b6998", lw=0.80, ls="--", alpha=0.58)
    ax.plot(np.zeros_like(th), b * np.cos(th), c * np.sin(th), color="#3b6998", lw=0.80, ls="--", alpha=0.58)
    for seg, tip, lbl in (([-a * 1.18, a * 1.18], (a * 1.24, 0, 0), "x"),
                          ([-b * 1.22, b * 1.22], (0, b * 1.28, 0), "y"),
                          ([-c * 1.22, c * 1.22], (0, 0, c * 1.26), "z")):
        xs_a = seg if lbl == "x" else [0, 0]
        ys_a = seg if lbl == "y" else [0, 0]
        zs_a = seg if lbl == "z" else [0, 0]
        ax.plot(xs_a, ys_a, zs_a, color="#475569", lw=0.85, ls=":")
        ax.text(*tip, lbl, fontsize=max(6.4, fs - 1.7), color="#334155", fontweight="bold")
    for pt, col, lbl in ((tx, colors[0], "Tx"), (rx, colors[2 % len(colors)], "Rx")):
        ax.scatter([pt[0]], [pt[1]], [pt[2]], s=64, color=col, edgecolor="#ffffff", lw=1.0, zorder=8)
        ax.text(pt[0], pt[1], pt[2] - c * 0.30, lbl, ha="center", va="top", fontsize=max(6.6, fs - 1.5), fontweight="bold",
                color=col, bbox={"boxstyle": "round,pad=0.10", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.80})
    ax.plot([tx[0], rx[0]], [tx[1], rx[1]], [tx[2], rx[2]], color="#64748b", lw=1.0, alpha=0.70)
    for idx, sp in enumerate(scats):
        ax.scatter([sp[0]], [sp[1]], [sp[2]], s=28, color=colors[1], edgecolor="#ffffff", lw=0.7, zorder=7)
        if idx < 4:
            ax.plot([tx[0], sp[0], rx[0]], [tx[1], sp[1], rx[1]], [tx[2], sp[2], rx[2]],
                    color=colors[2 % len(colors)] if idx == 0 else colors[1], lw=1.05, ls="--", alpha=0.78)
    ax.set_xlim(-a * 1.15, a * 1.15); ax.set_ylim(-b * 1.18, b * 1.18); ax.set_zlim(-c * 1.18, c * 1.18)
    ax.set_box_aspect((a, b, c), zoom=1.22 if bdl else 1.14)
    ax.view_init(elev=20, azim=-56); ax.set_axis_off()
    ax.set_position([-0.04, -0.05, 1.08, 1.10] if bdl else [0.0, 0.0, 1.0, 0.90])
    if not bdl and opts.get("title"):
        fig.suptitle(opts["title"], fontsize=fs + 0.6, fontweight="bold", color="#111827", y=0.97)


# 8. Nonlinear RBF-SVM Decision Boundary & Support Vectors (#51)
def _draw_spec_svm_boundary(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    pts = [(_sf(r[0]), _sf(r[1]), r[2].strip()) for r in rows if len(r) >= 3]
    uniq = list(dict.fromkeys(p[2] for p in pts))[:2]
    X = np.array([[p[0], p[1]] for p in pts], dtype=float)
    y = np.array([1.0 if p[2] == uniq[0] else -1.0 for p in pts], dtype=float)
    mu, sd = X.mean(axis=0), np.where(X.std(axis=0) < 1e-6, 1.0, X.std(axis=0))
    Xn = (X - mu) / sd
    sq = np.sum((Xn[:, None, :] - Xn[None, :, :]) ** 2, axis=2)
    gamma = 1.0 / max(0.35, float(np.median(sq[sq > 0])) if np.any(sq > 0) else 1.0)
    K = np.exp(-gamma * sq)
    alpha = np.linalg.solve(K + np.eye(len(y)) * 0.14, y)
    xsp, ysp = (float(X[:, 0].max() - X[:, 0].min()) or 1.0), (float(X[:, 1].max() - X[:, 1].min()) or 1.0)
    Xg, Yg = np.meshgrid(np.linspace(float(X[:, 0].min()) - xsp * 0.18, float(X[:, 0].max()) + xsp * 0.18, 56),
                         np.linspace(float(X[:, 1].min()) - ysp * 0.18, float(X[:, 1].max()) + ysp * 0.18, 56))
    G = (np.column_stack([Xg.ravel(), Yg.ravel()]) - mu) / sd
    Z = (np.exp(-gamma * np.sum((G[:, None, :] - Xn[None, :, :]) ** 2, axis=2)) @ alpha).reshape(Xg.shape)
    ax.contourf(Xg, Yg, Z, levels=np.linspace(-1.3, 1.3, 15), cmap=_CMAPS["svm"], alpha=0.84, extend="both", zorder=1)
    ax.contour(Xg, Yg, Z, levels=[-0.48, 0.48], colors="#475569", linewidths=0.85, linestyles="--", zorder=2)
    ax.contour(Xg, Yg, Z, levels=[0.0], colors="#1e293b", linewidths=1.55, zorder=3)
    sv_idx = np.argsort(np.abs(K @ alpha))[: min(6, max(3, len(y) // 4))]
    for ci, cname in enumerate(uniq):
        m = np.array([p[2] == cname for p in pts])
        col = colors[0] if ci == 0 else colors[2 % len(colors)]
        ax.scatter(X[m, 0], X[m, 1], s=26, color=col, marker="o" if ci == 0 else "^", edgecolors="#ffffff", lw=0.6, label=cname, zorder=5)
    if opts.get("showSig", True):
        ax.scatter(X[sv_idx, 0], X[sv_idx, 1], s=74, facecolor="none", edgecolor="#111827", lw=1.15, label="SV", zorder=6)
    if not bdl and opts.get("showLegend", True):
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.90, fontsize=max(5.6, fs - 2.4), loc="upper right", handletextpad=0.3)
    _finish_2d(ax, opts, fs, bdl, headers[0], headers[1], show_grid=False, clean_spines=False, corner_tag="RBF-SVM")


# 9. Fuzzy Logic Multi-Peak Membership Function Family (#51)
def _draw_spec_fuzzy_membership(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    terms = [(r[0].strip(), _sf(r[1]), max(0.05, abs(_sf(r[2], 0.2))),
              r[3].strip().lower() if len(r) > 3 and r[3].strip() else ("zmf" if i == 0 else ("smf" if i == len(rows) - 1 else "gauss")))
             for i, r in enumerate(rows) if len(r) >= 3]
    mus, sigs = [t[1] for t in terms], [t[2] for t in terms]
    lo, hi = min(mus) - max(sigs) * 1.4, max(mus) + max(sigs) * 1.4
    xg = np.linspace(lo, hi, 220)
    x_star = float(np.mean(mus)) + (hi - lo) * 0.095
    for idx, (lbl, mu, sig, kind) in enumerate(terms):
        col = colors[idx % len(colors)]
        g = np.exp(-0.5 * ((xg - mu) / sig) ** 2)
        yg = np.where(xg <= mu, 1.0, g) if kind == "zmf" else (np.where(xg >= mu, 1.0, g) if kind == "smf" else (np.maximum(0.0, 1.0 - np.abs(xg - mu) / (sig * 1.8)) if kind == "trimf" else g))
        ax.fill_between(xg, 0, yg, color=col, alpha=0.14, zorder=2)
        ax.plot(xg, yg, color=col, lw=1.65, zorder=3)
        ax.text(mu, 1.045, lbl, ha="center", va="bottom", fontsize=max(5.8, fs - 2.3), fontweight="bold", color=col, zorder=5)
        if opts.get("showSig", True):
            val = float(np.interp(x_star, xg, yg))
            if val > 0.08:
                ax.scatter([x_star], [val], s=22, color=col, edgecolors="#ffffff", lw=0.7, zorder=7)
    if opts.get("showSig", True):
        ax.axvline(x_star, color="#334155", lw=0.95, ls="--", zorder=4)
        ax.text(x_star, 0.90, "x*", ha="center", va="center", fontsize=max(5.6, fs - 2.4), fontweight="bold",
                color="#1e293b", zorder=8, bbox={"boxstyle": "round,pad=0.12", "facecolor": "#ffffff", "edgecolor": "#475569", "lw": 0.6, "alpha": 0.92})
    ax.set_xlim(lo, hi); ax.set_ylim(0.0, 1.22); ax.set_yticks([0.0, 0.5, 1.0])
    _finish_2d(ax, opts, fs, bdl, "论域变量 $e$", "隶属度 $\\mu(e)$", show_grid=True, clean_spines=True, corner_tag="Fuzzy MF")


# 10. Multi-Head Cross-Modal Attention Matrix Block
def _draw_spec_attention_map(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    row_lbls, col_lbls = [r[0].strip() for r in rows], [h.strip() for h in headers[1:]]
    mat = np.array([[_sf(r[c]) for c in range(1, len(headers))] for r in rows], dtype=float)
    nr, nc = mat.shape
    mesh = ax.pcolormesh(np.arange(nc + 1), np.arange(nr + 1), mat, cmap=_pick_cmap("attn", cmap), edgecolors="#ffffff", linewidth=0.85, zorder=2)
    ax.invert_yaxis()
    for k in range(1, nc):
        if col_lbls[k][:1] != col_lbls[k - 1][:1] and nc >= 5:
            ax.axvline(k, color="#475569", lw=0.85, ls="--", alpha=0.65, zorder=4)
    for k in range(1, nr):
        if row_lbls[k][:1] != row_lbls[k - 1][:1] and nr >= 5:
            ax.axhline(k, color="#475569", lw=0.85, ls="--", alpha=0.65, zorder=4)
    if opts.get("showSig", True) and mat.size:
        ri, ci = np.unravel_index(int(np.argmax(mat)), mat.shape)
        ax.add_patch(Rectangle((ci + 0.04, ri + 0.04), 0.92, 0.92, fill=False, edgecolor="#C05A3A", lw=1.45, zorder=5))
    ax.set_xticks(np.arange(nc) + 0.5); ax.set_xticklabels(col_lbls, rotation=32, ha="right", fontsize=max(5.8, fs - 2.3))
    ax.set_yticks(np.arange(nr) + 0.5); ax.set_yticklabels(row_lbls, fontsize=max(5.8, fs - 2.3))
    if not bdl:
        _cbar(fig, mesh, ax, fs, "Attn")
    _finish_2d(ax, opts, fs, bdl, "Key Token", "Query Token", show_grid=False, clean_spines=False, corner_tag="Cross-Attn")


# 11. Latent Manifold t-SNE / UMAP Cluster Micro-Specimen
def _draw_spec_tsne_clusters(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    groups: Dict[str, Tuple[List[float], List[float]]] = {}
    for r in rows:
        if len(r) >= 2:
            g = r[2].strip() if len(r) > 2 and r[2].strip() else "C1"
            groups.setdefault(g, ([], []))
            groups[g][0].append(_sf(r[0])); groups[g][1].append(_sf(r[1]))
    all_x = np.array([x for xl, _ in groups.values() for x in xl], dtype=float)
    all_y = np.array([y for _, yl in groups.values() for y in yl], dtype=float)
    xsp, ysp = (float(all_x.max() - all_x.min()) or 1.0), (float(all_y.max() - all_y.min()) or 1.0)
    gx = np.linspace(float(all_x.min()) - xsp * 0.22, float(all_x.max()) + xsp * 0.22, 48)
    gy = np.linspace(float(all_y.min()) - ysp * 0.22, float(all_y.max()) + ysp * 0.22, 48)
    Xg, Yg = np.meshgrid(gx, gy)
    markers = ["o", "s", "^", "D", "v"]
    for idx, (gn, (xl, yl)) in enumerate(groups.items()):
        col = colors[idx % len(colors)]
        xa, ya = np.array(xl, dtype=float), np.array(yl, dtype=float)
        sx, sy = max(float(xa.std()), xsp * 0.08), max(float(ya.std()), ysp * 0.08)
        dens = sum(np.exp(-0.5 * (((Xg - px) / (sx * 0.9)) ** 2 + ((Yg - py) / (sy * 0.9)) ** 2)) for px, py in zip(xa, ya))
        dmax = float(dens.max()) or 1.0
        ax.contourf(Xg, Yg, dens, levels=[dmax * 0.34, dmax * 1.05], colors=[col], alpha=0.14, zorder=1)
        ax.contour(Xg, Yg, dens, levels=[dmax * 0.36], colors=[col], linewidths=0.85, alpha=0.58, zorder=2)
        ax.scatter(xa, ya, s=22, color=col, marker=markers[idx % len(markers)], edgecolors="#ffffff", lw=0.5, alpha=0.90, zorder=4)
        if opts.get("showSig", True):
            ax.text(float(xa.mean()), float(ya.mean()), gn, ha="center", va="center", fontsize=max(5.8, fs - 2.3),
                    fontweight="bold", color=col, zorder=6,
                    bbox={"boxstyle": "round,pad=0.14", "facecolor": "#ffffff", "edgecolor": col, "lw": 0.65, "alpha": 0.88})
    ax.set_xlim(gx[0], gx[-1]); ax.set_ylim(gy[0], gy[-1])
    _finish_2d(ax, opts, fs, bdl, headers[0], headers[1], show_grid=True, clean_spines=True, corner_tag="t-SNE")


# 12. 3D Tri-Objective Pareto Surface + Knee Point
def _draw_spec_pareto_3d_surf(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_3d(fig, opts)
    xs = np.array([_sf(r[0]) for r in rows if len(r) >= 3], dtype=float)
    ys = np.array([_sf(r[1]) for r in rows if len(r) >= 3], dtype=float)
    zs = np.array([_sf(r[2]) for r in rows if len(r) >= 3], dtype=float)
    sx, sy, zsp = (float(xs.max() - xs.min()) or 1.0), (float(ys.max() - ys.min()) or 1.0), (float(zs.max() - zs.min()) or 1.0)
    # Smooth quadratic Pareto front regression (eliminates RBF edge ripples)
    xn, yn = (xs - xs.min()) / sx, (ys - ys.min()) / sy
    Phi = np.column_stack([np.ones_like(xn), xn, yn, xn * xn, xn * yn, yn * yn])
    coef = np.linalg.lstsq(Phi, zs, rcond=None)[0]
    Xg, Yg = np.meshgrid(np.linspace(float(xs.min()), float(xs.max()), 34), np.linspace(float(ys.min()), float(ys.max()), 34))
    Xgn, Ygn = (Xg - xs.min()) / sx, (Yg - ys.min()) / sy
    Zg = coef[0] + coef[1] * Xgn + coef[2] * Ygn + coef[3] * Xgn * Xgn + coef[4] * Xgn * Ygn + coef[5] * Ygn * Ygn
    Zg = np.clip(Zg, float(zs.min()) * 0.92, float(zs.max()) * 1.06)
    ax.computed_zorder = False
    surf = ax.plot_surface(Xg, Yg, Zg, cmap=_pick_cmap("fading", cmap), alpha=0.68,
                           edgecolor=(0.18, 0.28, 0.40, 0.16), linewidth=0.25, antialiased=True, zorder=2)
    ax.scatter(xs, ys, zs, s=18, color=colors[0], edgecolors="#ffffff", lw=0.45, alpha=0.92, zorder=5)
    nz = (zs - zs.min()) / zsp
    ki = int(np.argmin(xn * xn + yn * yn + nz * nz))
    z_base = float(zs.min()) - zsp * 0.16
    if opts.get("showSig", True):
        ax.plot([xs[ki], xs[ki]], [ys[ki], ys[ki]], [z_base, zs[ki]], color="#C05A3A", lw=1.05, ls="--", zorder=7)
        ax.scatter([xs[ki]], [ys[ki]], [zs[ki]], s=105, marker="*", color="#C05A3A", edgecolor="#ffffff", lw=0.7, zorder=9)
        ax.text(xs[ki], ys[ki], zs[ki] + zsp * 0.16, "Knee", ha="center", va="bottom",
                fontsize=max(6.2, fs - 2.0), fontweight="bold", color="#C05A3A", zorder=10,
                bbox={"boxstyle": "round,pad=0.12", "facecolor": "#ffffff", "edgecolor": "#C05A3A", "lw": 0.55, "alpha": 0.90})
    ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(4))
    ax.yaxis.set_major_locator(mpl.ticker.MaxNLocator(4))
    ax.set_zlim(z_base, float(zs.max()) + zsp * 0.22)
    ax.view_init(elev=25, azim=36)
    _finish_3d(fig, ax, surf, headers, opts, fs, bdl, headers[2])


# 13. Kalman Filter Trajectory Estimation & Covariance Ellipses
def _draw_spec_kalman_track(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    has_t = len(headers) >= 5
    ox = np.array([_sf(r[3 if has_t else 1]) for r in rows], dtype=float)
    oy = np.array([_sf(r[4 if has_t else 2]) for r in rows], dtype=float)
    n = len(ox)
    F = np.array([[1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)
    H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=float)
    span = max(float(np.hypot(ox.max() - ox.min(), oy.max() - oy.min())), 1.0)
    Q, R = np.eye(4) * ((span * 0.012) ** 2), np.eye(2) * ((span * 0.042) ** 2)
    x_st = np.array([ox[0], oy[0], (ox[1] - ox[0]) if n > 1 else 0.0, (oy[1] - oy[0]) if n > 1 else 0.0], dtype=float)
    P = np.eye(4) * (R[0, 0] * 1.8)
    xf, Pf, xp_l, Pp_l = [], [], [], []
    for k in range(n):
        xp, Pp = F @ x_st, F @ P @ F.T + Q
        xp_l.append(xp); Pp_l.append(Pp)
        K = Pp @ H.T @ np.linalg.inv(H @ Pp @ H.T + R)
        x_st, P = xp + K @ (np.array([ox[k], oy[k]]) - H @ xp), (np.eye(4) - K @ H) @ Pp
        xf.append(x_st); Pf.append(P)
    xs_s, Ps_s = [a.copy() for a in xf], [a.copy() for a in Pf]
    for k in range(n - 2, -1, -1):
        C = Pf[k] @ F.T @ np.linalg.inv(Pp_l[k + 1])
        xs_s[k] = xf[k] + C @ (xs_s[k + 1] - xp_l[k + 1])
        Ps_s[k] = Pf[k] + C @ (Ps_s[k + 1] - Pp_l[k + 1]) @ C.T
    kx, ky = np.array([s[0] for s in xs_s]), np.array([s[1] for s in xs_s])
    if has_t:
        ax.plot([_sf(r[1]) for r in rows], [_sf(r[2]) for r in rows], color="#64748b", lw=1.25, ls="--", label="真值", zorder=3)
    ax.scatter(ox, oy, s=22, facecolor="#ffffff", edgecolor=colors[2 % len(colors)], lw=1.0, alpha=0.88, label="观测", zorder=4)
    ax.plot(kx, ky, color=colors[0], lw=1.95, label="KF 平滑", zorder=5)
    ax.scatter([kx[0], kx[-1]], [ky[0], ky[-1]], s=34, color=[colors[1], colors[0]], edgecolor="#ffffff", lw=0.7, zorder=7)
    if opts.get("showSig", True) and n >= 4:
        for ci in (max(1, n // 4), n // 2, min(n - 2, (3 * n) // 4)):
            vals, vecs = np.linalg.eigh(Ps_s[ci][:2, :2])
            vals = np.maximum(vals, 1e-6)
            ang = math.degrees(math.atan2(vecs[1, 1], vecs[0, 1]))
            ax.add_patch(Ellipse((kx[ci], ky[ci]), 4.4 * math.sqrt(vals[1]), 4.4 * math.sqrt(vals[0]),
                                 angle=ang, facecolor=colors[1], edgecolor=colors[1], alpha=0.18, lw=0.85, zorder=2))
    ax.margins(0.14)
    if not bdl and opts.get("showLegend", True):
        ax.legend(frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0", framealpha=0.90, fontsize=max(5.6, fs - 2.4), loc="upper left", handlelength=1.3)
    _finish_2d(ax, opts, fs, bdl, "X 位置 (m)", "Y 位置 (m)", show_grid=True, clean_spines=True, corner_tag="Kalman RTS")


# 14. Control System Dual Bode Diagram (Magnitude + Phase + Margin)
def _draw_spec_bode_freq(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    fs, bdl = min(float(opts.get("fontSize") or 9.0), 8.6), bool(opts.get("borderless", False))
    gs = fig.add_gridspec(2, 1, hspace=0.14 if bdl else 0.18)
    ax1, ax2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0], sharex=None)
    ax2.sharex(ax1)
    for a in (ax1, ax2):
        a.patch.set_alpha(0.0 if opts.get("transparent") else 1.0)
        if not opts.get("transparent"):
            a.patch.set_facecolor("#ffffff")
    w = np.array([max(1e-4, _sf(r[0], 1.0)) for r in rows], dtype=float)
    slw, smag = _smooth_spline(np.log10(w), np.array([_sf(r[1]) for r in rows], dtype=float), 150)
    _, sph = _smooth_spline(np.log10(w), np.array([_sf(r[2]) for r in rows], dtype=float), 150)
    sw = 10.0 ** slw
    ax1.semilogx(sw, smag, color=colors[0], lw=1.75, zorder=4); ax1.axhline(0.0, color="#64748b", lw=0.85, ls="--", zorder=2)
    ax2.semilogx(sw, sph, color=colors[1], lw=1.75, zorder=4); ax2.axhline(-180.0, color="#C05A3A", lw=0.85, ls="--", zorder=2)
    if opts.get("showSig", True):
        cross = np.where(np.diff(np.signbit(smag)))[0]
        if len(cross):
            wc, pm = float(sw[cross[0]]), float(sph[cross[0]] + 180.0)
            ax1.axvline(wc, color="#94a3b8", lw=0.75, ls=":", zorder=2); ax2.axvline(wc, color="#94a3b8", lw=0.75, ls=":", zorder=2)
            ax1.scatter([wc], [0.0], s=22, color=colors[0], edgecolor="#ffffff", lw=0.6, zorder=6)
            ax2.annotate("", xy=(wc, sph[cross[0]]), xytext=(wc, -180.0), arrowprops={"arrowstyle": "<->", "color": "#C05A3A", "lw": 1.0}, zorder=6)
            ax2.text(wc * 0.80, 0.5 * (sph[cross[0]] - 180.0), f"PM={pm:.0f}°", ha="right",
                     fontsize=max(5.6, fs - 2.5), fontweight="bold", color="#C05A3A", va="center", zorder=7)
    for idx, (a, ylbl, tag) in enumerate(((ax1, "幅值 (dB)", "Mag (dB)"), (ax2, "相位 (°)", "Phase (°)"))):
        if bdl:
            for sp in a.spines.values():
                sp.set_linewidth(0.65); sp.set_color("#cbd5e1")
            a.tick_params(axis="both", which="major", direction="in", length=2.0, width=0.55, labelbottom=False, labelleft=False, top=False, right=False)
            a.tick_params(axis="both", which="minor", length=0)
            a.grid(True, which="major", ls="--", lw=0.45, color="#cbd5e1", alpha=0.55)
            _pill(a, 0.97, 0.90, tag, max(5.4, fs - 2.7), ha="right", va="top", alpha=0.84)
        else:
            if opts.get("cleanSpines", True):
                a.spines["top"].set_visible(False); a.spines["right"].set_visible(False)
            for sp in a.spines.values():
                sp.set_linewidth(0.8); sp.set_color("#475569")
            a.tick_params(axis="both", which="major", labelsize=max(6.0, fs - 1.9), colors="#334155", width=0.7, length=2.4, labelbottom=(idx == 1))
            a.tick_params(axis="both", which="minor", length=0)
            if opts.get("showGrid", True):
                a.grid(True, which="major", ls="--", lw=0.5, color="#e2e8f0")
            a.set_ylabel(ylbl, fontsize=max(6.4, fs - 1.4), color="#1e293b", labelpad=2)
    if not bdl:
        ax2.set_xlabel(opts.get("xlabel") or "角频率 $\\omega$ (rad/s)", fontsize=max(6.6, fs - 1.2), color="#1e293b", labelpad=2)
        if opts.get("title"):
            fig.suptitle(opts["title"], fontsize=fs + 0.6, fontweight="bold", color="#111827", y=0.97)


# 15. Multi-Lead Physiological / Sensor Synchronized Time-Series Band
def _draw_spec_ecg_eeg_multi(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    ts = np.array([_sf(r[0]) for r in rows], dtype=float)
    ch_names, step = headers[1:6], 1.45
    n_ch, energy = len(ch_names), np.zeros_like(ts)
    for i, cname in enumerate(ch_names):
        ys = np.array([_sf(r[i + 1]) for r in rows if len(r) > i + 1], dtype=float)
        ym = ys - float(np.median(ys))
        yn = ym / max(float(np.max(np.abs(ym))), 1e-6) * 0.52
        energy += np.abs(yn)
        y0 = (n_ch - 1 - i) * step
        if i % 2 == 0:
            ax.axhspan(y0 - 0.68, y0 + 0.68, color="#f8fafc", zorder=0)
        ax.axhline(y0, color="#e2e8f0", lw=0.55, zorder=1)
        sx, sy = _smooth_spline(ts[: len(yn)], yn, 200)
        col = colors[i % len(colors)]
        ax.plot(sx, y0 + sy, color=col, lw=1.35, zorder=4)
        if bdl:
            ax.text(float(ts[0]) + (float(ts[-1] - ts[0]) or 1.0) * 0.02, y0 + 0.34, cname,
                    fontsize=max(5.4, fs - 2.7), fontweight="bold", color=col, va="center", ha="left", zorder=6,
                    bbox={"boxstyle": "round,pad=0.10", "facecolor": "#ffffff", "edgecolor": "none", "alpha": 0.78})
    if opts.get("showSig", True) and len(ts) >= 4:
        pk, span_t = int(np.argmax(energy)), float(ts[-1] - ts[0]) or 1.0
        ax.axvspan(float(ts[pk]) - span_t * 0.05, float(ts[pk]) + span_t * 0.07, color="#C05A3A", alpha=0.11, zorder=2)
        ax.axvline(float(ts[pk]), color="#C05A3A", lw=0.95, ls="--", zorder=3)
    ax.set_xlim(float(ts[0]), float(ts[-1])); ax.set_ylim(-0.78, (n_ch - 1) * step + 0.78)
    if not bdl:
        ax.set_yticks([(n_ch - 1 - i) * step for i in range(n_ch)])
        ax.set_yticklabels(ch_names, fontsize=max(6.2, fs - 1.8), fontweight="medium")
    _finish_2d(ax, opts, fs, bdl, headers[0], "", show_grid=False, clean_spines=True, corner_tag="Multi-Lead")


# 16. 2D Physical Flow / EM Vector Field Streamlines + Intensity Heatmap
def _draw_spec_field_streamlines(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap: str, opts: Dict[str, Any]) -> None:
    ax, fs, bdl = _init_2d(fig, opts)
    poles = [(_sf(r[0]), _sf(r[1]), _sf(r[2]),
              r[3].strip().lower() if len(r) > 3 and r[3].strip() else ("source" if _sf(r[2]) >= 0 else "sink"))
             for r in rows if len(r) >= 3]
    xs, ys = np.array([p[0] for p in poles]), np.array([p[1] for p in poles])
    xsp, ysp = max(float(xs.max() - xs.min()), 2.0), max(float(ys.max() - ys.min()), 2.0)
    gx = np.linspace(float(xs.min()) - xsp * 0.72, float(xs.max()) + xsp * 0.72, 48)
    gy = np.linspace(float(ys.min()) - ysp * 0.72, float(ys.max()) + ysp * 0.72, 48)
    Xg, Yg = np.meshgrid(gx, gy)
    U, V = np.full_like(Xg, 0.12), np.zeros_like(Yg)
    for px, py, q, kind in poles:
        dx, dy = Xg - px, Yg - py
        r2 = np.maximum(dx * dx + dy * dy, 0.09)
        if "vort" in kind or "旋" in kind:
            U += -q * dy / r2; V += q * dx / r2
        else:
            U += q * dx / r2; V += q * dy / r2
    mag = np.log1p(np.hypot(U, V))
    cf = ax.contourf(Xg, Yg, mag, levels=20, cmap=_pick_cmap("field", cmap), alpha=0.88, zorder=1)
    ax.streamplot(gx, gy, U, V, density=1.12, color="#1e3a5f", linewidth=0.65 + 1.15 * (mag / (float(mag.max()) or 1.0)),
                  arrowsize=0.72, arrowstyle="-|>", zorder=3)
    for px, py, q, kind in poles:
        is_vort = "vort" in kind or "旋" in kind
        col = "#2D7268" if is_vort else ("#C05A3A" if q >= 0 else "#264873")
        sym = "ω" if is_vort else ("+" if q >= 0 else "-")
        ax.scatter([px], [py], s=74, color=col, edgecolor="#ffffff", lw=1.1, zorder=6)
        ax.text(px, py, sym, ha="center", va="center", fontsize=max(6.6, fs - 1.3), fontweight="bold", color="#ffffff", zorder=7)
    ax.set_xlim(gx[0], gx[-1]); ax.set_ylim(gy[0], gy[-1])
    if not bdl:
        _cbar(fig, cf, ax, fs, "|E|")
    _finish_2d(ax, opts, fs, bdl, "X", "Y", show_grid=False, clean_spines=False, corner_tag="Field Stream")


SPECIMEN_DRAW_MAP = {
    "spec_fading_3d": _draw_spec_fading_3d,
    "spec_doppler_stft": _draw_spec_doppler_stft,
    "spec_padp_heatmap": _draw_spec_padp_heatmap,
    "spec_lidar_dem": _draw_spec_lidar_dem,
    "spec_ir_thermal": _draw_spec_ir_thermal,
    "spec_dual_motion": _draw_spec_dual_motion,
    "spec_geo_ellipsoid": _draw_spec_geo_ellipsoid,
    "spec_svm_boundary": _draw_spec_svm_boundary,
    "spec_fuzzy_membership": _draw_spec_fuzzy_membership,
    "spec_attention_map": _draw_spec_attention_map,
    "spec_tsne_clusters": _draw_spec_tsne_clusters,
    "spec_pareto_3d_surf": _draw_spec_pareto_3d_surf,
    "spec_kalman_track": _draw_spec_kalman_track,
    "spec_bode_freq": _draw_spec_bode_freq,
    "spec_ecg_eeg_multi": _draw_spec_ecg_eeg_multi,
    "spec_field_streamlines": _draw_spec_field_streamlines,
}

SPECIMEN_CHART_TYPES = set(SPECIMEN_DRAW_MAP.keys())
SPECIMEN_LAYOUT: Dict[str, Tuple[float, float, float, float]] = {
    "spec_bode_freq": (0.20, 0.96, 0.21, 0.87),
}
SPECIMEN_SKIP_TIGHT = {"spec_fading_3d", "spec_lidar_dem", "spec_geo_ellipsoid", "spec_pareto_3d_surf"}


def render_specimen_into_figure(
    fig: Any, chart_type: str, headers: List[str], rows: List[List[str]],
    colors: List[str], cmap: str, opts: Dict[str, Any],
) -> None:
    """Render any embedded scientific micro-specimen into an OO Matplotlib Figure."""
    SPECIMEN_DRAW_MAP[chart_type](fig, headers, rows, colors, cmap, opts)
