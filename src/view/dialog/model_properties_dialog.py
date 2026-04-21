# -*- coding: utf-8 -*-
"""
模型属性对话框
显示模型的属性信息（范围等）
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLabel,
    QPushButton, QDialogButtonBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon


class ModelPropertiesDialog(QDialog):
    """模型属性对话框"""
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        self.setWindowTitle("模型属性")
        self.setModal(True)
        self.setMinimumSize(400, 300)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # 模型范围信息
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        
        # 获取模型范围
        if hasattr(self.model, 'extent') and self.model.extent:
            extent = self.model.extent
            if len(extent) == 4:
                # 2D模型
                xmin, xmax, zmin, zmax = extent
                form_layout.addRow("X最小值 (m):", QLabel(f"{xmin:.2f}"))
                form_layout.addRow("X最大值 (m):", QLabel(f"{xmax:.2f}"))
                form_layout.addRow("Z最小值 (m):", QLabel(f"{zmin:.2f}"))
                form_layout.addRow("Z最大值 (m):", QLabel(f"{zmax:.2f}"))
            elif len(extent) == 6:
                # 3D模型
                xmin, xmax, ymin, ymax, zmin, zmax = extent
                form_layout.addRow("X最小值 (m):", QLabel(f"{xmin:.2f}"))
                form_layout.addRow("X最大值 (m):", QLabel(f"{xmax:.2f}"))
                form_layout.addRow("Y最小值 (m):", QLabel(f"{ymin:.2f}"))
                form_layout.addRow("Y最大值 (m):", QLabel(f"{ymax:.2f}"))
                form_layout.addRow("Z最小值 (m):", QLabel(f"{zmin:.2f}"))
                form_layout.addRow("Z最大值 (m):", QLabel(f"{zmax:.2f}"))
        else:
            form_layout.addRow("模型范围:", QLabel("未设置"))
        
        layout.addLayout(form_layout)
        
        # 添加提示信息
        info_label = QLabel("提示：模型范围已锁定，仅可通过新建工程修改。")
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: gray; font-size: 10pt;")
        layout.addWidget(info_label)
        
        # 按钮
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)

