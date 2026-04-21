# -*- coding: utf-8 -*-
"""
观测点和频率设置对话框
用于设置模型的观测点位置和频率参数
"""
import os
import numpy as np
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox,
    QFormLayout, QLabel, QPushButton, QDialogButtonBox,
    QDoubleSpinBox, QSpinBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QMessageBox, QScrollArea, QWidget
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon


class SurveyParamsDialog(QDialog):
    """观测点和频率设置对话框"""
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        self.setWindowTitle("参数设置")
        self.setModal(True)
        self.setMinimumSize(700, 600)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 初始化数据
        self.x_positions = []
        self.frequencies = []
        
        # 从模型中加载已有数据
        if hasattr(model, 'survey_x_positions'):
            self.x_positions = list(model.survey_x_positions) if model.survey_x_positions is not None else []
        if hasattr(model, 'survey_frequencies'):
            self.frequencies = list(model.survey_frequencies) if model.survey_frequencies is not None else []
        
        self.init_ui()
        self.load_default_values()
    
    def init_ui(self):
        """初始化界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # 观测位置部分
        position_group = QGroupBox("观测位置")
        position_layout = QHBoxLayout()
        
        # 左侧：输入控件
        input_layout = QVBoxLayout()
        form_layout = QFormLayout()
        
        # 最小X
        self.min_x_spin = QDoubleSpinBox()
        self.min_x_spin.setRange(-1000000.0, 1000000.0)
        self.min_x_spin.setDecimals(2)
        self.min_x_spin.setSingleStep(10.0)
        self.min_x_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.min_x_spin.setValue(-1000000.0)  # 设置为最小值，这样会显示为空
        form_layout.addRow("最小X (m):", self.min_x_spin)
        
        # 最大X
        self.max_x_spin = QDoubleSpinBox()
        self.max_x_spin.setRange(-1000000.0, 1000000.0)
        self.max_x_spin.setDecimals(2)
        self.max_x_spin.setSingleStep(10.0)
        self.max_x_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.max_x_spin.setValue(-1000000.0)  # 设置为最小值，这样会显示为空
        form_layout.addRow("最大X (m):", self.max_x_spin)
        
        # 步长
        self.step_spin = QDoubleSpinBox()
        self.step_spin.setRange(0.0, 10000.0)
        self.step_spin.setDecimals(2)
        self.step_spin.setSingleStep(10.0)
        self.step_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.step_spin.setValue(0.0)  # 设置为0，这样会显示为空
        form_layout.addRow("步长 (m):", self.step_spin)
        
        input_layout.addLayout(form_layout)
        
        # 生成按钮
        self.generate_x_btn = QPushButton("生成")
        self.generate_x_btn.clicked.connect(self.generate_x_positions)
        input_layout.addWidget(self.generate_x_btn)
        
        input_layout.addStretch()
        position_layout.addLayout(input_layout, stretch=1)
        
        # 右侧：X位置列表（表格形式）
        x_list_widget = QWidget()
        x_list_layout = QVBoxLayout(x_list_widget)
        x_list_layout.setContentsMargins(0, 0, 0, 0)
        
        self.x_positions_table = QTableWidget()
        self.x_positions_table.setColumnCount(2)
        self.x_positions_table.setHorizontalHeaderLabels(["", "X Positon"])
        self.x_positions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.x_positions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.x_positions_table.verticalHeader().setVisible(False)  # 隐藏行号
        self.x_positions_table.setMinimumHeight(200)
        self.x_positions_table.setMaximumWidth(200)  # 限制宽度
        x_list_layout.addWidget(self.x_positions_table)
        
        position_layout.addWidget(x_list_widget, stretch=1)
        position_group.setLayout(position_layout)
        main_layout.addWidget(position_group)
        
        # 观测频率部分
        frequency_group = QGroupBox("观测频率")
        frequency_layout = QHBoxLayout()
        
        # 左侧：输入控件
        freq_input_layout = QVBoxLayout()
        freq_form_layout = QFormLayout()
        
        # 最小频率
        self.min_freq_spin = QDoubleSpinBox()
        self.min_freq_spin.setRange(0.0, 1000000.0)
        self.min_freq_spin.setDecimals(6)
        self.min_freq_spin.setSingleStep(0.01)
        self.min_freq_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.min_freq_spin.setValue(0.0)  # 设置为0，这样会显示为空
        freq_form_layout.addRow("最小频率 (Hz):", self.min_freq_spin)
        
        # 最大频率
        self.max_freq_spin = QDoubleSpinBox()
        self.max_freq_spin.setRange(0.0, 1000000.0)
        self.max_freq_spin.setDecimals(6)
        self.max_freq_spin.setSingleStep(1.0)
        self.max_freq_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.max_freq_spin.setValue(0.0)  # 设置为0，这样会显示为空
        freq_form_layout.addRow("最大频率 (Hz):", self.max_freq_spin)
        
        # 数量
        self.count_spin = QSpinBox()
        self.count_spin.setRange(0, 1000)
        self.count_spin.setSpecialValueText("")  # 设置特殊值文本为空（必须在setValue之前）
        self.count_spin.setValue(0)  # 设置为0，这样会显示为空
        freq_form_layout.addRow("数量:", self.count_spin)
        
        freq_input_layout.addLayout(freq_form_layout)
        
        # 按钮组
        btn_layout = QHBoxLayout()
        self.generate_freq_btn = QPushButton("生成")
        self.generate_freq_btn.clicked.connect(self.generate_frequencies)
        self.import_freq_btn = QPushButton("导入")
        self.import_freq_btn.clicked.connect(self.import_frequencies)
        self.export_freq_btn = QPushButton("导出")
        self.export_freq_btn.clicked.connect(self.export_frequencies)
        
        btn_layout.addWidget(self.generate_freq_btn)
        btn_layout.addWidget(self.import_freq_btn)
        btn_layout.addWidget(self.export_freq_btn)
        freq_input_layout.addLayout(btn_layout)
        
        freq_input_layout.addStretch()
        frequency_layout.addLayout(freq_input_layout, stretch=1)
        
        # 右侧：频率列表（表格形式）
        freq_list_widget = QWidget()
        freq_list_layout = QVBoxLayout(freq_list_widget)
        freq_list_layout.setContentsMargins(0, 0, 0, 0)
        
        self.frequencies_table = QTableWidget()
        self.frequencies_table.setColumnCount(2)
        self.frequencies_table.setHorizontalHeaderLabels(["", "Frequency"])
        self.frequencies_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.frequencies_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.frequencies_table.verticalHeader().setVisible(False)  # 隐藏行号
        self.frequencies_table.setMinimumHeight(200)
        self.frequencies_table.setMaximumWidth(200)  # 限制宽度
        freq_list_layout.addWidget(self.frequencies_table)
        
        frequency_layout.addWidget(freq_list_widget, stretch=1)
        frequency_group.setLayout(frequency_layout)
        main_layout.addWidget(frequency_group)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept_and_save)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)
    
    def load_default_values(self):
        """加载默认值或已有值"""
        # 如果有已有数据，设置默认值为第一个和最后一个值的范围
        if self.x_positions:
            self.min_x_spin.setValue(min(self.x_positions))
            self.max_x_spin.setValue(max(self.x_positions))
            if len(self.x_positions) > 1:
                step = (max(self.x_positions) - min(self.x_positions)) / (len(self.x_positions) - 1)
                self.step_spin.setValue(step)
        else:
            # 如果没有已有数据，从模型范围中读取X范围并自动填充
            if hasattr(self.model, 'extent') and self.model.extent is not None:
                extent = self.model.extent
                # extent格式：对于2D是[xmin, xmax, zmin, zmax]，对于3D是[xmin, xmax, ymin, ymax, zmin, zmax]
                if len(extent) >= 2:
                    xmin = extent[0]
                    xmax = extent[1]
                    # 直接设置为模型范围的值（覆盖初始的-1000000.0）
                    self.min_x_spin.setValue(xmin)
                    self.max_x_spin.setValue(xmax)
        
        if self.frequencies:
            self.min_freq_spin.setValue(min(self.frequencies))
            self.max_freq_spin.setValue(max(self.frequencies))
            self.count_spin.setValue(len(self.frequencies))
        
        # 更新列表显示
        self.update_x_positions_display()
        self.update_frequencies_display()
    
    def generate_x_positions(self):
        """生成X位置列表"""
        min_x = self.min_x_spin.value()
        max_x = self.max_x_spin.value()
        step = self.step_spin.value()
        
        # 检查是否输入了有效值
        if min_x == -1000000.0:
            QMessageBox.warning(self, "错误", "请输入最小X值")
            return
        
        if max_x == -1000000.0:
            QMessageBox.warning(self, "错误", "请输入最大X值")
            return
        
        if step == 0.0:
            QMessageBox.warning(self, "错误", "请输入步长")
            return
        
        if min_x >= max_x:
            QMessageBox.warning(self, "错误", "最小X必须小于最大X")
            return
        
        if step <= 0:
            QMessageBox.warning(self, "错误", "步长必须大于0")
            return
        
        # 生成X位置
        self.x_positions = np.arange(min_x, max_x + step/2, step).tolist()
        
        # 限制在范围内
        self.x_positions = [x for x in self.x_positions if min_x <= x <= max_x]
        
        # 更新显示
        self.update_x_positions_display()
        
        QMessageBox.information(self, "成功", f"已生成 {len(self.x_positions)} 个X位置")
    
    def generate_frequencies(self):
        """生成频率列表（对数均匀分布）"""
        min_freq = self.min_freq_spin.value()
        max_freq = self.max_freq_spin.value()
        count = self.count_spin.value()
        
        # 检查是否输入了有效值
        if min_freq == 0.0:
            QMessageBox.warning(self, "错误", "请输入最小频率")
            return
        
        if max_freq == 0.0:
            QMessageBox.warning(self, "错误", "请输入最大频率")
            return
        
        if count == 0:
            QMessageBox.warning(self, "错误", "请输入数量")
            return
        
        if min_freq >= max_freq:
            QMessageBox.warning(self, "错误", "最小频率必须小于最大频率")
            return
        
        if count < 1:
            QMessageBox.warning(self, "错误", "数量必须大于0")
            return
        
        # 在对数空间生成均匀分布
        log_min = np.log10(min_freq)
        log_max = np.log10(max_freq)
        log_values = np.linspace(log_min, log_max, count)
        self.frequencies = (10 ** log_values).tolist()
        
        # 更新显示
        self.update_frequencies_display()
        
        QMessageBox.information(self, "成功", f"已生成 {len(self.frequencies)} 个频率")
    
    def import_frequencies(self):
        """从文件导入频率"""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "导入频率",
            "",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )
        
        if not filepath:
            return
        
        try:
            frequencies = []
            with open(filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        try:
                            freq = float(line)
                            if freq > 0:
                                frequencies.append(freq)
                        except ValueError:
                            continue
            
            if not frequencies:
                QMessageBox.warning(self, "错误", "文件中没有有效的频率数据")
                return
            
            frequencies.sort()
            self.frequencies = frequencies
            
            # 更新输入框
            self.min_freq_spin.setValue(min(frequencies))
            self.max_freq_spin.setValue(max(frequencies))
            self.count_spin.setValue(len(frequencies))
            
            # 更新显示
            self.update_frequencies_display()
            
            QMessageBox.information(self, "成功", f"已导入 {len(frequencies)} 个频率")
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导入频率时出错:\n{str(e)}")
    
    def export_frequencies(self):
        """导出频率到文件"""
        if not self.frequencies:
            QMessageBox.warning(self, "提示", "请先生成或导入频率数据")
            return
        
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "导出频率",
            "",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )
        
        if not filepath:
            return
        
        try:
            if not filepath.endswith('.txt'):
                filepath += '.txt'
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write("# 频率列表 (Hz)\n")
                for freq in self.frequencies:
                    f.write(f"{freq:.6f}\n")
            
            QMessageBox.information(self, "成功", f"频率已导出到:\n{filepath}")
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出频率时出错:\n{str(e)}")
    
    def update_x_positions_display(self):
        """更新X位置列表显示（表格形式）"""
        self.x_positions_table.setRowCount(len(self.x_positions))
        for i, x in enumerate(self.x_positions):
            # 行号列
            index_item = QTableWidgetItem(str(i + 1))
            index_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.x_positions_table.setItem(i, 0, index_item)
            # X位置列
            value_item = QTableWidgetItem(f"{x:.2f}")
            value_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.x_positions_table.setItem(i, 1, value_item)
    
    def update_frequencies_display(self):
        """更新频率列表显示（表格形式）"""
        self.frequencies_table.setRowCount(len(self.frequencies))
        for i, freq in enumerate(self.frequencies):
            # 行号列
            index_item = QTableWidgetItem(str(i + 1))
            index_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.frequencies_table.setItem(i, 0, index_item)
            # 频率列
            value_item = QTableWidgetItem(f"{freq:.6f}")
            value_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.frequencies_table.setItem(i, 1, value_item)
    
    def accept_and_save(self):
        """接受并保存数据到模型"""
        if not self.x_positions:
            QMessageBox.warning(self, "提示", "请先生成X位置")
            return
        
        if not self.frequencies:
            QMessageBox.warning(self, "提示", "请先生成或导入频率")
            return
        
        # 保存到模型
        if not hasattr(self.model, 'survey_x_positions'):
            self.model.survey_x_positions = None
        if not hasattr(self.model, 'survey_frequencies'):
            self.model.survey_frequencies = None
        
        self.model.survey_x_positions = np.array(self.x_positions)
        self.model.survey_frequencies = np.array(self.frequencies)
        
        self.accept()

