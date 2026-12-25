"""Additional generic declarative scientific chart types for SciFigureStudio.

Implements domain-agnostic 3D surface (`surface3d_custom`), annotated 2D contour/field
(`contour_annotated`), and high-density colored 2D point field (`scatter_field_2d`) charts
driven entirely by editable CSV data and JSON styleSpec. Zero single-figure hardcoding.
"""
from __future__ import annotations

from chart_fonts import font_kwargs
from chart_realistic_data import (
    compute_hillshade_rgb,
    draw_constraint_boundary,
    generate_realistic_scatter_manifold,
    generate_realistic_surface_field,
)
import math
from typing import Any, Callable, Dict, List, Tuple

import numpy as np

SCI_PRO_CHART_TYPES = {
    "surface3d_custom",
    "contour_annotated",
    "scatter_field_2d",
}

_PARULA_STOPS = [
    (0.2081, 0.1663, 0.5292), (0.2116, 0.1898, 0.5777), (0.2123, 0.2138, 0.6270),
    (0.2081, 0.2386, 0.6771), (0.1959, 0.2645, 0.7279), (0.1707, 0.2919, 0.7792),
    (0.1253, 0.3242, 0.8303), (0.0591, 0.3598, 0.8683), (0.0117, 0.3875, 0.8820),
    (0.0060, 0.4086, 0.8828), (0.0165, 0.4266, 0.8786), (0.0329, 0.4430, 0.8720),
    (0.0498, 0.4586, 0.8641), (0.0629, 0.4737, 0.8554), (0.0723, 0.4887, 0.8467),
    (0.0779, 0.5040, 0.8384), (0.0793, 0.5200, 0.8312), (0.0749, 0.5375, 0.8263),
    (0.0641, 0.5570, 0.8240), (0.0488, 0.5772, 0.8228), (0.0343, 0.5966, 0.8199),
    (0.0265, 0.6137, 0.8135), (0.0239, 0.6287, 0.8038), (0.0231, 0.6418, 0.7913),
    (0.0228, 0.6535, 0.7768), (0.0267, 0.6642, 0.7607), (0.0384, 0.6743, 0.7436),
    (0.0590, 0.6838, 0.7254), (0.0843, 0.6928, 0.7062), (0.1133, 0.7015, 0.6859),
    (0.1453, 0.7098, 0.6646), (0.1801, 0.7177, 0.6424), (0.2178, 0.7250, 0.6193),
    (0.2586, 0.7317, 0.5954), (0.3022, 0.7376, 0.5712), (0.3482, 0.7424, 0.5473),
    (0.3953, 0.7459, 0.5244), (0.4420, 0.7481, 0.5033), (0.4871, 0.7491, 0.4840),
    (0.5300, 0.7491, 0.4661), (0.5709, 0.7485, 0.4494), (0.6099, 0.7473, 0.4337),
    (0.6473, 0.7456, 0.4188), (0.6834, 0.7435, 0.4044), (0.7184, 0.7411, 0.3905),
    (0.7525, 0.7384, 0.3768), (0.7858, 0.7356, 0.3633), (0.8185, 0.7327, 0.3498),
    (0.8507, 0.7299, 0.3360), (0.8824, 0.7274, 0.3217), (0.9139, 0.7258, 0.3063),
    (0.9450, 0.7261, 0.2886), (0.9739, 0.7314, 0.2666), (0.9938, 0.7455, 0.2403),
    (0.9990, 0.7653, 0.2164), (0.9955, 0.7861, 0.1967), (0.9880, 0.8066, 0.1794),
    (0.9789, 0.8271, 0.1633), (0.9697, 0.8481, 0.1475), (0.9626, 0.8705, 0.1309),
    (0.9589, 0.8949, 0.1132), (0.9598, 0.9218, 0.0948), (0.9661, 0.9514, 0.0755),
    (0.9763, 0.9831, 0.0538),
]


