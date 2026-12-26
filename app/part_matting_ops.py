"""Pure-NumPy morphological, filtering, connected-component & Euclidean distance ops.

Allows `part_matting.py` to run identically inside the desktop app's embedded
Python runtime (which ships `numpy` + `PIL` without `cv2` or `scipy`), while
automatically accelerating with `cv2` / `scipy.ndimage` when present.
"""
from __future__ import annotations

import math
from typing import Tuple

import numpy as np

try:
    import cv2 as _cv2  # type: ignore
except ImportError:
    _cv2 = None

try:
    from scipy import ndimage as _ndi  # type: ignore
except ImportError:
    _ndi = None


def sobel_magnitude(arr: np.ndarray) -> np.ndarray:
    """3x3 Sobel gradient magnitude for 2D (H, W) or 3D (H, W, C) float arrays."""
    a = np.asarray(arr, dtype=np.float32)
    if _cv2 is not None:
        gx = _cv2.Sobel(a, _cv2.CV_32F, 1, 0, ksize=3)
        gy = _cv2.Sobel(a, _cv2.CV_32F, 0, 1, ksize=3)
        return np.hypot(gx, gy).astype(np.float32)
    pad_w = ((1, 1), (1, 1)) + ((0, 0),) * (a.ndim - 2)
    p = np.pad(a, pad_w, mode="edge")
    gx = (
        -p[:-2, :-2] + p[:-2, 2:]
        - 2.0 * p[1:-1, :-2] + 2.0 * p[1:-1, 2:]
        - p[2:, :-2] + p[2:, 2:]
    )
    gy = (
        -p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:]
        + p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
    )
    return np.hypot(gx, gy).astype(np.float32)


