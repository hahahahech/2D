# -*- coding: utf-8 -*-
"""
图例图层参数设置对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDialogButtonBox, QSpinBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon


class LegendLayerDialog(QDialog):
    """图例图层参数设置对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("图例图层参数设置")
        self.setModal(True)
        self.setMinimumWidth(400)
        self.setWindowIcon(get_app_icon())
        
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        # 图层名
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("请输入图层名称")
        form_layout.addRow("图层名:", self.name_input)
        
        # 显示列数
        self.columns_spin = QSpinBox()
        self.columns_spin.setRange(1, 10)
        self.columns_spin.setValue(1)
        form_layout.addRow("显示列数:", self.columns_spin)
        
        layout.addLayout(form_layout)
        layout.addStretch()
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def get_layer_data(self):
        """获取图层数据"""
        return {
            "name": self.name_input.text().strip() or "图例图层",
            "columns": self.columns_spin.value()
        }


