@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动科研配图人机协同桌面工作台（零额外 API 模式）...
python "%~dp0app\server.py" --port 8788
pause
