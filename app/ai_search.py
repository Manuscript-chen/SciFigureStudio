"""Dual-Channel Built-in AI Academic Reference & Open-Access Figure Search Engine.

Channel 1 (Primary Structured Open Access):
  - Built-in AI search query expansion (`app/ai_prompts.py` PROMPT_VERSION) with
    explicit visual-structure anchor keywords (`structural_keywords`).
  - Europe PMC JSON Open-Access search with hard filtering of conference abstracts,
    supplements, errata, and editorials.
  - Parallel NCBI PMC article HTML `<figure>` parser scanning ALL figures per paper
    and scoring caption-to-visual-structure relevance (penalizing unrelated plot types).

Channel 2 (Wikimedia Structural Diagrams + Antigravity Web-Search Fallback):
  - Triggered automatically whenever Channel 1 yields fewer than 2 HIGH-RELEVANCE
    (`relevanceScore >= 6`) downloaded reference figures (not merely any 2 downloads!),
    or when explicitly requested via `channel="web"`.
  - Runs Wikimedia Commons diagram/illustration search + `agy` native web-search fallback
    with real image magic-byte/resolution verification and automatic PMC blob resolution.

Final Stage (Caption-Based Relevance Rerank):
  - Ranks downloaded candidates by visual-structure relevance (and fast built-in AI
    reranking when multiple downloaded hits exist) so the most on-topic figure is #1.
"""
from __future__ import annotations

import html
import json
import logging
import pathlib
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from ai_prompts import (
    PROMPT_VERSION,
    build_search_expansion_prompt,
    build_search_rerank_prompt,
    build_web_search_fallback_prompt,
)
from topology_matcher import apply_topology_rerank, augment_search_expansion

LOGGER = logging.getLogger("scifigure.ai_search")
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"
POLITE_BOT_UA = "SciFigureStudio/4.4 (https://github.com/scifigurestudio; research@example.org)"

_JUNK_PAPER_RE = re.compile(
    r"\b(?:abstracts?\s+from|annual\s+meeting|meeting\s+abstracts?|supplement\b|"
    r"erratum|corrigendum|retraction|editorial|proceedings\s+of|author\s+correction|"
    r"table\s+of\s+contents|book\s+review|conference\s+abstracts?|poster\s+abstracts?)\b",
    re.I,
)
_GENERIC_PLOT_NOISE = (
    "volcano plot", "kaplan-meier", "kaplan meier", "survival curve",
    "western blot", "forest plot", "funnel plot", "pca plot", "principal component",
    "umap", "t-sne", "tsne", "heatmap", "heat map", "dot plot", "box plot", "violin plot",
)
MIN_RELEVANCE_SCORE = 6


def _http_get(url: str, timeout: int = 7, ua: str = BROWSER_UA) -> bytes:
    if "wikimedia.org" in url:
        from asset_search import _http_get as _throttled_wm_get  # shared 0.75s Wikimedia throttle + 429 retry
        return _throttled_wm_get(url, timeout=timeout)
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt == 0:
                time.sleep(1.4)
                continue
            raise
    raise urllib.error.URLError("HTTP retry exhausted")


def _http_get_json(url: str, timeout: int = 12, ua: str = POLITE_BOT_UA) -> Dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout, ua=ua).decode("utf-8", errors="replace"))


