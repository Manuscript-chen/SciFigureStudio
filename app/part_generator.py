"""Single-part text-free scientific visual generator & scope guard.

Enforces single-object isolation (blocking whole-figure/multi-panel/chart prompts),
injects strict pure-#FFFFFF text-free studio constraints, routes across configured
image generation backends (Gemini Imagen/Image -> OpenAI-compatible -> optional agy
-> instant offline scientific catalog / procedural fallback), and automatically runs
physical white-background matting (`app/part_matting.py`) on every output.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import pathlib
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageDraw, ImageFilter

from learning_memory import get_memory_dir
from part_matting import matte_white_background
from storage_guard import load_json_checked

LOGGER = logging.getLogger("scifigure.part_generator")
APP_DIR = pathlib.Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "web" / "assets"
USER_AGENT = "SciFigureStudio/5.0 (Single-Part Scientific Generator)"

_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE: Optional[List[Dict[str, Any]]] = None

# Scope guard patterns blocking whole-figure, multi-panel, flowchart, and chart requests.
_BLOCKED_SCOPE_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?:整张图|完整配图|整幅图|整图|全图|三栏|双栏|四宫格|多面板|多子图|"
            r"子图\s*[a-zA-Z0-9一二三四]|架构图|流程图|框架图|系统总览|总览图|机制总图|"
            r"技术路线图|实验流程图|完整流程图|完整架构)",
            re.I,
        ),
        "whole_figure_zh",
    ),
    (
        re.compile(
            r"\b(?:whole\s+figure|full\s+(?:figure|diagram|architecture|pipeline|workflow|chart|schematic)|"
            r"multi[- ]?panel|panels?\s+a\s*(?:,|&|and|/|-|\s)\s*b|"
            r"three[- ]?column|two[- ]?column|flowchart|block\s+diagram|"
            r"architecture\s+diagram|system\s+overview|workflow\s+diagram|"
            r"roadmap\s+diagram|with\s+text\s+labels|labeled\s+diagram)\b",
            re.I,
        ),
        "whole_figure_en",
    ),
    (
        re.compile(
            r"(?:柱状图|折线图|散点图|箱线图|小提琴图|热力图|饼图|直方图|混淆矩阵|雷达图|森林图|"
            r"\b(?:bar\s+chart|line\s+chart|scatter\s+plot|box\s+plot|violin\s+plot|"
            r"heatmap|roc\s+curve|kaplan[- ]?meier|forest\s+plot|pie\s+chart|histogram)\b)",
            re.I,
        ),
        "data_chart",
    ),
)

_STYLE_PRESETS: Dict[str, str] = {
    "nature_editorial": (
        "Nature Reviews editorial scientific illustration, subtle 3/4 isometric studio view, "
        "soft diffused top-left studio key light, refined matte ceramic and translucent glass "
        "materiality, gentle ambient occlusion"
    ),
    "clean_isometric_3d": (
        "Clean isometric 3D industrial scientific product render, brushed anodized metal and "
        "frosted optical glass, soft top-left studio lighting, crisp silhouette"
    ),
    "flat_scientific_vector": (
        "Publication-grade editorial flat-shaded scientific illustration, crisp clean contour, "
        "balanced academic palette, minimal micro-shading"
    ),
    "watercolor_editorial": (
        "Refined academic textbook scientific illustration with soft watercolor wash and clean "
        "fine-line editorial contour, gentle top-left daylight"
    ),
}

_BIO_INTENT_RE = re.compile(
    r"(?:细胞|蛋白|基因|抗体|病毒|细菌|神经|脑|肺|心脏|血管|小鼠|肿瘤|免疫|组织|器官|叶片|植物|"
    r"\b(?:cell|dna|rna|protein|antibody|virus|bacteria|neuron|brain|lung|heart|mouse|"
    r"tumor|cancer|immune|tissue|organ|membrane|mitochondria|ribosome|enzyme|plasmid)\b)",
    re.I,
)

_ZH_EN_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "边缘": ("edge", "hub", "gateway", "server", "nuc", "hardware"),
    "计算": ("edge", "server", "chip", "gpu", "workstation", "compute"),
    "主机": ("edge", "server", "box", "workstation", "hub"),
    "盒子": ("edge", "box", "hub", "gateway", "router"),
    "隐私": ("shield", "security", "edge", "hub", "gateway"),
    "盾": ("shield", "security", "hub", "edge"),
    "棱镜": ("prism", "optics", "optical", "spectrometer", "laser", "lens"),
    "光学": ("optical", "optics", "spectrometer", "laser", "lens", "camera"),
    "相机": ("camera", "rgbd", "vision", "optical", "lens"),
    "摄像头": ("camera", "rgbd", "vision", "hub"),
    "传感器": ("sensor", "imu", "lidar", "module", "mic"),
    "雷达": ("lidar", "radar", "scanner", "sensor"),
    "机器人": ("robot", "arm", "rover", "ugv", "drone"),
    "无人机": ("drone", "uav", "quadcopter", "aerial"),
    "芯片": ("chip", "fpga", "gpu", "npu", "processor", "board"),
    "电路": ("pcb", "fpga", "board", "chip", "circuit"),
    "网络": ("network", "router", "gateway", "neural", "graph", "5g"),
    "神经": ("neural", "network", "transformer", "attention", "cnn"),
    "模型": ("transformer", "attention", "neural", "cnn", "ai"),
    "账本": ("database", "ledger", "storage", "server", "blockchain", "cube"),
    "微流控": ("microfluidic", "syringe", "pump", "lab", "chip"),
    "药盒": ("pillbox", "pill", "dispenser", "medication", "capsule", "hci_home"),
    "用药": ("pillbox", "pill", "dispenser", "medication", "hci_home"),
    "适老": ("elderly", "senior", "hci_home", "home", "companion", "pillbox"),
    "居家": ("home", "tabletop", "floorplan", "hci_home", "speaker", "pillbox"),
    "音箱": ("speaker", "voice", "companion", "waveform", "tablet", "hci_home"),
    "监护": ("monitor", "vital", "oximeter", "ecg", "med_device"),
    "能源": ("solar", "battery", "wind", "grid", "power", "energy"),
    "电池": ("battery", "energy", "storage", "power"),
    "卫星": ("satellite", "orbit", "earth", "radar", "spatial"),
    "地球": ("earth", "globe", "climate", "ocean", "spatial"),
    "气候": ("climate", "earth", "atmosphere", "ocean", "weather"),
    "显微镜": ("microscope", "optics", "lens", "imaging"),
    "示波器": ("oscilloscope", "waveform", "instrument", "spectrometer"),
}


def validate_single_part_prompt(prompt: str) -> Dict[str, Any]:
    """Ensure prompt requests a single isolated visual part, never a whole figure or chart."""
    text = str(prompt or "").strip()
    if not text:
        return {
            "ok": False,
            "code": "ERR_EMPTY_PROMPT",
            "error": "Part prompt cannot be empty.",
        }
    for pattern, reason in _BLOCKED_SCOPE_PATTERNS:
        m = pattern.search(text)
        if m:
            matched = m.group(0)
            return {
                "ok": False,
                "code": "ERR_PART_SCOPE_BLOCKED",
                "reason": reason,
                "matched": matched,
                "error": (
                    f"Single-part generator only produces one isolated text-free visual part "
                    f"(blocked '{matched}' / {reason}). Build multi-panel layouts, text labels, "
                    f"arrows, and data charts natively on the editable vector canvas."
                ),
            }
    return {"ok": True}


def build_single_part_prompt(
    prompt: str,
    style_lock: str = "",
    style_preset: str = "nature_editorial",
) -> str:
    """Wrap a user part description with strict pure-#FFFFFF isolation and text-free rules."""
    base = str(prompt or "").strip()
    preset_key = str(style_preset or "nature_editorial").strip().lower()
    preset_desc = _STYLE_PRESETS.get(preset_key, _STYLE_PRESETS["nature_editorial"])
    lock_txt = str(style_lock or "").strip()

    clauses = [
        f"Single isolated scientific visual component: {base}.",
        f"Style: {preset_desc}.",
        "Composition: ONE single centered object or compact vignette with generous clean margin "
        "on a pure solid #FFFFFF seamless studio background, soft grounded contact shadow.",
        "Hard constraints: STRICTLY ZERO text, ZERO letters, ZERO numbers, ZERO labels, "
        "ZERO callout lines, ZERO arrows, ZERO diagram boxes, ZERO panel frames, ZERO watermarks.",
    ]
    if lock_txt:
        clauses.append(f"Color palette lock (stay harmonious with): {lock_txt}.")
    return " ".join(clauses)


