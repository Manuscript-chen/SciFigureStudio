"""Lightweight on-demand Style Profile loader & Scene-Structure Design Prototype Matcher.

Keeps SciFigureStudio's universal prompt lean and conflict-free by loading at most ONE
genre style profile (`mcm`, `cumcm`, `nsfc`, `nature_science`) per generation request,
and matching scientific expression intent against the enriched Design Prototype Library
without blindly copying fixed coordinates.
"""
from __future__ import annotations

import json
import logging
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.profiles")

APP_DIR = pathlib.Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "style_profiles"
BENCHMARK_TPL_PATH = APP_DIR / "web" / "assets" / "templates_benchmark.json"

VALID_PROFILES = ("auto", "mcm", "cumcm", "nsfc", "nature_science")

_AUTO_RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("mcm", re.compile(r"\b(?:mcm|icm|comap|meritorious|outstanding|summary sheet|track\s*[a-f])\b|美赛", re.I)),
    ("cumcm", re.compile(r"\b(?:cumcm)\b|国赛|高教社杯|全国大学生数学建模|定日镜|等高线寻优", re.I)),
    ("nsfc", re.compile(r"\b(?:nsfc|dachuang)\b|国自然|省自然|省自科|基金申请|申报书|大创|立项|技术路线|论证活页", re.I)),
    ("nature_science", re.compile(r"\b(?:nature|science|cell|lancet|npj|pnas|elife|multi[- ]?panel|omics|cohort|histology|proteomics|single[- ]?cell)\b|顶刊", re.I)),
]


def _load_profile_file(profile_id: str) -> Optional[Dict[str, Any]]:
    pid = str(profile_id or "").strip().lower()
    if pid not in ("mcm", "cumcm", "nsfc", "nature_science"):
        return None
    p = PROFILES_DIR / f"{pid}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Failed to load style profile %s: %s", pid, exc)
        return None


def list_style_profiles() -> List[Dict[str, Any]]:
    """Return lightweight UI-ready catalog of style profile options (including auto)."""
    out: List[Dict[str, Any]] = [
        {"id": "auto", "label": "自动识别场景", "shortLabel": "自动风格", "language": "auto", "description": "根据需求自动按需加载最匹配的单一风格包"},
    ]
    for pid in ("mcm", "cumcm", "nsfc", "nature_science"):
        d = _load_profile_file(pid)
        if d:
            out.append({
                "id": d["id"],
                "label": d.get("label", pid),
                "shortLabel": d.get("shortLabel", pid),
                "language": d.get("language", ""),
                "description": d.get("description", ""),
                "palette": d.get("palette", {}),
            })
    return out


def resolve_style_profile(profile_id: str = "auto", instruction: str = "") -> Optional[Dict[str, Any]]:
    """Load at most ONE lightweight style profile on demand. Never mixes multiple profiles."""
    pid = str(profile_id or "auto").strip().lower()
    if pid in ("mcm", "cumcm", "nsfc", "nature_science"):
        return _load_profile_file(pid)
    if pid == "auto" and instruction:
        text = str(instruction)
        for cand_id, pat in _AUTO_RULES:
            if pat.search(text):
                return _load_profile_file(cand_id)
        # Mild language fallback only when explicitly requesting English journal or Chinese proposal
        if re.search(r"panel\s*[a-d]|figure\s+\d|workflow|architecture|pipeline", text, re.I) and not re.search(r"[\u4e00-\u9fff]", text):
            return _load_profile_file("nature_science")
    return None


def format_style_profile_block(profile: Optional[Dict[str, Any]]) -> str:
    """Serialize ONE active style profile into a compact (~450-char) prompt block."""
    if not profile:
        return ""
    pal = profile.get("palette") or {}
    fonts = profile.get("preferredFonts") or {}
    dl = profile.get("densityLimit") or {}
    rules = "\n".join(f"  - {r}" for r in (profile.get("rules") or [])[:4])
    pitfalls = "；".join((profile.get("pitfalls") or [])[:2])
    return (
        f"\n【当前按需加载场景风格包：{profile.get('label', profile.get('id'))}（单包隔离，绝不混用他类规则）】\n"
        f"- 字体与画幅：标题 `{fonts.get('heading','')}` / 正文 `{fonts.get('body','')}` / 公式 `{fonts.get('math','')}`；推荐画幅 `{profile.get('preferredAspect','1.5:1')}`\n"
        f"- 推荐克制色盘：主 `{pal.get('primary','')}` · 辅 `{pal.get('secondary','')}` · 强调 `{pal.get('accent','')}` · 墨 `{pal.get('neutral','')}`（比例：{pal.get('ratio','')}）\n"
        f"- 密度上限：单框字数 `<= {dl.get('maxWordsPerBox', 14)}`、最小留白 `>= {dl.get('minWhitespacePct', 22)}%`、带边框文字盒 `<= {dl.get('maxBorderedBoxes', 8)}`\n"
        f"{rules}\n"
        f"- 避坑提醒：{pitfalls}\n"
    )


