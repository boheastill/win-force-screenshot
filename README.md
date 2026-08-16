# 🚀 Win-Force-Screenshot

> **Windows 全局最高权限强制截屏与智能批注利器**  
> 专治各种“打开特定软件（如 Zadig、任务管理器、刷机工具、全屏游戏等）导致截屏键失效”的顽疾，并带来类似 macOS / iOS 风格的极速直通与就地二次编辑体验。

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-blue.svg)](https://microsoft.com/windows)
[![Python](https://img.shields.io/badge/Python-3.9%2B-brightgreen.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PyQt6-green.svg)](https://pypi.org/project/PyQt6/)
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)

---

## ✨ 核心特性

1. **⚡ 击穿一切权限壁垒（穿透 UIPI 隔离）**
   * 采用系统计划任务（最高管理员特权 `RL HIGHEST`）常驻运行。
   * 无论前台窗口是 **Zadig (驱动工具)、刷机工具、任务管理器、注册表还是独占全屏游戏**，按键均能 100% 强制响应。

2. **📋 0 延迟极速直通流程**
   * 按下键盘右上角的 `Print Screen` 瞬间：
     * 📸 **全屏多显示器自动抓取**；
     * 📋 **自动写入 Windows 剪贴板**（剥离头部的标准 `CF_DIB` 格式，完美兼容微信、QQ、Word、浏览器 `Ctrl+V`）；
     * 💾 **自动保存原图** 到 `此电脑\图片\Screenshots`（带精确时间戳）；
     * 🔊 **轻脆蜂鸣提示音** 确认触发。

3. **🎨 智能悬浮预览与就地批注（macOS / iOS 体验）**
   * 截屏后屏幕右下角平滑滑出 **半透明磨砂卡片预览**（3.5 秒自动淡出，不抢游戏或打字焦点）。
   * **需要二次编辑？** 随手点击卡片，原地展开现代化快速工作台：
     * ✂️ **自由裁剪 (Crop)**：随意框选感兴趣区域，背景自动暗化。
     * 🔲 **高亮几何图形**：矩形、椭圆、带方向指示的箭头。
     * ✏️ **涂鸦画笔 (Pen)**：平滑自由书写标注。
     * 🔲 **马赛克 (Mosaic)**：敏感信息与密码隐私遮挡。
     * 🔤 **气泡文字 (Text)**：高对比度文字标注。
     * ↩️ **撤销历史**：`Ctrl + Z`。
     * ✔️ **完成并复制**：按 `Enter` 自动合并图层，**重新写入剪贴板**并覆盖保存！

4. **🛡️ 严格按键隔离与高自愈性**
   * 仅监听硬件虚拟键码 `VK_SNAPSHOT (0x2C)`，其他按键全直通系统，绝对无感知。
   * 消息循环内置自愈保护，支持系统休眠唤醒、锁屏解锁自动重连。

---

## 🚀 在新电脑上快速部署 (Quick Start)

### 步骤 1：克隆或下载本仓库
```bash
git clone https://github.com/boheastill/win-force-screenshot.git
cd win-force-screenshot
```

### 步骤 2：一键安装服务
进入 `scripts` 目录，右键（或直接双击）运行：
* **`scripts\install_service.bat`**
* *(程序会自动检测 Python 环境、补全依赖、并向系统注册最高权限计划任务。在弹出的 UAC 提示中点击「是」即可。)*

### 步骤 3：直接享受！
* 按下键盘右上角的 **`Print Screen`** 键，尽享极速强制截屏与智能编辑！

---

## 📂 项目结构

```
win-force-screenshot/
├── README.md                           # 项目说明与上手指南
├── requirements.txt                    # Python 依赖清单
├── .gitignore                          # Git 忽略配置
├── src/
│   └── force_screenshot.py            # 核心实现 (Hook + Toast + Editor)
├── scripts/
│   ├── install_service.bat             # 管理员一键安装自启服务
│   ├── uninstall_service.bat           # 一键卸载与清理服务
│   ├── start_foreground.bat            # 前台控制台调试运行
│   └── stop_service.bat                # 停止后台服务
└── docs/
    └── ARCHITECTURE.md                 # UIPI 特权穿透与底层技术原理解析
```

---

## 🛠️ 常用管理脚本

| 脚本文件 | 用途 |
| :--- | :--- |
| **`scripts\install_service.bat`** | 一键安装并开机自启（最高特权） |
| **`scripts\uninstall_service.bat`** | 停止并彻底从系统计划任务中移除服务 |
| **`scripts\start_foreground.bat`** | 以前台命令行窗口运行（方便查看实时调试日志） |
| **`scripts\stop_service.bat`** | 临时停止后台运行中的实例 |

---

## 📖 技术原理解析
关于 Windows UIPI 隔离、`WH_KEYBOARD_LL` 钩子、`CF_DIB` 剪贴板二进制规范与无焦点 Tool 窗口的详细技术细节，请参阅 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

---

## 📄 License
[MIT License](LICENSE) © 2026 boheastill
