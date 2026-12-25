"""Realistic Illustrative Scientific Data Generators & Map/Constraint Helpers (Task E2).

Eliminates textbook symmetric concentric circles and sparse 4-dot clusters when users or AI
render illustrative contours, 3D surfaces, heatmaps, scatter manifolds, or terrain panels
without external CSV datasets. Completely domain-agnostic and deterministic via seed.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def generate_realistic_surface_field(
    xlim: List[float],
    ylim: List[float],
    nx: int = 72,
    ny: int = 72,
    spec: Optional[Dict[str, Any]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate an asymmetric multi-peak anisotropic ridge/saddle physical scalar field."""
    cfg = spec or {}
    x0, x1 = float(xlim[0]), float(xlim[1])
    y0, y1 = float(ylim[0]), float(ylim[1])
    nx = max(36, min(200, int(nx)))
    ny = max(36, min(200, int(ny)))
    X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    xn = (X - x0) / max(x1 - x0, 1e-6)
    yn = (Y - y0) / max(y1 - y0, 1e-6)

    # Rotate coordinates to break axis-aligned symmetry (prevents symmetric concentric circles)
    ang = math.radians(float(cfg.get("ridgeAngleDeg", 28.0)))
    ca, sa = math.cos(ang), math.sin(ang)
    u = (xn - 0.5) * ca - (yn - 0.5) * sa
    v = (xn - 0.5) * sa + (yn - 0.5) * ca

    # Multi-center asymmetric ridge + secondary local optimum + physical attenuation valley
    peak1 = 1.05 * np.exp(-(((u + 0.14) / 0.24) ** 2 + ((v - 0.08) / 0.36) ** 2) * 0.5)
    peak2 = 0.62 * np.exp(-(((u - 0.26) / 0.20) ** 2 + ((v + 0.18) / 0.19) ** 2) * 0.5)
    trough = -0.34 * np.exp(-(((xn - 0.72) / 0.22) ** 2 + ((yn - 0.22) / 0.18) ** 2) * 0.5)
    gradient = 0.24 * xn - 0.18 * yn + 0.16 * (xn - 0.45) * (yn - 0.55)
    ripple = 0.045 * np.sin(2.0 * math.pi * (2.3 * xn + 1.1 * yn) + 0.4) * np.cos(math.pi * (1.7 * yn - 0.6 * xn))

    Z = peak1 + peak2 + trough + gradient + ripple
    zmin = float(cfg.get("mockMin", 0.0))
    zmax = float(cfg.get("mockMax", 1.0))
    if zmax > zmin:
        zn = (Z - float(np.min(Z))) / max(float(np.max(Z) - np.min(Z)), 1e-9)
        Z = zmin + zn * (zmax - zmin)
    return X, Y, Z


