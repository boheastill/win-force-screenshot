#!/usr/bin/env bash
# Win-Force-Screenshot - Linux 一键安装并注册 systemd 用户服务
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
SERVICE_NAME="force-screenshot"
SERVICE_FILE="${HOME}/.config/systemd/user/${SERVICE_NAME}.service"

echo "========================================================"
echo "  Win-Force-Screenshot (Linux 守护服务) - 一键安装"
echo "========================================================"

# 1. 检测 Python 环境
PYTHON_BIN=""
if [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then
    PYTHON_BIN="$VIRTUAL_ENV/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python)"
else
    echo "❌ 未检测到 Python 环境，请先安装 python3。"
    exit 1
fi

echo "[1/3] 锁定 Python 解释器: $PYTHON_BIN"

# 2. 检查依赖
echo "[2/3] 检查 Python 依赖库..."
"$PYTHON_BIN" -m pip install -r "$ROOT_DIR/requirements.txt" --quiet || {
    echo "⚠️ 自动安装依赖遇到环境受限，尝试通过当前环境运行..."
}

# 3. 创建 systemd 用户服务
echo "[3/3] 注册 systemd 用户级守护服务..."
mkdir -p "${HOME}/.config/systemd/user"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=Universal Force Screenshot & Annotation Service
After=graphical-session.target

[Service]
Type=simple
Environment="DISPLAY=:0"
Environment="WAYLAND_DISPLAY=wayland-0"
Environment="XDG_CURRENT_DESKTOP=${XDG_CURRENT_DESKTOP}"
ExecStart=${PYTHON_BIN} ${ROOT_DIR}/src/force_screenshot.py
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable "$SERVICE_NAME"
systemctl --user restart "$SERVICE_NAME"

echo ""
echo "✅ 安装成功！服务已开机自启并在后台运行。"
echo "👉 随时按下键盘上的【Print Screen】键即可截屏！"
echo "查看状态命令: systemctl --user status $SERVICE_NAME"
