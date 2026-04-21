"""
UI工具函数模块
统一管理图标获取等UI相关的工具函数
"""
import os
from PyQt6.QtGui import QIcon


def get_app_icon():
    """获取应用程序图标路径"""
    icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "1.png")
    if os.path.exists(icon_path):
        return QIcon(icon_path)
    return QIcon()


def get_menu_icon(icon_name):
    """获取菜单项图标
    Args:
        icon_name: 图标文件名（如 "12.png"）
    Returns:
        QIcon对象
    """
    icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", icon_name)
    if os.path.exists(icon_path):
        return QIcon(icon_path)
    return QIcon()




