<p align="center">
  <img src="assets/hero_banner.png" alt="Win-Force-Screenshot Banner" width="100%" />
</p>

<p align="center">
  <strong>⚡ 100% Reliable Global Screenshot & macOS-Style Instant Markup for Windows & Linux</strong><br>
  <em>专治各种“管理员/驱动/游戏窗口按键失灵”顽疾 · 0延迟极速存盘 · 3.5s智能悬浮就地批注 · 绿色单文件免配环境</em>
</p>

<p align="center">
  <a href="https://github.com/boheastill/win-force-screenshot/releases/latest"><img src="https://img.shields.io/github/v/release/boheastill/win-force-screenshot?color=blue&logo=github" alt="Latest Release"></a>
  <a href="https://github.com/boheastill/win-force-screenshot/releases"><img src="https://img.shields.io/github/downloads/boheastill/win-force-screenshot/total?color=success&logo=windows" alt="Downloads"></a>
  <a href="https://github.com/boheastill/win-force-screenshot"><img src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20%7C%20Linux-blue?logo=windows" alt="Platform"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-purple.svg" alt="License"></a>
</p>

---

## 🌟 为什么需要它？(The Core Problem & Solution)

<p align="center">
  <img src="assets/uipi_comparison.png" alt="UIPI Comparison" width="100%" />
</p>

* **❌ 传统工具的痛点 (Pain Point)**：当你打开 **Zadig (USB驱动工具)、刷机工具 (EDL/MiUnlock/紫罗兰)、任务管理器、注册表、或独占全屏游戏** 时，由于 Windows **UIPI (用户界面特权隔离)** 机制，系统自带的 `Win+Shift+S` 或 Snipaste 的键盘按键会**直接被内核丢弃并失效**。
* **✅ 本项目的解法 (Solution)**：通过 64 位原生系统级钩子（`WH_KEYBOARD_LL`）结合系统计划任务最高特权（`RL HIGHEST`），**同等/更高权限穿透 UIPI 屏障，无论当前前台是什么程序，按键 100% 必定强制捕获！**

---

## ⚡ 极简交互流程 (4-Step Intuitive Workflow)

<p align="center">
  <img src="assets/workflow_demo.png" alt="Workflow Demo" width="100%" />
</p>

```
按下 Print Screen
       │
       ├─► 1. 【0延迟直通】瞬间完成全屏捕获 ──► 自动写入剪贴板 (CF_DIB) ──► 原图存盘 (可直接 Ctrl+V 粘贴)
       │
       └─► 2. 【右下角智能悬浮预览】(类似 macOS / iOS 体验，WS_EX_NOACTIVATE 不抢焦点)
                 │
                 ├─► 忽略不理：3.5 秒后自动淡出消失，不影响游戏打字
                 │
                 └─► 点击卡片：原地展开【现代化快速批注工作台】
```

---

## 🎨 全功能快速批注工作台 (Instant Markup Suite)

<p align="center">
  <img src="assets/markup_toolbar_guide.png" alt="Markup Toolbar Guide" width="100%" />
</p>

点击右下角卡片即可秒级唤起全屏批注画板，工具一览：

| 工具 | 快捷键 / 操作 | 功能说明 (Features) |
| :--- | :--- | :--- |
| **✂️ 自由裁剪 (Crop)** | 鼠标拖拽框选 | 自由裁剪任意感兴趣区域，周边自动呈现电影级暗化遮罩 |
| **➡️ 360° 箭头 (Arrow)** | 鼠标拉线 | **真·全向箭头**（严格从起点指向终点，指示清晰无变形） |
| **🔲 矩形 / ⭕ 椭圆** | 拖拽绘制 | 重点区域加框高亮，支持 5 种预设高对比度色彩切换 |
| **✏️ 涂鸦画笔 (Pen)** | 自由书写 | 内置 **Path 贝塞尔缓存加速**，高刷电竞鼠标快速涂鸦 0 掉帧 |
| **🔲 隐私马赛克 (Mosaic)** | 框选区域 | **隐私遮挡神器**（自动像素化遮挡密码、敏感 Token） |
| **🔤 气泡文字 (Text)** | 点击画板输入 | 高对比度半透明气泡文字标注 |
| **↩️ 撤销历史 (Undo)** | **`Ctrl + Z`** | 支持 50 步撤销深度与内存防爆保护 |
| **✔️ 完成并复制** | **`Enter` 回车** | 自动合并所有图层，**重新写入剪贴板**并覆盖原图，随时可用 |
| **❌ 退出** | **`Esc`** | 放弃编辑退出 |

