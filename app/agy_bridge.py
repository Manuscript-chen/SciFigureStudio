"""Antigravity (`agy`) model/effort preference store, live model discovery, and per-figure session tracking."""
from __future__ import annotations

import logging
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from learning_memory import get_memory_dir
from storage_guard import atomic_write_json, load_json_checked

LOGGER = logging.getLogger("scifigure.agy_bridge")

SAFE_MODEL_RE = re.compile(r"^[a-zA-Z0-9._:/\-]{0,80}$")
SAFE_CID_RE = re.compile(r"^[a-zA-Z0-9._\-]{4,120}$")
VALID_EFFORTS = ("", "none", "low", "medium", "high", "xhigh", "max")
MODELS_TTL_SEC = 600.0

EFFORT_OPTIONS: List[Dict[str, str]] = [
    {"value": "", "label": "自动（随模型默认）"},
    {"value": "low", "label": "低 · 快速响应"},
    {"value": "medium", "label": "中 · 均衡推理"},
    {"value": "high", "label": "高 · 深度规划"},
    {"value": "xhigh", "label": "极高 · 复杂重构"},
    {"value": "max", "label": "最高 · 极限思考"},
    {"value": "none", "label": "关闭思考"},
]

FALLBACK_MODELS: List[Dict[str, str]] = [
    {"id": "", "label": "跟随默认"},
    {"id": "gemini-4-neon-high", "label": "Gemini Neon (High)"},
    {"id": "gemini-4-neon-xhigh", "label": "Gemini Neon (XHigh)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini Neon (Medium)"},
    {"id": "gemini-4-neon-low", "label": "Gemini Neon (Low)"},
    {"id": "gemini-4-carbon-high", "label": "Gemini Carbon (High)"},
    {"id": "gemini-4-carbon-medium", "label": "Gemini Carbon (Medium)"},
    {"id": "gemini-helium-high", "label": "Gemini Helium (High)"},
    {"id": "gemini-4-hydrogen-high", "label": "Gemini Hydrogen (High)"},
    {"id": "gemini-pro-orchestrator-neon", "label": "Orchestrator (Neon)"},
    {"id": "gemini-pro-orchestrator-carbon", "label": "Orchestrator (Carbon)"},
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    {"id": "claude-opus-5-5-medium", "label": "Claude Opus 5.5 (Medium)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High)"},
    {"id": "claude-sonnet-5-5-medium", "label": "Claude Sonnet 5.5 (Medium)"},
]

_TIER_ID_RE = re.compile(r"^(.*)-(low|medium|high|xhigh|max)$", re.I)
_TIER_LBL_RE = re.compile(r"\s*\((?:High|Medium|Low|XHigh|Max)\)\s*$", re.I)


def normalize_model_family_id(model_id: str) -> str:
    s = str(model_id or "").strip()
    if not s:
        return ""
    m = _TIER_ID_RE.match(s)
    return m.group(1) if m else s


def clean_model_family_label(label: str, model_id: str = "") -> str:
    if not model_id and not label:
        return "跟随默认"
    txt = _TIER_LBL_RE.sub("", str(label or model_id)).strip()
    if txt in ("跟随 Antigravity 默认", "默认模型", ""):
        return "跟随默认"
    return txt


def deduplicate_model_families(raw_models: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], Dict[str, Dict[str, str]]]:
    """Collapse per-tier variants (-low/-medium/-high/-xhigh) into one clean family entry."""
    families: List[Dict[str, str]] = []
    seen: Dict[str, Dict[str, str]] = {}
    variant_map: Dict[str, Dict[str, str]] = {}

    for m in raw_models:
        mid = str(m.get("id") or "").strip()
        lbl = str(m.get("label") or mid).strip()
        if not mid:
            if "" not in seen:
                entry = {"id": "", "label": "跟随默认"}
                seen[""] = entry
                families.insert(0, entry)
            continue
        mm = _TIER_ID_RE.match(mid)
        fam_id = mm.group(1) if mm else mid
        tier = mm.group(2).lower() if mm else "base"
        variant_map.setdefault(fam_id, {})[tier] = mid
        if fam_id not in seen:
            entry = {"id": fam_id, "label": clean_model_family_label(lbl, fam_id)}
            seen[fam_id] = entry
            families.append(entry)

    if "" not in seen:
        families.insert(0, {"id": "", "label": "跟随默认"})
    return families, variant_map


