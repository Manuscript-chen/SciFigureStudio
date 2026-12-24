using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

namespace SciFigureStudioLauncher
{
    internal sealed class JobObjectGuard : IDisposable
    {
        private IntPtr _handle;

        private const int JobObjectExtendedLimitInformation = 9;
        private const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000;

        [StructLayout(LayoutKind.Sequential)]
        private struct JOBOBJECT_BASIC_LIMIT_INFORMATION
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
        private struct IO_COUNTERS
        {
            public ulong ReadOperationCount;
            public ulong WriteOperationCount;
            public ulong OtherOperationCount;
            public ulong ReadTransferCount;
            public ulong WriteTransferCount;
            public ulong OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        {
            public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
            public IO_COUNTERS IoInfo;
            public UIntPtr ProcessMemoryLimit;
            public UIntPtr JobMemoryLimit;
            public UIntPtr PeakProcessMemoryUsed;
            public UIntPtr PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetInformationJobObject(
            IntPtr hJob,
            int JobObjectInfoClass,
            IntPtr lpJobObjectInfo,
            uint cbJobObjectInfoLength);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr hObject);

        public JobObjectGuard()
        {
            _handle = CreateJobObject(IntPtr.Zero, null);
            if (_handle == IntPtr.Zero) return;

            var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;

            int length = Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
            IntPtr ptr = Marshal.AllocHGlobal(length);
            try
            {
                Marshal.StructureToPtr(info, ptr, false);
                SetInformationJobObject(_handle, JobObjectExtendedLimitInformation, ptr, (uint)length);
            }
            finally
            {
                Marshal.FreeHGlobal(ptr);
            }
        }

        public void Attach(Process proc)
        {
            if (_handle != IntPtr.Zero && proc != null && !proc.HasExited)
            {
                AssignProcessToJobObject(_handle, proc.Handle);
            }
        }

        public void Dispose()
        {
            if (_handle != IntPtr.Zero)
            {
                CloseHandle(_handle);
                _handle = IntPtr.Zero;
            }
        }
    }

    internal sealed class HealthInfo
    {
        public bool Ok;
        public string Version;
        public bool LanMode;
    }

    internal static class Program
    {
        private const string AppVersion = "4.0.0";
        private static string _logPath = "";
        private static readonly object _logLock = new object();

        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            int port = 8788;
            bool lanMode = false;
            bool noWindow = false;
            string projectDir = "";

            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                if (a == "--lan")
                {
                    lanMode = true;
                }
                else if (a == "--no-window")
                {
                    noWindow = true;
                }
                else if (a == "--port" && i + 1 < args.Length)
                {
                    int parsed;
                    if (int.TryParse(args[++i], out parsed) && parsed > 0 && parsed < 65536)
                    {
                        port = parsed;
                    }
                }
                else if (a == "--project" && i + 1 < args.Length)
                {
                    projectDir = args[++i];
                }
            }

            string appDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            bool isPortable = File.Exists(Path.Combine(appDir, ".portable"));
            string envDataDir = Environment.GetEnvironmentVariable("SCIFIGURE_DATA_DIR");
            string envLocalApp = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            string localBase = !string.IsNullOrEmpty(envLocalApp)
                ? envLocalApp
                : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string dataDir = !string.IsNullOrEmpty(envDataDir)
                ? envDataDir
                : (isPortable ? Path.Combine(appDir, "data") : Path.Combine(localBase, "SciFigureStudio"));
            string memoryDir = Path.Combine(dataDir, "memory");
            string profileDir = Path.Combine(dataDir, ".app_profile");
            string logDir = Path.Combine(dataDir, "logs");

            try
            {
                Directory.CreateDirectory(dataDir);
                Directory.CreateDirectory(memoryDir);
                Directory.CreateDirectory(profileDir);
                Directory.CreateDirectory(logDir);
            }
            catch (Exception ex)
            {
                ShowFatal(noWindow, "无法创建程序数据目录：\n" + dataDir + "\n\n" + ex.Message);
                return 2;
            }

            _logPath = Path.Combine(logDir, "launcher.log");
            Log(string.Format("=== Launch SciFigureStudio v{0} (portable={1}, port={2}, lan={3}, noWindow={4}) ===",
                AppVersion, isPortable, port, lanMode, noWindow));

            string serverPy = Path.Combine(appDir, "app", "server.py");
            if (!File.Exists(serverPy))
            {
                string msg = "未找到核心服务文件：\n" + serverPy + "\n请确认压缩包已完整解压，不要在压缩预览窗口内直接双击运行。";
                Log("FATAL: " + msg);
                ShowFatal(noWindow, msg);
                return 3;
            }

            string pythonExe = ResolvePythonExe(appDir);
            if (string.IsNullOrEmpty(pythonExe))
            {
                string msg = "未找到内置 Python 运行时（runtime\\python.exe）。请重新解压完整发布包或重新安装。";
                Log("FATAL: " + msg);
                ShowFatal(noWindow, msg);
                return 4;
            }

