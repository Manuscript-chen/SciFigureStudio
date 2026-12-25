"""Dual-Track Windows x64 Release Builder for SciFigureStudio v4.0.

Builds TWO clean, zero-host-Python Windows deliverables under dist/:
  1. SciFigureStudio-Setup-<VERSION>-win64.exe
     KnowWeave-grade crafted DPI-aware GUI Setup wizard (PerMonitorV2, DWM themed chrome,
     4-step stepper, live disk space, custom rounded controls, animated sheen progress,
     collapsible log drawer, Restart Manager lock detection, lightweight Uninstall.exe)
     installing the embedded WebView2 native desktop shell (科研图匠 SciFigureStudio.exe).
  2. SciFigureStudio-<VERSION>-win64-portable.zip
     Zero-unsigned-EXE fallback portable bundle (100% officially digitally signed EXEs only:
     Python Software Foundation pythonw.exe/python.exe + OpenJS node.exe) with zero-console
     .vbs launchers and one-click per-user install/uninstall scripts.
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
import urllib.request
import zipfile

from make_brand_icons import generate_all_brand_icons

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "packaging"
NATIVE_DIR = PKG_DIR / "native"
WV2_DIR = NATIVE_DIR / "webview2"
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
    "__pycache__", "test", "tests", "idlelib", "turtledemo",
    "ensurepip", "site-packages", "venv", "pydoc_data",
}
SITE_SKIP_DIR_NAMES = {"__pycache__", "tests", "test", "testing", "benchmarks"}
FOOTER_MAGIC = b"SFSZIP01"
WEBVIEW2_NUGET_VER = "1.0.2903.40"


def read_app_version() -> str:
    txt = (REPO_ROOT / "app" / "storage_guard.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', txt, flags=re.MULTILINE)
    if not m:
        raise RuntimeError("Could not read APP_VERSION from app/storage_guard.py")
    ver = m.group(1)
    for cs_name in ("launcher.cs", "installer.cs"):
        cs_txt = (NATIVE_DIR / cs_name).read_text(encoding="utf-8")
        if f'AppVersion = "{ver}"' not in cs_txt:
            raise RuntimeError(f"Version drift: native/{cs_name} does not match APP_VERSION={ver}")
    return ver


def find_csc() -> pathlib.Path:
    for cand in CSC_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError("Could not locate .NET Framework csc.exe.")


def ensure_webview2_sdk() -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    core = WV2_DIR / "Microsoft.Web.WebView2.Core.dll"
    winforms = WV2_DIR / "Microsoft.Web.WebView2.WinForms.dll"
    loader = WV2_DIR / "WebView2Loader.dll"
    if core.exists() and winforms.exists() and loader.exists():
        return core, winforms, loader

    WV2_DIR.mkdir(parents=True, exist_ok=True)
    url = f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{WEBVIEW2_NUGET_VER}/microsoft.web.webview2.{WEBVIEW2_NUGET_VER}.nupkg"
    tmp_pkg = STAGING_ROOT / f"webview2_{WEBVIEW2_NUGET_VER}.zip"
    tmp_pkg.parent.mkdir(parents=True, exist_ok=True)
    print(f"  Downloading Microsoft.Web.WebView2 {WEBVIEW2_NUGET_VER} from NuGet...")
    urllib.request.urlretrieve(url, tmp_pkg)
    mapping = {
        "lib/net462/Microsoft.Web.WebView2.Core.dll": core,
        "lib/net462/Microsoft.Web.WebView2.WinForms.dll": winforms,
        "runtimes/win-x64/native/WebView2Loader.dll": loader,
    }
    with zipfile.ZipFile(tmp_pkg, "r") as zf:
        for arc, dst in mapping.items():
            dst.write_bytes(zf.read(arc))
    tmp_pkg.unlink(missing_ok=True)
    return core, winforms, loader


def compile_webview2_shell(out_exe: pathlib.Path, ico_path: pathlib.Path) -> None:
    csc = find_csc()
    core, winforms, loader = ensure_webview2_sdk()
    manifest = NATIVE_DIR / "app.manifest"
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(csc),
        "/nologo",
        "/utf8output",
        "/target:winexe",
        "/platform:x64",
        "/optimize+",
        f"/win32icon:{ico_path}",
        f"/win32manifest:{manifest}",
        f"/out:{out_exe}",
        "/r:System.dll",
        "/r:System.Core.dll",
        "/r:System.Drawing.dll",
        "/r:System.Windows.Forms.dll",
        "/r:System.Web.Extensions.dll",
        f"/r:{core}",
        f"/r:{winforms}",
        f"/resource:{core},sfs.Microsoft.Web.WebView2.Core.dll",
        f"/resource:{winforms},sfs.Microsoft.Web.WebView2.WinForms.dll",
        f"/resource:{loader},sfs.WebView2Loader.dll",
        str(NATIVE_DIR / "launcher.cs"),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Failed compiling WebView2 desktop shell:\n{res.stdout}\n{res.stderr}")
    cfg_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<configuration>\n"
        "  <runtime>\n"
        '    <loadFromRemoteSources enabled="true"/>\n'
        "  </runtime>\n"
        "</configuration>\n"
    )
    (out_exe.parent / (out_exe.name + ".config")).write_text(cfg_xml, encoding="utf-8")
    print(f"  Compiled native WebView2 shell: {out_exe.name} ({out_exe.stat().st_size / 1024:.1f} KB)")


def compile_installer_stub(out_exe: pathlib.Path, ico_path: pathlib.Path) -> None:
    csc = find_csc()
    manifest = NATIVE_DIR / "app.manifest"
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(csc),
        "/nologo",
        "/utf8output",
        "/target:winexe",
        "/platform:x64",
        "/optimize+",
        f"/win32icon:{ico_path}",
        f"/win32manifest:{manifest}",
        f"/out:{out_exe}",
        "/r:System.dll",
        "/r:System.Core.dll",
        "/r:System.Drawing.dll",
        "/r:System.Windows.Forms.dll",
        "/r:System.IO.Compression.dll",
        "/r:System.IO.Compression.FileSystem.dll",
        str(NATIVE_DIR / "installer.cs"),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Failed compiling crafted Setup stub:\n{res.stdout}\n{res.stderr}")
    print(f"  Compiled crafted Setup stub: {out_exe.name} ({out_exe.stat().st_size / 1024:.1f} KB)")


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
        raise RuntimeError("No .exe files found in zero-unsigned-EXE bundle")
    for exe in exes:
        ps = f"(Get-AuthenticodeSignature '{str(exe).replace(chr(39), chr(39)*2)}').Status"
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        status = res.stdout.strip()
        if status != "Valid":
            raise RuntimeError(f"Unsigned or invalid EXE detected in portable bundle: {exe} (status={status})")
    print(f"  Authenticode verified (portable zip): {len(exes)}/{len(exes)} EXEs have Valid official signatures (0 unsigned EXE)")


def write_portable_entry_scripts(bundle_dir: pathlib.Path, version: str) -> None:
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

    install_bat = (
        "@echo off\r\nchcp 65001 >nul\r\nsetlocal\r\n"
        'set "BASE=%~dp0"\r\nset "PY=%BASE%runtime\\python.exe"\r\n'
        'if not exist "%PY%" (echo 请先完整解压压缩包，再运行安装脚本。 & pause & exit /b 1)\r\n'
        f"echo 正在安装 科研图匠 v{version}（当前用户目录，无需管理员权限）...\r\n"
        '"%PY%" -s -X utf8 "%BASE%app\\setup_helper.py" install %*\r\n'
        'if errorlevel 1 (echo 安装未完成，请检查目录权限。 & if /I not "%~1"=="--dir" pause & exit /b 1)\r\n'
        'echo.\r\necho 安装完成！已在桌面和开始菜单创建带专属图标的 科研图匠 快捷方式。\r\n'
        'if /I not "%~1"=="--dir" pause\r\n'
    )
    (bundle_dir / "一键安装到桌面和开始菜单.bat").write_text(install_bat, encoding="utf-8-sig")

    uninstall_bat = (
        "@echo off\r\nchcp 65001 >nul\r\nsetlocal\r\n"
        'set "BASE=%~dp0"\r\nset "PY=%BASE%runtime\\python.exe"\r\n'
        'if not exist "%PY%" exit /b 1\r\n'
        '"%PY%" -s -X utf8 "%BASE%app\\setup_helper.py" uninstall %*\r\n'
        "if errorlevel 1 exit /b 1\r\n"
        "echo 科研图匠 已卸载完成（个人图稿保留在 LocalAppData\\SciFigureStudio 未删除）。\r\n"
        'if /I not "%~1"=="--dir" pause\r\n'
    )
    (bundle_dir / "一键卸载科研图匠.bat").write_text(uninstall_bat, encoding="utf-8-sig")

    readme = f"""科研图匠 · SciFigureStudio v{version}（Windows 64 位绿色免拦截版）

