#!/usr/bin/env python3
"""
PDF裁切效果验证脚本
验证逻辑：
1. 对比原始PDF和处理后PDF的媒体框尺寸
2. 根据旋转角度，计算显示方向上裁切掉的边距
3. 验证裁切是否按用户期望的方向进行
"""

import os
from pypdf import PdfReader

def get_page_info(reader, page_num):
    """
    获取单页信息
    返回字典包含：
    - rotation: pypdf格式旋转角度
    - effective_rotation: 顺时针有效旋转角度
    - mb_width, mb_height: 媒体框尺寸
    - mb_left, mb_bottom, mb_right, mb_top: 媒体框坐标
    """
    page = reader.pages[page_num - 1]
    
    # 获取旋转角度
    rotation = 0
    if '/Rotate' in page:
        rotation = page['/Rotate']
    
    # 计算有效旋转角度（顺时针）
    effective_rotation = rotation % 360
    if effective_rotation == 90:
        effective_rotation = 270
    elif effective_rotation == 270:
        effective_rotation = 90
    
    # 获取媒体框
    mb = page.mediabox
    
    info = {
        'page_num': page_num,
        'rotation': rotation,
        'effective_rotation': effective_rotation,
        'mb_width': mb.width,
        'mb_height': mb.height,
        'mb_left': mb.left,
        'mb_bottom': mb.bottom,
        'mb_right': mb.right,
        'mb_top': mb.top,
    }
    
    # 计算显示方向
    display_width, display_height = mb.width, mb.height
    if effective_rotation in [90, 270]:
        display_width, display_height = display_height, display_width
    info['display_width'] = display_width
    info['display_height'] = display_height
    info['display_orientation'] = '横向' if display_width > display_height else '纵向'
    
    return info

def calculate_crop_margins(orig_info, proc_info):
    """
    计算裁切掉的边距
    原始媒体框通常是: left=0, bottom=0, right=width, top=height
    处理后媒体框可能被裁切
    
    返回：
    - pdf_crop: PDF坐标系裁切掉的边距 (上, 下, 左, 右)
    - display_crop: 显示方向裁切掉的边距 (上, 下, 左, 右)
    """
    # PDF坐标系裁切计算
    # 原始: left=0, bottom=0, right=W, top=H
    # 处理后: left=L, bottom=B, right=R, top=T
    # 裁切掉的:
    #   上 = 原始top - 处理后top
    #   下 = 处理后bottom - 原始bottom
    #   左 = 处理后left - 原始left
    #   右 = 原始right - 处理后right
    
    pdf_crop_top = orig_info['mb_top'] - proc_info['mb_top']
    pdf_crop_bottom = proc_info['mb_bottom'] - orig_info['mb_bottom']
    pdf_crop_left = proc_info['mb_left'] - orig_info['mb_left']
    pdf_crop_right = orig_info['mb_right'] - proc_info['mb_right']
    
    pdf_crop = (pdf_crop_top, pdf_crop_bottom, pdf_crop_left, pdf_crop_right)
    
    # 根据有效旋转角度，计算显示方向的裁切
    effective_rotation = proc_info['effective_rotation']
    
    if effective_rotation == 0:
        # 无旋转：直接使用PDF坐标系裁切
        display_crop = pdf_crop
    elif effective_rotation == 90:
        # 顺时针90度旋转
        # 显示的"上" = 原始的"右" → display_crop_top = pdf_crop_right
        # 显示的"下" = 原始的"左" → display_crop_bottom = pdf_crop_left
        # 显示的"左" = 原始的"上" → display_crop_left = pdf_crop_top
        # 显示的"右" = 原始的"下" → display_crop_right = pdf_crop_bottom
        display_crop = (pdf_crop_right, pdf_crop_left, pdf_crop_top, pdf_crop_bottom)
    elif effective_rotation == 180:
        # 顺时针180度旋转
        # 显示的"上" = 原始的"下" → display_crop_top = pdf_crop_bottom
        # 显示的"下" = 原始的"上" → display_crop_bottom = pdf_crop_top
        # 显示的"左" = 原始的"右" → display_crop_left = pdf_crop_right
        # 显示的"右" = 原始的"左" → display_crop_right = pdf_crop_left
        display_crop = (pdf_crop_bottom, pdf_crop_top, pdf_crop_right, pdf_crop_left)
    elif effective_rotation == 270:
        # 顺时针270度旋转
        # 显示的"上" = 原始的"左" → display_crop_top = pdf_crop_left
        # 显示的"下" = 原始的"右" → display_crop_bottom = pdf_crop_right
        # 显示的"左" = 原始的"下" → display_crop_left = pdf_crop_bottom
        # 显示的"右" = 原始的"上" → display_crop_right = pdf_crop_top
        display_crop = (pdf_crop_left, pdf_crop_right, pdf_crop_bottom, pdf_crop_top)
    else:
        display_crop = pdf_crop
    
    return pdf_crop, display_crop

