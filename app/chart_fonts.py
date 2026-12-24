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
