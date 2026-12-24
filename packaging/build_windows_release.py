"""Reproducible Windows x64 release builder for SciFigureStudio.

Builds two zero-host-Python deliverables under dist/:
  1. SciFigureStudio-v<VERSION>-win64-portable.zip   (unzip & double-click SciFigureStudio.exe)
  2. SciFigureStudio-v<VERSION>-Setup.exe            (one-click per-user installer + clean uninstaller)
  3. SHA256SUMS.txt
"""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

from make_ico import build_ico

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "packaging"
STAGING_ROOT = REPO_ROOT / "build_staging"
DIST_DIR = REPO_ROOT / "dist"

CSC_CANDIDATES = [
    pathlib.Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"),
    pathlib.Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"),
]

ROOT_PACKAGES = [
    "pillow",
    "matplotlib",
    "numpy",
    "openpyxl",
    "playwright",
    "python-pptx",
]

STDLIB_SKIP_DIRS = {
    "__pycache__",
    "test",
    "tests",
    "idlelib",
    "turtledemo",
    "ensurepip",
    "site-packages",
    "venv",
    "pydoc_data",
}

SITE_SKIP_DIR_NAMES = {
    "__pycache__",
    "tests",
    "test",
    "testing",
    "benchmarks",
}

FOOTER_MAGIC = b"SFSZIP01"


def read_app_version() -> str:
    txt = (REPO_ROOT / "app" / "storage_guard.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', txt, flags=re.MULTILINE)
    if not m:
        raise RuntimeError("Could not read APP_VERSION from app/storage_guard.py")
    ver = m.group(1)
    for cs_name in ("SciFigureLauncher.cs", "SciFigureSetup.cs"):
        cs_txt = (PKG_DIR / cs_name).read_text(encoding="utf-8")
        if f'AppVersion = "{ver}"' not in cs_txt:
            raise RuntimeError(f"Version drift: {cs_name} does not match APP_VERSION={ver}")
    return ver


def find_csc() -> pathlib.Path:
    for cand in CSC_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError("Could not locate .NET Framework csc.exe on Windows.")


def run_csc(cs_file: pathlib.Path, out_exe: pathlib.Path, ico_file: pathlib.Path, extra_refs: list[str] | None = None) -> None:
    csc = find_csc()
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(csc),
        "/nologo",
        "/target:winexe",
        "/platform:x64",
        "/optimize+",
        f"/win32icon:{ico_file}",
        f"/out:{out_exe}",
        "/reference:System.Windows.Forms.dll",
        "/reference:System.Drawing.dll",
    ]
    for ref in (extra_refs or []):
        cmd.append(f"/reference:{ref}")
    cmd.append(str(cs_file))
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"csc.exe failed for {cs_file.name}:\n{res.stdout}\n{res.stderr}")
    print(f"  Compiled {out_exe.name} ({out_exe.stat().st_size / 1024:.1f} KB)")


def compute_package_closure(root_pkgs: list[str]) -> set[str]:
    seen: set[str] = set()
    queue = list(root_pkgs)
    while queue:
        name = queue.pop(0)
        key = name.lower().replace("_", "-")
        if key in seen:
            continue
        seen.add(key)
        dist = md.distribution(name)
        for req in (dist.requires or []):
            if "extra ==" in req:
                continue
            dep = re.split(r"[ ;<>=\[~!]", req, maxsplit=1)[0].strip()
            if dep:
                queue.append(dep)
    return seen


def copy_filtered_tree(src: pathlib.Path, dst: pathlib.Path, skip_dir_names: set[str]) -> None:
    def _ignore(cur_dir: str, names: list[str]) -> set[str]:
        ignored = set()
        for n in names:
            if n in skip_dir_names or n.endswith((".pyc", ".pyo", ".pdb")):
                ignored.add(n)
        return ignored

    shutil.copytree(src, dst, ignore=_ignore, dirs_exist_ok=True)


