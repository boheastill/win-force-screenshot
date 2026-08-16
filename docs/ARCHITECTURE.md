# Win-Force-Screenshot 底层技术架构与原理解析

本文档详细记录了 **Win-Force-Screenshot** 解决高权限窗口按键穿透、Win32 64位 ABI 兼容、剪贴板防死锁与 macOS 风格浮动批注的核心技术原理与防爆设计。

---

## 1. 为什么某些应用打开时 Print Screen 键会失效？

### 1.1 Windows UIPI (用户界面特权隔离) 机制
在 Windows Vista 之后，引入了 UIPI 安全模型：
* **低完整性级别（普通权限）** 的进程无法向 **高完整性级别（管理员权限 / UAC）** 的进程发送窗口消息或接收其键盘输入事件。
* 当用户打开 **Zadig（驱动安装器）、任务管理器、注册表、刷机工具或管理员身份运行的游戏** 时，普通权限运行的截图软件在这些窗口处于前台时，其全局键盘钩子会被系统内核直接丢弃。

### 1.2 解决方案：系统计划任务 + 最高特权（RL HIGHEST）
本项目通过 Windows Task Scheduler 注册为系统登录即启动的任务，并赋予 `/RL HIGHEST`：
* 进程以当前登录用户的最高可用管理员特权常驻后台；
* 拥有与系统级管理员窗口同等或更高的特权级别，彻底击穿 UIPI 隔离，实现 100% 全局无死角监听。
* **电源策略解绑**：显式配置 `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0`，彻底解除笔记本拔掉电源或运行 72 小时后被系统杀死的问题。

---

## 2. 键盘底层钩子 (WH_KEYBOARD_LL) 与 64 位 ABI 严密对齐

### 2.1 为什么必须使用 `WH_KEYBOARD_LL`？
普通 Windows 热键 API（如 `RegisterHotKey`）具有**独占性**，一旦某个软件抢先注册，其他程序就会注册失败。  
而 `WH_KEYBOARD_LL`（低级键盘钩子，ID 为 13）直接挂载在 Windows 输入子系统的底层消息链上：
* 能够在按键被任何窗口消费前优先捕获；
* 仅判断 `KBDLLHOOKSTRUCT.vkCode == 0x2C` (`VK_SNAPSHOT`) 且仅在 `WM_KEYUP` / `WM_SYSKEYUP` 时响应单次按键，杜绝双线程并发竞争；
* 其他所有按键均直接执行 `CallNextHookEx` 放行，做到 0 延迟、0 干扰。

### 2.2 Win32 ctypes 64 位类型安全与 `hMod` 陷阱
* **64位句柄防截断**：明确声明 `SetWindowsHookExW.restype = HHOOK` (`wintypes.HANDLE` / `c_void_p`)，防止 64 位指针被默认的 `c_int` 截断。
* **结构体平台对齐**：`KBDLLHOOKSTRUCT.dwExtraInfo` 严格定义为 `ctypes.c_size_t`（对齐 64 位 `ULONG_PTR`）。
* **hMod 规则**：对于 `WH_KEYBOARD_LL`，`hMod` **必须为 0 (NULL)**，传入 `GetModuleHandle` 在部分 Python 宿主环境下会引发错误码 126。

---

## 3. 剪贴板图像原生兼容性与死锁防护：CF_DIB

Windows 剪贴板最通用、最底层的位图格式是 **`CF_DIB` (8)**：
* `CF_DIB` 的数据结构本质上是 **剥离了前 14 字节 `BITMAPFILEHEADER` 头部** 的纯 BMP 二进制数据；
* 写入 `CF_DIB` 保证了在 **微信、QQ、Microsoft Word、Photoshop、浏览器富文本框** 中 100% 可以直接按 `Ctrl + V` 粘贴。
* **`try...finally` 死锁熔断**：在 `OpenClipboard()` 成功后，所有分配和格式设置操作均包裹在 `try...finally` 块中，确保即使内存分配失败也 100% 执行 `CloseClipboard()`，彻底杜绝操作系统级剪贴板永久死锁。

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
    │  (WS_EX_NOACTIVATE 防失焦)   │
    └──────────────┬───────────────┘
                   │
         ┌─────────┴─────────┐
         ▼ (3.5s 忽略)       ▼ (用户点击卡片)
    [ 自动淡出消失 ]     [ 打开 EditorWindow 全屏工作台 ]
                         ├── 自由矩形选区裁剪 (Crop)
                         ├── 几何图形高亮 (全向箭头 / 矩形 / 椭圆)
                         ├── 隐私保护 (像素级马赛克 Mosaic)
                         ├── 气泡文字标注 (Text)
                         ├── 画笔 Path 缓存加速 (杜绝重绘风暴)
                         ├── 撤销历史栈上限保护 (防内存爆仓)
                         └── 完成并重复制 (Enter 重新写入剪贴板)
```