            string localUrl = string.Format("http://127.0.0.1:{0}", port);

            // Single-instance & stale-version protection
            HealthInfo existing = ProbeHealth(port);
            if (existing != null && existing.Ok)
            {
                if (existing.Version == AppVersion && existing.LanMode == lanMode)
                {
                    Log("Existing v" + AppVersion + " instance already healthy on port " + port + ".");
                    if (!noWindow)
                    {
                        LaunchBrowserWindow(localUrl, profileDir);
                    }
                    return 0;
                }
                Log("Found stale/mismatched instance (v" + existing.Version + ", lan=" + existing.LanMode + "). Requesting graceful shutdown...");
                RequestShutdown(port);
                WaitPortReleased(port, 4500);
            }

            // Launch bundled Python backend inside Windows Job Object (2-attempt crash guard)
            using (var job = new JobObjectGuard())
            {
                Process backend = null;
                bool healthy = false;
                for (int attempt = 1; attempt <= 2; attempt++)
                {
                    Log(string.Format("Starting backend attempt {0}/2 with {1}", attempt, pythonExe));
                    backend = StartBackend(pythonExe, appDir, serverPy, port, lanMode, projectDir, dataDir, memoryDir);
                    if (backend == null)
                    {
                        continue;
                    }
                    job.Attach(backend);

                    healthy = WaitForHealth(port, backend, 25000);
                    if (healthy)
                    {
                        break;
                    }
                    Log("Backend failed to pass /api/health on attempt " + attempt);
                    SafeTerminate(backend);
                    backend = null;
                    Thread.Sleep(400);
                }

                if (!healthy || backend == null)
                {
                    string msg = "本地绘图服务启动失败（已自动重试 2 次）。\n\n请查看启动日志排查原因：\n" + _logPath;
                    Log("FATAL: Backend never became healthy.");
                    ShowFatal(noWindow, msg);
                    return 5;
                }

                Log("Backend healthy at " + localUrl + " (pid=" + backend.Id + ")");

                if (noWindow)
                {
                    backend.WaitForExit();
                    Log("Headless backend exited with code " + backend.ExitCode);
                    return backend.ExitCode;
                }

                DateTime startedAt = DateTime.UtcNow;
                Process browser = LaunchBrowserWindow(localUrl, profileDir);
                if (browser != null)
                {
                    Log("Opened app window (pid=" + browser.Id + ")");
                    while (!browser.HasExited && !backend.HasExited)
                    {
                        Thread.Sleep(250);
                    }
                    double elapsedSec = (DateTime.UtcNow - startedAt).TotalSeconds;
                    Log(string.Format("Browser process exited after {0:0.1}s (backendExited={1})", elapsedSec, backend.HasExited));

                    // If browser delegated to an existing window immediately (< 2.5s), stay resident until /api/shutdown
                    if (elapsedSec < 2.5 && !backend.HasExited)
                    {
                        Log("Browser delegated quickly; staying attached to backend lifecycle.");
                        backend.WaitForExit();
                    }
                }
                else
                {
                    Log("Fell back to system default browser; waiting for backend lifecycle.");
                    backend.WaitForExit();
                }

                if (!backend.HasExited)
                {
                    Log("Window closed; requesting graceful backend shutdown...");
                    RequestShutdown(port);
                    if (!backend.WaitForExit(4000))
                    {
                        Log("Backend did not exit within 4s; forcing termination via JobObject/Kill.");
                        SafeTerminate(backend);
                    }
                }
            }

            Log("Launcher exited cleanly.");
            return 0;
        }