def _clean_html(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def _is_junk_paper(title: str, journal: str = "") -> bool:
    hay = f"{title} {journal}"
    return bool(_JUNK_PAPER_RE.search(hay))


def _score_figure_text(
    text: str,
    structural_kw: List[str],
    fig_kw: List[str],
    title_text: str = "",
) -> int:
    hay = text.lower()
    t_hay = title_text.lower()
    score = 0
    for kw in structural_kw:
        k = kw.lower().strip()
        if not k:
            continue
        if k in hay:
            score += 6
        elif k in t_hay:
            score += 2
    for kw in fig_kw:
        k = kw.lower().strip()
        if k and k in hay and k not in {s.lower() for s in structural_kw}:
            score += 2
    req_set = " ".join(structural_kw + fig_kw).lower()
    for noise in _GENERIC_PLOT_NOISE:
        if noise in hay and noise not in req_set:
            score -= 5
    return score


def _deterministic_expand(topic: str, journal_hint: str, fig_type_hint: str) -> Dict[str, Any]:
    t = f"{topic} {journal_hint} {fig_type_hint}".lower()
    struct_kw: List[str] = []
    fig_kw: List[str] = []
    en_parts: List[str] = []
    commons_q: List[str] = []
    journals: List[str] = []
    kw_map = [
        ("桑基", "Sankey diagram energy flow conservation",
         ["sankey", "alluvial", "energy flow", "flow diagram"],
         ["conservation", "energy", "material", "balance", "efficiency"],
         ["Sankey diagram energy flow"]),
        ("芯片", "3D stacked semiconductor chip heterostructure architecture schematic",
         ["3d", "stacked", "chip", "wafer", "layer", "heterostructure", "integrated circuit"],
         ["semiconductor", "transistor", "interconnect", "schematic", "architecture"],
         ["3D stacked integrated circuit chip layers schematic"]),
        ("镜像", "mirrored butterfly symmetric comparison diagram clinical cohort",
         ["butterfly", "mirror", "mirrored", "symmetric", "symmetrical", "diverging", "paired comparison"],
         ["clinical", "cohort", "comparison", "treatment", "control", "wing"],
         ["butterfly chart mirrored symmetric comparison diagram"]),
        ("决策树", "decision tree branching workflow classification schematic",
         ["decision tree", "branching", "flowchart", "workflow", "tree"],
         ["classification", "algorithm", "pipeline", "selection", "benchmark"],
         ["decision tree flowchart diagram"]),
        ("四象限", "four quadrant 2x2 matrix strategic framework diagram",
         ["quadrant", "four-quadrant", "2x2", "matrix", "four quadrant"],
         ["framework", "taxonomy", "classification", "conceptual", "architecture"],
         ["four quadrant matrix diagram"]),
        ("光学", "optical cross section lens beam path waveguide anatomy schematic",
         ["optical", "cross-section", "cross section", "ray", "lens", "waveguide", "light path"],
         ["beam", "photon", "microscope", "cavity", "anatomy", "schematic"],
         ["optical system cross section ray diagram lens"]),
        ("环形弦", "circular chord diagram circos connectome network architecture",
         ["chord", "circos", "circular", "chord diagram", "ring"],
         ["connectome", "network", "interaction", "ribbon", "flow"],
         ["chord diagram circos circular network"]),
        ("细胞", "eukaryotic cell cross section organelle membrane layered schematic",
         ["cell", "organelle", "membrane", "cross-section", "cytoplasm", "nucleus"],
         ["pathway", "intracellular", "vesicle", "mitochondria", "schematic"],
         ["animal cell cross section organelle diagram"]),
        ("地铁", "subway metro transit map pathway roadmap diagram",
         ["metro", "subway", "transit map", "roadmap", "route map", "metro map"],
         ["pathway", "station", "line", "timeline", "pipeline", "milestone"],
         ["subway map style diagram roadmap"]),
        ("架构", "deep learning architecture",
         ["architecture", "framework", "overview", "pipeline", "module"],
         ["layer", "encoder", "decoder", "diagram", "schematic"],
         ["neural network diagram", "deep learning architecture"]),
        ("框架", "computational framework workflow",
         ["framework", "workflow", "overview", "schematic", "pipeline"],
         ["stage", "module", "architecture", "model", "diagram"],
         ["workflow diagram", "system architecture diagram"]),
        ("流程", "research workflow pipeline",
         ["workflow", "pipeline", "flowchart", "protocol", "schematic"],
         ["step", "stage", "process", "diagram", "overview"],
         ["flowchart diagram", "workflow diagram"]),
        ("多模态", "multimodal fusion transformer",
         ["multimodal", "fusion", "attention", "transformer", "encoder"],
         ["alignment", "embedding", "cross-modal", "architecture", "framework"],
         ["multimodal neural network", "transformer architecture"]),
        ("注意力", "transformer self-attention",
         ["attention", "transformer", "encoder", "decoder", "multi-head"],
         ["token", "embedding", "architecture", "layer", "schematic"],
         ["transformer architecture", "attention mechanism"]),
        ("神经", "neural network architecture",
         ["neural network", "encoder", "layer", "architecture", "deep learning"],
         ["feature", "module", "loss", "training", "diagram"],
         ["artificial neural network diagram"]),
        ("医疗", "clinical diagnostic workflow",
         ["clinical", "patient", "diagnostic", "cohort", "workflow"],
         ["medical", "hospital", "prediction", "imaging", "overview"],
         ["clinical workflow diagram"]),
        ("临床", "clinical cohort flowchart",
         ["cohort", "clinical", "screening", "trial", "protocol"],
         ["patient", "outcome", "baseline", "follow-up", "flowchart"],
         ["clinical trial flowchart"]),
        ("微电网", "smart microgrid energy",
         ["microgrid", "renewable", "grid", "energy", "dispatch"],
         ["photovoltaic", "storage", "battery", "control", "architecture"],
         ["smart grid diagram", "microgrid schematic"]),
        ("能源", "renewable energy storage",
         ["energy", "power", "storage", "grid", "conversion"],
         ["efficiency", "battery", "solar", "thermal", "schematic"],
         ["renewable energy diagram"]),
        ("无人机", "UAV drone swarm",
         ["uav", "drone", "aerial", "trajectory", "network"],
         ["swarm", "communication", "sensing", "control", "architecture"],
         ["UAV diagram", "drone architecture"]),
        ("材料", "nanomaterial heterostructure synthesis",
         ["material", "synthesis", "microstructure", "heterostructure", "layer"],
         ["catalyst", "characterization", "surface", "mechanism", "schematic"],
         ["layered heterostructure diagram"]),
        ("热力", "spatial heatmap matrix",
         ["heatmap", "spatial", "distribution", "matrix", "intensity"],
         ["map", "grid", "gradient", "correlation", "cluster"],
         ["heatmap diagram"]),
        ("三维", "3D surface isometric",
         ["3d", "surface", "isometric", "layered", "spatial"],
         ["topology", "contour", "volume", "architecture", "schematic"],
         ["3D surface plot diagram"]),
        ("通路", "signaling pathway mechanism",
         ["pathway", "signaling", "mechanism", "receptor", "molecular"],
         ["protein", "gene", "activation", "inhibition", "diagram"],
         ["signal transduction pathway diagram"]),
        ("机制", "molecular mechanism schematic",
         ["mechanism", "schematic", "interaction", "pathway", "process"],
         ["dynamics", "regulation", "model", "illustration", "overview"],
         ["scientific mechanism diagram"]),
        ("实验", "experimental setup apparatus",
         ["experimental", "setup", "apparatus", "protocol", "workflow"],
         ["measurement", "sample", "sensor", "calibration", "schematic"],
         ["experimental setup diagram"]),
        ("国自然", "system architecture framework",
         ["framework", "architecture", "roadmap", "layered", "mechanism"],
         ["module", "feedback", "evaluation", "workflow", "schematic"],
         ["system architecture diagram"]),
        ("技术路线", "research roadmap workflow",
         ["roadmap", "workflow", "framework", "milestone", "pipeline"],
         ["stage", "objective", "validation", "architecture", "diagram"],
         ["research workflow diagram"]),
    ]
    for zh, en, skw, fkw, cq in kw_map:
        if zh in t:
            en_parts.append(en)
            struct_kw.extend(skw)
            fig_kw.extend(fkw)
            commons_q.extend(cq)
    for jn in (
        "Nature Energy", "Nature Electronics", "Nature Medicine", "Nature Methods",
        "Nature Communications", "Science Advances", "Cell Reports", "Nature", "Science", "Cell",
    ):
        if jn.lower() in t:
            journals.append(jn)
    base_en = " ".join(en_parts) if en_parts else re.sub(r"[^\x20-\x7e]+", " ", topic).strip() or topic
    queries = [base_en, f"{base_en} schematic", f"{base_en} diagram"]
    return {
        "english_queries": queries[:3],
        "journal_filters": journals or ["Nature Communications", "Science Advances"],
        "structural_keywords": struct_kw or [w for w in base_en.lower().split() if len(w) > 3][:5],
        "figure_keywords": fig_kw or [w for w in base_en.lower().split() if len(w) > 3][:6],
        "commons_queries": commons_q or [base_en],
    }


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
            [agy_bin, "-p", prompt, "--output-format", "text", "--effort", "low", "--disable-slash-commands", "--print-timeout", "30s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=38,
        )
        raw = (proc.stdout or "").strip()
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if m:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, dict) and parsed.get("english_queries"):
                # Merge deterministic structural keywords with AI-generated structural keywords so core form never drops
                ai_skw = [str(x) for x in parsed.get("structural_keywords", [])[:8]]
                merged_skw = list(dict.fromkeys(ai_skw + fallback["structural_keywords"]))[:10]
                return {
                    "english_queries": [str(x) for x in parsed.get("english_queries", [])[:4]],
                    "journal_filters": [str(x) for x in parsed.get("journal_filters", [])[:4]],
                    "structural_keywords": merged_skw,
                    "figure_keywords": [str(x) for x in parsed.get("figure_keywords", [])[:8]],
                    "commons_queries": [str(x) for x in (parsed.get("commons_queries") or fallback["commons_queries"])[:3]],
                    "mode": "builtin_ai_prompt",
                    "promptVersion": PROMPT_VERSION,
                }
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        LOGGER.warning("Built-in AI search prompt expansion fell back: %s", exc)
    return {**fallback, "mode": "deterministic_fallback", "promptVersion": PROMPT_VERSION}


