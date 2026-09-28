# -*- coding: utf-8 -*-
"""
Win-Force-Screenshot —— 全局截图 + 即时批注套件（Windows / Linux）

交互：
    * 单击 PrintScreen: 抓屏 → 剪贴板 (CF_DIB) + 本地存盘
      → 顶部居中确认弹窗（缩略图 / 文件名 / 可点击进入画板）
    * 双击 PrintScreen (380ms 内): 直接调出全屏矢量批注工作台
      （复用上一次抓屏结果，不重复抓屏/存盘）

反馈与稳定性要点：
    * 快门反馈（微闪 + 提示音）在抓屏完成的瞬间发出，不等剪贴板与存盘；
      确认弹窗在存盘完成后弹出（分阶段信号 sig_capture_started / sig_capture_completed）。
    * 所有浮层窗口的生命周期由 ScreenshotCoordinator 强引用管理，
      不使用 WA_DeleteOnClose，避免 Python GC 与 Qt 同时析构导致进程中止。
    * Qt 重写的 virtual / 信号槽统一用 qt_safe 包裹：异常只落日志，不 abort 进程。
    * pythonw 下 stdout/stderr 与 fd 2 接入日志文件，崩溃现场不再丢失。

底层：64 位 Win32 底层键盘钩子 (WH_KEYBOARD_LL) + 计划任务最高权限 (UIPI 穿透)，
系统托盘驻留控制（独占拦截 / 双击画板 / 微闪 / 提示音 / 系统通知 / 保存目录）。

自检：`python force_screenshot.py --self-test`（不挂钩子，跑一遍完整截图管线并打印耗时）
"""

import os
import sys
import io
import json
import time
import math
import threading
import traceback
import functools
from datetime import datetime
from PIL import Image, ImageGrab

from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtCore import (
    Qt, QPoint, QRect, QRectF, QSizeF, QPointF, pyqtSignal, QObject, QTimer, 
    QPropertyAnimation, QEasingCurve, QThread, QParallelAnimationGroup
)
from PyQt6.QtGui import (
    QPainter, QPen, QColor, QBrush, QPixmap, QImage, QFont, 
    QPainterPath, QCursor, QPolygonF, QIcon, QAction
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QToolButton, QButtonGroup, QLineEdit, QGraphicsDropShadowEffect,
    QSystemTrayIcon, QMenu
)

IS_WINDOWS = sys.platform == 'win32'
IS_LINUX = sys.platform.startswith('linux')

# -------------------------------------------------------------
# 1. 基础配置与持久化
# -------------------------------------------------------------
# 单文件打包（PyInstaller onefile）运行时，__file__ 指向临时解包目录（_MEIxxxx），
# 配置与日志写在那里会在退出时被清掉；冻结运行时要改用 exe 自身所在目录。
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, 'config.json')
LOG_FILE = os.path.join(APP_DIR, 'force_screenshot.log')

DEFAULT_CONFIG = {
    "exclusive_swallow_key": True,   # 独占拦截按键 (避免与其他截图程序并发冲突)
    "enable_double_click_edit": True,# 双击 PrintScreen 打开全屏批注画板
    "enable_screen_flash": True,     # 截屏时触发屏幕微闪反馈
    "notify_tray": True,             # 截屏后弹一条系统托盘气泡通知
    "play_sound": True,              # 是否播放提示音
    "toast_duration_ms": 3500,       # 顶部确认弹窗停留毫秒数
    "png_compress_level": 3,         # PNG 压缩级别 0-9：越低存盘越快、文件越大（实测 6→3 省一半存盘时间）
    "pictures_dir": os.path.join(os.environ.get('USERPROFILE', os.path.expanduser('~')), 'Pictures', 'Screenshots')
}

def load_config():
    cfg = DEFAULT_CONFIG.copy()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg

def save_config(cfg):
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

CURRENT_CONFIG = load_config()
PICTURES_DIR = CURRENT_CONFIG["pictures_dir"]
os.makedirs(PICTURES_DIR, exist_ok=True)

def log(msg):
    time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    formatted = f"[{time_str}] {msg}"
    # 控制台输出永远不能影响业务主流程（GBK 控制台无法编码 emoji、
    # pythonw 下 stdout 为 None 等场景都必须静默降级为仅写文件日志）
    try:
        print(formatted, flush=True)
    except Exception:
        pass
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(formatted + '\n')
    except Exception:
        pass

def qt_safe(func):
    """给 Qt 重写的事件/绘制方法加护栏。

    PyQt 里一旦有异常逃出 reimplemented virtual（paintEvent/mouseEvent/...），
    PyQt 会直接 abort 整个进程（Windows 上就是 Qt6Core 0xC0000409），
    而 pythonw.exe 下连 stderr 都没有：现场表现为「托盘图标服务静默消失」。
    包一层以后异常只会写进日志文件，服务继续存活。
    """
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except Exception:
            log(f"⚠️ {type(self).__name__}.{func.__name__} 异常（已捕获，不影响服务存活）:\n{traceback.format_exc()}")
            return None
    return wrapper


