<p align="center">
  <img src="assets/hero_banner.png" alt="Win-Force-Screenshot Banner" width="100%" />
</p>

<p align="center">
  <strong>⚡ High-Integrity Global Screenshot & Lightweight Annotation Suite for Windows & Linux</strong><br>
  <em>解决高特权级窗口（Administrator / UAC）热键屏蔽问题 · 异步剪贴板与磁盘流水线 · 顶部居中确认弹窗与矢量标注 · 绿色单文件分发</em>
</p>

<p align="center">
  <a href="https://github.com/boheastill/win-force-screenshot/releases/latest"><img src="https://img.shields.io/github/v/release/boheastill/win-force-screenshot?color=blue&logo=github" alt="Latest Release"></a>
  <a href="https://github.com/boheastill/win-force-screenshot/releases"><img src="https://img.shields.io/github/downloads/boheastill/win-force-screenshot/total?color=success&logo=windows" alt="Downloads"></a>
  <a href="https://github.com/boheastill/win-force-screenshot"><img src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20%7C%20Linux-blue?logo=windows" alt="Platform"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-purple.svg" alt="License"></a>
</p>

---

## 🌟 核心特性 (Key Features)

* **🛡️ 默认独占按键拦截 (Exclusive Key Swallow)**：拦截 `VK_SNAPSHOT` 消息，避免与系统自带工具或第三方截屏软件产生并发触发冲突；支持在系统托盘切换为共存放行模式。
* **⚡ 单击 / 双击双模交互 (Single vs Double Press)**：
  * **单击 `Print Screen`**：捕获全屏并写入剪贴板 (CF_DIB) 与本地磁盘，随后在**屏幕顶部居中弹出确认弹窗**（含缩略图、已复制/已存盘提示与文件名，可点击进入批注画板），并伴随屏幕微闪与快门提示音；
  * **双击 `Print Screen` (380ms 内)**：直接调出全屏矢量批注工作台（就地进行框选、打码、箭头标注与裁剪）；第二次按键**复用上一张抓屏结果**，不重复抓屏/存盘，画板几乎瞬时出现。
* **✨ 视觉/听觉双重正反馈 (Visual & Auditory Feedback)**：
  * 抓屏完成的**同一时刻**即发出 90ms 全屏微闪与系统快门音（不等剪贴板/存盘），3440x1440 实测感知延迟 ~60ms；确认弹窗在存盘完成后弹出（~370ms）。

---

## 🔬 技术背景与方案 (Problem & Technical Solution)

<p align="center">
  <img src="assets/uipi_comparison.png" alt="UIPI Comparison" width="100%" />
</p>

* **常规截图工具局限 (Limitation)**：当前台激活 **Zadig (USB驱动工具)、刷机工具 (EDL/MiUnlock)、任务管理器、注册表编辑器或独占全屏游戏** 等高特权级进程时，受 Windows **UIPI (User Interface Privilege Isolation)** 机制限制，运行于标准权限（Medium Integrity Level）的常规热键监听（如系统自带 `Win+Shift+S` 或 Snipaste）其键盘钩子消息会被内核丢弃。
* **本项目的解决方案 (Technical Approach)**：通过 64 位原生键盘底层钩子（`WH_KEYBOARD_LL`）结合系统计划任务最高可用权限（`RL HIGHEST`），使监听进程处于同等或更高特权级，满足 UIPI 消息传递策略，确保在前台运行各类特权级程序时热键均能被正常捕获与处理。

---

## ⚡ 交互流程 (Interactive Workflow)

<p align="center">
  <img src="assets/workflow_demo.png" alt="Workflow Demo" width="100%" />
</p>

```
按键触发 (Print Screen)
       │
       ├─►【单击】──► 抓屏 ──► 微闪 + 快门音 (≈60ms) ──► 写剪贴板 ──► PNG 存盘 ──► 顶部居中确认弹窗 (≈370ms，含缩略图，点击可展开编辑)
       │
       └─►【双击】──► 复用上一张 ──►【直接调出全屏矢量批注工作台】(框选/裁剪/打码/箭头，按 Enter 覆盖复制)
```

---

## 🎨 快速批注工作台 (Markup Suite)

<p align="center">
  <img src="assets/markup_toolbar_guide.png" alt="Markup Toolbar Guide" width="100%" />
</p>

点击顶部居中确认弹窗或直接双击 `Print Screen` 即可唤起全屏批注画板：

