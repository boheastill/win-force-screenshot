@echo off
chcp 65001 >nul
echo 正在停止 Win-Force-Screenshot 截屏服务...
schtasks /End /TN "ForceScreenshotService" >nul 2>&1
wmic process where "commandline like '%%force_screenshot.py%%'" call terminate >nul 2>&1
echo 已成功停止。
timeout /t 2 >nul
