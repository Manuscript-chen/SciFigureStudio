"""Fast open-licensed scientific illustration, vector & geospatial basemap search for SciFigureStudio.

Provides domain-agnostic built-in search modes invoked via /api/ai/search and studio_tools.py:
1. `search_visual_assets`:
   - Bioicons Live Catalog (2,829 Illustrator-grade CC0/CC-BY/MIT scientific SVGs, cached locally)
   - Wikipedia Encyclopedic Media-List (human-curated scientific photos & engineering diagrams, zero 429)
   - Openverse (CC0/CC-BY photographs & illustrations) + Wikimedia Commons (relevance-ranked)
   - Iconify (200k+ lightweight UI SVGs as fallback) with parallel pipe-batching (`q1|q2|q3`)
2. `fetch_basemap_tile`:
   - 100% keyless open-access geospatial tile providers (ESRI World Light/Dark Gray Base,
     ESRI World Ocean Bathymetry, ESRI World Imagery, OpenStreetMap, plus grayscale urban street mode)
     stitched and cropped strictly to [lon_min, lat_min, lon_max, lat_max].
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
_BIOICONS_LOCK = threading.Lock()
_WIKIMEDIA_LOCK = threading.Lock()
_WIKIMEDIA_LAST_TS = 0.0

TILE_PROVIDERS: Dict[str, Dict[str, Any]] = {
    "light_gray": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Light Gray Base",
    },
    "positron_nolabels": {
        "url": "https://a.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}.png",
        "attr": "CARTO Positron (No Labels)",
    },
    "positron": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Light Gray Base",
    },
    "dark_gray": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Dark Gray Base",
    },
    "dark_nolabels": {
        "url": "https://a.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}.png",
        "attr": "CARTO Dark Matter (No Labels)",
    },
    "street_nolabels": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Light Gray Base (Unlabeled Urban Road Network)",
        "contrast": 1.35,
    },
    "street_gray": {
        "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attr": "OpenStreetMap Contributors (Grayscale Street Layer)",
        "grayscale": True,
    },
    "voyager_nolabels": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Street Map",
    },
    "ocean_bathymetry": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Ocean Base (GEBCO/NOAA)",
    },
    "world_physical": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Physical_Map/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Physical Map (US NPS)",
    },
    "satellite": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "attr": "ESRI World Imagery",
    },
    "osm": {
        "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attr": "OpenStreetMap Contributors",
    },
}


def _http_get(url: str, timeout: int = 9) -> bytes:
    global _WIKIMEDIA_LAST_TS
    is_wm = "wikimedia.org" in url
    attempts = 3 if is_wm else 1
    for attempt in range(attempts):
        if is_wm:
            with _WIKIMEDIA_LOCK:
                wait = 0.75 - (time.monotonic() - _WIKIMEDIA_LAST_TS)
                if wait > 0:
                    time.sleep(wait)
                _WIKIMEDIA_LAST_TS = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt + 1 < attempts:
                ra = exc.headers.get("Retry-After") if exc.headers else None
                delay = min(6.0, float(ra)) if (ra and ra.isdigit()) else (1.8 * (attempt + 1))
                time.sleep(delay)
                continue
            raise
    raise urllib.error.URLError("HTTP retry exhausted")


def _http_get_json(url: str, timeout: int = 9) -> Dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout).decode("utf-8", errors="replace"))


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


def _load_bioicons_catalog(cache_dir: pathlib.Path) -> List[Dict[str, Any]]:
    """Fetch & locally cache the 2,800+ open-licensed Bioicons scientific SVG catalog (7-day TTL)."""
    global _BIOICONS_INDEX_CACHE
    with _BIOICONS_LOCK:
        if _BIOICONS_INDEX_CACHE is not None:
            return _BIOICONS_INDEX_CACHE
        cache_dir.mkdir(parents=True, exist_ok=True)
        idx_file = cache_dir / "_bioicons_catalog.json"
        if idx_file.exists() and (time.time() - idx_file.stat().st_mtime) < 7 * 86400:
            try:
                arr = json.loads(idx_file.read_text(encoding="utf-8"))
                if isinstance(arr, list) and len(arr) > 500:
                    _BIOICONS_INDEX_CACHE = arr
                    return arr
            except (OSError, json.JSONDecodeError) as exc:
                LOGGER.debug("Bioicons index cache read skipped: %s", exc)
        try:
            raw = _http_get("https://bioicons.com/icons/icons.json", timeout=10)
            arr = json.loads(raw.decode("utf-8", errors="replace"))
            if isinstance(arr, list) and arr:
                idx_file.write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")
                _BIOICONS_INDEX_CACHE = arr
                return arr
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            LOGGER.warning("Bioicons live catalog fetch failed: %s", exc)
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
    """Search 2,829 Illustrator-grade CC0/CC-BY/MIT scientific SVGs on Bioicons (with stemming & bio-synonyms)."""
    catalog = _load_bioicons_catalog(cache_dir)
    if not catalog:
        return []
    raw_toks = [t for t in re.split(r"[\s,/_-]+", query.lower().strip()) if len(t) >= 2]
    if not raw_toks:
        return []
    tok_groups: List[List[str]] = []
    for tok in raw_toks:
        alts = [tok]
        if tok.endswith("es") and len(tok) > 4:
            alts.append(tok[:-2])
        if tok.endswith("s") and len(tok) > 3:
            alts.append(tok[:-1])
        alts.extend(_BIO_SYNONYMS.get(tok, []))
        tok_groups.append(list(dict.fromkeys(alts)))
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for item in catalog:
        name = str(item.get("name") or "")
        cat = str(item.get("category") or "")
        nl, cl = name.lower(), cat.lower()
        nl_toks = [w for w in re.split(r"[-_\s]+", nl) if w]
        nl_set = set(nl_toks)
        cl_set = {w for w in re.split(r"[-_\s]+", cl) if w}
        score = 0.0
        for alts in tok_groups:
            best_t = 0.0
            for tok in alts:
                is_gen = tok in _GENERIC_QUERY_WORDS
                if tok == nl:
                    best_t = max(best_t, 8.0)
                elif tok in nl_set:
                    best_t = max(best_t, 5.5 if not is_gen else 1.8)
                elif len(tok) >= 4 and any(w.startswith(tok) for w in nl_toks):
                    best_t = max(best_t, 3.4 if not is_gen else 1.2)
                elif tok in cl_set:
                    best_t = max(best_t, 2.2 if not is_gen else 0.8)
                elif len(tok) >= 5 and any(w.startswith(tok) for w in cl_set):
                    best_t = max(best_t, 1.4 if not is_gen else 0.5)
            score += best_t
        if score >= 3.2:
            if str(item.get("license") or "").lower().startswith("cc-0"):
                score += 0.4
            scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], len(str(pair[1].get("name") or ""))))
    out: List[Dict[str, Any]] = []
    cache_dir.mkdir(parents=True, exist_ok=True)
    for sc_val, item in scored[: max_results * 2]:
        lic = str(item.get("license") or "cc-0")
        cat = str(item.get("category") or "")
        author = str(item.get("author") or "")
        name = str(item.get("name") or "")
        svg_url = (
            f"https://bioicons.com/icons/{urllib.parse.quote(lic)}/"
            f"{urllib.parse.quote(cat)}/{urllib.parse.quote(author)}/{urllib.parse.quote(name)}.svg"
        )
        local_path = ""
        if download:
            target = cache_dir / f"{_safe_stem(f'{cat}_{author}_{name}', 'bio')}.svg"
            if target.exists() and target.stat().st_size >= 120:
                local_path = str(target)
            else:
                try:
                    raw = _http_get(svg_url, timeout=8)
                    if b"<svg" in raw[:512] and len(raw) <= 320 * 1024 and b"<image" not in raw.lower():
                        target.write_bytes(raw)
                        local_path = str(target)
                except (urllib.error.URLError, OSError) as exc:
                    LOGGER.debug("Bioicons SVG download skipped (%s): %s", svg_url, exc)
            if not local_path:
                continue
        out.append({
            "source": "Bioicons Scientific SVG",
            "kind": "sci_vector",
            "query": query,
            "id": f"bioicons:{cat}/{name}",
            "title": f"{name} ({cat})",
            "category": cat,
            "author": author,
            "license": lic.upper(),
            "relevance": round(sc_val, 1),
            "imageUrl": svg_url,
            "localPath": local_path,
            **_svg_viewbox_info(local_path),
        })
        if len(out) >= max_results:
            break
    return out


def _search_wikipedia_media(
    cache_dir: pathlib.Path,
    query: str,
    *,
    kind: str = "photo",
    max_results: int = 4,
    download: bool = True,
) -> List[Dict[str, Any]]:
    """Fetch scientist-curated photos & clean technical diagrams via English Wikipedia media-list API."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    q_cache = cache_dir / f"{_safe_stem(f'wp_{kind}_{query}', 'wpq')}.json"
    if q_cache.exists() and (time.time() - q_cache.stat().st_mtime) < 86400:
        try:
            cached = json.loads(q_cache.read_text(encoding="utf-8"))
            if isinstance(cached, list) and cached and all(not download or (r.get("localPath") and pathlib.Path(r["localPath"]).exists()) for r in cached[:max_results]):
                return cached[:max_results]
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.debug("Wikipedia media cache read skipped: %s", exc)
    try:
        u1 = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote(query)}&limit=3&format=json"
        d1 = _http_get_json(u1, timeout=8)
        titles = d1[1] if isinstance(d1, list) and len(d1) > 1 and isinstance(d1[1], list) else []
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikipedia opensearch failed (%s): %s", query, exc)
        return []
    if not titles:
        # Retry with core nouns (drop leading color/preposition modifiers so "black smart ring on finger" != "black smart")
        toks = [t for t in query.split() if len(t) >= 3 and t.lower() not in _WP_STOP_ADJ]
        if len(toks) >= 2:
            shorter = " ".join(toks[:2]) if len(toks) == 2 else " ".join(toks[-2:])
            if shorter.lower() != query.lower():
                return _search_wikipedia_media(cache_dir, shorter, kind=kind, max_results=max_results, download=download)
        return []
    out: List[Dict[str, Any]] = []
    seen_titles: set = set()
    for art_title in titles[:2]:
        slug = urllib.parse.quote(art_title.replace(" ", "_"))
        try:
            d2 = _http_get_json(f"https://en.wikipedia.org/api/rest_v1/page/media-list/{slug}", timeout=8)
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            LOGGER.debug("Wikipedia media-list skipped (%s): %s", art_title, exc)
            continue
        for it in d2.get("items") or []:
            if it.get("type") != "image":
                continue
            fname = str(it.get("title") or "").replace("File:", "")
            if not fname or fname in seen_titles or _PHOTO_JUNK_RE.search(fname):
                continue
            is_svg = fname.lower().endswith(".svg")
            if kind == "svg" and not is_svg:
                continue
            if kind == "photo" and is_svg:
                continue
            srcset = it.get("srcset") or []
            img_u = ""
            for entry in reversed(srcset):
                s = str(entry.get("src") or "")
                if s:
                    img_u = f"https:{s}" if s.startswith("//") else s
                    break
            if not img_u:
                continue
            seen_titles.add(fname)
            local_path = ""
            if download:
                stem = _safe_stem(fname, "wp")
                for ex_ext in (".svg", ".jpg", ".png", ".webp"):
                    cand = cache_dir / f"{stem}{ex_ext}"
                    if cand.exists() and cand.stat().st_size >= 512:
                        local_path = str(cand)
                        break
                if not local_path:
                    try:
                        raw = _http_get(img_u, timeout=10)
                        if len(raw) >= 1024:
                            ext = (
                                ".svg" if (is_svg and b"<svg" in raw[:512] and len(raw) <= 320 * 1024) else
                                ".jpg" if raw[:3] == b"\xff\xd8\xff" else
                                ".png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else
                                ".webp" if (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP") else ""
                            )
                            if ext:
                                target = cache_dir / f"{stem}{ext}"
                                target.write_bytes(raw)
                                local_path = str(target)
                    except (urllib.error.URLError, OSError) as exc:
                        LOGGER.debug("Wikipedia media download skipped (%s): %s", img_u, exc)
                if not local_path:
                    continue
            caption = str(((it.get("caption") or {}).get("text") or "")).strip()[:120]
            out.append({
                "source": f"Wikipedia Curated ({art_title})",
                "kind": "svg" if is_svg else "photo",
                "query": query,
                "title": fname,
                "caption": caption,
                "license": "CC/PD (Wikimedia)",
                "imageUrl": img_u,
                "localPath": local_path,
            })
            if len(out) >= max_results:
                break
        if len(out) >= max_results:
            break
    if out and any(r.get("localPath") for r in out):
        try:
            q_cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            LOGGER.debug("Wikipedia media cache write skipped: %s", exc)
    return out


def _search_iconify_one(cache_dir: pathlib.Path, query: str, max_results: int = 4, download: bool = True) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(query)
    url = f"https://api.iconify.design/search?query={q_enc}&limit={min(max_results * 3 + 4, 24)}"
    try:
        data = _http_get_json(url, timeout=8)
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Iconify search failed (%s): %s", query, exc)
        return []
    icons = data.get("icons") or []
    collections = data.get("collections") or {}
    out: List[Dict[str, Any]] = []
    cache_dir.mkdir(parents=True, exist_ok=True)
    for icon_id in icons:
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
                svg_bytes = _http_get(svg_url, timeout=6)
                if b"<svg" in svg_bytes[:256]:
                    target = cache_dir / f"{_safe_stem(icon_id, 'ico')}.svg"
                    target.write_bytes(svg_bytes)
                    local_path = str(target)
            except (urllib.error.URLError, OSError) as exc:
                LOGGER.debug("Iconify download skipped (%s): %s", svg_url, exc)
        out.append({
            "source": "Iconify Open SVG",
            "kind": "icon",
            "query": query,
            "id": icon_id,
            "title": icon_id,
            "collection": col_meta.get("name", pref),
            "license": lic,
            "imageUrl": svg_url,
            "localPath": local_path,
        })
        if len(out) >= max_results:
            break
    return out


def _search_openverse(cache_dir: pathlib.Path, query: str, max_results: int = 4, download: bool = True) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(query)
    url = f"https://api.openverse.org/v1/images/?q={q_enc}&page_size={min(max_results * 2, 10)}"
    try:
        data = _http_get_json(url, timeout=9)
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Openverse search failed (%s): %s", query, exc)
        return []
    cache_dir.mkdir(parents=True, exist_ok=True)
    out: List[Dict[str, Any]] = []
    for item in data.get("results") or []:
        dl_url = item.get("url") or item.get("thumbnail") or ""
        thumb_url = item.get("thumbnail") or dl_url
        if not dl_url:
            continue
        title = str(item.get("title") or query)[:80]
        lic = f"CC-{str(item.get('license') or '').upper()}"
        local_path = ""
        if download:
            for cand_u in (dl_url, thumb_url):
                if not cand_u:
                    continue
                try:
                    raw = _http_get(cand_u, timeout=7)
                    if len(raw) < 2048:
                        continue
                    ext = ".jpg" if raw[:3] == b"\xff\xd8\xff" else (".png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else (".webp" if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" else ""))
                    if ext:
                        target = cache_dir / f"{_safe_stem(title, 'ov')}{ext}"
                        target.write_bytes(raw)
                        local_path = str(target)
                        break
                except (urllib.error.URLError, OSError) as exc:
                    LOGGER.debug("Openverse download skipped (%s): %s", cand_u, exc)
        if download and not local_path:
            continue
        out.append({
            "source": f"Openverse ({item.get('source', 'cc')})",
            "kind": "photo",
            "query": query,
            "title": title,
            "license": lic,
            "width": item.get("width", 0),
            "height": item.get("height", 0),
            "imageUrl": dl_url,
            "pageUrl": item.get("foreign_landing_url", ""),
            "localPath": local_path,
        })
        if len(out) >= max_results:
            break
    return out