| 工具 | 快捷键 / 操作 | 功能说明 (Features) |
| :--- | :--- | :--- |
| **✂️ 自由裁剪 (Crop)** | 鼠标拖拽框选 | 裁剪选定区域，未选区域呈现暗化遮罩 |
| **➡️ 矢量箭头 (Arrow)** | 鼠标拉线 | **任意角度矢量箭头**（沿起点指向终点精确渲染） |
| **🔲 矩形 / ⭕ 椭圆** | 拖拽绘制 | 重点区域高亮框选，支持预设 5 种高对比度色彩 |
| **✏️ 涂鸦画笔 (Pen)** | 自由书写 | 基于 **QPainterPath 贝塞尔曲线缓存**，降低高频鼠标移动重绘开销 |
| **🔲 隐私马赛克 (Mosaic)** | 框选区域 | **区域像素化模糊**（用于遮挡密码、敏感 Token 等隐私数据） |
| **🔤 气泡文字 (Text)** | 点击画板输入 | 带半透明背景框的高可读性文字标注 |
| **↩️ 撤销历史 (Undo)** | **`Ctrl + Z`** | 支持 50 步撤销历史记录与内存上限保护 |
| **✔️ 完成并复制** | **`Enter` 回车** | 合并图层，重新写入剪贴板并覆盖保存磁盘文件 |
| **❌ 退出** | **`Esc`** | 放弃当前编辑并退出 |

---

## 🚀 部署指南 (Deployment Guide)

### 🪟 Windows 部署（单文件绿色版 / 免安装 Python）

> **推荐使用**：直接从 [Releases 页面](https://github.com/boheastill/win-force-screenshot/releases/latest) 下载预编译的 `win-force-screenshot.exe` 单文件版。

1. **获取项目代码或文件**：
   ```bash
   git clone https://github.com/boheastill/win-force-screenshot.git
   cd win-force-screenshot
   ```
2. **执行服务安装**：
   * 进入 `scripts` 目录，以管理员身份运行 **`install_service.bat`**；
   * *(在 UAC 授权提示中确认允许)*；
   * 脚本会自动将程序注册至 Windows 计划任务，并配置开机自启与最高运行权限。

---

### 🐧 Linux 部署 (Ubuntu / Debian / Arch / Fedora)

```bash
git clone https://github.com/boheastill/win-force-screenshot.git
cd win-force-screenshot
./scripts/install_linux.sh
```
*服务将自动注册为 `systemd --user` 用户级常驻进程并在登录时启动。*

---

## 📷 系统托盘菜单 (System Tray)

任务栏右下角常驻图标，右键提供以下控制选项：
* **📸 立即截屏**：手动触发屏幕捕获。
* **📁 打开截图保存目录**：直达本地保存目录 `Pictures\Screenshots`。
* **🔲 独占按键接管 (吃掉原生按键)**：勾选（默认）为独占拦截；取消勾选为与系统原生或其他截图工具共存。
* **⚡ 双击 PrtScn 直开全屏画板**：开启后双击 Print Screen 直接进入批注画板。
* **✨ 截屏屏幕微闪正反馈**：开启后截屏触发全屏 90ms 微闪提示。
* **🔊 快门提示音**：开启/关闭触发时的系统提示音。
* **🔔 截屏后系统通知**：开启/关闭触发后的系统托盘气泡通知（受 Windows「通知」与专注助手设置影响，若被系统屏蔽则仅确认弹窗生效）。
* **🚪 退出服务**。

---

## 🔍 自检与排障

升级/改配置后建议跑一次自检（不挂键盘钩子，不影响正在运行的服务）：

```bash
python force_screenshot.py --self-test
# [self-test] 快门反馈（微闪+提示音）: +62 ms
# [self-test] 确认弹窗/画板: +370 ms (direct_open_editor=False) -> ...\Screenshot_2026-09-28_14-16-23.png
```

* 日志（含分阶段耗时与崩溃现场）：脚本同目录 `force_screenshot.log`
* 常见现象与处置：[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)（含完整配置项表）
* 实现细节与性能设计：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
* 版本变更：[CHANGELOG.md](CHANGELOG.md)

---

## 📄 License
Released under the [MIT License](LICENSE) © 2026 [boheastill](https://github.com/boheastill).

---

**Author**: [Bohea](https://boheastill.com) — independent industrial software engineer (Shenzhen). Operator HMIs · device integration · machine data into your customer's ERP. More runnable demos & engineering notes on the site.