def install_crash_logging():
    """把 stdout/stderr（含 C 层 fd 2）接到日志文件，让 pythonw 下的崩溃留下现场。"""
    try:
        stream = open(LOG_FILE, 'a', encoding='utf-8', buffering=1)
        # stdout 直接丢弃：log() 自己会写日志文件，若把 stdout 也接到日志会造成每行重复
        if sys.stdout is None:
            sys.stdout = open(os.devnull, 'w')
        if sys.stderr is None:
            sys.stderr = stream
    except Exception:
        pass
    if IS_WINDOWS:
        try:
            fd = os.open(LOG_FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
            os.dup2(fd, 2)
            os.close(fd)
        except Exception:
            pass

    def _hook(exc_type, exc_value, exc_tb):
        log("❌ 未捕获异常:\n" + "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))

    sys.excepthook = _hook
    try:
        threading.excepthook = lambda args: log(
            f"❌ 线程 {args.thread and args.thread.name} 未捕获异常:\n"
            + "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
    except Exception:
        pass


def play_feedback_sound():
    if not CURRENT_CONFIG.get("play_sound", True):
        return
    if IS_WINDOWS:
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            try:
                import winsound
                winsound.Beep(1400, 60)
            except Exception:
                pass
    else:
        QApplication.beep()

# -------------------------------------------------------------
# 2. 跨平台底层 API 与剪贴板处理
# -------------------------------------------------------------
if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    LRESULT = ctypes.c_ssize_t
    HHOOK = wintypes.HANDLE
    HWND = wintypes.HWND

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t)
        ]

    PKBDLLHOOKSTRUCT = ctypes.POINTER(KBDLLHOOKSTRUCT)
    HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = HHOOK
    user32.UnhookWindowsHookEx.argtypes = [HHOOK]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.CallNextHookEx.argtypes = [HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = LRESULT
    user32.GetWindowLongW.argtypes = [HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG
    user32.SetWindowLongW.argtypes = [HWND, ctypes.c_int, wintypes.LONG]
    user32.SetWindowLongW.restype = wintypes.LONG

    # 剪贴板 API 必须显式声明 64 位签名：ctypes 未声明 restype 时默认 c_int，
    # 会把 64 位 HGLOBAL/HANDLE 指针截断成 32 位，导致 GlobalLock/
    # SetClipboardData 收到无效句柄而失败（剪贴板已被 EmptyClipboard 清空，
    # 新数据却写不进去，表现为“截图成功但无法粘贴”）。
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass

clipboard_lock = threading.Lock()

def _is_qt_gui_thread():
    """Qt 剪贴板只允许在 QApplication 主线程操作；工作线程必须走 Win32 直写。"""
    try:
        app_inst = QApplication.instance()
        return bool(app_inst) and QThread.currentThread() is app_inst.thread()
    except Exception:
        return False

def copy_image_to_clipboard(image):
    # 1. GUI 主线程优先用 Qt 剪贴板（格式支持完备、HighDPI 集成好）。
    #    键盘钩子触发的截图在 daemon 工作线程执行，跨线程调用 Qt 剪贴板
    #    不被支持，直接跳过，交给下面的 Win32 路径。
    try:
        if _is_qt_gui_thread():
            app_inst = QApplication.instance()
            cb = app_inst.clipboard()
            if cb:
                pixmap = pil_to_qpixmap(image, target_dpr=1.0)
                cb.setPixmap(pixmap)
    except Exception as e:
        log(f"Qt 写入剪贴板异常: {e}")

    # 2. Windows 下通过 Win32 CF_DIB 直写系统剪贴板，保证工作线程也可靠。
    if IS_WINDOWS:
        try:
            output = io.BytesIO()
            if image.mode in ('RGBA', 'LA'):
                bg = Image.new('RGB', image.size, (255, 255, 255))
                bg.paste(image, mask=image.split()[-1])
                bg.save(output, 'BMP')
            else:
                image.convert('RGB').save(output, 'BMP')

            bmp_data = output.getvalue()[14:]  # 去掉 14 字节 BITMAPFILEHEADER，保留 DIB
            output.close()

            GMEM_MOVEABLE = 0x0002
            CF_DIB = 8

            with clipboard_lock:
                for attempt in range(5):
                    opened = False
                    h_mem = None
                    try:
                        if not user32.OpenClipboard(None):
                            raise OSError(f"OpenClipboard 失败，错误码 {kernel32.GetLastError()}")
                        opened = True
                        if not user32.EmptyClipboard():
                            raise OSError(f"EmptyClipboard 失败，错误码 {kernel32.GetLastError()}")

                        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(bmp_data))
                        if not h_mem:
                            raise OSError(f"GlobalAlloc 分配 {len(bmp_data)} 字节失败")
                        p_mem = kernel32.GlobalLock(h_mem)
                        if not p_mem:
                            raise OSError("GlobalLock 失败")
                        ctypes.memmove(p_mem, bmp_data, len(bmp_data))
                        kernel32.GlobalUnlock(h_mem)

                        if not user32.SetClipboardData(CF_DIB, h_mem):
                            # 写入失败时系统不接管内存，手动释放防止泄漏
                            kernel32.GlobalFree(h_mem)
                            h_mem = None
                            raise OSError(f"SetClipboardData 失败，错误码 {kernel32.GetLastError()}")
                        # 成功后内存所有权已移交给剪贴板系统，不能再释放
                        h_mem = None
                        log("📋 剪贴板写入成功 (CF_DIB)")
                        return True
                    except OSError as e:
                        if h_mem:
                            try:
                                kernel32.GlobalFree(h_mem)
                            except Exception:
                                pass
                        log(f"⚠️ Win32 剪贴板写入第 {attempt + 1}/5 次失败: {e}")
                        time.sleep(0.04 * (attempt + 1))
                    finally:
                        if opened:
                            try:
                                user32.CloseClipboard()
                            except Exception:
                                pass
            return False
        except Exception as e:
            log(f"Win32 写入剪贴板异常: {e}")
            return False
    elif IS_LINUX:
        # 如果是在 WSL 环境运行，尝试将图像同步给宿主 Windows 剪贴板
        if os.path.exists("/mnt/c/Windows/System32/clip.exe") or os.path.exists("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"):
            try:
                import subprocess, tempfile
                with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                    tmp_name = tmp.name
                    image.save(tmp_name, 'PNG')
                ps_script = f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Clipboard]::SetImage([System.Drawing.Image]::FromFile('{tmp_name}'))"
                subprocess.Popen(["/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-Command", ps_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e:
                log(f"WSL 宿主剪贴板同步异常: {e}")
    return True

def pil_to_qpixmap(pil_image, target_dpr=1.0):
    if pil_image.mode != "RGBA":
        pil_image = pil_image.convert("RGBA")
    data = pil_image.tobytes("raw", "RGBA")
    qimage = QImage(
        data, 
        pil_image.width, 
        pil_image.height, 
        pil_image.width * 4, 
        QImage.Format.Format_RGBA8888
    )
    pixmap = QPixmap.fromImage(qimage)
    pixmap.setDevicePixelRatio(target_dpr)
    return pixmap

def qpixmap_to_pil(pixmap):
    qimage = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = qimage.width(), qimage.height()
    ptr = qimage.constBits()
    ptr.setsize(qimage.sizeInBytes())
    return Image.frombuffer("RGBA", (width, height), bytes(ptr), "raw", "RGBA", 0, 1)

def create_app_icon():
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    
    painter.setBrush(QBrush(QColor(0, 122, 255)))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(2, 6, 28, 22, 6, 6)
    
    painter.setBrush(QBrush(QColor(255, 255, 255)))
    painter.drawEllipse(10, 11, 12, 12)
    painter.setBrush(QBrush(QColor(0, 122, 255)))
    painter.drawEllipse(13, 14, 6, 6)
    
    painter.setBrush(QBrush(QColor(0, 100, 220)))
    painter.drawRoundedRect(7, 3, 8, 4, 2, 2)
    painter.end()
    return QIcon(pixmap)

# -------------------------------------------------------------
# 3. 毫秒级全屏微闪正反馈 (Screen Flash Feedback)
# -------------------------------------------------------------
class ScreenFlashOverlay(QWidget):
    """快门微闪：全屏 90ms 视觉确认。

    生命周期由 ScreenshotCoordinator 统一持有（active_overlays），
    刻意不加 WA_DeleteOnClose、也不依赖 Python 引用计数回收，
    避免 QWidget 被 GC 提前析构（历史上这一步会把 Qt 窗口状态搞坏，
    最终以 Qt6Core 0xC0000409 静默中止整个进程）。
    """

    FLASH_MS = 90

    def __init__(self, target_screen=None):
        super().__init__()
        self.target_screen = target_screen or QApplication.primaryScreen()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.setGeometry(self.target_screen.geometry())

        # 注意：不能只靠 setStyleSheet 画背景。QWidget 的【子类】不设
        # WA_StyledBackground 时，Qt 根本不会绘制样式表背景（原始版本就是这么写的，
        # 结果微闪窗口一直是个完全透明的空窗口——用户看到的“什么反馈都没有”）。
        # 这里直接用 paintEvent 填充，不依赖样式表语义。
        self.anim = None

    def paintEvent(self, event):
        try:
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(255, 255, 255, 180))
        except Exception as e:
            log(f"⚠️ 屏幕微闪绘制异常: {e}")

    def showEvent(self, event):
        super().showEvent(event)
        if self.anim is not None:
            return
        try:
            self.anim = QPropertyAnimation(self, b"windowOpacity")
            self.anim.setDuration(self.FLASH_MS)
            self.anim.setStartValue(1.0)
            self.anim.setEndValue(0.0)
            self.anim.setEasingCurve(QEasingCurve.Type.OutQuad)
            self.anim.finished.connect(self.close)
            self.anim.start()
        except Exception as e:
            log(f"⚠️ 屏幕微闪动画异常: {e}")
            self.close()

# -------------------------------------------------------------
# 4. 现代化浮动预览 Toast 卡片
# -------------------------------------------------------------
class CaptureConfirmCard(QWidget):
    """截屏成功确认弹窗（屏幕顶部居中，带缩略图，可点击进入二次编辑批注）。

    两条硬约束都来自踩过的坑：
    1. 不使用 WA_DeleteOnClose：窗口生命周期交回 ScreenshotCoordinator 显式管理。
       Python GC 与 Qt 同时析构同一个 QWidget 会让进程以 Qt6Core 0xC0000409 静默中止，
       表现为「服务突然消失，之后按 PrtSc 永远没反应」。
    2. 淡入/滑入动画在 showEvent 里启动：动画若跑在窗口 mapped 之前，
       opacity 会停在 0（Qt 认为 visible=True，屏幕上什么都没有，等于静默）。
    """

    request_edit = pyqtSignal(str, object)

    WIDTH = 760
    HEIGHT = 138

    def __init__(self, file_path, pil_img, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.pil_img = pil_img
        # 缩略图先做整数倍降采样再转 QPixmap：全尺寸 4.9MP 转换要 ~23ms/20MB，
        # reduce(4) 只要 ~2.6ms/0.9MB（860x360，仍大于缩略图控件尺寸）。
        factor = max(1, min(pil_img.width // 800, pil_img.height // 300, 8))
        thumb = pil_img.reduce(factor) if factor > 1 else pil_img
        self.pixmap = pil_to_qpixmap(thumb)
        self._anim_done = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.init_ui()
        if IS_WINDOWS:
            self._apply_win32_no_activate()

    def _apply_win32_no_activate(self):
        try:
            hwnd = int(self.winId())
            GWL_EXSTYLE = -20
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOOLWINDOW = 0x00000080
            WS_EX_TOPMOST    = 0x00000008

            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE,
                ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
            )
        except Exception:
            pass

    def init_ui(self):
        self.setFixedSize(self.WIDTH, self.HEIGHT)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        self.card = QWidget(self)
        self.card.setObjectName("card")
        self.card.setStyleSheet("""
            #card {
                background: rgba(22, 24, 30, 0.97);
                border: 1.5px solid rgba(0, 150, 255, 0.55);
                border-radius: 14px;
            }
            #card:hover {
                border: 1.5px solid rgba(0, 200, 255, 0.95);
                background: rgba(28, 32, 40, 0.99);
            }
        """)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setColor(QColor(0, 0, 0, 190))
        shadow.setOffset(0, 5)
        self.card.setGraphicsEffect(shadow)

        card_layout = QHBoxLayout(self.card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(14)

        self.lbl_thumb = QLabel(self.card)
        self.lbl_thumb.setFixedSize(168, 104)
        self.lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_thumb.setStyleSheet(
            "background: #0d0f13; border-radius: 8px; border: 1px solid #2a2f3a;")
        self.lbl_thumb.setPixmap(self.pixmap.scaled(
            164, 100,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        ))
        card_layout.addWidget(self.lbl_thumb)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 2, 0, 2)
        text_layout.setSpacing(5)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)
        lbl_badge = QLabel("✅ 截屏成功", self.card)
        lbl_badge.setStyleSheet("color: #34c759; font-weight: bold; font-size: 19px;")
        header_layout.addWidget(lbl_badge)
        header_layout.addStretch()

        btn_close = QPushButton("✕", self.card)
        btn_close.setFixedSize(22, 22)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                color: #888;
                background: transparent;
                border: none;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #fff;
                background: rgba(255,255,255,0.15);
                border-radius: 11px;
            }
        """)
        btn_close.clicked.connect(self.close_smoothly)
        header_layout.addWidget(btn_close)
        text_layout.addLayout(header_layout)

        lbl_sub = QLabel("已复制到剪贴板 · 已存盘至 Pictures\\Screenshots", self.card)
        lbl_sub.setStyleSheet("color: #d3d8e0; font-size: 12.5px;")
        text_layout.addWidget(lbl_sub)

        lbl_file = QLabel(os.path.basename(self.file_path), self.card)
        lbl_file.setStyleSheet("color: #7f8794; font-size: 11px;")
        text_layout.addWidget(lbl_file)

        text_layout.addStretch()
        lbl_tip = QLabel("单击此卡片继续批注 · 双击 PrtScn 直接开画板", self.card)
        lbl_tip.setStyleSheet("color: #00b4d8; font-size: 11.5px; font-weight: 500;")
        text_layout.addWidget(lbl_tip)

        card_layout.addLayout(text_layout, 1)
        main_layout.addWidget(self.card)

        # 配置键沿用历史名 toast_duration_ms（老 config.json 兼容），语义是确认弹窗停留时长
        duration = CURRENT_CONFIG.get("toast_duration_ms", 3500)
        self.auto_close_timer = QTimer(self)
        self.auto_close_timer.setSingleShot(True)
        self.auto_close_timer.timeout.connect(self.close_smoothly)
        self.auto_close_timer.start(duration)

    def showEvent(self, event):
        super().showEvent(event)
        if self._anim_done:
            return
        self._anim_done = True
        try:
            screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
            geo = screen.availableGeometry()
            x = geo.left() + (geo.width() - self.width()) // 2
            y = geo.top() + 64

            self.anim = QPropertyAnimation(self, b"windowOpacity")
            self.anim.setDuration(180)
            self.anim.setStartValue(0.0)
            self.anim.setEndValue(1.0)
            self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

            self.slide = QPropertyAnimation(self, b"pos")
            self.slide.setDuration(200)
            self.slide.setStartValue(QPoint(x, y - 18))
            self.slide.setEndValue(QPoint(x, y))
            self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)

            self.anim_group = QParallelAnimationGroup(self)
            self.anim_group.addAnimation(self.anim)
            self.anim_group.addAnimation(self.slide)
            self.anim_group.start()
        except Exception as e:
            log(f"⚠️ 截屏确认弹窗动画异常: {e}")
            self.setWindowOpacity(1.0)

    def enterEvent(self, event):
        self.auto_close_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.auto_close_timer.start(2000)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.auto_close_timer.stop()
            self.close()
            self.request_edit.emit(self.file_path, self.pil_img)
        super().mousePressEvent(event)

    def close_smoothly(self):
        try:
            self.auto_close_timer.stop()
        except Exception:
            pass
        try:
            self.anim_out = QPropertyAnimation(self, b"windowOpacity")
            self.anim_out.setDuration(160)
            self.anim_out.setStartValue(self.windowOpacity())
            self.anim_out.setEndValue(0.0)
            self.anim_out.finished.connect(self.close)
            self.anim_out.start()
        except Exception:
            self.close()

# -------------------------------------------------------------
# 5. 现代化轻量二次编辑画板 (Full Annotation Suite)
# -------------------------------------------------------------
class AnnotationItem:
    def __init__(self, itype, color=QColor(255, 59, 48), width=3):
        self.type = itype
        self.color = color
        self.width = width
        self.rect = QRectF()
        self.start_point = QPointF()
        self.end_point = QPointF()
        self.points = []
        self.cached_path = QPainterPath()
        self.text = ""
        self.mosaic_pixmap = None

class EditorCanvas(QWidget):
    MAX_HISTORY_STEPS = 50

    def __init__(self, pil_img, file_path, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.file_path = file_path
        self.original_pixmap = pil_to_qpixmap(pil_img, target_dpr=1.0)
        
        self.current_tool = 'rect'
        self.current_color = QColor(255, 59, 48)
        self.current_stroke = 3
        
        self.history = []
        self.drawing = False
        self.start_pos = QPointF()
        self.current_pos = QPointF()
        self.current_item = None
        
        # 视口变换与缩放参数 (支持高分屏自适应及滚轮缩放)
        self.scale_factor = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.is_panning = False
        self.pan_start_pos = QPointF()

        self.crop_rect = QRectF(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._init_fit_scale()

    def _init_fit_scale(self):
        # 初始让图片按窗口大小自适应居中充满
        QTimer.singleShot(10, self.fit_to_window)

    def fit_to_window(self):
        if self.width() <= 0 or self.height() <= 0 or self.original_pixmap.isNull():
            return
        sx = self.width() / max(1, self.original_pixmap.width())
        sy = self.height() / max(1, self.original_pixmap.height())
        self.scale_factor = min(sx, sy)
        self.offset_x = (self.width() - self.original_pixmap.width() * self.scale_factor) / 2.0
        self.offset_y = (self.height() - self.original_pixmap.height() * self.scale_factor) / 2.0
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_to_window()

    def widget_to_img_coords(self, pt):
        """将控件屏幕坐标转换为原图像素坐标"""
        if self.scale_factor <= 0:
            return QPointF(0, 0)
        img_x = (pt.x() - self.offset_x) / self.scale_factor
        img_y = (pt.y() - self.offset_y) / self.scale_factor
        return QPointF(img_x, img_y)

    def img_to_widget_coords(self, pt):
        """将原图像素坐标转换为控件屏幕坐标"""
        wx = pt.x() * self.scale_factor + self.offset_x
        wy = pt.y() * self.scale_factor + self.offset_y
        return QPointF(wx, wy)

    def set_tool(self, tool_name):
        self.current_tool = tool_name
        if tool_name == 'crop':
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif tool_name == 'text':
            self.setCursor(Qt.CursorShape.IBeamCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def wheelEvent(self, event):
        # 鼠标滚轮缩放支持
        delta = event.angleDelta().y()
        if delta == 0:
            return
        zoom = 1.15 if delta > 0 else 0.85
        old_scale = self.scale_factor
        new_scale = max(0.1, min(10.0, self.scale_factor * zoom))
        
        # 以鼠标当前点为中心缩放
        mouse_pos = event.position()
        self.offset_x = mouse_pos.x() - (mouse_pos.x() - self.offset_x) * (new_scale / old_scale)
        self.offset_y = mouse_pos.y() - (mouse_pos.y() - self.offset_y) * (new_scale / old_scale)
        self.scale_factor = new_scale
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            # 右键拖动画布
            self.is_panning = True
            self.pan_start_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self.drawing = True
            img_pt = self.widget_to_img_coords(event.position())
            self.start_pos = img_pt
            self.current_pos = img_pt

            if self.current_tool == 'crop':
                self.crop_rect = QRectF(self.start_pos, self.current_pos).normalized()
            elif self.current_tool in ('rect', 'ellipse', 'mosaic'):
                self.current_item = AnnotationItem(self.current_tool, self.current_color, self.current_stroke)
                self.current_item.rect = QRectF(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'arrow':
                self.current_item = AnnotationItem('arrow', self.current_color, self.current_stroke)
                self.current_item.start_point = self.start_pos
                self.current_item.end_point = self.current_pos
            elif self.current_tool == 'pen':
                self.current_item = AnnotationItem('pen', self.current_color, self.current_stroke)
                self.current_item.points = [self.start_pos]
                self.current_item.cached_path.moveTo(self.start_pos.x(), self.start_pos.y())
            elif self.current_tool == 'text':
                self.prompt_add_text(img_pt)
                self.drawing = False
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_panning:
            delta = event.position() - self.pan_start_pos
            self.pan_start_pos = event.position()
            self.offset_x += delta.x()
            self.offset_y += delta.y()
            self.update()
            return

        if self.drawing:
            img_pt = self.widget_to_img_coords(event.position())
            self.current_pos = img_pt
            if self.current_tool == 'crop':
                self.crop_rect = QRectF(self.start_pos, self.current_pos).normalized()
            elif self.current_tool in ('rect', 'ellipse', 'mosaic'):
                if self.current_item:
                    self.current_item.rect = QRectF(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'arrow':
                if self.current_item:
                    self.current_item.start_point = self.start_pos
                    self.current_item.end_point = self.current_pos
            elif self.current_tool == 'pen':
                if self.current_item:
                    self.current_item.points.append(img_pt)
                    self.current_item.cached_path.lineTo(img_pt.x(), img_pt.y())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton and self.is_panning:
            self.is_panning = False
            self.setCursor(Qt.CursorShape.CrossCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self.drawing = False
            img_pt = self.widget_to_img_coords(event.position())
            self.current_pos = img_pt

            if self.current_tool == 'crop':
                self.crop_rect = QRectF(self.start_pos, self.current_pos).normalized()
                if self.crop_rect.width() < 10 or self.crop_rect.height() < 10:
                    self.crop_rect = QRectF(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
            elif self.current_tool == 'mosaic' and self.current_item:
                bounded_rect = self.current_item.rect.intersected(QRectF(0, 0, self.original_pixmap.width(), self.original_pixmap.height())).toRect()
                if bounded_rect.width() > 4 and bounded_rect.height() > 4:
                    sub_img = self.original_pixmap.copy(bounded_rect)
                    scaled_down = sub_img.scaled(
                        max(1, sub_img.width() // 12),
                        max(1, sub_img.height() // 12),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation
                    )
                    self.current_item.rect = QRectF(bounded_rect)
                    self.current_item.mosaic_pixmap = scaled_down.scaled(
                        sub_img.size(),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation
                    )
                    self._push_history(self.current_item)
            elif self.current_item:
                if self.current_tool in ('rect', 'ellipse'):
                    if self.current_item.rect.width() > 2 or self.current_item.rect.height() > 2:
                        self._push_history(self.current_item)
                elif self.current_tool == 'arrow':
                    dx = self.current_item.end_point.x() - self.current_item.start_point.x()
                    dy = self.current_item.end_point.y() - self.current_item.start_point.y()
                    if math.hypot(dx, dy) >= 8:
                        self._push_history(self.current_item)
                elif self.current_tool == 'pen':
                    if len(self.current_item.points) > 1:
                        self._push_history(self.current_item)
                        
            self.current_item = None
            self.update()

    def _push_history(self, item):
        if len(self.history) >= self.MAX_HISTORY_STEPS:
            self.history.pop(0)
        self.history.append(item)

    def prompt_add_text(self, pos):
        text_input, ok = QtWidgets.QInputDialog.getText(
            self, "添加文字批注", "请输入批注文字内容:", 
            QLineEdit.EchoMode.Normal, ""
        )
        if ok and text_input.strip():
            item = AnnotationItem('text', self.current_color, self.current_stroke)
            item.text = text_input.strip()
            item.points = [pos]
            self._push_history(item)
            self.update()

    def undo(self):
        if self.history:
            self.history.pop()
            self.update()

    @qt_safe
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 绘制深色棋盘背景
        painter.fillRect(self.rect(), QColor(20, 20, 24))

        # 进入原图像素坐标系进行精确缩放绘制
        painter.save()
        painter.translate(self.offset_x, self.offset_y)
        painter.scale(self.scale_factor, self.scale_factor)

        # 1. 绘制原图
        painter.drawPixmap(0, 0, self.original_pixmap)

        # 2. 绘制标注历史
        for item in self.history:
            self.render_item(painter, item)

        # 3. 绘制正在绘制的图元
        if self.drawing and self.current_item:
            self.render_item(painter, self.current_item)

        # 4. 绘制裁剪半透明遮罩与框线
        if self.current_tool == 'crop' or (self.crop_rect.size() != QSizeF(self.original_pixmap.size())):
            overlay_color = QColor(0, 0, 0, 150)
            w, h = float(self.original_pixmap.width()), float(self.original_pixmap.height())
            cr = self.crop_rect
            painter.fillRect(QRectF(0, 0, w, cr.top()), overlay_color)
            painter.fillRect(QRectF(0, cr.bottom(), w, h - cr.bottom()), overlay_color)
            painter.fillRect(QRectF(0, cr.top(), cr.left(), cr.height()), overlay_color)
            painter.fillRect(QRectF(cr.right(), cr.top(), w - cr.right(), cr.height()), overlay_color)

            pen = QPen(QColor(0, 160, 255), 2.0 / self.scale_factor, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(cr)

        painter.restore()

    def render_item(self, painter, item):
        pen = QPen(item.color, item.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if item.type == 'rect':
            painter.drawRoundedRect(item.rect, 4, 4)
        elif item.type == 'ellipse':
            painter.drawEllipse(item.rect)
        elif item.type == 'arrow':
            self.draw_arrow(painter, item.start_point, item.end_point, item.width, item.color)
        elif item.type == 'pen':
            painter.drawPath(item.cached_path)
        elif item.type == 'mosaic':
            if item.mosaic_pixmap:
                painter.drawPixmap(item.rect.topLeft().toPoint(), item.mosaic_pixmap)
            else:
                painter.drawRect(item.rect)
        elif item.type == 'text':
            pos = item.points[0]
            font = QFont("Microsoft YaHei", 14, QFont.Weight.Bold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(item.text)
            th = fm.height()
            bg_rect = QRectF(pos.x() - 4, pos.y() - fm.ascent() - 2, tw + 8, th + 4)
            painter.fillRect(bg_rect, QColor(0, 0, 0, 180))
            painter.setPen(QPen(item.color, 1))
            painter.drawRoundedRect(bg_rect, 3, 3)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(QPointF(pos.x(), pos.y()), item.text)

    def draw_arrow(self, painter, p1, p2, width, color):
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        length = math.hypot(dx, dy)
        if length < 8:
            return

        angle = math.atan2(dy, dx)
        arrow_size = max(14, width * 4)

        painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(p1, p2)

        p_left = QPointF(
            p2.x() - arrow_size * math.cos(angle - math.pi / 6),
            p2.y() - arrow_size * math.sin(angle - math.pi / 6)
        )
        p_right = QPointF(
            p2.x() - arrow_size * math.cos(angle + math.pi / 6),
            p2.y() - arrow_size * math.sin(angle + math.pi / 6)
        )
        
        arrow_head = QPolygonF([QPointF(p2.x(), p2.y()), p_left, p_right])
        painter.setBrush(QBrush(color))
        painter.drawPolygon(arrow_head)

    def get_final_rendered_image(self):
        final_pixmap = QPixmap(self.original_pixmap.size())
        final_pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(final_pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        
        painter.drawPixmap(0, 0, self.original_pixmap)
        
        for item in self.history:
            self.render_item(painter, item)
        painter.end()

        cr = self.crop_rect.toRect().intersected(QRect(0, 0, final_pixmap.width(), final_pixmap.height()))
        if cr.width() > 10 and cr.height() > 10:
            final_pixmap = final_pixmap.copy(cr)

        return qpixmap_to_pil(final_pixmap)

class EditorWindow(QWidget):
    def __init__(self, file_path, pil_img, target_screen=None):
        super().__init__()
        self.file_path = file_path
        self.pil_img = pil_img
        self.target_screen = target_screen or QApplication.primaryScreen()
        
        self.setWindowTitle("即时批注与编辑 - Force Screenshot")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.init_ui()

    def init_ui(self):
        geo = self.target_screen.geometry()
        self.setGeometry(geo)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.canvas = EditorCanvas(self.pil_img, self.file_path, self)
        main_layout.addWidget(self.canvas)

        self.toolbar = QWidget(self)
        self.toolbar.setStyleSheet("""
            QWidget#toolbar {
                background: rgba(20, 22, 28, 0.96);
                border: 1.5px solid rgba(0, 150, 255, 0.6);
                border-radius: 12px;
            }
            QToolButton {
                color: #eee;
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 500;
            }
            QToolButton:hover {
                background: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
            QToolButton:checked {
                background: #007aff;
                color: #fff;
                font-weight: bold;
            }
            QPushButton {
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            }
        """)
        self.toolbar.setObjectName("toolbar")
        
        tb_shadow = QGraphicsDropShadowEffect(self)
        tb_shadow.setBlurRadius(25)
        tb_shadow.setColor(QColor(0, 0, 0, 180))
        tb_shadow.setOffset(0, 5)
        self.toolbar.setGraphicsEffect(tb_shadow)

        tb_layout = QHBoxLayout(self.toolbar)
        tb_layout.setContentsMargins(14, 8, 14, 8)
        tb_layout.setSpacing(8)

        self.btn_group = QButtonGroup(self)
        
        tools = [
            ("矩形 🔲", "rect"),
            ("椭圆 ⭕", "ellipse"),
            ("箭头 ➡️", "arrow"),
            ("画笔 ✏️", "pen"),
            ("马赛克 🔲", "mosaic"),
            ("文字 🔤", "text"),
            ("裁剪 ✂️", "crop")
        ]

        for text, tool_name in tools:
            btn = QToolButton(self.toolbar)
            btn.setText(text)
            btn.setCheckable(True)
            if tool_name == 'rect':
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, t=tool_name: self.canvas.set_tool(t))
            self.btn_group.addButton(btn)
            tb_layout.addWidget(btn)

        line = QLabel("|", self.toolbar)
        line.setStyleSheet("color: #555;")
        tb_layout.addWidget(line)

        colors = [
            (QColor(255, 59, 48), "#ff3b30"),
            (QColor(255, 204, 0), "#ffcc00"),
            (QColor(52, 199, 89), "#34c759"),
            (QColor(0, 122, 255), "#007aff"),
            (QColor(255, 255, 255), "#ffffff")
        ]
        for qcolor, hex_str in colors:
            btn_color = QPushButton(self.toolbar)
            btn_color.setFixedSize(22, 22)
            btn_color.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_color.setStyleSheet(f"background: {hex_str}; border-radius: 11px; border: 2px solid #555;")
            btn_color.clicked.connect(lambda checked, c=qcolor: self.set_color(c))
            tb_layout.addWidget(btn_color)

        tb_layout.addWidget(QLabel("|", self.toolbar))

        btn_undo = QToolButton(self.toolbar)
        btn_undo.setText("撤销 ↩️")
        btn_undo.clicked.connect(self.canvas.undo)
        tb_layout.addWidget(btn_undo)

        tb_layout.addSpacing(10)

        btn_cancel = QPushButton("取消 (Esc)", self.toolbar)
        btn_cancel.setStyleSheet("background: #3a3a3c; color: #fff; border: none;")
        btn_cancel.clicked.connect(self.close)
        tb_layout.addWidget(btn_cancel)

        btn_done = QPushButton("完成并复制 (Enter) ✔️", self.toolbar)
        btn_done.setStyleSheet("background: #34c759; color: #fff; border: none; padding: 6px 16px;")
        btn_done.clicked.connect(self.finish_and_copy)
        tb_layout.addWidget(btn_done)

        self.toolbar.adjustSize()
        self.toolbar.setParent(self)
        tb_x = (geo.width() - self.toolbar.width()) // 2
        self.toolbar.move(tb_x, 24)

    def set_color(self, color):
        self.canvas.current_color = color

    @qt_safe
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.finish_and_copy()
        elif event.matches(QtGui.QKeySequence.StandardKey.Undo):
            self.canvas.undo()
        super().keyPressEvent(event)

    def finish_and_copy(self):
        try:
            final_img = self.canvas.get_final_rendered_image()
            copy_image_to_clipboard(final_img)
            final_img.save(self.file_path, "PNG")
            play_feedback_sound()
            log(f"✏️ 批注完成！已重新存入剪贴板与磁盘: {self.file_path}")
        except Exception as e:
            log(f"❌ 保存批注图片失败: {e}")
        self.close()

# -------------------------------------------------------------
# 6. 全局调度器与系统托盘 (System Tray & Coordinator)
# -------------------------------------------------------------
class ScreenshotCoordinator(QObject):
    sig_capture_completed = pyqtSignal(str, object, bool) # (file_path, pil_img, direct_open_editor)
    sig_capture_started = pyqtSignal()                    # 抓屏已完成（剪贴板写入 / 存盘还在路上）

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.active_cards = []
        self.active_editors = []
        # 微闪层必须在这里强引用住：parentless QWidget 一旦被 Python GC 掉，
        # SIP 会析构底层 C++ 对象，Qt 窗口状态随之损坏（最终 0xC0000409 中止进程）。
        self.active_overlays = []
        self.sig_capture_completed.connect(self.on_capture_completed)
        self.sig_capture_started.connect(self.on_capture_started)
        self.init_tray_icon()

    def init_tray_icon(self):
        self.tray = QSystemTrayIcon(create_app_icon(), self.app)
        self.tray.setToolTip("Win-Force-Screenshot (单击存盘+预览 / 双击打开画板)")

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background: #1c1e24;
                color: #eee;
                border: 1px solid #384252;
                border-radius: 8px;
                padding: 6px;
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background: #007aff;
                color: #fff;
            }
            QMenu::separator {
                height: 1px;
                background: #333;
                margin: 4px 8px;
            }
        """)

        act_capture = QAction("📸 立即截屏 (Print Screen)", menu)
        act_capture.triggered.connect(lambda: threading.Thread(target=lambda: trigger_capture(force_direct_editor=False), daemon=True).start())
        menu.addAction(act_capture)

        act_open_folder = QAction("📁 打开截图保存目录", menu)
        act_open_folder.triggered.connect(self.open_screenshots_folder)
        menu.addAction(act_open_folder)

        menu.addSeparator()

        # 默认独占接管切换
        self.act_swallow = QAction("🔲 独占按键拦截 (Swallow Key)", menu)
        self.act_swallow.setCheckable(True)
        self.act_swallow.setChecked(CURRENT_CONFIG.get("exclusive_swallow_key", True))
        self.act_swallow.triggered.connect(self.toggle_swallow_mode)
        menu.addAction(self.act_swallow)

        # 双击直接打开画板切换
        self.act_double = QAction("⚡ 双击 PrtScn 打开全屏画板", menu)
        self.act_double.setCheckable(True)
        self.act_double.setChecked(CURRENT_CONFIG.get("enable_double_click_edit", True))
        self.act_double.triggered.connect(self.toggle_double_mode)
        menu.addAction(self.act_double)

        # 屏幕闪烁反馈
        self.act_flash = QAction("✨ 截屏屏幕微闪反馈", menu)
        self.act_flash.setCheckable(True)
        self.act_flash.setChecked(CURRENT_CONFIG.get("enable_screen_flash", True))
        self.act_flash.triggered.connect(self.toggle_flash_mode)
        menu.addAction(self.act_flash)

        # 提示音切换
        self.act_sound = QAction("🔊 截屏提示音", menu)
        self.act_sound.setCheckable(True)
        self.act_sound.setChecked(CURRENT_CONFIG.get("play_sound", True))
        self.act_sound.triggered.connect(self.toggle_sound_mode)
        menu.addAction(self.act_sound)

        self.act_notify = QAction("🔔 截屏后系统通知", menu)
        self.act_notify.setCheckable(True)
        self.act_notify.setChecked(CURRENT_CONFIG.get("notify_tray", True))
        self.act_notify.triggered.connect(self.toggle_notify_mode)
        menu.addAction(self.act_notify)

        menu.addSeparator()

        act_exit = QAction("🚪 退出服务", menu)
        act_exit.triggered.connect(self.app.quit)
        menu.addAction(act_exit)

        self.tray.setContextMenu(menu)
        self.tray.show()

    def open_screenshots_folder(self):
        if IS_WINDOWS:
            os.startfile(PICTURES_DIR)
        else:
            os.system(f"xdg-open '{PICTURES_DIR}' &")

    def toggle_swallow_mode(self, checked):
        CURRENT_CONFIG["exclusive_swallow_key"] = checked
        save_config(CURRENT_CONFIG)
        log(f"⚙️ 独占按键接管模式已更新为: {checked}")

    def toggle_double_mode(self, checked):
        CURRENT_CONFIG["enable_double_click_edit"] = checked
        save_config(CURRENT_CONFIG)
        log(f"⚙️ 双击直接编辑模式已更新为: {checked}")

    def toggle_flash_mode(self, checked):
        CURRENT_CONFIG["enable_screen_flash"] = checked
        save_config(CURRENT_CONFIG)
        log(f"⚙️ 屏幕微闪模式已更新为: {checked}")

    def toggle_sound_mode(self, checked):
        CURRENT_CONFIG["play_sound"] = checked
        save_config(CURRENT_CONFIG)
        log(f"⚙️ 截屏提示音已更新为: {checked}")

    def toggle_notify_mode(self, checked):
        CURRENT_CONFIG["notify_tray"] = checked
        save_config(CURRENT_CONFIG)
        log(f"⚙️ 截屏后系统通知已更新为: {checked}")

    @qt_safe
    def on_capture_started(self):
        """抓屏完成的第一时间给快门反馈（不等剪贴板写入与 PNG 存盘）。

        实测（3440x1440）：抓屏 ~45ms，但 CF_DIB 写入 ~80ms、PNG 存盘 ~430ms，
        合计 ~550ms。把微闪提到这里，按下 PrtSc 约 50ms 内即可看到反馈。
        """
        if CURRENT_CONFIG.get("enable_screen_flash", True):
            self.show_flash_feedback()

    @qt_safe
    def on_capture_completed(self, file_path, pil_img, direct_open_editor):
        if direct_open_editor:
            self.open_editor_ui(file_path, pil_img)
        else:
            self.show_confirm_card(file_path, pil_img)
            self.notify_success(file_path)

    def show_flash_feedback(self):
        try:
            for old in list(self.active_overlays):
                try:
                    old.close()
                except Exception:
                    pass
                old.deleteLater()
            self.active_overlays.clear()

            active_screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
            flash = ScreenFlashOverlay(active_screen)
            flash.destroyed.connect(
                lambda *_: self.active_overlays.remove(flash) if flash in self.active_overlays else None)
            self.active_overlays.append(flash)
            flash.show()
        except Exception as e:
            log(f"⚠️ 屏幕微闪显示异常: {e}")

    def notify_success(self, file_path):
        """系统托盘气泡通知：即便确认弹窗被其他全屏程序盖住，也留下一条系统级回执。

        注意：Windows「通知」与专注助手会直接屏蔽托盘气泡（开发机实测被屏蔽），
        因此它只是辅助频道，可见反馈以确认弹窗 + 微闪 + 提示音为主。
        """
        if not CURRENT_CONFIG.get("notify_tray", True):
            return
        try:
            self.tray.showMessage(
                "✅ 截屏成功",
                f"已复制到剪贴板并保存:\n{os.path.basename(file_path)}",
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )
        except Exception as e:
            log(f"⚠️ 托盘通知失败: {e}")

    def show_confirm_card(self, file_path, pil_img):
        # 批注画板已经开着时不再弹确认卡片：
        # 双击的两次按键各自走一条工作线程，前一次的确认弹窗可能晚于画板创建落地，
        # 结果会浮在全屏画板上盖住工具栏（弹窗是 TOPMOST）。
        if any(e.isVisible() for e in self.active_editors):
            return

        for t in list(self.active_cards):
            try:
                t.close()
                t.deleteLater()
            except Exception:
                pass
        self.active_cards.clear()

        card = CaptureConfirmCard(file_path, pil_img)
        card.request_edit.connect(self.open_editor_ui)
        card.destroyed.connect(lambda: self.active_cards.remove(card) if card in self.active_cards else None)
        self.active_cards.append(card)
        card.show()

    @qt_safe
    def open_editor_ui(self, file_path, pil_img):
        for t in list(self.active_cards):
            try:
                t.close()
                t.deleteLater()
            except Exception:
                pass
        self.active_cards.clear()

        active_screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        editor = EditorWindow(file_path, pil_img, target_screen=active_screen)
        editor.destroyed.connect(lambda: self.active_editors.remove(editor) if editor in self.active_editors else None)
        self.active_editors.append(editor)
        editor.showFullScreen()

# -------------------------------------------------------------
# 7. 底层键盘钩子、双击判别与看门狗服务
# -------------------------------------------------------------
coordinator = None
last_press_time = 0
last_capture_time = 0
capture_lock = threading.Lock()

# 上一张截图缓存：双击唤出画板时直接复用，不再重复抓屏/存盘。
_recent_lock = threading.Lock()
_recent_capture = {"ts": 0.0, "path": None, "img": None}
_capture_inflight = threading.Event()


def _remember_capture(save_path, img):
    with _recent_lock:
        _recent_capture.update(ts=time.time(), path=save_path, img=img)


def _reuse_recent_capture(max_age=1.0, wait=1.5):
    """双击路径复用刚截好的那一张；若上一张还在飞行中，先等它落地。"""
    if _capture_inflight.is_set():
        _capture_inflight.wait(wait)
    with _recent_lock:
        ts, path, img = _recent_capture["ts"], _recent_capture["path"], _recent_capture["img"]
    if path and img is not None and (time.time() - ts) <= max_age:
        return path, img
    return None


def trigger_capture(force_direct_editor=False):
    global last_capture_time
    with capture_lock:
        now = time.time()
        if not force_direct_editor and (now - last_capture_time < 0.25):
            return
        last_capture_time = now

    if force_direct_editor:
        # 双击 = 「就给刚截的这张加批注」：直接复用上一张（典型 300ms 前刚抓的那帧），
        # 省下一次抓屏 + 剪贴板写入 + PNG 存盘，画板能快 ~0.5s 打开，也不产生重复文件。
        reused = _reuse_recent_capture()
        if reused is not None:
            path, img = reused
            log(f"♻️ 双击画板直接复用上一张截图: {os.path.basename(path)}")
            if coordinator:
                coordinator.sig_capture_completed.emit(path, img, True)
            return

    t0 = time.perf_counter()
    _capture_inflight.set()
    try:
        img = ImageGrab.grab(all_screens=True)
        t_grab = time.perf_counter()

        # 抓屏一完成就立刻给快门反馈，不等后面的剪贴板/存盘
        play_feedback_sound()
        if coordinator:
            coordinator.sig_capture_started.emit()

        copy_image_to_clipboard(img)
        t_clip = time.perf_counter()

        timestamp_str = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        save_path = os.path.join(PICTURES_DIR, f"Screenshot_{timestamp_str}.png")
        img.save(save_path, "PNG", compress_level=int(CURRENT_CONFIG.get("png_compress_level", 3)))
        t_save = time.perf_counter()

        _remember_capture(save_path, img)
        log(f"📸 强制截屏成功! 尺寸: {img.size[0]}x{img.size[1]} | 直开画板: {force_direct_editor} "
            f"| 抓屏 {(t_grab-t0)*1000:.0f}ms 剪贴板 {(t_clip-t_grab)*1000:.0f}ms 存盘 {(t_save-t_clip)*1000:.0f}ms "
            f"| 保存至: {save_path}")

        if coordinator:
            coordinator.sig_capture_completed.emit(save_path, img, force_direct_editor)

    except Exception as e:
        log(f"❌ 截屏过程出错: {e}\n{traceback.format_exc()}")
    finally:
        _capture_inflight.clear()

def handle_key_press_event():
    global last_press_time
    now = time.time()
    interval = now - last_press_time
    last_press_time = now

    is_double_click = False
    if CURRENT_CONFIG.get("enable_double_click_edit", True) and (0.05 < interval < 0.38):
        is_double_click = True
        log(f"⚡ 探测到双击 PrintScreen (间隔: {int(interval*1000)}ms)，调出全屏批注画板")

    threading.Thread(target=lambda: trigger_capture(force_direct_editor=is_double_click), daemon=True).start()

if IS_WINDOWS:
    WH_KEYBOARD_LL = 13
    WM_KEYUP = 0x0101
    WM_SYSKEYUP = 0x0105
    VK_SNAPSHOT = 0x2C

    hook_proc_ref = None
    hook_handle = None

    def low_level_keyboard_proc(nCode, wParam, lParam):
        try:
            if nCode >= 0 and lParam:
                kb_struct = ctypes.cast(lParam, PKBDLLHOOKSTRUCT).contents
                if kb_struct.vkCode == VK_SNAPSHOT:
                    if wParam in (WM_KEYUP, WM_SYSKEYUP):
                        handle_key_press_event()
                        # 默认独占拦截：直接返回 1 拦截按键，防止其他程序产生重复捕获；若关闭独占则放行
                        if CURRENT_CONFIG.get("exclusive_swallow_key", True):
                            return 1
                        return user32.CallNextHookEx(hook_handle, nCode, wParam, lParam)
        except Exception:
            pass

        return user32.CallNextHookEx(hook_handle, nCode, wParam, lParam)

    def install_hook():
        global hook_proc_ref, hook_handle
        hook_proc_ref = HOOKPROC(low_level_keyboard_proc)
        hook_handle = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL,
            hook_proc_ref,
            0,
            0
        )
        if not hook_handle:
            log(f"❌ 安装键盘全局钩子失败，错误码: {kernel32.GetLastError()}")
            return False
        log("✅ Windows 键盘全局底层钩子挂载成功，已就绪！")
        return True

    def uninstall_hook():
        global hook_handle, hook_proc_ref
        if hook_handle:
            try:
                user32.UnhookWindowsHookEx(hook_handle)
                log("🛑 Windows 键盘全局底层钩子已安全卸载")
            except Exception:
                pass
            hook_handle = None
            hook_proc_ref = None

    def watchdog_check():
        global hook_handle
        if not hook_handle:
            globals()['_hook_retry'] = globals().get('_hook_retry', 0) + 1
            n = globals()['_hook_retry']
            # 首次立即提示，之后每分钟提示一次，避免持续失败时刷屏
            if n == 1 or n % 6 == 0:
                log(f"⚠️ 看门狗探测到钩子未激活，正在重新挂载（第 {n} 次尝试）...")
            install_hook()
        else:
            globals()['_hook_retry'] = 0

