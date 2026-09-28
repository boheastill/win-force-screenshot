# 更新日志 (Changelog)

本项目遵循「按版本记录可观察行为变化」的原则。

---

## v1.2.0 — 反馈管线重构与稳定性修复

### 修复（关键：此前存在「服务静默消失、之后按 PrtSc 毫无反应」的问题）

* **双击唤起的批注画板必然崩溃**：`QPointF` / `QSizeF` 未导入，构造 `EditorCanvas` 时抛
  `NameError`；PyQt 中异常逃出 Qt 重写的 virtual / 信号槽会直接 `abort()` 进程
  （Windows 事件日志：`Qt6Core.dll` + `0xC0000409`）。→ 补齐导入，并给
  `paintEvent` / `keyPressEvent` 与调度器槽函数统一加 `qt_safe` 护栏，异常只落日志。
* **微闪反馈从未可见**：`ScreenFlashOverlay` 是 `QWidget` 子类却只用 `setStyleSheet`
  画背景，Qt 不会绘制子类的样式表背景（缺 `WA_StyledBackground`），该窗口始终是
  全透明的空窗口；且淡出动画在 `__init__` 里 `start()`，跑在窗口 mapped 之前，
  opacity 停在 0。→ 改为 `paintEvent` 填充 + `showEvent` 中启动动画。
* **浮层生命周期**：微闪层是 parentless `QWidget` 且无人强引用，Python GC 会析构底层
  C++ 对象；确认卡片使用 `WA_DeleteOnClose`，可能与 Python 侧重复析构。
  → 浮层统一由 `ScreenshotCoordinator.active_overlays` 强引用管理，关闭
  `WA_DeleteOnClose`，显式 `close()` + `deleteLater()`。
* **崩溃现场丢失**：`pythonw.exe` 下 `sys.stdout/stderr` 为 `None`。
  → 新增 `install_crash_logging()`：把 `sys.stderr` 与 C 层 fd 2 接入日志文件，
  安装全局 / 线程级 `excepthook`，并用 `qInstallMessageHandler` 收集 Qt 告警。

### 变更

* 单击 PrtSc 的视觉确认从**右下角悬浮卡片**改为**屏幕顶部居中的确认弹窗**
  （760×138，含缩略图、已复制/已存盘提示、文件名、操作提示，可点击进入批注画板）。
* 新增托盘菜单项「🔔 截屏后系统通知」（`notify_tray`），作为辅助回执频道。
* 批注画板已打开时不再弹确认卡片，避免卡片浮在全屏画板之上。
* 新增单实例互斥体，阻止双实例各挂一个键盘钩子导致的重复截屏。

### 性能优化（3440x1440 @175% 实测）

| 项目 | 优化前 | 优化后 | 说明 |
| :--- | ---: | ---: | :--- |
| 快门反馈（微闪+提示音）延迟 | ~550 ms | **+62 ms** | 反馈改为抓屏一完成就发出，不再等剪贴板/存盘 |
| 确认弹窗延迟 | ~900 ms | **+370 ms** | 含下面两项优化与浮层预热 |
| PNG 存盘 | 443 ms | **198 ms** | 新增 `png_compress_level`（默认 3，文件体积 +5%） |
| 缩略图转 QPixmap | 23 ms / 20 MB | **2.6 ms / 0.9 MB** | 先 `reduce()` 整数倍降采样，再转 QPixmap |
| 首个浮层窗口 `show()` | 345 ms（一次性） | 0 ms（已预热） | 启动时在屏幕外预热一次，把冷启动成本提前付掉 |
| 双击打开画板 | 再跑一遍管线（~500 ms，多存一个文件） | **复用上一张（0 ms）** | 1.0s 内复用上一次抓屏结果 |

### 新增

* `--self-test`：不挂键盘钩子，跑一遍完整截图管线并打印各阶段耗时，便于升级后回归验证。
* 截图日志现在包含分阶段耗时：`抓屏 Xms 剪贴板 Yms 存盘 Zms`。
* `docs/TROUBLESHOOTING.md` 故障排查手册；`docs/ARCHITECTURE.md` 补充两阶段反馈管线、
  浮层生命周期与稳定性设计说明。
* 计划任务增加 `RestartCount=99 / RestartInterval=1min`，崩溃后自动拉起。

---

## v1.1.1

* 声明 64 位 Win32 剪贴板相关签名（`SetClipboardData` 等），修复 64 位程序粘贴截图失败。

## v1.1.0

* 默认独占拦截 `Print Screen`，避免与系统截图 / 第三方截图工具并发触发。
* 双击 `Print Screen`（350ms 内）直接调出全屏矢量批注工作台。
* 新增屏幕微闪反馈与快门提示音。

## v1.0.0

* 首个可用版本：64 位底层键盘钩子 + 计划任务最高权限，解决高特权级窗口下热键被
  UIPI 屏蔽的问题；全屏截图写入 `CF_DIB` 剪贴板与本地磁盘，托盘常驻控制。
