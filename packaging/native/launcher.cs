using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("科研图匠 SciFigureStudio")]
[assembly: AssemblyDescription("科研图匠 SciFigureStudio v4.0.0 离线矢量科研绘图桌面工作台")]
[assembly: AssemblyCompany("SciFigureStudio")]
[assembly: AssemblyProduct("科研图匠 SciFigureStudio")]
[assembly: AssemblyCopyright("Copyright © 2026 SciFigureStudio")]
[assembly: AssemblyVersion("4.0.0.0")]
[assembly: AssemblyFileVersion("4.0.0.0")]
[assembly: AssemblyInformationalVersion("4.0.0")]

namespace SciFigureStudioShell
{
    internal sealed class ShellOptions
    {
        public const string AppVersion = "4.0.0";
        public int Port = 8788;
        public bool AllowLan = false;
        public bool NoWindow = false;
        public bool DevTools = false;
        public bool SingleInstance = true;
        public string ProjectDir = "";

        public static bool IsLoopbackHost(string host)
        {
            if (string.IsNullOrWhiteSpace(host)) return false;
            string clean = host.Trim().TrimStart('[').TrimEnd(']');
            if (string.Equals(clean, "127.0.0.1", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(clean, "localhost", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(clean, "::1", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
            IPAddress ip;
            return IPAddress.TryParse(clean, out ip) &&
                   (ip.Equals(IPAddress.Loopback) || ip.Equals(IPAddress.IPv6Loopback));
        }

        public static bool IsAllowedExternalUrl(string uriStr)
        {
            if (string.IsNullOrWhiteSpace(uriStr)) return false;
            Uri u;
            if (!Uri.TryCreate(uriStr.Trim(), UriKind.Absolute, out u)) return false;
            return (u.Scheme == Uri.UriSchemeHttp || u.Scheme == Uri.UriSchemeHttps) && !string.IsNullOrWhiteSpace(u.Host);
        }
    }

    internal sealed class WindowStateStore
    {
        public int X = -1;
        public int Y = -1;
        public int Width = 1440;
        public int Height = 900;
        public bool Maximized = false;

        public static WindowStateStore Load(string path)
        {
            try
            {
                if (File.Exists(path))
                {
                    var js = new JavaScriptSerializer();
                    var data = js.Deserialize<WindowStateStore>(File.ReadAllText(path));
                    if (data != null)
                    {
                        if (data.Width < 900 || data.Width > 4000) data.Width = 1440;
                        if (data.Height < 600 || data.Height > 2600) data.Height = 900;
                        return data;
                    }
                }
            }
            catch { }
            return new WindowStateStore();
        }

        public void Save(string path)
        {
            try
            {
                string dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                var js = new JavaScriptSerializer();
                File.WriteAllText(path, js.Serialize(this), Encoding.UTF8);
            }
            catch { }
        }
    }

    internal static class NativeWin32
    {
        public const int DWMWA_USE_IMMERSIVE_DARK_MODE = 20;
        public const int DWMWA_WINDOW_CORNER_PREFERENCE = 33;
        public const int DWMWA_BORDER_COLOR = 34;
        public const int DWMWA_CAPTION_COLOR = 35;
        public const int DWMWA_TEXT_COLOR = 36;
        public const int DWMWCP_ROUND = 2;
        public const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000;
        public const int SW_RESTORE = 9;
        public static readonly IntPtr HWND_BROADCAST = new IntPtr(0xFFFF);

        [StructLayout(LayoutKind.Sequential)]
        public struct JOBOBJECT_BASIC_LIMIT_INFORMATION
        {
            public long PerProcessUserTimeLimit;
            public long PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize;
            public UIntPtr MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass;
            public uint SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct IO_COUNTERS
        {
            public ulong ReadOperationCount, WriteOperationCount, OtherOperationCount;
            public ulong ReadTransferCount, WriteTransferCount, OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        {
            public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
            public IO_COUNTERS IoInfo;
            public UIntPtr ProcessMemoryLimit;
            public UIntPtr JobMemoryLimit;
            public UIntPtr PeakProcessMemoryUsed;
            public UIntPtr PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern bool SetDllDirectory(string lpPathName);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr LoadLibrary(string lpFileName);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

        [DllImport("kernel32.dll")]
        public static extern bool SetInformationJobObject(IntPtr hJob, int infoType, ref JOBOBJECT_EXTENDED_LIMIT_INFORMATION info, uint length);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr hObject);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern uint RegisterWindowMessage(string lpString);

        [DllImport("user32.dll")]
        public static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);

        [DllImport("user32.dll")]
        public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

        [DllImport("user32.dll")]
        public static extern bool SetForegroundWindow(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern bool SetProcessDpiAwarenessContext(IntPtr value);

        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        public static void EnablePerMonitorDpi()
        {
            try
            {
                if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return;
            }
            catch { }
            try { SetProcessDPIAware(); } catch { }
        }

        public static void ApplyStudioWindowChrome(IntPtr hwnd)
        {
            if (hwnd == IntPtr.Zero) return;
            try
            {
                int round = DWMWCP_ROUND;
                DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ref round, sizeof(int));
                // Direction A Gallery surface: #FFFFFF caption, #181C24 ink, #CBD2DC border (COLORREF 0x00BBGGRR)
                int caption = 0x00FFFFFF;
                DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ref caption, sizeof(int));
                int text = 0x00241C18;
                DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ref text, sizeof(int));
                int border = 0x00DCD2CB;
                DwmSetWindowAttribute(hwnd, DWMWA_BORDER_COLOR, ref border, sizeof(int));
            }
            catch { }
        }

        public static IntPtr CreateKillOnCloseJob()
        {
            IntPtr h = CreateJobObject(IntPtr.Zero, null);
            if (h == IntPtr.Zero) return IntPtr.Zero;
            var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            uint len = (uint)Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
            if (!SetInformationJobObject(h, 9, ref info, len))
            {
                CloseHandle(h);
                return IntPtr.Zero;
            }
            return h;
        }
    }

    internal static class PathResolver
    {
        public static string ResolveDataDir(string rootDir)
        {
            string envData = Environment.GetEnvironmentVariable("SCIFIGURE_DATA_DIR");
            if (!string.IsNullOrWhiteSpace(envData)) return envData.Trim();
            if (File.Exists(Path.Combine(rootDir, ".portable"))) return Path.Combine(rootDir, "data");
            string envLocal = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            string localBase = !string.IsNullOrWhiteSpace(envLocal)
                ? envLocal.Trim()
                : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return Path.Combine(localBase, "SciFigureStudio");
        }
    }

    internal static class ShellLog
    {
        private static readonly object _lock = new object();
        public static string LogDir = "";
        public static string LauncherLogPath = "";
        public static string BackendLogPath = "";

        public static void Init(string dataDir)
        {
            LogDir = Path.Combine(dataDir, "logs");
            try { Directory.CreateDirectory(LogDir); } catch { }
            LauncherLogPath = Path.Combine(LogDir, "launcher.log");
            BackendLogPath = Path.Combine(LogDir, "backend.log");
        }

        public static void Write(string msg)
        {
            if (string.IsNullOrEmpty(LauncherLogPath)) return;
            lock (_lock)
            {
                try
                {
                    File.AppendAllText(
                        LauncherLogPath,
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + "[" + Process.GetCurrentProcess().Id + "] " + msg + Environment.NewLine,
                        Encoding.UTF8);
                }
                catch { }
            }
        }
    }

    internal sealed class HealthInfo
    {
        public bool Ok;
        public string Version;
        public bool LanMode;
    }

    internal static class BackendManager
    {
        private static readonly object _logLock = new object();
        private static StreamWriter _backendLog;
        private static readonly Queue<string> _tail = new Queue<string>();

        public static HealthInfo ProbeHealth(int port)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(string.Format("http://127.0.0.1:{0}/api/health", port));
                req.Proxy = null;
                req.Timeout = 1200;
                req.ReadWriteTimeout = 1200;
                req.Method = "GET";
                using (var resp = (HttpWebResponse)req.GetResponse())
                using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    string body = sr.ReadToEnd();
                    if (body.IndexOf("\"SciFigureStudio\"", StringComparison.Ordinal) < 0) return null;
                    var info = new HealthInfo();
                    info.Ok = Regex.IsMatch(body, "\"ok\"\\s*:\\s*true");
                    Match mv = Regex.Match(body, "\"version\"\\s*:\\s*\"([^\"]+)\"");
                    info.Version = mv.Success ? mv.Groups[1].Value : "unknown";
                    info.LanMode = Regex.IsMatch(body, "\"lanMode\"\\s*:\\s*true");
                    return info;
                }
            }
            catch
            {
                return null;
            }
        }

