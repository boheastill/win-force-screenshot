# -*- coding: utf-8 -*-
"""
Universal Force Screenshot & Instant Annotation Suite (Product Edition v2)
- 默认独占吃掉原生按键 (可在托盘一键切换兼容模式)
- ⚡ 智能双击 / 单击双模：
    * 单击 PrintScreen: 瞬间直通剪贴板 + 原图归档 + 屏幕微闪确认 + 右下角 3.5s Toast 预览
    * 双击 PrintScreen (350ms内): 瞬间截屏并【直接秒开全屏批注画板】（极速就地编辑/裁剪/打码）
- 🌟 视觉正反馈：iOS/macOS 风格全屏毫秒级微闪 (White Flash, 90ms)，静音状态下也能 100% 确认截屏成功
- 🔊 听觉正反馈：系统级快门提示音 (MessageBeep / QSound)
- 🛡️ 64位 Win32 底层钩子 (WH_KEYBOARD_LL) + 计划任务最高权限 (UIPI 彻底穿透)
- 📷 系统托盘驻留控制 (托盘菜单一键控制独占、双击、提示音、打开目录)
- 🐧 Linux X11 & Wayland 原生支持
"""

import os
import sys
import io
import json
import time
import math
import threading
from datetime import datetime
from PIL import Image, ImageGrab

from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtCore import (
    Qt, QPoint, QRect, QRectF, QSize, pyqtSignal, QObject, QTimer, 
    QPropertyAnimation, QEasingCurve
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
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, 'config.json')
LOG_FILE = os.path.join(APP_DIR, 'force_screenshot.log')

DEFAULT_CONFIG = {
    "exclusive_swallow_key": True,   # 默认独占拦截 (吃掉原生按键，避免双触发；可按需开启共存)
    "enable_double_click_edit": True,# 双击 PrintScreen 直接秒开全屏画板
    "enable_screen_flash": True,     # 截屏时屏幕微闪正反馈 (即便静音也能 100% 确认成功)
    "play_sound": True,              # 是否播放快门提示音
    "toast_duration_ms": 3500,       # 悬浮预览停留毫秒数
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
    print(formatted, flush=True)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(formatted + '\n')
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

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass

clipboard_lock = threading.Lock()

def copy_image_to_clipboard(image):
    if IS_WINDOWS:
        output = io.BytesIO()
        if image.mode in ('RGBA', 'LA'):
            bg = Image.new('RGB', image.size, (255, 255, 255))
            bg.paste(image, mask=image.split()[-1])
            bg.save(output, 'BMP')
        else:
            image.convert('RGB').save(output, 'BMP')
            
        bmp_data = output.getvalue()[14:]
        output.close()

        GMEM_MOVEABLE = 0x0002
        CF_DIB = 8

        with clipboard_lock:
            for attempt in range(5):
                opened = False
                try:
                    if user32.OpenClipboard(0):
                        opened = True
                        user32.EmptyClipboard()
                        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(bmp_data))
                        if h_mem:
                            p_mem = kernel32.GlobalLock(h_mem)
                            ctypes.memmove(p_mem, bmp_data, len(bmp_data))
                            kernel32.GlobalUnlock(h_mem)
                            user32.SetClipboardData(CF_DIB, h_mem)
                            return True
                except Exception:
                    time.sleep(0.04 * (attempt + 1))
                finally:
                    if opened:
                        try:
                            user32.CloseClipboard()
                        except Exception:
                            pass
        return False
    else:
        try:
            pixmap = pil_to_qpixmap(image)
            QApplication.clipboard().setPixmap(pixmap)
            return True
        except Exception as e:
            log(f"Linux 写入剪贴板异常: {e}")
            return False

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
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        
        self.setGeometry(self.target_screen.geometry())
        self.setStyleSheet("background-color: rgba(255, 255, 255, 180);")

        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(120)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self.anim.finished.connect(self.close)
        self.anim.start()

