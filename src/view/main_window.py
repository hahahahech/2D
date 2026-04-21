import sys
import os
import logging
import numpy as np
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QMenuBar, 
                             QMenu, QMessageBox, QFileDialog, QDialog, QToolBar)
from PyQt6.QtGui import QIcon, QKeySequence, QAction, QShortcut
from PyQt6.QtCore import Qt

# 从统一工具模块导入图标函数
from src.utils.ui_utils import get_app_icon, get_menu_icon
from .cad2d_editor import CAD2DEditor
# from .cad3d_editor import CAD3DEditor  # 3D编辑器已禁用

from .dialog.model_properties_dialog import ModelPropertiesDialog  # 导入模型属性对话框
from .dialog.layer_management_dialog import LayerManagementDialog  # 导入图层管理对话框
from src.model.em2d_model import EM2DModel
# from src.model.em3d_model import EM3DModel  # 3D编辑器已禁用
from src.utils.file_io import ProjectIO

# 确保日志目录存在
logs_dir = "logs"
if not os.path.exists(logs_dir):
    os.makedirs(logs_dir)

# 配置日志
logging.basicConfig(
    filename=os.path.join(logs_dir, "app.log"),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

class MainWindow(QMainWindow):
    """商用级主窗口（2D专用版本，支持图层编辑权限+模型范围锁定）"""
    def __init__(self, model_extent=None, profile_name=None, work_dir=None):
        super().__init__()
        self.setWindowTitle("EMXModeler")
        self.setGeometry(100, 100, 1400, 800)
        # 设置窗口图标
        self.setWindowIcon(get_app_icon())

        # 初始化模型：仅使用2D模型（3D已禁用）
        self.model_2d = EM2DModel()
        # self.model_3d = EM3DModel()  # 3D编辑器已禁用
        self.current_dim = 2  # 默认2D（仅支持2D）
        self.project_io = ProjectIO()
        
        # 工程文件路径和修改状态跟踪
        self.current_project_path = None  # 当前打开的工程文件路径
        self.is_modified = False  # 工程是否已修改（未保存）
        
        # 模型范围锁定（启动/新建工程时强制设置）
        self.model_extent = model_extent  # 从外部传入或为None
        self.extent_locked = False  # 范围锁定标记
        
        # 剖面名称（用于保存项目时的默认文件名）
        self.default_profile_name = profile_name  # 从外部传入的剖面名称
        
        # 工作目录（用于自动保存）
        self.work_dir = work_dir  # 如果指定了工作目录，保存时不弹窗

        # 初始化UI：先加载2D编辑器 + 启动时强制设置模型范围
        self.init_menu()
        self.init_toolbar()
        self.init_central_widget()
        
        # 隐藏主窗口状态栏
        self.statusBar().setVisible(False)
        
        # 启动时强制设置模型范围（如果没有从外部传入则弹窗）
        self._setup_model_extent()
        
        # 窗口最大化
        self.showMaximized()
        
        # 初始化窗口标题
        self._update_window_title()

        # 全局异常捕获
        sys.excepthook = self.handle_exception
    
    def mark_modified(self):
        """标记工程已修改"""
        if not self.is_modified:
            self.is_modified = True
            self._update_window_title()

    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """全局异常处理"""
        logging.error("未捕获异常", exc_info=(exc_type, exc_value, exc_traceback))
        QMessageBox.critical(self, "严重错误", f"软件发生错误:\n{str(exc_value)}\n请查看日志获取详情。")
   
    # src/view/main_window.py
    def _setup_model_extent(self):
        """设置模型范围（使用外部传入或默认值）"""
        # 如果没有从外部传入模型范围，使用默认值
        if self.model_extent is None:
            self.model_extent = [0.0, 1000.0, 0.0, 1000.0]  # 默认2D范围
            logging.info("使用默认模型范围: [0, 1000, 0, 1000]")
        else:
            logging.info(f"使用外部传入的模型范围: {self.model_extent}")
        
        # 设置模型范围
        self.extent_locked = True
        self.model_2d.extent = self.model_extent
        self.current_dim = 2
        self.view_locked_to_2d = True
        self._lock_view_to_2d()
        
        # 更新编辑器模型
        self.cad2d_editor.update_model(self.model_2d)
        
        # 通知编辑器锁定范围
        self.cad2d_editor.set_extent_locked(True)
    
    

    def init_menu(self):
        """初始化菜单栏（保留视图切换，默认2D）"""
        menu_bar = self.menuBar()

        # 文件菜单（新增：新建工程时重置模型范围）
        file_menu = menu_bar.addMenu("文件")
        new_action = QAction("新建工程", self)
        new_action.setIcon(get_menu_icon("12.png"))
        new_action.setShortcut(QKeySequence("Ctrl+N"))
        new_action.triggered.connect(self.new_project)
        open_action = QAction("打开工程", self)
        open_action.setIcon(get_menu_icon("13.png"))
        open_action.setShortcut(QKeySequence("Ctrl+O"))
        open_action.triggered.connect(self.open_project)
        save_action = QAction("保存工程", self)
        save_action.setIcon(get_menu_icon("6.png"))
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self.save_project)
        file_menu.addAction(new_action)
        file_menu.addAction(open_action)
        file_menu.addAction(save_action)
        file_menu.addSeparator()
        # 保存图像菜单项
        save_image_action = QAction("保存图像", self)
        save_image_action.setIcon(get_menu_icon("3.png"))
        save_image_action.triggered.connect(self.on_save_image)
        file_menu.addAction(save_image_action)
        # 模型属性菜单项
        properties_action = QAction("模型属性", self)
        properties_action.setIcon(get_menu_icon("2.png"))
        properties_action.triggered.connect(self.show_model_properties)
        file_menu.addAction(properties_action)
        # 导出正演模型菜单项
        export_forward_model_action = QAction("导出正演模型", self)
        export_forward_model_action.setIcon(get_menu_icon("24.png"))
        export_forward_model_action.triggered.connect(self.on_export_forward_model)
        file_menu.addAction(export_forward_model_action)
        file_menu.addSeparator()
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 编辑菜单
        edit_menu = menu_bar.addMenu("编辑(E)")
        
        # 1. 撤销 - 快捷键只在工具栏中定义，避免冲突
        undo_action = QAction("撤销", self)
        undo_action.setIcon(get_menu_icon("14.png"))
        # undo_action.setShortcut(QKeySequence("Ctrl+Z"))  # 移除，由工具栏统一管理
        undo_action.triggered.connect(self.on_undo)
        edit_menu.addAction(undo_action)
        
        # 2. 重做 - 快捷键只在工具栏中定义，避免冲突
        redo_action = QAction("重做", self)
        redo_action.setIcon(get_menu_icon("15.png"))
        # redo_action.setShortcut(QKeySequence("Ctrl+Y"))  # 移除，由工具栏统一管理
        redo_action.triggered.connect(self.on_redo)
        edit_menu.addAction(redo_action)
        
        # 3. 拷贝 - 快捷键只在工具栏中定义，避免冲突
        copy_action = QAction("拷贝", self)
        copy_action.setIcon(get_menu_icon("4.png"))
        # copy_action.setShortcut(QKeySequence("Ctrl+C"))  # 移除，由工具栏统一管理
        copy_action.triggered.connect(self.on_copy)
        edit_menu.addAction(copy_action)
        
        # 4. 粘贴 - 快捷键只在工具栏中定义，避免冲突
        paste_action = QAction("粘贴", self)
        paste_action.setIcon(get_menu_icon("5.png"))
        # paste_action.setShortcut(QKeySequence("Ctrl+V"))  # 移除，由工具栏统一管理
        paste_action.triggered.connect(self.on_paste)
        edit_menu.addAction(paste_action)
        
        edit_menu.addSeparator()  # 分隔线
        
        # 5. 图层管理
        layer_management_action = QAction("图层管理", self)
        layer_management_action.setIcon(get_menu_icon("10.png"))
        layer_management_action.triggered.connect(self.show_layer_management)
        edit_menu.addAction(layer_management_action)
        
        # 6. 地层块属性编辑
        stratum_block_property_action = QAction("地层块属性编辑", self)
        stratum_block_property_action.setIcon(get_menu_icon("9.png"))
        stratum_block_property_action.triggered.connect(self.on_stratum_block_property_edit)
        edit_menu.addAction(stratum_block_property_action)
        
        # 7. 地层线编辑（可选中，默认选中）
        self.stratum_line_edit_action = QAction("地层线编辑", self)
        self.stratum_line_edit_action.setIcon(get_menu_icon("7.png"))
        self.stratum_line_edit_action.setCheckable(True)
        self.stratum_line_edit_action.setChecked(True)  # 默认选中
        self.stratum_line_edit_action.triggered.connect(self.on_stratum_line_edit)
        edit_menu.addAction(self.stratum_line_edit_action)
        
        # 8. 块体标注编辑（可选中，与地层线编辑互斥）
        self.block_annotation_edit_action = QAction("块体标注编辑", self)
        self.block_annotation_edit_action.setIcon(get_menu_icon("16.png"))
        self.block_annotation_edit_action.setCheckable(True)
        self.block_annotation_edit_action.triggered.connect(self.on_block_annotation_edit)
        edit_menu.addAction(self.block_annotation_edit_action)
        
        # 9. 测点布设（可切换）
        self.measurement_point_action = QAction("测点布设", self)
        self.measurement_point_action.setIcon(get_menu_icon("20.png"))
        self.measurement_point_action.setCheckable(True)
        self.measurement_point_action.setChecked(False)  # 默认不显示
        self.measurement_point_action.triggered.connect(self.on_measurement_point_layout)
        edit_menu.addAction(self.measurement_point_action)
        
        # 11. 创建块体
        create_block_action = QAction("创建块体", self)
        create_block_action.setIcon(get_menu_icon("19.png"))
        create_block_action.triggered.connect(self.on_create_block)
        edit_menu.addAction(create_block_action)
        
        edit_menu.addSeparator()  # 分隔线
        
        # 12. 生成结构化网格
        generate_struct_mesh_action = QAction("生成结构化网格", self)
        generate_struct_mesh_action.setIcon(get_menu_icon("22.png"))
        generate_struct_mesh_action.triggered.connect(self.on_generate_struct_mesh)
        edit_menu.addAction(generate_struct_mesh_action)
        
        # 13. 生成自适应三角网格
        generate_adaptive_tri_mesh_action = QAction("生成自适应三角网格", self)
        generate_adaptive_tri_mesh_action.setIcon(get_menu_icon("18.png"))
        generate_adaptive_tri_mesh_action.triggered.connect(self.on_generate_adaptive_tri_mesh)
        edit_menu.addAction(generate_adaptive_tri_mesh_action)
        
        edit_menu.addSeparator()  # 分隔线
        
        # 14. 参数设置
        param_setting_action = QAction("参数设置", self)
        param_setting_action.setIcon(get_menu_icon("17.png"))
        param_setting_action.triggered.connect(self.on_param_setting)
        edit_menu.addAction(param_setting_action)
        
        # 13. 数据导出
        data_export_action = QAction("数据导出", self)
        data_export_action.setIcon(get_menu_icon("21.png"))
        data_export_action.triggered.connect(self.on_data_export)
        edit_menu.addAction(data_export_action)

        # 视图菜单：默认2D选中
        view_menu = menu_bar.addMenu("视图")
        
        # 2D视图子菜单
        view_2d_menu = view_menu.addMenu("2D视图")
        self.view_2d_action = QAction("切换到2D视图", self)
        self.view_2d_action.setCheckable(True)
        self.view_2d_action.setChecked(True)  # 默认选中2D
        self.view_2d_action.triggered.connect(lambda: self.switch_dim(2))
        view_2d_menu.addAction(self.view_2d_action)
        
        # 重置视图（2D视图的子菜单项）
        reset_view_2d_action = QAction("重置视图", self)
        reset_view_2d_action.setIcon(get_menu_icon("23.png"))
        reset_view_2d_action.setShortcut(QKeySequence("Ctrl+R"))
        reset_view_2d_action.triggered.connect(self.on_reset_view_2d)
        view_2d_menu.addAction(reset_view_2d_action)
        
        # 3D视图
        self.view_3d_action = QAction("3D视图", self)
        self.view_3d_action.setCheckable(True)
        self.view_3d_action.triggered.connect(lambda: self.switch_dim(3))
        view_menu.addAction(self.view_3d_action)

        # 帮助菜单
        help_menu = menu_bar.addMenu("帮助")
        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
    
    def init_toolbar(self):
        """初始化工具栏"""
        toolbar = QToolBar("主工具栏", self)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)  # 只显示图标
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        
        # 文件菜单相关工具
        # 保存工程
        save_action = QAction(get_menu_icon("6.png"), "保存工程", self)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.setToolTip("保存工程 (Ctrl+S)")
        save_action.triggered.connect(self.save_project)
        toolbar.addAction(save_action)
        
        # 保存图像
        save_image_action = QAction(get_menu_icon("3.png"), "保存图像", self)
        save_image_action.setToolTip("保存图像")
        save_image_action.triggered.connect(self.on_save_image)
        toolbar.addAction(save_image_action)
        
        # 模型属性
        properties_action = QAction(get_menu_icon("2.png"), "模型属性", self)
        properties_action.setToolTip("模型属性")
        properties_action.triggered.connect(self.show_model_properties)
        toolbar.addAction(properties_action)
        
        # 导出正演模型
        export_forward_model_action = QAction(get_menu_icon("24.png"), "导出正演模型", self)
        export_forward_model_action.setToolTip("导出正演模型")
        export_forward_model_action.triggered.connect(self.on_export_forward_model)
        toolbar.addAction(export_forward_model_action)
        
        toolbar.addSeparator()
        
        # 编辑菜单相关工具
        # 注意：快捷键现在由编辑器统一管理（使用ApplicationShortcut上下文），
        # 这里只保留工具栏按钮，不设置快捷键，避免冲突并确保画布有焦点时也能工作
        
        # 撤销
        undo_action = QAction(get_menu_icon("14.png"), "撤销", self)
        # undo_action.setShortcut(QKeySequence("Ctrl+Z"))  # 由编辑器统一管理
        undo_action.setToolTip("撤销 (Ctrl+Z)")
        undo_action.triggered.connect(self.on_undo)
        toolbar.addAction(undo_action)
        
        # 重做
        redo_action = QAction(get_menu_icon("15.png"), "重做", self)
        # redo_action.setShortcut(QKeySequence("Ctrl+Y"))  # 由编辑器统一管理
        redo_action.setToolTip("重做 (Ctrl+Y)")
        redo_action.triggered.connect(self.on_redo)
        toolbar.addAction(redo_action)
        
        # 拷贝
        copy_action = QAction(get_menu_icon("4.png"), "拷贝", self)
        # copy_action.setShortcut(QKeySequence("Ctrl+C"))  # 由编辑器统一管理
        copy_action.setToolTip("拷贝 (Ctrl+C)")
        copy_action.triggered.connect(self.on_copy)
        toolbar.addAction(copy_action)
        
        # 粘贴
        paste_action = QAction(get_menu_icon("5.png"), "粘贴", self)
        # paste_action.setShortcut(QKeySequence("Ctrl+V"))  # 由编辑器统一管理
        paste_action.setToolTip("粘贴 (Ctrl+V)")
        paste_action.triggered.connect(self.on_paste)
        toolbar.addAction(paste_action)
        
        toolbar.addSeparator()
        
        # 图层管理
        layer_management_action = QAction(get_menu_icon("10.png"), "图层管理", self)
        layer_management_action.setToolTip("图层管理")
        layer_management_action.triggered.connect(self.show_layer_management)
        toolbar.addAction(layer_management_action)
        
        # 地层块属性编辑
        stratum_block_property_action = QAction(get_menu_icon("9.png"), "地层块属性编辑", self)
        stratum_block_property_action.setToolTip("地层块属性编辑")
        stratum_block_property_action.triggered.connect(self.on_stratum_block_property_edit)
        toolbar.addAction(stratum_block_property_action)
        
        # 地层线编辑
        self.stratum_line_edit_toolbar_action = QAction(get_menu_icon("7.png"), "地层线编辑", self)
        self.stratum_line_edit_toolbar_action.setCheckable(True)
        self.stratum_line_edit_toolbar_action.setChecked(True)  # 默认选中
        self.stratum_line_edit_toolbar_action.setToolTip("地层线编辑")
        self.stratum_line_edit_toolbar_action.triggered.connect(self.on_stratum_line_edit)
        toolbar.addAction(self.stratum_line_edit_toolbar_action)
        
        # 块体标注编辑
        self.block_annotation_edit_toolbar_action = QAction(get_menu_icon("16.png"), "块体标注编辑", self)
        self.block_annotation_edit_toolbar_action.setCheckable(True)
        self.block_annotation_edit_toolbar_action.setToolTip("块体标注编辑")
        self.block_annotation_edit_toolbar_action.triggered.connect(self.on_block_annotation_edit)
        toolbar.addAction(self.block_annotation_edit_toolbar_action)
        
        # 测点布设
        self.measurement_point_toolbar_action = QAction(get_menu_icon("20.png"), "测点布设", self)
        self.measurement_point_toolbar_action.setCheckable(True)
        self.measurement_point_toolbar_action.setChecked(False)
        self.measurement_point_toolbar_action.setToolTip("测点布设")
        self.measurement_point_toolbar_action.triggered.connect(self.on_measurement_point_layout)
        toolbar.addAction(self.measurement_point_toolbar_action)
        
        # 创建块体
        create_block_action = QAction(get_menu_icon("19.png"), "创建块体", self)
        create_block_action.setToolTip("创建块体")
        create_block_action.triggered.connect(self.on_create_block)
        toolbar.addAction(create_block_action)
        
        toolbar.addSeparator()
        
        # 生成结构化网格
        generate_struct_mesh_action = QAction(get_menu_icon("22.png"), "生成结构化网格", self)
        generate_struct_mesh_action.setToolTip("生成结构化网格")
        generate_struct_mesh_action.triggered.connect(self.on_generate_struct_mesh)
        toolbar.addAction(generate_struct_mesh_action)
        
        # 生成自适应三角网格
        generate_adaptive_tri_mesh_action = QAction(get_menu_icon("18.png"), "生成自适应三角网格", self)
        generate_adaptive_tri_mesh_action.setToolTip("生成自适应三角网格")
        generate_adaptive_tri_mesh_action.triggered.connect(self.on_generate_adaptive_tri_mesh)
        toolbar.addAction(generate_adaptive_tri_mesh_action)
        
        toolbar.addSeparator()
        
        # 参数设置
        param_setting_action = QAction(get_menu_icon("17.png"), "参数设置", self)
        param_setting_action.setToolTip("参数设置")
        param_setting_action.triggered.connect(self.on_param_setting)
        toolbar.addAction(param_setting_action)
        
        # 数据导出
        data_export_action = QAction(get_menu_icon("21.png"), "数据导出", self)
        data_export_action.setToolTip("数据导出")
        data_export_action.triggered.connect(self.on_data_export)
        toolbar.addAction(data_export_action)
        
        toolbar.addSeparator()
        
        # 视图菜单相关工具
        # 重置视图
        reset_view_2d_action = QAction(get_menu_icon("23.png"), "重置视图", self)
        reset_view_2d_action.setShortcut(QKeySequence("Ctrl+R"))
        reset_view_2d_action.setToolTip("重置视图 (Ctrl+R)")
        reset_view_2d_action.triggered.connect(self.on_reset_view_2d)
        toolbar.addAction(reset_view_2d_action)

    def init_central_widget(self):
        """初始化中央部件：默认加载2D，隐藏3D"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QHBoxLayout(central_widget)
        self.main_layout.setContentsMargins(5, 5, 5, 5)  # 修复布局挤压：增加边距
        self.main_layout.setSpacing(10)

        # 左侧图层面板（默认绑定2D图层管理器 + 绑定选中事件）
        

        # 右侧编辑器：只加载2D编辑器（3D编辑器已禁用）
        self.cad2d_editor = CAD2DEditor(self.model_2d, self)
        # self.cad3d_editor = CAD3DEditor(self.model_3d, self)  # 3D编辑器已禁用
        # self.cad3d_editor.hide()  # 默认隐藏3D编辑器

        self.main_layout.addWidget(self.cad2d_editor, stretch=1)  # 占满整个宽度
        # self.main_layout.addWidget(self.cad3d_editor, stretch=1)  # 3D编辑器已禁用
        
        # 同步地层线编辑模式状态（默认选中）
        self._sync_stratum_line_edit_mode()

    def switch_dim(self, dim):
        """核心：2D/3D一键切换逻辑 + 同步图层编辑权限"""
        # 禁用3D切换，只允许2D模式
        if dim == 3:
            QMessageBox.information(self, "提示", "3D编辑器已禁用，当前仅支持2D建模")
            return
        
        if dim == self.current_dim:
            return
        
        if dim == self.current_dim:
            return  # 已在对应视图，无需切换

        self.current_dim = dim
        self.view_2d_action.setChecked(dim == 2)
        self.view_3d_action.setChecked(dim == 3)

        # 切换编辑器显示/隐藏（仅支持2D模式）
        if dim == 2:
            self.cad2d_editor.show()
            self.statusBar().showMessage("当前模式：2D建模（X-Z平面）")
            # 同步地层线编辑模式状态
            self._sync_stratum_line_edit_mode()
        # 3D模式已被禁用，不会执行到这里
    
    def _lock_view_to_2d(self):
        """锁定视图到2D：禁用3D视图切换"""
        # 禁用3D视图菜单项
        self.view_3d_action.setEnabled(False)
        # 确保2D视图被选中
        self.view_2d_action.setChecked(True)
        self.view_3d_action.setChecked(False)
    
    def _unlock_view(self):
        """解锁视图：允许在2D和3D之间切换"""
        # 启用3D视图菜单项
        self.view_3d_action.setEnabled(True)

    def new_project(self):
        """新建工程 + 重置模型范围（强制重新设置）"""
        # 检查是否有未保存的修改
        if self.is_modified:
            reply = QMessageBox.question(self, "新建工程", "当前工程有未保存的修改，是否保存？", 
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if reply == QMessageBox.StandardButton.Yes:
                if not self._save_project_internal():
                    return  # 保存失败，取消新建
            elif reply == QMessageBox.StandardButton.Cancel:
                return  # 取消新建
        
        # 再次确认新建
        reply = QMessageBox.question(self, "新建工程", "新建工程将重置所有数据并重新设置模型范围，是否继续？", 
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            # 重置模型
            self.model_2d = EM2DModel()
            # self.model_3d = EM3DModel()  # 3D编辑器已禁用
            self.cad2d_editor.update_model(self.model_2d)
            # self.cad3d_editor.update_model(self.model_3d)  # 3D编辑器已禁用
            
            # 重置工程文件路径和修改状态
            self.current_project_path = None
            self.is_modified = False
            self._update_window_title()
            
            # 强制重新设置模型范围
            self._setup_model_extent()
            
            QMessageBox.information(self, "成功", "已新建空白工程并设置模型范围！")

    def save_project(self):
        """保存工程（新增模型范围保存）"""
        # 如果已有文件路径，直接保存
        if self.current_project_path:
            return self._save_project_internal(self.current_project_path)
        
        # 如果指定了工作目录，自动保存到该目录，不弹窗
        if self.work_dir:
            default_name = self.default_profile_name if self.default_profile_name else "untitled"
            # 确保文件名有 .pem 后缀
            if not default_name.endswith('.pem'):
                default_name += '.pem'
            filepath = os.path.join(self.work_dir, default_name)
            logging.info(f"自动保存项目到: {filepath}")
            return self._save_project_internal(filepath)
        
        # 否则弹出保存对话框
        default_name = self.default_profile_name if self.default_profile_name else "untitled"
        filepath, _ = QFileDialog.getSaveFileName(self, "保存工程", default_name, "PyEMX工程文件 (*.pem)")
        if not filepath:
            return False
        return self._save_project_internal(filepath)
    
    def _save_project_internal(self, filepath=None):
        """内部保存方法（实际执行保存逻辑）"""
        if filepath is None:
            filepath = self.current_project_path
        if not filepath:
            # 如果指定了工作目录，自动保存
            if self.work_dir:
                default_name = self.default_profile_name if self.default_profile_name else "untitled"
                if not default_name.endswith('.pem'):
                    default_name += '.pem'
                filepath = os.path.join(self.work_dir, default_name)
                logging.info(f"自动保存项目到: {filepath}")
            else:
                # 否则弹出保存对话框
                default_name = self.default_profile_name if self.default_profile_name else "untitled"
                filepath, _ = QFileDialog.getSaveFileName(self, "保存工程", default_name, "PyEMX工程文件 (*.pem)")
                if not filepath:
                    return False
        
        try:
            # 保存CAD2DEditor中的lines数据（重要：lines不在layer_manager中，需要单独保存）
            lines_data = []
            if hasattr(self.cad2d_editor, 'lines') and self.cad2d_editor.lines:
                for line in self.cad2d_editor.lines:
                    # 确保所有数据都可以序列化
                    points = line.get("points", [])
                    # 处理numpy数组或列表
                    if hasattr(points, 'tolist'):
                        points_list = points.tolist()
                    elif isinstance(points, (list, tuple)):
                        points_list = [[float(p[0]), float(p[1])] if len(p) >= 2 else [float(p[0]), 0.0] for p in points]
                    else:
                        points_list = []
                    
                    line_dict = {
                        "id": line.get("id"),
                        "points": points_list,
                        "color": line.get("color", "#FF0000"),
                        "draw_mode": line.get("draw_mode", "polyline"),
                        "layer_id": line.get("layer").layer_id if line.get("layer") else None
                    }
                    lines_data.append(line_dict)
                print(f"保存工程：已保存 {len(lines_data)} 条线条")
            
            project_data = {
                "version": "1.0.0",
                "model_2d": self.model_2d.to_dict(),  # 包含layer_manager（所有层信息）
                # "model_3d": self.model_3d.to_dict(),  # 3D编辑器已禁用
                "current_dim": 2,  # 仅支持2D模式
                "model_extent": self.model_extent,  # 保存模型范围
                "extent_locked": self.extent_locked,  # 保存锁定状态
                "view_locked_to_2d": self.view_locked_to_2d,  # 保存视图锁定状态
                "lines": lines_data  # 保存CAD2DEditor中的线条数据
            }
            
            if self.project_io.save_project(filepath, project_data):
                self.current_project_path = filepath
                self.is_modified = False
                self._update_window_title()
                # 注意：在closeEvent中调用时，不显示成功消息，避免干扰关闭流程
                # 只在非关闭流程中（如手动保存）显示成功消息
                if not hasattr(self, '_closing'):
                    QMessageBox.information(self, "成功", f"工程已保存至:\n{filepath}")
                return True
            else:
                QMessageBox.critical(self, "错误", "保存失败")
                return False
        except Exception as e:
            logging.error(f"保存工程失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"保存失败:\n{str(e)}")
            return False
    
    def _update_window_title(self):
        """更新窗口标题（显示文件路径和修改状态）"""
        if self.current_project_path:
            filename = os.path.basename(self.current_project_path)
            title = f"EMXModeler - {filename}"
            if self.is_modified:
                title += " *"
        else:
            title = "EMXModeler - 未命名"
            if self.is_modified:
                title += " *"
        self.setWindowTitle(title)

    def open_project(self):
        """打开工程（新增模型范围加载+锁定）"""
        # 检查是否有未保存的修改
        if self.is_modified:
            reply = QMessageBox.question(self, "打开工程", "当前工程有未保存的修改，是否保存？", 
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if reply == QMessageBox.StandardButton.Yes:
                if not self._save_project_internal():
                    return  # 保存失败，取消打开
            elif reply == QMessageBox.StandardButton.Cancel:
                return  # 取消打开
        
        filepath, _ = QFileDialog.getOpenFileName(self, "打开工程", "", "PyEMX工程文件 (*.pem)")
        if not filepath:
            return
        
        try:
            project_data = self.project_io.load_project(filepath)
            if project_data is None:
                QMessageBox.critical(self, "错误", "无法加载工程文件，文件可能已损坏或格式不正确")
                return
            
            self.model_2d = EM2DModel.from_dict(project_data["model_2d"])
            # self.model_3d = EM3DModel.from_dict(project_data["model_3d"])  # 3D编辑器已禁用
            self.current_dim = 2  # 强制使用2D模式
            # 加载模型范围并锁定
            self.model_extent = project_data.get("model_extent", [0.0, 1000.0, 0.0, 1000.0])
            self.extent_locked = project_data.get("extent_locked", True)
            # 加载视图锁定状态（如果保存了）
            self.view_locked_to_2d = project_data.get("view_locked_to_2d", False)
            
            # 同步编辑器范围锁定
            self.cad2d_editor.set_extent_locked(self.extent_locked)
            # self.cad3d_editor.set_extent_locked(self.extent_locked)  # 3D编辑器已禁用
            
            self.cad2d_editor.update_model(self.model_2d)
            # self.cad3d_editor.update_model(self.model_3d)  # 3D编辑器已禁用
            
            # 恢复CAD2DEditor中的lines数据（重要：lines不在layer_manager中，需要单独恢复）
            if "lines" in project_data and project_data["lines"]:
                lines_data = project_data["lines"]
                if hasattr(self.cad2d_editor, 'lines'):
                    self.cad2d_editor.lines = []
                    for line_dict in lines_data:
                        # 恢复线条数据
                        points_list = line_dict.get("points", [])
                        # 确保points是numpy数组
                        if isinstance(points_list, list) and len(points_list) > 0:
                            points = np.array(points_list)
                        else:
                            points = np.array([])
                        
                        line = {
                            "id": line_dict.get("id"),
                            "points": points,
                            "color": line_dict.get("color", "#FF0000"),
                            "draw_mode": line_dict.get("draw_mode", "polyline"),
                            "layer": None  # 先初始化为None，后面再设置
                        }
                        # 恢复图层关联
                        layer_id = line_dict.get("layer_id")
                        if layer_id and hasattr(self.model_2d, 'layer_manager'):
                            layer = self.model_2d.layer_manager.get_layer_by_id(layer_id)
                            if layer:
                                line["layer"] = layer
                            else:
                                # 如果找不到对应的图层，使用当前图层
                                current_layer = self.model_2d.layer_manager.get_current_layer()
                                if current_layer:
                                    line["layer"] = current_layer
                                else:
                                    # 如果当前图层也不存在，创建一个默认图层
                                    default_layer = self.model_2d.layer_manager.get_or_create_default_layer()
                                    line["layer"] = default_layer
                        else:
                            # 如果没有layer_id，使用当前图层或默认图层
                            current_layer = self.model_2d.layer_manager.get_current_layer()
                            if current_layer:
                                line["layer"] = current_layer
                            else:
                                default_layer = self.model_2d.layer_manager.get_or_create_default_layer()
                                line["layer"] = default_layer
                        
                        self.cad2d_editor.lines.append(line)
                    
                    # 更新线条ID计数器
                    if self.cad2d_editor.lines:
                        max_id = max(line.get("id", 0) for line in self.cad2d_editor.lines)
                        self.cad2d_editor.line_id_counter = max_id + 1
                        print(f"已恢复 {len(self.cad2d_editor.lines)} 条线条")
                        # 打印每条线条的信息，便于调试
                        for idx, line in enumerate(self.cad2d_editor.lines):
                            line_id = line.get("id", "未知")
                            points_count = len(line.get("points", []))
                            draw_mode = line.get("draw_mode", "未知")
                            has_layer = line.get("layer") is not None
                            print(f"  线条{idx+1}: ID={line_id}, 节点数={points_count}, 模式={draw_mode}, 有图层={has_layer}")
                    
                    # 更新画布以显示恢复的线条
                    self.cad2d_editor.update_plot()
                    # 强制刷新画布，确保线条显示
                    self.cad2d_editor.canvas.draw()
            else:
                # 如果没有lines数据，清空lines列表（可能是旧版本工程文件）
                if hasattr(self.cad2d_editor, 'lines'):
                    self.cad2d_editor.lines = []
                    self.cad2d_editor.line_id_counter = 0
                    print("警告：工程文件中没有线条数据，已清空线条列表")
            
            # 根据加载的维度设置视图锁定
            if len(self.model_extent) == 4:  # 2D范围
                self.view_locked_to_2d = True
                self._lock_view_to_2d()
            else:  # 3D范围
                self.view_locked_to_2d = False
                self._unlock_view()
            
            # 同步视图选中状态
            self.view_2d_action.setChecked(self.current_dim == 2)
            self.view_3d_action.setChecked(self.current_dim == 3)
            self.switch_dim(self.current_dim)  # 触发视图切换
            
            # 更新工程文件路径和修改状态
            self.current_project_path = filepath
            self.is_modified = False
            self._update_window_title()
            
            # 确保加载的层信息正确显示
            if hasattr(self, 'layer_management_dialog'):
                # 刷新图层管理对话框（如果已打开）
                pass
            
            QMessageBox.information(self, "成功", 
                f"工程已加载:\n{filepath}\n模型范围已锁定，仅可通过新建工程修改")
        except FileNotFoundError as e:
            logging.error(f"打开工程失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"文件不存在:\n{str(e)}")
        except ValueError as e:
            logging.error(f"打开工程失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"无法加载工程文件:\n{str(e)}\n\n提示：如果这是旧版本保存的文件，可能需要重新保存。")
        except KeyError as e:
            logging.error(f"打开工程失败: 缺少必需的字段: {str(e)}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"工程文件格式不完整，缺少必需的字段:\n{str(e)}\n\n这可能是一个旧版本的工程文件。")
        except Exception as e:
            logging.error(f"打开工程失败: {str(e)}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"打开失败:\n{str(e)}\n\n请检查文件是否完整或是否为支持的格式。")

    def open_project_file(self, filepath):
        """直接打开指定路径的工程文件（用于从命令行或外部调用）"""
        if not filepath or not os.path.exists(filepath):
            logging.error(f"文件不存在: {filepath}")
            return
        
        try:
            project_data = self.project_io.load_project(filepath)
            if project_data is None:
                QMessageBox.critical(self, "错误", "无法加载工程文件，文件可能已损坏或格式不正确")
                return
            
            self.model_2d = EM2DModel.from_dict(project_data["model_2d"])
            self.current_dim = 2  # 强制使用2D模式
            # 加载模型范围并锁定
            self.model_extent = project_data.get("model_extent", [0.0, 1000.0, 0.0, 1000.0])
            self.extent_locked = project_data.get("extent_locked", True)
            self.view_locked_to_2d = project_data.get("view_locked_to_2d", False)
            
            # 同步编辑器范围锁定
            self.cad2d_editor.set_extent_locked(self.extent_locked)
            self.cad2d_editor.update_model(self.model_2d)
            
            # 恢复CAD2DEditor中的lines数据
            if "lines" in project_data and project_data["lines"]:
                lines_data = project_data["lines"]
                if hasattr(self.cad2d_editor, 'lines'):
                    self.cad2d_editor.lines = []
                    for line_dict in lines_data:
                        points_list = line_dict.get("points", [])
                        if isinstance(points_list, list) and len(points_list) > 0:
                            points = np.array(points_list)
                        else:
                            points = np.array([])
                        
                        line = {
                            "id": line_dict.get("id"),
                            "points": points,
                            "color": line_dict.get("color", "#FF0000"),
                            "draw_mode": line_dict.get("draw_mode", "polyline"),
                            "layer": None
                        }
                        # 恢复图层关联
                        layer_id = line_dict.get("layer_id")
                        if layer_id and hasattr(self.model_2d, 'layer_manager'):
                            layer = self.model_2d.layer_manager.get_layer_by_id(layer_id)
                            if layer:
                                line["layer"] = layer
                            else:
                                current_layer = self.model_2d.layer_manager.get_current_layer()
                                if current_layer:
                                    line["layer"] = current_layer
                                else:
                                    default_layer = self.model_2d.layer_manager.get_or_create_default_layer()
                                    line["layer"] = default_layer
                        else:
                            current_layer = self.model_2d.layer_manager.get_current_layer()
                            if current_layer:
                                line["layer"] = current_layer
                            else:
                                default_layer = self.model_2d.layer_manager.get_or_create_default_layer()
                                line["layer"] = default_layer
                        
                        self.cad2d_editor.lines.append(line)
                    
                    # 更新线条ID计数器
                    if self.cad2d_editor.lines:
                        max_id = max(line.get("id", 0) for line in self.cad2d_editor.lines)
                        self.cad2d_editor.line_id_counter = max_id + 1
                    
                    # 更新画布以显示恢复的线条
                    self.cad2d_editor.update_plot()
                    self.cad2d_editor.canvas.draw()
            else:
                if hasattr(self.cad2d_editor, 'lines'):
                    self.cad2d_editor.lines = []
                    self.cad2d_editor.line_id_counter = 0
            
            # 根据加载的维度设置视图锁定
            if len(self.model_extent) == 4:  # 2D范围
                self.view_locked_to_2d = True
                self._lock_view_to_2d()
            else:
                self.view_locked_to_2d = False
                self._unlock_view()
            
            # 同步视图选中状态
            self.view_2d_action.setChecked(self.current_dim == 2)
            self.view_3d_action.setChecked(self.current_dim == 3)
            self.switch_dim(self.current_dim)
            
            # 更新工程文件路径和修改状态
            self.current_project_path = filepath
            self.is_modified = False
            self._update_window_title()
            
            logging.info(f"成功打开工程文件: {filepath}")
            
        except Exception as e:
            logging.error(f"打开工程失败: {str(e)}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"打开失败:\n{str(e)}")

    def on_save_image(self):
        """保存图像 - 导出剖面图像为PNG格式"""
        from .dialog.export_image_dialog import ExportImageDialog
        
        # 根据当前维度选择对应的模型
        if self.current_dim == 2:
            model = self.model_2d
            editor = self.cad2d_editor
        else:
            QMessageBox.information(self, "提示", "图像导出功能目前仅支持2D视图")
            return
        
        dialog = ExportImageDialog(model, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            params = dialog.get_export_params()
            try:
                # 导出图像
                self._export_canvas_image(editor, params)
                QMessageBox.information(self, "成功", f"图像已保存至:\n{params['filepath']}")
            except Exception as e:
                import traceback
                error_msg = f"导出图像时出错: {str(e)}\n{traceback.format_exc()}"
                logging.error(error_msg)
                QMessageBox.critical(self, "错误", f"导出图像失败:\n{str(e)}")
    
    def _export_canvas_image(self, editor, params):
        """导出画布图像为PNG"""
        if not hasattr(editor, 'fig') or not hasattr(editor, 'ax'):
            raise ValueError("编辑器不支持图像导出")
        
        # 保存当前的坐标轴范围
        current_xlim = editor.ax.get_xlim()
        current_ylim = editor.ax.get_ylim()
        
        try:
            # 设置新的坐标轴范围
            editor.ax.set_xlim(params['min_x'], params['max_x'])
            editor.ax.set_ylim(params['min_z'], params['max_z'])
            
            # 保存图像（PNG格式，高分辨率）
            editor.fig.savefig(
                params['filepath'],
                format='png',
                dpi=300,  # 高分辨率
                bbox_inches='tight',  # 紧密裁剪
                pad_inches=0.1  # 少量边距
            )
        finally:
            # 恢复原来的坐标轴范围
            editor.ax.set_xlim(current_xlim)
            editor.ax.set_ylim(current_ylim)
    
    def show_model_properties(self):
        """显示模型属性对话框"""
        # 根据当前维度选择对应的模型
        # 仅支持2D模式
        model = self.model_2d
        
        dialog = ModelPropertiesDialog(model, self)
        dialog.exec()

    def show_layer_management(self):
        """显示图层管理对话框"""
        # 根据当前维度选择对应的模型
        # 仅支持2D模式
        model = self.model_2d
        
        dialog = LayerManagementDialog(model, self)
        # 确保对话框可以访问主窗口
        dialog.main_window = self
        dialog.exec()

    def show_about(self):
        """关于对话框"""
        about_text = f"""EMXModeler v1.0.0