def print_page_info(info, label=""):
    """打印页面信息"""
    print(f"\n--- {label} 第 {info['page_num']} 页 ---")
    print(f"  PDF旋转角度: {info['rotation']} 度 (pypdf格式)")
    print(f"  有效旋转角度: {info['effective_rotation']} 度 (顺时针)")
    print(f"  显示方向: {info['display_orientation']}")
    print(f"  显示尺寸: {info['display_width']:.0f}x{info['display_height']:.0f} 点")
    print(f"  媒体框: 左={info['mb_left']:.0f}, 下={info['mb_bottom']:.0f}, 右={info['mb_right']:.0f}, 上={info['mb_top']:.0f}")
    print(f"  媒体框尺寸: {info['mb_width']:.0f}x{info['mb_height']:.0f} 点")

def verify_pdfs(original_path, processed_path, expected_crop_margins, pages_to_check=None):
    """
    验证PDF处理结果
    
    参数:
        original_path: 原始PDF路径
        processed_path: 处理后PDF路径
        expected_crop_margins: 期望的裁切边距 (上, 下, 左, 右) 按显示方向
        pages_to_check: 要检查的页面列表（None表示检查所有页面）
    """
    print(f"\n{'#'*60}")
    print(f"### PDF处理结果验证 ###")
    print(f"{'#'*60}")
    print(f"原始文件: {original_path}")
    print(f"处理后文件: {processed_path}")
    print(f"期望裁切边距（显示方向）: 上={expected_crop_margins[0]}, 下={expected_crop_margins[1]}, 左={expected_crop_margins[2]}, 右={expected_crop_margins[3]}")
    if pages_to_check:
        print(f"检查页面: {pages_to_check}")
    
    # 读取PDF
    orig_reader = PdfReader(original_path)
    proc_reader = PdfReader(processed_path)
    
    total_pages = len(orig_reader.pages)
    if pages_to_check is None:
        pages_to_check = list(range(1, total_pages + 1))
    
    all_correct = True
    
    for page_num in pages_to_check:
        if page_num < 1 or page_num > total_pages:
            print(f"\n⚠️  页面 {page_num} 超出范围")
            continue
        
        # 获取页面信息
        orig_info = get_page_info(orig_reader, page_num)
        proc_info = get_page_info(proc_reader, page_num)
        
        # 打印信息
        print_page_info(orig_info, "原始")
        print_page_info(proc_info, "处理后")
        
        # 计算裁切掉的边距
        pdf_crop, display_crop = calculate_crop_margins(orig_info, proc_info)
        
        print(f"\n  --- 裁切分析 ---")
        print(f"  PDF坐标系裁切掉的边距: 上={pdf_crop[0]:.0f}, 下={pdf_crop[1]:.0f}, 左={pdf_crop[2]:.0f}, 右={pdf_crop[3]:.0f} 点")
        print(f"  显示方向裁切掉的边距: 上={display_crop[0]:.0f}, 下={display_crop[1]:.0f}, 左={display_crop[2]:.0f}, 右={display_crop[3]:.0f} 点")
        
        # 验证映射关系
        effective_rotation = proc_info['effective_rotation']
        print(f"\n  --- 映射验证（旋转{effective_rotation}度）---")
        
        if effective_rotation == 0:
            print(f"  映射说明: 无旋转，直接使用用户设置")
            print(f"    显示'上' = 原始'上' → 裁上{display_crop[0]:.0f} = 裁PDF上{pdf_crop[0]:.0f}")
            print(f"    显示'下' = 原始'下' → 裁下{display_crop[1]:.0f} = 裁PDF下{pdf_crop[1]:.0f}")
            print(f"    显示'左' = 原始'左' → 裁左{display_crop[2]:.0f} = 裁PDF左{pdf_crop[2]:.0f}")
            print(f"    显示'右' = 原始'右' → 裁右{display_crop[3]:.0f} = 裁PDF右{pdf_crop[3]:.0f}")
        
        elif effective_rotation == 90:
            print(f"  映射说明: 顺时针90度旋转")
            print(f"    显示'上' = 原始'右' → 裁上{display_crop[0]:.0f} = 裁PDF右{pdf_crop[3]:.0f}")
            print(f"    显示'下' = 原始'左' → 裁下{display_crop[1]:.0f} = 裁PDF左{pdf_crop[2]:.0f}")
            print(f"    显示'左' = 原始'上' → 裁左{display_crop[2]:.0f} = 裁PDF上{pdf_crop[0]:.0f}")
            print(f"    显示'右' = 原始'下' → 裁右{display_crop[3]:.0f} = 裁PDF下{pdf_crop[1]:.0f}")
        
        elif effective_rotation == 180:
            print(f"  映射说明: 顺时针180度旋转（倒过来）")
            print(f"    显示'上' = 原始'下' → 裁上{display_crop[0]:.0f} = 裁PDF下{pdf_crop[1]:.0f}")
            print(f"    显示'下' = 原始'上' → 裁下{display_crop[1]:.0f} = 裁PDF上{pdf_crop[0]:.0f}")
            print(f"    显示'左' = 原始'右' → 裁左{display_crop[2]:.0f} = 裁PDF右{pdf_crop[3]:.0f}")
            print(f"    显示'右' = 原始'左' → 裁右{display_crop[3]:.0f} = 裁PDF左{pdf_crop[2]:.0f}")
        
        elif effective_rotation == 270:
            print(f"  映射说明: 顺时针270度旋转")
            print(f"    显示'上' = 原始'左' → 裁上{display_crop[0]:.0f} = 裁PDF左{pdf_crop[2]:.0f}")
            print(f"    显示'下' = 原始'右' → 裁下{display_crop[1]:.0f} = 裁PDF右{pdf_crop[3]:.0f}")
            print(f"    显示'左' = 原始'下' → 裁左{display_crop[2]:.0f} = 裁PDF下{pdf_crop[1]:.0f}")
            print(f"    显示'右' = 原始'上' → 裁右{display_crop[3]:.0f} = 裁PDF上{pdf_crop[0]:.0f}")
        
        # 检查旋转变化
        if orig_info['effective_rotation'] != proc_info['effective_rotation']:
            print(f"\n  ✅ 旋转角度变化: {orig_info['effective_rotation']}° -> {proc_info['effective_rotation']}°")
        else:
            print(f"\n  ➖ 旋转角度未变化: {proc_info['effective_rotation']}°")
        
        # 检查显示方向变化
        if orig_info['display_orientation'] != proc_info['display_orientation']:
            print(f"  ✅ 显示方向变化: {orig_info['display_orientation']} -> {proc_info['display_orientation']}")
        else:
            print(f"  ➖ 显示方向未变化: {proc_info['display_orientation']}")
        
        # 验证裁切边距
        matches = (
            abs(display_crop[0] - expected_crop_margins[0]) < 1 and
            abs(display_crop[1] - expected_crop_margins[1]) < 1 and
            abs(display_crop[2] - expected_crop_margins[2]) < 1 and
            abs(display_crop[3] - expected_crop_margins[3]) < 1
        )
        
        if matches:
            print(f"\n  ✅ 裁切边距正确！")
            print(f"      期望: 上={expected_crop_margins[0]}, 下={expected_crop_margins[1]}, 左={expected_crop_margins[2]}, 右={expected_crop_margins[3]}")
            print(f"      实际: 上={display_crop[0]:.0f}, 下={display_crop[1]:.0f}, 左={display_crop[2]:.0f}, 右={display_crop[3]:.0f}")
        else:
            print(f"\n  ❌ 裁切边距不匹配！")
            print(f"      期望: 上={expected_crop_margins[0]}, 下={expected_crop_margins[1]}, 左={expected_crop_margins[2]}, 右={expected_crop_margins[3]}")
            print(f"      实际: 上={display_crop[0]:.0f}, 下={display_crop[1]:.0f}, 左={display_crop[2]:.0f}, 右={display_crop[3]:.0f}")
            all_correct = False
        
        print(f"\n{'-'*60}")
    
    print(f"\n{'='*60}")
    if all_correct:
        print(f"✅ 所有检查的页面验证通过！")
    else:
        print(f"❌ 部分页面验证失败")
    print(f"{'='*60}")
    
    return all_correct

if __name__ == '__main__':
    import sys
    
    # 默认测试文件
    original = 'test_scan.pdf'
    processed = 'final_test.pdf'
    expected_crop = (60, 60, 50, 50)  # 上, 下, 左, 右
    pages_to_check = [2, 4]  # 只检查处理过的页面
    
    if len(sys.argv) > 1:
        original = sys.argv[1]
    if len(sys.argv) > 2:
        processed = sys.argv[2]
    if len(sys.argv) > 6:
        expected_crop = (int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]))
    if len(sys.argv) > 7:
        pages_to_check = [int(p) for p in sys.argv[7].split(',')]
    
    # 执行验证
    verify_pdfs(original, processed, expected_crop, pages_to_check)
