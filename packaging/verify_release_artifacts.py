"""End-to-end clean-environment verification for built Windows release artifacts.

Verifies BOTH deliverables with host Python stripped from PATH and empty PLAYWRIGHT_BROWSERS_PATH:
  1. SHA256SUMS.txt matches dist/*.zip and dist/*.exe
  2. Portable Zip: clean extract -> SciFigureStudio.exe launch -> /api/health, /css/tokens.css,
     starter workspace seeding, chart/math render, 600 DPI PNG export, native PPTX export,
     graceful shutdown -> 0 zombie processes, AND abrupt kill -> Job Object kills child python.exe
  3. Setup.exe: silent install to temp dir -> verifies lightweight Uninstall.exe & no .portable ->
     clean launch with redirected LOCALAPPDATA -> verifies user-data separation ->
     silent uninstall -> verifies install dir cleanly removed while user workspace stays intact.

Never touches live port 8788 or user desktop/registry.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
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
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body[:6000]}") from exc


def http_status(url: str) -> int:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5.0) as resp:
        resp.read()
        return resp.status


def pid_alive(pid: int) -> bool:
    res = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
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


def verify_sha256sums() -> tuple[pathlib.Path, pathlib.Path]:
    sums_file = DIST_DIR / "SHA256SUMS.txt"
    assert sums_file.exists(), f"Missing {sums_file}"
    found = {}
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
    zips = [p for n, p in found.items() if n.endswith("-portable.zip")]
    exes = [p for n, p in found.items() if n.endswith("-Setup.exe")]
    assert len(zips) == 1 and len(exes) == 1, f"Unexpected release files: {list(found)}"
    print(f"[1/4] SHA256SUMS verified: {zips[0].name} ({zips[0].stat().st_size / 1048576:.2f} MB) & {exes[0].name} ({exes[0].stat().st_size / 1048576:.2f} MB)")
    return zips[0], exes[0]


def verify_portable_zip(portable_zip: pathlib.Path, tmp_root: pathlib.Path) -> None:
    extract_root = tmp_root / "portable_extract"
    extract_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(portable_zip, "r") as zf:
        zf.extractall(extract_root)
    subdirs = [p for p in extract_root.iterdir() if p.is_dir()]
    assert len(subdirs) == 1, f"Expected single root folder in zip, got {subdirs}"
    app_dir = subdirs[0]
    exe = app_dir / "SciFigureStudio.exe"
    assert exe.exists(), f"Missing {exe}"
    assert (app_dir / ".portable").exists(), "Missing .portable marker in portable zip"
    assert (app_dir / "README_使用说明.txt").exists(), "Missing README_使用说明.txt"

    env = clean_host_free_env(tmp_root, tmp_root / "portable_unused_localappdata")
    port = 19188
    proc = subprocess.Popen([str(exe), "--port", str(port), "--no-window"], cwd=str(app_dir), env=env)
    try:
        health = wait_health(port, proc)
        proj_dir = pathlib.Path(health["projectDir"]).resolve()
        assert str(proj_dir).startswith(str((app_dir / "data").resolve())), f"Portable mode leaked data outside folder: {proj_dir}"
        backend_pid = int(health["pid"])
        print(f"[2/4] Portable boot OK (v{health['version']}, pid={backend_pid}, data={proj_dir})")

        # Static CSS & JS routes
        for route in ("/", "/styles.css", "/css/tokens.css", "/css/layout.css", "/css/components.css", "/css/modals.css", "/css/mobile.css", "/js/main.js"):
            code = http_status(f"http://127.0.0.1:{port}{route}")
            assert code == 200, f"Route {route} returned {code}"

        # Starter figure + catalog checks
        boot = http_json(f"http://127.0.0.1:{port}/api/bootstrap")
        figs = boot.get("payload", {}).get("figures", [])
        assert any(f.get("fileName") == "fig1_starter_architecture.svg" for f in figs), f"Starter figure missing: {figs}"
        fid = figs[0]["id"]

        # Chart & math offline rendering via bundled numpy/matplotlib
        chart_res = http_json(
            f"http://127.0.0.1:{port}/api/chart/render",
            {
                "chartType": "bar_err",
                "title": "Clean Runtime Test",
                "paletteId": "npg",
                "csvData": "Group,Mean,SD\nBaseline,72.4,2.1\nProposed,91.8,1.4\n",
            },
        )
        assert chart_res.get("ok") and "<svg" in chart_res.get("svg", ""), f"Chart render failed: {chart_res}"

        math_res = http_json(
            f"http://127.0.0.1:{port}/api/math/render",
            {"latex": r"\mathcal{L} = \sum_{i=1}^{N} \|y_i - \hat{y}_i\|_2^2", "fontSize": 18},
        )
        assert math_res.get("ok") and "<svg" in math_res.get("svg", ""), f"Math render failed: {math_res}"

        # 600 DPI PNG + native editable PPTX via vendored exporters & system Edge (with empty PLAYWRIGHT_BROWSERS_PATH!)
        svg_txt = (proj_dir / "editable" / "fig1_starter_architecture.svg").read_text(encoding="utf-8")
        png_res = http_json(f"http://127.0.0.1:{port}/api/export/png", {"figId": fid, "svg": svg_txt}, timeout=90.0)
        assert png_res.get("ok") and pathlib.Path(png_res["pngPath"]).exists() and pathlib.Path(png_res["grayPath"]).exists(), png_res

        pptx_res = http_json(f"http://127.0.0.1:{port}/api/export/pptx", {"figId": fid, "svg": svg_txt}, timeout=90.0)
        assert pptx_res.get("ok") and pathlib.Path(pptx_res["pptxPath"]).exists() and not pptx_res.get("auditErrors"), pptx_res
        print(f"      Exports OK: 600DPI PNG ({png_res['imageCheck']['width']}x{png_res['imageCheck']['height']}) + Native PPTX (0 audit errors)")

        # Graceful shutdown -> zero zombies
        http_json(f"http://127.0.0.1:{port}/api/shutdown", {})
        proc.wait(timeout=10)
        time.sleep(0.5)
        assert not pid_alive(backend_pid), f"Backend pid {backend_pid} survived graceful shutdown!"
        lingering = processes_under_dir(app_dir)
        assert not lingering, f"Lingering processes after graceful shutdown: {lingering}"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    # Abrupt launcher kill -> prove Windows Job Object terminates child python.exe
    port2 = 19189
    proc2 = subprocess.Popen([str(exe), "--port", str(port2), "--no-window"], cwd=str(app_dir), env=env)
    try:
        h2 = wait_health(port2, proc2)
        child_pid = int(h2["pid"])
        assert pid_alive(child_pid)
        proc2.kill()
        proc2.wait(timeout=5)
        time.sleep(1.2)
        assert not pid_alive(child_pid), f"Job Object failed: child python.exe pid {child_pid} became a zombie!"
        lingering2 = processes_under_dir(app_dir)
        assert not lingering2, f"Zombie processes remained after abrupt kill: {lingering2}"
        print(f"      Job Object verified: abrupt kill cleaned child pid={child_pid} with 0 zombies")
    finally:
        if proc2.poll() is None:
            proc2.kill()


def verify_setup_installer(setup_exe: pathlib.Path, tmp_root: pathlib.Path) -> None:
    install_dir = tmp_root / "installed_app"
    fake_local = tmp_root / "fake_user" / "AppData" / "Local"
    env = clean_host_free_env(tmp_root, fake_local)

    res = subprocess.run(
        [str(setup_exe), "--silent", "--dir", str(install_dir), "--no-shortcuts", "--no-registry", "--no-shutdown"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert res.returncode == 0, f"Silent install failed (rc={res.returncode}): {res.stdout}\n{res.stderr}"

    main_exe = install_dir / "SciFigureStudio.exe"
    uninst_exe = install_dir / "Uninstall.exe"
    assert main_exe.exists(), "Installed SciFigureStudio.exe missing"
    assert uninst_exe.exists(), "Installed Uninstall.exe missing"
    assert uninst_exe.stat().st_size < 350_000, f"Uninstall.exe unexpectedly bloated: {uninst_exe.stat().st_size} bytes"
    assert not (install_dir / ".portable").exists(), "Installed mode should NOT contain .portable marker!"
    print(f"[3/4] Silent install OK: {install_dir} (Uninstall.exe={uninst_exe.stat().st_size / 1024:.1f} KB)")

    # Launch installed app with redirected LOCALAPPDATA and zero host Python
    port = 19190
    proc = subprocess.Popen([str(main_exe), "--port", str(port), "--no-window"], cwd=str(install_dir), env=env)
    try:
        health = wait_health(port, proc)
        proj_dir = pathlib.Path(health["projectDir"]).resolve()
        expected_base = (fake_local / "SciFigureStudio").resolve()
        assert str(proj_dir).startswith(str(expected_base)), f"Installed mode did not store data under LOCALAPPDATA: {proj_dir}"
        http_json(f"http://127.0.0.1:{port}/api/shutdown", {})
        proc.wait(timeout=10)
        time.sleep(0.5)
        assert not processes_under_dir(install_dir), "Lingering process after installed app shutdown"
        print(f"      Installed launch OK: user workspace cleanly separated at {proj_dir}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    # Silent uninstall -> install dir completely gone, user workspace preserved!
    ures = subprocess.run(
        [str(uninst_exe), "--uninstall-silent", "--dir", str(install_dir), "--no-shortcuts", "--no-registry", "--no-shutdown"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ures.returncode == 0, f"Silent uninstall failed (rc={ures.returncode}): {ures.stdout}\n{ures.stderr}"
    for _ in range(25):
        if not install_dir.exists():
            break
        time.sleep(0.25)
    assert not install_dir.exists(), f"Install directory still exists after uninstall: {list(install_dir.rglob('*'))[:10]}"
    assert (fake_local / "SciFigureStudio" / "workspace" / "editable" / "fig1_starter_architecture.svg").exists(), \
        "Uninstaller unexpectedly deleted user workspace!"
    print("[4/4] Clean uninstall OK: install folder completely removed; user workspace safely preserved.")


def main() -> int:
    portable_zip, setup_exe = verify_sha256sums()
    stage_parent = REPO_ROOT / "build_staging"
    stage_parent.mkdir(parents=True, exist_ok=True)
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix="_release_verify_", dir=str(stage_parent)))
    try:
        verify_portable_zip(portable_zip, tmp_root)
        verify_setup_installer(setup_exe, tmp_root)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
    print("=== ALL RELEASE ARTIFACT VERIFICATIONS PASSED ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
