#!/usr/bin/env python3
"""
PDF批量处理工具
支持页面旋转、边距裁切，可通过命令行参数控制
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
            # 范围格式：start-end
            start_str, end_str = part.split('-', 1)
            start = int(start_str)
            end = int(end_str)
            for p in range(start, end + 1):
                if 1 <= p <= total_pages:
                    pages.add(p)
        else:
            # 单个页面
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p)
    
    return sorted(list(pages))

def rotate_page(page, angle):
    """
    旋转页面
    angle: 90, 180, 270 度（顺时针）
    """
    # pypdf使用逆时针旋转，所以需要转换
    # 用户传入的90度顺时针 = pypdf的270度逆时针
    pypdf_angle = (360 - angle) % 360
    
    # 创建旋转后的页面
    # 使用rotate方法（pypdf 3.x+ 支持）
    rotated_page = page.rotate(pypdf_angle)
    
    return rotated_page

def crop_page(page, top=0, bottom=0, left=0, right=0):
    """
    裁切页面边距
    参数单位：点 (1点 = 1/72英寸)
    top: 从顶部裁切掉的点数
    bottom: 从底部裁切掉的点数
    left: 从左侧裁切掉的点数
    right: 从右侧裁切掉的点数
    """
    # 获取当前媒体框
    media_box = page.mediabox
    
    # 计算新的媒体框坐标
    # PDF坐标系：左下角为原点(0,0)
    new_left = media_box.left + left
    new_bottom = media_box.bottom + bottom
    new_right = media_box.right - right
    new_top = media_box.top - top
    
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
        
        # 只处理指定范围内的页面
        if page_num in pages_to_process:
            # 获取原始页面尺寸
            original_width = page.mediabox.width
            original_height = page.mediabox.height
            
            print(f"  第 {page_num} 页 (原始尺寸: {original_width:.0f}x{original_height:.0f} 点)")
            
            # 执行旋转
            if rotate_angle:
                print(f"    旋转: {rotate_angle}度")
                page = rotate_page(page, rotate_angle)
                
                # 获取旋转后的尺寸
                new_width = page.mediabox.width
                new_height = page.mediabox.height
                print(f"      旋转后尺寸: {new_width:.0f}x{new_height:.0f} 点")
            
            # 执行裁切
            if crop_margins:
                top, bottom, left, right = crop_margins
                print(f"    裁切: 上={top}, 下={bottom}, 左={left}, 右={right} 点")
                page = crop_page(page, top=top, bottom=bottom, left=left, right=right)
                
                # 获取裁切后的尺寸
                cropped_width = page.mediabox.width
                cropped_height = page.mediabox.height
                print(f"      裁切后尺寸: {cropped_width:.0f}x{cropped_height:.0f} 点")
        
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
    
    print(f"找到 {len(pdf_files)} 个PDF文件")
    
    for pdf_file in pdf_files:
        input_path = os.path.join(input_folder, pdf_file)
        output_path = os.path.join(output_folder, f"processed_{pdf_file}")
        
        try:
            process_pdf(input_path, output_path, 
                       rotate_angle=rotate_angle,
                       crop_margins=crop_margins,
                       page_range=page_range)
            print(f"✓ 处理完成: {pdf_file}")
        except Exception as e:
            print(f"✗ 处理失败: {pdf_file} - {str(e)}")
    
    return True

def main():
    parser = argparse.ArgumentParser(
        description='PDF批量处理工具 - 支持页面旋转和边距裁切',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  1. 旋转单个PDF的所有页面90度:
     python pdf_processor.py --input input.pdf --output output.pdf --rotate 90
  
  2. 裁切PDF边距 (上=50, 下=50, 左=30, 右=30 点):
     python pdf_processor.py --input input.pdf --output output.pdf --crop 50,50,30,30
  
  3. 只处理第2-4页，旋转90度:
     python pdf_processor.py --input input.pdf --output output.pdf --rotate 90 --pages 2-4
  
  4. 批量处理文件夹中的所有PDF:
     python pdf_processor.py --folder ./pdfs --output ./processed --rotate 90 --crop 50,50,30,30
  
  5. 组合操作：先旋转再裁切:
     python pdf_processor.py --input input.pdf --output output.pdf --rotate 90 --crop 50,50,30,30

注意:
  - 页面编号从1开始
  - 裁切边距单位为点 (1点 = 1/72英寸 ≈ 0.3528毫米)
  - 旋转角度只能是 90, 180, 270 度（顺时针旋转）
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
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
