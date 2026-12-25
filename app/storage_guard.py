"""Single-owner security boundary and crash-safe persistence utilities for SciFigureStudio.

Responsibilities:
- Sensitive path hard wall (blocks .env*, .git, .ssh, symlinks, '..' traversal,
  Windows reserved device names, NTFS ADS streams, and private key extensions).
- Crash-safe atomic JSON & text writes via same-directory temp file + os.replace().
- Loopback & Host/Origin boundary validation for local-first desktop serving.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import pathlib
import re
import uuid
from typing import Any, List, Optional, Set, Tuple
from urllib.parse import urlparse

APP_VERSION = "4.0.0"

LOGGER = logging.getLogger("scifigure.storage")

RESERVED_WIN_NAMES: Set[str] = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

SENSITIVE_SEGMENTS: Set[str] = {
    ".git", ".ssh", ".gnupg", ".aws", ".kube", ".docker",
}

SENSITIVE_SUFFIXES: Set[str] = {
    ".pem", ".key", ".p12", ".pfx", ".kdbx", ".jks", ".crt", ".cer", ".der",
}

SAFE_JS_NAME_RE = re.compile(r"^[a-z0-9_-]+\.js$")
SAFE_CSS_NAME_RE = re.compile(r"^[a-z0-9_-]+\.css$")
SAFE_ASSET_NAME_RE = re.compile(r"^[a-z0-9_-]+\.json$")
SAFE_HOST_RE = re.compile(r"^[a-zA-Z0-9.\-:\[\]]+$")


def validate_safe_path(
    raw_path: str | pathlib.Path,
    *,
    must_exist: bool = False,
    expect_dir: Optional[bool] = None,
    allow_extensions: Optional[Set[str]] = None,
    allowed_roots: Optional[List[pathlib.Path]] = None,
) -> Tuple[bool, str, Optional[pathlib.Path]]:
    """Validate a filesystem path against traversal, secret files, symlinks, and OS traps."""
    text = str(raw_path or "").strip()
    if not text or "\x00" in text or "\r" in text or "\n" in text:
        return False, "ERR_PATH_BLOCKED", None

    # Block NTFS Alternate Data Streams (e.g. file.png:$DATA) while keeping Windows drive C:\
    remainder = re.sub(r"^[A-Za-z]:", "", text)
    if ":" in remainder:
        return False, "ERR_PATH_BLOCKED", None

    raw_parts = [seg for seg in re.split(r"[\\/]+", remainder) if seg]
    for seg in raw_parts:
        if seg == "..":
            return False, "ERR_PATH_BLOCKED", None
        low = seg.lower()
        if low == ".env" or low.startswith(".env.") or low in SENSITIVE_SEGMENTS:
            return False, "ERR_PATH_BLOCKED", None
        stem_upper = seg.split(".", 1)[0].upper()
        if stem_upper in RESERVED_WIN_NAMES:
            return False, "ERR_PATH_BLOCKED", None

    p = pathlib.Path(text)
    suffix = p.suffix.lower()
    if suffix in SENSITIVE_SUFFIXES:
        return False, "ERR_PATH_BLOCKED", None

    if allow_extensions is not None and suffix not in allow_extensions:
        return False, "ERR_PATH_BLOCKED", None

    # Reject symlinks on the target or any existing ancestor segment
    try:
        if p.is_symlink():
            return False, "ERR_PATH_BLOCKED", None
        for parent in p.parents:
            if parent.is_symlink():
                return False, "ERR_PATH_BLOCKED", None
        resolved = p.resolve()
    except OSError as exc:
        LOGGER.warning("Path resolution rejected for %s: %s", text, exc)
        return False, "ERR_PATH_BLOCKED", None

    # Re-check resolved parts in case of junction/case tricks
    for seg in resolved.parts:
        low = seg.lower().rstrip("\\/")
        if low == ".env" or low.startswith(".env.") or low in SENSITIVE_SEGMENTS:
            return False, "ERR_PATH_BLOCKED", None

    if must_exist and not resolved.exists():
        return False, "ERR_NOT_FOUND", None
    if allowed_roots:
        in_allowed = False
        for root in allowed_roots:
            try:
                rr = root.resolve()
                if resolved == rr or resolved.is_relative_to(rr):
                    in_allowed = True
                    break
            except OSError as exc:
                LOGGER.debug("Skipping invalid allowed_root %s: %s", root, exc)
        if not in_allowed:
            return False, "ERR_PATH_BLOCKED", None
    if expect_dir is True and resolved.exists() and not resolved.is_dir():
        return False, "ERR_DIR_NOT_FOUND", None
    if expect_dir is False and resolved.exists() and resolved.is_dir():
        return False, "ERR_PATH_BLOCKED", None

    return True, "", resolved


def atomic_write_text(path: pathlib.Path, content: str) -> None:
    """Write UTF-8 text atomically using temp file in the same directory + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError as exc:
        LOGGER.error("Atomic write failed for %s: %s", path, exc)
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError as cleanup_exc:
                LOGGER.warning("Failed to clean temp file %s: %s", tmp, cleanup_exc)
        raise