        private static string ResolvePythonExe(string appDir)
        {
            string bundled = Path.Combine(appDir, "runtime", "python.exe");
            if (File.Exists(bundled)) return bundled;

            // Developer fallback: search PATH while strictly skipping Microsoft Store WindowsApps stub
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

        private static Process StartBackend(
            string pythonExe,
            string appDir,
            string serverPy,
            int port,
            bool lanMode,
            string projectDir,
            string dataDir,
            string memoryDir)
        {
            var argList = new List<string>();
            argList.Add("-s");
            argList.Add("-X");
            argList.Add("utf8");
            argList.Add(Quote(serverPy));
            argList.Add("--port");
            argList.Add(port.ToString());
            argList.Add("--no-window");
            if (lanMode) argList.Add("--lan");
            if (!string.IsNullOrEmpty(projectDir))
            {
                argList.Add("--project");
                argList.Add(Quote(projectDir));
            }

            var psi = new ProcessStartInfo();
            psi.FileName = pythonExe;
            psi.Arguments = string.Join(" ", argList.ToArray());
            psi.WorkingDirectory = appDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.RedirectStandardOutput = true;
            psi.RedirectStandardError = true;
            psi.StandardOutputEncoding = Encoding.UTF8;
            psi.StandardErrorEncoding = Encoding.UTF8;

            string runtimeDir = Path.Combine(appDir, "runtime");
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
            string mplDir = Path.Combine(dataDir, "mpl_cache");
            string tmpDir = Path.Combine(dataDir, "tmp");
            try { Directory.CreateDirectory(mplDir); } catch { }
            try { Directory.CreateDirectory(tmpDir); } catch { }
            psi.EnvironmentVariables["MPLCONFIGDIR"] = mplDir;
            psi.EnvironmentVariables["TEMP"] = tmpDir;
            psi.EnvironmentVariables["TMP"] = tmpDir;
            psi.EnvironmentVariables["SCIFIGURE_DATA_DIR"] = dataDir;
            psi.EnvironmentVariables["SCIFIGURE_MEMORY_DIR"] = memoryDir;
            psi.EnvironmentVariables["PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS"] = "1";

            var proc = new Process();
            proc.StartInfo = psi;
            proc.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
            {
                if (!string.IsNullOrEmpty(e.Data)) Log("[py-out] " + e.Data);
            };
            proc.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
            {
                if (!string.IsNullOrEmpty(e.Data)) Log("[py-err] " + e.Data);
            };

            try
            {
                proc.Start();
                proc.BeginOutputReadLine();
                proc.BeginErrorReadLine();
                return proc;
            }
            catch (Exception ex)
            {
                Log("Failed to spawn Python process: " + ex.Message);
                return null;
            }
        }

        private static bool WaitForHealth(int port, Process backend, int timeoutMs)
        {
            DateTime deadline = DateTime.UtcNow.AddMilliseconds(timeoutMs);
            while (DateTime.UtcNow < deadline)
            {
                if (backend.HasExited) return false;
                HealthInfo info = ProbeHealth(port);
                if (info != null && info.Ok) return true;
                Thread.Sleep(150);
            }
            return false;
        }

        private static HealthInfo ProbeHealth(int port)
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

        private static void RequestShutdown(int port)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(string.Format("http://127.0.0.1:{0}/api/shutdown", port));
                req.Proxy = null;
                req.Timeout = 2000;
                req.Method = "POST";
                req.ContentType = "application/json";
                byte[] payload = Encoding.UTF8.GetBytes("{}");
                req.ContentLength = payload.Length;
                using (Stream st = req.GetRequestStream())
                {
                    st.Write(payload, 0, payload.Length);
                }
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    resp.Close();
                }
            }
            catch
            {
                // Ignore if already exited
            }
        }

        private static void WaitPortReleased(int port, int timeoutMs)
        {
            DateTime deadline = DateTime.UtcNow.AddMilliseconds(timeoutMs);
            while (DateTime.UtcNow < deadline)
            {
                if (ProbeHealth(port) == null) return;
                Thread.Sleep(150);
            }
        }

        private static Process LaunchBrowserWindow(string url, string profileDir)
        {
            string localApp = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string[] candidates = new string[]
            {
                @"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Google\Chrome\Application\chrome.exe",
                Path.Combine(localApp, @"Google\Chrome\Application\chrome.exe")
            };

            string browserExe = "";
            for (int i = 0; i < candidates.Length; i++)
            {
                if (File.Exists(candidates[i]))
                {
                    browserExe = candidates[i];
                    break;
                }
            }

            if (!string.IsNullOrEmpty(browserExe))
            {
                var psi = new ProcessStartInfo();
                psi.FileName = browserExe;
                psi.Arguments = string.Format(
                    "--app={0} --user-data-dir={1} --window-size=1480,920 --disable-features=Translate --no-first-run --no-default-browser-check",
                    url, Quote(profileDir));
                psi.UseShellExecute = false;
                try
                {
                    return Process.Start(psi);
                }
                catch (Exception ex)
                {
                    Log("App-mode browser launch failed: " + ex.Message);
                }
            }

            try
            {
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            }
            catch (Exception ex)
            {
                Log("Default browser fallback failed: " + ex.Message);
            }
            return null;
        }

        private static void SafeTerminate(Process proc)
        {
            try
            {
                if (proc != null && !proc.HasExited)
                {
                    proc.Kill();
                    proc.WaitForExit(2000);
                }
            }
            catch
            {
                // Ignore race
            }
        }

        private static string Quote(string s)
        {
            return "\"" + s.Replace("\"", "\\\"") + "\"";
        }

        private static void Log(string line)
        {
            if (string.IsNullOrEmpty(_logPath)) return;
            lock (_logLock)
            {
                try
                {
                    File.AppendAllText(
                        _logPath,
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + line + Environment.NewLine,
                        Encoding.UTF8);
                }
                catch
                {
                    // Ignore log write failure
                }
            }
        }

        private static void ShowFatal(bool noWindow, string msg)
        {
            if (noWindow)
            {
                try { Console.Error.WriteLine(msg); } catch { }
                return;
            }
            MessageBox.Show(msg, "科研图匠 · 启动提示", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
