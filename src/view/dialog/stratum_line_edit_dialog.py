# -*- coding: utf-8 -*-
"""
地层线编辑对话框
"""
import csv
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QDialogButtonBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QComboBox,
    QFileDialog, QMessageBox, QWidget
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QIcon
from src.view.color_selector_widget import ColorSelectorWidget
from src.utils.ui_utils import get_app_icon


class StratumLineEditDialog(QDialog):
    """地层线编辑对话框"""
    def __init__(self, parent=None, line_data=None):
        super().__init__(parent)
        self.setWindowTitle("地层线编辑")
        self.setModal(True)
        self.setMinimumSize(500, 400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 颜色选项（中文名称和对应的颜色值）
        self.color_options = {
            "黑色": "#000000",
            "白色": "#FFFFFF",
            "红色": "#FF0000",
            "绿色": "#00FF00",
            "蓝色": "#0000FF",
            "黄色": "#FFFF00",
            "青色": "#00FFFF",
            "品红": "#FF00FF",
            "橙色": "#FFA500",
            "紫色": "#800080",
            "棕色": "#A52A2A",
            "粉色": "#FFC0CB",
            "灰色": "#808080",
            "深红": "#8B0000",
            "深绿": "#006400",
            "深蓝": "#00008B"
        }
        
        # 初始化数据
        if line_data:
            self.color_name = self._get_color_name(line_data.get("color", "#FF0000"))
            draw_mode = line_data.get("draw_mode", "polyline")
            # 兼容 "b-spline" 和 "spline"
            if draw_mode in ["b-spline", "spline"]:
                self.draw_mode = "b-spline"
            else:
                self.draw_mode = "polyline"
            self.points = line_data.get("points", [])
        else:
            self.color_name = "黑色"
            self.draw_mode = "polyline"
            self.points = []
        
        self.init_ui()
        self.update_table()
    
    def _get_color_name(self, color_value):
        """根据颜色值获取颜色名称"""
        # 归一化颜色值（去除#，转大写）
        color_value = color_value.upper().replace("#", "")
        if len(color_value) == 6:
            color_value = "#" + color_value
        
        # 查找匹配的颜色
        for name, value in self.color_options.items():
            if value.upper() == color_value.upper():
                return name
        
        # 如果没有找到，返回第一个
        return "黑色"
    
    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # ========== 顶部控制区域 ==========
        top_layout = QHBoxLayout()
        
        # 颜色选择（使用Office风格颜色选择器）
        color_label = QLabel("颜色:")
        self.color_selector = ColorSelectorWidget()
        # 设置初始颜色
        initial_color = self.color_options.get(self.color_name, "#000000")
        self.color_selector.set_color(initial_color, self.color_name)
        self.color_selector.colorChanged.connect(self.on_color_changed)
        
        color_layout = QHBoxLayout()
        color_layout.addWidget(color_label)
        color_layout.addWidget(self.color_selector)
        color_layout.addStretch()
        top_layout.addLayout(color_layout)
        
        # 拟合方式选择
        fitting_label = QLabel("拟合方式:")
        self.fitting_combo = QComboBox()
        self.fitting_combo.addItems(["折线", "样条曲线"])
        self.fitting_combo.setCurrentText("样条曲线" if self.draw_mode in ["b-spline", "spline"] else "折线")
        
        fitting_layout = QHBoxLayout()
        fitting_layout.addWidget(fitting_label)
        fitting_layout.addWidget(self.fitting_combo)
        top_layout.addLayout(fitting_layout)
        
        layout.addLayout(top_layout)
        
        # ========== 数据表格 ==========
        table_label = QLabel("坐标数据:")
        layout.addWidget(table_label)
        
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["X", "Z"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)
        
        # ========== 底部按钮区域 ==========
        bottom_layout = QHBoxLayout()
        
        # 左侧操作按钮
        left_buttons = QHBoxLayout()
        
        # 添加按钮（绿色加号）
        self.add_btn = QPushButton("+")
        self.add_btn.setFixedSize(30, 30)
        self.add_btn.setToolTip("添加行")
        self.add_btn.clicked.connect(self.add_row)
        left_buttons.addWidget(self.add_btn)
        
        # 删除按钮（红色减号）
        self.delete_btn = QPushButton("-")
        self.delete_btn.setFixedSize(30, 30)
        self.delete_btn.setToolTip("删除选中行")
        self.delete_btn.clicked.connect(self.delete_row)
        left_buttons.addWidget(self.delete_btn)
        
        # 加载按钮（文件夹图标）
        self.load_btn = QPushButton("📁")
        self.load_btn.setFixedSize(30, 30)
        self.load_btn.setToolTip("加载数据")
        self.load_btn.clicked.connect(self.load_data)
        left_buttons.addWidget(self.load_btn)
        
        # 保存按钮（磁盘图标）
        self.save_btn = QPushButton("💾")
        self.save_btn.setFixedSize(30, 30)
        self.save_btn.setToolTip("保存数据")
        self.save_btn.clicked.connect(self.save_data)
        left_buttons.addWidget(self.save_btn)
        
        left_buttons.addStretch()
        bottom_layout.addLayout(left_buttons)
        
        # 右侧确定/取消按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("确定(O)")
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("取消(C)")
        button_box.accepted.connect(self.on_ok_clicked)
        button_box.rejected.connect(self.reject)
        bottom_layout.addWidget(button_box)
        
        layout.addLayout(bottom_layout)
    
    def on_color_changed(self, color_value):
        """颜色选择改变时的回调"""
        # color_value 是十六进制颜色值（如 "#000000"）
        # 查找对应的颜色名称
        self.color_name = self._get_color_name_by_value(color_value)
    
    def _get_color_name_by_value(self, color_value):
        """根据颜色值获取颜色名称"""
        for name, value in self.color_options.items():
            if value.upper() == color_value.upper():
                return name
        return "自定义颜色"
    
    def update_table(self):
        """更新表格显示"""
        self.table.setRowCount(len(self.points))
        for i, point in enumerate(self.points):
            x_item = QTableWidgetItem(str(point[0]))
            z_item = QTableWidgetItem(str(point[1]))
            self.table.setItem(i, 0, x_item)
            self.table.setItem(i, 1, z_item)
    
    def add_row(self):
        """添加新行"""
        row_count = self.table.rowCount()
        self.table.insertRow(row_count)
        self.table.setItem(row_count, 0, QTableWidgetItem("0.0"))
        self.table.setItem(row_count, 1, QTableWidgetItem("0.0"))
        # 选中新添加的行
        self.table.selectRow(row_count)
    
    def delete_row(self):
        """删除选中行"""
        current_row = self.table.currentRow()
        if current_row >= 0:
            self.table.removeRow(current_row)
        else:
            QMessageBox.warning(self, "提示", "请先选择要删除的行")
    
    def load_data(self):
        """从文件加载数据"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "加载数据",
            "",
            "CSV文件 (*.csv);;所有文件 (*)"
        )
        
        if file_path:
            try:
                points = []
                with open(file_path, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) >= 2:
                            try:
                                x = float(row[0])
                                z = float(row[1])
                                points.append([x, z])
                            except ValueError:
                                continue
                
                if points:
                    self.points = points
                    self.update_table()
                    QMessageBox.information(self, "成功", f"成功加载 {len(points)} 个数据点")
                else:
                    QMessageBox.warning(self, "警告", "文件中没有有效的数据")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"加载文件失败: {str(e)}")
    
    def save_data(self):
        """保存数据到文件"""
        # 先获取当前表格数据
        points = self.get_table_data()
        
        if not points:
            QMessageBox.warning(self, "提示", "没有数据可保存")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存数据",
            "",
            "CSV文件 (*.csv);;所有文件 (*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8', newline='') as f:
                    writer = csv.writer(f)
                    for point in points:
                        writer.writerow(point)
                QMessageBox.information(self, "成功", f"成功保存 {len(points)} 个数据点")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存文件失败: {str(e)}")
    
    def get_table_data(self):
        """获取表格中的数据"""
        points = []
        for row in range(self.table.rowCount()):
            x_item = self.table.item(row, 0)
            z_item = self.table.item(row, 1)
            if x_item and z_item:
                try:
                    x = float(x_item.text())
                    z = float(z_item.text())
                    points.append([x, z])
                except ValueError:
                    continue
        return points
    
    def on_ok_clicked(self):
        """确定按钮点击事件（等同于点击绘制模式）"""
        # 获取表格数据（允许0个或1个点，用户可以后续在画布上添加）
        points = self.get_table_data()
        
        # 保存数据（无论点数多少都允许）
        self.points = points
        # 从颜色选择器获取颜色值
        color_value = self.color_selector.get_color()
        # 保存颜色值（转换为大写以便一致性）
        self.color_value = color_value.upper()
        # 获取颜色名称（用于显示）
        self.color_name = self.color_selector.get_color_name()
        # 将中文拟合方式映射到draw_mode（使用 "b-spline" 与现有代码保持一致）
        fitting_text = self.fitting_combo.currentText()
        self.draw_mode = "b-spline" if fitting_text == "样条曲线" else "polyline"
        
        self.accept()
    
    def get_line_data(self):
        """获取线条数据"""
        color_value = self.color_value if hasattr(self, 'color_value') else self.color_options.get(self.color_name, "#000000")
        return {
            "points": self.points,
            "color": color_value,
            "draw_mode": self.draw_mode
        }

