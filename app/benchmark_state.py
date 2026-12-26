"""Single Source of Truth for Benchmark Progress, Template Status, Meta & Versions (Task G1).

Derives progress reports, template verification statuses, and version headers from a single
authoritative dataset evaluated by `acceptance_gate.evaluate_acceptance_gate`, preventing
stale progress docs or unverified warned figures from showing up as `verified`.
"""
from __future__ import annotations

import datetime as _dt
import json
import logging
import pathlib
from typing import Any, Dict, List, Optional

from acceptance_gate import evaluate_acceptance_gate, load_gate_config
from ai_prompts import PROMPT_VERSION
from guard_prefs import effective_gate_enforcement
from storage_guard import APP_VERSION, atomic_write_json, atomic_write_text

LOGGER = logging.getLogger("scifigure.state")

APP_DIR = pathlib.Path(__file__).resolve().parent
BENCHMARK_TPL_PATH = APP_DIR / "web" / "assets" / "templates_benchmark.json"


def _now_iso() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def get_version_authority() -> Dict[str, Any]:
    """Canonical version dictionary shared by server, CLI, templates, and progress state."""
    return {
        "appVersion": APP_VERSION,
        "promptVersion": PROMPT_VERSION,
        "gateConfigVersion": str(load_gate_config().get("version") or "1.0"),
    }


