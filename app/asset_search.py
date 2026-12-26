"""Fast open-licensed scientific illustration, vector & geospatial basemap search for SciFigureStudio.

Modes: `search_visual_assets` (Pro Specimens, Bioicons 2,829, Wikipedia Media, Openverse,
Wikimedia Commons, Iconify with strict 4.5s/request & 10-14s total deadlines) and `fetch_basemap_tile`.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import math
import pathlib
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

LOGGER = logging.getLogger("scifigure.asset_search")
USER_AGENT = "SciFigureStudio/4.4 (Desktop Academic Diagram Workbench; https://github.com/scifigurestudio/scifigurestudio)"
_PHOTO_JUNK_RE = re.compile(
    r"(?:flag_of|coat_of_arms|(?:^|[\s_\-.])(?:logo|wordmark|trademark|favicon)(?:$|[\s_\-.])|"
    r"emblem|seal_of|signature|pictogram|button|arrow_icon|commons-logo|"
    r"wikisource|wiktionary|edit-clear|ambox|padlock|nuvola|crystal_clear|question_book|stub_icon|"
    r"DPLA|\(page[\s_]\d+\)|_page_\d+|front_cover|title_page|book_cover|text_book|manuscript)",
    re.I,
)
_WP_STOP_ADJ = {"black", "white", "red", "blue", "green", "yellow", "gray", "grey", "dark", "light", "small", "large", "big", "thin", "thick", "high", "low", "on", "in", "of", "the", "with", "for", "and"}
_ICONIFY_BLOCKED_PREFIXES = {
    "token", "token-branded", "cryptocurrency", "cryptocurrency-color",
    "flag", "flagpack", "circle-flags", "cif", "twemoji", "emojione",
    "emojione-v1", "emojione-monotone", "fxemoji", "openmoji", "noto", "noto-v1",
}
_GENERIC_QUERY_WORDS = {
    "image", "photo", "picture", "diagram", "figure", "icon", "vector", "illustration",
    "model", "system", "power", "tower", "data", "analysis", "framework", "view", "map",
}
_BIOICONS_INDEX_CACHE: Optional[List[Dict[str, Any]]] = None
_SPECIMENS_PRO_CACHE: Optional[List[Dict[str, Any]]] = None
_SPECIMENS_PRO_MTIME = 0.0
_BIOICONS_LOCK = threading.Lock()
_WIKIMEDIA_LOCK = threading.Lock()
_WIKIMEDIA_LAST_TS = 0.0
_DL_LOCAL = threading.local()
_HOST_LOCK = threading.Lock()
_HOST_FAIL_UNTIL: Dict[str, float] = {}
_HTTP_MAX_TIMEOUT = 4.5
_HOST_FAIL_TTL = 90.0
_PRIORITY_SPEC_CATS = {"hci_home", "cs_edge_ai", "med_device"}
_NONBIO_SYNONYMS: Dict[str, List[str]] = {
    "pillbox": ["药盒", "dispenser", "medication", "pill"], "药盒": ["pillbox", "dispenser", "分装"],
    "edge": ["边缘", "jetson", "nuc", "gateway"], "边缘": ["edge", "gateway", "主机"],
    "server": ["主机", "服务器", "cluster", "edge"], "主机": ["server", "edge", "box"],
    "elderly": ["适老", "老人", "senior", "elder"], "elder": ["elderly", "适老", "老人"],
    "适老": ["elderly", "senior", "hci"], "老人": ["elderly", "senior", "elder"],
    "camera": ["相机", "rgbd", "depth", "cam"], "相机": ["camera", "depth", "cam"],
    "monitor": ["监护仪", "ecg", "patient"], "监护仪": ["monitor", "patient", "clinical"],
    "radar": ["雷达", "mmwave", "lidar"], "雷达": ["radar", "mmwave", "lidar"],
    "sensor": ["传感", "探头", "patch", "radar", "imu"], "传感器": ["sensor", "patch", "probe"],
    "speaker": ["音箱", "voice", "audio"], "音箱": ["speaker", "voice"],
    "wristband": ["手环", "wearable", "ppg"], "手环": ["wristband", "wearable"],
    "transformer": ["注意力", "encoder", "attention"], "privacy": ["隐私", "shield", "isolation"],
    "隐私": ["privacy", "shield", "isolation"], "医疗": ["medical", "clinical", "med_device"],
    "medical": ["医疗", "clinical", "med_device"], "tablet": ["平板", "display", "screen"],
}

TILE_PROVIDERS: Dict[str, Dict[str, Any]] = {
    "light_gray": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Light Gray Base"},
    "positron_nolabels": {"url": "https://a.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}.png", "attr": "CARTO Positron (No Labels)"},
    "positron": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Light Gray Base"},
    "dark_gray": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Dark Gray Base"},
    "dark_nolabels": {"url": "https://a.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}.png", "attr": "CARTO Dark Matter (No Labels)"},
    "street_nolabels": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Light Gray Base (Unlabeled Urban Road Network)", "contrast": 1.35},
    "street_gray": {"url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "attr": "OpenStreetMap Contributors (Grayscale Street Layer)", "grayscale": True},
    "voyager_nolabels": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Street Map"},
    "ocean_bathymetry": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Ocean Base (GEBCO/NOAA)"},
    "world_physical": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Physical_Map/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Physical Map (US NPS)"},
    "satellite": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", "attr": "ESRI World Imagery"},
    "osm": {"url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "attr": "OpenStreetMap Contributors"},
}


def _deadline_rem(deadline: Optional[float] = None) -> float:
    dl = deadline if deadline is not None else getattr(_DL_LOCAL, "ts", None)
    return 999.0 if dl is None else (dl - time.monotonic())


def _urlopen_bounded(url: str, timeout: float, ua: str) -> bytes:
    """Wall-clock bounded urlopen so blocking Windows DNS/TLS never exceeds timeout."""
    box, done = {}, threading.Event()
    def _run() -> None:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"}), timeout=timeout) as resp:
                box["data"] = resp.read()
        except Exception as exc:  # noqa: BLE001
            box["err"] = exc
        finally:
            done.set()
    threading.Thread(target=_run, daemon=True).start()
    if not done.wait(timeout=timeout + 0.35):
        raise TimeoutError(f"HTTP timeout ({timeout:.1f}s)")
    if "err" in box:
        raise box["err"]
    return box.get("data") or b""


def _http_get(url: str, timeout: float = _HTTP_MAX_TIMEOUT, *, deadline: Optional[float] = None, ua: str = USER_AGENT) -> bytes:
    global _WIKIMEDIA_LAST_TS
    if _deadline_rem(deadline) <= 0.4:
        raise TimeoutError("Search deadline exceeded")
    host = urllib.parse.urlparse(url).netloc.lower()
    with _HOST_LOCK:
        if time.monotonic() < _HOST_FAIL_UNTIL.get(host, 0.0):
            raise urllib.error.URLError(f"Host temporarily bypassed: {host}")
    is_wm = "wikimedia.org" in host
    for attempt in range(2 if is_wm else 1):
        rem = _deadline_rem(deadline)
        if rem <= 0.4:
            raise TimeoutError("Search deadline exceeded")
        if is_wm:
            with _WIKIMEDIA_LOCK:
                wait = 0.75 - (time.monotonic() - _WIKIMEDIA_LAST_TS)
                if wait > 0:
                    if rem - wait <= 0.9:
                        raise TimeoutError("Search deadline exceeded")
                    time.sleep(wait)
                _WIKIMEDIA_LAST_TS = time.monotonic()
        eff_t = max(0.8, min(float(timeout or _HTTP_MAX_TIMEOUT), _HTTP_MAX_TIMEOUT, max(0.8, _deadline_rem(deadline) - 0.1)))
        try:
            return _urlopen_bounded(url, eff_t, ua)
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt == 0 and is_wm and _deadline_rem(deadline) >= 2.6:
                time.sleep(1.2)
                continue
            if exc.code >= 500 or exc.code == 429:
                with _HOST_LOCK:
                    _HOST_FAIL_UNTIL[host] = time.monotonic() + _HOST_FAIL_TTL
            raise
        except (urllib.error.URLError, OSError, TimeoutError):
            with _HOST_LOCK:
                _HOST_FAIL_UNTIL[host] = time.monotonic() + _HOST_FAIL_TTL
            raise
    raise urllib.error.URLError("HTTP retry exhausted")


def _http_get_json(url: str, timeout: float = _HTTP_MAX_TIMEOUT, *, deadline: Optional[float] = None, ua: str = USER_AGENT) -> Dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout, deadline=deadline, ua=ua).decode("utf-8", errors="replace"))


def _safe_stem(name: str, prefix: str = "asset") -> str:
    s = re.sub(r"[^a-zA-Z0-9_\-]", "_", name).strip("_")[:48]
    h = hashlib.sha1(name.encode("utf-8", errors="ignore")).hexdigest()[:6]
    return f"{prefix}_{s}_{h}" if s else f"{prefix}_{h}"


def _svg_viewbox_info(svg_path: str) -> Dict[str, Any]:
    """Extract width/height/aspect from a downloaded SVG's viewBox so callers avoid squashing."""
    if not svg_path:
        return {}
    try:
        head = pathlib.Path(svg_path).read_text(encoding="utf-8", errors="ignore")[:1200]
        m = re.search(r'<svg\b[^>]*\bviewBox="([^"]+)"', head, flags=re.I)
        if m:
            nums = [float(v) for v in re.split(r"[\s,]+", m.group(1).strip()) if v]
            if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
                return {"viewBox": m.group(1).strip(), "vbW": round(nums[2], 1), "vbH": round(nums[3], 1), "aspect": round(nums[2] / nums[3], 3)}
    except (OSError, ValueError) as exc:
        LOGGER.debug("SVG viewBox parse skipped (%s): %s", svg_path, exc)
    return {}


