"""Built-in AI Academic Reference & Open-Access Figure Search Engine for SciFigureStudio.

Uses SciFigureStudio's built-in search prompt (app/ai_prompts.py) to expand Chinese/English
visual visualization intents into targeted OA academic queries across Europe PMC (full-text
XML figure extraction), OpenAlex, and Wikimedia Commons, downloading verified candidate
figure images directly into the active project's drafts/ai_search_cache/ directory.
"""
from __future__ import annotations

import json
import logging
import pathlib
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

from ai_prompts import PROMPT_VERSION, build_search_expansion_prompt

LOGGER = logging.getLogger("scifigure.ai_search")
USER_AGENT = "SciFigureStudio/4.1 (Academic Open-Access Figure Search; mailto:research@scifigurestudio.local)"


def _http_get(url: str, timeout: int = 18) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_get_json(url: str, timeout: int = 18) -> Dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout).decode("utf-8", errors="replace"))


def _expand_query_with_builtin_ai(
    agy_bin: str,
    topic: str,
    journal_hint: str,
    fig_type_hint: str,
) -> Dict[str, Any]:
    """Invoke SciFigureStudio's built-in search prompt via local agy CLI for query expansion."""
    prompt = build_search_expansion_prompt(topic, journal_hint, fig_type_hint)
    fallback = _deterministic_expand(topic, journal_hint, fig_type_hint)
    if not agy_bin:
        return {**fallback, "mode": "deterministic_fallback", "promptVersion": PROMPT_VERSION}
    try:
        proc = subprocess.run(
            [agy_bin, "-p", prompt, "--output-format", "text", "--disable-slash-commands", "--print-timeout", "60s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=75,
        )
        raw = (proc.stdout or "").strip()
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if m:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, dict) and parsed.get("english_queries"):
                return {
                    "english_queries": [str(x) for x in parsed.get("english_queries", [])[:4]],
                    "journal_filters": [str(x) for x in parsed.get("journal_filters", [])[:4]],
                    "figure_keywords": [str(x) for x in parsed.get("figure_keywords", [])[:8]],
                    "commons_queries": [str(x) for x in parsed.get("commons_queries", [])[:3]],
                    "mode": "builtin_ai_prompt",
                    "promptVersion": PROMPT_VERSION,
                }
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        LOGGER.warning("Built-in AI search prompt expansion fell back: %s", exc)
    return {**fallback, "mode": "deterministic_fallback", "promptVersion": PROMPT_VERSION}


def _deterministic_expand(topic: str, journal_hint: str, fig_type_hint: str) -> Dict[str, Any]:
    t = topic.lower()
    en_parts: List[str] = []
    fig_kw: List[str] = []
    journals: List[str] = []
    kw_map = [
        ("桑基", "Sankey energy flow conservation diagram", ["sankey", "flow", "energy", "conservation"]),
        ("芯片", "3D stacked semiconductor chip architecture layers", ["chip", "stacked", "wafer", "layer", "device"]),
        ("镜像", "mirrored symmetrical comparison butterfly clinical cohort", ["mirror", "symmetric", "comparison", "cohort", "wing"]),
        ("决策树", "branching decision tree workflow schematic", ["decision tree", "branching", "workflow", "classification"]),
        ("四象限", "four-quadrant matrix framework schematic", ["quadrant", "matrix", "framework", "architecture"]),
        ("光学", "optical cross-section anatomical schematic beam", ["optical", "cross-section", "beam", "lens", "waveguide"]),
        ("环形弦", "circular chord diagram connectome architecture", ["chord", "circular", "ring", "network", "architecture"]),
        ("细胞", "organic cell cross-section layered schematic", ["cell", "membrane", "cross-section", "organelle", "layer"]),
        ("地铁", "metro subway transit map roadmap schematic", ["metro", "subway", "map", "roadmap", "route", "pathway"]),
    ]
    for zh, en, fks in kw_map:
        if zh in t:
            en_parts.append(en)
            fig_kw.extend(fks)
    for jn in ("Nature Energy", "Nature Electronics", "Nature Medicine", "Nature Methods", "Nature Communications", "Science Advances", "Nature", "Science", "Cell"):
        if jn.lower() in t or jn.lower() in journal_hint.lower():
            journals.append(jn)
    base_en = " ".join(en_parts) if en_parts else re.sub(r"[^\x20-\x7e]+", " ", topic).strip() or topic
    queries = [f"{journals[0]} {base_en}".strip() if journals else base_en, f"{base_en} schematic figure", f"{base_en} diagram"]
    return {
        "english_queries": queries[:3],
        "journal_filters": journals or ["Nature Communications", "Science Advances"],
        "figure_keywords": fig_kw or [w for w in base_en.lower().split() if len(w) > 3][:6],
        "commons_queries": [base_en],
    }


