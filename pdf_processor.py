#!/usr/bin/env python3
"""
PDF批量处理工具
支持页面旋转、边距裁切，可通过命令行参数控制

关键修复：旋转和裁切的顺序逻辑
- 裁切边距按照旋转之后的页面方向计算
- 用户设置的"上"边距对应显示时的上边，而不是原始PDF坐标系的上边
"""

import argparse
import os
from pypdf import PdfReader, PdfWriter

def parse_page_range(page_range_str, total_pages):
    """
    解析页面范围字符串
    支持格式：
    - "1-3" 表示第1到3页
    - "1,3,5" 表示第1,3,5页
    - "2" 表示第2页
    - 空字符串表示所有页面
    页面编号从1开始
    """
    if not page_range_str or page_range_str.strip() == "":
        return list(range(1, total_pages + 1))
    
    pages = set()
    parts = page_range_str.split(',')
    
    for part in parts:
        part = part.strip()
        if '-' in part:
            start_str, end_str = part.split('-', 1)
            start = int(start_str)
            end = int(end_str)
            for p in range(start, end + 1):
                if 1 <= p <= total_pages:
                    pages.add(p)
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p)
    
    return sorted(list(pages))

def get_effective_rotation(page):
    """
    获取页面的有效旋转角度（顺时针）
    返回: 0, 90, 180, 270 度
    """
    rotation = 0
    if '/Rotate' in page:
        rotation = page['/Rotate']
        # 规范化到0-360范围
        rotation = rotation % 360
        # 转换为顺时针角度（pypdf存储的是逆时针角度）
        # 例如：pypdf的270度逆时针 = 90度顺时针
        if rotation == 90:
            rotation = 270
        elif rotation == 270:
            rotation = 90
    return rotation

def map_crop_margins_for_rotation(user_top, user_bottom, user_left, user_right, rotation_deg):
    """
    根据旋转角度，将用户设置的裁切边距（按显示方向）映射到PDF原始坐标系
    
    参数:
        user_top, user_bottom, user_left, user_right: 用户设置的边距（按显示方向）
        rotation_deg: 页面的有效旋转角度（顺时针：0, 90, 180, 270）
    
    返回:
        (pdf_top, pdf_bottom, pdf_left, pdf_right): 映射到PDF坐标系的边距
    
    PDF坐标系说明：
    - 左下角为原点(0,0)
    - X轴向右，Y轴向上
    - "top"在PDF坐标系中是Y轴正方向（页面顶部）
    - "bottom"在PDF坐标系中是Y轴负方向（页面底部）
    - "left"在PDF坐标系中是X轴负方向（页面左侧）
    - "right"在PDF坐标系中是X轴正方向（页面右侧）
    
    旋转角度对应关系：
    - 0度（无旋转）：显示方向 = 原始方向
    - 90度顺时针：显示时页面顺时针转90度
    - 180度顺时针：显示时页面倒过来
    - 270度顺时针：显示时页面顺时针转270度（或逆时针转90度）
    """
    # 规范化旋转角度
    rotation_deg = rotation_deg % 360
    
    if rotation_deg == 0:
        # 无旋转：直接使用用户设置
        return (user_top, user_bottom, user_left, user_right)
    
    elif rotation_deg == 90:
        # 顺时针90度
        # 显示的"上" = 原始的"右"
        # 显示的"下" = 原始的"左"
        # 显示的"左" = 原始的"上"
        # 显示的"右" = 原始的"下"
        #
        # 映射：
        # pdf_top (裁原始上边) = user_left (裁显示左边)
        # pdf_bottom (裁原始下边) = user_right (裁显示右边)
        # pdf_left (裁原始左边) = user_bottom (裁显示下边)
        # pdf_right (裁原始右边) = user_top (裁显示上边)
        return (user_left, user_right, user_bottom, user_top)
    
    elif rotation_deg == 180:
        # 顺时针180度（倒过来）
        # 显示的"上" = 原始的"下"
        # 显示的"下" = 原始的"上"
        # 显示的"左" = 原始的"右"
        # 显示的"右" = 原始的"左"
        #
        # 映射：
        # pdf_top (裁原始上边) = user_bottom (裁显示下边)
        # pdf_bottom (裁原始下边) = user_top (裁显示上边)
        # pdf_left (裁原始左边) = user_right (裁显示右边)
        # pdf_right (裁原始右边) = user_left (裁显示左边)
        return (user_bottom, user_top, user_right, user_left)
    
    elif rotation_deg == 270:
        # 顺时针270度（或逆时针90度）
        # 显示的"上" = 原始的"左"
        # 显示的"下" = 原始的"右"
        # 显示的"左" = 原始的"下"
        # 显示的"右" = 原始的"上"
        #
        # 映射：
        # pdf_top (裁原始上边) = user_right (裁显示右边)
        # pdf_bottom (裁原始下边) = user_left (裁显示左边)
        # pdf_left (裁原始左边) = user_top (裁显示上边)
        # pdf_right (裁原始右边) = user_bottom (裁显示下边)
        return (user_right, user_left, user_top, user_bottom)
    
    else:
        # 未知角度，返回原值
        return (user_top, user_bottom, user_left, user_right)