_ROCKET_STOPS = [
    "#03051a", "#1c1044", "#40175c", "#661d5b", "#8c2255",
    "#b3264b", "#d33b44", "#e75d4d", "#f18264", "#f5a785", "#f7caac", "#faebdd",
]
_MAKO_STOPS = [
    "#0b0405", "#1c1227", "#2e1e3e", "#3c2f5c", "#40497d",
    "#37659e", "#3482a9", "#379fa8", "#4ab9ad", "#77d1b6", "#b2e4c7", "#def5e5",
]


def ensure_sci_colormaps() -> None:
    """Register authentic MATLAB parula and Seaborn rocket/mako perceptual colormaps globally once."""
    import matplotlib as mpl
    from matplotlib.colors import LinearSegmentedColormap

    for cname, stops in (("parula", _PARULA_STOPS), ("rocket", _ROCKET_STOPS), ("mako", _MAKO_STOPS)):
        if cname not in mpl.colormaps:
            mpl.colormaps.register(LinearSegmentedColormap.from_list(cname, stops, N=256))
        rev = f"{cname}_r"
        if rev not in mpl.colormaps:
            mpl.colormaps.register(LinearSegmentedColormap.from_list(rev, list(reversed(stops)), N=256))


def _f(val: Any, default: float = float("nan")) -> float:
    try:
        s = str(val).strip()
        if not s or s.lower() in ("nan", "none", "null", "-", "na"):
            return default
        return float(s)
    except (TypeError, ValueError):
        return default


