# -*- coding: utf-8 -*-
"""
图像图层参数设置对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QDialogButtonBox, QDoubleSpinBox, QFileDialog
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon
import numpy as np
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
try:
    import matplotlib.image as mpimg
    HAS_MPL_IMG = True
except ImportError:
    HAS_MPL_IMG = False


class ImageLayerDialog(QDialog):
    """图像图层参数设置对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("图像图层")
        self.setModal(True)
        self.setMinimumWidth(400)
        self.setWindowIcon(get_app_icon())
        
        self.image_file_path = None
        
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        # 图层名
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("请输入图层名称")
        form_layout.addRow("图层名:", self.name_input)
        
        # 图像文件
        file_layout = QVBoxLayout()
        self.file_input = QLineEdit()
        self.file_input.setReadOnly(True)
        self.file_btn = QPushButton("...")
        self.file_btn.setFixedWidth(30)
        self.file_btn.clicked.connect(self.select_image_file)
        
        file_h_layout = QVBoxLayout()
        file_h_layout.addWidget(self.file_input)
        file_h_layout.addWidget(self.file_btn)
        file_layout.addLayout(file_h_layout)
        
        form_layout.addRow("图像文件:", self.file_input)
        form_layout.addRow("", self.file_btn)
        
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
        
        layout.addLayout(form_layout)
        layout.addStretch()
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def select_image_file(self):
        """选择图像文件并自动读取图片参数"""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "选择图像文件",
            "",
            "图像文件 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;所有文件 (*.*)"
        )
        if filepath:
            self.image_file_path = filepath
            self.file_input.setText(filepath)
            
            # 自动读取图片尺寸
            self._load_image_dimensions(filepath)
    
    def _load_image_dimensions(self, filepath):
        """读取图片尺寸并自动填充参数"""
        try:
            # 尝试使用PIL读取图片尺寸
            if HAS_PIL:
                img = Image.open(filepath)
                img_width_pixels, img_height_pixels = img.size
            elif HAS_MPL_IMG:
                # 使用matplotlib读取图片尺寸
                img = mpimg.imread(filepath)
                if len(img.shape) >= 2:
                    img_height_pixels, img_width_pixels = img.shape[0], img.shape[1]
                else:
                    raise ValueError("无法读取图片尺寸")
            else:
                # 如果都没有，尝试使用numpy和matplotlib的imread
                try:
                    img = mpimg.imread(filepath)
                    if len(img.shape) >= 2:
                        img_height_pixels, img_width_pixels = img.shape[0], img.shape[1]
                    else:
                        raise ValueError("无法读取图片尺寸")
                except:
                    raise ValueError("无法读取图片，请确保已安装PIL或matplotlib")
            
            # 尝试从父窗口获取模型范围（如果有）
            model_extent = None
            parent = self.parent()
            if parent:
                # 如果是图层管理对话框
                if hasattr(parent, 'model') and hasattr(parent.model, 'extent'):
                    model_extent = parent.model.extent
                # 如果有main_window引用
                elif hasattr(parent, 'main_window'):
                    main_window = parent.main_window
                    if hasattr(main_window, 'model_2d') and hasattr(main_window.model_2d, 'extent'):
                        model_extent = main_window.model_2d.extent
            
            # 计算合适的显示尺寸（保持宽高比）
            if model_extent:
                xmin, xmax, zmin, zmax = model_extent
                model_width = xmax - xmin
                model_depth = zmax - zmin
                
                # 使用模型范围的30%作为默认显示大小（保持宽高比）
                default_size_ratio = 0.3
                default_width = model_width * default_size_ratio
                default_depth = default_width * (img_height_pixels / img_width_pixels)
                
                # 如果深度超过模型深度，则按深度缩放
                if default_depth > model_depth * default_size_ratio:
                    default_depth = model_depth * default_size_ratio
                    default_width = default_depth * (img_width_pixels / img_height_pixels)
                
                # 自动填充参数
                self.width_spin.setValue(default_width)
                self.depth_spin.setValue(default_depth)
                
                # 居中放置图像
                self.min_x_spin.setValue(xmin + (model_width - default_width) / 2)
                self.max_z_spin.setValue(zmax - (model_depth - default_depth) / 2)
            else:
                # 如果没有模型范围，使用像素尺寸（假设1像素=1单位）
                self.width_spin.setValue(float(img_width_pixels))
                self.depth_spin.setValue(float(img_height_pixels))
                self.min_x_spin.setValue(0.0)
                self.max_z_spin.setValue(0.0)
            
        except Exception as e:
            # 如果读取失败，设置默认值
            print(f"读取图片尺寸失败: {e}")
            # 保持用户已经输入的参数不变
    
    def get_layer_data(self):
        """获取图层数据"""
        return {
            "name": self.name_input.text().strip(),
            "image_file": self.image_file_path,
            "min_x": self.min_x_spin.value(),
            "max_z": self.max_z_spin.value(),
            "width": self.width_spin.value(),
            "depth": self.depth_spin.value()
        }

