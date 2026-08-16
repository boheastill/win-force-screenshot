@echo off
chcp 65001 >nul
title Win-Force-Screenshot 单文件无依赖打包程序

set "ROOT_DIR=%~dp0.."
pushd "%ROOT_DIR%"

echo ========================================================
echo   Win-Force-Screenshot 单文件绿色版 (.exe) 自动构建
echo ========================================================
echo.

:: 检查 Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 未检测到 Python，请先安装 Python。
    pause
    exit /b 1
)

:: 检查/安装 PyInstaller
echo [1/3] 检查构建工具 PyInstaller...
python -m pip install pyinstaller -r requirements.txt --quiet

:: 执行单文件免黑框构建
echo.
echo [2/3] 正在生成单文件可执行程序 (无控制台黑框、独立便携)...
python -m PyInstaller ^
    --onefile ^
    --noconsole ^
    --name "win-force-screenshot" ^
    --distpath "%ROOT_DIR%\dist" ^
    --workpath "%ROOT_DIR%\build" ^
    --specpath "%ROOT_DIR%\build" ^
    --clean ^
    "%ROOT_DIR%\src\force_screenshot.py"

if %errorlevel% equ 0 (
    echo.
    echo ========================================================
    echo ✅ 构建成功！单文件程序已输出至:
    echo    %ROOT_DIR%\dist\win-force-screenshot.exe
    echo ========================================================
    echo 💡 在新电脑上使用：只需将 dist\win-force-screenshot.exe 拷过去
    echo    运行 scripts\install_service.bat 即可，新机器无需安装 Python！
) else (
    echo ❌ 构建失败，请查看上方输出。
)

popd
echo.
pause