def atomic_write_json(path: pathlib.Path, data: Any) -> None:
    """Serialize JSON with UTF-8 encoding and write crash-safely via atomic_write_text."""
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    atomic_write_text(path, payload)


def load_json_checked(path: pathlib.Path, default: Any, logger: Optional[logging.Logger] = None) -> Any:
    """Read JSON cleanly, logging any corruption or I/O failure instead of silently swallowing."""
    log = logger or LOGGER
    if not path.exists():
        return copy.deepcopy(default)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Could not parse JSON at %s (%s); falling back to default.", path, exc)
        return copy.deepcopy(default)


def is_loopback_address(addr: str) -> bool:
    """Return True only for IPv4/IPv6 loopback client addresses."""
    return str(addr or "").strip() in {"127.0.0.1", "::1", "::ffff:127.0.0.1"}


def _extract_hostname(host_header: str) -> str:
    raw = str(host_header or "").strip()
    if not raw or not SAFE_HOST_RE.match(raw):
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end].lower() if end > 1 else ""
    return raw.split(":", 1)[0].lower()


def is_valid_host_header(host_header: str, lan_mode: bool) -> bool:
    """Reject empty/malformed Host headers; enforce loopback hosts unless --lan is enabled."""
    hostname = _extract_hostname(host_header)
    if not hostname:
        return False
    if not lan_mode:
        return hostname in {"127.0.0.1", "localhost", "::1"}
    return True


def is_valid_origin_header(origin_header: str, host_header: str, lan_mode: bool) -> bool:
    """Defend POST endpoints against cross-origin browser CSRF."""
    if not origin_header:
        return True
    parsed = urlparse(origin_header.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    orig_host = parsed.hostname.lower()
    req_host = _extract_hostname(host_header)
    if not lan_mode:
        return orig_host in {"127.0.0.1", "localhost", "::1"}
    return orig_host in {"127.0.0.1", "localhost", "::1", req_host}


def load_custom_figures(scenes_dir: pathlib.Path) -> list:
    """Load user-created blank canvas figures without touching original project SVGs."""
    data = load_json_checked(scenes_dir / "_custom_figures.json", [], LOGGER)
    return data if isinstance(data, list) else []


def append_custom_figure(scenes_dir: pathlib.Path, name: str, width: int = 900, height: int = 540) -> dict:
    """Create and persist a clean blank canvas figure entry."""
    figs = load_custom_figures(scenes_dir)
    fid = f"fig_blank_{uuid.uuid4().hex[:6]}"
    entry = {
        "id": fid,
        "name": name or "新建科研画布",
        "fileName": f"{fid}.svg",
        "viewBox": f"0 0 {int(width)} {int(height)}",
        "width": int(width),
        "height": int(height),
        "defs": "",
        "passiveUnder": "",
        "passiveOver": "",
        "blocks": [],
        "isBlank": True,
    }
    figs.append(entry)
    atomic_write_json(scenes_dir / "_custom_figures.json", figs)
    return entry