else:
    linux_listener = None

    def on_linux_key_press(key):
        try:
            key_name = str(key)
            if 'print_screen' in key_name or key_name == '<65377>' or getattr(key, 'name', '') == 'print_screen':
                handle_key_press_event()
        except Exception:
            pass

    def install_hook():
        global linux_listener
        try:
            from pynput import keyboard
            linux_listener = keyboard.Listener(on_press=on_linux_key_press)
            linux_listener.daemon = True
            linux_listener.start()
            log("✅ Linux 键盘全局监听器启动成功！")
            return True
        except Exception as e:
            log(f"❌ Linux 键盘监听启动失败: {e}")
            return False

    def uninstall_hook():
        global linux_listener
        if linux_listener:
            try:
                linux_listener.stop()
            except Exception:
                pass
            linux_listener = None

    def watchdog_check():
        global linux_listener
        if linux_listener is None or not linux_listener.is_alive():
            log("⚠️ Linux 看门狗探测到监听器已退出，正在重启...")
            install_hook()

_qt_message_handler = None
_single_instance_mutex = None


def acquire_single_instance(name="WinForceScreenshot_Service"):
    """同一登录会话内只允许一个实例。

    双实例会各自挂一个 WH_KEYBOARD_LL：一次按键截两张图、存两个文件、两个托盘图标。
    """
    global _single_instance_mutex
    if not IS_WINDOWS:
        return True
    try:
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CreateMutexW.argtypes = [wintypes.LPCVOID, wintypes.BOOL, wintypes.LPCWSTR]
        handle = kernel32.CreateMutexW(None, False, f"Local\\{name}")
        if not handle:
            return True          # 拿不到互斥体就不拦，不阻断主流程
        if kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _single_instance_mutex = handle
        return True
    except Exception as e:
        log(f"⚠️ 单实例检查异常（已放行）: {e}")
        return True