def _search_commons_assets(
    cache_dir: pathlib.Path,
    query: str,
    kind: str = "all",
    max_results: int = 4,
    download: bool = True,
) -> List[Dict[str, Any]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    q_cache_file = cache_dir / f"{_safe_stem(f'{kind}_{query}', 'wcq')}.json"
    if q_cache_file.exists() and (time.time() - q_cache_file.stat().st_mtime) < 86400:
        try:
            cached = json.loads(q_cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, list) and cached and all(not download or (r.get("localPath") and pathlib.Path(r["localPath"]).exists()) for r in cached[:max_results]):
                return cached[:max_results]
        except (OSError, json.JSONDecodeError) as exc:
            LOGGER.debug("Commons query cache read skipped: %s", exc)
    extra = " filetype:svg" if kind == "svg" else (" filetype:bitmap" if kind == "photo" else "")
    q_enc = urllib.parse.quote(f"{query}{extra}".strip())
    # Use standard pre-cached Wikimedia thumbnail bucket (800px) to avoid dynamic-scaler HTTP 429s
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
        f"&gsrsearch={q_enc}&gsrlimit={min(max_results * 2, 10)}"
        f"&prop=imageinfo&iiprop=url|extmetadata|size|mime&iiurlwidth=800&format=json"
    )
    try:
        data = _http_get_json(url, timeout=11)
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikimedia Commons asset search failed (%s): %s", query, exc)
        return []
    pages = (data.get("query") or {}).get("pages") or {}
    out: List[Dict[str, Any]] = []
    for p in sorted(pages.values(), key=lambda x: int(x.get("index", 999))):
        ii = (p.get("imageinfo") or [{}])[0]
        mime = str(ii.get("mime") or "")
        is_svg = "svg" in mime.lower()
        if kind == "svg" and not is_svg:
            continue
        if kind == "photo" and is_svg:
            continue
        dl_url = ii.get("url") if is_svg else (ii.get("thumburl") or ii.get("url") or "")
        if not dl_url:
            continue
        meta = ii.get("extmetadata") or {}
        title = str(p.get("title") or "").replace("File:", "")
        if _PHOTO_JUNK_RE.search(title):
            continue
        if kind == "photo" and (int(ii.get("width") or 0) < 220 or int(ii.get("height") or 0) < 160):
            continue
        lic = (meta.get("LicenseShortName") or {}).get("value", "CC/PD")
        local_path = ""
        if download:
            stem = _safe_stem(title, "wc")
            for existing_ext in (".svg", ".jpg", ".png", ".webp"):
                cand = cache_dir / f"{stem}{existing_ext}"
                if cand.exists() and cand.stat().st_size >= 256:
                    local_path = str(cand)
                    break
            if not local_path:
                for cand_url in ([dl_url] + ([ii.get("url")] if ii.get("url") and ii.get("url") != dl_url and int(ii.get("size") or 0) <= 3_500_000 else [])):
                    try:
                        raw = _http_get(cand_url, timeout=10)
                        if len(raw) >= 256:
                            if is_svg and b"<svg" in raw[:512]:
                                if len(raw) > 220 * 1024:
                                    continue
                                ext = ".svg"
                            elif raw[:3] == b"\xff\xd8\xff":
                                ext = ".jpg"
                            elif raw[:8] == b"\x89PNG\r\n\x1a\n":
                                ext = ".png"
                            elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
                                ext = ".webp"
                            else:
                                ext = ""
                            if ext:
                                target = cache_dir / f"{stem}{ext}"
                                target.write_bytes(raw)
                                local_path = str(target)
                                break
                    except (urllib.error.URLError, OSError) as exc:
                        LOGGER.debug("Commons download skipped (%s): %s", cand_url, exc)
        out.append({
            "source": "Wikimedia Commons",
            "kind": "svg" if is_svg else "photo",
            "query": query,
            "title": title,
            "license": lic,
            "width": ii.get("width", 0),
            "height": ii.get("height", 0),
            "imageUrl": dl_url,
            "pageUrl": ii.get("descriptionurl", ""),
            "localPath": local_path,
        })
        if len(out) >= max_results:
            break
    if out and any(r.get("localPath") for r in out):
        try:
            q_cache_file.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            LOGGER.debug("Commons query cache write skipped: %s", exc)
    elif not out and len(query.split()) >= 3:
        # Keep the most domain-specific front tokens (never drop core nouns like 'heliostat' to keep 'power tower')
        words = [w for w in query.split() if len(w) >= 3]
        spec = [w for w in words if w.lower() not in _GENERIC_QUERY_WORDS]
        shorter = " ".join((spec[:2] if len(spec) >= 2 else (spec[:1] + [w for w in words if w not in spec][:1]) or words[:2]))
        if shorter and shorter.lower() != query.lower():
            return _search_commons_assets(cache_dir, shorter, kind=kind, max_results=max_results, download=download)
    return out


