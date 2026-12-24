"""Per-user pure-Python Windows installer & uninstaller (zero unsigned EXE).

Executed via the officially digitally signed runtime/python.exe from the release zip
(invoked by 一键安装到桌面和开始菜单.bat / 一键卸载科研图匠.bat).
"""
from __future__ import annotations

import argparse
import base64
import logging
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

APP_DIR = pathlib.Path(__file__).resolve().parent
BUNDLE_ROOT = APP_DIR.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from storage_guard import APP_VERSION  # noqa: E402
from workspace_defaults import find_local_agy_bin  # noqa: E402

UNINSTALL_REG_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SciFigureStudio"
LOGGER = logging.getLogger("scifigure.setup")


def _powershell_exe() -> str:
    sysroot = os.environ.get("SYSTEMROOT", r"C:\Windows")
    full = pathlib.Path(sysroot) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(full) if full.exists() else "powershell"


def default_install_dir() -> pathlib.Path:
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if not local_app:
        local_app = str(pathlib.Path.home() / "AppData" / "Local")
    return pathlib.Path(local_app) / "Programs" / "SciFigureStudio"


def user_data_dir() -> pathlib.Path:
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if not local_app:
        local_app = str(pathlib.Path.home() / "AppData" / "Local")
    return pathlib.Path(local_app) / "SciFigureStudio"


def shutdown_running_studio(port: int = 8788) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/shutdown",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(req, timeout=1.5) as resp:
            resp.read()
        time.sleep(0.6)
    except (urllib.error.URLError, OSError) as exc:
        LOGGER.debug("No running instance on port %s: %s", port, exc)


def _create_shortcut(lnk_path: pathlib.Path, target: str, args: str, work_dir: str, icon: str, desc: str) -> None:
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    ps = (
        "$w = New-Object -ComObject WScript.Shell; "
        f"$s = $w.CreateShortcut('{str(lnk_path).replace(chr(39), chr(39)*2)}'); "
        f"$s.TargetPath = '{target.replace(chr(39), chr(39)*2)}'; "
        f"$s.Arguments = '{args.replace(chr(39), chr(39)*2)}'; "
        f"$s.WorkingDirectory = '{work_dir.replace(chr(39), chr(39)*2)}'; "
        f"$s.IconLocation = '{icon.replace(chr(39), chr(39)*2)}'; "
        f"$s.Description = '{desc.replace(chr(39), chr(39)*2)}'; "
        "$s.Save()"
    )
    subprocess.run([_powershell_exe(), "-NoProfile", "-Command", ps], check=True, capture_output=True, text=True)


def _desktop_dir() -> pathlib.Path:
    ps = "[Environment]::GetFolderPath('Desktop')"
    res = subprocess.run([_powershell_exe(), "-NoProfile", "-Command", ps], capture_output=True, text=True)
    out = res.stdout.strip()
    return pathlib.Path(out) if out else (pathlib.Path.home() / "Desktop")


def _start_menu_programs_dir() -> pathlib.Path:
    ps = "[Environment]::GetFolderPath('Programs')"
    res = subprocess.run([_powershell_exe(), "-NoProfile", "-Command", ps], capture_output=True, text=True)
    out = res.stdout.strip()
    return pathlib.Path(out) if out else (pathlib.Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs")


def _refresh_shell_icons() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except (AttributeError, OSError) as exc:
        LOGGER.debug("SHChangeNotify skipped: %s", exc)


def _auto_register_antigravity_mcp(target: pathlib.Path) -> str:
    agy_bin = find_local_agy_bin()
    py_exe = target / "runtime" / "python.exe"
    mcp_py = target / "app" / "mcp_server.py"
    if not agy_bin or not py_exe.exists() or not mcp_py.exists():
        return ""
    kwargs = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 15}
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        proc = subprocess.run([agy_bin, "mcp", "add", "sci-figure-studio", "--", str(py_exe), str(mcp_py)], **kwargs)
        if proc.returncode == 0:
            return "已自动注册 Antigravity MCP 画布联动（sci-figure-studio）"
    except (OSError, subprocess.TimeoutExpired) as exc:
        LOGGER.debug("Auto MCP registration skipped: %s", exc)
    return ""


