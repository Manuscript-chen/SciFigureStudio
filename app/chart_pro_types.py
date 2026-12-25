"""Generic declarative publication-grade chart types for SciFigureStudio.

Every chart type here is domain-agnostic, fully parameterized via editable CSV + JSON
styleSpec, and usable from both the desktop Chart Studio and built-in AI add_chart ops.
Zero single-figure hardcoding.
"""
from __future__ import annotations

from chart_fonts import font_kwargs
import logging
import math
import pathlib
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from chart_pro_sci import (
    SCI_PRO_CHART_TYPES,
    draw_contour_annotated,
    draw_scatter_field_2d,
    draw_surface3d_custom,
    ensure_sci_colormaps,
)

LOGGER = logging.getLogger("scifigure.chart_pro")

PRO_CHART_TYPES = {
    "bar3d",
    "area3d_stacked",
    "dual_axis_line",
    "line_gradient",
    "bar_split",
    "area_layered",
    "grid_map",
    "field_panel",
    "step_timeseries",
    "multi_series_custom",
} | SCI_PRO_CHART_TYPES


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _num_col(rows: List[List[str]], idx: int, allow_nan: bool = False) -> np.ndarray:
    out = []
    for r in rows:
        raw = str(r[idx]).strip() if idx < len(r) else ""
        if allow_nan and (raw == "" or raw.lower() in ("nan", "na", "null", "none")):
            out.append(float("nan"))
        elif idx < len(r):
            out.append(_f(raw, float("nan") if allow_nan else 0.0))
        elif allow_nan:
            out.append(float("nan"))
    return np.asarray(out, dtype=float)