说明
- 本压缩包不包含任何自编译未签名 EXE（包内所有可执行文件均为 Python 与 OpenJS 官方数字签名程序），用于避开浏览器和杀软对未签名安装器的误报拦截。
- 如需带图形化安装向导与内嵌 WebView2 桌面壳的体验，请使用同目录下的 SciFigureStudio-Setup-{version}-win64.exe。

使用方式
1. 绿色直接运行：完整解压到普通目录后，双击“启动科研图匠.vbs”即可无黑框运行（配置与示例工作区保存在同目录 data 文件夹）。
2. 安装到桌面和开始菜单：双击“一键安装到桌面和开始菜单.bat”可创建带专属图标的桌面与开始菜单快捷方式，个人图稿保存在 LocalAppData\\SciFigureStudio。
"""
    (bundle_dir / "README_使用说明.txt").write_text(readme.strip() + "\n", encoding="utf-8")


def copy_app_sources(dst_app: pathlib.Path, ico_path: pathlib.Path) -> None:
    import datetime
    import json
    copy_filtered_tree(
        REPO_ROOT / "app",
        dst_app,
        {"__pycache__", "ui-sandbox", ".pytest_cache", ".app_profile"},
    )
    shutil.copy2(ico_path, dst_app / "SciFigureStudio.ico")
    commit = "release"
    try:
        r = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=3)
        if r.returncode == 0 and r.stdout.strip():
            commit = r.stdout.strip()[:16]
    except OSError:
        commit = "release"
    (dst_app / "build_info.json").write_text(
        json.dumps({"commit": commit, "buildTime": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "source": "installed"}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"  Copied clean app/ tree (commit={commit}) to {dst_app}")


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


def refresh_explorer_icons() -> None:
    ps = (
        "Add-Type -Namespace SfsShell -Name Notify -MemberDefinition "
        "'[System.Runtime.InteropServices.DllImport(\"shell32.dll\")] "
        "public static extern void SHChangeNotify(int e, uint f, System.IntPtr a, System.IntPtr b);' "
        "-ErrorAction SilentlyContinue; "
        "[SfsShell.Notify]::SHChangeNotify(0x08000000, 0, [System.IntPtr]::Zero, [System.IntPtr]::Zero)"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)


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
    print(f"=== Building SciFigureStudio v{version} Dual-Track Windows x64 Release ===")

    if STAGING_ROOT.exists():
        shutil.rmtree(STAGING_ROOT)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # Clean superseded legacy filename
    legacy = DIST_DIR / f"SciFigureStudio-v{version}-win64.zip"
    if legacy.exists():
        legacy.unlink()

    # 1. Generate unified crisp brand icons (.ico, web png/svg, Android adaptive)
    generate_all_brand_icons()
    ico_path = PKG_DIR / "SciFigureStudio.ico"

    # 2. Build shared clean app + officially signed Python 3.13 runtime once
    base_dir = STAGING_ROOT / f"SciFigureStudio-{version}-win64"
    base_dir.mkdir(parents=True, exist_ok=True)
    copy_app_sources(base_dir / "app", ico_path)
    bundle_python_runtime(base_dir / "runtime")

    # 3. Track A: Zero-unsigned-EXE Portable ZIP
    (base_dir / ".portable").write_text("portable-mode\n", encoding="utf-8")
    write_portable_entry_scripts(base_dir, version)
    assert_all_exes_signed(base_dir)
    portable_zip = DIST_DIR / f"SciFigureStudio-{version}-win64-portable.zip"
    zip_directory(base_dir, portable_zip)

    # 4. Track B: Crafted KnowWeave-Grade Setup.exe installing native WebView2 desktop shell
    setup_stage = STAGING_ROOT / "setup_payload" / f"SciFigureStudio-{version}-win64"
    shutil.copytree(base_dir, setup_stage)
    for drop_name in (".portable", "一键安装到桌面和开始菜单.bat", "一键卸载科研图匠.bat"):
        p = setup_stage / drop_name
        if p.exists():
            p.unlink()
    shell_exe = setup_stage / "科研图匠 SciFigureStudio.exe"
    compile_webview2_shell(shell_exe, ico_path)

    payload_zip = STAGING_ROOT / "setup_payload.zip"
    zip_directory(setup_stage, payload_zip)

    stub_exe = STAGING_ROOT / "SciFigureSetupStub.exe"
    compile_installer_stub(stub_exe, ico_path)

    setup_exe = DIST_DIR / f"SciFigureStudio-Setup-{version}-win64.exe"
    assemble_setup_exe(stub_exe, payload_zip, setup_exe)
    refresh_explorer_icons()

    sums = refresh_sha256sums()
    print(f"=== Dual-track Windows release finished in {time.time() - t0:.1f}s ===")
    for line in sums:
        print("  SHA256:", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
