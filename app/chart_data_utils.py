"""Shared numeric parsing, monotone cubic interpolation, KDE, SVG ID namespacing,
and scientifically rigorous statistical significance utilities for SciFigureStudio charts."""
from __future__ import annotations

import csv
import math
import re
from typing import Dict, List, Optional, Tuple

import numpy as np


def namespace_svg_ids(svg_body: str, prefix: str) -> str:
    ids = set(re.findall(r'\bid="([^"]+)"', svg_body))
    if not ids:
        return svg_body
    out = svg_body
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}_{old_id}"
        out = out.replace(f'id="{old_id}"', f'id="{new_id}"')
        out = out.replace(f'href="#{old_id}"', f'href="#{new_id}"')
        out = out.replace(f'xlink:href="#{old_id}"', f'xlink:href="#{new_id}"')
        out = out.replace(f'url(#{old_id})', f'url(#{new_id})')
    return out


def parse_rows(csv_text: str, *, keep_empty_rows: bool = False) -> Tuple[List[str], List[List[str]]]:
    raw = str(csv_text or "").strip()
    if not raw:
        raise ValueError("数据为空，请至少填写一行有效数据。")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise ValueError("请至少提供表头和 1 行数据。")
    delim = "\t" if ("\t" in lines[0] and "," not in lines[0]) else ","
    parsed = list(csv.reader(lines, delimiter=delim))
    headers = [c.strip() for c in parsed[0]]
    rows = [[c.strip() for c in r] for r in parsed[1:] if (keep_empty_rows and len(r) >= 2) or any(c.strip() for c in r)]
    if not rows:
        raise ValueError("缺少有效数值行。")
    return headers, rows


def to_float(val: str) -> float:
    return float(str(val).strip())


def is_dark_hex(hex_col: str) -> bool:
    h = hex_col.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return True
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.52


def smooth_curve(xs: np.ndarray, ys: np.ndarray, n_pts: int = 160) -> Tuple[np.ndarray, np.ndarray]:
    """Pure-numpy monotone cubic Hermite (PCHIP) interpolation for overshoot-free curves."""
    if len(xs) < 3 or np.any(np.diff(xs) <= 0):
        return xs, ys
    n = len(xs)
    dx, dy = np.diff(xs), np.diff(ys)
    slopes = dy / dx
    m = np.zeros(n, dtype=float)
    m[0], m[-1] = slopes[0], slopes[-1]
    for i in range(1, n - 1):
        if slopes[i - 1] * slopes[i] > 0:
            w1, w2 = 2 * dx[i] + dx[i - 1], dx[i] + 2 * dx[i - 1]
            m[i] = (w1 + w2) / (w1 / slopes[i - 1] + w2 / slopes[i])
    x_new = np.linspace(float(xs[0]), float(xs[-1]), n_pts)
    idx = np.clip(np.searchsorted(xs, x_new, side="right") - 1, 0, n - 2)
    h = dx[idx]
    t = (x_new - xs[idx]) / h
    t2, t3 = t * t, t * t * t
    y_new = (2 * t3 - 3 * t2 + 1) * ys[idx] + (t3 - 2 * t2 + t) * h * m[idx] + (-2 * t3 + 3 * t2) * ys[idx + 1] + (t3 - t2) * h * m[idx + 1]
    return x_new, y_new


def gaussian_kde(xs: np.ndarray, grid: np.ndarray) -> np.ndarray:
    n = len(xs)
    if n < 2:
        return np.zeros_like(grid)
    bw = max(1.06 * (float(np.std(xs, ddof=1)) or 1.0) * (n ** -0.2), 1e-6)
    diff = (grid[:, None] - xs[None, :]) / bw
    return np.mean(np.exp(-0.5 * diff * diff), axis=1) / (bw * math.sqrt(2.0 * math.pi))


def p_to_stars(p_val: float) -> str:
    if p_val < 0.001:
        return "***"
    if p_val < 0.01:
        return "**"
    if p_val < 0.05:
        return "*"
    return "ns"


def resolve_verified_bar_sig(
    headers: List[str],
    rows: List[List[str]],
    vals: List[float],
    errs: List[float],
    style_spec: Dict[str, object],
) -> Optional[Tuple[int, int, str]]:
    """Return (i, j, label) ONLY when backed by explicit p/sig data or sample size n (Welch test).
    Never fabricates fake '***' stars from bare mean/error summary tables."""
    pairs = style_spec.get("sigPairs")
    if isinstance(pairs, list) and pairs:
        first = pairs[0]
        if isinstance(first, dict):
            i, j = int(first.get("i", 0)), int(first.get("j", 1))
            lbl = str(first.get("label") or "")
            if not lbl and "p" in first:
                lbl = p_to_stars(float(first["p"]))
            if 0 <= i < len(vals) and 0 <= j < len(vals) and i != j and lbl:
                return i, j, lbl

    low_h = [h.strip().lower() for h in headers]
    p_col = next((i for i, h in enumerate(low_h) if h in ("p", "pval", "p_value", "sig", "stars", "显著性", "p值")), -1)
    if p_col >= 3:
        for idx, r in enumerate(rows[: len(vals)]):
            if idx == 0 or len(r) <= p_col or not r[p_col].strip():
                continue
            raw = r[p_col].strip()
            if raw in ("*", "**", "***", "ns"):
                return 0, idx, raw
            try:
                pv = float(raw.lstrip("pP=< "))
                return 0, idx, p_to_stars(pv)
            except ValueError as exc:
                _ = exc
                continue

    n_col = next((i for i, h in enumerate(low_h) if h in ("n", "count", "样本量", "样本数")), -1)
    if n_col >= 3 and len(vals) >= 2:
        ns: List[float] = []
        for r in rows[: len(vals)]:
            try:
                ns.append(float(r[n_col]) if len(r) > n_col and r[n_col] else 0.0)
            except ValueError:
                ns.append(0.0)
        best_i = int(np.argmax(vals))
        ref_i = 0 if best_i != 0 else 1
        if ns[best_i] >= 2 and ns[ref_i] >= 2:
            se2 = (errs[best_i] ** 2) / ns[best_i] + (errs[ref_i] ** 2) / ns[ref_i]
            if se2 > 1e-12:
                z = abs(vals[best_i] - vals[ref_i]) / math.sqrt(se2)
                p_approx = math.erfc(z / math.sqrt(2.0))
                return ref_i, best_i, p_to_stars(p_approx)
    return None


def is_serif_family(font_family: str) -> bool:
    low = str(font_family or "").lower()
    return any(k in low for k in ("times", "georgia", "garamond", "palatino", "stsong", "stzhongsong", "simsun", "songti", "serif"))
