"""
网格管理器类

负责管理网格生成、导出、参数映射等所有网格相关操作
"""

import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog, QVBoxLayout, QFormLayout, QSpinBox, QDialogButtonBox, QFileDialog

from .mesh_generator_gmsh import MeshGenerator


class MeshManager:
    """网格管理器类
    
    负责处理所有网格相关的操作，包括：
    - 网格生成（结构化、自适应三角网格）
    - 网格导出
    - 参数映射
    """
    
    def __init__(self, model, status_bar=None, parent=None):
        """
        初始化网格管理器
        
        Args:
            model: 模型对象，包含 extent、mesh、cell_params 等属性
            status_bar: 状态栏对象，用于显示进度信息
            parent: 父对象（可选）
        """
        self.model = model
        self.status_bar = status_bar
        self.parent = parent
        self.mesh_generator = None
        
        # 初始化网格生成器
        self._init_mesh_generator()
    
    def _init_mesh_generator(self):
        """初始化网格生成器"""
        if hasattr(self.model, 'extent'):
            self.mesh_generator = MeshGenerator(self.model.extent, dim=2)
        else:
            print("警告：模型没有extent属性，无法初始化网格生成器")
    
    def export_data(self) -> bool:
        """
        导出数据（网格和参数）
        
        Returns:
            bool: 导出是否成功
        """
        try:
            if self.model.mesh is None:
                self._show_warning("请先生成网格后再导出数据")
                self._update_status("请先生成网格后再导出数据")
                return False
            
            # 选择保存文件路径
            filepath, selected_filter = QFileDialog.getSaveFileName(
                self.parent if self.parent else None,
                "导出数据",
                "",
                "VTK文件 (*.vtk);;文本文件 (*.txt);;EM2D正演格式 (*.em2d);;所有文件 (*.*)"
            )
            
            if not filepath:
                return False  # 用户取消
            
            # 根据选择的过滤器确定格式
            fmt = self._determine_export_format(filepath, selected_filter)
            
            # 确保网格生成器存在
            if not self.mesh_generator:
                self._init_mesh_generator()
            
            # 设置网格和参数
            self.mesh_generator.mesh = self.model.mesh
            self._setup_cell_params()
            
            self._update_status("正在导出数据...")
            QApplication.processEvents()  # 处理UI事件
            
            # 获取观测点和频率数据（如果已设置）
            survey_data = self._get_survey_data()
            
            # 执行导出
            self.mesh_generator.export_mesh(filepath, fmt, survey_data['x_positions'], survey_data['frequencies'])
            
            self._update_status(f"数据导出成功: {filepath}")
            self._show_info(f"数据已成功导出到:\n{filepath}")
            return True
            
        except Exception as e:
            error_msg = f"导出数据时出错: {str(e)}"
            print(error_msg)
            self._update_status("导出数据失败")
            self._show_error(f"导出数据时出错:\n{str(e)}\n\n详细信息请查看控制台输出")
            return False
    
    def _determine_export_format(self, filepath: str, selected_filter: str) -> str:
        """确定导出格式"""
        if selected_filter.startswith("VTK"):
            fmt = "vtk"
            if not filepath.endswith(".vtk"):
                filepath += ".vtk"
        elif selected_filter.startswith("文本"):
            fmt = "txt"
            if not filepath.endswith(".txt"):
                filepath += ".txt"
        elif selected_filter.startswith("EM2D"):
            fmt = "em2d"
            if not filepath.endswith(".em2d"):
                filepath += ".em2d"
        else:
            fmt = "vtk"  # 默认VTK格式
            if not filepath.endswith(".vtk"):
                filepath += ".vtk"
        return fmt
    
    def _setup_cell_params(self):
        """设置网格生成器的单元参数"""
        if hasattr(self.model, 'cell_params') and self.model.cell_params is not None:
            self.mesh_generator.cell_params = {"resistivity": self.model.cell_params}
            # 打印导出的电阻率统计信息
            if isinstance(self.model.cell_params, np.ndarray):
                print(f"导出数据：电阻率范围 = {self.model.cell_params.min():.2f} - {self.model.cell_params.max():.2f} Ω·m")
                unique_values = np.unique(self.model.cell_params)
                print(f"导出数据：电阻率唯一值数量 = {len(unique_values)}")
                if len(unique_values) <= 10:
                    print(f"导出数据：电阻率唯一值 = {unique_values}")
                else:
                    print(f"导出数据：电阻率唯一值（前10个） = {unique_values[:10]}")
        else:
            # 如果没有cell_params，至少确保有默认值
            n_cells = self.model.mesh.n_cells if hasattr(self.model.mesh, 'n_cells') else 0
            self.mesh_generator.cell_params = {"resistivity": np.ones(n_cells) * 100.0}
            print(f"警告：模型中没有cell_params，使用默认值100.0 Ω·m")
    
    def _get_survey_data(self) -> Dict[str, Any]:
        """获取观测点和频率数据"""
        survey_x_positions = None
        survey_frequencies = None
        if hasattr(self.model, 'survey_x_positions') and self.model.survey_x_positions is not None:
            survey_x_positions = self.model.survey_x_positions
        if hasattr(self.model, 'survey_frequencies') and self.model.survey_frequencies is not None:
            survey_frequencies = self.model.survey_frequencies
        
        return {
            'x_positions': survey_x_positions,
            'frequencies': survey_frequencies
        }
    
    def generate_struct_mesh(self, closed_regions: List[Dict]) -> bool:
        """
        生成结构化网格（基于 Gmsh Transfinite）
        
        Args:
            closed_regions: 闭合区域列表
            
        Returns:
            bool: 生成是否成功
        """
        try:
            if not closed_regions:
                self._show_warning("请先创建块体以检测闭合区域")
                self._update_status("请先点击'创建块体'按钮以检测闭合区域，然后再生成网格")
                return False
            
            # 获取用户输入的分辨率
            resolution = self._get_resolution_dialog("生成结构化网格")
            if resolution is None:
                return False  # 用户取消
            
            # 生成结构化网格
            self._update_status("正在生成结构化网格...")
            QApplication.processEvents()
            
            # 确保网格生成器存在
            if not self.mesh_generator:
                self._init_mesh_generator()
            
            generated_mesh = self.mesh_generator.generate_structured_mesh(
                closed_regions, resolution=resolution
            )
            
            if generated_mesh is None:
                self._update_status("网格生成失败，请检查控制台输出")
                self._show_warning("网格生成失败，请检查控制台输出")
                return False
            
            # 更新模型
            self.model.mesh = generated_mesh
            self.model.cell_params = self.mesh_generator.cell_params.get("resistivity", None)
            self.model._mesh_visible = True
            
            self._update_status(
                f"结构化网格生成成功: {generated_mesh.n_cells} 个单元, {generated_mesh.n_points} 个点"
            )
            return True
            
        except Exception as e:
            error_msg = f"生成结构化网格时出错: {str(e)}"
            print(error_msg)
            self._update_status(error_msg)
            self._show_error(f"生成结构化网格时出错:\n{str(e)}\n\n详细信息请查看控制台输出")
            return False
    
    def generate_adaptive_triangular_mesh(self, closed_regions: List[Dict]) -> bool:
        """
        生成自适应三角网格（基于 Gmsh Frontal-Delaunay + Size Fields）
        
        Args:
            closed_regions: 闭合区域列表
            
        Returns:
            bool: 生成是否成功
        """
        try:
            if not closed_regions:
                self._show_warning("请先创建块体以检测闭合区域")
                self._update_status("请先点击'创建块体'按钮以检测闭合区域，然后再生成网格")
                return False
            
            # 检查是否已经分配了块体属性
            if not self._has_region_properties(closed_regions):
                self._show_warning("请先创建块体以分配区域属性")
                self._update_status("请先点击'创建块体'按钮以分配区域属性，然后再生成网格")
                return False
            
            # 生成自适应网格
            self._update_status("正在生成自适应网格（Gmsh Frontal-Delaunay）...")
            QApplication.processEvents()
            
            # 确保网格生成器存在
            if not self.mesh_generator:
                self._init_mesh_generator()
            
            generated_mesh = self.mesh_generator.generate_adaptive_mesh(closed_regions)
            
            if generated_mesh is None:
                self._update_status("网格生成失败，请检查控制台输出")
                self._show_warning("网格生成失败，请检查控制台输出")
                return False
            
            # 更新模型
            self.model.mesh = generated_mesh
            self.model.cell_params = self.mesh_generator.cell_params.get("resistivity", None)
            self.model._mesh_visible = True
            
            self._update_status(f"自适应三角网格生成成功: {generated_mesh.n_cells} 个单元, {generated_mesh.n_points} 个点")
            return True
            
        except Exception as e:
            error_msg = f"生成自适应三角网格时出错: {str(e)}"
            print(error_msg)
            self._update_status(error_msg)
            self._show_error(f"生成自适应三角网格时出错:\n{str(e)}\n\n详细信息请查看控制台输出")
            return False
    
    def _has_region_properties(self, closed_regions: List[Dict]) -> bool:
        """检查区域是否有属性"""
        for region in closed_regions:
            if region.get("color") is not None and region.get("block_name") is not None:
                return True
        return False
    
    def _get_resolution_dialog(self, title: str) -> Optional[Tuple[int, int]]:
        """获取用户输入的分辨率"""
        # 创建输入对话框
        dialog = QDialog(self.parent if self.parent else None)
        dialog.setWindowTitle(title)
        dialog.setFixedWidth(300)
        layout = QVBoxLayout(dialog)
        
        # 表单布局
        form_layout = QFormLayout()
        
        # X方向分辨率
        res_x_spin = QSpinBox()
        res_x_spin.setRange(10, 500)
        res_x_spin.setValue(50)
        res_x_spin.setToolTip("X方向的网格点数量")
        form_layout.addRow("X方向分辨率:", res_x_spin)
        
        # Z方向分辨率
        res_z_spin = QSpinBox()
        res_z_spin.setRange(10, 500)
        res_z_spin.setValue(50)
        res_z_spin.setToolTip("Z方向的网格点数量")
        form_layout.addRow("Z方向分辨率:", res_z_spin)
        
        layout.addLayout(form_layout)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        # 显示对话框
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        
        return (res_x_spin.value(), res_z_spin.value())
    
    def _update_status(self, message: str):
        """更新状态栏"""
        if self.status_bar:
            self.status_bar.showMessage(message)
        else:
            print(message)
    
    def _show_warning(self, message: str):
        """显示警告对话框"""
        if self.parent:
            QMessageBox.warning(self.parent, "提示", message)
        else:
            print(f"警告: {message}")
    
    def _show_info(self, message: str):
        """显示信息对话框"""
        if self.parent:
            QMessageBox.information(self.parent, "成功", message)
        else:
            print(f"信息: {message}")
    
    def _show_error(self, message: str):
        """显示错误对话框"""
        if self.parent:
            QMessageBox.critical(self.parent, "错误", message)
        else:
            print(f"错误: {message}")
