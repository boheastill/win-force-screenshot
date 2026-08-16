@echo off
chcp 65001 >nul
title Win-Force-Screenshot 服务安装程序 (管理员)

:: 检查是否具备管理员权限，若无则自动弹出 UAC 提权
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在请求管理员权限以穿透高权限窗口...
    powershell -NoProfile -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

set "ROOT_DIR=%~dp0.."
pushd "%ROOT_DIR%"

echo ========================================================
echo   Win-Force-Screenshot 全局强制截屏服务 - 一键安装
echo ========================================================

:: 1. 检查 Python 环境
where pythonw >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 未检测到 pythonw，请确保已安装 Python 并勾选了 Add to PATH。
    pause
    exit /b 1
)

for /f "delims=" %%I in ('where pythonw') do set "PYTHONW_PATH=%%I" & goto :found_pythonw
:found_pythonw

echo [1/3] 检测到 Python 路径: %PYTHONW_PATH%

:: 2. 安装依赖库
echo [2/3] 检查并安装 Python 依赖库 (PyQt6, Pillow, pywin32)...
python -m pip install -r "%ROOT_DIR%\requirements.txt" >nul 2>&1

:: 3. 注册系统计划任务
echo [3/3] 注册 Windows 计划任务 (最高管理员权限开机自启)...
schtasks /End /TN "ForceScreenshotService" >nul 2>&1
schtasks /Delete /TN "ForceScreenshotService" /F >nul 2>&1
wmic process where "commandline like '%%force_screenshot.py%%'" call terminate >nul 2>&1

schtasks /Create /TN "ForceScreenshotService" /TR "\"%PYTHONW_PATH%\" \"%ROOT_DIR%\src\force_screenshot.py\"" /SC ONLOGON /RL HIGHEST /F >nul 2>&1

if %errorlevel% equ 0 (
    echo.
    echo ✅ 计划任务注册成功！已固化为最高权限自启。
    echo 正在启动服务...
    schtasks /Run /TN "ForceScreenshotService" >nul 2>&1
    echo.
    echo 🚀 服务已在后台成功启动！
    echo.
    echo 👉 使用方法：随时按下键盘右上角的【Print Screen】键即可截屏！
) else (
    echo ❌ 计划任务注册失败，请检查系统安全策略。
)

popd
echo.
echo 按任意键退出安装程序...
pause >nul
