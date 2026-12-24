"""Reproducible offline-first signed Android APK builder for SciFigureStudio.

Syncs app/web/ into mobile/android/app/src/main/assets/www/, generates mipmap icons from
app/web/icon-512.png, creates a local release signing keystore if absent, runs Gradle
assembleRelease (100% offline with zero Maven dependencies), verifies APK signature via
apksigner, and publishes dist/SciFigureStudio-v<VERSION>-android.apk + SHA256SUMS.txt.
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import time

from PIL import Image

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_SRC = REPO_ROOT / "app" / "web"
ANDROID_DIR = REPO_ROOT / "mobile" / "android"
ASSETS_WWW = ANDROID_DIR / "app" / "src" / "main" / "assets" / "www"
RES_DIR = ANDROID_DIR / "app" / "src" / "main" / "res"
DIST_DIR = REPO_ROOT / "dist"

def resolve_jdk17() -> pathlib.Path:
    for cand in (
        pathlib.Path(os.environ.get("SCIFIGURE_JDK17", "")),
        pathlib.Path(r"C:\Android\jdk-17"),
        pathlib.Path(os.environ.get("JAVA_HOME", "")),
    ):
        if str(cand) and (cand / "bin" / "java.exe").exists():
            return cand
    return pathlib.Path(r"C:\Android\jdk-17")


JDK17_DIR = resolve_jdk17()
ANDROID_SDK = pathlib.Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or r"C:\Android\Sdk")


def read_app_version() -> str:
    txt = (REPO_ROOT / "app" / "storage_guard.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', txt, flags=re.MULTILINE)
    if not m:
        raise RuntimeError("Could not read APP_VERSION from app/storage_guard.py")
    return m.group(1)


def sync_web_assets() -> None:
    if ASSETS_WWW.exists():
        shutil.rmtree(ASSETS_WWW)
    def _ignore(cur: str, names: list[str]) -> set[str]:
        return {n for n in names if n in ("__pycache__", "ui-sandbox") or n.endswith((".pyc", ".log"))}
    shutil.copytree(WEB_SRC, ASSETS_WWW, ignore=_ignore)
    count = sum(1 for p in ASSETS_WWW.rglob("*") if p.is_file())
    print(f"  Synced {count} web assets into {ASSETS_WWW}")


def generate_mipmap_icons() -> None:
    src_png = WEB_SRC / "icon-512.png"
    sizes = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    with Image.open(src_png) as img:
        rgba = img.convert("RGBA")
        for folder, px in sizes.items():
            d = RES_DIR / folder
            d.mkdir(parents=True, exist_ok=True)
            resized = rgba.resize((px, px), Image.Resampling.LANCZOS)
            resized.save(d / "ic_launcher.png", format="PNG")
            resized.save(d / "ic_launcher_round.png", format="PNG")
    print("  Generated Android mipmap launcher icons (mdpi..xxxhdpi)")


def ensure_gradle_wrapper() -> pathlib.Path:
    gradlew = ANDROID_DIR / "gradlew.bat"
    wrapper_jar = ANDROID_DIR / "gradle" / "wrapper" / "gradle-wrapper.jar"
    wrapper_props = ANDROID_DIR / "gradle" / "wrapper" / "gradle-wrapper.properties"

    if not gradlew.exists() or not wrapper_jar.exists():
        raise FileNotFoundError("Missing gradlew.bat or gradle/wrapper/gradle-wrapper.jar in mobile/android")

    if not wrapper_props.exists():
        wrapper_props.parent.mkdir(parents=True, exist_ok=True)
        wrapper_props.write_text(
            "distributionBase=GRADLE_USER_HOME\n"
            "distributionPath=wrapper/dists\n"
            "distributionUrl=https\\://services.gradle.org/distributions/gradle-8.2.1-all.zip\n"
            "networkTimeout=10000\n"
            "validateDistributionUrl=true\n"
            "zipStoreBase=GRADLE_USER_HOME\n"
            "zipStorePath=wrapper/dists\n",
            encoding="utf-8",
        )

    local_props = ANDROID_DIR / "local.properties"
    escaped_sdk = str(ANDROID_SDK).replace("\\", "\\\\").replace(":", "\\:")
    local_props.write_text(f"sdk.dir={escaped_sdk}\n", encoding="utf-8")
    return gradlew


def ensure_release_keystore() -> None:
    ks = ANDROID_DIR / "scifigure-release.jks"
    props = ANDROID_DIR / "keystore.properties"
    if not ks.exists():
        keytool = JDK17_DIR / "bin" / "keytool.exe"
        cmd = [
            str(keytool),
            "-genkeypair",
            "-v",
            "-keystore", str(ks),
            "-alias", "scifigure",
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", "10000",
            "-storepass", "scifigure2026",
            "-keypass", "scifigure2026",
            "-dname", "CN=SciFigureStudio, OU=ResearchTools, O=SciFigureStudio, L=Beijing, S=Beijing, C=CN",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"keytool failed:\n{res.stdout}\n{res.stderr}")
        print(f"  Generated local Android release keystore: {ks.name}")
    if not props.exists():
        props.write_text(
            "storeFile=scifigure-release.jks\n"
            "storePassword=scifigure2026\n"
            "keyAlias=scifigure\n"
            "keyPassword=scifigure2026\n",
            encoding="utf-8",
        )


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def refresh_sha256sums() -> list[str]:
    lines = []
    for p in sorted(DIST_DIR.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{sha256_file(p)}  {p.name}")
    (DIST_DIR / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


def main() -> int:
    t0 = time.time()
    version = read_app_version()
    print(f"=== Building SciFigureStudio v{version} Signed Hybrid Android APK ===")

    if not JDK17_DIR.exists() or not ANDROID_SDK.exists():
        raise FileNotFoundError(f"Android build tools missing: JDK17={JDK17_DIR.exists()}, SDK={ANDROID_SDK.exists()}")

    sync_web_assets()
    generate_mipmap_icons()
    gradlew = ensure_gradle_wrapper()
    ensure_release_keystore()

    env = os.environ.copy()
    env["JAVA_HOME"] = str(JDK17_DIR)
    env["ANDROID_HOME"] = str(ANDROID_SDK)
    env["ANDROID_SDK_ROOT"] = str(ANDROID_SDK)
    env["PATH"] = f"{JDK17_DIR / 'bin'};{ANDROID_SDK / 'platform-tools'};{env.get('PATH', '')}"

    res = subprocess.run(
        [str(gradlew), "--offline", "assembleRelease"],
        cwd=str(ANDROID_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"Gradle assembleRelease failed:\n{res.stdout[-3000:]}\n{res.stderr[-3000:]}")

    built_apk = ANDROID_DIR / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
    if not built_apk.exists():
        raise FileNotFoundError(f"Expected signed APK missing: {built_apk}")

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_apk = DIST_DIR / f"SciFigureStudio-v{version}-android.apk"
    shutil.copy2(built_apk, out_apk)

    apksigner = ANDROID_SDK / "build-tools" / "34.0.0" / "apksigner.bat"
    if apksigner.exists():
        sres = subprocess.run([str(apksigner), "verify", "--verbose", str(out_apk)], env=env, capture_output=True, text=True)
        if sres.returncode != 0:
            raise RuntimeError(f"apksigner verify failed:\n{sres.stdout}\n{sres.stderr}")
        print("  apksigner verify: OK (APK v2/v3 signed)")

    sums = refresh_sha256sums()
    print(f"=== Built {out_apk.name} ({out_apk.stat().st_size / (1024 * 1024):.2f} MB) in {time.time() - t0:.1f}s ===")
    for line in sums:
        print("  SHA256:", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
