# -*- coding: utf-8 -*-
"""
块体属性集合编辑对话框
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QDialogButtonBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QWidget
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QIcon
from src.utils.ui_utils import get_app_icon


class BlockPropertiesSetDialog(QDialog):
    """块体属性集合编辑对话框"""
    def __init__(self, model=None, parent=None):
        super().__init__(parent)
        self.model = model
        self.setWindowTitle("块体属性集合编辑")
        self.setModal(True)
        self.setMinimumSize(600, 400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 存储块体属性数据（从模型加载或新建）
        if model and hasattr(model, 'blocks'):
            self.blocks = model.blocks.copy()  # 深拷贝
        else:
            self.blocks = []
        
        self.init_ui()
        self.update_table()
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # 表格
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["块体名称", "颜色(R, G, B)", "电阻率"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)
        
        # 按钮
        btn_layout = QHBoxLayout()
        
        self.add_btn = QPushButton("添加(A)")
        self.add_btn.clicked.connect(self.add_block)
        btn_layout.addWidget(self.add_btn)
        
        self.modify_btn = QPushButton("修改(M)")
        self.modify_btn.clicked.connect(self.modify_block)
        btn_layout.addWidget(self.modify_btn)
        
        btn_layout.addStretch()
        
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.on_ok_clicked)
        button_box.rejected.connect(self.reject)
        btn_layout.addWidget(button_box)
        
        layout.addLayout(btn_layout)
    
    def on_ok_clicked(self):
        """确定按钮点击，保存块体数据到模型"""
        if self.model and hasattr(self.model, 'blocks'):
            self.model.blocks = self.blocks.copy()  # 保存到模型
        self.accept()
    
    def update_table(self):
        """更新表格显示"""
        self.table.setRowCount(len(self.blocks))
        for i, block in enumerate(self.blocks):
            # 块体名称
            self.table.setItem(i, 0, QTableWidgetItem(block["name"]))
            
            # 颜色列：创建自定义widget显示颜色方块和RGB值
            color = block.get("color", (255, 255, 0))
            color_widget = QWidget()
            color_layout = QHBoxLayout(color_widget)
            color_layout.setContentsMargins(5, 2, 5, 2)
            color_layout.setSpacing(5)
            
            # 颜色方块
            color_label = QLabel()
            color_label.setFixedSize(20, 20)
            color_label.setStyleSheet(f"background-color: rgb({color[0]}, {color[1]}, {color[2]}); border: 1px solid black;")
            color_layout.addWidget(color_label)
            
            # RGB值文本
            color_str = f"({color[0]}, {color[1]}, {color[2]})"
            color_text = QLabel(color_str)
            color_layout.addWidget(color_text)
            color_layout.addStretch()
            
            self.table.setCellWidget(i, 1, color_widget)
            
            # 电阻率
            self.table.setItem(i, 2, QTableWidgetItem(str(block["resistivity"])))
    
    def add_block(self):
        """添加块体"""
        # 延迟导入避免循环导入
        from src.view.dialog.block_property_edit_dialog import BlockPropertyEditDialog
        dialog = BlockPropertyEditDialog(self)
        if dialog.exec():
            block_data = dialog.get_block_data()
            self.blocks.append(block_data)
            self.update_table()
            # 立即保存到模型
            if self.model and hasattr(self.model, 'blocks'):
                self.model.blocks = self.blocks.copy()
    
    def modify_block(self):
        """修改选中的块体"""
        current_row = self.table.currentRow()
        if current_row < 0 or current_row >= len(self.blocks):
            return
        
        # 延迟导入避免循环导入
        from src.view.dialog.block_property_edit_dialog import BlockPropertyEditDialog
        dialog = BlockPropertyEditDialog(self, block_data=self.blocks[current_row])
        if dialog.exec():
            block_data = dialog.get_block_data()
            self.blocks[current_row] = block_data
            self.update_table()
            # 立即保存到模型
            if self.model and hasattr(self.model, 'blocks'):
                self.model.blocks = self.blocks.copy()
    
    def get_block_names(self):
        """获取所有块体名称列表"""
        return [block["name"] for block in self.blocks]
    
    def get_blocks(self):
        """获取所有块体数据"""
        return self.blocks

