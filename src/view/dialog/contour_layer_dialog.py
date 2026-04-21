# -*- coding: utf-8 -*-
"""
等值线图层参数设置对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QDialogButtonBox, QDoubleSpinBox, QCheckBox, QComboBox, QHBoxLayout,
    QFileDialog, QLabel
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon
from src.utils.ui_utils import get_app_icon


class ContourLayerDialog(QDialog):
    """等值线图层参数设置对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("等值线图层")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.setWindowIcon(get_app_icon())
        
        self.grid_file_path = None
        
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        # 图层名
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("请输入图层名称")
        form_layout.addRow("图层名:", self.name_input)
        
        # 网格文件
        file_layout = QHBoxLayout()
        self.file_input = QLineEdit()
        self.file_input.setReadOnly(True)
        self.file_btn = QPushButton("...")
        self.file_btn.setFixedWidth(30)
        self.file_btn.clicked.connect(self.select_grid_file)
        file_layout.addWidget(self.file_input)
        file_layout.addWidget(self.file_btn)
        form_layout.addRow("网格文件:", file_layout)
        
        # 网格最大值
        self.max_value_spin = QDoubleSpinBox()
        self.max_value_spin.setRange(-1000000.0, 1000000.0)
        self.max_value_spin.setDecimals(6)
        self.max_value_spin.setValue(0.0)
        form_layout.addRow("网格最大值:", self.max_value_spin)
        
        # 网格最小值
        self.min_value_spin = QDoubleSpinBox()
        self.min_value_spin.setRange(-1000000.0, 1000000.0)
        self.min_value_spin.setDecimals(6)
        self.min_value_spin.setValue(0.0)
        form_layout.addRow("网格最小值:", self.min_value_spin)
        
        # 最小X
        self.min_x_spin = QDoubleSpinBox()
        self.min_x_spin.setRange(-1000000.0, 1000000.0)
        self.min_x_spin.setDecimals(2)
        self.min_x_spin.setValue(0.0)
        form_layout.addRow("最小X:", self.min_x_spin)
        
        # 最大Z
        self.max_z_spin = QDoubleSpinBox()
        self.max_z_spin.setRange(-1000000.0, 1000000.0)
        self.max_z_spin.setDecimals(2)
        self.max_z_spin.setValue(0.0)
        form_layout.addRow("最大Z:", self.max_z_spin)
        
        # 宽度
        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(0.0, 1000000.0)
        self.width_spin.setDecimals(2)
        self.width_spin.setValue(0.0)
        form_layout.addRow("宽度:", self.width_spin)
        
        # 深度
        self.depth_spin = QDoubleSpinBox()
        self.depth_spin.setRange(0.0, 1000000.0)
        self.depth_spin.setDecimals(2)
        self.depth_spin.setValue(0.0)
        form_layout.addRow("深度:", self.depth_spin)
        
        # 填充颜色表
        color_layout = QHBoxLayout()
        self.color_preview = QLabel()
        self.color_preview.setFixedHeight(20)
        self.color_preview.setStyleSheet("background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 blue, stop:0.5 green, stop:1 red);")
        self.color_combo = QComboBox()
        self.color_combo.addItems(["Rainbow", "Gray", "Hot", "Cool", "Jet"])
        self.color_combo.setCurrentText("Rainbow")
        self.color_btn = QPushButton("...")
        self.color_btn.setFixedWidth(30)
        color_layout.addWidget(self.color_preview)
        color_layout.addWidget(self.color_combo)
        color_layout.addWidget(self.color_btn)
        form_layout.addRow("填充颜色表:", color_layout)
        
        # 等值线间隔
        interval_layout = QHBoxLayout()
        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0.000001, 1000000.0)
        self.interval_spin.setDecimals(6)
        self.interval_spin.setValue(1.0)
        self.show_colorbar_check = QCheckBox("显示色标")
        interval_layout.addWidget(self.interval_spin)
        interval_layout.addStretch()
        interval_layout.addWidget(self.show_colorbar_check)
        form_layout.addRow("等值线间隔:", interval_layout)
        
        layout.addLayout(form_layout)
        layout.addStretch()
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def select_grid_file(self):
        """选择网格文件"""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "选择网格文件",
            "",
            "所有文件 (*.*)"
        )
        if filepath:
            self.grid_file_path = filepath
            self.file_input.setText(filepath)
    
    def get_layer_data(self):
        """获取图层数据"""
        return {
            "name": self.name_input.text().strip(),
            "grid_file": self.grid_file_path,
            "max_value": self.max_value_spin.value(),
            "min_value": self.min_value_spin.value(),
            "min_x": self.min_x_spin.value(),
            "max_z": self.max_z_spin.value(),
            "width": self.width_spin.value(),
            "depth": self.depth_spin.value(),
            "color_table": self.color_combo.currentText(),
            "contour_interval": self.interval_spin.value(),
            "show_colorbar": self.show_colorbar_check.isChecked()
        }


