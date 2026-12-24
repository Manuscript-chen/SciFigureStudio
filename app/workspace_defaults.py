"""Single-owner writable app data directory, portable default workspace seeding & CLI discovery."""
from __future__ import annotations

import os
import pathlib
import shutil

STARTER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540">
  <g id="plate_top">
    <rect x="44" y="38" width="812" height="122" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.3"/>
    <text x="68" y="68" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="14" font-weight="700" fill="#1e3a5f">感知与数据采集层</text>
  </g>
  <g id="node_sensor_a">
    <rect x="82" y="84" width="210" height="56" rx="8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/>
    <text x="187" y="117" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="600" fill="#0f172a">多模态信号输入模块</text>
  </g>
  <g id="node_sensor_b">
    <rect x="345" y="84" width="210" height="56" rx="8" fill="#ecfdf5" stroke="#0f766e" stroke-width="1.4"/>
    <text x="450" y="117" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="600" fill="#0f172a">时空特征对齐与去噪</text>
  </g>
  <g id="node_sensor_c">
    <rect x="608" y="84" width="210" height="56" rx="8" fill="#fff7ed" stroke="#c85a32" stroke-width="1.4"/>
    <text x="713" y="117" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="600" fill="#0f172a">结构化证据编码输出</text>
  </g>
  <g id="plate_mid">
    <rect x="44" y="196" width="812" height="132" rx="10" fill="#ffffff" stroke="#94a3b8" stroke-width="1.3" stroke-dasharray="6 4"/>
    <text x="68" y="226" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="14" font-weight="700" fill="#0f766e">核心推理与协同控制层</text>
  </g>
  <g id="node_core_a">
    <rect x="112" y="246" width="286" height="62" rx="8" fill="#f0fdf9" stroke="#0f766e" stroke-width="1.5"/>
    <text x="255" y="282" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13.5" font-weight="600" fill="#0f172a">双轨知识检索与约束校验</text>
  </g>
  <g id="node_core_b">
    <rect x="502" y="246" width="286" height="62" rx="8" fill="#eff6ff" stroke="#1e3a5f" stroke-width="1.5"/>
    <text x="645" y="282" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13.5" font-weight="600" fill="#0f172a">自适应策略生成与可解释输出</text>
  </g>
  <g id="plate_bot">
    <rect x="44" y="366" width="812" height="128" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.3"/>
    <text x="68" y="396" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="14" font-weight="700" fill="#334155">实验评估与出版交付层</text>
  </g>
  <g id="node_eval_a">
    <rect x="130" y="416" width="248" height="54" rx="8" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>
    <text x="254" y="448" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="600" fill="#0f172a">消融实验与显著性检验</text>
  </g>
  <g id="node_eval_b">
    <rect x="522" y="416" width="248" height="54" rx="8" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>
    <text x="646" y="448" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="600" fill="#0f172a">600 DPI 顶刊彩灰稿与原生 PPTX</text>
  </g>
</svg>
"""


def resolve_app_data_dir(app_root: pathlib.Path) -> pathlib.Path:
    env_data = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
    if env_data:
        p = pathlib.Path(env_data)
        p.mkdir(parents=True, exist_ok=True)
        return p
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        p = pathlib.Path(local_app) / "SciFigureStudio"
        p.mkdir(parents=True, exist_ok=True)
        return p
    return app_root


def resolve_profile_dir(app_root: pathlib.Path) -> pathlib.Path:
    env_data = os.environ.get("SCIFIGURE_DATA_DIR", "").strip()
    base = pathlib.Path(env_data) if env_data else app_root
    prof = base / ".app_profile"
    prof.mkdir(parents=True, exist_ok=True)
    return prof


def resolve_default_project(app_root: pathlib.Path) -> pathlib.Path:
    env_proj = os.environ.get("SCIFIGURE_PROJECT_DIR", "").strip()
    if env_proj and pathlib.Path(env_proj).exists():
        return pathlib.Path(env_proj)
    # Use local sibling workspace if user already has one, otherwise seed starter workspace in user data dir
    ws = resolve_app_data_dir(app_root) / "workspace"
    ed = ws / "editable"
    ed.mkdir(parents=True, exist_ok=True)
    (ws / "drafts").mkdir(parents=True, exist_ok=True)
    if not list(ed.glob("*.svg")):
        (ed / "fig1_starter_architecture.svg").write_text(STARTER_SVG, encoding="utf-8")
    return ws


def find_local_agy_bin() -> str:
    found = shutil.which("agy")
    if found:
        return found
    candidate = pathlib.Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
    return str(candidate) if candidate.exists() else ""
