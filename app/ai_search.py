"""Dual-Channel Built-in AI Academic Reference & Open-Access Figure Search Engine.

Channel 1 (Primary Structured Open Access):
  - Built-in AI search query expansion (`app/ai_prompts.py` PROMPT_VERSION)
  - Europe PMC JSON Open-Access full-text search (journal-targeted + general OA)
  - Parallel NCBI PMC article HTML `<figure>` & hashed `cdn.ncbi.nlm.nih.gov/pmc/blobs/` extraction
  - Compliant-UA Wikimedia Commons scientific diagram supplement

Channel 2 (Antigravity Web-Search Fallback):
  - Triggered automatically when Channel 1 yields fewer than 2 downloaded reference figures
    (e.g., paywalled top journals, Chinese NSFC schematics, or niche diagram structures)
    or when explicitly requested (`channel="web"`).
  - Invokes local `agy` CLI with `build_web_search_fallback_prompt`, then verifies real
    image bytes (>= 8 KB, valid JPEG/PNG/WebP header) or resolves returned PMCIDs via PMC CDN.
"""
from __future__ import annotations

import html
import json
import logging
import pathlib
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from ai_prompts import (
    PROMPT_VERSION,
    build_search_expansion_prompt,
    build_web_search_fallback_prompt,
)

LOGGER = logging.getLogger("scifigure.ai_search")
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"
POLITE_BOT_UA = "SciFigureStudio/4.4 (https://github.com/scifigurestudio; research@example.org)"


def _http_get(url: str, timeout: int = 12, ua: str = BROWSER_UA) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_get_json(url: str, timeout: int = 12, ua: str = POLITE_BOT_UA) -> Dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout, ua=ua).decode("utf-8", errors="replace"))


