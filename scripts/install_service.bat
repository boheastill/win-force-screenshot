@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Win-Force-Screenshot 服务安装程序 (管理员)

:: 1. 检查管理员权限并安全提权
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [提示] 正在请求管理员权限以穿透 UIPI 高权限窗口...
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "try { Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs } catch { exit 100 }"
    if %errorlevel% equ 100 (
        echo.
        echo ❌ 用户取消了管理员授权，安装已中止。
        echo    请右键本脚本选择【以管理员身份运行】。
        echo.
        pause
    )
    exit /b
)

:: 2. 解析规范化的绝对路径 (去除 \..)
for %%I in ("%~dp0..") do set "ROOT_DIR=%%~fI"
set "SRC_FILE=%ROOT_DIR%\src\force_screenshot.py"
set "REQ_FILE=%ROOT_DIR%\requirements.txt"
set "STANDALONE_EXE=%ROOT_DIR%\dist\win-force-screenshot.exe"
if not exist "%STANDALONE_EXE%" set "STANDALONE_EXE=%ROOT_DIR%\win-force-screenshot.exe"

pushd "%ROOT_DIR%"

echo ========================================================
echo   Win-Force-Screenshot 全局强制截屏服务 - 一键安装
echo ========================================================
echo.

set "EXEC_PATH="
set "EXEC_ARGS="

:: 优先检测是否存在单文件独立绿色程序 (新机器 0 依赖免装 Python)
if exist "%STANDALONE_EXE%" (
    echo [模式] 发现单文件独立绿色版程序！
    echo       路径: %STANDALONE_EXE%
    echo       优势: 新机器无需安装 Python 与任何依赖环境。
    set "EXEC_PATH=%STANDALONE_EXE%"
    set "EXEC_ARGS="
    goto :register_task
)

:: 源码运行模式：智能探测 Python / pythonw 环境
echo [模式] 未发现打包版 EXE，使用源码 Python 解释器运行...
set "PYTHON_EXE="
set "PYTHONW_EXE="

if defined VIRTUAL_ENV (
    if exist "%VIRTUAL_ENV%\Scripts\pythonw.exe" (
        set "PYTHONW_EXE=%VIRTUAL_ENV%\Scripts\pythonw.exe"
        set "PYTHON_EXE=%VIRTUAL_ENV%\Scripts\python.exe"
    )
)

if not defined PYTHONW_EXE (
    for /f "delims=" %%I in ('where pythonw 2^>nul') do (
        set "CHECK_PATH=%%~fI"
        echo !CHECK_PATH! | findstr /I "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PYTHONW_EXE set "PYTHONW_EXE=!CHECK_PATH!"
        )
    )
)

if not defined PYTHON_EXE (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        set "CHECK_PATH=%%~fI"
        echo !CHECK_PATH! | findstr /I "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PYTHON_EXE (
                set "PYTHON_EXE=!CHECK_PATH!"
                for %%D in ("!CHECK_PATH!\..") do (
                    if exist "%%~fD\pythonw.exe" set "PYTHONW_EXE=%%~fD\pythonw.exe"
                )
            )
        )
    )
)

if not defined PYTHONW_EXE (
    for /f "delims=" %%I in ('py -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))" 2^>nul') do (
        if exist "%%I" (
            set "PYTHONW_EXE=%%I"
            set "PYTHON_EXE=%%~dpIpython.exe"
        )
    )
)

if not defined PYTHONW_EXE (
    echo ❌ 未能找到可用的标准 Python 环境！
    echo    请安装官方 Python (https://www.python.org/) 并勾选【Add python.exe to PATH】。
    echo    或运行 scripts\build_standalone.bat 生成免 Python 单文件绿色版。
    echo.
    popd
    pause
    exit /b 1
)

if not defined PYTHON_EXE (
    for %%D in ("%PYTHONW_EXE%\..") do set "PYTHON_EXE=%%~fD\python.exe"
)

echo [1/3] 锁定 Python 运行核心: 
echo       后台运行: %PYTHONW_EXE%
echo       包管理器: %PYTHON_EXE%
echo.

echo [2/3] 检查并同步 Python 依赖环境 (PyQt6, Pillow, pynput)...
"%PYTHON_EXE%" -m pip install -r "%REQ_FILE%" --disable-pip-version-check
if %errorlevel% neq 0 (
    echo.
    echo ❌ 依赖安装失败，请检查网络输出或代理设置。
    popd
    pause
    exit /b 1
)

set "EXEC_PATH=%PYTHONW_EXE%"
set "EXEC_ARGS=\"%SRC_FILE%\""

:register_task
echo.
echo [3/3] 注册 Windows 计划任务 (最高管理员特权开机自启)...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like '*force_screenshot*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

if not defined EXEC_ARGS (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$action = New-ScheduledTaskAction -Execute '%EXEC_PATH%' -WorkingDirectory '%ROOT_DIR%';" ^
        "$trigger = New-ScheduledTaskTrigger -AtLogOn;" ^
        "$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest;" ^
        "$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 0) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1);" ^
        "$task = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings;" ^
        "Register-ScheduledTask -TaskName 'ForceScreenshotService' -InputObject $task -Force | Out-Null"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$action = New-ScheduledTaskAction -Execute '%EXEC_PATH%' -Argument '%EXEC_ARGS%' -WorkingDirectory '%ROOT_DIR%';" ^
        "$trigger = New-ScheduledTaskTrigger -AtLogOn;" ^
        "$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest;" ^
        "$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 0) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1);" ^
        "$task = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings;" ^
        "Register-ScheduledTask -TaskName 'ForceScreenshotService' -InputObject $task -Force | Out-Null"
)

if %errorlevel% equ 0 (
    echo.
    echo ✅ 计划任务注册成功！(已解除笔记本电池限制与超时锁定)
    echo 正在启动服务...
    powershell -NoProfile -Command "Start-ScheduledTask -TaskName 'ForceScreenshotService'" >nul 2>&1
    echo.
    echo 🚀 服务已在后台成功启动！
    echo 👉 使用方法：随时按下键盘右上角的【Print Screen】键即可极速截屏！
) else (
    echo.
    echo ❌ 计划任务注册失败，请检查系统组策略与安全防护软件。
)

popd
echo.
echo 按任意键退出安装向导...
pause >nul
