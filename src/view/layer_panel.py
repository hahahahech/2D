# src/view/layer_panel.py
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, 
                             QListWidgetItem, QMenu, QInputDialog, QColorDialog,
                             QDialog, QLabel, QLineEdit, QComboBox, QDialogButtonBox)
from PyQt6.QtCore import pyqtSignal, Qt  # 关键：导入pyqtSignal

class LayerPanel(QWidget):
    """图层面板（新增layer_selected信号）"""
    # 定义选中信号：发射选中的图层ID
    layer_selected = pyqtSignal(int)

    def __init__(self, layer_manager, parent=None):
        super().__init__(parent)
        self.layer_manager = layer_manager
        self.parent = parent
        self.current_selected_layer_id = None  # 记录当前选中的图层ID
        
        self.init_ui()
        self.update_layer_list()

    def init_ui(self):
        """初始化界面"""
        layout = QVBoxLayout(self)
        
        # 图层列表（支持选中）
        self.layer_list = QListWidget()
        self.layer_list.itemClicked.connect(self.on_item_clicked)  # 绑定点击事件
        layout.addWidget(self.layer_list)
        
        # 操作按钮
        btn_layout = QVBoxLayout()
        self.add_btn = QPushButton("添加图层")
        self.add_btn.clicked.connect(self.add_layer)
        self.delete_btn = QPushButton("删除图层")
        self.delete_btn.clicked.connect(self.delete_layer)
        self.up_btn = QPushButton("上移图层")
        self.up_btn.clicked.connect(self.move_layer_up)
        self.down_btn = QPushButton("下移图层")
        self.down_btn.clicked.connect(self.move_layer_down)
        
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addWidget(self.up_btn)
        btn_layout.addWidget(self.down_btn)
        layout.addLayout(btn_layout)

    def on_item_clicked(self, item):
        """图层列表点击事件：发射选中信号"""
        # 从item的data中获取图层ID
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        self.current_selected_layer_id = layer_id
        # 发射选中信号（主窗口会接收并设置可编辑图层）
        self.layer_selected.emit(layer_id)

    def update_layer_list(self):
        """更新图层列表（保留选中状态）"""
        self.layer_list.clear()
        for layer in self.layer_manager.layers:
            item = QListWidgetItem(layer.name)
            item.setData(Qt.ItemDataRole.UserRole, layer.layer_id)  # 存储图层ID
            # 标记当前选中的图层
            if layer.layer_id == self.current_selected_layer_id:
                item.setSelected(True)
            self.layer_list.addItem(item)

    def select_layer(self, layer_id):
        """选中指定ID的图层（主窗口调用）"""
        self.current_selected_layer_id = layer_id
        self.update_layer_list()  # 刷新列表选中状态

    def switch_layer_manager(self, new_layer_manager):
        """切换图层管理器（2D/3D切换时调用）"""
        self.layer_manager = new_layer_manager
        self.current_selected_layer_id = new_layer_manager.current_layer_id
        self.update_layer_list()

    def add_layer(self):
        """添加图层（带类型和颜色选择）"""
        # 创建自定义对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("添加图层")
        dialog.setFixedWidth(300)
        layout = QVBoxLayout(dialog)
        
        # 图层名称输入
        name_label = QLabel("图层名称:")
        name_input = QLineEdit()
        name_input.setPlaceholderText("请输入图层名称")
        layout.addWidget(name_label)
        layout.addWidget(name_input)
        
        # 图层类型选择
        type_label = QLabel("图层类型:")
        type_combo = QComboBox()
        type_combo.addItems(["stratum", "fault", "anomaly", "terrain"])
        layout.addWidget(type_label)
        layout.addWidget(type_combo)
        
        # 图层颜色选择
        color_label = QLabel("图层颜色:")
        color_layout = QHBoxLayout()
        self.color_preview = QLabel()
        self.color_preview.setFixedSize(40, 20)
        self.color_preview.setStyleSheet("background-color: #FFFFFF")
        color_btn = QPushButton("选择颜色")
        color_btn.clicked.connect(self.select_color)
        color_layout.addWidget(self.color_preview)
        color_layout.addWidget(color_btn)
        layout.addWidget(color_label)
        layout.addLayout(color_layout)
        
        # 按钮布局
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        self.selected_color = "#FFFFFF"
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = name_input.text().strip()
            if name:
                layer_type = type_combo.currentText()
                self.layer_manager.create_layer(name, layer_type=layer_type, color=self.selected_color)
                # 新图层自动选中
                new_layer = self.layer_manager.get_current_layer()
                self.current_selected_layer_id = new_layer.layer_id
                self.layer_selected.emit(new_layer.layer_id)  # 发射选中信号
                self.update_layer_list()
    
    def select_color(self):
        """选择图层颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.selected_color = color.name()
            self.color_preview.setStyleSheet(f"background-color: {self.selected_color}")

    def delete_layer(self):
        """删除图层"""
        if self.current_selected_layer_id is None:
            return
        self.layer_manager.delete_layer(self.current_selected_layer_id)
        self.current_selected_layer_id = self.layer_manager.current_layer_id
        self.update_layer_list()

    def move_layer_up(self):
        """图层上移"""
        if self.current_selected_layer_id is None:
            return
        self.layer_manager.move_layer_up(self.current_selected_layer_id)
        self.update_layer_list()

    def move_layer_down(self):
        """图层下移"""
        if self.current_selected_layer_id is None:
            return
        self.layer_manager.move_layer_down(self.current_selected_layer_id)
        self.update_layer_list()