def _fetch_photo_best(cache_dir: pathlib.Path, sq: str, limit: int, download: bool) -> List[Dict[str, Any]]:
    """Curated-first scientific/domain photo retrieval: Wikipedia Media -> Openverse -> Wikimedia Commons."""
    res = _search_wikipedia_media(cache_dir, sq, kind="photo", max_results=limit, download=download)
    if len(res) < limit:
        res.extend(_search_openverse(cache_dir, sq, max_results=limit - len(res), download=download))
    if len(res) < limit:
        res.extend(_search_commons_assets(cache_dir, sq, kind="photo", max_results=limit - len(res), download=download))
    return res[:limit]


def _fetch_sci_vector_best(cache_dir: pathlib.Path, sq: str, limit: int, download: bool) -> List[Dict[str, Any]]:
    """Illustrator-grade scientific vector retrieval: Bioicons (2,829 SVGs) -> Wikipedia/Commons SVGs -> Iconify."""
    res = _search_bioicons(cache_dir, sq, max_results=limit, download=download)
    if len(res) < limit:
        res.extend(_search_commons_assets(cache_dir, sq, kind="svg", max_results=limit - len(res), download=download))
    if len(res) < limit:
        res.extend(_search_iconify_one(cache_dir, sq, max_results=limit - len(res), download=download))
    return res[:limit]


