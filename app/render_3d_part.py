"""Lightweight offline 2x-SSAA Phong-shaded 3D scientific structure & part renderer.

Zero CDN / zero Blender dependency: renders PDB protein backbones + ligands and
parametric 3D engineering/scientific parts (plus arbitrary local .obj meshes)
onto clean, auto-trimmed, pure-transparent RGBA PNGs via numpy + PIL.
"""
from __future__ import annotations

import logging
import math
import pathlib
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

LOGGER = logging.getLogger("scifigure.render_3d_part")
USER_AGENT = "SciFigureStudio/4.5 (Offline 3D Scientific Renderer)"

DEFAULT_PALETTE: List[Tuple[float, float, float]] = [
    (0.357, 0.561, 0.851), (0.298, 0.659, 0.604), (0.878, 0.525, 0.420),
    (0.855, 0.706, 0.424), (0.557, 0.478, 0.769), (0.451, 0.545, 0.655),
]


def _hex_to_rgb01(val: Any) -> Tuple[float, float, float]:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        vals = [float(x) for x in val[:3]]
        return tuple(v / 255.0 if max(vals) > 1.0 else v for v in vals)  # type: ignore[return-value]
    s = str(val or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)
        except ValueError as exc:
            LOGGER.debug("Invalid hex color %r: %s", val, exc)
    return DEFAULT_PALETTE[0]


def _resolve_palette(palette: Optional[Sequence[Any]]) -> List[Tuple[float, float, float]]:
    return [_hex_to_rgb01(c) for c in palette] if palette else list(DEFAULT_PALETTE)


def _norm(v: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), eps)


def _auto_trim_rgba(img: Image.Image, pad: int = 8) -> Image.Image:
    arr = np.asarray(img)
    if arr.ndim != 3 or arr.shape[2] < 4 or not np.any(arr[:, :, 3] > 4):
        return img
    ys, xs = np.where(arr[:, :, 3] > 4)
    return img.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad), min(arr.shape[1], int(xs.max()) + 1 + pad), min(arr.shape[0], int(ys.max()) + 1 + pad)))