def rotate_page(page, angle):
    """
    旋转页面
    angle: 90, 180, 270 度（顺时针）
    返回: 旋转后的页面，以及应用的总旋转角度
    """
    # 获取页面原始旋转角度
    original_rotation = get_effective_rotation(page)
    
    # pypdf使用逆时针旋转，所以需要转换
    # 用户传入的90度顺时针 = pypdf的270度逆时针
    pypdf_angle = (360 - angle) % 360
    
    # 执行旋转
    rotated_page = page.rotate(pypdf_angle)
    
    # 计算新的有效旋转角度
    new_rotation = (original_rotation + angle) % 360
    
    return rotated_page, new_rotation

def crop_page(page, top=0, bottom=0, left=0, right=0, rotation_deg=0):
    """
    裁切页面边距
    
    参数:
        page: PDF页面对象
        top, bottom, left, right: 用户设置的边距（按显示方向，单位：点）
        rotation_deg: 页面的有效旋转角度（用于正确映射边距）
    
    关键逻辑：
        1. 先根据旋转角度将用户边距映射到PDF原始坐标系
        2. 然后在原始坐标系中执行裁切
    """
    # 根据旋转角度映射边距
    pdf_top, pdf_bottom, pdf_left, pdf_right = map_crop_margins_for_rotation(
        top, bottom, left, right, rotation_deg
    )
    
    # 输出调试信息
    if rotation_deg != 0:
        print(f"      边距映射（旋转{rotation_deg}度）:")
        print(f"        用户设置: 上={top}, 下={bottom}, 左={left}, 右={right}")
        print(f"        映射到PDF: 上={pdf_top}, 下={pdf_bottom}, 左={pdf_left}, 右={pdf_right}")
    
    # 获取当前媒体框
    media_box = page.mediabox
    
    # 计算新的媒体框坐标
    # PDF坐标系：左下角为原点(0,0)
    new_left = media_box.left + pdf_left
    new_bottom = media_box.bottom + pdf_bottom
    new_right = media_box.right - pdf_right
    new_top = media_box.top - pdf_top
    
    # 确保裁切后页面尺寸为正
    if new_right <= new_left or new_top <= new_bottom:
        raise ValueError("裁切边距过大，导致页面尺寸为负数或零")
    
    # 设置新的媒体框和裁切框
    page.mediabox.lower_left = (new_left, new_bottom)
    page.mediabox.upper_right = (new_right, new_top)
    
    # 同时设置裁切框、出血框、作品框、艺术框
    page.cropbox.lower_left = (new_left, new_bottom)
    page.cropbox.upper_right = (new_right, new_top)
    
    page.bleedbox.lower_left = (new_left, new_bottom)
    page.bleedbox.upper_right = (new_right, new_top)
    
    page.artbox.lower_left = (new_left, new_bottom)
    page.artbox.upper_right = (new_right, new_top)
    
    page.trimbox.lower_left = (new_left, new_bottom)
    page.trimbox.upper_right = (new_right, new_top)
    
    return page