def _apply_common_axes(ax: Any, title: str, xlabel: str, ylabel: str, spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    fs = float(opts.get("fontSize", 9.5))
    ff = spec.get("fontFamily") or opts.get("fontFamily") or ""
    kw_f = font_kwargs(ff)
    if title and not opts.get("borderless"):
        ax.set_title(title, fontsize=fs + float(spec.get("titleDelta", 1.5)), fontweight=spec.get("titleWeight", "bold"), color=spec.get("titleColor", "#111827"), pad=float(spec.get("titlePad", 8)), **kw_f)
    if xlabel and not opts.get("borderless"):
        ax.set_xlabel(xlabel, fontsize=fs, color=spec.get("labelColor", "#1f2937"), labelpad=float(spec.get("xlabelPad", 4)), **kw_f)
    if ylabel and not opts.get("borderless"):
        ax.set_ylabel(ylabel, fontsize=fs, color=spec.get("labelColor", "#1f2937"), labelpad=float(spec.get("ylabelPad", 4)), **kw_f)
    if "xticks" in spec and spec["xticks"] is not None:
        xts = list(spec["xticks"])
        if spec.get("xticklabels"):
            xtls = list(spec["xticklabels"])
        else:
            xtls = [str(x) for x in xts]
        rot = float(spec.get("xtickRotation", 0))
        if not spec.get("keepAllXticks") and len(xts) > 7 and rot < 25 and ax.figure.get_figwidth() < 2.8:
            step = max(2, math.ceil(len(xts) / 5))
            xts = xts[::step]
            xtls = xtls[::step]
        ax.set_xticks(xts)
        if spec.get("xticklabels") or len(xts) != len(spec["xticks"]):
            ax.set_xticklabels(xtls, rotation=rot, ha=spec.get("xtickHa", "center"), fontsize=max(5.5, fs - 1.0), **kw_f)
    elif spec.get("xticklabels"):
        ax.set_xticklabels(spec["xticklabels"], rotation=float(spec.get("xtickRotation", 0)), ha=spec.get("xtickHa", "center"), fontsize=max(5.5, fs - 1.0), **kw_f)
    if opts.get("borderless"):
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        for vl in spec.get("vlines") or []:
            ax.axvline(float(vl["x"]), color=vl.get("color", "#475569"), linestyle=vl.get("ls", "--"), linewidth=float(vl.get("lw", 1.3)), alpha=float(vl.get("alpha", 1.0)), zorder=float(vl.get("zorder", 5)))
        for hl in spec.get("hlines") or []:
            ax.axhline(float(hl["y"]), color=hl.get("color", "#475569"), linestyle=hl.get("ls", "--"), linewidth=float(hl.get("lw", 1.2)), alpha=float(hl.get("alpha", 1.0)), zorder=float(hl.get("zorder", 5)))
        for ann in spec.get("annotations") or []:
            txt = str(ann.get("text", ""))
            xy = ann.get("xy") or [0, 0]
            xytext = ann.get("xytext") or xy
            arrow_p = dict(arrowstyle=ann.get("arrowstyle", "-|>"), color=ann.get("arrowColor", "#111827"), lw=float(ann.get("arrowLw", 1.3))) if ann.get("arrow") else None
            ax.annotate(txt, xy=(float(xy[0]), float(xy[1])), xytext=(float(xytext[0]), float(xytext[1])), fontsize=float(ann.get("fontSize", fs)), fontweight=ann.get("weight", "normal"), color=ann.get("color", "#111827"), ha=ann.get("ha", "center"), va=ann.get("va", "center"), arrowprops=arrow_p, **kw_f)
        if spec.get("xlim") and len(spec["xlim"]) == 2:
            ax.set_xlim(float(spec["xlim"][0]), float(spec["xlim"][1]))
        if spec.get("ylim") and len(spec["ylim"]) == 2:
            ax.set_ylim(float(spec["ylim"][0]), float(spec["ylim"][1]))
        return
    if "yticks" in spec and spec["yticks"] is not None:
        ax.set_yticks(spec["yticks"])
    if spec.get("yticklabels"):
        ax.set_yticklabels(spec["yticklabels"], fontsize=max(6.5, fs - 1.0), **kw_f)
    if spec.get("xlim") and len(spec["xlim"]) == 2:
        ax.set_xlim(float(spec["xlim"][0]), float(spec["xlim"][1]))
    if spec.get("ylim") and len(spec["ylim"]) == 2:
        ax.set_ylim(float(spec["ylim"][0]), float(spec["ylim"][1]))
    tdir = str(spec.get("tickDir", "out"))
    ax.tick_params(
        labelsize=max(6.0, fs - float(spec.get("tickFontDelta", 1.0))),
        colors=spec.get("tickColor", "#374151"),
        direction=tdir, width=0.8, length=3.0,
        top=bool(spec.get("topTicks", tdir == "in" and not spec.get("cleanSpines", opts.get("cleanSpines", True)))),
        right=bool(spec.get("rightTicks", tdir == "in" and not spec.get("cleanSpines", opts.get("cleanSpines", True)))),
    )
    if spec.get("cleanSpines", opts.get("cleanSpines", True)):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    for sp in ax.spines.values():
        sp.set_color(spec.get("spineColor", "#64748b"))
        sp.set_linewidth(float(spec.get("spineWidth", 0.9)))
    if spec.get("showGrid", opts.get("showGrid", True)):
        g_axis = str(spec.get("gridAxis", "y"))
        ax.grid(True, axis=g_axis, linestyle=spec.get("gridStyle", "--"), linewidth=0.6, alpha=float(spec.get("gridAlpha", 0.35)), color=spec.get("gridColor", "#cbd5e1"))
        ax.set_axisbelow(True)
    # Optional annotations, vlines, hlines
    for vl in spec.get("vlines") or []:
        ax.axvline(float(vl["x"]), color=vl.get("color", "#475569"), linestyle=vl.get("ls", "--"), linewidth=float(vl.get("lw", 1.3)), alpha=float(vl.get("alpha", 1.0)), zorder=float(vl.get("zorder", 5)))
    for hl in spec.get("hlines") or []:
        ax.axhline(float(hl["y"]), color=hl.get("color", "#475569"), linestyle=hl.get("ls", "--"), linewidth=float(hl.get("lw", 1.2)), alpha=float(hl.get("alpha", 1.0)), zorder=float(hl.get("zorder", 5)))
    for ann in spec.get("annotations") or []:
        txt = str(ann.get("text", ""))
        xy = ann.get("xy") or [0, 0]
        xytext = ann.get("xytext") or xy
        arrow_p = dict(arrowstyle=ann.get("arrowstyle", "-|>"), color=ann.get("arrowColor", "#111827"), lw=float(ann.get("arrowLw", 1.3))) if ann.get("arrow") else None
        ax.annotate(
            txt, xy=(float(xy[0]), float(xy[1])), xytext=(float(xytext[0]), float(xytext[1])),
            fontsize=float(ann.get("fontSize", fs)), fontweight=ann.get("weight", "normal"),
            color=ann.get("color", "#111827"), ha=ann.get("ha", "center"), va=ann.get("va", "center"),
            arrowprops=arrow_p, **kw_f,
        )


def _draw_bar3d(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap_name: str, spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    import matplotlib.cm as cm
    import matplotlib.colors as mcolors

    ax = fig.add_subplot(111, projection="3d")
    x_cats = [r[0] for r in rows]
    y_series = headers[1:]
    nx, ny = len(x_cats), len(y_series)
    mat = np.zeros((nx, ny), dtype=float)
    for i, r in enumerate(rows):
        for j in range(ny):
            mat[i, j] = _f(r[j + 1] if j + 1 < len(r) else 0.0, 0.0)

    cmap = cm.get_cmap(str(spec.get("cmap") or cmap_name or "viridis"))
    vmax = max(float(np.max(mat)), 1e-6)
    norm = mcolors.Normalize(vmin=float(spec.get("vmin", 0.0)), vmax=float(spec.get("vmax", vmax)))
    dx = float(spec.get("barDx", 0.54))
    dy = float(spec.get("barDy", 0.44))
    bar_colors = spec.get("barColors") or []
    elev = float(spec.get("elev", 24))
    azim = float(spec.get("azim", -56))

    # Exact back-to-front painter sorting along horizontal camera ray prevents tall rear bars clipping front bars
    az_r = math.radians(azim)
    cam_x, cam_y = math.cos(az_r), math.sin(az_r)
    bars: List[Tuple[float, int, int, float, Any]] = []
    idx_c = 0
    for j in range(ny):
        for i in range(nx):
            val = mat[i, j]
            col = bar_colors[idx_c] if idx_c < len(bar_colors) else cmap(norm(val))
            depth = float(i) * cam_x + float(j) * cam_y
            bars.append((depth, i, j, val, col))
            idx_c += 1
    bars.sort(key=lambda item: item[0])

    ax.computed_zorder = False
    for rank, (_, i, j, val, col) in enumerate(bars):
        ax.bar3d(
            i - dx / 2.0, j - dy / 2.0, 0.0, dx, dy, max(val, 1e-4),
            color=col, shade=True, edgecolor=spec.get("edgeColor", "none"),
            linewidth=0.25, zsort="average", zorder=10 + rank,
        )

    if opts.get("borderless"):
        ax.set_axis_off()
        ax.view_init(elev=elev, azim=azim)
        box_asp = spec.get("boxAspect")
        ax.set_box_aspect([float(v) for v in box_asp] if isinstance(box_asp, (list, tuple)) and len(box_asp) == 3 else (max(1.25, nx / 3.1), max(0.82, ny / 1.55), 0.96))
        fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=1.0)
        return
    fs = float(opts.get("fontSize", 9.0))
    ax.set_xlim(-0.55, nx - 0.45)
    ax.set_ylim(-0.55, ny - 0.45)
    ax.set_xticks(np.arange(nx))
    ax.set_xticklabels(x_cats, rotation=float(spec.get("xtickRotation", 35)), ha="right", va="top", fontsize=max(7.2, fs - 0.6))
    ax.set_yticks(np.arange(ny))
    ax.set_yticklabels(y_series, fontsize=max(7.2, fs - 0.5))
    ax.tick_params(axis="x", pad=0, labelsize=max(7.2, fs - 0.6))
    ax.tick_params(axis="y", pad=2, labelsize=max(7.2, fs - 0.5))
    ax.tick_params(axis="z", pad=4, labelsize=max(7.0, fs - 0.8))
    if spec.get("zlabel") or opts.get("ylabel"):
        ax.set_zlabel(str(spec.get("zlabel") or opts.get("ylabel")), fontsize=fs - 0.3, labelpad=6)
    if spec.get("zlim") and len(spec["zlim"]) == 2:
        ax.set_zlim(float(spec["zlim"][0]), float(spec["zlim"][1]))
    else:
        ax.set_zlim(0.0, vmax * 1.12)
    ax.view_init(elev=elev, azim=azim)
    box_asp = spec.get("boxAspect")
    if isinstance(box_asp, (list, tuple)) and len(box_asp) == 3:
        ax.set_box_aspect([float(v) for v in box_asp])
    else:
        ax.set_box_aspect((max(1.25, nx / 3.1), max(0.82, ny / 1.55), 0.96))
    pane_col = spec.get("paneColor", "#f3f5f8")
    for axis_obj in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis_obj.pane.fill = bool(pane_col)
        if pane_col:
            axis_obj.pane.set_facecolor(pane_col)
        axis_obj.pane.set_edgecolor("#dce2ea")
        axis_obj._axinfo["grid"]["color"] = "#dce2ea"
        axis_obj._axinfo["grid"]["linewidth"] = 0.55
    if opts.get("title") and not opts.get("borderless"):
        ax.set_title(opts["title"], fontsize=fs + 2.0, fontweight=spec.get("titleWeight", "normal"), pad=8, color="#1f2937")
    fig.subplots_adjust(left=0.04, right=0.87, bottom=0.08, top=0.91)


def _draw_area3d_stacked(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    from matplotlib.patches import Polygon, Rectangle
    from matplotlib.colors import to_rgb

    ax = fig.add_subplot(111)
    xs = _num_col(rows, 0)
    names = headers[1:]
    ys = [_num_col(rows, j + 1) for j in range(len(names))]
    n = len(xs)
    cum = np.zeros((len(names) + 1, n), dtype=float)
    for j, y in enumerate(ys):
        cum[j + 1] = cum[j] + y

    dx = float(spec.get("depthX", (float(xs[-1] - xs[0]) if n > 1 else 10.0) * 0.062))
    dy = float(spec.get("depthY", float(np.max(cum)) * 0.105 if np.max(cum) > 0 else 32.0))
    pal = list(spec.get("colors") or colors)

    # Subtle 3D back-wall frame, horizontal & vertical gridlines
    x0, x1 = float(xs[0]), float(xs[-1])
    ymax = float(spec.get("ylim", [0, max(float(np.max(cum)) * 1.34, 100.0)])[1])
    y_ticks = spec.get("yticks") or list(np.linspace(0, round(ymax / 200) * 200 if ymax >= 400 else ymax, 6))
    for yt in y_ticks:
        ax.plot([x0, x0 + dx, x1 + dx], [yt, yt + dy, yt + dy], color="#e5e7eb", lw=0.65, zorder=0)
    x_ticks_v = spec.get("xticks") or list(np.linspace(x0, x1, min(10, max(4, n))))
    for xt in x_ticks_v:
        ax.plot([float(xt), float(xt) + dx, float(xt) + dx], [0, dy, ymax + dy], color="#f1f5f9", lw=0.55, zorder=0)
    ax.plot([x0 + dx, x0 + dx, x1 + dx, x1 + dx], [dy, ymax + dy, ymax + dy, dy], color="#d1d5db", lw=0.75, zorder=0)

    def _darken(hex_c: str, factor: float) -> Tuple[float, float, float]:
        r, g, b = to_rgb(hex_c)
        return (r * factor, g * factor, b * factor)

    # Top extruded roof of the highest ribbon
    top_col = pal[(len(names) - 1) % len(pal)]
    roof_pts = [(xs[i], cum[-1, i]) for i in range(n)] + [(xs[i] + dx, cum[-1, i] + dy) for i in range(n - 1, -1, -1)]
    ax.add_patch(Polygon(roof_pts, closed=True, facecolor=_darken(top_col, 0.72), edgecolor=_darken(top_col, 0.58), lw=0.6, zorder=2))
    # Subtle diagonal hatching ribs along extruded roof
    for k in range(1, n, max(1, n // 14)):
        ax.plot([xs[k], xs[k] + dx], [cum[-1, k], cum[-1, k] + dy], color=_darken(top_col, 0.64), lw=0.5, alpha=0.55, zorder=2.5)

    # Stacked front faces + right extruded side walls
    handles = []
    for j in range(len(names)):
        col = pal[j % len(pal)]
        pts = [(xs[i], cum[j, i]) for i in range(n)] + [(xs[i], cum[j + 1, i]) for i in range(n - 1, -1, -1)]
        ax.add_patch(Polygon(pts, closed=True, facecolor=col, edgecolor=_darken(col, 0.75), lw=0.65, alpha=0.92, zorder=3 + j * 0.05))
        side_pts = [
            (xs[-1], cum[j, -1]),
            (xs[-1] + dx, cum[j, -1] + dy),
            (xs[-1] + dx, cum[j + 1, -1] + dy),
            (xs[-1], cum[j + 1, -1]),
        ]
        ax.add_patch(Polygon(side_pts, closed=True, facecolor=_darken(col, 0.74), edgecolor=_darken(col, 0.60), lw=0.55, zorder=3 + j * 0.05))
        handles.append(Rectangle((0, 0), 1, 1, facecolor=col, edgecolor=_darken(col, 0.72), lw=0.6, label=names[j]))

    ax.set_xlim(x0 - (x1 - x0) * 0.02, x1 + dx * 1.15)
    ax.set_ylim(0, ymax + dy * 1.05)
    a3_spec = {"xlabelPad": 10.0, **spec, "cleanSpines": True, "showGrid": False}
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), a3_spec, opts)
    ax.tick_params(axis="x", pad=4)
    if opts.get("showLegend", True):
        ax.legend(handles=handles, loc=str(spec.get("legendLoc", "upper right")), frameon=True, facecolor="#ffffff", edgecolor="#d1d5db", framealpha=0.94, fontsize=max(7.2, float(opts.get("fontSize", 9.0)) - 0.8))


def _draw_dual_axis_line(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    ax1 = fig.add_subplot(111)
    ax2 = ax1.twinx()
    xs = _num_col(rows, 0)
    series_cfg = spec.get("series") or []
    pal = list(spec.get("colors") or colors)

    left_handles, right_handles = [], []
    for j in range(1, len(headers)):
        name = headers[j]
        ys = _num_col(rows, j, allow_nan=True)
        valid = np.isfinite(xs) & np.isfinite(ys)
        xv, yv = xs[valid], ys[valid]
        scfg = series_cfg[j - 1] if (j - 1) < len(series_cfg) else {}
        axis_side = str(scfg.get("axis", "right" if j > (len(headers) - 1) / 2 else "left"))
        ls = str(scfg.get("ls", "--" if axis_side == "right" else "-"))
        col = str(scfg.get("color") or pal[(j - 1) % len(pal)])
        lw = float(scfg.get("lw", 1.15))
        target_ax = ax2 if axis_side == "right" else ax1
        if scfg.get("step"):
            ln, = target_ax.step(xv, yv, where="post", color=col, linestyle=ls, linewidth=lw, alpha=float(scfg.get("alpha", 0.9)), label=name)
        else:
            ln, = target_ax.plot(xv, yv, color=col, linestyle=ls, linewidth=lw, alpha=float(scfg.get("alpha", 0.9)), label=name)
        if axis_side == "right":
            right_handles.append(ln)
        else:
            left_handles.append(ln)

    fs = float(opts.get("fontSize", 9.0))
    _apply_common_axes(ax1, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": False}, opts)
    if spec.get("y2label"):
        ax2.set_ylabel(str(spec["y2label"]), fontsize=fs, color=spec.get("labelColor", "#1f2937"), labelpad=5)
    if spec.get("y2lim") and len(spec["y2lim"]) == 2:
        ax2.set_ylim(float(spec["y2lim"][0]), float(spec["y2lim"][1]))
    ax2.tick_params(labelsize=max(6.8, fs - 1.0), colors="#374151", width=0.8, length=3.0)
    if opts.get("showLegend", True):
        if left_handles:
            ax1.legend(handles=left_handles, loc=str(spec.get("legendLeftLoc", "upper left")), frameon=True, facecolor="#ffffff", framealpha=0.88, edgecolor="#d1d5db", fontsize=max(6.8, fs - 1.4))
        if right_handles:
            ax2.legend(handles=right_handles, loc=str(spec.get("legendRightLoc", "upper right")), frameon=True, facecolor="#ffffff", framealpha=0.88, edgecolor="#d1d5db", fontsize=max(6.8, fs - 1.4))


def _draw_line_gradient(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    from matplotlib.colors import LinearSegmentedColormap, to_rgb
    from matplotlib.patches import Polygon

    ax = fig.add_subplot(111)
    xs = _num_col(rows, 0)
    ys = _num_col(rows, 1)
    line_col = str(spec.get("lineColor") or "#4b5563")
    grad_col = str(spec.get("gradColor") or colors[0])
    grad_alpha = float(spec.get("gradAlpha", 0.55))
    y_min = float(spec.get("ylim", [min(float(np.min(ys)) * 0.85, 0.0), float(np.max(ys)) * 1.15])[0])
    y_max = float(spec.get("ylim", [min(float(np.min(ys)) * 0.85, 0.0), float(np.max(ys)) * 1.15])[1])
    segments = spec.get("fillSegments") or [[0, len(xs) - 1]]

    r, g, b = to_rgb(grad_col)
    cmap = LinearSegmentedColormap.from_list("vgrad", [(r, g, b, 0.03), (r, g, b, grad_alpha)])
    grad_img = np.linspace(0, 1, 256).reshape(256, 1)

    for seg in segments:
        i0, i1 = max(0, int(seg[0])), min(len(xs) - 1, int(seg[1]))
        if i1 <= i0:
            continue
        sx, sy = xs[i0:i1 + 1], ys[i0:i1 + 1]
        poly_pts = [(sx[0], y_min)] + list(zip(sx, sy)) + [(sx[-1], y_min)]
        clip_poly = Polygon(poly_pts, closed=True, facecolor="none", edgecolor="none")
        ax.add_patch(clip_poly)
        im = ax.imshow(grad_img, aspect="auto", cmap=cmap, origin="lower", extent=[float(sx[0]), float(sx[-1]), y_min, max(float(np.max(sy)), y_min + 1e-3)], zorder=1)
        im.set_clip_path(clip_poly)

    # Vertical dashed drop lines at each point
    for x, y in zip(xs, ys):
        ax.plot([x, x], [y_min, y], color="#e5e7eb", linestyle="--", linewidth=0.8, zorder=1.5)

    ax.plot(xs, ys, color=line_col, linewidth=float(spec.get("lw", 2.4)), marker="o", markersize=float(spec.get("markerSize", 6.8)), markerfacecolor=spec.get("markerFace", "#ffffff"), markeredgecolor=line_col, markeredgewidth=1.6, zorder=4)

    if spec.get("dataLabels", True):
        fmt = str(spec.get("labelFmt", "{:.0f}" if np.all(np.abs(ys - np.round(ys)) < 1e-6) else "{:.2f}"))
        fs = float(opts.get("fontSize", 9.5))
        y_off = (y_max - y_min) * float(spec.get("labelOffset", 0.068))
        for x, y in zip(xs, ys):
            ax.text(x, y + y_off, fmt.format(y), ha="center", va="bottom", fontsize=fs, fontweight="bold", color="#374151", zorder=5)

    ax.set_xlim(float(xs[0]) - 0.55, float(xs[-1]) + 0.55)
    ax.set_ylim(y_min, y_max)
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": True, "showGrid": False}, opts)


def _draw_bar_split(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    ax = fig.add_subplot(111)
    labels = [r[0] for r in rows]
    vals = _num_col(rows, 1)
    xs = np.arange(len(labels))
    split_idx = int(spec.get("splitIndex", max(1, len(labels) // 3)))
    c_left = str(spec.get("leftColor") or "#b7dca2")
    c_right = str(spec.get("rightColor") or "#c4c4c4")
    bar_cols = [c_left if i < split_idx else c_right for i in range(len(labels))]
    ax.bar(xs, vals, width=float(spec.get("barWidth", 0.45)), color=bar_cols, edgecolor="none", zorder=3)
    ax.axvline(split_idx - 0.5, color=str(spec.get("splitLineColor", "#4b6b94")), linestyle="--", linewidth=1.4, zorder=4)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=float(spec.get("xtickRotation", 45)), ha="right", fontsize=max(6.2, float(opts.get("fontSize", 8.5)) - 1.3))
    ax.set_xlim(-0.8, len(labels) - 0.2)
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": True, "showGrid": True, "gridAxis": "y"}, opts)


def _draw_area_layered(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    ax = fig.add_subplot(111)
    xs = np.arange(len(rows))
    names = headers[1:]
    pal = list(spec.get("colors") or ["#4472c4", "#ed7d31", "#70ad47"])
    for j, name in enumerate(names):
        ys = _num_col(rows, j + 1)
        ax.fill_between(xs, 0, ys, color=pal[j % len(pal)], alpha=float(spec.get("alpha", 0.96)), zorder=2 + j)
    ax.set_xlim(0, max(1, len(rows) - 1))
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {**spec, "cleanSpines": True, "showGrid": True, "gridAxis": "y"}, opts)


def _load_verified_basemap(path_str: Any) -> Optional[np.ndarray]:
    """Load a verified basemap PNG strictly from SciFigureStudio's ai_search_cache directory."""
    if not path_str:
        return None
    p = pathlib.Path(str(path_str)).resolve()
    if not p.exists() or not p.is_file() or p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        return None
    # Strictly allow only tiles fetched via built-in search into ai_search_cache (blocks target ref pasting!)
    if "ai_search_cache" not in {part.lower() for part in p.parts}:
        LOGGER.warning("Blocked basemapPath outside ai_search_cache: %s", p)
        return None
    try:
        from PIL import Image
        return np.asarray(Image.open(p).convert("RGBA"))
    except Exception as exc:
        LOGGER.warning("Failed reading basemap %s: %s", p, exc)
        return None


def _draw_grid_map(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap_name: str, spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    import matplotlib.cm as cm

    ax = fig.add_subplot(111)
    def _cell_num(v: Any) -> float:
        s = str(v).strip()
        if not s or s.lower() in ("nan", "none", "null", "-", "na"):
            return float("nan")
        return _f(s, float("nan"))

    if len(rows) < 3 or spec.get("realisticMock"):
        from chart_realistic_data import generate_realistic_heatmap_matrix
        mat = generate_realistic_heatmap_matrix(int(spec.get("nrows", 16)), int(spec.get("ncols", 16)), int(spec.get("seed", 42)))
    else:
        mat = np.array([[_cell_num(v) for v in r] for r in rows], dtype=float)
    nr, nc = mat.shape
    xlim = spec.get("xlim") or [0.0, float(nc)]
    ylim = spec.get("ylim") or [0.0, float(nr)]
    ext = [float(xlim[0]), float(xlim[1]), float(ylim[0]), float(ylim[1])]
    bm_arr = _load_verified_basemap(spec.get("basemapPath"))
    custom_stops = spec.get("cmapColors")
    if isinstance(custom_stops, list) and len(custom_stops) >= 2:
        from matplotlib.colors import LinearSegmentedColormap
        cmap_obj = LinearSegmentedColormap.from_list("sfs_custom_grid", [str(c) for c in custom_stops])
    else:
        cmap_obj = cm.get_cmap(str(spec.get("cmap") or cmap_name or "coolwarm")).copy()
    cmap_obj.set_bad(color=str(spec.get("badColor", "#ffffff")), alpha=float(spec.get("badAlpha", 1.0)))
    blend_mode = str(spec.get("basemapBlend", "multiply" if bm_arr is not None else "alpha")).lower()
    if bm_arr is not None and blend_mode == "multiply":
        from matplotlib.colors import Normalize
        bh, bw = bm_arr.shape[:2]
        vmin_v = float(spec["vmin"]) if spec.get("vmin") is not None else float(np.nanmin(mat))
        vmax_v = float(spec["vmax"]) if spec.get("vmax") is not None else float(np.nanmax(mat))
        norm = Normalize(vmin=vmin_v, vmax=max(vmax_v, vmin_v + 1e-6))
        rgba_grid = cmap_obj(norm(np.ma.masked_invalid(mat)))
        # Upsample cell colors cleanly via nearest-neighbor to basemap pixel grid and multiply by contrasty street luminance
        iy = np.clip((np.arange(bh) * nr) // max(bh, 1), 0, nr - 1)
        ix = np.clip((np.arange(bw) * nc) // max(bw, 1), 0, nc - 1)
        heat_rgb = rgba_grid[iy[:, None], ix[None, :], :3]
        bm_rgb = bm_arr[:, :, :3].astype(float) / 255.0
        bm_lum = 0.299 * bm_rgb[:, :, 0] + 0.587 * bm_rgb[:, :, 1] + 0.114 * bm_rgb[:, :, 2]
        bm_str = float(spec.get("basemapContrast", 1.45))
        # Preserve crisp white streets (near 1.0) while deepening map blocks into saturated slate tones
        shade = np.clip(0.84 + (bm_lum - 0.86) * bm_str, 0.42, 1.12)
        blended = np.clip(heat_rgb * shade[:, :, None], 0.0, 1.0)
        road_hi = np.clip((bm_lum - 0.945) / 0.055, 0.0, 1.0) * float(spec.get("roadHighlight", 0.34))
        blended = np.clip(blended * (1.0 - road_hi[:, :, None]) + road_hi[:, :, None], 0.0, 1.0)
        # Keep NaN cells displaying the clean basemap/badColor
        valid_mask = ~np.isnan(mat[iy[:, None], ix[None, :]])
        out_rgb = np.where(valid_mask[:, :, None], blended, bm_rgb)
        ax.imshow(out_rgb, origin="upper", aspect="auto", extent=ext, zorder=1)
        im = cm.ScalarMappable(norm=norm, cmap=cmap_obj)
    else:
        if bm_arr is not None:
            ax.imshow(bm_arr, origin="upper", aspect="auto", extent=ext, alpha=float(spec.get("basemapAlpha", 1.0)), zorder=0.5)
        im = ax.imshow(
            np.ma.masked_invalid(mat), cmap=cmap_obj, origin="upper", aspect="auto",
            extent=ext,
            vmin=spec.get("vmin"), vmax=spec.get("vmax"), alpha=float(spec.get("alpha", 0.68 if bm_arr is not None else 0.88)), zorder=1,
        )
    # Optional fine synthetic urban street network backdrop (only if no real basemap provided)
    if spec.get("streetGrid", False) and bm_arr is None:
        rng = np.random.default_rng(int(spec.get("seed", 42)))
        x0, x1 = float(xlim[0]), float(xlim[1])
        y0, y1 = float(ylim[0]), float(ylim[1])
        for _ in range(int(spec.get("streetDensity", 65))):
            sx = rng.uniform(x0, x1)
            sy = rng.uniform(y0, y1)
            ang = rng.choice([0.0, 0.15, 1.57, 1.42, 0.78])
            L = rng.uniform(0.06, 0.28) * (x1 - x0)
            ax.plot([sx, sx + L * math.cos(ang)], [sy, sy + L * math.sin(ang) * (y1 - y0) / max(1e-6, x1 - x0)], color="#ffffff", lw=0.45, alpha=0.28, zorder=2)
    # Grid cell lines + optional numeric cell values
    if spec.get("showCellLines", True):
        grid_col = str(spec.get("cellLineColor", "#ffffff"))
        for cx in np.linspace(float(xlim[0]), float(xlim[1]), nc + 1):
            ax.axvline(cx, color=grid_col, lw=0.38, alpha=0.35, zorder=2.2)
        for cy in np.linspace(float(ylim[0]), float(ylim[1]), nr + 1):
            ax.axhline(cy, color=grid_col, lw=0.38, alpha=0.35, zorder=2.2)
    if spec.get("cellNumbers", False):
        xs_c = np.linspace(float(xlim[0]), float(xlim[1]), nc, endpoint=False) + (float(xlim[1]) - float(xlim[0])) / (2 * nc)
        ys_c = np.linspace(float(ylim[1]), float(ylim[0]), nr, endpoint=False) - (float(ylim[1]) - float(ylim[0])) / (2 * nr)
        nfs = float(spec.get("cellFontSize", 3.1))
        cell_fmt = str(spec.get("cellFmt", "{:.0f}"))
        cell_col = str(spec.get("cellTextColor") or spec.get("cellColor") or "#1e293b")
        cell_alpha = float(spec.get("cellAlpha", 0.56))
        for r_i in range(nr):
            for c_i in range(nc):
                val = mat[r_i, c_i]
                if math.isnan(val):
                    continue
                ax.text(xs_c[c_i], ys_c[r_i], cell_fmt.format(val), ha="center", va="center", fontsize=nfs, color=cell_col, alpha=cell_alpha, zorder=3)
    # Optional route polylines
    for rt in spec.get("routes") or []:
        pts = rt.get("points") or []
        if len(pts) >= 2:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=rt.get("color", "#4ade80"), lw=float(rt.get("lw", 1.8)), zorder=4)
    if spec.get("colorbar", False) and not opts.get("borderless"):
        fs = float(opts.get("fontSize", 9.0))
        cb = fig.colorbar(im, ax=ax, pad=float(spec.get("cbarPad", 0.03)), fraction=float(spec.get("cbarFraction", 0.046)))
        cb.ax.tick_params(labelsize=max(6.5, fs - 1.2))
        if spec.get("colorbarLabel"):
            cb.set_label(str(spec["colorbarLabel"]), fontsize=fs - 0.4)
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {"tickFontDelta": 1.6, **spec, "cleanSpines": False, "showGrid": False}, opts)


def _fbm_noise_2d(ny: int, nx: int, seed: int, octaves: int = 5) -> np.ndarray:
    """Multi-octave bilinear value-noise fBm for organic terrain/bathymetry/turbulence fields."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((ny, nx), dtype=float)
    amp, total_amp = 1.0, 0.0
    for oct_i in range(octaves):
        gy, gx = max(3, 4 * (2 ** oct_i)), max(3, 5 * (2 ** oct_i))
        grid = rng.normal(0.0, 1.0, (gy, gx))
        ys = np.linspace(0, gy - 1.0001, ny)
        xs = np.linspace(0, gx - 1.0001, nx)
        y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
        fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
        sy, sx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        v00 = grid[y0[:, None], x0[None, :]]
        v01 = grid[y0[:, None], x0[None, :] + 1]
        v10 = grid[y0[:, None] + 1, x0[None, :]]
        v11 = grid[y0[:, None] + 1, x0[None, :] + 1]
        interp = (v00 * (1 - sx) + v01 * sx) * (1 - sy) + (v10 * (1 - sx) + v11 * sx) * sy
        acc += amp * interp
        total_amp += amp
        amp *= 0.52
    return acc / max(total_amp, 1e-6)


def _extract_basemap_land(bm_arr: Optional[np.ndarray]) -> Tuple[Optional[np.ndarray], str]:
    """Generically separate land vs ocean masks on ESRI Ocean Bathymetry or Dark Gray tiles."""
    if bm_arr is None or bm_arr.ndim < 3:
        return None, ""
    rgb = bm_arr[:, :, :3].astype(float)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    b_minus_r = rgb[:, :, 2] - rgb[:, :, 0]
    # ESRI World Ocean Base: ocean has strong blue excess (B - R > 35), land is warm/neutral (B - R < 18)
    if float(np.percentile(b_minus_r, 75)) > 35.0 and float(np.percentile(b_minus_r, 10)) < 25.0:
        return (b_minus_r < 22.0), "ocean"
    # ESRI World Dark Gray Base: ocean sits around lum ~35, land sits around lum ~58-72
    if float(np.percentile(lum, 50)) < 52.0 and float(np.percentile(lum, 92)) > 48.0:
        raw = (lum > 46.0).astype(np.uint8)
        # 5x5 morphological opening strips tiny 2px ocean place-name text labels while keeping real islands intact
        if raw.shape[0] > 8 and raw.shape[1] > 8:
            er = raw.copy()
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    er &= np.roll(np.roll(raw, dy, axis=0), dx, axis=1)
            dl = er.copy()
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    dl |= np.roll(np.roll(er, dy, axis=0), dx, axis=1)
            raw = dl
        return (raw > 0), "dark"
    return None, ""


def _draw_field_panel(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], cmap_name: str, spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Polygon, Rectangle

    ax = fig.add_subplot(111)
    mode = str(spec.get("mode", "dem")).lower()
    seed = int(spec.get("seed", 17))
    rng = np.random.default_rng(seed)
    nx, ny = 200, 160
    X, Y = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny))
    bm_arr = _load_verified_basemap(spec.get("basemapPath"))
    land_mask, bm_kind = _extract_basemap_land(bm_arr)

    if mode == "dem":
        if bm_arr is not None:
            if bm_kind == "ocean" and spec.get("enhanceBathymetry", True) and land_mask is not None:
                rgb = bm_arr[:, :, :3].astype(float)
                lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
                ocean_vals = lum[~land_mask]
                lo = float(np.percentile(ocean_vals, 3)) if ocean_vals.size > 10 else 140.0
                hi = float(np.percentile(ocean_vals, 98)) if ocean_vals.size > 10 else 235.0
                t = np.clip((lum - lo) / max(hi - lo, 1.0), 0.0, 1.0)
                bathy_cm = LinearSegmentedColormap.from_list("bathy", ["#072578", "#1045ad", "#2474d4", "#55a8ea", "#9bd6f8"])
                styled = (bathy_cm(t)[:, :, :3] * 255.0).astype(np.uint8)
                # Crisp pale sky-blue land surface matching bathymetric DEM convention
                land_shade = np.clip((lum - 180.0) / 70.0, 0.0, 1.0)
                styled[land_mask, 0] = np.clip(142 + land_shade[land_mask] * 36, 0, 255).astype(np.uint8)
                styled[land_mask, 1] = np.clip(198 + land_shade[land_mask] * 26, 0, 255).astype(np.uint8)
                styled[land_mask, 2] = np.clip(242 + land_shade[land_mask] * 10, 0, 255).astype(np.uint8)
                ax.imshow(styled, origin="upper", extent=[0, 1, 0, 1], aspect="auto", zorder=1)
                h_m, w_m = land_mask.shape
                ax.contour(np.linspace(0, 1, w_m), np.linspace(1, 0, h_m), land_mask.astype(float), levels=[0.5], colors="#173b82", linewidths=0.72, zorder=2.5)
            else:
                ax.imshow(bm_arr, origin="upper", extent=[0, 1, 0, 1], aspect="auto", alpha=float(spec.get("basemapAlpha", 1.0)), zorder=1)
        else:
            fbm = _fbm_noise_2d(ny, nx, seed, octaves=5)
            if len(rows) >= 4 and len(rows[0]) >= 4:
                mat = np.array([[_f(v, 0.0) for v in r] for r in rows], dtype=float)
                my, mx = mat.shape
                ys_i = np.linspace(0, my - 1.0001, ny)
                xs_i = np.linspace(0, mx - 1.0001, nx)
                y0, x0 = np.floor(ys_i).astype(int), np.floor(xs_i).astype(int)
                fy, fx = (ys_i - y0)[:, None], (xs_i - x0)[None, :]
                Z = (
                    (mat[y0[:, None], x0[None, :]] * (1 - fx) + mat[y0[:, None], x0[None, :] + 1] * fx) * (1 - fy)
                    + (mat[y0[:, None] + 1, x0[None, :]] * (1 - fx) + mat[y0[:, None] + 1, x0[None, :] + 1] * fx) * fy
                ) + float(spec.get("reliefAmp", 0.12)) * fbm
            elif spec.get("features"):
                Z = float(spec.get("reliefAmp", 0.30)) * fbm
                for feat in spec["features"]:
                    fx0, fy0 = float(feat.get("x", 0.5)), float(feat.get("y", 0.5))
                    rx = max(float(feat.get("rx", 0.20)), 0.02)
                    ry = max(float(feat.get("ry", 0.20)), 0.02)
                    amp = float(feat.get("amp", -0.5))
                    if str(feat.get("type", "basin")).lower() == "trench":
                        wave = float(feat.get("wave", 0.1))
                        Z += amp * np.exp(-((Y - fy0 - wave * np.sin(X * float(feat.get("freq", 3.0)))) ** 2) / (ry * ry))
                    else:
                        Z += amp * np.exp(-((X - fx0) ** 2 / (rx * rx) + (Y - fy0) ** 2 / (ry * ry)))
            else:
                Z = 0.68 * fbm + 0.32 * ((0.5 - X) * 0.6 + (0.5 - Y) * 0.4)
            gy_z, gx_z = np.gradient(Z)
            shade = np.clip(0.5 + 0.5 * (-gx_z * 2.2 + gy_z * 2.2), 0.15, 0.95)
            ax.imshow(Z, origin="lower", extent=[0, 1, 0, 1], cmap=str(spec.get("cmap", "Blues_r")), aspect="auto", zorder=1)
            ax.imshow(shade, origin="lower", extent=[0, 1, 0, 1], cmap="gray", alpha=0.14, aspect="auto", zorder=1.5)
            ax.contour(X, Y, Z, levels=12, colors="#1e3a8a", linewidths=0.22, alpha=0.18, zorder=2)
    elif mode == "streamlines":
        ax.set_facecolor("#182548")
        psi = np.zeros((ny, nx), dtype=float)
        for _ in range(15):
            vx, vy = rng.uniform(0.05, 0.95), rng.uniform(0.05, 0.95)
            vr = rng.uniform(0.09, 0.22)
            strength = rng.choice([-1.0, 1.0]) * rng.uniform(0.4, 1.0)
            psi += strength * np.exp(-((X - vx) ** 2 + (Y - vy) ** 2) / (2 * vr * vr))
        psi += 0.30 * _fbm_noise_2d(ny, nx, seed + 5, octaves=4)
        U = -np.gradient(psi, axis=0)
        V = np.gradient(psi, axis=1)
        spd = np.hypot(U, V)
        spd_n = np.clip(spd / (np.percentile(spd, 95) + 1e-6), 0.0, 1.05)
        flow_cm = LinearSegmentedColormap.from_list("ocean_flow", ["#162447", "#1e3a8a", "#1d7a8c", "#2eb872", "#b8d946", "#f2a629", "#d9483b"])
        ax.imshow(spd_n, origin="lower", extent=[0, 1, 0, 1], cmap=flow_cm, alpha=0.72, aspect="auto", zorder=1)
        st_obj = ax.streamplot(
            np.linspace(0, 1, nx), np.linspace(0, 1, ny), U, V,
            color="#e2f1ff", density=3.1, linewidth=0.42, arrowstyle="-", arrowsize=0.01, zorder=2,
        )
        st_obj.lines.set_alpha(0.44)
    elif mode == "wind_field":
        ax.set_facecolor("#213050")
        fbm = _fbm_noise_2d(ny, nx, seed + 11, octaves=3)
        U = -1.0 - 0.24 * np.sin(Y * 3.0) + 0.30 * fbm
        V = -0.34 + 0.28 * np.cos(X * 2.8 + Y * 1.9) + 0.24 * np.gradient(fbm, axis=1)
        spd = np.hypot(U, V)
        wind_cm = LinearSegmentedColormap.from_list("wind_bg", ["#1c2844", "#293c63", "#405980", "#587499"])
        ax.imshow(spd, origin="lower", extent=[0, 1, 0, 1], cmap=wind_cm, alpha=0.88, aspect="auto", zorder=1)
        st_obj = ax.streamplot(
            np.linspace(0, 1, nx), np.linspace(0, 1, ny), U, V,
            color="#d8e6f8", density=3.0, linewidth=0.38, arrowstyle="-", arrowsize=0.01, zorder=2,
        )
        st_obj.lines.set_alpha(0.40)
    else:  # wave_field
        ax.set_facecolor("#1d2d50")
        fbm = _fbm_noise_2d(ny, nx, seed + 19, octaves=4)
        wave_cm = LinearSegmentedColormap.from_list("wave_bg", ["#182644", "#243a63", "#314d7c", "#3f6090"])
        ax.imshow(fbm, origin="lower", extent=[0, 1, 0, 1], cmap=wave_cm, alpha=0.90, aspect="auto", zorder=1)
        n_w = 1350
        qx = rng.uniform(0.01, 0.99, n_w)
        qy = rng.uniform(0.01, 0.99, n_w)
        wlen = rng.uniform(0.008, 0.022, n_w)
        ang = -0.38 + rng.normal(0, 0.16, n_w)
        segs = np.stack([np.column_stack([qx, qy]), np.column_stack([qx + wlen * np.cos(ang), qy + wlen * np.sin(ang)])], axis=1)
        from matplotlib.collections import LineCollection
        ax.add_collection(LineCollection(segs, colors="#9ec5f8", linewidths=0.58, alpha=0.38, zorder=2))
        ax.scatter(qx[::2], qy[::2], s=rng.uniform(1.0, 3.8, len(qx[::2])), color="#cfe5ff", alpha=0.42, linewidths=0, zorder=2.2)

    # Composite crisp dark landmasses & thin coastlines cleanly ABOVE ocean currents/winds/waves
    if mode != "dem" and land_mask is not None and spec.get("maskLand", True):
        h_m, w_m = land_mask.shape
        land_rgba = np.zeros((h_m, w_m, 4), dtype=np.uint8)
        land_alpha = 215 if mode == "wind_field" else 245
        land_rgba[land_mask] = [48, 52, 58, land_alpha]
        ax.imshow(land_rgba, origin="upper", extent=[0, 1, 0, 1], aspect="auto", zorder=3.5)
        ax.contour(np.linspace(0, 1, w_m), np.linspace(1, 0, h_m), land_mask.astype(float), levels=[0.5], colors="#a8b3c2", linewidths=0.68, zorder=3.8)
    elif mode != "dem" and bm_arr is not None and land_mask is None:
        ax.imshow(bm_arr, origin="upper", extent=[0, 1, 0, 1], aspect="auto", alpha=float(spec.get("basemapAlpha", 0.45)), zorder=0.5)

    # Optional coastline / landmass polygons
    for poly in spec.get("landPolys") or []:
        pts = poly.get("points") or []
        if len(pts) >= 3:
            ax.add_patch(Polygon(pts, closed=True, facecolor=poly.get("fill", "#374151"), edgecolor=poly.get("stroke", "#9ca3af"), lw=float(poly.get("lw", 0.8)), zorder=4))
    # Optional Study Area / ROI box
    roi = spec.get("roiBox")
    if isinstance(roi, list) and len(roi) == 4:
        ax.add_patch(Rectangle((float(roi[0]), float(roi[1])), float(roi[2]), float(roi[3]), facecolor="none", edgecolor=str(spec.get("roiColor", "#ffffff")), lw=float(spec.get("roiLw", 1.8)), zorder=5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    if not spec.get("showTicks", False):
        ax.set_xticks([])
        ax.set_yticks([])
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {"tickFontDelta": 1.6, **spec, "cleanSpines": False, "showGrid": False}, opts)


def _draw_step_timeseries(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    ax = fig.add_subplot(111)
    xs = _num_col(rows, 0)
    pal = list(spec.get("colors") or colors)
    lw_def = float(spec.get("lw", 0.78))
    has_lbl = False
    for j in range(1, len(headers)):
        ys = _num_col(rows, j)
        col = pal[(j - 1) % len(pal)]
        lbl = str(headers[j]).strip()
        if lbl and not lbl.startswith("_"):
            has_lbl = True
        else:
            lbl = ""
        if spec.get("useStep", False):
            ax.step(xs, ys, where="post", color=col, lw=lw_def, label=lbl or None)
        else:
            ax.plot(xs, ys, color=col, lw=lw_def, label=lbl or None)
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), {"tickDir": "in", **spec, "cleanSpines": False, "showGrid": True, "gridAxis": "both"}, opts)
    if opts.get("showLegend", True) and spec.get("showLegend", True) and has_lbl:
        ax.legend(loc=str(spec.get("legendLoc", "upper right")), frameon=True, facecolor="#ffffff", edgecolor="#94a3b8", framealpha=0.92, fontsize=max(6.5, float(opts.get("fontSize", 8.5)) - 1.2))


def _draw_multi_series_custom(fig: Any, headers: List[str], rows: List[List[str]], colors: List[str], spec: Dict[str, Any], opts: Dict[str, Any]) -> None:
    ax = fig.add_subplot(111)
    xs = _num_col(rows, 0)
    pal = list(spec.get("colors") or colors)
    series_cfg = spec.get("series") or []
    for j in range(1, len(headers)):
        ys = _num_col(rows, j, allow_nan=True)
        valid = np.isfinite(xs) & np.isfinite(ys)
        xv, yv = xs[valid], ys[valid]
        scfg = series_cfg[j - 1] if (j - 1) < len(series_cfg) else {}
        kind = str(scfg.get("type", "line")).lower()
        col = str(scfg.get("color") or pal[(j - 1) % len(pal)])
        lbl = str(scfg.get("label") or headers[j])
        if kind == "bar":
            ax.bar(xv + float(scfg.get("offset", 0.0)), yv, width=float(scfg.get("width", 0.4)), color=col, alpha=float(scfg.get("alpha", 0.9)), label=lbl, zorder=3)
        elif kind == "scatter":
            ax.scatter(xv, yv, s=float(scfg.get("size", 28)), color=col, marker=str(scfg.get("marker", "o")), alpha=float(scfg.get("alpha", 0.9)), label=lbl, zorder=4)
        elif kind == "area":
            ax.fill_between(xs, 0, ys, where=valid, color=col, alpha=float(scfg.get("alpha", 0.35)), label=lbl, zorder=2)
            ax.plot(xs, ys, color=col, lw=float(scfg.get("lw", 1.5)), zorder=3)
        elif kind == "step":
            ax.step(xs, ys, where="post", color=col, lw=float(scfg.get("lw", 1.5)), ls=str(scfg.get("ls", "-")), label=lbl, zorder=3)
        else:
            # Preserve NaN breaks so segmented lines/error-bars/brackets never bridge diagonally across gaps
            ax.plot(xs, ys, color=col, lw=float(scfg.get("lw", 1.8)), ls=str(scfg.get("ls", "-")), marker=scfg.get("marker") or None, markersize=float(scfg.get("markerSize", 5.0)), alpha=float(scfg.get("alpha", 0.95)), label=lbl, zorder=3)
    _apply_common_axes(ax, opts.get("title", ""), opts.get("xlabel", ""), opts.get("ylabel", ""), spec, opts)
    if opts.get("showLegend", True) and len(headers) > 2:
        ax.legend(loc=str(spec.get("legendLoc", "best")), frameon=bool(spec.get("legendFrame", True)), fontsize=max(6.8, float(opts.get("fontSize", 9.0)) - 1.2))


def render_pro_chart_into_figure(
    fig: Any,
    chart_type: str,
    headers: List[str],
    rows: List[List[str]],
    colors: List[str],
    cmap_name: str,
    opts: Dict[str, Any],
) -> None:
    """Dispatch declarative pro publication chart types onto matplotlib Figure."""
    ensure_sci_colormaps()
    spec = opts.get("styleSpec") if isinstance(opts.get("styleSpec"), dict) else {}
    if chart_type == "bar3d":
        _draw_bar3d(fig, headers, rows, colors, cmap_name, spec, opts)
        if not opts.get("borderless"):
            fig.subplots_adjust(left=0.04, right=0.94, bottom=0.08, top=0.90)
    elif chart_type == "area3d_stacked":
        _draw_area3d_stacked(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.6)
    elif chart_type == "dual_axis_line":
        _draw_dual_axis_line(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.65)
    elif chart_type == "line_gradient":
        _draw_line_gradient(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.65)
    elif chart_type == "bar_split":
        _draw_bar_split(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.65)
    elif chart_type == "area_layered":
        _draw_area_layered(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.65)
    elif chart_type == "grid_map":
        _draw_grid_map(fig, headers, rows, colors, cmap_name, spec, opts)
        if opts.get("borderless"):
            fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=1.0)
        else:
            fig.tight_layout(pad=0.5)
    elif chart_type == "field_panel":
        _draw_field_panel(fig, headers, rows, colors, cmap_name, spec, opts)
        fig.subplots_adjust(left=0.08 if spec.get("showTicks") else 0.01, right=0.99, bottom=0.08 if spec.get("showTicks") else 0.01, top=0.99)
    elif chart_type == "step_timeseries":
        _draw_step_timeseries(fig, headers, rows, colors, spec, opts)
        fig.tight_layout(pad=0.55)
    elif chart_type == "multi_series_custom":
        _draw_multi_series_custom(fig, headers, rows, colors, spec, opts)
        if opts.get("borderless"):
            fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=1.0)
        else:
            fig.tight_layout(pad=0.6)
    elif chart_type == "surface3d_custom":
        draw_surface3d_custom(fig, headers, rows, colors, cmap_name, spec, opts)
        if opts.get("borderless"):
            fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=1.0)
        else:
            fig.subplots_adjust(left=0.04, right=0.92, bottom=0.06, top=0.91)
    elif chart_type == "contour_annotated":
        draw_contour_annotated(fig, headers, rows, colors, cmap_name, spec, opts, _apply_common_axes)
        fig.tight_layout(pad=0.6)
    elif chart_type == "scatter_field_2d":
        draw_scatter_field_2d(fig, headers, rows, colors, cmap_name, spec, opts, _apply_common_axes)
        fig.tight_layout(pad=0.6)
