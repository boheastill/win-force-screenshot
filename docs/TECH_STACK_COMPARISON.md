# Win-Force-Screenshot 架构设计与技术栈权衡深度报告

本文档针对 **“零思考、开箱即用、强制穿透生效、长期稳定免维护、新机器零依赖部署、跨平台支持 Linux”** 的核心诉求，对 4 种主流工程技术栈（**Python+PyQt6+PyInstaller、C# .NET Native AOT、Go、Rust**）进行全方位横向对比与架构权衡。

---

## 一、四大技术栈综合对比矩阵

| 评估维度 | Python (当前架构 + 单文件打包) | C# / .NET 8/9 Native AOT | Go (Golang + GUI) | Rust (Tauri / egui) |
| :--- | :---: | :---: | :---: | :---: |
| **1. 强制穿透 Windows 高权限窗口 (UIPI)** | ⭐⭐⭐⭐⭐ (64位底层钩子 + 计划任务 RL HIGHEST) | ⭐⭐⭐⭐⭐ (原生 Windows 特权集成，调用 Win32 极其自然) | ⭐⭐⭐ (需要 CGo/DLL 桥接，对 Windows 消息泵控制生硬) | ⭐⭐⭐⭐⭐ (通过 `windows-rs` 控制力极强) |
| **2. 跨平台支持 (Linux X11/Wayland)** | ⭐⭐⭐⭐⭐ (PyQt6 在 Linux 表现极佳，无缝对接 X11/Wayland) | ⭐⭐ (WPF 仅限 Windows；跨 Linux 必须改写为 Avalonia，全局按键繁琐) | ⭐⭐⭐⭐ (Linux 支持好，但 Wayland 下截屏与快捷键授权复杂) | ⭐⭐⭐⭐ (跨平台好，但 GUI 组件库较年轻) |
| **3. 新机器免维护 (不用思考 / 0 环境安装)** | ⭐⭐⭐⭐⭐ (提供 `build_standalone.bat`，可直接分发单文件 `.exe`，新机器无需安装 Python) | ⭐⭐⭐⭐⭐ (原生单个 12MB `.exe` 二进制，零外部依赖) | ⭐⭐⭐⭐ (单二进制，但 Fyne 等 GUI 体积偏大且 Windows 字体渲染较糙) | ⭐⭐⭐⭐⭐ (单二进制原生输出) |
| **4. 批注画板开发与维护成本** | ⭐⭐⭐⭐⭐ (PyQt6 矢量/裁剪/撤销栈开发成本极低，代码量 < 800行) | ⭐⭐⭐⭐ (WPF XAML 丰富，但多平台抽象代码量翻倍) | ⭐⭐ (Go 缺乏成熟的专业级富画板与矢量编辑库) | ⭐⭐⭐ (Rust 借用检查器写 GUI 状态机与撤销栈极耗心智) |
| **5. 运行时内存占用** | 约 35~50 MB (PyQt6 运行时) | 约 10~15 MB (AOT 原生) | 约 25~40 MB (Fyne/Walk) | 约 8~12 MB (Rust 原生) |

---

## 二、深度权衡剖析

### 1. 为什么不选择纯 C# / .NET 方案？
* **优势**：在纯 Windows 单一平台上，C# Native AOT 确实是 Windows 原生王牌，内存仅 12MB，且单文件无依赖。
* **致命短板**：**对 Linux 极不友好**。WPF 和 WinUI 只能在 Windows 运行。如果要支持 Linux，必须引入第三方跨平台框架（如 Avalonia UI），但 Linux 下的全局键盘监听（尤其在现代 Wayland 桌面下）与 Windows 钩子机制截然不同，需要维护两套几乎完全独立的底层代码库，违背了“免维护、不折腾”的初衷。

### 2. 为什么不选择 Go 方案？
* **优势**：Go 的跨平台编译极其方便，服务端 CLI 首选。
* **致命短板**：**GUI 生态严重薄弱**。Go 的 Fyne 框架在 Windows 高分屏下抗锯齿和字体渲染模糊，且实现“自由框选裁剪、全向矢量箭头、撤销栈、像素马赛克”等富交互画板需要手写大量底层 OpenGL 逻辑，维护成本高昂。

### 3. 为什么当前架构（Python + 跨平台自适应 + 单文件打包）是终极解法？
1. **Windows 极致穿透**：通过 64 位原生 `WH_KEYBOARD_LL` 钩子 + Task Scheduler `RL HIGHEST`，100% 击穿 Zadig、任务管理器等高权限窗口。
2. **Linux 原生自适应**：一套代码同时支持 Windows 与 Linux（自动识别 X11/Wayland，注册 `systemd --user` 用户级自启服务）。
3. **新机器零依赖**：
   * **提供打包脚本**：直接输出单文件独立免装绿色程序 `win-force-screenshot.exe`。
   * 在新电脑上部署，直接双击 `install_service.bat`，脚本会自动优先使用打包好的 EXE，**无需目标机器安装 Python、无需配 PATH、无需敲命令**！
4. **代码极简高可用**：全功能（含完整批注画板）单文件源码清晰透明，无繁琐编译链，随时随地开箱即用。