def _scan_run_metas(results_dir: pathlib.Path, tpl_by_id: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    if not results_dir or not results_dir.exists():
        return records
    prog_status: Dict[str, str] = {}
    prog_path = results_dir / "progress.json"
    if prog_path.exists():
        try:
            pr = json.loads(prog_path.read_text(encoding="utf-8"))
            if isinstance(pr, dict):
                container = pr.get("items") or pr.get("figures") or pr
                if isinstance(container, dict):
                    for k, v in container.items():
                        if isinstance(v, dict) and v.get("status"):
                            prog_status[str(k)] = str(v["status"])
                elif isinstance(container, list):
                    for v in container:
                        if isinstance(v, dict) and v.get("status"):
                            key = str(v.get("id") or v.get("stem") or v.get("figureId") or "")
                            if key:
                                prog_status[key] = str(v["status"])
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.debug("Optional progress.json read skipped: %s", exc)
    tmap = tpl_by_id or {}
    for meta_path in sorted(results_dir.rglob("*_run_meta.json")):
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("Skipping unreadable run_meta %s: %s", meta_path, exc)
            continue
        if not isinstance(raw, dict):
            continue
        ren = raw.get("render") if isinstance(raw.get("render"), dict) else raw
        exc_rec = raw.get("exception") if isinstance(raw.get("exception"), dict) else None
        gate = evaluate_acceptance_gate(
            ren, exception=exc_rec, allow_draft=False, require_fixed_crop=True,
            enforcement_override=effective_gate_enforcement(builtin=True),
        )
        fid = str(raw.get("figureId") or raw.get("stem") or raw.get("id") or meta_path.stem.replace("_run_meta", ""))
        tid = str(raw.get("templateId") or "")
        claimed = str(raw.get("status") or raw.get("templateStatus") or tmap.get(tid) or prog_status.get(fid) or ("verified" if raw.get("aiOk") and not gate["mechanicalFailures"] else ""))
        records.append({
            "figureId": fid,
            "templateId": tid,
            "metaPath": str(meta_path),
            "claimedStatus": claimed,
            "authoritativeStatus": gate["status"],
            "passed": gate["passed"],
            "gateCode": gate["code"],
            "blockingReasons": gate["blockingReasons"],
            "visualWarnings": gate["visualWarnings"],
            "provenance": raw.get("provenance") or {},
            "styleProfileInjected": raw.get("styleProfileInjected") or raw.get("styleProfile") or "",
        })
    return records


def _scan_builtin_templates() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not BENCHMARK_TPL_PATH.exists():
        return out
    try:
        raw = json.loads(BENCHMARK_TPL_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Failed reading benchmark templates: %s", exc)
        return out
    if not isinstance(raw, list):
        return out
    for t in raw:
        if not isinstance(t, dict):
            continue
        metrics = t.get("renderMetrics") or t.get("metrics") or {}
        if isinstance(metrics, dict) and metrics:
            merged_m = dict(metrics)
            if "cropCalibration" not in merged_m and isinstance(t.get("cropCalibration"), dict):
                merged_m["cropCalibration"] = t["cropCalibration"]
            if "structuralAudit" not in merged_m and isinstance(t.get("structuralAudit"), dict):
                merged_m["structuralAudit"] = t["structuralAudit"]
            gate = evaluate_acceptance_gate(
                merged_m, exception=t.get("exception"), allow_draft=False, require_fixed_crop=True,
                enforcement_override=effective_gate_enforcement(builtin=True),
            )
            auth_status = gate["status"]
        else:
            auth_status = str(t.get("status") or "verified")
        out.append({
            "id": t.get("id") or "",
            "name": t.get("name") or "",
            "profile": t.get("profile") or "",
            "status": auth_status,
            "updatedAt": t.get("updatedAt") or "",
            "provenance": t.get("provenance") or {},
        })
    return out


def build_unified_state_summary(results_dir: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """Build single-source-of-truth state summary covering versions, templates, and benchmark runs."""
    versions = get_version_authority()
    templates = _scan_builtin_templates()
    tpl_by_id = {t["id"]: t["status"] for t in templates if t.get("id")}
    runs = _scan_run_metas(results_dir, tpl_by_id=tpl_by_id) if results_dir else []

    status_counts: Dict[str, int] = {}
    drifted_verified: List[Dict[str, Any]] = []
    for r in runs:
        st = r["authoritativeStatus"]
        status_counts[st] = status_counts.get(st, 0) + 1
        if r["claimedStatus"] == "verified" and not r["passed"]:
            drifted_verified.append({
                "figureId": r["figureId"],
                "claimedStatus": r["claimedStatus"],
                "authoritativeStatus": st,
                "visualWarnings": r["visualWarnings"],
            })

    tpl_counts: Dict[str, int] = {}
    for t in templates:
        st = t["status"]
        tpl_counts[st] = tpl_counts.get(st, 0) + 1

    return {
        "ok": True,
        "generatedAt": _now_iso(),
        "versions": versions,
        "templateCount": len(templates),
        "templateStatusCounts": tpl_counts,
        "benchmarkRunCount": len(runs),
        "benchmarkStatusCounts": status_counts,
        "driftedVerifiedCount": len(drifted_verified),
        "driftedVerified": drifted_verified,
        "runs": runs,
    }


def sync_benchmark_state(results_dir: pathlib.Path, write_files: bool = False) -> Dict[str, Any]:
    """Generate canonical state report (and optionally write progress_unified.json/.md)."""
    summary = build_unified_state_summary(results_dir)
    if write_files and results_dir.exists():
        json_path = results_dir / "progress_unified.json"
        md_path = results_dir / "progress_unified.md"
        atomic_write_json(json_path, summary)
        lines = [
            f"# SciFigureStudio 统一状态报告（单一状态源）",
            "",
            f"- 生成时间：{summary['generatedAt']}",
            f"- 版本：{summary['versions']['appVersion']} / Prompt {summary['versions']['promptVersion']} / Gate {summary['versions']['gateConfigVersion']}",
            f"- 内置模板数：{summary['templateCount']}（状态分布：{summary['templateStatusCounts']}）",
            f"- 基准运行记录：{summary['benchmarkRunCount']}（门禁重判分布：{summary['benchmarkStatusCounts']}）",
            f"- 存在未处理视觉警告却标为 verified 的条目：{summary['driftedVerifiedCount']} 项",
            "",
        ]
        if summary["driftedVerified"]:
            lines.append("| 图件 ID | 原标注 | 门禁权威状态 | 视觉警告 |")
            lines.append("| --- | --- | --- | --- |")
            for d in summary["driftedVerified"]:
                lines.append(f"| {d['figureId']} | {d['claimedStatus']} | {d['authoritativeStatus']} | {'; '.join(d['visualWarnings'])} |")
        atomic_write_text(md_path, "\n".join(lines) + "\n")
        summary["writtenFiles"] = [str(json_path), str(md_path)]
    return summary
