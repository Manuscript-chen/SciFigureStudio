"""CJK-safe font family chains for every chart renderer (prevents tofu boxes when a Latin font is chosen or the font cache is stale)."""
from __future__ import annotations

import logging
import os
import pathlib
import threading
from typing import List

LOGGER = logging.getLogger("scifigure.chart_fonts")
CJK_CHAIN: List[str] = [
    "Microsoft YaHei", "Noto Sans SC", "Noto Sans CJK SC", "Source Han Sans SC",
    "SimHei", "PingFang SC", "Hiragino Sans GB", "WenQuanYi Micro Hei",
]
_LOCK = threading.Lock()
_READY = {"done": False}


def _candidate_font_files() -> List[pathlib.Path]:
    win = pathlib.Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    return [
        win / "msyh.ttc", win / "msyh.ttf", win / "simhei.ttf", win / "NotoSansSC-VF.ttf",
        pathlib.Path("/System/Library/Fonts/PingFang.ttc"),
        pathlib.Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        pathlib.Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    ]


def ensure_cjk_fonts() -> None:
    """Register a system CJK font file once if matplotlib's cache does not know any CJK family yet."""
    if _READY["done"]:
        return
    with _LOCK:
        if _READY["done"]:
            return
        try:
            from matplotlib import font_manager as fm
            known = {f.name for f in fm.fontManager.ttflist}
            if not any(n in known for n in CJK_CHAIN):
                for fp in _candidate_font_files():
                    if fp.is_file():
                        fm.fontManager.addfont(str(fp))
                        LOGGER.info("Registered CJK font for charts: %s", fp)
                        break
        except (ImportError, OSError, RuntimeError) as exc:
            LOGGER.warning("CJK font registration skipped: %s", exc)
        _READY["done"] = True


def family_chain(preferred: str = "") -> List[str]:
    """Preferred family first, then CJK fallbacks so Chinese labels always have glyphs."""
    pref = [p.strip() for p in str(preferred or "").split(",") if p.strip()]
    chain = pref + [f for f in CJK_CHAIN if f not in pref] + ["Arial", "DejaVu Sans"]
    return chain


def font_kwargs(preferred: str = "") -> dict:
    return {"fontfamily": family_chain(preferred)} if preferred else {}


def resolve_locked_font_tiers(spec: dict, base_font_size: float) -> dict | None:
    """Resolve optional 3-tier locked font sizes (title / body / tick) for publication typography."""
    style_spec = spec.get("styleSpec") if isinstance(spec.get("styleSpec"), dict) else {}
    raw = spec.get("fontTiers") or spec.get("font_tiers") or style_spec.get("fontTiers") or style_spec.get("font_tiers")
    lock_flag = spec.get("lockFontTiers", spec.get("lock_font_tiers", style_spec.get("lockFontTiers", style_spec.get("lock_font_tiers", False))))
    if raw is None and not lock_flag:
        return None
    base = max(6.0, min(16.0, float(base_font_size or 9.5)))
    if isinstance(raw, (list, tuple)) and len(raw) >= 3:
        vals = sorted([max(5.5, min(20.0, float(v))) for v in raw[:3]], reverse=True)
        return {"title": round(vals[0], 2), "body": round(vals[1], 2), "tick": round(vals[2], 2)}
    if isinstance(raw, dict):
        t_sz = float(raw.get("title") or raw.get("heading") or (base + 1.5))
        b_sz = float(raw.get("body") or raw.get("label") or raw.get("axis") or base)
        k_sz = float(raw.get("tick") or raw.get("ticks") or raw.get("legend") or max(6.5, base - 1.5))
        return {
            "title": round(max(6.0, min(20.0, t_sz)), 2),
            "body": round(max(5.5, min(18.0, b_sz)), 2),
            "tick": round(max(5.5, min(16.0, k_sz)), 2),
        }
    return {
        "title": round(min(18.0, base + 1.5), 2),
        "body": round(base, 2),
        "tick": round(max(6.5, base - 1.5), 2),
    }


def enforce_figure_font_tiers(fig: object, tiers: dict | None) -> None:
    """Lock every title, axis label, tick label, legend, and annotation in a Matplotlib Figure to 3 tiers."""
    if not tiers:
        return
    t_sz = float(tiers["title"])
    b_sz = float(tiers["body"])
    k_sz = float(tiers["tick"])
    allowed = (k_sz, b_sz, t_sz)

    def _snap(val: float) -> float:
        return min(allowed, key=lambda c: abs(c - val))

    sup = getattr(fig, "_suptitle", None)
    if sup is not None:
        sup.set_fontsize(t_sz)
    for ax in getattr(fig, "axes", []):
        if getattr(ax, "title", None) is not None:
            ax.title.set_fontsize(t_sz)
        for loc_attr in ("_left_title", "_right_title"):
            lt = getattr(ax, loc_attr, None)
            if lt is not None:
                lt.set_fontsize(t_sz)
        ax.xaxis.label.set_fontsize(b_sz)
        ax.yaxis.label.set_fontsize(b_sz)
        if hasattr(ax, "zaxis"):
            ax.zaxis.label.set_fontsize(b_sz)
        ax.tick_params(axis="both", which="both", labelsize=k_sz)
        for lbl in list(ax.get_xticklabels()) + list(ax.get_yticklabels()):
            lbl.set_fontsize(k_sz)
        if hasattr(ax, "get_zticklabels"):
            for lbl in ax.get_zticklabels():
                lbl.set_fontsize(k_sz)
        leg = ax.get_legend()
        if leg is not None:
            for lt in leg.get_texts():
                lt.set_fontsize(k_sz)
            ltitle = leg.get_title()
            if ltitle is not None:
                ltitle.set_fontsize(b_sz)
        for txt in getattr(ax, "texts", []):
            try:
                cur_fs = float(txt.get_fontsize())
            except (TypeError, ValueError):
                cur_fs = b_sz
            txt.set_fontsize(_snap(cur_fs))