def _extract_pmc_html_figures(
    pmcid: str,
    structural_kw: List[str],
    fig_keywords: List[str],
    paper_title: str = "",
) -> List[Dict[str, Any]]:
    """Fetch NCBI PMC article HTML and parse ALL `<figure>` captions + hashed CDN image URLs."""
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
            blk, flags=re.I,
        )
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
        caption = _clean_html(cap_m.group(1)) if cap_m else _clean_html(blk)[:280]
        rel = _score_figure_text(f"{label} {caption}", structural_kw, fig_keywords, paper_title)
        figs.append({
            "figId": f"fig{idx}",
            "label": label or f"Fig. {idx}",
            "caption": caption[:320],
            "imageUrls": clean_urls[:2],
            "relevanceScore": rel,
        })

    if not figs:
        for idx, u in enumerate(list(dict.fromkeys(re.findall(
            r"https://cdn\.ncbi\.nlm\.nih\.gov/pmc/blobs/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)",
            html_txt, flags=re.I,
        )))[:4], start=1):
            figs.append({
                "figId": f"blob{idx}", "label": f"Fig. {idx}", "caption": "",
                "imageUrls": [u], "relevanceScore": 0,
            })

    figs.sort(key=lambda x: x["relevanceScore"], reverse=True)
    return figs


