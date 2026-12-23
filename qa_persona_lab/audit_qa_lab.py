#!/usr/bin/env python3
"""Anti-Fake-Persona & Zero-Leak Auditor for SciFigureStudio Loop C QA Lab.

Verifies:
  1. Persona cards under qa_persona_lab/personas/ contain ZERO internal API routes,
     source file paths, CSS/DOM IDs, or developer jargon (strict fog-of-war).
  2. Completed persona expectation ledgers are NOT 100% meet / 0-friction scripts.
  3. --self-test runs negative probes proving both guards reject planted violations.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import List

LAB_DIR = pathlib.Path(__file__).resolve().parent
PERSONAS_DIR = LAB_DIR / "personas"

LEAK_PATTERNS = [
    (re.compile(r"/api/[a-z0-9_/\-]+", re.I), "internal API route"),
    (re.compile(r"\b(?:server|scene_engine|preflight|storage_guard)\.py\b", re.I), "backend source filename"),
    (re.compile(r"\b(?:main|inspector|ai-copilot|chart-modal)\.js\b", re.I), "frontend JS filename"),
    (re.compile(r"#[a-z][A-Za-z0-9_-]{3,}(?:Modal|Drawer|Menu|Inp|Btn)\b"), "internal DOM selector ID"),
    (re.compile(r"C:\\\\Users\\\\|[A-Z]:\\\\[^\s]+\\\\app\\\\", re.I), "host absolute path"),
]


def audit_persona_card(text: str, name: str) -> List[str]:
    errs: List[str] = []
    for pat, desc in LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            errs.append(f"{name}: leaked {desc} ({m.group(0)})")
    return errs


def audit_ledger(entries: List[dict], name: str) -> List[str]:
    errs: List[str] = []
    if not entries:
        errs.append(f"{name}: empty expectation ledger")
        return errs
    ratings = [str(e.get("rating") or "").lower() for e in entries]
    friction = [r for r in ratings if r in ("below", "miss", "bug", "friction")]
    visual_notes = [e for e in entries if str(e.get("visualCritique") or "").strip()]
    if len(entries) >= 5 and len(friction) == 0 and len(visual_notes) == 0:
        errs.append(f"{name}: zero-friction invalidation (100% meet with 0 friction and 0 visual critique)")
    return errs


def run_self_test() -> int:
    # Negative Probe A: planted internal route leak must be caught
    p_leak = audit_persona_card("打开工作台后去调 /api/chart/render 检查 server.py", "probe_leak.md")
    if len(p_leak) < 2:
        print(f"SELF-TEST FAIL: leak detector missed planted tokens ({p_leak})", file=sys.stderr)
        return 1

    # Negative Probe B: planted 100% meet zero-friction ledger must be rejected
    fake_ledger = [{"step": i, "rating": "meet", "visualCritique": ""} for i in range(1, 9)]
    p_fake = audit_ledger(fake_ledger, "probe_fake.json")
    if not p_fake:
        print("SELF-TEST FAIL: anti-fake-persona detector missed 100% zero-friction ledger", file=sys.stderr)
        return 1

    # Audit real persona cards
    real_errs: List[str] = []
    if PERSONAS_DIR.exists():
        for md in sorted(PERSONAS_DIR.glob("*.md")):
            real_errs.extend(audit_persona_card(md.read_text(encoding="utf-8"), md.name))
    if real_errs:
        for e in real_errs:
            print(f"AUDIT FAIL: {e}", file=sys.stderr)
        return 1

    print("QA LAB SELF-TEST PASS: leak guard + zero-friction guard caught all planted faults; real cards clean.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit SciFigureStudio Loop C QA Lab")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--ledger", default="")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    errs: List[str] = []
    if PERSONAS_DIR.exists():
        for md in sorted(PERSONAS_DIR.glob("*.md")):
            errs.extend(audit_persona_card(md.read_text(encoding="utf-8"), md.name))
    if args.ledger:
        p = pathlib.Path(args.ledger)
        data = json.loads(p.read_text(encoding="utf-8"))
        errs.extend(audit_ledger(data if isinstance(data, list) else data.get("entries", []), p.name))

    if errs:
        for e in errs:
            print(f"[FAIL] {e}", file=sys.stderr)
        return 1
    print("QA LAB AUDIT PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
