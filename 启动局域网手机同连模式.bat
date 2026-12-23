@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动科研配图工作台（手机伴侣同连模式：手机扫码或输入 6 位配对码即可解锁 AI）...
python "%~dp0app\server.py" --port 8788 --lan
pause
