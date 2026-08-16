#!/usr/bin/env bash
# Win-Force-Screenshot - Linux 一键卸载与停止服务
SERVICE_NAME="force-screenshot"
SERVICE_FILE="${HOME}/.config/systemd/user/${SERVICE_NAME}.service"

echo "正在停止并移除 ${SERVICE_NAME} 服务..."
systemctl --user stop "$SERVICE_NAME" 2>/dev/null || true
systemctl --user disable "$SERVICE_NAME" 2>/dev/null || true
rm -f "$SERVICE_FILE"
systemctl --user daemon-reload

echo "✅ Linux 守护服务已成功卸载并停止。"
