@echo off
chcp 65001 >nul
title Win-Force-Screenshot (前台调试运行)
color 0B
set "ROOT_DIR=%~dp0.."
python "%ROOT_DIR%\src\force_screenshot.py"
pause