def _load_image_gen_config() -> Dict[str, str]:
    """Load optional image API settings from memory/image_gen_config.json and env."""
    cfg_path = get_memory_dir() / "image_gen_config.json"
    file_cfg = load_json_checked(cfg_path, {}, LOGGER)
    if not isinstance(file_cfg, dict):
        file_cfg = {}

    def _pick(env_key: str, *json_keys: str, default: str = "") -> str:
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
        for jk in json_keys:
            fv = str(file_cfg.get(jk) or "").strip()
            if fv:
                return fv
        return default

    return {
        "gemini_key": _pick("GEMINI_API_KEY", "geminiApiKey", "gemini_api_key"),
        "gemini_model": _pick(
            "GEMINI_IMAGE_MODEL",
            "geminiImageModel",
            "gemini_image_model",
            default="imagen-3.0-generate-002",
        ),
        "openai_key": _pick("OPENAI_API_KEY", "openaiApiKey", "openai_api_key"),
        "openai_url": _pick(
            "OPENAI_BASE_URL",
            "openaiBaseUrl",
            "openai_base_url",
            default="https://api.openai.com/v1",
        ),
        "openai_model": _pick(
            "OPENAI_IMAGE_MODEL",
            "openaiImageModel",
            "openai_image_model",
            default="gpt-image-1",
        ),
        "custom_url": _pick(
            "SCIFIGURE_IMAGE_API_URL", "customApiUrl", "image_api_url"
        ),
        "custom_key": _pick(
            "SCIFIGURE_IMAGE_API_KEY", "customApiKey", "image_api_key"
        ),
        "custom_model": _pick(
            "SCIFIGURE_IMAGE_MODEL",
            "customModel",
            "image_model",
            default="gpt-image-1",
        ),
    }


