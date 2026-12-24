using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("科研图匠 SciFigureStudio 安装向导")]
[assembly: AssemblyDescription("科研图匠 SciFigureStudio v4.0.0 Windows 独立安装向导")]
[assembly: AssemblyCompany("SciFigureStudio")]
[assembly: AssemblyProduct("科研图匠 SciFigureStudio Setup")]
[assembly: AssemblyCopyright("Copyright © 2026 SciFigureStudio")]
[assembly: AssemblyVersion("4.0.0.0")]
[assembly: AssemblyFileVersion("4.0.0.0")]
[assembly: AssemblyInformationalVersion("4.0.0")]

namespace SciFigureStudioInstaller
{
    internal static class NativeDpiAndChrome
    {
        private const int DWMWA_WINDOW_CORNER_PREFERENCE = 33;
        private const int DWMWA_BORDER_COLOR = 34;
        private const int DWMWA_CAPTION_COLOR = 35;
        private const int DWMWA_TEXT_COLOR = 36;
        private const int DWMWCP_ROUND = 2;

        [DllImport("user32.dll")]
        private static extern bool SetProcessDpiAwarenessContext(IntPtr value);

        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [DllImport("user32.dll")]
        private static extern uint GetDpiForSystem();

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        [DllImport("shell32.dll")]
        private static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);

        public static void EnablePerMonitorV2()
        {
            try { if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return; } catch { }
            try { SetProcessDPIAware(); } catch { }
        }

        public static float GetScale()
        {
            try
            {
                uint dpi = GetDpiForSystem();
                if (dpi >= 72 && dpi <= 480) return dpi / 96f;
            }
            catch { }
            return 1f;
        }

