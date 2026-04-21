# -*- coding: utf-8 -*-
"""
图层管理对话框
用于管理图层：显示、创建、删除、修改属性等
"""
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QMenu, QCheckBox, QMessageBox, QLabel, QApplication
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon
from src.utils.ui_utils import get_app_icon
from .image_layer_dialog import ImageLayerDialog
from .contour_layer_dialog import ContourLayerDialog
from .scale_layer_dialog import ScaleLayerDialog
from .legend_layer_dialog import LegendLayerDialog


class LayerManagementDialog(QDialog):
    """图层管理对话框"""
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        self.main_window = parent  # 保存主窗口引用
        self.setWindowTitle("剖面图层管理")
        self.setModal(True)
        self.setMinimumSize(400, 350)  # 缩小窗口尺寸
        self.resize(400, 400)  # 设置默认大小
        self.setWindowIcon(get_app_icon())
        
        self.init_ui()
        self.update_layer_list()
    
    def init_ui(self):
        """初始化界面"""
        main_layout = QHBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # 左侧：图层列表
        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel("图层列表:"))
        
        self.layer_list = QListWidget()
        self.layer_list.itemChanged.connect(self.on_layer_item_changed)
        self.layer_list.itemClicked.connect(self.on_layer_item_clicked)
        left_layout.addWidget(self.layer_list)
        
        main_layout.addLayout(left_layout, stretch=2)
        
        # 右侧：操作按钮
        right_layout = QVBoxLayout()
        right_layout.addStretch()
        
        # 新建图层按钮（带下拉菜单）
        self.new_layer_btn = QPushButton("新建图层...")
        self.new_layer_btn.setMenu(self.create_new_layer_menu())
        right_layout.addWidget(self.new_layer_btn)
        
        # 删除图层按钮
        self.delete_btn = QPushButton("删除图层")
        self.delete_btn.clicked.connect(self.delete_selected_layer)
        right_layout.addWidget(self.delete_btn)
        
        # 上移按钮
        self.move_up_btn = QPushButton("上移")
        self.move_up_btn.clicked.connect(self.move_layer_up)
        right_layout.addWidget(self.move_up_btn)
        
        # 下移按钮
        self.move_down_btn = QPushButton("下移")
        self.move_down_btn.clicked.connect(self.move_layer_down)
        right_layout.addWidget(self.move_down_btn)
        
        right_layout.addStretch()
        main_layout.addLayout(right_layout, stretch=1)
    
    def create_new_layer_menu(self):
        """创建新建图层的下拉菜单"""
        menu = QMenu(self)
        
        # 图像图层
        image_action = menu.addAction("图像图层")
        image_action.triggered.connect(lambda: self.create_new_layer("image"))
        
        # 等值线图层
        contour_action = menu.addAction("等值线图层")
        contour_action.triggered.connect(lambda: self.create_new_layer("contour"))
        
        # 比例尺图层
        scale_action = menu.addAction("比例尺图层")
        scale_action.triggered.connect(lambda: self.create_new_layer("scale"))
        
        # 图例图层
        legend_action = menu.addAction("图例图层")
        legend_action.triggered.connect(lambda: self.create_new_layer("legend"))
        
        return menu
    
    def create_new_layer(self, layer_type):
        """创建新图层"""
        dialog = None
        
        # 根据图层类型打开对应的对话框
        if layer_type == "image":
            dialog = ImageLayerDialog(self)
        elif layer_type == "contour":
            dialog = ContourLayerDialog(self)
        elif layer_type == "scale":
            dialog = ScaleLayerDialog(self)
        elif layer_type == "legend":
            dialog = LegendLayerDialog(self)
        else:
            QMessageBox.warning(self, "错误", f"未知的图层类型: {layer_type}")
            return
        
        # 显示对话框
        if dialog.exec() == QDialog.DialogCode.Accepted:
            layer_data = dialog.get_layer_data()
            
            if not layer_data.get("name"):
                QMessageBox.warning(self, "错误", "请输入图层名称")
                return
            
            try:
                # 创建图层并存储数据
                if not hasattr(self.model, 'layer_manager'):
                    QMessageBox.warning(self, "警告", "模型未初始化图层管理器！")
                    return
                
                # 创建图层对象
                new_layer = self.model.layer_manager.create_layer(
                    name=layer_data["name"],
                    layer_type=layer_type,
                    color="#FF0000"  # 默认红色
                )
                
                # 将对话框中的数据存储到图层对象中
                for key, value in layer_data.items():
                    if key != "name":  # name已经在create_layer中设置
                        setattr(new_layer, key, value)
                
                # 将所有新建的图层移到图层列表的第一位（确保显示在列表的第1位）
                layer_manager = self.model.layer_manager
                if new_layer in layer_manager.layers:
                    # 移除图层
                    layer_manager.layers.remove(new_layer)
                    # 直接插入到第一位（索引0），这样在所有图层中的第1位
                    layer_manager.layers.insert(0, new_layer)
                    
                    # 新建图层时，不自动选中图像图层（避免外框处于选中状态）
                    # 用户需要点击图像图层才会选中它
                
                self.update_layer_list()
                # 不自动选中新建的图层
                # 通知画布更新
                if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                    self.main_window.cad2d_editor.update_plot()
                QMessageBox.information(self, "成功", f"已创建新图层: {layer_data['name']}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"创建图层失败：{str(e)}")
    
    def update_layer_list(self):
        """更新图层列表显示（统一、清晰的逻辑）
        
        图层列表显示顺序 = layer_manager.layers的顺序（第1位在最上面）
        系统图层（绘制线条、块体填充等）附加在后面，不可移动顺序
        """
        self.layer_list.clear()
        
        # 存储所有图层信息
        all_layers = []
        
        # 获取CAD2DEditor实例
        cad2d_editor = None
        if self.main_window:
            if hasattr(self.main_window, 'cad2d_editor'):
                cad2d_editor = self.main_window.cad2d_editor
        
        # ========== 第一部分：layer_manager.layers中的图层（按实际顺序显示）==========
        # 这些图层可以移动顺序，图层列表顺序 = 画布显示顺序（第1位在最上层）
        # 检查是否有图层被标记为"显示在系统图层之后"
        layer_after_system = getattr(self.model, '_layer_after_system', None)
        
        if hasattr(self.model, 'layer_manager'):
            layer_manager = self.model.layer_manager
            # 先显示不在"系统图层之后"的图层
            for layer in layer_manager.layers:
                # 如果这个图层被标记为"显示在系统图层之后"，跳过它，稍后处理
                if layer == layer_after_system:
                    continue
                    
                layer_type = getattr(layer, 'layer_type', 'stratum')
                
                # 根据图层类型确定显示名称
                if layer_type == 'stratum':
                    display_name = "画布图层"
                    # 同步画布图层的可见性到模型外框
                    if not hasattr(self.model, '_model_border_visible'):
                        self.model._model_border_visible = getattr(layer, 'visible', True)
                elif layer_type in ['image', 'contour', 'scale', 'legend']:
                    display_name = self.get_layer_display_name(layer)
                else:
                    display_name = self.get_layer_display_name(layer)
                
                all_layers.append({
                    "name": display_name,
                    "visible": getattr(layer, 'visible', True),
                    "layer_object": layer,
                    "layer_type": layer_type
                })
        
        # ========== 第二部分：系统图层（附加在后面，不可移动顺序）==========
        # 支持图层显示在系统图层之间，通过layer_after_system_index控制
        # 如果layer_after_system不为None，说明有图层要显示在系统图层之后
        # layer_after_system_index表示应该显示在第几个系统图层之后（0表示在第一个系统图层之后）
        layer_after_system_index = getattr(self.model, '_layer_after_system_index', None)
        if layer_after_system_index is None:
            layer_after_system_index = 0  # 默认显示在第一个系统图层之后
        
        system_layers_list = []
        
        # 1. 绘制线条图层
        draw_lines_exists = cad2d_editor and hasattr(cad2d_editor, 'lines') and len(cad2d_editor.lines) > 0
        if draw_lines_exists:
            if not hasattr(self.model, '_draw_lines_visible'):
                self.model._draw_lines_visible = True
            system_layers_list.append({
                "name": "绘制线条图层",
                "visible": self.model._draw_lines_visible,
                "layer_object": None,
                "layer_type": "draw_lines_all"
            })
        
        # 插入显示在系统图层之后的图层（在指定位置）
        # 如果layer_after_system不为None，且layer_after_system_index指向当前系统图层索引
        if layer_after_system and layer_after_system_index == 0 and len(system_layers_list) > 0:
            # 在第一个系统图层之后插入
            layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
            if layer_type == 'stratum':
                display_name = "画布图层"
            elif layer_type in ['image', 'contour', 'scale', 'legend']:
                display_name = self.get_layer_display_name(layer_after_system)
            else:
                display_name = self.get_layer_display_name(layer_after_system)
            
            all_layers.extend(system_layers_list)  # 先添加第一个系统图层
            all_layers.append({  # 然后添加显示在系统图层之后的图层
                "name": display_name,
                "visible": getattr(layer_after_system, 'visible', True),
                "layer_object": layer_after_system,
                "layer_type": layer_type
            })
            system_layers_list = []  # 清空，后续系统图层继续添加
        else:
            # 如果没有图层要插入在这里，直接添加第一个系统图层
            all_layers.extend(system_layers_list)
            system_layers_list = []
        
        # 2. 电阻率块体赋值图层
        system_layer_idx = 1  # 当前系统图层索引
        if hasattr(self.model, 'blocks') and self.model.blocks:
            if not hasattr(self.model, '_block_fill_visible'):
                self.model._block_fill_visible = True
            
            # 检查是否需要在这个系统图层之后插入图层
            if layer_after_system and layer_after_system_index == system_layer_idx:
                # 先添加系统图层
                all_layers.append({
                    "name": "电阻率块体赋值图层",
                    "visible": self.model._block_fill_visible,
                    "layer_object": None,
                    "layer_type": "block_fill"
                })
                # 然后添加显示在系统图层之后的图层
                layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
                if layer_type == 'stratum':
                    display_name = "画布图层"
                elif layer_type in ['image', 'contour', 'scale', 'legend']:
                    display_name = self.get_layer_display_name(layer_after_system)
                else:
                    display_name = self.get_layer_display_name(layer_after_system)
                all_layers.append({
                    "name": display_name,
                    "visible": getattr(layer_after_system, 'visible', True),
                    "layer_object": layer_after_system,
                    "layer_type": layer_type
                })
            else:
                all_layers.append({
                    "name": "电阻率块体赋值图层",
                    "visible": self.model._block_fill_visible,
                    "layer_object": None,
                    "layer_type": "block_fill"
                })
            system_layer_idx += 1
        
        # 3. 网格剖分图层
        if hasattr(self.model, 'mesh') and self.model.mesh is not None:
            if not hasattr(self.model, '_mesh_visible'):
                self.model._mesh_visible = True
            
            # 检查是否需要在这个系统图层之后插入图层
            if layer_after_system and layer_after_system_index == system_layer_idx:
                all_layers.append({
                    "name": "网格剖分图层",
                    "visible": self.model._mesh_visible,
                    "layer_object": None,
                    "layer_type": "mesh"
                })
                layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
                if layer_type == 'stratum':
                    display_name = "画布图层"
                elif layer_type in ['image', 'contour', 'scale', 'legend']:
                    display_name = self.get_layer_display_name(layer_after_system)
                else:
                    display_name = self.get_layer_display_name(layer_after_system)
                all_layers.append({
                    "name": display_name,
                    "visible": getattr(layer_after_system, 'visible', True),
                    "layer_object": layer_after_system,
                    "layer_type": layer_type
                })
            else:
                all_layers.append({
                    "name": "网格剖分图层",
                    "visible": self.model._mesh_visible,
                    "layer_object": None,
                    "layer_type": "mesh"
                })
            system_layer_idx += 1
        
        # 4. 块体标注图层
        if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
            if not hasattr(self.model, '_block_annotation_visible'):
                self.model._block_annotation_visible = True
            
            # 检查是否需要在这个系统图层之后插入图层
            if layer_after_system and layer_after_system_index == system_layer_idx:
                all_layers.append({
                    "name": "块体标注图层",
                    "visible": self.model._block_annotation_visible,
                    "layer_object": None,
                    "layer_type": "block_annotation"
                })
                layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
                if layer_type == 'stratum':
                    display_name = "画布图层"
                elif layer_type in ['image', 'contour', 'scale', 'legend']:
                    display_name = self.get_layer_display_name(layer_after_system)
                else:
                    display_name = self.get_layer_display_name(layer_after_system)
                all_layers.append({
                    "name": display_name,
                    "visible": getattr(layer_after_system, 'visible', True),
                    "layer_object": layer_after_system,
                    "layer_type": layer_type
                })
            else:
                all_layers.append({
                    "name": "块体标注图层",
                    "visible": self.model._block_annotation_visible,
                    "layer_object": None,
                    "layer_type": "block_annotation"
                })
            system_layer_idx += 1
        
        # 5. 电阻率图层（如果没有块体填充图层）
        if hasattr(self.model, 'cell_params') and self.model.cell_params is not None:
            if not (hasattr(self.model, 'blocks') and self.model.blocks):
                if not hasattr(self.model, '_resistivity_visible'):
                    self.model._resistivity_visible = True
                
                # 检查是否需要在这个系统图层之后插入图层
                if layer_after_system and layer_after_system_index == system_layer_idx:
                    all_layers.append({
                        "name": "电阻率图层",
                        "visible": self.model._resistivity_visible,
                        "layer_object": None,
                        "layer_type": "resistivity"
                    })
                    layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
                    if layer_type == 'stratum':
                        display_name = "画布图层"
                    elif layer_type in ['image', 'contour', 'scale', 'legend']:
                        display_name = self.get_layer_display_name(layer_after_system)
                    else:
                        display_name = self.get_layer_display_name(layer_after_system)
                    all_layers.append({
                        "name": display_name,
                        "visible": getattr(layer_after_system, 'visible', True),
                        "layer_object": layer_after_system,
                        "layer_type": layer_type
                    })
                else:
                    all_layers.append({
                        "name": "电阻率图层",
                        "visible": self.model._resistivity_visible,
                        "layer_object": None,
                        "layer_type": "resistivity"
                    })
                system_layer_idx += 1
        
        # ========== 如果图层标记为"显示在系统图层之后"但还没有插入，则在最后添加 ==========
        if layer_after_system and layer_after_system_index >= system_layer_idx:
            layer_type = getattr(layer_after_system, 'layer_type', 'stratum')
            if layer_type == 'stratum':
                display_name = "画布图层"
            elif layer_type in ['image', 'contour', 'scale', 'legend']:
                display_name = self.get_layer_display_name(layer_after_system)
            else:
                display_name = self.get_layer_display_name(layer_after_system)
            all_layers.append({
                "name": display_name,
                "visible": getattr(layer_after_system, 'visible', True),
                "layer_object": layer_after_system,
                "layer_type": layer_type
            })
        
        # 显示所有图层（按顺序添加到列表）
        for layer_info in all_layers:
            item = QListWidgetItem()
            
            # 创建复选框
            checkbox = QCheckBox()
            checkbox.setText(layer_info["name"])
            checkbox.setChecked(layer_info["visible"])
            checkbox.layer_info = layer_info  # 保存图层信息
            
            # 连接可见性改变事件
            checkbox.stateChanged.connect(
                lambda state, info=layer_info: self.on_visibility_changed(info, state == Qt.CheckState.Checked.value)
            )
            
            # 将复选框作为item的widget
            self.layer_list.addItem(item)
            self.layer_list.setItemWidget(item, checkbox)
        
        # 强制刷新列表显示
        self.layer_list.repaint()
    
    def get_layer_display_name(self, layer):
        """获取图层的显示名称"""
        if hasattr(layer, 'name'):
            return layer.name
        elif hasattr(layer, 'layer_id'):
            return f"图层{layer.layer_id}"
        else:
            return "未知图层"
    
    def on_visibility_changed(self, layer_info, checked):
        """图层可见性改变"""
        layer_type = layer_info.get("layer_type")
        
        # 获取CAD2DEditor实例
        cad2d_editor = None
        if self.main_window:
            if hasattr(self.main_window, 'cad2d_editor'):
                cad2d_editor = self.main_window.cad2d_editor
        
        if layer_type == "stratum":
            # 画布图层（控制模型外框）
            layer = layer_info.get("layer_object")
            if layer:
                layer.visible = checked
                # 将画布图层的可见性同步到模型外框可见性
                self.model._model_border_visible = checked
            # 通知画布更新
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type == "draw_lines_all":
            # 所有绘制线条图层
            self.model._draw_lines_visible = checked
            # 通知画布更新
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type == "draw_line":
            # 单个绘制线条图层
            layer = layer_info["layer_object"]
            if layer:
                layer.visible = checked
                # 通知画布更新
                if cad2d_editor:
                    cad2d_editor.update_plot()
        elif layer_type == "block_annotation":
            # 块体标注图层
            self.model._block_annotation_visible = checked
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type == "mesh":
            # 网格图层
            self.model._mesh_visible = checked
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type == "resistivity":
            # 电阻率图层
            self.model._resistivity_visible = checked
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type == "block_fill":
            # 块体填充图层
            self.model._block_fill_visible = checked
            if cad2d_editor:
                cad2d_editor.update_plot()
        elif layer_type in ['image', 'contour', 'scale', 'legend']:
            # 新建图层类型
            layer = layer_info["layer_object"]
            if layer:
                layer.visible = checked
                if cad2d_editor:
                    cad2d_editor.update_plot()
    
    def on_layer_item_changed(self, item):
        """图层项改变（复选框状态改变）"""
        pass
    
    def on_layer_item_clicked(self, item):
        """图层项点击"""
        pass
    
    def get_selected_layer(self):
        """获取当前选中的图层"""
        current_item = self.layer_list.currentItem()
        if current_item:
            widget = self.layer_list.itemWidget(current_item)
            if widget and hasattr(widget, 'layer_info'):
                return widget.layer_info
        return None
    
    def delete_selected_layer(self):
        """删除选中的图层"""
        layer_info = self.get_selected_layer()
        if not layer_info:
            QMessageBox.warning(self, "提示", "请先选择一个图层")
            return
        
        layer_type = layer_info.get("layer_type")
        layer_name = layer_info.get("name")
        
        # 系统图层（如网格、电阻率等）不能删除
        if layer_type in ["mesh", "resistivity", "block_fill", "block_annotation"]:
            QMessageBox.information(self, "提示", f"'{layer_name}' 是系统图层，不能删除。可以通过取消勾选来隐藏。")
            return
        
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除图层 '{layer_name}' 吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                layer = layer_info.get("layer_object")
                if layer and hasattr(layer, 'layer_id'):
                    if hasattr(self.model, 'layer_manager'):
                        self.model.layer_manager.remove_layer(layer.layer_id)
                self.update_layer_list()
                QMessageBox.information(self, "成功", "图层已删除")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"删除图层失败：{str(e)}")
    
    def _select_layer_after_move(self, layer, layer_type):
        """在图层移动后重新选中它，让用户直观看到图层的新位置"""
        if layer_type == "draw_lines_all":
            # 对于绘制线条图层，通过名称查找
            target_name = "绘制线条图层"
        elif layer:
            # 对于其他图层，通过图层对象查找
            target_name = getattr(layer, 'name', None)
            if not target_name:
                target_name = self.get_layer_display_name(layer)
        else:
            return
        
        # 在图层列表中查找对应的项目并选中
        for i in range(self.layer_list.count()):
            item = self.layer_list.item(i)
            widget = self.layer_list.itemWidget(item)
            if widget and isinstance(widget, QCheckBox):
                if widget.text() == target_name:
                    self.layer_list.setCurrentItem(item)
                    break
    
    def move_layer_up(self):
        """图层上移（支持图像图层等新建图层类型）"""
        layer_info = self.get_selected_layer()
        if not layer_info:
            QMessageBox.warning(self, "提示", "请先选择一个图层")
            return
        
        layer_type = layer_info.get("layer_type")
        layer = layer_info.get("layer_object")
        
        # 允许移动自定义图层（stratum画布图层、image、contour、scale、legend）和绘制线条图层
        if layer_type not in ["stratum", "image", "contour", "scale", "legend", "draw_lines_all"]:
            QMessageBox.information(self, "提示", "只有自定义图层可以移动顺序")
            return
        
        # 处理"绘制线条图层"虚拟图层的移动
        if layer_type == "draw_lines_all":
            # "绘制线条图层"是虚拟图层，通过调整位置索引来移动
            if not hasattr(self.model, '_draw_lines_layer_position'):
                self.model._draw_lines_layer_position = None
            
            # 计算当前"绘制线条图层"在显示列表中的位置
            layer_manager = self.model.layer_manager
            custom_layer_count = sum(1 for layer in layer_manager.layers 
                                   if getattr(layer, 'layer_type', 'stratum') in ['stratum', 'image', 'contour', 'scale', 'legend'])
            
            current_pos = self.model._draw_lines_layer_position if self.model._draw_lines_layer_position is not None else custom_layer_count
            
            # 上移：位置减1（无限制，可以移到任何位置之前）
            self.model._draw_lines_layer_position = current_pos - 1
            self.update_layer_list()
            # 移动后保持选中状态，让用户直观看到图层的新位置
            self._select_layer_after_move(None, "draw_lines_all")
            # 强制刷新列表显示
            self.layer_list.viewport().update()
            QApplication.processEvents()
            return
        
        if not layer or not hasattr(self.model, 'layer_manager'):
            return
        
        try:
            layer_manager = self.model.layer_manager
            layers_list = layer_manager.layers  # 获取图层列表的引用
            
            if layer not in layers_list:
                return
            
            idx = layers_list.index(layer)
            
            # 如果这个图层被标记为"显示在系统图层之后"，需要逐层上移
            if hasattr(self.model, '_layer_after_system') and self.model._layer_after_system == layer:
                # 获取当前的系统图层索引
                layer_after_system_index = getattr(self.model, '_layer_after_system_index', None)
                if layer_after_system_index is not None and layer_after_system_index > 0:
                    # 如果索引 > 0，减少索引（上移一层，移动到前一个系统图层之后）
                    self.model._layer_after_system_index = layer_after_system_index - 1
                    print(f"图层 '{getattr(layer, 'name', '未知')}' 在系统图层之后上移: 从索引 {layer_after_system_index} 移动到 {self.model._layer_after_system_index}")
                    
                    # 如果是图像图层，更新编辑状态
                    if layer_type == "image":
                        if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                            cad2d_editor = self.main_window.cad2d_editor
                            # 如果上移到第一个系统图层之后（索引0），并且现在在layer_manager.layers的第一个位置，可以编辑
                            if self.model._layer_after_system_index == 0 and idx == 0:
                                cad2d_editor.selected_image_layer = layer
                            else:
                                if cad2d_editor.selected_image_layer == layer:
                                    cad2d_editor.selected_image_layer = None
                            cad2d_editor.update_plot()
                    
                    # 更新图层列表显示
                    self.update_layer_list()
                    self._select_layer_after_move(layer, layer_type)
                    self.layer_list.viewport().update()
                    QApplication.processEvents()
                    return
                elif layer_after_system_index == 0:
                    # 如果索引 == 0（在第一个系统图层之后），清除标记，回到layer_manager.layers的正常顺序
                    # 但需要确保图层在layer_manager.layers的最后一个位置，这样它才能继续上移
                    self.model._layer_after_system = None
                    self.model._layer_after_system_index = None
                    print(f"图层 '{getattr(layer, 'name', '未知')}' 从系统图层之后返回到layer_manager.layers")
                    
                    # 如果图层不在最后一个位置，移动到最后一个位置
                    if idx < len(layers_list) - 1:
                        # 将图层移动到最后一个位置
                        layers_list.pop(idx)
                        layers_list.append(layer)
                        # idx 现在是最后一个位置，不再上移，直接返回
                        print(f"图层 '{getattr(layer, 'name', '未知')}' 移动到layer_manager.layers的最后一个位置")
                        # 更新图层列表显示
                        self.update_layer_list()
                        self._select_layer_after_move(layer, layer_type)
                        self.layer_list.viewport().update()
                        QApplication.processEvents()
                        return
                    # 如果已经在最后一个位置，继续执行下面的正常交换逻辑（上移一层）
                else:
                    # 如果索引为None或其他值，直接清除标记
                    self.model._layer_after_system = None
                    self.model._layer_after_system_index = None
            
            # 检查前一个图层是否也是同类型的自定义图层，或者允许跨类型移动
            if idx > 0:
                # 交换图层位置
                layers_list[idx], layers_list[idx - 1] = layers_list[idx - 1], layers_list[idx]
                print(f"图层 '{getattr(layer, 'name', '未知')}' 上移: 从位置 {idx} 移动到 {idx - 1}")
                
                # 如果是图像图层上移到第一位，自动选中它
                if layer_type == "image":
                    if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                        cad2d_editor = self.main_window.cad2d_editor
                        # 检查该图层是否现在是第一位（可编辑）
                        topmost_image_layer = cad2d_editor._get_topmost_image_layer()
                        if topmost_image_layer == layer:
                            # 如果上移到第一位，自动选中
                            cad2d_editor.selected_image_layer = layer
                        else:
                            # 如果上移的图层不是第一位，清除之前的选中状态
                            if cad2d_editor.selected_image_layer == layer:
                                cad2d_editor.selected_image_layer = None
                        cad2d_editor.update_plot()
                
                # 更新图层列表显示（这会重新构建列表，反映新的图层顺序）
                self.update_layer_list()
                
                # 移动后保持选中状态，让用户直观看到图层的新位置
                # 注意：必须在update_layer_list()之后调用，因为列表已经被重新创建
                self._select_layer_after_move(layer, layer_type)
                
                # 强制刷新列表显示（确保立即看到变化）
                self.layer_list.viewport().update()
                QApplication.processEvents()  # 处理事件队列，确保UI立即更新
            else:
                QMessageBox.information(self, "提示", "图层已在最顶层")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"上移图层失败：{str(e)}")
    
    def move_layer_down(self):
        """图层下移（支持图像图层等新建图层类型）"""
        layer_info = self.get_selected_layer()
        if not layer_info:
            QMessageBox.warning(self, "提示", "请先选择一个图层")
            return
        
        layer_type = layer_info.get("layer_type")
        layer = layer_info.get("layer_object")
        
        # 允许移动自定义图层（stratum画布图层、image、contour、scale、legend）和绘制线条图层
        if layer_type not in ["stratum", "image", "contour", "scale", "legend", "draw_lines_all"]:
            QMessageBox.information(self, "提示", "只有自定义图层可以移动顺序")
            return
        
        # 处理"绘制线条图层"虚拟图层的移动
        if layer_type == "draw_lines_all":
            # "绘制线条图层"是虚拟图层，通过调整位置索引来移动
            if not hasattr(self.model, '_draw_lines_layer_position'):
                self.model._draw_lines_layer_position = None
            
            # 计算当前"绘制线条图层"在显示列表中的位置
            layer_manager = self.model.layer_manager
            custom_layer_count = sum(1 for layer in layer_manager.layers 
                                   if getattr(layer, 'layer_type', 'stratum') in ['stratum', 'image', 'contour', 'scale', 'legend'])
            
            current_pos = self.model._draw_lines_layer_position if self.model._draw_lines_layer_position is not None else custom_layer_count
            
            # 下移：位置加1（无限制，可以移到任何位置之后）
            self.model._draw_lines_layer_position = current_pos + 1
            self.update_layer_list()
            # 移动后保持选中状态，让用户直观看到图层的新位置
            self._select_layer_after_move(None, "draw_lines_all")
            # 确保界面立即刷新
            self.layer_list.update()
            self.layer_list.repaint()
            return
        
        if not layer or not hasattr(self.model, 'layer_manager'):
            return
        
        try:
            layer_manager = self.model.layer_manager
            layers_list = layer_manager.layers
            
            # 在所有图层中找到对应的索引
            if layer not in layers_list:
                return
            
            idx = layers_list.index(layer)
            # 检查是否在layer_manager.layers中已经是最后一个
            if idx < len(layers_list) - 1:
                # 交换图层位置
                layers_list[idx], layers_list[idx + 1] = layers_list[idx + 1], layers_list[idx]
                print(f"图层 '{getattr(layer, 'name', '未知')}' 下移: 从位置 {idx} 移动到 {idx + 1}")
                
                # 如果是图像图层下移，清除CAD2DEditor中的选中状态和所有编辑状态
                if layer_type == "image":
                    if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                        cad2d_editor = self.main_window.cad2d_editor
                        # 清除选中状态和所有编辑操作状态
                        cad2d_editor.selected_image_layer = None
                        cad2d_editor.is_dragging_image = False
                        cad2d_editor.is_resizing_image = False
                        cad2d_editor.image_drag_start_pos = None
                        cad2d_editor.image_resize_corner = None
                        cad2d_editor.image_original_params = None
                        cad2d_editor.update_plot()
                
                # 更新图层列表显示（这会重新构建列表，反映新的图层顺序）
                self.update_layer_list()
                
                # 移动后保持选中状态，让用户直观看到图层的新位置
                # 注意：必须在update_layer_list()之后调用，因为列表已经被重新创建
                self._select_layer_after_move(layer, layer_type)
                
                # 强制刷新列表显示（确保立即看到变化）
                self.layer_list.viewport().update()
                QApplication.processEvents()  # 处理事件队列，确保UI立即更新
            else:
                # 在layer_manager.layers中已经是最后一个
                # 但用户可能希望它在显示列表中排在系统图层之后
                # 我们可以通过标记这个图层为"显示在系统图层之后"来实现
                # 并且通过layer_after_system_index控制显示在第几个系统图层之后
                
                # 初始化标记
                if not hasattr(self.model, '_layer_after_system'):
                    self.model._layer_after_system = None
                if not hasattr(self.model, '_layer_after_system_index'):
                    self.model._layer_after_system_index = None
                
                # 如果这个图层还没有被标记为"显示在系统图层之后"
                if self.model._layer_after_system != layer:
                    # 标记这个图层为"显示在系统图层之后"
                    self.model._layer_after_system = layer
                    self.model._layer_after_system_index = 0  # 默认显示在第一个系统图层之后
                    print(f"图层 '{getattr(layer, 'name', '未知')}' 标记为显示在系统图层之后（索引：{self.model._layer_after_system_index}）")
                    
                    # 如果是图像图层，清除CAD2DEditor中的选中状态和所有编辑状态
                    if layer_type == "image":
                        if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                            cad2d_editor = self.main_window.cad2d_editor
                            # 清除选中状态和所有编辑操作状态
                            cad2d_editor.selected_image_layer = None
                            cad2d_editor.is_dragging_image = False
                            cad2d_editor.is_resizing_image = False
                            cad2d_editor.image_drag_start_pos = None
                            cad2d_editor.image_resize_corner = None
                            cad2d_editor.image_original_params = None
                            cad2d_editor.update_plot()
                    
                    # 更新图层列表显示（这会重新构建列表，反映新的图层顺序）
                    self.update_layer_list()
                    
                    # 移动后保持选中状态，让用户直观看到图层的新位置
                    self._select_layer_after_move(layer, layer_type)
                    
                    # 强制刷新列表显示
                    self.layer_list.viewport().update()
                    QApplication.processEvents()
                else:
                    # 已经标记为"显示在系统图层之后"，继续下移（增加索引，显示在下一个系统图层之后）
                    # 计算可用的系统图层数量
                    # 需要获取cad2d_editor来判断draw_lines_exists
                    cad2d_editor = None
                    if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                        cad2d_editor = self.main_window.cad2d_editor
                    draw_lines_exists = cad2d_editor and hasattr(cad2d_editor, 'lines') and len(cad2d_editor.lines) > 0
                    
                    system_layer_count = 0
                    if draw_lines_exists:
                        system_layer_count += 1  # 0: 绘制线条图层
                    if hasattr(self.model, 'blocks') and self.model.blocks:
                        system_layer_count += 1  # 1: 电阻率块体赋值图层
                    if hasattr(self.model, 'mesh') and self.model.mesh is not None:
                        system_layer_count += 1  # 2: 网格剖分图层
                    if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
                        system_layer_count += 1  # 3: 块体标注图层
                    if hasattr(self.model, 'cell_params') and self.model.cell_params is not None:
                        if not (hasattr(self.model, 'blocks') and self.model.blocks):
                            system_layer_count += 1  # 4: 电阻率图层（如果没有块体填充图层）
                    
                    current_index = self.model._layer_after_system_index if self.model._layer_after_system_index is not None else 0
                    # system_layer_count 是系统图层的总数，索引范围是 0 到 system_layer_count-1
                    # 如果 current_index >= system_layer_count - 1，说明已经在最后一个系统图层之后了
                    if current_index < system_layer_count - 1:
                        # 可以继续下移，增加索引
                        self.model._layer_after_system_index = current_index + 1
                        print(f"图层 '{getattr(layer, 'name', '未知')}' 继续下移，显示在第 {self.model._layer_after_system_index} 个系统图层之后")
                        
                        # 如果是图像图层，清除CAD2DEditor中的选中状态和所有编辑状态
                        if layer_type == "image":
                            if self.main_window and hasattr(self.main_window, 'cad2d_editor'):
                                cad2d_editor = self.main_window.cad2d_editor
                                cad2d_editor.selected_image_layer = None
                                cad2d_editor.is_dragging_image = False
                                cad2d_editor.is_resizing_image = False
                                cad2d_editor.image_drag_start_pos = None
                                cad2d_editor.image_resize_corner = None
                                cad2d_editor.image_original_params = None
                                cad2d_editor.update_plot()
                        
                        # 更新图层列表显示
                        self.update_layer_list()
                        
                        # 移动后保持选中状态
                        self._select_layer_after_move(layer, layer_type)
                        
                        # 强制刷新列表显示
                        self.layer_list.viewport().update()
                        QApplication.processEvents()
                    else:
                        # 已经在最后一个系统图层之后，无法再下移
                        QMessageBox.information(self, "提示", "图层已在最底层")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"下移图层失败：{str(e)}")