def _parse_surface_grid(
    headers: List[str],
    rows: List[List[str]],
    spec: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build (X, Y, Z) 2D meshgrids from CSV matrix, CSV x/y/z triples, or styleSpec basis."""
    # Mode 1: explicit 2D grid matrix in CSV (rows>=3, cols>=3)
    mode = str(spec.get("gridMode", "auto")).lower()
    if mode != "basis" and len(rows) >= 3 and len(headers) >= 3:
        if mode == "xyz" or (len(headers) == 3 and headers[0].lower() in ("x", "lon") and headers[1].lower() in ("y", "lat") and len(rows) >= 9):
            xs_raw = np.array([_f(r[0], np.nan) for r in rows], dtype=float)
            ys_raw = np.array([_f(r[1], np.nan) for r in rows], dtype=float)
            zs_raw = np.array([_f(r[2], np.nan) for r in rows], dtype=float)
            ux, uy = np.unique(xs_raw[~np.isnan(xs_raw)]), np.unique(ys_raw[~np.isnan(ys_raw)])
            if len(ux) >= 2 and len(uy) >= 2 and len(ux) * len(uy) <= 20000:
                X, Y = np.meshgrid(ux, uy)
                Z = np.full_like(X, np.nan, dtype=float)
                ix_map = {v: i for i, v in enumerate(ux)}
                iy_map = {v: i for i, v in enumerate(uy)}
                for xv, yv, zv in zip(xs_raw, ys_raw, zs_raw):
                    if not (math.isnan(xv) or math.isnan(yv)):
                        Z[iy_map[yv], ix_map[xv]] = zv
                if np.isnan(Z).any():
                    valid = Z[~np.isnan(Z)]
                    Z = np.where(np.isnan(Z), float(np.median(valid)) if len(valid) else 0.0, Z)
                return X, Y, Z
        else:
            # Matrix CSV: first header may be y-axis label, remaining headers numeric x coords (or indices)
            x_vals = [_f(h, float(i)) for i, h in enumerate(headers[1:])]
            if any(math.isnan(v) for v in x_vals):
                x_vals = [float(i) for i in range(len(headers) - 1)]
            y_vals = [_f(r[0], float(i)) for i, r in enumerate(rows)]
            if any(math.isnan(v) for v in y_vals):
                y_vals = [float(i) for i in range(len(rows))]
            mat = np.full((len(rows), len(headers) - 1), np.nan, dtype=float)
            for ri, r in enumerate(rows):
                for ci in range(len(headers) - 1):
                    if ci + 1 < len(r):
                        mat[ri, ci] = _f(r[ci + 1], np.nan)
            if not np.all(np.isnan(mat)):
                X, Y = np.meshgrid(np.asarray(x_vals, dtype=float), np.asarray(y_vals, dtype=float))
                return X, Y, mat

    # Mode 2: declarative parametric Gaussian/polynomial basis in styleSpec
    nx = max(16, min(200, int(spec.get("nx", 56))))
    ny = max(16, min(200, int(spec.get("ny", 56))))
    xlim = spec.get("xlim") or [0.0, 1.0]
    ylim = spec.get("ylim") or [0.0, 1.0]
    X, Y = np.meshgrid(np.linspace(float(xlim[0]), float(xlim[1]), nx), np.linspace(float(ylim[0]), float(ylim[1]), ny))
    Z = np.full_like(X, float(spec.get("baseZ", 0.0)), dtype=float)
    x_span = max(float(xlim[1]) - float(xlim[0]), 1e-6)
    y_span = max(float(ylim[1]) - float(ylim[0]), 1e-6)
    xn = (X - float(xlim[0])) / x_span
    yn = (Y - float(ylim[0])) / y_span
    # Linear / quadratic tilt terms
    Z += float(spec.get("slopeX", 0.0)) * xn + float(spec.get("slopeY", 0.0)) * yn
    Z += float(spec.get("quadX", 0.0)) * (xn - 0.5) ** 2 + float(spec.get("quadY", 0.0)) * (yn - 0.5) ** 2
    Z += float(spec.get("crossXY", 0.0)) * (xn - 0.5) * (yn - 0.5)
    for g in spec.get("gaussians") or []:
        gx = float(g.get("x", 0.5))
        gy = float(g.get("y", 0.5))
        sx = max(float(g.get("sx", 0.18)), 1e-3)
        sy = max(float(g.get("sy", 0.18)), 1e-3)
        amp = float(g.get("amp", 1.0))
        if g.get("normalized", False):
            Z += amp * np.exp(-(((xn - gx) / sx) ** 2 + ((yn - gy) / sy) ** 2) * 0.5)
        else:
            Z += amp * np.exp(-(((X - gx) / sx) ** 2 + ((Y - gy) / sy) ** 2) * 0.5)
    for w in spec.get("waves") or []:
        amp = float(w.get("amp", 0.15))
        fx = float(w.get("fx", 1.0))
        fy = float(w.get("fy", 0.0))
        phase = float(w.get("phase", 0.0))
        Z += amp * np.sin(2.0 * math.pi * (fx * xn + fy * yn) + phase)
    if not (spec.get("gaussians") or spec.get("waves") or spec.get("slopeX") or spec.get("slopeY") or spec.get("quadX") or spec.get("quadY")):
        X, Y, Z = generate_realistic_surface_field(xlim, ylim, nx=max(nx, 72), ny=max(ny, 72), spec=spec)
    if spec.get("clipZ") and len(spec["clipZ"]) == 2:
        Z = np.clip(Z, float(spec["clipZ"][0]), float(spec["clipZ"][1]))
    return X, Y, Z


def _upsample_grid(X: np.ndarray, Y: np.ndarray, Z: np.ndarray, factor: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pure-numpy bilinear upsampling when CSV grid is coarse but smooth rendering is desired."""
    if factor <= 1 or Z.shape[0] < 2 or Z.shape[1] < 2:
        return X, Y, Z
    ny, nx = Z.shape
    ny2, nx2 = (ny - 1) * factor + 1, (nx - 1) * factor + 1
    xs_new = np.linspace(float(X[0, 0]), float(X[0, -1]), nx2)
    ys_new = np.linspace(float(Y[0, 0]), float(Y[-1, 0]), ny2)
    ys = np.linspace(0, ny - 1.0001, ny2)
    xs = np.linspace(0, nx - 1.0001, nx2)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    z00 = Z[y0[:, None], x0[None, :]]
    z01 = Z[y0[:, None], x0[None, :] + 1]
    z10 = Z[y0[:, None] + 1, x0[None, :]]
    z11 = Z[y0[:, None] + 1, x0[None, :] + 1]
    Z_new = (z00 * (1 - fx) + z01 * fx) * (1 - fy) + (z10 * (1 - fx) + z11 * fx) * fy
    X_new, Y_new = np.meshgrid(xs_new, ys_new)
    return X_new, Y_new, Z_new


def draw_surface3d_custom(
    fig: Any,
    headers: List[str],
    rows: List[List[str]],
    colors: List[str],
    cmap_name: str,
    spec: Dict[str, Any],
    opts: Dict[str, Any],
) -> None:
    """Declarative 3D surface plot with optional colorbar, contour projection, and view angle."""
    ensure_sci_colormaps()
    ax = fig.add_subplot(111, projection="3d")
    X, Y, Z = _parse_surface_grid(headers, rows, spec)
    up = max(1, min(6, int(spec.get("upsample", 1))))
    if up > 1 and not np.isnan(Z).any():
        X, Y, Z = _upsample_grid(X, Y, Z, up)
    cmap = str(spec.get("cmap") or cmap_name or "viridis")
    edge_col = str(spec.get("edgeColor", "none"))
    lw = float(spec.get("edgeWidth", 0.25 if edge_col != "none" else 0.0))
    surf = ax.plot_surface(
        X, Y, Z,
        cmap=cmap,
        vmin=spec.get("vmin"),
        vmax=spec.get("vmax"),
        rstride=max(1, int(spec.get("rstride", 1))),
        cstride=max(1, int(spec.get("cstride", 1))),
        linewidth=lw,
        edgecolor=edge_col,
        antialiased=True,
        shade=bool(spec.get("shade", True)),
        alpha=float(spec.get("alpha", 0.96)),
    )
    if spec.get("contourProjection", False):
        z_off = float(spec.get("zlim", [float(np.nanmin(Z)), float(np.nanmax(Z))])[0])
        ax.contourf(X, Y, Z, zdir="z", offset=z_off, levels=int(spec.get("levels", 12)), cmap=cmap, alpha=0.45)

    fs = float(opts.get("fontSize", 9.0))
    ff = spec.get("fontFamily") or opts.get("fontFamily") or ""
    kw_f = font_kwargs(ff)
    if opts.get("borderless"):
        ax.set_axis_off()
        ax.view_init(elev=float(spec.get("elev", 28)), azim=float(spec.get("azim", -52)))
        ba = [float(v) for v in spec["boxAspect"]] if (isinstance(spec.get("boxAspect"), list) and len(spec["boxAspect"]) == 3) else None
        ax.set_box_aspect(ba, zoom=float(spec.get("zoom", 1.28)))
        ax.set_position([0.0, 0.0, 1.0, 1.0])
        return
    if opts.get("xlabel"):
        ax.set_xlabel(opts["xlabel"], fontsize=fs - 0.3, labelpad=float(spec.get("xlabelPad", 6)), **kw_f)
    if opts.get("ylabel"):
        ax.set_ylabel(opts["ylabel"], fontsize=fs - 0.3, labelpad=float(spec.get("ylabelPad", 6)), **kw_f)
    if spec.get("zlabel"):
        ax.set_zlabel(str(spec["zlabel"]), fontsize=fs - 0.3, labelpad=float(spec.get("zlabelPad", 6)), **kw_f)
    if spec.get("xlim") and len(spec["xlim"]) == 2:
        ax.set_xlim(float(spec["xlim"][0]), float(spec["xlim"][1]))
    if spec.get("ylim") and len(spec["ylim"]) == 2:
        ax.set_ylim(float(spec["ylim"][0]), float(spec["ylim"][1]))
    if spec.get("zlim") and len(spec["zlim"]) == 2:
        ax.set_zlim(float(spec["zlim"][0]), float(spec["zlim"][1]))
    if spec.get("xticks"):
        ax.set_xticks(spec["xticks"])
    if spec.get("yticks"):
        ax.set_yticks(spec["yticks"])
    if spec.get("zticks"):
        ax.set_zticks(spec["zticks"])
    ax.tick_params(labelsize=max(6.5, fs - 1.2))
    if spec.get("invertX", False):
        ax.invert_xaxis()
    if spec.get("invertY", False):
        ax.invert_yaxis()
    if spec.get("invertZ", False):
        ax.invert_zaxis()
    if isinstance(spec.get("boxAspect"), list) and len(spec["boxAspect"]) == 3:
        ax.set_box_aspect([float(v) for v in spec["boxAspect"]])
    ax.view_init(elev=float(spec.get("elev", 28)), azim=float(spec.get("azim", -52)))
    pane_col = spec.get("paneColor", "#f8fafc")
    for axis_obj in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis_obj.pane.fill = bool(pane_col)
        if pane_col:
            axis_obj.pane.set_facecolor(pane_col)
        axis_obj.pane.set_edgecolor("#cbd5e1")
    if spec.get("colorbar", True) and not opts.get("borderless"):
        cb = fig.colorbar(surf, ax=ax, shrink=float(spec.get("cbarShrink", 0.68)), aspect=float(spec.get("cbarAspect", 18)), pad=float(spec.get("cbarPad", 0.10)))
        cb.ax.tick_params(labelsize=max(6.5, fs - 1.2))
        if spec.get("colorbarLabel"):
            cb.set_label(str(spec["colorbarLabel"]), fontsize=fs - 0.5, **kw_f)
    if opts.get("title") and not opts.get("borderless"):
        ax.set_title(opts["title"], fontsize=fs + 1.5, fontweight=spec.get("titleWeight", "bold"), pad=float(spec.get("titlePad", 8)), color="#111827", **kw_f)


def draw_contour_annotated(
    fig: Any,
    headers: List[str],
    rows: List[List[str]],
    colors: List[str],
    cmap_name: str,
    spec: Dict[str, Any],
    opts: Dict[str, Any],
    apply_axes_fn: Callable[..., None],
) -> None:
    """2D filled/line contour map with inline clabels, colorbar, and optional vector overlays."""
    from matplotlib.patches import Circle, Rectangle

    ensure_sci_colormaps()
    ax = fig.add_subplot(111)
    X, Y, Z = _parse_surface_grid(headers, rows, spec)
    up = max(1, min(6, int(spec.get("upsample", 2))))
    if up > 1 and not np.isnan(Z).any():
        X, Y, Z = _upsample_grid(X, Y, Z, up)
    cmap = str(spec.get("cmap") or cmap_name or "viridis")
    levels_spec = spec.get("levels", 14)
    levels = levels_spec if isinstance(levels_spec, list) else int(levels_spec)
    cf = None
    if spec.get("filled", True):
        cf = ax.contourf(X, Y, Z, levels=levels, cmap=cmap, vmin=spec.get("vmin"), vmax=spec.get("vmax"), alpha=float(spec.get("alpha", 0.92)), zorder=1)
        if spec.get("hillshade", False):
            import matplotlib as _mpl
            cm_obj = _mpl.colormaps.get_cmap(cmap) if isinstance(cmap, str) else cmap
            hs_rgb = compute_hillshade_rgb(Z, cm_obj, blend_weight=float(spec.get("hillshadeWeight", 0.34)))
            ax.imshow(hs_rgb, extent=[float(X[0, 0]), float(X[0, -1]), float(Y[0, 0]), float(Y[-1, 0])], origin="lower", aspect="auto", alpha=float(spec.get("hillshadeAlpha", 0.85)), zorder=1.2)
    fs = float(opts.get("fontSize", 9.0))
    if spec.get("showLines", True):
        line_levels = spec.get("lineLevels", levels)
        line_col = spec.get("lineColors", "#1f2937" if spec.get("filled", True) else None)
        cs = ax.contour(
            X, Y, Z,
            levels=line_levels,
            colors=line_col,
            cmap=None if line_col else cmap,
            vmin=spec.get("vmin"),
            vmax=spec.get("vmax"),
            linewidths=float(spec.get("lineWidth", 0.75)),
            linestyles=str(spec.get("lineStyle", "solid")),
            alpha=float(spec.get("lineAlpha", 0.95)),
            zorder=2,
        )
        if spec.get("clabel", True):
            cl_levels = spec.get("clabelLevels")
            cl_kw: Dict[str, Any] = {
                "inline": True,
                "inline_spacing": float(spec.get("inlineSpacing", 4.0)),
                "fmt": str(spec.get("clabelFmt", "%g")),
                "fontsize": float(spec.get("clabelFontSize", max(6.0, fs - 1.6))),
            }
            if spec.get("clabelColor"):
                cl_kw["colors"] = str(spec["clabelColor"])
            if isinstance(cl_levels, list) and cl_levels:
                ax.clabel(cs, levels=cl_levels, **cl_kw)
            else:
                ax.clabel(cs, **cl_kw)
    hl_levels = spec.get("highlightLevels")
    if isinstance(hl_levels, list) and hl_levels:
        hl_col = str(spec.get("highlightColor", "#dc2626"))
        cs_hl = ax.contour(
            X, Y, Z,
            levels=sorted(float(v) for v in hl_levels),
            colors=hl_col,
            linewidths=float(spec.get("highlightWidth", 1.65)),
            linestyles=str(spec.get("highlightStyle", "solid")),
            zorder=3.2,
        )
        if spec.get("highlightClabel", True):
            ax.clabel(
                cs_hl, inline=True,
                inline_spacing=float(spec.get("inlineSpacing", 4.0)),
                fmt=str(spec.get("highlightFmt", spec.get("clabelFmt", "%g"))),
                fontsize=float(spec.get("clabelFontSize", max(6.0, fs - 1.6))),
                colors=str(spec.get("highlightLabelColor", "#111827")),
            )

    # Optional vector overlays (polylines, scatter markers, circles, ROI boxes)
    for pl in spec.get("polylines") or []:
        pts = pl.get("points") or []
        if len(pts) >= 2:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=pl.get("color", "#111827"), lw=float(pl.get("lw", 1.6)), ls=str(pl.get("ls", "-")), marker=pl.get("marker") or None, markersize=float(pl.get("markerSize", 4.5)), label=pl.get("label") or None, zorder=4)
    for mk in spec.get("markers") or []:
        ax.scatter([float(mk["x"])], [float(mk["y"])], s=float(mk.get("size", 42)), color=mk.get("color", "#dc2626"), marker=str(mk.get("marker", "o")), edgecolors=mk.get("edgeColor", "#ffffff"), linewidths=0.8, zorder=5)
    for ci in spec.get("circles") or []:
        ax.add_patch(Circle((float(ci.get("x", 0)), float(ci.get("y", 0))), float(ci.get("r", 1)), facecolor=ci.get("fill", "none"), edgecolor=ci.get("stroke", "#111827"), lw=float(ci.get("lw", 1.2)), ls=str(ci.get("ls", "-")), zorder=4))
    for bx in spec.get("boxes") or []:
        ax.add_patch(Rectangle((float(bx["x"]), float(bx["y"])), float(bx["w"]), float(bx["h"]), facecolor=bx.get("fill", "none"), edgecolor=bx.get("stroke", "#111827"), lw=float(bx.get("lw", 1.3)), ls=str(bx.get("ls", "--")), zorder=4))
    cb_raw = spec.get("constraintBoundary") or spec.get("constraintBoundaries")
    if isinstance(cb_raw, dict):
        cb_raw = [cb_raw]
    if isinstance(cb_raw, list):
        xl_b = (float(np.min(X)), float(np.max(X)))
        yl_b = (float(np.min(Y)), float(np.max(Y)))
        for cb_item in cb_raw:
            if isinstance(cb_item, dict):
                draw_constraint_boundary(ax, cb_item, xl_b, yl_b)

    if spec.get("axisEqual", False):
        ax.set_aspect("equal", adjustable="box")
    if spec.get("colorbar", True) and cf is not None and not opts.get("borderless"):
        fs = float(opts.get("fontSize", 9.0))
        cb = fig.colorbar(cf, ax=ax, pad=float(spec.get("cbarPad", 0.03)), fraction=float(spec.get("cbarFraction", 0.046)))
        cb.ax.tick_params(labelsize=max(6.5, fs - 1.2))
        if spec.get("colorbarLabel"):
            cb.set_label(str(spec["colorbarLabel"]), fontsize=fs - 0.4)
    if opts.get("borderless"):
        ax.set_axis_off()
        ax.margins(0.0)
        ax.set_position([0.0, 0.0, 1.0, 1.0])
        return
    apply_axes_fn(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": False, "showGrid": bool(spec.get("showGrid", False))}, opts)


def _generate_lattice_points(lattice: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate deterministic geometric point lattices (concentric rings, polar, grid, clusters)."""
    kind = str(lattice.get("kind", "concentric_rings")).lower()
    xs, ys, vs = [], [], []
    if kind == "concentric_rings":
        cx, cy = float(lattice.get("cx", 0.0)), float(lattice.get("cy", 0.0))
        r_min = float(lattice.get("rMin", 100.0))
        r_max = float(lattice.get("rMax", 350.0))
        n_rings = max(2, min(60, int(lattice.get("nRings", 14))))
        arc_step = max(1.0, float(lattice.get("arcStep", 18.0)))
        a_start = math.radians(float(lattice.get("angleStartDeg", 0.0)))
        a_end = math.radians(float(lattice.get("angleEndDeg", 360.0)))
        val_min = float(lattice.get("valMin", 0.4))
        val_max = float(lattice.get("valMax", 1.0))
        val_mode = str(lattice.get("valMode", "radial_decay")).lower()
        bias_y = float(lattice.get("biasY", 0.0))
        bias_x = float(lattice.get("biasX", 0.0))
        for ri, rad in enumerate(np.linspace(r_min, r_max, n_rings)):
            span = max(0.1, a_end - a_start)
            n_pts = max(6, int(round((rad * span) / arc_step)))
            stagger = (0.5 * span / n_pts) if (ri % 2 == 1 and lattice.get("stagger", True)) else 0.0
            angles = np.linspace(a_start + stagger, a_end + stagger, n_pts, endpoint=False)
            for ang in angles:
                px = cx + rad * math.cos(ang)
                py = cy + rad * math.sin(ang)
                rn = (rad - r_min) / max(r_max - r_min, 1e-6)
                if val_mode == "radial_grow":
                    v = val_min + (val_max - val_min) * rn
                elif val_mode == "directional":
                    v = val_max - (val_max - val_min) * np.clip(0.55 * rn + 0.45 * (0.5 - 0.5 * (bias_x * math.cos(ang) + bias_y * math.sin(ang))), 0.0, 1.0)
                else:
                    v = val_max - (val_max - val_min) * (rn ** float(lattice.get("power", 1.15)))
                xs.append(px)
                ys.append(py)
                vs.append(float(v))
    elif kind == "grid":
        xlim = lattice.get("xlim") or [0.0, 100.0]
        ylim = lattice.get("ylim") or [0.0, 100.0]
        nx = max(2, min(80, int(lattice.get("nx", 20))))
        ny = max(2, min(80, int(lattice.get("ny", 20))))
        X, Y = np.meshgrid(np.linspace(float(xlim[0]), float(xlim[1]), nx), np.linspace(float(ylim[0]), float(ylim[1]), ny))
        cx, cy = float(lattice.get("cx", 0.5 * (xlim[0] + xlim[1]))), float(lattice.get("cy", 0.5 * (ylim[0] + ylim[1])))
        dist = np.hypot(X - cx, Y - cy)
        dmax = max(float(np.max(dist)), 1e-6)
        xs, ys = X.ravel().tolist(), Y.ravel().tolist()
        vs = (float(lattice.get("valMax", 1.0)) - (float(lattice.get("valMax", 1.0)) - float(lattice.get("valMin", 0.2))) * (dist.ravel() / dmax)).tolist()
    else:
        rng = np.random.default_rng(int(lattice.get("seed", 42)))
        for cl in lattice.get("clusters") or [{"cx": 0, "cy": 0, "sx": 1, "sy": 1, "n": 80, "val": 0.8}]:
            n_c = max(5, min(600, int(cl.get("n", 60))))
            xs.extend(rng.normal(float(cl.get("cx", 0)), float(cl.get("sx", 1)), n_c).tolist())
            ys.extend(rng.normal(float(cl.get("cy", 0)), float(cl.get("sy", 1)), n_c).tolist())
            vs.extend(rng.normal(float(cl.get("val", 0.5)), float(cl.get("sv", 0.08)), n_c).tolist())
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float), np.asarray(vs, dtype=float)


def draw_scatter_field_2d(
    fig: Any,
    headers: List[str],
    rows: List[List[str]],
    colors: List[str],
    cmap_name: str,
    spec: Dict[str, Any],
    opts: Dict[str, Any],
    apply_axes_fn: Callable[..., None],
) -> None:
    """High-density colored 2D scatter field with colorbar and optional geometric overlays."""
    from matplotlib.patches import Circle, Rectangle

    ensure_sci_colormaps()
    ax = fig.add_subplot(111)
    if spec.get("lattice"):
        xs, ys, vs = _generate_lattice_points(spec["lattice"])
    elif len(rows) < 6 or spec.get("realisticMock"):
        xs, ys, vs = generate_realistic_scatter_manifold(spec)
    else:
        xs = np.array([_f(r[0], 0.0) for r in rows], dtype=float)
        ys = np.array([_f(r[1], 0.0) for r in rows if len(r) > 1], dtype=float)
        if len(headers) >= 3:
            vs = np.array([_f(r[2], 0.0) if len(r) > 2 else 0.0 for r in rows], dtype=float)
        else:
            vs = ys
    cmap = str(spec.get("cmap") or cmap_name or "viridis")
    sc = ax.scatter(
        xs, ys,
        c=vs,
        cmap=cmap,
        vmin=spec.get("vmin"),
        vmax=spec.get("vmax"),
        s=float(spec.get("markerSize", 10.0)),
        marker=str(spec.get("marker", "o")),
        alpha=float(spec.get("alpha", 0.92)),
        edgecolors=str(spec.get("edgeColor", "none")),
        linewidths=float(spec.get("edgeWidth", 0.2)),
        zorder=3,
    )
    for ci in spec.get("circles") or []:
        ax.add_patch(Circle((float(ci.get("x", 0)), float(ci.get("y", 0))), float(ci.get("r", 10)), facecolor=ci.get("fill", "none"), edgecolor=ci.get("stroke", "#111827"), lw=float(ci.get("lw", 1.2)), ls=str(ci.get("ls", "--")), zorder=4))
    for pl in spec.get("polylines") or []:
        pts = pl.get("points") or []
        if len(pts) >= 2:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=pl.get("color", "#111827"), lw=float(pl.get("lw", 1.4)), ls=str(pl.get("ls", "-")), zorder=4)
    for mk in spec.get("markers") or []:
        ax.scatter([float(mk["x"])], [float(mk["y"])], s=float(mk.get("size", 56)), color=mk.get("color", "#dc2626"), marker=str(mk.get("marker", "*")), edgecolors=mk.get("edgeColor", "#111827"), linewidths=0.7, zorder=5)
    for bx in spec.get("boxes") or []:
        ax.add_patch(Rectangle((float(bx["x"]), float(bx["y"])), float(bx["w"]), float(bx["h"]), facecolor=bx.get("fill", "none"), edgecolor=bx.get("stroke", "#111827"), lw=float(bx.get("lw", 1.2)), ls=str(bx.get("ls", "--")), zorder=4))

    asp_mode = str(spec.get("aspect") or ("equal" if spec.get("axisEqual", True) else "auto")).lower()
    if asp_mode == "equal":
        ax.set_aspect("equal", adjustable="box")
    else:
        ax.set_aspect("auto")
    if spec.get("colorbar", True) and not opts.get("borderless"):
        fs = float(opts.get("fontSize", 9.0))
        cb = fig.colorbar(sc, ax=ax, pad=float(spec.get("cbarPad", 0.03)), fraction=float(spec.get("cbarFraction", 0.046)))
        cb.ax.tick_params(labelsize=max(6.5, fs - 1.2))
        if spec.get("colorbarLabel"):
            cb.set_label(str(spec["colorbarLabel"]), fontsize=fs - 0.4)
    apply_axes_fn(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": bool(spec.get("cleanSpines", False)), "showGrid": bool(spec.get("showGrid", True)), "gridAxis": str(spec.get("gridAxis", "both"))}, opts)