def process_pdf(input_path, output_path, 
                rotate_angle=None, 
                crop_margins=None,
                page_range=None):
    """
    处理单个PDF文件
    
    处理顺序：
    1. 先获取页面原始旋转角度
    2. 如果需要旋转，执行旋转并计算新的旋转角度
    3. 如果需要裁切，使用最终的旋转角度来映射边距
    """
    print(f"处理文件: {input_path}")
    
    # 读取PDF
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)
    print(f"  总页数: {total_pages}")
    
    # 解析页面范围
    pages_to_process = parse_page_range(page_range, total_pages)
    print(f"  处理页面: {pages_to_process}")
    
    # 创建PDF写入器
    writer = PdfWriter()
    
    # 处理每一页
    for page_num in range(1, total_pages + 1):
        page = reader.pages[page_num - 1]
        
        # 获取页面原始旋转角度
        effective_rotation = get_effective_rotation(page)
        
        # 只处理指定范围内的页面
        if page_num in pages_to_process:
            # 获取原始页面尺寸
            original_width = page.mediabox.width
            original_height = page.mediabox.height
            
            # 计算实际显示方向
            display_width, display_height = original_width, original_height
            if effective_rotation in [90, 270]:
                display_width, display_height = display_height, display_width
            display_orientation = '横向' if display_width > display_height else '纵向'
            
            print(f"  第 {page_num} 页:")
            print(f"    原始尺寸: {original_width:.0f}x{original_height:.0f} 点")
            print(f"    原始旋转: {effective_rotation}度")
            print(f"    显示方向: {display_orientation} ({display_width:.0f}x{display_height:.0f} 点)")
            
            # 执行旋转
            if rotate_angle:
                print(f"    执行旋转: +{rotate_angle}度（顺时针）")
                page, new_rotation = rotate_page(page, rotate_angle)
                effective_rotation = new_rotation
                
                # 获取旋转后的显示信息
                new_display_width, new_display_height = original_width, original_height
                if effective_rotation in [90, 270]:
                    new_display_width, new_display_height = new_display_height, new_display_width
                new_display_orientation = '横向' if new_display_width > new_display_height else '纵向'
                
                print(f"      新旋转角度: {effective_rotation}度")
                print(f"      新显示方向: {new_display_orientation}")
            
            # 执行裁切
            if crop_margins:
                top, bottom, left, right = crop_margins
                print(f"    执行裁切（按显示方向）: 上={top}, 下={bottom}, 左={left}, 右={right} 点")
                page = crop_page(page, top=top, bottom=bottom, left=left, right=right, 
                                rotation_deg=effective_rotation)
                
                # 获取裁切后的尺寸
                cropped_width = page.mediabox.width
                cropped_height = page.mediabox.height
                
                # 计算裁切后的显示尺寸
                cropped_display_width, cropped_display_height = cropped_width, cropped_height
                if effective_rotation in [90, 270]:
                    cropped_display_width, cropped_display_height = cropped_display_height, cropped_display_width
                
                print(f"      裁切后PDF尺寸: {cropped_width:.0f}x{cropped_height:.0f} 点")
                print(f"      裁切后显示尺寸: {cropped_display_width:.0f}x{cropped_display_height:.0f} 点")
        
        # 添加到输出PDF
        writer.add_page(page)
    
    # 保存输出PDF
    with open(output_path, 'wb') as f:
        writer.write(f)
    
    print(f"输出文件: {output_path}")
    return True

