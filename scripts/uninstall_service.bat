@echo off
chcp 65001 >nul
title 卸载 Win-Force-Screenshot 服务

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在请求管理员权限...
    powershell -NoProfile -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

echo 正在停止并移除 Win-Force-Screenshot 计划任务与进程...
schtasks /End /TN "ForceScreenshotService" >nul 2>&1
schtasks /Delete /TN "ForceScreenshotService" /F >nul 2>&1
wmic process where "commandline like '%%force_screenshot.py%%'" call terminate >nul 2>&1

echo.
echo ✅ 服务已成功卸载并停止。
echo.
pause
