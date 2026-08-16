# Win-Force-Screenshot 底层技术架构与原理解析

本文档详细记录了 **Win-Force-Screenshot** 解决按键冲突、高权限窗口穿透、零延迟剪贴板写入与 macOS 风格浮动批注的核心技术原理。

---

## 1. 为什么某些应用打开时 Print Screen 键会失效？

### 1.1 Windows UIPI (用户界面特权隔离) 机制
在 Windows Vista 之后，引入了 UIPI 安全模型：
* **低完整性级别（普通权限）** 的进程无法向 **高完整性级别（管理员权限 / UAC）** 的进程发送窗口消息或接收其键盘输入事件。
* 当用户打开 **Zadig（驱动安装器）、任务管理器、注册表、刷机工具或管理员身份运行的游戏** 时，普通权限运行的截图软件（或 Windows 自带的部分非高权限后台宿主）在这些窗口处于前台时，其全局键盘钩子会被系统内核直接丢弃。

### 1.2 解决方案：系统计划任务 + 最高权限（RL HIGHEST）
本项目通过 Windows Task Scheduler 注册为系统登录即启动的任务，并赋予 `/RL HIGHEST`：
* 进程以当前登录用户的最高可用管理员特权常驻后台；
* 拥有与系统级管理员窗口同等或更高的特权级别，彻底击穿 UIPI 隔离，实现 100% 全局无死角监听。

---

## 2. 键盘底层钩子 (WH_KEYBOARD_LL) 与 VK_SNAPSHOT (0x2C)

### 2.1 为什么必须使用 `WH_KEYBOARD_LL`？
普通 Windows 热键 API（如 `RegisterHotKey`）具有**独占性**，一旦某个软件抢先注册，其他程序就会注册失败。  
而 `WH_KEYBOARD_LL`（低级键盘钩子，ID 为 13）直接挂载在 Windows 输入子系统的底层消息链上：
* 能够在按键被任何窗口消费前优先捕获；
* 仅判断 `KBDLLHOOKSTRUCT.vkCode == 0x2C` (`VK_SNAPSHOT`)；
* 其他所有按键均直接执行 `CallNextHookEx` 放行，做到 0 延迟、0 干扰。

### 2.2 Win32 API 陷阱：`hMod` 参数
在调用 `SetWindowsHookExW(13, hook_proc, hMod, 0)` 时：
* 对于 `WH_KEYBOARD_LL` 和 `WH_MOUSE_LL` 这类全局低级钩子，`hMod` **必须为 0 (NULL)**；
* 若传入 `GetModuleHandle(NULL)`，在 `pythonw.exe` 某些宿主环境下会返回错误码 `126 (ERROR_MOD_NOT_FOUND)` 导致挂载失败。

---

## 3. 剪贴板图像原生兼容性：CF_DIB (Device-Independent Bitmap)

直接写入 BMP 文件到剪贴板在某些现代/老旧应用中可能无法识别。  
Windows 剪贴板最通用、最底层的位图格式是 **`CF_DIB` (8)**：
* `CF_DIB` 的数据结构本质上是 **剥离了前 14 字节 `BITMAPFILEHEADER` 头部** 的纯 BMP 二进制数据；
* 写入 `CF_DIB` 保证了在 **微信、QQ、Microsoft Word、Photoshop、浏览器富文本框** 中 100% 可以直接按 `Ctrl + V` 粘贴。

---

## 4. 交互架构：macOS 风格「零打扰浮窗 + 原地批注板」

```
       [ Print Screen 按键触发 ]
                   │
                   ▼ (多线程异步，耗时 < 30ms)
    ┌──────────────────────────────┐
    │ 1. 抓取全屏 (多显示器自动合并)  │
    │ 2. 剥离头部写入 CF_DIB 剪贴板 │
    │ 3. 异步存储到 Pictures 目录  │
    │ 4. 蜂鸣器轻声提示 (winsound) │
    └──────────────┬───────────────┘
                   │
                   ▼ Qt 信号派发
    ┌──────────────────────────────┐
    │  ToastPreviewWindow 悬浮卡片 │
    │  (WA_ShowWithoutActivating)  │
    └──────────────┬───────────────┘
                   │
         ┌─────────┴─────────┐
         ▼ (3.5s 忽略)       ▼ (用户点击卡片)
    [ 自动淡出消失 ]     [ 打开 EditorWindow 全屏工作台 ]
                         ├── 自由矩形选区裁剪 (Crop)
                         ├── 几何图形高亮 (矩形 / 椭圆 / 箭头)
                         ├── 隐私保护 (像素级马赛克 Mosaic)
                         ├── 气泡文字标注 (Text)
                         ├── 撤销历史栈 (Ctrl + Z)
                         └── 完成并重复制 (Enter 重新写入剪贴板)
```
