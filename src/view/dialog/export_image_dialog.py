# -*- coding: utf-8 -*-
"""
导出剖面图像文件对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QDialogButtonBox, QFormLayout,
    QFileDialog
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QDoubleValidator, QIcon
from src.utils.ui_utils import get_app_icon


class ExportImageDialog(QDialog):
    """导出剖面图像文件对话框"""
    def __init__(self, model=None, parent=None):
        super().__init__(parent)
        self.model = model
        self.setWindowTitle("导出剖面图像文件")
        self.setModal(True)
        self.setMinimumSize(500, 200)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 获取模型范围
        if model and hasattr(model, 'extent'):
            xmin, xmax, zmin, zmax = model.extent
        else:
            xmin, xmax, zmin, zmax = 0.0, 100.0, 0.0, 100.0
        
        self.init_ui(xmin, xmax, zmin, zmax)
    
    def init_ui(self, default_min_x, default_max_x, default_min_z, default_max_z):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(15, 15, 15, 15)
        
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        
        # 图像文件路径
        file_layout = QHBoxLayout()
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setPlaceholderText("选择保存路径...")
        file_layout.addWidget(self.file_path_edit)
        
        self.browse_btn = QPushButton("...")
        self.browse_btn.setFixedWidth(40)
        self.browse_btn.clicked.connect(self.browse_file)
        file_layout.addWidget(self.browse_btn)
        
        form_layout.addRow("图像文件:", file_layout)
        
        # 坐标范围（两行两列）
        coord_layout = QHBoxLayout()
        
        # 第一列：最小X和最小Z
        left_col = QVBoxLayout()
        min_x_layout = QHBoxLayout()
        min_x_layout.addWidget(QLabel("最小X:"))
        self.min_x_edit = QLineEdit()
        self.min_x_edit.setText(f"{default_min_x:.2f}")
        validator = QDoubleValidator()
        self.min_x_edit.setValidator(validator)
        min_x_layout.addWidget(self.min_x_edit)
        left_col.addLayout(min_x_layout)
        
        min_z_layout = QHBoxLayout()
        min_z_layout.addWidget(QLabel("最小Z:"))
        self.min_z_edit = QLineEdit()
        self.min_z_edit.setText(f"{default_min_z:.2f}")
        self.min_z_edit.setValidator(validator)
        min_z_layout.addWidget(self.min_z_edit)
        left_col.addLayout(min_z_layout)
        
        # 第二列：最大X和最大Z
        right_col = QVBoxLayout()
        max_x_layout = QHBoxLayout()
        max_x_layout.addWidget(QLabel("最大X:"))
        self.max_x_edit = QLineEdit()
        self.max_x_edit.setText(f"{default_max_x:.2f}")
        self.max_x_edit.setValidator(validator)
        max_x_layout.addWidget(self.max_x_edit)
        right_col.addLayout(max_x_layout)
        
        max_z_layout = QHBoxLayout()
        max_z_layout.addWidget(QLabel("最大Z:"))
        self.max_z_edit = QLineEdit()
        self.max_z_edit.setText(f"{default_max_z:.2f}")
        self.max_z_edit.setValidator(validator)
        max_z_layout.addWidget(self.max_z_edit)
        right_col.addLayout(max_z_layout)
        
        coord_layout.addLayout(left_col)
        coord_layout.addLayout(right_col)
        
        form_layout.addRow("坐标范围:", coord_layout)
        
        layout.addLayout(form_layout)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.on_ok_clicked)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def browse_file(self):
        """浏览文件对话框"""
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "保存图像文件",
            "",
            "PNG图像文件 (*.png);;所有文件 (*.*)"
        )
        if filepath:
            # 如果没有扩展名，自动添加.png
            if not filepath.lower().endswith('.png'):
                filepath += '.png'
            self.file_path_edit.setText(filepath)
    
    def on_ok_clicked(self):
        """确定按钮点击"""
        # 验证文件路径
        filepath = self.file_path_edit.text().strip()
        if not filepath:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "警告", "请选择图像文件保存路径")
            return
        
        # 如果没有扩展名，自动添加.png
        if not filepath.lower().endswith('.png'):
            filepath += '.png'
        
        # 验证坐标范围
        try:
            min_x = float(self.min_x_edit.text())
            max_x = float(self.max_x_edit.text())
            min_z = float(self.min_z_edit.text())
            max_z = float(self.max_z_edit.text())
            
            if min_x >= max_x:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "警告", "最小X必须小于最大X")
                return
            
            if min_z >= max_z:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "警告", "最小Z必须小于最大Z")
                return
        except ValueError:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "警告", "请输入有效的坐标值")
            return
        
        self.filepath = filepath
        self.min_x = min_x
        self.max_x = max_x
        self.min_z = min_z
        self.max_z = max_z
        
        self.accept()
    
    def get_export_params(self):
        """获取导出参数"""
        return {
            'filepath': getattr(self, 'filepath', ''),
            'min_x': getattr(self, 'min_x', 0.0),
            'max_x': getattr(self, 'max_x', 100.0),
            'min_z': getattr(self, 'min_z', 0.0),
            'max_z': getattr(self, 'max_z', 100.0)
        }