def _tokenize(text: str) -> List[str]:
    low = str(text or "").lower()
    en = re.findall(r"[a-z0-9_]{2,}", low)
    zh_chunks = re.findall(r"[\u4e00-\u9fff]{2,}", low)
    zh_bigrams: List[str] = []
    for chunk in zh_chunks:
        zh_bigrams.append(chunk)
        for i in range(len(chunk) - 1):
            zh_bigrams.append(chunk[i:i + 2])
    return list(dict.fromkeys(en + zh_bigrams))


def match_design_prototypes(
    intent: str,
    profile: str = "auto",
    top_k: int = 3,
    extra_templates: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Match scientific narrative intent against the Scene-Structure Design Prototype Library.

    Returns structural prototype guidance (narrative scene, palette, density limit, reusable
    slots, pitfalls) WITHOUT copying fixed coordinates, empowering organic original design.
    """
    resolved_prof = resolve_style_profile(profile, intent)
    eff_prof_id = resolved_prof["id"] if resolved_prof else ""
    tokens = _tokenize(intent)

    pool: List[Dict[str, Any]] = []
    if BENCHMARK_TPL_PATH.exists():
        try:
            loaded = json.loads(BENCHMARK_TPL_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                pool.extend(loaded)
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("Failed reading benchmark prototype library: %s", exc)
    if extra_templates:
        seen_ids = {str(t.get("id") or "") for t in pool if isinstance(t, dict)}
        for et in extra_templates:
            if isinstance(et, dict) and str(et.get("id") or "") not in seen_ids:
                pool.append(et)
                seen_ids.add(str(et.get("id") or ""))

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for tpl in pool:
        if not isinstance(tpl, dict):
            continue
        if tpl.get("status") == "pending_review":
            continue
        t_prof = str(tpl.get("profile") or "").lower()
        hay = " ".join([
            str(tpl.get("name") or ""),
            str(tpl.get("narrativeScene") or ""),
            str(tpl.get("desc") or ""),
            str(tpl.get("reusableSlots") or ""),
            str(tpl.get("venue") or ""),
            str(tpl.get("cat") or ""),
            " ".join(tpl.get("tags") or []) if isinstance(tpl.get("tags"), list) else str(tpl.get("tags") or ""),
        ]).lower()
        score = 0.0
        if eff_prof_id and t_prof == eff_prof_id:
            score += 6.0
        for tok in tokens:
            if tok in hay:
                score += 2.2 if len(tok) >= 3 else 1.1
        if tpl.get("narrativeScene"):
            score += 0.5
        scored.append((score, tpl))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    matches = []
    capped_k = max(1, min(3, int(top_k)))
    for sc_val, tpl in scored[:capped_k]:
        matches.append({
            "id": tpl.get("id"),
            "name": tpl.get("name"),
            "profile": tpl.get("profile") or "",
            "category": tpl.get("cat") or tpl.get("category") or "",
            "venue": tpl.get("venue") or "",
            "aspect": f"{int(tpl.get('width') or 900)}x{int(tpl.get('height') or 540)}",
            "narrativeScene": tpl.get("narrativeScene") or tpl.get("desc") or "",
            "reusableSlots": tpl.get("reusableSlots") or "",
            "paletteSpec": tpl.get("paletteSpec") or {},
            "densityLimit": tpl.get("densityLimit") or {},
            "pitfalls": tpl.get("pitfalls") or [],
            "matchScore": round(sc_val, 2),
        })

    return {
        "ok": True,
        "intent": intent,
        "requestedProfile": profile,
        "resolvedProfile": eff_prof_id or "universal",
        "searchJournalHints": (resolved_prof or {}).get("searchJournalHints") or ["Nature Communications", "Science Advances"],
        "prototypeCount": len(pool),
        "matches": matches,
    }
