"""Single-owner writable app data directory, portable default workspace seeding & CLI discovery."""
from __future__ import annotations

import os
import pathlib
import shutil

_LEGACY_STARTER_MARKER = "600 DPI 顶刊彩灰稿与原生 PPTX"

STARTER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540">
  <defs>
    <marker id="st_arr_navy" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
      <path d="M1,1.5 L9,5 L1,8.5 L3,5 Z" fill="#1F3C63"/>
    </marker>
    <marker id="st_arr_teal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
      <path d="M1,1.5 L9,5 L1,8.5 L3,5 Z" fill="#2D7268"/>
    </marker>
    <marker id="st_arr_warm" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
      <path d="M1,1.5 L9,5 L1,8.5 L3,5 Z" fill="#B85D3B"/>
    </marker>
  </defs>

  <!-- Editorial Header -->
  <g id="title_header">
    <text x="44" y="42" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="17" font-weight="700" fill="#1C2026">多模态感知与可验证推理总体架构</text>
    <text x="44" y="61" font-family="IBM Plex Sans, Arial, sans-serif" font-size="11" fill="#636B78">Multimodal Perception, Dual-Track Verification &amp; Closed-Loop Delivery</text>
    <line x1="44" y1="73" x2="856" y2="73" stroke="#D8DDE6" stroke-width="1"/>
  </g>

  <!-- Stage 1: Calm Paper Zone (Frameless Editorial Band) -->
  <g id="zone_acquire">
    <rect x="44" y="96" width="224" height="356" rx="6" fill="#F6F8FA" stroke="none"/>
    <text x="60" y="122" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="700" fill="#1F3C63">01  端侧多源采集</text>
    <text x="60" y="138" font-family="IBM Plex Sans, Arial, sans-serif" font-size="10" fill="#6B7686">Synchronous Acquisition</text>
  </g>

  <g id="node_signal_wave">
    <rect x="60" y="156" width="192" height="114" rx="5" fill="#FFFFFF" stroke="#CFD7E2" stroke-width="1"/>
    <text x="74" y="177" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="600" fill="#1C2026">时序信号采样</text>
    <path d="M74,234 L238,234" stroke="#E2E7EE" stroke-width="0.9"/>
    <path d="M74,216 C86,194 98,196 110,218 C122,240 134,242 146,214 C158,186 172,188 184,218 C196,244 210,236 222,208 L236,214" fill="none" stroke="#1F3C63" stroke-width="1.7" stroke-linecap="round"/>
    <rect x="140" y="190" width="46" height="54" rx="2" fill="#1F3C63" fill-opacity="0.09" stroke="#1F3C63" stroke-width="0.8" stroke-dasharray="3 2"/>
    <text x="163" y="256" text-anchor="middle" font-family="IBM Plex Sans, Arial, sans-serif" font-size="9.5" fill="#4A6F94">ROI 门控窗口</text>
  </g>

  <g id="node_feature_embed">
    <rect x="60" y="294" width="192" height="138" rx="5" fill="#FFFFFF" stroke="#CFD7E2" stroke-width="1"/>
    <text x="74" y="316" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="600" fill="#1C2026">时空特征对齐</text>
    <text x="74" y="334" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#57606F">降噪滤波 · 尺度归一化</text>
    <g transform="translate(82,350)">
      <polygon points="10,4 50,4 42,18 2,18" fill="#E8EFF6" stroke="#1F3C63" stroke-width="1"/>
      <polygon points="10,18 50,18 42,32 2,32" fill="#CFDDEC" stroke="#1F3C63" stroke-width="1"/>
      <polygon points="10,32 50,32 42,46 2,46" fill="#B2C9DF" stroke="#1F3C63" stroke-width="1"/>
      <line x1="58" y1="25" x2="88" y2="25" stroke="#6B7686" stroke-width="1.2" marker-end="url(#st_arr_navy)"/>
      <rect x="96" y="8" width="48" height="34" rx="3" fill="#F4F6F9" stroke="#4A6F94" stroke-width="1"/>
      <text x="120" y="29" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="10" font-weight="600" fill="#1F3C63">Z ∈ R^d</text>
    </g>
  </g>

  <!-- Stage 2: Core Reasoning Zone -->
  <g id="zone_core">
    <rect x="304" y="96" width="292" height="356" rx="6" fill="#F5F8F7" stroke="none"/>
    <text x="320" y="122" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="700" fill="#2D7268">02  双轨核验与协同推理</text>
    <text x="320" y="138" font-family="IBM Plex Sans, Arial, sans-serif" font-size="10" fill="#6B7686">Dual-Track Verification Core</text>
  </g>

  <g id="node_track_a">
    <rect x="320" y="156" width="260" height="86" rx="5" fill="#FFFFFF" stroke="#9BC2BA" stroke-width="1.15"/>
    <text x="336" y="179" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12.5" font-weight="700" fill="#1C2026">事实证据轨 · 确定性检索</text>
    <text x="336" y="199" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#57606F">时间戳索引 · 可追溯证据片段</text>
    <line x1="336" y1="216" x2="564" y2="216" stroke="#E8F0EE" stroke-width="1"/>
    <text x="336" y="232" font-family="IBM Plex Mono, monospace" font-size="9.5" fill="#2D7268">t_o ≤ t_r  |  zero-hallucination gate</text>
  </g>

  <g id="node_track_b">
    <rect x="320" y="266" width="260" height="86" rx="5" fill="#FFFFFF" stroke="#BAC7D6" stroke-width="1.15"/>
    <text x="336" y="289" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12.5" font-weight="700" fill="#1C2026">约束偏好轨 · 隔离存储</text>
    <text x="336" y="309" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#57606F">策略门控 · 上下文不交叉污染</text>
    <line x1="336" y1="326" x2="564" y2="326" stroke="#EAEFF4" stroke-width="1"/>
    <text x="336" y="342" font-family="IBM Plex Mono, monospace" font-size="9.5" fill="#4A6F94">strict slot isolation &amp; policy audit</text>
  </g>

  <g id="node_gate_check">
    <rect x="320" y="376" width="260" height="56" rx="5" fill="#EDF5F3" stroke="#2D7268" stroke-width="1.2"/>
    <text x="450" y="401" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="700" fill="#1E524B">前置一致性门控校验</text>
    <text x="450" y="420" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10" fill="#466862">有据放行 · 冲突回退 · 留痕审计</text>
  </g>

  <!-- Stage 3: Evaluation & Delivery Zone -->
  <g id="zone_eval">
    <rect x="632" y="96" width="224" height="356" rx="6" fill="#FAF7F4" stroke="none"/>
    <text x="648" y="122" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="13" font-weight="700" fill="#A84F32">03  闭环评估与交付</text>
    <text x="648" y="138" font-family="IBM Plex Sans, Arial, sans-serif" font-size="10" fill="#7B6F68">Validation &amp; Publication</text>
  </g>

  <g id="node_metrics_mini">
    <rect x="648" y="156" width="192" height="126" rx="5" fill="#FFFFFF" stroke="#DDD4CC" stroke-width="1"/>
    <text x="662" y="177" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="600" fill="#1C2026">消融与稳健性验证</text>
    <g transform="translate(664,192)">
      <line x1="0" y1="68" x2="156" y2="68" stroke="#8A94A3" stroke-width="1"/>
      <line x1="0" y1="6" x2="0" y2="68" stroke="#8A94A3" stroke-width="1"/>
      <rect x="16" y="38" width="24" height="30" rx="2" fill="#CBD4DF"/>
      <rect x="62" y="24" width="24" height="44" rx="2" fill="#5A829E"/>
      <rect x="108" y="10" width="24" height="58" rx="2" fill="#2D7268"/>
      <text x="28" y="80" text-anchor="middle" font-family="Noto Sans SC, sans-serif" font-size="9" fill="#636B78">基线</text>
      <text x="74" y="80" text-anchor="middle" font-family="Noto Sans SC, sans-serif" font-size="9" fill="#636B78">单轨</text>
      <text x="120" y="80" text-anchor="middle" font-family="Noto Sans SC, sans-serif" font-size="9" font-weight="600" fill="#1E524B">本文</text>
    </g>
  </g>

  <g id="node_output_pub">
    <rect x="648" y="306" width="192" height="126" rx="5" fill="#FFFFFF" stroke="#DDD4CC" stroke-width="1"/>
    <text x="662" y="328" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="600" fill="#1C2026">出版级多端交付</text>
    <text x="662" y="352" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#464D58">•  600 DPI 彩稿 / 灰阶稿</text>
    <text x="662" y="374" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#464D58">•  纯净矢量 SVG 与 EPS</text>
    <text x="662" y="396" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" fill="#464D58">•  原生可拆改 PPTX 图元</text>
  </g>

  <!-- Clean Orthogonal Connectors in Whitespace Corridors (Zero Crossing) -->
  <g id="conn_s1_to_s2_top">
    <path d="M252,200 L314,200" fill="none" stroke="#1F3C63" stroke-width="1.5" marker-end="url(#st_arr_navy)"/>
  </g>
  <g id="conn_s1_to_s2_bot">
    <path d="M252,310 L314,310" fill="none" stroke="#1F3C63" stroke-width="1.5" marker-end="url(#st_arr_navy)"/>
  </g>
  <g id="conn_track_to_gate">
    <path d="M450,352 L450,372" fill="none" stroke="#2D7268" stroke-width="1.5" marker-end="url(#st_arr_teal)"/>
  </g>
  <g id="conn_s2_to_s3_top">
    <path d="M580,218 L642,218" fill="none" stroke="#2D7268" stroke-width="1.5" marker-end="url(#st_arr_teal)"/>
  </g>
  <g id="conn_s2_to_s3_bot">
    <path d="M580,404 L614,404 L614,368 L642,368" fill="none" stroke="#2D7268" stroke-width="1.5" marker-end="url(#st_arr_teal)"/>
  </g>
  <!-- Outer Bottom Corridor Feedback Loop (Zero Crossing) -->
  <g id="conn_feedback_loop">
    <path d="M744,432 L744,484 L156,484 L156,436" fill="none" stroke="#B85D3B" stroke-width="1.4" stroke-dasharray="5 3" marker-end="url(#st_arr_warm)"/>
    <rect x="378" y="473" width="144" height="22" rx="4" fill="#FFFFFF"/>
    <text x="450" y="488" text-anchor="middle" font-family="Noto Sans SC, Microsoft YaHei, sans-serif" font-size="10.5" font-weight="600" fill="#A84F32">异常样本闭环反馈修订</text>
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
    ws = resolve_app_data_dir(app_root) / "workspace"
    ed = ws / "editable"
    ed.mkdir(parents=True, exist_ok=True)
    (ws / "drafts").mkdir(parents=True, exist_ok=True)
    starter_path = ed / "fig1_starter_architecture.svg"
    if not list(ed.glob("*.svg")):
        starter_path.write_text(STARTER_SVG, encoding="utf-8")
    elif starter_path.exists():
        # Refresh untouched legacy wireframe starter automatically without touching user figures
        try:
            if _LEGACY_STARTER_MARKER in starter_path.read_text(encoding="utf-8"):
                starter_path.write_text(STARTER_SVG, encoding="utf-8")
        except OSError:
            return ws
    return ws


def find_local_agy_bin() -> str:
    found = shutil.which("agy")
    if found:
        return found
    candidate = pathlib.Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
    return str(candidate) if candidate.exists() else ""