def process_folder(input_folder, output_folder, 
                   rotate_angle=None, 
                   crop_margins=None,
                   page_range=None):
    """
    批量处理文件夹中的所有PDF文件
    """
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
        print(f"创建输出文件夹: {output_folder}")
    
    # 获取所有PDF文件
    pdf_files = [f for f in os.listdir(input_folder) 
                 if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"在 {input_folder} 中没有找到PDF文件")
        return False
    
    pdf_files.sort()
    print(f"找到 {len(pdf_files)} 个PDF文件:")
    for i, f in enumerate(pdf_files, 1):
        print(f"  {i}. {f}")
    print()
    
    success_count = 0
    for pdf_file in pdf_files:
        input_path = os.path.join(input_folder, pdf_file)
        output_path = os.path.join(output_folder, f"processed_{pdf_file}")
        
        try:
            process_pdf(input_path, output_path, 
                       rotate_angle=rotate_angle,
                       crop_margins=crop_margins,
                       page_range=page_range)
            print(f"✓ 处理完成: {pdf_file} -> processed_{pdf_file}")
            success_count += 1
        except Exception as e:
            print(f"✗ 处理失败: {pdf_file} - {str(e)}")
        print()
    
    print(f"批量处理完成: {success_count}/{len(pdf_files)} 个文件成功处理")
    return success_count == len(pdf_files)

def main():
    parser = argparse.ArgumentParser(
        description='PDF批量处理工具 - 支持页面旋转和边距裁切',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  1. 旋转单个PDF的所有页面90度:
     python3 pdf_processor.py --input input.pdf --output output.pdf --rotate 90
  
  2. 裁切PDF边距 (上=50, 下=50, 左=30, 右=30 点):
     python3 pdf_processor.py --input input.pdf --output output.pdf --crop 50,50,30,30
  
  3. 只处理第2-4页，旋转90度:
     python3 pdf_processor.py --input input.pdf --output output.pdf --rotate 90 --pages 2-4
  
  4. 批量处理文件夹中的所有PDF:
     python3 pdf_processor.py --folder ./pdfs --output ./processed --rotate 90 --crop 50,50,30,30
  
  5. 组合操作：先旋转再裁切（裁切按旋转后的方向计算）:
     python3 pdf_processor.py --input input.pdf --output output.pdf --rotate 90 --crop 50,50,30,30

注意:
  - 页面编号从1开始
  - 裁切边距单位为点 (1点 = 1/72英寸 ≈ 0.3528毫米)
  - 旋转角度只能是 90, 180, 270 度（顺时针旋转）
  - 裁切边距按旋转后的显示方向计算，用户设置的"上"就是显示时的上边
        '''
    )
    
    # 输入参数组
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--input', '-i', type=str, help='输入PDF文件路径')
    input_group.add_argument('--folder', '-f', type=str, help='输入文件夹路径（批量处理）')
    
    # 输出参数
    parser.add_argument('--output', '-o', type=str, required=True, 
                        help='输出文件路径（单个文件）或输出文件夹路径（批量处理）')
    
    # 操作参数
    parser.add_argument('--rotate', '-r', type=int, choices=[90, 180, 270],
                        help='旋转角度（顺时针）：90, 180, 或 270 度')
    
    parser.add_argument('--crop', '-c', type=str,
                        help='裁切边距，格式：上,下,左,右（单位：点），例如：50,50,30,30')
    
    parser.add_argument('--pages', '-p', type=str, default='',
                        help='要处理的页面范围，例如：1-3 或 1,3,5 或 2（留空表示所有页面）')
    
    args = parser.parse_args()
    
    # 解析裁切边距
    crop_margins = None
    if args.crop:
        try:
            margins = [int(x.strip()) for x in args.crop.split(',')]
            if len(margins) != 4:
                raise ValueError("裁切边距需要4个值：上,下,左,右")
            if any(m < 0 for m in margins):
                raise ValueError("裁切边距不能为负数")
            crop_margins = tuple(margins)
        except ValueError as e:
            parser.error(f"裁切边距格式错误: {e}")
    
    # 检查是否有操作
    if not args.rotate and not crop_margins:
        parser.error("必须指定至少一个操作：--rotate 或 --crop")
    
    # 执行处理
    try:
        if args.input:
            # 处理单个文件
            process_pdf(
                args.input, 
                args.output,
                rotate_angle=args.rotate,
                crop_margins=crop_margins,
                page_range=args.pages
            )
        else:
            # 批量处理文件夹
            process_folder(
                args.folder,
                args.output,
                rotate_angle=args.rotate,
                crop_margins=crop_margins,
                page_range=args.pages
            )
        print("\n✓ 处理完成！")
    except Exception as e:
        print(f"\n✗ 处理失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