def search_visual_assets(
    project_dir: pathlib.Path,
    query: str,
    *,
    kind: str = "all",
    max_results: int = 6,
    download: bool = True,
    exclude_urls: Optional[List[str]] = None,
    batch: int = 0,
) -> Dict[str, Any]:
    """Search open-licensed scientific SVGs (Bioicons 2,829 + Commons), curated domain photos (Wikipedia + Openverse) & Iconify.

    Supports pipe-separated batch queries (`q1|q2|q3`) executed in parallel, plus next-batch exclusion.
    """
    raw_q = str(query or "").strip()
    if not raw_q:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Asset search query cannot be empty."}
    sub_queries = [q.strip() for q in raw_q.split("|") if q.strip()][:12]
    k = str(kind or "all").strip().lower()
    batch_n = max(0, int(batch or 0))
    excl_set = {str(x).strip() for x in (exclude_urls or []) if str(x).strip()}
    pool_limit = min(30, max_results + len(excl_set) + batch_n * max_results)
    cache_dir = project_dir / "drafts" / "ai_search_cache"
    results: List[Dict[str, Any]] = []

    if len(sub_queries) > 1:
        per_q = max(1, min(3, max_results))
        def _run_one(sq: str) -> List[Dict[str, Any]]:
            if k in ("sci_vector", "bioicon", "scientific"):
                return _fetch_sci_vector_best(cache_dir, sq, per_q, download)
            if k == "icon":
                bio = _search_bioicons(cache_dir, sq, max_results=per_q, download=download)
                return bio if bio else _search_iconify_one(cache_dir, sq, max_results=per_q, download=download)
            if k == "svg":
                bio = _search_bioicons(cache_dir, sq, max_results=max(1, per_q // 2), download=download)
                rem = max(1, per_q - len(bio))
                return (bio + _search_commons_assets(cache_dir, sq, kind="svg", max_results=rem, download=download))[:per_q]
            if k in ("photo", "illustration", "diagram", "sci_photo"):
                return _fetch_photo_best(cache_dir, sq, per_q, download)
            return _fetch_sci_vector_best(cache_dir, sq, per_q, download)

        workers = 2 if k in ("photo", "illustration", "diagram", "sci_photo", "svg") else min(6, len(sub_queries))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_run_one, sq) for sq in sub_queries]
            for fut in as_completed(futs):
                try:
                    results.extend(fut.result())
                except Exception as exc:
                    LOGGER.warning("Batch asset search item failed: %s", exc)
    else:
        sq = sub_queries[0]
        if k in ("sci_vector", "bioicon", "scientific"):
            results.extend(_fetch_sci_vector_best(cache_dir, sq, pool_limit, download))
        elif k == "icon":
            bio = _search_bioicons(cache_dir, sq, max_results=max(1, pool_limit // 2), download=download)
            results.extend(bio)
            rem = max(0, pool_limit - len(results))
            if rem > 0:
                results.extend(_search_iconify_one(cache_dir, sq, max_results=rem, download=download))
        elif k == "svg":
            bio = _search_bioicons(cache_dir, sq, max_results=max(1, pool_limit // 2), download=download)
            results.extend(bio)
            rem = max(0, pool_limit - len(results))
            if rem > 0:
                results.extend(_search_commons_assets(cache_dir, sq, kind="svg", max_results=rem, download=download))
        elif k in ("photo", "illustration", "diagram", "sci_photo"):
            results.extend(_fetch_photo_best(cache_dir, sq, pool_limit, download))
        else:
            half = max(2, pool_limit // 2)
            results.extend(_fetch_sci_vector_best(cache_dir, sq, half, download))
            results.extend(_fetch_photo_best(cache_dir, sq, max(1, pool_limit - len(results)), download))

    if excl_set:
        results = [
            it for it in results
            if not any(str(it.get(fk) or "").strip() in excl_set for fk in ("url", "imageUrl", "localPath", "id"))
        ]
    top = results[:max_results]
    return {
        "ok": True,
        "mode": "asset",
        "kind": k,
        "query": raw_q,
        "batch": batch_n,
        "excludedCount": len(excl_set),
        "hasMore": len(results) > len(top),
        "count": len(top),
        "results": top,
    }


def _lonlat_to_tile_f(lon: float, lat: float, zoom: int) -> Tuple[float, float]:
    lat_c = max(-85.0511, min(85.0511, lat))
    lat_r = math.radians(lat_c)
    n = 2.0 ** zoom
    xt = (lon + 180.0) / 360.0 * n
    yt = (1.0 - math.log(math.tan(lat_r) + 1.0 / math.cos(lat_r)) / math.pi) / 2.0 * n
    return xt, yt


def fetch_basemap_tile(
    project_dir: pathlib.Path,
    bbox: List[float],
    *,
    style: str = "street_gray",
    zoom: Optional[int] = None,
) -> Dict[str, Any]:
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
        chosen_z = 2
        for z in range(14, 0, -1):
            x0f, y1f = _lonlat_to_tile_f(lon0, lat1, z)
            x1f, y0f = _lonlat_to_tile_f(lon1, lat0, z)
            nx = int(math.floor(x1f)) - int(math.floor(x0f)) + 1
            ny = int(math.floor(y0f)) - int(math.floor(y1f)) + 1
            if nx * ny <= 16:
                chosen_z = z
                break
        z = chosen_z
    else:
        z = max(1, min(15, int(zoom)))

    x0f, y_top_f = _lonlat_to_tile_f(lon0, lat1, z)
    x1f, y_bot_f = _lonlat_to_tile_f(lon1, lat0, z)
    tx0, tx1 = int(math.floor(x0f)), int(math.floor(x1f))
    ty0, ty1 = int(math.floor(y_top_f)), int(math.floor(y_bot_f))
    while (tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 25 and z > 1:
        z -= 1
        x0f, y_top_f = _lonlat_to_tile_f(lon0, lat1, z)
        x1f, y_bot_f = _lonlat_to_tile_f(lon1, lat0, z)
        tx0, tx1 = int(math.floor(x0f)), int(math.floor(x1f))
        ty0, ty1 = int(math.floor(y_top_f)), int(math.floor(y_bot_f))

    n_max = 2 ** z
    coords = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    tile_imgs: Dict[Tuple[int, int], Any] = {}

    def _get_one(tx: int, ty: int) -> Tuple[Tuple[int, int], Any]:
        u = prov["url"].format(z=z, x=tx % n_max, y=max(0, min(n_max - 1, ty)))
        raw = _http_get(u, timeout=9)
        return (tx, ty), Image.open(io.BytesIO(raw)).convert("RGBA")

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_get_one, tx, ty) for tx, ty in coords]
        for fut in as_completed(futs):
            try:
                k_xy, im = fut.result()
                tile_imgs[k_xy] = im
            except Exception as exc:
                LOGGER.warning("Basemap tile fetch failed: %s", exc)

    if not tile_imgs:
        return {"ok": False, "code": "ERR_NETWORK", "error": f"Failed to download basemap tiles for style={st_key}"}

    tw, th = 256, 256
    canvas = Image.new("RGBA", ((tx1 - tx0 + 1) * tw, (ty1 - ty0 + 1) * th), (240, 244, 248, 255))
    for (tx, ty), im in tile_imgs.items():
        canvas.paste(im.resize((tw, th)), ((tx - tx0) * tw, (ty - ty0) * th))

    px0 = int(round((x0f - tx0) * tw))
    py0 = int(round((y_top_f - ty0) * th))
    px1 = int(round((x1f - tx0) * tw))
    py1 = int(round((y_bot_f - ty0) * th))
    cropped = canvas.crop((max(0, px0), max(0, py0), min(canvas.width, max(px0 + 4, px1)), min(canvas.height, max(py0 + 4, py1))))
    if prov.get("grayscale"):
        gray = ImageOps.grayscale(cropped.convert("RGB"))
        gray = ImageEnhance.Contrast(gray).enhance(1.15)
        cropped = gray.convert("RGBA")
    elif prov.get("contrast"):
        cropped = ImageEnhance.Contrast(cropped.convert("RGB")).enhance(float(prov["contrast"])).convert("RGBA")

    cache_dir = project_dir / "drafts" / "ai_search_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    sig = hashlib.sha1(f"{st_key}|{z}|{lon0:.4f},{lat0:.4f},{lon1:.4f},{lat1:.4f}".encode()).hexdigest()[:8]
    out_path = cache_dir / f"basemap_{st_key}_z{z}_{sig}.png"
    cropped.save(out_path, format="PNG")
    return {
        "ok": True,
        "mode": "map_tile",
        "style": st_key,
        "zoom": z,
        "bbox": [lon0, lat0, lon1, lat1],
        "width": cropped.width,
        "height": cropped.height,
        "tilesFetched": len(tile_imgs),
        "attribution": prov["attr"],
        "localPath": str(out_path),
    }