def install_qt_message_handler():
    """把 Qt 自身的告警/错误写进日志文件（pythonw 下这些信息默认直接丢失）。"""
    global _qt_message_handler
    try:
        debug, info = QtCore.QtMsgType.QtDebugMsg, QtCore.QtMsgType.QtInfoMsg

        def handler(mode, context, message):
            if mode in (debug, info):
                return
            try:
                log(f"⚠️ [Qt] {message}")
            except Exception:
                pass

        _qt_message_handler = handler      # 保持引用，避免回调被 GC
        QtCore.qInstallMessageHandler(handler)
    except Exception:
        pass


def run_self_test(app):
    """`--self-test`：不挂键盘钩子，直接跑一遍完整截图管线并打印各阶段耗时。"""
    marks = {"t0": 0.0}

    def _started():
        if marks["t0"]:
            dt = (time.perf_counter() - marks["t0"]) * 1000
            print(f"[self-test] 快门反馈（微闪+提示音）: +{dt:.0f} ms", flush=True)

    def _completed(file_path, _img, direct):
        if marks["t0"]:
            dt = (time.perf_counter() - marks["t0"]) * 1000
            print(f"[self-test] 确认弹窗/画板: +{dt:.0f} ms (direct_open_editor={direct}) -> {file_path}", flush=True)
        print("[self-test] 完成（分阶段耗时见日志文件）", flush=True)

    coordinator.sig_capture_started.connect(_started)
    coordinator.sig_capture_completed.connect(_completed)

    def _go():
        marks["t0"] = time.perf_counter()
        threading.Thread(target=lambda: trigger_capture(False), daemon=True).start()

    print("[self-test] 300ms 后触发一次完整截图（不经过键盘钩子）...", flush=True)
    log("🧪 进入自检模式：不挂键盘钩子，直接触发一次完整截图管线")
    QTimer.singleShot(300, _go)
    QTimer.singleShot(8000, app.quit)


