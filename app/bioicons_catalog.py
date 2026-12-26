"""Full 2,829-item Bioicons scientific SVG catalog browser, CSP-safe local preview cache,
and permanent project asset store (editable/project_assets/) for SciFigureStudio."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import pathlib
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Set, Tuple

from storage_guard import atomic_write_json, load_json_checked, validate_safe_path
from svg_sanitizer import sanitize_svg_markup

LOGGER = logging.getLogger("scifigure.bioicons")
APP_DIR = pathlib.Path(__file__).resolve().parent
BUNDLED_INDEX_PATH = APP_DIR / "web" / "assets" / "bioicons_index.json"
BUNDLED_SVG_DIR = APP_DIR / "web" / "assets" / "bioicons_svg"
USER_AGENT = "SciFigureStudio/4.5 (Desktop Academic Diagram Workbench)"

_PER_URL_TIMEOUT = 4.0
_FAIL_TTL_SEC = 180.0
_INDEX_LOCK = threading.Lock()
_INDEX_ITEMS: Optional[List[Dict[str, Any]]] = None
_INDEX_BY_ID: Dict[str, Dict[str, Any]] = {}
_SLUG_BY_ID: Dict[str, str] = {}
_FAIL_LOCK = threading.Lock()
_ICON_FAIL_CACHE: Dict[str, Tuple[float, str]] = {}
_HOST_FAIL_UNTIL: Dict[str, float] = {}
_NET_SEMAPHORE = threading.BoundedSemaphore(6)

_ZH_EN_HINTS: Dict[str, List[str]] = {
    "细胞": ["cell", "membrane", "nucleus", "organelle"],
    "抗体": ["antibody", "igg", "immunoglobulin"],
    "蛋白": ["protein", "receptor", "enzyme"],
    "基因": ["dna", "rna", "gene", "chromosome", "plasmid"],
    "神经": ["neuron", "brain", "synapse", "axon"],
    "脑": ["brain", "neuron", "cortex"],
    "肺": ["lung", "alveoli", "respiratory"],
    "心": ["heart", "cardiac", "vessel"],
    "血": ["blood", "erythrocyte", "leukocyte", "vessel"],
    "病毒": ["virus", "coronavirus", "phage", "capsid"],
    "细菌": ["bacteria", "bacterium", "microbe", "coli"],
    "鼠": ["mouse", "rat", "rodent"],
    "小鼠": ["mouse", "mice"],
    "人": ["human", "body", "person", "patient"],
    "显微镜": ["microscope", "lens", "optics"],
    "试管": ["tube", "flask", "beaker", "pipette", "eppendorf"],
    "烧瓶": ["flask", "beaker", "erlenmeyer"],
    "移液": ["pipette", "pipet", "microplate"],
    "仪器": ["apparatus", "centrifuge", "spectrometer", "pcr", "hplc"],
    "化学": ["chemistry", "molecule", "benzene", "flask", "atom"],
    "植物": ["plant", "leaf", "arabidopsis", "algae", "root"],
    "机器学习": ["machine_learning", "neural", "pytorch", "tensorflow", "gpu"],
    "网络": ["network", "neural", "graph", "server"],
    "芯片": ["chip", "cpu", "gpu", "microfluidic"],
    "肿瘤": ["tumor", "cancer", "carcinoma"],
    "免疫": ["immune", "immunology", "t_cell", "macrophage", "antibody"],
}


def _safe_slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_\-]", "_", str(text or "")).strip("_")[:56]
    h = hashlib.sha1(str(text or "").encode("utf-8", errors="ignore")).hexdigest()[:8]
    return f"{s}_{h}" if s else f"bio_{h}"


def _make_item_id(entry: Dict[str, Any]) -> str:
    lic = str(entry.get("license") or "cc-0").strip()
    cat = str(entry.get("category") or "General").strip()
    author = str(entry.get("author") or "unknown").strip()
    name = str(entry.get("name") or "icon").strip()
    return f"biofull:{lic}/{cat}/{author}/{name}"


def _bioicon_rel_path(entry: Dict[str, Any]) -> str:
    lic = urllib.parse.quote(str(entry.get("license") or "cc-0"), safe="")
    cat = urllib.parse.quote(str(entry.get("category") or ""), safe="")
    author = urllib.parse.quote(str(entry.get("author") or ""), safe="")
    name = urllib.parse.quote(str(entry.get("name") or ""), safe="")
    return f"{lic}/{cat}/{author}/{name}.svg"


def _bioicon_mirror_urls(entry: Dict[str, Any]) -> List[str]:
    rel = _bioicon_rel_path(entry)
    return [
        f"https://cdn.jsdelivr.net/gh/duerrsimon/bioicons@main/static/icons/{rel}",
        f"https://bioicons.com/icons/{rel}",
        f"https://raw.githubusercontent.com/duerrsimon/bioicons/main/static/icons/{rel}",
    ]


def _bioicon_svg_url(entry: Dict[str, Any]) -> str:
    return _bioicon_mirror_urls(entry)[0]


def _fetch_url_bounded(url: str, timeout: float = _PER_URL_TIMEOUT) -> bytes:
    """Wall-clock bounded HTTP GET so Windows DNS/TLS stalls never exceed timeout."""
    eff_t = max(0.8, min(_PER_URL_TIMEOUT, float(timeout or _PER_URL_TIMEOUT)))
    box: Dict[str, Any] = {}
    done = threading.Event()

    def _run() -> None:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=eff_t) as resp:
                box["data"] = resp.read()
        except Exception as exc:  # noqa: BLE001
            box["err"] = exc
        finally:
            done.set()

    threading.Thread(target=_run, daemon=True).start()
    if not done.wait(timeout=eff_t + 0.35):
        raise TimeoutError(f"Timed out after {eff_t:.1f}s")
    if "err" in box:
        raise box["err"]
    return box.get("data") or b""


def load_bioicons_index() -> List[Dict[str, Any]]:
    global _INDEX_ITEMS, _INDEX_BY_ID, _SLUG_BY_ID
    with _INDEX_LOCK:
        if _INDEX_ITEMS is not None:
            return _INDEX_ITEMS
        raw: List[Dict[str, Any]] = []
        if BUNDLED_INDEX_PATH.exists():
            loaded = load_json_checked(BUNDLED_INDEX_PATH, [], LOGGER)
            if isinstance(loaded, list):
                raw = loaded
        if not raw:
            for idx_u in (
                "https://cdn.jsdelivr.net/gh/duerrsimon/bioicons@main/static/icons/icons.json",
                "https://bioicons.com/icons/icons.json",
            ):
                try:
                    arr = json.loads(_fetch_url_bounded(idx_u, timeout=_PER_URL_TIMEOUT).decode("utf-8", errors="replace"))
                    if isinstance(arr, list) and arr:
                        raw = arr
                        atomic_write_json(BUNDLED_INDEX_PATH, arr)
                        break
                except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
                    LOGGER.warning("Live Bioicons index fetch failed (%s): %s", idx_u, exc)
        out: List[Dict[str, Any]] = []
        by_id: Dict[str, Dict[str, Any]] = {}
        slug_by_id: Dict[str, str] = {}
        seen = set()
        for it in raw:
            if not isinstance(it, dict) or not it.get("name"):
                continue
            iid = _make_item_id(it)
            if iid in seen:
                continue
            seen.add(iid)
            rec = {
                "id": iid,
                "name": str(it.get("name") or ""),
                "category": str(it.get("category") or "General_items"),
                "author": str(it.get("author") or ""),
                "license": str(it.get("license") or "cc-0"),
                "svgUrl": _bioicon_svg_url(it),
            }
            out.append(rec)
            by_id[iid] = rec
            slug_by_id[iid] = _safe_slug(iid)
        _INDEX_ITEMS = out
        _INDEX_BY_ID = by_id
        _SLUG_BY_ID = slug_by_id
        return out


def _bio_cache_dir(project_dir: pathlib.Path) -> pathlib.Path:
    d = project_dir / "drafts" / "ai_search_cache" / "bioicons_full"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _project_assets_dir(project_dir: pathlib.Path) -> pathlib.Path:
    d = project_dir / "editable" / "project_assets"
    d.mkdir(parents=True, exist_ok=True)
    return d


_CAT_ZH: Dict[str, str] = {
    "Amino-Acids": "氨基酸结构", "Animals": "实验动物", "Blood_Immunology": "血液与免疫",
    "Cell_culture": "细胞培养", "Cell_lines": "细胞系", "Cell_membrane": "细胞膜",
    "Cell_types": "细胞类型", "Chemistry": "化学分子", "Chemo-_and_Bioinformatics": "生物信息",
    "Computer_hardware": "计算硬件", "Epigenetics": "表观遗传", "Extracellular_matrix": "细胞外基质",
    "General_items": "通用科研项", "Genetics": "遗传学", "Genomics": "基因组学",
    "Human_physiology": "人体生理", "Imaging": "显微成像", "Intracellular_components": "细胞器结构",
    "Lab_apparatus": "实验仪器", "Machine_Learning": "机器学习", "Microbiology": "微生物",
    "Molecular_Biology": "分子生物学", "Molecular_modelling": "分子建模", "Nanotechnology": "纳米技术",
    "Neuroscience": "神经科学", "Nucleic_acids": "核酸与基因", "Oncology": "肿瘤学",
    "Parasites": "寄生虫", "People-Other": "人物与群体", "Peptides": "多肽结构",
    "Plants_Algae": "植物与藻类", "Procedures": "实验流程", "Receptors_channels": "受体与通道",
    "Safety_symbols": "安全标识", "Scientific_graphs": "科研微图", "Tissues": "组织切片",
    "Viruses": "病毒学",
}

_DEFAULT_PRIORITY_CATS = {
    "Lab_apparatus": 24, "Cell_types": 22, "Intracellular_components": 20,
    "Human_physiology": 20, "Neuroscience": 19, "Blood_Immunology": 19,
    "Nucleic_acids": 18, "Animals": 18, "Microbiology": 17, "Viruses": 16,
    "Molecular_Biology": 16, "Plants_Algae": 15, "Nanotechnology": 15,
    "Imaging": 15, "Scientific_graphs": 14, "Receptors_channels": 14,
}
_DEFAULT_DEMOTED_CATS = {"Machine_Learning": -30, "Amino-Acids": -28, "Safety_symbols": -20, "Peptides": -18}
_PRIORITY_NAME_HINTS = (
    "microscope", "dna", "rna", "antibody", "neuron", "mouse", "brain", "heart", "lung",
    "pipette", "flask", "beaker", "centrifuge", "petri", "tube", "cell", "mitochondri",
    "nucleus", "membrane", "virus", "bacteri", "plasmid", "chromosome", "macrophage",
    "receptor", "protein", "tumor", "leaf", "plant", "syringe", "microplate",
)
_LOGO_DEMOTE_HINTS = (
    "logo", "pytorch", "tensorflow", "keras", "python", "jupyter", "github", "docker",
    "rstudio", "scikit", "pandas", "numpy", "linux", "windows", "apple", "android",
    "vscode", "anaconda", "conda", "latex", "bioconductor", "galaxy", "nextflow",
)


def _default_icon_rank(it: Dict[str, Any]) -> Tuple[int, int, str]:
    cat = str(it.get("category") or "")
    nl = str(it.get("name") or "").lower()
    score = _DEFAULT_PRIORITY_CATS.get(cat, 4) + _DEFAULT_DEMOTED_CATS.get(cat, 0)
    if any(h in nl for h in _LOGO_DEMOTE_HINTS):
        score -= 50
    for idx, kw in enumerate(_PRIORITY_NAME_HINTS):
        if nl == kw or nl.startswith(kw + "-") or nl.startswith(kw + "_"):
            score += 40 - min(idx, 20)
            break
        if kw in nl:
            score += 18
            break
    if str(it.get("license") or "").lower().startswith("cc-0"):
        score += 2
    return (-score, len(nl), nl)


def _shared_bio_cache_dir() -> pathlib.Path:
    d = pathlib.Path.home() / ".cache" / "scifigure" / "bioicons_full"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _collect_cached_slugs(project_dir: pathlib.Path) -> Set[str]:
    slugs: Set[str] = set()
    for d in (_bio_cache_dir(project_dir), _shared_bio_cache_dir(), BUNDLED_SVG_DIR):
        if not d.exists():
            continue
        try:
            with os.scandir(d) as entries:
                for ent in entries:
                    if ent.name.endswith(".svg") and ent.is_file():
                        try:
                            if ent.stat().st_size >= 60:
                                slugs.add(ent.name[:-4])
                        except OSError as exc:
                            LOGGER.debug("Skip unreadable Bioicon cache entry %s: %s", ent.name, exc)
        except OSError as exc:
            LOGGER.debug("Skip unreadable Bioicon cache dir %s: %s", d, exc)
    return slugs


def query_bioicons(
    project_dir: pathlib.Path,
    *,
    q: str = "",
    cat: str = "all",
    page: int = 1,
    page_size: int = 48,
    offline_only: bool = False,
) -> Dict[str, Any]:
    items = load_bioicons_index()
    cached_slugs = _collect_cached_slugs(project_dir)

    def _is_cached(it: Dict[str, Any]) -> bool:
        slug = _SLUG_BY_ID.get(it["id"]) or _safe_slug(it["id"])
        return slug in cached_slugs

    cached_count = sum(1 for it in items if _is_cached(it))
    pool_items = [it for it in items if _is_cached(it)] if offline_only else items

    cat_counts: Dict[str, int] = {}
    for it in pool_items:
        c = it["category"]
        cat_counts[c] = cat_counts.get(c, 0) + 1
    categories = [{"id": "all", "name": "全部分类", "count": len(pool_items)}] + [
        {"id": k, "name": _CAT_ZH.get(k, k.replace("_", " ")), "count": v}
        for k, v in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    q_clean = str(q or "").strip().lower()
    cat_clean = str(cat or "all").strip()
    toks: List[str] = []
    if q_clean:
        for t in re.split(r"[\s,/_-]+", q_clean):
            if not t:
                continue
            toks.append(t)
            for zh, en_list in _ZH_EN_HINTS.items():
                if zh in t:
                    toks.extend(en_list)
        toks = list(dict.fromkeys(toks))

    matched: List[Tuple[float, Dict[str, Any]]] = []
    for it in pool_items:
        if cat_clean and cat_clean != "all" and it["category"] != cat_clean:
            continue
        if not toks:
            matched.append((0.0, it))
            continue
        hay = f"{it['name']} {it['category']} {_CAT_ZH.get(it['category'], '')} {it['author']}".lower()
        nl = it["name"].lower()
        sc = 0.0
        for tok in toks:
            if tok == nl:
                sc += 10.0
            elif tok in nl:
                sc += 5.0
            elif tok in hay:
                sc += 2.0
        if sc > 0:
            matched.append((sc, it))

    if toks:
        matched.sort(key=lambda pair: (-pair[0], 0 if _is_cached(pair[1]) else 1, len(pair[1]["name"]), pair[1]["name"]))
    else:
        matched.sort(key=lambda pair: (0 if _is_cached(pair[1]) else 1, *_default_icon_rank(pair[1])))
        if cat_clean == "all":
            # Diversify page 1 within cached-first and remote tiers (avoids foam-cell-1..5 / dna-1..7 runs)
            seen_stems: Dict[str, int] = {}
            tiered: List[Tuple[int, int, int, Tuple[float, Dict[str, Any]]]] = []
            for idx, pair in enumerate(matched):
                c_tier = 0 if _is_cached(pair[1]) else 1
                nl = str(pair[1].get("name") or "").lower()
                stem = re.sub(r"[\d_\-\s]+$", "", nl).split("_")[0].split("-")[0][:10] or nl
                key_s = f"{c_tier}:{stem}"
                cnt = seen_stems.get(key_s, 0)
                seen_stems[key_s] = cnt + 1
                tiered.append((c_tier, cnt, idx, pair))
            tiered.sort(key=lambda t: (t[0], t[1] if t[2] < 240 else t[1] + 10, t[2]))
            matched = [t[3] for t in tiered]

    ps = max(12, min(120, int(page_size or 48)))
    total_filtered = len(matched)
    total_pages = max(1, (total_filtered + ps - 1) // ps)
    pg = max(1, min(total_pages, int(page or 1)))
    start = (pg - 1) * ps
    page_items = [
        {
            **it,
            "cached": _is_cached(it),
            "previewUrl": f"/api/bioicons/preview?id={urllib.parse.quote(it['id'])}",
        }
        for _, it in matched[start:start + ps]
    ]

    return {
        "ok": True,
        "total": len(items),
        "cachedCount": cached_count,
        "offlineOnly": bool(offline_only),
        "filteredTotal": total_filtered,
        "page": pg,
        "pageSize": ps,
        "totalPages": total_pages,
        "categories": categories,
        "items": page_items,
    }


def _ensure_bioicon_bytes(
    project_dir: pathlib.Path,
    icon_id: str,
    timeout: float = _PER_URL_TIMEOUT,
    *,
    total_budget: float = 9.0,
    is_preview: bool = False,
) -> Tuple[Optional[Dict[str, Any]], Optional[bytes], str]:
    load_bioicons_index()
    rec = _INDEX_BY_ID.get(str(icon_id or "").strip())
    if not rec:
        return None, None, "未在 Bioicons 图标库中找到该图标编号。"

    fname = f"{_SLUG_BY_ID.get(rec['id']) or _safe_slug(rec['id'])}.svg"
    cache_file = _bio_cache_dir(project_dir) / fname
    if cache_file.exists() and cache_file.stat().st_size >= 60:
        return rec, cache_file.read_bytes(), ""

    for local_src in (_shared_bio_cache_dir() / fname, BUNDLED_SVG_DIR / fname):
        if local_src.exists() and local_src.stat().st_size >= 60:
            raw = local_src.read_bytes()
            try:
                cache_file.write_bytes(raw)
            except OSError as exc:
                LOGGER.debug("Project bioicon cache mirror write skipped: %s", exc)
            return rec, raw, ""

    now = time.monotonic()
    with _FAIL_LOCK:
        cached_fail = _ICON_FAIL_CACHE.get(rec["id"])
        if cached_fail and now < cached_fail[0]:
            return rec, None, cached_fail[1]

    deadline = now + max(1.5, float(total_budget))
    per_t = max(1.0, min(_PER_URL_TIMEOUT, float(timeout or _PER_URL_TIMEOUT)))
    saw_404 = False
    saw_bad_svg = False
    tried_any = False

    for mirror_url in _bioicon_mirror_urls(rec):
        rem = deadline - time.monotonic()
        if rem <= 0.4:
            break
        host = urllib.parse.urlparse(mirror_url).netloc.lower()
        with _FAIL_LOCK:
            host_down = time.monotonic() < _HOST_FAIL_UNTIL.get(host, 0.0)
        if host_down:
            continue
        if not _NET_SEMAPHORE.acquire(timeout=0.25 if is_preview else min(2.0, rem)):
            break
        tried_any = True
        try:
            raw = _fetch_url_bounded(mirror_url, timeout=min(per_t, rem))
            if b"<svg" in raw[:1024].lower():
                try:
                    cache_file.write_bytes(raw)
                except OSError as exc:
                    LOGGER.debug("Project bioicon cache write skipped: %s", exc)
                try:
                    (_shared_bio_cache_dir() / fname).write_bytes(raw)
                except OSError as exc:
                    LOGGER.debug("Shared bioicon cache write skipped: %s", exc)
                with _FAIL_LOCK:
                    _ICON_FAIL_CACHE.pop(rec["id"], None)
                return rec, raw, ""
            saw_bad_svg = True
            LOGGER.warning("Bioicon mirror returned non-SVG payload (%s)", mirror_url)
        except urllib.error.HTTPError as exc:
            LOGGER.warning("Bioicon mirror HTTP %s (%s)", exc.code, mirror_url)
            if exc.code in (404, 410):
                saw_404 = True
            elif exc.code >= 500 or exc.code == 429:
                with _FAIL_LOCK:
                    _HOST_FAIL_UNTIL[host] = time.monotonic() + _FAIL_TTL_SEC
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            LOGGER.warning("Bioicon mirror unreachable (%s): %s", host, exc)
            with _FAIL_LOCK:
                _HOST_FAIL_UNTIL[host] = time.monotonic() + _FAIL_TTL_SEC
        finally:
            _NET_SEMAPHORE.release()

    if saw_bad_svg:
        zh_err = "远程返回的图标不是有效的 SVG 矢量文件，请换用其他图标。"
    elif saw_404:
        zh_err = "远程镜像暂未收录该图标文件，请优先选择带本地缓存标记的科研矢量图标。"
    else:
        zh_err = "当前网络无法快速拉取该在线科研矢量（已尝试 CDN 与官方镜像），请优先使用本地已缓存图标或稍后重试。"
    with _FAIL_LOCK:
        _ICON_FAIL_CACHE[rec["id"]] = (time.monotonic() + _FAIL_TTL_SEC, zh_err)
    return rec, None, zh_err


def _fallback_preview_svg(rec: Optional[Dict[str, Any]]) -> bytes:
    name = re.sub(r"[<>&\"']", "", str((rec or {}).get("name") or "SVG"))[:16]
    cat = re.sub(r"[<>&\"']", "", str((rec or {}).get("category") or "Bioicons")).replace("_", " ")[:18]
    xml = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 84">'
        '<rect x="6" y="6" width="108" height="72" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" stroke-dasharray="3 2"/>'
        f'<text x="60" y="34" text-anchor="middle" font-family="Arial,sans-serif" font-size="10.5" font-weight="600" fill="#1e3a5f">{name}</text>'
        f'<text x="60" y="50" text-anchor="middle" font-family="Arial,sans-serif" font-size="8.5" fill="#64748b">{cat}</text>'
        '<text x="60" y="66" text-anchor="middle" font-family="Arial,sans-serif" font-size="8" fill="#94a3b8">需联网缓存</text>'
        "</svg>"
    )
    return xml.encode("utf-8")


def get_bioicon_preview_bytes(project_dir: pathlib.Path, icon_id: str) -> Tuple[Optional[bytes], str]:
    rec, raw, err = _ensure_bioicon_bytes(project_dir, icon_id, timeout=3.0, total_budget=4.5, is_preview=True)
    if raw:
        return raw, ""
    if rec:
        return _fallback_preview_svg(rec), ""
    return None, err


def _extract_svg_viewbox(svg_text: str) -> str:
    head = svg_text[:2000]
    m = re.search(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', head, flags=re.I)
    if m:
        return m.group(1).strip()
    wm = re.search(r'\bwidth\s*=\s*["\']([0-9.]+)', head, flags=re.I)
    hm = re.search(r'\bheight\s*=\s*["\']([0-9.]+)', head, flags=re.I)
    if wm and hm:
        return f"0 0 {wm.group(1)} {hm.group(1)}"
    return "0 0 100 100"


def _namespace_svg_inner(inner: str, prefix: str) -> str:
    out = inner
    def_ids = set(re.findall(r'\bid="([^"]+)"', out))
    for oid in sorted(def_ids, key=len, reverse=True):
        if oid.startswith(prefix):
            continue
        out = out.replace(f'id="{oid}"', f'id="{prefix}{oid}"')
        out = out.replace(f"url(#{oid})", f"url(#{prefix}{oid})")
        out = out.replace(f'href="#{oid}"', f'href="#{prefix}{oid}"')
    style_blocks = "".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", out, flags=re.I))
    style_classes = set(re.findall(r"(?<![a-zA-Z0-9_-])\.([a-zA-Z][a-zA-Z0-9_-]{0,24})(?=[\s,{:.])", style_blocks))
    for cname in sorted(style_classes, key=len, reverse=True):
        if cname.startswith(prefix):
            continue
        nc = f"{prefix}{cname}"
        out = re.sub(rf"(?<![a-zA-Z0-9_-])\.{re.escape(cname)}(?=[\s,{{:.])", f".{nc}", out)
        out = re.sub(
            r'\bclass="([^"]*?)"',
            lambda m, _c=cname, _n=nc: 'class="' + re.sub(rf'(?:(?<=\s)|^){re.escape(_c)}(?=\s|$)', _n, m.group(1)) + '"',
            out,
        )
    return out


def _strip_hidden_bioicon_nodes(svg_text: str) -> str:
    """Remove SwissBioPics hidden tooltip <text visibility='hidden'> (inflates getBBox) and web credit watermarks."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text

    def _prune(parent: ET.Element) -> None:
        for ch in list(parent):
            tag = ch.tag.split("}", 1)[-1].lower() if "}" in ch.tag else ch.tag.lower()
            vis = str(ch.attrib.get("visibility") or "").strip().lower()
            disp = str(ch.attrib.get("display") or "").strip().lower()
            cid = str(ch.attrib.get("id") or "").strip().lower()
            cls = str(ch.attrib.get("class") or "").strip().lower()
            st = str(ch.attrib.get("style") or "").replace(" ", "").lower()
            if (
                vis == "hidden"
                or disp == "none"
                or "visibility:hidden" in st
                or "display:none" in st
                or cid in ("sib_copyright", "copyright", "credits")
                or (tag == "text" and ("subcell_description" in cls or "subcell_name" in cls))
            ):
                parent.remove(ch)
                continue
            _prune(ch)

    _prune(root)
    return ET.tostring(root, encoding="unicode")