def get_image_gen_status() -> Dict[str, Any]:
    """Inspect configured image backends without exposing raw API keys."""
    cfg = _load_image_gen_config()
    has_gemini = bool(cfg["gemini_key"])
    has_openai = bool(cfg["openai_key"] or (cfg["custom_url"] and cfg["custom_key"]))
    agy_path = shutil.which("agy") or ""
    if has_gemini:
        default_provider = "gemini"
    elif has_openai:
        default_provider = "openai"
    else:
        default_provider = "builtin_catalog"
    return {
        "hasGeminiKey": has_gemini,
        "hasOpenAIKey": has_openai,
        "hasAgyBin": bool(agy_path),
        "defaultProvider": default_provider,
        "configPath": str(get_memory_dir() / "image_gen_config.json"),
    }


def _call_gemini_image_api(
    prompt_used: str, api_key: str, model: str, timeout: int = 45
) -> bytes:
    """Invoke Gemini Imagen (:predict) or Gemini native image generation (:generateContent)."""
    model_id = model.strip() or "imagen-3.0-generate-002"
    if "imagen" in model_id.lower():
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:predict?key={api_key}"
        )
        payload: Dict[str, Any] = {
            "instances": [{"prompt": prompt_used}],
            "parameters": {"sampleCount": 1, "aspectRatio": "1:1"},
        }
    else:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent?key={api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt_used}]}],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
        }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    for pred in data.get("predictions") or []:
        b64 = pred.get("bytesBase64Encoded") or (pred.get("image") or {}).get(
            "bytesBase64Encoded"
        )
        if b64:
            return base64.b64decode(b64)
    for cand in data.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data") or {}
            if inline.get("data"):
                return base64.b64decode(inline["data"])
    raise RuntimeError("Gemini image API returned no image payload.")


