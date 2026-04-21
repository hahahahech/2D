# -*- coding: utf-8 -*-
"""
标注线编辑对话框
"""
import os
import math
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QDialogButtonBox, QComboBox,
    QSpinBox, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QLineF
from PyQt6.QtGui import QPainter, QPen, QColor, QPolygonF, QIcon
from src.view.color_selector_widget import ColorSelectorWidget
from src.utils.ui_utils import get_app_icon


class ArrowPreviewWidget(QWidget):
    """箭头预览控件"""
    def __init__(self, parent=None, show_start_arrow=False):
        super().__init__(parent)
        self.setFixedSize(100, 30)
        self.arrow_type = "none"  # "none", "simple", "filled"
        self.arrow_size = 70
        self.line_style = "solid"  # "solid", "dashed", "dotted"
        self.line_width = 1
        self.line_color = QColor("#000000")
        self.show_start_arrow = show_start_arrow  # True表示显示在左端，False表示显示在右端
    
    def set_arrow_type(self, arrow_type):
        """设置箭头类型"""
        self.arrow_type = arrow_type
        self.update()
    
    def set_arrow_size(self, size):
        """设置箭头尺寸"""
        self.arrow_size = size
        self.update()
    
    def set_line_style(self, style):
        """设置线条样式"""
        self.line_style = style
        self.update()
    
    def set_line_width(self, width):
        """设置线宽"""
        self.line_width = width
        self.update()
    
    def set_line_color(self, color):
        """设置线条颜色"""
        self.line_color = QColor(color)
        self.update()
    
    def paintEvent(self, event):
        """绘制预览"""
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            # 设置画笔
            pen = QPen(self.line_color, self.line_width)
            if self.line_style == "dashed":
                pen.setStyle(Qt.PenStyle.DashLine)
            elif self.line_style == "dotted":
                pen.setStyle(Qt.PenStyle.DotLine)
            else:
                pen.setStyle(Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            
            # 绘制水平线
            center_y = self.height() // 2
            start_x = 10
            end_x = self.width() - 10
            
            # 绘制线条（使用QLineF以确保类型正确）
            painter.drawLine(QLineF(float(start_x), float(center_y), float(end_x), float(center_y)))
            
            # 绘制箭头（如果有）
            if self.arrow_type != "none":
                # 计算箭头大小（像素）
                arrow_pixel_size = max(5, min(20, self.arrow_size / 10))
                
                if self.arrow_type == "simple" or self.arrow_type == "filled":
                    angle = math.radians(45)
                    dx = arrow_pixel_size * math.cos(angle)
                    dy = arrow_pixel_size * math.sin(angle)
                    
                    if self.show_start_arrow:
                        # 在左端绘制箭头（起始端）
                        arrow_x = float(start_x)
                        arrow_y = float(center_y)
                        
                        if self.arrow_type == "filled":
                            # 填充箭头（指向右）
                            arrow_points = [
                                QPointF(arrow_x, arrow_y),
                                QPointF(arrow_x + dx, arrow_y - dy),
                                QPointF(arrow_x + dx * 0.5, arrow_y),
                                QPointF(arrow_x + dx, arrow_y + dy)
                            ]
                            painter.setBrush(self.line_color)
                            painter.drawPolygon(QPolygonF(arrow_points))
                        else:
                            # 简单箭头（两条线，指向右）- 使用QLineF
                            painter.drawLine(QLineF(arrow_x, arrow_y, arrow_x + dx, arrow_y - dy))
                            painter.drawLine(QLineF(arrow_x, arrow_y, arrow_x + dx, arrow_y + dy))
                    else:
                        # 在右端绘制箭头（终止端）
                        arrow_x = float(end_x)
                        arrow_y = float(center_y)
                        
                        if self.arrow_type == "filled":
                            # 填充箭头（指向左）
                            arrow_points = [
                                QPointF(arrow_x, arrow_y),
                                QPointF(arrow_x - dx, arrow_y - dy),
                                QPointF(arrow_x - dx * 0.5, arrow_y),
                                QPointF(arrow_x - dx, arrow_y + dy)
                            ]
                            painter.setBrush(self.line_color)
                            painter.drawPolygon(QPolygonF(arrow_points))
                        else:
                            # 简单箭头（两条线，指向左）- 使用QLineF
                            painter.drawLine(QLineF(arrow_x, arrow_y, arrow_x - dx, arrow_y - dy))
                            painter.drawLine(QLineF(arrow_x, arrow_y, arrow_x - dx, arrow_y + dy))
        finally:
            painter.end()


class AnnotationLineEditDialog(QDialog):
    """标注线编辑对话框"""
    def __init__(self, parent=None, annotation_data=None):
        super().__init__(parent)
        self.setWindowTitle("标注线编辑")
        self.setModal(True)
        self.setMinimumSize(400, 350)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 初始化数据
        if annotation_data:
            self.line_width = annotation_data.get("line_width", 1)
            self.color = annotation_data.get("color", "#000000")
            self.line_style = annotation_data.get("line_style", "solid")
            self.start_arrow_type = annotation_data.get("start_arrow_type", "none")
            self.start_arrow_size = annotation_data.get("start_arrow_size", 70)
            self.end_arrow_type = annotation_data.get("end_arrow_type", "simple")
            self.end_arrow_size = annotation_data.get("end_arrow_size", 70)
        else:
            self.line_width = 1
            self.color = "#000000"
            self.line_style = "solid"
            self.start_arrow_type = "none"
            self.start_arrow_size = 70
            self.end_arrow_type = "simple"
            self.end_arrow_size = 70
        
        self.init_ui()
        self.update_previews()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # ========== 标注线宽和颜色 ==========
        width_color_layout = QHBoxLayout()
        
        # 标注线宽
        width_label = QLabel("标注线宽:")
        self.width_spin = QSpinBox()
        self.width_spin.setMinimum(1)
        self.width_spin.setMaximum(20)
        self.width_spin.setValue(self.line_width)
        self.width_spin.valueChanged.connect(self.on_width_changed)
        
        width_layout = QHBoxLayout()
        width_layout.addWidget(width_label)
        width_layout.addWidget(self.width_spin)
        width_layout.addStretch()
        
        # 颜色
        color_label = QLabel("颜色:")
        self.color_selector = ColorSelectorWidget()
        self.color_selector.set_color(self.color, "黑色")
        self.color_selector.colorChanged.connect(self.on_color_changed)
        
        color_layout = QHBoxLayout()
        color_layout.addWidget(color_label)
        color_layout.addWidget(self.color_selector)
        color_layout.addStretch()
        
        width_color_layout.addLayout(width_layout)
        width_color_layout.addLayout(color_layout)
        layout.addLayout(width_color_layout)
        
        # ========== 画线风格 ==========
        style_label = QLabel("画线风格:")
        self.style_combo = QComboBox()
        self.style_combo.addItems(["实线", "虚线", "点线"])
        style_map = {"solid": "实线", "dashed": "虚线", "dotted": "点线"}
        self.style_combo.setCurrentText(style_map.get(self.line_style, "实线"))
        self.style_combo.currentTextChanged.connect(self.on_style_changed)
        
        style_layout = QHBoxLayout()
        style_layout.addWidget(style_label)
        style_layout.addWidget(self.style_combo)
        style_layout.addStretch()
        layout.addLayout(style_layout)
        
        # ========== 起始端箭头 ==========
        start_arrow_label = QLabel("起始端箭头:")
        self.start_arrow_preview = ArrowPreviewWidget(show_start_arrow=True)
        self.start_arrow_combo = QComboBox()
        self.start_arrow_combo.addItems(["无", "简单箭头", "填充箭头"])
        arrow_map = {"none": "无", "simple": "简单箭头", "filled": "填充箭头"}
        self.start_arrow_combo.setCurrentText(arrow_map.get(self.start_arrow_type, "无"))
        self.start_arrow_combo.currentTextChanged.connect(self.on_start_arrow_type_changed)
        
        start_size_label = QLabel("尺寸:")
        self.start_size_spin = QSpinBox()
        self.start_size_spin.setMinimum(10)
        self.start_size_spin.setMaximum(200)
        self.start_size_spin.setValue(self.start_arrow_size)
        self.start_size_spin.valueChanged.connect(self.on_start_arrow_size_changed)
        
        start_arrow_layout = QHBoxLayout()
        start_arrow_layout.addWidget(start_arrow_label)
        start_arrow_layout.addWidget(self.start_arrow_preview)
        start_arrow_layout.addWidget(self.start_arrow_combo)
        start_arrow_layout.addWidget(start_size_label)
        start_arrow_layout.addWidget(self.start_size_spin)
        start_arrow_layout.addStretch()
        layout.addLayout(start_arrow_layout)
        
        # ========== 终止端箭头 ==========
        end_arrow_label = QLabel("终止端箭头:")
        self.end_arrow_preview = ArrowPreviewWidget(show_start_arrow=False)
        self.end_arrow_combo = QComboBox()
        self.end_arrow_combo.addItems(["无", "简单箭头", "填充箭头"])
        self.end_arrow_combo.setCurrentText(arrow_map.get(self.end_arrow_type, "简单箭头"))
        self.end_arrow_combo.currentTextChanged.connect(self.on_end_arrow_type_changed)
        
        end_size_label = QLabel("尺寸:")
        self.end_size_spin = QSpinBox()
        self.end_size_spin.setMinimum(10)
        self.end_size_spin.setMaximum(200)
        self.end_size_spin.setValue(self.end_arrow_size)
        self.end_size_spin.valueChanged.connect(self.on_end_arrow_size_changed)
        
        end_arrow_layout = QHBoxLayout()
        end_arrow_layout.addWidget(end_arrow_label)
        end_arrow_layout.addWidget(self.end_arrow_preview)
        end_arrow_layout.addWidget(self.end_arrow_combo)
        end_arrow_layout.addWidget(end_size_label)
        end_arrow_layout.addWidget(self.end_size_spin)
        end_arrow_layout.addStretch()
        layout.addLayout(end_arrow_layout)
        
        # ========== 按钮 ==========
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        
        # 设置按钮文本
        ok_button = button_box.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button:
            ok_button.setText("确定(O)")
        cancel_button = button_box.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel_button:
            cancel_button.setText("取消(C)")
        
        layout.addStretch()
        layout.addWidget(button_box)
    
    def on_width_changed(self, value):
        """线宽改变"""
        self.line_width = value
        self.update_previews()
    
    def on_color_changed(self, color):
        """颜色改变"""
        self.color = color
        self.update_previews()
    
    def on_style_changed(self, text):
        """线条样式改变"""
        style_map = {"实线": "solid", "虚线": "dashed", "点线": "dotted"}
        self.line_style = style_map.get(text, "solid")
        self.update_previews()
    
    def on_start_arrow_type_changed(self, text):
        """起始端箭头类型改变"""
        arrow_map = {"无": "none", "简单箭头": "simple", "填充箭头": "filled"}
        self.start_arrow_type = arrow_map.get(text, "none")
        self.update_previews()
    
    def on_start_arrow_size_changed(self, value):
        """起始端箭头尺寸改变"""
        self.start_arrow_size = value
        self.update_previews()
    
    def on_end_arrow_type_changed(self, text):
        """终止端箭头类型改变"""
        arrow_map = {"无": "none", "简单箭头": "simple", "填充箭头": "filled"}
        self.end_arrow_type = arrow_map.get(text, "simple")
        self.update_previews()
    
    def on_end_arrow_size_changed(self, value):
        """终止端箭头尺寸改变"""
        self.end_arrow_size = value
        self.update_previews()
    
    def update_previews(self):
        """更新预览"""
        # 更新起始端箭头预览
        self.start_arrow_preview.set_line_width(self.line_width)
        self.start_arrow_preview.set_line_color(self.color)
        self.start_arrow_preview.set_line_style(self.line_style)
        self.start_arrow_preview.set_arrow_type(self.start_arrow_type)
        self.start_arrow_preview.set_arrow_size(self.start_arrow_size)
        
        # 更新终止端箭头预览
        self.end_arrow_preview.set_line_width(self.line_width)
        self.end_arrow_preview.set_line_color(self.color)
        self.end_arrow_preview.set_line_style(self.line_style)
        self.end_arrow_preview.set_arrow_type(self.end_arrow_type)
        self.end_arrow_preview.set_arrow_size(self.end_arrow_size)
    
    def get_annotation_data(self):
        """获取标注线数据"""
        return {
            "line_width": self.line_width,
            "color": self.color,
            "line_style": self.line_style,
            "start_arrow_type": self.start_arrow_type,
            "start_arrow_size": self.start_arrow_size,
            "end_arrow_type": self.end_arrow_type,
            "end_arrow_size": self.end_arrow_size
        }

