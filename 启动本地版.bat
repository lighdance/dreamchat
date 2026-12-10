@echo off
chcp 65001 >nul
title 星梦智能助手 - 本地后端
cd /d "%~dp0backend"

echo ============================================
echo   星梦智能助手 本地启动中...
echo   启动后会自动打开网页，请勿关闭弹出的黑窗口
echo   演示账号: demo   密码: Demo1234
echo ============================================
echo.

start "星梦后端服务" cmd /k ""%~dp0backend\.venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000"

timeout /t 5 /nobreak >nul
start "" "http://localhost:8000"

echo 已在浏览器打开 http://localhost:8000
echo 若提示端口被占用，说明后端已在运行，直接刷新网页即可。
echo 关闭弹出的“星梦后端服务”黑窗口即可停止后端。
pause