def _try_download_image(
    urls: List[str],
    out_dir: pathlib.Path,
    stem: str,
    min_bytes: int = 10240,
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


_PMC_STATE = {"down_until": 0.0}


def _search_europe_pmc(query: str, max_hits: int = 10, journal_filter: str = "") -> List[Dict[str, Any]]:
    if time.monotonic() < _PMC_STATE["down_until"]:
        return []
    q_parts = [f"({query})", "OPEN_ACCESS:Y", "HAS_FT:Y", 'NOT (PUB_TYPE:"Meeting Abstracts" OR TITLE:"Abstracts from" OR TITLE:"Annual Meeting")']
    if journal_filter:
        jf = journal_filter.replace('"', "").strip()
        if jf:
            q_parts.append(f'JOURNAL:"{jf}"')
    q_enc = urllib.parse.quote(" AND ".join(q_parts))
    url = (
        f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
        f"query={q_enc}&format=json&pageSize={max_hits}&resultType=core&sort=RELEVANCE"
    )
    try:
        data = _http_get_json(url, timeout=14, ua=POLITE_BOT_UA)
        raw = (data.get("resultList") or {}).get("result") or []
        return [
            a for a in raw
            if not _is_junk_paper(
                str(a.get("title") or ""),
                str(a.get("journalTitle") or ((a.get("journalInfo") or {}).get("journal") or {}).get("title") or ""),
            )
        ]
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        if isinstance(exc, urllib.error.HTTPError) and exc.code in (429, 503):
            _PMC_STATE["down_until"] = time.monotonic() + 120.0
        LOGGER.warning("Europe PMC query failed (%s): %s", query, exc)
        return []


def _search_wikimedia_commons(
    query: str,
    structural_kw: List[str],
    fig_kw: List[str],
    max_hits: int = 4,
) -> List[Dict[str, Any]]:
    q_enc = urllib.parse.quote(query)
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
        f"&gsrsearch={q_enc}&gsrlimit={min(max_hits * 2, 10)}"
        f"&prop=imageinfo&iiprop=url|extmetadata|size|mime&iiurlwidth=1200&format=json"
    )
    try:
        data = _http_get_json(url, timeout=12, ua=POLITE_BOT_UA)
        pages = (data.get("query") or {}).get("pages") or {}
        out = []
        for p in sorted(pages.values(), key=lambda x: int(x.get("index", 999))):
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            mime = str(ii.get("mime") or "").lower()
            title = str(p.get("title") or "").replace("File:", "")
            thumb = ii.get("thumburl") or ii.get("url") or ""
            if not thumb or not any(m in mime for m in ("image/jpeg", "image/png", "image/svg", "image/webp")):
                continue
            if title.lower().endswith((".pdf", ".djvu", ".ogg", ".webm", ".tif", ".tiff")):
                continue
            cap = _clean_html((meta.get("ImageDescription") or {}).get("value", ""))[:260]
            if re.search(r"\b(thesis|dissertation|master.?s|ph\.?d|book\s+cover|title\s+page)\b", f"{title} {cap}", flags=re.I):
                continue
            rel = _score_figure_text(f"{title} {cap}", structural_kw, fig_kw)
            out.append({
                "channel": "wikimedia",
                "source": "Wikimedia Commons",
                "title": title,
                "journal": "Wikimedia Commons",
                "year": "",
                "doi": "",
                "pmcid": "",
                "license": (meta.get("LicenseShortName") or {}).get("value", "CC"),
                "caption": cap,
                "imageUrls": [thumb],
                "pageUrl": ii.get("descriptionurl", ""),
                "relevanceScore": rel,
                "score": rel + 2,
            })
        out.sort(key=lambda x: x["relevanceScore"], reverse=True)
        return out[:max_hits]
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Wikimedia Commons query failed (%s): %s", query, exc)
        return []


