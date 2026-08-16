# -*- coding: utf-8 -*-
"""
Generate High-Quality Bilingual Visual Tutorial Assets for README.md
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
os.makedirs(ASSETS_DIR, exist_ok=True)

FONT_PATH = "/mnt/c/Windows/Fonts/msyh.ttc" if os.path.exists("/mnt/c/Windows/Fonts/msyh.ttc") else "C:/Windows/Fonts/msyh.ttc"

def get_font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_PATH, size, index=1 if bold else 0)
    except Exception:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            return ImageFont.load_default()

def draw_rounded_rect(draw, bbox, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(bbox, radius=radius, fill=fill, outline=outline, width=width)

# -------------------------------------------------------------
# 1. Hero Banner (assets/hero_banner.png) - 1200 x 480
# -------------------------------------------------------------
def generate_hero_banner():
    width, height = 1200, 480
    img = Image.new("RGBA", (width, height), (18, 20, 26, 255))
    draw = ImageDraw.Draw(img)

    # 渐变背景光晕
    for r in range(350, 0, -5):
        alpha = int(35 * (1 - r / 350))
        draw.ellipse([width - 300 - r, 80 - r, width - 300 + r, 80 + r], fill=(0, 122, 255, alpha))
        draw.ellipse([150 - r, 380 - r, 150 + r, 380 + r], fill=(52, 199, 89, alpha // 2))

    # Logo 卡片
    draw_rounded_rect(draw, [60, 50, 140, 130], 20, fill=(0, 122, 255, 255))
    # 相机图标
    draw.rounded_rectangle([78, 76, 122, 110], radius=8, fill=(255, 255, 255, 255))
    draw.ellipse([90, 83, 110, 103], fill=(0, 122, 255, 255))
    draw.ellipse([95, 88, 105, 98], fill=(255, 255, 255, 255))
    draw.rounded_rectangle([88, 68, 102, 76], radius=3, fill=(0, 95, 200, 255))

    # 主标题与副标题
    f_title = get_font(38, bold=True)
    f_sub = get_font(20, bold=False)
    f_desc = get_font(15, bold=False)
    f_tag = get_font(13, bold=True)

    draw.text((160, 52), "Win-Force-Screenshot", font=f_title, fill=(255, 255, 255, 255))
    draw.text((160, 102), "Universal Global Screenshot & Instant Markup Suite (Win & Linux)", font=f_sub, fill=(0, 160, 255, 255))
    draw.text((60, 155), "专治管理员/游戏/驱动窗口按键失效 · 0延迟剪贴板直通 · macOS级3.5s悬浮就地批注 · 绿色单文件免配环境", font=f_desc, fill=(180, 190, 205, 255))

    # 4 大特性卡片
    cards = [
        ("⚡ 100% 权限穿透 (UIPI Bypass)", "无视 Zadig / 任务管理器 / 游戏", (0, 122, 255)),
        ("📸 0 延迟极速直通 (Instant CF_DIB)", "按下即存剪贴板 + 自动原图归档", (52, 199, 89)),
        ("✏️ macOS 级即时批注 (Markup)", "裁剪 / 360°箭头 / 马赛克 / 文字", (255, 149, 0)),
        ("📦 绿色免装 Python (Zero-Dep)", "单文件 EXE 双击即用 · Linux 原生", (175, 82, 222))
    ]

    card_w = 260
    card_h = 100
    gap = 20
    start_x = 60
    start_y = 200

    for i, (title, sub, color) in enumerate(cards):
        x1 = start_x + i * (card_w + gap)
        y1 = start_y
        x2 = x1 + card_w
        y2 = y1 + card_h

        # 卡片底色
        draw_rounded_rect(draw, [x1, y1, x2, y2], 12, fill=(28, 32, 42, 230), outline=(50, 58, 75, 255), width=1)
        # 顶部彩色细线
        draw.rounded_rectangle([x1 + 12, y1 + 1, x1 + 60, y1 + 3], radius=2, fill=color)
        draw.text((x1 + 14, y1 + 18), title, font=get_font(13, bold=True), fill=(255, 255, 255, 255))
        draw.text((x1 + 14, y1 + 45), sub, font=get_font(11, bold=False), fill=(150, 160, 180, 255))

    # 底部平台标签
    badges = ["Windows 10 / 11 Ready", "Linux X11 & Wayland", "Native 64-bit Hook", "Single Portable .EXE"]
    bx = 60
    for b in badges:
        bw = len(b) * 8 + 24
        draw_rounded_rect(draw, [bx, 325, bx + bw, 355], 6, fill=(35, 40, 52, 255), outline=(60, 70, 90, 255))
        draw.text((bx + 12, 332), b, font=f_tag, fill=(0, 190, 255, 255))
        bx += bw + 15

    out_path = os.path.join(ASSETS_DIR, "hero_banner.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 2. Interactive Workflow (assets/workflow_demo.png) - 1200 x 560
# -------------------------------------------------------------
def generate_workflow_demo():
    width, height = 1200, 560
    img = Image.new("RGBA", (width, height), (22, 24, 32, 255))
    draw = ImageDraw.Draw(img)

    f_head = get_font(24, bold=True)
    f_sub = get_font(14, bold=False)
    f_step_title = get_font(16, bold=True)
    f_body = get_font(12, bold=False)

    draw.text((60, 35), "⚡ 4-Step Intuitive Workflow (极简交互流程)", font=f_head, fill=(255, 255, 255, 255))
    draw.text((60, 72), "按下 Print Screen 键瞬间直通，智能浮窗自由掌控，随心二次编辑", font=f_sub, fill=(150, 165, 190, 255))

    steps = [
        ("Step 1", "按下 Print Screen", "Press [Print Screen] Key", "无视任何高权限前台窗口\n(Zadig/任务管理器/游戏)\n100% 必定捕获", (0, 122, 255)),
        ("Step 2", "0延迟复制与存盘", "Instant Copy & Save (<30ms)", "自动写入 CF_DIB 剪贴板\n随时可 Ctrl+V 粘贴\n高清原图自动归档", (52, 199, 89)),
        ("Step 3", "右下角悬浮预览卡片", "macOS-Style Toast (3.5s)", "半透明磨砂卡片滑出\nWS_EX_NOACTIVATE 不抢焦点\n不打扰游戏打字，自动淡出", (255, 149, 0)),
        ("Step 4", "点击展开二次批注", "Instant Full Markup Suite", "就地展开画板：\n裁剪 / 360°箭头 / 矩形\n马赛克 / 文字 / Enter重复制", (175, 82, 222))
    ]

    sw = 250
    sh = 360
    start_x = 60
    start_y = 120
    gap = 35

    for i, (tag, t_cn, t_en, desc, color) in enumerate(steps):
        x1 = start_x + i * (sw + gap)
        y1 = start_y
        x2 = x1 + sw
        y2 = y1 + sh

        # 卡片框
        draw_rounded_rect(draw, [x1, y1, x2, y2], 14, fill=(28, 33, 44, 255), outline=(50, 60, 80, 255), width=1)

        # 头部步骤胶囊
        draw_rounded_rect(draw, [x1 + 16, y1 + 16, x1 + 80, y1 + 40], 12, fill=color)
        draw.text((x1 + 24, y1 + 20), tag, font=get_font(12, bold=True), fill=(255, 255, 255, 255))

        # 标题
        draw.text((x1 + 16, y1 + 55), t_cn, font=f_step_title, fill=(255, 255, 255, 255))
        draw.text((x1 + 16, y1 + 80), t_en, font=get_font(11, bold=False), fill=(0, 160, 255, 255))

        # 中部视觉示意小容器
        draw_rounded_rect(draw, [x1 + 16, y1 + 110, x2 - 16, y1 + 230], 8, fill=(18, 21, 28, 255), outline=(40, 48, 65, 255))
        
        # 在视觉框中绘制示意简图
        if i == 0:
            # 键盘键帽示意
            draw_rounded_rect(draw, [x1 + 45, y1 + 135, x2 - 45, y1 + 205], 10, fill=(35, 42, 58, 255), outline=(0, 122, 255, 255), width=2)
            draw.text((x1 + 58, y1 + 155), "PrtScn", font=get_font(18, bold=True), fill=(255, 255, 255, 255))
        elif i == 1:
            # 剪贴板图标示意
            draw_rounded_rect(draw, [x1 + 65, y1 + 130, x2 - 65, y1 + 210], 6, fill=(30, 45, 40, 255), outline=(52, 199, 89, 255), width=2)
            draw.text((x1 + 80, y1 + 158), "Ctrl + V", font=get_font(15, bold=True), fill=(52, 199, 89, 255))
        elif i == 2:
            # Toast 预览卡片示意
            draw_rounded_rect(draw, [x1 + 35, y1 + 130, x2 - 35, y1 + 210], 8, fill=(35, 38, 48, 255), outline=(255, 149, 0, 255), width=1)
            draw.rounded_rectangle([x1 + 45, y1 + 140, x2 - 45, y1 + 185], radius=4, fill=(20, 20, 25, 255))
            draw.text((x1 + 48, y1 + 192), "📸 点击编辑 ✏️", font=get_font(10, bold=False), fill=(255, 180, 50, 255))
        elif i == 3:
            # 工具条示意
            draw_rounded_rect(draw, [x1 + 26, y1 + 145, x2 - 26, y1 + 195], 6, fill=(40, 30, 50, 255), outline=(175, 82, 222, 255), width=1)
            draw.text((x1 + 36, y1 + 160), "✂️ 🔲 ➡️ ✏️ 🔤 ✔️", font=get_font(12, bold=False), fill=(255, 255, 255, 255))

        # 详细描述
        draw.text((x1 + 16, y1 + 250), desc, font=f_body, fill=(170, 180, 200, 255), spacing=6)

        # 连接箭头 (在两张卡片之间)
        if i < 3:
            ax = x2 + 10
            ay = y1 + sh // 2
            draw.line([(ax, ay), (ax + 15, ay)], fill=(80, 95, 125, 255), width=2)
            draw.polygon([(ax + 15, ay - 4), (ax + 15, ay + 4), (ax + 20, ay)], fill=(80, 95, 125, 255))

    out_path = os.path.join(ASSETS_DIR, "workflow_demo.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 3. UIPI Bypass Comparison (assets/uipi_comparison.png) - 1200 x 480
# -------------------------------------------------------------
def generate_uipi_comparison():
    width, height = 1200, 480
    img = Image.new("RGBA", (width, height), (20, 22, 30, 255))
    draw = ImageDraw.Draw(img)

    f_head = get_font(24, bold=True)
    f_sub = get_font(14, bold=False)

    draw.text((60, 35), "🛡️ UIPI Privilege Isolation Barrier vs Win-Force-Screenshot", font=f_head, fill=(255, 255, 255, 255))
    draw.text((60, 72), "为什么传统截图软件在 Zadig / 刷机工具 / 全屏游戏中会失灵，我们如何彻底解决？", font=f_sub, fill=(150, 165, 190, 255))

    # 左边：传统截图软件 (失败)
    w_half = 510
    h_box = 300
    y_box = 120

    # 传统卡片
    draw_rounded_rect(draw, [60, y_box, 60 + w_half, y_box + h_box], 14, fill=(32, 24, 28, 255), outline=(180, 50, 60, 255), width=2)
    draw_rounded_rect(draw, [80, y_box + 20, 260, y_box + 50], 10, fill=(200, 40, 50, 255))
    draw.text((95, y_box + 26), "❌ 传统截图软件 (Snipaste / 系统原生)", font=get_font(12, bold=True), fill=(255, 255, 255, 255))

    draw.text((80, y_box + 70), "• 运行权限：标准普通用户权限 (Medium Integrity Level)", font=get_font(13, bold=False), fill=(220, 200, 200, 255))
    draw.text((80, y_box + 105), "• 遭遇场景：Zadig / 任务管理器 / 游戏 (High Integrity Level)", font=get_font(13, bold=False), fill=(220, 200, 200, 255))
    draw.text((80, y_box + 140), "• 系统内核响应：Windows UIPI 强制丢弃跨特权按键钩子！", font=get_font(13, bold=True), fill=(255, 100, 100, 255))
    draw.text((80, y_box + 185), "💥 最终结果：按下 PrintScreen 毫无反应，按键直接被吞掉！", font=get_font(13, bold=True), fill=(255, 70, 70, 255))
    draw.text((80, y_box + 230), "必须手动最小化高权限窗口才能截图，体验极度割裂。", font=get_font(12, bold=False), fill=(160, 140, 140, 255))

    # 右边：Win-Force-Screenshot (成功)
    rx = 60 + w_half + 60
    draw_rounded_rect(draw, [rx, y_box, rx + w_half, y_box + h_box], 14, fill=(22, 34, 30, 255), outline=(40, 180, 100, 255), width=2)
    draw_rounded_rect(draw, [rx + 20, y_box + 20, rx + 240, y_box + 50], 10, fill=(40, 160, 80, 255))
    draw.text((rx + 35, y_box + 26), "✅ Win-Force-Screenshot (本项目)", font=get_font(12, bold=True), fill=(255, 255, 255, 255))

    draw.text((rx + 20, y_box + 70), "• 运行权限：计划任务最高管理员特权 (Highest Available)", font=get_font(13, bold=False), fill=(200, 240, 220, 255))
    draw.text((rx + 20, y_box + 105), "• 拦截架构：64-bit 原生 WH_KEYBOARD_LL 底层消息链", font=get_font(13, bold=False), fill=(200, 240, 220, 255))
    draw.text((rx + 20, y_box + 140), "• 系统内核响应：同等/更高特权级，彻底击穿 UIPI 阻隔！", font=get_font(13, bold=True), fill=(80, 240, 140, 255))
    draw.text((rx + 20, y_box + 185), "🚀 最终结果：无论前台是什么程序，100% 必定强制响应！", font=get_font(13, bold=True), fill=(50, 255, 120, 255))
    draw.text((rx + 20, y_box + 230), "多屏幕自动合成 + CF_DIB 安全写入 + 3.5s 智能卡片就地批注。", font=get_font(12, bold=False), fill=(140, 180, 160, 255))

    out_path = os.path.join(ASSETS_DIR, "uipi_comparison.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 4. Markup Toolbar Guide (assets/markup_toolbar_guide.png) - 1200 x 480
# -------------------------------------------------------------
def generate_markup_guide():
    width, height = 1200, 480
    img = Image.new("RGBA", (width, height), (22, 25, 34, 255))
    draw = ImageDraw.Draw(img)

    f_head = get_font(24, bold=True)
    f_sub = get_font(14, bold=False)

    draw.text((60, 35), "🎨 Full Instant Markup & Annotation Suite (快速批注工具一览)", font=f_head, fill=(255, 255, 255, 255))
    draw.text((60, 72), "点击右下角浮窗秒级唤起全屏画板，支持 8 种高频生产力标注工具与快捷键", font=f_sub, fill=(150, 165, 190, 255))

    # 浮动工具栏可视化渲染
    tb_w = 950
    tb_h = 60
    tb_x = (width - tb_w) // 2
    tb_y = 120

    draw_rounded_rect(draw, [tb_x, tb_y, tb_x + tb_w, tb_y + tb_h], 14, fill=(16, 18, 24, 255), outline=(0, 122, 255, 200), width=2)

    tools_btn = ["矩形 🔲", "椭圆 ⭕", "箭头 ➡️", "画笔 ✏️", "马赛克 🔲", "文字 🔤", "裁剪 ✂️"]
    tx = tb_x + 15
    for t in tools_btn:
        bw = len(t) * 9 + 26
        is_active = "箭头" in t
        fill_color = (0, 122, 255, 255) if is_active else (35, 40, 52, 255)
        draw_rounded_rect(draw, [tx, tb_y + 12, tx + bw, tb_y + 48], 6, fill=fill_color)
        draw.text((tx + 12, tb_y + 20), t, font=get_font(12, bold=True), fill=(255, 255, 255, 255))
        tx += bw + 10

    # 调色板球
    colors = [(255, 59, 48), (255, 204, 0), (52, 199, 89), (0, 122, 255), (255, 255, 255)]
    tx += 10
    for c in colors:
        draw.ellipse([tx, tb_y + 20, tx + 20, tb_y + 40], fill=c, outline=(80, 80, 90, 255), width=2)
        tx += 28

    # 撤销与完成
    tx += 10
    draw_rounded_rect(draw, [tx, tb_y + 12, tx + 65, tb_y + 48], 6, fill=(50, 55, 70, 255))
    draw.text((tx + 10, tb_y + 20), "撤销 ↩️", font=get_font(11, bold=True), fill=(255, 255, 255, 255))
    tx += 75

    draw_rounded_rect(draw, [tx, tb_y + 12, tx + 135, tb_y + 48], 6, fill=(52, 199, 89, 255))
    draw.text((tx + 12, tb_y + 20), "完成并复制 (Enter) ✔️", font=get_font(11, bold=True), fill=(255, 255, 255, 255))

    # 工具特性说明表格
    tool_cards = [
        ("✂️ 自由裁剪 (Crop)", "拖拽选区裁剪任意感兴趣区域\n周边自动呈现电影级暗化遮罩"),
        ("➡️ 360° 全向箭头 (Arrow)", "修复了传统对角线失真\n起点指向终点，精准指示关键步骤"),
        ("🔲 隐私马赛克 (Mosaic)", "一键框选敏感密码与隐私数据\n智能像素化模糊，安全分享无忧"),
        ("🔤 气泡文字 (Text)", "点击画板即刻输入文字\n自动包裹高对比度半透明气泡底衬"),
        ("✏️ 画笔 Path 缓存加速", "高性能贝塞尔曲线缓存\n高刷游戏鼠标快速涂鸦 0 掉帧"),
        ("⚡ 快捷键闭环", "Ctrl+Z 随时撤销 / Esc 退出\nEnter 重新写入剪贴板并覆盖保存")
    ]

    col_w = 340
    col_h = 90
    for i, (title, desc) in enumerate(tool_cards):
        col = i % 3
        row = i // 3
        cx1 = 60 + col * (col_w + 50)
        cy1 = 210 + row * (col_h + 30)
        cx2 = cx1 + col_w
        cy2 = cy1 + col_h

        draw_rounded_rect(draw, [cx1, cy1, cx2, cy2], 10, fill=(28, 33, 44, 255), outline=(45, 55, 75, 255))
        draw.text((cx1 + 14, cy1 + 14), title, font=get_font(13, bold=True), fill=(0, 180, 255, 255))
        draw.text((cx1 + 14, cy1 + 40), desc, font=get_font(11, bold=False), fill=(160, 175, 195, 255), spacing=4)

    out_path = os.path.join(ASSETS_DIR, "markup_toolbar_guide.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

if __name__ == "__main__":
    generate_hero_banner()
    generate_workflow_demo()
    generate_uipi_comparison()
    generate_markup_guide()
