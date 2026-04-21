# -*- coding: utf-8 -*-
"""
比例尺图层参数设置对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDialogButtonBox, QSpinBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon


class ScaleLayerDialog(QDialog):
    """比例尺图层参数设置对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("比例尺图层参数设置")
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
        
        # 单位长度
        self.unit_length_spin = QSpinBox()
        self.unit_length_spin.setRange(1, 100000)
        self.unit_length_spin.setValue(300)
        form_layout.addRow("单位长度:", self.unit_length_spin)
        
        # 分段数目
        self.segments_spin = QSpinBox()
        self.segments_spin.setRange(1, 100)
        self.segments_spin.setValue(4)
        form_layout.addRow("分段数目:", self.segments_spin)
        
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
            "name": self.name_input.text().strip(),
            "unit_length": self.unit_length_spin.value(),
            "segments": self.segments_spin.value()
        }