def _search_agy_web_fallback(
    agy_bin: str,
    topic: str,
    journal_hint: str,
    fig_type_hint: str,
    structural_kw: List[str],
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
            [
                agy_bin, "-p", prompt,
                "--output-format", "text",
                "--mode", "auto",
                "--dangerously-skip-permissions",
                "--effort", "low",
                "--disable-slash-commands",
                "--print-timeout", "75s",
            ],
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
    for idx, c in enumerate(items[:5], start=1):
        if not isinstance(c, dict):
            continue
        title = str(c.get("title") or topic)
        if _is_junk_paper(title, str(c.get("journal") or "")):
            continue
        pmcid = str(c.get("pmcid") or "").strip().upper()
        if pmcid and not pmcid.startswith("PMC"):
            pmcid = ""
        img_urls: List[str] = []
        fig_lbl = str(c.get("figureLabel") or f"Fig. {idx}")
        cap = str(c.get("caption") or "")
        rel = _score_figure_text(f"{fig_lbl} {cap} {title}", structural_kw, fig_keywords, title)
        if pmcid:
            pmc_figs = _extract_pmc_html_figures(pmcid, structural_kw, fig_keywords, title)
            if pmc_figs:
                img_urls.extend(pmc_figs[0]["imageUrls"])
                fig_lbl = pmc_figs[0]["label"] or fig_lbl
                cap = pmc_figs[0]["caption"] or cap
                rel = max(rel, pmc_figs[0]["relevanceScore"])
        direct = str(c.get("imageUrl") or "").strip()
        if direct.startswith(("http://", "https://")) and direct not in img_urls:
            img_urls.append(direct)
        local_p = _try_download_image(img_urls, cache_dir, f"web_{pmcid or idx}_{fig_lbl}") if (download and img_urls) else None
        out.append({
            "channel": "agy_web_fallback",
            "source": "Antigravity Web Search",
            "title": title,
            "journal": str(c.get("journal") or journal_hint or "Web Reference"),
            "year": str(c.get("year") or ""),
            "doi": str(c.get("doi") or ""),
            "pmcid": pmcid,
            "license": str(c.get("license") or "Reference"),
            "figureLabel": fig_lbl,
            "caption": cap[:320],
            "imageUrl": img_urls[0] if img_urls else "",
            "pageUrl": str(c.get("pageUrl") or (f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/" if pmcid else "")),
            "localPath": str(local_p) if local_p else "",
            "relevanceScore": max(rel, 6 if local_p else rel),
            "score": rel + (6 if local_p else 0),
            "matchedQuery": topic,
        })
    return out


def _process_pmc_article(
    art: Dict[str, Any],
    structural_kw: List[str],
    fig_keywords: List[str],
    cache_dir: pathlib.Path,
    download: bool,
    matched_q: str,
) -> Optional[Dict[str, Any]]:
    pmcid = str(art.get("pmcid") or "").strip()
    if not pmcid:
        return None
    title = str(art.get("title") or "")
    j_title = str(art.get("journalTitle") or ((art.get("journalInfo") or {}).get("journal") or {}).get("title") or "")
    if _is_junk_paper(title, j_title):
        return None
    figs = _extract_pmc_html_figures(pmcid, structural_kw, fig_keywords, title)
    if not figs:
        return None
    best = figs[0]
    rel = int(best.get("relevanceScore", 0))
    local_p = _try_download_image(best["imageUrls"], cache_dir, f"{pmcid}_{best['figId']}") if download else None
    j_bonus = 2 if any(k in j_title.lower() for k in ("nature", "science", "cell", "pnas", "elife")) else 0
    return {
        "channel": "oa_pmc",
        "source": "Europe PMC + NCBI PMC OA",
        "title": title,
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
        "relevanceScore": rel,
        "score": rel + j_bonus + (3 if local_p else 0),
        "matchedQuery": matched_q,
    }


def _rerank_candidates_with_builtin_ai(
    agy_bin: str,
    topic: str,
    fig_type_hint: str,
    candidates: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Fast caption/title relevance reranker promoting the most visually faithful diagram to #1."""
    dl = [c for c in candidates if c.get("localPath")]
    if not agy_bin or len(dl) < 2:
        return candidates
    brief = [
        {
            "idx": i,
            "channel": c.get("channel", ""),
            "journal": c.get("journal", ""),
            "title": (c.get("title") or "")[:110],
            "figureLabel": c.get("figureLabel", ""),
            "caption": (c.get("caption") or "")[:200],
            "heuristicScore": c.get("relevanceScore", 0),
        }
        for i, c in enumerate(dl[:8])
    ]
    prompt = build_search_rerank_prompt(topic, fig_type_hint, json.dumps(brief, ensure_ascii=False))
    try:
        proc = subprocess.run(
            [agy_bin, "-p", prompt, "--output-format", "text", "--effort", "low", "--disable-slash-commands", "--print-timeout", "28s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=35,
        )
        m = re.search(r"\{.*\}", (proc.stdout or "").strip(), flags=re.S)
        if m:
            parsed = json.loads(m.group(0))
            order = parsed.get("ranked_indices") or []
            if isinstance(order, list) and order:
                picked: List[Dict[str, Any]] = []
                used: set[int] = set()
                for idx in order:
                    if isinstance(idx, int) and 0 <= idx < len(dl) and idx not in used:
                        used.add(idx)
                        item = dict(dl[idx])
                        item["rerankReason"] = str(parsed.get("reason") or "")[:120]
                        picked.append(item)
                for i, c in enumerate(dl):
                    if i not in used:
                        picked.append(c)
                rest = [c for c in candidates if not c.get("localPath")]
                return picked + rest
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        LOGGER.debug("Search candidate rerank skipped: %s", exc)
    return candidates


def _append_open_asset_fallback(
    candidates: List[Dict[str, Any]],
    channels_used: List[str],
    topic: str,
    en_queries: List[str],
    cache_dir: pathlib.Path,
    download: bool,
    max_results: int,
) -> None:
    """Cached Wikimedia SVG/bitmap + Openverse diagram search so common topics never come back empty."""
    have = len([c for c in candidates if c.get("localPath") or not download])
    if have >= max(2, max_results // 2):
        return
    from asset_search import _search_commons_assets, _search_openverse
    seen = {str(c.get("imageUrl") or "") for c in candidates}
    base = (en_queries or [topic])[0]
    plans = [("wikimedia", base, "photo"), ("wikimedia_svg", base, "svg"), ("openverse", base, ""), ("wikimedia", f"{base} diagram", "photo")]
    for ch_name, q, kind in plans:
        if len([c for c in candidates if c.get("localPath") or not download]) >= max_results:
            break
        try:
            hits = _search_openverse(cache_dir, q, max_results=4, download=download) if ch_name == "openverse" else _search_commons_assets(cache_dir, q, kind=kind, max_results=4, download=download)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            LOGGER.warning("Open asset fallback %s failed (%s): %s", ch_name, q, exc)
            continue
        if ch_name not in channels_used:
            channels_used.append(ch_name)
        for h in hits:
            url = str(h.get("imageUrl") or "")
            if not url or url in seen or (download and not h.get("localPath")):
                continue
            seen.add(url)
            title = str(h.get("title") or q)
            rel = max(3, _score_figure_text(title, [w for w in base.lower().split() if len(w) >= 3], []))
            candidates.append({
                "channel": ch_name, "source": h.get("source") or ch_name, "title": title,
                "journal": h.get("source") or "Open License", "year": "", "doi": "", "pmcid": "",
                "license": h.get("license") or "CC", "figureLabel": title[:48], "caption": title,
                "imageUrl": url, "pageUrl": h.get("pageUrl") or "", "localPath": h.get("localPath") or "",
                "relevanceScore": rel, "score": rel + (3 if h.get("localPath") else 0), "matchedQuery": q,
            })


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
    exclude_urls: Optional[List[str]] = None,
    batch: int = 0,
) -> Dict[str, Any]:
    """Execute SciFigureStudio's Dual-Channel academic reference figure search pipeline."""
    q_clean = str(query or "").strip()
    if not q_clean:
        return {"ok": False, "code": "ERR_BAD_REQUEST", "error": "Search query cannot be empty."}

    batch_n = max(0, int(batch or 0))
    excl_set = {str(x).strip() for x in (exclude_urls or []) if str(x).strip()}

    def _is_excluded(cand: Dict[str, Any]) -> bool:
        if not excl_set:
            return False
        for k in ("imageUrl", "localPath", "pmcid", "pageUrl"):
            v = str(cand.get(k) or "").strip()
            if v and v in excl_set:
                return True
        return False

    expanded = _expand_query_with_builtin_ai(agy_bin if use_ai_expand else "", q_clean, journal_hint, fig_type_hint)
    expanded, query_meta = augment_search_expansion(f"{q_clean} {fig_type_hint}".strip(), expanded)
    en_queries = list(expanded.get("english_queries") or [q_clean])
    if batch_n > 0 and len(en_queries) > 1:
        rot = batch_n % len(en_queries)
        en_queries = en_queries[rot:] + en_queries[:rot]
    j_filters = expanded.get("journal_filters") or []
    structural_kw = expanded.get("structural_keywords") or []
    fig_keywords = expanded.get("figure_keywords") or []

    cache_dir = project_dir / "drafts" / "ai_search_cache"
    candidates: List[Dict[str, Any]] = []
    channels_used: List[str] = []
    fetch_cap = max_results + min(18, len(excl_set) + batch_n * max_results)

    if channel != "web":
        channels_used.append("oa_pmc")
        seen_pmc: set[str] = set()
        raw_arts: List[tuple[Dict[str, Any], str]] = []
        pmc_hits = min(20, 8 + batch_n * 4)
        for jf in j_filters[:2]:
            for art in _search_europe_pmc(en_queries[0], max_hits=pmc_hits, journal_filter=jf):
                pmcid = str(art.get("pmcid") or "").strip()
                if pmcid and pmcid not in seen_pmc and pmcid not in excl_set:
                    seen_pmc.add(pmcid)
                    raw_arts.append((art, f"{en_queries[0]} [JOURNAL:{jf}]"))
        for eq in en_queries[:4]:
            if len(raw_arts) >= fetch_cap * 2:
                break
            for art in _search_europe_pmc(eq, max_hits=pmc_hits):
                pmcid = str(art.get("pmcid") or "").strip()
                if pmcid and pmcid not in seen_pmc and pmcid not in excl_set:
                    seen_pmc.add(pmcid)
                    raw_arts.append((art, eq))

        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [
                ex.submit(_process_pmc_article, art, structural_kw, fig_keywords, cache_dir, download, mq)
                for art, mq in raw_arts[: max(8, min(18, fetch_cap * 2))]
            ]
            for fut in as_completed(futs):
                try:
                    item = fut.result()
                except Exception as exc:
                    LOGGER.warning("PMC article worker skipped: %s", exc)
                    continue
                if item and not _is_excluded(item):
                    candidates.append(item)

        # Penalize cross-domain PMC hits before checking high-relevance threshold!
        candidates = apply_topology_rerank(query_meta, candidates)
        rel_dl = len([c for c in candidates if c.get("localPath") and c.get("domainCompatible", True) and int(c.get("relevanceScore") or 0) >= MIN_RELEVANCE_SCORE])
        if rel_dl < 2 or batch_n > 0:
            channels_used.append("wikimedia")
            for cq in (expanded.get("commons_queries") or [en_queries[0]])[:3]:
                for item in _search_wikimedia_commons(cq, structural_kw, fig_keywords, max_hits=min(8, 3 + batch_n * 2)):
                    img_u = (item.get("imageUrls") or [""])[0]
                    if img_u in excl_set:
                        continue
                    local_p = _try_download_image(item["imageUrls"], cache_dir, f"wc_{item['title']}") if download else None
                    item["localPath"] = str(local_p) if local_p else ""
                    item["imageUrl"] = img_u
                    item["figureLabel"] = item["title"][:48]
                    item["matchedQuery"] = cq
                    if local_p:
                        item["score"] = item.get("score", 1) + 3
                    if not _is_excluded(item):
                        candidates.append(item)

    # Trigger Channel 2 (Antigravity Web-Search Fallback) when high-relevance OA hits < 2 OR channel=="web"
    _append_open_asset_fallback(candidates, channels_used, q_clean, en_queries, cache_dir, download, max(max_results, fetch_cap))
    candidates = [c for c in candidates if not _is_excluded(c)]
    candidates = apply_topology_rerank(query_meta, candidates)
    rel_dl_after = len([c for c in candidates if c.get("localPath") and c.get("domainCompatible", True) and int(c.get("relevanceScore") or 0) >= MIN_RELEVANCE_SCORE])
    if (channel == "web" or (use_web_fallback and (rel_dl_after < 2 or (batch_n > 0 and len(candidates) < max_results)))) and agy_bin:
        channels_used.append("agy_web_fallback")
        web_items = _search_agy_web_fallback(
            agy_bin, q_clean, journal_hint, fig_type_hint, structural_kw, fig_keywords, cache_dir, download,
        )
        candidates.extend([w for w in web_items if not _is_excluded(w)])

    candidates = apply_topology_rerank(query_meta, candidates)
    if agy_bin and use_ai_expand:
        compat = [c for c in candidates if c.get("domainCompatible", True)]
        incompat = [c for c in candidates if not c.get("domainCompatible", True)]
        candidates = (_rerank_candidates_with_builtin_ai(agy_bin, q_clean, fig_type_hint, compat) if len(compat) >= 2 else compat) + incompat

    top = candidates[:max_results]
    return {
        "ok": True,
        "query": q_clean,
        "batch": batch_n,
        "excludedCount": len(excl_set),
        "hasMore": len(candidates) > len(top),
        "promptVersion": PROMPT_VERSION,
        "topology": query_meta["topology"],
        "topologyLabel": query_meta["topologyLabel"],
        "domainFamily": query_meta["domainFamily"],
        "domainLabel": query_meta["domainLabel"],
        "channelsUsed": channels_used,
        "expansionMode": expanded.get("mode", ""),
        "expandedQueries": en_queries,
        "journalFilters": j_filters,
        "structuralKeywords": structural_kw,
        "figureKeywords": fig_keywords,
        "highRelevanceCount": len([c for c in top if c.get("localPath") and c.get("domainCompatible", True) and int(c.get("relevanceScore") or 0) >= MIN_RELEVANCE_SCORE]),
        "downloadedCount": len([c for c in top if c.get("localPath")]),
        "count": len(top),
        "results": top,
    }
