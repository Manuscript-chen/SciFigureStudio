"""Parametric Scientific Geometry, Precision Optics & Editable Path Primitives (Task E1/E4).

Provides exact trigonometric optical ray-tracing (normal perpendicularity and law of reflection
theta_i == theta_r), CAD mirror cross-sections, focal axes, dimension lines, constraint boundary
annotations, and multi-point editable smooth/polygon paths as 100% native editable scene items.
"""
from __future__ import annotations

import math
import uuid
from typing import Any, Dict, List, Optional, Tuple


OPTICS_SHAPE_TYPES = {
    "opt_reflection",
    "opt_mirror",
    "opt_optical_axis",
    "opt_ray_beam",
    "opt_lens",
    "geo_angle_arc",
    "geo_normal_line",
    "geo_dimension",
    "geo_constraint",
    "geo_editable_path",
}

_KIND_ALIAS = {
    "reflection": "opt_reflection",
    "ray_reflection": "opt_reflection",
    "incident_reflected": "opt_reflection",
    "mirror": "opt_mirror",
    "heliostat": "opt_mirror",
    "optical_axis": "opt_optical_axis",
    "focus": "opt_optical_axis",
    "focal_axis": "opt_optical_axis",
    "ray_beam": "opt_ray_beam",
    "beam": "opt_ray_beam",
    "ray": "opt_ray_beam",
    "lens": "opt_lens",
    "angle": "geo_angle_arc",
    "angle_arc": "geo_angle_arc",
    "normal": "geo_normal_line",
    "normal_line": "geo_normal_line",
    "dimension": "geo_dimension",
    "dimension_line": "geo_dimension",
    "constraint": "geo_constraint",
    "constraint_line": "geo_constraint",
    "path": "geo_editable_path",
    "curve": "geo_editable_path",
    "editable_path": "geo_editable_path",
}


def solve_reflection_ray(
    origin: Tuple[float, float],
    incident_from_deg: float,
    surface_tilt_deg: float,
    ray_length: float = 120.0,
) -> Dict[str, Any]:
    """Solve exact 2D geometric reflection on a tilted mirror surface.

    Conventions (SVG coordinates: +X right, +Y down):
    - `surface_tilt_deg`: tangent angle of mirror surface in degrees (0 = horizontal).
    - `incident_from_deg`: angle FROM the reflection origin toward the light source (e.g. -135 = upper-left).
    - Surface normal `n` is chosen on the same side of the mirror as the light source (`dot(n, u_src) >= 0`).
    - Reflected direction `u_ref = 2 * dot(u_src, n) * n - u_src` guarantees exact `theta_i == theta_r`
      and `dot(n, t) == 0`.
    """
    ox, oy = float(origin[0]), float(origin[1])
    t_rad = math.radians(float(surface_tilt_deg))
    tx, ty = math.cos(t_rad), math.sin(t_rad)
    # Candidate upward normal perpendicular to tangent
    nx, ny = -ty, tx
    src_rad = math.radians(float(incident_from_deg))
    sx, sy = math.cos(src_rad), math.sin(src_rad)
    if sx * nx + sy * ny < 0:
        nx, ny = -nx, -ny

    dot_sn = max(-1.0, min(1.0, sx * nx + sy * ny))
    rx = 2.0 * dot_sn * nx - sx
    ry = 2.0 * dot_sn * ny - sy
    r_norm = math.hypot(rx, ry) or 1.0
    rx, ry = rx / r_norm, ry / r_norm

    theta_i = math.degrees(math.acos(max(-1.0, min(1.0, sx * nx + sy * ny))))
    theta_r = math.degrees(math.acos(max(-1.0, min(1.0, rx * nx + ry * ny))))
    L = max(20.0, float(ray_length))
    return {
        "origin": [round(ox, 2), round(oy, 2)],
        "tangent": [round(tx, 6), round(ty, 6)],
        "normal": [round(nx, 6), round(ny, 6)],
        "incidentFrom": [round(sx, 6), round(sy, 6)],
        "reflectedTo": [round(rx, 6), round(ry, 6)],
        "sourcePoint": [round(ox + sx * L, 2), round(oy + sy * L, 2)],
        "normalPoint": [round(ox + nx * (L * 0.78), 2), round(oy + ny * (L * 0.78), 2)],
        "reflectedPoint": [round(ox + rx * L, 2), round(oy + ry * L, 2)],
        "thetaIncidentDeg": round(theta_i, 4),
        "thetaReflectedDeg": round(theta_r, 4),
        "orthogonalityErr": round(abs(nx * tx + ny * ty), 9),
        "angleErr": round(abs(theta_i - theta_r), 9),
    }


def _resolve_shape_type(raw_kind: str) -> str:
    k = str(raw_kind or "").strip().lower()
    if k in OPTICS_SHAPE_TYPES:
        return k
    return _KIND_ALIAS.get(k, "opt_reflection")


