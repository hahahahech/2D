import sys
import os
import logging
import argparse
from PyQt6.QtWidgets import QApplication
from src.view.main_window import MainWindow

# 创建必要目录
for dir_name in ["logs", "projects", "exports", "assets"]:
    if not os.path.exists(dir_name):
        os.makedirs(dir_name)

# 配置日志
logging.basicConfig(
    filename=os.path.join("logs", "app.log"),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

if __name__ == "__main__":
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='GeoModel 2D建模软件')
    parser.add_argument('--xmin', type=float, default=None, help='X最小值')
    parser.add_argument('--xmax', type=float, default=None, help='X最大值')
    parser.add_argument('--zmin', type=float, default=None, help='Z最小值')
    parser.add_argument('--zmax', type=float, default=None, help='Z最大值')
    parser.add_argument('--profile-name', type=str, default=None, help='剖面名称')
    parser.add_argument('--work-dir', type=str, default=None, help='工作目录（自动保存路径）')
    parser.add_argument('--file', type=str, default=None, help='要打开的 .pem 文件路径')
    args, unknown = parser.parse_known_args()
    
    # 构建模型范围（如果提供了参数）
    model_extent = None
    if all([args.xmin is not None, args.xmax is not None, 
            args.zmin is not None, args.zmax is not None]):
        model_extent = [args.xmin, args.xmax, args.zmin, args.zmax]
        logging.info(f"从命令行接收到模型范围: {model_extent}")
    
    app = QApplication(sys.argv)
    window = MainWindow(model_extent=model_extent, profile_name=args.profile_name, work_dir=args.work_dir)
    window.show()
    
    # 如果指定了文件路径，打开该文件
    if args.file and os.path.exists(args.file):
        logging.info(f"打开文件: {args.file}")
        window.open_project_file(args.file)
    
    sys.exit(app.exec())