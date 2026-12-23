@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在以局域网手机同连模式启动科研配图工作台（AI 操控与目录功能仍仅限本机回环访问）...
python "%~dp0app\server.py" --port 8788 --lan
pause