def _load_q_cache(fp: pathlib.Path, download: bool, max_results: int) -> Optional[List[Dict[str, Any]]]:
    if not fp.exists() or (time.time() - fp.stat().st_mtime) >= 86400:
        return None
    try:
        cached = json.loads(fp.read_text(encoding="utf-8"))
        if isinstance(cached, list) and cached and all(not download or (r.get("localPath") and pathlib.Path(r["localPath"]).exists()) for r in cached[:max_results]):
            return cached[:max_results]
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.debug("Query cache read skipped (%s): %s", fp.name, exc)
    return None


def _save_q_cache(fp: pathlib.Path, out: List[Dict[str, Any]]) -> None:
    if out and any(r.get("localPath") for r in out):
        try:
            fp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            LOGGER.debug("Query cache write skipped (%s): %s", fp.name, exc)


def _download_cached_media(cache_dir: pathlib.Path, urls: List[str], stem: str, *, is_svg: bool = False, min_bytes: int = 512, max_svg: int = 320 * 1024) -> str:
    hit = next((str(cache_dir / f"{stem}{ex}") for ex in (".svg", ".jpg", ".png", ".webp") if (cache_dir / f"{stem}{ex}").exists() and (cache_dir / f"{stem}{ex}").stat().st_size >= min_bytes), "")
    if hit:
        return hit
    for cand_u in urls:
        if not cand_u or _deadline_rem() <= 0.6:
            break
        try:
            raw = _http_get(cand_u, timeout=4.5)
            ext = _sniff_img_ext(raw, is_svg=is_svg, max_svg=max_svg) if len(raw) >= min_bytes else ""
            if ext:
                target = cache_dir / f"{stem}{ext}"
                target.write_bytes(raw)
                return str(target)
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            LOGGER.debug("Media download skipped (%s): %s", cand_u, exc)
    return ""


