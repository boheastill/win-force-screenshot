# Win-Force-Screenshot 底层技术架构与原理解析

本文档详细记录了 **Win-Force-Screenshot** 在 Windows 权限隔离环境下的热键捕获、Win32 64 位 ABI 兼容、剪贴板资源释放保护以及即时批注界面的核心设计实现。

---

## 1. 高特权级窗口下的热键屏蔽与特权匹配

### 1.1 Windows UIPI (用户界面特权隔离) 机制
自 Windows Vista 起引入的 UIPI 安全模型规定：
* 运行于较低完整性级别（如标准用户 Medium Integrity Level）的进程，无法向较高完整性级别（如 Administrator / High Integrity Level）的进程发送窗口消息或直接接收其键盘事件。
* 当用户激活 **Zadig（USB驱动安装器）、任务管理器、注册表编辑器或以管理员权限运行的应用程序** 时，标准权限运行的常规热键监听程序其钩子回调会被系统内核忽略。

### 1.2 解决方案：系统计划任务与最高特权（RL HIGHEST）
本项目通过 Windows Task Scheduler 将服务注册为随用户登录启动的任务，并指定 `/RL HIGHEST`：
* 进程以当前登录用户的最高可用管理员权限运行；
* 与前台高权限窗口处于同等或更高完整性级别，符合 UIPI 策略，保证热键事件可正常被钩子捕获。
* **电源策略配置**：配置 `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0`，避免服务在电池供电模式下挂起或受默认 72 小时执行超时限制。

---

## 2. 键盘底层钩子 (WH_KEYBOARD_LL) 与 64 位 ABI 对齐

### 2.1 选用 `WH_KEYBOARD_LL` 的技术考量
常规 Windows 热键 API（如 `RegisterHotKey`）具有排他性，若已有其他程序占用该键则会注册失败。  
而 `WH_KEYBOARD_LL`（低级键盘钩子，ID 为 13）挂载在输入子系统的底层消息链上：
* 可优先接收按键事件；
* 仅判断 `KBDLLHOOKSTRUCT.vkCode == 0x2C` (`VK_SNAPSHOT`)，且仅在 `WM_KEYUP` / `WM_SYSKEYUP` 时响应单次按键，避免按键按下与抬起时产生并发重复触发；
* 其他按键消息直接执行 `CallNextHookEx` 放行，减少对系统输入流的开销与干扰。

### 2.2 Win32 ctypes 64 位类型安全与 `hMod` 约定
* **句柄类型声明**：显式声明 `SetWindowsHookExW.restype = HHOOK` (`wintypes.HANDLE` / `c_void_p`)，防止 64 位指针被默认的 `c_int` 截断。
* **结构体内存布局**：`KBDLLHOOKSTRUCT.dwExtraInfo` 定义为 `ctypes.c_size_t`，对齐 64 位系统的 `ULONG_PTR`。
* **hMod 参数规则**：根据 Win32 文档约定，对于 `WH_KEYBOARD_LL`，`hMod` 应设置为 `0` (NULL)。若传入 `GetModuleHandle` 在部分 Python 嵌入式环境中可能引发错误码 126。

---

## 3. 剪贴板位图原生兼容性与异常释放防护：CF_DIB

Windows 剪贴板中通用性最广的位图格式为 **`CF_DIB` (8)**：
* `CF_DIB` 数据结构为剥离了前 14 字节 `BITMAPFILEHEADER` 的 DIB 内存块；
* 写入 `CF_DIB` 可确保数据被常见办公软件、即时通信工具及浏览器直接识别并粘贴；
* **`try...finally` 异常释放**：在 `OpenClipboard()` 成功后，后续内存分配与格式设置操作均置于 `try...finally` 块中，确保在发生异常时也能执行 `CloseClipboard()`，避免剪贴板句柄未释放导致的系统级锁定风险。

---

## 4. 交互架构：浮窗预览与矢量批注工作台

```
       [ Print Screen 按键触发 ]
                   │
                   ▼ (多线程异步执行)
    ┌──────────────────────────────┐
    │ 1. 捕获屏幕 (支持多显示器合成) │
    │ 2. 写入 CF_DIB 剪贴板        │
    │ 3. 存储至本地图片目录        │
    │ 4. 触发系统提示音与微闪反馈  │
    └──────────────┬───────────────┘
                   │
                   ▼ Qt 信号派发
    ┌──────────────────────────────┐
    │  ToastPreviewWindow 悬浮卡片 │
    │  (WS_EX_NOACTIVATE 防失焦)   │
    └──────────────┬───────────────┘
                   │
         ┌─────────┴─────────┐
         ▼ (3.5s 自动忽略)   ▼ (用户点击卡片 / 双击按键)
    [ 自动淡出并关闭 ]   [ 打开 EditorWindow 全屏工作台 ]
                         ├── 矩形选区裁剪 (Crop)
                         ├── 几何图形标注 (矢量箭头 / 矩形 / 椭圆)
                         ├── 区域隐私脱敏 (像素化模糊 Mosaic)
                         ├── 气泡文字标注 (Text)
                         ├── QPainterPath 曲线缓存 (减少重绘开销)
                         ├── 撤销历史栈容量限制 (控制内存增长)
                         └── 确认并重复制 (Enter 重新写回剪贴板)
```
