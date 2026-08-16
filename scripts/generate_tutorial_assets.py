# -*- coding: utf-8 -*-
"""
Generate High-Quality Bilingual Visual Tutorial Assets for README.md (v2 - High Contrast)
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
# 1. Hero Banner (assets/hero_banner.png) - 1200 x 420 (Solid Dark Canvas)
# -------------------------------------------------------------
def generate_hero_banner():
    width, height = 1200, 420
    # 纯黑灰底色 + 外边框，确保在 GitHub 浅色/深色主题下均完美融合
    img = Image.new("RGB", (width, height), (13, 16, 23))
    draw = ImageDraw.Draw(img)

    # 绘制外边框
    draw_rounded_rect(draw, [2, 2, width - 3, height - 3], 16, fill=(16, 20, 29), outline=(48, 54, 66), width=2)

    # 渐变蓝色氛围微光
    for r in range(260, 0, -6):
        alpha = int(25 * (1 - r / 260))
        # Pillow RGB direct blend
        pass

    # Logo 卡片
    draw_rounded_rect(draw, [50, 42, 130, 122], 18, fill=(0, 122, 255))
    # 相机外形
    draw_rounded_rect(draw, [66, 68, 114, 102], 6, fill=(255, 255, 255))
    draw.ellipse([78, 74, 102, 98], fill=(0, 122, 255))
    draw.ellipse([83, 79, 97, 93], fill=(255, 255, 255))
    draw_rounded_rect(draw, [76, 60, 90, 68], 3, fill=(0, 95, 210))

    # 主标题与副标题
    f_title = get_font(36, bold=True)
    f_sub = get_font(18, bold=True)
    f_desc = get_font(14, bold=False)
    f_tag = get_font(12, bold=True)

    draw.text((150, 44), "Win-Force-Screenshot", font=f_title, fill=(255, 255, 255))
    draw.text((150, 92), "Universal Global Screenshot & Instant Markup Suite (Windows & Linux)", font=f_sub, fill=(88, 166, 255))
    draw.text((50, 142), "⚡ 专治管理员/驱动/游戏窗口按键失灵顽疾 · 0 延迟剪贴板直通 · macOS 级 3.5s 智能悬浮就地批注 · 绿色单文件免配环境", font=f_desc, fill=(201, 209, 217))

    # 4 大特性卡片
    cards = [
        ("⚡ 100% 权限穿透 (UIPI Bypass)", "无视 Zadig / 任务管理器 / 游戏", (56, 139, 253)),
        ("📸 0 延迟极速直通 (Instant CF_DIB)", "按下即存剪贴板 + 自动原图归档", (63, 185, 80)),
        ("✏️ macOS 级即时批注 (Markup)", "裁剪 / 360°全向箭头 / 马赛克 / 文字", (210, 153, 34)),
        ("📦 绿色免装 Python (Zero-Dep)", "单文件 EXE 双击即用 · Linux 原生", (187, 128, 255))
    ]

    card_w = 260
    card_h = 95
    gap = 20
    start_x = 50
    start_y = 185

    for i, (title, sub, color) in enumerate(cards):
        x1 = start_x + i * (card_w + gap)
        y1 = start_y
        x2 = x1 + card_w
        y2 = y1 + card_h

        draw_rounded_rect(draw, [x1, y1, x2, y2], 10, fill=(22, 27, 34), outline=(48, 54, 66), width=1)
        draw.rounded_rectangle([x1 + 12, y1 + 1, x1 + 50, y1 + 3], radius=2, fill=color)
        draw.text((x1 + 14, y1 + 16), title, font=get_font(13, bold=True), fill=(240, 246, 252))
        draw.text((x1 + 14, y1 + 45), sub, font=get_font(11, bold=False), fill=(139, 148, 158))

    # 底部平台标签
    badges = ["Windows 10 / 11 Ready", "Linux X11 & Wayland", "Native 64-bit Hook", "Single Portable .EXE (54MB)"]
    bx = 50
    for b in badges:
        bw = len(b) * 8 + 24
        draw_rounded_rect(draw, [bx, 310, bx + bw, 342], 6, fill=(33, 38, 45), outline=(56, 139, 253))
        draw.text((bx + 12, 318), b, font=f_tag, fill=(88, 166, 255))
        bx += bw + 15

    out_path = os.path.join(ASSETS_DIR, "hero_banner.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 2. Interactive Workflow (assets/workflow_demo.png) - 1200 x 520
# -------------------------------------------------------------
def generate_workflow_demo():
    width, height = 1200, 520
    img = Image.new("RGB", (width, height), (13, 16, 23))
    draw = ImageDraw.Draw(img)
    draw_rounded_rect(draw, [2, 2, width - 3, height - 3], 16, fill=(16, 20, 29), outline=(48, 54, 66), width=2)

    f_head = get_font(22, bold=True)
    f_sub = get_font(13, bold=False)
    f_step_title = get_font(15, bold=True)
    f_body = get_font(12, bold=False)

    draw.text((50, 30), "⚡ 4-Step Intuitive Workflow (极简交互流程)", font=f_head, fill=(240, 246, 252))
    draw.text((50, 65), "按下 Print Screen 键瞬间直通剪贴板，右下角智能浮窗自由掌控，随心二次编辑", font=f_sub, fill=(139, 148, 158))

    steps = [
        ("Step 1", "按下 Print Screen", "Press [Print Screen] Key", "无视任何高权限前台窗口\n(Zadig/任务管理器/游戏)\n100% 必定捕获", (56, 139, 253)),
        ("Step 2", "0延迟复制与存盘", "Instant Copy & Save (<30ms)", "自动写入 CF_DIB 剪贴板\n随时可 Ctrl+V 粘贴\n高清原图自动归档", (63, 185, 80)),
        ("Step 3", "右下角悬浮预览卡片", "macOS-Style Toast (3.5s)", "半透明磨砂卡片滑出\nWS_EX_NOACTIVATE 不抢焦点\n不打扰游戏打字，自动淡出", (210, 153, 34)),
        ("Step 4", "点击展开二次批注", "Instant Full Markup Suite", "就地展开画板：\n裁剪 / 360°箭头 / 矩形\n马赛克 / 文字 / Enter重复制", (187, 128, 255))
    ]

    sw = 250
    sh = 330
    start_x = 50
    start_y = 105
    gap = 35

    for i, (tag, t_cn, t_en, desc, color) in enumerate(steps):
        x1 = start_x + i * (sw + gap)
        y1 = start_y
        x2 = x1 + sw
        y2 = y1 + sh

        draw_rounded_rect(draw, [x1, y1, x2, y2], 12, fill=(22, 27, 34), outline=(48, 54, 66), width=1)
        draw_rounded_rect(draw, [x1 + 14, y1 + 14, x1 + 75, y1 + 36], 10, fill=color)
        draw.text((x1 + 22, y1 + 17), tag, font=get_font(11, bold=True), fill=(255, 255, 255))

        draw.text((x1 + 14, y1 + 48), t_cn, font=f_step_title, fill=(240, 246, 252))
        draw.text((x1 + 14, y1 + 72), t_en, font=get_font(11, bold=False), fill=(88, 166, 255))

        draw_rounded_rect(draw, [x1 + 14, y1 + 98, x2 - 14, y1 + 200], 8, fill=(13, 16, 23), outline=(33, 38, 45))
        
        if i == 0:
            draw_rounded_rect(draw, [x1 + 40, y1 + 120, x2 - 40, y1 + 180], 8, fill=(33, 38, 45), outline=(56, 139, 253), width=2)
            draw.text((x1 + 52, y1 + 138), "PrtScn", font=get_font(16, bold=True), fill=(255, 255, 255))
        elif i == 1:
            draw_rounded_rect(draw, [x1 + 50, y1 + 120, x2 - 50, y1 + 180], 6, fill=(20, 40, 25), outline=(63, 185, 80), width=2)
            draw.text((x1 + 62, y1 + 140), "Ctrl + V", font=get_font(14, bold=True), fill=(63, 185, 80))
        elif i == 2:
            draw_rounded_rect(draw, [x1 + 30, y1 + 115, x2 - 30, y1 + 185], 8, fill=(33, 38, 45), outline=(210, 153, 34), width=1)
            draw.rounded_rectangle([x1 + 40, y1 + 125, x2 - 40, y1 + 165], radius=4, fill=(16, 20, 29))
            draw.text((x1 + 42, y1 + 168), "📸 点击编辑 ✏️", font=get_font(10, bold=False), fill=(227, 179, 65))
        elif i == 3:
            draw_rounded_rect(draw, [x1 + 20, y1 + 125, x2 - 20, y1 + 175], 6, fill=(35, 25, 45), outline=(187, 128, 255), width=1)
            draw.text((x1 + 28, y1 + 142), "✂️ 🔲 ➡️ ✏️ 🔤 ✔️", font=get_font(11, bold=False), fill=(240, 246, 252))

        draw.text((x1 + 14, y1 + 215), desc, font=f_body, fill=(139, 148, 158), spacing=5)

        if i < 3:
            ax = x2 + 10
            ay = y1 + sh // 2
            draw.line([(ax, ay), (ax + 15, ay)], fill=(80, 95, 125), width=2)
            draw.polygon([(ax + 15, ay - 4), (ax + 15, ay + 4), (ax + 20, ay)], fill=(80, 95, 125))

    out_path = os.path.join(ASSETS_DIR, "workflow_demo.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 3. UIPI Bypass Comparison (assets/uipi_comparison.png) - 1200 x 440
# -------------------------------------------------------------
def generate_uipi_comparison():
    width, height = 1200, 440
    img = Image.new("RGB", (width, height), (13, 16, 23))
    draw = ImageDraw.Draw(img)
    draw_rounded_rect(draw, [2, 2, width - 3, height - 3], 16, fill=(16, 20, 29), outline=(48, 54, 66), width=2)

    f_head = get_font(22, bold=True)
    f_sub = get_font(13, bold=False)

    draw.text((50, 30), "🛡️ UIPI Privilege Isolation Barrier vs Win-Force-Screenshot", font=f_head, fill=(240, 246, 252))
    draw.text((50, 65), "为什么传统截图软件在 Zadig / 刷机工具 / 全屏游戏中会失灵，我们如何彻底解决？", font=f_sub, fill=(139, 148, 158))

    w_half = 520
    h_box = 280
    y_box = 105

    # 左边：传统截图软件
    draw_rounded_rect(draw, [50, y_box, 50 + w_half, y_box + h_box], 12, fill=(28, 18, 22), outline=(248, 81, 73), width=2)
    draw_rounded_rect(draw, [70, y_box + 18, 260, y_box + 46], 8, fill=(218, 54, 51))
    draw.text((82, y_box + 22), "❌ 传统截图 (Snipaste/原生)", font=get_font(12, bold=True), fill=(255, 255, 255))

    draw.text((70, y_box + 62), "• 运行权限：普通用户权限 (Medium Integrity Level)", font=get_font(12, bold=False), fill=(201, 209, 217))
    draw.text((70, y_box + 94), "• 遭遇场景：Zadig / 任务管理器 / 游戏 (High Integrity)", font=get_font(12, bold=False), fill=(201, 209, 217))
    draw.text((70, y_box + 126), "• 系统响应：Windows UIPI 隔离直接丢弃按键钩子！", font=get_font(12, bold=True), fill=(255, 123, 114))
    draw.text((70, y_box + 168), "💥 最终结果：按下 PrintScreen 毫无反应，按键被吞掉！", font=get_font(12, bold=True), fill=(255, 80, 80))
    draw.text((70, y_box + 210), "必须手动最小化高权限窗口才能截图，体验极度割裂。", font=get_font(11, bold=False), fill=(139, 148, 158))

    # 右边：Win-Force-Screenshot
    rx = 50 + w_half + 40
    draw_rounded_rect(draw, [rx, y_box, rx + w_half, y_box + h_box], 12, fill=(18, 30, 24), outline=(46, 160, 67), width=2)
    draw_rounded_rect(draw, [rx + 20, y_box + 18, rx + 240, y_box + 46], 8, fill=(46, 160, 67))
    draw.text((rx + 32, y_box + 22), "✅ Win-Force-Screenshot", font=get_font(12, bold=True), fill=(255, 255, 255))

    draw.text((rx + 20, y_box + 62), "• 运行权限：计划任务最高特权 (Highest Available)", font=get_font(12, bold=False), fill=(201, 209, 217))
    draw.text((rx + 20, y_box + 94), "• 拦截架构：64-bit 原生 WH_KEYBOARD_LL 底层消息链", font=get_font(12, bold=False), fill=(201, 209, 217))
    draw.text((rx + 20, y_box + 126), "• 系统响应：同等/更高特权级，彻底击穿 UIPI 阻隔！", font=get_font(12, bold=True), fill=(86, 211, 100))
    draw.text((rx + 20, y_box + 168), "🚀 最终结果：无论前台是什么程序，100% 必定强制响应！", font=get_font(12, bold=True), fill=(63, 185, 80))
    draw.text((rx + 20, y_box + 210), "全屏合成 + CF_DIB 安全直通 + 3.5s 智能卡片就地批注。", font=get_font(11, bold=False), fill=(139, 148, 158))

    out_path = os.path.join(ASSETS_DIR, "uipi_comparison.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

# -------------------------------------------------------------
# 4. Markup Toolbar Guide (assets/markup_toolbar_guide.png) - 1200 x 440
# -------------------------------------------------------------
def generate_markup_guide():
    width, height = 1200, 440
    img = Image.new("RGB", (width, height), (13, 16, 23))
    draw = ImageDraw.Draw(img)
    draw_rounded_rect(draw, [2, 2, width - 3, height - 3], 16, fill=(16, 20, 29), outline=(48, 54, 66), width=2)

    f_head = get_font(22, bold=True)
    f_sub = get_font(13, bold=False)

    draw.text((50, 30), "🎨 Full Instant Markup & Annotation Suite (快速批注工具一览)", font=f_head, fill=(240, 246, 252))
    draw.text((50, 65), "点击右下角浮窗秒级唤起全屏画板，支持 8 种高频生产力标注工具与快捷键", font=f_sub, fill=(139, 148, 158))

    tb_w = 980
    tb_h = 55
    tb_x = (width - tb_w) // 2
    tb_y = 105

    draw_rounded_rect(draw, [tb_x, tb_y, tb_x + tb_w, tb_y + tb_h], 12, fill=(22, 27, 34), outline=(56, 139, 253), width=2)

    tools_btn = ["矩形 🔲", "椭圆 ⭕", "箭头 ➡️", "画笔 ✏️", "马赛克 🔲", "文字 🔤", "裁剪 ✂️"]
    tx = tb_x + 15
    for t in tools_btn:
        bw = len(t) * 9 + 26
        is_active = "箭头" in t
        fill_color = (31, 111, 235) if is_active else (33, 38, 45)
        draw_rounded_rect(draw, [tx, tb_y + 10, tx + bw, tb_y + 44], 6, fill=fill_color)
        draw.text((tx + 12, tb_y + 17), t, font=get_font(12, bold=True), fill=(255, 255, 255))
        tx += bw + 10

    colors = [(248, 81, 73), (210, 153, 34), (46, 160, 67), (56, 139, 253), (255, 255, 255)]
    tx += 10
    for c in colors:
        draw.ellipse([tx, tb_y + 17, tx + 20, tb_y + 37], fill=c, outline=(68, 76, 86), width=2)
        tx += 28

    tx += 10
    draw_rounded_rect(draw, [tx, tb_y + 10, tx + 65, tb_y + 44], 6, fill=(48, 54, 66))
    draw.text((tx + 10, tb_y + 17), "撤销 ↩️", font=get_font(11, bold=True), fill=(240, 246, 252))
    tx += 75

    draw_rounded_rect(draw, [tx, tb_y + 10, tx + 140, tb_y + 44], 6, fill=(46, 160, 67))
    draw.text((tx + 12, tb_y + 17), "完成并复制 (Enter) ✔️", font=get_font(11, bold=True), fill=(255, 255, 255))

    tool_cards = [
        ("✂️ 自由裁剪 (Crop)", "拖拽选区裁剪任意感兴趣区域\n周边自动呈现电影级暗化遮罩"),
        ("➡️ 360° 全向箭头 (Arrow)", "修复了传统对角线失真\n起点指向终点，精准指示关键步骤"),
        ("🔲 隐私马赛克 (Mosaic)", "一键框选敏感密码与隐私数据\n智能像素化模糊，安全分享无忧"),
        ("🔤 气泡文字 (Text)", "点击画板即刻输入文字\n自动包裹高对比度半透明气泡底衬"),
        ("✏️ 画笔 Path 缓存加速", "高性能贝塞尔曲线缓存\n高刷游戏鼠标快速涂鸦 0 掉帧"),
        ("⚡ 快捷键闭环", "Ctrl+Z 随时撤销 / Esc 退出\nEnter 重新写入剪贴板并覆盖保存")
    ]

    col_w = 340
    col_h = 85
    for i, (title, desc) in enumerate(tool_cards):
        col = i % 3
        row = i // 3
        cx1 = 50 + col * (col_w + 50)
        cy1 = 185 + row * (col_h + 20)
        cx2 = cx1 + col_w
        cy2 = cy1 + col_h

        draw_rounded_rect(draw, [cx1, cy1, cx2, cy2], 10, fill=(22, 27, 34), outline=(48, 54, 66))
        draw.text((cx1 + 14, cy1 + 12), title, font=get_font(12, bold=True), fill=(88, 166, 255))
        draw.text((cx1 + 14, cy1 + 36), desc, font=get_font(11, bold=False), fill=(139, 148, 158), spacing=4)

    out_path = os.path.join(ASSETS_DIR, "markup_toolbar_guide.png")
    img.save(out_path, "PNG")
    print(f"✅ Generated: {out_path}")

if __name__ == "__main__":
    generate_hero_banner()
    generate_workflow_demo()
    generate_uipi_comparison()
    generate_markup_guide()