# -------------------------------------------------------------
# 4. 现代化浮动预览 Toast 卡片
# -------------------------------------------------------------
class ToastPreviewWindow(QWidget):
    request_edit = pyqtSignal(str, object)

    def __init__(self, file_path, pil_img, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.pil_img = pil_img
        self.pixmap = pil_to_qpixmap(pil_img)
        
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        self.init_ui()
        self.init_position_and_animation()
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
        self.setFixedSize(300, 190)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        
        self.card = QWidget(self)
        self.card.setObjectName("card")
        self.card.setStyleSheet("""
            #card {
                background: rgba(22, 24, 30, 0.96);
                border: 1.5px solid rgba(0, 150, 255, 0.5);
                border-radius: 12px;
            }
            #card:hover {
                border: 1.5px solid rgba(0, 200, 255, 0.9);
                background: rgba(28, 32, 40, 0.98);
            }
        """)
        
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 4)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(6)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        lbl_badge = QLabel("📸 已截屏并写入剪贴板", self.card)
        lbl_badge.setStyleSheet("color: #34c759; font-weight: bold; font-size: 13px;")
        
        btn_close = QPushButton("✕", self.card)
        btn_close.setFixedSize(20, 20)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                color: #888;
                background: transparent;
                border: none;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #fff;
                background: rgba(255,255,255,0.15);
                border-radius: 10px;
            }
        """)
        btn_close.clicked.connect(self.close_smoothly)

        header_layout.addWidget(lbl_badge)
        header_layout.addStretch()
        header_layout.addWidget(btn_close)
        card_layout.addLayout(header_layout)

        self.lbl_thumb = QLabel(self.card)
        self.lbl_thumb.setFixedHeight(110)
        self.lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_thumb.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_thumb.setStyleSheet("background: #111; border-radius: 6px; border: 1px solid #333;")
        
        scaled_thumb = self.pixmap.scaled(
            255, 110, 
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        self.lbl_thumb.setPixmap(scaled_thumb)
        card_layout.addWidget(self.lbl_thumb)

        lbl_tip = QLabel("点击卡片二次编辑 · (双击PrtScn直达画板) ✏️", self.card)
        lbl_tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_tip.setStyleSheet("color: #00b4d8; font-size: 11px; font-weight: 500;")
        card_layout.addWidget(lbl_tip)

        main_layout.addWidget(self.card)

        duration = CURRENT_CONFIG.get("toast_duration_ms", 3500)
        self.auto_close_timer = QTimer(self)
        self.auto_close_timer.setSingleShot(True)
        self.auto_close_timer.timeout.connect(self.close_smoothly)
        self.auto_close_timer.start(duration)

    def init_position_and_animation(self):
        cursor_pos = QCursor.pos()
        screen = QApplication.screenAt(cursor_pos) or QApplication.primaryScreen()
        screen_geo = screen.availableGeometry()
        
        x = screen_geo.right() - self.width() - 20
        y = screen_geo.bottom() - self.height() - 20
        self.move(x, y)

        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(180)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.start()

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
        self.anim_out = QPropertyAnimation(self, b"windowOpacity")
        self.anim_out.setDuration(200)
        self.anim_out.setStartValue(self.windowOpacity())
        self.anim_out.setEndValue(0.0)
        self.anim_out.finished.connect(self.close)
        self.anim_out.start()

# -------------------------------------------------------------
# 5. 现代化轻量二次编辑画板 (Full Annotation Suite)
# -------------------------------------------------------------
class AnnotationItem:
    def __init__(self, itype, color=QColor(255, 59, 48), width=3):
        self.type = itype
        self.color = color
        self.width = width
        self.rect = QRect()
        self.start_point = QPoint()
        self.end_point = QPoint()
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
        self.start_pos = QPoint()
        self.current_pos = QPoint()
        self.current_item = None
        
        self.crop_rect = QRect(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_tool(self, tool_name):
        self.current_tool = tool_name
        if tool_name == 'crop':
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif tool_name == 'text':
            self.setCursor(Qt.CursorShape.IBeamCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drawing = True
            self.start_pos = event.pos()
            self.current_pos = event.pos()

            if self.current_tool == 'crop':
                self.crop_rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool in ('rect', 'ellipse', 'mosaic'):
                self.current_item = AnnotationItem(self.current_tool, self.current_color, self.current_stroke)
                self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'arrow':
                self.current_item = AnnotationItem('arrow', self.current_color, self.current_stroke)
                self.current_item.start_point = self.start_pos
                self.current_item.end_point = self.current_pos
            elif self.current_tool == 'pen':
                self.current_item = AnnotationItem('pen', self.current_color, self.current_stroke)
                self.current_item.points = [self.start_pos]
                self.current_item.cached_path.moveTo(self.start_pos.x(), self.start_pos.y())
            elif self.current_tool == 'text':
                self.prompt_add_text(event.pos())
                self.drawing = False
            self.update()

    def mouseMoveEvent(self, event):
        if self.drawing:
            self.current_pos = event.pos()
            if self.current_tool == 'crop':
                self.crop_rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool in ('rect', 'ellipse', 'mosaic'):
                if self.current_item:
                    self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'arrow':
                if self.current_item:
                    self.current_item.start_point = self.start_pos
                    self.current_item.end_point = self.current_pos
            elif self.current_tool == 'pen':
                if self.current_item:
                    self.current_item.points.append(event.pos())
                    self.current_item.cached_path.lineTo(event.pos().x(), event.pos().y())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self.drawing = False
            self.current_pos = event.pos()

            if self.current_tool == 'crop':
                self.crop_rect = QRect(self.start_pos, self.current_pos).normalized()
                if self.crop_rect.width() < 10 or self.crop_rect.height() < 10:
                    self.crop_rect = QRect(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
            elif self.current_tool == 'mosaic' and self.current_item:
                bounded_rect = self.current_item.rect.intersected(self.original_pixmap.rect())
                if bounded_rect.width() > 4 and bounded_rect.height() > 4:
                    sub_img = self.original_pixmap.copy(bounded_rect)
                    scaled_down = sub_img.scaled(
                        max(1, sub_img.width() // 12),
                        max(1, sub_img.height() // 12),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation
                    )
                    self.current_item.rect = bounded_rect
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

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        painter.drawPixmap(0, 0, self.original_pixmap)

        for item in self.history:
            self.render_item(painter, item)

        if self.drawing and self.current_item:
            self.render_item(painter, self.current_item)

        if self.current_tool == 'crop' or (self.crop_rect.size() != self.original_pixmap.size()):
            overlay_color = QColor(0, 0, 0, 130)
            w, h = self.original_pixmap.width(), self.original_pixmap.height()
            cr = self.crop_rect
            painter.fillRect(0, 0, w, cr.top(), overlay_color)
            painter.fillRect(0, cr.bottom(), w, h - cr.bottom(), overlay_color)
            painter.fillRect(0, cr.top(), cr.left(), cr.height(), overlay_color)
            painter.fillRect(cr.right(), cr.top(), w - cr.right(), cr.height(), overlay_color)

            pen = QPen(QColor(0, 160, 255), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(cr)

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
                painter.drawPixmap(item.rect.topLeft(), item.mosaic_pixmap)
            else:
                painter.drawRect(item.rect)
        elif item.type == 'text':
            pos = item.points[0]
            font = QFont("Microsoft YaHei", 14, QFont.Weight.Bold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(item.text)
            th = fm.height()
            bg_rect = QRect(pos.x() - 4, pos.y() - fm.ascent() - 2, tw + 8, th + 4)
            painter.fillRect(bg_rect, QColor(0, 0, 0, 180))
            painter.setPen(QPen(item.color, 1))
            painter.drawRoundedRect(bg_rect, 3, 3)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(pos.x(), pos.y(), item.text)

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

        p_left = QPoint(
            int(p2.x() - arrow_size * math.cos(angle - math.pi / 6)),
            int(p2.y() - arrow_size * math.sin(angle - math.pi / 6))
        )
        p_right = QPoint(
            int(p2.x() - arrow_size * math.cos(angle + math.pi / 6)),
            int(p2.y() - arrow_size * math.sin(angle + math.pi / 6))
        )
        
        arrow_head = QPolygonF([QPoint(p2.x(), p2.y()), p_left, p_right])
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

        cr = self.crop_rect.intersected(QRect(0, 0, final_pixmap.width(), final_pixmap.height()))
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

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.active_toasts = []
        self.active_editors = []
        self.sig_capture_completed.connect(self.on_capture_completed)
        self.init_tray_icon()

    def init_tray_icon(self):
        self.tray = QSystemTrayIcon(create_app_icon(), self.app)
        self.tray.setToolTip("Win-Force-Screenshot (单击存盘+Toast / 双击直达画板)")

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
        self.act_swallow = QAction("🔲 独占按键接管 (吃掉原生按键)", menu)
        self.act_swallow.setCheckable(True)
        self.act_swallow.setChecked(CURRENT_CONFIG.get("exclusive_swallow_key", True))
        self.act_swallow.triggered.connect(self.toggle_swallow_mode)
        menu.addAction(self.act_swallow)

        # 双击直接打开画板切换
        self.act_double = QAction("⚡ 双击 PrtScn 直开全屏画板", menu)
        self.act_double.setCheckable(True)
        self.act_double.setChecked(CURRENT_CONFIG.get("enable_double_click_edit", True))
        self.act_double.triggered.connect(self.toggle_double_mode)
        menu.addAction(self.act_double)

        # 屏幕闪烁反馈
        self.act_flash = QAction("✨ 截屏屏幕微闪正反馈", menu)
        self.act_flash.setCheckable(True)
        self.act_flash.setChecked(CURRENT_CONFIG.get("enable_screen_flash", True))
        self.act_flash.triggered.connect(self.toggle_flash_mode)
        menu.addAction(self.act_flash)

        # 提示音切换
        self.act_sound = QAction("🔊 快门提示音", menu)
        self.act_sound.setCheckable(True)
        self.act_sound.setChecked(CURRENT_CONFIG.get("play_sound", True))
        self.act_sound.triggered.connect(self.toggle_sound_mode)
        menu.addAction(self.act_sound)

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

    def on_capture_completed(self, file_path, pil_img, direct_open_editor):
        # 屏幕微闪正反馈
        if CURRENT_CONFIG.get("enable_screen_flash", True):
            active_screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
            flash = ScreenFlashOverlay(active_screen)
            flash.show()

        if direct_open_editor:
            self.open_editor_ui(file_path, pil_img)
        else:
            self.show_toast_ui(file_path, pil_img)

    def show_toast_ui(self, file_path, pil_img):
        for t in list(self.active_toasts):
            try:
                t.close()
            except Exception:
                pass
        self.active_toasts.clear()

        toast = ToastPreviewWindow(file_path, pil_img)
        toast.request_edit.connect(self.open_editor_ui)
        toast.destroyed.connect(lambda: self.active_toasts.remove(toast) if toast in self.active_toasts else None)
        self.active_toasts.append(toast)
        toast.show()

    def open_editor_ui(self, file_path, pil_img):
        for t in list(self.active_toasts):
            try:
                t.close()
            except Exception:
                pass
        self.active_toasts.clear()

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

def trigger_capture(force_direct_editor=False):
    global last_capture_time
    with capture_lock:
        now = time.time()
        if not force_direct_editor and (now - last_capture_time < 0.25):
            return
        last_capture_time = now

    try:
        img = ImageGrab.grab(all_screens=True)
        copy_image_to_clipboard(img)
        
        timestamp_str = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        save_path = os.path.join(PICTURES_DIR, f"Screenshot_{timestamp_str}.png")
        img.save(save_path, "PNG")
        
        play_feedback_sound()
        log(f"📸 强制截屏成功! 尺寸: {img.size[0]}x{img.size[1]} | 直开画板: {force_direct_editor} | 保存至: {save_path}")
        
        if coordinator:
            coordinator.sig_capture_completed.emit(save_path, img, force_direct_editor)

    except Exception as e:
        log(f"❌ 截屏过程出错: {e}")

def handle_key_press_event():
    global last_press_time
    now = time.time()
    interval = now - last_press_time
    last_press_time = now

    is_double_click = False
    if CURRENT_CONFIG.get("enable_double_click_edit", True) and (0.05 < interval < 0.38):
        is_double_click = True
        log(f"⚡ 探测到双击 PrintScreen (间隔: {int(interval*1000)}ms)，直达全屏批注画板！")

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
                        # 默认独占拦截：直接返回 1 吃掉按键，彻底防止其他程序产生双触发；若用户关闭独占则放行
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
            log("⚠️ 看门狗探测到钩子未激活，正在重新挂载...")
            install_hook()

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

def main():
    global coordinator
    
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(create_app_icon())
    app.aboutToQuit.connect(uninstall_hook)

    coordinator = ScreenshotCoordinator(app)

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