def _sniff_img_ext(raw: bytes, *, is_svg: bool = False, max_svg: int = 320 * 1024) -> str:
    if is_svg and b"<svg" in raw[:512].lower() and len(raw) <= max_svg:
        return ".svg"
    if raw[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    return ".webp" if (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP") else ""


def _load_bioicons_catalog(cache_dir: pathlib.Path) -> List[Dict[str, Any]]:
    """Load bundled/cached 2,829 Bioicons SVG catalog (zero network when bundled index exists)."""
    global _BIOICONS_INDEX_CACHE
    with _BIOICONS_LOCK:
        if _BIOICONS_INDEX_CACHE is not None:
            return _BIOICONS_INDEX_CACHE
        bundled = pathlib.Path(__file__).resolve().parent / "web" / "assets" / "bioicons_index.json"
        for fp in (bundled, cache_dir / "_bioicons_catalog.json"):
            if fp.exists() and (fp == bundled or (time.time() - fp.stat().st_mtime) < 7 * 86400):
                try:
                    arr = json.loads(fp.read_text(encoding="utf-8"))
                    if isinstance(arr, list) and len(arr) > 500:
                        _BIOICONS_INDEX_CACHE = arr
                        return arr
                except (OSError, json.JSONDecodeError) as exc:
                    LOGGER.debug("Bioicons index read skipped: %s", exc)
        cache_dir.mkdir(parents=True, exist_ok=True)
        for u in ("https://cdn.jsdelivr.net/gh/duerrsimon/bioicons@main/static/icons/icons.json", "https://bioicons.com/icons/icons.json"):
            if _deadline_rem() <= 0.8:
                break
            try:
                arr = json.loads(_http_get(u, timeout=4.0).decode("utf-8", errors="replace"))
                if isinstance(arr, list) and arr:
                    (cache_dir / "_bioicons_catalog.json").write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")
                    _BIOICONS_INDEX_CACHE = arr
                    return arr
            except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
                LOGGER.warning("Bioicons catalog fetch failed (%s): %s", u, exc)
        return []


_BIO_SYNONYMS: Dict[str, List[str]] = {
    "lungs": ["lung"], "antibodies": ["antibody", "igg", "immunoglobulin"], "antibody": ["igg", "immunoglobulin"],
    "rbc": ["erythrocyte", "red_blood"], "wbc": ["leukocyte", "monocyte", "lymphocyte"],
    "leukocyte": ["monocyte", "lymphocyte"], "cells": ["cell"], "proteins": ["protein"],
    "vessels": ["vessel", "blood"], "kidneys": ["kidney"], "livers": ["liver"],
    "tissues": ["tissue"], "membranes": ["membrane"], "receptors": ["receptor"],
    "tumors": ["tumor", "tumour", "cancer"], "tumour": ["tumor", "cancer"],
}


def _search_bioicons(cache_dir: pathlib.Path, query: str, max_results: int = 4, download: bool = True) -> List[Dict[str, Any]]:
    """Search 2,829 CC0/CC-BY/MIT scientific SVGs on Bioicons (with stemming & bio-synonyms)."""
    catalog = _load_bioicons_catalog(cache_dir)
    raw_toks = [t for t in re.split(r"[\s,/_-]+", query.lower().strip()) if len(t) >= 2]
    if not catalog or not raw_toks:
        return []
    tok_groups = [
        list(dict.fromkeys([t] + ([t[:-2]] if t.endswith("es") and len(t) > 4 else []) + ([t[:-1]] if t.endswith("s") and len(t) > 3 else []) + _BIO_SYNONYMS.get(t, [])))
        for t in raw_toks
    ]
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for item in catalog:
        nl, cl = str(item.get("name") or "").lower(), str(item.get("category") or "").lower()
        nl_toks = [w for w in re.split(r"[-_\s]+", nl) if w]
        nl_set, cl_set = set(nl_toks), {w for w in re.split(r"[-_\s]+", cl) if w}
        score = 0.0
        for alts in tok_groups:
            best_t = 0.0
            for tok in alts:
                g = tok in _GENERIC_QUERY_WORDS
                if tok == nl: best_t = max(best_t, 8.0)
                elif tok in nl_set: best_t = max(best_t, 1.8 if g else 5.5)
                elif len(tok) >= 4 and any(w.startswith(tok) for w in nl_toks): best_t = max(best_t, 1.2 if g else 3.4)
                elif tok in cl_set: best_t = max(best_t, 0.8 if g else 2.2)
                elif len(tok) >= 5 and any(w.startswith(tok) for w in cl_set): best_t = max(best_t, 0.5 if g else 1.4)
            score += best_t
        if score >= 3.2:
            scored.append((score + (0.4 if str(item.get("license") or "").lower().startswith("cc-0") else 0.0), item))
    scored.sort(key=lambda pair: (-pair[0], len(str(pair[1].get("name") or ""))))
    out: List[Dict[str, Any]] = []
    cache_dir.mkdir(parents=True, exist_ok=True)
    for sc_val, item in scored[: max_results * 2]:
        if _deadline_rem() <= 0.6:
            break
        lic, cat, author, name = str(item.get("license") or "cc-0"), str(item.get("category") or ""), str(item.get("author") or ""), str(item.get("name") or "")
        rel = f"{urllib.parse.quote(lic, safe='')}/{urllib.parse.quote(cat, safe='')}/{urllib.parse.quote(author, safe='')}/{urllib.parse.quote(name, safe='')}.svg"
        svg_url = f"https://cdn.jsdelivr.net/gh/duerrsimon/bioicons@main/static/icons/{rel}"
        local_path = ""
        if download:
            target = cache_dir / f"{_safe_stem(f'{cat}_{author}_{name}', 'bio')}.svg"
            if target.exists() and target.stat().st_size >= 120:
                local_path = str(target)
            else:
                for cand_u in (svg_url, f"https://bioicons.com/icons/{rel}"):
                    if _deadline_rem() <= 0.6:
                        break
                    try:
                        raw = _http_get(cand_u, timeout=4.0)
                        if b"<svg" in raw[:512].lower() and len(raw) <= 320 * 1024 and b"<image" not in raw.lower():
                            target.write_bytes(raw)
                            local_path = str(target)
                            break
                    except (urllib.error.URLError, OSError, TimeoutError) as exc:
                        LOGGER.debug("Bioicons SVG download skipped (%s): %s", cand_u, exc)
            if not local_path:
                continue
        out.append({
            "source": "Bioicons Scientific SVG", "kind": "sci_vector", "query": query,
            "id": f"bioicons:{cat}/{name}", "title": f"{name} ({cat})", "category": cat,
            "author": author, "license": lic.upper(), "relevance": round(sc_val, 1),
            "imageUrl": svg_url, "localPath": local_path, **_svg_viewbox_info(local_path),
        })
        if len(out) >= max_results:
            break
    return out


def _search_wikipedia_media(cache_dir: pathlib.Path, query: str, *, kind: str = "photo", max_results: int = 4, download: bool = True) -> List[Dict[str, Any]]:
    """Fetch scientist-curated photos & clean technical diagrams via English Wikipedia media-list API."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    q_cache = cache_dir / f"{_safe_stem(f'wp_{kind}_{query}', 'wpq')}.json"
    hit = _load_q_cache(q_cache, download, max_results)
    if hit is not None:
        return hit
    if _deadline_rem() <= 0.8:
        return []
    try:
        d1 = _http_get_json(f"https://en.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote(query)}&limit=3&format=json", timeout=4.5)
        titles = d1[1] if isinstance(d1, list) and len(d1) > 1 and isinstance(d1[1], list) else []
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikipedia opensearch failed (%s): %s", query, exc)
        return []
    if not titles and _deadline_rem() > 2.2:
        toks = [t for t in query.split() if len(t) >= 3 and t.lower() not in _WP_STOP_ADJ]
        if len(toks) >= 2:
            shorter = " ".join(toks[:2]) if len(toks) == 2 else " ".join(toks[-2:])
            if shorter.lower() != query.lower():
                return _search_wikipedia_media(cache_dir, shorter, kind=kind, max_results=max_results, download=download)
        return []
    out: List[Dict[str, Any]] = []
    seen_titles: set = set()
    for art_title in titles[:2]:
        if _deadline_rem() <= 0.8 or len(out) >= max_results:
            break
        try:
            d2 = _http_get_json(f"https://en.wikipedia.org/api/rest_v1/page/media-list/{urllib.parse.quote(art_title.replace(' ', '_'))}", timeout=4.5)
        except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
            LOGGER.debug("Wikipedia media-list skipped (%s): %s", art_title, exc)
            continue
        for it in d2.get("items") or []:
            if _deadline_rem() <= 0.6 or len(out) >= max_results:
                break
            if it.get("type") != "image":
                continue
            fname = str(it.get("title") or "").replace("File:", "")
            is_svg = fname.lower().endswith(".svg")
            if not fname or fname in seen_titles or _PHOTO_JUNK_RE.search(fname) or (kind == "svg" and not is_svg) or (kind == "photo" and is_svg):
                continue
            img_u = next((f"https:{s}" if s.startswith("//") else s for e in reversed(it.get("srcset") or []) for s in [str(e.get("src") or "")] if s), "")
            if not img_u:
                continue
            seen_titles.add(fname)
            local_path = _download_cached_media(cache_dir, [img_u], _safe_stem(fname, "wp"), is_svg=is_svg, min_bytes=1024) if download else ""
            if download and not local_path:
                continue
            out.append({
                "source": f"Wikipedia Curated ({art_title})", "kind": "svg" if is_svg else "photo", "query": query,
                "title": fname, "caption": str(((it.get("caption") or {}).get("text") or "")).strip()[:120],
                "license": "CC/PD (Wikimedia)", "imageUrl": img_u, "localPath": local_path,
            })
    _save_q_cache(q_cache, out)
    return out


def _search_iconify_one(cache_dir: pathlib.Path, query: str, max_results: int = 4, download: bool = True, batch: int = 0) -> List[Dict[str, Any]]:
    if _deadline_rem() <= 0.8:
        return []
    start_off = max(0, int(batch or 0)) * max(4, max_results)
    url = f"https://api.iconify.design/search?query={urllib.parse.quote(query)}&limit={min(max_results * 3 + 4, 24)}&start={start_off}"
    try:
        data = _http_get_json(url, timeout=4.5)
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        LOGGER.warning("Iconify search failed (%s): %s", query, exc)
        return []
    collections = data.get("collections") or {}
    out: List[Dict[str, Any]] = []
    cache_dir.mkdir(parents=True, exist_ok=True)
    for icon_id in data.get("icons") or []:
        if _deadline_rem() <= 0.6 or len(out) >= max_results:
            break
        if ":" not in icon_id:
            continue
        pref, name = icon_id.split(":", 1)
        if pref.lower() in _ICONIFY_BLOCKED_PREFIXES:
            continue
        svg_url = f"https://api.iconify.design/{pref}/{name}.svg"
        col_meta = collections.get(pref) or {}
        lic = (col_meta.get("license") or {}).get("spdx") or (col_meta.get("license") or {}).get("title") or "Open Source"
        local_path = ""
        if download:
            try:
                svg_bytes = _http_get(svg_url, timeout=4.0)
                if b"<svg" in svg_bytes[:256].lower():
                    target = cache_dir / f"{_safe_stem(icon_id, 'ico')}.svg"
                    target.write_bytes(svg_bytes)
                    local_path = str(target)
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                LOGGER.debug("Iconify download skipped (%s): %s", svg_url, exc)
        out.append({
            "source": "Iconify Open SVG", "kind": "icon", "query": query, "id": icon_id,
            "title": icon_id, "collection": col_meta.get("name", pref), "license": lic,
            "imageUrl": svg_url, "localPath": local_path,
        })
    return out


def _search_openverse(cache_dir: pathlib.Path, query: str, max_results: int = 4, download: bool = True, batch: int = 0) -> List[Dict[str, Any]]:
    if _deadline_rem() <= 0.8:
        return []
    page_n = max(1, 1 + int(batch or 0))
    url = f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(query)}&page_size={min(max_results * 2, 10)}&page={page_n}"
    try:
        data = _http_get_json(url, timeout=4.5)
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        LOGGER.warning("Openverse search failed (%s): %s", query, exc)
        return []
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: List[Dict[str, Any]] = []
    for item in data.get("results") or []:
        if _deadline_rem() <= 0.6 or len(out) >= max_results:
            break
        dl_url, thumb_url = item.get("url") or item.get("thumbnail") or "", item.get("thumbnail") or item.get("url") or ""
        if not dl_url:
            continue
        title, lic = str(item.get("title") or query)[:80], f"CC-{str(item.get('license') or '').upper()}"
        local_path = _download_cached_media(cache_dir, [dl_url, thumb_url], _safe_stem(title, "ov"), min_bytes=2048) if download else ""
        if download and not local_path:
            continue
        out.append({
            "source": f"Openverse ({item.get('source', 'cc')})", "kind": "photo", "query": query,
            "title": title, "license": lic, "width": item.get("width", 0), "height": item.get("height", 0),
            "imageUrl": dl_url, "pageUrl": item.get("foreign_landing_url", ""), "localPath": local_path,
        })
    return out


def _search_commons_assets(cache_dir: pathlib.Path, query: str, kind: str = "all", max_results: int = 4, download: bool = True, batch: int = 0) -> List[Dict[str, Any]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    b_off = max(0, int(batch or 0))
    q_cache_file = cache_dir / f"{_safe_stem(f'{kind}_b{b_off}_{query}', 'wcq')}.json"
    hit = _load_q_cache(q_cache_file, download, max_results)
    if hit is not None:
        return hit
    if _deadline_rem() <= 0.8:
        return []
    extra = " filetype:svg" if kind == "svg" else (" filetype:bitmap" if kind == "photo" else "")
    q_enc = urllib.parse.quote(f"{query}{extra}".strip())
    off_p = f"&gsroffset={b_off * max(4, max_results)}" if b_off > 0 else ""
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
        f"&gsrsearch={q_enc}&gsrlimit={min(max_results * 2, 10)}{off_p}"
        f"&prop=imageinfo&iiprop=url|extmetadata|size|mime&iiurlwidth=800&format=json"
    )
    try:
        data = _http_get_json(url, timeout=4.5)
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikimedia Commons asset search failed (%s): %s", query, exc)
        return []
    pages = (data.get("query") or {}).get("pages") or {}
    out: List[Dict[str, Any]] = []
    for p in sorted(pages.values(), key=lambda x: int(x.get("index", 999))):
        if _deadline_rem() <= 0.6 or len(out) >= max_results:
            break
        ii = (p.get("imageinfo") or [{}])[0]
        is_svg = "svg" in str(ii.get("mime") or "").lower()
        if (kind == "svg" and not is_svg) or (kind == "photo" and is_svg):
            continue
        dl_url = ii.get("url") if is_svg else (ii.get("thumburl") or ii.get("url") or "")
        title = str(p.get("title") or "").replace("File:", "")
        if not dl_url or _PHOTO_JUNK_RE.search(title) or (kind == "photo" and (int(ii.get("width") or 0) < 220 or int(ii.get("height") or 0) < 160)):
            continue
        lic = ((ii.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value", "CC/PD")
        c_urls = [dl_url] + ([ii.get("url")] if ii.get("url") and ii.get("url") != dl_url and int(ii.get("size") or 0) <= 3_500_000 else [])
        local_path = _download_cached_media(cache_dir, c_urls, _safe_stem(title, "wc"), is_svg=is_svg, min_bytes=256, max_svg=220 * 1024) if download else ""
        out.append({
            "source": "Wikimedia Commons", "kind": "svg" if is_svg else "photo", "query": query, "title": title,
            "license": lic, "width": ii.get("width", 0), "height": ii.get("height", 0),
            "imageUrl": dl_url, "pageUrl": ii.get("descriptionurl", ""), "localPath": local_path,
        })
    if out:
        _save_q_cache(q_cache_file, out)
    elif len(query.split()) >= 3 and _deadline_rem() > 2.2:
        words = [w for w in query.split() if len(w) >= 3]
        spec = [w for w in words if w.lower() not in _GENERIC_QUERY_WORDS]
        shorter = " ".join((spec[:2] if len(spec) >= 2 else (spec[:1] + [w for w in words if w not in spec][:1]) or words[:2]))
        if shorter and shorter.lower() != query.lower():
            return _search_commons_assets(cache_dir, shorter, kind=kind, max_results=max_results, download=download, batch=b_off)
    return out


def _load_specimens_pro() -> List[Dict[str, Any]]:
    """Load and cache built-in unified-style non-bio vector parts from specimens_pro.json."""
    global _SPECIMENS_PRO_CACHE, _SPECIMENS_PRO_MTIME
    sp_path = pathlib.Path(__file__).resolve().parent / "web" / "assets" / "specimens_pro.json"
    with _BIOICONS_LOCK:
        try:
            mt = sp_path.stat().st_mtime if sp_path.exists() else 0.0
            if _SPECIMENS_PRO_CACHE is not None and mt == _SPECIMENS_PRO_MTIME:
                return _SPECIMENS_PRO_CACHE
            if sp_path.exists():
                raw = json.loads(sp_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    _SPECIMENS_PRO_CACHE, _SPECIMENS_PRO_MTIME = raw, mt
                    return raw
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("specimens_pro.json load failed: %s", exc)
        return _SPECIMENS_PRO_CACHE or []


def _parse_vb_meta(vb: str) -> Dict[str, Any]:
    try:
        nums = [float(v) for v in re.split(r"[\s,]+", str(vb or "").strip()) if v]
        if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
            return {"viewBox": str(vb).strip(), "vbW": round(nums[2], 1), "vbH": round(nums[3], 1), "aspect": round(nums[2] / nums[3], 3)}
    except ValueError as exc:
        LOGGER.debug("Specimen viewBox parse skipped (%r): %s", vb, exc)
    return {}


def _search_specimens_pro(cache_dir: pathlib.Path, query: str, max_results: int = 6, download: bool = True) -> List[Dict[str, Any]]:
    """Bilingual ZH/EN search over built-in unified-style non-bio specimens (hci_home/cs_edge_ai/med_device/hardware/ai_algo)."""
    catalog = _load_specimens_pro()
    if not catalog:
        return []
    clauses = [c.strip().lower() for c in re.split(r"[\s,/，、;；]+", query.strip()) if c.strip()]
    if not clauses:
        return []
    clause_groups: List[Tuple[str, List[str], List[str]]] = []
    for cl in clauses:
        direct: List[str] = [cl]
        for w in re.findall(r"[a-z0-9]+", cl):
            if len(w) >= 2:
                direct.append(w)
                if w.endswith("es") and len(w) > 4:
                    direct.append(w[:-2])
                if w.endswith("s") and len(w) > 3:
                    direct.append(w[:-1])
        for cjk in re.findall(r"[\u4e00-\u9fff]{2,}", cl):
            direct.append(cjk)
            if len(cjk) >= 3:
                direct.extend(cjk[i:i + 2] for i in range(0, len(cjk) - 1))
        direct = list(dict.fromkeys(a for a in direct if len(a) >= 2))
        syns = list(dict.fromkeys(s for t in direct for s in _NONBIO_SYNONYMS.get(t, []) if s not in direct and len(s) >= 2))
        clause_groups.append((cl, direct, syns))

    scored: List[Tuple[float, set, Dict[str, Any]]] = []
    for item in catalog:
        sid, cat, name, kw = str(item.get("id") or ""), str(item.get("c") or ""), str(item.get("n") or ""), str(item.get("k") or "")
        nl, kl, sl, cl_low = name.lower(), kw.lower(), sid.lower(), cat.lower()
        nk_toks = {w for w in re.split(r"[\s,/_-]+", f"{kl} {sl}") if w}
        cat_toks = {w for w in re.split(r"[\s,/_-]+", cl_low) if w}
        total, matched_idx = 0.0, set()
        for ci, (raw_cl, direct, syns) in enumerate(clause_groups):
            best = (11.2 if raw_cl in nl else (9.6 if raw_cl in nk_toks else 0.0)) if (len(raw_cl) >= 2 and raw_cl not in _GENERIC_QUERY_WORDS) else 0.0
            hits_d = 0
            for tok in direct:
                g = tok in _GENERIC_QUERY_WORDS
                if tok == nl or tok in nk_toks:
                    best, hits_d = max(best, 2.2 if g else 8.2), hits_d + 1
                elif tok in nl:
                    best, hits_d = max(best, 2.0 if g else 7.6), hits_d + 1
                elif tok in kl:
                    best, hits_d = max(best, 1.5 if g else 6.2), hits_d + 1
                elif len(tok) >= 4 and (tok in sl or any(w.startswith(tok) for w in nk_toks)):
                    best = max(best, 1.0 if g else 4.4)
            for tok in syns:
                if tok in nl or tok in nk_toks or tok in kl:
                    best = max(best, 1.4 if tok in _GENERIC_QUERY_WORDS else 5.4)
                elif tok in cat_toks:
                    best = max(best, 2.0)
            if hits_d >= 2:
                best += min(2.0, 0.8 * (hits_d - 1))
            if best >= 4.0:
                matched_idx.add(ci)
            total += best
        if total >= 4.2:
            total += 2.4 if cl_low in _PRIORITY_SPEC_CATS else (0.6 if cl_low in ("hardware", "ai_algo", "energy_city") else 0.0)
            scored.append((total, matched_idx, item))
    if not scored:
        return []
    scored.sort(key=lambda x: (-x[0], len(str(x[2].get("n") or ""))))
    chosen: List[Tuple[float, Dict[str, Any]]] = []
    used_ids: set = set()
    if len(clause_groups) >= 2:
        for ci in range(len(clause_groups)):
            hit_c = next(((sc, it) for sc, mset, it in scored if ci in mset and str(it.get("id") or "") not in used_ids), None)
            if hit_c:
                chosen.append(hit_c)
                used_ids.add(str(hit_c[1].get("id") or ""))
    for sc, _, it in scored:
        sid = str(it.get("id") or "")
        if sid not in used_ids:
            chosen.append((sc, it))
            used_ids.add(sid)
        if len(chosen) >= max_results:
            break

    out: List[Dict[str, Any]] = []
    if download:
        cache_dir.mkdir(parents=True, exist_ok=True)
    for sc, it in chosen[:max_results]:
        sid, cat, name = str(it.get("id") or ""), str(it.get("c") or ""), str(it.get("n") or "")
        vb, body = str(it.get("vb") or "0 0 120 96"), str(it.get("b") or "")
        local_path = ""
        if download and body:
            target = cache_dir / f"{_safe_stem(sid, 'sp')}.svg"
            try:
                pref = f"sp{hashlib.sha1(sid.encode()).hexdigest()[:5]}_"
                target.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{body.replace("__P__", pref)}</svg>', encoding="utf-8")
                local_path = str(target)
            except OSError as exc:
                LOGGER.debug("Specimen SVG write skipped (%s): %s", sid, exc)
        out.append({
            "source": "SciFigureStudio Pro Specimens", "kind": "specimen", "query": query,
            "id": sid, "specimenId": sid, "title": f"{name} ({cat})", "category": cat,
            "license": str(it.get("lic") or "CC0"), "relevance": round(sc, 1),
            "localPath": local_path, **_parse_vb_meta(vb),
        })
    return out


def _fetch_photo_best(cache_dir: pathlib.Path, sq: str, limit: int, download: bool, batch: int = 0) -> List[Dict[str, Any]]:
    """Curated-first scientific photo retrieval with batch rotation & wall-clock checks."""
    order = (
        (lambda n: _search_openverse(cache_dir, sq, max_results=n, download=download, batch=batch),
         lambda n: _search_commons_assets(cache_dir, sq, kind="photo", max_results=n, download=download, batch=batch),
         lambda n: _search_wikipedia_media(cache_dir, sq, kind="photo", max_results=n, download=download))
        if batch > 0 else
        (lambda n: _search_wikipedia_media(cache_dir, sq, kind="photo", max_results=n, download=download),
         lambda n: _search_openverse(cache_dir, sq, max_results=n, download=download, batch=0),
         lambda n: _search_commons_assets(cache_dir, sq, kind="photo", max_results=n, download=download, batch=0))
    )
    res: List[Dict[str, Any]] = []
    for fn in order:
        if len(res) >= limit or _deadline_rem() <= 0.8:
            break
        res.extend(fn(limit - len(res)))
    return res[:limit]


def _fetch_sci_vector_best(cache_dir: pathlib.Path, sq: str, limit: int, download: bool, batch: int = 0) -> List[Dict[str, Any]]:
    """Unified-style scientific vector retrieval: Pro Specimens -> Bioicons -> Commons SVG -> Iconify."""
    res = _search_specimens_pro(cache_dir, sq, max_results=limit, download=download)
    has_nonbio = any(str(r.get("category") or "") in (_PRIORITY_SPEC_CATS | {"hardware", "ai_algo", "energy_city"}) for r in res)
    if len(res) < limit and not has_nonbio and _deadline_rem() > 0.8:
        res.extend(_search_bioicons(cache_dir, sq, max_results=limit - len(res), download=download))
    if len(res) < limit and _deadline_rem() > 0.8:
        res.extend(_search_commons_assets(cache_dir, sq, kind="svg", max_results=limit - len(res), download=download, batch=batch))
    if len(res) < limit and _deadline_rem() > 0.8:
        res.extend(_search_iconify_one(cache_dir, sq, max_results=limit - len(res), download=download, batch=batch))
    return res[:limit]


def search_visual_assets(
    project_dir: pathlib.Path, query: str, *, kind: str = "all", max_results: int = 6,
    download: bool = True, exclude_urls: Optional[List[str]] = None, batch: int = 0,
) -> Dict[str, Any]:
    """Search Pro Specimens, open-licensed SVGs (Bioicons + Commons), curated photos & Iconify with hard deadline."""
    raw_q = str(query or "").strip()
    if not raw_q:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "检索关键词不能为空。"}
    sub_queries = [q.strip() for q in raw_q.split("|") if q.strip()][:12]
    k, batch_n = str(kind or "all").strip().lower(), max(0, int(batch or 0))
    if batch_n > 0 and len(sub_queries) > 1:
        rot = batch_n % len(sub_queries)
        sub_queries = sub_queries[rot:] + sub_queries[:rot]
    excl_set = {str(x).strip() for x in (exclude_urls or []) if str(x).strip()}
    pool_limit = min(14, max_results + min(8, len(excl_set)))
    cache_dir = project_dir / "drafts" / "ai_search_cache"
    deadline = time.monotonic() + (14.0 if batch_n > 0 else 10.0)
    prev_dl = getattr(_DL_LOCAL, "ts", None)
    _DL_LOCAL.ts = deadline
    results: List[Dict[str, Any]] = []

    def _run_one(sq: str, lim: int) -> List[Dict[str, Any]]:
        _DL_LOCAL.ts = deadline
        if k in ("specimen", "specimens", "part", "parts"):
            return _search_specimens_pro(cache_dir, sq, max_results=lim, download=download)
        if k in ("sci_vector", "bioicon", "scientific"):
            return _fetch_sci_vector_best(cache_dir, sq, lim, download, batch=batch_n)
        if k == "icon":
            sp = _search_specimens_pro(cache_dir, sq, max_results=max(1, lim // 2), download=download)
            if len(sp) >= lim or _deadline_rem(deadline) <= 0.8:
                return sp[:lim]
            bio = [] if (sp or batch_n > 0) else _search_bioicons(cache_dir, sq, max_results=max(1, (lim - len(sp)) // 2), download=download)
            rem = max(0, lim - len(sp) - len(bio))
            return (sp + bio + (_search_iconify_one(cache_dir, sq, max_results=rem, download=download, batch=batch_n) if rem and _deadline_rem(deadline) > 0.8 else []))[:lim]
        if k == "svg":
            sp = _search_specimens_pro(cache_dir, sq, max_results=max(1, lim // 2), download=download)
            bio = [] if (sp or batch_n > 0 or _deadline_rem(deadline) <= 0.8) else _search_bioicons(cache_dir, sq, max_results=max(1, lim // 2), download=download)
            rem = max(0, lim - len(sp) - len(bio))
            return (sp + bio + (_search_commons_assets(cache_dir, sq, kind="svg", max_results=rem, download=download, batch=batch_n) if rem and _deadline_rem(deadline) > 0.8 else []))[:lim]
        if k in ("photo", "illustration", "diagram", "sci_photo"):
            return _fetch_photo_best(cache_dir, sq, lim, download, batch=batch_n)
        sp = _search_specimens_pro(cache_dir, sq, max_results=lim, download=download)
        if sp and batch_n == 0:
            keep = sp[: max(2, min(len(sp), lim - (0 if not download and len(sp) >= lim else 2)))]
            rem = max(0, lim - len(keep))
            return keep + (_fetch_photo_best(cache_dir, sq, rem, download, batch=batch_n) if rem > 0 and _deadline_rem(deadline) > 0.8 else [])
        half = max(2, lim // 2)
        vec = _fetch_sci_vector_best(cache_dir, sq, half, download, batch=batch_n)
        return vec + (_fetch_photo_best(cache_dir, sq, max(1, lim - len(vec)), download, batch=batch_n) if _deadline_rem(deadline) > 0.8 else [])

    try:
        if len(sub_queries) > 1:
            per_q = max(1, min(3, max_results))
            workers = 2 if k in ("photo", "illustration", "diagram", "sci_photo", "svg") else min(6, len(sub_queries))
            pool = ThreadPoolExecutor(max_workers=workers)
            try:
                futs = [pool.submit(_run_one, sq, per_q) for sq in sub_queries]
                for fut in as_completed(futs, timeout=max(0.5, _deadline_rem(deadline))):
                    try:
                        results.extend(fut.result())
                    except Exception as exc:
                        LOGGER.warning("Batch asset search item failed: %s", exc)
            except TimeoutError:
                LOGGER.info("Batch asset search hit wall-clock deadline for %r", raw_q)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)
        else:
            results.extend(_run_one(sub_queries[0], pool_limit))
    finally:
        _DL_LOCAL.ts = prev_dl

    if excl_set:
        results = [it for it in results if not any(str(it.get(fk) or "").strip() in excl_set for fk in ("url", "imageUrl", "localPath", "id"))]
    timed_out = time.monotonic() >= deadline - 0.6
    if not results and k not in ("specimen", "specimens"):
        # Graceful local specimen fallback when remote hosts are unreachable or exhausted
        for sp_hit in _search_specimens_pro(cache_dir, sub_queries[0], max_results=max_results, download=download):
            if not excl_set or str(sp_hit.get("id") or "") not in excl_set:
                results.append(sp_hit)
    top = results[:max_results]
    notice = ""
    if timed_out:
        notice = "部分在线素材源响应超时，已优先展示在时限内获取及本地内置的可用素材。" if top else "在线素材源响应超时，请稍后重试或切换至本地科研组件库。"
    elif batch_n > 0 and not top:
        notice = "当前检索词暂无更多新批次在线素材，建议微调关键词或直接选用本地矢量组件。"
    return {
        "ok": True, "mode": "asset", "kind": k, "query": raw_q, "batch": batch_n, "timedOut": timed_out, "notice": notice,
        "excludedCount": len(excl_set), "hasMore": len(results) > len(top), "count": len(top), "results": top,
    }


def _lonlat_to_tile_f(lon: float, lat: float, zoom: int) -> Tuple[float, float]:
    lat_r = math.radians(max(-85.0511, min(85.0511, lat)))
    n = 2.0 ** zoom
    return (lon + 180.0) / 360.0 * n, (1.0 - math.log(math.tan(lat_r) + 1.0 / math.cos(lat_r)) / math.pi) / 2.0 * n


def fetch_basemap_tile(project_dir: pathlib.Path, bbox: List[float], *, style: str = "street_gray", zoom: Optional[int] = None) -> Dict[str, Any]:
    """Fetch & stitch real keyless open-access raster map tiles cropped strictly to [lon0, lat0, lon1, lat1]."""
    from PIL import Image, ImageEnhance, ImageOps

    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "bbox must be [lon_min, lat_min, lon_max, lat_max]"}
    lon0, lat0, lon1, lat1 = [float(v) for v in bbox]
    if lon1 <= lon0 or lat1 <= lat0:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Invalid bbox ordering"}
    st_key = str(style or "street_gray").strip().lower()
    prov = TILE_PROVIDERS.get(st_key) or TILE_PROVIDERS["street_gray"]
    if zoom is None:
        z = next((cz for cz in range(14, 0, -1) if (int(math.floor(_lonlat_to_tile_f(lon1, lat0, cz)[0])) - int(math.floor(_lonlat_to_tile_f(lon0, lat1, cz)[0])) + 1) * (int(math.floor(_lonlat_to_tile_f(lon1, lat0, cz)[1])) - int(math.floor(_lonlat_to_tile_f(lon0, lat1, cz)[1])) + 1) <= 16), 2)
    else:
        z = max(1, min(15, int(zoom)))
    while True:
        x0f, y_top_f = _lonlat_to_tile_f(lon0, lat1, z)
        x1f, y_bot_f = _lonlat_to_tile_f(lon1, lat0, z)
        tx0, tx1, ty0, ty1 = int(math.floor(x0f)), int(math.floor(x1f)), int(math.floor(y_top_f)), int(math.floor(y_bot_f))
        if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) <= 25 or z <= 1:
            break
        z -= 1

    n_max, coords, tile_imgs, dl_tile = 2 ** z, [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)], {}, time.monotonic() + 10.0

    def _get_one(tx: int, ty: int) -> Tuple[Tuple[int, int], Any]:
        u = prov["url"].format(z=z, x=tx % n_max, y=max(0, min(n_max - 1, ty)))
        return (tx, ty), Image.open(io.BytesIO(_http_get(u, timeout=4.5, deadline=dl_tile))).convert("RGBA")

    pool = ThreadPoolExecutor(max_workers=6)
    try:
        for fut in as_completed([pool.submit(_get_one, tx, ty) for tx, ty in coords], timeout=10.0):
            try:
                k_xy, im = fut.result()
                tile_imgs[k_xy] = im
            except Exception as exc:
                LOGGER.warning("Basemap tile fetch failed: %s", exc)
    except TimeoutError:
        LOGGER.warning("Basemap tile fetch hit 10s deadline")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if not tile_imgs:
        return {"ok": False, "code": "ERR_NETWORK", "error": f"Failed to download basemap tiles for style={st_key}"}

    tw, th = 256, 256
    canvas = Image.new("RGBA", ((tx1 - tx0 + 1) * tw, (ty1 - ty0 + 1) * th), (240, 244, 248, 255))
    for (tx, ty), im in tile_imgs.items():
        canvas.paste(im.resize((tw, th)), ((tx - tx0) * tw, (ty - ty0) * th))
    px0, py0, px1, py1 = int(round((x0f - tx0) * tw)), int(round((y_top_f - ty0) * th)), int(round((x1f - tx0) * tw)), int(round((y_bot_f - ty0) * th))
    cropped = canvas.crop((max(0, px0), max(0, py0), min(canvas.width, max(px0 + 4, px1)), min(canvas.height, max(py0 + 4, py1))))
    if prov.get("grayscale"):
        cropped = ImageEnhance.Contrast(ImageOps.grayscale(cropped.convert("RGB"))).enhance(1.15).convert("RGBA")
    elif prov.get("contrast"):
        cropped = ImageEnhance.Contrast(cropped.convert("RGB")).enhance(float(prov["contrast"])).convert("RGBA")
    cache_dir = project_dir / "drafts" / "ai_search_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / f"basemap_{st_key}_z{z}_{hashlib.sha1(f'{st_key}|{z}|{lon0:.4f},{lat0:.4f},{lon1:.4f},{lat1:.4f}'.encode()).hexdigest()[:8]}.png"
    cropped.save(out_path, format="PNG")
    return {
        "ok": True, "mode": "map_tile", "style": st_key, "zoom": z, "bbox": [lon0, lat0, lon1, lat1],
        "width": cropped.width, "height": cropped.height, "tilesFetched": len(tile_imgs), "attribution": prov["attr"], "localPath": str(out_path),
    }
