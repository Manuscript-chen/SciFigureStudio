#!/usr/bin/env python3
"""Permanent One-Command Preflight Gate for SciFigureStudio.

Layers:
  1. Repo hygiene & module size guard
  2. Python/JS syntax + AST zero-silent-exception check
  3. Frontend <-> Backend route & ERR_* contract match
  4. CSS @layer, zero !important, zero bare z-index, zero reflow-transition & palette gate
  5. Security, path hard wall, atomic persistence, loopback/Host/Origin guards & MCP unit tests
  6. Live multi-viewport Playwright E2E + U1-U12 visual/motion/IME/spam-click probes (skipped in --fast)
  7. Negative probes (--negative-probes) proving gates catch deliberately planted defects

Isolation guarantee:
  Never mutates the user's real project directory or memory/ directory. Always copies test
  fixtures into an isolated temporary directory and sets SCIFIGURE_MEMORY_DIR to a temp dir.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import pathlib
import py_compile
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Dict, List, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
WEB_DIR = APP_DIR / "web"
JS_DIR = WEB_DIR / "js"
DEFAULT_FIXTURE = pathlib.Path(r"C:\Users\Lenovo\Desktop\项目\项目计划书\v19_重构工程")

sys.path.insert(0, str(APP_DIR))


# ---------------------------------------------------------------------------
# Pure Static Check Functions (reused by both real checks and Negative Probes)
# ---------------------------------------------------------------------------
def check_python_silent_except(source: str, filename: str) -> List[str]:
    """Fail if any except block silently swallows exceptions with pass/continue/ellipsis."""
    errs: List[str] = []
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            body = node.body
            if len(body) == 1:
                stmt = body[0]
                is_pass = isinstance(stmt, ast.Pass)
                is_cont = isinstance(stmt, ast.Continue)
                is_ellipsis = isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis
                if is_pass or is_cont or is_ellipsis:
                    errs.append(f"{filename}:{node.lineno}: silent exception swallow in except handler")
    return errs


def check_css_static(css_text: str) -> List[str]:
    """Enforce @layer architecture, zero !important, zero bare z-index, zero grid-column reflow transition."""
    errs: List[str] = []
    no_comments = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    if "@layer" not in no_comments:
        errs.append("CSS missing explicit @layer declaration")
    if "!important" in no_comments:
        errs.append("CSS contains forbidden !important override")
    for m in re.finditer(r"z-index\s*:\s*(\d+)\s*;", no_comments):
        errs.append(f"CSS contains bare numeric z-index: {m.group(1)} (must use var(--z-*))")
    if re.search(r"transition\s*:[^;]*grid-template-columns", no_comments):
        errs.append("CSS animates grid-template-columns (triggers layout reflow)")
    for bad_hex in ("#7c3aed", "#f5f3ff", "#8b5cf6"):
        if bad_hex in no_comments.lower():
            errs.append(f"CSS contains banned AI-cliche purple token {bad_hex}")
    if "@media (hover: hover) and (pointer: fine)" not in no_comments:
        errs.append("CSS missing desktop hover isolation @media (hover: hover) and (pointer: fine)")
    if "@media (prefers-reduced-motion: reduce)" not in no_comments:
        errs.append("CSS missing prefers-reduced-motion: reduce support")
    return errs


def check_route_contract(js_sources: Dict[str, str], server_source: str) -> List[str]:
    """Verify every /api/... path called by frontend JS exists in server.py."""
    errs: List[str] = []
    server_routes: Set[str] = set(re.findall(r'path\s*==\s*"(/api/[a-z0-9_/\-]+)"', server_source))
    called_routes: Set[str] = set()
    for src in js_sources.values():
        for m in re.finditer(r'["\'`](/api/[a-z0-9_/\-]+)', src):
            called_routes.add(m.group(1))
    missing = sorted(called_routes - server_routes)
    for route in missing:
        errs.append(f"Frontend calls {route} which is missing from app/server.py")
    return errs


def check_error_code_contract(backend_sources: Dict[str, str], catalogs_js: str) -> List[str]:
    """Verify every backend ERR_* code has a human-voice Chinese translation in catalogs.js."""
    errs: List[str] = []
    backend_codes: Set[str] = set()
    for src in backend_sources.values():
        backend_codes.update(re.findall(r'"(ERR_[A-Z0-9_]+)"', src))
    mapped_codes: Set[str] = set(re.findall(r"\b(ERR_[A-Z0-9_]+)\s*:", catalogs_js))
    missing = sorted(backend_codes - mapped_codes)
    for code in missing:
        errs.append(f"Backend error code {code} missing from ERROR_MESSAGES in catalogs.js")
    return errs


# ---------------------------------------------------------------------------
# Layer Runners
# ---------------------------------------------------------------------------
def run_static_layers() -> List[str]:
    errs: List[str] = []

    # Layer 1: Repo hygiene & module size guard
    gi_path = ROOT / ".gitignore"
    if not gi_path.exists():
        errs.append("Missing .gitignore")
    else:
        gi = gi_path.read_text(encoding="utf-8")
        for req in (".app_profile/", "__pycache__/", "memory/*.json"):
            if req not in gi:
                errs.append(f".gitignore missing required entry: {req}")

    if (WEB_DIR / "app.js").exists():
        errs.append("Legacy monolithic app/web/app.js still exists")

    py_files = sorted(APP_DIR.glob("*.py")) + sorted((ROOT / "scripts").glob("*.py"))
    js_files = sorted(JS_DIR.glob("*.js"))
    if not js_files:
        errs.append("No modular JS files found in app/web/js/")

    for pf in APP_DIR.glob("*.py"):
        lines = len(pf.read_text(encoding="utf-8").splitlines())
        if lines > 850:
            errs.append(f"Backend module {pf.name} has {lines} lines (limit 850)")

    for jf in js_files:
        lines = len(jf.read_text(encoding="utf-8").splitlines())
        if lines > 600:
            errs.append(f"Frontend module js/{jf.name} has {lines} lines (limit 600)")

    # Layer 2: Syntax + AST silent exception check
    for pf in py_files:
        try:
            py_compile.compile(str(pf), doraise=True)
        except py_compile.PyCompileError as exc:
            errs.append(f"Python syntax error in {pf.name}: {exc}")
        if pf.parent == APP_DIR:
            errs.extend(check_python_silent_except(pf.read_text(encoding="utf-8"), pf.name))

    js_sources: Dict[str, str] = {}
    for jf in js_files:
        src = jf.read_text(encoding="utf-8")
        js_sources[jf.name] = src
        proc = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
        if proc.returncode != 0:
            errs.append(f"JS syntax error in js/{jf.name}: {proc.stderr.strip()}")
        if re.search(r"\.catch\(\s*\(\s*\)\s*=>\s*\{\s*\}\s*\)", src):
            errs.append(f"Silent promise swallow .catch(() => {{}}) found in js/{jf.name}")

    # Layer 3: Route & ERR_* contracts
    server_src = (APP_DIR / "server.py").read_text(encoding="utf-8")
    errs.extend(check_route_contract(js_sources, server_src))
    backend_srcs = {pf.name: pf.read_text(encoding="utf-8") for pf in APP_DIR.glob("*.py")}
    catalogs_src = (JS_DIR / "catalogs.js").read_text(encoding="utf-8")
    errs.extend(check_error_code_contract(backend_srcs, catalogs_src))

    # Regression guard for BUG-021: agy CLI --print-timeout requires Go duration unit (e.g. "180s")
    server_src = backend_srcs.get("server.py", "")
    m_to = re.search(r'"--print-timeout"\s*,\s*"([^"]+)"', server_src)
    if not m_to or not re.match(r"^\d+(?:ms|s|m|h)$", m_to.group(1)):
        errs.append(f"app/server.py --print-timeout must include Go duration unit (e.g. 180s), got: {m_to.group(1) if m_to else 'MISSING'}")

    # Layer 4: CSS architecture & design floor
    css_text = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    errs.extend(check_css_static(css_text))
    if "#7c3aed" in catalogs_src.lower():
        errs.append("catalogs.js still contains banned AI-cliche purple #7c3aed")

    return errs


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_req(url: str, *, payload: object = None, headers: Dict[str, str] | None = None) -> Tuple[int, dict]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    hdrs = dict(headers or {})
    if data is not None:
        hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"raw": raw}
        return exc.code, body


def _prepare_isolated_fixture(tmp_root: pathlib.Path) -> pathlib.Path:
    proj = tmp_root / "isolated_proj"
    if DEFAULT_FIXTURE.exists():
        shutil.copytree(DEFAULT_FIXTURE / "editable", proj / "editable")
        (proj / "drafts").mkdir(parents=True, exist_ok=True)
    else:
        (proj / "editable").mkdir(parents=True, exist_ok=True)
        (proj / "drafts").mkdir(parents=True, exist_ok=True)
        sample_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540">'
            '<g id="plate_1"><rect x="40" y="40" width="820" height="460" rx="12" fill="#f8fafc" stroke="#2563eb"/></g>'
            '<g id="node_1"><rect x="90" y="120" width="180" height="90" rx="8" fill="#dbeafe" stroke="#1d4ed8"/>'
            '<text x="180" y="170" font-size="16" text-anchor="middle" fill="#0f172a">样本模块甲</text></g>'
            '<g id="node_2"><rect x="420" y="120" width="180" height="90" rx="8" fill="#ecfdf5" stroke="#047857"/>'
            '<text x="510" y="170" font-size="16" text-anchor="middle" fill="#0f172a">目标更新 生效验证</text></g>'
            '</svg>'
        )
        (proj / "editable" / "fig1_sample.svg").write_text(sample_svg, encoding="utf-8")
    return proj


def run_security_and_runtime_layers(run_browser: bool, screenshots_dir: pathlib.Path | None) -> Tuple[List[str], Dict[str, object]]:
    from mobile_pairing import MobilePairingManager, render_qr_svg
    from storage_guard import atomic_write_json, is_loopback_address, validate_safe_path

    errs: List[str] = []
    metrics: Dict[str, object] = {}

    # Unit tests for MobilePairingManager & ISO QR SVG
    pm = MobilePairingManager()
    pinfo = pm.info("http://192.168.1.88:8788")
    if "<svg" not in pinfo["qrSvg"] or len(pinfo["pairPin"]) != 6:
        errs.append("MobilePairingManager failed to generate QR SVG or 6-digit PIN")
    ok_bad, code_bad, _ = pm.claim(pin="000000", client_ip="10.0.0.9")
    if ok_bad or code_bad != "ERR_PAIR_INVALID":
        errs.append(f"Pairing accepted invalid PIN: ok={ok_bad}, code={code_bad}")
    for _ in range(MobilePairingManager.MAX_FAILS):
        pm.claim(pin="999999", client_ip="10.0.0.9")
    ok_lock, code_lock, _ = pm.claim(pin=pinfo["pairPin"], client_ip="10.0.0.9")
    if ok_lock or code_lock != "ERR_PAIR_LOCKED":
        errs.append(f"Pairing rate-limit failed: ok={ok_lock}, code={code_lock}")
    ok_good, _, sid = pm.claim(pin=pinfo["pairPin"], client_ip="10.0.0.10")
    if not ok_good or not pm.is_valid_session(sid):
        errs.append("Pairing failed to mint valid session for correct PIN")
    pm.rotate(clear_sessions=True)
    if pm.is_valid_session(sid):
        errs.append("Pairing rotate(clear_sessions=True) failed to invalidate old session")
    if "<rect" not in render_qr_svg("http://192.168.1.88:8788/?pair=TestToken"):
        errs.append("render_qr_svg returned empty QR markup")

    # Unit tests for storage_guard
    bad_paths = [
        ".env",
        "C:\\Users\\Lenovo\\.env.local",
        "C:\\repo\\.git\\config",
        "C:\\Users\\Lenovo\\.ssh\\id_rsa",
        "C:\\tmp\\..\\secret.png",
        "C:\\tmp\\CON.png",
        "C:\\tmp\\NUL",
        "C:\\tmp\\photo.png:$DATA",
        "C:\\tmp\\cert.pem",
    ]
    for bp in bad_paths:
        ok, code, _ = validate_safe_path(bp)
        if ok or code != "ERR_PATH_BLOCKED":
            errs.append(f"Path hard wall failed to block {bp}: ok={ok}, code={code}")

    if not is_loopback_address("127.0.0.1") or is_loopback_address("192.168.1.50"):
        errs.append("is_loopback_address returned wrong decision")

    with tempfile.TemporaryDirectory(prefix="sfs_preflight_") as td:
        tmp_root = pathlib.Path(td)
        iso_mem = tmp_root / "iso_memory"
        iso_mem.mkdir()
        iso_proj = _prepare_isolated_fixture(tmp_root)

        # Atomic JSON write round-trip
        test_json = tmp_root / "atomic_test.json"
        atomic_write_json(test_json, {"ok": True, "zh": "无损写盘"})
        if json.loads(test_json.read_text(encoding="utf-8")).get("zh") != "无损写盘":
            errs.append("atomic_write_json round-trip mismatch")

        port = _pick_free_port()
        srv_url = f"http://127.0.0.1:{port}"
        env = dict(os.environ)
        env["SCIFIGURE_MEMORY_DIR"] = str(iso_mem)
        proc = subprocess.Popen(
            [sys.executable, str(APP_DIR / "server.py"), "--project", str(iso_proj), "--port", str(port), "--no-window"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        try:
            # Wait for /api/health JSON
            healthy = False
            health_data: dict = {}
            for _ in range(40):
                try:
                    st, health_data = _http_req(f"{srv_url}/api/health")
                    if st == 200 and health_data.get("ok") and health_data.get("app") == "SciFigureStudio":
                        healthy = True
                        break
                except OSError:
                    time.sleep(0.2)
            if not healthy:
                errs.append(f"/api/health check failed: {health_data}")
                return errs, metrics
            metrics["health"] = health_data

            # Host header rejection
            st_h, body_h = _http_req(f"{srv_url}/api/health", headers={"Host": "evil.attacker.com:8788"})
            if st_h != 403 or body_h.get("code") != "ERR_INVALID_HOST":
                errs.append(f"Foreign Host header not blocked: {st_h} {body_h}")

            # Cross-origin POST CSRF rejection
            st_o, body_o = _http_req(
                f"{srv_url}/api/ai/cancel",
                payload={},
                headers={"Origin": "https://evil.example"},
            )
            if st_o != 403 or body_o.get("code") != "ERR_INVALID_ORIGIN":
                errs.append(f"Cross-origin POST not blocked: {st_o} {body_o}")

            # Non-loopback rejection on sensitive endpoints
            for sensitive in ("/api/ai/run", "/api/ai/cancel", "/api/open-folder", "/api/project/open"):
                st_lb, body_lb = _http_req(
                    f"{srv_url}{sensitive}",
                    payload={"instruction": "test", "dir": str(iso_proj), "path": str(iso_proj)},
                    headers={"X-Forwarded-For": "192.168.1.99"},
                )
                if st_lb != 403 or body_lb.get("code") != "ERR_NON_LOOPBACK":
                    errs.append(f"Loopback guard missed {sensitive}: {st_lb} {body_lb}")

            # Path traversal on /js/ static route
            st_js, body_js = _http_req(f"{srv_url}/js/..%2Fserver.py")
            if st_js != 400 or body_js.get("code") != "ERR_PATH_BLOCKED":
                errs.append(f"JS traversal not blocked: {st_js} {body_js}")

            # PWA manifest, service worker & icons
            st_mf, mf = _http_req(f"{srv_url}/manifest.webmanifest")
            if st_mf != 200 or mf.get("display") != "standalone" or not mf.get("icons"):
                errs.append(f"PWA manifest invalid: {st_mf} {mf}")
            with urllib.request.urlopen(f"{srv_url}/sw.js", timeout=10) as sw_resp:
                if sw_resp.status != 200 or sw_resp.headers.get("Service-Worker-Allowed") != "/":
                    errs.append("Service worker missing Service-Worker-Allowed: / header")
            with urllib.request.urlopen(f"{srv_url}/icon-192.png", timeout=10) as ic_resp:
                if ic_resp.read(8) != b"\x89PNG\r\n\x1a\n":
                    errs.append("PWA icon-192.png invalid PNG signature")

            # Live --lan Pairing Security Boundary Check
            lan_port = _pick_free_port()
            lan_url = f"http://127.0.0.1:{lan_port}"
            lan_proc = subprocess.Popen(
                [sys.executable, str(APP_DIR / "server.py"), "--project", str(iso_proj), "--port", str(lan_port), "--lan", "--no-window"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env,
            )
            try:
                for _ in range(30):
                    try:
                        st_lh, _ = _http_req(f"{lan_url}/api/health")
                        if st_lh == 200:
                            break
                    except OSError:
                        time.sleep(0.15)
                st_pi, p_data = _http_req(f"{lan_url}/api/mobile/pairing")
                if st_pi != 200 or not p_data.get("lanMode") or "<svg" not in p_data.get("qrSvg", ""):
                    errs.append(f"LAN /api/mobile/pairing failed: {st_pi} {p_data}")
                st_pi_lan, pi_lan_body = _http_req(f"{lan_url}/api/mobile/pairing", headers={"X-Forwarded-For": "192.168.1.99"})
                if st_pi_lan != 403 or pi_lan_body.get("code") != "ERR_NON_LOOPBACK":
                    errs.append(f"LAN client was not blocked from /api/mobile/pairing: {st_pi_lan} {pi_lan_body}")
                st_unp, unp_body = _http_req(
                    f"{lan_url}/api/ai/quick",
                    payload={"figId": "", "action": "fix_halo"},
                    headers={"X-Forwarded-For": "192.168.1.99"},
                )
                if st_unp != 403 or unp_body.get("code") != "ERR_PAIR_REQUIRED":
                    errs.append(f"Unpaired LAN AI call not blocked with ERR_PAIR_REQUIRED: {st_unp} {unp_body}")
                # Claim with real 6-digit PIN and verify HttpOnly cookie unlocks AI while keeping OS folder loopback-only
                req_claim = urllib.request.Request(
                    f"{lan_url}/api/mobile/claim",
                    data=json.dumps({"pin": p_data.get("pairPin", "")}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Forwarded-For": "192.168.1.99"},
                    method="POST",
                )
                with urllib.request.urlopen(req_claim, timeout=10) as cr:
                    set_ck = cr.headers.get("Set-Cookie", "")
                    if "sfs_pair=" not in set_ck or "HttpOnly" not in set_ck:
                        errs.append(f"Pairing claim missing HttpOnly cookie: {set_ck}")
                    cookie_pair = set_ck.split(";", 1)[0]
                st_ok_ai, ok_ai = _http_req(
                    f"{lan_url}/api/ai/quick",
                    payload={"figId": "", "action": "fix_halo"},
                    headers={"X-Forwarded-For": "192.168.1.99", "Cookie": cookie_pair},
                )
                if st_ok_ai != 200 or not ok_ai.get("ok"):
                    errs.append(f"Paired phone cookie failed to unlock /api/ai/quick: {st_ok_ai} {ok_ai}")
                st_os, os_body = _http_req(
                    f"{lan_url}/api/open-folder",
                    payload={"path": str(iso_proj)},
                    headers={"X-Forwarded-For": "192.168.1.99", "Cookie": cookie_pair},
                )
                if st_os != 403 or os_body.get("code") != "ERR_NON_LOOPBACK":
                    errs.append(f"Paired phone was not blocked from /api/open-folder: {st_os} {os_body}")
                st_rev, _ = _http_req(f"{lan_url}/api/mobile/revoke", payload={})
                if st_rev != 200:
                    errs.append(f"/api/mobile/revoke failed: {st_rev}")
                st_after_rev, rev_body = _http_req(
                    f"{lan_url}/api/ai/quick",
                    payload={"figId": "", "action": "fix_halo"},
                    headers={"X-Forwarded-For": "192.168.1.99", "Cookie": cookie_pair},
                )
                if st_after_rev != 403 or rev_body.get("code") != "ERR_PAIR_REQUIRED":
                    errs.append(f"Revoked phone cookie still allowed AI access: {st_after_rev} {rev_body}")
                if run_browser and screenshots_dir:
                    from playwright.sync_api import sync_playwright
                    with sync_playwright() as p_lan:
                        b_lan = p_lan.chromium.launch(headless=True)
                        try:
                            pg_lan = b_lan.new_page(viewport={"width": 1440, "height": 900})
                            pg_lan.goto(lan_url, wait_until="networkidle")
                            pg_lan.wait_for_selector("#btnOpenSettings", timeout=10000)
                            pg_lan.click("#btnOpenSettings")
                            pg_lan.wait_for_selector("#settingsModal.open", timeout=4000)
                            pg_lan.click("#btnViewPair")
                            pg_lan.wait_for_selector("#pairModal.open .pair-qr-box svg", timeout=5000)
                            pg_lan.wait_for_timeout(200)
                            pg_lan.screenshot(path=str(screenshots_dir / "desktop_1440_pair_modal_lan.png"))
                        finally:
                            b_lan.close()
            finally:
                lan_proc.terminate()
                try:
                    lan_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    lan_proc.kill()

            # Bootstrap check (loopback mode must NOT leak private LAN IP)
            st_b, boot = _http_req(f"{srv_url}/api/bootstrap")
            if st_b != 200 or boot.get("lanMode") is not False or boot.get("lanUrl") != "":
                errs.append(f"Loopback bootstrap leaked LAN URL: lanMode={boot.get('lanMode')}, lanUrl={boot.get('lanUrl')}")

            fig_id = boot["activeFigId"]

            # AI Context Preview (Q3)
            st_p, prev = _http_req(f"{srv_url}/api/ai/preview", payload={"figId": fig_id, "instruction": "对齐三张卡片", "selectedIds": []})
            if st_p != 200 or not prev.get("ok") or "对齐三张卡片" not in prev.get("prompt", ""):
                errs.append(f"/api/ai/preview failed: {st_p} {prev}")

            # AI Cancel when idle
            st_c, canc = _http_req(f"{srv_url}/api/ai/cancel", payload={})
            if st_c != 200 or not canc.get("ok"):
                errs.append(f"/api/ai/cancel failed: {st_c} {canc}")

            # Vector LaTeX math render (basic + WPS matrix + piecewise cases + invalid syntax)
            st_m, math_ok = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"\mathcal{L} = \alpha L_1 + \beta \sum_{i=1}^N x_i^2", "color": "#0f172a", "fontSize": 16})
            if st_m != 200 or not math_ok.get("ok") or "<path" not in math_ok.get("svg", ""):
                errs.append(f"/api/math/render failed: {st_m} {math_ok}")
            st_mat, math_mat = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"A = \begin{pmatrix} a & b \\ c & d \end{pmatrix}", "color": "#0f172a", "fontSize": 16})
            if st_mat != 200 or not math_mat.get("ok") or "<svg" in math_mat.get("innerGroup", ""):
                errs.append(f"/api/math/render WPS pmatrix failed: {st_mat} {math_mat}")
            st_cas, math_cas = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"f(x) = \begin{cases} x, & x \ge 0 \\ 0, & x < 0 \end{cases}", "color": "#0f172a", "fontSize": 16})
            if st_cas != 200 or not math_cas.get("ok") or "<svg" in math_cas.get("innerGroup", ""):
                errs.append(f"/api/math/render WPS cases failed: {st_cas} {math_cas}")
            st_mb, math_bad = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"\frac{1}{", "color": "#0f172a", "fontSize": 16})
            if st_mb != 400 or math_bad.get("code") != "ERR_MATH_SYNTAX":
                errs.append(f"/api/math/render bad syntax not rejected cleanly: {st_mb} {math_bad}")

            # Vector Scientific Charts (scatter, heatmap, radar + invalid CSV handling)
            st_ch, ch_ok = _http_req(f"{srv_url}/api/chart/render", payload={
                "chartType": "scatter", "title": "相关性", "palette": "okabe_ito",
                "csvData": "x,y,g\n1,2,A\n2,3.9,A\n3,6.1,A\n1.5,1.2,B\n2.5,2.4,B",
            })
            if st_ch != 200 or not ch_ok.get("ok") or "<svg" in ch_ok.get("innerGroup", "") or "<path" not in ch_ok.get("innerGroup", ""):
                errs.append(f"/api/chart/render scatter failed: {st_ch} {ch_ok.get('code')}")
            st_cb, ch_bad = _http_req(f"{srv_url}/api/chart/render", payload={"chartType": "scatter", "csvData": ""})
            if st_cb != 400 or ch_bad.get("code") != "ERR_CHART_DATA":
                errs.append(f"/api/chart/render empty CSV not rejected cleanly: {st_cb} {ch_bad}")

            # 0.1s local quick fix API
            t_q0 = time.time()
            st_q, q_res = _http_req(f"{srv_url}/api/ai/quick", payload={"figId": fig_id, "action": "fix_halo", "selectedIds": []})
            if st_q != 200 or not q_res.get("ok") or (time.time() - t_q0) > 2.0:
                errs.append(f"/api/ai/quick failed or slow: {st_q} {q_res}")

            # Fast PNG headless binary endpoint
            req_fp = urllib.request.Request(
                f"{srv_url}/api/export/fast_png",
                data=json.dumps({"svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="200" height="100" fill="#fff"/><text x="100" y="55" text-anchor="middle">OK</text></svg>', "scale": 2.0}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_fp, timeout=20) as resp_fp:
                png_magic = resp_fp.read(8)
                if png_magic != b"\x89PNG\r\n\x1a\n":
                    errs.append(f"/api/export/fast_png invalid PNG header: {png_magic!r}")

            # swap_asset sensitive path hard wall over HTTP
            st_sw, sw_res = _http_req(f"{srv_url}/api/ops", payload={
                "figId": fig_id,
                "actor": "ai",
                "note": "security test",
                "ops": [{"op": "swap_asset", "id": "fake_slot", "asset_path": "C:\\Users\\Lenovo\\.env"}],
            })
            first_op = (sw_res.get("results") or [{}])[0]
            if first_op.get("ok") or first_op.get("code") != "ERR_PATH_BLOCKED":
                errs.append(f"swap_asset failed to block .env: {sw_res}")

            # Human-lock guard test
            blocks = boot["payload"]["figures"][0].get("blocks") or []
            if blocks:
                target_bid = blocks[0]["id"]
                sc = boot["scenes"][fig_id]
                sc.setdefault("blocks", {})[target_bid] = {"locked": True}
                _http_req(f"{srv_url}/api/scene", payload={"figId": fig_id, "scene": sc, "bump": True})
                _, lk_res = _http_req(f"{srv_url}/api/ops", payload={
                    "figId": fig_id,
                    "actor": "ai",
                    "ops": [{"op": "move", "id": target_bid, "dx": 15, "dy": 15}],
                })
                lk_op = (lk_res.get("results") or [{}])[0]
                if lk_op.get("ok") or lk_op.get("code") != "ERR_LOCKED_BY_HUMAN":
                    errs.append(f"Human-lock guard failed: {lk_res}")
                # Unlock cleanly before browser test
                sc["blocks"][target_bid]["locked"] = False
                _http_req(f"{srv_url}/api/scene", payload={"figId": fig_id, "scene": sc, "bump": True})

            # MCP stdio JSON-RPC 2.0 test
            mcp_env = dict(env)
            mcp_env["SCI_STUDIO_URL"] = srv_url
            mcp_reqs = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "canvas_inspect", "arguments": {"fig_id": fig_id}}}),
            ]) + "\n"
            mcp_proc = subprocess.run(
                [sys.executable, str(APP_DIR / "mcp_server.py")],
                input=mcp_reqs,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=mcp_env,
                timeout=20,
            )
            mcp_lines = [json.loads(ln) for ln in mcp_proc.stdout.splitlines() if ln.strip()]
            if len(mcp_lines) < 3 or len(mcp_lines[1]["result"]["tools"]) != 2:
                errs.append(f"MCP stdio handshake failed: {mcp_proc.stdout[:300]}")

            # Layer 6: Live Multi-Viewport Playwright E2E + U1-U12 Probes
            if run_browser:
                b_errs, b_metrics = _run_playwright_probes(srv_url, fig_id, iso_mem, screenshots_dir)
                errs.extend(b_errs)
                metrics["browser"] = b_metrics
        finally:
            try:
                _http_req(f"{srv_url}/api/shutdown", payload={})
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    return errs, metrics


def _run_playwright_probes(
    srv_url: str,
    fig_id: str,
    iso_mem: pathlib.Path,
    screenshots_dir: pathlib.Path | None,
) -> Tuple[List[str], Dict[str, object]]:
    from playwright.sync_api import sync_playwright

    errs: List[str] = []
    info: Dict[str, object] = {}
    if screenshots_dir is not None:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            # --- 1. Desktop 1440x900 ---
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            console_errs: List[str] = []
            page_errs: List[str] = []
            failed_reqs: List[str] = []
            page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errs.append(str(e)))
            page.on("response", lambda r: failed_reqs.append(f"{r.status} {r.url}") if r.status >= 400 else None)

            page.goto(srv_url, wait_until="networkidle")
            page.wait_for_selector("#mainSvg .svg-atom", timeout=10000)
            page.wait_for_timeout(250)

            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_main.png"))

            # U1: No horizontal overflow & utility .is-hidden actually hides idle controls
            ov = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if ov > 0:
                errs.append(f"U1 desktop 1440 horizontal overflow: +{ov}px")
            idle_vis = page.evaluate("""() => ({
              badge: getComputedStyle(document.getElementById('topAiBadge')).display,
              cancel: getComputedStyle(document.getElementById('btnCancelAi')).display,
            })""")
            if idle_vis["badge"] != "none" or idle_vis["cancel"] != "none":
                errs.append(f"Utility .is-hidden overridden on idle controls: {idle_vis}")

            # U2: No visible button having both visible text and native title attribute
            u2_hits = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('button[title]').forEach(b => {
                const st = getComputedStyle(b);
                if (st.display === 'none' || st.visibility === 'hidden') return;
                const txt = (b.innerText || '').trim();
                if (txt.length >= 2 && !/^[+−✕×·🔒🔓◉◌]+$/.test(txt)) bad.push(b.id || txt);
              });
              return bad;
            }""")
            if u2_hits:
                errs.append(f"U2 duplicate native title on labeled buttons: {u2_hits}")

            # U3: All visible selects styled with appearance:none; no visible unstyled color inputs
            u3_sel = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('select').forEach(s => {
                const st = getComputedStyle(s);
                if (st.display !== 'none' && st.appearance !== 'none') bad.push(s.id || 'select');
              });
              return bad;
            }""")
            if u3_sel:
                errs.append(f"U3 unstyled native select detected: {u3_sel}")

            # U4: Rotating SVG chevrons + 130+ categorized shapes & 6 SmartArt on Insert tab + Textbox/WordArt + Export
            page.click('.studio-tab[data-rtab="insert"]')
            page.wait_for_timeout(120)
            for btn_id, menu_id in [("btnShapeTool", "shapeMenu"), ("btnTextboxMenu", "textboxMenu"), ("btnConnTool", "connMenu"), ("btnExportMenu", "exportMenu")]:
                page.click(f"#{btn_id}")
                page.wait_for_timeout(180)
                if btn_id == "btnShapeTool":
                    total_shapes = page.locator("#shapeGalleryHost .sh-cell").count()
                    sa_count = page.locator("#smartArtHost .sa-btn").count()
                    if screenshots_dir:
                        page.screenshot(path=str(screenshots_dir / "desktop_1440_shape_open.png"))
                    if total_shapes < 75 or sa_count != 6:
                        errs.append(f"Expected >= 75 curated shapes & 6 SmartArt, got {total_shapes} / {sa_count}")
                elif btn_id == "textboxMenu" or btn_id == "btnTextboxMenu":
                    if screenshots_dir:
                        page.screenshot(path=str(screenshots_dir / "desktop_1440_textbox_wordart.png"))
                    if page.locator("#wordArtPresetGrid .wa-card").count() < 10:
                        errs.append("Expected >= 10 WordArt presets in Textbox menu")
                state = page.evaluate(f"""() => {{
                  const b = document.getElementById('{btn_id}');
                  const m = document.getElementById('{menu_id}');
                  const ch = b.querySelector('svg.chev');
                  return {{
                    expanded: b.getAttribute('aria-expanded'),
                    open: m.classList.contains('open'),
                    transform: ch ? getComputedStyle(ch).transform : 'MISSING',
                  }};
                }}""")
                if state["expanded"] != "true" or not state["open"] or state["transform"] in ("none", "MISSING"):
                    errs.append(f"U4 chevron rotation/open failed for {btn_id}: {state}")
                page.keyboard.press("Escape")
                page.wait_for_timeout(140)

            # Designer Vector Icon Studio: 211 MIT Lucide + 40 Bioicons Color Scientific SVGs (and test real Bioicon insert!)
            page.click("#btnIconStudio")
            page.wait_for_selector("#iconModal.open", timeout=4000)
            page.wait_for_selector("#iconGridHost .ic-tile", timeout=5000)
            page.click('.ic-tab[data-iccat="ai"]')
            page.wait_for_timeout(120)
            if page.locator("#iconGridHost .ic-tile").count() < 20:
                errs.append("Lucide Pro AI category rendered too few icons")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_icon_studio.png"))
            page.click('[data-icmode="bio"]')
            page.wait_for_timeout(160)
            if page.locator("#iconGridHost .bio-tile").count() < 30:
                errs.append(f"Bioicons color scientific gallery rendered too few SVGs: {page.locator('#iconGridHost .bio-tile').count()}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_bioicons.png"))
            page.locator("#iconGridHost .bio-tile").first.click()
            page.wait_for_timeout(180)
            if page.locator('#mainSvg [data-bid^="add_bi_"]').count() < 1:
                errs.append("Inserting Bioicons colored scientific SVG onto canvas failed")

            # Permanent regression guard for BUG-022 & BUG-024: render ALL shapes & connectors in FULL_SHAPE_SECTIONS with 0 errors
            all_sh_res = page.evaluate("""async () => {
              const { FULL_SHAPE_SECTIONS } = await import('/js/shapes-extended.js');
              const { renderShapeMarkup, renderConnectorMarkup } = await import('/js/svg-shapes.js');
              const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
              svg.setAttribute('viewBox', '0 0 200 120');
              svg.style.cssText = 'position:fixed;left:-9999px;top:-9999px;width:200px;height:120px;';
              document.body.appendChild(svg);
              const bad = [];
              let count = 0;
              for (const sec of FULL_SHAPE_SECTIONS) {
                for (const it of sec.items) {
                  count++;
                  try {
                    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
                    if (sec.kind === 'connector') {
                      const base = it.conn === 'bi_arrow' || it.conn === 'dashed_arrow' ? 'straight' : it.conn;
                      g.innerHTML = renderConnectorMarkup(svg, {
                        id: 'pf_' + it.id, connStyle: base, x: 12, y: 90, x2: 180, y2: 24,
                        colorHex: '#1e3a5f', strokeWidth: 2,
                        strokeDash: it.dash || (it.conn === 'dashed_arrow' ? '6,4' : 'none'),
                        startMarker: it.startM || (it.conn === 'bi_arrow' ? 'arrow' : 'none'),
                        endMarker: it.endM ?? 'arrow',
                      });
                    } else {
                      g.innerHTML = renderShapeMarkup(svg, {
                        id: 'pf_' + it.id, shapeType: it.id, x: 16, y: 16, w: 140, h: 76,
                        fillMode: 'solid', fillHex: '#1e3a5f', fillOpacity: 0.16,
                        strokeMode: 'solid', strokeHex: '#1e3a5f', strokeWidth: 1.6,
                        strokeDash: it.id === 'dashed_frame' ? '6,4' : 'none', rx: 6,
                        subfigLabel: '(b)',
                      });
                    }
                    svg.appendChild(g);
                    const bb = g.getBBox();
                    g.remove();
                    if (!(bb.width > 1 && bb.height > 1)) bad.push(it.id + ':empty_bbox');
                  } catch (e) {
                    bad.push(it.id + ':' + String(e));
                  }
                }
              }
              svg.remove();
              return { count, bad };
            }""")
            if all_sh_res["bad"] or all_sh_res["count"] < 85:
                errs.append(f"BUG-022/024 shape render audit failed ({all_sh_res['count']} tested): {all_sh_res['bad'][:5]}")

            # Publication WYSIWYG Visual Template Studio (18 non-table Nature/BioRender/CVPR/Keynote templates + blank canvas apply + custom save/delete)
            page.click("#btnTemplateStudio")
            page.wait_for_selector("#templateModal.open", timeout=4000)
            page.wait_for_selector("#tplGridHost .tpl-card", timeout=5000)
            page.wait_for_timeout(160)
            if page.locator("#tplGridHost .tpl-card").count() < 18:
                errs.append(f"Expected >= 18 visual publication templates, got {page.locator('#tplGridHost .tpl-card').count()}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_template_studio.png"))
            # Verify all 6 SmartArt presets insert cleanly without JS/rendering errors
            sa_chk = page.evaluate("""async () => {
              const { SMARTART_PRESETS, insertSmartArt } = await import('/js/shapes-extended.js');
              const { APP, getScene, undo } = await import('/js/state.js');
              const bad = [];
              for (const pr of SMARTART_PRESETS) {
                const before = (getScene(APP.figId).addedItems || []).length;
                insertSmartArt(pr.id);
                const after = (getScene(APP.figId).addedItems || []).length;
                if (after <= before + 2) bad.push(pr.id);
                undo();
              }
              return { count: SMARTART_PRESETS.length, bad };
            }""")
            if sa_chk["count"] != 6 or sa_chk["bad"]:
                errs.append(f"SmartArt 6 presets check failed: {sa_chk}")
            page.click("#btnShowSaveTpl")
            page.wait_for_timeout(80)
            page.fill("#tplNameInp", "自动验收自定义模板")
            page.click("#btnConfirmSaveTpl")
            page.wait_for_timeout(240)
            if page.locator('[data-apply-utpl]').count() < 1:
                errs.append("Saving custom template did not persist into 我的自定义模板")
            page.locator('[data-del-utpl]').first.click()
            page.wait_for_timeout(200)
            # Apply first visual template onto a fresh blank canvas and verify clean render + zero overlap with fig1_T2
            page.click('.ic-tab[data-tcat="all"]')
            page.wait_for_timeout(120)
            tabs_before = page.locator("#wpsDocTabs .doc-tab").count()
            page.locator('[data-apply-btpl]').first.click()
            page.wait_for_timeout(320)
            tabs_after = page.locator("#wpsDocTabs .doc-tab").count()
            if tabs_after != tabs_before + 1 or page.locator('#mainSvg [data-bid^="add_tpl_"]').count() < 12:
                errs.append(f"Applying visual template to new blank canvas failed: tabs {tabs_before}->{tabs_after}, items={page.locator('#mainSvg [data-bid^=\"add_tpl_\"]').count()}")
            if screenshots_dir:
                page.click("#canvasStage", position={"x": 20, "y": 20})
                page.wait_for_timeout(120)
                page.screenshot(path=str(screenshots_dir / "desktop_1440_template_applied.png"))
            # Switch back to the original first figure for the rest of the probes
            page.locator("#wpsDocTabs .doc-tab").first.click()
            page.wait_for_timeout(220)

            # Vector LaTeX Formula modal (9-tab structure bar + Matrix test) -> insert onto canvas
            page.click("#btnMathTool")
            page.wait_for_selector("#mathModal.open", timeout=5000)
            if "WPS" in (page.locator("#mathModalTitle").inner_text() or ""):
                errs.append("Math modal title still contains cloned WPS branding")
            page.click('.math-tab[data-mgrp="matrix"]')
            page.wait_for_timeout(80)
            page.click('#mathPresetBar [data-preset*="pmatrix"]')
            page.wait_for_selector("#mathPreviewBox svg use", timeout=8000)
            page.wait_for_timeout(220)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_math_modal.png"))
            page.click("#btnMathConfirm")
            page.wait_for_timeout(150)
            if page.locator('#mainSvg [data-bid^="add_math_"]').count() < 1:
                errs.append("Math formula was not inserted onto SVG canvas")

            # Visual 38-Type Scientific Chart Gallery (incl. 22 ModelViz compound charts + Smart Recommender + Python export)
            page.click("#btnChartTool")
            page.wait_for_selector("#chartModal.open", timeout=5000)
            page.wait_for_selector("#chartPreviewBox svg path", timeout=10000)
            page.wait_for_timeout(200)
            if page.locator("#chartCatSidebar .ch-cat-btn").count() < 9:
                errs.append("Chart Gallery left category sidebar missing ModelViz categories")
            page.fill("#chartGoalInp", "比较分布与显著性差异，不要三维不要饼图")
            page.click("#btnChartRec")
            page.wait_for_selector("#chartRecBar .ch-rec-chip", timeout=4000)
            page.wait_for_timeout(120)
            rec_ids = page.evaluate("() => [...document.querySelectorAll('#chartRecBar .ch-rec-chip')].map(b => b.dataset.recId)")
            if not rec_ids or any(r in ("surface_3d", "waterfall_3d", "pie", "pie_donut") for r in rec_ids):
                errs.append(f"ModelViz Smart Chart Recommender failed negative exclusion: {rec_ids}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_chart_modal.png"))
            # Verify reproducible Python script export endpoint
            _, py_res = _http_req(f"{srv_url}/api/chart/export-code", payload={"chartType": "raincloud", "title": "验收", "csvData": "A,B\n1,2\n3,4"})
            if not py_res.get("ok") or "render_chart_svg" not in str(py_res.get("code", "")):
                errs.append("Reproducible Python chart code export failed")
            page.click("#btnChartConfirm")
            page.wait_for_timeout(200)
            if page.locator('#mainSvg [data-bid^="add_chart_"]').count() < 1:
                errs.append("Scientific chart was not inserted onto SVG canvas")

            # Switch back to Home & verify own-brand chrome, doc tabs, left thumbnails, live font bar, Design/Swap tab, Settings modal
            page.click('.studio-tab[data-rtab="home"]')
            page.wait_for_timeout(120)
            if page.locator("#wpsDocTabs .doc-tab").count() < 1:
                errs.append("Document tab strip (#wpsDocTabs) did not render figure tabs")
            if page.locator("#wpsLeftPane .slide-item").count() < 1:
                errs.append("Left slide thumbnail pane (#wpsLeftPane) did not render figure cards")
            if page.locator("#ribFontFamily option").count() < 5 or not page.evaluate("() => document.getElementById('ribFontFamily').value"):
                errs.append("Home Ribbon #ribFontFamily missing or blank")
            if "0项" in (page.locator("#wpsLeftPane").inner_text() or ""):
                errs.append("Left slide thumbnail pane showed 0项 instead of real block counts")
            if page.evaluate("() => getComputedStyle(document.getElementById('btnMobileFit')).display") != "none":
                errs.append("Desktop viewport accidentally showed mobile-only #btnMobileFit button")

            # Design & Same-Type Swap tab + Document colors + Color Studio
            page.click('.studio-tab[data-rtab="design"]')
            page.wait_for_timeout(120)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_design_swap.png"))
            page.click("#btnRibDocColors")
            page.wait_for_timeout(120)
            if page.locator(".doc-sw").count() < 3:
                errs.append(f"Document color extraction found too few swatches: {page.locator('.doc-sw').count()}")
            page.click("#btnSideBgHex")
            page.wait_for_selector("#colorStudioPop.open", timeout=4000)
            page.wait_for_timeout(180)
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_color_studio.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)

            # Settings modal: Colorblind vision simulator + Q3 AI Context Preview
            page.click("#btnOpenSettings")
            page.wait_for_selector("#settingsModal.open", timeout=4000)
            page.click('[data-vmode="deuteranopia"]')
            page.wait_for_timeout(120)
            if page.locator('#artboard[data-vision="deuteranopia"]').count() != 1:
                errs.append("Colorblind vision simulator did not set data-vision=deuteranopia")
            page.click('[data-vmode="normal"]')
            page.click("#aiContextDetails summary")
            page.wait_for_timeout(260)
            preview_txt = page.locator("#aiContextPreview").inner_text()
            if "studio_tools.py" not in preview_txt:
                errs.append(f"Q3 AI context preview in Settings did not populate real prompt: {preview_txt[:120]}")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_settings.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)
            page.click('.studio-tab[data-rtab="home"]')
            page.wait_for_timeout(120)

            # Right-click context menu (overlap layer picker + z-order + explode)
            comp_atom = page.locator("#mainSvg .svg-atom.kind-microplot, #mainSvg .svg-atom.kind-module").first
            if comp_atom.count() > 0:
                box_c = comp_atom.bounding_box()
                if box_c:
                    page.mouse.click(box_c["x"] + box_c["width"] / 2, box_c["y"] + box_c["height"] / 2, button="right")
                    page.wait_for_timeout(160)
                    if page.locator("#ctxMenu.open").count() != 1:
                        errs.append("Right-click context menu did not open")
                    if screenshots_dir:
                        page.screenshot(path=str(screenshots_dir / "desktop_1440_ctx_menu.png"))
                    exp_btn = page.locator('#ctxMenu [data-act="explode"]')
                    if exp_btn.count() > 0:
                        exp_btn.click()
                        page.wait_for_timeout(150)
                        if page.locator('#mainSvg [data-bid^="exp_part_"], #mainSvg [data-bid^="exp_txt_"]').count() < 2:
                            errs.append("Explode composite block did not create independent sub-parts")
                    else:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(100)

            # U6: No raw dev jargon AND zero cloned WPS brand text in visible default UI
            u6_text = page.evaluate("() => document.body.innerText")
            for banned in ("agy.exe", "scene.json", "紫色 AI", "WPS 公式", "WPS AI"):
                if banned in u6_text:
                    errs.append(f"U6 dev jargon or cloned brand text leaked into UI: {banned}")

            # U7: Sidebar tab click jitter <= 1.5px (Format Props <-> Same-Type Swap) + Same-Type Swap screenshot
            b0 = page.locator('[data-stab="props"]').bounding_box()
            page.click('[data-stab="swap"]')
            page.wait_for_timeout(80)
            b1 = page.locator('[data-stab="props"]').bounding_box()
            page.click('[data-stab="props"]')
            page.wait_for_timeout(80)
            b2 = page.locator('[data-stab="props"]').bounding_box()
            jitter = max(abs(b1["x"] - b0["x"]), abs(b1["y"] - b0["y"]), abs(b2["x"] - b0["x"]))
            if jitter > 1.5:
                errs.append(f"U7 tab layout jitter {jitter:.2f}px > 1.5px")
            info["tab_jitter_px"] = round(jitter, 2)

            # Permanent regression guard for BUG-023: Same-Type Swap on real 3D asset (.kind-asset3d) MUST render visible img/svg thumbnails
            swap_3d_chk = page.evaluate("""async () => {
              const { APP } = await import('/js/state.js');
              const { renderSidebar } = await import('/js/inspector.js');
              const fig = APP.payload.figures.find(f => f.id === APP.figId) || APP.payload.figures[0];
              const blk = (fig.blocks || []).find(b => b.kind === 'asset3d');
              if (!blk) return { skipped: true };
              APP.selectedIds = [blk.id];
              APP.sideTab = 'swap';
              renderSidebar();
              await new Promise(r => setTimeout(r, 260));
              const cards = [...document.querySelectorAll('#sideBody .swap-card[data-sw-aid]')];
              const imgs = [...document.querySelectorAll('#sideBody .swap-card[data-sw-aid] .swap-thumb img')];
              const svgs = [...document.querySelectorAll('#sideBody .swap-card[data-sw-aid] .swap-thumb svg')];
              const emptyThumbs = [...document.querySelectorAll('#sideBody .swap-card[data-sw-aid] .swap-thumb')].filter(t => !t.querySelector('img, svg')).length;
              return {
                skipped: false,
                cardCount: cards.length,
                imgLoaded: imgs.filter(i => i.complete && i.naturalWidth > 0).length,
                imgTotal: imgs.length,
                svgCount: svgs.length,
                emptyThumbs,
              };
            }""")
            if not swap_3d_chk.get("skipped"):
                if swap_3d_chk["cardCount"] < 1 or swap_3d_chk["emptyThumbs"] > 0 or (swap_3d_chk["imgLoaded"] + swap_3d_chk["svgCount"]) < 1:
                    errs.append(f"BUG-023 3D Same-Type Swap preview broken: {swap_3d_chk}")
                if screenshots_dir:
                    page.screenshot(path=str(screenshots_dir / "desktop_1440_same_type_swap.png"))
                # Regression guard for BUG-027: Z-order button in Props panel must actually update zOffset
                page.click('[data-stab="props"]')
                page.wait_for_timeout(100)
                z_ok = page.evaluate("""async () => {
                  const { APP, getBc, undo } = await import('/js/state.js');
                  const id = APP.selectedIds[0];
                  document.querySelector('#sideBody [data-z="front"]')?.click();
                  await new Promise(r => setTimeout(r, 80));
                  const val = getBc(APP.figId, id).zOffset;
                  undo();
                  await new Promise(r => setTimeout(r, 80));
                  return val;
                }""")
                if z_ok != 45:
                    errs.append(f"BUG-027 inspector Z-order button failed (expected zOffset=45, got {z_ok})")
            else:
                page.click('[data-stab="props"]')
                page.wait_for_timeout(80)

            # Select a text element -> verify U3 custom color picker, BUG-028 sidebar focus safety, & U8 IME Enter protection
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)
            text_atoms = page.locator("#mainSvg .svg-atom.kind-text")
            if text_atoms.count() > 0:
                text_atoms.first.click(force=True)
                page.wait_for_timeout(120)
                if screenshots_dir:
                    page.screenshot(path=str(screenshots_dir / "desktop_1440_text_inspector.png"))
                # Regression guard for BUG-028 & BUG-029: #propText must load original text AND keep focus while typing
                focus_kept = page.evaluate("""() => {
                  const ta = document.getElementById('propText');
                  if (!ta) return { ok: false, reason: 'missing #propText' };
                  const orig = ta.value;
                  if (!orig.trim()) return { ok: false, reason: 'BUG-029 empty #propText on original SVG text' };
                  ta.focus();
                  ta.value = orig + '!';
                  ta.dispatchEvent(new Event('input', { bubbles: true }));
                  const kept = document.activeElement === ta;
                  ta.value = orig;
                  ta.dispatchEvent(new Event('input', { bubbles: true }));
                  ta.blur();
                  return { ok: kept, orig };
                }""")
                if not focus_kept.get("ok"):
                    errs.append(f"BUG-028/029 #propText edit failed: {focus_kept}")
                raw_color_vis = page.evaluate("""() => {
                  const bad = [];
                  document.querySelectorAll('input[type="color"]').forEach(el => {
                    if (parseFloat(getComputedStyle(el).opacity) > 0.05) bad.push(el.id || 'color');
                  });
                  return bad;
                }""")
                if raw_color_vis:
                    errs.append(f"U3 raw native color input visible: {raw_color_vis}")

                # U8: IME composition Enter safety on inline editor
                text_atoms.first.dblclick(force=True)
                page.wait_for_timeout(80)
                ime_ok = page.evaluate("""() => {
                  const inp = document.getElementById('inlineEditor');
                  if (inp.style.display !== 'block') return { ok: false, reason: 'not opened' };
                  inp.dispatchEvent(new CompositionEvent('compositionstart', { data: 'zhong' }));
                  inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
                  const stillOpenDuringIme = inp.style.display === 'block';
                  inp.dispatchEvent(new CompositionEvent('compositionend', { data: '中文' }));
                  inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
                  const closedAfterEsc = inp.style.display === 'none';
                  return { ok: stillOpenDuringIme && closedAfterEsc, stillOpenDuringIme, closedAfterEsc };
                }""")
                if not ime_ok.get("ok"):
                    errs.append(f"U8 IME Enter safety failed: {ime_ok}")

            # U12: At most 1 visible solid primary button in default desktop viewport
            solid_ctas = page.evaluate("""() => {
              let n = 0;
              document.querySelectorAll('button.tb-btn.primary').forEach(b => {
                const st = getComputedStyle(b);
                const r = b.getBoundingClientRect();
                if (st.display !== 'none' && st.visibility !== 'hidden' && r.width > 0 && r.height > 0) n++;
              });
              return n;
            }""")
            if solid_ctas > 1:
                errs.append(f"U12 too many solid primary buttons visible: {solid_ctas}")

            # Spam-click AI Chat 6x in 250ms + multi-turn chat message + Esc stack
            for _ in range(6):
                page.click("#btnToggleAiDrawer")
                page.wait_for_timeout(35)
            page.wait_for_timeout(200)
            if page.locator("#aiDrawer.open").count() != 0:
                errs.append("Spam-click state mismatch on #aiDrawer (expected closed after 6 clicks)")
            page.click("#btnToggleAiDrawer")
            page.wait_for_timeout(220)
            page.click('[data-qaction="fix_punct"]')
            page.wait_for_timeout(320)
            if page.locator("#aiChatFeed .chat-msg").count() < 2:
                errs.append("Multi-turn AI Chat did not render user + assistant message bubbles")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "desktop_1440_ai_chat.png"))

            # Esc stack: open Export popover while AI drawer is open -> 1st Esc closes popover ONLY, 2nd Esc closes AI drawer
            page.click("#btnExportMenu")
            page.wait_for_timeout(120)
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)
            if page.locator("#exportMenu.open").count() != 0 or page.locator("#aiDrawer.open").count() != 1:
                errs.append("Esc stack layer 1 failed (should close export menu while keeping AI drawer open)")
            page.keyboard.press("Escape")
            page.wait_for_timeout(160)
            if page.locator("#aiDrawer.open").count() != 0:
                errs.append("Esc stack layer 2 failed (should close AI drawer)")

            # Format Painter double-click lock
            page.locator("#mainSvg .svg-atom").first.click(force=True)
            page.dblclick("#btnFormatPainter")
            page.wait_for_timeout(80)
            if page.locator("#btnFormatPainter.locked-brush").count() != 1:
                errs.append("Format Painter double-click lock failed")
            page.keyboard.press("Escape")
            page.wait_for_timeout(80)

            # Live SSE AI op push
            _, sse_res = _http_req(f"{srv_url}/api/ops", payload={
                "figId": fig_id,
                "actor": "ai",
                "note": "Preflight SSE 测试",
                "ops": [{"op": "add_connector", "x1": 120, "y1": 120, "x2": 260, "y2": 180, "style": "elbow"}],
            })
            page.wait_for_timeout(250)
            if not sse_res.get("ok") or page.locator('#mainSvg [data-bid^="add_conn_"]').count() < 1:
                errs.append("Live SSE AI connector render failed")

            # Publication Export (600 DPI PNG + Native PPTX + 10s Learning Review into isolated memory)
            page.click("#btnExportMenu")
            page.wait_for_timeout(120)
            page.click("#miPubPng")
            page.wait_for_selector("#reviewModal.open", timeout=25000)
            modal_txt = page.locator("#reviewBody").inner_text()
            if "600 DPI" not in modal_txt:
                errs.append("600 DPI export modal missing output paths")
            if screenshots_dir:
                m_png = re.search(r"600 DPI 彩稿：([^\r\n]+)", modal_txt)
                if m_png and pathlib.Path(m_png.group(1).strip()).exists():
                    shutil.copy2(m_png.group(1).strip(), screenshots_dir / "exported_600dpi_check.png")
            page.click("#btnSaveLearn")
            page.wait_for_timeout(200)

            page.click("#btnExportMenu")
            page.wait_for_timeout(120)
            page.click("#miPubPptx")
            page.wait_for_selector("#reviewModal.open", timeout=25000)
            pptx_txt = page.locator("#reviewBody").inner_text()
            if "校验错误：0" not in pptx_txt:
                errs.append(f"Native PPTX export had audit errors or missing path: {pptx_txt[:200]}")
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)

            if console_errs:
                errs.append(f"Desktop console errors: {console_errs}")
            if page_errs:
                errs.append(f"Desktop uncaught page errors: {page_errs}")
            if failed_reqs:
                errs.append(f"Desktop failed HTTP requests: {failed_reqs}")
            ctx.close()

            # --- 2. Medium 1024x768 ---
            ctx_m = browser.new_context(viewport={"width": 1024, "height": 768})
            page_m = ctx_m.new_page()
            page_m.goto(srv_url, wait_until="networkidle")
            page_m.wait_for_selector("#mainSvg .svg-atom", timeout=10000)
            page_m.wait_for_timeout(200)
            ov_m = page_m.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if ov_m > 0:
                errs.append(f"U1 medium 1024 horizontal overflow: +{ov_m}px")
            m_bounds = page_m.evaluate("""() => ({
              aiRight: document.getElementById('btnToggleAiDrawer').getBoundingClientRect().right,
              exportRight: document.getElementById('btnExportMenu').getBoundingClientRect().right,
              artboardRight: document.getElementById('artboard').getBoundingClientRect().right,
            })""")
            if m_bounds["aiRight"] > 1024.5 or m_bounds["exportRight"] > 1024.5 or m_bounds["artboardRight"] > 1024.5:
                errs.append(f"U1 medium 1024 clipped right edge: {m_bounds}")
            if screenshots_dir:
                page_m.screenshot(path=str(screenshots_dir / "medium_1024.png"))
            ctx_m.close()

            # --- 3. Mobile 390x844 (PWA Touch Dock, Collapsible Sheet, Shapes, Pinch & Long-Press) ---
            ctx_mob = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, color_scheme="dark")
            page_mob = ctx_mob.new_page()
            mob_errs: List[str] = []
            page_mob.on("pageerror", lambda e: mob_errs.append(str(e)))
            page_mob.goto(srv_url, wait_until="networkidle")
            page_mob.wait_for_selector("#mainSvg .svg-atom", timeout=10000)
            page_mob.wait_for_timeout(250)
            ov_mob = page_mob.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if ov_mob > 0:
                errs.append(f"U1 mobile 390 horizontal overflow: +{ov_mob}px")

            # Verify mobile bottom dock (6 touch-friendly buttons >= 44px tall) & full-height canvas when sheet collapsed
            dock_chk = page_mob.evaluate("""() => {
              const dock = document.getElementById('mobileDock');
              const stage = document.getElementById('canvasStage');
              const btns = [...dock.querySelectorAll('.dock-btn')];
              const dr = dock.getBoundingClientRect();
              const sr = stage.getBoundingClientRect();
              return {
                dockVis: getComputedStyle(dock).display !== 'none',
                btnCount: btns.length,
                minH: Math.min(...btns.map(b => b.getBoundingClientRect().height)),
                dockRight: dr.right,
                stageH: sr.height,
              };
            }""")
            if not dock_chk["dockVis"] or dock_chk["btnCount"] != 7 or dock_chk["minH"] < 44 or dock_chk["dockRight"] > 390.5:
                errs.append(f"Mobile touch dock failed checks: {dock_chk}")
            if dock_chk["stageH"] < 460:
                errs.append(f"Mobile canvas stage too cramped with collapsed sheet: {dock_chk['stageH']}px")
            leaked_rib = page_mob.evaluate("""() => {
              let n = 0;
              document.querySelectorAll('#studioRibbon .rib-pal-pill, #studioRibbon .rib-big, #studioRibbon .rib-sm').forEach(el => {
                const r = el.getBoundingClientRect();
                if (getComputedStyle(el).display !== 'none' && r.width > 0 && r.height > 0) n++;
              });
              return n;
            }""")
            if leaked_rib > 0:
                errs.append(f"Mobile leaked {leaked_rib} desktop ribbon controls")

            # U9: Mobile editable input font-size >= 16px
            sel_fs = page_mob.evaluate("() => parseFloat(getComputedStyle(document.getElementById('figureSelect')).fontSize)")
            if sel_fs < 16:
                errs.append(f"U9 mobile figureSelect font-size {sel_fs}px < 16px")

            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_dark.png"))

            # Toggle collapsible bottom inspector sheet open & verify
            page_mob.click("#mBtnSheet")
            page_mob.wait_for_timeout(200)
            if page_mob.locator("#workspaceGrid.mobile-sheet-open").count() != 1:
                errs.append("Mobile bottom sheet did not expand on #mBtnSheet tap")
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_sheet_open.png"))
            page_mob.click("#mBtnSheet")
            page_mob.wait_for_timeout(200)

            # Mobile 130+ categorized shapes bottom sheet
            page_mob.click("#mBtnShape")
            page_mob.wait_for_timeout(200)
            shp_m = page_mob.evaluate("""() => {
              const m = document.getElementById('shapeMenu');
              const r = m.getBoundingClientRect();
              return { open: m.classList.contains('open'), left: r.left, right: r.right, tiles: m.querySelectorAll('.sh-cell').length };
            }""")
            if not shp_m["open"] or shp_m["right"] > 390.5 or shp_m["tiles"] < 70:
                errs.append(f"Mobile shape bottom sheet failed: {shp_m}")
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_shapes.png"))
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(140)

            # Mobile math formula & scientific chart modals
            page_mob.click("#mBtnMath")
            page_mob.wait_for_selector("#mathModal.open", timeout=4000)
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(140)

            page_mob.click("#mBtnChart")
            page_mob.wait_for_selector("#chartModal.open", timeout=4000)
            page_mob.wait_for_selector("#chartPreviewBox svg path", timeout=10000)
            page_mob.wait_for_timeout(180)
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_chart_modal.png"))
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(140)

            # Two-finger pinch-to-zoom verification via synthetic touch PointerEvents
            pinch_res = page_mob.evaluate("""() => {
              const stage = document.getElementById('canvasStage');
              const pan = document.getElementById('canvasPan');
              const getScale = () => {
                const m = (pan.style.transform || '').match(/scale\\(([\\d.]+)\\)/);
                return m ? parseFloat(m[1]) : 1;
              };
              const before = getScale();
              const r = stage.getBoundingClientRect();
              const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
              stage.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 101, pointerType: 'touch', isPrimary: true, clientX: cx - 30, clientY: cy, bubbles: true }));
              stage.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 102, pointerType: 'touch', isPrimary: false, clientX: cx + 30, clientY: cy, bubbles: true }));
              window.dispatchEvent(new PointerEvent('pointermove', { pointerId: 101, pointerType: 'touch', isPrimary: true, clientX: cx - 75, clientY: cy, bubbles: true }));
              window.dispatchEvent(new PointerEvent('pointermove', { pointerId: 102, pointerType: 'touch', isPrimary: false, clientX: cx + 75, clientY: cy, bubbles: true }));
              const after = getScale();
              window.dispatchEvent(new PointerEvent('pointerup', { pointerId: 101, pointerType: 'touch', isPrimary: true, clientX: cx - 75, clientY: cy, bubbles: true }));
              window.dispatchEvent(new PointerEvent('pointerup', { pointerId: 102, pointerType: 'touch', isPrimary: false, clientX: cx + 75, clientY: cy, bubbles: true }));
              return { before, after };
            }""")
            if pinch_res["after"] <= pinch_res["before"] * 1.15:
                errs.append(f"Mobile two-finger pinch zoom failed: {pinch_res}")

            # Long-press (450ms) touch gesture opens overlap layer context menu
            page_mob.evaluate("""() => {
              const stage = document.getElementById('canvasStage');
              const r = stage.getBoundingClientRect();
              stage.dispatchEvent(new PointerEvent('pointerdown', {
                pointerId: 201, pointerType: 'touch', isPrimary: true,
                clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, bubbles: true,
              }));
            }""")
            page_mob.wait_for_timeout(520)
            page_mob.evaluate("() => window.dispatchEvent(new PointerEvent('pointerup', { pointerId: 201, pointerType: 'touch', isPrimary: true, bubbles: true }))")
            page_mob.wait_for_timeout(120)
            if page_mob.locator("#ctxMenu.open").count() != 1:
                errs.append("Mobile 450ms long-press did not open #ctxMenu")
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_ctx_layers.png"))
            page_mob.keyboard.press("Escape")
            page_mob.wait_for_timeout(140)

            page_mob.click("#btnToggleAiDrawer")
            page_mob.wait_for_timeout(220)
            ta_fs = page_mob.evaluate("() => parseFloat(getComputedStyle(document.getElementById('aiPromptInput')).fontSize)")
            if ta_fs < 16:
                errs.append(f"U9 mobile aiPromptInput font-size {ta_fs}px < 16px")
            if screenshots_dir:
                page_mob.screenshot(path=str(screenshots_dir / "mobile_390_ai_drawer.png"))
            if mob_errs:
                errs.append(f"Mobile uncaught page errors: {mob_errs}")
            ctx_mob.close()
        finally:
            browser.close()

    info["iso_memory_files"] = [f.name for f in iso_mem.glob("*.json")]
    return errs, info


def run_negative_probes() -> List[str]:
    """Prove every automated gate actually catches deliberately injected defects."""
    from storage_guard import validate_safe_path

    errs: List[str] = []

    # Probe 1: Silent exception swallow
    p1 = check_python_silent_except("try:\n    x = 1\nexcept Exception:\n    pass\n", "probe_silent.py")
    if not p1:
        errs.append("Negative Probe 1 FAILED: AST gate did not catch bare except: pass")

    # Probe 2: Forbidden CSS !important & bare z-index
    p2 = check_css_static(".foo { z-index: 999; display: none !important; }")
    if len(p2) < 3:
        errs.append(f"Negative Probe 2 FAILED: CSS gate missed planted defects ({p2})")

    # Probe 3: Broken frontend -> backend API route
    p3 = check_route_contract({"bad.js": 'apiPost("/api/does-not-exist", {});'}, 'if path == "/api/health": pass')
    if not p3:
        errs.append("Negative Probe 3 FAILED: route contract gate missed /api/does-not-exist")

    # Probe 4: Sensitive .env path request
    ok4, code4, _ = validate_safe_path("C:\\project\\.env")
    if ok4 or code4 != "ERR_PATH_BLOCKED":
        errs.append("Negative Probe 4 FAILED: path hard wall missed .env")

    # Probe 5: Unmapped backend ERR_* code
    p5 = check_error_code_contract({"bad.py": 'return {"code": "ERR_UNMAPPED_PROBE"}'}, "export const ERROR_MESSAGES = { ERR_OK: 'ok' };")
    if not p5:
        errs.append("Negative Probe 5 FAILED: error code contract missed ERR_UNMAPPED_PROBE")

    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Unified Preflight Gate")
    ap.add_argument("--fast", action="store_true", help="Skip browser E2E layer for fast inner loop")
    ap.add_argument("--negative-probes", action="store_true", help="Also execute negative probes proving gates catch planted faults")
    ap.add_argument("--screenshots-dir", default="", help="Optional directory to save multi-viewport visual QA screenshots")
    args = ap.parse_args()

    t0 = time.time()
    all_errs: List[str] = []

    print("[1/4] Running static hygiene, AST, contract & CSS gates...", flush=True)
    s_errs = run_static_layers()
    all_errs.extend(s_errs)
    print(f"      Static gates: {'PASS' if not s_errs else f'FAIL ({len(s_errs)})'}", flush=True)

    print(f"[2/4] Running security, persistence, MCP & {'full Playwright U1-U12' if not args.fast else 'fast'} runtime checks...", flush=True)
    shot_dir = pathlib.Path(args.screenshots_dir) if args.screenshots_dir else None
    r_errs, metrics = run_security_and_runtime_layers(run_browser=not args.fast, screenshots_dir=shot_dir)
    all_errs.extend(r_errs)
    print(f"      Runtime & QA gates: {'PASS' if not r_errs else f'FAIL ({len(r_errs)})'}", flush=True)

    if args.negative_probes:
        print("[3/4] Running 5 negative probes...", flush=True)
        n_errs = run_negative_probes()
        all_errs.extend(n_errs)
        print(f"      Negative probes: {'PASS (5/5 caught)' if not n_errs else f'FAIL ({len(n_errs)})'}", flush=True)
    else:
        print("[3/4] Negative probes skipped (pass --negative-probes to run)", flush=True)

    dt = time.time() - t0
    print(f"[4/4] Summary ({dt:.1f}s): {'ALL PASSED' if not all_errs else f'FAILED ({len(all_errs)} issues)'}", flush=True)
    if metrics:
        print("      Metrics:", json.dumps(metrics, ensure_ascii=False), flush=True)
    for e in all_errs:
        print(f"  [FAIL] {e}", flush=True)
    return 0 if not all_errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
