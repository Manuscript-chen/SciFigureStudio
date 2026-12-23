@echo off
chcp 65001 >nul
echo 正在将 SciFigureStudio 本地画布工具注册为 Antigravity MCP 服务（零额外 API）...
agy mcp add sci-figure-studio -- python "%~dp0app\mcp_server.py"
echo 注册完成！重启或刷新 Antigravity 后，AI 即可直接调用 canvas_inspect 与 canvas_apply_ops 操控打开的桌面画布。
pause