def _call_openai_image_api(
    prompt_used: str,
    api_key: str,
    base_url: str,
    model: str,
    timeout: int = 45,
) -> bytes:
    """Invoke OpenAI or OpenAI-compatible /images/generations endpoint."""
    url = base_url.rstrip("/")
    if not url.endswith("/images/generations"):
        url = f"{url}/images/generations"

    payload: Dict[str, Any] = {
        "model": model.strip() or "gpt-image-1",
        "prompt": prompt_used,
        "n": 1,
        "size": "1024x1024",
    }
    if "dall-e" in payload["model"].lower():
        payload["response_format"] = "b64_json"

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    items = data.get("data") or []
    if not items or not isinstance(items[0], dict):
        raise RuntimeError("OpenAI image API returned empty data array.")
    first = items[0]
    if first.get("b64_json"):
        return base64.b64decode(first["b64_json"])
    if first.get("url"):
        img_req = urllib.request.Request(
            first["url"], headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(img_req, timeout=timeout) as img_resp:
            return img_resp.read()
    raise RuntimeError("OpenAI image API response missing b64_json and url.")


def _call_agy_image_gen(
    prompt_used: str, raw_path: pathlib.Path, agy_bin: str = ""
) -> Optional[bytes]:
    """Invoke local `agy` binary non-interactively when explicitly requested."""
    exe = agy_bin.strip() or (shutil.which("agy") or "")
    if not exe:
        return None
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    instruction = (
        f"Generate ONE single isolated text-free scientific part image on a pure #FFFFFF "
        f"white background and save it directly as PNG to: {raw_path}\nPrompt: {prompt_used}"
    )
    try:
        proc = subprocess.run(
            [exe, "-p", instruction],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if proc.returncode != 0:
            LOGGER.debug("agy invocation exited %s: %s", proc.returncode, proc.stderr[:240])
        if raw_path.exists() and raw_path.stat().st_size > 128:
            return raw_path.read_bytes()
    except (OSError, subprocess.SubprocessError) as exc:
        LOGGER.debug("agy image generation failed: %s", exc)
    return None


def _load_offline_catalog() -> List[Dict[str, Any]]:
    """Load and cache bundled specimens_pro.json & bioicons_pro.json SVG assets."""
    global _CATALOG_CACHE
    with _CATALOG_LOCK:
        if _CATALOG_CACHE is not None:
            return _CATALOG_CACHE
        merged: List[Dict[str, Any]] = []
        for fname, source in (
            ("specimens_pro.json", "specimens_pro"),
            ("bioicons_pro.json", "bioicons_pro"),
        ):
            fp = ASSETS_DIR / fname
            data = load_json_checked(fp, [], LOGGER)
            if not isinstance(data, list):
                continue
            for item in data:
                if not isinstance(item, dict) or not item.get("b"):
                    continue
                rec = dict(item)
                rec["_source"] = source
                merged.append(rec)
        _CATALOG_CACHE = merged
        return merged


def _tokenize_query(prompt: str) -> Tuple[List[str], bool]:
    """Extract lowercase ASCII tokens + expanded ZH->EN semantic keywords and bio intent."""
    lower = prompt.lower()
    en_tokens = re.findall(r"[a-z0-9]{2,}", lower)
    zh_chars = re.findall(r"[\u4e00-\u9fff]{2,}", prompt)
    tokens: List[str] = list(en_tokens)
    for zh_word in zh_chars:
        tokens.append(zh_word)
    for key, syns in _ZH_EN_SYNONYMS.items():
        if key in prompt:
            tokens.extend(syns)
    wants_bio = bool(_BIO_INTENT_RE.search(prompt))
    # Deduplicate preserving order.
    dedup = list(dict.fromkeys(tokens))
    return dedup, wants_bio


def _rank_catalog_candidates(prompt: str) -> List[Dict[str, Any]]:
    """Rank offline scientific SVG parts with non-bio preference unless bio is requested."""
    catalog = _load_offline_catalog()
    if not catalog:
        return []
    tokens, wants_bio = _tokenize_query(prompt)
    scored: List[Tuple[float, str, Dict[str, Any]]] = []

    for item in catalog:
        cat = str(item.get("c") or "").lower()
        name = str(item.get("n") or "").lower()
        keys = str(item.get("k") or "").lower()
        iid = str(item.get("id") or "").lower()
        hay = f"{iid} {cat} {name} {keys}"
        hay_words = set(re.findall(r"[a-z0-9]{2,}", hay))

        score = 0.0
        for tok in tokens:
            if tok in hay_words:
                score += 6.0
            elif tok in hay:
                score += 3.5
            elif len(tok) >= 4 and any(w.startswith(tok[:4]) for w in hay_words):
                score += 1.5

        is_bio_item = cat in ("bio", "lab") and item.get("_source") == "bioicons_pro"
        if is_bio_item and not wants_bio:
            score -= 10.0
        elif is_bio_item and wants_bio:
            score += 4.0
        elif not wants_bio and item.get("_source") == "specimens_pro":
            score += 1.2

        # Deterministic tie-breaker hashed by prompt so different prompts diversify naturally.
        tie = hashlib.sha1(f"{prompt}|{iid}".encode("utf-8")).hexdigest()[:6]
        scored.append((score, tie, item))

    scored.sort(key=lambda tup: (-tup[0], tup[1]))
    top = [it for sc, _, it in scored if sc > 2.0][:12]
    top_cat = str(scored[0][2].get("c") or "").lower() if scored and scored[0][0] >= 4.0 else ""
    if top_cat and len(top) < 8:
        # Keep variant cycling within the same domain family first before jumping to unrelated domains.
        seen_ids = {it.get("id") for it in top}
        for _, _, it in scored:
            if it.get("id") in seen_ids:
                continue
            if str(it.get("c") or "").lower() == top_cat:
                top.append(it)
                seen_ids.add(it.get("id"))
                if len(top) >= 8:
                    break
    if len(top) < 6:
        # Pad with diverse non-bio items so variant=0,1,2 always rotates cleanly.
        seen_ids = {it.get("id") for it in top}
        for _, _, it in scored:
            if it.get("id") in seen_ids:
                continue
            if not wants_bio and str(it.get("c") or "").lower() == "bio":
                continue
            top.append(it)
            seen_ids.add(it.get("id"))
            if len(top) >= 8:
                break
    return top


def _render_svg_item_on_white(
    item: Dict[str, Any], variant: int = 0, canvas_px: int = 768
) -> Optional[bytes]:
    """Rasterize a catalog SVG onto a clean #FFFFFF studio canvas (PyMuPDF or Playwright)."""
    vb_parts = str(item.get("vb") or "0 0 120 100").split()
    try:
        vb_w = max(10.0, float(vb_parts[2])) if len(vb_parts) >= 4 else 120.0
        vb_h = max(10.0, float(vb_parts[3])) if len(vb_parts) >= 4 else 100.0
    except ValueError:
        vb_w, vb_h = 120.0, 100.0

    prefix = f"p{variant}_"
    body = str(item.get("b") or "").replace("__P__", prefix)
    aspect = vb_w / max(vb_h, 1.0)
    if aspect >= 1.0:
        render_w = int(canvas_px * 0.78)
        render_h = max(64, int(round(render_w / aspect)))
    else:
        render_h = int(canvas_px * 0.78)
        render_w = max(64, int(round(render_h * aspect)))

    svg_doc = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{item.get("vb", "0 0 120 100")}" '
        f'width="{render_w}" height="{render_h}">{body}</svg>'
    )
    fg: Optional[Image.Image] = None
    try:
        import pymupdf  # type: ignore

        doc = pymupdf.open(stream=svg_doc.encode("utf-8"), filetype="svg")
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(2.0, 2.0), alpha=True)
        fg = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    except Exception as exc:
        LOGGER.debug("PyMuPDF SVG render unavailable for %s: %s", item.get("id"), exc)

    if fg is None:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                try:
                    page = browser.new_page(viewport={"width": render_w + 16, "height": render_h + 16}, device_scale_factor=2)
                    page.set_content(
                        f'<html><body style="margin:8px;background:transparent;">{svg_doc}</body></html>',
                        wait_until="load",
                    )
                    png_b = page.locator("svg").first.screenshot(type="png", omit_background=True)
                finally:
                    browser.close()
            fg = Image.open(io.BytesIO(png_b)).convert("RGBA")
        except Exception as exc:
            LOGGER.debug("Playwright SVG render failed for %s: %s", item.get("id"), exc)
            return None

    fg.thumbnail((int(canvas_px * 0.78), int(canvas_px * 0.78)), Image.Resampling.LANCZOS)
    fw, fh = fg.size
    canvas = Image.new("RGBA", (canvas_px, canvas_px), (255, 255, 255, 255))
    ox = (canvas_px - fw) // 2
    oy = (canvas_px - fh) // 2

    # Cast a soft grounded studio shadow so white-bg matting preserves natural studio depth.
    sh_layer = Image.new("RGBA", (canvas_px, canvas_px), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(sh_layer)
    sx0 = ox + int(fw * 0.12)
    sx1 = ox + int(fw * 0.88)
    sy0 = oy + int(fh * 0.86)
    sy1 = min(canvas_px - 16, oy + fh + int(fh * 0.10))
    if sx1 > sx0 and sy1 > sy0:
        sh_draw.ellipse([sx0, sy0, sx1, sy1], fill=(55, 65, 81, 46))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=14))
        canvas.alpha_composite(sh_layer)

    canvas.alpha_composite(fg, (ox, oy))
    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _render_procedural_prism_on_white(
    prompt: str, style_lock: str = "", variant: int = 0, canvas_px: int = 768
) -> bytes:
    """Zero-dependency procedural 3D isometric module fallback on pure #FFFFFF."""
    palettes = [
        ((59, 130, 246), (147, 197, 253), (30, 64, 175)),
        ((16, 185, 129), (167, 243, 208), (6, 95, 70)),
        ((245, 158, 11), (253, 230, 138), (180, 83, 9)),
        ((139, 92, 246), (221, 214, 254), (91, 33, 182)),
    ]
    hex_match = re.search(r"#([0-9a-fA-F]{6})", style_lock or "")
    if hex_match:
        hv = hex_match.group(1)
        base_c = (int(hv[0:2], 16), int(hv[2:4], 16), int(hv[4:6], 16))
        top_c = tuple(min(255, int(c + (255 - c) * 0.45)) for c in base_c)
        side_c = tuple(max(0, int(c * 0.65)) for c in base_c)
        c_mid, c_top, c_dark = base_c, top_c, side_c
    else:
        seed = int(hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:4], 16)
        c_mid, c_top, c_dark = palettes[(seed + variant) % len(palettes)]

    img = Image.new("RGBA", (canvas_px, canvas_px), (255, 255, 255, 255))
    sh = Image.new("RGBA", (canvas_px, canvas_px), (0, 0, 0, 0))
    cx, cy = canvas_px // 2, canvas_px // 2 + 12
    rx, ry, hz = 180, 102, 130 + (variant % 3) * 18

    ImageDraw.Draw(sh).ellipse(
        [cx - rx, cy + hz - 32, cx + rx, cy + hz + 56], fill=(50, 62, 80, 58)
    )
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=18)))

    draw = ImageDraw.Draw(img)
    top_poly = [(cx, cy - hz - ry), (cx + rx, cy - hz), (cx, cy - hz + ry), (cx - rx, cy - hz)]
    left_poly = [(cx - rx, cy - hz), (cx, cy - hz + ry), (cx, cy + hz), (cx - rx, cy + hz - ry)]
    right_poly = [(cx + rx, cy - hz), (cx, cy - hz + ry), (cx, cy + hz), (cx + rx, cy + hz - ry)]
    draw.polygon(left_poly, fill=(*c_mid, 255), outline=(*c_dark, 255))
    draw.polygon(right_poly, fill=(*c_dark, 255), outline=(*c_dark, 255))
    draw.polygon(top_poly, fill=(*c_top, 255), outline=(*c_mid, 255))

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def generate_single_part(
    project_dir: Optional[Union[str, pathlib.Path]],
    prompt: str,
    *,
    style_lock: str = "",
    style_preset: str = "nature_editorial",
    shadow_mode: str = "preserve_soft",
    feather: float = 1.0,
    trim: bool = True,
    out_path: Optional[Union[str, pathlib.Path]] = None,
    variant: int = 0,
    backend: str = "auto",
    agy_bin: str = "",
    use_agy: bool = False,
) -> Dict[str, Any]:
    """Generate a single isolated text-free scientific part and physically matte it."""
    guard = validate_single_part_prompt(prompt)
    if not guard.get("ok"):
        return guard

    prompt_used = build_single_part_prompt(
        prompt, style_lock=style_lock, style_preset=style_preset
    )
    var_idx = max(0, int(variant))
    slug_hash = hashlib.sha1(
        f"{prompt}|{style_lock}|{style_preset}|{var_idx}".encode("utf-8")
    ).hexdigest()[:10]

    if out_path is not None:
        out_file = pathlib.Path(out_path)
        raw_file = out_file.with_name(f"{out_file.stem}_raw.png")
    elif project_dir is not None:
        parts_dir = pathlib.Path(project_dir) / "drafts" / "parts"
        parts_dir.mkdir(parents=True, exist_ok=True)
        out_file = parts_dir / f"part_{slug_hash}_v{var_idx}.png"
        raw_file = parts_dir / f"part_{slug_hash}_v{var_idx}_raw.png"
    else:
        return {
            "ok": False,
            "code": "ERR_NO_OUTPUT_TARGET",
            "error": "Either project_dir or out_path must be provided.",
        }

    raw_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    cfg = _load_image_gen_config()
    req_backend = str(backend or "auto").strip().lower()
    raw_bytes: Optional[bytes] = None
    provider = ""
    catalog_meta: Optional[Dict[str, str]] = None
    errors: List[str] = []

    # 1. Gemini Imagen / Gemini native image endpoint
    if req_backend in ("auto", "gemini") and cfg["gemini_key"]:
        try:
            raw_bytes = _call_gemini_image_api(
                prompt_used, cfg["gemini_key"], cfg["gemini_model"]
            )
            provider = "gemini"
        except Exception as exc:
            LOGGER.warning("Gemini image generation failed: %s", exc)
            errors.append(f"gemini: {exc}")

    # 2. OpenAI / custom OpenAI-compatible /images/generations endpoint
    if raw_bytes is None and req_backend in ("auto", "openai"):
        api_key = cfg["custom_key"] or cfg["openai_key"]
        api_url = cfg["custom_url"] or cfg["openai_url"]
        api_model = (
            cfg["custom_model"] if cfg["custom_url"] else cfg["openai_model"]
        )
        if api_key:
            try:
                raw_bytes = _call_openai_image_api(
                    prompt_used, api_key, api_url, api_model
                )
                provider = "openai"
            except Exception as exc:
                LOGGER.warning("OpenAI image generation failed: %s", exc)
                errors.append(f"openai: {exc}")

    # 3. Optional local `agy` binary (only when explicitly requested)
    if raw_bytes is None and (req_backend == "agy" or (use_agy and (agy_bin or shutil.which("agy")))):
        raw_bytes = _call_agy_image_gen(prompt_used, raw_file, agy_bin=agy_bin)
        if raw_bytes is not None:
            provider = "agy"
        else:
            errors.append("agy: did not produce an output image")

    # 4. Offline high-precision scientific catalog + procedural fallback
    notice = ""
    if raw_bytes is None and req_backend in ("auto", "builtin_fallback", "builtin_catalog"):
        candidates = _rank_catalog_candidates(prompt)
        if candidates:
            chosen = candidates[var_idx % len(candidates)]
            raw_bytes = _render_svg_item_on_white(chosen, variant=var_idx)
            if raw_bytes is not None:
                provider = "builtin_catalog"
                catalog_meta = {
                    "id": str(chosen.get("id") or ""),
                    "name": str(chosen.get("n") or ""),
                    "category": str(chosen.get("c") or ""),
                    "source": str(chosen.get("_source") or ""),
                }
        if raw_bytes is None:
            raw_bytes = _render_procedural_prism_on_white(
                prompt, style_lock=style_lock, variant=var_idx
            )
            provider = "builtin_procedural"
        notice = (
            "当前未配置云端生图密钥，已启用内置高精科研件离线匹配；"
            "配置 GEMINI_API_KEY 或 OPENAI_API_KEY 后可直接生成自定义 AI 单件零件。"
        )

    if raw_bytes is None:
        return {
            "ok": False,
            "code": "ERR_IMAGE_GEN_FAILED",
            "error": f"Image generation failed for backend='{req_backend}': {'; '.join(errors) or 'no provider available'}",
        }

    raw_file.write_bytes(raw_bytes)
    matte_res = matte_white_background(
        raw_file,
        out_file,
        shadow_mode=shadow_mode,
        feather=feather,
        trim=trim,
    )
    if not matte_res.get("ok"):
        return {
            "ok": False,
            "code": "ERR_MATTING_FAILED",
            "error": matte_res.get("error", "Matting failed"),
            "rawPath": str(raw_file),
            "provider": provider,
        }

    result: Dict[str, Any] = {
        "ok": True,
        "outPath": matte_res["outPath"],
        "rawPath": str(raw_file),
        "width": matte_res["width"],
        "height": matte_res["height"],
        "provider": provider,
        "promptUsed": prompt_used,
        "audit": matte_res["audit"],
        "shadowMode": matte_res["shadowMode"],
        "trimmed": matte_res["trimmed"],
        "trimBox": matte_res["trimBox"],
        "variant": var_idx,
    }
    if catalog_meta:
        result["catalogItem"] = catalog_meta
    if notice:
        result["notice"] = notice
    if errors:
        result["fallbackReason"] = "; ".join(errors)
    return result
