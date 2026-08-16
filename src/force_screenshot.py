# -*- coding: utf-8 -*-
"""
Force Screenshot & Instant Annotation Tool (PyQt6 Edition)
- 强制全局高优先级拦截 Print Screen 键 (VK_SNAPSHOT: 0x2C)
- 瞬间完成：全屏捕获 -> 写入剪贴板 -> 异步存盘 -> 提示音 (0 延迟)
- 右下角弹出半透明预览浮窗 (3.5秒自动淡出，不抢焦点)
- 点击浮窗即刻展开现代化轻量批注板 (裁剪、红框、椭圆、箭头、画笔、马赛克、文字、Ctrl+Z、Enter完成复制)
"""

import os
import sys
import io
import time
import math
import ctypes
from ctypes import wintypes
import threading
import winsound
from datetime import datetime
from PIL import Image, ImageGrab
import win32gui
import win32process
import win32clipboard

from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtCore import Qt, QPoint, QRect, QRectF, QSize, pyqtSignal, QObject, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPen, QColor, QBrush, QPixmap, QImage, QFont, QPainterPath, QCursor, QPolygonF
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QToolButton, QButtonGroup, QColorDialog, QLineEdit, QGraphicsDropShadowEffect
)

# 保存目录：优先读取用户环境变量，兼容任何 Windows 电脑
USER_PROFILE = os.environ.get('USERPROFILE', os.path.expanduser('~'))
PICTURES_DIR = os.path.join(USER_PROFILE, 'Pictures', 'Screenshots')
os.makedirs(PICTURES_DIR, exist_ok=True)
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'force_screenshot.log')

def log(msg):
    time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    formatted = f"[{time_str}] {msg}"
    print(formatted, flush=True)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(formatted + '\n')
    except Exception:
        pass

def pil_to_qpixmap(pil_image):
    """将 PIL 图像转换为 QPixmap"""
    if pil_image.mode == "RGB":
        r, g, b = pil_image.split()
        pil_image = Image.merge("RGB", (b, g, r))
        data = pil_image.tobytes("raw", "BGR")
        qimage = QImage(data, pil_image.size[0], pil_image.size[1], QImage.Format.Format_BGR888)
    elif pil_image.mode == "RGBA":
        r, g, b, a = pil_image.split()
        pil_image = Image.merge("RGBA", (b, g, r, a))
        data = pil_image.tobytes("raw", "BGRA")
        qimage = QImage(data, pil_image.size[0], pil_image.size[1], QImage.Format.Format_ARGB32)
    else:
        pil_image = pil_image.convert("RGBA")
        return pil_to_qpixmap(pil_image)
    return QPixmap.fromImage(qimage)

def qpixmap_to_pil(pixmap):
    """将 QPixmap 转换为 PIL 图像"""
    qimage = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = qimage.width(), qimage.height()
    ptr = qimage.bits()
    ptr.setsize(height * width * 4)
    arr = bytes(ptr)
    return Image.frombytes("RGBA", (width, height), arr)

def copy_image_to_clipboard(image):
    """将 PIL 图像写入 Windows 剪贴板 (CF_DIB 格式)"""
    output = io.BytesIO()
    image.convert('RGB').save(output, 'BMP')
    data = output.getvalue()[14:]  # 剥离 14 字节 BMP 文件头
    output.close()
    
    for _ in range(5):
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()
            return True
        except Exception:
            time.sleep(0.05)
    return False

