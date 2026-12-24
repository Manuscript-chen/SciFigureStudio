"""Reproducible zero-unsigned-EXE Windows x64 release builder for SciFigureStudio.

Builds dist/SciFigureStudio-v<VERSION>-win64.zip with ZERO self-compiled unsigned .exe files:
  - Uses only officially digitally signed runtime/pythonw.exe & runtime/python.exe
  - Double-click 启动科研图匠.vbs -> zero-console native desktop window + Windows Job Object
  - Double-click 启动局域网手机同连.vbs -> zero-console LAN phone-pairing mode
  - Double-click 一键安装到桌面和开始菜单.bat -> per-user install + Desktop/Start Menu shortcuts + HKCU Uninstall
  - Double-click 一键卸载科研图匠.bat -> clean uninstall preserving user workspace
"""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import zipfile

from make_ico import build_ico

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "packaging"
STAGING_ROOT = REPO_ROOT / "build_staging"
DIST_DIR = REPO_ROOT / "dist"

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


def read_app_version() -> str:
    txt = (REPO_ROOT / "app" / "storage_guard.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', txt, flags=re.MULTILINE)
    if not m:
        raise RuntimeError("Could not read APP_VERSION from app/storage_guard.py")
    return m.group(1)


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
        return {n for n in names if n in skip_dir_names or n.endswith((".pyc", ".pyo", ".pdb"))}

    shutil.copytree(src, dst, ignore=_ignore, dirs_exist_ok=True)


def bundle_python_runtime(runtime_dir: pathlib.Path) -> None:
    py_root = pathlib.Path(sys.base_prefix).resolve()
    print(f"  Bundling officially signed Python runtime from {py_root} ...")
    runtime_dir.mkdir(parents=True, exist_ok=True)

    for fname in ("python.exe", "pythonw.exe", "LICENSE.txt"):
        src = py_root / fname
        if src.exists():
            shutil.copy2(src, runtime_dir / fname)
    for dll in py_root.glob("*.dll"):
        shutil.copy2(dll, runtime_dir / dll.name)

    copy_filtered_tree(py_root / "DLLs", runtime_dir / "DLLs", {"__pycache__"})
    tcl_src = py_root / "tcl"
    if tcl_src.exists():
        tcl_dst = runtime_dir / "tcl"
        for sub in ("tcl8", "tcl8.6", "tk8.6"):
            if (tcl_src / sub).exists():
                copy_filtered_tree(tcl_src / sub, tcl_dst / sub, {"demos", "tzdata", "msgs", "__pycache__"})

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
            skip = {"__pycache__"} if entry == "playwright" else SITE_SKIP_DIR_NAMES
            copy_filtered_tree(src, dst, skip)
        else:
            shutil.copy2(src, dst)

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


def assert_all_exes_signed(bundle_dir: pathlib.Path) -> None:
    exes = sorted(bundle_dir.rglob("*.exe"))
    if not exes:
        raise RuntimeError("No .exe files found in bundle")
    for exe in exes:
        ps = f"(Get-AuthenticodeSignature '{str(exe).replace(chr(39), chr(39)*2)}').Status"
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        status = res.stdout.strip()
        if status != "Valid":
            raise RuntimeError(f"Unsigned or invalid EXE detected in bundle: {exe} (status={status})")
    print(f"  Authenticode verified: {len(exes)}/{len(exes)} bundled .exe files have Valid official signatures (0 unsigned EXE)")


def write_entry_scripts(bundle_dir: pathlib.Path, version: str) -> None:
    vbs_local = (
        'Set fso = CreateObject("Scripting.FileSystemObject")\r\n'
        'Set sh = CreateObject("WScript.Shell")\r\n'
        'base = fso.GetParentFolderName(WScript.ScriptFullName)\r\n'
        'pyw = base & "\\runtime\\pythonw.exe"\r\n'
        'launcher = base & "\\app\\desktop_launcher.pyw"\r\n'
        'If Not fso.FileExists(pyw) Then\r\n'
        '  MsgBox "请先将压缩包完整解压后再双击启动。", 48, "科研图匠 · 提示"\r\n'
        '  WScript.Quit 1\r\n'
        'End If\r\n'
        'sh.CurrentDirectory = base\r\n'
        'sh.Run """" & pyw & """ -s -X utf8 """ & launcher & """", 0, False\r\n'
    )
    (bundle_dir / "启动科研图匠.vbs").write_text(vbs_local, encoding="utf-16")

    vbs_lan = vbs_local.replace(
        '""" & launcher & """", 0, False',
        '""" & launcher & """ --lan", 0, False',
    )
    (bundle_dir / "启动局域网手机同连.vbs").write_text(vbs_lan, encoding="utf-16")

    install_bat = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        'set "BASE=%~dp0"\r\n'
        'set "PY=%BASE%runtime\\python.exe"\r\n'
        'if not exist "%PY%" (\r\n'
        "  echo 请先完整解压压缩包，再运行安装脚本。\r\n"
        "  pause\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        "echo 正在安装 科研图匠 v" + version + "（当前用户目录，无需管理员权限）...\r\n"
        '"%PY%" -s -X utf8 "%BASE%app\\setup_helper.py" install %*\r\n'
        "if errorlevel 1 (\r\n"
        "  echo 安装未完成，请检查目录权限。\r\n"
        '  if /I not "%~1"=="--dir" pause\r\n'
        "  exit /b 1\r\n"
        ")\r\n"
        "echo.\r\n"
        "echo 安装完成！已在桌面和开始菜单创建 科研图匠 快捷方式。\r\n"
        'if /I not "%~1"=="--dir" pause\r\n'
    )
    (bundle_dir / "一键安装到桌面和开始菜单.bat").write_text(install_bat, encoding="utf-8-sig")

    uninstall_bat = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        'set "BASE=%~dp0"\r\n'
        'set "PY=%BASE%runtime\\python.exe"\r\n'
        'if not exist "%PY%" exit /b 1\r\n'
        '"%PY%" -s -X utf8 "%BASE%app\\setup_helper.py" uninstall %*\r\n'
        "if errorlevel 1 exit /b 1\r\n"
        "echo 科研图匠 已卸载完成（个人图稿保留在 LocalAppData\\SciFigureStudio 未删除）。\r\n"
        'if /I not "%~1"=="--dir" pause\r\n'
    )
    (bundle_dir / "一键卸载科研图匠.bat").write_text(uninstall_bat, encoding="utf-8-sig")

    readme = f"""科研图匠 · SciFigureStudio v{version}（Windows 64 位零未签名 EXE 独立版）

为什么采用本打包方案
- 压缩包内不包含任何自编译未签名 EXE，全部可执行文件均为 Python 官方数字签名程序与官方签名运行组件，大幅避免浏览器和杀毒软件误报拦截。
- 无需本机预先安装 Python，无需管理员权限，启动过程无黑框终端窗口，关闭桌面窗口时自动回收后台服务进程。

两种使用方式（任选其一）
1. 绿色直接运行：将压缩包完整解压到任意普通文件夹，双击「启动科研图匠.vbs」即可打开软件；所有配置与示例工作区保存在同目录 data 文件夹内。
2. 安装到桌面和开始菜单：解压后双击「一键安装到桌面和开始菜单.bat」，程序会自动复制到当前用户的 LocalAppData\\Programs\\SciFigureStudio 并生成带专属图标的桌面快捷方式与开始菜单入口，个人图稿独立保存在 LocalAppData\\SciFigureStudio，卸载或升级不会误删图稿。

手机协同模式
- 需要同一 Wi-Fi 下手机扫码协同或连接 Android 手机端时，双击「启动局域网手机同连.vbs」（或在开始菜单点“科研图匠（手机扫码同连）”），随后在软件右上角设置弹窗里扫码或输入 6 位配对码即可。

600 DPI 彩灰稿与原生 PPTX 导出说明
- 导出功能自动调用 Windows 内置 Microsoft Edge 或 Google Chrome 无头渲染内核，无需下载额外的浏览器安装包。
"""
    (bundle_dir / "README_使用说明.txt").write_text(readme.replace("「", "“").replace("」", "”").strip() + "\n", encoding="utf-8")


