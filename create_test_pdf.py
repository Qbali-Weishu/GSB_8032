#!/usr/bin/env python3
"""
创建测试用的扫描PDF文档
包含横向和纵向页面，带噪声背景模拟扫描效果
"""

from PIL import Image, ImageDraw, ImageFilter
import random
import math
from pypdf import PdfWriter, PageObject
from io import BytesIO

def create_noise_background(width, height, noise_intensity=30):
    """创建带不规则噪声背景"""
    img = Image.new('L', (width, height), color=220)
    draw = ImageDraw.Draw(img)
    
    # 添加边缘噪声（模拟扫描边缘）
    margin_width = int(min(width, height) * 0.08)
    
    # 不规则边缘 - 只在边界附近添加
    edge_thickness = 5
    for y in range(height):
        for x in range(width):
            # 检查是否在边缘区域
            is_edge = (x < margin_width or x >= width - margin_width or 
                      y < margin_width or y >= height - margin_width)
            if is_edge:
                # 边缘区域添加更多噪声和更暗的色调
                dist_to_edge = min(x, y, width - x, height - y)
                noise_factor = (margin_width - dist_to_edge) / margin_width if margin_width > 0 else 0
                base_color = int(180 - noise_factor * 100)  # 边缘更暗
                noise = random.randint(-noise_intensity, noise_intensity)
                color = max(0, min(255, base_color + noise))
                draw.point((x, y), fill=color)
    
    # 添加一些随机斑点
    for _ in range(50):
        x = random.randint(0, width)
        y = random.randint(0, height)
        radius = random.randint(1, 5)
        color = random.randint(50, 200)
        draw.ellipse([x - radius, y - radius, x + radius, y + radius],
                     fill=color, outline=color)
    
    # 轻微模糊模拟扫描效果
    img = img.filter(ImageFilter.GaussianBlur(radius=1))
    return img

def add_content_with_slight_rotation(background_img, content_text, rotation_angle=2):
    """在背景上添加带轻微旋转的内容"""
    width, height = background_img.size
    
    # 创建内容层
    content_layer = Image.new('L', (width, height), color=255)
    draw = ImageDraw.Draw(content_layer)
    
    # 计算内容区域
    content_margin = int(min(width, height) * 0.15)
    content_width = width - 2 * content_margin
    content_height = height - 2 * content_margin
    
    # 绘制内容矩形
    draw.rectangle(
        [content_margin, content_margin, 
         width - content_margin, height - content_margin],
        fill=240, outline=100
    )
    
    # 添加文本内容
    text_margin = content_margin + 20
    lines = content_text.split('\n')
    for i, line in enumerate(lines):
        draw.text((text_margin, text_margin + i * 30), line, fill=50)
    
    # 轻微旋转内容层
    content_layer = content_layer.rotate(
        rotation_angle, 
        resample=Image.BICUBIC,
        expand=False,
        fillcolor=255
    )
    
    # 创建蒙版：内容层不是纯白色的地方显示内容
    mask = content_layer.point(lambda p: 0 if p == 255 else 255)
    
    # 合并图像：在背景上叠加内容层
    result = Image.composite(content_layer, background_img, mask)
    
    return result

def image_to_pdf_page(img):
    """将PIL图像转换为PDF页面"""
    # 创建临时PDF文件
    pdf_bytes = BytesIO()
    img.save(pdf_bytes, format='PDF')
    pdf_bytes.seek(0)
    
    from pypdf import PdfReader
    reader = PdfReader(pdf_bytes)
    return reader.pages[0]

def create_test_pdf(output_path):
    """创建测试用PDF"""
    writer = PdfWriter()
    
    # 第1页：纵向页面（A4比例：595x842点）
    port_width, port_height = 595, 842
    port_bg = create_noise_background(port_width, port_height)
    port_content = add_content_with_slight_rotation(
        port_bg,
        "第1页：纵向测试页面\n\n这是一个纵向的扫描文档测试页面。\n\n页面四周有不规则的噪声背景，\n模拟实际扫描文档的效果。",
        rotation_angle=1.5
    )
    port_page = image_to_pdf_page(port_content)
    writer.add_page(port_page)
    
    # 第2页：横向页面（A4横向：842x595点）
    land_width, land_height = 842, 595
    land_bg = create_noise_background(land_width, land_height)
    land_content = add_content_with_slight_rotation(
        land_bg,
        "第2页：横向测试页面\n\n这是一个横向的扫描文档测试页面。\n\n这个页面需要旋转90度才能正常阅读。\n\n测试旋转功能是否能正确处理这个页面。",
        rotation_angle=-2
    )
    land_page = image_to_pdf_page(land_content)
    writer.add_page(land_page)
    
    # 第3页：另一个纵向页面
    port_bg3 = create_noise_background(port_width, port_height)
    port_content3 = add_content_with_slight_rotation(
        port_bg3,
        "第3页：第二个纵向页面\n\n这是另一个纵向的测试页面。\n\n用于测试批量处理时的页面范围选择。\n\n裁切功能测试也会用到这个页面。",
        rotation_angle=0.5
    )
    port_page3 = image_to_pdf_page(port_content3)
    writer.add_page(port_page3)
    
    # 第4页：另一个横向页面
    land_bg4 = create_noise_background(land_width, land_height)
    land_content4 = add_content_with_slight_rotation(
        land_bg4,
        "第4页：第二个横向页面\n\n这是第二个横向页面。\n\n同样需要旋转90度才能正常阅读。\n\n测试批量旋转功能。",
        rotation_angle=1
    )
    land_page4 = image_to_pdf_page(land_content4)
    writer.add_page(land_page4)
    
    # 保存PDF
    with open(output_path, 'wb') as f:
        writer.write(f)
    
    print(f"测试PDF已创建: {output_path}")
    print(f"页面数: 4")
    print(f"  第1页: 纵向 (595x842 点")
    print(f"  第2页: 横向 (842x595 点) - 需要旋转90度")
    print(f"  第3页: 纵向 (595x842 点")
    print(f"  第4页: 横向 (842x595 点) - 需要旋转90度")

if __name__ == "__main__":
    create_test_pdf("test_scan.pdf")
