# -*- coding: utf-8 -*-
"""模型范围设置弹窗"""
import os
import sys
import subprocess
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, 
                             QDoubleSpinBox, QPushButton, QMessageBox,
                             QRadioButton, QButtonGroup, QHBoxLayout, QLabel)  # 补充导入QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon

class ModelExtentDialog(QDialog):  # 类名必须严格匹配
    """模型范围设置弹窗"""
    def __init__(self, parent=None, default_extent=None, default_dim=2):
        super().__init__(parent)
        self.setWindowTitle("设置模型范围")
        self.setModal(True)
        self.setMinimumSize(500, 300)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setWindowIcon(get_app_icon())
        
        # 默认值
        self.default_dim = default_dim  # 默认2D
        self.default_extent_2d = default_extent or [0.0, 1000.0, 0.0, 1000.0]  # [xmin, xmax, zmin, zmax]
        self.default_extent_3d = default_extent or [0.0, 1000.0, 0.0, 1000.0, 0.0, 1000.0]  # [xmin, xmax, ymin, ymax, zmin, zmax]
        
        # 控件初始化
        self.dim_group = QButtonGroup(self)
        self.radio_2d = None
        self.radio_3d = None
        self.xmin_spin = None
        self.xmax_spin = None
        self.ymin_spin = None
        self.ymax_spin = None
        self.zmin_spin = None
        self.zmax_spin = None
        
        self._init_ui()

    def _init_ui(self):
        """初始化界面（新增2D/3D选择）"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # 1. 维度选择
        dim_layout = QHBoxLayout()
        dim_layout.addWidget(QLabel("模型维度："))
        
        self.radio_2d = QRadioButton("2D (X-Z平面)")
        self.radio_2d.setChecked(self.default_dim == 2)
        self.radio_3d = QRadioButton("3D (X-Y-Z空间)")
        self.radio_3d.setChecked(self.default_dim == 3)
        
        self.dim_group.addButton(self.radio_2d, 2)
        self.dim_group.addButton(self.radio_3d, 3)
        
        # 维度切换事件
        self.radio_2d.toggled.connect(self._on_dim_change)
        self.radio_3d.toggled.connect(self._on_dim_change)
        
        dim_layout.addWidget(self.radio_2d)
        dim_layout.addWidget(self.radio_3d)
        main_layout.addLayout(dim_layout)
        
        # 2. 范围设置表单
        form_layout = QFormLayout()
        
        # X范围（通用）
        self.xmin_spin = QDoubleSpinBox()
        self.xmin_spin.setRange(0.0, 1000000.0)
        self.xmin_spin.setValue(self.default_extent_2d[0])
        self.xmin_spin.setDecimals(2)
        form_layout.addRow("X最小值 (m):", self.xmin_spin)
        
        self.xmax_spin = QDoubleSpinBox()
        self.xmax_spin.setRange(0.0, 1000000.0)
        self.xmax_spin.setValue(self.default_extent_2d[1])
        self.xmax_spin.setDecimals(2)
        form_layout.addRow("X最大值 (m):", self.xmax_spin)
        
        # Y范围（仅3D显示）
        self.ymin_spin = QDoubleSpinBox()
        self.ymin_spin.setRange(0.0, 1000000.0)
        self.ymin_spin.setValue(self.default_extent_3d[2])
        self.ymin_spin.setDecimals(2)
        self.ymin_spin.setVisible(self.default_dim == 3)
        form_layout.addRow("Y最小值 (m):", self.ymin_spin)
        
        self.ymax_spin = QDoubleSpinBox()
        self.ymax_spin.setRange(0.0, 1000000.0)
        self.ymax_spin.setValue(self.default_extent_3d[3])
        self.ymax_spin.setDecimals(2)
        self.ymax_spin.setVisible(self.default_dim == 3)
        form_layout.addRow("Y最大值 (m):", self.ymax_spin)
        
        # Z范围（通用）
        self.zmin_spin = QDoubleSpinBox()
        self.zmin_spin.setRange(-1000000.0, 1000000.0)
        self.zmin_spin.setValue(self.default_extent_2d[2] if self.default_dim==2 else self.default_extent_3d[4])
        self.zmin_spin.setDecimals(2)
        form_layout.addRow("Z最小值 (m):", self.zmin_spin)
        
        self.zmax_spin = QDoubleSpinBox()
        self.zmax_spin.setRange(-1000000.0, 1000000.0)
        self.zmax_spin.setValue(self.default_extent_2d[3] if self.default_dim==2 else self.default_extent_3d[5])
        self.zmax_spin.setDecimals(2)
        form_layout.addRow("Z最大值 (m):", self.zmax_spin)
        
        main_layout.addLayout(form_layout)
        
        # 3. 确认按钮
        confirm_btn = QPushButton("确认")
        confirm_btn.clicked.connect(self._on_confirm)
        main_layout.addWidget(confirm_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _on_dim_change(self):
        """维度切换：显示/隐藏Y范围"""
        is_3d = self.radio_3d.isChecked()
        self.ymin_spin.setVisible(is_3d)
        self.ymax_spin.setVisible(is_3d)

    def _on_confirm(self):
        """确认按钮：校验范围合法性"""
        # 获取维度
        dim = self.dim_group.checkedId()
        # 基础范围值
        xmin = self.xmin_spin.value()
        xmax = self.xmax_spin.value()
        zmin = self.zmin_spin.value()
        zmax = self.zmax_spin.value()
        
        # 基础校验
        if xmin >= xmax:
            QMessageBox.warning(self, "错误", "X最小值必须小于X最大值！")
            return
        if zmin >= zmax:
            QMessageBox.warning(self, "错误", "Z最小值必须小于Z最大值！")
            return
        
        # 3D额外校验
        if dim == 3:
            ymin = self.ymin_spin.value()
            ymax = self.ymax_spin.value()
            if ymin >= ymax:
                QMessageBox.warning(self, "错误", "Y最小值必须小于Y最大值！")
                return
            
            # 如果选择3D，启动GPR_3D-main项目
            reply = QMessageBox.question(
                self, "启动3D建模", 
                "您选择了3D建模，是否启动三维建模软件？\n\n点击'是'启动3D建模软件\n点击'否'继续当前2D模式",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self._launch_3d_modeling()
                return  # 不关闭当前窗口，让用户可以重新选择
        
        # 校验通过，关闭弹窗
        self.accept()
    
    def _launch_3d_modeling(self):
        """启动GPR_3D-main项目"""
        try:
            # 获取GPR_3D-main项目的路径
            # 从 dialog/model_extent_dialog.py 回到 GPRSoft3D 根目录
            current_file = os.path.abspath(__file__)  # h:\GPRSoft3D\GeoModel\src\view\dialog\model_extent_dialog.py
            dialog_dir = os.path.dirname(current_file)  # h:\GPRSoft3D\GeoModel\src\view\dialog
            view_dir = os.path.dirname(dialog_dir)  # h:\GPRSoft3D\GeoModel\src\view
            src_dir = os.path.dirname(view_dir)  # h:\GPRSoft3D\GeoModel\src
            geo_model_dir = os.path.dirname(src_dir)  # h:\GPRSoft3D\GeoModel
            gprsoft3d_root = os.path.dirname(geo_model_dir)  # h:\GPRSoft3D
            gpr3d_main_path = os.path.join(gprsoft3d_root, "GPR_3D-main")
            main_py_path = os.path.join(gpr3d_main_path, "main.py")
            
            # 调试信息
            print(f"当前文件: {current_file}")
            print(f"GeoModel目录: {geo_model_dir}")
            print(f"GPRSoft3D根目录: {gprsoft3d_root}")
            print(f"GPR_3D-main路径: {gpr3d_main_path}")
            print(f"main.py路径: {main_py_path}")
            
            if not os.path.exists(main_py_path):
                QMessageBox.warning(self, "错误", f"找不到3D建模程序：{main_py_path}")
                return
            
            # 启动3D建模程序
            QMessageBox.information(self, "提示", "正在启动三维建模软件...")
            
            # 使用subprocess在新进程中启动
            subprocess.Popen([sys.executable, main_py_path], 
                           cwd=gpr3d_main_path,
                           creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0)
            
            # 关闭当前GeoModel窗口
            self.reject()
            
        except Exception as e:
            QMessageBox.critical(self, "启动失败", f"启动3D建模软件失败：{str(e)}")

    def get_extent(self):
        """获取设置的模型范围"""
        dim = self.dim_group.checkedId()
        if dim == 2:
            return [
                self.xmin_spin.value(),
                self.xmax_spin.value(),
                self.zmin_spin.value(),
                self.zmax_spin.value()
            ]
        else:
            return [
                self.xmin_spin.value(),
                self.xmax_spin.value(),
                self.ymin_spin.value(),
                self.ymax_spin.value(),
                self.zmin_spin.value(),
                self.zmax_spin.value()
            ]

    def get_dim(self):
        """获取选择的维度（2/3）"""
        return self.dim_group.checkedId()

# 测试代码（可选）
if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    dialog = ModelExtentDialog(default_dim=2)
    if dialog.exec():
        print("选择维度：", dialog.get_dim())
        print("模型范围：", dialog.get_extent())
    sys.exit(app.exec())