def fetch_bioicon_editable(
    project_dir: pathlib.Path,
    icon_id: str,
    *,
    save_to_project: bool = True,
) -> Dict[str, Any]:
    rec, raw, err = _ensure_bioicon_bytes(project_dir, icon_id, timeout=_PER_URL_TIMEOUT, total_budget=9.0, is_preview=False)
    if not rec or not raw:
        return {"ok": False, "code": "ERR_NOT_FOUND", "error": err or "暂时无法获取该科研矢量图标，请稍后重试或选用本地缓存图标。"}
    svg_text = _strip_hidden_bioicon_nodes(raw.decode("utf-8", errors="replace"))
    ok_s, clean_inner = sanitize_svg_markup(svg_text, allow_image=False)
    if not ok_s and "image" in str(clean_inner).lower():
        vec_count = len(re.findall(r"<(?:path|circle|rect|polygon|ellipse|polyline|line)\b", svg_text, flags=re.I))
        if vec_count >= 2:
            stripped = re.sub(r"<image\b[^>]*>[\s\S]*?</image>|<image\b[^>]*/>", "", svg_text, flags=re.I)
            ok_s, clean_inner = sanitize_svg_markup(stripped, allow_image=False)
        else:
            ok_s, clean_inner = sanitize_svg_markup(svg_text, allow_image=True)
    if not ok_s:
        LOGGER.warning("Bioicon %s rejected by SVG sanitizer: %s", rec["id"], clean_inner)
        return {
            "ok": False,
            "code": "ERR_INVALID_OP",
            "error": f"图标“{rec['name']}”包含暂不支持的 SVG 结构，已拦截以保证画布安全，请换用其他图标。",
        }
    vb = _extract_svg_viewbox(svg_text)
    uid_pref = f"bf_{hashlib.sha1(rec['id'].encode('utf-8')).hexdigest()[:6]}_"
    scoped = _namespace_svg_inner(clean_inner, uid_pref)

    saved_path = ""
    if save_to_project:
        bdir = _project_assets_dir(project_dir) / "bioicons"
        bdir.mkdir(parents=True, exist_ok=True)
        dest = bdir / f"{_safe_slug(rec['id'])}.svg"
        if not dest.exists():
            dest.write_bytes(raw)
        saved_path = str(dest)
        _register_project_asset_manifest(
            project_dir,
            asset_id=rec["id"],
            title=rec["name"],
            kind="sci_vector",
            source="Bioicons Full (2829)",
            license_str=rec["license"].upper(),
            rel_path=str(dest.relative_to(project_dir)).replace("\\", "/"),
            view_box=vb,
        )

    return {
        "ok": True,
        "id": rec["id"],
        "name": rec["name"],
        "category": rec["category"],
        "author": rec["author"],
        "license": rec["license"].upper(),
        "viewBox": vb,
        "svgMarkup": scoped,
        "savedPath": saved_path,
    }