# -------------------------------------------------------------
# 1. 现代化浮动预览 Toast 卡片 (macOS / iOS 风格)
# -------------------------------------------------------------
class ToastPreviewWindow(QWidget):
    request_edit = pyqtSignal(str, object)  # (file_path, pil_image)

    def __init__(self, file_path, pil_img, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.pil_img = pil_img
        self.pixmap = pil_to_qpixmap(pil_img)
        
        # 窗口标志：无边框 + 顶层悬浮 + 工具提示窗口(不抢焦点)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self.init_ui()
        self.init_position_and_animation()

    def init_ui(self):
        self.setFixedSize(290, 185)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # 外层卡片容器
        self.card = QWidget(self)
        self.card.setObjectName("card")
        self.card.setStyleSheet("""
            #card {
                background: rgba(26, 26, 30, 0.94);
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 12px;
            }
            #card:hover {
                border: 1px solid rgba(0, 150, 255, 0.7);
                background: rgba(32, 32, 38, 0.98);
            }
        """)
        
        # 阴影效果
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 4)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(6)

        # 头部标题行
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        lbl_badge = QLabel("📸 已截屏并复制", self.card)
        lbl_badge.setStyleSheet("color: #4cd964; font-weight: bold; font-size: 13px;")
        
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

        # 缩略图区域
        self.lbl_thumb = QLabel(self.card)
        self.lbl_thumb.setFixedHeight(105)
        self.lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_thumb.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_thumb.setStyleSheet("background: #111; border-radius: 6px; border: 1px solid #333;")
        
        scaled_thumb = self.pixmap.scaled(
            246, 105, 
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        self.lbl_thumb.setPixmap(scaled_thumb)
        card_layout.addWidget(self.lbl_thumb)

        # 底部提示文字
        lbl_tip = QLabel("点击卡片二次编辑 ✏️", self.card)
        lbl_tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_tip.setStyleSheet("color: #aaa; font-size: 11px;")
        card_layout.addWidget(lbl_tip)

        main_layout.addWidget(self.card)

        # 定时器：3.5 秒后自动淡出
        self.auto_close_timer = QTimer(self)
        self.auto_close_timer.setSingleShot(True)
        self.auto_close_timer.timeout.connect(self.close_smoothly)
        self.auto_close_timer.start(3500)

    def init_position_and_animation(self):
        # 放置在主显示器右下角 (避开任务栏)
        screen = QApplication.primaryScreen().availableGeometry()
        x = screen.right() - self.width() - 16
        y = screen.bottom() - self.height() - 16
        self.move(x, y)

        # 入场淡入
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(220)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.start()

    def enterEvent(self, event):
        # 鼠标进入时暂停倒计时
        self.auto_close_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        # 鼠标离开后 2 秒淡出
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
        self.anim_out.setDuration(250)
        self.anim_out.setStartValue(self.windowOpacity())
        self.anim_out.setEndValue(0.0)
        self.anim_out.finished.connect(self.close)
        self.anim_out.start()


# -------------------------------------------------------------
# 2. 现代化轻量二次编辑画板 (Full Annotation Suite)
# -------------------------------------------------------------
class AnnotationItem:
    def __init__(self, itype, color=QColor(255, 59, 48), width=3):
        self.type = itype  # 'rect', 'ellipse', 'arrow', 'pen', 'mosaic', 'text'
        self.color = color
        self.width = width
        self.points = []
        self.text = ""
        self.rect = QRect()
        self.mosaic_pixmap = None

class EditorCanvas(QWidget):
    def __init__(self, pil_img, file_path, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.file_path = file_path
        self.original_pixmap = pil_to_qpixmap(pil_img)
        self.current_pixmap = self.original_pixmap.copy()
        
        self.current_tool = 'rect'  # 'crop', 'rect', 'ellipse', 'arrow', 'pen', 'mosaic', 'text'
        self.current_color = QColor(255, 59, 48)  # 默认亮红
        self.current_stroke = 3
        
        self.history = []  # 撤销栈
        self.drawing = False
        self.start_pos = QPoint()
        self.current_pos = QPoint()
        self.current_item = None
        
        # 裁剪相关
        self.crop_rect = QRect(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
        self.is_cropping = False
        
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
            elif self.current_tool in ('rect', 'ellipse', 'arrow', 'mosaic'):
                self.current_item = AnnotationItem(self.current_tool, self.current_color, self.current_stroke)
                self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'pen':
                self.current_item = AnnotationItem('pen', self.current_color, self.current_stroke)
                self.current_item.points = [self.start_pos]
            elif self.current_tool == 'text':
                self.prompt_add_text(event.pos())
                self.drawing = False
            self.update()

    def mouseMoveEvent(self, event):
        if self.drawing:
            self.current_pos = event.pos()
            if self.current_tool == 'crop':
                self.crop_rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool in ('rect', 'ellipse', 'arrow', 'mosaic'):
                if self.current_item:
                    self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
            elif self.current_tool == 'pen':
                if self.current_item:
                    self.current_item.points.append(event.pos())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self.drawing = False
            self.current_pos = event.pos()

            if self.current_tool == 'crop':
                self.crop_rect = QRect(self.start_pos, self.current_pos).normalized()
                if self.crop_rect.width() < 10 or self.crop_rect.height() < 10:
                    self.crop_rect = QRect(0, 0, self.original_pixmap.width(), self.original_pixmap.height())
            elif self.current_tool == 'mosaic':
                if self.current_item:
                    self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
                    if self.current_item.rect.width() > 4 and self.current_item.rect.height() > 4:
                        # 制作像素马赛克块
                        sub_img = self.original_pixmap.copy(self.current_item.rect)
                        scaled_down = sub_img.scaled(
                            max(1, sub_img.width() // 12),
                            max(1, sub_img.height() // 12),
                            Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.FastTransformation
                        )
                        self.current_item.mosaic_pixmap = scaled_down.scaled(
                            sub_img.size(),
                            Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.FastTransformation
                        )
                        self.history.append(self.current_item)
            elif self.current_item:
                if self.current_tool in ('rect', 'ellipse', 'arrow'):
                    self.current_item.rect = QRect(self.start_pos, self.current_pos).normalized()
                    if self.current_item.rect.width() > 2 or self.current_item.rect.height() > 2:
                        self.history.append(self.current_item)
                elif self.current_tool == 'pen':
                    if len(self.current_item.points) > 1:
                        self.history.append(self.current_item)
            self.current_item = None
            self.update()

    def prompt_add_text(self, pos):
        text_input, ok = QtWidgets.QInputDialog.getText(
            self, "添加文字批注", "请输入批注文字内容:", 
            QLineEdit.EchoMode.Normal, ""
        )
        if ok and text_input.strip():
            item = AnnotationItem('text', self.current_color, self.current_stroke)
            item.text = text_input.strip()
            item.points = [pos]
            self.history.append(item)
            self.update()

    def undo(self):
        if self.history:
            self.history.pop()
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 1. 绘制底层原图
        painter.drawPixmap(0, 0, self.original_pixmap)

        # 2. 绘制历史批注
        for item in self.history:
            self.render_item(painter, item)

        # 3. 绘制当前正在拖拽的临时图元
        if self.drawing and self.current_item:
            self.render_item(painter, self.current_item)

        # 4. 如果是裁剪模式，绘制暗色遮罩和裁剪框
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
            self.draw_arrow(painter, item.rect.topLeft(), item.rect.bottomRight(), item.width, item.color)
        elif item.type == 'pen':
            if len(item.points) > 1:
                path = QPainterPath()
                path.moveTo(item.points[0].x(), item.points[0].y())
                for pt in item.points[1:]:
                    path.lineTo(pt.x(), pt.y())
                painter.drawPath(path)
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
            bg_rect = QRect(pos.x() - 4, pos.y() - th + 2, tw + 10, th + 6)
            
            painter.fillRect(bg_rect, QColor(0, 0, 0, 180))
            painter.setPen(QPen(item.color, 1))
            painter.drawRoundedRect(bg_rect, 3, 3)
            
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(pos.x() + 2, pos.y(), item.text)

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
        """渲染合并所有图层并应用裁剪"""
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
    def __init__(self, file_path, pil_img):
        super().__init__()
        self.file_path = file_path
        self.pil_img = pil_img
        
        self.setWindowTitle("即时批注与编辑 - Force Screenshot")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        self.init_ui()

    def init_ui(self):
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.canvas = EditorCanvas(self.pil_img, self.file_path, self)
        main_layout.addWidget(self.canvas)

        self.toolbar = QWidget(self)
        self.toolbar.setStyleSheet("""
            QWidget#toolbar {
                background: rgba(24, 24, 28, 0.95);
                border: 1px solid rgba(255, 255, 255, 0.2);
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
            (QColor(255, 59, 48), "#ff3b30"),   # 亮红
            (QColor(255, 204, 0), "#ffcc00"),  # 亮黄
            (QColor(52, 199, 89), "#34c759"),   # 亮绿
            (QColor(0, 122, 255), "#007aff"),   # 亮蓝
            (QColor(255, 255, 255), "#ffffff")  # 纯白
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
        tb_x = (screen.width() - self.toolbar.width()) // 2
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
            try:
                winsound.Beep(1400, 80)
            except Exception:
                pass
            log(f"✏️ 批注完成！已重新存入剪贴板与磁盘: {self.file_path}")
        except Exception as e:
            log(f"❌ 保存批注图片失败: {e}")
        self.close()


# -------------------------------------------------------------
# 3. 全局守护调度与 Windows 键盘钩子
# -------------------------------------------------------------
class ScreenshotCoordinator(QObject):
    sig_capture_completed = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self.active_toasts = []
        self.active_editors = []
        self.sig_capture_completed.connect(self.show_toast_ui)

    def show_toast_ui(self, file_path, pil_img):
        for t in self.active_toasts:
            try:
                t.close()
            except Exception:
                pass
        self.active_toasts.clear()

        toast = ToastPreviewWindow(file_path, pil_img)
        toast.request_edit.connect(self.open_editor_ui)
        self.active_toasts.append(toast)
        toast.show()

    def open_editor_ui(self, file_path, pil_img):
        editor = EditorWindow(file_path, pil_img)
        self.active_editors.append(editor)
        editor.showFullScreen()


coordinator = None
last_capture_time = 0
capture_lock = threading.Lock()

def do_capture():
    global last_capture_time
    with capture_lock:
        now = time.time()
        if now - last_capture_time < 0.4:
            return
        last_capture_time = now

    try:
        img = ImageGrab.grab(all_screens=True)
        copy_image_to_clipboard(img)
        
        timestamp_str = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        save_path = os.path.join(PICTURES_DIR, f"Screenshot_{timestamp_str}.png")
        img.save(save_path, "PNG")
        
        try:
            winsound.Beep(1200, 60)
        except Exception:
            pass
            
        log(f"📸 强制截屏成功! 尺寸: {img.size[0]}x{img.size[1]} | 保存至: {save_path}")
        
        if coordinator:
            coordinator.sig_capture_completed.emit(save_path, img)

    except Exception as e:
        log(f"❌ 截屏过程出错: {e}")

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
VK_SNAPSHOT = 0x2C

class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else wintypes.DWORD)
    ]

HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, ctypes.POINTER(KBDLLHOOKSTRUCT))
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

hook_proc_ref = None
hook_handle = None

def low_level_keyboard_proc(nCode, wParam, lParam):
    try:
        if nCode >= 0 and lParam:
            kb_struct = lParam.contents
            if kb_struct.vkCode == VK_SNAPSHOT:
                if wParam in (WM_KEYDOWN, WM_SYSKEYDOWN, WM_KEYUP, WM_SYSKEYUP):
                    threading.Thread(target=do_capture, daemon=True).start()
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
    log("✅ 键盘全局底层钩子挂载成功，已就绪！")
    return True

def main():
    global coordinator
    
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    coordinator = ScreenshotCoordinator()

    if not install_hook():
        sys.exit(1)

    log("🚀 强制截屏 + 悬浮预览与批注工作台服务已全面启动！")
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
