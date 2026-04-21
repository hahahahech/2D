"""
打包脚本 - 将GeoModel项目打包成exe文件
使用方法: python build_exe.py
"""

import PyInstaller.__main__
import os
import sys

# 获取项目根目录
project_root = os.path.dirname(os.path.abspath(__file__))

# 检查PyInstaller是否安装
try:
    import PyInstaller
except ImportError:
    print("错误: PyInstaller未安装")
    print("正在安装PyInstaller...")
    os.system(f"{sys.executable} -m pip install pyinstaller")
    import PyInstaller

# PyInstaller参数
args = [
    'main.py',  # 主程序入口
    '--name=GeoModel',  # 生成的exe名称
    '--onefile',  # 打包成单个exe文件
    '--windowed',  # 不显示控制台窗口（GUI应用）
    '--icon=NONE',  # 如果有图标文件，可以指定路径，例如: --icon=assets/icon.ico
    '--add-data=assets;assets',  # 包含assets目录（Windows使用分号分隔）
    '--hidden-import=PyQt6.QtCore',
    '--hidden-import=PyQt6.QtGui',
    '--hidden-import=PyQt6.QtWidgets',
    '--hidden-import=PyQt6.QtOpenGL',
    '--hidden-import=pyvista',
    '--hidden-import=pyvistaqt',
    '--hidden-import=meshio',
    '--hidden-import=gmsh',
    '--hidden-import=shapely',
    '--hidden-import=numpy',
    '--hidden-import=scipy',
    '--hidden-import=matplotlib',
    '--hidden-import=matplotlib.backends.backend_qtagg',
    '--collect-all=pyvista',  # 收集pyvista的所有数据文件
    '--collect-all=pyvistaqt',  # 收集pyvistaqt的所有数据文件
    '--collect-all=PyQt6',  # 收集PyQt6的所有数据文件
    '--collect-all=matplotlib',  # 收集matplotlib的所有数据文件
    '--noconfirm',  # 覆盖输出目录而不询问
    '--clean',  # 清理临时文件
]

print("=" * 60)
print("开始打包GeoModel项目...")
print("=" * 60)
print("这可能需要几分钟时间，请耐心等待...")
print("")

try:
    PyInstaller.__main__.run(args)
    print("")
    print("=" * 60)
    print("打包完成！")
    print("=" * 60)
    exe_path = os.path.join(project_root, 'dist', 'GeoModel.exe')
    if os.path.exists(exe_path):
        file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
        print(f"exe文件位置: {exe_path}")
        print(f"文件大小: {file_size:.2f} MB")
        print("")
        print("提示: 可以将exe文件复制到任何Windows电脑上运行")
    else:
        print("警告: 未找到生成的exe文件")
except Exception as e:
    print("")
    print("=" * 60)
    print(f"打包失败: {e}")
    print("=" * 60)
    import traceback
    traceback.print_exc()
    sys.exit(1)