def _manifest_path(project_dir: pathlib.Path) -> pathlib.Path:
    return _project_assets_dir(project_dir) / "manifest.json"


def _register_project_asset_manifest(
    project_dir: pathlib.Path,
    *,
    asset_id: str,
    title: str,
    kind: str,
    source: str,
    license_str: str,
    rel_path: str,
    view_box: str = "",
) -> Dict[str, Any]:
    mp = _manifest_path(project_dir)
    items = load_json_checked(mp, [], LOGGER)
    if not isinstance(items, list):
        items = []
    entry = {
        "id": asset_id,
        "title": title,
        "kind": kind,
        "source": source,
        "license": license_str,
        "relPath": rel_path,
        "viewBox": view_box,
        "savedAt": int(time.time()),
    }
    items = [x for x in items if isinstance(x, dict) and x.get("id") != asset_id]
    items.insert(0, entry)
    atomic_write_json(mp, items[:400])
    return entry


def save_asset_to_project(
    project_dir: pathlib.Path,
    raw_path: str,
    *,
    title: str = "",
    kind: str = "photo",
    source: str = "Online Asset",
    license_str: str = "Open",
    allowed_roots: Optional[List[pathlib.Path]] = None,
) -> Dict[str, Any]:
    ok_p, code_p, src = validate_safe_path(
        raw_path, must_exist=True, expect_dir=False,
        allow_extensions={".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"},
        allowed_roots=allowed_roots or [project_dir],
    )
    if not ok_p or src is None:
        return {"ok": False, "code": code_p, "error": f"Invalid asset path: {raw_path}"}
    data = src.read_bytes()
    sha = hashlib.sha256(data).hexdigest()[:16]
    dest_dir = _project_assets_dir(project_dir) / "saved"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{_safe_slug(title or src.stem)}_{sha[:8]}{src.suffix.lower()}"
    if not dest.exists():
        shutil.copy2(src, dest)
    vb = _extract_svg_viewbox(data.decode("utf-8", errors="replace")) if src.suffix.lower() == ".svg" else ""
    rel = str(dest.relative_to(project_dir)).replace("\\", "/")
    entry = _register_project_asset_manifest(
        project_dir,
        asset_id=f"proj_{sha}",
        title=title or src.stem,
        kind=kind or ("svg" if src.suffix.lower() == ".svg" else "photo"),
        source=source,
        license_str=license_str,
        rel_path=rel,
        view_box=vb,
    )
    return {
        "ok": True,
        "asset": {
            **entry,
            "localPath": str(dest),
            "previewUrl": f"/api/assets/preview?path={urllib.parse.quote(str(dest))}",
        },
    }


def list_project_saved_assets(project_dir: pathlib.Path) -> Dict[str, Any]:
    items = load_json_checked(_manifest_path(project_dir), [], LOGGER)
    out = []
    if isinstance(items, list):
        for it in items:
            if not isinstance(it, dict) or not it.get("relPath"):
                continue
            full = (project_dir / it["relPath"]).resolve()
            if full.exists() and full.is_file():
                out.append({
                    **it,
                    "localPath": str(full),
                    "previewUrl": f"/api/assets/preview?path={urllib.parse.quote(str(full))}",
                })
    return {"ok": True, "count": len(out), "assets": out}


def resolve_preview_asset_file(project_dir: pathlib.Path, raw_path: str) -> Tuple[Optional[pathlib.Path], str]:
    ok_p, _, rp = validate_safe_path(
        raw_path, must_exist=True, expect_dir=False,
        allow_extensions={".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif"},
        allowed_roots=[project_dir / "drafts", project_dir / "editable"],
    )
    if not ok_p or rp is None:
        return None, ""
    mime = {
        ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
    }.get(rp.suffix.lower(), "application/octet-stream")
    return rp, mime
