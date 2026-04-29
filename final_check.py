#!/usr/bin/env python3
"""最终检查所有处理后的PDF文件"""

from pypdf import PdfReader

def check_pdf(filepath, description):
    print(f'=== {description} ===')
    print(f'文件: {filepath}')
    
    reader = PdfReader(filepath)
    total_pages = len(reader.pages)
    print(f'总页数: {total_pages}')
    
    for i, page in enumerate(reader.pages):
        width = page.mediabox.width
        height = page.mediabox.height
        
        # 获取旋转角度
        rotation = 0
        if '/Rotate' in page:
            rotation = page['/Rotate']
        
        # 获取裁切框信息
        crop_width = page.cropbox.width
        crop_height = page.cropbox.height
        
        # 计算实际显示方向
        actual_width, actual_height = width, height
        if rotation in [90, 270, -90, -270]:
            actual_width, actual_height = height, width
        orientation = '横向' if actual_width > actual_height else '纵向'
        
        print(f'  第{i+1}页:')
        print(f'    媒体框尺寸: {width:.0f}x{height:.0f} 点')
        print(f'    裁切框尺寸: {crop_width:.0f}x{crop_height:.0f} 点')
        print(f'    旋转角度: {rotation} 度')
        print(f'    实际显示方向: {orientation}')
        print()

if __name__ == '__main__':
    print('='*60)
    print('PDF批量处理工具 - 测试结果验证')
    print('='*60)
    print()
    
    check_pdf('test_scan.pdf', '原始测试PDF')
    check_pdf('rotated_test.pdf', '仅旋转处理的PDF (第2、4页旋转90度)')
    check_pdf('cropped_test.pdf', '仅裁切处理的PDF (所有页面裁切)')
    check_pdf('final_test.pdf', '组合处理的PDF (第2、4页旋转+裁切)')
    
    print('='*60)
    print('测试完成！')
    print('='*60)
