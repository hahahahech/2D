# -*- coding: utf-8 -*-
"""
Office风格颜色选择器组件
"""
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QMenu, QGridLayout, QVBoxLayout,
    QLabel, QHBoxLayout, QColorDialog, QWidgetAction
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPixmap, QMouseEvent, QIcon
from PyQt6.QtWidgets import QComboBox


class ColorComboBox(QComboBox):
    """自定义QComboBox，用于拦截点击事件"""
    def __init__(self, parent=None, color_selector=None):
        super().__init__(parent)
        self.color_selector = color_selector
    
    def showPopup(self):
        """重写showPopup方法，显示自定义颜色菜单"""
        if self.color_selector:
            self.color_selector.show_color_menu()
        else:
            super().showPopup()


class ColorSelectorWidget(QWidget):
    """Office风格颜色选择器"""
    colorChanged = pyqtSignal(str)  # 发送颜色值（hex格式）
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_color = QColor("#000000")
        self.current_color_name = "黑色"
        self.init_ui()
        # 设置初始显示
        self.set_color("#000000", "黑色")
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 使用自定义QComboBox实现带颜色方块的下拉框
        self.color_combo = ColorComboBox(self, color_selector=self)
        self.color_combo.setFixedHeight(25)
        self.color_combo.setEditable(False)
        self.color_combo.setStyleSheet("""
            QComboBox {
                border: 1px solid #ccc;
                padding-left: 5px;
                padding-right: 25px;
                background-color: white;
                color: black;
                border-radius: 0px;
            }
            QComboBox:hover {
                border: 1px solid #999;
                background-color: white;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left: 1px solid #ccc;
                border-top-right-radius: 0px;
                border-bottom-right-radius: 0px;
                background-color: #f0f0f0;
                padding-left: 1px;
                padding-right: 1px;
                padding-top: 2px;
                padding-bottom: 2px;
            }
            QComboBox::drop-down:hover {
                background-color: #e0e0e0;
            }
            QComboBox::drop-down:pressed {
                background-color: #d0d0d0;
            }
            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #333;
                border-bottom: none;
            }
            QComboBox QAbstractItemView {
                border: 1px solid #ccc;
                selection-background-color: #e0e0e0;
            }
        """)
        self.color_combo.activated.connect(self.on_combo_selected)
        layout.addWidget(self.color_combo)
        
        # 存储颜色方块标签的引用
        self.color_swatch_label = None
    
    def on_combo_selected(self, index):
        """下拉框选择事件（通常不会被触发，因为我们用自定义菜单）"""
        pass
    
    def show_color_menu(self):
        """显示颜色选择菜单"""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: white;
                border: 1px solid #ccc;
                padding: 5px;
            }
            QMenu::item {
                padding: 2px 20px 2px 5px;
            }
            QMenu::item:selected {
                background-color: #e0e0e0;
            }
        """)
        
        # ========== 标准色 ==========
        standard_label = QLabel("标准色")
        standard_label.setStyleSheet("padding: 5px 8px; font-weight: bold; background-color: #f5f5f5; border-bottom: 1px solid #ddd;")
        standard_label_action = QWidgetAction(menu)
        standard_label_action.setDefaultWidget(standard_label)
        menu.addAction(standard_label_action)
        
        # 标准色行（10种颜色）
        standard_colors = [
            ("#FFFFFF", "白色"), ("#000000", "黑色"), ("#EEECE1", "象牙白"),
            ("#1F497D", "深蓝"), ("#4F81BD", "蓝色"), ("#9BBB59", "绿色"),
            ("#8064A2", "紫色"), ("#C0504D", "红色"), ("#F79646", "橙色"),
            ("#FFC000", "黄色")
        ]
        
        standard_widget = QWidget()
        standard_layout = QGridLayout(standard_widget)
        standard_layout.setSpacing(3)
        standard_layout.setContentsMargins(8, 5, 8, 5)
        
        for i, (color, name) in enumerate(standard_colors):
            btn = self._create_color_button(color, name, menu)
            standard_layout.addWidget(btn, 0, i)
        
        standard_widget_action = QWidgetAction(menu)
        standard_widget_action.setDefaultWidget(standard_widget)
        menu.addAction(standard_widget_action)
        
        # ========== 主题色 ==========
        theme_label = QLabel("主题色")
        theme_label.setStyleSheet("padding: 5px 8px; font-weight: bold; background-color: #f5f5f5; border-top: 1px solid #ddd; border-bottom: 1px solid #ddd;")
        theme_label_action = QWidgetAction(menu)
        theme_label_action.setDefaultWidget(theme_label)
        menu.addAction(theme_label_action)
        
        # 主题色网格（6列x若干行）
        # 每个颜色系列：从浅到深，百分比从浅到深递减
        theme_colors = [
            # 第一列：灰度
            ("#FFFFFF", "白色"), ("#F2F2F2", "灰色-90%"), ("#D9D9D9", "灰色-80%"),
            ("#BFBFBF", "灰色-70%"), ("#A6A6A6", "灰色-60%"), ("#808080", "灰色-50%"),
            ("#595959", "灰色-40%"), ("#404040", "灰色-30%"), ("#262626", "灰色-20%"), ("#0D0D0D", "灰色-10%"),
            # 第二列：蓝色系
            ("#E7F3FF", "蓝色-90%"), ("#C6E0FF", "蓝色-80%"), ("#9DC2FF", "蓝色-70%"),
            ("#6EA3FF", "蓝色-60%"), ("#4A86E8", "蓝色-50%"), ("#3D5FCC", "蓝色-40%"),
            ("#27408B", "蓝色-30%"), ("#1A3D8C", "蓝色-25%"), ("#0D1F5C", "蓝色-20%"), ("#000033", "蓝色-10%"),
            # 第三列：橙色系
            ("#FFF4E6", "橙色-90%"), ("#FFE0B2", "橙色-80%"), ("#FFCC80", "橙色-70%"),
            ("#FFB74D", "橙色-60%"), ("#FFA726", "橙色-50%"), ("#FF9800", "橙色-40%"),
            ("#FB8C00", "橙色-35%"), ("#F57C00", "橙色-30%"), ("#EF6C00", "橙色-25%"), ("#E65100", "橙色-20%"),
            # 第四列：绿色系
            ("#E8F5E9", "绿色-90%"), ("#C8E6C9", "绿色-80%"), ("#A5D6A7", "绿色-70%"),
            ("#81C784", "绿色-60%"), ("#66BB6A", "绿色-50%"), ("#4CAF50", "绿色-40%"),
            ("#43A047", "绿色-35%"), ("#388E3C", "绿色-30%"), ("#2E7D32", "绿色-25%"), ("#1B5E20", "绿色-20%"),
            # 第五列：红色系
            ("#FFEBEE", "红色-90%"), ("#FFCDD2", "红色-80%"), ("#EF9A9A", "红色-70%"),
            ("#E57373", "红色-60%"), ("#EF5350", "红色-50%"), ("#F44336", "红色-40%"),
            ("#E53935", "红色-35%"), ("#D32F2F", "红色-30%"), ("#C62828", "红色-25%"), ("#B71C1C", "红色-20%"),
            # 第六列：紫色系
            ("#F3E5F5", "紫色-90%"), ("#E1BEE7", "紫色-80%"), ("#CE93D8", "紫色-70%"),
            ("#BA68C8", "紫色-60%"), ("#AB47BC", "紫色-50%"), ("#9C27B0", "紫色-40%"),
            ("#8E24AA", "紫色-35%"), ("#7B1FA2", "紫色-30%"), ("#6A1B9A", "紫色-25%"), ("#4A148C", "紫色-20%")
        ]
        
        theme_widget = QWidget()
        theme_layout = QGridLayout(theme_widget)
        theme_layout.setSpacing(3)
        theme_layout.setContentsMargins(8, 5, 8, 5)
        
        col = 0
        row = 0
        for color, name in theme_colors:
            btn = self._create_color_button(color, name or color, menu)
            theme_layout.addWidget(btn, row, col)
            col += 1
            if col >= 6:
                col = 0
                row += 1
        
        theme_widget_action = QWidgetAction(menu)
        theme_widget_action.setDefaultWidget(theme_widget)
        menu.addAction(theme_widget_action)
        
        # ========== 自定义颜色 ==========
        custom_label = QLabel("自定义颜色")
        custom_label.setStyleSheet("padding: 5px 8px; font-weight: bold; background-color: #f5f5f5; border-top: 1px solid #ddd;")
        custom_label_action = QWidgetAction(menu)
        custom_label_action.setDefaultWidget(custom_label)
        menu.addAction(custom_label_action)
        
        custom_action = menu.addAction("自定义颜色...")
        custom_action.triggered.connect(self.show_custom_color_dialog)
        
        # 显示菜单（在下拉框下方）
        menu.exec(self.color_combo.mapToGlobal(self.color_combo.rect().bottomLeft()))
    
    def _create_color_button(self, color_value, color_name, menu):
        """创建颜色按钮"""
        btn = QPushButton()
        btn.setFixedSize(18, 18)
        btn.setToolTip(color_name if color_name else color_value)
        
        # 设置颜色样式
        color = QColor(color_value)
        # 检查是否是当前选中的颜色
        is_selected = (color_value.upper() == self.current_color.name().upper())
        border_width = "2px" if is_selected else "1px"
        border_color = "#FF6B00" if is_selected else ("#000" if color.lightness() > 128 else "#fff")
        
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {color_value};
                border: {border_width} solid {border_color};
                padding: 0px;
            }}
            QPushButton:hover {{
                border: 2px solid #0078D4;
            }}
        """)
        
        def on_click():
            self.set_color(color_value, color_name)
            menu.close()
        
        btn.clicked.connect(on_click)
        return btn
    
    def show_custom_color_dialog(self):
        """显示自定义颜色对话框"""
        color = QColorDialog.getColor(self.current_color, self, "选择自定义颜色")
        if color.isValid():
            self.set_color(color.name(), "自定义颜色")
    
    def set_color(self, color_value, color_name=None):
        """设置颜色"""
        self.current_color = QColor(color_value)
        
        # 更新颜色名称
        if color_name:
            self.current_color_name = color_name
        else:
            self.current_color_name = self._get_color_name(color_value)
        
        # 创建颜色方块图标
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(color_value))
        painter = QPainter(pixmap)
        painter.setPen(QColor("#000"))
        painter.drawRect(0, 0, 13, 13)
        painter.end()
        
        # 将QPixmap转换为QIcon
        icon = QIcon(pixmap)
        
        # 更新下拉框显示（颜色方块图标 + 文字）
        if self.color_combo.count() == 0:
            self.color_combo.addItem(self.current_color_name)
        else:
            self.color_combo.setItemText(0, self.current_color_name)
        
        # 设置图标（颜色方块）
        self.color_combo.setItemIcon(0, icon)
        
        # 发送信号
        self.colorChanged.emit(color_value)
    
    def _get_color_name(self, color_value):
        """根据颜色值获取颜色名称（包含百分比）"""
        # 标准色
        standard_color_map = {
            "#FFFFFF": "白色", "#000000": "黑色", "#EEECE1": "象牙白",
            "#1F497D": "深蓝", "#4F81BD": "蓝色", "#9BBB59": "绿色",
            "#8064A2": "紫色", "#C0504D": "红色", "#F79646": "橙色",
            "#FFC000": "黄色"
        }
        
        # 主题色（包含百分比）
        theme_color_map = {
            # 灰度
            "#F2F2F2": "灰色-90%", "#D9D9D9": "灰色-80%", "#BFBFBF": "灰色-70%",
            "#A6A6A6": "灰色-60%", "#808080": "灰色-50%", "#595959": "灰色-40%",
            "#404040": "灰色-30%", "#262626": "灰色-20%", "#0D0D0D": "灰色-10%",
            # 蓝色系
            "#E7F3FF": "蓝色-90%", "#C6E0FF": "蓝色-80%", "#9DC2FF": "蓝色-70%",
            "#6EA3FF": "蓝色-60%", "#4A86E8": "蓝色-50%", "#3D5FCC": "蓝色-40%",
            "#27408B": "蓝色-30%", "#1A3D8C": "蓝色-25%", "#0D1F5C": "蓝色-20%", "#000033": "蓝色-10%",
            # 橙色系
            "#FFF4E6": "橙色-90%", "#FFE0B2": "橙色-80%", "#FFCC80": "橙色-70%",
            "#FFB74D": "橙色-60%", "#FFA726": "橙色-50%", "#FF9800": "橙色-40%",
            "#FB8C00": "橙色-35%", "#F57C00": "橙色-30%", "#EF6C00": "橙色-25%", "#E65100": "橙色-20%",
            # 绿色系
            "#E8F5E9": "绿色-90%", "#C8E6C9": "绿色-80%", "#A5D6A7": "绿色-70%",
            "#81C784": "绿色-60%", "#66BB6A": "绿色-50%", "#4CAF50": "绿色-40%",
            "#43A047": "绿色-35%", "#388E3C": "绿色-30%", "#2E7D32": "绿色-25%", "#1B5E20": "绿色-20%",
            # 红色系
            "#FFEBEE": "红色-90%", "#FFCDD2": "红色-80%", "#EF9A9A": "红色-70%",
            "#E57373": "红色-60%", "#EF5350": "红色-50%", "#F44336": "红色-40%",
            "#E53935": "红色-35%", "#D32F2F": "红色-30%", "#C62828": "红色-25%", "#B71C1C": "红色-20%",
            # 紫色系
            "#F3E5F5": "紫色-90%", "#E1BEE7": "紫色-80%", "#CE93D8": "紫色-70%",
            "#BA68C8": "紫色-60%", "#AB47BC": "紫色-50%", "#9C27B0": "紫色-40%",
            "#8E24AA": "紫色-35%", "#7B1FA2": "紫色-30%", "#6A1B9A": "紫色-25%", "#4A148C": "紫色-20%"
        }
        
        # 合并所有颜色映射
        color_map = {**standard_color_map, **theme_color_map}
        
        # 先尝试精确匹配
        color_upper = color_value.upper()
        if color_upper in color_map:
            return color_map[color_upper]
        
        # 如果找不到，返回颜色值
        return color_value
    
    def get_color(self):
        """获取当前颜色值"""
        return self.current_color.name()
    
    def get_color_name(self):
        """获取当前颜色名称"""
        if self.color_combo.count() > 0:
            return self.color_combo.currentText()
        return self.current_color_name
