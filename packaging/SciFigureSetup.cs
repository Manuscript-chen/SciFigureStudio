using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace SciFigureStudioSetup
{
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
            long next;
            if (origin == SeekOrigin.Begin) next = offset;
            else if (origin == SeekOrigin.Current) next = _position + offset;
            else next = _length + offset;

            if (next < 0) next = 0;
            if (next > _length) next = _length;
            _position = next;
            return _position;
        }

        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int offset, int count) { throw new NotSupportedException(); }
    }

    internal static class InstallEngine
    {
        public const string AppDisplayName = "科研图匠 (SciFigureStudio)";
        public const string AppVersion = "4.0.0";
        public const string AppPublisher = "SciFigureStudio";
        public const string UninstallRegPath = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\SciFigureStudio";
        private static readonly byte[] FooterMagic = Encoding.ASCII.GetBytes("SFSZIP01");

        public static string DefaultInstallDir()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs",
                "SciFigureStudio");
        }

        public static string UserDataDir()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SciFigureStudio");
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
            catch
            {
                return false;
            }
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
                using (Stream st = req.GetRequestStream())
                {
                    st.Write(body, 0, body.Length);
                }
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    resp.Close();
                }
                Thread.Sleep(600);
            }
            catch
            {
                // No running instance on default port
            }
        }

        public static void Install(
            string selfExe,
            string targetDir,
            bool createDesktopShortcut,
            bool createStartMenu,
            bool writeRegistry,
            bool shutdownDefaultPort,
            Action<int, string> onProgress)
        {
            long payloadOffset, payloadLength;
            if (!TryReadPayloadBounds(selfExe, out payloadOffset, out payloadLength))
            {
                throw new InvalidOperationException("安装包载荷校验失败（未检测到完整的离线数据包）。");
            }

            string fullTarget = Path.GetFullPath(targetDir).TrimEnd('\\', '/');
            if (fullTarget.Length < 4)
            {
                throw new InvalidOperationException("安装路径不安全，请选择具体文件夹。");
            }

            if (onProgress != null) onProgress(2, "正在检查运行中的实例...");
            if (shutdownDefaultPort)
            {
                ShutdownRunningStudio(8788);
            }

            Directory.CreateDirectory(fullTarget);

            if (onProgress != null) onProgress(5, "正在解压离线运行环境与科研图库...");
            using (var fs = new FileStream(selfExe, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var slice = new SliceStream(fs, payloadOffset, payloadLength))
            using (var zip = new ZipArchive(slice, ZipArchiveMode.Read, true))
            {
                int total = Math.Max(1, zip.Entries.Count);
                int idx = 0;
                string rootPrefix = DetectSingleRootPrefix(zip);

                foreach (ZipArchiveEntry entry in zip.Entries)
                {
                    idx++;
                    string rel = entry.FullName.Replace('/', '\\');
                    if (!string.IsNullOrEmpty(rootPrefix) && rel.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase))
                    {
                        rel = rel.Substring(rootPrefix.Length);
                    }
                    rel = rel.TrimStart('\\');
                    if (string.IsNullOrEmpty(rel)) continue;

                    // Installed mode uses %LOCALAPPDATA%\SciFigureStudio, never .portable marker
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

                    if (onProgress != null && (idx % 25 == 0 || idx == total))
                    {
                        int pct = 5 + (int)((idx * 85L) / total);
                        onProgress(Math.Min(90, pct), string.Format("正在释放文件 ({0}/{1})...", idx, total));
                    }
                }
            }

            // Write lightweight Uninstall.exe (stub only, excluding appended payload)
            if (onProgress != null) onProgress(92, "正在生成卸载程序...");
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

            string mainExe = Path.Combine(fullTarget, "SciFigureStudio.exe");
            if (createDesktopShortcut)
            {
                if (onProgress != null) onProgress(95, "正在创建桌面快捷方式...");
                string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                CreateShortcut(Path.Combine(desktop, "科研图匠.lnk"), mainExe, "", fullTarget, "科研图匠 · 离线矢量科研绘图桌面工作台");
            }

            if (createStartMenu)
            {
                if (onProgress != null) onProgress(97, "正在创建开始菜单快捷方式...");
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                string smDir = Path.Combine(programs, "科研图匠");
                Directory.CreateDirectory(smDir);
                CreateShortcut(Path.Combine(smDir, "科研图匠.lnk"), mainExe, "", fullTarget, "启动科研图匠桌面工作台");
                CreateShortcut(Path.Combine(smDir, "科研图匠（手机扫码同连）.lnk"), mainExe, "--lan", fullTarget, "启动科研图匠并开放局域网手机配对");
                CreateShortcut(Path.Combine(smDir, "卸载科研图匠.lnk"), uninstExe, "--uninstall", fullTarget, "卸载科研图匠");
            }

            if (writeRegistry)
            {
                if (onProgress != null) onProgress(99, "正在写入用户级应用注册信息...");
                using (RegistryKey key = Registry.CurrentUser.CreateSubKey(UninstallRegPath))
                {
                    if (key != null)
                    {
                        key.SetValue("DisplayName", AppDisplayName);
                        key.SetValue("DisplayVersion", AppVersion);
                        key.SetValue("Publisher", AppPublisher);
                        key.SetValue("InstallLocation", fullTarget);
                        key.SetValue("DisplayIcon", mainExe + ",0");
                        key.SetValue("UninstallString", "\"" + uninstExe + "\" --uninstall");
                        key.SetValue("QuietUninstallString", "\"" + uninstExe + "\" --uninstall-silent");
                        key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                        key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                    }
                }
            }

            if (onProgress != null) onProgress(100, "安装完成");
        }

        public static void Uninstall(
            string targetDir,
            bool removeUserData,
            bool removeShortcuts,
            bool removeRegistry,
            bool shutdownDefaultPort)
        {
            string fullTarget = Path.GetFullPath(targetDir).TrimEnd('\\', '/');
            if (fullTarget.Length < 4)
            {
                throw new InvalidOperationException("卸载路径异常，已中止删除。");
            }

            if (shutdownDefaultPort)
            {
                ShutdownRunningStudio(8788);
            }

            if (removeShortcuts)
            {
                string desktopLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "科研图匠.lnk");
                TryDeleteFile(desktopLnk);
                string smDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "科研图匠");
                TryDeleteDir(smDir);
            }

            if (removeRegistry)
            {
                try { Registry.CurrentUser.DeleteSubKeyTree(UninstallRegPath, false); } catch { }
            }

            if (removeUserData)
            {
                TryDeleteDir(UserDataDir());
            }

            // Delete all files except potentially running Uninstall.exe, then schedule clean folder cleanup
            if (Directory.Exists(fullTarget))
            {
                string selfPath = Path.GetFullPath(Assembly.GetExecutingAssembly().Location);
                bool runningInsideTarget = selfPath.StartsWith(fullTarget + "\\", StringComparison.OrdinalIgnoreCase);

                foreach (string dir in Directory.GetDirectories(fullTarget))
                {
                    TryDeleteDir(dir);
                }
                foreach (string file in Directory.GetFiles(fullTarget))
                {
                    if (runningInsideTarget && string.Equals(Path.GetFullPath(file), selfPath, StringComparison.OrdinalIgnoreCase))
                    {
                        continue;
                    }
                    TryDeleteFile(file);
                }

                if (runningInsideTarget)
                {
                    var psi = new ProcessStartInfo();
                    psi.FileName = "cmd.exe";
                    psi.Arguments = string.Format("/c ping 127.0.0.1 -n 2 >nul & rmdir /s /q \"{0}\"", fullTarget);
                    psi.WindowStyle = ProcessWindowStyle.Hidden;
                    psi.CreateNoWindow = true;
                    psi.UseShellExecute = false;
                    try { Process.Start(psi); } catch { }
                }
                else
                {
                    TryDeleteDir(fullTarget);
                }
            }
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

        private static void CreateShortcut(string lnkPath, string targetExe, string args, string workDir, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object shortcut = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { lnkPath });
            Type scType = shortcut.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetExe });
            scType.InvokeMember("Arguments", BindingFlags.SetProperty, null, shortcut, new object[] { args });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workDir });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description });
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { targetExe + ",0" });
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
        }

        private static void TryDeleteFile(string path)
        {
            try
            {
                if (File.Exists(path)) File.Delete(path);
            }
            catch { }
        }

        private static void TryDeleteDir(string path)
        {
            try
            {
                if (Directory.Exists(path)) Directory.Delete(path, true);
            }
            catch { }
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly string _selfExe;
        private readonly TextBox _dirBox;
        private readonly CheckBox _chkDesktop;
        private readonly CheckBox _chkLaunch;
        private readonly ProgressBar _progress;
        private readonly Label _statusLabel;
        private readonly Button _installBtn;
        private readonly Button _browseBtn;

        public SetupForm(string selfExe, string initialDir)
        {
            _selfExe = selfExe;
            Text = "安装 科研图匠 · SciFigureStudio v" + InstallEngine.AppVersion;
            ClientSize = new Size(520, 310);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(248, 250, 252);
            Font = new Font("Microsoft YaHei UI", 9.5f);
            try { Icon = Icon.ExtractAssociatedIcon(selfExe); } catch { }

            var title = new Label();
            title.Text = "科研图匠 · SciFigureStudio v" + InstallEngine.AppVersion;
            title.Font = new Font("Microsoft YaHei UI", 13.5f, FontStyle.Bold);
            title.ForeColor = Color.FromArgb(15, 23, 42);
            title.Location = new Point(24, 20);
            title.AutoSize = true;

            var sub = new Label();
            sub.Text = "离线矢量科研绘图桌面工作台 · 内置独立 Python 运行时，无需管理员权限";
            sub.ForeColor = Color.FromArgb(71, 85, 105);
            sub.Location = new Point(24, 52);
            sub.AutoSize = true;

            var pathLbl = new Label();
            pathLbl.Text = "安装目录（仅当前用户，个人图稿独立存放在本地应用数据目录）";
            pathLbl.ForeColor = Color.FromArgb(51, 65, 85);
            pathLbl.Location = new Point(24, 92);
            pathLbl.AutoSize = true;

            _dirBox = new TextBox();
            _dirBox.Text = initialDir;
            _dirBox.Location = new Point(24, 118);
            _dirBox.Size = new Size(384, 26);

            _browseBtn = new Button();
            _browseBtn.Text = "浏览...";
            _browseBtn.Location = new Point(416, 116);
            _browseBtn.Size = new Size(80, 28);
            _browseBtn.Click += OnBrowse;

            _chkDesktop = new CheckBox();
            _chkDesktop.Text = "创建桌面与开始菜单快捷方式";
            _chkDesktop.Checked = true;
            _chkDesktop.Location = new Point(24, 158);
            _chkDesktop.AutoSize = true;

            _chkLaunch = new CheckBox();
            _chkLaunch.Text = "安装完成后立即启动 科研图匠";
            _chkLaunch.Checked = true;
            _chkLaunch.Location = new Point(24, 186);
            _chkLaunch.AutoSize = true;

            _progress = new ProgressBar();
            _progress.Location = new Point(24, 224);
            _progress.Size = new Size(472, 18);
            _progress.Minimum = 0;
            _progress.Maximum = 100;

            _statusLabel = new Label();
            _statusLabel.Text = "点击下方按钮开始一键安装。";
            _statusLabel.ForeColor = Color.FromArgb(71, 85, 105);
            _statusLabel.Location = new Point(24, 248);
            _statusLabel.Size = new Size(320, 24);

            _installBtn = new Button();
            _installBtn.Text = "立即安装";
            _installBtn.BackColor = Color.FromArgb(15, 118, 110);
            _installBtn.ForeColor = Color.White;
            _installBtn.FlatStyle = FlatStyle.Flat;
            _installBtn.FlatAppearance.BorderSize = 0;
            _installBtn.Location = new Point(380, 256);
            _installBtn.Size = new Size(116, 34);
            _installBtn.Click += OnInstallClick;

            Controls.AddRange(new Control[]
            {
                title, sub, pathLbl, _dirBox, _browseBtn,
                _chkDesktop, _chkLaunch, _progress, _statusLabel, _installBtn
            });
        }

        private void OnBrowse(object sender, EventArgs e)
        {
            using (var dlg = new FolderBrowserDialog())
            {
                dlg.Description = "选择 科研图匠 的安装位置";
                dlg.SelectedPath = _dirBox.Text;
                if (dlg.ShowDialog(this) == DialogResult.OK && !string.IsNullOrEmpty(dlg.SelectedPath))
                {
                    _dirBox.Text = dlg.SelectedPath;
                }
            }
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string targetDir = _dirBox.Text.Trim();
            if (string.IsNullOrEmpty(targetDir))
            {
                MessageBox.Show(this, "请填写有效的安装目录。", "提示", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            bool shortcuts = _chkDesktop.Checked;
            bool launchAfter = _chkLaunch.Checked;

            _installBtn.Enabled = false;
            _browseBtn.Enabled = false;
            _dirBox.Enabled = false;
            _chkDesktop.Enabled = false;
            _chkLaunch.Enabled = false;

            var worker = new Thread(delegate()
            {
                try
                {
                    InstallEngine.Install(
                        _selfExe,
                        targetDir,
                        shortcuts,
                        shortcuts,
                        true,
                        true,
                        delegate(int pct, string text)
                        {
                            BeginInvoke((Action)delegate()
                            {
                                _progress.Value = Math.Max(0, Math.Min(100, pct));
                                _statusLabel.Text = text;
                            });
                        });

                    BeginInvoke((Action)delegate()
                    {
                        if (launchAfter)
                        {
                            string exe = Path.Combine(targetDir, "SciFigureStudio.exe");
                            if (File.Exists(exe))
                            {
                                Process.Start(new ProcessStartInfo(exe) { WorkingDirectory = targetDir, UseShellExecute = true });
                            }
                        }
                        else
                        {
                            MessageBox.Show(this, "科研图匠已安装完成！", "安装完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                        }
                        Close();
                    });
                }
                catch (Exception ex)
                {
                    BeginInvoke((Action)delegate()
                    {
                        _installBtn.Enabled = true;
                        _browseBtn.Enabled = true;
                        _dirBox.Enabled = true;
                        _chkDesktop.Enabled = true;
                        _chkLaunch.Enabled = true;
                        _statusLabel.Text = "安装中止，请检查目录权限或磁盘空间。";
                        string hint = ex is UnauthorizedAccessException
                            ? "\n\n提示：目标目录权限受限或被本机安全软件拦截。你可以点“浏览...”改选其他普通目录，或直接使用绿色免安装版压缩包。"
                            : "";
                        MessageBox.Show(this, "安装失败：\n" + ex.Message + hint, "安装错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    });
                }
            });
            worker.IsBackground = true;
            worker.Start();
        }
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            string selfExe = Assembly.GetExecutingAssembly().Location;
            string selfName = Path.GetFileName(selfExe);
            bool silent = false;
            bool uninstall = string.Equals(selfName, "Uninstall.exe", StringComparison.OrdinalIgnoreCase);
            bool removeUserData = false;
            bool noShortcuts = false;
            bool noRegistry = false;
            bool noShutdown = false;
            string dirArg = "";

            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                if (a == "--silent") silent = true;
                else if (a == "--uninstall") uninstall = true;
                else if (a == "--uninstall-silent") { uninstall = true; silent = true; }
                else if (a == "--remove-user-data") removeUserData = true;
                else if (a == "--no-shortcuts") noShortcuts = true;
                else if (a == "--no-registry") noRegistry = true;
                else if (a == "--no-shutdown") noShutdown = true;
                else if (a == "--dir" && i + 1 < args.Length) dirArg = args[++i];
            }

            if (uninstall)
            {
                string targetDir = !string.IsNullOrEmpty(dirArg)
                    ? dirArg
                    : (string.Equals(selfName, "Uninstall.exe", StringComparison.OrdinalIgnoreCase)
                        ? Path.GetDirectoryName(selfExe)
                        : InstallEngine.DefaultInstallDir());

                if (!silent)
                {
                    DialogResult confirm = MessageBox.Show(
                        "确定卸载 科研图匠 (SciFigureStudio) 吗？\n\n程序目录：\n" + targetDir +
                        "\n\n你的个人科研图稿与偏好保存在本地应用数据目录，默认不会被删除。",
                        "卸载 科研图匠",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Question);
                    if (confirm != DialogResult.Yes) return 0;
                }

                try
                {
                    InstallEngine.Uninstall(targetDir, removeUserData, !noShortcuts, !noRegistry, !noShutdown);
                    if (!silent)
                    {
                        MessageBox.Show("科研图匠已卸载完成。", "卸载完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    }
                    return 0;
                }
                catch (Exception ex)
                {
                    if (!silent) MessageBox.Show("卸载失败：\n" + ex.Message, "卸载错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 2;
                }
            }

            string installDir = !string.IsNullOrEmpty(dirArg) ? dirArg : InstallEngine.DefaultInstallDir();
            if (silent)
            {
                try
                {
                    InstallEngine.Install(selfExe, installDir, !noShortcuts, !noShortcuts, !noRegistry, !noShutdown, null);
                    return 0;
                }
                catch (Exception ex)
                {
                    try { Console.Error.WriteLine("Silent install failed: " + ex.Message); } catch { }
                    return 3;
                }
            }

            Application.Run(new SetupForm(selfExe, installDir));
            return 0;
        }
    }
}
