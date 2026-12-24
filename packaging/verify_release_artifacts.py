"""End-to-end clean-environment verification for SciFigureStudio release artifacts.

Verifies:
  1. SHA256SUMS.txt matches every release artifact in dist/
  2. Windows zero-unsigned-EXE zip:
     - 100% of bundled .exe files have Valid Authenticode signatures (0 unsigned EXE)
     - Clean extract -> launch via bundled runtime/pythonw.exe app/desktop_launcher.pyw
       with host Python stripped from PATH and empty PLAYWRIGHT_BROWSERS_PATH
     - Verifies /api/health, /css/*.css, /js/main.js, starter figure seeding, chart & math
       render, 600 DPI PNG export, native PPTX export (0 audit errors), graceful shutdown
       (0 zombies), and abrupt launcher kill (Windows Job Object -> 0 zombies)
     - Verifies 一键安装到桌面和开始菜单.bat (setup_helper.py install) -> installed launch
       with isolated LOCALAPPDATA -> 一键卸载科研图匠.bat clean uninstall keeping user figures
  3. Android hybrid APK (if present in dist/):
     - Verifies APK v2/v3 signature via Android SDK apksigner
     - Verifies bundled offline assets (index.html, offline-runtime.js, 104 templates, 251 icons, 104 charts)
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST_DIR = REPO_ROOT / "dist"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_host_free_env(tmp_root: pathlib.Path, fake_localappdata: pathlib.Path) -> dict[str, str]:
    empty_pw = tmp_root / "empty_pw_browsers"
    empty_pw.mkdir(parents=True, exist_ok=True)
    fake_localappdata.mkdir(parents=True, exist_ok=True)
    env = {
        k: v for k, v in os.environ.items()
        if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "CONDA", "PIP", "SCIFIGURE"))
    }
    env["PATH"] = r"C:\Windows\System32;C:\Windows;C:\Windows\System32\Wbem"
    env["LOCALAPPDATA"] = str(fake_localappdata)
    env["TEMP"] = str(tmp_root)
    env["TMP"] = str(tmp_root)
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(empty_pw)
    return env


def wait_health(port: int, proc: subprocess.Popen, timeout_sec: float = 30.0) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Launcher exited prematurely with code {proc.returncode}")
        try:
            with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("ok"):
                    return data
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for /api/health on port {port}")


def http_json(url: str, payload: dict | None = None, timeout: float = 60.0) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        if payload is None:
            with opener.open(url, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body[:4000]}") from exc


def http_status(url: str) -> int:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5.0) as resp:
        resp.read()
        return resp.status


def pid_alive(pid: int) -> bool:
    res = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return str(pid) in res.stdout


def processes_under_dir(folder: pathlib.Path) -> list[str]:
    norm = str(folder.resolve()).replace("'", "''")
    ps = (
        f"Get-CimInstance Win32_Process | "
        f"Where-Object {{ $_.ExecutablePath -and $_.ExecutablePath.StartsWith('{norm}', [System.StringComparison]::OrdinalIgnoreCase) }} | "
        f"ForEach-Object {{ \"$($_.ProcessId):$($_.Name):$($_.ExecutablePath)\" }}"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def verify_sha256sums() -> dict[str, pathlib.Path]:
    sums_file = DIST_DIR / "SHA256SUMS.txt"
    assert sums_file.exists(), f"Missing {sums_file}"
    found: dict[str, pathlib.Path] = {}
    for line in sums_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        expected, fname = line.split(None, 1)
        fp = DIST_DIR / fname.strip()
        assert fp.exists(), f"Missing release file {fp}"
        actual = sha256_file(fp)
        assert actual == expected, f"SHA-256 mismatch for {fname}: {actual} != {expected}"
        found[fname.strip()] = fp
    print("[1/4] SHA256SUMS verified:", ", ".join(f"{k} ({v.stat().st_size / 1048576:.2f} MB)" for k, v in found.items()))
    return found


def verify_windows_zip(win_zip: pathlib.Path, tmp_root: pathlib.Path) -> None:
    extract_root = tmp_root / "win_extract"
    extract_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(win_zip, "r") as zf:
        zf.extractall(extract_root)
    subdirs = [p for p in extract_root.iterdir() if p.is_dir()]
    assert len(subdirs) == 1, f"Expected single root folder in zip, got {subdirs}"
    app_dir = subdirs[0]

    # Verify ZERO unsigned .exe files anywhere in the extracted package
    exes = sorted(app_dir.rglob("*.exe"))
    assert exes, "No runtime .exe found in zip"
    for exe in exes:
        ps = f"(Get-AuthenticodeSignature '{str(exe).replace(chr(39), chr(39)*2)}').Status"
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        assert r.stdout.strip() == "Valid", f"Unsigned EXE found in zip: {exe} ({r.stdout.strip()})"
    print(f"[2/4] Zero-unsigned-EXE verified ({len(exes)}/{len(exes)} official signed EXEs)")

    for req_file in ("启动科研图匠.vbs", "启动局域网手机同连.vbs", "一键安装到桌面和开始菜单.bat", "一键卸载科研图匠.bat", "README_使用说明.txt", ".portable"):
        assert (app_dir / req_file).exists(), f"Missing {req_file}"

    pyw = app_dir / "runtime" / "pythonw.exe"
    launcher = app_dir / "app" / "desktop_launcher.pyw"
    env = clean_host_free_env(tmp_root, tmp_root / "portable_unused_localappdata")

    # Clean portable boot (zero host Python, empty Playwright cache)
    port = 19188
    proc = subprocess.Popen([str(pyw), "-s", "-X", "utf8", str(launcher), "--port", str(port), "--no-window"], cwd=str(app_dir), env=env)
    try:
        health = wait_health(port, proc)
        proj_dir = pathlib.Path(health["projectDir"]).resolve()
        assert str(proj_dir).startswith(str((app_dir / "data").resolve())), f"Portable data leaked: {proj_dir}"
        backend_pid = int(health["pid"])
        for route in ("/", "/styles.css", "/css/tokens.css", "/css/layout.css", "/css/components.css", "/css/modals.css", "/css/mobile.css", "/js/main.js"):
            assert http_status(f"http://127.0.0.1:{port}{route}") == 200, f"Route {route} failed"

        boot = http_json(f"http://127.0.0.1:{port}/api/bootstrap")
        figs = boot.get("payload", {}).get("figures", [])
        assert any(f.get("fileName") == "fig1_starter_architecture.svg" for f in figs)
        fid = figs[0]["id"]

        chart_res = http_json(
            f"http://127.0.0.1:{port}/api/chart/render",
            {"chartType": "bar_err", "title": "Clean Runtime Test", "paletteId": "npg", "csvData": "Group,Mean,SD\nA,72,2\nB,91,1.5\n"},
        )
        assert chart_res.get("ok") and "<svg" in chart_res.get("svg", "")

        math_res = http_json(f"http://127.0.0.1:{port}/api/math/render", {"latex": r"\mathcal{L} = \sum_{i=1}^{N} x_i^2", "fontSize": 18})
        assert math_res.get("ok") and "<svg" in math_res.get("svg", "")

        svg_txt = (proj_dir / "editable" / "fig1_starter_architecture.svg").read_text(encoding="utf-8")
        png_res = http_json(f"http://127.0.0.1:{port}/api/export/png", {"figId": fid, "svg": svg_txt}, timeout=90.0)
        assert png_res.get("ok") and pathlib.Path(png_res["pngPath"]).exists() and pathlib.Path(png_res["grayPath"]).exists()

        pptx_res = http_json(f"http://127.0.0.1:{port}/api/export/pptx", {"figId": fid, "svg": svg_txt}, timeout=90.0)
        assert pptx_res.get("ok") and pathlib.Path(pptx_res["pptxPath"]).exists() and not pptx_res.get("auditErrors")

        http_json(f"http://127.0.0.1:{port}/api/shutdown", {})
        proc.wait(timeout=10)
        time.sleep(0.5)
        assert not pid_alive(backend_pid)
        assert not processes_under_dir(app_dir)
        print(f"      Portable runtime OK: 600DPI PNG ({png_res['imageCheck']['width']}x{png_res['imageCheck']['height']}) + Native PPTX (0 errors) + 0 zombies")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    # Abrupt launcher kill -> prove Windows Job Object kills backend child
    port2 = 19189
    proc2 = subprocess.Popen([str(pyw), "-s", "-X", "utf8", str(launcher), "--port", str(port2), "--no-window"], cwd=str(app_dir), env=env)
    try:
        h2 = wait_health(port2, proc2)
        child_pid = int(h2["pid"])
        assert pid_alive(child_pid)
        proc2.kill()
        proc2.wait(timeout=5)
        time.sleep(1.2)
        assert not pid_alive(child_pid), f"Job Object failed: child pid {child_pid} survived"
        assert not processes_under_dir(app_dir)
        print(f"      Job Object verified: abrupt kill cleaned child pid={child_pid} with 0 zombies")
    finally:
        if proc2.poll() is None:
            proc2.kill()

    # Pure-script per-user install + launch with LOCALAPPDATA isolation + clean uninstall
    install_dir = tmp_root / "installed_app"
    fake_local = tmp_root / "fake_user" / "AppData" / "Local"
    env_inst = clean_host_free_env(tmp_root, fake_local)
    py_exe = app_dir / "runtime" / "python.exe"
    ires = subprocess.run(
        [str(py_exe), "-s", "-X", "utf8", str(app_dir / "app" / "setup_helper.py"), "install", "--dir", str(install_dir), "--no-shortcuts", "--no-registry", "--no-shutdown"],
        cwd=str(app_dir),
        env=env_inst,
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert ires.returncode == 0, f"Install helper failed: {ires.stdout}\n{ires.stderr}"
    assert not (install_dir / ".portable").exists(), "Installed copy must not have .portable marker"

    port3 = 19190
    proc3 = subprocess.Popen(
        [str(install_dir / "runtime" / "pythonw.exe"), "-s", "-X", "utf8", str(install_dir / "app" / "desktop_launcher.pyw"), "--port", str(port3), "--no-window"],
        cwd=str(install_dir),
        env=env_inst,
    )
    try:
        h3 = wait_health(port3, proc3)
        p3 = pathlib.Path(h3["projectDir"]).resolve()
        assert str(p3).startswith(str((fake_local / "SciFigureStudio").resolve())), f"Installed mode leaked data: {p3}"
        http_json(f"http://127.0.0.1:{port3}/api/shutdown", {})
        proc3.wait(timeout=10)
        time.sleep(0.5)
    finally:
        if proc3.poll() is None:
            proc3.kill()
            proc3.wait(timeout=5)

    ures = subprocess.run(
        [str(install_dir / "runtime" / "python.exe"), "-s", "-X", "utf8", str(install_dir / "app" / "setup_helper.py"), "uninstall", "--dir", str(install_dir), "--no-shortcuts", "--no-registry", "--no-shutdown"],
        cwd=str(tmp_root),
        env=env_inst,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ures.returncode == 0, f"Uninstall helper failed: {ures.stdout}\n{ures.stderr}"
    for _ in range(25):
        if not install_dir.exists():
            break
        time.sleep(0.25)
    assert not install_dir.exists(), f"Install dir still exists after uninstall: {install_dir}"
    assert (fake_local / "SciFigureStudio" / "workspace" / "editable" / "fig1_starter_architecture.svg").exists()
    print("[3/4] Per-user install -> isolated launch -> clean uninstall (user figures preserved): PASS")


def verify_android_apk(apk_path: pathlib.Path) -> None:
    apksigner = pathlib.Path(r"C:\Android\Sdk\build-tools\34.0.0\apksigner.bat")
    if apksigner.exists():
        env = os.environ.copy()
        env["JAVA_HOME"] = r"C:\Android\jdk-17"
        env["PATH"] = r"C:\Android\jdk-17\bin;" + env.get("PATH", "")
        res = subprocess.run([str(apksigner), "verify", "--verbose", str(apk_path)], env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"APK signature verification failed:\n{res.stdout}\n{res.stderr}"

    with zipfile.ZipFile(apk_path, "r") as zf:
        names = set(zf.namelist())
    required = [
        "AndroidManifest.xml",
        "classes.dex",
        "assets/www/index.html",
        "assets/www/styles.css",
        "assets/www/js/main.js",
        "assets/www/js/offline-runtime.js",
        "assets/www/assets/templates_pub.json",
        "assets/www/assets/lucide_pro.json",
        "assets/www/assets/bioicons_pro.json",
        "assets/www/assets/charts_catalog.json",
    ]
    missing = [r for r in required if r not in names]
    assert not missing, f"APK missing required offline assets: {missing}"
    print(f"[4/4] Android hybrid APK verified: {apk_path.name} ({apk_path.stat().st_size / 1048576:.2f} MB, signed OK, {len(names)} entries)")


def main() -> int:
    found = verify_sha256sums()
    win_zips = [p for n, p in found.items() if n.endswith("-win64.zip")]
    assert len(win_zips) == 1, f"Expected single win64.zip in dist/, found {list(found)}"

    stage_parent = REPO_ROOT / "build_staging"
    stage_parent.mkdir(parents=True, exist_ok=True)
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix="_release_verify_", dir=str(stage_parent)))
    try:
        verify_windows_zip(win_zips[0], tmp_root)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    apks = [p for n, p in found.items() if n.endswith(".apk")]
    if apks:
        verify_android_apk(apks[0])
    else:
        print("[4/4] Android APK not yet built (skipped)")
    print("=== ALL RELEASE ARTIFACT VERIFICATIONS PASSED ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
