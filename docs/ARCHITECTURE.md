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

## 4. 交互架构：两阶段反馈管线与矢量批注工作台

### 4.1 两阶段反馈（感知延迟优先）

抓屏、剪贴板写入、PNG 存盘三者的耗时差异很大（3440x1440 实测：抓屏 ~50ms，
CF_DIB 写入 ~70-90ms，PNG 存盘默认压缩级别 ~430ms），如果把它们串在反馈之前，
用户按下 PrtSc 后要等半秒以上才看到任何反应。因此反馈拆成两个 Qt 信号：

```
       [ Print Screen 按键触发 ]  (WH_KEYBOARD_LL, 主线程回调)
                   │
                   ▼ 派生工作线程（钩子回调必须立刻返回，否则会被系统摘钩）
    ┌──────────────────────────────────────────────┐
    │ 1. ImageGrab.grab(all_screens=True)  ~50ms   │
    │    ├─► 提示音 (winsound, 钩子线程直接发)      │
    │    └─► sig_capture_started ──────────────┐   │
    │ 2. 写入 CF_DIB 剪贴板            ~70-90ms │   │
    │ 3. 存储 PNG (compress_level=3)   ~200ms   │   │
    │    └─► sig_capture_completed ────────┐   │   │
    └──────────────────────────────────────┼───┼───┘
                                           │   │
        (Qt 主线程, 队列投递)               ▼   ▼
    ┌──────────────────┐        ┌──────────────────────┐
    │ CaptureConfirmCard│◄──────│ ScreenFlashOverlay   │
    │ 顶部居中确认弹窗  │ 点击   │ 90ms 全屏微闪        │
    │ (WS_EX_NOACTIVATE)│        └──────────────────────┘
    └────────┬─────────┘
             │ (用户点击卡片 / 双击按键)
             ▼
    [ 打开 EditorWindow 全屏工作台 ]
      ├── 矩形选区裁剪 (Crop)
      ├── 几何图形标注 (矢量箭头 / 矩形 / 椭圆)
      ├── 区域隐私脱敏 (像素化模糊 Mosaic)
      ├── 气泡文字标注 (Text)
      ├── QPainterPath 曲线缓存 (减少重绘开销)
      ├── 撤销历史栈容量限制 (控制内存增长)
      └── 确认并重复制 (Enter 重新写回剪贴板)
```

实测感知延迟（3440x1440 @175%，`--self-test`）：微闪+提示音 **+62ms**，
确认弹窗 **+370ms**（旧实现分别为 ~550ms 与 ~900ms）。

### 4.2 浮层窗口的创建成本与预热

Windows 上进程内**首个**带文字/缩略图的半透明顶层窗口，其 `show()` 是一次性冷启动
（Qt 平台窗口 + DWM 分层窗口 + 首次文本渲染），实测 **~345ms**，第二个起只要 ~10ms。
若不做处理，这笔成本就落在用户第一次按 PrtSc 上。因此启动时会在屏幕外
（`move(-20000, -20000)`）创建并立即销毁一次微闪层与确认卡片，把冷启动提前付掉
（约 0.4s，`prewarm_overlay_windows()`）。

### 4.3 双击复用上一次抓屏

双击的两次按键相隔约 300ms，第二次按键若再抓一次屏，等于把整条管线跑两遍
（多存一个文件、多写一次剪贴板，画板还晚 ~0.5s 才出现）。因此第二次按键
（`force_direct_editor=True`）会在 1.0s 窗口内直接复用上一张抓好的图；
若上一张仍在飞行中（工作线程未结束）则先等它落地（`_capture_inflight` 事件）。

---

## 5. 稳定性设计：为什么浮层窗口必须被强引用

早期版本在这里踩过三个真实故障，都属于「Qt 对象生命周期 / 异常边界」问题，
共同表现是**托盘服务静默消失，之后按 PrtSc 毫无反应**：

| 故障 | 机理 | 现在的做法 |
| :--- | :--- | :--- |
| `NameError: QPointF`（缺少导入） | 异常从 Qt 重写的 virtual / 信号槽逃逸时，PyQt 会直接 `abort()` 进程（Windows 上表现为 `Qt6Core.dll 0xC0000409`，即 `FAST_FAIL_FATAL_APP_EXIT`） | 补齐导入；`qt_safe` 装饰器包裹 `paintEvent` / `keyPressEvent` 与调度器槽函数，异常只落日志 |
| 微闪层是 parentless `QWidget` 且无强引用 | Python GC 回收 wrapper 时 SIP 会析构底层 C++ 对象，Qt 窗口状态随之损坏 | 统一由 `ScreenshotCoordinator.active_overlays` 强引用管理，显式 `close()` + `deleteLater()` |
| 浮层使用 `WA_DeleteOnClose` | Qt 与 Python 可能对同一 `QWidget` 各删一次 | 关闭 `WA_DeleteOnClose`，销毁权收归调度器 |

另外两条工程约定：

* **样式表背景对 `QWidget` 子类无效**：`ScreenFlashOverlay` 这类子类若不设
  `WA_StyledBackground`，`setStyleSheet("background: ...")` 根本不会被绘制
  （历史版本因此一直是个全透明的空窗口）。凡需要背景/装饰的浮层一律自己实现
  `paintEvent`。
* **`pythonw.exe` 下 `sys.stdout/stderr` 为 `None`**：崩溃现场会全部丢失。
  `install_crash_logging()` 把两者与 C 层 fd 2 接入日志文件，并安装全局 /
  线程级 `excepthook`；同时用 `qInstallMessageHandler` 收集 Qt 自身的告警。

---

## 6. 服务侧可靠性

* **单实例互斥体**（`Local\WinForceScreenshot_Service`）：防止双实例各挂一个
  键盘钩子，导致一次按键截两张图、双托盘图标。
* **看门狗**：每 10s 检查钩子句柄，失效则重新挂载（失败时按分钟节流记录日志）。
* **计划任务自愈**：`RestartCount=99 / RestartInterval=1min`，进程异常退出后
  由任务计划程序自动拉起。