---

## 🚀 跨平台快速部署 (Quick Start)

### 🪟 Windows 部署（小白 0 思考 / 免装 Python）

> **推荐下载方式**：前往 [Releases 页面](https://github.com/boheastill/win-force-screenshot/releases/latest) 下载打包好的 `win-force-screenshot.exe` 单文件绿色版。

1. **克隆或下载项目**：
   ```bash
   git clone https://github.com/boheastill/win-force-screenshot.git
   cd win-force-screenshot
   ```
2. **一键安装**：
   * 进入 `scripts` 目录，双击运行 **`install_service.bat`**；
   * *(在弹出的管理员 UAC 授权提示中点击「是」即可)*；
   * **完工！** 安装脚本会自动将程序注册进系统计划任务，开机自启并在后台以最高权限静默运行。

---

### 🐧 Linux 部署 (Ubuntu / Debian / Arch / Fedora)

```bash
git clone https://github.com/boheastill/win-force-screenshot.git
cd win-force-screenshot
./scripts/install_linux.sh
```
*服务将自动注册为 `systemd --user` 用户级常驻守护进程并在开机时自启。*

---

## 📷 系统托盘菜单 (System Tray)

在 Windows 任务栏右下角找到小相机图标，右键即可自由控制：
* **📸 立即截屏**：无需按键，随时手动触发。
* **📁 打开截图保存目录**：一键直达 `此电脑\图片\Screenshots`。
* **🔲 独占按键接管 (吃掉按键)**：
  * *未勾选 (默认)*：兼容共存，放行给系统其他截图软件；
  * *勾选*：彻底独占拦截 `Print Screen`，全系统只由本工具统一处理。
* **🔊 截屏提示音**：开启/关闭拍照“滴”提示音。
* **🚪 退出服务**。

---

## 📂 项目结构 (Project Structure)

```text
win-force-screenshot/
├── README.md                           # 📖 中英双语图文完整使用指南
├── requirements.txt                    # 📦 Python 依赖清单
├── LICENSE                             # 📄 MIT 开源许可
├── assets/                             # 🖼️ 高清视觉流程图与教程图解
│   ├── hero_banner.png
│   ├── workflow_demo.png
│   ├── uipi_comparison.png
│   └── markup_toolbar_guide.png
├── src/
│   └── force_screenshot.py            # ⚡ 核心实现 (Windows/Linux 跨平台自适应 + 托盘 + 画板)
├── scripts/
│   ├── install_service.bat             # [Windows] 管理员一键安装与开机自启 (优先调用单文件 EXE)
│   ├── uninstall_service.bat           # [Windows] 一键卸载与清理服务
│   ├── start_foreground.bat            # [Windows] 前台控制台调试运行 (看实时日志)
│   ├── stop_service.bat                # [Windows] 停止后台运行实例
│   ├── build_standalone.bat            # [Windows] 一键打包单文件独立 EXE 绿色版
│   ├── install_linux.sh                # [Linux] 一键注册 systemd 用户服务
│   └── uninstall_linux.sh              # [Linux] 卸载 Linux 服务
└── docs/
    ├── ARCHITECTURE.md                 # 🧠 UIPI 穿透、64位 Win32 ABI 与防死锁原理解析
    └── TECH_STACK_COMPARISON.md        # 📊 四大工程技术栈 (Python/C#/Go/Rust) 深度权衡报告
```

---

## 📄 License
Released under the [MIT License](LICENSE) © 2026 [boheastill](https://github.com/boheastill).  
欢迎提 Issue 或 PR 贡献代码！如果觉得有用，请在右上角点个 **Star ⭐** 鼓励作者！