def bundle_python_runtime(runtime_dir: pathlib.Path) -> None:
    py_root = pathlib.Path(sys.base_prefix).resolve()
    print(f"  Bundling standalone Python runtime from {py_root} ...")
    runtime_dir.mkdir(parents=True, exist_ok=True)

    # 1. Core executables & DLLs (version-agnostic across Python 3.11+)
    for fname in ("python.exe", "pythonw.exe", "LICENSE.txt"):
        src = py_root / fname
        if src.exists():
            shutil.copy2(src, runtime_dir / fname)
    for dll in py_root.glob("*.dll"):
        shutil.copy2(dll, runtime_dir / dll.name)

    # 2. DLLs & tcl/tk (needed by tkinter folder picker)
    copy_filtered_tree(py_root / "DLLs", runtime_dir / "DLLs", {"__pycache__"})
    tcl_src = py_root / "tcl"
    if tcl_src.exists():
        tcl_dst = runtime_dir / "tcl"
        for sub in ("tcl8", "tcl8.6", "tk8.6"):
            if (tcl_src / sub).exists():
                copy_filtered_tree(tcl_src / sub, tcl_dst / sub, {"demos", "tzdata", "msgs", "__pycache__"})

    # 3. Standard library (stripped of tests, idle, ensurepip, caches)
    lib_src = py_root / "Lib"
    lib_dst = runtime_dir / "Lib"
    lib_dst.mkdir(parents=True, exist_ok=True)
    for item in lib_src.iterdir():
        if item.name in STDLIB_SKIP_DIRS or item.name.endswith((".pyc", ".pyo")):
            continue
        if item.is_dir():
            copy_filtered_tree(item, lib_dst / item.name, {"__pycache__", "test", "tests"})
        else:
            shutil.copy2(item, lib_dst / item.name)

    # 4. Exact site-packages closure
    sp_src = lib_src / "site-packages"
    sp_dst = lib_dst / "site-packages"
    sp_dst.mkdir(parents=True, exist_ok=True)

    closure = compute_package_closure(ROOT_PACKAGES)
    top_entries: set[str] = set()
    for pkg in sorted(closure):
        dist = md.distribution(pkg)
        for f in (dist.files or []):
            p0 = f.parts[0]
            if p0 not in ("..", "__pycache__"):
                top_entries.add(p0)

    print(f"  Copying {len(closure)} packages ({len(top_entries)} top-level site-packages entries)...")
    for entry in sorted(top_entries):
        src = sp_src / entry
        if not src.exists():
            continue
        dst = sp_dst / entry
        if src.is_dir():
            # Never strip Playwright's internal JS driver files
            skip = {"__pycache__"} if entry == "playwright" else SITE_SKIP_DIR_NAMES
            copy_filtered_tree(src, dst, skip)
        else:
            shutil.copy2(src, dst)

    # 5. Self-check bundled Python in a host-free environment!
    verify_py = runtime_dir / "python.exe"
    mpl_tmp = STAGING_ROOT / "_mpl_verify_cache"
    mpl_tmp.mkdir(parents=True, exist_ok=True)
    clean_env = {
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows"),
        "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
        "TEMP": os.environ.get("TEMP", r"C:\Windows\Temp"),
        "TMP": os.environ.get("TMP", r"C:\Windows\Temp"),
        "PATH": r"C:\Windows\System32;C:\Windows",
        "PYTHONHOME": str(runtime_dir),
        "PYTHONUTF8": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "MPLCONFIGDIR": str(mpl_tmp),
        "TCL_LIBRARY": str(runtime_dir / "tcl" / "tcl8.6"),
        "TK_LIBRARY": str(runtime_dir / "tcl" / "tk8.6"),
    }
    check_code = (
        "import sys, pathlib, sqlite3, ssl, http.server, tkinter, numpy, matplotlib, "
        "mpl_toolkits.mplot3d, PIL, pptx, openpyxl, playwright.sync_api; "
        "exe = pathlib.Path(sys.executable).resolve(); "
        "np_p = pathlib.Path(numpy.__file__).resolve(); "
        "assert str(np_p).startswith(str(exe.parent)), f'Leaked host numpy: {np_p}'; "
        "print('RUNTIME_OK', sys.version.split()[0], exe)"
    )
    res = subprocess.run([str(verify_py), "-s", "-X", "utf8", "-c", check_code], env=clean_env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Bundled runtime self-check failed:\n{res.stdout}\n{res.stderr}")
    print(f"  {res.stdout.strip()}")


def copy_app_sources(dst_app: pathlib.Path) -> None:
    copy_filtered_tree(
        REPO_ROOT / "app",
        dst_app,
        {"__pycache__", "ui-sandbox", ".pytest_cache", ".app_profile"},
    )
    print(f"  Copied clean app/ tree to {dst_app}")


def write_portable_readme(bundle_dir: pathlib.Path, version: str) -> None:
    text = f"""科研图匠 · SciFigureStudio v{version}（Windows 64 位绿色独立版）

使用方式
1. 请先将整个压缩包完整解压到任意不含只读限制的文件夹（不要在压缩预览窗口中直接双击）。
2. 双击 SciFigureStudio.exe 即可直接打开软件，全程无黑框窗口，也无需本机预先安装 Python。
3. 首次打开若未指定项目目录，软件会自动在同目录 data\\workspace 下生成示例架构图，供直接试画与导出测试。
4. 关闭桌面窗口时，后台绘图服务会自动退出，不会在后台残留进程。

手机扫码同连（可选）
- 若需在同一局域网下用手机浏览器接入协同画布，在终端运行：
  SciFigureStudio.exe --lan

数据与目录说明
- 绿色版根目录包含 .portable 标记文件，所有个人偏好、自定义模板、日志和默认示例工作区都会保存在当前目录的 data 文件夹内，整包拷走即可带走全部配置。
- 若使用一键安装版（Setup.exe），程序安装在当前用户的 LocalAppData\\Programs\\SciFigureStudio 下，个人数据独立保存在 LocalAppData\\SciFigureStudio，卸载或升级不会误删图稿。

600 DPI 彩灰稿与原生 PPTX 导出说明
- 导出功能自动调用 Windows 内置 Microsoft Edge（或 Chrome）无头渲染内核，无需下载额外的浏览器安装包。
"""
    (bundle_dir / "README_使用说明.txt").write_text(text.strip() + "\n", encoding="utf-8")


def zip_directory(folder: pathlib.Path, out_zip: pathlib.Path) -> None:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    root_name = folder.name
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    print(f"  Packing {len(files)} files into {out_zip.name} ...")
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in files:
            arcname = f"{root_name}/{fp.relative_to(folder).as_posix()}"
            zf.write(fp, arcname)
    print(f"  Built {out_zip.name} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB)")


def assemble_setup_exe(stub_exe: pathlib.Path, payload_zip: pathlib.Path, out_setup_exe: pathlib.Path) -> None:
    out_setup_exe.parent.mkdir(parents=True, exist_ok=True)
    stub_bytes = stub_exe.read_bytes()
    payload_offset = len(stub_bytes)
    payload_length = payload_zip.stat().st_size
    with out_setup_exe.open("wb") as out:
        out.write(stub_bytes)
        with payload_zip.open("rb") as zf:
            shutil.copyfileobj(zf, out, length=1024 * 1024)
        out.write(struct.pack("<QQ", payload_offset, payload_length))
        out.write(FOOTER_MAGIC)
    print(f"  Built {out_setup_exe.name} ({out_setup_exe.stat().st_size / (1024 * 1024):.2f} MB)")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    t0 = time.time()
    version = read_app_version()
    print(f"=== Building SciFigureStudio v{version} Windows x64 Release ===")

    bundle_name = f"SciFigureStudio-v{version}-win64"
    bundle_dir = STAGING_ROOT / bundle_name
    if STAGING_ROOT.exists():
        shutil.rmtree(STAGING_ROOT)
    bundle_dir.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Build multi-resolution .ico
    ico_path = PKG_DIR / "SciFigureStudio.ico"
    build_ico(REPO_ROOT / "app" / "web" / "icon-512.png", ico_path)

    # 2. Compile native Windows launcher & installer stub
    run_csc(PKG_DIR / "SciFigureLauncher.cs", bundle_dir / "SciFigureStudio.exe", ico_path)
    stub_exe = STAGING_ROOT / "SciFigureSetupStub.exe"
    run_csc(
        PKG_DIR / "SciFigureSetup.cs",
        stub_exe,
        ico_path,
        extra_refs=["System.IO.Compression.dll", "System.IO.Compression.FileSystem.dll"],
    )

    # 3. Copy clean app sources & bundle isolated Python 3.13 runtime
    copy_app_sources(bundle_dir / "app")
    bundle_python_runtime(bundle_dir / "runtime")

    # 4. Portable marker & Chinese user readme
    (bundle_dir / ".portable").write_text("portable-mode\n", encoding="utf-8")
    write_portable_readme(bundle_dir, version)

    # 5. Build Portable Zip & One-Click Per-User Setup.exe
    portable_zip = DIST_DIR / f"SciFigureStudio-v{version}-win64-portable.zip"
    setup_exe = DIST_DIR / f"SciFigureStudio-v{version}-Setup.exe"
    zip_directory(bundle_dir, portable_zip)
    assemble_setup_exe(stub_exe, portable_zip, setup_exe)

    # 6. Write SHA256SUMS.txt
    sums_lines = [
        f"{sha256_file(portable_zip)}  {portable_zip.name}",
        f"{sha256_file(setup_exe)}  {setup_exe.name}",
    ]
    sums_path = DIST_DIR / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    print(f"=== Release build finished in {time.time() - t0:.1f}s ===")
    for line in sums_lines:
        print("  SHA256:", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