def do_install(target_dir: pathlib.Path, create_shortcuts: bool, write_registry: bool, shutdown_default: bool) -> None:
    target = target_dir.resolve()
    if len(str(target)) < 5:
        raise ValueError(f"Unsafe target install directory: {target}")

    if shutdown_default:
        shutdown_running_studio(8788)

    if target != BUNDLE_ROOT.resolve():
        target.mkdir(parents=True, exist_ok=True)
        for item in BUNDLE_ROOT.iterdir():
            if item.name in (".portable", "data", "__pycache__"):
                continue
            dst = target / item.name
            if item.is_dir():
                shutil.copytree(item, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dst)
    else:
        marker = target / ".portable"
        if marker.exists():
            marker.unlink()

    native_shell = target / "科研图匠 SciFigureStudio.exe"
    pyw = target / "runtime" / "pythonw.exe"
    launcher = target / "app" / "desktop_launcher.pyw"
    ico = target / "app" / "SciFigureStudio.ico"
    uninst_bat = target / "一键卸载科研图匠.bat"

    launch_target = str(native_shell) if native_shell.exists() else str(pyw)
    launch_args = "" if native_shell.exists() else f'-s -X utf8 "{launcher}"'

    if create_shortcuts:
        desk_lnk = _desktop_dir() / "科研图匠.lnk"
        _create_shortcut(
            desk_lnk,
            launch_target,
            launch_args,
            str(target),
            f"{ico},0",
            "科研图匠 · 离线矢量科研绘图桌面工作台",
        )
        sm_dir = _start_menu_programs_dir() / "科研图匠"
        _create_shortcut(
            sm_dir / "科研图匠.lnk",
            launch_target,
            launch_args,
            str(target),
            f"{ico},0",
            "启动科研图匠桌面工作台",
        )
        _create_shortcut(
            sm_dir / "卸载科研图匠.lnk",
            "cmd.exe",
            f'/c "{uninst_bat}"',
            str(target),
            f"{ico},0",
            "卸载科研图匠",
        )
        _refresh_shell_icons()

    if write_registry and os.name == "nt":
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_SUBKEY) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "科研图匠 (SciFigureStudio)")
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "SciFigureStudio")
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(target))
            winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{ico},0")
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninst_bat}"')
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        mcp_msg = _auto_register_antigravity_mcp(target)
        if mcp_msg:
            print(mcp_msg)

    print(f"INSTALL_OK: {target}")


def do_uninstall(target_dir: pathlib.Path, remove_shortcuts: bool, remove_registry: bool, shutdown_default: bool, remove_user_data: bool) -> None:
    target = target_dir.resolve()
    if len(str(target)) < 5:
        raise ValueError(f"Unsafe uninstall directory: {target}")

    if shutdown_default:
        shutdown_running_studio(8788)

    if remove_shortcuts:
        desk_lnk = _desktop_dir() / "科研图匠.lnk"
        if desk_lnk.exists():
            desk_lnk.unlink(missing_ok=True)
        sm_dir = _start_menu_programs_dir() / "科研图匠"
        if sm_dir.exists():
            shutil.rmtree(sm_dir, ignore_errors=True)

    if remove_registry and os.name == "nt":
        import winreg
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_SUBKEY)
        except OSError as exc:
            LOGGER.debug("Uninstall registry key already absent: %s", exc)

    if remove_user_data:
        ud = user_data_dir()
        if ud.exists():
            shutil.rmtree(ud, ignore_errors=True)

    # If python.exe is running from inside target, spawn detached PowerShell UTF-16LE cleanup right before exiting
    running_inside = str(pathlib.Path(sys.executable).resolve()).lower().startswith(str(target).lower() + os.sep)
    if target.exists():
        if running_inside and os.name == "nt":
            escaped = str(target).replace("'", "''")
            ps_script = f"Start-Sleep -Milliseconds 1200; Remove-Item -LiteralPath '{escaped}' -Recurse -Force -ErrorAction SilentlyContinue"
            encoded = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")
            subprocess.Popen(
                [_powershell_exe(), "-NoProfile", "-WindowStyle", "Hidden", "-EncodedCommand", encoded],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                creationflags=0x08000000,
            )
        else:
            shutil.rmtree(target, ignore_errors=True)

    print(f"UNINSTALL_OK: {target}")


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Per-User Installer & Uninstaller")
    ap.add_argument("action", choices=["install", "uninstall"])
    ap.add_argument("--dir", default="")
    ap.add_argument("--no-shortcuts", action="store_true")
    ap.add_argument("--no-registry", action="store_true")
    ap.add_argument("--no-shutdown", action="store_true")
    ap.add_argument("--remove-user-data", action="store_true")
    args = ap.parse_args()

    target = pathlib.Path(args.dir) if args.dir else default_install_dir()
    if args.action == "install":
        do_install(target, not args.no_shortcuts, not args.no_registry, not args.no_shutdown)
    else:
        do_uninstall(target, not args.no_shortcuts, not args.no_registry, not args.no_shutdown, args.remove_user_data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
