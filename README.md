# 🚀 Win-Force-Screenshot (Universal Edition)

> **全平台 (Windows 10/11 & Linux) 强制全局截屏与智能即时批注利器**  
> 专治“打开高权限软件（如 Zadig、任务管理器、刷机工具、全屏游戏等）导致截屏键失效”，并带来类似 macOS / iOS 风格的极速直通与就地二次编辑体验。

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011%20%7C%20Linux-blue.svg)](https://github.com/boheastill/win-force-screenshot)
[![Python](https://img.shields.io/badge/Python-3.9%2B-brightgreen.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PyQt6-green.svg)](https://pypi.org/project/PyQt6/)
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)

---

## ✨ 核心特性

1. **⚡ 击穿一切权限壁垒（Windows 穿透 UIPI / Linux 全局监听）**
   * **Windows**：采用系统计划任务（最高管理员特权 `RL HIGHEST`）常驻运行。无论前台是 **Zadig (驱动工具)、刷机工具、任务管理器还是全屏游戏**，按键均 100% 强制响应。
   * **Linux**：无缝对接 X11 / Wayland 全局监听与 `systemd --user` 用户级常驻守护。

2. **📋 0 延迟极速直通流程**
   * 按下键盘右上角的 `Print Screen` 瞬间：
     * 📸 **全屏多显示器自动抓取**；
     * 📋 **自动写入剪贴板**（Windows: 剥离头部的标准 `CF_DIB` 格式；Linux: 原生剪贴板）；
     * 💾 **自动保存原图** 到 `Pictures/Screenshots`（带精确时间戳）；
     * 🔊 **轻脆蜂鸣提示音** 确认触发。

3. **🎨 智能悬浮预览与就地批注（macOS / iOS 体验）**
   * 截屏后屏幕右下角平滑滑出 **半透明磨砂卡片预览**（3.5 秒自动淡出，不抢游戏或打字焦点）。
   * **需要二次编辑？** 随手点击卡片，原地展开现代化快速工作台：
     * ✂️ **自由裁剪 (Crop)**：随意框选感兴趣区域，背景自动暗化。
     * 🔲 **高亮几何图形**：360° 全向精准箭头、矩形、椭圆。
     * ✏️ **涂鸦画笔 (Pen)**：Path 缓存加速，高刷鼠标滑动 0 掉帧。
     * 🔲 **马赛克 (Mosaic)**：敏感信息与密码隐私遮挡。
     * 🔤 **气泡文字 (Text)**：高对比度文字标注。
     * ↩️ **撤销历史**：`Ctrl + Z`（50 步防爆上限）。
     * ✔️ **完成并复制**：按 `Enter` 自动合并图层，**重新写入剪贴板**并覆盖保存！

4. **🛡️ 严格按键隔离与高自愈性**
   * 仅拦截硬件虚拟键码 `VK_SNAPSHOT (0x2C)`，其他按键全直通系统，绝对无感知。
   * 消息循环内置 **10 秒看门狗 (Watchdog) 探活机制**，支持休眠唤醒、锁屏解锁自动重连。

---

## 🚀 跨平台快速部署 (Quick Start)

### 🪟 Windows 部署（支持新电脑免 Python 绿色模式）

#### 方式 A：源码直接安装
1. 克隆仓库：
   ```bash
   git clone https://github.com/boheastill/win-force-screenshot.git
   cd win-force-screenshot
   ```
2. 双击运行 **`scripts\install_service.bat`** 即可。

#### 方式 B：新电脑零依赖独立免装运行（推荐）
1. 在有 Python 的电脑上运行 **`scripts\build_standalone.bat`**（自动生成 `dist\win-force-screenshot.exe`）。
2. 将项目拷到新电脑上，双击 **`scripts\install_service.bat`**，安装脚本会**优先使用单文件 EXE，新电脑无需安装 Python 即可秒级装载**！

---

### 🐧 Linux 部署 (Ubuntu / Debian / Arch / Fedora)

```bash
git clone https://github.com/boheastill/win-force-screenshot.git
cd win-force-screenshot
./scripts/install_linux.sh
```
*服务将自动注册为 `systemd --user` 守护进程并在开机时自启运行。*

---

## 📂 项目结构

```text
win-force-screenshot/
├── README.md                           # 项目说明与上手指南
├── requirements.txt                    # Python 依赖清单
├── LICENSE                             # MIT 开源许可
├── src/
│   └── force_screenshot.py            # 核心实现 (Windows/Linux 双平台自适应)
├── scripts/
│   ├── install_service.bat             # [Windows] 管理员一键安装与开机自启
│   ├── uninstall_service.bat           # [Windows] 一键卸载服务
│   ├── start_foreground.bat            # [Windows] 前台控制台调试运行
│   ├── stop_service.bat                # [Windows] 停止后台服务
│   ├── build_standalone.bat            # [Windows] 单文件免装 EXE 打包工具
│   ├── install_linux.sh                # [Linux] 一键注册 systemd 用户服务
│   └── uninstall_linux.sh              # [Linux] 卸载 Linux 服务
└── docs/
    ├── ARCHITECTURE.md                 # UIPI 穿透、64位 ABI 与防死锁原理解析
    └── TECH_STACK_COMPARISON.md        # 四大工程技术栈深度对比与权衡报告
```

---

## 📄 License
[MIT License](LICENSE) © 2026 boheastill