        public static void RequestShutdown(int port)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(string.Format("http://127.0.0.1:{0}/api/shutdown", port));
                req.Proxy = null;
                req.Timeout = 2000;
                req.Method = "POST";
                req.ContentType = "application/json";
                byte[] body = Encoding.UTF8.GetBytes("{}");
                req.ContentLength = body.Length;
                using (Stream st = req.GetRequestStream()) st.Write(body, 0, body.Length);
                using (var resp = (HttpWebResponse)req.GetResponse()) resp.Close();
            }
            catch { }
        }

        public static string ResolvePythonExe(string rootDir)
        {
            string bundled = Path.Combine(rootDir, "runtime", "python.exe");
            if (File.Exists(bundled)) return bundled;
            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
            string[] parts = pathEnv.Split(';');
            for (int i = 0; i < parts.Length; i++)
            {
                string dir = parts[i].Trim();
                if (string.IsNullOrEmpty(dir)) continue;
                if (dir.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                string cand = Path.Combine(dir, "python.exe");
                if (File.Exists(cand)) return cand;
            }
            return "";
        }

        public static bool EnsureRunning(
            string rootDir,
            string dataDir,
            ShellOptions opts,
            out Process ownedProc,
            out IntPtr jobHandle,
            out string errorMessage)
        {
            ownedProc = null;
            jobHandle = IntPtr.Zero;
            errorMessage = "";

            HealthInfo existing = ProbeHealth(opts.Port);
            if (existing != null && existing.Ok)
            {
                if (existing.Version == ShellOptions.AppVersion && existing.LanMode == opts.AllowLan)
                {
                    ShellLog.Write("Reusing healthy backend v" + existing.Version + " on port " + opts.Port);
                    return true;
                }
                ShellLog.Write("Replacing stale backend v" + existing.Version + " on port " + opts.Port);
                RequestShutdown(opts.Port);
                for (int i = 0; i < 30; i++)
                {
                    if (ProbeHealth(opts.Port) == null) break;
                    Thread.Sleep(150);
                }
            }

            string serverPy = Path.Combine(rootDir, "app", "server.py");
            if (!File.Exists(serverPy))
            {
                errorMessage = "未找到核心绘图服务文件：\n" + serverPy;
                return false;
            }

            string pyExe = ResolvePythonExe(rootDir);
            if (string.IsNullOrEmpty(pyExe))
            {
                errorMessage = "未找到内置独立 Python 3.13 运行时（runtime\\python.exe）。请重新安装或完整解压发布包。";
                return false;
            }

            string memoryDir = Path.Combine(dataDir, "memory");
            string mplDir = Path.Combine(dataDir, "mpl_cache");
            string tmpDir = Path.Combine(dataDir, "tmp");
            try
            {
                Directory.CreateDirectory(memoryDir);
                Directory.CreateDirectory(mplDir);
                Directory.CreateDirectory(tmpDir);
            }
            catch (Exception ex)
            {
                errorMessage = "无法创建可写数据目录：" + dataDir + "\n" + ex.Message;
                return false;
            }

            var argList = new List<string> { "-s", "-X", "utf8", "\"" + serverPy + "\"", "--port", opts.Port.ToString(), "--no-window" };
            if (opts.AllowLan) argList.Add("--lan");
            if (!string.IsNullOrWhiteSpace(opts.ProjectDir))
            {
                argList.Add("--project");
                argList.Add("\"" + opts.ProjectDir.Replace("\"", "\\\"") + "\"");
            }

            var psi = new ProcessStartInfo
            {
                FileName = pyExe,
                Arguments = string.Join(" ", argList.ToArray()),
                WorkingDirectory = rootDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
            };

            string runtimeDir = Path.Combine(rootDir, "runtime");
            if (Directory.Exists(runtimeDir))
            {
                psi.EnvironmentVariables["PYTHONHOME"] = runtimeDir;
                string tclDir = Path.Combine(runtimeDir, "tcl", "tcl8.6");
                string tkDir = Path.Combine(runtimeDir, "tcl", "tk8.6");
                if (Directory.Exists(tclDir)) psi.EnvironmentVariables["TCL_LIBRARY"] = tclDir;
                if (Directory.Exists(tkDir)) psi.EnvironmentVariables["TK_LIBRARY"] = tkDir;
            }
            else
            {
                psi.EnvironmentVariables.Remove("PYTHONHOME");
            }
            psi.EnvironmentVariables.Remove("PYTHONPATH");
            psi.EnvironmentVariables["PYTHONUTF8"] = "1";
            psi.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
            psi.EnvironmentVariables["NO_PROXY"] = "127.0.0.1,localhost";
            psi.EnvironmentVariables["MPLCONFIGDIR"] = mplDir;
            psi.EnvironmentVariables["TEMP"] = tmpDir;
            psi.EnvironmentVariables["TMP"] = tmpDir;
            psi.EnvironmentVariables["SCIFIGURE_DATA_DIR"] = dataDir;
            psi.EnvironmentVariables["SCIFIGURE_MEMORY_DIR"] = memoryDir;
            psi.EnvironmentVariables["PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS"] = "1";

            for (int attempt = 1; attempt <= 2; attempt++)
            {
                jobHandle = NativeWin32.CreateKillOnCloseJob();
                try
                {
                    OpenBackendLog();
                    ownedProc = Process.Start(psi);
                    if (jobHandle != IntPtr.Zero && ownedProc != null)
                        NativeWin32.AssignProcessToJobObject(jobHandle, ownedProc.Handle);
                    if (ownedProc != null)
                    {
                        ownedProc.OutputDataReceived += (s, e) => AppendBackendLog(e.Data);
                        ownedProc.ErrorDataReceived += (s, e) => AppendBackendLog(e.Data);
                        ownedProc.BeginOutputReadLine();
                        ownedProc.BeginErrorReadLine();
                    }
                    ShellLog.Write("Spawned backend attempt " + attempt + " PID=" + (ownedProc != null ? ownedProc.Id : 0));
                }
                catch (Exception ex)
                {
                    StopOwned(ref ownedProc, ref jobHandle, 0);
                    errorMessage = "启动本地绘图引擎失败：" + ex.Message;
                    continue;
                }

                var sw = Stopwatch.StartNew();
                while (sw.ElapsedMilliseconds < 35000)
                {
                    HealthInfo h = ProbeHealth(opts.Port);
                    if (h != null && h.Ok)
                    {
                        ShellLog.Write("Backend healthy in " + sw.ElapsedMilliseconds + "ms");
                        return true;
                    }
                    if (ownedProc != null && ownedProc.HasExited)
                    {
                        break;
                    }
                    Thread.Sleep(150);
                }

                StopOwned(ref ownedProc, ref jobHandle, 0);
                errorMessage = "本地绘图服务在端口 " + opts.Port + " 上启动超时或异常退出。" + LastBackendLines();
                Thread.Sleep(350);
            }

            return false;
        }

        private static void OpenBackendLog()
        {
            lock (_logLock)
            {
                try
                {
                    if (!string.IsNullOrEmpty(ShellLog.BackendLogPath))
                    {
                        _backendLog = new StreamWriter(ShellLog.BackendLogPath, false, new UTF8Encoding(false));
                        _backendLog.AutoFlush = true;
                    }
                }
                catch { _backendLog = null; }
            }
        }

        private static void AppendBackendLog(string line)
        {
            if (line == null) return;
            lock (_logLock)
            {
                _tail.Enqueue(line);
                while (_tail.Count > 10) _tail.Dequeue();
                try { if (_backendLog != null) _backendLog.WriteLine(line); } catch { }
            }
        }

        private static string LastBackendLines()
        {
            lock (_logLock)
            {
                if (_tail.Count == 0) return "";
                return "\n\n最近输出：\n" + string.Join("\n", _tail.ToArray());
            }
        }

        public static void StopOwned(ref Process ownedProc, ref IntPtr jobHandle, int gracefulPort)
        {
            if (gracefulPort > 0 && ownedProc != null && !ownedProc.HasExited)
            {
                RequestShutdown(gracefulPort);
                try { ownedProc.WaitForExit(3500); } catch { }
            }
            try
            {
                if (ownedProc != null && !ownedProc.HasExited)
                {
                    ownedProc.Kill();
                    ownedProc.WaitForExit(1500);
                }
            }
            catch { }
            finally
            {
                if (ownedProc != null)
                {
                    try { ownedProc.Dispose(); } catch { }
                    ownedProc = null;
                }
            }
            if (jobHandle != IntPtr.Zero)
            {
                try { NativeWin32.CloseHandle(jobHandle); } catch { }
                jobHandle = IntPtr.Zero;
            }
            lock (_logLock)
            {
                if (_backendLog != null)
                {
                    try { _backendLog.Dispose(); } catch { }
                    _backendLog = null;
                }
            }
        }
    }

    internal sealed class StudioLoadingPanel : Control
    {
        private string _stage = "正在唤醒本地矢量绘图引擎…";
        private bool _isError = false;
        private float _sweep = 0f;
        private readonly System.Windows.Forms.Timer _animTimer;

        public StudioLoadingPanel()
        {
            SetStyle(
                ControlStyles.AllPaintingInWmPaint |
                ControlStyles.OptimizedDoubleBuffer |
                ControlStyles.UserPaint |
                ControlStyles.ResizeRedraw,
                true);
            Dock = DockStyle.Fill;
            BackColor = Color.FromArgb(246, 247, 249);
            _animTimer = new System.Windows.Forms.Timer { Interval = 24 };
            _animTimer.Tick += (s, e) => { _sweep = (_sweep + 0.025f) % 1f; Invalidate(); };
            _animTimer.Start();
        }

        public void SetStage(string text, bool isError = false)
        {
            _stage = text ?? "";
            _isError = isError;
            if (_isError) _animTimer.Stop();
            Invalidate();
        }

        public void StopAndHide()
        {
            _animTimer.Stop();
            Visible = false;
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && _animTimer != null)
            {
                _animTimer.Stop();
                _animTimer.Dispose();
            }
            base.Dispose(disposing);
        }

        private static GraphicsPath RoundedRect(RectangleF r, float radius)
        {
            var p = new GraphicsPath();
            float d = Math.Min(radius * 2f, Math.Min(r.Width, r.Height));
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            g.Clear(BackColor);

            float cx = Width / 2f;
            float cy = Height / 2f - 28f;
            float boxSz = 76f;
            var iconRect = new RectangleF(cx - boxSz / 2f, cy - boxSz / 2f - 24f, boxSz, boxSz);

            // Vector SciFigureStudio squircle mark
            using (var path = RoundedRect(iconRect, 18f))
            using (var bg = new LinearGradientBrush(iconRect, Color.FromArgb(19, 24, 34), Color.FromArgb(21, 41, 47), 45f))
            using (var rim = new Pen(Color.FromArgb(51, 65, 85), 1.5f))
            {
                g.FillPath(bg, path);
                g.DrawPath(rim, path);
            }
            float ix = iconRect.X;
            float iy = iconRect.Y;
            float sc = boxSz / 512f;
            using (var p1 = RoundedRect(new RectangleF(ix + 94 * sc, iy + 102 * sc, 212 * sc, 146 * sc), 26 * sc))
            using (var b1 = new SolidBrush(Color.FromArgb(46, 203, 213, 225)))
            using (var pen1 = new Pen(Color.FromArgb(140, 203, 213, 225), 1.2f))
            {
                g.FillPath(b1, p1);
                g.DrawPath(pen1, p1);
            }
            using (var p2 = RoundedRect(new RectangleF(ix + 176 * sc, iy + 244 * sc, 242 * sc, 166 * sc), 28 * sc))
            using (var b2 = new SolidBrush(Color.FromArgb(248, 250, 252)))
            {
                g.FillPath(b2, p2);
            }
            using (var bBar1 = new SolidBrush(Color.FromArgb(148, 163, 184)))
            using (var bBar2 = new SolidBrush(Color.FromArgb(15, 118, 110)))
            using (var bBar3 = new SolidBrush(Color.FromArgb(24, 28, 36)))
            using (var bBar4 = new SolidBrush(Color.FromArgb(20, 184, 166)))
            {
                g.FillRectangle(bBar1, ix + 212 * sc, iy + 332 * sc, 30 * sc, 46 * sc);
                g.FillRectangle(bBar2, ix + 260 * sc, iy + 304 * sc, 30 * sc, 74 * sc);
                g.FillRectangle(bBar3, ix + 308 * sc, iy + 278 * sc, 30 * sc, 100 * sc);
                g.FillRectangle(bBar4, ix + 356 * sc, iy + 314 * sc, 30 * sc, 64 * sc);
            }
            using (var spline = new Pen(Color.White, 3.0f))
            {
                spline.StartCap = LineCap.Round;
                spline.EndCap = LineCap.Round;
                g.DrawBezier(spline, ix + 162 * sc, iy + 214 * sc, ix + 248 * sc, iy + 164 * sc, ix + 256 * sc, iy + 266 * sc, ix + 366 * sc, iy + 208 * sc);
            }
            using (var nodeFill = new SolidBrush(Color.FromArgb(15, 118, 110)))
            using (var nodeRim = new Pen(Color.White, 1.6f))
            {
                var nr = new RectangleF(ix + 138 * sc, iy + 190 * sc, 48 * sc, 48 * sc);
                g.FillEllipse(nodeFill, nr);
                g.DrawEllipse(nodeRim, nr);
            }

            using (var titleFont = new Font("Microsoft YaHei UI", 14.5f, FontStyle.Bold))
            using (var subFont = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Regular))
            using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
            using (var inkBrush = new SolidBrush(Color.FromArgb(24, 28, 36)))
            using (var subBrush = new SolidBrush(_isError ? Color.FromArgb(180, 56, 48) : Color.FromArgb(90, 101, 119)))
            {
                g.DrawString("科研图匠 · SciFigureStudio v" + ShellOptions.AppVersion, titleFont, inkBrush, new RectangleF(cx - 240, iconRect.Bottom + 18, 480, 30), sf);
                g.DrawString(_stage, subFont, subBrush, new RectangleF(cx - 260, iconRect.Bottom + 50, 520, 24), sf);
            }

            if (!_isError)
            {
                var track = new RectangleF(cx - 110, iconRect.Bottom + 86, 220, 5);
                using (var tp = RoundedRect(track, 2.5f))
                using (var tb = new SolidBrush(Color.FromArgb(220, 225, 232)))
                {
                    g.FillPath(tb, tp);
                    var prev = g.Save();
                    g.SetClip(tp);
                    float segW = 72f;
                    float segX = track.X - segW + (track.Width + segW) * _sweep;
                    using (var sb = new SolidBrush(Color.FromArgb(15, 118, 110)))
                    {
                        g.FillRectangle(sb, segX, track.Y, segW, track.Height);
                    }
                    g.Restore(prev);
                }
            }
        }
    }

    internal sealed class StudioMainForm : Form
    {
        private readonly string _rootDir;
        private readonly string _dataDir;
        private readonly ShellOptions _opts;
        private readonly uint _activateMsg;
        private readonly string _baseUrl;
        private readonly string _stateFile;
        private readonly string _wv2DataDir;
        private readonly WindowStateStore _state;
        private readonly StudioLoadingPanel _loadingPanel;
        private WebView2 _webView;
        private Process _ownedBackend;
        private IntPtr _jobHandle;
        private bool _closingStarted;

        public StudioMainForm(string rootDir, string dataDir, ShellOptions opts, uint activateMsg)
        {
            _rootDir = rootDir;
            _dataDir = dataDir;
            _opts = opts;
            _activateMsg = activateMsg;
            _baseUrl = string.Format("http://127.0.0.1:{0}", opts.Port);
            _stateFile = Path.Combine(dataDir, "window_state.json");
            _wv2DataDir = Path.Combine(dataDir, "WebView2Data");
            _state = WindowStateStore.Load(_stateFile);

            Text = opts.AllowLan ? "科研图匠 · SciFigureStudio（局域网同连）" : "科研图匠 · SciFigureStudio";
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            BackColor = Color.FromArgb(246, 247, 249);
            MinimumSize = new Size(960, 620);
            Size = new Size(_state.Width, _state.Height);
            if (_state.X >= 0 && _state.Y >= 0)
            {
                StartPosition = FormStartPosition.Manual;
                Location = new Point(_state.X, _state.Y);
            }
            else
            {
                StartPosition = FormStartPosition.CenterScreen;
            }
            if (_state.Maximized) WindowState = FormWindowState.Maximized;

            _loadingPanel = new StudioLoadingPanel();
            Controls.Add(_loadingPanel);

            Load += OnWindowLoad;
            FormClosing += OnWindowClosing;
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            NativeWin32.ApplyStudioWindowChrome(Handle);
        }

        protected override void WndProc(ref Message m)
        {
            if (_activateMsg != 0 && (uint)m.Msg == _activateMsg)
            {
                if (WindowState == FormWindowState.Minimized) NativeWin32.ShowWindow(Handle, NativeWin32.SW_RESTORE);
                NativeWin32.SetForegroundWindow(Handle);
                Activate();
                return;
            }
            base.WndProc(ref m);
        }

        private async void OnWindowLoad(object sender, EventArgs e)
        {
            try
            {
                Process startedProc = null;
                IntPtr startedJob = IntPtr.Zero;
                string err = "";

                bool ok = await Task.Run(() => BackendManager.EnsureRunning(
                    _rootDir, _dataDir, _opts, out startedProc, out startedJob, out err));

                _ownedBackend = startedProc;
                _jobHandle = startedJob;

                if (_closingStarted)
                {
                    BackendManager.StopOwned(ref _ownedBackend, ref _jobHandle, _opts.Port);
                    return;
                }

                if (!ok)
                {
                    _loadingPanel.SetStage("启动失败：" + err, true);
                    MessageBox.Show(this, err + "\n\n日志目录：" + ShellLog.LogDir, "科研图匠 · 启动提示", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    Close();
                    return;
                }

                _loadingPanel.SetStage("正在初始化内嵌桌面渲染窗口…");

                Exception lastEx = null;
                string[] modes = new[] { "primary_opts", "primary_default", "fallback_dir" };
                for (int i = 0; i < modes.Length; i++)
                {
                    if (_closingStarted) return;
                    if (i > 0) await Task.Delay(250);
                    try
                    {
                        if (_webView != null)
                        {
                            Controls.Remove(_webView);
                            _webView.Dispose();
                        }
                        _webView = new WebView2
                        {
                            Dock = DockStyle.Fill,
                            Visible = false,
                            DefaultBackgroundColor = Color.FromArgb(246, 247, 249),
                        };
                        Controls.Add(_webView);
                        Controls.SetChildIndex(_webView, 0);

                        string targetDir = _wv2DataDir;
                        CoreWebView2EnvironmentOptions envOpts = null;
                        if (modes[i] == "primary_opts")
                        {
                            envOpts = new CoreWebView2EnvironmentOptions("--proxy-bypass-list=<-loopback>");
                        }
                        else if (modes[i] == "fallback_dir")
                        {
                            targetDir = Path.Combine(_dataDir, "WebView2Data_" + Process.GetCurrentProcess().Id);
                            Directory.CreateDirectory(targetDir);
                            envOpts = new CoreWebView2EnvironmentOptions("--proxy-bypass-list=<-loopback>");
                        }
                        Directory.CreateDirectory(targetDir);
                        var env = await CoreWebView2Environment.CreateAsync(null, targetDir, envOpts);
                        await _webView.EnsureCoreWebView2Async(env);
                        lastEx = null;
                        break;
                    }
                    catch (Exception ex)
                    {
                        lastEx = ex;
                        ShellLog.Write("WebView2 attempt " + modes[i] + " failed: " + ex.Message);
                    }
                }
                if (lastEx != null) throw lastEx;
                if (_closingStarted) return;

                var core = _webView.CoreWebView2;
                core.Settings.AreDevToolsEnabled = _opts.DevTools;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = true;
                core.Settings.AreBrowserAcceleratorKeysEnabled = true;
                core.Settings.IsZoomControlEnabled = true;
                core.Settings.AreHostObjectsAllowed = false;

                core.NavigationStarting += (s2, e2) =>
                {
                    if (!IsLocalUri(e2.Uri))
                    {
                        e2.Cancel = true;
                        OpenExternal(e2.Uri);
                    }
                };
                core.NewWindowRequested += (s2, e2) =>
                {
                    e2.Handled = true;
                    OpenExternal(e2.Uri);
                };
                core.NavigationCompleted += (s2, e2) =>
                {
                    if (!IsDisposed && !_closingStarted && _webView != null && !_webView.Visible)
                    {
                        _webView.Visible = true;
                        _loadingPanel.StopAndHide();
                    }
                };

                _loadingPanel.SetStage("正在载入科研画布工作台…");
                core.Navigate(_baseUrl + "/");
            }
            catch (Exception ex)
            {
                ShellLog.Write("WebView2 shell init failed: " + ex);
                if (!_closingStarted)
                {
                    var ans = MessageBox.Show(
                        this,
                        "初始化 Microsoft Edge WebView2 内嵌窗口失败：\n" + ex.Message +
                        "\n\n是否改用系统默认浏览器打开 " + _baseUrl + " ？",
                        "科研图匠",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Warning);
                    if (ans == DialogResult.Yes)
                    {
                        OpenExternal(_baseUrl + "/");
                    }
                    Close();
                }
            }
        }

        private bool IsLocalUri(string uriStr)
        {
            if (string.IsNullOrWhiteSpace(uriStr)) return true;
            if (uriStr.StartsWith("about:", StringComparison.OrdinalIgnoreCase) || uriStr.StartsWith("blob:", StringComparison.OrdinalIgnoreCase)) return true;
            Uri u;
            if (!Uri.TryCreate(uriStr, UriKind.Absolute, out u)) return false;
            return (u.Scheme == "http" || u.Scheme == "https") && ShellOptions.IsLoopbackHost(u.Host) && u.Port == _opts.Port;
        }

        private static void OpenExternal(string uriStr)
        {
            if (!ShellOptions.IsAllowedExternalUrl(uriStr)) return;
            try { Process.Start(new ProcessStartInfo(uriStr.Trim()) { UseShellExecute = true }); } catch { }
        }

        private void OnWindowClosing(object sender, FormClosingEventArgs e)
        {
            _closingStarted = true;
            try
            {
                Rectangle r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
                if (r.Width >= 800 && r.Height >= 500)
                {
                    _state.X = r.X;
                    _state.Y = r.Y;
                    _state.Width = r.Width;
                    _state.Height = r.Height;
                }
                _state.Maximized = (WindowState == FormWindowState.Maximized);
                _state.Save(_stateFile);
            }
            catch { }
            try { if (_webView != null) { _webView.Dispose(); _webView = null; } } catch { }
            BackendManager.StopOwned(ref _ownedBackend, ref _jobHandle, _opts.Port);
        }
    }

    internal static class DesktopShellEntry
    {
        private static readonly Dictionary<string, Assembly> _resolved = new Dictionary<string, Assembly>(StringComparer.OrdinalIgnoreCase);
        private static string _wv2Dir = "";

        private static Assembly TryLoadEmbedded(string fileName)
        {
            try
            {
                using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("sfs." + fileName))
                {
                    if (s == null) return null;
                    byte[] buf = new byte[s.Length];
                    int read = 0;
                    while (read < buf.Length)
                    {
                        int n = s.Read(buf, read, buf.Length - read);
                        if (n <= 0) break;
                        read += n;
                    }
                    return Assembly.Load(buf);
                }
            }
            catch { return null; }
        }

        private static Assembly OnAssemblyResolve(object sender, ResolveEventArgs args)
        {
            try
            {
                string dll = new AssemblyName(args.Name).Name + ".dll";
                lock (_resolved)
                {
                    Assembly cached;
                    if (_resolved.TryGetValue(dll, out cached)) return cached;
                    Assembly loaded = TryLoadEmbedded(dll);
                    if (loaded == null && File.Exists(Path.Combine(_wv2Dir, dll)))
                        loaded = Assembly.Load(File.ReadAllBytes(Path.Combine(_wv2Dir, dll)));
                    if (loaded != null) _resolved[dll] = loaded;
                    return loaded;
                }
            }
            catch { return null; }
        }

        private static void PrepareNativeWebView2Loader(string dataDir)
        {
            string dir = Path.Combine(dataDir, "webview2_loader");
            try { Directory.CreateDirectory(dir); } catch { return; }
            string loader = Path.Combine(dir, "WebView2Loader.dll");
            try
            {
                using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("sfs.WebView2Loader.dll"))
                {
                    if (s != null && (!File.Exists(loader) || new FileInfo(loader).Length != s.Length))
                    {
                        using (var fs = File.Create(loader)) s.CopyTo(fs);
                    }
                }
            }
            catch { }
            if (File.Exists(loader))
            {
                NativeWin32.SetDllDirectory(dir);
                NativeWin32.LoadLibrary(loader);
            }
        }

        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        private static void RunUiShell(string rootDir, string dataDir, ShellOptions opts, uint activateMsg)
        {
            Application.Run(new StudioMainForm(rootDir, dataDir, opts, activateMsg));
        }

        [STAThread]
        private static int Main(string[] args)
        {
            string rootDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            var opts = new ShellOptions();
            for (int i = 0; i < (args != null ? args.Length : 0); i++)
            {
                string a = args[i];
                if (a == "--lan") opts.AllowLan = true;
                else if (a == "--no-window") opts.NoWindow = true;
                else if (a == "--devtools") opts.DevTools = true;
                else if (a == "--new-window") opts.SingleInstance = false;
                else if (a == "--port" && i + 1 < args.Length)
                {
                    int p;
                    if (int.TryParse(args[++i], out p) && p > 0 && p < 65536) opts.Port = p;
                }
                else if (a == "--project" && i + 1 < args.Length)
                {
                    opts.ProjectDir = args[++i];
                }
            }

            string dataDir = PathResolver.ResolveDataDir(rootDir);
            try { Directory.CreateDirectory(dataDir); } catch { }
            ShellLog.Init(dataDir);

            // Headless --no-window mode for clean automated verification (skips WebView2)
            if (opts.NoWindow)
            {
                Process proc;
                IntPtr job;
                string err;
                if (!BackendManager.EnsureRunning(rootDir, dataDir, opts, out proc, out job, out err))
                {
                    try { Console.Error.WriteLine(err); } catch { }
                    return 5;
                }
                if (proc != null)
                {
                    proc.WaitForExit();
                    int code = proc.ExitCode;
                    BackendManager.StopOwned(ref proc, ref job, 0);
                    return code;
                }
                return 0;
            }

            NativeWin32.EnablePerMonitorDpi();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _wv2Dir = Path.Combine(rootDir, "packaging", "native", "webview2");
            AppDomain.CurrentDomain.AssemblyResolve += OnAssemblyResolve;
            PrepareNativeWebView2Loader(dataDir);

            uint activateMsg = NativeWin32.RegisterWindowMessage("SciFigureStudio_Activate_" + opts.Port);
            bool createdNew;
            using (var mutex = new Mutex(true, "Local\\SciFigureStudio_Shell_" + opts.Port, out createdNew))
            {
                if (opts.SingleInstance && !createdNew)
                {
                    NativeWin32.PostMessage(NativeWin32.HWND_BROADCAST, activateMsg, IntPtr.Zero, IntPtr.Zero);
                    return 0;
                }
                RunUiShell(rootDir, dataDir, opts, activateMsg);
            }
            return 0;
        }
    }
}