        public static void ApplyStudioTitleBar(IntPtr hwnd)
        {
            if (hwnd == IntPtr.Zero) return;
            try
            {
                int round = DWMWCP_ROUND;
                DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ref round, sizeof(int));
                // Direction A Gallery surface: #FFFFFF caption, #181C24 text, #CBD2DC border (0x00BBGGRR)
                int caption = 0x00FFFFFF;
                DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ref caption, sizeof(int));
                int text = 0x00241C18;
                DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ref text, sizeof(int));
                int border = 0x00DCD2CB;
                DwmSetWindowAttribute(hwnd, DWMWA_BORDER_COLOR, ref border, sizeof(int));
            }
            catch { }
        }

        public static void RefreshShellIcons()
        {
            try { SHChangeNotify(0x08000000, 0x0000, IntPtr.Zero, IntPtr.Zero); } catch { }
        }
    }

    internal sealed class SliceStream : Stream
    {
        private readonly FileStream _baseStream;
        private readonly long _offset;
        private readonly long _length;
        private long _position;

        public SliceStream(FileStream baseStream, long offset, long length)
        {
            _baseStream = baseStream;
            _offset = offset;
            _length = length;
            _position = 0;
        }

        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return _length; } }

        public override long Position
        {
            get { return _position; }
            set { Seek(value, SeekOrigin.Begin); }
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            long remaining = _length - _position;
            if (remaining <= 0) return 0;
            if (count > remaining) count = (int)remaining;
            _baseStream.Seek(_offset + _position, SeekOrigin.Begin);
            int read = _baseStream.Read(buffer, offset, count);
            _position += read;
            return read;
        }

        public override long Seek(long offset, SeekOrigin origin)
        {
            long next = origin == SeekOrigin.Begin ? offset : (origin == SeekOrigin.Current ? _position + offset : _length + offset);
            if (next < 0) next = 0;
            if (next > _length) next = _length;
            _position = next;
            return _position;
        }

        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int offset, int count) { throw new NotSupportedException(); }
    }

    internal sealed class LockEntry
    {
        public int Pid;
        public string ProcessName;
        public string Path;
        public string Reason;
    }

    internal static class RestartManagerLocks
    {
        private const int CCH_RM_MAX_APP_NAME = 255;
        private const int CCH_RM_MAX_SVC_NAME = 63;
        private const int ERROR_MORE_DATA = 234;

        [StructLayout(LayoutKind.Sequential)]
        private struct RM_UNIQUE_PROCESS
        {
            public int dwProcessId;
            public System.Runtime.InteropServices.ComTypes.FILETIME ProcessStartTime;
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct RM_PROCESS_INFO
        {
            public RM_UNIQUE_PROCESS Process;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = CCH_RM_MAX_APP_NAME + 1)]
            public string strAppName;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = CCH_RM_MAX_SVC_NAME + 1)]
            public string strServiceShortName;
            public int ApplicationType;
            public uint AppStatus;
            public uint TSSessionId;
            [MarshalAs(UnmanagedType.Bool)]
            public bool bRestartable;
        }

        [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)]
        private static extern int RmStartSession(out uint pSessionHandle, int dwSessionFlags, StringBuilder strSessionKey);

        [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)]
        private static extern int RmRegisterResources(
            uint pSessionHandle, uint nFiles, string[] rgsFileNames,
            uint nApplications, [In] RM_UNIQUE_PROCESS[] rgApplications,
            uint nServices, string[] rgsServiceNames);

        [DllImport("rstrtmgr.dll")]
        private static extern int RmGetList(
            uint dwSessionHandle, out uint pnProcInfoNeeded, ref uint pnProcInfo,
            [In, Out] RM_PROCESS_INFO[] rgAffectedApps, ref uint lpdwRebootReasons);

        [DllImport("rstrtmgr.dll")]
        private static extern int RmEndSession(uint pSessionHandle);

        private static bool IsFileLocked(string filePath)
        {
            try
            {
                using (var fs = new FileStream(filePath, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
                {
                    return false;
                }
            }
            catch (IOException) { return true; }
            catch (UnauthorizedAccessException) { return true; }
            catch { return false; }
        }

        public static List<LockEntry> DetectActiveLocks(string installDir)
        {
            var found = new List<LockEntry>();
            if (string.IsNullOrWhiteSpace(installDir) || !Directory.Exists(installDir)) return found;

            string selfPath = Path.GetFullPath(Application.ExecutablePath);
            int selfPid = Process.GetCurrentProcess().Id;
            string[] relCandidates = new[]
            {
                "科研图匠 SciFigureStudio.exe",
                "Uninstall.exe",
                @"runtime\python.exe",
                @"runtime\pythonw.exe",
                @"runtime\python313.dll",
            };

            var lockedFiles = new List<string>();
            for (int i = 0; i < relCandidates.Length; i++)
            {
                string fp = Path.Combine(installDir, relCandidates[i]);
                if (File.Exists(fp) && !string.Equals(Path.GetFullPath(fp), selfPath, StringComparison.OrdinalIgnoreCase))
                {
                    if (IsFileLocked(fp)) lockedFiles.Add(fp);
                }
            }

            foreach (string fp in lockedFiles)
            {
                uint handle;
                var key = new StringBuilder(Guid.NewGuid().ToString("N"));
                if (RmStartSession(out handle, 0, key) != 0)
                {
                    found.Add(new LockEntry { Pid = 0, ProcessName = "unknown", Path = fp, Reason = "file-locked" });
                    continue;
                }
                bool attributed = false;
                try
                {
                    if (RmRegisterResources(handle, 1, new[] { fp }, 0, null, 0, null) == 0)
                    {
                        uint needed = 0, count = 0, reboot = 0;
                        int rc = RmGetList(handle, out needed, ref count, null, ref reboot);
                        if (rc == ERROR_MORE_DATA && needed > 0)
                        {
                            var infos = new RM_PROCESS_INFO[needed];
                            count = needed;
                            if (RmGetList(handle, out needed, ref count, infos, ref reboot) == 0)
                            {
                                for (int j = 0; j < count; j++)
                                {
                                    int pid = infos[j].Process.dwProcessId;
                                    if (pid <= 0 || pid == selfPid) continue;
                                    attributed = true;
                                    found.Add(new LockEntry
                                    {
                                        Pid = pid,
                                        ProcessName = string.IsNullOrWhiteSpace(infos[j].strAppName) ? "process" : infos[j].strAppName,
                                        Path = fp,
                                        Reason = "restart-manager-lock",
                                    });
                                }
                            }
                        }
                    }
                }
                catch { }
                finally { try { RmEndSession(handle); } catch { } }

                if (!attributed)
                {
                    found.Add(new LockEntry { Pid = 0, ProcessName = "unknown", Path = fp, Reason = "file-locked" });
                }
            }
            return found;
        }
    }

    internal sealed class InstallConfig
    {
        public const string AppDisplayName = "科研图匠 · SciFigureStudio";
        public const string MainExeName = "科研图匠 SciFigureStudio.exe";
        public const string AppVersion = "4.0.0";
        public const string AppPublisher = "SciFigureStudio";
        public const string UninstallRegKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\SciFigureStudio";

        public string InstallDir;
        public bool CreateDesktopShortcut = true;
        public bool CreateStartMenuShortcut = true;
        public bool AutoRegisterMcp = true;
        public bool LaunchAfterInstall = true;
        public bool Silent = false;
        public bool UninstallMode = false;
        public bool SkipRegistry = false;
        public bool SkipShutdown = false;
        public bool CheckLocksMode = false;
        public string RenderPreviewPath = "";

        public InstallConfig()
        {
            string envLocal = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            string localBase = !string.IsNullOrWhiteSpace(envLocal)
                ? envLocal.Trim()
                : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            InstallDir = Path.Combine(localBase, "Programs", "SciFigureStudio");
        }
    }

    internal sealed class InstallProgress
    {
        public int StepIndex;
        public int Percent;
        public string StageTitle;
        public string DetailLine;
        public string MetaNote;
        public string LogLine;
    }

    internal static class InstallerCore
    {
        private static readonly byte[] FooterMagic = Encoding.ASCII.GetBytes("SFSZIP01");

        public static string FormatBytes(long bytes)
        {
            double b = Math.Max(0, bytes);
            if (b >= 1024d * 1024d * 1024d) return string.Format(CultureInfo.InvariantCulture, "{0:0.1} GB", b / (1024d * 1024d * 1024d));
            if (b >= 1024d * 1024d) return string.Format(CultureInfo.InvariantCulture, "{0:0.0} MB", b / (1024d * 1024d));
            return string.Format(CultureInfo.InvariantCulture, "{0:0} KB", b / 1024d);
        }

        public static string FormatElapsed(TimeSpan ts)
        {
            return string.Format(CultureInfo.InvariantCulture, "{0:00}:{1:00}", (int)ts.TotalMinutes, ts.Seconds);
        }

        public static bool TryReadPayloadBounds(string exePath, out long payloadOffset, out long payloadLength)
        {
            payloadOffset = 0;
            payloadLength = 0;
            try
            {
                using (var fs = new FileStream(exePath, FileMode.Open, FileAccess.Read, FileShare.Read))
                {
                    if (fs.Length < 24) return false;
                    fs.Seek(-24, SeekOrigin.End);
                    byte[] footer = new byte[24];
                    if (fs.Read(footer, 0, 24) != 24) return false;
                    for (int i = 0; i < 8; i++)
                    {
                        if (footer[16 + i] != FooterMagic[i]) return false;
                    }
                    long off = BitConverter.ToInt64(footer, 0);
                    long len = BitConverter.ToInt64(footer, 8);
                    if (off <= 0 || len <= 0 || off + len + 24 != fs.Length) return false;
                    payloadOffset = off;
                    payloadLength = len;
                    return true;
                }
            }
            catch { return false; }
        }

        public static void ShutdownRunningStudio(int port)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(string.Format("http://127.0.0.1:{0}/api/shutdown", port));
                req.Proxy = null;
                req.Timeout = 1500;
                req.Method = "POST";
                req.ContentType = "application/json";
                byte[] body = Encoding.UTF8.GetBytes("{}");
                req.ContentLength = body.Length;
                using (Stream st = req.GetRequestStream()) st.Write(body, 0, body.Length);
                using (var resp = (HttpWebResponse)req.GetResponse()) resp.Close();
                Thread.Sleep(600);
            }
            catch { }
        }

        private static string DetectSingleRootPrefix(ZipArchive zip)
        {
            string firstTop = null;
            foreach (ZipArchiveEntry entry in zip.Entries)
            {
                string norm = entry.FullName.Replace('/', '\\').TrimStart('\\');
                int slash = norm.IndexOf('\\');
                if (slash <= 0) return "";
                string top = norm.Substring(0, slash + 1);
                if (firstTop == null) firstTop = top;
                else if (!string.Equals(firstTop, top, StringComparison.OrdinalIgnoreCase)) return "";
            }
            return firstTop ?? "";
        }

        private static void CreateShortcut(string lnkPath, string targetExe, string args, string workDir, string iconLoc, string desc)
        {
            string dir = Path.GetDirectoryName(lnkPath);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object sc = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { lnkPath });
            Type t = sc.GetType();
            t.InvokeMember("TargetPath", BindingFlags.SetProperty, null, sc, new object[] { targetExe });
            t.InvokeMember("Arguments", BindingFlags.SetProperty, null, sc, new object[] { args ?? "" });
            t.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, sc, new object[] { workDir });
            t.InvokeMember("Description", BindingFlags.SetProperty, null, sc, new object[] { desc });
            t.InvokeMember("IconLocation", BindingFlags.SetProperty, null, sc, new object[] { iconLoc });
            t.InvokeMember("Save", BindingFlags.InvokeMethod, null, sc, null);
        }

        public static void RunInstall(string selfExe, InstallConfig cfg, Action<InstallProgress> report, CancellationToken token)
        {
            Action<int, int, string, string, string, string> emit = (step, pct, title, detail, meta, log) =>
            {
                if (report != null)
                {
                    report(new InstallProgress
                    {
                        StepIndex = step,
                        Percent = pct,
                        StageTitle = title,
                        DetailLine = detail,
                        MetaNote = meta,
                        LogLine = log,
                    });
                }
            };

            long payloadOffset, payloadLength;
            if (!TryReadPayloadBounds(selfExe, out payloadOffset, out payloadLength))
            {
                throw new InvalidOperationException("安装包载荷校验失败（未检测到完整的离线数据包）。");
            }

            string fullTarget = Path.GetFullPath(cfg.InstallDir.Trim()).TrimEnd('\\', '/');
            if (fullTarget.Length < 5)
            {
                throw new InvalidOperationException("安装路径不安全，请选择具体文件夹。");
            }

            token.ThrowIfCancellationRequested();
            emit(0, 4, "准备安装目录与运行环境检查", "正在检测旧版实例与文件占用…", "校验包载荷 " + FormatBytes(payloadLength), "校验安装包成功，载荷大小 " + FormatBytes(payloadLength));

            if (!cfg.SkipShutdown)
            {
                ShutdownRunningStudio(8788);
            }

            List<LockEntry> locks = RestartManagerLocks.DetectActiveLocks(fullTarget);
            if (locks.Count > 0)
            {
                var sb = new StringBuilder("检测到以下进程正在占用目标目录文件，请先关闭后再试：\n");
                foreach (LockEntry lk in locks)
                {
                    sb.AppendFormat(" - PID {0} ({1}): {2}\n", lk.Pid, lk.ProcessName, Path.GetFileName(lk.Path));
                }
                throw new IOException(sb.ToString().TrimEnd());
            }

            Directory.CreateDirectory(fullTarget);
            emit(1, 8, "正在释放离线运行环境与科研素材库", "正在解压原生桌面壳、独立 Python 3.13 与 104 套模板 / 120 套图表…", "准备释放文件", "目标目录就绪：" + fullTarget);

            using (var fs = new FileStream(selfExe, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var slice = new SliceStream(fs, payloadOffset, payloadLength))
            using (var zip = new ZipArchive(slice, ZipArchiveMode.Read, true))
            {
                int total = Math.Max(1, zip.Entries.Count);
                int idx = 0;
                string rootPrefix = DetectSingleRootPrefix(zip);

                foreach (ZipArchiveEntry entry in zip.Entries)
                {
                    token.ThrowIfCancellationRequested();
                    idx++;
                    string rel = entry.FullName.Replace('/', '\\');
                    if (!string.IsNullOrEmpty(rootPrefix) && rel.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase))
                        rel = rel.Substring(rootPrefix.Length);
                    rel = rel.TrimStart('\\');
                    if (string.IsNullOrEmpty(rel)) continue;
                    if (string.Equals(rel, ".portable", StringComparison.OrdinalIgnoreCase)) continue;

                    string destPath = Path.GetFullPath(Path.Combine(fullTarget, rel));
                    if (!destPath.StartsWith(fullTarget + "\\", StringComparison.OrdinalIgnoreCase) &&
                        !string.Equals(destPath, fullTarget, StringComparison.OrdinalIgnoreCase))
                    {
                        throw new InvalidOperationException("检测到非法压缩路径（Zip-Slip 拦截）：" + entry.FullName);
                    }

                    if (entry.FullName.EndsWith("/") || entry.FullName.EndsWith("\\"))
                    {
                        Directory.CreateDirectory(destPath);
                    }
                    else
                    {
                        string parent = Path.GetDirectoryName(destPath);
                        if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
                        using (Stream src = entry.Open())
                        using (var dst = new FileStream(destPath, FileMode.Create, FileAccess.Write, FileShare.None))
                        {
                            src.CopyTo(dst);
                        }
                    }

                    if (idx % 30 == 0 || idx == total)
                    {
                        int pct = 8 + (int)((idx * 76L) / total);
                        emit(1, Math.Min(84, pct), "正在释放离线运行环境与科研素材库",
                            "释放中：" + Path.GetFileName(rel),
                            string.Format("已释放 {0}/{1} 项", idx, total),
                            idx == total ? string.Format("完成解压，共释放 {0} 个文件。", total) : "");
                    }
                }
            }

            token.ThrowIfCancellationRequested();
            emit(2, 88, "正在配置快捷方式与卸载入口", "生成独立轻量卸载程序与专属图标…", "配置桌面与系统项", "正在生成轻量 Uninstall.exe…");

            string uninstExe = Path.Combine(fullTarget, "Uninstall.exe");
            using (var srcFs = new FileStream(selfExe, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var dstFs = new FileStream(uninstExe, FileMode.Create, FileAccess.Write, FileShare.None))
            {
                byte[] buf = new byte[65536];
                long left = payloadOffset;
                while (left > 0)
                {
                    int toRead = (int)Math.Min(buf.Length, left);
                    int n = srcFs.Read(buf, 0, toRead);
                    if (n <= 0) break;
                    dstFs.Write(buf, 0, n);
                    left -= n;
                }
            }

            string mainExe = Path.Combine(fullTarget, InstallConfig.MainExeName);
            string icoPath = Path.Combine(fullTarget, "app", "SciFigureStudio.ico");
            string iconLoc = File.Exists(icoPath) ? (icoPath + ",0") : (mainExe + ",0");

            if (cfg.CreateDesktopShortcut)
            {
                string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                CreateShortcut(Path.Combine(desktop, "科研图匠.lnk"), mainExe, "", fullTarget, iconLoc, "科研图匠 · 离线矢量科研绘图桌面工作台");
                emit(2, 92, "正在配置快捷方式与卸载入口", "已创建桌面快捷方式", "桌面快捷方式就绪", "创建桌面快捷方式：科研图匠.lnk");
            }

            if (cfg.CreateStartMenuShortcut)
            {
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                string smDir = Path.Combine(programs, "科研图匠");
                CreateShortcut(Path.Combine(smDir, "科研图匠.lnk"), mainExe, "", fullTarget, iconLoc, "启动科研图匠桌面工作台");
                CreateShortcut(Path.Combine(smDir, "卸载科研图匠.lnk"), uninstExe, "/UNINSTALL", fullTarget, iconLoc, "卸载科研图匠");
                emit(2, 95, "正在配置快捷方式与卸载入口", "已写入开始菜单入口（手机同连可在软件内一键开启）", "开始菜单就绪", "写入开始菜单文件夹：科研图匠");
            }

            if (cfg.AutoRegisterMcp && !cfg.SkipRegistry)
            {
                string mcpNote = TryRegisterAntigravityMcp(fullTarget);
                if (!string.IsNullOrEmpty(mcpNote))
                {
                    emit(2, 97, "正在配置 Antigravity 画布联动", mcpNote, "MCP 配置完成", mcpNote);
                }
            }

            if (!cfg.SkipRegistry)
            {
                using (RegistryKey key = Registry.CurrentUser.CreateSubKey(InstallConfig.UninstallRegKey))
                {
                    if (key != null)
                    {
                        key.SetValue("DisplayName", InstallConfig.AppDisplayName);
                        key.SetValue("DisplayVersion", InstallConfig.AppVersion);
                        key.SetValue("Publisher", InstallConfig.AppPublisher);
                        key.SetValue("InstallLocation", fullTarget);
                        key.SetValue("DisplayIcon", iconLoc);
                        key.SetValue("UninstallString", "\"" + uninstExe + "\" /UNINSTALL");
                        key.SetValue("QuietUninstallString", "\"" + uninstExe + "\" /UNINSTALL /SILENT");
                        key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                        key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                    }
                }
                emit(2, 98, "正在配置快捷方式与卸载入口", "已注册当前用户应用卸载信息", "系统项写入完成", "写入 HKCU 卸载注册表项");
            }

            NativeDpiAndChrome.RefreshShellIcons();
            emit(3, 100, "安装完成 — 已准备就绪", "已自动刷新 Windows 桌面图标缓存，点击“完成”即可开启科研图匠。", "内置独立 Python 3.13 就绪", "安装全部完成，已刷新系统图标缓存。");
        }

        private static string TryRegisterAntigravityMcp(string installDir)
        {
            try
            {
                string agyExe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "agy", "bin", "agy.exe");
                if (!File.Exists(agyExe))
                {
                    string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
                    foreach (string dir in pathEnv.Split(';'))
                    {
                        if (string.IsNullOrWhiteSpace(dir)) continue;
                        string cand = Path.Combine(dir.Trim(), "agy.exe");
                        if (File.Exists(cand)) { agyExe = cand; break; }
                    }
                }
                if (!File.Exists(agyExe)) return "";
                string pyExe = Path.Combine(installDir, "runtime", "python.exe");
                string mcpPy = Path.Combine(installDir, "app", "mcp_server.py");
                if (!File.Exists(pyExe) || !File.Exists(mcpPy)) return "";
                var psi = new ProcessStartInfo
                {
                    FileName = agyExe,
                    Arguments = string.Format("mcp add sci-figure-studio -- \"{0}\" \"{1}\"", pyExe, mcpPy),
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };
                using (var p = Process.Start(psi))
                {
                    if (p != null && p.WaitForExit(12000) && p.ExitCode == 0)
                        return "已自动注册 Antigravity MCP 画布联动（sci-figure-studio）";
                }
            }
            catch { }
            return "";
        }

        public static void RunUninstall(InstallConfig cfg)
        {
            string fullTarget = Path.GetFullPath(cfg.InstallDir.Trim()).TrimEnd('\\', '/');
            if (fullTarget.Length < 5) throw new InvalidOperationException("卸载路径异常，已中止。");

            if (!cfg.SkipShutdown) ShutdownRunningStudio(8788);

            if (cfg.CreateDesktopShortcut)
            {
                string desk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "科研图匠.lnk");
                try { if (File.Exists(desk)) File.Delete(desk); } catch { }
            }
            if (cfg.CreateStartMenuShortcut)
            {
                string smDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "科研图匠");
                try { if (Directory.Exists(smDir)) Directory.Delete(smDir, true); } catch { }
            }
            if (!cfg.SkipRegistry)
            {
                try { Registry.CurrentUser.DeleteSubKeyTree(InstallConfig.UninstallRegKey, false); } catch { }
            }

            if (Directory.Exists(fullTarget))
            {
                string selfPath = Path.GetFullPath(Assembly.GetExecutingAssembly().Location);
                bool inside = selfPath.StartsWith(fullTarget + "\\", StringComparison.OrdinalIgnoreCase);
                foreach (string d in Directory.GetDirectories(fullTarget))
                {
                    try { Directory.Delete(d, true); } catch { }
                }
                foreach (string f in Directory.GetFiles(fullTarget))
                {
                    if (inside && string.Equals(Path.GetFullPath(f), selfPath, StringComparison.OrdinalIgnoreCase)) continue;
                    try { File.Delete(f); } catch { }
                }
                if (inside)
                {
                    string escaped = fullTarget.Replace("'", "''");
                    string ps = "Start-Sleep -Milliseconds 1200; Remove-Item -LiteralPath '" + escaped + "' -Recurse -Force -ErrorAction SilentlyContinue";
                    string enc = Convert.ToBase64String(Encoding.Unicode.GetBytes(ps));
                    string sysroot = Environment.GetEnvironmentVariable("SYSTEMROOT") ?? @"C:\Windows";
                    string psExe = Path.Combine(sysroot, @"System32\WindowsPowerShell\v1.0\powershell.exe");
                    var psi = new ProcessStartInfo
                    {
                        FileName = File.Exists(psExe) ? psExe : "powershell.exe",
                        Arguments = "-NoProfile -WindowStyle Hidden -EncodedCommand " + enc,
                        WindowStyle = ProcessWindowStyle.Hidden,
                        CreateNoWindow = true,
                        UseShellExecute = false,
                    };
                    try { Process.Start(psi); } catch { }
                }
                else
                {
                    try { Directory.Delete(fullTarget, true); } catch { }
                }
            }
            NativeDpiAndChrome.RefreshShellIcons();
        }
    }

    internal static class StudioGfx
    {
        public static GraphicsPath RoundedRect(RectangleF r, float radius)
        {
            var p = new GraphicsPath();
            if (r.Width <= 0.1f || r.Height <= 0.1f) { p.AddRectangle(r); return p; }
            float rad = Math.Max(0f, Math.Min(radius, Math.Min(r.Width, r.Height) / 2f));
            float d = rad * 2f;
            if (d <= 0.2f) { p.AddRectangle(r); return p; }
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }
    }

    internal sealed class StudioLogoBox : Control
    {
        public StudioLogoBox()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            g.Clear(Parent != null ? Parent.BackColor : Color.White);

            float pad = Math.Max(1.5f, Width * 0.04f);
            float sz = Math.Min(Width, Height) - pad * 2f;
            var rect = new RectangleF((Width - sz) / 2f, (Height - sz) / 2f, sz, sz);
            using (var path = StudioGfx.RoundedRect(rect, sz * 0.245f))
            using (var bg = new SolidBrush(Color.FromArgb(30, 38, 48)))
            {
                g.FillPath(bg, path);
            }

            // Canonical white wireframe isometric cube from app/web/index.html
            float cx = rect.X + sz / 2f;
            float cy = rect.Y + sz / 2f;
            float u = sz * 0.0258f;
            Func<float, float, PointF> pt = (x, y) => new PointF(cx + (x - 12f) * u, cy + (y - 12f) * u);
            using (var pen = new Pen(Color.White, Math.Max(1.8f, 2.1f * u)))
            {
                pen.StartCap = LineCap.Round;
                pen.EndCap = LineCap.Round;
                pen.LineJoin = LineJoin.Round;
                g.DrawPolygon(pen, new PointF[] { pt(12, 3), pt(21, 8.5f), pt(21, 15.5f), pt(12, 21), pt(3, 15.5f), pt(3, 8.5f) });
                g.DrawLine(pen, pt(12, 21), pt(12, 12));
                g.DrawLines(pen, new PointF[] { pt(21, 8.5f), pt(12, 12), pt(3, 8.5f) });
            }
        }
    }

    internal sealed class StudioCardPanel : Panel
    {
        public float CornerRadius = 10f;
        public Color BorderColor = Color.FromArgb(220, 225, 232);

        public StudioCardPanel()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
            BackColor = Color.White;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent != null ? Parent.BackColor : Color.FromArgb(246, 247, 249));
            var r = new RectangleF(0.5f, 0.5f, Math.Max(2f, Width - 1.5f), Math.Max(2f, Height - 1.5f));
            using (var p = StudioGfx.RoundedRect(r, CornerRadius))
            using (var fill = new SolidBrush(BackColor))
            using (var pen = new Pen(BorderColor, 1f))
            {
                g.FillPath(fill, p);
                g.DrawPath(pen, p);
            }
        }
    }

    internal sealed class StudioPillBadge : Control
    {
        public Color FillColor = Color.FromArgb(236, 248, 246);
        public Color BorderColor = Color.FromArgb(182, 226, 219);
        public Color TextColor = Color.FromArgb(15, 118, 110);

        public StudioPillBadge()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        }

        public void SizeToFit(float dpi, int padX, int hLogical)
        {
            float sc = dpi > 0.5f ? dpi : 1f;
            int h = Math.Max(18, (int)Math.Round(hLogical * sc));
            int w;
            using (var bmp = new Bitmap(1, 1))
            using (var g = Graphics.FromImage(bmp))
            {
                SizeF sz = g.MeasureString(Text ?? "", Font);
                w = (int)Math.Ceiling(sz.Width) + (int)Math.Round(padX * 2f * sc);
            }
            Size = new Size(Math.Max(h + 8, w), h);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            g.Clear(Parent != null ? Parent.BackColor : Color.White);
            var r = new RectangleF(0.5f, 0.5f, Math.Max(2f, Width - 1.5f), Math.Max(2f, Height - 1.5f));
            using (var p = StudioGfx.RoundedRect(r, r.Height / 2f))
            using (var fill = new SolidBrush(FillColor))
            using (var pen = new Pen(BorderColor, 1f))
            using (var tb = new SolidBrush(TextColor))
            using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center, FormatFlags = StringFormatFlags.NoWrap })
            {
                g.FillPath(fill, p);
                g.DrawPath(pen, p);
                g.DrawString(Text ?? "", Font, tb, r, sf);
            }
        }
    }

    internal enum StudioBtnStyle { Primary, Secondary, Ghost }

    internal sealed class StudioButton : Control, IButtonControl
    {
        public StudioBtnStyle ButtonStyle = StudioBtnStyle.Secondary;
        public bool SuccessMode = false;
        public bool PillShape = false;
        public float CornerRadius = 9f;
        private bool _hovered, _pressed;
        private DialogResult _dialogResult = DialogResult.None;

        public DialogResult DialogResult { get { return _dialogResult; } set { _dialogResult = value; } }

        public StudioButton()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.Selectable | ControlStyles.StandardClick, true);
            TabStop = true;
            Cursor = Cursors.Hand;
        }

        public void NotifyDefault(bool value) { Invalidate(); }
        public void PerformClick() { if (Enabled && Visible) OnClick(EventArgs.Empty); }

        protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); if (Enabled) { _hovered = true; Invalidate(); } }
        protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); _hovered = false; _pressed = false; Invalidate(); }
        protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); if (Enabled && e.Button == MouseButtons.Left) { Focus(); _pressed = true; Invalidate(); } }
        protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); if (_pressed) { _pressed = false; Invalidate(); } }
        protected override void OnEnabledChanged(EventArgs e) { base.OnEnabledChanged(e); Cursor = Enabled ? Cursors.Hand : Cursors.Default; Invalidate(); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            Color pBg = Parent != null ? Parent.BackColor : Color.FromArgb(246, 247, 249);
            g.Clear(pBg);

            var r = new RectangleF(1f, 1f, Math.Max(2f, Width - 2.5f), Math.Max(2f, Height - 2.5f));
            float rad = PillShape ? (r.Height / 2f) : CornerRadius;
            Color fillCol = pBg, borderCol = Color.Transparent, textCol = Color.FromArgb(24, 28, 36);
            bool drawFill = true, drawBorder = false;

            if (ButtonStyle == StudioBtnStyle.Primary)
            {
                if (!Enabled) { fillCol = Color.FromArgb(148, 189, 184); textCol = Color.White; }
                else if (SuccessMode) { fillCol = _hovered ? Color.FromArgb(12, 102, 74) : Color.FromArgb(16, 122, 89); textCol = Color.White; }
                else { fillCol = _pressed ? Color.FromArgb(11, 88, 82) : (_hovered ? Color.FromArgb(13, 102, 95) : Color.FromArgb(15, 118, 110)); textCol = Color.White; }
            }
            else if (ButtonStyle == StudioBtnStyle.Secondary)
            {
                drawBorder = true;
                if (!Enabled) { fillCol = Color.FromArgb(244, 246, 248); borderCol = Color.FromArgb(224, 228, 234); textCol = Color.FromArgb(156, 166, 180); }
                else { fillCol = _pressed ? Color.FromArgb(232, 236, 242) : (_hovered ? Color.FromArgb(241, 244, 248) : Color.White); borderCol = _hovered ? Color.FromArgb(182, 192, 206) : Color.FromArgb(210, 216, 226); }
            }
            else
            {
                drawFill = _hovered || _pressed;
                fillCol = _pressed ? Color.FromArgb(226, 236, 235) : Color.FromArgb(236, 246, 245);
                textCol = Enabled ? Color.FromArgb(15, 118, 110) : Color.FromArgb(156, 166, 180);
            }

            using (var p = StudioGfx.RoundedRect(r, rad))
            {
                if (drawFill) using (var fb = new SolidBrush(fillCol)) g.FillPath(fb, p);
                if (drawBorder) using (var bp = new Pen(borderCol, 1f)) g.DrawPath(bp, p);
            }
            using (var tb = new SolidBrush(textCol))
            using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center, FormatFlags = StringFormatFlags.NoWrap })
            {
                g.DrawString(Text ?? "", Font, tb, r, sf);
            }
        }
    }

    internal sealed class StudioTextBox : Panel
    {
        private readonly TextBox _inner;
        private readonly float _dpi;
        public float CornerRadius;
        private bool _focused, _hovered;
        public new event EventHandler TextChanged;

        public override string Text { get { return _inner.Text; } set { _inner.Text = value ?? ""; } }

        public StudioTextBox(float dpi)
        {
            _dpi = dpi > 0.5f ? dpi : 1f;
            CornerRadius = 9f * _dpi;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
            BackColor = Color.White;
            Cursor = Cursors.IBeam;

            _inner = new TextBox { BorderStyle = BorderStyle.None, BackColor = Color.White, ForeColor = Color.FromArgb(24, 28, 36), Font = new Font("Microsoft YaHei UI", 9.25f) };
            _inner.GotFocus += (s, e) => { _focused = true; Invalidate(); };
            _inner.LostFocus += (s, e) => { _focused = false; Invalidate(); };
            _inner.TextChanged += (s, e) => { if (TextChanged != null) TextChanged(this, e); };
            Controls.Add(_inner);
            Resize += (s, e) => LayoutInner();
        }

        private void LayoutInner()
        {
            int padX = Math.Max(8, (int)Math.Round(11f * _dpi));
            int y = Math.Max(2, (Height - _inner.PreferredHeight) / 2);
            _inner.Location = new Point(padX, y);
            _inner.Width = Math.Max(10, Width - padX * 2);
        }

        protected override void OnEnabledChanged(EventArgs e)
        {
            base.OnEnabledChanged(e);
            _inner.ReadOnly = !Enabled;
            _inner.BackColor = Enabled ? Color.White : Color.FromArgb(246, 247, 249);
            _inner.ForeColor = Enabled ? Color.FromArgb(24, 28, 36) : Color.FromArgb(132, 144, 160);
            Invalidate();
        }

        protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); _hovered = true; Invalidate(); }
        protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); _hovered = false; Invalidate(); }
        protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); if (Enabled) _inner.Focus(); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent != null ? Parent.BackColor : Color.White);
            Color fill = Enabled ? Color.White : Color.FromArgb(246, 247, 249);
            Color border = !Enabled ? Color.FromArgb(224, 228, 234) : (_focused ? Color.FromArgb(15, 118, 110) : (_hovered ? Color.FromArgb(174, 186, 200) : Color.FromArgb(210, 216, 226)));
            var r = new RectangleF(0.75f, 0.75f, Math.Max(2f, Width - 2f), Math.Max(2f, Height - 2f));
            using (var p = StudioGfx.RoundedRect(r, CornerRadius))
            using (var fb = new SolidBrush(fill))
            using (var bp = new Pen(border, _focused ? 1.4f : 1f))
            {
                g.FillPath(fb, p);
                g.DrawPath(bp, p);
            }
        }
    }

    internal sealed class StudioCheckBox : Control
    {
        private readonly float _dpi;
        private bool _checked, _hovered;
        public bool Checked { get { return _checked; } set { if (_checked != value) { _checked = value; Invalidate(); } } }

        public StudioCheckBox(float dpi)
        {
            _dpi = dpi > 0.5f ? dpi : 1f;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.Selectable | ControlStyles.StandardClick, true);
            TabStop = true;
            Cursor = Cursors.Hand;
        }

        protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); if (Enabled) { _hovered = true; Invalidate(); } }
        protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); _hovered = false; Invalidate(); }
        protected override void OnClick(EventArgs e) { base.OnClick(e); if (Enabled) Checked = !Checked; }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            g.Clear(Parent != null ? Parent.BackColor : Color.White);

            float sz = 16f * _dpi;
            var box = new RectangleF(2f, (Height - sz) / 2f, sz, sz);
            float rad = 4.5f * _dpi;

            if (_checked)
            {
                Color fc = !Enabled ? Color.FromArgb(164, 198, 194) : (_hovered ? Color.FromArgb(13, 102, 95) : Color.FromArgb(15, 118, 110));
                using (var bp = StudioGfx.RoundedRect(box, rad))
                using (var fb = new SolidBrush(fc)) g.FillPath(fb, bp);
                using (var cp = new Pen(Color.White, Math.Max(1.7f, 1.8f * _dpi)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
                {
                    g.DrawLines(cp, new PointF[]
                    {
                        new PointF(box.X + sz * 0.24f, box.Y + sz * 0.52f),
                        new PointF(box.X + sz * 0.43f, box.Y + sz * 0.72f),
                        new PointF(box.X + sz * 0.77f, box.Y + sz * 0.30f),
                    });
                }
            }
            else
            {
                Color bc = !Enabled ? Color.FromArgb(218, 224, 232) : (_hovered ? Color.FromArgb(15, 118, 110) : Color.FromArgb(190, 198, 210));
                using (var bp = StudioGfx.RoundedRect(box, rad))
                using (var fb = new SolidBrush(Color.White))
                using (var pen = new Pen(bc, 1.2f)) { g.FillPath(fb, bp); g.DrawPath(pen, bp); }
            }

            float tx = box.Right + 8f * _dpi;
            using (var tb = new SolidBrush(Enabled ? Color.FromArgb(24, 28, 36) : Color.FromArgb(132, 144, 160)))
            using (var sf = new StringFormat { Alignment = StringAlignment.Near, LineAlignment = StringAlignment.Center, FormatFlags = StringFormatFlags.NoWrap, Trimming = StringTrimming.EllipsisCharacter })
            {
                g.DrawString(Text ?? "", Font, tb, new RectangleF(tx, 0.5f, Math.Max(10f, Width - tx - 2f), Height), sf);
            }
        }
    }

    internal sealed class StudioProgressBar : Control
    {
        private int _value;
        private bool _active;
        private float _sweep;
        private readonly System.Windows.Forms.Timer _timer;

        public int Value { get { return _value; } set { int v = Math.Max(0, Math.Min(100, value)); if (_value != v) { _value = v; Invalidate(); } } }
        public bool Active { get { return _active; } set { _active = value; if (_active) _timer.Start(); else _timer.Stop(); Invalidate(); } }

        public StudioProgressBar()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
            Height = 10;
            _timer = new System.Windows.Forms.Timer { Interval = 26 };
            _timer.Tick += (s, e) => { _sweep = (_sweep + 0.03f) % 1f; Invalidate(); };
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && _timer != null) { _timer.Stop(); _timer.Dispose(); }
            base.Dispose(disposing);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent != null ? Parent.BackColor : Color.White);
            var rect = new RectangleF(0.5f, 1f, Math.Max(2f, Width - 1f), Math.Max(4f, Height - 2f));
            float rad = rect.Height / 2f;
            using (var tp = StudioGfx.RoundedRect(rect, rad))
            using (var tb = new SolidBrush(Color.FromArgb(232, 236, 242)))
            using (var pen = new Pen(Color.FromArgb(212, 218, 226), 1f))
            {
                g.FillPath(tb, tp);
                if (_value > 0)
                {
                    float fw = Math.Max(rect.Height, rect.Width * (_value / 100f));
                    var fr = new RectangleF(rect.X, rect.Y, Math.Min(rect.Width, fw), rect.Height);
                    Color fc = _value >= 100 ? Color.FromArgb(16, 122, 89) : Color.FromArgb(15, 118, 110);
                    var prev = g.Save();
                    g.SetClip(tp);
                    using (var fp = StudioGfx.RoundedRect(fr, rad))
                    using (var fb = new SolidBrush(fc)) g.FillPath(fb, fp);
                    if (_active && _value < 100 && fr.Width > 24f)
                    {
                        float sw = Math.Max(28f, fr.Width * 0.28f);
                        float sx = fr.X - sw + (fr.Width + sw) * _sweep;
                        var sr = new RectangleF(sx, fr.Y, sw, fr.Height);
                        using (var sb = new LinearGradientBrush(sr, Color.FromArgb(0, 255, 255, 255), Color.FromArgb(84, 255, 255, 255), 0f))
                            g.FillRectangle(sb, sr);
                    }
                    g.Restore(prev);
                }
                g.DrawPath(pen, tp);
            }
        }
    }

    internal sealed class StudioStepBar : Control
    {
        private static readonly string[] Labels = new[] { "准备目录", "释放文件", "配置入口", "完成" };
        private int _step;
        private bool _done;
        private readonly float _dpi;

        public int CurrentStep { get { return _step; } set { int v = Math.Max(0, Math.Min(Labels.Length - 1, value)); if (_step != v) { _step = v; Invalidate(); } } }
        public bool Completed { get { return _done; } set { if (_done != value) { _done = value; Invalidate(); } } }

        public StudioStepBar(float dpi)
        {
            _dpi = dpi > 0.5f ? dpi : 1f;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            g.Clear(Parent != null ? Parent.BackColor : Color.FromArgb(246, 247, 249));

            int count = Labels.Length;
            float d = 22f * _dpi, gap = 7f * _dpi, pad = 10f * _dpi, cy = Height / 2f;
            Color colAct = Color.FromArgb(15, 118, 110);
            Color colDone = Color.FromArgb(16, 122, 89);
            Color colMuted = Color.FromArgb(132, 144, 160);
            Color colBorder = Color.FromArgb(206, 213, 223);
            Color colRail = Color.FromArgb(218, 224, 232);

            using (var nf = new Font("Consolas", 8.5f, FontStyle.Bold))
            using (var rf = new Font("Microsoft YaHei UI", 8.8f, FontStyle.Regular))
            using (var bf = new Font("Microsoft YaHei UI", 8.8f, FontStyle.Bold))
            using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
            {
                var widths = new float[count];
                var sizes = new SizeF[count];
                float totalW = 0f;
                for (int i = 0; i < count; i++)
                {
                    bool bold = (_done && i == count - 1) || (!_done && i == _step);
                    sizes[i] = g.MeasureString(Labels[i], bold ? bf : rf);
                    widths[i] = d + gap + sizes[i].Width;
                    totalW += widths[i];
                }
                float side = 4f * _dpi;
                float avail = Width - side * 2f;
                float sp = count > 1 ? Math.Max(8f * _dpi, (avail - totalW) / (count - 1)) : 0f;
                if (totalW + sp * (count - 1) > avail && count > 1)
                    sp = Math.Max(4f * _dpi, (avail - totalW) / (count - 1));
                var lxs = new float[count];
                var rxs = new float[count];
                float cx = side;
                for (int i = 0; i < count; i++) { lxs[i] = cx; rxs[i] = cx + widths[i]; cx = rxs[i] + sp; }

                for (int i = 0; i < count - 1; i++)
                {
                    float x1 = rxs[i] + pad, x2 = lxs[i + 1] - pad;
                    if (x2 > x1 + 4f)
                    {
                        bool passed = _done || i < _step;
                        using (var pen = new Pen(passed ? colDone : colRail, Math.Max(1.5f, 1.5f * _dpi))) g.DrawLine(pen, x1, cy, x2, cy);
                    }
                }
                for (int i = 0; i < count; i++)
                {
                    bool isDone = _done || i < _step;
                    bool isAct = !_done && i == _step;
                    var cr = new RectangleF(lxs[i], cy - d / 2f, d, d);
                    if (isDone)
                    {
                        using (var fb = new SolidBrush(colDone)) g.FillEllipse(fb, cr);
                        using (var cp = new Pen(Color.White, Math.Max(1.7f, 1.8f * _dpi)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
                        {
                            g.DrawLines(cp, new PointF[]
                            {
                                new PointF(cr.X + d * 0.27f, cr.Y + d * 0.52f),
                                new PointF(cr.X + d * 0.44f, cr.Y + d * 0.69f),
                                new PointF(cr.X + d * 0.74f, cr.Y + d * 0.34f),
                            });
                        }
                    }
                    else if (isAct)
                    {
                        using (var fb = new SolidBrush(colAct)) g.FillEllipse(fb, cr);
                        using (var tb = new SolidBrush(Color.White)) g.DrawString((i + 1).ToString(CultureInfo.InvariantCulture), nf, tb, cr, sf);
                    }
                    else
                    {
                        using (var fb = new SolidBrush(Color.White))
                        using (var bp = new Pen(colBorder, Math.Max(1.2f, 1.2f * _dpi)))
                        using (var tb = new SolidBrush(colMuted))
                        {
                            g.FillEllipse(fb, cr);
                            g.DrawEllipse(bp, cr);
                            g.DrawString((i + 1).ToString(CultureInfo.InvariantCulture), nf, tb, cr, sf);
                        }
                    }
                    Color lc = isDone ? colDone : (isAct ? colAct : colMuted);
                    using (var lb = new SolidBrush(lc))
                        g.DrawString(Labels[i], (isAct || (_done && i == count - 1)) ? bf : rf, lb, cr.Right + gap, cy - sizes[i].Height / 2f);
                }
            }
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly string _selfExe;
        private readonly InstallConfig _cfg;
        private readonly float _dpi;
        private readonly StudioStepBar _stepBar;
        private readonly StudioTextBox _dirBox;
        private readonly StudioButton _btnBrowse;
        private readonly Label _diskLbl;
        private readonly StudioCheckBox _chkDesk;
        private readonly StudioCheckBox _chkStart;
        private readonly StudioCheckBox _chkMcp;
        private readonly StudioCheckBox _chkLaunch;
        private readonly StudioProgressBar _bar;
        private readonly Label _stageLbl;
        private readonly Label _detailLbl;
        private readonly Label _pctLbl;
        private readonly Label _metaLbl;
        private readonly StudioButton _btnLog;
        private readonly StudioCardPanel _logPanel;
        private readonly TextBox _logBox;
        private readonly StudioButton _btnInstall;
        private readonly StudioButton _btnCancel;
        private readonly System.Windows.Forms.Timer _elapsedTimer;
        private readonly System.Windows.Forms.Timer _resizeTimer;
        private readonly Stopwatch _watch = new Stopwatch();
        private CancellationTokenSource _cts;
        private string _lastMeta = "";
        private bool _installing, _finished, _logExpanded;
        private int _targetH;

        private int S(int v) { return (int)Math.Round(v * _dpi); }

        public SetupForm(string selfExe, InstallConfig cfg)
        {
            _selfExe = selfExe;
            _cfg = cfg;
            _dpi = NativeDpiAndChrome.GetScale();
            _targetH = S(528);

            AutoScaleMode = AutoScaleMode.None;
            Text = "科研图匠 · SciFigureStudio v" + InstallConfig.AppVersion + " 安装向导";
            try { Icon = Icon.ExtractAssociatedIcon(selfExe); } catch { }
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(S(640), S(528));
            BackColor = Color.FromArgb(246, 247, 249);
            ForeColor = Color.FromArgb(24, 28, 36);
            Font = new Font("Microsoft YaHei UI", 9.25f);
            DoubleBuffered = true;

            // 1) Header
            var header = new Panel { Dock = DockStyle.Top, Height = S(78), BackColor = Color.White };
            var logo = new StudioLogoBox { Location = new Point(S(24), S(16)), Size = new Size(S(46), S(46)) };
            var titleLbl = new Label
            {
                Text = "科研图匠 · SciFigureStudio",
                Font = new Font("Microsoft YaHei UI", 13f, FontStyle.Bold),
                ForeColor = Color.FromArgb(24, 28, 36),
                BackColor = Color.White,
                AutoSize = true,
                Location = new Point(S(82), S(14)),
            };
            Size tSz = TextRenderer.MeasureText(titleLbl.Text, titleLbl.Font);
            var verBadge = new StudioPillBadge
            {
                Text = "v" + InstallConfig.AppVersion,
                Font = new Font("Consolas", 8.5f, FontStyle.Bold),
                Location = new Point(S(82) + tSz.Width + S(8), S(17)),
            };
            verBadge.SizeToFit(_dpi, 9, 21);

            var subLbl = new Label
            {
                Text = "离线矢量科研绘图桌面工作台 · 104 套顶刊模板 · 120 类图表 · 600 DPI / 原生 PPTX",
                Font = new Font("Microsoft YaHei UI", 8.6f),
                ForeColor = Color.FromArgb(90, 101, 119),
                BackColor = Color.White,
                AutoSize = true,
                Location = new Point(S(82), S(45)),
            };
            var hLine = new Panel { Dock = DockStyle.Bottom, Height = Math.Max(1, S(1)), BackColor = Color.FromArgb(224, 228, 234) };
            header.Controls.AddRange(new Control[] { logo, titleLbl, verBadge, subLbl, hLine });
            Controls.Add(header);

            // 2) Step Bar
            _stepBar = new StudioStepBar(_dpi) { Location = new Point(S(24), S(86)), Size = new Size(S(592), S(44)) };
            Controls.Add(_stepBar);

            // 3) Cardified Path & Options
            var cfgCard = new StudioCardPanel { Location = new Point(S(24), S(138)), Size = new Size(S(592), S(198)), CornerRadius = S(10) };
            var dirLbl = new Label { Text = "安装位置", Font = new Font("Microsoft YaHei UI", 9.25f, FontStyle.Bold), ForeColor = Color.FromArgb(36, 42, 54), BackColor = Color.White, AutoSize = true, Location = new Point(S(18), S(13)) };
            _diskLbl = new Label { Font = new Font("Microsoft YaHei UI", 8.5f), ForeColor = Color.FromArgb(90, 101, 119), BackColor = Color.White, TextAlign = ContentAlignment.MiddleRight, Location = new Point(S(136), S(12)), Size = new Size(S(438), S(20)), AutoEllipsis = true };
            _dirBox = new StudioTextBox(_dpi) { Text = cfg.InstallDir, Location = new Point(S(18), S(38)), Size = new Size(S(462), S(32)), CornerRadius = S(9) };
            _dirBox.TextChanged += (s, e) => UpdateDiskSpace();

            _btnBrowse = new StudioButton { Text = "浏览…", ButtonStyle = StudioBtnStyle.Secondary, CornerRadius = S(9), Font = new Font("Microsoft YaHei UI", 9f), Location = new Point(S(488), S(38)), Size = new Size(S(86), S(32)) };
            _btnBrowse.Click += (s, e) =>
            {
                using (var dlg = new FolderBrowserDialog { SelectedPath = _dirBox.Text, Description = "选择 科研图匠 安装目录" })
                {
                    if (dlg.ShowDialog(this) == DialogResult.OK && !string.IsNullOrWhiteSpace(dlg.SelectedPath))
                    {
                        string p = dlg.SelectedPath;
                        if (!p.EndsWith("SciFigureStudio", StringComparison.OrdinalIgnoreCase)) p = Path.Combine(p, "SciFigureStudio");
                        _dirBox.Text = p;
                    }
                }
            };

            var div = new Panel { Location = new Point(S(18), S(81)), Size = new Size(S(556), Math.Max(1, S(1))), BackColor = Color.FromArgb(232, 236, 242) };
            var optLbl = new Label { Text = "安装选项", Font = new Font("Microsoft YaHei UI", 9.25f, FontStyle.Bold), ForeColor = Color.FromArgb(36, 42, 54), BackColor = Color.White, AutoSize = true, Location = new Point(S(18), S(92)) };
            var rtBadge = new StudioPillBadge { Text = "已内置独立 Python 3.13（免联网）", Font = new Font("Microsoft YaHei UI", 8.2f, FontStyle.Bold) };
            rtBadge.SizeToFit(_dpi, 10, 22);
            rtBadge.Location = new Point(Math.Max(S(140), S(574) - rtBadge.Width), S(89));

            _chkDesk = new StudioCheckBox(_dpi) { Text = "创建桌面快捷方式", Checked = cfg.CreateDesktopShortcut, Font = new Font("Microsoft YaHei UI", 9.1f), Location = new Point(S(18), S(121)), Size = new Size(S(272), S(26)) };
            _chkStart = new StudioCheckBox(_dpi) { Text = "添加到“开始”菜单", Checked = cfg.CreateStartMenuShortcut, Font = new Font("Microsoft YaHei UI", 9.1f), Location = new Point(S(302), S(121)), Size = new Size(S(272), S(26)) };
            _chkMcp = new StudioCheckBox(_dpi) { Text = "自动注册 Antigravity MCP 联动", Checked = cfg.AutoRegisterMcp, Font = new Font("Microsoft YaHei UI", 9.1f), Location = new Point(S(18), S(155)), Size = new Size(S(272), S(26)) };
            _chkLaunch = new StudioCheckBox(_dpi) { Text = "安装完成后立即启动 科研图匠", Checked = cfg.LaunchAfterInstall, Font = new Font("Microsoft YaHei UI", 9.1f), Location = new Point(S(302), S(155)), Size = new Size(S(272), S(26)) };

            cfgCard.Controls.AddRange(new Control[] { dirLbl, _diskLbl, _dirBox, _btnBrowse, div, optLbl, rtBadge, _chkDesk, _chkStart, _chkMcp, _chkLaunch });
            Controls.Add(cfgCard);

            // 4) Status Card
            var stCard = new StudioCardPanel { Location = new Point(S(24), S(346)), Size = new Size(S(592), S(104)), CornerRadius = S(10) };
            _stageLbl = new Label { Text = "点击“立即安装”部署独立桌面工作台（内嵌 WebView2 窗口）。", Font = new Font("Microsoft YaHei UI", 9.25f, FontStyle.Bold), ForeColor = Color.FromArgb(24, 28, 36), BackColor = Color.White, Location = new Point(S(18), S(12)), Size = new Size(S(480), S(22)), AutoEllipsis = true };
            _pctLbl = new Label { Text = "0%", Font = new Font("Consolas", 10.5f, FontStyle.Bold), ForeColor = Color.FromArgb(15, 118, 110), BackColor = Color.White, TextAlign = ContentAlignment.MiddleRight, Location = new Point(S(502), S(11)), Size = new Size(S(72), S(22)) };
            _detailLbl = new Label { Text = "已内置独立 Python 3.13 运行时与离线图库，无需联网、无需管理员权限。", Font = new Font("Microsoft YaHei UI", 8.4f), ForeColor = Color.FromArgb(90, 101, 119), BackColor = Color.White, Location = new Point(S(18), S(36)), Size = new Size(S(556), S(18)), AutoEllipsis = true };
            _bar = new StudioProgressBar { Location = new Point(S(18), S(59)), Width = S(556), Height = Math.Max(8, S(10)), Value = 0 };
            _metaLbl = new Label { Text = "已耗时 00:00", Font = new Font("Consolas", 8.4f), ForeColor = Color.FromArgb(90, 101, 119), BackColor = Color.White, Location = new Point(S(18), S(75)), Size = new Size(S(426), S(20)), AutoEllipsis = true };
            _btnLog = new StudioButton { Text = "查看详细日志 ▾", ButtonStyle = StudioBtnStyle.Ghost, PillShape = true, Font = new Font("Microsoft YaHei UI", 8.4f), Location = new Point(S(452), S(72)), Size = new Size(S(122), S(24)) };
            _btnLog.Click += OnToggleLog;
            stCard.Controls.AddRange(new Control[] { _stageLbl, _pctLbl, _detailLbl, _bar, _metaLbl, _btnLog });
            Controls.Add(stCard);

            // 5) Collapsible Log Drawer
            _logPanel = new StudioCardPanel { Location = new Point(S(24), S(458)), Size = new Size(S(592), S(116)), BackColor = Color.FromArgb(248, 250, 252), BorderColor = Color.FromArgb(214, 220, 229), CornerRadius = S(10), Padding = new Padding(S(10), S(8), S(10), S(8)), Visible = false };
            _logBox = new TextBox { Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, WordWrap = false, ScrollBars = ScrollBars.Vertical, Font = new Font("Consolas", 8.4f), BackColor = Color.FromArgb(248, 250, 252), ForeColor = Color.FromArgb(44, 52, 66), BorderStyle = BorderStyle.None };
            _logPanel.Controls.Add(_logBox);
            Controls.Add(_logPanel);

            // 6) Footer
            var footer = new Panel { Dock = DockStyle.Bottom, Height = S(64), BackColor = BackColor };
            var fLine = new Panel { Dock = DockStyle.Top, Height = Math.Max(1, S(1)), BackColor = Color.FromArgb(224, 228, 234) };
            var fHint = new Label { Text = "免管理员权限 · 个人图稿独立存放在本地应用数据目录", Font = new Font("Microsoft YaHei UI", 8.4f), ForeColor = Color.FromArgb(124, 136, 154), BackColor = BackColor, AutoSize = true, Location = new Point(S(24), S(23)) };
            _btnInstall = new StudioButton { Text = "立即安装", ButtonStyle = StudioBtnStyle.Primary, CornerRadius = S(9), Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold), Location = new Point(S(392), S(14)), Size = new Size(S(120), S(36)) };
            _btnInstall.Click += OnInstallClick;
            _btnCancel = new StudioButton { Text = "取消", ButtonStyle = StudioBtnStyle.Secondary, CornerRadius = S(9), Font = new Font("Microsoft YaHei UI", 9.25f), Location = new Point(S(520), S(14)), Size = new Size(S(96), S(36)) };
            _btnCancel.Click += OnCancelClick;
            footer.Controls.AddRange(new Control[] { fLine, fHint, _btnInstall, _btnCancel });
            Controls.Add(footer);
            footer.BringToFront();

            AcceptButton = _btnInstall;
            CancelButton = _btnCancel;

            _elapsedTimer = new System.Windows.Forms.Timer { Interval = 500 };
            _elapsedTimer.Tick += (s, e) => { if (_installing && _watch.IsRunning) RefreshMeta(); };
            _resizeTimer = new System.Windows.Forms.Timer { Interval = 15 };
            _resizeTimer.Tick += OnResizeTick;
            UpdateDiskSpace();
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            NativeDpiAndChrome.ApplyStudioTitleBar(Handle);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                if (_elapsedTimer != null) { _elapsedTimer.Stop(); _elapsedTimer.Dispose(); }
                if (_resizeTimer != null) { _resizeTimer.Stop(); _resizeTimer.Dispose(); }
                if (_cts != null) { try { _cts.Dispose(); } catch { } }
            }
            base.Dispose(disposing);
        }

        private void UpdateDiskSpace()
        {
            string raw = (_dirBox.Text ?? "").Trim();
            if (string.IsNullOrEmpty(raw)) { _diskLbl.Text = "请输入有效安装路径"; return; }
            try
            {
                string root = Path.GetPathRoot(Path.GetFullPath(raw));
                var di = new DriveInfo(root);
                if (!di.IsReady) { _diskLbl.Text = "目标磁盘未就绪"; return; }
                long free = di.AvailableFreeSpace;
                bool low = free < 500L * 1024L * 1024L;
                _diskLbl.ForeColor = low ? Color.FromArgb(180, 83, 9) : Color.FromArgb(90, 101, 119);
                _diskLbl.Text = string.Format(CultureInfo.InvariantCulture, "{0} 可用空间：{1}{2}", root.TrimEnd('\\'), InstallerCore.FormatBytes(free), low ? "（建议 >= 500 MB）" : "");
            }
            catch { _diskLbl.Text = "无法检测剩余空间"; }
        }

        private void RefreshMeta()
        {
            string el = InstallerCore.FormatElapsed(_watch.Elapsed);
            _metaLbl.Text = string.IsNullOrEmpty(_lastMeta) ? ("已耗时 " + el) : (_lastMeta + " · 已耗时 " + el);
        }

        private void AppendLog(string line)
        {
            if (string.IsNullOrEmpty(line) || _logBox.IsDisposed) return;
            _logBox.AppendText("[" + DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture) + "] " + line + Environment.NewLine);
        }

        private void OnToggleLog(object sender, EventArgs e)
        {
            _logExpanded = !_logExpanded;
            _btnLog.Text = _logExpanded ? "收起详细日志 ▴" : "查看详细日志 ▾";
            _targetH = _logExpanded ? S(652) : S(528);
            if (_logExpanded) _logPanel.Visible = true;
            _resizeTimer.Start();
        }

        private void OnResizeTick(object sender, EventArgs e)
        {
            int cur = ClientSize.Height, diff = _targetH - cur, step = Math.Max(16, S(26));
            if (Math.Abs(diff) <= step)
            {
                ClientSize = new Size(S(640), _targetH);
                _resizeTimer.Stop();
                if (!_logExpanded) _logPanel.Visible = false;
                return;
            }
            ClientSize = new Size(S(640), cur + (diff > 0 ? step : -step));
        }

        private void SetInputsEnabled(bool en)
        {
            _dirBox.Enabled = en; _btnBrowse.Enabled = en;
            _chkDesk.Enabled = en; _chkStart.Enabled = en; _chkMcp.Enabled = en; _chkLaunch.Enabled = en;
        }

        private void OnCancelClick(object sender, EventArgs e)
        {
            if (!_installing) { Close(); return; }
            if (MessageBox.Show(this, "确定取消当前安装吗？后台解压会安全中止。", "取消安装", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
            {
                if (_cts != null) { try { _cts.Cancel(); } catch { } }
                _btnCancel.Enabled = false;
                _btnCancel.Text = "取消中…";
            }
        }

        private async void OnInstallClick(object sender, EventArgs e)
        {
            if (_finished)
            {
                if (_chkLaunch.Checked)
                {
                    string exe = Path.Combine(_cfg.InstallDir, InstallConfig.MainExeName);
                    if (File.Exists(exe))
                        try { Process.Start(new ProcessStartInfo { FileName = exe, WorkingDirectory = _cfg.InstallDir, UseShellExecute = true }); } catch { }
                }
                Close();
                return;
            }

            string target = (_dirBox.Text ?? "").Trim();
            if (string.IsNullOrEmpty(target))
            {
                MessageBox.Show(this, "请选择有效安装目录。", "安装向导", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            _cfg.InstallDir = target;
            _cfg.CreateDesktopShortcut = _chkDesk.Checked;
            _cfg.CreateStartMenuShortcut = _chkStart.Checked;
            _cfg.AutoRegisterMcp = _chkMcp.Checked;
            _cfg.LaunchAfterInstall = _chkLaunch.Checked;

            _installing = true;
            _lastMeta = "";
            _bar.Value = 0; _bar.Active = true;
            _pctLbl.Text = "0%";
            _logBox.Clear();
            AppendLog("开始安装 科研图匠 v" + InstallConfig.AppVersion + " -> " + _cfg.InstallDir);
            SetInputsEnabled(false);
            _btnInstall.Enabled = false; _btnInstall.Text = "安装中…";
            _btnCancel.Text = "取消安装";
            _watch.Restart(); _elapsedTimer.Start();
            _cts = new CancellationTokenSource();
            CancellationToken tok = _cts.Token;

            try
            {
                await Task.Run(() => InstallerCore.RunInstall(_selfExe, _cfg, prog =>
                {
                    if (IsDisposed || !IsHandleCreated) return;
                    try
                    {
                        BeginInvoke((Action)(() =>
                        {
                            _stepBar.CurrentStep = prog.StepIndex;
                            _stepBar.Completed = prog.StepIndex >= 3 && prog.Percent >= 100;
                            _bar.Value = prog.Percent;
                            _pctLbl.Text = prog.Percent + "%";
                            if (!string.IsNullOrEmpty(prog.StageTitle)) _stageLbl.Text = prog.StageTitle;
                            if (!string.IsNullOrEmpty(prog.DetailLine)) _detailLbl.Text = prog.DetailLine;
                            if (!string.IsNullOrEmpty(prog.MetaNote)) _lastMeta = prog.MetaNote;
                            RefreshMeta();
                            if (!string.IsNullOrEmpty(prog.LogLine)) AppendLog(prog.LogLine);
                        }));
                    }
                    catch { }
                }, tok));

                _watch.Stop(); _elapsedTimer.Stop();
                _bar.Active = false; _installing = false; _finished = true;
                _stepBar.CurrentStep = 3; _stepBar.Completed = true;
                _bar.Value = 100; _pctLbl.Text = "100%";
                _btnInstall.Text = "完成"; _btnInstall.SuccessMode = true; _btnInstall.Enabled = true;
                _btnCancel.Text = "关闭"; _btnCancel.Enabled = true;
                UpdateDiskSpace();
            }
            catch (OperationCanceledException)
            {
                _watch.Stop(); _elapsedTimer.Stop(); _bar.Active = false; _installing = false;
                _stageLbl.Text = "安装已安全取消";
                _detailLbl.Text = "可修改安装目录后重新点击“立即安装”。";
                SetInputsEnabled(true);
                _btnInstall.Text = "立即安装"; _btnInstall.Enabled = true;
                _btnCancel.Text = "取消"; _btnCancel.Enabled = true;
            }
            catch (Exception ex)
            {
                _watch.Stop(); _elapsedTimer.Stop(); _bar.Active = false; _installing = false;
                AppendLog("安装失败：" + ex.Message);
                string hint = ex is UnauthorizedAccessException ? "\n\n提示：腾讯电脑管家或杀软可能拦截未签名安装器写入 AppData\\Local\\Programs。\n可点“浏览…”换到其他目录（如 D:\\SciFigureStudio），或使用零未签名 EXE 绿色包内的“一键安装到桌面和开始菜单.bat”。" : "";
                MessageBox.Show(this, "安装失败：\n" + ex.Message + hint, "安装错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
                SetInputsEnabled(true);
                _btnInstall.Text = "立即安装"; _btnInstall.Enabled = true;
                _btnCancel.Text = "取消"; _btnCancel.Enabled = true;
            }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            string selfExe = Assembly.GetExecutingAssembly().Location;
            string selfName = Path.GetFileName(selfExe);
            var cfg = new InstallConfig();
            if (string.Equals(selfName, "Uninstall.exe", StringComparison.OrdinalIgnoreCase))
            {
                cfg.UninstallMode = true;
                cfg.InstallDir = Path.GetDirectoryName(selfExe);
            }

            foreach (string raw in args ?? new string[0])
            {
                string a = (raw ?? "").Trim();
                if (a.Equals("/SILENT", StringComparison.OrdinalIgnoreCase) || a.Equals("/VERYSILENT", StringComparison.OrdinalIgnoreCase) || a.Equals("--silent", StringComparison.OrdinalIgnoreCase))
                    cfg.Silent = true;
                else if (a.Equals("/UNINSTALL", StringComparison.OrdinalIgnoreCase) || a.Equals("--uninstall", StringComparison.OrdinalIgnoreCase))
                    cfg.UninstallMode = true;
                else if (a.Equals("/NOSHORTCUTS", StringComparison.OrdinalIgnoreCase) || a.Equals("--no-shortcuts", StringComparison.OrdinalIgnoreCase))
                {
                    cfg.CreateDesktopShortcut = false; cfg.CreateStartMenuShortcut = false;
                }
                else if (a.Equals("/NOREGISTRY", StringComparison.OrdinalIgnoreCase) || a.Equals("--no-registry", StringComparison.OrdinalIgnoreCase))
                    cfg.SkipRegistry = true;
                else if (a.Equals("/NOLAUNCH", StringComparison.OrdinalIgnoreCase))
                    cfg.LaunchAfterInstall = false;
                else if (a.Equals("/NOSHUTDOWN", StringComparison.OrdinalIgnoreCase) || a.Equals("--no-shutdown", StringComparison.OrdinalIgnoreCase))
                    cfg.SkipShutdown = true;
                else if (a.Equals("/CHECKLOCKS", StringComparison.OrdinalIgnoreCase))
                    cfg.CheckLocksMode = true;
                else if (a.StartsWith("/DIR=", StringComparison.OrdinalIgnoreCase))
                    cfg.InstallDir = a.Substring(5).Trim('"');
                else if (a.StartsWith("/RENDER-PREVIEW=", StringComparison.OrdinalIgnoreCase))
                    cfg.RenderPreviewPath = a.Substring(16).Trim('"');
            }

            if (!string.IsNullOrEmpty(cfg.RenderPreviewPath))
            {
                NativeDpiAndChrome.EnablePerMonitorV2();
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                var form = new SetupForm(selfExe, cfg);
                form.ShowInTaskbar = false;
                form.StartPosition = FormStartPosition.Manual;
                form.Location = new Point(-32000, -32000);
                form.Shown += (s, e) =>
                {
                    var t = new System.Windows.Forms.Timer { Interval = 120 };
                    t.Tick += (s2, e2) =>
                    {
                        t.Stop();
                        t.Dispose();
                        try
                        {
                            form.PerformLayout();
                            form.Refresh();
                            using (var bmp = new Bitmap(form.Width, form.Height))
                            {
                                form.DrawToBitmap(bmp, new Rectangle(0, 0, form.Width, form.Height));
                                string dir = Path.GetDirectoryName(Path.GetFullPath(cfg.RenderPreviewPath));
                                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                                bmp.Save(cfg.RenderPreviewPath, ImageFormat.Png);
                            }
                        }
                        finally
                        {
                            form.Close();
                        }
                    };
                    t.Start();
                };
                Application.Run(form);
                return 0;
            }

            if (cfg.CheckLocksMode)
            {
                var locks = RestartManagerLocks.DetectActiveLocks(cfg.InstallDir);
                Console.WriteLine("{\"ok\":" + (locks.Count == 0 ? "true" : "false") + ",\"count\":" + locks.Count + "}");
                return locks.Count == 0 ? 0 : 3;
            }

            if (cfg.UninstallMode)
            {
                if (!cfg.Silent)
                {
                    if (MessageBox.Show(
                        "确定卸载 科研图匠 · SciFigureStudio 吗？\n\n安装目录：\n" + cfg.InstallDir + "\n\n你的个人科研图稿保存在 LocalAppData\\SciFigureStudio，默认不会被删除。",
                        "卸载 科研图匠", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                        return 0;
                }
                try
                {
                    InstallerCore.RunUninstall(cfg);
                    if (!cfg.Silent) MessageBox.Show("科研图匠已卸载完成。", "卸载完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return 0;
                }
                catch (Exception ex)
                {
                    if (!cfg.Silent) MessageBox.Show("卸载失败：\n" + ex.Message, "卸载错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 2;
                }
            }

            if (cfg.Silent)
            {
                try
                {
                    InstallerCore.RunInstall(selfExe, cfg, null, CancellationToken.None);
                    return 0;
                }
                catch (Exception ex)
                {
                    try { Console.Error.WriteLine(ex.Message); } catch { }
                    return 3;
                }
            }

            NativeDpiAndChrome.EnablePerMonitorV2();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm(selfExe, cfg));
            return 0;
        }
    }
}