def gaussian_blur_2d(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Separable 2D Gaussian blur in float32."""
    a = np.asarray(arr, dtype=np.float32)
    s = float(sigma)
    if s <= 0.05:
        return a.copy()
    if _cv2 is not None:
        return _cv2.GaussianBlur(a, (0, 0), s).astype(np.float32)
    rad = max(1, int(math.ceil(3.0 * s)))
    xs = np.arange(-rad, rad + 1, dtype=np.float32)
    k = np.exp(-0.5 * (xs / s) ** 2)
    k /= float(k.sum())
    h, w = a.shape
    px = np.pad(a, ((0, 0), (rad, rad)), mode="edge")
    tmp = np.zeros((h, w), dtype=np.float32)
    for idx, kv in enumerate(k.tolist()):
        tmp += kv * px[:, idx : idx + w]
    py = np.pad(tmp, ((rad, rad), (0, 0)), mode="edge")
    out = np.zeros((h, w), dtype=np.float32)
    for idx, kv in enumerate(k.tolist()):
        out += kv * py[idx : idx + h, :]
    return out


def maximum_filter_2d(arr: np.ndarray, size: int = 3) -> np.ndarray:
    """Separable square maximum filter."""
    a = np.asarray(arr, dtype=np.float32)
    if _ndi is not None:
        return _ndi.maximum_filter(a, size=size).astype(np.float32)
    rad = max(1, int(size) // 2)
    h, w = a.shape
    px = np.pad(a, ((0, 0), (rad, rad)), mode="edge")
    tmp = px[:, 0:w].copy()
    for off in range(1, 2 * rad + 1):
        np.maximum(tmp, px[:, off : off + w], out=tmp)
    py = np.pad(tmp, ((rad, rad), (0, 0)), mode="edge")
    out = py[0:h, :].copy()
    for off in range(1, 2 * rad + 1):
        np.maximum(out, py[off : off + h, :], out=out)
    return out


def minimum_filter_2d(arr: np.ndarray, size: int = 5) -> np.ndarray:
    """Separable square minimum filter."""
    a = np.asarray(arr, dtype=np.float32)
    if _ndi is not None:
        return _ndi.minimum_filter(a, size=size).astype(np.float32)
    rad = max(1, int(size) // 2)
    h, w = a.shape
    px = np.pad(a, ((0, 0), (rad, rad)), mode="edge")
    tmp = px[:, 0:w].copy()
    for off in range(1, 2 * rad + 1):
        np.minimum(tmp, px[:, off : off + w], out=tmp)
    py = np.pad(tmp, ((rad, rad), (0, 0)), mode="edge")
    out = py[0:h, :].copy()
    for off in range(1, 2 * rad + 1):
        np.minimum(out, py[off : off + h, :], out=out)
    return out


def binary_dilate(mask: np.ndarray, iterations: int = 1, conn8: bool = False) -> np.ndarray:
    """Binary morphological dilation (4-connected cross or 8-connected 3x3)."""
    m = np.asarray(mask, dtype=bool)
    if _ndi is not None:
        st = np.ones((3, 3), dtype=bool) if conn8 else None
        return _ndi.binary_dilation(m, structure=st, iterations=iterations)
    cur = m.copy()
    for _ in range(max(1, int(iterations))):
        p = np.pad(cur, 1, mode="constant", constant_values=False)
        nxt = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        if conn8:
            nxt = nxt | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
        cur = nxt
    return cur


def binary_erode(mask: np.ndarray, iterations: int = 1, conn8: bool = False) -> np.ndarray:
    """Binary morphological erosion (4-connected cross or 8-connected 3x3)."""
    m = np.asarray(mask, dtype=bool)
    if _ndi is not None:
        st = np.ones((3, 3), dtype=bool) if conn8 else None
        return _ndi.binary_erosion(m, structure=st, iterations=iterations)
    cur = m.copy()
    for _ in range(max(1, int(iterations))):
        p = np.pad(cur, 1, mode="constant", constant_values=False)
        nxt = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        if conn8:
            nxt = nxt & p[:-2, :-2] & p[:-2, 2:] & p[2:, :-2] & p[2:, 2:]
        cur = nxt
    return cur


def binary_open_3x3(mask: np.ndarray) -> np.ndarray:
    """Binary opening with a 3x3 square kernel."""
    m = np.asarray(mask, dtype=bool)
    if _ndi is not None:
        return _ndi.binary_opening(m, structure=np.ones((3, 3), dtype=bool))
    return binary_dilate(binary_erode(m, 1, conn8=True), 1, conn8=True)


def morph_close_ellipse_11(mask: np.ndarray) -> np.ndarray:
    """Binary closing with an ~11px elliptical/octagonal disk kernel."""
    m = np.asarray(mask, dtype=bool)
    if _cv2 is not None:
        st = _cv2.getStructuringElement(_cv2.MORPH_ELLIPSE, (11, 11))
        return _cv2.morphologyEx(m.astype(np.uint8), _cv2.MORPH_CLOSE, st).astype(bool)
    cur = m
    for step in range(5):
        cur = binary_dilate(cur, 1, conn8=(step % 2 == 1))
    for step in range(5):
        cur = binary_erode(cur, 1, conn8=(step % 2 == 1))
    return cur


def label_components(mask: np.ndarray, conn8: bool = False) -> Tuple[np.ndarray, int]:
    """Fast run-length union-find connected-component labeling (4- or 8-connected)."""
    m = np.asarray(mask, dtype=bool)
    if _ndi is not None:
        st = np.ones((3, 3), dtype=int) if conn8 else None
        lbl, n = _ndi.label(m, structure=st)
        return lbl.astype(np.int32), int(n)
    h, w = m.shape
    pad = np.zeros((h, w + 2), dtype=np.uint8)
    pad[:, 1:-1] = m.astype(np.uint8)
    diff = np.diff(pad.astype(np.int8), axis=1)
    ys_s, xs_s = np.where(diff == 1)
    _, xs_e = np.where(diff == -1)
    n_runs = len(ys_s)
    if n_runs == 0:
        return np.zeros((h, w), dtype=np.int32), 0
    parent = list(range(n_runs))

    def _find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    row_starts = np.searchsorted(ys_s, np.arange(h + 1))
    adj = 1 if conn8 else 0
    xs_s_l = xs_s.tolist()
    xs_e_l = xs_e.tolist()
    for y in range(1, h):
        p0, p1 = int(row_starts[y - 1]), int(row_starts[y])
        c0, c1 = int(row_starts[y]), int(row_starts[y + 1])
        if p0 == p1 or c0 == c1:
            continue
        i, j = p0, c0
        while i < p1 and j < c1:
            ps, pe = xs_s_l[i], xs_e_l[i]
            cs, ce = xs_s_l[j], xs_e_l[j]
            if pe + adj <= cs:
                i += 1
            elif ce + adj <= ps:
                j += 1
            else:
                ra, rb = _find(i), _find(j)
                if ra != rb:
                    if ra < rb:
                        parent[rb] = ra
                    else:
                        parent[ra] = rb
                if pe < ce:
                    i += 1
                else:
                    j += 1
    root_map: dict[int, int] = {}
    out = np.zeros((h, w), dtype=np.int32)
    nxt = 1
    for idx, (y, s, e) in enumerate(zip(ys_s.tolist(), xs_s_l, xs_e_l)):
        r = _find(idx)
        lb = root_map.get(r)
        if lb is None:
            lb = nxt
            root_map[r] = lb
            nxt += 1
        out[y, s:e] = lb
    return out, nxt - 1


def binary_fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill interior holes completely enclosed by True foreground pixels."""
    m = np.asarray(mask, dtype=bool)
    if _ndi is not None:
        return _ndi.binary_fill_holes(m)
    padded = np.pad(~m, 1, mode="constant", constant_values=True)
    lbl, _ = label_components(padded, conn8=False)
    ext = lbl[1:-1, 1:-1] == lbl[0, 0]
    return ~ext


def label_max_bool(flag_mask: np.ndarray, labels: np.ndarray, n_labels: int) -> np.ndarray:
    """Return 1-indexed bool array (len n_labels+1) where component contains any True flag."""
    keep = np.zeros(n_labels + 1, dtype=bool)
    if n_labels > 0 and flag_mask.any():
        hit_ids = np.unique(labels[flag_mask])
        keep[hit_ids] = True
        keep[0] = False
    return keep


def label_sum_int(val_mask: np.ndarray, labels: np.ndarray, n_labels: int) -> np.ndarray:
    """Return 1-indexed int array (len n_labels+1) with count of True val_mask pixels per label."""
    if n_labels <= 0:
        return np.zeros(1, dtype=np.int64)
    counts = np.bincount(labels.ravel(), weights=val_mask.astype(np.int64).ravel(), minlength=n_labels + 1)
    return counts.astype(np.int64)


def distance_transform_with_indices(
    inv_fg_mask: np.ndarray,
) -> Tuple[np.ndarray, Tuple[np.ndarray, np.ndarray]]:
    """Euclidean distance from False (foreground) pixels + nearest foreground (iy, ix).

    Matches `scipy.ndimage.distance_transform_edt(~fg, return_indices=True)`.
    Uses Jump Flooding Algorithm (JFA+1) in pure vectorized NumPy when scipy is absent.
    """
    bg = np.asarray(inv_fg_mask, dtype=bool)
    if _ndi is not None:
        dist, (iy, ix) = _ndi.distance_transform_edt(bg, return_indices=True)
        return dist.astype(np.float32), (iy.astype(np.int32), ix.astype(np.int32))
    fg = ~bg
    h, w = fg.shape
    yy = np.arange(h, dtype=np.int32)[:, None]
    xx = np.arange(w, dtype=np.int32)[None, :]
    sy = np.where(fg, yy, -1).astype(np.int32)
    sx = np.where(fg, xx, -1).astype(np.int32)
    best = np.where(fg, 0, 10**9).astype(np.int32)
    step = 1
    while step < max(h, w):
        step <<= 1
    steps = []
    while step >= 1:
        steps.append(step)
        step >>= 1
    steps.append(1)
    for st in steps:
        for dy in (-st, 0, st):
            for dx in (-st, 0, st):
                if (dy == 0 and dx == 0) or abs(dy) >= h or abs(dx) >= w:
                    continue
                y0_d, y1_d = max(0, -dy), min(h, h - dy)
                x0_d, x1_d = max(0, -dx), min(w, w - dx)
                y0_s, y1_s = max(0, dy), min(h, h + dy)
                x0_s, x1_s = max(0, dx), min(w, w + dx)
                csy = sy[y0_s:y1_s, x0_s:x1_s]
                csx = sx[y0_s:y1_s, x0_s:x1_s]
                valid = csy >= 0
                if not valid.any():
                    continue
                d2 = (yy[y0_d:y1_d, :] - csy) ** 2 + (xx[:, x0_d:x1_d] - csx) ** 2
                cur = best[y0_d:y1_d, x0_d:x1_d]
                upd = valid & (d2 < cur)
                if upd.any():
                    best[y0_d:y1_d, x0_d:x1_d] = np.where(upd, d2, cur)
                    sy[y0_d:y1_d, x0_d:x1_d] = np.where(upd, csy, sy[y0_d:y1_d, x0_d:x1_d])
                    sx[y0_d:y1_d, x0_d:x1_d] = np.where(upd, csx, sx[y0_d:y1_d, x0_d:x1_d])
    sy = np.clip(sy, 0, max(h - 1, 0))
    sx = np.clip(sx, 0, max(w - 1, 0))
    return np.sqrt(best.astype(np.float32)), (sy, sx)