def copy_app_sources(dst_app: pathlib.Path, ico_path: pathlib.Path) -> None:
    copy_filtered_tree(
        REPO_ROOT / "app",
        dst_app,
        {"__pycache__", "ui-sandbox", ".pytest_cache", ".app_profile"},
    )
    shutil.copy2(ico_path, dst_app / "SciFigureStudio.ico")
    print(f"  Copied clean app/ tree + icon to {dst_app}")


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
    print(f"=== Building SciFigureStudio v{version} Zero-Unsigned-EXE Windows x64 Release ===")

    bundle_name = f"SciFigureStudio-v{version}-win64"
    bundle_dir = STAGING_ROOT / bundle_name
    if STAGING_ROOT.exists():
        shutil.rmtree(STAGING_ROOT)
    bundle_dir.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # Remove legacy unsigned Setup.exe / old portable zip so dist/ stays clean
    for legacy in (
        DIST_DIR / f"SciFigureStudio-v{version}-Setup.exe",
        DIST_DIR / f"SciFigureStudio-v{version}-win64-portable.zip",
    ):
        if legacy.exists():
            legacy.unlink()

    ico_path = PKG_DIR / "SciFigureStudio.ico"
    build_ico(REPO_ROOT / "app" / "web" / "icon-512.png", ico_path)

    copy_app_sources(bundle_dir / "app", ico_path)
    bundle_python_runtime(bundle_dir / "runtime")
    (bundle_dir / ".portable").write_text("portable-mode\n", encoding="utf-8")
    write_entry_scripts(bundle_dir, version)
    assert_all_exes_signed(bundle_dir)

    win_zip = DIST_DIR / f"SciFigureStudio-v{version}-win64.zip"
    zip_directory(bundle_dir, win_zip)
    sums = refresh_sha256sums()

    print(f"=== Windows zero-unsigned-EXE release finished in {time.time() - t0:.1f}s ===")
    for line in sums:
        print("  SHA256:", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
