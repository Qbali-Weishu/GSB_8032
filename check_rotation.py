#!/usr/bin/env python3
"""检查PDF旋转状态"""

from pypdf import PdfReader

def check_pdf(filepath, name):
    print(f'=== {name} ===')
    reader = PdfReader(filepath)
    for i, page in enumerate(reader.pages):
        width = page.mediabox.width
        height = page.mediabox.height
        
        # 获取旋转角度
        rotation = 0
        if '/Rotate' in page:
            rotation = page['/Rotate']
        elif page.get('/Rotate'):
            rotation = page.get('/Rotate')
        
        # 计算实际显示方向
        actual_width, actual_height = width, height
        if rotation in [90, 270, -90, -270]:
            actual_width, actual_height = height, width
        orientation = '横向' if actual_width > actual_height else '纵向'
        
        print(f'  第{i+1}页: 尺寸={width:.0f}x{height:.0f} 点, 旋转={rotation}, 实际方向={orientation}')
    print()

if __name__ == '__main__':
    check_pdf('test_scan.pdf', '原始PDF')
    check_pdf('rotated_test.pdf', '旋转后PDF')