def _clean_html(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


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
            [agy_bin, "-p", prompt, "--output-format", "text", "--disable-slash-commands", "--print-timeout", "45s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=55,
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
    t = f"{topic} {journal_hint} {fig_type_hint}".lower()
    en_parts: List[str] = []
    fig_kw: List[str] = []
    journals: List[str] = []
    kw_map = [
        ("桑基", "Sankey diagram energy flow conservation", ["sankey", "flow", "energy", "material", "balance", "pathway"]),
        ("芯片", "3D stacked semiconductor chip architecture layers schematic", ["chip", "stacked", "3d", "layer", "device", "wafer", "integrated"]),
        ("镜像", "mirrored symmetric comparison butterfly clinical cohort schematic", ["mirror", "symmetric", "comparison", "cohort", "paired", "contrast"]),
        ("决策树", "decision tree branching workflow classification schematic", ["decision", "tree", "branch", "workflow", "algorithm", "pipeline"]),
        ("四象限", "four quadrant matrix conceptual framework diagram", ["quadrant", "matrix", "framework", "architecture", "system", "module"]),
        ("光学", "optical cross section lens beam waveguide anatomy schematic", ["optical", "cross-section", "beam", "lens", "light", "photon", "waveguide"]),
        ("环形弦", "circular chord diagram network connectome architecture", ["chord", "circular", "ring", "network", "interaction", "connectome"]),
        ("细胞", "cell cross section membrane organelle layered schematic", ["cell", "membrane", "organelle", "cross-section", "pathway", "intracellular"]),
        ("地铁", "metro subway transit map roadmap pathway schematic", ["metro", "subway", "roadmap", "route", "pathway", "timeline", "station"]),
    ]
    for zh, en, fks in kw_map:
        if zh in t:
            en_parts.append(en)
            fig_kw.extend(fks)
    for jn in (
        "Nature Energy", "Nature Electronics", "Nature Medicine", "Nature Methods",
        "Nature Communications", "Science Advances", "Cell Reports", "Nature", "Science", "Cell",
    ):
        if jn.lower() in t:
            journals.append(jn)
    base_en = " ".join(en_parts) if en_parts else re.sub(r"[^\x20-\x7e]+", " ", topic).strip() or topic
    queries = [f"{base_en} figure", base_en, f"{base_en} schematic"]
    return {
        "english_queries": queries[:3],
        "journal_filters": journals or ["Nature Communications", "Science Advances"],
        "figure_keywords": fig_kw or [w for w in base_en.lower().split() if len(w) > 3][:6],
        "commons_queries": [base_en],
    }


def _extract_pmc_html_figures(pmcid: str, fig_keywords: List[str]) -> List[Dict[str, Any]]:
    """Fetch NCBI PMC article HTML and parse real `<figure>` captions + hashed CDN image URLs."""
    url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
    try:
        html_txt = _http_get(url, timeout=9, ua=BROWSER_UA).decode("utf-8", errors="ignore")
    except (urllib.error.URLError, OSError) as exc:
        LOGGER.debug("PMC HTML fetch failed for %s: %s", pmcid, exc)
        return []

    figs: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()
    for idx, m in enumerate(re.finditer(r"<figure\b[^>]*>(.*?)</figure>", html_txt, flags=re.S | re.I), start=1):
        blk = m.group(1)
        img_urls = re.findall(
            r"https://cdn\.ncbi\.nlm\.nih\.gov/pmc/blobs/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)",
            blk,
            flags=re.I,
        )
        # Prefer full figure image over small thumbnail duplicates
        clean_urls = [u for u in dict.fromkeys(img_urls) if "tileshop" not in u.lower()]
        if not clean_urls:
            continue
        best_url = clean_urls[0]
        if best_url in seen_urls:
            continue
        seen_urls.add(best_url)
        lbl_m = re.search(r"<h[2-6][^>]*>(.*?)</h[2-6]>", blk, flags=re.S | re.I)
        label = _clean_html(lbl_m.group(1))[:48] if lbl_m else f"Fig. {idx}"
        cap_m = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", blk, flags=re.S | re.I)
        caption = _clean_html(cap_m.group(1)) if cap_m else _clean_html(blk)[:240]
        hay = f"{label} {caption}".lower()
        score = sum(3 for kw in fig_keywords if kw.lower() in hay)
        if re.search(r"\b(?:fig(?:ure)?\.?\s*1|overview|schematic|architecture|diagram|framework)\b", hay):
            score += 2
        figs.append({
            "figId": f"fig{idx}",
            "label": label or f"Fig. {idx}",
            "caption": caption[:300],
            "imageUrls": clean_urls[:2],
            "score": score,
        })

    # Fallback scan if figure blocks used non-standard markup
    if not figs:
        for idx, u in enumerate(list(dict.fromkeys(re.findall(
            r"https://cdn\.ncbi\.nlm\.nih\.gov/pmc/blobs/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)",
            html_txt, flags=re.I,
        )))[:4], start=1):
            figs.append({
                "figId": f"blob{idx}", "label": f"Fig. {idx}", "caption": "",
                "imageUrls": [u], "score": 1,
            })

    figs.sort(key=lambda x: x["score"], reverse=True)
    return figs


def _try_download_image(
    urls: List[str],
    out_dir: pathlib.Path,
    stem: str,
    min_bytes: int = 8192,
) -> Optional[pathlib.Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for u in urls:
        if not u or not u.startswith(("http://", "https://")):
            continue
        try:
            ua = POLITE_BOT_UA if "wikimedia.org" in u else BROWSER_UA
            data = _http_get(u, timeout=10, ua=ua)
            if len(data) < min_bytes:
                continue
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


def _search_europe_pmc(query: str, max_hits: int = 8, journal_filter: str = "") -> List[Dict[str, Any]]:
    q_parts = [f"({query})", "OPEN_ACCESS:Y", "HAS_FT:Y"]
    if journal_filter:
        jf = journal_filter.replace('"', "").strip()
        if jf:
            q_parts.append(f'JOURNAL:"{jf}"')
    q_enc = urllib.parse.quote(" AND ".join(q_parts))
    url = (
        f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
        f"query={q_enc}&format=json&pageSize={max_hits}&resultType=core&sort=CITED+desc"
    )
    try:
        data = _http_get_json(url, timeout=14, ua=POLITE_BOT_UA)
        return (data.get("resultList") or {}).get("result") or []
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Europe PMC query failed (%s): %s", query, exc)
        return []


def _search_wikimedia_commons(query: str, max_hits: int = 4) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(query)
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
        f"&gsrsearch={q_enc}&gsrlimit={max_hits}&prop=imageinfo&iiprop=url|extmetadata|size&iiurlwidth=1200&format=json"
    )
    try:
        data = _http_get_json(url, timeout=12, ua=POLITE_BOT_UA)
        pages = (data.get("query") or {}).get("pages") or {}
        out = []
        for p in pages.values():
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            thumb = ii.get("thumburl") or ii.get("url") or ""
            if not thumb or thumb.lower().endswith((".pdf", ".djvu", ".ogg", ".webm")):
                continue
            out.append({
                "channel": "wikimedia",
                "source": "Wikimedia Commons",
                "title": str(p.get("title") or "").replace("File:", ""),
                "journal": "Wikimedia Commons",
                "year": "",
                "doi": "",
                "pmcid": "",
                "license": (meta.get("LicenseShortName") or {}).get("value", "CC"),
                "caption": _clean_html((meta.get("ImageDescription") or {}).get("value", ""))[:240],
                "imageUrls": [thumb],
                "pageUrl": ii.get("descriptionurl", ""),
                "score": 1,
            })
        return out
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikimedia Commons query failed (%s): %s", query, exc)
        return []


def _search_agy_web_fallback(
    agy_bin: str,
    topic: str,
    journal_hint: str,
    fig_type_hint: str,
    fig_keywords: List[str],
    cache_dir: pathlib.Path,
    download: bool,
) -> List[Dict[str, Any]]:
    """Channel 2: Invoke Antigravity native web search fallback and verify real downloadable images."""
    if not agy_bin:
        return []
    prompt = build_web_search_fallback_prompt(topic, journal_hint, fig_type_hint)
    try:
        proc = subprocess.run(
            [agy_bin, "-p", prompt, "--output-format", "text", "--disable-slash-commands", "--print-timeout", "75s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        raw = (proc.stdout or "").strip()
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if not m:
            return []
        parsed = json.loads(m.group(0))
        items = parsed.get("candidates") or []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        LOGGER.warning("Antigravity web fallback search failed: %s", exc)
        return []

    out: List[Dict[str, Any]] = []
    for idx, c in enumerate(items[:4], start=1):
        if not isinstance(c, dict):
            continue
        pmcid = str(c.get("pmcid") or "").strip().upper()
        if pmcid and not pmcid.startswith("PMC"):
            pmcid = ""
        img_urls: List[str] = []
        fig_lbl = str(c.get("figureLabel") or f"Fig. {idx}")
        cap = str(c.get("caption") or "")
        if pmcid:
            pmc_figs = _extract_pmc_html_figures(pmcid, fig_keywords)
            if pmc_figs:
                img_urls.extend(pmc_figs[0]["imageUrls"])
                fig_lbl = pmc_figs[0]["label"] or fig_lbl
                cap = pmc_figs[0]["caption"] or cap
        direct = str(c.get("imageUrl") or "").strip()
        if direct.startswith(("http://", "https://")) and direct not in img_urls:
            img_urls.append(direct)
        local_p = _try_download_image(img_urls, cache_dir, f"web_{pmcid or idx}_{fig_lbl}") if (download and img_urls) else None
        out.append({
            "channel": "agy_web_fallback",
            "source": "Antigravity Web Search",
            "title": str(c.get("title") or topic),
            "journal": str(c.get("journal") or journal_hint),
            "year": str(c.get("year") or ""),
            "doi": str(c.get("doi") or ""),
            "pmcid": pmcid,
            "license": str(c.get("license") or "Reference"),
            "figureLabel": fig_lbl,
            "caption": cap[:300],
            "imageUrl": img_urls[0] if img_urls else "",
            "pageUrl": str(c.get("pageUrl") or (f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/" if pmcid else "")),
            "localPath": str(local_p) if local_p else "",
            "score": 4 if local_p else 1,
            "matchedQuery": topic,
        })
    return out


def _process_pmc_article(
    art: Dict[str, Any],
    fig_keywords: List[str],
    cache_dir: pathlib.Path,
    download: bool,
    matched_q: str,
) -> Optional[Dict[str, Any]]:
    pmcid = str(art.get("pmcid") or "").strip()
    if not pmcid:
        return None
    figs = _extract_pmc_html_figures(pmcid, fig_keywords)
    if not figs:
        return None
    best = figs[0]
    local_p = _try_download_image(best["imageUrls"], cache_dir, f"{pmcid}_{best['figId']}") if download else None
    j_title = str(art.get("journalTitle") or ((art.get("journalInfo") or {}).get("journal") or {}).get("title") or "")
    # Boost top-tier OA journals slightly in ranking
    j_bonus = 2 if any(k in j_title.lower() for k in ("nature", "science", "cell", "pnas", "elife")) else 0
    return {
        "channel": "oa_pmc",
        "source": "Europe PMC + NCBI PMC OA",
        "title": str(art.get("title") or ""),
        "journal": j_title,
        "year": str(art.get("pubYear") or ""),
        "doi": str(art.get("doi") or ""),
        "pmcid": pmcid,
        "license": str(art.get("license") or "OA"),
        "figureLabel": best["label"],
        "caption": best["caption"],
        "imageUrl": best["imageUrls"][0],
        "pageUrl": f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/",
        "localPath": str(local_p) if local_p else "",
        "score": best["score"] + j_bonus + (4 if local_p else 0),
        "matchedQuery": matched_q,
    }


def run_builtin_ai_search(
    project_dir: pathlib.Path,
    query: str,
    *,
    journal_hint: str = "",
    fig_type_hint: str = "",
    max_results: int = 6,
    download: bool = True,
    use_ai_expand: bool = True,
    use_web_fallback: bool = True,
    channel: str = "auto",
    agy_bin: str = "",
) -> Dict[str, Any]:
    """Execute SciFigureStudio's Dual-Channel academic reference figure search pipeline."""
    q_clean = str(query or "").strip()
    if not q_clean:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Search query cannot be empty."}

    expanded = _expand_query_with_builtin_ai(agy_bin if use_ai_expand else "", q_clean, journal_hint, fig_type_hint)
    en_queries = expanded.get("english_queries") or [q_clean]
    j_filters = expanded.get("journal_filters") or []
    fig_keywords = expanded.get("figure_keywords") or []

    cache_dir = project_dir / "drafts" / "ai_search_cache"
    candidates: List[Dict[str, Any]] = []
    channels_used: List[str] = []

    if channel != "web":
        channels_used.append("oa_pmc")
        seen_pmc: set[str] = set()
        raw_arts: List[tuple[Dict[str, Any], str]] = []
        # Pass 1: journal-focused OA queries (e.g., Nature Communications / Science Advances / target journal)
        for jf in j_filters[:2]:
            for art in _search_europe_pmc(en_queries[0], max_hits=5, journal_filter=jf):
                pmcid = str(art.get("pmcid") or "").strip()
                if pmcid and pmcid not in seen_pmc:
                    seen_pmc.add(pmcid)
                    raw_arts.append((art, f'{en_queries[0]} [JOURNAL:{jf}]'))
        # Pass 2: broad OA queries across all PMC full-text journals
        for eq in en_queries[:3]:
            if len(raw_arts) >= max_results * 2 + 4:
                break
            for art in _search_europe_pmc(eq, max_hits=6):
                pmcid = str(art.get("pmcid") or "").strip()
                if pmcid and pmcid not in seen_pmc:
                    seen_pmc.add(pmcid)
                    raw_arts.append((art, eq))

        # Parallel HTML figure extraction + CDN download
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [
                ex.submit(_process_pmc_article, art, fig_keywords, cache_dir, download, mq)
                for art, mq in raw_arts[: max(10, max_results * 2)]
            ]
            for fut in as_completed(futs):
                try:
                    item = fut.result()
                except Exception as exc:
                    LOGGER.warning("PMC article worker skipped: %s", exc)
                    continue
                if item:
                    candidates.append(item)

        # Supplement with Wikimedia Commons if fewer than 2 downloaded OA paper figures
        if len([c for c in candidates if c.get("localPath")]) < 2:
            channels_used.append("wikimedia")
            for cq in (expanded.get("commons_queries") or [en_queries[0]])[:1]:
                for item in _search_wikimedia_commons(cq, max_hits=3):
                    local_p = _try_download_image(item["imageUrls"], cache_dir, f"wc_{item['title']}") if download else None
                    item["localPath"] = str(local_p) if local_p else ""
                    item["imageUrl"] = item["imageUrls"][0]
                    item["figureLabel"] = item["title"][:48]
                    item["matchedQuery"] = cq
                    if local_p:
                        item["score"] = item.get("score", 1) + 2
                    candidates.append(item)

    # Channel 2: Antigravity Web-Search Fallback when OA hits are thin or explicitly requested
    dl_count = len([c for c in candidates if c.get("localPath")])
    if (channel == "web" or (use_web_fallback and dl_count < 2)) and agy_bin:
        channels_used.append("agy_web_fallback")
        web_items = _search_agy_web_fallback(
            agy_bin, q_clean, journal_hint, fig_type_hint, fig_keywords, cache_dir, download,
        )
        candidates.extend(web_items)

    candidates.sort(key=lambda x: (1 if x.get("localPath") else 0, x.get("score", 0)), reverse=True)
    return {
        "ok": True,
        "query": q_clean,
        "promptVersion": PROMPT_VERSION,
        "channelsUsed": channels_used,
        "expansionMode": expanded.get("mode", ""),
        "expandedQueries": en_queries,
        "journalFilters": j_filters,
        "figureKeywords": fig_keywords,
        "downloadedCount": len([c for c in candidates[:max_results] if c.get("localPath")]),
        "count": len(candidates[:max_results]),
        "results": candidates[:max_results],
    }
