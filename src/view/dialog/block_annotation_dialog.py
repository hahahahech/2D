# -*- coding: utf-8 -*-
"""
块体标注编辑对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLabel,
    QPushButton, QDialogButtonBox, QComboBox,
    QSpinBox, QCheckBox, QHBoxLayout, QLineEdit
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon


class BlockAnnotationDialog(QDialog):
    """块体标注编辑对话框"""
    def __init__(self, model=None, parent=None):
        super().__init__(parent)
        self.model = model
        self.setWindowTitle("地层标注编辑")
        self.setModal(True)
        self.setMinimumSize(400, 200)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        self.block_name = ""
        self.annotation_font = "Times New Roman"
        self.font_size = 10
        self.draw_connection_line = False
        
        self.init_ui()
        self.load_blocks_from_model()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        
        # 块体名称
        name_layout = QHBoxLayout()
        self.name_combo = QComboBox()
        self.name_combo.setEditable(True)
        self.name_combo.setMinimumWidth(200)
        name_layout.addWidget(self.name_combo)
        
        # 三个点按钮
        self.name_browse_btn = QPushButton("...")
        self.name_browse_btn.setFixedWidth(30)
        self.name_browse_btn.clicked.connect(self.open_block_properties_set)
        name_layout.addWidget(self.name_browse_btn)
        
        form_layout.addRow("块体名称:", name_layout)
        
        # 标注字体
        self.font_combo = QComboBox()
        self.font_combo.setEditable(True)
        self.font_combo.addItems(["Times New Roman", "Arial", "宋体", "黑体", "微软雅黑"])
        self.font_combo.setCurrentText("Times New Roman")
        form_layout.addRow("标注字体:", self.font_combo)
        
        # 字体大小
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(10, 1000)
        self.font_size_spin.setValue(10)
        form_layout.addRow("字体大小:", self.font_size_spin)
        
        # 绘制连接线
        self.connection_line_check = QCheckBox()
        self.connection_line_check.setChecked(False)
        form_layout.addRow("绘制连接线:", self.connection_line_check)
        
        layout.addLayout(form_layout)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def load_blocks_from_model(self):
        """从模型中加载块体列表"""
        if self.model and hasattr(self.model, 'blocks'):
            # 只显示块体名称
            block_names = [block.get("name", "") for block in self.model.blocks if block.get("name")]
            self.name_combo.clear()
            self.name_combo.addItems(block_names)
    
    def open_block_properties_set(self):
        """打开块体属性集合编辑窗口"""
        # 延迟导入避免循环导入
        from src.view.dialog.block_properties_set_dialog import BlockPropertiesSetDialog
        dialog = BlockPropertiesSetDialog(self.model, self)
        if dialog.exec():
            # 更新块体名称下拉列表
            self.load_blocks_from_model()
            # 如果有块体，选择第一个
            if self.name_combo.count() > 0:
                self.name_combo.setCurrentIndex(0)
    
    def get_block_name(self):
        """获取块体名称"""
        return self.name_combo.currentText()
    
    def get_annotation_font(self):
        """获取标注字体"""
        return self.font_combo.currentText()
    
    def get_font_size(self):
        """获取字体大小"""
        return self.font_size_spin.value()
    
    def get_draw_connection_line(self):
        """获取是否绘制连接线"""
        return self.connection_line_check.isChecked()