def prewarm_overlay_windows():
    """预热首个「分层浮层窗口」的创建路径。

    Windows 上进程内**首个**带文字/缩略图的半透明浮层窗口，show() 实测要 ~345ms
    （Qt 平台窗口 + DWM 分层窗口 + 首次文本渲染的一次性成本），第二个起只要 ~10ms。
    不预热这笔钱就落在用户第一次按 PrtSc 时（表现为「按了好久才弹出」）。
    这里在启动时于屏幕外创建并立即销毁一次，把冷启动成本提前付掉（~0.4s，不影响功能）。
    """
    try:
        dummy = Image.new("RGB", (32, 18), (0, 0, 0))
        off = QPoint(-20000, -20000)
        t0 = time.perf_counter()
        warmed = []
        for w in (ScreenFlashOverlay(QApplication.primaryScreen()), CaptureConfirmCard("prewarm", dummy)):
            w.move(off)
            w.show()
            warmed.append(w)
        QApplication.processEvents()
        for w in warmed:
            w.close()
            w.deleteLater()
        QApplication.processEvents()
        log(f"♨️ 浮层窗口预热完成（{(time.perf_counter() - t0) * 1000:.0f}ms，首个分层窗口的一次性成本已提前支付）")
    except Exception as e:
        log(f"⚠️ 浮层窗口预热失败（不影响功能）: {e}")


def main():
    global coordinator

    install_crash_logging()

    # --self-test 只跑一遍截图管线（不装钩子），故意不受单实例互斥体限制，
    # 方便在服务运行期间随时做一次端到端自检。
    self_test = "--self-test" in sys.argv
    if not self_test and not acquire_single_instance():
        log("⚠️ 已有实例在运行，本次启动直接退出（避免双钩子重复截屏）")
        try:
            print("Win-Force-Screenshot 已在运行，无需重复启动。")
        except Exception:
            pass
        sys.exit(0)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    install_qt_message_handler()
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(create_app_icon())
    app.aboutToQuit.connect(uninstall_hook)

    coordinator = ScreenshotCoordinator(app)

    prewarm_overlay_windows()

    if self_test:
        run_self_test(app)
        sys.exit(app.exec())

    if not install_hook():
        log("⚠️ 全局钩子安装失败，但应用界面仍可工作。")

    watchdog_timer = QTimer()
    watchdog_timer.timeout.connect(watchdog_check)
    watchdog_timer.start(10000)

    platform_name = "Windows" if IS_WINDOWS else "Linux"
    log(f"🚀 Win-Force-Screenshot ({platform_name} 产品就绪版 v2) 已全面启动！")
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