透明地球物理公司地质建模与网格剖分软件，支持2D/3D模型构建、参数赋值、多格式导出。
"""
        QMessageBox.about(self, "关于", about_text)
    
    # ========== 编辑菜单功能函数（占位符，待实现） ==========
    
    def on_undo(self):
        """撤销操作 - 委托给当前活动的编辑器"""
        # 根据当前维度委托给对应的编辑器
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.undo()
        elif hasattr(self, 'cad3d_editor') and self.current_dim == 3:
            self.cad3d_editor.undo()
    
    def on_redo(self):
        """重做操作"""
        # TODO: 实现重做功能
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.redo()
        elif hasattr(self, 'cad3d_editor') and self.current_dim == 3:
            self.cad3d_editor.redo()
    
    def on_copy(self):
        """复制操作"""
        # TODO: 实现复制功能
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.copy_selected_line()
    
    def on_paste(self):
        """粘贴操作"""
        # TODO: 实现粘贴功能
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.paste_line_at_position()
    
    def on_stratum_block_property_edit(self):
        """地层块属性编辑 - 打开块体属性集合编辑对话框"""
        from .dialog.block_properties_set_dialog import BlockPropertiesSetDialog
        # 根据当前维度选择对应的模型
        # 仅支持2D模式
        model = self.model_2d
        
        dialog = BlockPropertiesSetDialog(model, self)
        dialog.exec()
    
    def on_stratum_line_edit(self):
        """地层线编辑 - 控制右键菜单的显示状态（与块体标注编辑互斥）"""
        # 获取触发源（可能是菜单项或工具栏按钮）
        sender = self.sender()
        if sender == self.stratum_line_edit_action:
            is_checked = self.stratum_line_edit_action.isChecked()
            # 同步工具栏按钮状态
            if hasattr(self, 'stratum_line_edit_toolbar_action'):
                self.stratum_line_edit_toolbar_action.setChecked(is_checked)
        elif hasattr(self, 'stratum_line_edit_toolbar_action') and sender == self.stratum_line_edit_toolbar_action:
            is_checked = self.stratum_line_edit_toolbar_action.isChecked()
            # 同步菜单项状态
            self.stratum_line_edit_action.setChecked(is_checked)
        else:
            is_checked = self.stratum_line_edit_action.isChecked()
        
        # 如果选中了地层线编辑，取消块体标注编辑的选中（互斥）
        if is_checked:
            if hasattr(self, 'block_annotation_edit_action') and self.block_annotation_edit_action.isChecked():
                self.block_annotation_edit_action.setChecked(False)
                # 同步取消块体标注编辑模式
                if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
                    if hasattr(self.cad2d_editor, 'block_annotation_btn'):
                        self.cad2d_editor.block_annotation_btn.setChecked(False)
                        self.cad2d_editor.toggle_block_annotation_mode()
            # 同步工具栏按钮状态
            if hasattr(self, 'block_annotation_edit_toolbar_action'):
                self.block_annotation_edit_toolbar_action.setChecked(False)
        
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            # 将状态传递给 cad2d_editor
            self.cad2d_editor.stratum_line_edit_mode = is_checked
            
            # 如果选中了地层线编辑，清除块体填充颜色并隐藏网格
            if is_checked:
                # 清除块体填充颜色
                if hasattr(self.cad2d_editor, 'region_fills') and self.cad2d_editor.region_fills:
                    self.cad2d_editor.region_fills = []
                
                # 隐藏网格剖分图层
                if hasattr(self.cad2d_editor, 'model') and self.cad2d_editor.model:
                    self.cad2d_editor.model._mesh_visible = False
                
                self.cad2d_editor.update_plot()
                print("地层线编辑模式已激活，已清除块体填充颜色并隐藏网格")
                self.cad2d_editor.status_bar.showMessage("地层线编辑模式已激活 | 右键可弹出画线等操作菜单 | 已清除块体填充颜色并隐藏网格")
            else:
                # 恢复网格可见性（如果之前有网格）
                if hasattr(self.cad2d_editor, 'model') and self.cad2d_editor.model:
                    if hasattr(self.cad2d_editor.model, 'mesh') and self.cad2d_editor.model.mesh is not None:
                        self.cad2d_editor.model._mesh_visible = True
                        self.cad2d_editor.update_plot()
                self.cad2d_editor.status_bar.showMessage("地层线编辑模式已关闭 | 右键菜单已禁用")
    
    def _sync_stratum_line_edit_mode(self):
        """同步地层线编辑模式状态到编辑器"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            if hasattr(self, 'stratum_line_edit_action'):
                self.cad2d_editor.stratum_line_edit_mode = self.stratum_line_edit_action.isChecked()
    
    def on_block_annotation_edit(self):
        """块体标注编辑 - 等同于点击块体赋值中的块体标注编辑按钮（与地层线编辑互斥）"""
        # 获取触发源（可能是菜单项或工具栏按钮）
        sender = self.sender()
        if sender == self.block_annotation_edit_action:
            checked = self.block_annotation_edit_action.isChecked()
            # 同步工具栏按钮状态
            if hasattr(self, 'block_annotation_edit_toolbar_action'):
                self.block_annotation_edit_toolbar_action.setChecked(checked)
        elif hasattr(self, 'block_annotation_edit_toolbar_action') and sender == self.block_annotation_edit_toolbar_action:
            checked = self.block_annotation_edit_toolbar_action.isChecked()
            # 同步菜单项状态
            self.block_annotation_edit_action.setChecked(checked)
        else:
            checked = self.block_annotation_edit_action.isChecked()
        
        # 如果选中了块体标注编辑，取消地层线编辑的选中（互斥）
        if checked:
            if hasattr(self, 'stratum_line_edit_action') and self.stratum_line_edit_action.isChecked():
                self.stratum_line_edit_action.setChecked(False)
                # 同步取消地层线编辑模式
                if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
                    self.cad2d_editor.stratum_line_edit_mode = False
                    self.cad2d_editor.status_bar.showMessage("地层线编辑模式已关闭")
            # 同步工具栏按钮状态
            if hasattr(self, 'stratum_line_edit_toolbar_action'):
                self.stratum_line_edit_toolbar_action.setChecked(False)
        
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            if hasattr(self.cad2d_editor, 'block_annotation_btn'):
                # 同步按钮状态
                self.cad2d_editor.block_annotation_btn.setChecked(checked)
                self.cad2d_editor.toggle_block_annotation_mode()
    
    def on_measurement_point_layout(self):
        """测点布设（切换显示/隐藏观测点）"""
        # 获取触发源（可能是菜单项或工具栏按钮）
        sender = self.sender()
        if sender == self.measurement_point_action:
            checked = self.measurement_point_action.isChecked()
            # 同步工具栏按钮状态
            if hasattr(self, 'measurement_point_toolbar_action'):
                self.measurement_point_toolbar_action.setChecked(checked)
        elif hasattr(self, 'measurement_point_toolbar_action') and sender == self.measurement_point_toolbar_action:
            checked = self.measurement_point_toolbar_action.isChecked()
            # 同步菜单项状态
            self.measurement_point_action.setChecked(checked)
        else:
            checked = self.measurement_point_action.isChecked()
        
        # 切换显示状态
        if hasattr(self, 'cad2d_editor') and self.cad2d_editor:
            self.cad2d_editor.show_survey_points = checked
            self.cad2d_editor.update_plot()
    
    def on_create_block(self):
        """创建块体 - 等同于点击块体赋值中的创建块体按钮"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            if hasattr(self.cad2d_editor, 'create_block_btn'):
                self.cad2d_editor.create_block_btn.click()
            else:
                QMessageBox.information(self, "提示", "创建块体功能不可用")
    
    def on_generate_struct_mesh(self):
        """生成结构化网格 - 等同于点击网格工具中的生成结构化网格按钮"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            if hasattr(self.cad2d_editor, 'struct_mesh_btn'):
                self.cad2d_editor.struct_mesh_btn.click()
            else:
                QMessageBox.information(self, "提示", "生成结构化网格功能不可用")
    
    def on_generate_adaptive_tri_mesh(self):
        """生成自适应三角网格 - 等同于点击网格工具中的生成自适应三角网格按钮"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            if hasattr(self.cad2d_editor, 'adaptive_tri_mesh_btn'):
                self.cad2d_editor.adaptive_tri_mesh_btn.click()
            else:
                QMessageBox.information(self, "提示", "生成自适应三角网格功能不可用")
    
    def on_param_setting(self):
        """参数设置 - 等同于参数设置和模型导出中的参数设置"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.open_param_setting()
    
    def on_data_export(self):
        """数据导出 - 等同于参数设置和模型导出中的数据导出"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.export_data()
    
    def on_export_forward_model(self):
        """导出正演模型"""
        if not hasattr(self, 'cad2d_editor') or self.current_dim != 2:
            return
        
        # 检查是否已进行网格剖分
        if self.model_2d.mesh is None:
            QMessageBox.warning(self, "无法导出", "请先进行网格剖分后再导出正演模型！")
            return
        
        # 检查是否已设置测点
        if self.model_2d.survey_x_positions is None or len(self.model_2d.survey_x_positions) == 0:
            QMessageBox.warning(self, "无法导出", "请先设置测点后再导出正演模型！")
            return
        
        # 满足条件，执行导出
        from src.utils.forward_model_exporter import ForwardModelExporter
        from PyQt6.QtWidgets import QFileDialog
        
        # 弹出文件保存对话框
        default_name = "forward_model.forward"
        if self.current_project_path:
            # 如果有工程文件，使用工程文件名作为默认名
            base_name = os.path.splitext(os.path.basename(self.current_project_path))[0]
            default_name = f"{base_name}.forward"
        
        filepath, _ = QFileDialog.getSaveFileName(
            self, 
            "导出正演模型", 
            os.path.join("exports", default_name),
            "正演模型文件 (*.forward);;所有文件 (*.*)"
        )
        
        if not filepath:
            return
        
        # 执行导出
        exporter = ForwardModelExporter()
        if exporter.export_model(self.model_2d, filepath):
            QMessageBox.information(self, "成功", f"正演模型已导出至:\n{filepath}")
        else:
            QMessageBox.critical(self, "错误", "导出正演模型失败，请查看日志获取详情")
    
    def on_reset_view_2d(self):
        """重置2D视图"""
        if hasattr(self, 'cad2d_editor') and self.current_dim == 2:
            self.cad2d_editor.reset_canvas_view()

    # 主窗口中添加
    def _validate_extent(self, extent, dim):
        """校验范围格式"""
        if dim == 2 and len(extent) != 4:
            raise ValueError("2D范围必须是4个值 [xmin, xmax, zmin, zmax]")
        if dim == 3 and len(extent) != 6:
            raise ValueError("3D范围必须是6个值 [xmin, xmax, ymin, ymax, zmin, zmax]")
        return extent
        
    def closeEvent(self, event):
        """关闭事件 - 检查是否有未保存的修改并提示保存"""
        # 如果没有修改，直接退出
        if not self.is_modified:
            event.accept()
            return
        
        # 如果有修改，弹出提示是否保存
        if self.current_project_path:
            # 已有文件名的工程：提示是否保存
            project_name = os.path.basename(self.current_project_path)
            reply = QMessageBox.question(
                self, 
                "退出确认", 
                f"工程 '{project_name}' 有未保存的修改，是否保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes  # 默认选择"是"
            )
        else:
            # 没有文件名的工程：提示是否保存
            reply = QMessageBox.question(
                self, 
                "退出确认", 
                "当前工程有未保存的修改，是否保存？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes  # 默认选择"是"
            )
        
        if reply == QMessageBox.StandardButton.Yes:
            # 用户选择保存
            # 标记正在关闭，避免显示成功消息
            self._closing = True
            try:
                # 如果当前没有文件路径，_save_project_internal会弹出保存对话框
                if self._save_project_internal():
                    # 保存成功，允许关闭
                    event.accept()
                else:
                    # 保存失败或用户取消了保存对话框，阻止关闭
                    event.ignore()
            finally:
                # 清除关闭标记
                self._closing = False
        elif reply == QMessageBox.StandardButton.No:
            # 用户选择不保存，直接退出
            event.accept()
        else:  # Cancel
            # 用户取消关闭，阻止关闭
            event.ignore()