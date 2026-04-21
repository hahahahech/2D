# -*- coding: utf-8 -*-
"""
块体属性编辑对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLabel,
    QPushButton, QDialogButtonBox, QComboBox,
    QDoubleSpinBox, QLineEdit, QHBoxLayout, QColorDialog
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon
from src.utils.ui_utils import get_app_icon


class BlockPropertyEditDialog(QDialog):
    """块体属性编辑对话框"""
    def __init__(self, parent=None, block_data=None):
        super().__init__(parent)
        self.setWindowTitle("块体属性编辑")
        self.setModal(True)
        self.setMinimumSize(500, 350)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 初始化数据
        if block_data:
            self.block_name = block_data.get("name", "")
            self.color = block_data.get("color", (255, 255, 0))  # 默认黄色
            self.resistivity = block_data.get("resistivity", 100.0)
            self.gradient_x = block_data.get("gradient_x", 0.0)
            self.gradient_y = block_data.get("gradient_y", 0.0)
            self.gradient_z = block_data.get("gradient_z", 0.0)
            self.variance = block_data.get("variance", 0.0)
        else:
            self.block_name = ""
            self.color = (255, 255, 0)  # 默认黄色
            self.resistivity = 100.0
            self.gradient_x = 0.0
            self.gradient_y = 0.0
            self.gradient_z = 0.0
            self.variance = 0.0
        
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        
        # 块体名称
        self.name_edit = QLineEdit()
        self.name_edit.setText(self.block_name)
        form_layout.addRow("块体名称:", self.name_edit)
        
        # 颜色（使用颜色选择器）
        color_layout = QHBoxLayout()
        # 颜色显示框（可点击）
        self.color_label = QLabel()
        self.color_label.setFixedSize(30, 30)
        self.color_label.setStyleSheet(f"background-color: rgb({self.color[0]}, {self.color[1]}, {self.color[2]}); border: 1px solid black;")
        self.color_label.mousePressEvent = self.on_color_label_clicked
        color_layout.addWidget(self.color_label)
        color_layout.addStretch()
        form_layout.addRow("颜色:", color_layout)
        
        # 数值属性表格标题
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("基本数值"))
        header_layout.addWidget(QLabel("X方向梯度"))
        header_layout.addWidget(QLabel("Y方向梯度"))
        header_layout.addWidget(QLabel("Z方向梯度"))
        header_layout.addWidget(QLabel("方差"))
        form_layout.addRow("", header_layout)
        
        # 电阻率行
        resistivity_layout = QHBoxLayout()
        self.resistivity_spin = QDoubleSpinBox()
        self.resistivity_spin.setRange(0.1, 1e6)
        self.resistivity_spin.setValue(self.resistivity)
        self.resistivity_spin.setDecimals(1)
        resistivity_layout.addWidget(self.resistivity_spin)
        
        # 梯度输入框
        self.gradient_x_spin = QDoubleSpinBox()
        self.gradient_x_spin.setRange(-1e6, 1e6)
        self.gradient_x_spin.setValue(self.gradient_x)
        self.gradient_x_spin.setDecimals(2)
        resistivity_layout.addWidget(self.gradient_x_spin)
        
        self.gradient_y_spin = QDoubleSpinBox()
        self.gradient_y_spin.setRange(-1e6, 1e6)
        self.gradient_y_spin.setValue(self.gradient_y)
        self.gradient_y_spin.setDecimals(2)
        resistivity_layout.addWidget(self.gradient_y_spin)
        
        self.gradient_z_spin = QDoubleSpinBox()
        self.gradient_z_spin.setRange(-1e6, 1e6)
        self.gradient_z_spin.setValue(self.gradient_z)
        self.gradient_z_spin.setDecimals(2)
        resistivity_layout.addWidget(self.gradient_z_spin)
        
        self.variance_spin = QDoubleSpinBox()
        self.variance_spin.setRange(0, 1e6)
        self.variance_spin.setValue(self.variance)
        self.variance_spin.setDecimals(2)
        resistivity_layout.addWidget(self.variance_spin)
        
        form_layout.addRow("电阻率:", resistivity_layout)
        
        layout.addLayout(form_layout)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def on_color_label_clicked(self, event):
        """点击颜色标签打开颜色选择器"""
        color = QColorDialog.getColor(QColor(*self.color), self, "选择颜色")
        if color.isValid():
            self.color = (color.red(), color.green(), color.blue())
            self.color_label.setStyleSheet(f"background-color: rgb({self.color[0]}, {self.color[1]}, {self.color[2]}); border: 1px solid black;")
    
    def get_block_data(self):
        """获取块体数据"""
        return {
            "name": self.name_edit.text(),
            "color": self.color,
            "resistivity": self.resistivity_spin.value(),
            "gradient_x": self.gradient_x_spin.value(),
            "gradient_y": self.gradient_y_spin.value(),
            "gradient_z": self.gradient_z_spin.value(),
            "variance": self.variance_spin.value()
        }

