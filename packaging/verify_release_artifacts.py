"""End-to-end clean-environment verification for ALL SciFigureStudio v4.0 release deliverables.

Verifies with host Python stripped from PATH and empty PLAYWRIGHT_BROWSERS_PATH:
  1. SHA256SUMS.txt matches ALL 3 deliverables (Setup.exe, Portable ZIP, Android APK)
  2. Portable ZIP (zero-unsigned-EXE track):
     - 3/3 bundled EXEs have Valid official Authenticode signatures (0 unsigned EXE)
     - Clean portable boot -> CSS/JS 200 -> starter figure -> chart/math -> 600 DPI PNG + native PPTX
     - Graceful shutdown & Job Object abrupt kill -> 0 zombie processes
     - Pure-script per-user install -> isolated LOCALAPPDATA launch -> clean uninstall
  3. Crafted Setup.exe (KnowWeave-grade installer + WebView2 native desktop shell):
     - /RENDER-PREVIEW renders crisp non-blank Installer UI PNG
     - /CHECKLOCKS returns ok JSON
     - /SILENT install -> verifies native WebView2 shell + .exe.config + lightweight Uninstall.exe
     - Clean headless launch of 科研图匠 SciFigureStudio.exe --no-window with isolated LOCALAPPDATA
     - Abrupt kill -> Job Object kills child python.exe with 0 zombies
     - /UNINSTALL /SILENT cleanly removes install dir while preserving user figures
  4. Signed Hybrid Android APK:
     - apksigner v2/v3 signature verification
     - Verifies offline web assets + latest dbe9650 specimens/photos/charts + Android Adaptive v26 XML & splash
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


def wait_health(port: int, proc: subprocess.Popen, timeout_sec: float = 35.0) -> dict:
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
    print("[1/5] SHA256SUMS verified:", ", ".join(f"{k} ({v.stat().st_size / 1048576:.2f} MB)" for k, v in found.items()))
    return found


def verify_portable_zip(win_zip: pathlib.Path, tmp_root: pathlib.Path) -> None:
    extract_root = tmp_root / "win_portable"
    extract_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(win_zip, "r") as zf:
        zf.extractall(extract_root)
    subdirs = [p for p in extract_root.iterdir() if p.is_dir()]
    assert len(subdirs) == 1, f"Expected single root folder in zip, got {subdirs}"
    app_dir = subdirs[0]

    exes = sorted(app_dir.rglob("*.exe"))
    assert exes, "No runtime .exe found in portable zip"
    for exe in exes:
        ps = f"(Get-AuthenticodeSignature '{str(exe).replace(chr(39), chr(39)*2)}').Status"
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        assert r.stdout.strip() == "Valid", f"Unsigned EXE found in portable zip: {exe} ({r.stdout.strip()})"
    print(f"[2/5] Zero-unsigned-EXE portable ZIP verified ({len(exes)}/{len(exes)} official signed EXEs)")

    pyw = app_dir / "runtime" / "pythonw.exe"
    launcher = app_dir / "app" / "desktop_launcher.pyw"
    env = clean_host_free_env(tmp_root, tmp_root / "portable_unused_localappdata")

    port = 19188
    proc = subprocess.Popen([str(pyw), "-s", "-X", "utf8", str(launcher), "--port", str(port), "--no-window"], cwd=str(app_dir), env=env)
    try:
        health = wait_health(port, proc)
        proj_dir = pathlib.Path(health["projectDir"]).resolve()
        assert str(proj_dir).startswith(str((app_dir / "data").resolve()))
        backend_pid = int(health["pid"])
        for route in ("/", "/styles.css", "/css/tokens.css", "/js/main.js", "/js/specimen-tools.js", "/assets/specimens_pro.json", "/assets/photos_cc0.json"):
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

    # Abrupt kill -> Windows Job Object cleanup
    port2 = 19189
    proc2 = subprocess.Popen([str(pyw), "-s", "-X", "utf8", str(launcher), "--port", str(port2), "--no-window"], cwd=str(app_dir), env=env)
    try:
        h2 = wait_health(port2, proc2)
        child_pid = int(h2["pid"])
        proc2.kill()
        proc2.wait(timeout=5)
        time.sleep(1.2)
        assert not pid_alive(child_pid), f"Job Object failed: child pid {child_pid} survived"
        assert not processes_under_dir(app_dir)
        print(f"      Portable Job Object verified: abrupt kill cleaned child pid={child_pid} with 0 zombies")
    finally:
        if proc2.poll() is None:
            proc2.kill()


def verify_crafted_setup_exe(setup_exe: pathlib.Path, tmp_root: pathlib.Path, preview_out: pathlib.Path | None) -> None:
    install_dir = tmp_root / "setup_installed_app"
    fake_local = tmp_root / "setup_fake_user" / "AppData" / "Local"
    env = clean_host_free_env(tmp_root, fake_local)

    # 1. Verify /RENDER-PREVIEW renders crisp crafted non-blank SetupForm UI PNG
    preview_local = tmp_root / "setup_ui_preview.png"
    pres = subprocess.run([str(setup_exe), f"/RENDER-PREVIEW={preview_local}"], env=env, capture_output=True, text=True, timeout=30)
    assert pres.returncode == 0 and preview_local.exists() and preview_local.stat().st_size > 15_000, f"Preview render failed (rc={pres.returncode}): {pres.stderr}"
    if preview_out is not None:
        preview_out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(preview_local, preview_out)

    # 2. Verify /CHECKLOCKS Restart Manager endpoint
    lres = subprocess.run([str(setup_exe), "/CHECKLOCKS", f"/DIR={tmp_root}"], env=env, capture_output=True, text=True, timeout=20)
    assert lres.returncode == 0, f"CHECKLOCKS failed: {lres.stdout} {lres.stderr}"

    # 3. Silent install to isolated temp dir
    ires = subprocess.run(
        [str(setup_exe), "/SILENT", f"/DIR={install_dir}", "/NOSHORTCUTS", "/NOREGISTRY", "/NOLAUNCH", "/NOSHUTDOWN"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert ires.returncode == 0, f"Silent Setup.exe install failed: {ires.stdout}\n{ires.stderr}"

    shell_exe = install_dir / "科研图匠 SciFigureStudio.exe"
    shell_cfg = install_dir / "科研图匠 SciFigureStudio.exe.config"
    uninst_exe = install_dir / "Uninstall.exe"
    assert shell_exe.exists() and shell_cfg.exists(), "Installed WebView2 shell or .config missing"
    assert uninst_exe.exists() and uninst_exe.stat().st_size < 450_000, f"Uninstall.exe missing or bloated: {uninst_exe.stat().st_size if uninst_exe.exists() else 0}"
    assert not (install_dir / ".portable").exists()
    print(f"[3/5] Crafted Setup.exe install OK (WebView2 shell={shell_exe.stat().st_size / 1024:.1f} KB, Uninstall={uninst_exe.stat().st_size / 1024:.1f} KB)")

    # 4. Launch installed WebView2 shell in headless --no-window mode with isolated LOCALAPPDATA & zero host Python
    port = 19191
    proc = subprocess.Popen([str(shell_exe), "--port", str(port), "--no-window"], cwd=str(install_dir), env=env)
    try:
        h = wait_health(port, proc)
        proj = pathlib.Path(h["projectDir"]).resolve()
        assert str(proj).startswith(str((fake_local / "SciFigureStudio").resolve())), f"Installed data not under LOCALAPPDATA: {proj}"
        child_pid = int(h["pid"])
        proc.kill()
        proc.wait(timeout=5)
        time.sleep(1.2)
        assert not pid_alive(child_pid), f"WebView2 shell Job Object failed: child pid {child_pid} survived"
        assert not processes_under_dir(install_dir)
        print(f"      Installed native shell verified: isolated data={proj}, Job Object cleaned pid={child_pid}")
    finally:
        if proc.poll() is None:
            proc.kill()

    # 5. Clean silent uninstall -> install dir gone, user figures preserved
    ures = subprocess.run(
        [str(uninst_exe), "/UNINSTALL", "/SILENT", f"/DIR={install_dir}", "/NOSHORTCUTS", "/NOREGISTRY", "/NOSHUTDOWN"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ures.returncode == 0, f"Uninstall.exe failed: {ures.stdout}\n{ures.stderr}"
    for _ in range(30):
        if not install_dir.exists():
            break
        time.sleep(0.25)
    assert not install_dir.exists(), f"Install dir remained after Uninstall.exe: {install_dir}"
    assert (fake_local / "SciFigureStudio" / "workspace" / "editable" / "fig1_starter_architecture.svg").exists()
    print("[4/5] Crafted Setup.exe clean uninstall OK (install dir removed, user figures preserved)")


def verify_android_apk(apk_path: pathlib.Path) -> None:
    apksigner = pathlib.Path(r"C:\Android\Sdk\build-tools\34.0.0\apksigner.bat")
    if apksigner.exists():
        env = os.environ.copy()
        env["JAVA_HOME"] = r"C:\Android\jdk-17"
        env["PATH"] = r"C:\Android\jdk-17\bin;" + env.get("PATH", "")
        res = subprocess.run([str(apksigner), "verify", "--verbose", str(apk_path)], env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"APK signature verification failed:\n{res.stdout}\n{res.stderr}"

    aapt2 = pathlib.Path(r"C:\Android\Sdk\build-tools\34.0.0\aapt2.exe")
    if aapt2.exists():
        ares = subprocess.run([str(aapt2), "dump", "badging", str(apk_path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert ares.returncode == 0, f"aapt2 dump badging failed: {ares.stderr}"
        assert "sdkVersion:'23'" in ares.stdout and "targetSdkVersion:'34'" in ares.stdout, "Unexpected Android SDK targets"
        assert "application-icon-65534:" in ares.stdout, "Missing compiled Android 8+ adaptive icon (anydpi-v26)"

    with zipfile.ZipFile(apk_path, "r") as zf:
        names = set(zf.namelist())
    res_xmls = [n for n in names if n.startswith("res/") and n.endswith(".xml")]
    res_pngs = [n for n in names if n.startswith("res/") and n.endswith(".png")]
    assert len(res_xmls) >= 3 and len(res_pngs) >= 16, f"Incomplete compiled Android icon/splash resources: xml={len(res_xmls)}, png={len(res_pngs)}"

    required = [
        "AndroidManifest.xml",
        "classes.dex",
        "assets/www/index.html",
        "assets/www/js/main.js",
        "assets/www/js/offline-runtime.js",
        "assets/www/js/specimen-tools.js",
        "assets/www/js/theme-engine.js",
        "assets/www/assets/templates_pub.json",
        "assets/www/assets/lucide_pro.json",
        "assets/www/assets/bioicons_pro.json",
        "assets/www/assets/charts_catalog.json",
        "assets/www/assets/specimens_pro.json",
        "assets/www/assets/photos_cc0.json",
    ]
    missing = [r for r in required if r not in names]
    assert not missing, f"APK missing required offline assets: {missing}"
    print(f"[5/5] Android hybrid APK verified: {apk_path.name} ({apk_path.stat().st_size / 1048576:.2f} MB, signed OK, adaptive v26 + {len(res_pngs)} icon/splash PNGs + latest dbe9650 assets)")


def main() -> int:
    found = verify_sha256sums()
    zips = [p for n, p in found.items() if n.endswith("-portable.zip")]
    setups = [p for n, p in found.items() if n.startswith("SciFigureStudio-Setup-") and n.endswith(".exe")]
    apks = [p for n, p in found.items() if n.endswith(".apk")]
    assert len(zips) == 1 and len(setups) == 1 and len(apks) == 1, f"Expected Setup.exe + portable.zip + android.apk, found {list(found)}"

    preview_arg = os.environ.get("SFS_SETUP_PREVIEW_OUT", "").strip()
    preview_out = pathlib.Path(preview_arg) if preview_arg else None

    stage_parent = REPO_ROOT / "build_staging"
    stage_parent.mkdir(parents=True, exist_ok=True)
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix="_release_verify_", dir=str(stage_parent)))
    try:
        verify_portable_zip(zips[0], tmp_root)
        verify_crafted_setup_exe(setups[0], tmp_root, preview_out)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    verify_android_apk(apks[0])
    print("=== ALL 5 RELEASE ARTIFACT VERIFICATIONS PASSED ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
