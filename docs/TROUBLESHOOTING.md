# 故障排查手册 (Troubleshooting)

按「现象 → 先在日志里看什么 → 常见原因 → 处理」组织。所有日志都写在脚本同目录的
`force_screenshot.log`（服务模式下是 `C:\\Users\\<你>\\Desktop\\Software\\force_screenshot.log`）。

---

## 0. 一键自检（先跑这个）

```bash
# 不挂钩子、不影响正在运行的服务，跑一遍完整截图管线并打印各阶段耗时
python force_screenshot.py --self-test
```

正常输出示例（3440x1440）：

```
[self-test] 快门反馈（微闪+提示音）: +62 ms
[self-test] 确认弹窗/画板: +370 ms (direct_open_editor=False) -> ...\Screenshot_2026-09-28_14-16-23.png
```

日志里同时会有分阶段耗时：

```
📸 强制截屏成功! 尺寸: 3440x1440 | 直开画板: False | 抓屏 49ms 剪贴板 68ms 存盘 198ms | 保存至: ...
♨️ 浮层窗口预热完成（397ms，首个分层窗口的一次性成本已提前支付）
```

---

## 1. 按 PrtSc 完全没反应

1. 先确认服务还活着：`Get-Process pythonw`（或任务管理器）。没有进程就是崩溃了，看下面第 3 条。
2. 有进程但没反应 → 看日志最后几行：
   * 有 `📸 强制截屏成功` 但看不到弹窗 → 见第 2 条（浮层不可见）。
   * 完全没有新日志 → 键盘钩子没收到按键，见第 4 条。
3. 独占拦截模式下，PrtSc 会被本工具“吃掉”，系统自带截图（`Win+Shift+S` / `Win+PrtSc`）不会触发，这是预期行为。可在托盘取消勾选「独占按键接管」。

---

## 2. 截屏成功（日志有记录）但看不到任何反馈

* **确认弹窗**是屏幕**顶部居中**的一块深色卡片（宽 760），停留 3.5s（`toast_duration_ms`）。
* 检查托盘菜单里这几项是否被关闭：✨ 屏幕微闪反馈 / 🔊 截屏提示音 / 🔔 截屏后系统通知。
* **托盘气泡通知**本身经常被系统屏蔽：Windows「设置 → 系统 → 通知」关闭通知、或开启专注助手时，
  托盘气泡不会显示（本机实测被屏蔽）。它只是辅助频道，可见反馈以确认弹窗为准。
* **独占全屏游戏**：本工具的确认弹窗与微闪是 `TOPMOST` 浮层，实测可显示在《英雄联盟》等
  全屏游戏之上；若你的游戏使用**独占全屏**（而非无边框）且不显示浮层，把游戏的窗口模式
  改成「无边框」即可。

---

## 3. 服务跑一会儿就消失了 / 按 PrtSc 之前还能用，突然全都没反应

历史上这类问题有 4 个根因，**都已在 v1.2.0 修复**。如果在新版本仍然出现：

1. 看日志里有没有 `❌ 未捕获异常` / `⚠️ XXX.paintEvent 异常` / `⚠️ [Qt] ...`：
   这类信息由 `qt_safe` 护栏与 `install_crash_logging()` 记录，带完整 traceback。
2. 看 Windows 事件查看器 → Windows 日志 → 应用程序 → 来源 `Application Error`，
   关注 `Faulting module name` 与 `Exception code`：
   * `Qt6Core.dll` + `0xc0000409` = Python 异常逃出 Qt virtual/slot 后 `abort()`。
   * `python3xx.dll` + `0xc0000005` = 访问已析构的 Qt 对象（生命周期问题）。
3. 计划任务自身会在崩溃后 1 分钟重启（`RestartCount=99`）；手动重启：
   ```powershell
   schtasks /end /tn ForceScreenshotService
   schtasks /run /tn ForceScreenshotService
   ```
4. 手工前台运行（能看到 traceback，便于定位）：
   ```powershell
   C:\Users\<你>\Python313\python.exe C:\Users\<你>\Desktop\Software\force_screenshot.py
   ```

---

## 4. 日志里没有新记录 / 钩子没收到按键

* `⚠️ 看门狗探测到钩子未激活，正在重新挂载（第 N 次尝试）...` → 钩子在自动恢复；
  每次都失败说明安全软件拦截了 `SetWindowsHookExW`，需要给进程加白名单。
* 高权限窗口（任务管理器、注册表编辑器、管理员权限程序）前台时仍能触发：
  这依赖计划任务的 **最高权限** 运行级别。检查任务：
  ```powershell
  (Get-ScheduledTask -TaskName ForceScreenshotService).Principal
  # RunLevel 应为 Highest
  ```
* 键盘上 PrtSc 是否需要配合 `Fn` 键？部分笔记本上真正的扫描码是 `Fn+PrtSc`，
  本工具监听的是 `VK_SNAPSHOT (0x2C)`，请确认物理按键确实发出了该虚拟键。

---

## 5. 剪贴板里没有图 / 粘贴不进去

* 日志出现 `⚠️ Win32 剪贴板写入第 N/5 次失败: OpenClipboard 失败，错误码 5`：
  说明有别的程序正占着剪贴板（常见于浏览器、Office、剪贴板管理器）。代码会重试 5 次，
  若全部失败，图片仍然会正常存盘，只是没进剪贴板。
* 64 位程序（Photoshop、部分浏览器）粘贴失败通常是 `CF_DIB` 句柄被 32 位截断导致的，
  v1.1.1 已声明 64 位 Win32 签名修复。

---

## 6. 双击没有打开批注画板

* 系统会自动重启服务；若日志出现 `♻️ 双击画板直接复用上一张截图`，说明走的是复用路径。
* 双击判定窗口是 **50ms ~ 380ms**：两次按键间隔太快（<50ms，键盘重复）或太慢（>380ms）
  都会被当成两次单击。可用托盘「⚡ 双击 PrtScn 直开全屏画板」开关关闭该行为。
* 若画板已开着，再双击不会重复开（同时确认卡片会被抑制，避免浮在全屏画板上）。

---

## 7. 想改保存目录 / 停止服务 / 卸载

* 保存目录：托盘「📁 打开截图保存目录」，或改 `config.json` 里的 `pictures_dir`。
* 前台调试运行：`scripts/start_foreground.bat`。
* 停止/卸载：`scripts/stop_service.bat` / `scripts/uninstall_service.bat`。

---

## 8. 配置项速查（`config.json`，与脚本同目录，不存在则用默认值）

| 键 | 默认 | 说明 |
| :--- | :--- | :--- |
| `exclusive_swallow_key` | `true` | 独占拦截 PrtSc（避免与系统截图并发触发）；关闭则放行给系统 |
| `enable_double_click_edit` | `true` | 双击 PrtSc（50~380ms）直接进入批注画板 |
| `enable_screen_flash` | `true` | 抓屏完成瞬间的全屏 90ms 微闪 |
| `play_sound` | `true` | 快门提示音（`winsound.MessageBeep`） |
| `notify_tray` | `true` | 截屏后系统托盘气泡通知（受系统通知设置影响） |
| `toast_duration_ms` | `3500` | 确认弹窗停留时长（毫秒） |
| `png_compress_level` | `3` | PNG 压缩级别 0–9；越低存盘越快、文件越大（6→3 实测省一半存盘时间） |
| `pictures_dir` | `~/Pictures/Screenshots` | 截图保存目录 |
