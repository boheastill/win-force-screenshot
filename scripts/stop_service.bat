@echo off
chcp 65001 >nul
echo 正在停止 Win-Force-Screenshot 截屏服务...
schtasks /End /TN "ForceScreenshotService" >nul 2>&1

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like '*force_screenshot.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo ✅ 后台服务已成功停止。
timeout /t 2 >nul