def _session_key(project_dir: pathlib.Path, fig_id: str) -> str:
    return f"{project_dir.name}::{fig_id}"


def _parse_models_stdout(stdout: str) -> List[Dict[str, str]]:
    parsed: List[Dict[str, str]] = []
    seen = {""}
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line or "\t" not in line:
            continue
        mid, label = [p.strip() for p in line.split("\t", 1)]
        if not mid or mid in seen or not SAFE_MODEL_RE.match(mid):
            continue
        seen.add(mid)
        parsed.append({"id": mid, "label": label or mid})
    return parsed


class AgyBridge:
    """Thread-safe Antigravity CLI configuration, model catalog cache, and session ID store."""

    def __init__(self, agy_bin: str = ""):
        self.agy_bin = agy_bin
        self._lock = threading.Lock()
        self._models_cache: List[Dict[str, str]] = []
        self._variant_map: Dict[str, Dict[str, str]] = {}
        self._models_live = False
        self._models_fetched_at = 0.0
        self._state = self._load_state()

    def _config_path(self) -> pathlib.Path:
        return get_memory_dir() / "ai_config.json"

    def _load_state(self) -> Dict[str, Any]:
        default_state: Dict[str, Any] = {"model": "", "effort": "", "sessions": {}}
        data = load_json_checked(self._config_path(), default_state)
        if not isinstance(data, dict):
            return default_state
        model = str(data.get("model") or "").strip()
        effort = str(data.get("effort") or "").strip().lower()
        raw_sess = data.get("sessions") if isinstance(data.get("sessions"), dict) else {}
        sessions = {
            str(k): str(v).strip()
            for k, v in raw_sess.items()
            if isinstance(k, str) and isinstance(v, str) and SAFE_CID_RE.match(v.strip())
        }
        return {
            "model": normalize_model_family_id(model) if SAFE_MODEL_RE.match(model) else "",
            "effort": effort if effort in VALID_EFFORTS else "",
            "sessions": sessions,
        }

    def _save_state_locked(self) -> None:
        atomic_write_json(self._config_path(), self._state)

    def get_model(self) -> str:
        with self._lock:
            return str(self._state.get("model") or "")

    def get_effort(self) -> str:
        with self._lock:
            return str(self._state.get("effort") or "")

    def get_session(self, project_dir: pathlib.Path, fig_id: str) -> str:
        key = _session_key(project_dir, fig_id)
        with self._lock:
            return str(self._state.get("sessions", {}).get(key) or "")

    def set_session(self, project_dir: pathlib.Path, fig_id: str, cid: str) -> None:
        clean = str(cid or "").strip()
        if not clean or not SAFE_CID_RE.match(clean):
            return
        key = _session_key(project_dir, fig_id)
        with self._lock:
            sess = self._state.setdefault("sessions", {})
            if sess.get(key) == clean:
                return
            sess[key] = clean
            if len(sess) > 80:
                oldest = next(iter(sess))
                sess.pop(oldest, None)
            self._save_state_locked()

    def clear_session(self, project_dir: pathlib.Path, fig_id: str) -> bool:
        key = _session_key(project_dir, fig_id)
        with self._lock:
            sess = self._state.setdefault("sessions", {})
            existed = key in sess
            sess.pop(key, None)
            if existed:
                self._save_state_locked()
            return existed

    def list_models(self, force_refresh: bool = False) -> Tuple[List[Dict[str, str]], bool, str]:
        now = time.monotonic()
        with self._lock:
            saved_model = str(self._state.get("model") or "")
            cached = list(self._models_cache)
            is_live = self._models_live
            fresh = bool(cached and (now - self._models_fetched_at) < MODELS_TTL_SEC)

        note = ""
        if force_refresh and self.agy_bin:
            kwargs: Dict[str, Any] = {
                "capture_output": True,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "timeout": 14,
            }
            if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            try:
                proc = subprocess.run([self.agy_bin, "models"], **kwargs)
                parsed = _parse_models_stdout(proc.stdout or "")
                if proc.returncode == 0 and parsed:
                    fams, vmap = deduplicate_model_families([{"id": "", "label": "跟随默认"}, *parsed])
                    cached = fams
                    is_live = True
                    note = f"已从本机同步 {max(0, len(fams) - 1)} 个模型系列"
                    with self._lock:
                        self._models_cache = list(fams)
                        self._variant_map = vmap
                        self._models_live = True
                        self._models_fetched_at = time.monotonic()
                else:
                    note = "未能读取实时模型列表，已使用内置常用列表"
            except (OSError, subprocess.TimeoutExpired) as exc:
                LOGGER.warning("agy models discovery skipped: %s", exc)
                note = "拉取本机模型列表超时，已使用内置常用列表"
        elif force_refresh and not self.agy_bin:
            note = "未检测到本机 Antigravity CLI，显示内置参考列表"
        elif not fresh and not cached:
            fams, vmap = deduplicate_model_families(FALLBACK_MODELS)
            cached = fams
            with self._lock:
                self._variant_map = vmap
            is_live = False

        if not cached:
            fams, vmap = deduplicate_model_families(FALLBACK_MODELS)
            cached = fams
            with self._lock:
                self._variant_map = vmap
        saved_fam = normalize_model_family_id(saved_model)
        if saved_fam and not any(m["id"] == saved_fam for m in cached):
            cached.append({"id": saved_fam, "label": f"{clean_model_family_label(saved_fam, saved_fam)}（已保存）"})
        return cached, is_live, note

    def snapshot(self, project_dir: pathlib.Path, fig_id: str, force_refresh: bool = False) -> Dict[str, Any]:
        models, is_live, note = self.list_models(force_refresh=force_refresh)
        with self._lock:
            model = str(self._state.get("model") or "")
            effort = str(self._state.get("effort") or "")
            cid = str(self._state.get("sessions", {}).get(_session_key(project_dir, fig_id)) or "")
        return {
            "ok": True,
            "agyAvailable": bool(self.agy_bin),
            "model": model,
            "effort": effort,
            "models": models,
            "modelsLive": is_live,
            "modelsNote": note,
            "efforts": list(EFFORT_OPTIONS),
            "figId": fig_id,
            "sessionId": cid,
        }

    def apply_post(self, project_dir: pathlib.Path, active_fig_id: str, body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        fig_id = str(body.get("figId") or active_fig_id or "")
        if "model" in body:
            model = normalize_model_family_id(str(body.get("model") or "").strip())
            if not SAFE_MODEL_RE.match(model):
                return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "模型标识格式不合法。"}
            with self._lock:
                self._state["model"] = model
                self._save_state_locked()
        if "effort" in body:
            effort = str(body.get("effort") or "").strip().lower()
            if effort not in VALID_EFFORTS:
                return 400, {"ok": False, "code": "ERR_BAD_REQUEST", "error": "思考强度参数不合法。"}
            with self._lock:
                self._state["effort"] = effort
                self._save_state_locked()
        reset_fig = str(body.get("resetSessionFigId") or "").strip()
        if reset_fig:
            self.clear_session(project_dir, reset_fig)
            fig_id = reset_fig
        return 200, self.snapshot(project_dir, fig_id, force_refresh=False)

    def resolve_label(self, model_id: str) -> str:
        clean = normalize_model_family_id(model_id)
        if not clean:
            return "默认模型"
        with self._lock:
            pool = list(self._models_cache) if self._models_cache else deduplicate_model_families(FALLBACK_MODELS)[0]
        for item in pool:
            if item.get("id") == clean:
                return clean_model_family_label(str(item.get("label") or clean), clean)
        return clean_model_family_label(clean, clean)

    def _resolve_model_effort(self, model_override: str = "", effort_override: str = "") -> Tuple[str, str, str]:
        with self._lock:
            raw_m = (model_override or str(self._state.get("model") or "")).strip()
            eff_effort = (effort_override or str(self._state.get("effort") or "")).strip().lower()
            vmap = dict(self._variant_map)
        if not SAFE_MODEL_RE.match(raw_m):
            raw_m = ""
        if eff_effort not in VALID_EFFORTS:
            eff_effort = ""
        cli_effort = eff_effort
        eff_model = raw_m
        if raw_m:
            fam = normalize_model_family_id(raw_m)
            variants = vmap.get(fam) or {}
            if not variants:
                _, fb_map = deduplicate_model_families(FALLBACK_MODELS)
                variants = fb_map.get(fam) or {}
            if variants:
                if eff_effort in ("low", "medium", "high", "xhigh", "max"):
                    picked = variants.get(eff_effort) or variants.get("high") or variants.get("medium") or variants.get("base") or next(iter(variants.values()))
                    eff_model = picked
                    cli_effort = eff_effort
                else:
                    eff_model = variants.get("base") or variants.get("high") or variants.get("medium") or next(iter(variants.values()))
                    cli_effort = ""
            else:
                m_suf = _TIER_ID_RE.match(raw_m)
                if m_suf and eff_effort in ("low", "medium", "high", "xhigh"):
                    base_m = m_suf.group(1)
                    tier = "high" if (eff_effort == "xhigh" and ("carbon" in base_m or "claude" in base_m)) else eff_effort
                    eff_model = f"{base_m}-{tier}"
                    eff_effort = tier
                    cli_effort = tier
        return eff_model, eff_effort, cli_effort

    def build_command(
        self,
        prompt: str,
        app_dir: pathlib.Path,
        project_dir: pathlib.Path,
        fig_id: str,
        *,
        model_override: str = "",
        effort_override: str = "",
    ) -> Tuple[List[str], str, str]:
        eff_model, eff_effort, cli_effort = self._resolve_model_effort(model_override, effort_override)
        prev_cid = self.get_session(project_dir, fig_id)
        cmd = [
            self.agy_bin, "-p", prompt,
            "--output-format", "stream-json",
            "--mode", "auto",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--add-dir", str(app_dir),
        ]
        if eff_model:
            cmd.extend(["--model", eff_model])
        if cli_effort:
            cmd.extend(["--effort", cli_effort])
        if prev_cid:
            cmd.extend(["-r", prev_cid])
        return cmd, eff_model, eff_effort

    def build_stream_command(
        self,
        app_dir: pathlib.Path,
        project_dir: pathlib.Path,
        fig_id: str,
        *,
        model_override: str = "",
        effort_override: str = "",
        extra_args: Tuple[str, ...] = (),
    ) -> Tuple[List[str], str, str]:
        """Build persistent NDJSON stream-json worker command (eliminates per-turn cold boot)."""
        eff_model, eff_effort, cli_effort = self._resolve_model_effort(model_override, effort_override)
        prev_cid = self.get_session(project_dir, fig_id)
        cmd = [
            self.agy_bin,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--mode", "auto",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--add-dir", str(app_dir),
            *extra_args,
        ]
        if eff_model:
            cmd.extend(["--model", eff_model])
        if cli_effort:
            cmd.extend(["--effort", cli_effort])
        if prev_cid:
            cmd.extend(["-r", prev_cid])
        return cmd, eff_model, eff_effort

    def register_mcp(self, app_dir: pathlib.Path) -> Tuple[int, Dict[str, Any]]:
        """Register SciFigureStudio stdio MCP server into local Antigravity CLI."""
        if not self.agy_bin:
            return 400, {"ok": False, "code": "ERR_AI_UNAVAILABLE", "error": "本机未检测到 Antigravity，安装后可一键注册。"}
        mcp_script = app_dir / "mcp_server.py"
        cmd = [self.agy_bin, "mcp", "add", "sci-figure-studio", "--", sys.executable, str(mcp_script)]
        kwargs: Dict[str, Any] = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 15}
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            proc = subprocess.run(cmd, **kwargs)
        except (OSError, subprocess.TimeoutExpired) as exc:
            LOGGER.warning("Antigravity MCP registration failed: %s", exc)
            return 500, {"ok": False, "code": "ERR_BAD_REQUEST", "error": f"注册 MCP 失败：{exc}"}
        if proc.returncode == 0:
            return 200, {"ok": True, "registered": True, "message": "已将科研图匠注册到 Antigravity MCP（sci-figure-studio），重启或刷新 Antigravity 后即可直接调用。"}
        err_txt = (proc.stderr or proc.stdout or "注册 MCP 失败").strip()
        return 500, {"ok": False, "code": "ERR_BAD_REQUEST", "error": err_txt[:260]}

