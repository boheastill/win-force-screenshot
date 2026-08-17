@echo off
chcp 65001 >nul
title 卸载 Win-Force-Screenshot 服务

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [提示] 正在请求管理员权限以卸载服务...
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "try { Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs } catch { exit 100 }"
    if %errorlevel% equ 100 echo ❌ 操作已取消。 & pause
    exit /b
)

echo 正在停止并移除 Win-Force-Screenshot 计划任务与相关进程...
schtasks /End /TN "ForceScreenshotService" >nul 2>&1
schtasks /Delete /TN "ForceScreenshotService" /F >nul 2>&1

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like '*force_screenshot.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo.
echo ✅ 服务与后台进程已成功清理。
echo.
pause