def _extract_pmc_figures(pmcid: str, fig_keywords: List[str]) -> List[Dict[str, Any]]:
    """Fetch official Europe PMC fullTextXML to extract real OA figure captions & graphic IDs."""
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    try:
        xml_bytes = _http_get(url, timeout=16)
        root = ET.fromstring(xml_bytes)
    except (urllib.error.URLError, OSError, ET.ParseError) as exc:
        LOGGER.debug("Europe PMC XML unavailable for %s: %s", pmcid, exc)
        return []

    figs: List[Dict[str, Any]] = []
    for fig in root.findall(".//fig"):
        fid = fig.attrib.get("id", "")
        label = "".join(fig.find("label").itertext()).strip() if fig.find("label") is not None else fid
        cap_el = fig.find("caption")
        caption = " ".join("".join(cap_el.itertext()).split()) if cap_el is not None else ""
        graphic = fig.find(".//graphic")
        href = ""
        if graphic is not None:
            for k, v in graphic.attrib.items():
                if k.endswith("href"):
                    href = v
                    break
        if not href:
            continue
        hay = f"{label} {caption}".lower()
        score = sum(2 for kw in fig_keywords if kw.lower() in hay)
        if re.search(r"\bfig(?:ure)?\.?\s*1\b", label.lower()):
            score += 1
        fname = href if "." in href else f"{href}.jpg"
        img_urls = [
            f"https://cdn.ncbi.nlm.nih.gov/pmc/blobs/{pmcid}/{fname}",
            f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/bin/{fname}",
            f"https://europepmc.org/articles/{pmcid}/bin/{fname}",
        ]
        figs.append({
            "figId": fid, "label": label, "caption": caption[:280],
            "graphicHref": href, "imageUrls": img_urls, "score": score,
        })
    figs.sort(key=lambda x: x["score"], reverse=True)
    return figs


def _try_download_image(urls: List[str], out_dir: pathlib.Path, stem: str) -> Optional[pathlib.Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for u in urls:
        try:
            data = _http_get(u, timeout=15)
            if len(data) < 4096:
                continue
            # Check magic bytes for JPEG/PNG/WebP/GIF
            if data[:3] == b"\xff\xd8\xff":
                ext = ".jpg"
            elif data[:8] == b"\x89PNG\r\n\x1a\n":
                ext = ".png"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                ext = ".webp"
            else:
                continue
            safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", stem)[:64]
            target = out_dir / f"{safe}{ext}"
            target.write_bytes(data)
            return target
        except (urllib.error.URLError, OSError) as exc:
            LOGGER.debug("Image fetch skipped (%s): %s", u, exc)
    return None


def _search_europe_pmc(query: str, max_hits: int = 8) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(f"({query}) AND OPEN_ACCESS:Y AND HAS_FT:Y")
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q_enc}&format=json&pageSize={max_hits}&resultType=core"
    try:
        data = _http_get_json(url, timeout=18)
        return (data.get("resultList") or {}).get("result") or []
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Europe PMC query failed (%s): %s", query, exc)
        return []


