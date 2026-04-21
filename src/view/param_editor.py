import os
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout,
                             QLineEdit, QLabel, QGroupBox, QVBoxLayout,
                             QDoubleSpinBox, QMessageBox)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from src.utils.ui_utils import get_app_icon

class ParamEditorDialog(QDialog):
    """商用级物理参数编辑弹窗"""
    def __init__(self, layer, parent=None):
        super().__init__(parent)
        self.layer = layer
        self.setWindowTitle(f"编辑图层参数 - {layer.name}")
        self.setFixedSize(350, 220)
        self.setModal(True)
        self.setWindowIcon(get_app_icon())

        # 初始化UI
        self.init_ui()
        # 加载当前参数
        self.load_params()

    def init_ui(self):
        """初始化参数编辑界面"""
        main_layout = QVBoxLayout(self)

        # 参数分组框
        param_group = QGroupBox("物理参数设置")
        form_layout = QFormLayout(param_group)

        # 电阻率（Ω·m）
        self.rho_spin = QDoubleSpinBox()
        self.rho_spin.setRange(0.1, 1e6)
        self.rho_spin.setDecimals(1)
        self.rho_spin.setSingleStep(10)
        form_layout.addRow(QLabel("电阻率 (Ω·m):"), self.rho_spin)

        # 介电常数（相对值）
        self.epsr_spin = QDoubleSpinBox()
        self.epsr_spin.setRange(1.0, 100.0)
        self.epsr_spin.setDecimals(1)
        self.epsr_spin.setSingleStep(1)
        form_layout.addRow(QLabel("介电常数:"), self.epsr_spin)

        # 电导率（S/m）
        self.sigma_spin = QDoubleSpinBox()
        self.sigma_spin.setRange(1e-5, 10.0)
        self.sigma_spin.setDecimals(5)
        self.sigma_spin.setSingleStep(0.001)
        form_layout.addRow(QLabel("电导率 (S/m):"), self.sigma_spin)

        main_layout.addWidget(param_group)

        # 确认按钮
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)

    def load_params(self):
        """加载图层当前参数"""
        self.rho_spin.setValue(self.layer.params["rho"])
        self.epsr_spin.setValue(self.layer.params["epsr"])
        self.sigma_spin.setValue(self.layer.params["sigma"])

    def get_params(self):
        """获取编辑后的参数"""
        return {
            "rho": self.rho_spin.value(),
            "epsr": self.epsr_spin.value(),
            "sigma": self.sigma_spin.value()
        }

    @staticmethod
    def edit_layer_params(layer, parent=None):
        """静态方法：打开参数编辑弹窗"""
        dialog = ParamEditorDialog(layer, parent)
        if dialog.exec():
            return dialog.get_params()
        return None