def build_optics_item(op: Dict[str, Any]) -> Dict[str, Any]:
    """Create a native editable scene item for any optics/geometry/path primitive."""
    shape_type = _resolve_shape_type(op.get("kind") or op.get("primitive") or op.get("shape") or "opt_reflection")
    nid = str(op.get("id") or f"add_opt_{uuid.uuid4().hex[:7]}")
    x = round(float(op.get("x", 160)), 1)
    y = round(float(op.get("y", 140)), 1)
    w = round(max(24.0, float(op.get("w", 240 if shape_type == "opt_reflection" else 160))), 1)
    h = round(max(20.0, float(op.get("h", 170 if shape_type == "opt_reflection" else 90))), 1)

    params: Dict[str, Any] = dict(op.get("params") or op.get("opt_params") or {})
    # Lift convenient flat parameters into optParams
    flat_keys = (
        "tiltDeg", "tilt_deg", "incidentDeg", "incident_deg", "beamWidth", "beam_width",
        "showNormal", "show_normal", "showRightAngle", "show_right_angle",
        "showEqualAngles", "show_equal_angles", "mirrorKind", "mirror_kind",
        "curvature", "showHatching", "show_hatching", "showPedestal", "show_pedestal",
        "focalRatio", "focal_ratio", "startDeg", "start_deg", "endDeg", "end_deg",
        "sweepDeg", "sweep_deg", "rightAngle", "right_angle",
        "labelIncident", "labelReflected", "labelNormal", "labelAngle", "labelDim",
        "labelConstraint", "hatchSide", "hatch_side", "smooth", "closed", "points",
        "mirrorColor", "incidentColor", "reflectedColor", "normalColor", "lensKind",
    )
    camel_map = {
        "tilt_deg": "tiltDeg", "incident_deg": "incidentDeg", "beam_width": "beamWidth",
        "show_normal": "showNormal", "show_right_angle": "showRightAngle",
        "show_equal_angles": "showEqualAngles", "mirror_kind": "mirrorKind",
        "show_hatching": "showHatching", "show_pedestal": "showPedestal",
        "focal_ratio": "focalRatio", "start_deg": "startDeg", "end_deg": "endDeg",
        "sweep_deg": "sweepDeg", "right_angle": "rightAngle", "hatch_side": "hatchSide",
    }
    for fk in flat_keys:
        if fk in op and op[fk] is not None:
            params[camel_map.get(fk, fk)] = op[fk]

    # For editable paths, normalize absolute points into relative bounding box [x,y,w,h] if points given
    if shape_type == "geo_editable_path" and isinstance(params.get("points"), list) and len(params["points"]) >= 2:
        pts = [[float(p[0]), float(p[1])] for p in params["points"] if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) >= 2 and not params.get("normalized"):
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            span_x = max(16.0, max_x - min_x)
            span_y = max(16.0, max_y - min_y)
            x = round(min_x, 1)
            y = round(min_y, 1)
            w = round(span_x, 1)
            h = round(span_y, 1)
            params["points"] = [[round((px - min_x) / span_x, 4), round((py - min_y) / span_y, 4)] for px, py in pts]
            params["normalized"] = True

    # Attach exact trigonometric solution metadata for reflection primitives
    solved = None
    if shape_type == "opt_reflection":
        tilt = float(params.get("tiltDeg", -18.0))
        inc = float(params.get("incidentDeg", -132.0))
        solved = solve_reflection_ray((x + w * 0.5, y + h * 0.72), inc, tilt, min(w, h) * 0.55)
        params.setdefault("tiltDeg", tilt)
        params.setdefault("incidentDeg", inc)
        params["solved"] = solved

    label_default = {
        "opt_reflection": "光学反射光路",
        "opt_mirror": "光学镜面",
        "opt_optical_axis": "光轴与焦点",
        "opt_ray_beam": "平行光束",
        "opt_lens": "光学透镜",
        "geo_angle_arc": "角度标注",
        "geo_normal_line": "法线与垂直标",
        "geo_dimension": "工程尺寸线",
        "geo_constraint": "约束边界",
        "geo_editable_path": "可编辑曲线路径",
    }.get(shape_type, "科学几何")

    return {
        "id": nid,
        "isAdded": True,
        "addType": "shape",
        "kind": "module",
        "shapeType": shape_type,
        "label": str(op.get("label") or label_default)[:28],
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "rx": float(op.get("rx", 0)),
        "rotate": float(op.get("rotate", 0)),
        "fillMode": str(op.get("fill_mode") or ("solid" if shape_type in ("opt_mirror", "opt_lens", "opt_ray_beam", "geo_constraint") else "none")),
        "fillHex": str(op.get("fill") or "#3b82f6"),
        "fillOpacity": float(op.get("fill_opacity", 0.22)),
        "strokeMode": str(op.get("stroke_mode") or "solid"),
        "strokeHex": str(op.get("stroke") or "#1e3a5f"),
        "strokeWidth": float(op.get("stroke_width", 1.5)),
        "strokeDash": str(op.get("dash") or "none"),
        "startMarker": str(op.get("start_marker") or "none"),
        "endMarker": str(op.get("end_marker") or ("arrow" if shape_type in ("opt_ray_beam", "geo_editable_path") else "none")),
        "innerText": str(op.get("text") or op.get("inner_text") or ""),
        "text": str(op.get("text") or op.get("inner_text") or ""),
        "fontSize": float(op.get("font_size", 11.5)),
        "fontFamily": str(op.get("font_family") or "Times New Roman, Noto Sans SC, serif"),
        "textColor": str(op.get("text_color") or "#0f172a"),
        "optParams": params,
        "zOffset": int(op.get("z_offset", 20)),
        "locked": False,
    }


def apply_optics_op(sc: Dict[str, Any], op: Dict[str, Any]) -> Dict[str, Any]:
    """Execute add_optics / add_geometry / add_editable_path op on a scene."""
    act = str(op.get("op") or "").strip().lower()
    op_copy = dict(op)
    if act == "add_editable_path":
        op_copy["kind"] = "geo_editable_path"
    item = build_optics_item(op_copy)
    sc.setdefault("addedItems", []).append(item)
    res: Dict[str, Any] = {"ok": True, "id": item["id"], "shapeType": item["shapeType"]}
    if item.get("optParams", {}).get("solved"):
        res["opticsSolved"] = item["optParams"]["solved"]
    return res