class _Scene3D:
    """Fast vectorized numpy 3D Phong rasterizer with Z-buffer, analytic spheres & Fresnel glass."""

    def __init__(self) -> None:
        self.opaque_meshes: List[Dict[str, Any]] = []
        self.glass_meshes: List[Dict[str, Any]] = []
        self.spheres: List[Dict[str, Any]] = []

    def add_mesh(
        self, verts: np.ndarray, faces: np.ndarray, color: Tuple[float, float, float], *,
        normals: Optional[np.ndarray] = None, alpha: float = 1.0, spec: float = 0.42,
        shine: float = 36.0, smooth: bool = True, vert_colors: Optional[np.ndarray] = None,
    ) -> None:
        v, f = np.asarray(verts, dtype=np.float32), np.asarray(faces, dtype=np.int32)
        if len(v) == 0 or len(f) == 0:
            return
        if normals is None:
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            if smooth:
                vn = np.zeros_like(v)
                for k in range(3):
                    np.add.at(vn, f[:, k], fn)
                normals = _norm(vn)
            else:
                v, normals = v[f].reshape(-1, 3), np.repeat(_norm(fn), 3, axis=0)
                vert_colors = np.asarray(vert_colors, dtype=np.float32)[f].reshape(-1, 3) if vert_colors is not None else None
                f = np.arange(len(v), dtype=np.int32).reshape(-1, 3)
        else:
            normals = _norm(np.asarray(normals, dtype=np.float32))
        vc = np.broadcast_to(np.asarray(color, dtype=np.float32), (len(v), 3)).copy() if vert_colors is None else np.asarray(vert_colors, dtype=np.float32)
        (self.opaque_meshes if alpha >= 0.99 else self.glass_meshes).append({"v": v, "f": f, "n": normals, "c": vc, "alpha": float(alpha), "spec": float(spec), "shine": float(shine)})

    def add_sphere(self, center: Sequence[float], radius: float, color: Tuple[float, float, float], *, spec: float = 0.58, shine: float = 48.0, alpha: float = 1.0) -> None:
        self.spheres.append({"p": np.asarray(center, dtype=np.float32), "r": float(radius), "c": np.asarray(color, dtype=np.float32), "spec": float(spec), "shine": float(shine), "alpha": float(alpha)})

    def add_box(self, center: Sequence[float], size: Sequence[float], color: Tuple[float, float, float], *, rot: Optional[np.ndarray] = None, alpha: float = 1.0, spec: float = 0.38, shine: float = 32.0) -> None:
        hx, hy, hz = [float(s) * 0.5 for s in size]
        v = np.array([[-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz], [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]], dtype=np.float32)
        if rot is not None:
            v = v @ np.asarray(rot, dtype=np.float32).T
        v += np.asarray(center, dtype=np.float32)
        f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6], [1, 2, 6], [1, 6, 5], [3, 0, 4], [3, 4, 7]], dtype=np.int32)
        self.add_mesh(v, f, color, alpha=alpha, spec=spec, shine=shine, smooth=False)

    def add_cylinder(
        self, p0: Sequence[float], p1: Sequence[float], radius: float, color: Tuple[float, float, float], *,
        segs: int = 24, alpha: float = 1.0, spec: float = 0.45, shine: float = 40.0,
        arc_start: float = 0.0, arc_end: float = 2.0 * math.pi, caps: bool = True, inner_r: float = 0.0, flat_sides: bool = False,
    ) -> None:
        a, b = np.asarray(p0, dtype=np.float32), np.asarray(p1, dtype=np.float32)
        length = float(np.linalg.norm(b - a))
        if length < 1e-6:
            return
        w = (b - a) / length
        u = np.array([1.0, 0.0, 0.0], dtype=np.float32) if abs(w[2]) > 0.99 else _norm(np.cross(np.array([0.0, 0.0, 1.0], dtype=np.float32), w))
        v = np.cross(w, u)
        full = abs((arc_end - arc_start) - 2.0 * math.pi) < 1e-3
        angles = np.linspace(arc_start, arc_end, segs + 1)
        rdir = np.cos(angles)[:, None] * u + np.sin(angles)[:, None] * v
        n_pts = segs + 1
        fo = np.array([tri for i in range(segs) for tri in ([i, i + 1, n_pts + i + 1], [i, n_pts + i + 1, n_pts + i])], dtype=np.int32)
        vo = np.vstack([a + radius * rdir, b + radius * rdir]).astype(np.float32)
        no = None if flat_sides else np.vstack([rdir, rdir]).astype(np.float32)
        self.add_mesh(vo, fo, color, normals=no, alpha=alpha, spec=spec, shine=shine, smooth=not flat_sides)
        if inner_r > 1e-4:
            vi = np.vstack([a + inner_r * rdir, b + inner_r * rdir]).astype(np.float32)
            self.add_mesh(vi, fo[:, [0, 2, 1]], color, normals=np.vstack([-rdir, -rdir]).astype(np.float32), alpha=alpha, spec=spec, shine=shine, smooth=True)
            if not full:
                for idx in (0, segs):
                    d = rdir[idx]
                    wv = np.array([a + inner_r * d, a + radius * d, b + radius * d, b + inner_r * d], dtype=np.float32)
                    self.add_mesh(wv, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32), color, alpha=alpha, spec=spec, shine=shine, smooth=False)
            if caps:
                for base, sgn in ((a, -1), (b, 1)):
                    cv = np.vstack([base + inner_r * rdir, base + radius * rdir]).astype(np.float32)
                    self.add_mesh(cv, fo if sgn > 0 else fo[:, [0, 2, 1]], color, alpha=alpha, spec=spec, shine=shine, smooth=False)
        elif caps:
            for base, sgn in ((a, -1), (b, 1)):
                cv = np.vstack([base[None, :], base + radius * rdir]).astype(np.float32)
                cf = np.array([[0, i + 1, i + 2] if sgn > 0 else [0, i + 2, i + 1] for i in range(segs)], dtype=np.int32)
                self.add_mesh(cv, cf, color, alpha=alpha, spec=spec, shine=shine, smooth=False)

    def add_tube(
        self, pts: np.ndarray, radii: np.ndarray | float, color: Tuple[float, float, float] | np.ndarray, *,
        segs: int = 12, aspect_ratio: Optional[np.ndarray] = None, alpha: float = 1.0, spec: float = 0.46, shine: float = 42.0,
    ) -> None:
        p = np.asarray(pts, dtype=np.float32)
        m = len(p)
        if m < 2:
            return
        rad = np.full(m, float(radii), dtype=np.float32) if np.isscalar(radii) else np.asarray(radii, dtype=np.float32)
        asp = np.ones(m, dtype=np.float32) if aspect_ratio is None else np.asarray(aspect_ratio, dtype=np.float32)
        tang = np.zeros_like(p)
        tang[0], tang[-1] = p[1] - p[0], p[-1] - p[-2]
        if m > 2:
            tang[1:-1] = p[2:] - p[:-2]
        tang = _norm(tang)
        ref = np.array([0.0, 0.0, 1.0], dtype=np.float32) if abs(tang[0, 2]) < 0.85 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
        u_arr, v_arr = np.zeros_like(p), np.zeros_like(p)
        u_arr[0] = _norm(np.cross(ref, tang[0]))
        v_arr[0] = np.cross(tang[0], u_arr[0])
        for i in range(1, m):
            axis = np.cross(tang[i - 1], tang[i])
            an = float(np.linalg.norm(axis))
            if an > 1e-6:
                axis /= an
                ang = math.acos(max(-1.0, min(1.0, float(np.dot(tang[i - 1], tang[i])))))
                up = u_arr[i - 1]
                uc = up * math.cos(ang) + np.cross(axis, up) * math.sin(ang) + axis * np.dot(axis, up) * (1.0 - math.cos(ang))
                u_arr[i] = _norm(uc - np.dot(uc, tang[i]) * tang[i])
            else:
                u_arr[i] = u_arr[i - 1]
            v_arr[i] = np.cross(tang[i], u_arr[i])
        th = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
        ct, st = np.cos(th)[None, :, None], np.sin(th)[None, :, None]
        verts = (p[:, None, :] + rad[:, None, None] * (ct * u_arr[:, None, :] + (st * asp[:, None, None]) * v_arr[:, None, :])).reshape(-1, 3)
        norms = _norm((ct * u_arr[:, None, :] + (st / np.maximum(asp[:, None, None], 0.25)) * v_arr[:, None, :]).reshape(-1, 3))
        is_vc = isinstance(color, np.ndarray) and color.ndim == 2
        vc = np.repeat(color.astype(np.float32), segs, axis=0) if is_vc else None
        base_col = tuple(float(x) for x in (color[0] if is_vc else color))  # type: ignore[index]
        end_col = tuple(float(x) for x in color[-1]) if is_vc else base_col
        faces = np.array([tri for i in range(m - 1) for j in range(segs) for tri in ([i * segs + j, i * segs + (j + 1) % segs, (i + 1) * segs + (j + 1) % segs], [i * segs + j, (i + 1) * segs + (j + 1) % segs, (i + 1) * segs + j])], dtype=np.int32)
        self.add_mesh(verts, faces, base_col, normals=norms, alpha=alpha, spec=spec, shine=shine, smooth=True, vert_colors=vc)
        self.add_sphere(p[0], float(rad[0]) * 0.98, base_col, spec=spec, shine=shine, alpha=alpha)
        self.add_sphere(p[-1], float(rad[-1]) * 0.98, end_col, spec=spec, shine=shine, alpha=alpha)

    def render(self, width: int = 720, height: int = 540, azim: float = 35.0, elev: float = 24.0, ssaa: int = 2) -> Image.Image:
        W, H = max(64, int(width)) * ssaa, max(64, int(height)) * ssaa
        az, el = math.radians(azim), math.radians(elev)
        view = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)], dtype=np.float32)
        right = np.array([-math.sin(az), math.cos(az), 0.0], dtype=np.float32)
        R = np.stack([right, np.cross(view, right), view], axis=0)
        pts_all = [m["v"] @ R.T for m in (self.opaque_meshes + self.glass_meshes)]
        for sp in self.spheres:
            pc = sp["p"] @ R.T
            pts_all.append(np.array([pc - sp["r"], pc + sp["r"]], dtype=np.float32))
        if not pts_all:
            return Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cat = np.vstack(pts_all)
        cmin, cmax = cat.min(axis=0), cat.max(axis=0)
        cmid, cspan = 0.5 * (cmin + cmax), np.maximum(cmax - cmin, 1e-4)
        z_min, z_span = float(cmin[2]), max(float(cmax[2] - cmin[2]), 1e-3)
        scale = min((W * 0.86) / float(cspan[0]), (H * 0.86) / float(cspan[1]))
        persp = 0.14 / max(float(np.linalg.norm(cspan)), 1e-3)

        def proj(vc: np.ndarray) -> np.ndarray:
            f = 1.0 / np.maximum(0.35, 1.0 - persp * (vc[:, 2] - cmid[2]))
            return np.stack([(vc[:, 0] - cmid[0]) * scale * f + W * 0.5, H * 0.5 - (vc[:, 1] - cmid[1]) * scale * f, vc[:, 2]], axis=-1)

        L1 = _norm(np.array([-0.55, 0.72, 0.84], dtype=np.float32))
        L2 = _norm(np.array([0.68, -0.25, 0.55], dtype=np.float32))
        H1 = _norm(L1 + np.array([0.0, 0.0, 1.0], dtype=np.float32))
        col_buf = np.zeros((H, W, 3), dtype=np.float32)
        alp_buf = np.zeros((H, W), dtype=np.float32)
        z_buf = np.full((H, W), -1e9, dtype=np.float32)

        def shade(rgb: np.ndarray, nrm: np.ndarray, zval: np.ndarray, sk: float, sh: float) -> np.ndarray:
            nu = np.where(nrm[..., 2:3] < 0.0, -nrm, nrm)
            d1 = np.maximum(0.0, np.sum(nu * L1, axis=-1, keepdims=True))
            d2 = np.maximum(0.0, np.sum(nu * L2, axis=-1, keepdims=True))
            sp_h = np.power(np.maximum(0.0, np.sum(nu * H1, axis=-1, keepdims=True)), sh)
            rim = np.power(np.clip(1.0 - np.abs(nu[..., 2:3]), 0.0, 1.0), 2.5) * 0.22
            ao = 0.78 + 0.22 * np.clip((zval[..., None] - z_min) / z_span, 0.0, 1.0)
            return np.clip(rgb * (0.28 + 0.66 * d1 + 0.20 * d2) * ao + (sk * sp_h + rim * 0.85), 0.0, 1.0)

        def rast_tri(p0, p1, p2, n0, n1, n2, c0, c1, c2, sk, sh, aval, glass):
            x0, x1 = max(0, int(math.floor(min(p0[0], p1[0], p2[0])))), min(W - 1, int(math.ceil(max(p0[0], p1[0], p2[0]))))
            y0, y1 = max(0, int(math.floor(min(p0[1], p1[1], p2[1])))), min(H - 1, int(math.ceil(max(p0[1], p1[1], p2[1]))))
            area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if x1 < x0 or y1 < y0 or abs(area) < 1e-4:
                return
            inv_a = 1.0 / area
            xs, ys = np.arange(x0, x1 + 1, dtype=np.float32)[None, :] + 0.5, np.arange(y0, y1 + 1, dtype=np.float32)[:, None] + 0.5
            w0 = ((p1[0] - xs) * (p2[1] - ys) - (p1[1] - ys) * (p2[0] - xs)) * inv_a
            w1 = ((p2[0] - xs) * (p0[1] - ys) - (p2[1] - ys) * (p0[0] - xs)) * inv_a
            w2 = 1.0 - w0 - w1
            m = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            zv = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
            vis = m & (zv > z_buf[y0:y1 + 1, x0:x1 + 1])
            if not np.any(vis):
                return
            vi, vj = np.where(vis)
            b0, b1, b2 = w0[vi, vj, None], w1[vi, vj, None], w2[vi, vj, None]
            nrm = _norm(b0 * n0 + b1 * n1 + b2 * n2)
            lit = shade(b0 * c0 + b1 * c1 + b2 * c2, nrm, zv[vi, vj], sk, sh)
            py, px = vi + y0, vj + x0
            if not glass:
                z_buf[py, px], col_buf[py, px], alp_buf[py, px] = zv[vi, vj], lit, 1.0
            else:
                ea = np.clip(aval + (1.0 - aval) * 0.48 * np.power(np.clip(1.0 - np.abs(nrm[:, 2]), 0.0, 1.0), 2.1), 0.0, 0.96)
                da = alp_buf[py, px]
                oa = ea + da * (1.0 - ea)
                col_buf[py, px], alp_buf[py, px] = (lit * ea[:, None] + col_buf[py, px] * (da * (1.0 - ea))[:, None]) / np.maximum(oa, 1e-5)[:, None], oa

        for mesh in self.opaque_meshes:
            pts, nc, cols = proj(mesh["v"] @ R.T), _norm(mesh["n"] @ R.T), mesh["c"]
            for i0, i1, i2 in mesh["f"]:
                rast_tri(pts[i0], pts[i1], pts[i2], nc[i0], nc[i1], nc[i2], cols[i0], cols[i1], cols[i2], mesh["spec"], mesh["shine"], 1.0, False)

        for sp in sorted(self.spheres, key=lambda s: float((s["p"] @ R.T)[2])):
            pc = sp["p"] @ R.T
            f = 1.0 / max(0.35, 1.0 - persp * (pc[2] - cmid[2]))
            scx, scy, rp = (pc[0] - cmid[0]) * scale * f + W * 0.5, H * 0.5 - (pc[1] - cmid[1]) * scale * f, sp["r"] * scale * f
            x0, x1 = max(0, int(math.floor(scx - rp - 1))), min(W - 1, int(math.ceil(scx + rp + 1)))
            y0, y1 = max(0, int(math.floor(scy - rp - 1))), min(H - 1, int(math.ceil(scy + rp + 1)))
            if x1 < x0 or y1 < y0 or rp < 0.4:
                continue
            dx, dy = (np.arange(x0, x1 + 1, dtype=np.float32)[None, :] + 0.5 - scx) / rp, (scy - (np.arange(y0, y1 + 1, dtype=np.float32)[:, None] + 0.5)) / rp
            r2 = dx * dx + dy * dy
            nz = np.sqrt(np.maximum(0.0, 1.0 - r2))
            zv = pc[2] + sp["r"] * nz
            vis = (r2 <= 1.0) & (zv > z_buf[y0:y1 + 1, x0:x1 + 1])
            if not np.any(vis):
                continue
            vi, vj = np.where(vis)
            lit = shade(sp["c"][None, :], np.stack([dx[0, vj], dy[vi, 0], nz[vi, vj]], axis=-1), zv[vi, vj], sp["spec"], sp["shine"])
            py, px = vi + y0, vj + x0
            if sp["alpha"] >= 0.99:
                z_buf[py, px], col_buf[py, px], alp_buf[py, px] = zv[vi, vj], lit, 1.0
            else:
                ea, da = sp["alpha"], alp_buf[py, px]
                oa = ea + da * (1.0 - ea)
                col_buf[py, px], alp_buf[py, px] = (lit * ea + col_buf[py, px] * (da * (1.0 - ea))[:, None]) / np.maximum(oa, 1e-5)[:, None], oa

        glass_tris: List[Tuple[float, Any]] = []
        for mesh in self.glass_meshes:
            pts, nc, cols = proj(mesh["v"] @ R.T), _norm(mesh["n"] @ R.T), mesh["c"]
            for i0, i1, i2 in mesh["f"]:
                glass_tris.append((float(pts[i0, 2] + pts[i1, 2] + pts[i2, 2]) / 3.0, (pts[i0], pts[i1], pts[i2], nc[i0], nc[i1], nc[i2], cols[i0], cols[i1], cols[i2], mesh["spec"], mesh["shine"], mesh["alpha"])))
        for _, args in sorted(glass_tris, key=lambda t: t[0]):
            rast_tri(*args, True)

        premul = np.zeros((H, W, 4), dtype=np.uint8)
        premul[:, :, :3] = np.clip(col_buf * alp_buf[:, :, None] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        premul[:, :, 3] = np.clip(alp_buf * 255.0 + 0.5, 0, 255).astype(np.uint8)
        im_hi = Image.fromarray(premul, mode="RGBA")
        if ssaa <= 1:
            return im_hi
        arr = np.asarray(im_hi.resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32)
        a_f = arr[:, :, 3:4] / 255.0
        rgb = np.where(a_f > 1e-3, np.clip(arr[:, :, :3] / np.maximum(a_f, 1e-3), 0.0, 255.0), 0.0)
        return Image.fromarray(np.concatenate([rgb, arr[:, :, 3:4]], axis=-1).astype(np.uint8), mode="RGBA")


def _catmull_rom(pts: np.ndarray, sub: int = 6) -> np.ndarray:
    if len(pts) < 3:
        return pts.copy()
    ext = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    ts = np.linspace(0.0, 1.0, sub, endpoint=False)[:, None]
    t2, t3 = ts * ts, ts * ts * ts
    chunks = [0.5 * ((2 * ext[i + 1]) + (-ext[i] + ext[i + 2]) * ts + (2 * ext[i] - 5 * ext[i + 1] + 4 * ext[i + 2] - ext[i + 3]) * t2 + (-ext[i] + 3 * ext[i + 1] - 3 * ext[i + 2] + ext[i + 3]) * t3) for i in range(len(pts) - 1)]
    chunks.append(pts[-1:])
    return np.vstack(chunks).astype(np.float32)


def _resolve_pdb_text(pdb_source: str, out_path: pathlib.Path) -> Tuple[str, str]:
    src = str(pdb_source or "").strip()
    p = pathlib.Path(src)
    if p.exists() and p.is_file():
        return p.read_text(encoding="utf-8", errors="ignore"), str(p)
    if re.fullmatch(r"[0-9A-Za-z]{4}", src):
        pid = src.upper()
        cdir = out_path.resolve().parent / "_cache" / "pdb"
        cdir.mkdir(parents=True, exist_ok=True)
        cached = cdir / f"{pid}.pdb"
        if cached.exists() and cached.stat().st_size > 200:
            return cached.read_text(encoding="utf-8", errors="ignore"), str(cached)
        req = urllib.request.Request(f"https://files.rcsb.org/download/{pid}.pdb", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            txt = resp.read().decode("utf-8", errors="ignore")
        cached.write_text(txt, encoding="utf-8")
        return txt, str(cached)
    raise FileNotFoundError(f"PDB source not found and not a 4-char PDB ID: {pdb_source!r}")


def _parse_pdb(pdb_text: str, chains_filter: Optional[Sequence[str]] = None) -> Tuple[Dict[str, List[Tuple[int, np.ndarray]]], Dict[Tuple[str, int], str], List[Tuple[str, np.ndarray]]]:
    want = {str(c).strip().upper() for c in chains_filter} if chains_filter else None
    ss_map: Dict[Tuple[str, int], str] = {}
    ca_map: Dict[str, List[Tuple[int, np.ndarray]]] = {}
    ligands: List[Tuple[str, np.ndarray]] = []
    seen_res: set = set()
    for line in pdb_text.splitlines():
        rec = line[:6].strip()
        try:
            if rec == "HELIX" and len(line) >= 38:
                ch = (line[19].strip() or "A").upper()
                for r in range(int(line[21:25]), int(line[33:37]) + 1):
                    ss_map[(ch, r)] = "H"
            elif rec == "SHEET" and len(line) >= 38:
                ch = (line[21].strip() or "A").upper()
                for r in range(int(line[22:26]), int(line[33:37]) + 1):
                    ss_map[(ch, r)] = "E"
            elif rec == "ATOM" and len(line) >= 54 and line[12:16].strip() == "CA":
                ch = (line[21].strip() or "A").upper()
                rseq = int(line[22:26])
                if (not want or ch in want) and (ch, rseq) not in seen_res:
                    seen_res.add((ch, rseq))
                    ca_map.setdefault(ch, []).append((rseq, np.array([float(line[30:38]), float(line[38:46]), float(line[46:54])], dtype=np.float32)))
            elif rec == "HETATM" and len(line) >= 54 and line[17:20].strip().upper() not in {"HOH", "WAT", "DOD", "SO4", "PO4"}:
                ch = (line[21].strip() or "A").upper()
                if not want or ch in want:
                    elem = (line[76:78].strip() if len(line) >= 78 else line[12:14].strip()).upper()
                    ligands.append((elem, np.array([float(line[30:38]), float(line[38:46]), float(line[46:54])], dtype=np.float32)))
        except ValueError as exc:
            LOGGER.debug("Skipping malformed PDB %s line: %s", rec, exc)
    return ca_map, ss_map, ligands


def render_pdb_structure(
    pdb_source: str, out_path: str | pathlib.Path, *, chains: Optional[Sequence[str]] = None,
    style: str = "ribbon_spheres", width: int = 720, height: int = 540,
    azim: float = 38.0, elev: float = 22.0, palette: Optional[Sequence[Any]] = None,
) -> Dict[str, Any]:
    """Render a PDB protein backbone + ligands onto an auto-trimmed transparent RGBA PNG."""
    out_p = pathlib.Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    try:
        pdb_text, resolved_src = _resolve_pdb_text(pdb_source, out_p)
    except (FileNotFoundError, urllib.error.URLError, OSError) as exc:
        LOGGER.warning("PDB fetch/read failed (%s): %s", pdb_source, exc)
        return {"ok": False, "error": str(exc)}
    ca_map, ss_map, ligands = _parse_pdb(pdb_text, [chains] if isinstance(chains, str) else chains)
    total_ca = sum(len(v) for v in ca_map.values())
    if total_ca < 2 and not ligands:
        return {"ok": False, "error": f"No CA backbone or HETATM atoms found in {pdb_source}"}

    pal, scene, st, sub = _resolve_palette(palette), _Scene3D(), str(style or "ribbon_spheres").strip().lower(), 6
    ker = np.array([0.15, 0.22, 0.26, 0.22, 0.15], dtype=np.float32)
    for c_idx, (ch_id, residues) in enumerate(sorted(ca_map.items())):
        base_c = pal[c_idx % len(pal)]
        helix_c = pal[(c_idx + 2) % len(pal)] if len(ca_map) == 1 else base_c
        sheet_c = pal[(c_idx + 1) % len(pal)] if len(ca_map) == 1 else base_c
        segs: List[List[Tuple[int, np.ndarray]]] = [[]]
        for item in residues:
            if segs[-1] and float(np.linalg.norm(item[1] - segs[-1][-1][1])) > 6.5:
                segs.append([])
            segs[-1].append(item)
        for seg in segs:
            pts_raw = np.array([x[1] for x in seg], dtype=np.float32)
            if st == "spheres":
                for rseq, pt in seg:
                    ss = ss_map.get((ch_id, rseq), "C")
                    scene.add_sphere(pt, 1.35, helix_c if ss == "H" else (sheet_c if ss == "E" else base_c), spec=0.55, shine=44.0)
                continue
            if len(pts_raw) < 2:
                scene.add_sphere(pts_raw[0], 1.1, base_c)
                continue
            sp_pts = _catmull_rom(pts_raw, sub=sub)
            n_sp = len(sp_pts)
            rads, asps, cols = np.full(n_sp, 0.48, dtype=np.float32), np.ones(n_sp, dtype=np.float32), np.zeros((n_sp, 3), dtype=np.float32)
            for k in range(n_sp):
                ss = ss_map.get((ch_id, seg[min(len(seg) - 1, k // sub)][0]), "C")
                if ss == "H":
                    rads[k], asps[k], cols[k] = 0.92, 0.42, helix_c
                elif ss == "E":
                    rads[k], asps[k], cols[k] = 0.88, 0.30, sheet_c
                else:
                    cols[k] = base_c
            if n_sp >= 5:
                rads = np.convolve(np.pad(rads, 2, mode="edge"), ker, mode="valid")
                asps = np.convolve(np.pad(asps, 2, mode="edge"), ker, mode="valid")
                for ck in range(3):
                    cols[:, ck] = np.convolve(np.pad(cols[:, ck], 2, mode="edge"), ker, mode="valid")
            scene.add_tube(sp_pts, rads, cols, segs=12, aspect_ratio=asps, spec=0.48, shine=42.0)
            if st == "ribbon_spheres":
                for idx_r in range(0, len(seg), max(1, len(seg) // 12)):
                    ss = ss_map.get((ch_id, seg[idx_r][0]), "C")
                    scene.add_sphere(seg[idx_r][1], 0.72, helix_c if ss == "H" else (sheet_c if ss == "E" else base_c), spec=0.58, shine=50.0)

    lig_cols = {"O": (0.88, 0.45, 0.38), "N": (0.36, 0.56, 0.85), "S": (0.88, 0.76, 0.36), "P": (0.90, 0.56, 0.34)}
    for elem, pt in ligands[:120]:
        scene.add_sphere(pt, 1.05, lig_cols.get(elem[:1], (0.88, 0.53, 0.42)), spec=0.65, shine=58.0)
    img = _auto_trim_rgba(scene.render(width=width, height=height, azim=azim, elev=elev, ssaa=2), pad=8)
    img.save(out_p, format="PNG")
    return {"ok": True, "outPath": str(out_p), "pdbSource": resolved_src, "style": st, "chains": sorted(ca_map.keys()), "caCount": total_ca, "ligandCount": len(ligands), "width": img.width, "height": img.height}


def _build_chip_stack(scene: _Scene3D, pal: List[Tuple[float, float, float]]) -> None:
    c_blue, c_teal, c_coral, c_gold = pal[0], pal[1], pal[2], pal[3 % len(pal)]
    scene.add_box((0.0, 0.0, -0.78), (2.7, 2.7, 0.22), (0.20, 0.27, 0.35), spec=0.32, shine=24.0)
    for gx in (-1.0, -0.5, 0.0, 0.5, 1.0):
        for gy in (-1.0, -0.5, 0.0, 0.5, 1.0):
            if abs(gx) == 1.0 or abs(gy) == 1.0:
                scene.add_sphere((gx, gy, -0.96), 0.09, c_gold, spec=0.72, shine=60.0)
    scene.add_box((0.0, 0.0, -0.44), (2.25, 2.25, 0.26), c_blue, spec=0.52, shine=44.0)
    for vx in (-0.75, -0.25, 0.25, 0.75):
        for vy in (-0.75, -0.25, 0.25, 0.75):
            scene.add_cylinder((vx, vy, -0.32), (vx, vy, 0.34), 0.065, c_gold, segs=12, spec=0.78, shine=68.0)
    scene.add_box((0.0, 0.0, 0.0), (2.45, 2.45, 0.42), (0.62, 0.84, 0.96), alpha=0.40, spec=0.75, shine=72.0)
    scene.add_box((0.0, 0.0, 0.44), (2.05, 2.05, 0.24), c_teal, spec=0.52, shine=46.0)
    scene.add_box((0.0, 0.0, 0.82), (1.72, 1.72, 0.20), (0.80, 0.85, 0.90), spec=0.60, shine=52.0)
    scene.add_box((0.0, 0.0, 0.96), (0.86, 0.86, 0.11), c_coral, spec=0.58, shine=54.0)
    for fx in (-0.66, -0.52, 0.52, 0.66):
        scene.add_box((fx, 0.0, 0.95), (0.06, 1.45, 0.09), (0.62, 0.69, 0.77), spec=0.55, shine=44.0)


def _build_optical_prism(scene: _Scene3D, pal: List[Tuple[float, float, float]]) -> None:
    c_blue, c_teal, c_coral = pal[0], pal[1], pal[2]
    scene.add_cylinder((0.0, 0.0, -1.08), (0.0, 0.0, -0.84), 1.05, (0.76, 0.81, 0.87), segs=28, spec=0.52, shine=44.0)
    scene.add_cylinder((0.0, 0.0, -0.84), (0.0, 0.0, -0.74), 0.88, (0.28, 0.36, 0.46), segs=28, spec=0.45, shine=38.0)
    t_in, t_out = np.linspace(-2.45, -0.08, 44), np.linspace(0.05, 2.45, 42)
    scene.add_tube(np.stack([t_in, 0.26 * np.sin(3.4 * t_in) + 0.34, 0.22 + 0.12 * np.cos(3.4 * t_in)], axis=-1), 0.085, c_coral, segs=10, spec=0.55, shine=48.0)
    scene.add_tube(np.stack([t_in, 0.22 * np.cos(3.0 * t_in) - 0.34, -0.22 + 0.12 * np.sin(3.0 * t_in)], axis=-1), 0.085, c_blue, segs=10, spec=0.55, shine=48.0)
    scene.add_tube(np.stack([t_out, 0.16 * np.sin(4.2 * t_out) + 0.12 * t_out, 0.14 * t_out], axis=-1), 0.11, c_teal, segs=12, spec=0.62, shine=54.0)
    scene.add_tube(np.stack([t_out, -0.28 * t_out, -0.18 * t_out], axis=-1), 0.072, c_blue, segs=10, spec=0.52, shine=44.0)
    scene.add_sphere((0.0, 0.0, 0.0), 0.22, (0.65, 0.92, 0.88), spec=0.75, shine=64.0, alpha=0.65)
    scene.add_cylinder((0.0, 0.0, -0.72), (0.0, 0.0, 0.82), 0.82, (0.76, 0.88, 0.98), segs=8, alpha=0.38, spec=0.84, shine=82.0, flat_sides=True)
    scene.add_cylinder((0.0, 0.0, 0.82), (0.0, 0.0, 0.96), 0.64, (0.86, 0.94, 1.00), segs=8, alpha=0.45, spec=0.86, shine=85.0, flat_sides=True)


def _build_curved_pcb(scene: _Scene3D, pal: List[Tuple[float, float, float]]) -> None:
    c_blue, c_teal, c_coral, c_gold = pal[0], pal[1], pal[2], pal[3 % len(pal)]
    nu, nv, th = 46, 14, 0.065

    def surf(u: np.ndarray, v: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        z = 0.52 * np.sin(u * 1.15) - 0.16 * (u * u) * 0.28
        dz = 0.52 * 1.15 * np.cos(u * 1.15) - 0.16 * 0.56 * u
        return np.stack([u, v, z], axis=-1).astype(np.float32), _norm(np.stack([-dz, np.zeros_like(u), np.ones_like(u)], axis=-1).astype(np.float32))

    uu, vv = np.meshgrid(np.linspace(-2.1, 2.1, nu), np.linspace(-0.78, 0.78, nv), indexing="ij")
    pm, nm = surf(uu, vv)
    pt, pb = pm + th * nm, pm - th * nm
    fg = np.array([tri for i in range(nu - 1) for j in range(nv - 1) for tri in ([i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1], [i * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1])], dtype=np.int32)
    scene.add_mesh(pt.reshape(-1, 3), fg, (0.86, 0.63, 0.34), normals=nm.reshape(-1, 3), spec=0.45, shine=34.0)
    scene.add_mesh(pb.reshape(-1, 3), fg[:, [0, 2, 1]], (0.72, 0.49, 0.24), normals=(-nm).reshape(-1, 3), spec=0.35, shine=28.0)
    # Seal all 4 perimeter side walls of flexible polyimide strip
    for edge_t, edge_b in [(pt[0], pb[0]), (pt[-1], pb[-1]), (pt[:, 0], pb[:, 0]), (pt[:, -1], pb[:, -1])]:
        k = len(edge_t)
        rv = np.vstack([edge_t, edge_b]).astype(np.float32)
        rf = np.array([tri for i in range(k - 1) for tri in ([i, i + 1, k + i + 1], [i, k + i + 1, k + i])], dtype=np.int32)
        scene.add_mesh(rv, rf, (0.78, 0.55, 0.28), spec=0.40, shine=30.0, smooth=False)
    tu = np.linspace(-1.75, 1.75, 110)
    for v_off, amp in [(-0.28, 0.16), (0.28, -0.16)]:
        tp, tn = surf(tu, v_off + amp * np.sin(tu * 8.5))
        scene.add_tube(tp + (th + 0.035) * tn, 0.036, c_gold, segs=8, spec=0.82, shine=70.0)
    for uc, sz, col in [(0.0, (0.48, 0.44, 0.11), (0.18, 0.24, 0.32)), (-0.82, (0.22, 0.16, 0.08), c_blue), (0.82, (0.22, 0.16, 0.08), c_coral)]:
        cp, cn = surf(np.array([uc]), np.array([0.0]))
        n0 = cn[0]
        t0 = _norm(np.cross(np.array([0.0, 1.0, 0.0], dtype=np.float32), n0))
        scene.add_box(cp[0] + (th + sz[2] * 0.5) * n0, sz, col, rot=np.stack([t0, np.cross(n0, t0), n0], axis=1), spec=0.55, shine=48.0)
    for up in (-1.68, 1.68):
        pp, pn = surf(np.array([up]), np.array([0.0]))
        scene.add_cylinder(pp[0] + th * pn[0], pp[0] + (th + 0.07) * pn[0], 0.34, c_teal, segs=20, spec=0.45, shine=36.0)
        scene.add_cylinder(pp[0] + (th + 0.07) * pn[0], pp[0] + (th + 0.10) * pn[0], 0.15, c_gold, segs=16, spec=0.75, shine=62.0)


def _build_sensor_cylinder(scene: _Scene3D, pal: List[Tuple[float, float, float]]) -> None:
    c_blue, c_teal, c_coral, c_gold = pal[0], pal[1], pal[2], pal[3 % len(pal)]
    a0, a1 = math.radians(88), math.radians(355)
    scene.add_cylinder((0.0, 0.0, -1.08), (0.0, 0.0, 0.96), 1.02, (0.78, 0.83, 0.89), segs=30, inner_r=0.80, arc_start=a0, arc_end=a1, spec=0.58, shine=50.0)
    scene.add_cylinder((0.0, 0.0, -1.28), (0.0, 0.0, -1.08), 1.06, (0.30, 0.38, 0.48), segs=32, spec=0.45, shine=38.0)
    scene.add_cylinder((0.0, 0.0, -1.06), (0.0, 0.0, -0.88), 0.62, c_gold, segs=28, inner_r=0.22, spec=0.78, shine=66.0)
    scene.add_cylinder((0.0, 0.0, 0.96), (0.0, 0.0, 1.18), 1.12, (0.28, 0.37, 0.48), segs=30, inner_r=0.76, arc_start=a0, arc_end=a1, spec=0.52, shine=44.0)
    scene.add_cylinder((0.0, 0.0, -0.88), (0.0, 0.0, 0.96), 0.16, c_teal, segs=18, spec=0.65, shine=56.0)
    scene.add_sphere((0.0, 0.0, 0.04), 0.26, c_coral, spec=0.68, shine=58.0)
    for zl, col in [(-0.42, c_blue), (0.48, (0.64, 0.88, 0.96))]:
        scene.add_cylinder((0.0, 0.0, zl - 0.09), (0.0, 0.0, zl + 0.09), 0.74, col, segs=28, alpha=0.46, spec=0.82, shine=76.0)


def _build_scaffold_lattice(scene: _Scene3D, pal: List[Tuple[float, float, float]]) -> None:
    c_blue, c_teal, c_coral = pal[0], pal[1], pal[2]
    nodes = [(x, y, z) for x in (-0.95, 0.0, 0.95) for y in (-0.95, 0.0, 0.95) for z in (-0.95, 0.0, 0.95)]
    for x, y, z in nodes:
        t = (z + 0.95) / 1.9
        scene.add_sphere((x, y, z), 0.18, tuple(c_blue[k] * (1.0 - t) + c_teal[k] * t for k in range(3)), spec=0.52, shine=44.0)  # type: ignore[arg-type]
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            d = math.dist(a, b)
            if abs(d - 0.95) < 0.05:
                t = max(0.0, min(1.0, ((a[2] + b[2]) * 0.5 + 0.95) / 1.9))
                scene.add_cylinder(a, b, 0.115, tuple(c_blue[k] * (1.0 - t) + c_teal[k] * t for k in range(3)), segs=12, spec=0.48, shine=40.0, caps=False)  # type: ignore[arg-type]
            elif abs(d - 0.95 * math.sqrt(2.0)) < 0.06 and ((int(round(a[0] + a[1] + a[2])) % 2) == 0):
                scene.add_cylinder(a, b, 0.068, (0.58, 0.78, 0.84), segs=8, spec=0.44, shine=36.0, caps=False)
    for px, py, pz in [(-0.48, 0.48, 0.48), (0.48, -0.48, 0.48), (0.48, 0.48, -0.48), (-0.48, -0.48, -0.48), (0.0, 0.48, 0.48)]:
        scene.add_sphere((px, py, pz), 0.21, c_coral, spec=0.62, shine=54.0)


def _load_obj_mesh(scene: _Scene3D, obj_path: str, pal: List[Tuple[float, float, float]]) -> None:
    p = pathlib.Path(obj_path)
    if not obj_path or not p.exists():
        raise FileNotFoundError(f"OBJ mesh file not found: {obj_path!r}")
    verts, faces = [], []
    for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = raw.strip().split()
        if not parts or parts[0].startswith("#"):
            continue
        if parts[0] == "v" and len(parts) >= 4:
            verts.append([float(parts[1]), float(parts[2]), float(parts[3])])
        elif parts[0] == "f" and len(parts) >= 4:
            idxs = [int(t.split("/")[0]) - 1 if int(t.split("/")[0]) > 0 else len(verts) + int(t.split("/")[0]) for t in parts[1:]]
            faces.extend([idxs[0], idxs[k], idxs[k + 1]] for k in range(1, len(idxs) - 1))
    if not verts or not faces:
        raise ValueError(f"OBJ mesh contains no valid vertices/faces: {obj_path}")
    v = np.asarray(verts, dtype=np.float32)
    v -= 0.5 * (v.min(axis=0) + v.max(axis=0))
    scene.add_mesh(v, np.asarray(faces, dtype=np.int32), pal[0], spec=0.48, shine=42.0, smooth=len(faces) > 60)


def render_3d_parametric_part(
    preset: str, out_path: str | pathlib.Path, *, width: int = 720, height: int = 540,
    azim: float = 35.0, elev: float = 24.0, palette: Optional[Sequence[Any]] = None, obj_path: str = "",
) -> Dict[str, Any]:
    """Render a 2x-SSAA Phong-shaded transparent RGBA PNG for a 3D scientific part or local .obj mesh."""
    out_p = pathlib.Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    key, pal, scene = str(preset or "").strip().lower(), _resolve_palette(palette), _Scene3D()
    builders = {"chip_stack": _build_chip_stack, "optical_prism": _build_optical_prism, "curved_pcb": _build_curved_pcb, "sensor_cylinder": _build_sensor_cylinder, "scaffold_lattice": _build_scaffold_lattice}
    try:
        if key == "obj_mesh":
            _load_obj_mesh(scene, obj_path, pal)
        elif key in builders:
            builders[key](scene, pal)
        else:
            return {"ok": False, "error": f"Unknown 3D preset {preset!r}. Valid: {sorted(list(builders) + ['obj_mesh'])}"}
    except (FileNotFoundError, ValueError, OSError) as exc:
        LOGGER.warning("3D part build failed (%s): %s", preset, exc)
        return {"ok": False, "error": str(exc)}
    img = _auto_trim_rgba(scene.render(width=width, height=height, azim=azim, elev=elev, ssaa=2), pad=8)
    img.save(out_p, format="PNG")
    return {"ok": True, "outPath": str(out_p), "preset": key, "width": img.width, "height": img.height, "azim": float(azim), "elev": float(elev)}


__all__ = ["render_pdb_structure", "render_3d_parametric_part", "DEFAULT_PALETTE"]