def generate_realistic_scatter_manifold(spec: Optional[Dict[str, Any]] = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate a high-density (>=220 pts) curved multi-cluster scientific manifold scatter."""
    cfg = spec or {}
    rng = np.random.default_rng(int(cfg.get("seed", 42)))
    n_total = max(180, min(1200, int(cfg.get("nPoints", 260))))
    xs: List[float] = []
    ys: List[float] = []
    vs: List[float] = []

    # 3 curved anisotropic manifold arcs + 1 compact bridge cluster
    specs = [
        (int(n_total * 0.36), -1.8, 0.9, 1.35, 0.32, 0.42, 0.88),
        (int(n_total * 0.32), 1.4, 0.6, 1.15, 0.28, -0.55, 0.56),
        (int(n_total * 0.22), 0.1, -1.6, 1.45, 0.34, 0.22, 0.24),
        (max(24, n_total - int(n_total * 0.90)), 0.0, 0.15, 0.55, 0.48, 0.10, 0.68),
    ]
    for cnt, cx, cy, rx, ry, bend, val_c in specs:
        t = rng.uniform(-1.15, 1.15, cnt)
        jitter = rng.normal(0.0, ry, cnt)
        px = cx + rx * t + rng.normal(0.0, 0.14, cnt)
        py = cy + bend * (t ** 2) + jitter
        pv = np.clip(val_c + 0.14 * t + rng.normal(0.0, 0.05, cnt), 0.02, 0.99)
        xs.extend(px.tolist())
        ys.extend(py.tolist())
        vs.extend(pv.tolist())
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float), np.asarray(vs, dtype=float)


def generate_realistic_heatmap_matrix(
    nrows: int = 16,
    ncols: int = 16,
    seed: int = 42,
) -> np.ndarray:
    """Generate a spatially correlated block-structured heatmap matrix with natural gradients."""
    rng = np.random.default_rng(seed)
    r = max(4, min(80, int(nrows)))
    c = max(4, min(80, int(ncols)))
    yy, xx = np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, r))
    mat = (
        0.55 * np.exp(-(((xx - 0.28) / 0.24) ** 2 + ((yy - 0.30) / 0.22) ** 2))
        + 0.72 * np.exp(-(((xx - 0.74) / 0.22) ** 2 + ((yy - 0.72) / 0.26) ** 2))
        + 0.35 * np.exp(-(((xx - 0.72) / 0.18) ** 2 + ((yy - 0.24) / 0.18) ** 2))
        + 0.18 * np.sin(math.pi * xx * 2.2) * np.cos(math.pi * yy * 1.8)
    )
    # Add spatially smoothed stochastic micro-texture (3x3 box filter on noise)
    raw_noise = rng.normal(0.0, 0.09, (r + 2, c + 2))
    smooth_noise = (
        raw_noise[1:-1, 1:-1] + raw_noise[:-2, 1:-1] + raw_noise[2:, 1:-1]
        + raw_noise[1:-1, :-2] + raw_noise[1:-1, 2:]
    ) / 5.0
    return np.clip(mat + smooth_noise, 0.02, 1.0)


def compute_hillshade_rgb(
    Z: np.ndarray,
    cmap: Any,
    azdeg: float = 315.0,
    altdeg: float = 42.0,
    vert_exag: float = 1.6,
    blend_weight: float = 0.36,
) -> np.ndarray:
    """Compute crisp topographic/bathymetric hillshade-blended RGBA texture from scalar grid Z."""
    from matplotlib.colors import LightSource

    zf = np.nan_to_num(Z, nan=float(np.nanmedian(Z)) if np.isfinite(Z).any() else 0.0)
    ls = LightSource(azdeg=azdeg, altdeg=altdeg)
    rgb = ls.shade(zf, cmap=cmap, vert_exag=vert_exag, blend_mode="soft")
    if blend_weight < 0.99:
        zmin, zmax = float(np.min(zf)), float(np.max(zf))
        zn = (zf - zmin) / max(zmax - zmin, 1e-9)
        flat = cmap(zn)
        rgb = np.clip(flat * (1.0 - blend_weight) + rgb * blend_weight, 0.0, 1.0)
    return rgb


def draw_constraint_boundary(ax: Any, cb_spec: Dict[str, Any], xlim: Tuple[float, float], ylim: Tuple[float, float]) -> None:
    """Render an active optimization constraint boundary curve with CAD infeasible-side hatching."""
    pts = cb_spec.get("points") or []
    if len(pts) < 2:
        return
    xs = np.asarray([float(p[0]) for p in pts], dtype=float)
    ys = np.asarray([float(p[1]) for p in pts], dtype=float)
    col = str(cb_spec.get("color", "#b91c1c"))
    lw = float(cb_spec.get("lw", 1.8))
    ls = str(cb_spec.get("ls", "--"))
    side = str(cb_spec.get("infeasibleSide", "below")).lower()
    hatch = str(cb_spec.get("hatch", "///"))
    ax.plot(xs, ys, color=col, lw=lw, ls=ls, zorder=4.2, label=cb_spec.get("label") or None)

    if cb_spec.get("showHatch", True):
        y_edge = ylim[0] if side == "below" else ylim[1]
        if side in ("below", "above"):
            ax.fill_between(
                xs, ys, y_edge,
                facecolor=cb_spec.get("fill", "none"),
                edgecolor=col,
                hatch=hatch,
                linewidth=0.0,
                alpha=float(cb_spec.get("hatchAlpha", 0.24)),
                zorder=3.6,
            )
    lbl = str(cb_spec.get("text") or cb_spec.get("label") or "").strip()
    if lbl:
        mid = len(xs) // 2
        lx = float(cb_spec.get("labelX", xs[mid]))
        ly = float(cb_spec.get("labelY", ys[mid]))
        ax.annotate(
            lbl,
            xy=(lx, ly),
            xytext=(float(cb_spec.get("dx", 8)), float(cb_spec.get("dy", 10 if side == "below" else -14))),
            textcoords="offset points",
            fontsize=float(cb_spec.get("fontSize", 8.0)),
            fontweight="bold",
            color=col,
            bbox={"boxstyle": "round,pad=0.22", "facecolor": "#ffffff", "edgecolor": col, "alpha": 0.92, "lw": 0.8},
            zorder=5.5,
        )