def _search_wikimedia_commons(query: str, max_hits: int = 4) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(query)
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
        f"&gsrsearch={q_enc}&gsrlimit={max_hits}&prop=imageinfo&iiprop=url|extmetadata|size&iiurlwidth=1000&format=json"
    )
    try:
        data = _http_get_json(url, timeout=15)
        pages = (data.get("query") or {}).get("pages") or {}
        out = []
        for p in pages.values():
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            thumb = ii.get("thumburl") or ii.get("url") or ""
            if not thumb:
                continue
            out.append({
                "source": "Wikimedia Commons",
                "title": str(p.get("title") or "").replace("File:", ""),
                "journal": "Wikimedia Commons",
                "year": "",
                "doi": "",
                "pmcid": "",
                "license": (meta.get("LicenseShortName") or {}).get("value", "CC"),
                "caption": re.sub(r"<[^>]+>", "", (meta.get("ImageDescription") or {}).get("value", ""))[:220],
                "imageUrls": [thumb],
                "pageUrl": ii.get("descriptionurl", ""),
                "score": 1,
            })
        return out
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikimedia Commons query failed (%s): %s", query, exc)
        return []


def run_builtin_ai_search(
    project_dir: pathlib.Path,
    query: str,
    *,
    journal_hint: str = "",
    fig_type_hint: str = "",
    max_results: int = 6,
    download: bool = True,
    use_ai_expand: bool = True,
    agy_bin: str = "",
) -> Dict[str, Any]:
    """Execute SciFigureStudio's built-in academic reference figure search pipeline."""
    q_clean = str(query or "").strip()
    if not q_clean:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Search query cannot be empty."}

    expanded = _expand_query_with_builtin_ai(agy_bin if use_ai_expand else "", q_clean, journal_hint, fig_type_hint)
    en_queries = expanded.get("english_queries") or [q_clean]
    fig_keywords = expanded.get("figure_keywords") or []

    cache_dir = project_dir / "drafts" / "ai_search_cache"
    seen_pmc: set[str] = set()
    candidates: List[Dict[str, Any]] = []

    for eq in en_queries[:3]:
        hits = _search_europe_pmc(eq, max_hits=6)
        for art in hits:
            pmcid = str(art.get("pmcid") or "").strip()
            if not pmcid or pmcid in seen_pmc:
                continue
            seen_pmc.add(pmcid)
            figs = _extract_pmc_figures(pmcid, fig_keywords)
            if not figs:
                continue
            best = figs[0]
            local_p = None
            if download:
                local_p = _try_download_image(best["imageUrls"], cache_dir, f"{pmcid}_{best['figId']}")
            candidates.append({
                "source": "Europe PMC OA",
                "title": str(art.get("title") or ""),
                "journal": str(art.get("journalTitle") or ""),
                "year": str(art.get("pubYear") or ""),
                "doi": str(art.get("doi") or ""),
                "pmcid": pmcid,
                "license": str(art.get("license") or "OA"),
                "figureLabel": best["label"],
                "caption": best["caption"],
                "imageUrl": best["imageUrls"][0],
                "localPath": str(local_p) if local_p else "",
                "score": best["score"] + (3 if local_p else 0),
                "matchedQuery": eq,
            })
            if len([c for c in candidates if c.get("localPath")]) >= max_results:
                break
        if len([c for c in candidates if c.get("localPath")]) >= max_results:
            break

    # Supplement with Wikimedia Commons if fewer than 2 downloaded OA paper figures
    if len([c for c in candidates if c.get("localPath")]) < 2:
        for cq in (expanded.get("commons_queries") or [en_queries[0]])[:1]:
            for item in _search_wikimedia_commons(cq, max_hits=3):
                local_p = _try_download_image(item["imageUrls"], cache_dir, f"wc_{item['title']}") if download else None
                item["localPath"] = str(local_p) if local_p else ""
                item["imageUrl"] = item["imageUrls"][0]
                item["figureLabel"] = item["title"][:48]
                item["matchedQuery"] = cq
                candidates.append(item)

    candidates.sort(key=lambda x: (1 if x.get("localPath") else 0, x.get("score", 0)), reverse=True)
    return {
        "ok": True,
        "query": q_clean,
        "promptVersion": PROMPT_VERSION,
        "expansionMode": expanded.get("mode", ""),
        "expandedQueries": en_queries,
        "figureKeywords": fig_keywords,
        "count": len(candidates[:max_results]),
        "results": candidates[:max_results],
    }
