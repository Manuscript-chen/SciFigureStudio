#!/usr/bin/env python3
"""Permanent One-Command Preflight Gate for SciFigureStudio v4.0.

Layers:
  1. Repo hygiene & module size guard (Python <= 850, JS <= 600)
  2. Python/JS syntax + AST zero-silent-exception check
  3. Frontend <-> Backend route & ERR_* contract match
  4. Multi-file CSS @layer, zero !important, zero bare z-index, zero checkerboard & palette gate
  5. Security, path hard wall, atomic persistence, loopback/Host/Origin/LAN guards & MCP unit tests
  6. Live multi-viewport Playwright E2E + U1-U14 visual/craft/sub-window/settings probes (preflight_e2e.py)
  7. Negative probes (--negative-probes) proving static gates AND QA lab auditor catch planted faults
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
CSS_DIR = WEB_DIR / "css"
JS_DIR = WEB_DIR / "js"
ENV_FIXTURE = os.environ.get("SCIFIGURE_FIXTURE_DIR", "").strip()
DEFAULT_FIXTURE = pathlib.Path(ENV_FIXTURE) if ENV_FIXTURE else None

sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(ROOT / "scripts"))


def check_python_silent_except(source: str, filename: str) -> List[str]:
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
    if re.search(r"repeating-(?:conic|linear)-gradient", no_comments, flags=re.I):
        errs.append("CSS contains checkerboard repeating-gradient (use clean solid or dashed canvas indicator)")
    for bad_hex in ("#7c3aed", "#f5f3ff", "#8b5cf6"):
        if bad_hex in no_comments.lower():
            errs.append(f"CSS contains banned AI-cliche purple token {bad_hex}")
    if "@media (hover: hover) and (pointer: fine)" not in no_comments:
        errs.append("CSS missing desktop hover isolation @media (hover: hover) and (pointer: fine)")
    if "@media (prefers-reduced-motion: reduce)" not in no_comments:
        errs.append("CSS missing prefers-reduced-motion: reduce support")
    return errs


def check_route_contract(js_sources: Dict[str, str], server_source: str) -> List[str]:
    errs: List[str] = []
    server_routes: Set[str] = set(re.findall(r'path\s*==\s*"(/api/[a-z0-9_/\-]+)"', server_source))
    called_routes: Set[str] = set()
    for src in js_sources.values():
        for m in re.finditer(r'["\'`](/api/[a-z0-9_/\-]+)', src):
            called_routes.add(m.group(1))
    for route in sorted(called_routes - server_routes):
        errs.append(f"Frontend calls {route} which is missing from app/server.py")
    return errs


def check_error_code_contract(backend_sources: Dict[str, str], catalogs_js: str) -> List[str]:
    errs: List[str] = []
    backend_codes: Set[str] = set()
    for src in backend_sources.values():
        backend_codes.update(re.findall(r'"(ERR_[A-Z0-9_]+)"', src))
    mapped_codes: Set[str] = set(re.findall(r"\b(ERR_[A-Z0-9_]+)\s*:", catalogs_js))
    for code in sorted(backend_codes - mapped_codes):
        errs.append(f"Backend error code {code} missing from ERROR_MESSAGES in catalogs.js")
    return errs


def run_static_layers() -> List[str]:
    errs: List[str] = []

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

    py_files = sorted(APP_DIR.rglob("*.py")) + sorted((ROOT / "scripts").glob("*.py"))
    js_files = sorted(JS_DIR.glob("*.js"))
    if not js_files:
        errs.append("No modular JS files found in app/web/js/")

    for pf in sorted(APP_DIR.rglob("*.py")):
        lines = len(pf.read_text(encoding="utf-8").splitlines())
        if lines > 850:
            errs.append(f"Backend module {pf.relative_to(APP_DIR)} has {lines} lines (limit 850)")

    for jf in js_files:
        lines = len(jf.read_text(encoding="utf-8").splitlines())
        if lines > 600:
            errs.append(f"Frontend module js/{jf.name} has {lines} lines (limit 600)")

    for pf in py_files:
        try:
            py_compile.compile(str(pf), doraise=True)
        except py_compile.PyCompileError as exc:
            errs.append(f"Python syntax error in {pf.name}: {exc}")
        if APP_DIR in pf.parents:
            errs.extend(check_python_silent_except(pf.read_text(encoding="utf-8"), str(pf.relative_to(APP_DIR))))

    js_sources: Dict[str, str] = {}
    for jf in js_files:
        src = jf.read_text(encoding="utf-8")
        js_sources[jf.name] = src
        proc = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
        if proc.returncode != 0:
            errs.append(f"JS syntax error in js/{jf.name}: {proc.stderr.strip()}")
        if re.search(r"\.catch\(\s*\(\s*\)\s*=>\s*\{\s*\}\s*\)", src):
            errs.append(f"Silent promise swallow .catch(() => {{}}) found in js/{jf.name}")

    server_src = (APP_DIR / "server.py").read_text(encoding="utf-8")
    errs.extend(check_route_contract(js_sources, server_src))
    backend_srcs = {str(pf.relative_to(APP_DIR)): pf.read_text(encoding="utf-8") for pf in APP_DIR.rglob("*.py")}
    catalogs_src = (JS_DIR / "catalogs.js").read_text(encoding="utf-8")
    errs.extend(check_error_code_contract(backend_srcs, catalogs_src))

    m_to = re.search(r'"--print-timeout"\s*,\s*"([^"]+)"', server_src)
    if not m_to or not re.match(r"^\d+(?:ms|s|m|h)$", m_to.group(1)):
        errs.append("app/server.py --print-timeout must include Go duration unit (e.g. 180s)")
    if "allow_reuse_address = True" in server_src:
        errs.append("app/server.py must not set allow_reuse_address = True unconditionally on Windows (causes stale server port hijacking)")

    # Packaging portability guard: zero hardcoded host user paths across app/ and scripts/
    host_pat = re.compile("C:" + r"\\\\Users\\\\" + "Lenovo|C:" + r"\\Users\\" + "Lenovo", flags=re.I)
    for pf in sorted(APP_DIR.rglob("*.py")) + sorted((ROOT / "scripts").glob("*.py")):
        src_p = pf.read_text(encoding="utf-8")
        if host_pat.search(src_p):
            errs.append(f"{pf.relative_to(ROOT)} contains hardcoded host user path (must be portable)")

    # Layer 4: Multi-file CSS scan (styles.css + every css/*.css individually AND combined)
    css_files = [WEB_DIR / "styles.css"] + (sorted(CSS_DIR.glob("*.css")) if CSS_DIR.exists() else [])
    css_chunks = []
    for cf in css_files:
        txt = cf.read_text(encoding="utf-8")
        css_chunks.append(txt)
        no_c = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
        if "@layer" not in no_c:
            errs.append(f"{cf.name} missing explicit @layer wrapper")
    errs.extend(check_css_static("\n".join(css_chunks)))
    if "#7c3aed" in catalogs_src.lower():
        errs.append("catalogs.js still contains banned AI-cliche purple #7c3aed")

    # Zero native <select> in index.html (ignoring HTML comments)
    html_src = re.sub(r"<!--.*?-->", "", (WEB_DIR / "index.html").read_text(encoding="utf-8"), flags=re.S)
    if re.search(r"<select\b", html_src, flags=re.I):
        errs.append("index.html contains raw native <select> (must use custom ui-dropdown)")

    # Offline v5.5+ prompt budget & single-profile isolation sweep (9 branches x 4 profiles + raw JSON sizes)
    from prompt_orchestrator import run_offline_prompt_audit
    p_audit = run_offline_prompt_audit()
    if not p_audit.get("ok"):
        for fail in (p_audit.get("failures") or [])[:12]:
            errs.append(f"Offline prompt budget audit failed: {fail}")

    # Hard gate config tightening check: bordered container nesting depth must stay <= 1
    gate_cfg_path = APP_DIR / "gate_config.json"
    try:
        gcfg = json.loads(gate_cfg_path.read_text(encoding="utf-8"))
        max_nest = int(((gcfg.get("structural") or {}).get("maxBorderedContainerNestingDepth", 99)))
        if max_nest > 1:
            errs.append(f"app/gate_config.json structural.maxBorderedContainerNestingDepth={max_nest} must be <= 1")
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        errs.append(f"Failed to validate app/gate_config.json: {exc}")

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
    if DEFAULT_FIXTURE is not None and DEFAULT_FIXTURE.exists():
        shutil.copytree(DEFAULT_FIXTURE / "editable", proj / "editable")
        (proj / "drafts").mkdir(parents=True, exist_ok=True)
    else:
        (proj / "editable").mkdir(parents=True, exist_ok=True)
        (proj / "drafts").mkdir(parents=True, exist_ok=True)
        sample_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540">'
            '<g id="plate_1"><rect x="40" y="40" width="820" height="460" rx="8" fill="#f8fafc" stroke="#64748b"/></g>'
            '<g id="node_1"><rect x="90" y="120" width="180" height="90" rx="6" fill="#eef2f7" stroke="#24496e"/>'
            '<text x="180" y="170" font-size="16" text-anchor="middle" fill="#1c2026">样本感知模块</text></g>'
            '<g id="node_2"><rect x="420" y="120" width="180" height="90" rx="6" fill="#eef5f3" stroke="#2d7268"/>'
            '<text x="510" y="170" font-size="16" text-anchor="middle" fill="#1c2026">协同推理输出</text></g>'
            '<g id="conn_1"><line x1="274" y1="165" x2="416" y2="165" stroke="#24496e" stroke-width="2"/></g>'
            '<g id="foot_1"><rect x="90" y="300" width="510" height="96" rx="6" fill="#ffffff" stroke="#64748b"/>'
            '<text x="345" y="354" font-size="15" text-anchor="middle" fill="#1c2026">矢量出版校验单元 (W/m²)</text></g>'
            '</svg>'
        )
        (proj / "editable" / "fig1_sample.svg").write_text(sample_svg, encoding="utf-8")
    return proj


def run_security_and_runtime_layers(run_browser: bool, screenshots_dir: pathlib.Path | None) -> Tuple[List[str], Dict[str, object]]:
    from mobile_pairing import MobilePairingManager, render_qr_svg
    from storage_guard import atomic_write_json, is_loopback_address, validate_safe_path

    errs: List[str] = []
    metrics: Dict[str, object] = {}

    pm = MobilePairingManager()
    pinfo = pm.info("http://192.168.1.88:8788")
    if "<svg" not in pinfo["qrSvg"] or len(pinfo["pairPin"]) != 6:
        errs.append("MobilePairingManager failed to generate QR SVG or 6-digit PIN")
    ok_bad, code_bad, _ = pm.claim(pin="000000", client_ip="10.0.0.9")
    if ok_bad or code_bad != "ERR_PAIR_INVALID":
        errs.append(f"Pairing accepted invalid PIN: {ok_bad} {code_bad}")
    for _ in range(MobilePairingManager.MAX_FAILS):
        pm.claim(pin="999999", client_ip="10.0.0.9")
    ok_lock, code_lock, _ = pm.claim(pin=pinfo["pairPin"], client_ip="10.0.0.9")
    if ok_lock or code_lock != "ERR_PAIR_LOCKED":
        errs.append(f"Pairing rate-limit failed: {ok_lock} {code_lock}")
    ok_good, _, sid = pm.claim(pin=pinfo["pairPin"], client_ip="10.0.0.10")
    if not ok_good or not pm.is_valid_session(sid):
        errs.append("Pairing failed to mint valid session")
    pm.rotate(clear_sessions=True)
    if pm.is_valid_session(sid):
        errs.append("Pairing rotate failed to invalidate old session")
    if "<rect" not in render_qr_svg("http://192.168.1.88:8788/?pair=TestToken"):
        errs.append("render_qr_svg returned empty QR markup")

    for bp in (".env", "C:\\project\\.env.local", "C:\\repo\\.git\\config", "C:\\tmp\\..\\secret.png", "C:\\tmp\\CON.png", "C:\\tmp\\photo.png:$DATA", "C:\\tmp\\cert.pem"):
        ok, code, _ = validate_safe_path(bp)
        if ok or code != "ERR_PATH_BLOCKED":
            errs.append(f"Path hard wall failed to block {bp}")
    if not is_loopback_address("127.0.0.1") or is_loopback_address("192.168.1.50"):
        errs.append("is_loopback_address returned wrong decision")

    with tempfile.TemporaryDirectory(prefix="sfs_preflight_", ignore_cleanup_errors=True) as td:
        tmp_root = pathlib.Path(td)
        iso_mem = tmp_root / "iso_memory"
        iso_mem.mkdir()
        iso_proj = _prepare_isolated_fixture(tmp_root)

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
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env,
        )
        try:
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

            # Host, Origin, Loopback, JS & CSS path traversal guards
            st_h, body_h = _http_req(f"{srv_url}/api/health", headers={"Host": "evil.attacker.com:8788"})
            if st_h != 403 or body_h.get("code") != "ERR_INVALID_HOST":
                errs.append(f"Foreign Host not blocked: {st_h}")
            st_o, body_o = _http_req(f"{srv_url}/api/ai/cancel", payload={}, headers={"Origin": "https://evil.example"})
            if st_o != 403 or body_o.get("code") != "ERR_INVALID_ORIGIN":
                errs.append(f"Cross-origin POST not blocked: {st_o}")
            for sensitive in ("/api/ai/run", "/api/ai/cancel", "/api/open-folder", "/api/project/open", "/api/mobile/lan", "/api/ai/mcp-register"):
                st_lb, body_lb = _http_req(f"{srv_url}{sensitive}", payload={"instruction": "test", "dir": str(iso_proj), "path": str(iso_proj), "enabled": True}, headers={"X-Forwarded-For": "192.168.1.99"})
                if st_lb != 403 or body_lb.get("code") != "ERR_NON_LOOPBACK":
                    errs.append(f"Loopback guard missed {sensitive}")
            for trav in ("/js/..%2Fserver.py", "/css/..%2Fserver.py"):
                st_t, body_t = _http_req(f"{srv_url}{trav}")
                if st_t != 400 or body_t.get("code") != "ERR_PATH_BLOCKED":
                    errs.append(f"Static traversal not blocked on {trav}")

            # Regression guard for P0: GET /api/figures/new must return 404, never 500
            st_gf, _ = _http_req(f"{srv_url}/api/figures/new")
            if st_gf != 404:
                errs.append(f"GET /api/figures/new expected 404, got {st_gf}")

            # Verify /css/tokens.css serves cleanly
            with urllib.request.urlopen(f"{srv_url}/css/tokens.css", timeout=10) as css_resp:
                if css_resp.status != 200 or b"@layer tokens" not in css_resp.read():
                    errs.append("/css/tokens.css failed to serve valid layered tokens")

            # PWA & Bootstrap
            st_b, boot = _http_req(f"{srv_url}/api/bootstrap")
            if st_b != 200 or boot.get("lanMode") is not False or boot.get("lanUrl") != "":
                errs.append("Loopback bootstrap leaked LAN URL")
            fig_id = boot["activeFigId"]

            # AI Config (Model/Effort/Session) persistence & CLI flag verification
            from agy_bridge import AgyBridge
            st_cfg0, cfg0 = _http_req(f"{srv_url}/api/ai/config?fig={fig_id}")
            if st_cfg0 != 200 or not cfg0.get("ok") or not cfg0.get("models"):
                errs.append(f"GET /api/ai/config failed: {st_cfg0} {cfg0}")
            st_cfg_bad, _ = _http_req(f"{srv_url}/api/ai/config", payload={"figId": fig_id, "effort": "invalid_level"})
            if st_cfg_bad != 400:
                errs.append(f"POST /api/ai/config accepted invalid effort: {st_cfg_bad}")
            st_cfg1, cfg1 = _http_req(f"{srv_url}/api/ai/config", payload={"figId": fig_id, "model": "claude-opus-5-5-high", "effort": "high"})
            if st_cfg1 != 200 or cfg1.get("model") != "claude-opus-5-5" or cfg1.get("effort") != "high":
                errs.append(f"POST /api/ai/config did not normalize/persist model family + effort: {cfg1}")
            st_cfg2, cfg2 = _http_req(f"{srv_url}/api/ai/config", payload={"figId": fig_id, "model": "gemini-4-neon-xhigh", "effort": "xhigh"})
            if st_cfg2 != 200 or cfg2.get("model") != "gemini-4-neon" or cfg2.get("effort") != "xhigh":
                errs.append(f"POST /api/ai/config did not normalize gemini tier suffix: {cfg2}")
            st_cfg_rst, cfg_rst = _http_req(f"{srv_url}/api/ai/config", payload={"figId": fig_id, "model": "", "effort": "", "resetSessionFigId": fig_id})
            if st_cfg_rst != 200 or cfg_rst.get("model") != "" or cfg_rst.get("effort") != "" or cfg_rst.get("sessionId") != "":
                errs.append(f"POST /api/ai/config reset failed: {cfg_rst}")
            old_mem_env = os.environ.get("SCIFIGURE_MEMORY_DIR")
            os.environ["SCIFIGURE_MEMORY_DIR"] = str(iso_mem)
            try:
                br = AgyBridge("agy")
                br.apply_post(iso_proj, fig_id, {"model": "gemini-4-neon-xhigh", "effort": "xhigh"})
                br.set_session(iso_proj, fig_id, "conv-test-123456")
                cmd_t, m_t, e_t = br.build_command("test", APP_DIR, iso_proj, fig_id)
                if "--model" not in cmd_t or "gemini-4-neon-xhigh" not in cmd_t or "--effort" not in cmd_t or "xhigh" not in cmd_t or "-r" not in cmd_t or "conv-test-123456" not in cmd_t or m_t != "gemini-4-neon-xhigh" or e_t != "xhigh":
                    errs.append(f"AgyBridge.build_command missing expected flags: {cmd_t}")
                br.apply_post(iso_proj, fig_id, {"model": "", "effort": "", "resetSessionFigId": fig_id})
            finally:
                if old_mem_env is None:
                    os.environ.pop("SCIFIGURE_MEMORY_DIR", None)
                else:
                    os.environ["SCIFIGURE_MEMORY_DIR"] = old_mem_env

            # AI Preview, Math, Chart, Quick Fix, Fast PNG, Swap Path Wall, MCP
            st_p, prev = _http_req(f"{srv_url}/api/ai/preview", payload={"figId": fig_id, "instruction": "对齐三张卡片", "selectedIds": []})
            if st_p != 200 or "对齐三张卡片" not in prev.get("prompt", "") or prev.get("preflight", {}).get("ok") is not True:
                errs.append(f"/api/ai/preview failed or preflight not ok: status={st_p} preflight={prev.get('preflight')}")
            st_mat, math_mat = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"Y = \begin{pmatrix} a & b \\ c & d \end{pmatrix}\begin{pmatrix} x \\ y \end{pmatrix} + L_{\text{总}}", "color": "#0f172a", "fontSize": 16})
            if st_mat != 200 or "<svg" in math_mat.get("innerGroup", ""):
                errs.append(f"Multi-matrix + CJK math render failed: {st_mat} {math_mat}")
            st_alg, math_alg = _http_req(f"{srv_url}/api/math/render", payload={"latex": r"\begin{aligned} y_1 &= a x + b \\ y_2 &= c x + d \end{aligned}", "color": "#0f172a", "fontSize": 15})
            if st_alg != 200 or "<svg" in math_alg.get("innerGroup", ""):
                errs.append("Aligned multi-line math render failed")
            st_ch, ch_ok = _http_req(f"{srv_url}/api/chart/render", payload={"chartType": "scatter", "title": "相关性", "palette": "okabe_ito", "csvData": "x,y,g\n1,2,A\n2,3.9,A\n3,6.1,A\n1.5,1.2,B\n2.5,2.4,B"})
            if st_ch != 200 or "<svg" in ch_ok.get("innerGroup", ""):
                errs.append("Chart render failed")
            # Anti-fake-significance gate: bare summary mean/SD without n or p must NOT fabricate '***'
            st_bar, bar_ok = _http_req(f"{srv_url}/api/chart/render", payload={"chartType": "bar_err", "showSig": True, "csvData": "组别,均值,误差\n对照组,10.0,5.0\n实验组,10.1,5.0"})
            if st_bar != 200 or not any("统计真实性" in w for w in (bar_ok.get("warnings") or [])):
                errs.append(f"Bar chart failed anti-fake-significance guard: {bar_ok.get('warnings')}")
            # Optimistic concurrency CAS conflict gate on POST /api/scene
            st_sc1, sc1 = _http_req(f"{srv_url}/api/scene", payload={"figId": fig_id, "scene": boot["scenes"][fig_id], "bump": True})
            st_cas, cas_res = _http_req(f"{srv_url}/api/scene", payload={"figId": fig_id, "scene": boot["scenes"][fig_id], "bump": True, "baseVersion": 1})
            if st_sc1 != 200 or st_cas != 409 or cas_res.get("code") != "ERR_VERSION_CONFLICT":
                errs.append(f"Scene optimistic version CAS guard failed: {st_sc1} {st_cas} {cas_res.get('code')}")
            # Original SVG save-back with automatic .bak backup
            clean_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" width="900" height="540"><rect x="20" y="20" width="120" height="60" fill="#eef2f7"/></svg>'
            st_sb, sb_res = _http_req(f"{srv_url}/api/figures/save-back", payload={"figId": fig_id, "svg": clean_svg})
            if st_sb != 200 or not sb_res.get("backupPath") or not pathlib.Path(sb_res["backupPath"]).is_file():
                errs.append(f"Original SVG save-back failed to create .bak backup: {st_sb} {sb_res}")
            # Restore original sample SVG from backup so browser probes run on clean multi-block figure
            shutil.copy2(sb_res["backupPath"], sb_res["svgPath"])
            # Pure-vector PDF export check
            st_pdf, pdf_res = _http_req(f"{srv_url}/api/export/pdf", payload={"figId": fig_id, "svg": clean_svg})
            if st_pdf != 200 or not pdf_res.get("pdfPath") or not pathlib.Path(pdf_res["pdfPath"]).read_bytes().startswith(b"%PDF-"):
                errs.append(f"Pure-vector PDF export failed: {st_pdf} {pdf_res}")
            st_q, q_res = _http_req(f"{srv_url}/api/ai/quick", payload={"figId": fig_id, "action": "fix_halo", "selectedIds": []})
            if st_q != 200 or not q_res.get("ok"):
                errs.append("/api/ai/quick failed")
            st_sw, sw_res = _http_req(f"{srv_url}/api/ops", payload={"figId": fig_id, "actor": "ai", "ops": [{"op": "swap_asset", "id": "fake", "asset_path": "C:\\project\\.env"}]})
            if (sw_res.get("results") or [{}])[0].get("code") != "ERR_PATH_BLOCKED":
                errs.append("swap_asset failed to block .env")
            # Strict allowed_roots hard wall: real PNG outside project/app/memory roots must be blocked
            outside_png = tmp_root / "outside_root_secret.png"
            outside_png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82")
            _, out_add = _http_req(f"{srv_url}/api/ops", payload={"figId": fig_id, "actor": "ai", "ops": [{"op": "add_image", "path": str(outside_png)}]})
            _, out_sw = _http_req(f"{srv_url}/api/ops", payload={"figId": fig_id, "actor": "ai", "ops": [{"op": "swap_asset", "id": "fake", "asset_path": str(outside_png)}]})
            if (out_add.get("results") or [{}])[0].get("code") != "ERR_PATH_BLOCKED" or (out_sw.get("results") or [{}])[0].get("code") != "ERR_PATH_BLOCKED":
                errs.append(f"allowed_roots asset wall failed on outside PNG: add={out_add} swap={out_sw}")
            # Template lazy-summary (?summary=1) & on-demand full item (/api/templates/item) contract
            st_ts, ts_res = _http_req(f"{srv_url}/api/templates", payload={
                "name": "预检懒加载模板", "category": "custom", "width": 900, "height": 540,
                "items": [{"id": "t_1", "addType": "shape", "shapeType": "rect", "x": 20, "y": 20, "w": 120, "h": 60}],
            })
            tid_t = (ts_res.get("template") or {}).get("id", "")
            if st_ts != 200 or not tid_t:
                errs.append(f"POST /api/templates failed: {st_ts} {ts_res}")
            else:
                st_ls, ls_res = _http_req(f"{srv_url}/api/templates?summary=1")
                hit_sum = next((x for x in (ls_res.get("templates") or []) if x.get("id") == tid_t), None)
                if st_ls != 200 or not hit_sum or not hit_sum.get("summaryOnly") or "items" in hit_sum or hit_sum.get("itemCount") != 1:
                    errs.append(f"GET /api/templates?summary=1 contract failed: {hit_sum}")
                st_ti, ti_res = _http_req(f"{srv_url}/api/templates/item?id={tid_t}")
                if st_ti != 200 or len(((ti_res.get("template") or {}).get("items")) or []) != 1:
                    errs.append(f"GET /api/templates/item hydration failed: {st_ti} {ti_res}")
                _http_req(f"{srv_url}/api/templates/delete", payload={"id": tid_t})
            st_xss, xss_res = _http_req(f"{srv_url}/api/ops", payload={"figId": fig_id, "actor": "ai", "ops": [{"op": "add_raw_svg", "svg_markup": '<g onload="alert(1)"><rect width="10" height="10"/></g>'}]})
            if (xss_res.get("results") or [{}])[0].get("ok") is not False:
                errs.append("add_raw_svg failed to block inline onload XSS")

            mcp_env = dict(env)
            mcp_env["SCI_STUDIO_URL"] = srv_url
            mcp_reqs = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "canvas_inspect", "arguments": {"fig_id": fig_id}}}),
            ]) + "\n"
            mcp_proc = subprocess.run([sys.executable, str(APP_DIR / "mcp_server.py")], input=mcp_reqs, capture_output=True, text=True, encoding="utf-8", env=mcp_env, timeout=20)
            mcp_lines = [json.loads(ln) for ln in mcp_proc.stdout.splitlines() if ln.strip()]
            mcp_tool_names = {t.get("name") for t in (mcp_lines[1]["result"]["tools"] if len(mcp_lines) >= 2 else [])}
            req_mcp = {"canvas_inspect", "canvas_apply_ops", "canvas_match_prototypes", "canvas_search_refs", "canvas_create_blind", "canvas_render_audit"}
            if len(mcp_lines) < 3 or not req_mcp.issubset(mcp_tool_names):
                errs.append("MCP stdio handshake failed")

            if run_browser:
                from preflight_e2e import run_playwright_probes
                b_errs, b_metrics = run_playwright_probes(srv_url, fig_id, iso_mem, screenshots_dir, _http_req)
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


def run_negative_probes() -> List[str]:
    from storage_guard import validate_safe_path

    errs: List[str] = []
    if not check_python_silent_except("try:\n    x = 1\nexcept Exception:\n    pass\n", "probe.py"):
        errs.append("Negative Probe 1 FAILED: AST gate missed silent except")
    if len(check_css_static(".foo { z-index: 999; display: none !important; background: repeating-conic-gradient(#eee 0% 25%, #fff 0% 50%); }")) < 4:
        errs.append("Negative Probe 2 FAILED: CSS gate missed planted defects")
    if not check_route_contract({"bad.js": 'apiPost("/api/does-not-exist", {});'}, 'if path == "/api/health": pass'):
        errs.append("Negative Probe 3 FAILED: route contract missed dead route")
    ok4, code4, _ = validate_safe_path("C:\\project\\.env")
    if ok4 or code4 != "ERR_PATH_BLOCKED":
        errs.append("Negative Probe 4 FAILED: path hard wall missed .env")
    if not check_error_code_contract({"bad.py": 'return {"code": "ERR_UNMAPPED_PROBE"}'}, "export const ERROR_MESSAGES = { ERR_OK: 'ok' };"):
        errs.append("Negative Probe 5 FAILED: error code contract missed ERR_UNMAPPED_PROBE")

    # Probe 6: QA persona lab self-test (anti-fake-persona & zero-leak card guard)
    qa_audit = ROOT / "qa_persona_lab" / "audit_qa_lab.py"
    if qa_audit.exists():
        pr = subprocess.run([sys.executable, str(qa_audit), "--self-test"], capture_output=True, text=True, encoding="utf-8")
        if pr.returncode != 0:
            errs.append(f"Negative Probe 6 FAILED: qa_persona_lab self-test failed: {pr.stdout} {pr.stderr}")
    else:
        errs.append("Negative Probe 6 FAILED: missing qa_persona_lab/audit_qa_lab.py")

    # Probe 7: SVG AST sanitizer must reject inline event handlers, foreignObject & javascript: URIs
    from svg_sanitizer import sanitize_loaded_svg_fragment, sanitize_svg_markup
    for bad_svg in (
        '<g onmouseover="fetch(\'/api/shutdown\')"><rect width="8" height="8"/></g>',
        '<foreignObject width="50" height="50"><iframe srcdoc="x"></iframe></foreignObject>',
        '<use href="javascript:alert(1)"/>',
    ):
        ok_s, _ = sanitize_svg_markup(bad_svg)
        if ok_s:
            errs.append(f"Negative Probe 7 FAILED: SVG sanitizer allowed unsafe payload {bad_svg[:32]}")
    cleaned_frag = sanitize_loaded_svg_fragment(
        '<g onload="alert(1)"><script>alert(2)</script><foreignObject><div/></foreignObject><use href="javascript:evil()"/><rect width="20" height="10" fill="#1e3a5f"/></g>'
    )
    low_frag = cleaned_frag.lower()
    if any(tok in low_frag for tok in ("onload", "<script", "foreignobject", "javascript:")) or "<rect" not in low_frag:
        errs.append(f"Negative Probe 7b FAILED: sanitize_loaded_svg_fragment leaked unsafe node or dropped valid rect: {cleaned_frag}")

    # Probe 8: Bloated prompt & multi-profile isolation blocked by preflight_check_prompt
    from prompt_orchestrator import preflight_check_prompt
    pf_bloat = preflight_check_prompt(
        [{"id": "bloat_main", "label": "超长规则", "category": "main_rules", "text": "规" * 7000}],
        stage="auto", injected_profiles=["mcm"],
    )
    if pf_bloat.get("ok") is not False or pf_bloat.get("code") != "ERR_PROMPT_OVER_LIMIT" or not pf_bloat.get("offendingSections"):
        errs.append(f"Negative Probe 8a FAILED: preflight_check_prompt missed bloated prompt: {pf_bloat}")
    pf_multi = preflight_check_prompt(
        [{"id": "ok_main", "label": "短规则", "category": "main_rules", "text": "短规则"}],
        stage="auto", injected_profiles=["mcm", "nsfc"],
    )
    if pf_multi.get("ok") is not False or not any(v.get("rule") == "singleStyleProfileIsolation" for v in (pf_multi.get("violations") or [])):
        errs.append(f"Negative Probe 8b FAILED: preflight_check_prompt missed multi-profile leak: {pf_multi}")

    # Probe 9: Hard acceptance gate rejects depth=2 nesting, rawSvgCollisionCount=1, visual warnings, non-fixed crop
    from acceptance_gate import evaluate_acceptance_gate
    g_nest = evaluate_acceptance_gate({"structuralAudit": {"metrics": {"borderedContainerNestingDepth": 2}, "warnings": ["STRUCT_CONTAINER_NESTING(2>1)"]}})
    if g_nest.get("passed") is not False or g_nest.get("code") != "ERR_STRUCTURAL_GATE":
        errs.append(f"Negative Probe 9a FAILED: depth=2 nesting not rejected with ERR_STRUCTURAL_GATE: {g_nest}")
    g_raw = evaluate_acceptance_gate({"rawSvgCollisionCount": 1})
    if g_raw.get("passed") is not False or g_raw.get("code") != "ERR_TEMPLATE_GATE":
        errs.append(f"Negative Probe 9b FAILED: rawSvgCollisionCount=1 not rejected with ERR_TEMPLATE_GATE: {g_raw}")
    g_vis = evaluate_acceptance_gate({"visualFidelityWarnings": ["LOW_COLOR_FIDELITY(colorHistCorr=0.40<0.65)"]})
    if g_vis.get("passed") is not False or g_vis.get("code") != "ERR_VISUAL_FIDELITY_GATE":
        errs.append(f"Negative Probe 9c FAILED: visualFidelityWarnings not rejected with ERR_VISUAL_FIDELITY_GATE: {g_vis}")
    g_crop = evaluate_acceptance_gate({"cropCalibration": {"fixed": False, "source": "cli_adhoc"}}, require_fixed_crop=True)
    if g_crop.get("passed") is not False or g_crop.get("code") != "ERR_NON_FIXED_CROP":
        errs.append(f"Negative Probe 9d FAILED: non-fixed crop not rejected with ERR_NON_FIXED_CROP: {g_crop}")

    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio v4.0 Unified Preflight Gate")
    ap.add_argument("--fast", action="store_true", help="Skip browser E2E layer for fast inner loop")
    ap.add_argument("--negative-probes", action="store_true", help="Run negative probes proving gates catch planted faults")
    ap.add_argument("--screenshots-dir", default="", help="Optional directory to save U1-U14 visual QA screenshots")
    args = ap.parse_args()

    t0 = time.time()
    all_errs: List[str] = []

    print("[1/4] Running static hygiene, AST, contract & multi-file CSS gates...", flush=True)
    s_errs = run_static_layers()
    all_errs.extend(s_errs)
    print(f"      Static gates: {'PASS' if not s_errs else f'FAIL ({len(s_errs)})'}", flush=True)

    print(f"[2/4] Running security, persistence, MCP & {'full Playwright U1-U14' if not args.fast else 'fast'} runtime checks...", flush=True)
    shot_dir = pathlib.Path(args.screenshots_dir) if args.screenshots_dir else None
    r_errs, metrics = run_security_and_runtime_layers(run_browser=not args.fast, screenshots_dir=shot_dir)
    all_errs.extend(r_errs)
    print(f"      Runtime & QA gates: {'PASS' if not r_errs else f'FAIL ({len(r_errs)})'}", flush=True)

    if args.negative_probes:
        print("[3/4] Running 9 negative probes (incl. prompt budget, acceptance gate, SVG sanitizer & QA lab)...", flush=True)
        n_errs = run_negative_probes()
        all_errs.extend(n_errs)
        print(f"      Negative probes: {'PASS (9/9 caught)' if not n_errs else f'FAIL ({len(n_errs)})'}", flush=True)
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
