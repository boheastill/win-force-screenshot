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

## 🌟 核心升级特性 (v1.1.0 Highlights)

* **🛡️ 默认独占接管 (Exclusive Swallow)**：默认吃掉原生 `Print Screen` 按键，彻底终结多工具“双触发”冲突；可在托盘右键一键切换为兼容共存模式。
* **⚡ 智能单击 / 双击双模交互 (Single vs Double Press)**：
  * **单击 `Print Screen`**：瞬间 0 延迟存入剪贴板 + 原图归档 + 屏幕微闪确认 + 右下角 3.5s 智能悬浮卡片；
  * **双击 `Print Screen` (350ms 内)**：**直接秒开全屏批注画板**（无需鼠标点击，即刻开始画箭头、框选打码与裁剪）！
* **✨ 视觉/听觉双重正反馈 (Screen Flash & Shutter Sound)**：
  * 引入 iOS/macOS 风格的 **全屏毫秒级微闪 (90ms White Flash)** 与系统快门音，即便在**完全静音或全屏游戏**中，也能 100% 明确感知“截屏已成功”！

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
按键触发 (Print Screen)
       │
       ├─►【单击】──► 0延迟直通剪贴板 (CF_DIB) ──► 屏幕微闪确认 ──► 3.5s 智能悬浮预览 (点击可就地编辑)
       │
       └─►【双击】──► 瞬间截屏 ──► 【直接秒开全屏批注画板】(框选/裁剪/打码/箭头，按 Enter 覆盖复制)
```

---

## 🎨 全功能快速批注工作台 (Instant Markup Suite)

<p align="center">
  <img src="assets/markup_toolbar_guide.png" alt="Markup Toolbar Guide" width="100%" />
</p>

点击右下角卡片或**直接双击 `Print Screen`** 即可秒级唤起全屏批注画板：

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
* **🔲 独占按键接管 (吃掉原生按键)**：默认勾选（独占），取消勾选即可与系统其他截图软件共存。
* **⚡ 双击 PrtScn 直开全屏画板**：开启后双击 Print Screen 秒进画板模式。
* **✨ 截屏屏幕微闪正反馈**：开启后截屏全屏毫秒微闪确认。
* **🔊 快门提示音**：开启/关闭拍照声音。
* **🚪 退出服务**。

---

## 📄 License
Released under the [MIT License](LICENSE) © 2026 [boheastill](https://github.com/boheastill).  
欢迎提 Issue 或 PR 贡献代码！如果觉得有用，请在右上角点个 **Star ⭐** 鼓励作者！
