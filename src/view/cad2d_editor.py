import numpy as np
import os
import sys
from PyQt6.QtWidgets import (
    QDialog, QWidget, QHBoxLayout, QVBoxLayout, QGroupBox,
    QFormLayout, QLabel, QPushButton, QStatusBar,
    QMessageBox, QDoubleSpinBox, QFileDialog, QSizePolicy,
    QRadioButton, QButtonGroup, QApplication, QMainWindow, QMenu,
    QScrollArea, QColorDialog, QSpinBox, QDialogButtonBox, QLineEdit, QTableWidget, QHeaderView, QTableWidgetItem
)
from PyQt6.QtCore import Qt, QTimer, QPoint, QThread, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut, QPainter, QCursor, QColor

# 确保matplotlib后端兼容
import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from scipy.interpolate import interp1d, Akima1DInterpolator, splprep, splev, make_interp_spline
import copy
import traceback
import math

# 导入工具函数
from src.utils.geo_calc import b_spline, line_to_dense_points, is_close, find_intersections

# Shapely 几何库
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union

# Matplotlib 补丁和图像处理
from matplotlib.patches import Rectangle, PathPatch, Polygon, Circle
from matplotlib.path import Path
from matplotlib.image import imread

# PIL 图像处理
from PIL import Image

# PyVista 网格处理
import pyvista as pv

# 导入块体相关对话框
from src.view.dialog.block_annotation_dialog import BlockAnnotationDialog
# 导入地层线编辑对话框（提前导入以提升性能）
from src.view.dialog.stratum_line_edit_dialog import StratumLineEditDialog
# 导入参数设置对话框
from src.view.dialog.survey_params_dialog import SurveyParamsDialog

# ========== 核心工具类占位（保留） ==========
try:
    from src.core.mesh_generation import MeshManager, MeshQualityChecker
    from src.core.endpoint_snap import EndpointSnap
    from src.core.block_generation.line_intersection_checker import LineIntersectionChecker
    from src.core.block_generation import BlockGenerator
except ImportError:
    class MeshGenerator:
        def __init__(self, extent, dim):
            self.extent = extent
            self.dim = dim
            self.mesh = None
        def set_refine_regions(self, regions): pass
        def generate_structured_mesh(self, resolution):
            xmin, xmax, zmin, zmax = self.extent
            x = np.linspace(xmin, xmax, resolution[0])
            z = np.linspace(zmin, zmax, resolution[1])
            self.mesh = (x, z)
        def generate_unstructured_mesh(self, max_cell_size):
            self.generate_structured_mesh((50,50))
        def export(self, filepath, fmt): pass

    class MeshQualityChecker:
        def __init__(self, generator): pass
        def check_quality(self): return {}
        def get_report(self): return "网格质量报告（占位）"
        def plot_quality_map(self): pass

    class ParamMapper:
        def __init__(self, generator, layer_manager): pass
        def map_params_to_cells(self): 
            self.cell_params = {"rho": np.random.rand(100)}
        def export_param_file(self, filepath, param): pass

    class BlockGenerator:
        def __init__(self, model, lines, status_bar=None, parent=None):
            self.model = model
            self.lines = lines
            self.status_bar = status_bar
            self.parent = parent
        
        def generate_blocks(self, stratum_line_edit_mode=False):
            return {
                'success': False,
                'error': 'BlockGenerator 未正确导入，请检查依赖包是否安装',
                'closed_regions': [],
                'region_fills': []
            }

    class MeshManager:
        def __init__(self, model, status_bar=None, parent=None):
            self.model = model
            self.status_bar = status_bar
            self.parent = parent
        
        def generate_adaptive_triangular_mesh(self, closed_regions):
            return False
        
        def generate_struct_mesh(self, closed_regions):
            return False
        
        def export_data(self):
            return False

# ========== 操作历史记录类（增强版） ==========
class OperationHistory:
    def __init__(self):
        self.history = []  # 操作历史栈
        self.redo_stack = []  # 重做栈
        self.max_history = 50  # 最大历史记录数

    def record_add_point(self, line_id, point, idx):
        """记录添加节点操作"""
        self.history.append({
            "type": "add_point",
            "line_id": line_id,
            "point": point.copy(),
            "idx": idx
        })
        self.redo_stack.clear()
        self._trim_history()

    def record_delete_point(self, line_id, point, idx):
        """记录删除节点操作"""
        self.history.append({
            "type": "delete_point",
            "line_id": line_id,
            "point": point.copy(),
            "idx": idx
        })
        self.redo_stack.clear()
        self._trim_history()

    def record_drag_point(self, line_id, old_point, new_point, idx):
        """记录拖拽节点操作"""
        self.history.append({
            "type": "drag_point",
            "line_id": line_id,
            "old_point": old_point.copy(),
            "new_point": new_point.copy(),
            "idx": idx
        })
        self.redo_stack.clear()
        self._trim_history()

    def record_move_line(self, line_id, old_points, new_points):
        """记录整体移动线条操作"""
        self.history.append({
            "type": "move_line",
            "line_id": line_id,
            "old_points": [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in old_points],
            "new_points": [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in new_points]
        })
        self.redo_stack.clear()
        self._trim_history()

    def record_clear_points(self, line_id, points):
        """记录清空节点操作"""
        self.history.append({
            "type": "clear_points",
            "line_id": line_id,
            "points": [pt.copy() for pt in points]
        })
        self.redo_stack.clear()
        self._trim_history()
    
    def record_add_annotation(self, annotation):
        """记录添加块体标注操作"""
        self.history.append({
            "type": "add_annotation",
            "annotation": annotation.copy() if isinstance(annotation, dict) else annotation
        })
        self.redo_stack.clear()
        self._trim_history()
    
    def record_delete_annotation(self, annotation, idx):
        """记录删除块体标注操作"""
        self.history.append({
            "type": "delete_annotation",
            "annotation": annotation.copy() if isinstance(annotation, dict) else annotation,
            "idx": idx
        })
        self.redo_stack.clear()
        self._trim_history()
    
    def record_add_line(self, line):
        """记录添加线条操作"""
        self.history.append({
            "type": "add_line",
            "line_id": line["id"],
            "line": {
                "id": line["id"],
                "points": [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in line.get("points", [])],
                "color": line.get("color", "#FF0000"),
                "draw_mode": line.get("draw_mode", "polyline"),
                "layer": line.get("layer")
            }
        })
        self.redo_stack.clear()
        self._trim_history()
    
    def record_delete_line(self, line):
        """记录删除线条操作"""
        # 保存线条的完整信息，包括_was_in_current_line标记（如果存在）
        line_data = {
            "id": line["id"],
            "points": [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in line.get("points", [])],
            "color": line.get("color", "#FF0000"),
            "draw_mode": line.get("draw_mode", "polyline"),
            "layer": line.get("layer")
        }
        # 如果line中有_was_in_current_line标记，也保存它
        if "_was_in_current_line" in line:
            line_data["_was_in_current_line"] = line["_was_in_current_line"]
        
        self.history.append({
            "type": "delete_line",
            "line_id": line["id"],
            "line": line_data
        })
        self.redo_stack.clear()
        self._trim_history()

    def can_undo(self):
        """检查是否可以撤销操作"""
        return len(self.history) > 0
    
    def can_redo(self):
        """检查是否可以重做操作"""
        return len(self.redo_stack) > 0
    
    def undo(self, editor):
        """撤销上一步操作（修改为使用线条管理器）"""
        if not self.history:
            return False
        
        op = self.history.pop()
        
        # 处理标注操作（不需要查找线条）
        if op["type"] == "add_annotation":
            if hasattr(editor.model, 'block_annotations') and editor.model.block_annotations:
                # 查找并删除对应的标注
                annotation_to_remove = op["annotation"]
                for idx, ann in enumerate(editor.model.block_annotations):
                    if (ann.get("position") == annotation_to_remove.get("position") and
                        ann.get("block_name") == annotation_to_remove.get("block_name")):
                        removed_annotation = editor.model.block_annotations.pop(idx)
                        self.redo_stack.append({
                            "type": "add_annotation",
                            "annotation": removed_annotation
                        })
                        return True
            self.redo_stack.append(op)
            return False
        elif op["type"] == "delete_annotation":
            if not hasattr(editor.model, 'block_annotations'):
                editor.model.block_annotations = []
            # 在指定位置插入标注
            idx = op.get("idx", len(editor.model.block_annotations))
            editor.model.block_annotations.insert(idx, op["annotation"])
            self.redo_stack.append({
                "type": "delete_annotation",
                "annotation": op["annotation"],
                "idx": idx
            })
            return True
        
        # 查找操作对应的线条（使用辅助方法优化）
        target_line = None
        if "line_id" in op:
            # 使用辅助方法查找线条（如果editor有这个方法）
            if hasattr(editor, '_get_line_by_id'):
                target_line = editor._get_line_by_id(op["line_id"])
                if CAD2DEditor.DEBUG_MODE and target_line:
                    print(f"通过_get_line_by_id找到线条 ID={op['line_id']}")
            else:
                # 回退到原始方法
                if hasattr(editor, 'current_line') and editor.current_line and hasattr(editor, 'current_line_id'):
                    if editor.current_line_id == op["line_id"]:
                        target_line = editor.current_line
                        if CAD2DEditor.DEBUG_MODE:
                            print(f"在current_line中找到线条 ID={op['line_id']}")
                if not target_line:
                    for line in editor.lines:
                        if line["id"] == op["line_id"]:
                            target_line = line
                            if CAD2DEditor.DEBUG_MODE:
                                print(f"在lines列表中找到线条 ID={op['line_id']}")
                            break
        
        if not target_line:
            if CAD2DEditor.DEBUG_MODE:
                print(f"未找到线条 ID={op['line_id']}, current_line_id={getattr(editor, 'current_line_id', None)}, lines数量={len(editor.lines)}")
            self.redo_stack.append(op)
            return False
            
        # 撤销添加节点
        if op["type"] == "add_point":
            # 查找要删除的点（通过坐标匹配，而不是依赖可能已经不准确的索引）
            delete_idx = -1
            for i, pt in enumerate(target_line["points"]):
                if np.array_equal(np.array(pt), np.array(op["point"])):
                    delete_idx = i
                    break
            
            if delete_idx != -1:
                deleted_point = target_line["points"].pop(delete_idx)
                if CAD2DEditor.DEBUG_MODE:
                    print(f"撤销添加节点：删除节点 {delete_idx}, 剩余节点数: {len(target_line['points'])}")
                self.redo_stack.append({
                    "type": "add_point",
                    "line_id": op["line_id"],
                    "point": deleted_point,
                    "idx": delete_idx
                })
                # 如果线条的点数为0，需要特殊处理
                if len(target_line["points"]) == 0:
                    if CAD2DEditor.DEBUG_MODE:
                        print(f"线条点数已为0，保持线条存在以便后续操作")
                    # 不删除线条，保持current_line或lines中的引用，这样后续的撤销操作还能找到它
            else:
                if CAD2DEditor.DEBUG_MODE:
                    print(f"警告：未找到要撤销的点 {op['point']}，线条当前点数: {len(target_line['points'])}")
        # 撤销删除节点（恢复节点）
        elif op["type"] == "delete_point":
            if op["idx"] <= len(target_line["points"]):
                target_line["points"].insert(op["idx"], op["point"])
                self.redo_stack.append({
                    "type": "delete_point",
                    "line_id": op["line_id"],
                    "point": op["point"],
                    "idx": op["idx"]
                })
        # 撤销拖拽节点（恢复原位置）
        elif op["type"] == "drag_point":
            if 0 <= op["idx"] < len(target_line["points"]):
                target_line["points"][op["idx"]] = op["old_point"]
                self.redo_stack.append({
                    "type": "drag_point",
                    "line_id": op["line_id"],
                    "old_point": op["new_point"],
                    "new_point": op["old_point"],
                    "idx": op["idx"]
                })
        # 撤销移动线条（恢复所有节点）
        elif op["type"] == "move_line":
            target_line["points"] = [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in op["old_points"]]
            # 同时更新图层中的点
            line_layer = target_line.get("layer")
            if line_layer:
                line_layer.points = target_line["points"]
            self.redo_stack.append({
                "type": "move_line",
                "line_id": op["line_id"],
                "old_points": op["new_points"],
                "new_points": op["old_points"]
                })
        # 撤销清空节点（恢复所有节点）
        elif op["type"] == "clear_points":
            target_line["points"] = [pt.copy() for pt in op["points"]]
            self.redo_stack.append({
                "type": "clear_points",
                "line_id": op["line_id"],
                "points": []
            })
        # 撤销添加线条（删除线条）
        elif op["type"] == "add_line":
            # 查找并删除对应的线条
            line_to_remove = None
            for idx, line in enumerate(editor.lines):
                if line["id"] == op["line_id"]:
                    line_to_remove = editor.lines.pop(idx)
                    break
            
            if line_to_remove:
                # 清除选中状态
                if hasattr(editor, 'current_line_id') and editor.current_line_id == op["line_id"]:
                    editor.current_line_id = -1
                    editor.current_line = None
                if hasattr(editor, 'selected_line_for_move') and editor.selected_line_for_move and editor.selected_line_for_move.get("id") == op["line_id"]:
                    editor.selected_line_for_move = None
                
                self.redo_stack.append({
                    "type": "add_line",
                    "line_id": op["line_id"],
                    "line": op["line"]
                })
                return True
            self.redo_stack.append(op)
            return False
        
        # 撤销删除线条（恢复线条）
        elif op["type"] == "delete_line":
            # 检查线条是否已经存在
            line_exists_in_lines = any(line["id"] == op["line_id"] for line in editor.lines)
            line_exists_in_current = (hasattr(editor, 'current_line') and editor.current_line and 
                                     hasattr(editor, 'current_line_id') and editor.current_line_id == op["line_id"])
            
            if not line_exists_in_lines and not line_exists_in_current:
                # 恢复线条 - 根据保存的信息判断应该恢复到current_line还是lines
                restored_line = op["line"].copy() if hasattr(op["line"], 'copy') else dict(op["line"])
                was_in_current_line = restored_line.get("_was_in_current_line", False)
                
                # 移除内部标记
                if "_was_in_current_line" in restored_line:
                    del restored_line["_was_in_current_line"]
                
                if CAD2DEditor.DEBUG_MODE:
                    print(f"撤销删除线条：准备恢复线条 ID={op['line_id']}, 点数={len(restored_line.get('points', []))}, 原在current_line={was_in_current_line}")
                
                # 根据原始位置恢复
                if was_in_current_line:
                    # 恢复到current_line（正在绘制的线条）
                    editor.current_line = restored_line
                    if hasattr(editor, 'current_line_id'):
                        editor.current_line_id = op["line_id"]
                    if hasattr(editor, 'is_drawing'):
                        editor.is_drawing = True
                    if CAD2DEditor.DEBUG_MODE:
                        print(f"撤销删除线条：恢复到current_line ID={op['line_id']}, 点数={len(restored_line.get('points', []))}")
                else:
                    # 恢复到lines列表（已完成的线条）
                    editor.lines.append(restored_line)
                    if CAD2DEditor.DEBUG_MODE:
                        print(f"撤销删除线条：恢复到lines列表 ID={op['line_id']}, 点数={len(restored_line.get('points', []))}")
                
                self.redo_stack.append({
                    "type": "delete_line",
                    "line_id": op["line_id"],
                    "line": op["line"]
                })
                return True
            else:
                if CAD2DEditor.DEBUG_MODE:
                    print(f"撤销删除线条：线条已存在 ID={op['line_id']}, 在lines={line_exists_in_lines}, 在current_line={line_exists_in_current}")
            self.redo_stack.append(op)
            return False
        
        return True

    def redo(self, editor):
        """重做上一步撤销的操作（修改为使用线条管理器）"""
        if not self.redo_stack:
            return False
        
        op = self.redo_stack.pop()
        
        # 处理标注操作（不需要查找线条）
        if op["type"] == "add_annotation":
            if not hasattr(editor.model, 'block_annotations'):
                editor.model.block_annotations = []
            editor.model.block_annotations.append(op["annotation"])
            self.history.append(op)
            return True
        elif op["type"] == "delete_annotation":
            if hasattr(editor.model, 'block_annotations') and editor.model.block_annotations:
                idx = op.get("idx", -1)
                if 0 <= idx < len(editor.model.block_annotations):
                    editor.model.block_annotations.pop(idx)
                    self.history.append(op)
                    return True
            self.history.append(op)
            return False
        
        # 查找操作对应的线条（使用辅助方法优化）
        target_line = None
        if "line_id" in op:
            # 使用辅助方法查找线条（如果editor有这个方法）
            if hasattr(editor, '_get_line_by_id'):
                target_line = editor._get_line_by_id(op["line_id"])
                if CAD2DEditor.DEBUG_MODE and target_line:
                    print(f"[redo]通过_get_line_by_id找到线条 ID={op['line_id']}")
            else:
                # 回退到原始方法
                if hasattr(editor, 'current_line') and editor.current_line and hasattr(editor, 'current_line_id'):
                    if editor.current_line_id == op["line_id"]:
                        target_line = editor.current_line
                        if CAD2DEditor.DEBUG_MODE:
                            print(f"[redo]在current_line中找到线条 ID={op['line_id']}")
                if not target_line:
                    for line in editor.lines:
                        if line["id"] == op["line_id"]:
                            target_line = line
                            if CAD2DEditor.DEBUG_MODE:
                                print(f"[redo]在lines列表中找到线条 ID={op['line_id']}")
                            break
        
        if not target_line and "line_id" in op:
            if CAD2DEditor.DEBUG_MODE:
                print(f"[redo]未找到线条 ID={op['line_id']}, current_line_id={getattr(editor, 'current_line_id', None)}, lines数量={len(editor.lines)}")
            self.history.append(op)
            return False

        # 重做添加节点
        if op["type"] == "add_point":
            if op["idx"] <= len(target_line["points"]):
                target_line["points"].insert(op["idx"], op["point"])
                self.history.append(op)
        # 重做删除节点
        elif op["type"] == "delete_point":
            if 0 <= op["idx"] < len(target_line["points"]):
                target_line["points"].pop(op["idx"])
                self.history.append(op)
        # 重做拖拽节点
        elif op["type"] == "drag_point":
            if 0 <= op["idx"] < len(target_line["points"]):
                target_line["points"][op["idx"]] = op["new_point"]
                self.history.append(op)
        # 重做移动线条
        elif op["type"] == "move_line":
            target_line["points"] = [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in op["new_points"]]
            # 同时更新图层中的点
            line_layer = target_line.get("layer")
            if line_layer:
                line_layer.points = target_line["points"]
                self.history.append(op)
        # 重做清空节点
        elif op["type"] == "clear_points":
            target_line["points"] = []
            self.history.append(op)
        # 重做添加标注
        elif op["type"] == "add_annotation":
            if not hasattr(editor.model, 'block_annotations'):
                editor.model.block_annotations = []
            editor.model.block_annotations.append(op["annotation"])
            self.history.append(op)
        # 重做删除标注
        elif op["type"] == "delete_annotation":
            if hasattr(editor.model, 'block_annotations') and editor.model.block_annotations:
                idx = op.get("idx", -1)
                if 0 <= idx < len(editor.model.block_annotations):
                    editor.model.block_annotations.pop(idx)
            self.history.append(op)
        # 重做添加线条（恢复线条）
        elif op["type"] == "add_line":
            # 检查线条是否已经存在
            line_exists = any(line["id"] == op["line_id"] for line in editor.lines)
            if not line_exists:
                # 恢复线条
                editor.lines.append(op["line"])
                self.history.append(op)
                return True
            self.history.append(op)
            return False
        
        # 重做删除线条
        elif op["type"] == "delete_line":
            # 检查线条是否存在
            line_exists = any(line["id"] == op["line_id"] for line in editor.lines)
            if line_exists:
                # 删除线条
                editor.lines = [line for line in editor.lines if line["id"] != op["line_id"]]
                # 清除选中状态
                if hasattr(editor, 'current_line_id') and editor.current_line_id == op["line_id"]:
                    editor.current_line_id = -1
                    editor.current_line = None
                if hasattr(editor, 'selected_line_for_move') and editor.selected_line_for_move and editor.selected_line_for_move.get("id") == op["line_id"]:
                    editor.selected_line_for_move = None
                self.history.append(op)
                return True
            self.history.append(op)
            return False
        
        return True

    def _trim_history(self):
        """修剪历史记录，避免过多"""
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]

    def clear(self):
        """清空所有历史记录"""
        self.history.clear()
        self.redo_stack.clear()

    



# ========== 核心2D编辑器类（完善版） ==========
class CAD2DEditor(QWidget):
    """2D建模编辑器"""
    # 调试模式开关（生产环境设为False以提高性能）
    DEBUG_MODE = False
    
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self._parent_widget = parent  # 使用不同的属性名，避免与QWidget的parent()方法冲突
        self.model = model
        self.mesh_generator = None
        
        # 初始化网格管理器
        self.mesh_manager = None
        
        # 获取主窗口引用的辅助变量
        self._main_window = None
        
        # 块体区域和网格相关
        self.closed_regions = []  # 存储闭合区域
        self.region_fills = []  # 存储区域填充数据
        self.is_drawing = False
        self.is_editing = False  # 新增编辑模式标记
        self.is_block_annotating = False  # 块体标注编辑模式标记
        self.stratum_line_edit_mode = True  # 地层线编辑模式（默认开启，控制右键菜单）
        self.is_drawing_annotation_line = False  # 是否正在绘制标注线
        self.current_annotation_line = None  # 当前正在绘制的标注线数据
        self.annotation_lines = []  # 存储所有标注线
        self.annotation_line_id_counter = 0  # 标注线ID计数器
        self.is_dragging_point = False  # 拖拽节点标记
        self.is_dragging_annotation = False  # 拖拽标注标记
        self.is_dragging_annotation_text = False  # 拖拽标注文字标记
        self.dragged_annotation_idx = -1  # 正在拖拽的标注索引
        self.drag_annotation_start_pos = None  # 拖拽起始位置
        self.selected_point_idx = -1  # 选中的节点索引
        self.is_moving_line = False  # 整体移动线条模式标记
        self.is_dragging_line = False  # 正在拖拽整条线标记
        self.moving_line_id = -1  # 正在移动的线条ID
        self.move_line_start_pos = None  # 移动线条的起始位置
        self.move_line_original_points = None  # 移动前的原始节点坐标
        self.selected_line_for_move = None  # 在整体移动模式下选中的线条（用于高亮显示）
        self.current_point = None  # 绘制时的临时点
        
        # 图像图层编辑相关
        self.selected_image_layer = None  # 当前选中的图像图层对象
        self.is_dragging_image = False  # 是否正在拖动图像
        self.is_resizing_image = False  # 是否正在缩放图像
        self.image_drag_start_pos = None  # 拖动图像的起始位置
        self.image_resize_corner = None  # 缩放的角落（'tl', 'tr', 'bl', 'br'分别表示左上、右上、左下、右下）
        self.image_original_params = None  # 缩放前的图像参数（min_x, max_z, width, depth）
        
        # 图像缓存和性能优化
        self.image_cache = {}  # 缓存降采样后的图像 {image_file: resized_image_array}
        self.max_image_size = (400, 400)  # 最大图像尺寸（降低分辨率以提升性能，从800x800降低到400x400）
        self.update_plot_timer = QTimer()  # 用于节流update_plot调用
        self.update_plot_timer.setSingleShot(True)
        self.update_plot_timer.timeout.connect(self._delayed_update_plot)
        self.pending_update = False
        self.is_dragging_or_resizing = False  # 标记是否正在拖拽或缩放图像
        
        # 测点布设相关
        self.show_survey_points = False  # 是否显示观测点
        
        # 绘制模式切换（折线/样条）
        self.draw_mode = "polyline"  # 默认折线模式
        # 吸附功能参数
        self.snap_threshold = 2.0  # 吸附阈值（单位：m）
        self.boundary_snap_threshold = 1.0  # 边界吸附阈值
        self.point_select_threshold = 5.0  # 减小节点选中阈值，避免误选
        
        # 端点吸附工具（新功能）
        self.endpoint_snap = EndpointSnap(snap_threshold_pixels=2, scale_factor=1.0)
        
        # 线段相交检测器（新功能）
        self.intersection_checker = LineIntersectionChecker(tolerance=1e-6)
        
        # 非闭合边界提示相关
        self.show_gap_hints = True  # 是否显示缺口提示
        self.gap_hint_lines = []  # 存储缺口提示线
        
        # 直接管理线条列表（替代图层概念）
        self.lines = []  # 存储所有线条，每个线条是dict: {"id": int, "points": [[x,z]], "color": str}
        self.line_id_counter = 0  # 线条ID计数器
        self.current_line = None  # 当前正在绘制的线条
        self.current_line_id = -1  # 当前选中的线条ID
        
        # 复制粘贴相关
        self.copied_line = None  # 存储复制的线条数据
        
        # 颜色选择功能
        self.current_color = "#FF0000"  # 默认红色
        
        # ========== 画布缩放/平移参数 ==========
        self.is_panning = False  # 画布平移标记
        self.pan_start_x = 0
        self.pan_start_y = 0
        self.scale_factor = 1.0  # 当前缩放因子
        self.min_scale = 0.1     # 最小缩放比例
        self.max_scale = 50.0    # 最大缩放比例
        self.scale_step = 0.2    # 滚轮缩放步长
        
        # 操作历史记录
        self.op_history = OperationHistory()
        
        # 线上拖动生成节点相关属性
        self.is_dragging_on_line = False  # 线上拖动状态
        self.drag_line_start = None  # 拖动起始坐标
        self.drag_line_segment_idx = None  # 拖动所在线段索引
        
        # 初始化matplotlib画布
        self.fig = Figure(figsize=(8, 6), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvas(self.fig)
        # 设置焦点策略：允许键盘事件
        self.canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # 确保canvas可以获得焦点以接收键盘事件
        self.canvas.setFocus()
        
        # 绑定鼠标/键盘事件
        self.canvas.mpl_connect('button_press_event', self.on_mouse_click)
        self.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)
        self.canvas.mpl_connect('button_release_event', self.on_mouse_release)
        self.canvas.mpl_connect('key_press_event', self.on_key_press)
        self.canvas.mpl_connect('scroll_event', self.on_mouse_scroll)
        self.canvas.mpl_connect('axes_leave_event', self.on_axes_leave)
        
        # 初始化UI（包含status_bar创建）
        self.init_ui()
        self.init_shortcuts()
        # 在UI初始化后初始化网格管理器
        self._init_mesh_manager()
        # 延迟初始化视图
        QTimer.singleShot(100, self.init_post_load)
    
    def _init_mesh_manager(self):
        """初始化网格管理器"""
        try:
            self.mesh_manager = MeshManager(self.model, status_bar=self.status_bar, parent=self)
        except Exception as e:
            print(f"初始化网格管理器失败: {e}")
            self.mesh_manager = None
    
    def _get_main_window(self):
        """获取主窗口引用（用于标记工程已修改）"""
        if self._main_window is not None:
            return self._main_window
        # 使用QWidget的parent()方法获取父窗口
        widget = super().parent()  # 使用super()来调用QWidget的parent()方法
        while widget:
            if hasattr(widget, 'mark_modified') and hasattr(widget, 'current_project_path'):
                self._main_window = widget
                return widget
            # 继续向上查找父窗口
            parent_widget = widget.parent() if hasattr(widget, 'parent') else None
            widget = parent_widget() if callable(parent_widget) else parent_widget
        return None
    
    def _mark_project_modified(self):
        """标记工程已修改"""
        main_window = self._get_main_window()
        if main_window and hasattr(main_window, 'mark_modified'):
            main_window.mark_modified()
    
    def _get_line_by_id(self, line_id):
        """根据ID获取线条（优先从current_line，再从lines列表）
        返回线条对象，如果未找到返回None
        """
        # 首先检查current_line
        if self.current_line and hasattr(self, 'current_line_id') and self.current_line_id == line_id:
            return self.current_line
        # 然后从lines列表查找（使用列表推导式优化）
        for line in self.lines:
            if line.get("id") == line_id:
                return line
        return None

    def init_ui(self):
        """初始化界面（增强布局和交互）"""
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(5,5,5,5)
        main_layout.setSpacing(5)

        # 左侧控制面板
        ctrl_panel = QWidget()
        ctrl_layout = QVBoxLayout(ctrl_panel)
        ctrl_panel.setMaximumWidth(300)  # 限制面板宽度

        # 画布控制按钮（隐藏，功能已移至菜单栏）
        canvas_group = QGroupBox("画布控制")
        canvas_layout = QVBoxLayout(canvas_group)
        self.reset_view_btn = QPushButton("重置视图")
        self.reset_view_btn.clicked.connect(self.reset_canvas_view)
        canvas_layout.addWidget(self.reset_view_btn)
        canvas_group.setVisible(False)  # 隐藏但保留方法和按钮对象
        ctrl_layout.addWidget(canvas_group)

        # 绘图工具（隐藏，功能已移至菜单栏）
        draw_group = QGroupBox("绘图工具")
        draw_layout = QVBoxLayout(draw_group)
        
        # 绘制模式切换
        self.polyline_radio = QRadioButton("折线模式")
        self.polyline_radio.setChecked(True)
        self.b_spline_radio = QRadioButton("曲线模式")
        self.draw_mode_group = QButtonGroup()
        self.draw_mode_group.addButton(self.polyline_radio)
        self.draw_mode_group.addButton(self.b_spline_radio)
        self.polyline_radio.clicked.connect(lambda: self.set_draw_mode("polyline"))
        self.b_spline_radio.clicked.connect(lambda: self.set_draw_mode("b-spline"))
        draw_layout.addWidget(self.polyline_radio)
        draw_layout.addWidget(self.b_spline_radio)
        
        # 颜色选择
        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("线条颜色:"))
        self.color_picker = QPushButton()
        self.color_picker.setFixedSize(30, 30)
        self.color_picker.setStyleSheet(f"background-color: {self.current_color}")
        self.color_picker.clicked.connect(self.on_color_picker_clicked)
        color_layout.addWidget(self.color_picker)
        draw_layout.addLayout(color_layout)
        
        # 绘制/编辑按钮
        self.draw_btn = QPushButton("绘制模式")
        self.draw_btn.setCheckable(True)
        self.draw_btn.clicked.connect(self.toggle_draw_mode)
        self.edit_btn = QPushButton("线属性")
        self.edit_btn.setCheckable(True)
        self.edit_btn.clicked.connect(self.toggle_edit_mode)
        draw_layout.addWidget(self.draw_btn)
        draw_layout.addWidget(self.edit_btn)
        
        # 整个线条移动所有节点
        self.move_line_btn = QPushButton("整个线条移动所有节点")
        self.move_line_btn.setCheckable(True)
        self.move_line_btn.clicked.connect(self.toggle_move_line_mode)
        draw_layout.addWidget(self.move_line_btn)
        
        # 清空/删除节点
        self.clear_points_btn = QPushButton("清空所有节点")
        self.clear_points_btn.clicked.connect(self.clear_current_layer_points)
        self.delete_btn = QPushButton("删除选中节点")
        self.delete_btn.clicked.connect(self.delete_selected_point)
        draw_layout.addWidget(self.clear_points_btn)
        draw_layout.addWidget(self.delete_btn)
        draw_group.setVisible(False)  # 隐藏但保留方法和按钮对象
        ctrl_layout.addWidget(draw_group)

        # 块体赋值（隐藏，功能已移至菜单栏）
        block_group = QGroupBox("块体赋值")
        block_layout = QVBoxLayout(block_group)
        self.block_annotation_btn = QPushButton("块体标注编辑")
        self.block_annotation_btn.setCheckable(True)
        self.block_annotation_btn.clicked.connect(self.toggle_block_annotation_mode)
        block_layout.addWidget(self.block_annotation_btn)
        
        self.create_block_btn = QPushButton("创建块体")
        self.create_block_btn.clicked.connect(self.open_create_block_dialog)
        block_layout.addWidget(self.create_block_btn)
        
        block_group.setVisible(False)  # 隐藏但保留方法和按钮对象
        ctrl_layout.addWidget(block_group)

        # 网格工具（隐藏，功能已移至菜单栏）
        mesh_group = QGroupBox("网格工具")
        mesh_layout = QVBoxLayout(mesh_group)
        self.struct_mesh_btn = QPushButton("生成结构化网格")
        self.struct_mesh_btn.clicked.connect(self.generate_struct_mesh)
        self.adaptive_tri_mesh_btn = QPushButton("生成自适应三角网格")
        self.adaptive_tri_mesh_btn.clicked.connect(self.generate_adaptive_triangular_mesh)
        mesh_layout.addWidget(self.struct_mesh_btn)
        mesh_layout.addWidget(self.adaptive_tri_mesh_btn)
        mesh_group.setVisible(False)  # 隐藏但保留方法和按钮对象
        ctrl_layout.addWidget(mesh_group)

        # 参数设置与模型导出（隐藏，功能已移至菜单栏）
        export_group = QGroupBox("参数设置与模型导出")
        export_layout = QVBoxLayout(export_group)
        self.param_setting_btn = QPushButton("参数设置")
        self.param_setting_btn.clicked.connect(self.open_param_setting)
        export_layout.addWidget(self.param_setting_btn)
        
        self.data_export_btn = QPushButton("数据导出")
        self.data_export_btn.clicked.connect(self.export_data)
        export_layout.addWidget(self.data_export_btn)
        
        export_group.setVisible(False)  # 隐藏但保留方法和按钮对象
        ctrl_layout.addWidget(export_group)

        # # 撤销/重做按钮
        # undo_redo_group = QGroupBox("撤销/重做")
        # undo_redo_layout = QHBoxLayout(undo_redo_group)
        # self.undo_btn = QPushButton("撤销 (Ctrl+Z)")
        # self.undo_btn.clicked.connect(self.undo)
        # self.redo_btn = QPushButton("重做 (Ctrl+Y)")
        # self.redo_btn.clicked.connect(self.redo)
        # undo_redo_layout.addWidget(self.undo_btn)
        # undo_redo_layout.addWidget(self.redo_btn)
        # ctrl_layout.addWidget(undo_redo_group)

        ctrl_layout.addStretch()
        ctrl_panel.setVisible(False)  # 隐藏整个控制面板（所有功能已移至菜单栏）
        main_layout.addWidget(ctrl_panel, stretch=2)

        # 右侧绘图区
        plotter_widget = QWidget()
        plotter_layout = QVBoxLayout(plotter_widget)
        self.status_bar = QStatusBar()
        self.status_bar.showMessage(
            "就绪 | 滚轮缩放 | 右键平移 | Ctrl+Z撤销 | Ctrl+Y重做 | 绘制中可编辑节点"
        )
        self.status_bar.setVisible(False)  # 隐藏状态栏
        plotter_layout.addWidget(self.canvas)
        plotter_layout.addWidget(self.status_bar)
        main_layout.addWidget(plotter_widget, stretch=8)

    def on_mouse_scroll(self, event):
        """滚轮缩放画布（缩放中心为鼠标位置）"""
        if event.inaxes != self.ax:
            return
        
        x, y = event.xdata, event.ydata
        if x is None or y is None:
            return
        
        # 计算新的缩放因子
        if event.button == 'up':
            new_scale = self.scale_factor + self.scale_step
        else:
            new_scale = self.scale_factor - self.scale_step
        
        # 限制缩放范围
        new_scale = max(self.min_scale, min(self.max_scale, new_scale))
        if new_scale == self.scale_factor:
            return
        
        # 计算缩放比例
        scale_ratio = new_scale / self.scale_factor
        
        # 获取当前坐标轴范围
        xlim = self.ax.get_xlim()
        ylim = self.ax.get_ylim()
        
        # 调整坐标轴范围（以鼠标位置为中心缩放）
        new_xlim = (x - (x - xlim[0]) * scale_ratio, x + (xlim[1] - x) * scale_ratio)
        new_ylim = (y - (y - ylim[0]) * scale_ratio, y + (ylim[1] - y) * scale_ratio)
        
        # 更新缩放因子和坐标轴
        self.scale_factor = new_scale
        self.ax.set_xlim(new_xlim)
        self.ax.set_ylim(new_ylim)
        
        # 刷新画布
        self.canvas.draw()
        self.status_bar.showMessage(
            f"画布缩放至 {self.scale_factor:.1f}倍 | 滚轮继续缩放 | 右键平移 | Ctrl+Z撤销"
        )

    def on_mouse_click(self, event):
        """鼠标点击事件：激活/退出绘制模式/绘制加点/选中节点"""
        if event.inaxes != self.ax:
            return
        
        # 右键：弹出上下文菜单或退出标注线绘制模式 (matplotlib中右键是button=3)
        if event.button == 3:
            # 获取鼠标点击位置（画布坐标）
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 如果在标注线绘制模式下，退出绘制模式
            if self.is_drawing_annotation_line:
                # 确保当前标注线已保存
                if self.current_annotation_line and len(self.current_annotation_line.get("points", [])) > 0:
                    # 检查是否已经在列表中
                    if not any(line.get("id") == self.current_annotation_line.get("id") for line in self.annotation_lines):
                        self.annotation_lines.append(self.current_annotation_line.copy())
                
                self.is_drawing_annotation_line = False
                self.current_annotation_line = None
                self.update_plot()
                return
            
            self._show_context_menu(event, x, z)
            return
        
        # 中键：开始画布平移
        if event.button == 2:
            self.is_panning = True
            self.pan_start_x = event.x
            self.pan_start_y = event.y
            return
        
        # 左键：绘制/编辑逻辑
        if event.button != 1:
            return
        
        x, z = event.xdata, event.ydata
        if x is None or z is None:
            return
        
        # 限制坐标在模型范围内
        xmin, xmax, zmin, zmax = self.model.extent
        x = max(min(x, xmax), xmin)
        z = max(min(z, zmax), zmin)
        
        # 1.5. 检查是否点击了标注（用于拖拽，任何模式下都可以）
        if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
            clicked_annotation_idx, clicked_part = self.find_clicked_annotation(x, z)
            if clicked_annotation_idx >= 0:
                # 检查是否按下了Shift键（删除标注，仅在标注编辑模式下）
                shift_pressed = False
                if hasattr(event, 'guiEvent') and event.guiEvent is not None:
                    modifiers = event.guiEvent.modifiers()
                    shift_pressed = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
                
                if self.is_block_annotating and shift_pressed:
                    # Shift+左键：删除标注
                    deleted_annotation = self.model.block_annotations[clicked_annotation_idx]
                    deleted_name = deleted_annotation.get("block_name", "")
                    self.model.block_annotations.pop(clicked_annotation_idx)
                    
                    # 记录操作历史
                    self.op_history.record_delete_annotation(deleted_annotation, clicked_annotation_idx)
                    
                    self.update_plot()
                    self.status_bar.showMessage(
                        f"块体标注已删除 | 块体: {deleted_name} | 位置: X={x:.2f} Z={z:.2f} | Ctrl+Z可撤销"
                    )
                    return
                else:
                    # 开始拖拽标注
                    self.is_dragging_annotation = True
                    self.is_dragging_annotation_text = (clicked_part == "text")
                    self.dragged_annotation_idx = clicked_annotation_idx
                    self.drag_annotation_start_pos = [x, z]
                    return
        
        # 1.6. 块体标注编辑模式下的逻辑（添加新标注）
        if self.is_block_annotating:
            # 检查是否按下了Shift键（删除标注）
            shift_pressed = False
            if hasattr(event, 'guiEvent') and event.guiEvent is not None:
                modifiers = event.guiEvent.modifiers()
                shift_pressed = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
            
            if shift_pressed:
                # Shift+左键：删除点击位置附近的标注
                if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
                    # 计算点击位置与所有标注的距离
                    min_dist = float('inf')
                    closest_idx = -1
                    threshold = 0.05  # 删除阈值（模型范围的5%）
                    xmin, xmax, zmin, zmax = self.model.extent
                    range_size = max(xmax - xmin, zmax - zmin)
                    threshold_distance = range_size * threshold
                    
                    for idx, annotation in enumerate(self.model.block_annotations):
                        pos = annotation.get("position", [0, 0])
                        ann_x, ann_z = pos[0], pos[1]
                        dist = np.sqrt((ann_x - x)**2 + (ann_z - z)**2)
                        if dist < threshold_distance and dist < min_dist:
                            min_dist = dist
                            closest_idx = idx
                    
                    if closest_idx >= 0:
                        deleted_annotation = self.model.block_annotations[closest_idx]
                        deleted_name = deleted_annotation.get("block_name", "")
                        self.model.block_annotations.pop(closest_idx)
                        
                        # 记录操作历史
                        self.op_history.record_delete_annotation(deleted_annotation, closest_idx)
                        
                        self.update_plot()
                        self.status_bar.showMessage(f"已删除标注: {deleted_name}")
                    else:
                        self.status_bar.showMessage("未找到标注")
                else:
                    self.status_bar.showMessage("没有标注")
            else:
                # 正常点击：弹出块体标注编辑对话框
                dialog = BlockAnnotationDialog(self.model, self)
                if dialog.exec():
                    block_name = dialog.get_block_name()
                    if not block_name:
                        self.status_bar.showMessage("块体名称不能为空")
                        return
                    
                    annotation_font = dialog.get_annotation_font()
                    font_size = dialog.get_font_size()
                    draw_connection_line = dialog.get_draw_connection_line()
                    
                    # 保存标注到模型
                    if not hasattr(self.model, 'block_annotations'):
                        self.model.block_annotations = []
                    
                    # 计算初始文字位置（在颜色标记上方）
                    xmin, xmax, zmin, zmax = self.model.extent
                    range_size = max(xmax - xmin, zmax - zmin)
                    text_offset = range_size * 0.02
                    text_x = x
                    text_z = z + text_offset
                    
                    annotation = {
                        "position": [x, z],  # 颜色方块位置
                        "text_position": [text_x, text_z],  # 文字位置（可单独移动）
                        "block_name": block_name,
                        "font": annotation_font,
                        "font_size": font_size,
                        "draw_line": draw_connection_line
                    }
                    self.model.block_annotations.append(annotation)
                    
                    # 更新画布
                    self.update_plot()
                    
                    self.status_bar.showMessage(
                        f"块体标注已添加 | 块体: {block_name} | 位置: X={x:.2f} Z={z:.2f}"
                    )
            return
        
        # 0.5. 优先处理标注线绘制模式
        if self.is_drawing_annotation_line and self.current_annotation_line:
            # 应用吸附功能
            x, z, _, _ = self.snap_point(x, z)
            
            # 添加点
            self.current_annotation_line["points"].append([x, z])
            
            # 如果至少有一个点，就添加到标注线列表
            if len(self.current_annotation_line["points"]) == 1:
                self.annotation_lines.append(self.current_annotation_line)
            
            # 更新画布
            self.update_plot()
            
            # 标注线添加节点，不显示频繁的提示
            return
        
        # 1. 优先处理绘制模式下的逻辑
        if self.is_drawing and self.current_line:
            # 先应用吸附功能，确保所有检测使用一致的坐标
            x, z, _, _ = self.snap_point(x, z)
            
            # 检查是否按下了Shift键（删除节点）
            shift_pressed = False
            if hasattr(event, 'guiEvent') and event.guiEvent is not None:
                modifiers = event.guiEvent.modifiers()
                shift_pressed = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
            
            # 检查是否点击到已有节点
            closest_point_idx = self.find_closest_point(x, z)
            current_layer = self.model.layer_manager.get_current_layer()
            
            # 如果按住Shift键点击节点，删除该节点
            if closest_point_idx != -1 and shift_pressed:
                if 0 <= closest_point_idx < len(self.current_line["points"]):
                    # 记录删除操作以便撤销
                    deleted_point = self.current_line["points"][closest_point_idx]
                    self.op_history.record_delete_point(
                        self.current_line_id,
                        deleted_point,
                        closest_point_idx
                    )
                    # 标记工程已修改
                    self._mark_project_modified()
                    # 删除节点
                    # 将numpy数组转换为list以便使用pop
                if isinstance(self.current_line["points"], np.ndarray):
                    points_list = self.current_line["points"].tolist()
                    points_list.pop(closest_point_idx)
                    self.current_line["points"] = np.array(points_list)
                else:
                    self.current_line["points"].pop(closest_point_idx)
                    # 如果删除后没有节点了，更新selected_point_idx
                    if closest_point_idx >= len(self.current_line["points"]):
                        self.selected_point_idx = len(self.current_line["points"]) - 1
                    else:
                        self.selected_point_idx = closest_point_idx
                    # 更新画布
                    self.update_plot()
                    mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
                    point_count = len(self.current_line["points"])
                    if point_count > 0:
                        self.status_bar.showMessage(
                            f"{mode_text}绘制模式 | 已删除节点 | 当前节点数: {point_count} | Ctrl+Z可撤销"
                        )
                    else:
                        self.status_bar.showMessage(
                            f"{mode_text}绘制模式 | 已删除所有节点 | Ctrl+Z可撤销"
                        )
                return
            
            # 如果点击到任何节点，启动节点拖拽
            if closest_point_idx != -1:
                # 确保重置其他拖拽状态
                self.is_dragging_on_line = False
                self.is_dragging_point = True
                
                self.selected_point_idx = closest_point_idx
                self.drag_start_point = [x, z]
                self.drag_end_point = [x, z]  # 初始化drag_end_point
                
                # 确保当前线条正确设置
                if not self.current_line:
                    # 查找包含该节点的线条
                    for line in self.lines:
                        if len(line["points"]) > closest_point_idx:
                            node = line["points"][closest_point_idx]
                            if abs(node[0] - x) < 0.1 and abs(node[1] - z) < 0.1:
                                self.current_line = line
                                self.current_line_id = line["id"]
                                break
                
                self.update_plot()
                mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
                self.status_bar.showMessage(
                    f"{mode_text}绘制模式 | 拖拽节点 {closest_point_idx+1} | 位置: X={x:.2f} Z={z:.2f} | 缩放{self.scale_factor:.1f}倍 | Ctrl+Z可撤销"
                )
                return
            
            # 如果没有点击到节点，再检查是否点击到当前线条上，以启动线上拖动生成节点
            if self.is_drawing and self.current_line and len(self.current_line["points"]) > 1:
                points = self.current_line["points"]
                # 转换为numpy数组进行检测
                np_points = np.array(points)
                # 传入当前线条的绘制模式，以便使用正确的阈值
                result = self.is_point_on_line(x, z, np_points, self.current_line["draw_mode"])
                if result[0]:
                    # 对于B-Spline曲线，立即创建节点并开始拖拽
                    if self.current_line["draw_mode"] == "b-spline":
                        # 生成密集采样点
                        x_new, z_new = b_spline(np_points, num_samples=1000, closed=False)
                        bspline_points = np.column_stack((x_new, z_new))
                        # 找到鼠标位置对应的曲线上的最近点
                        mouse_point = np.array([x, z])
                        distances = np.sqrt((bspline_points[:, 0] - mouse_point[0])**2 + (bspline_points[:, 1] - mouse_point[1])**2)
                        closest_idx = np.argmin(distances)
                        # 计算参数值t（0到1之间）
                        t_value = closest_idx / (len(bspline_points) - 1) if len(bspline_points) > 1 else 0.0
                        # 使用曲线上的点作为新节点位置
                        new_point = [bspline_points[closest_idx][0], bspline_points[closest_idx][1]]
                        
                        # 计算插入位置
                        num_points = len(points)
                        insert_idx = int(t_value * (num_points - 1)) + 1
                        insert_idx = max(1, min(insert_idx, num_points))
                        
                        # 立即插入新节点
                        # 将numpy数组转换为list以便使用insert
                        if isinstance(self.current_line["points"], np.ndarray):
                            points_list = self.current_line["points"].tolist()
                            points_list.insert(insert_idx, new_point)
                            self.current_line["points"] = np.array(points_list)
                        else:
                            self.current_line["points"].insert(insert_idx, new_point)
                        
                        # 记录操作历史（无论是否有current_layer，都要记录）
                        self.op_history.record_add_point(self.current_line_id, new_point, insert_idx)
                        # 标记工程已修改
                        self._mark_project_modified()
                        
                        # 设置为拖拽节点模式，而不是线上拖拽模式
                        self.is_dragging_point = True
                        self.is_dragging_on_line = False
                        self.selected_point_idx = insert_idx
                        self.drag_start_point = new_point.copy()
                        self.drag_end_point = new_point.copy()
                        
                        # 更新画布
                        self.update_plot()
                    else:
                        # 折线模式，使用原来的线上拖拽逻辑
                        self.is_dragging_on_line = True
                        self.drag_line_start = [x, z]
                        self.drag_line_segment_idx = result[1]
                        # 更新画布，显示拖动状态
                        self.update_plot()
                    return
            
            # 限制坐标在模型范围内
            x, z, _, _ = self.snap_point(x, z)
            
            # 限制点在模型边界内
            xmin, xmax, zmin, zmax = self.model.extent
            x = max(xmin, min(x, xmax))  # 限制在xmin和xmax之间
            z = max(zmin, min(z, zmax))  # 限制在zmin和zmax之间
            
            # 获取当前图层
            current_layer = self.model.layer_manager.get_current_layer()
            
            # 只有在没有拖拽节点和没有线上拖拽的情况下，才添加新节点
            if not self.is_dragging_point and not self.is_dragging_on_line:
                # 添加新节点到线条末尾
                new_point = [x, z]
                
                # 确保新节点总是添加到当前线条的末尾，无论点击位置如何
                if self.current_line:
                    # 如果当前线条已经有节点，直接添加到末尾
                    if len(self.current_line["points"]) > 0:
                        # 检查新节点是否已经存在于线条末尾
                        last_point = self.current_line["points"][-1]
                        if not np.allclose(last_point, new_point, atol=0.1):
                            # 确保 points 是列表而不是 numpy 数组
                            if isinstance(self.current_line["points"], np.ndarray):
                                points_list = self.current_line["points"].tolist()
                                points_list.append(new_point)
                                self.current_line["points"] = points_list
                            else:
                                self.current_line["points"].append(new_point)
                            
                            # 记录操作历史（无论是否有current_layer，都要记录）
                            self.op_history.record_add_point(self.current_line_id, new_point, len(self.current_line["points"]) - 1)
                            if CAD2DEditor.DEBUG_MODE:
                                print(f"已记录添加节点操作 - 线条ID: {self.current_line_id}, 历史记录长度: {len(self.op_history.history)}")
                            # 标记工程已修改
                            self._mark_project_modified()
                    else:
                        # 第一个节点
                        self.current_line["points"].append(new_point)
                        
                        # 记录操作历史（无论是否有current_layer，都要记录）
                        self.op_history.record_add_point(self.current_line_id, new_point, 0)
                        if CAD2DEditor.DEBUG_MODE:
                            print(f"已记录添加第一个节点操作 - 线条ID: {self.current_line_id}, 历史记录长度: {len(self.op_history.history)}")
                        # 标记工程已修改
                        self._mark_project_modified()
                
                # 更新选中的节点索引
                self.selected_point_idx = len(self.current_line["points"]) - 1
                
                # 更新画布
                self.update_plot()
    
        # B-Spline曲线模式下，不再使用拖拽绘制功能，仅通过点击添加节点
        # 保持与折线模式一致的点击添加节点行为，确保新节点从最后一个节点出发
        if self.is_drawing and self.draw_mode == "b-spline" and not (self.is_dragging_point or self.is_dragging_on_line):
            # 不显示频繁的状态更新
            return

        # 2. 非绘制模式下的逻辑：点击节点或线条
        if not self.is_drawing:
            # 先检查是否点击到任何图像图层（优先级最高）
            # 按照图层列表的正向顺序检测（从第1位开始），排第1位的图层应该优先被检测到
            # 因为排第1位的图层在最上层，会遮挡其他图层
            clicked_image_layer = None
            if hasattr(self.model, 'layer_manager'):
                # 从后往前检测（最上层的图层最后绘制，也应该优先被检测到）
                # 但根据用户需求：排第1位的图层在最上层，应该优先检测
                # 由于绘制时是按照正向顺序（第1位最后绘制），所以检测时也应该从后往前（最后绘制的优先检测）
                for layer in reversed(self.model.layer_manager.layers):  # 从后往前检查（最上层的图层最后绘制，排在列表后面）
                    layer_type = getattr(layer, 'layer_type', 'stratum')
                    if layer_type == 'image' and getattr(layer, 'visible', True):
                        if self._point_in_image_layer(x, z, layer):
                            clicked_image_layer = layer
                            break
            
            if clicked_image_layer:
                # 获取排第一位的图像图层（只有排第一位的才能被编辑）
                topmost_image_layer = self._get_topmost_image_layer()
                
                # 只有排在第一位的图像图层才能被编辑和拖拽
                # 如果点击的是排第一位的图像图层，可以编辑，并且会挡住其他图层（其他图层不可操作）
                if clicked_image_layer == topmost_image_layer:
                    # 点击的是排第一位的图像图层，可以编辑
                    # 图像图层在最上层，会挡住其他图层，所以不需要检测其他图层了
                    # 检查是否点击在控制点上（缩放）
                    resize_corner = self._get_resize_corner(x, z, topmost_image_layer)
                    if resize_corner:
                        # 开始缩放
                        self.is_resizing_image = True
                        self.image_resize_corner = resize_corner
                        self.selected_image_layer = topmost_image_layer
                        # 保存原始参数
                        self.image_original_params = {
                            'min_x': getattr(topmost_image_layer, 'min_x', 0.0),
                            'max_z': getattr(topmost_image_layer, 'max_z', 0.0),
                            'width': getattr(topmost_image_layer, 'width', 0.0),
                            'depth': getattr(topmost_image_layer, 'depth', 0.0)
                        }
                        self.image_drag_start_pos = [x, z]
                        self.update_plot()
                        # 缩放时不显示频繁的状态更新
                        return
                    else:
                        # 点击在图像内部，开始拖动
                        self.is_dragging_image = True
                        self.selected_image_layer = topmost_image_layer
                        self.image_drag_start_pos = [x, z]
                        # 保存原始参数
                        self.image_original_params = {
                            'min_x': getattr(topmost_image_layer, 'min_x', 0.0),
                            'max_z': getattr(topmost_image_layer, 'max_z', 0.0),
                            'width': getattr(topmost_image_layer, 'width', 0.0),
                            'depth': getattr(topmost_image_layer, 'depth', 0.0)
                        }
                        self.update_plot()
                        # 拖动时不显示频繁的状态更新
                        return
                else:
                    # 如果点击的不是排第一位的图像图层，说明这个图像图层被其他图层挡住了
                    # 此时应该让操作穿透到下层图层（其他图层），所以不返回，继续执行后续的线条/节点检测逻辑
                    pass
            
            # 没有点击到图像图层，或者点击到的是非第1位的图像图层（被锁定），清除选中状态
            if self.selected_image_layer:
                # 检查当前选中的图像图层是否还是排第一位的
                topmost_image_layer = self._get_topmost_image_layer()
                if self.selected_image_layer != topmost_image_layer:
                    # 如果选中的图层不是排第一位的，清除选中状态
                    self.selected_image_layer = None
                    self.update_plot()
            
            # 先应用吸附功能，确保所有检测使用一致的坐标
            x, z, _, _ = self.snap_point(x, z)
            
            # 检查是否应该允许检测线条（如果排第1位的是图像图层，且它覆盖了这个点击位置，就不应该检测线条）
            topmost_image_layer = self._get_topmost_image_layer()
            if topmost_image_layer:
                # 检查点击位置是否在排第1位的图像图层内
                if self._point_in_image_layer(x, z, topmost_image_layer):
                    # 点击位置在排第1位的图像图层内，图像图层会挡住线条，不应该检测线条
                    # 清除选中的图像图层状态（如果之前有选中）
                    if self.selected_image_layer and self.selected_image_layer != topmost_image_layer:
                        self.selected_image_layer = None
                        self.update_plot()
                    return  # 直接返回，不检测线条
            
            # 整体移动线条模式
            if self.is_moving_line:
                # 查找点击到的线条
                closest_line = self.find_closest_line(x, z)
                if closest_line:
                    # 清除之前选中的线条，确保同时只有一条线被选中
                    self.selected_line_for_move = None
                    # 设置新选中的线条
                    self.selected_line_for_move = closest_line
                    self.moving_line_id = closest_line["id"]
                    
                    # 开始整体移动线条
                    self.is_dragging_line = True
                    self.move_line_start_pos = [x, z]
                    # 保存原始节点坐标（深拷贝）
                    self.move_line_original_points = copy.deepcopy(closest_line["points"])
                    
                    # 更新画布以显示选中状态
                    self.update_plot()
                    
                    # 简化状态提示
                    self.status_bar.showMessage(f"选中线条 ID:{closest_line['id']}")
                    return
                else:
                    # 点击空白处，清除选中状态
                    self.selected_line_for_move = None
                    self.moving_line_id = -1
                    self.update_plot()
                    return
            
            # 检查是否点击到节点
            current_layer = self.model.layer_manager.get_current_layer()
            if not current_layer:
                return
                
            # 在非绘制模式下，允许检测节点以便后续拖拽操作
            closest_point_idx = self.find_closest_point(x, z)
            
            # 先检查是否点击到节点
            if closest_point_idx != -1:
                # 点击到节点，获取当前线条并设置选中节点索引
                for line in self.lines:
                    if len(line["points"]) > closest_point_idx:
                        # 检查节点是否在这条线上
                        node = line["points"][closest_point_idx]
                        if abs(node[0] - x) < 0.1 and abs(node[1] - z) < 0.1:
                            # 获取线条所在的图层
                            line_layer = line.get("layer")
                            if line_layer:
                                # 切换到线条所在的图层
                                self.model.layer_manager.set_current_layer(line_layer.layer_id)
                                
                                # 记录当前选中的线条和节点
                                self.current_line = line
                                self.current_line_id = line["id"]
                                self.selected_point_idx = closest_point_idx
                                
                                # 应用线条的原始绘制模式
                                self.draw_mode = line["draw_mode"]
                                
                                # 立即进入绘制模式进行编辑
                                self.draw_btn.setChecked(True)
                                self.enable_draw_mode()
                                
                                # 设置拖拽状态，确保后续的鼠标移动被识别为节点拖拽
                                self.is_dragging_point = True
                                self.drag_start_point = [x, z]
                                self.drag_end_point = [x, z]
                                
                                # 不显示详细的状态信息
                                return
            
            # 如果没有点击到节点，再判断是否点击到已有线条
            closest_line = self.find_closest_line(x, z)
            if closest_line:
                # 获取线条所在的图层
                line_layer = closest_line.get("layer")
                if line_layer:
                    # 切换到线条所在的图层
                    self.model.layer_manager.set_current_layer(line_layer.layer_id)
                
                # 记录当前选中的线条（选中已退出绘制模式的线条）
                # 保存线条的ID，以便在enable_draw_mode中识别
                selected_line_id = closest_line["id"]
                points = closest_line.get("points")
                
                if points is not None:
                    if isinstance(points, np.ndarray):
                        selected_line_points = points.copy()
                    else:
                        selected_line_points = list(points) if points else []
                else:
                    selected_line_points = []
                
                # 应用线条的原始绘制模式
                self.draw_mode = closest_line["draw_mode"]
                
                # 确保当前线条在self.lines列表中（如果不在，添加进去）
                if not any(line["id"] == closest_line["id"] for line in self.lines):
                    self.lines.append(closest_line)
                
                # 立即进入绘制模式进行编辑（符合用户要求：点击退出绘制的线，立即进入绘制状态）
                self.draw_btn.setChecked(True)
                # 使用特殊标志，表示这是选中已有线条，不要创建新线条
                self._selecting_existing_line = True
                self._selected_line_id = selected_line_id  # 保存要选中的线条ID
                self.enable_draw_mode()
                self._selecting_existing_line = False
                self._selected_line_id = None
                
                # 简化状态提示
                self.status_bar.showMessage(f"已选中线条 ID:{closest_line['id']} | 节点数: {len(closest_line['points'])}")
            return
        pass

    def on_mouse_move(self, event):
        """鼠标移动事件：拖拽节点/绘制/画布平移"""
        if event.inaxes != self.ax:
            return
        
        x, z = event.xdata, event.ydata
        if x is None or z is None:
            return
        
        # 图像图层拖动（优先级最高）
        # 确保只有排第一位的图像图层才能被拖动
        if self.is_dragging_image and self.selected_image_layer:
            topmost_image_layer = self._get_topmost_image_layer()
            # 严格检查：选中的图层必须是排第一位的，且topmost_image_layer存在
            if not topmost_image_layer or self.selected_image_layer != topmost_image_layer:
                # 如果不是排第一位，或者没有可编辑的图像图层，立即取消拖动操作
                self.is_dragging_image = False
                self.selected_image_layer = None
                self.image_original_params = None
                self.image_drag_start_pos = None
                self.update_plot()
                return
            
            dx = x - self.image_drag_start_pos[0]
            dz = z - self.image_drag_start_pos[1]
            
            # 计算新位置（允许超出画布范围）
            new_min_x = self.image_original_params['min_x'] + dx
            new_max_z = self.image_original_params['max_z'] + dz
            
            # 更新图层参数
            self.selected_image_layer.min_x = new_min_x
            self.selected_image_layer.max_z = new_max_z
            
            # 标记正在拖拽，使用节流更新画布（延迟50ms，减少重绘频率）
            self.is_dragging_or_resizing = True
            self._throttled_update_plot()
            # 拖动时不显示频繁的状态更新
            return
        
        # 图像图层缩放（优先级次之）
        # 确保只有排第一位的图像图层才能被缩放
        if self.is_resizing_image and self.selected_image_layer:
            topmost_image_layer = self._get_topmost_image_layer()
            # 严格检查：选中的图层必须是排第一位的，且topmost_image_layer存在
            if not topmost_image_layer or self.selected_image_layer != topmost_image_layer:
                # 如果不是排第一位，或者没有可编辑的图像图层，立即取消缩放操作
                self.is_resizing_image = False
                self.selected_image_layer = None
                self.image_original_params = None
                self.image_resize_corner = None
                self.image_drag_start_pos = None
                self.update_plot()
                return
            dx = x - self.image_drag_start_pos[0]
            dz = z - self.image_drag_start_pos[1]
            
            # 限制坐标在模型范围内
            xmin, xmax, zmin, zmax = self.model.extent
            
            orig_min_x = self.image_original_params['min_x']
            orig_max_z = self.image_original_params['max_z']
            orig_width = self.image_original_params['width']
            orig_depth = self.image_original_params['depth']
            
            corner = self.image_resize_corner
            
            # 根据角落计算新的边界位置（直接使用鼠标位置）
            orig_max_x = orig_min_x + orig_width
            orig_min_z = orig_max_z - orig_depth
            
            if corner == 'tl':  # 左上角：调整左上角位置
                new_min_x = x
                new_max_z = z
                new_max_x = orig_max_x
                new_min_z = orig_min_z
            elif corner == 'tm':  # 上边中点：调整上边位置（只改变深度）
                new_min_x = orig_min_x
                new_max_z = z
                new_max_x = orig_max_x
                new_min_z = orig_min_z
            elif corner == 'tr':  # 右上角：调整右上角位置
                new_min_x = orig_min_x
                new_max_z = z
                new_max_x = x
                new_min_z = orig_min_z
            elif corner == 'rm':  # 右边中点：调整右边位置（只改变宽度）
                new_min_x = orig_min_x
                new_max_z = orig_max_z
                new_max_x = x
                new_min_z = orig_min_z
            elif corner == 'br':  # 右下角：调整右下角位置
                new_min_x = orig_min_x
                new_max_z = orig_max_z
                new_max_x = x
                new_min_z = z
            elif corner == 'bm':  # 下边中点：调整下边位置（只改变深度）
                new_min_x = orig_min_x
                new_max_z = orig_max_z
                new_max_x = orig_max_x
                new_min_z = z
            elif corner == 'bl':  # 左下角：调整左下角位置
                new_min_x = x
                new_max_z = orig_max_z
                new_max_x = orig_max_x
                new_min_z = z
            elif corner == 'lm':  # 左边中点：调整左边位置（只改变宽度）
                new_min_x = x
                new_max_z = orig_max_z
                new_max_x = orig_max_x
                new_min_z = orig_min_z
            
            # 计算新的宽度和深度
            new_width = abs(new_max_x - new_min_x)
            new_depth = abs(new_max_z - new_min_z)
            
            # 确保min_x和max_z正确（允许超出画布）
            if new_max_x < new_min_x:
                new_min_x, new_max_x = new_max_x, new_min_x
            if new_min_z > new_max_z:  # 注意：z坐标向下为正，所以min_z < max_z
                new_min_z, new_max_z = new_max_z, new_min_z
            
            # 限制最小尺寸（允许超出画布）
            min_size = 10.0
            if new_width < min_size:
                # 保持中心位置，扩大尺寸
                center_x = (new_min_x + new_max_x) / 2
                new_min_x = center_x - min_size / 2
                new_max_x = center_x + min_size / 2
                new_width = min_size
            if new_depth < min_size:
                # 保持中心位置，扩大尺寸
                center_z = (new_min_z + new_max_z) / 2
                new_min_z = center_z - min_size / 2
                new_max_z = center_z + min_size / 2
                new_depth = min_size
            
            # 更新图层参数
            self.selected_image_layer.min_x = new_min_x
            self.selected_image_layer.max_z = new_max_z
            self.selected_image_layer.width = new_width
            self.selected_image_layer.depth = new_depth
            
            # 标记正在缩放，使用节流更新画布（延迟50ms，减少重绘频率）
            self.is_dragging_or_resizing = True
            self._throttled_update_plot()
            self.status_bar.showMessage(
                f"缩放图像图层: {getattr(self.selected_image_layer, 'name', '未知')} | "
                f"大小: {new_width:.2f} × {new_depth:.2f} | 拖动鼠标调整大小"
            )
            return
        
        # 画布平移：使用中键拖拽
        if self.is_panning:
            dx = event.x - self.pan_start_x
            dy = event.y - self.pan_start_y
            self.pan_start_x = event.x
            self.pan_start_y = event.y
            
            # 将屏幕坐标转换为数据坐标偏移量
            xlim = self.ax.get_xlim()
            zlim = self.ax.get_ylim()
            
            # 计算x和z方向的数据偏移量
            x_offset = (dx / self.canvas.width()) * (xlim[1] - xlim[0])
            z_offset = (dy / self.canvas.height()) * (zlim[1] - zlim[0])
            
            # 更新坐标轴范围
            self.ax.set_xlim(xlim[0] - x_offset, xlim[1] - x_offset)
            self.ax.set_ylim(zlim[0] - z_offset, zlim[1] - z_offset)
            
            self.canvas.draw()
            return
        
        # 拖拽标注
        if self.is_dragging_annotation and self.dragged_annotation_idx >= 0:
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 限制坐标在模型范围内
            xmin, xmax, zmin, zmax = self.model.extent
            x = max(min(x, xmax), xmin)
            z = max(min(z, zmax), zmin)
            
            if hasattr(self.model, 'block_annotations') and 0 <= self.dragged_annotation_idx < len(self.model.block_annotations):
                annotation = self.model.block_annotations[self.dragged_annotation_idx]
                
                if self.is_dragging_annotation_text:
                    # 只移动文字
                    annotation["text_position"] = [x, z]
                else:
                    # 移动整个标注（颜色方块和文字一起移动）
                    old_pos = annotation["position"]
                    old_text_pos = annotation.get("text_position", old_pos)
                    
                    # 计算偏移量
                    dx = x - old_pos[0]
                    dz = z - old_pos[1]
                    
                    # 更新位置
                    annotation["position"] = [x, z]
                    # 文字位置也相应移动
                    annotation["text_position"] = [old_text_pos[0] + dx, old_text_pos[1] + dz]
                
                # 使用节流更新，减少重绘频率（拖拽标注时）
                self._throttled_update_plot(delay_ms=33)  # 约30fps
                return
        
        # 整体移动线条
        if self.is_dragging_line and self.moving_line_id != -1:
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 找到正在移动的线条
            moving_line = None
            for line in self.lines:
                if line["id"] == self.moving_line_id:
                    moving_line = line
                    break
            
            if moving_line and self.move_line_start_pos and self.move_line_original_points:
                # 计算移动偏移量
                dx = x - self.move_line_start_pos[0]
                dz = z - self.move_line_start_pos[1]
                
                # 限制坐标在模型范围内
                xmin, xmax, zmin, zmax = self.model.extent
                
                # 更新所有节点的位置
                new_points = []
                for pt in self.move_line_original_points:
                    new_x = max(min(pt[0] + dx, xmax), xmin)
                    new_z = max(min(pt[1] + dz, zmax), zmin)
                    new_points.append([new_x, new_z])
                
                moving_line["points"] = new_points
                
                # 同时更新图层中的点
                line_layer = moving_line.get("layer")
                if line_layer:
                    line_layer.points = new_points
                
                # 使用节流更新，减少重绘频率（整体移动线条时）
                self._throttled_update_plot(delay_ms=33)  # 约30fps
                
                # 移动线条时不显示频繁的状态更新
            return
        
        # 拖拽节点
        if self.is_dragging_point and self.selected_point_idx != -1 and self.current_line:
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 限制坐标在模型范围内
            xmin, xmax, zmin, zmax = self.model.extent
            x = max(min(x, xmax), xmin)
            z = max(min(z, zmax), zmin)
            x, z, _, _ = self.snap_point(x, z)
            
            # 确保拖拽状态的正确管理
            self.is_dragging_on_line = False
            
                # 仅当节点位置变化时更新
            old_point = self.current_line["points"][self.selected_point_idx]
            if not np.allclose(old_point, [x, z]):
                # 更新当前线条的节点位置
                self.current_line["points"][self.selected_point_idx] = [x, z]
                
                self.drag_end_point = [x, z]
                # 使用节流更新，减少重绘频率（拖拽节点时）
                self._throttled_update_plot(delay_ms=33)  # 约30fps，足够流畅
                
                # 拖拽节点时不显示频繁的状态更新，避免干扰
                return
        
        # 线上拖动生成节点 - 优先处理（仅折线模式）
        if self.is_dragging_on_line and not self.is_dragging_point:
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 限制坐标在模型范围内
            xmin, xmax, zmin, zmax = self.model.extent
            x = max(min(x, xmax), xmin)
            z = max(min(z, zmax), zmin)
            
            # 折线模式，使用吸附功能
            x, z, _, _ = self.snap_point(x, z)
            
            # 更新拖动起始点
            self.drag_line_start = [x, z]
            
            # 使用节流更新画布，显示临时点（线上拖动时）
            self._throttled_update_plot(delay_ms=33)  # 约30fps
            return  # 线上拖动时不执行后续的拖拽绘制逻辑
        
        # 绘制模式下的端点吸附（新功能）
        if self.is_drawing and self.current_line:
            x, z = event.xdata, event.ydata
            if x is not None and z is not None:
                # 限制坐标在模型范围内
                xmin, xmax, zmin, zmax = self.model.extent
                x = max(min(x, xmax), xmin)
                z = max(min(z, zmax), zmin)
                
                # 更新缩放因子（用于端点吸附）
                xlim = self.ax.get_xlim()
                zlim = self.ax.get_ylim()
                scale_x = self.canvas.width() / (xlim[1] - xlim[0]) if (xlim[1] - xlim[0]) > 0 else 1.0
                scale_z = self.canvas.height() / (zlim[1] - zlim[0]) if (zlim[1] - zlim[0]) > 0 else 1.0
                self.endpoint_snap.update_scale_factor(min(scale_x, scale_z))
                
                # 尝试端点吸附（排除当前正在绘制的线条）
                snapped_pos, is_snapped = self.endpoint_snap.snap_if_near(
                    (x, z), 
                    self.lines, 
                    exclude_line_idx=self.current_line_id if self.current_line_id >= 0 else None
                )
                
                if is_snapped:
                    x, z = snapped_pos
                    self.status_bar.showMessage(
                        f"已吸附到端点: X={x:.2f} Z={z:.2f} | 点击添加节点"
                    )
                else:
                    self.status_bar.showMessage(
                        f"绘制模式 | 位置: X={x:.2f} Z={z:.2f} | 左键添加节点 | 右键结束"
                    )
                
                # 不再设置current_point，关闭预览线和距离显示
                # self.current_point = [x, z]  # 已注释，关闭预览功能
                
                # 绘制模式下关闭非闭合边界提示（避免显示红色虚线）
                # 实时检测非闭合边界（会在update_plot中绘制提示）
                # if self.show_gap_hints:
                #     self._detect_and_show_gaps()
                
                # 更新画布以显示吸附提示（不显示缺口提示）
                self.update_plot()
                return
        
        # B-Spline曲线模式下，如果正在拖拽节点，需要找到鼠标对应的曲线上的点
        if self.is_dragging_point and self.current_line and self.current_line.get("draw_mode") == "b-spline" and self.selected_point_idx != -1:
            x, z = event.xdata, event.ydata
            if x is None or z is None:
                return
            
            # 限制坐标在模型范围内
            xmin, xmax, zmin, zmax = self.model.extent
            x = max(min(x, xmax), xmin)
            z = max(min(z, zmax), zmin)
            
            # 获取当前线条的控制点（排除正在拖拽的节点）
            control_points = np.array(self.current_line["points"])
            if len(control_points) >= 2:
                # 生成B-Spline曲线的采样点
                x_new, z_new = b_spline(control_points, num_samples=1000, closed=False)
                bspline_points = np.column_stack((x_new, z_new))
                
                # 找到鼠标位置对应的曲线上的最近点
                mouse_point = np.array([x, z])
                distances = np.sqrt((bspline_points[:, 0] - mouse_point[0])**2 + (bspline_points[:, 1] - mouse_point[1])**2)
                closest_idx = np.argmin(distances)
                closest_point_on_curve = bspline_points[closest_idx]
                
                # 使用曲线上的点作为拖拽位置
                x, z = closest_point_on_curve[0], closest_point_on_curve[1]
                
                # 限制点在模型边界内
                xmin, xmax, zmin, zmax = self.model.extent
                x = max(xmin, min(x, xmax))  # 限制在xmin和xmax之间
                z = max(zmin, min(z, zmax))  # 限制在zmin和zmax之间
                
                # 更新节点位置
                self.current_line["points"][self.selected_point_idx] = [x, z]
                self.drag_end_point = [x, z]
                
                # 更新画布
                self.update_plot()
                
                # 显示拖动状态
                mode_text = "B-Spline曲线"
                self.status_bar.showMessage(
                    f"{mode_text}绘制模式 | 拖拽节点 {self.selected_point_idx+1} | 位置: X={x:.2f} Z={z:.2f} | 缩放{self.scale_factor:.1f}倍"
                )
                return
    
    def on_mouse_release(self, event):
        """鼠标释放事件：结束拖拽/平移"""
        # 结束图像图层拖动
        if event.button == 1 and self.is_dragging_image:
            self.is_dragging_image = False
            self.is_dragging_or_resizing = False  # 清除标记
            self.image_drag_start_pos = None
            self.image_original_params = None
            if self.selected_image_layer:
                self.update_plot()  # 最终更新一次（不使用节流，立即更新）
            return
        
        # 结束图像图层缩放
        if event.button == 1 and self.is_resizing_image:
            self.is_resizing_image = False
            self.is_dragging_or_resizing = False  # 清除标记
            self.image_resize_corner = None
            self.image_drag_start_pos = None
            self.image_original_params = None
            if self.selected_image_layer:
                self.update_plot()  # 最终更新一次（不使用节流，立即更新）
            return
        
        # 结束画布平移
        if event.button == 2:
            self.is_panning = False
        
        # 结束整体移动线条
        if event.button == 1 and self.is_dragging_line and self.moving_line_id != -1:
            # 找到正在移动的线条
            moving_line = None
            for line in self.lines:
                if line["id"] == self.moving_line_id:
                    moving_line = line
                    break
            
            if moving_line and self.move_line_start_pos and self.move_line_original_points:
                # 计算最终偏移量
                x, z = event.xdata, event.ydata
                if x is not None and z is not None:
                    dx = x - self.move_line_start_pos[0]
                    dz = z - self.move_line_start_pos[1]
                    
                    # 如果位置有变化，记录操作历史
                    if not np.allclose([dx, dz], [0, 0], atol=1e-6):
                        # 记录移动线条操作
                        self.op_history.record_move_line(
                            self.moving_line_id,
                            self.move_line_original_points,
                            moving_line["points"]
                        )
                        # 标记工程已修改
                        self._mark_project_modified()
                        self.status_bar.showMessage(
                            f"线条 ID:{self.moving_line_id} 移动完成 | 偏移: X={dx:.2f} Z={dz:.2f} | Ctrl+Z可撤销"
                        )
                    else:
                        self.status_bar.showMessage(
                            f"线条 ID:{self.moving_line_id} 未移动"
                        )
            
            # 重置移动状态
            self.is_dragging_line = False
            self.moving_line_id = -1
            self.move_line_start_pos = None
            self.move_line_original_points = None
            self.update_plot()
            return
        
        # 结束标注拖拽
        if event.button == 1 and self.is_dragging_annotation:
            self.is_dragging_annotation = False
            self.is_dragging_annotation_text = False
            self.dragged_annotation_idx = -1
            self.drag_annotation_start_pos = None
            self.update_plot()
            return
        
        # 结束节点拖拽
        if event.button == 1 and self.is_dragging_point and self.selected_point_idx != -1:
            self.is_dragging_point = False
            if hasattr(self, 'drag_start_point') and hasattr(self, 'drag_end_point') and self.current_line:
                # 记录拖拽操作（仅当位置变化时）
                if not np.allclose(self.drag_start_point, self.drag_end_point):
                    self.op_history.record_drag_point(
                        self.current_line_id,
                        self.drag_start_point,
                        self.drag_end_point,
                        self.selected_point_idx
                    )
                    # 标记工程已修改
                    self._mark_project_modified()
                    # 节点调整完成，不显示详细提示
            # 重置临时变量值
            self.drag_start_point = None
            self.drag_end_point = None
        
        # 结束线上拖动生成节点（仅折线模式）
        if event.button == 1 and self.is_dragging_on_line:
            if self.drag_line_start and self.current_line:
                # 在拖动位置插入新节点
                x, z = self.drag_line_start[0], self.drag_line_start[1]
                
                # 限制点在模型边界内
                xmin, xmax, zmin, zmax = self.model.extent
                x = max(xmin, min(x, xmax))  # 限制在xmin和xmax之间
                z = max(zmin, min(z, zmax))  # 限制在zmin和zmax之间
                
                new_point = [x, z]
                
                # 折线模式，使用原来的逻辑
                insert_idx = self.drag_line_segment_idx + 1 if self.drag_line_segment_idx >= 0 else 1
                
                # 更新current_line的points列表
                # 将numpy数组转换为list以便使用insert
                if isinstance(self.current_line["points"], np.ndarray):
                    points_list = self.current_line["points"].tolist()
                    points_list.insert(insert_idx, new_point)
                    self.current_line["points"] = np.array(points_list)
                else:
                    self.current_line["points"].insert(insert_idx, new_point)
                
                # 记录操作历史
                self.op_history.record_add_point(self.current_line_id, new_point, insert_idx)
                
                # 更新选中的节点索引
                self.selected_point_idx = insert_idx
                
                # 更新画布
                self.update_plot()
                
                # 显示成功信息
                mode_text = "折线"
                self.status_bar.showMessage(
                    f"{mode_text}绘制 | 已在线上添加节点 {insert_idx+1}: X={new_point[0]:.2f} Z={new_point[1]:.2f} | 缩放{self.scale_factor:.1f}倍 | Ctrl+Z可撤销"
                )
            
            # 重置临时变量
            self.is_dragging_on_line = False
            self.drag_line_start = None
            self.drag_line_segment_idx = None
            
            # 确保拖拽绘制状态也被重置
            if hasattr(self, 'is_dragging'):
                self.is_dragging = False
            if hasattr(self, 'current_point'):
                self.current_point = None
                
            return  # 线上拖动结束后不执行后续的拖拽绘制逻辑

    def is_point_on_line(self, x, z, points, draw_mode="polyline"):
        """判断点是否在线条上，返回检测结果和所在线段索引"""
        if len(points) < 2:
            return False, -1
        
        # 转换为像素坐标进行计算，确保缩放时准确
        mouse_pix = self.ax.transData.transform((x, z))
        
        # 为B样条曲线设置更高的基础像素阈值，提高其识别灵敏度
        base_pixel_threshold = 7.0  # 基础阈值
        b_spline_threshold = 15.0  # 进一步提高B样条曲线的基础阈值，显著提高识别灵敏度
        
        # 根据线条类型选择不同的阈值
        threshold = b_spline_threshold if draw_mode == "b-spline" else base_pixel_threshold
        # 使用与其他函数一致的阈值增长公式
        if self.scale_factor >= 1.0:
            pixel_threshold = threshold * (1.0 + 1.0 * (self.scale_factor - 1.0))
        else:
            pixel_threshold = threshold * (0.8 + 0.2 * self.scale_factor)
        # 进一步增大最大阈值，提高B样条曲线的识别率
        pixel_threshold = max(5.0, min(pixel_threshold, 50.0))
        
        # 如果当前处于绘制模式且正在拖拽节点，则不进行线条检测
        if self.is_dragging_point:
            return False, -1
        
        if draw_mode == "b-spline" and len(points) >= 2:
            # 对于B样条曲线，使用实际生成的曲线进行采样
            
            # 生成实际的B样条曲线采样点（500个点，确保精度）
            points_array = np.array(points)
            x_new, z_new = b_spline(points_array, num_samples=500, closed=False)
            bspline_points = np.column_stack((x_new, z_new))
            
            # 将采样点转换为像素坐标
            bspline_points_pix = self.ax.transData.transform(bspline_points)
            
            # 计算鼠标到所有采样点的最小距离
            for point_pix in bspline_points_pix:
                distance = np.linalg.norm(mouse_pix - point_pix)
                if distance < pixel_threshold:
                    # 对于B样条曲线，返回线段索引0
                    return True, 0
        else:
            # 折线的检测逻辑，使用像素坐标确保缩放时准确
            for i in range(len(points) - 1):
                p1 = np.array(points[i])
                p2 = np.array(points[i + 1])
                
                p1_pix = self.ax.transData.transform(p1)
                p2_pix = self.ax.transData.transform(p2)
                
                dx = p2_pix[0] - p1_pix[0]
                dz = p2_pix[1] - p1_pix[1]
                
                # 计算点到线段的最短距离
                if dx == 0 and dz == 0:
                    # 线段长度为0，直接计算点到端点的距离
                    distance = np.linalg.norm(mouse_pix - p1_pix)
                    if distance < pixel_threshold:
                        return True, i
                    continue
                
                t = ((mouse_pix[0] - p1_pix[0]) * dx + (mouse_pix[1] - p1_pix[1]) * dz) / (dx**2 + dz**2)
                t = max(0, min(1, t))
                
                closest_pix = [p1_pix[0] + t * dx, p1_pix[1] + t * dz]
                distance = np.linalg.norm(mouse_pix - closest_pix)
                
                if distance < pixel_threshold:
                    return True, i
        
        return False, -1

    def on_axes_leave(self, event):
        """离开画布时重置状态"""
        pass
    
    def find_clicked_annotation(self, x, z):
        """查找点击的标注（返回索引和部分：'marker'或'text'）"""
        if not hasattr(self.model, 'block_annotations') or not self.model.block_annotations:
            return -1, None
        
        xmin, xmax, zmin, zmax = self.model.extent
        range_size = max(xmax - xmin, zmax - zmin)
        threshold = range_size * 0.02  # 点击阈值（模型范围的2%）
        
        # 转换为像素坐标进行判断
        mouse_pix = self.ax.transData.transform((x, z))
        
        for idx, annotation in enumerate(self.model.block_annotations):
            pos = annotation.get("position", [0, 0])
            text_pos = annotation.get("text_position", pos)
            font_size = annotation.get("font_size", 10)
            
            # 检查是否点击了颜色方块
            marker_pix = self.ax.transData.transform((pos[0], pos[1]))
            marker_size_pix = 20  # 颜色方块大小（像素）
            dist_marker = np.sqrt((marker_pix[0] - mouse_pix[0])**2 + (marker_pix[1] - mouse_pix[1])**2)
            if dist_marker < marker_size_pix:
                return idx, "marker"
            
            # 检查是否点击了文字（使用字体大小估算文字区域）
            text_pix = self.ax.transData.transform((text_pos[0], text_pos[1]))
            # 文字区域大约为字体大小的1.5倍
            text_size_pix = font_size * 1.5
            dist_text = np.sqrt((text_pix[0] - mouse_pix[0])**2 + (text_pix[1] - mouse_pix[1])**2)
            if dist_text < text_size_pix:
                return idx, "text"
        
        return -1, None

    def _show_context_menu(self, event, x, z):
        """显示右键上下文菜单"""
        # 只有在地层线编辑模式下才显示右键菜单
        if not getattr(self, 'stratum_line_edit_mode', True):
            return
        
        # 使用顶层窗口作为菜单的父窗口，确保菜单能正确显示
        parent_window = self.window() if self.window() else self
        menu = QMenu(parent_window)
        
        # 1. 新建地层线
        new_line_action = menu.addAction("新建地层线")
        def start_new_line():
            # 如果正在绘制线条，先保存当前线条到lines列表，转为非编辑状态
            if self.is_drawing and self.current_line:
                self.save_current_line_to_lines()
                self.is_drawing = False
                self.draw_btn.setChecked(False)
                # 更新画布显示已保存的线条
                self.update_plot()
            
            dialog = StratumLineEditDialog(self)
            if dialog.exec():
                line_data = dialog.get_line_data()
                
                # 创建新线条
                new_line_id = self.line_id_counter
                self.line_id_counter += 1
                
                # 设置绘制模式（折线或样条曲线）
                self.draw_mode = line_data["draw_mode"]
                
                # 获取当前图层
                current_layer = self.model.layer_manager.get_current_layer()
                
                # 创建新线条（包含所有必需字段）
                new_line = {
                    "id": new_line_id,
                    "points": line_data["points"].copy(),  # 深拷贝点列表
                    "color": line_data["color"],
                    "draw_mode": line_data["draw_mode"],
                    "layer": current_layer  # 添加layer字段，避免后续访问时出错
                }
                
                # 设置为当前线条
                self.current_line = new_line
                self.current_line_id = new_line_id
                
                # 如果已经有节点，先添加到线条列表并记录操作历史
                if len(line_data["points"]) > 0:
                    self.lines.append(new_line)
                    # 记录添加线条操作到历史（用于撤销/重做）
                    self.op_history.record_add_line(new_line)
                    # 标记工程已修改
                    self._mark_project_modified()
                    # 记录操作历史（每个节点的添加）
                    for idx, point in enumerate(line_data["points"]):
                        self.op_history.record_add_point(new_line_id, point, idx)
                
                # 进入绘制模式（类似点击开始绘制按钮）
                # 取消块体标注编辑按钮的选中状态
                if self.is_block_annotating:
                    if hasattr(self, 'block_annotation_btn'):
                        self.block_annotation_btn.setChecked(False)
                    self.is_block_annotating = False
                
                # 清除块体创建的结果（颜色填充和网格剖分）
                self._clear_block_creation_results()
                
                # 设置绘制状态标志和按钮状态
                self.is_drawing = True
                if hasattr(self, 'draw_btn'):
                    self.draw_btn.setChecked(True)
                
                # 更新画布（这会显示节点和线条）
                self.update_plot()
                
                mode_text = "折线" if line_data["draw_mode"] == "polyline" else "样条曲线"
                point_count = len(line_data["points"])
                if point_count > 0:
                    self.status_bar.showMessage(
                        f"{mode_text}绘制模式已激活 | 已加载 {point_count} 个节点 | 点击画布添加节点 | ESC/右键退出绘制 | Ctrl+Z撤销"
                    )
                else:
                    self.status_bar.showMessage(
                        f"{mode_text}绘制模式已激活 | 点击画布添加节点 | ESC/右键退出绘制 | Ctrl+Z撤销"
                    )
        new_line_action.triggered.connect(start_new_line)
        
        # 2. 地层线属性（需要先选中线条）
        property_action = menu.addAction("地层线属性")
        has_selected_line = (self.current_line_id != -1 or 
                           (self.is_moving_line and self.selected_line_for_move is not None))
        property_action.setEnabled(has_selected_line)
        if has_selected_line:
            property_action.triggered.connect(self._show_line_properties)
        
        # 3. 地层线列表
        line_list_action = menu.addAction("地层线列表")
        line_list_action.triggered.connect(self._show_line_list)
        
        # 4. 移动选中线
        move_action = menu.addAction("移动选中线")
        move_action.setEnabled(has_selected_line)
        if has_selected_line:
            def enable_move_mode():
                if not self.is_moving_line:
                    self.move_line_btn.setChecked(True)
                    self.toggle_move_line_mode()
            move_action.triggered.connect(enable_move_mode)
        
        # 5. 复制 (Ctrl+C) - 快捷键由主窗口统一管理，这里不设置快捷键避免冲突
        copy_action = menu.addAction("复制")
        # copy_action.setShortcut(QKeySequence("Ctrl+C"))  # 移除，由主窗口管理
        copy_action.setEnabled(has_selected_line or (self.is_drawing and self.current_line))
        if copy_action.isEnabled():
            copy_action.triggered.connect(self.copy_selected_line)
        
        # 6. 粘贴 (Ctrl+V) - 快捷键由主窗口统一管理，这里不设置快捷键避免冲突
        paste_action = menu.addAction("粘贴")
        # paste_action.setShortcut(QKeySequence("Ctrl+V"))  # 移除，由主窗口管理
        paste_action.setEnabled(self.copied_line is not None)
        if paste_action.isEnabled():
            paste_action.triggered.connect(self.paste_line_at_position)
        
        # 7. 分隔线
        menu.addSeparator()
        
        # 8. 删除选中地层线 (Del)
        delete_action = menu.addAction("删除选中地层线")
        delete_action.setShortcut(QKeySequence("Del"))
        delete_action.setEnabled(has_selected_line)
        if has_selected_line:
            delete_action.triggered.connect(self.delete_selected_line)
        
        # 在当前鼠标位置显示菜单
        # 直接使用鼠标的全局位置（最准确的方法）
        global_pos = QCursor.pos()
        menu.exec(global_pos)
    
    def _show_line_properties(self):
        """显示选中线条的属性对话框（地层线编辑对话框）"""
        line = None
        if self.is_moving_line and self.selected_line_for_move:
            line = self.selected_line_for_move
        elif self.current_line_id != -1:
            # 优先使用current_line（如果在绘制模式中）
            if self.current_line and self.current_line.get("id") == self.current_line_id:
                line = self.current_line
            else:
                # 从lines列表中查找
                for l in self.lines:
                    if l["id"] == self.current_line_id:
                        line = l
                        break
        
        if not line:
            QMessageBox.warning(self, "提示", "请先选中一条线条")
            return
        
        # 使用StratumLineEditDialog显示和编辑线条属性
        
        # 准备线条数据（包含points, color, draw_mode）
        line_data = {
            "points": line.get("points", []).copy(),  # 深拷贝点列表
            "color": line.get("color", "#FF0000"),
            "draw_mode": line.get("draw_mode", "polyline")
        }
        
        # 创建对话框，传入线条数据
        dialog = StratumLineEditDialog(self, line_data=line_data)
        
        # 显示对话框
        if dialog.exec():
            # 用户点击了确定，更新线条数据
            updated_line_data = dialog.get_line_data()
            
            # 更新线条的属性
            line["points"] = updated_line_data["points"].copy()
            line["color"] = updated_line_data["color"]
            line["draw_mode"] = updated_line_data["draw_mode"]
            
            # 如果当前线条正在绘制中，也要更新current_line
            if self.current_line and self.current_line.get("id") == line.get("id"):
                self.current_line["points"] = updated_line_data["points"].copy()
                self.current_line["color"] = updated_line_data["color"]
                self.current_line["draw_mode"] = updated_line_data["draw_mode"]
                # 更新绘制模式
                self.draw_mode = updated_line_data["draw_mode"]
            
            # 更新画布
            self.update_plot()
            
            self.status_bar.showMessage(
                f"线条属性已更新 | 节点数: {len(updated_line_data['points'])} | 模式: {'折线' if updated_line_data['draw_mode'] == 'polyline' else '样条曲线'}"
            )
    
    def _show_line_list(self):
        """显示所有线条的列表对话框"""
        
        dialog = QDialog(self)
        dialog.setWindowTitle("地层线列表")
        dialog.setMinimumSize(600, 400)
        dialog.resize(600, 400)
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # ========== 筛选区域 ==========
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("层面名:"))
        stratum_name_edit = QLineEdit()
        stratum_name_edit.setPlaceholderText("输入层面名")
        filter_layout.addWidget(stratum_name_edit)
        
        filter_layout.addWidget(QLabel("段号:"))
        segment_edit = QLineEdit()
        segment_edit.setPlaceholderText("输入段号")
        filter_layout.addWidget(segment_edit)
        
        filter_btn = QPushButton("筛选")
        filter_layout.addWidget(filter_btn)
        filter_layout.addStretch()
        
        layout.addLayout(filter_layout)
        
        # ========== 表格 ==========
        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["选择", "层面名", "段号", "颜色(R, G, B)"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        
        # 存储线条数据（用于筛选和选中）
        line_data_list = []
        
        def populate_table(lines=None):
            """填充表格数据"""
            if lines is None:
                lines = self.lines
            
            table.setRowCount(len(lines))
            line_data_list.clear()
            
            for row, line in enumerate(lines):
                line_id = line.get("id", -1)
                line_data_list.append(line)
                
                # 层面名（格式：L0001, L0002等）
                stratum_name = f"L{line_id:04d}"
                
                # 段号（默认为1）
                segment = "1"
                
                # 颜色
                color_str = line.get("color", "#000000")
                color = QColor(color_str)
                r, g, b = color.red(), color.green(), color.blue()
                
                # 选择列（复选框）
                checkbox_item = QTableWidgetItem()
                checkbox_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                checkbox_item.setCheckState(Qt.CheckState.Unchecked)
                table.setItem(row, 0, checkbox_item)
                
                # 层面名列
                name_item = QTableWidgetItem(stratum_name)
                table.setItem(row, 1, name_item)
                
                # 段号列
                segment_item = QTableWidgetItem(segment)
                table.setItem(row, 2, segment_item)
                
                # 颜色列（显示颜色方块和RGB值，格式：(r, g, b)）
                color_text = f"({r}, {g}, {b})"
                color_item = QTableWidgetItem(color_text)
                # 设置单元格背景色（颜色方块效果）
                color_item.setBackground(QColor(r, g, b))
                # 根据亮度设置文字颜色，确保文字清晰可见
                brightness = (r * 299 + g * 587 + b * 114) / 1000
                color_item.setForeground(QColor(255, 255, 255) if brightness < 128 else QColor(0, 0, 0))
                # 设置文字对齐方式
                color_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(row, 3, color_item)
        
        # 初始填充
        populate_table()
        
        # 筛选功能
        def apply_filter():
            stratum_filter = stratum_name_edit.text().strip().upper()
            segment_filter = segment_edit.text().strip()
            
            filtered_lines = []
            for line in self.lines:
                line_id = line.get("id", -1)
                stratum_name = f"L{line_id:04d}"
                segment = "1"
                
                match = True
                if stratum_filter and stratum_filter not in stratum_name.upper():
                    match = False
                if segment_filter and segment_filter not in segment:
                    match = False
                
                if match:
                    filtered_lines.append(line)
            
            populate_table(filtered_lines)
        
        filter_btn.clicked.connect(apply_filter)
        
        layout.addWidget(table)
        
        # ========== 底部按钮 ==========
        bottom_layout = QHBoxLayout()
        
        # 左侧：全选、反选
        select_all_btn = QPushButton("全选")
        invert_btn = QPushButton("反选")
        
        def select_all():
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                if item:
                    item.setCheckState(Qt.CheckState.Checked)
        
        def invert_selection():
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                if item:
                    current_state = item.checkState()
                    new_state = Qt.CheckState.Unchecked if current_state == Qt.CheckState.Checked else Qt.CheckState.Checked
                    item.setCheckState(new_state)
        
        select_all_btn.clicked.connect(select_all)
        invert_btn.clicked.connect(invert_selection)
        
        bottom_layout.addWidget(select_all_btn)
        bottom_layout.addWidget(invert_btn)
        bottom_layout.addStretch()
        
        # 右侧：确定、取消
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("确定(O)")
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("取消(C)")
        
        def on_ok():
            # 获取选中的线条
            selected_indices = []
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                if item and item.checkState() == Qt.CheckState.Checked:
                    if row < len(line_data_list):
                        selected_indices.append(row)
            
            # 如果有选中的线条，选中第一个
            if selected_indices:
                selected_line = line_data_list[selected_indices[0]]
                line_id = selected_line["id"]
                
                # 退出绘制模式（如果正在绘制）
                if self.is_drawing:
                    self.is_drawing = False
                    if hasattr(self, 'draw_btn'):
                        self.draw_btn.setChecked(False)
                
                # 退出编辑模式
                if self.is_editing:
                    self.is_editing = False
                    if hasattr(self, 'edit_btn'):
                        self.edit_btn.setChecked(False)
                
                # 清除节点选中状态
                self.selected_point_idx = -1
                
                # 退出整体移动模式（如果正在移动模式）
                if self.is_moving_line:
                    self.is_moving_line = False
                    if hasattr(self, 'move_line_btn'):
                        self.move_line_btn.setChecked(False)
                
                # 清除整体移动模式的选中状态
                if self.selected_line_for_move:
                    self.selected_line_for_move = None
                
                # 设置选中线条
                self.current_line_id = line_id
                # 找到对应的line对象并设置为current_line
                found_line = None
                for l in self.lines:
                    if l["id"] == line_id:
                        found_line = l
                        break
                
                if found_line:
                    self.current_line = found_line
                    
                    # 更新画布（这会显示选中状态，线条会高亮显示为黄色）
                    self.update_plot()
                    
                    # 显示状态信息
                    point_count = len(found_line.get("points", []))
                    mode_text = "折线" if found_line.get("draw_mode") == "polyline" else "样条曲线"
                    self.status_bar.showMessage(
                        f"已选中线条 {line_id} | {point_count}个节点 | {mode_text} | 缩放{self.scale_factor:.1f}倍"
                    )
                else:
                    # 如果找不到线条，清除选中状态
                    self.current_line_id = -1
                    self.current_line = None
                    self.update_plot()
            else:
                # 如果没有选中的线条，清除选中状态
                if self.current_line_id != -1:
                    self.current_line_id = -1
                    self.current_line = None
                    self.update_plot()
            
            dialog.accept()
        
        button_box.accepted.connect(on_ok)
        button_box.rejected.connect(dialog.reject)
        
        bottom_layout.addWidget(button_box)
        layout.addLayout(bottom_layout)
        
        dialog.exec()
    
    def copy_selected_line(self):
        """复制选中的线条（支持绘制模式和非绘制模式）"""
        line = None
        if self.is_drawing and self.current_line:
            line = self.current_line
        elif self.is_moving_line and self.selected_line_for_move:
            line = self.selected_line_for_move
        elif self.current_line_id != -1:
            for l in self.lines:
                if l["id"] == self.current_line_id:
                    line = l
                    break
        
        if not line or len(line.get("points", [])) == 0:
            self.status_bar.showMessage("请先选中线条")
            return
        
        # 深拷贝线条数据
        self.copied_line = {
            "points": [[pt[0], pt[1]] for pt in line["points"]],
            "color": line.get("color", "#FF0000"),
            "draw_mode": line.get("draw_mode", "polyline")
        }
        
        mode_text = "折线" if line.get("draw_mode") == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}已复制 | 节点数: {len(self.copied_line['points'])} | 按Ctrl+V粘贴"
        )
    
    def paste_line_at_position(self):
        """在当前位置粘贴复制的线条（向右偏移避免重叠）"""
        if self.copied_line is None:
            self.status_bar.showMessage("没有可粘贴的线条")
            return
        
        # 获取当前图层
        current_layer = self.model.layer_manager.get_current_layer()
        if not current_layer:
            self.status_bar.showMessage("请先选择一个图层")
            return
        
        # 创建新线条
        new_line_id = self.line_id_counter
        self.line_id_counter += 1
        
        # 计算偏移量（向右偏移模型宽度的5%）
        if hasattr(self.model, 'extent'):
            xmin, xmax, zmin, zmax = self.model.extent
            offset_x = (xmax - xmin) * 0.05  # 向右偏移5%的模型宽度
        else:
            offset_x = 5.0  # 默认偏移5个单位
        
        # 创建新线条（向右偏移避免与原位置重叠）
        new_points = [[pt[0] + offset_x, pt[1]] for pt in self.copied_line["points"]]
        
        new_line = {
            "id": new_line_id,
            "points": new_points,
            "color": self.copied_line["color"],
            "draw_mode": self.copied_line["draw_mode"],
            "layer": current_layer  # 添加到当前图层
        }
        
        # 记录粘贴操作到历史（记录每个节点的添加）
        for idx, point in enumerate(new_points):
            self.op_history.record_add_point(new_line_id, point.copy(), idx)
        
        # 确保原来的current_line已经被保存到lines列表中
        # 如果current_line存在且不在lines中，先保存它
        if self.current_line and self.current_line_id != -1:
            # 检查current_line是否已经在lines中
            found = False
            for line in self.lines:
                if line.get("id") == self.current_line_id:
                    found = True
                    break
            # 如果不在，添加到lines中
            if not found:
                self.lines.append(self.current_line)
        
        # 添加到线条列表
        self.lines.append(new_line)
        
        # 记录添加线条操作到历史（用于撤销/重做）
        self.op_history.record_add_line(new_line)
        
        # 标记工程已修改
        self._mark_project_modified()
        
        # 不改变current_line和current_line_id，这样原来的线条会继续显示
        # 新粘贴的线条作为普通线条显示在lines列表中
        # 这样两个线条都会显示
        
        # 更新画布
        self.update_plot()
        
        mode_text = "折线" if self.copied_line["draw_mode"] == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}已粘贴 | 节点数: {len(new_points)} | Ctrl+Z可撤销"
        )
    
    def delete_selected_line(self):
        """删除选中的线条"""
        line = None
        line_id = None
        was_in_current_line = False  # 标记线条是否在current_line中
        
        if self.is_moving_line and self.selected_line_for_move:
            line = self.selected_line_for_move
            line_id = line["id"]
        elif self.current_line_id != -1:
            # 优先使用current_line（如果在绘制模式中）
            if self.current_line and self.current_line.get("id") == self.current_line_id:
                line = self.current_line
                was_in_current_line = True
                if CAD2DEditor.DEBUG_MODE:
                    print(f"删除线条：线条在current_line中 ID={line_id}, 点数={len(line.get('points', []))}")
            else:
                # 从lines列表中查找
                for l in self.lines:
                    if l["id"] == self.current_line_id:
                        line = l
                        if CAD2DEditor.DEBUG_MODE:
                            print(f"删除线条：线条在lines列表中 ID={line_id}, 点数={len(line.get('points', []))}")
                        break
            line_id = self.current_line_id
        
        if not line:
            if CAD2DEditor.DEBUG_MODE:
                print(f"删除线条：未找到要删除的线条")
            return
        
        # 记录删除操作（用于撤销）- 保存完整信息，包括是否在current_line中
        line_to_save = {
            "id": line["id"],
            "points": [pt.copy() if isinstance(pt, (list, np.ndarray)) else pt for pt in line.get("points", [])],
            "color": line.get("color", "#FF0000"),
            "draw_mode": line.get("draw_mode", "polyline"),
            "layer": line.get("layer"),
            "_was_in_current_line": was_in_current_line  # 标记是否在current_line中
        }
        self.op_history.record_delete_line(line_to_save)
        if CAD2DEditor.DEBUG_MODE:
            print(f"已记录删除线条操作 - 线条ID: {line_id}, 点数: {len(line_to_save['points'])}, 在current_line: {was_in_current_line}")
        
        # 从列表中删除
        self.lines = [l for l in self.lines if l["id"] != line_id]
        
        # 标记工程已修改
        self._mark_project_modified()
        
        # 清除选中状态
        if self.current_line_id == line_id:
            self.current_line_id = -1
            self.current_line = None
            # 如果正在绘制该线条，退出绘制模式
            if self.is_drawing:
                self.is_drawing = False
                if hasattr(self, 'draw_btn'):
                    self.draw_btn.setChecked(False)
        if self.selected_line_for_move == line:
            self.selected_line_for_move = None
        
        # 更新画布
        self.update_plot()
        self.status_bar.showMessage(f"已删除线条 {line_id}")

    def save_current_line_to_lines(self):
        """保存当前正在绘制的线条到lines列表，转为非编辑状态"""
        if self.current_line and len(self.current_line.get("points", [])) > 0:
            # 确保current_line有layer字段
            if "layer" not in self.current_line:
                self.current_line["layer"] = self.model.layer_manager.get_current_layer()
            
            # 检查current_line是否已经在lines中
            line_already_exists = any(line.get("id") == self.current_line.get("id") for line in self.lines)
            
            if not line_already_exists:
                # 深拷贝current_line，确保所有字段都正确
                line_copy = {
                    "id": self.current_line["id"],
                    "points": self.current_line["points"].copy(),
                    "color": self.current_line["color"],
                    "draw_mode": self.current_line["draw_mode"],
                    "layer": self.current_line.get("layer")
                }
                self.lines.append(line_copy)
                # 记录添加线条操作到历史（用于撤销/重做）
                self.op_history.record_add_line(line_copy)
                # 标记工程已修改
                self._mark_project_modified()
            else:
                # 如果已经在lines中，更新它（不记录历史，因为这是更新操作）
                for i, line in enumerate(self.lines):
                    if line.get("id") == self.current_line.get("id"):
                        # 深拷贝更新
                        self.lines[i] = {
                            "id": self.current_line["id"],
                            "points": self.current_line["points"].copy(),
                            "color": self.current_line["color"],
                            "draw_mode": self.current_line["draw_mode"],
                            "layer": self.current_line.get("layer")
                        }
                        # 标记工程已修改
                        self._mark_project_modified()
                        break
            
            # 清空current_line和current_line_id，转为非编辑状态
            # 但线条已经在lines中，会继续显示
            saved_line_id = self.current_line.get("id")
            self.current_line = None
            self.current_line_id = -1
            self.selected_point_idx = -1
            
            return saved_line_id
        return None
    
    def exit_draw_mode(self):
        """退出绘制模式并同时退出编辑模式，确保节点隐藏"""
        if self.is_drawing:
            # 保存当前正在绘制的线条到lines列表
            self.save_current_line_to_lines()
            
            self.is_drawing = False
            self.draw_btn.setChecked(False)
        if self.is_editing:
            self.is_editing = False
            self.edit_btn.setChecked(False)
        # 退出绘制状态时清除当前线条，确保下次开始绘制时创建新线条
        self.current_line = None
        self.current_line_id = -1
        self.selected_point_idx = -1
        # 清除整体移动模式下的选中状态（但不退出整体移动模式本身，因为可能用户只是想退出绘制模式）
        self._clear_selected_line_for_move()
        # 退出绘制模式时，清除图像图层的拖动/缩放操作状态，但不改变选中状态
        # 如果之前选中的图像图层不是排第一位的，则清除选中状态
        self.is_dragging_image = False
        self.is_resizing_image = False
        self.image_drag_start_pos = None
        self.image_resize_corner = None
        self.image_original_params = None
        # 验证选中的图像图层是否仍然是排第一位的
        if self.selected_image_layer:
            topmost_image_layer = self._get_topmost_image_layer()
            if self.selected_image_layer != topmost_image_layer:
                # 如果选中的图层不是排第一位的，清除选中状态
                self.selected_image_layer = None
        self.update_plot()
        mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"编辑状态已退出 | 节点已隐藏 | 缩放{self.scale_factor:.1f}倍 | 点击线可重新激活绘制"
        )

    def on_key_press(self, event):
        """键盘事件：Delete删除选中线条或节点/ESC退出当前选中或操作状态"""
        # 重要：对于Ctrl+组合键（Ctrl+C, Ctrl+Y, Ctrl+Z, Ctrl+V等），直接返回
        # 让Qt的QShortcut系统处理，避免matplotlib拦截这些快捷键
        if hasattr(event, 'key'):
            # 检查是否是Ctrl+组合键
            # matplotlib的key_press_event中，Ctrl键组合可能以不同方式表示
            key_str = str(event.key).lower() if event.key else ""
            
            # 检查是否按下了Ctrl键（通过检查event对象是否有相关属性）
            # matplotlib中，Ctrl+组合键的处理方式：
            # 1. 可能是 'ctrl+c' 这样的字符串
            # 2. 可能是控制字符（如 \x03 对应 Ctrl+C）
            # 3. 可能通过其他属性判断
            
            # 检查常见的Ctrl组合键标识
            ctrl_key_patterns = [
                'ctrl+c', 'ctrl+y', 'ctrl+z', 'ctrl+v',
                'control+c', 'control+y', 'control+z', 'control+v',
                '\x03',  # Ctrl+C 的控制字符
                '\x19',  # Ctrl+Y 的控制字符
                '\x1a',  # Ctrl+Z 的控制字符
                '\x16',  # Ctrl+V 的控制字符
            ]
            
            # 如果匹配任何Ctrl组合键模式，直接返回，让Qt处理
            if any(pattern in key_str for pattern in ctrl_key_patterns):
                # 不处理，让事件继续传递给Qt的QShortcut系统
                return
            
            # 额外检查：如果事件名包含'ctrl'或'control'，也直接返回
            if 'ctrl' in key_str or 'control' in key_str:
                return
        
        if event.key == 'escape':
            # ESC键：退出任何当前选中或操作状态
            
            # 1. 退出整体移动模式
            if (hasattr(self, 'move_line_btn') and self.move_line_btn.isChecked()) or self.is_moving_line:
                self.move_line_btn.setChecked(False)
                self.is_moving_line = False
                self._clear_selected_line_for_move()
                self.update_plot()
                return
            
            # 1.5. 退出标注线绘制模式
            if self.is_drawing_annotation_line:
                # 确保当前标注线已保存
                if self.current_annotation_line and len(self.current_annotation_line.get("points", [])) > 0:
                    # 检查是否已经在列表中
                    if not any(line.get("id") == self.current_annotation_line.get("id") for line in self.annotation_lines):
                        self.annotation_lines.append(self.current_annotation_line.copy())
                
                self.is_drawing_annotation_line = False
                self.current_annotation_line = None
                self.update_plot()
                return
            
            # 2. 退出绘制/编辑模式
            if self.is_drawing or self.is_editing:
                self.exit_draw_mode()
                return
            
            # 3. 清除节点选中状态
            if self.selected_point_idx != -1:
                self.selected_point_idx = -1
                self.update_plot()
                return
            
            # 4. 清除线条选中状态
            if self.current_line_id != -1:
                self.current_line_id = -1
                self.current_line = None
                self.update_plot()
                return
            
            # 5. 清除图像图层选中状态
            if self.selected_image_layer:
                self.selected_image_layer = None
                self.update_plot()
                self.status_bar.showMessage("已清除图像图层选中状态")
                return
            
            # 6. 清除拖拽状态
            if self.is_dragging_point or self.is_dragging_line or self.is_dragging_annotation:
                self.is_dragging_point = False
                self.is_dragging_line = False
                self.is_dragging_annotation = False
                self.is_dragging_annotation_text = False
                self.update_plot()
                return
            
            # 7. 退出块体标注编辑模式
            if self.is_block_annotating:
                if hasattr(self, 'block_annotation_btn'):
                    self.block_annotation_btn.setChecked(False)
                self.is_block_annotating = False
                self.update_plot()
                return
        elif event.key == 'delete':
            # Delete键：当线条处于选中状态时，清空该线条的所有节点（删除整个线条）
            line = None
            line_id = None
            
            # 1. 优先检查整体移动模式下选中的线条
            if self.is_moving_line and self.selected_line_for_move:
                line = self.selected_line_for_move
                line_id = line["id"]
            # 2. 检查当前选中的线条（通过地层线列表选中）
            elif self.current_line_id != -1:
                line_id = self.current_line_id
                # 先检查当前正在编辑的线条
                if self.current_line and self.current_line.get("id") == self.current_line_id:
                    line = self.current_line
                else:
                    # 从线条列表中查找
                    for l in self.lines:
                        if l["id"] == self.current_line_id:
                            line = l
                            break
            
            # 如果找到选中的线条，则删除它（清空所有节点）
            if line:
                # 记录删除操作（用于撤销/重做）
                self.op_history.record_delete_line(line)
                
                # 从线条列表中删除该线条（清空所有节点，即删除整个线条）
                self.lines = [l for l in self.lines if l["id"] != line["id"]]
                
                # 清除所有相关的选中状态
                if self.current_line_id == line["id"]:
                    self.current_line_id = -1
                    self.current_line = None
                    # 如果正在绘制该线条，退出绘制模式
                    if self.is_drawing:
                        self.is_drawing = False
                        if hasattr(self, 'draw_btn'):
                            self.draw_btn.setChecked(False)
                
                if self.selected_line_for_move == line:
                    self.selected_line_for_move = None
                
                # 清除节点选中状态
                self.selected_point_idx = -1
                
                # 更新画布显示
                self.update_plot()
                self.status_bar.showMessage("线条已清空")

    def zoom_canvas(self, direction):
        """按钮控制缩放（+1放大，-1缩小）"""
        xlim = self.ax.get_xlim()
        ylim = self.ax.get_ylim()
        center_x = (xlim[0] + xlim[1]) / 2
        center_y = (ylim[0] + ylim[1]) / 2
        
        if direction > 0:
            new_scale = self.scale_factor + self.scale_step
        else:
            new_scale = self.scale_factor - self.scale_step
        
        new_scale = max(self.min_scale, min(self.max_scale, new_scale))
        if new_scale == self.scale_factor:
            QMessageBox.information(self, "提示", f"已达到{'最大' if direction>0 else '最小'}缩放比例！")
            return
        
        scale_ratio = new_scale / self.scale_factor
        x_range = (xlim[1] - xlim[0]) * scale_ratio
        y_range = (ylim[1] - ylim[0]) * scale_ratio
        new_xlim = (center_x - x_range/2, center_x + x_range/2)
        new_ylim = (center_y - y_range/2, center_y + y_range/2)
        
        xmin_model, xmax_model, zmin_model, zmax_model = self.model.extent
        new_xlim = (min(new_xlim[0], xmin_model), max(new_xlim[1], xmax_model))
        new_ylim = (min(new_ylim[0], zmin_model), max(new_ylim[1], zmax_model))
        
        self.scale_factor = new_scale
        self.ax.set_xlim(new_xlim)
        self.ax.set_ylim(new_ylim)
        
        self.canvas.draw()
        self.status_bar.showMessage(
            f"画布缩放至 {self.scale_factor:.1f}倍 | 按钮/滚轮继续缩放 | 右键平移"
        )

    def on_color_picker_clicked(self):
        """处理颜色选择器点击事件"""
        color = QColorDialog.getColor(QColor(self.current_color), self, "选择线条颜色")
        if color.isValid():
            self.current_color = color.name()
            self.color_picker.setStyleSheet(f"background-color: {self.current_color}")
            # 如果当前正在绘制线条，更新线条颜色
            if self.current_line:
                self.current_line["color"] = self.current_color
                self.update_plot()
            self.status_bar.showMessage(f"已选择颜色: {self.current_color}")
    
    def reset_canvas_view(self):
        """重置画布视图（1:1缩放+原始范围）"""
        self.scale_factor = 1.0
        xmin, xmax, zmin, zmax = self.model.extent
        self.ax.set_xlim(xmin, xmax)
        self.ax.set_ylim(zmin, zmax)
        self.canvas.draw()
        self.status_bar.showMessage(
            "画布已重置为原始视图 | 滚轮缩放 | 右键平移 | Ctrl+Z撤销"
        )

    def find_closest_point(self, x, z):
        """查找鼠标附近的节点（像素级判断），遍历所有图层"""
        mouse_pix = self.ax.transData.transform((x, z))
        
        closest_point_idx = -1
        closest_layer = None
        min_dist = float('inf')
        
        # 计算节点的视觉外框半径（像素）
        # 节点大小s=40，在matplotlib中s是点的面积，单位是点^2（1点=1/72英寸）
        # 转换为像素半径：sqrt(40) / 2 * (DPI/72)，假设默认DPI=100
        node_radius_pix = np.sqrt(40) / 2 * (100 / 72)  # 约4.8像素
        
        # 基于节点外框的检测阈值：基础阈值+节点半径，确保外框接触时触发检测
        base_pixel_threshold = 10.0  # 基础像素阈值
        node_threshold = base_pixel_threshold + node_radius_pix * self.scale_factor
        
        # 调整阈值范围
        node_threshold = max(15.0, min(node_threshold, 100.0))
        
        # 1. 检查当前线条的节点（如果处于绘制模式）
        if self.is_drawing and self.current_line and "points" in self.current_line:
            line_points = self.current_line["points"]
            if len(line_points) > 0:
                line_points = np.array(line_points)
                line_points_pix = self.ax.transData.transform(line_points)
                
                # 确保是二维数组，只有一个点时需要特殊处理
                if len(line_points_pix.shape) == 1:
                    line_points_pix = line_points_pix.reshape(1, 2)
                    
                line_distances = np.sqrt((line_points_pix[:,0]-mouse_pix[0])**2 + (line_points_pix[:,1]-mouse_pix[1])**2)
                
                if len(line_distances) > 0:
                    line_min_dist_idx = np.argmin(line_distances)
                    if line_distances[line_min_dist_idx] < min_dist:
                        min_dist = line_distances[line_min_dist_idx]
                        closest_point_idx = line_min_dist_idx
                        closest_layer = self.current_line.get("layer")
        
        # 2. 检查所有图层的节点
        for layer in self.model.layer_manager.layers:
            if len(layer.points) == 0:
                continue
            
            points = np.array(layer.points)
            points_pix = self.ax.transData.transform(points)
            distances = np.sqrt((points_pix[:,0]-mouse_pix[0])**2 + (points_pix[:,1]-mouse_pix[1])**2)
            
            layer_min_dist_idx = np.argmin(distances)
            if distances[layer_min_dist_idx] < min_dist:
                min_dist = distances[layer_min_dist_idx]
                closest_point_idx = layer_min_dist_idx
                closest_layer = layer
        
        if closest_point_idx != -1 and closest_layer and min_dist < node_threshold:
            self.model.layer_manager.set_current_layer(closest_layer.layer_id)
            return closest_point_idx
        return -1
    
    def find_closest_line(self, x, z):
        """查找鼠标附近的线条（像素级判断）"""
        mouse_pix = self.ax.transData.transform((x, z))
        
        # 为B样条曲线设置更高的基础像素阈值，提高其识别灵敏度
        base_pixel_threshold = 7.0  # 基础阈值保持不变
        b_spline_threshold = 15.0  # 进一步提高B样条曲线的基础阈值，与is_point_on_line保持一致
        
        closest_line = None
        min_dist = float('inf')
        
        # 遍历所有已绘制的线条（从self.lines列表中查找）
        current_layer = self.model.layer_manager.get_current_layer()
        for line in self.lines:
            points = np.array(line["points"])
            if len(points) < 2:
                continue
                
            # 检查线条是否在当前图层（优先处理当前图层的线条）
            # 注意：如果线条没有图层信息，也应该能被选中（兼容从工程加载的线条）
            is_current_layer = False
            if current_layer and line.get("layer") and hasattr(line["layer"], 'layer_id'):
                is_current_layer = (line["layer"].layer_id == current_layer.layer_id)
            elif not line.get("layer"):
                # 如果线条没有图层信息，也允许被选中（可能是从工程加载的线条）
                is_current_layer = True
            
            # 根据线条类型选择不同的阈值
            line_threshold = b_spline_threshold if line["draw_mode"] == "b-spline" else base_pixel_threshold
            # 计算该线条的实际像素阈值（随缩放因子调整）
            if self.scale_factor >= 1.0:
                pixel_threshold = line_threshold * (1.0 + 1.0 * (self.scale_factor - 1.0))
            else:
                pixel_threshold = line_threshold * (0.8 + 0.2 * self.scale_factor)
            # 限制阈值范围，确保B样条曲线更容易被检测到
            pixel_threshold = max(5.0, min(pixel_threshold, 50.0))
            
            points_pix = self.ax.transData.transform(points)
            
            # 对于B样条曲线，使用更密集的采样点来检测线条
            if line["draw_mode"] == "b-spline":
                # 对于B样条曲线，使用实际生成的曲线进行采样
                
                # 生成实际的B样条曲线采样点（500个点，确保精度）
                points_array = np.array(line["points"])
                x_new, z_new = b_spline(points_array, num_samples=500, closed=False)
                bspline_points = np.column_stack((x_new, z_new))
                
                # 将采样点转换为像素坐标
                bspline_points_pix = self.ax.transData.transform(bspline_points)
                
                # 计算鼠标到所有采样点的最小距离
                for point in bspline_points_pix:
                    dist = np.sqrt((point[0] - mouse_pix[0])**2 + (point[1] - mouse_pix[1])**2)
                    
                    # 如果是当前图层的线条，只要距离更近就更新
                    # 如果不是当前图层的线条，只有当距离明显更近时才更新（比当前最近距离小20%以上）
                    if is_current_layer and dist < min_dist:
                        min_dist = dist
                        closest_line = line
                    elif not is_current_layer and dist < min_dist * 0.8:
                        min_dist = dist
                        closest_line = line
            else:
                # 折线的检测逻辑保持不变
                for i in range(len(points_pix) - 1):
                    p1 = points_pix[i]
                    p2 = points_pix[i+1]
                    
                    dx = p2[0] - p1[0]
                    dz = p2[1] - p1[1]
                    t = ((mouse_pix[0] - p1[0]) * dx + (mouse_pix[1] - p1[1]) * dz) / (dx**2 + dz**2)
                    t = max(0, min(1, t))
                    
                    closest_pix = [p1[0] + t * dx, p1[1] + t * dz]
                    dist = np.sqrt((closest_pix[0] - mouse_pix[0])**2 + (closest_pix[1] - mouse_pix[1])**2)
                    
                    # 如果是当前图层的线条，只要距离更近就更新
                    # 如果不是当前图层的线条，只有当距离明显更近时才更新（比当前最近距离小20%以上）
                    if is_current_layer and dist < min_dist:
                        min_dist = dist
                        closest_line = line
                    elif not is_current_layer and dist < min_dist * 0.8:
                        min_dist = dist
                        closest_line = line
        
        if closest_line:
            # 使用与检测时相同的阈值计算逻辑
            final_threshold = b_spline_threshold if closest_line["draw_mode"] == "b-spline" else base_pixel_threshold
            if self.scale_factor >= 1.0:
                final_threshold = final_threshold * (1.0 + 1.0 * (self.scale_factor - 1.0))
            else:
                final_threshold = final_threshold * (0.8 + 0.2 * self.scale_factor)
            final_threshold = max(5.0, min(final_threshold, 50.0))
            
            if min_dist < final_threshold:
                return closest_line
        
        return None

    def snap_point(self, x, z):
        """吸附功能（基于屏幕像素，随缩放因子调整）"""
        xmin, xmax, zmin, zmax = self.model.extent
        
        mouse_pix = self.ax.transData.transform((x, z))
        
        # 计算节点的视觉外框半径（像素）
        # 节点大小s=40，在matplotlib中s是点的面积，单位是点^2（1点=1/72英寸）
        # 转换为像素半径：sqrt(40) / 2 * (DPI/72)，假设默认DPI=100
        node_radius_pix = np.sqrt(40) / 2 * (100 / 72)  # 约4.8像素
        
        # 基于节点外框的吸附阈值：基础阈值+节点半径，确保外框接触时触发吸附
        base_pixel_threshold = 10.0  # 基础像素阈值
        pixel_snap_threshold = base_pixel_threshold + node_radius_pix * self.scale_factor
        
        # 调整阈值范围，确保吸附功能在各种缩放级别下都能正常工作
        pixel_snap_threshold = max(15.0, min(pixel_snap_threshold, 100.0))
        
        # 边界吸附
        boundary_points = np.array([[xmin, zmin], [xmin, zmax], [xmax, zmax], [xmax, zmin]])
        boundary_pix = self.ax.transData.transform(boundary_points)
        
        left_pix = boundary_pix[0][0]
        if abs(mouse_pix[0] - left_pix) < pixel_snap_threshold:
            x = xmin
        right_pix = boundary_pix[2][0]
        if abs(mouse_pix[0] - right_pix) < pixel_snap_threshold:
            x = xmax
        bottom_pix = boundary_pix[0][1]
        if abs(mouse_pix[1] - bottom_pix) < pixel_snap_threshold:
            z = zmin
        top_pix = boundary_pix[1][1]
        if abs(mouse_pix[1] - top_pix) < pixel_snap_threshold:
            z = zmax

        # 节点吸附 - 优先级高于线条吸附
        closest_point = None
        min_pixel_dist = pixel_snap_threshold
        
        # 1. 检查当前线条中的节点（排除正在拖拽的节点）
        if self.current_line and len(self.current_line.get("points", [])) > 0:
            current_line_points = np.array(self.current_line["points"])
            # 排除正在拖拽的节点
            if self.is_dragging_point and 0 <= self.selected_point_idx < len(current_line_points):
                # 创建排除当前节点的数组
                mask = np.ones(len(current_line_points), dtype=bool)
                mask[self.selected_point_idx] = False
                check_points = current_line_points[mask]
            else:
                check_points = current_line_points
            
            if len(check_points) > 0:
                check_points_pix = self.ax.transData.transform(check_points)
                pixel_distances = np.sqrt((check_points_pix[:,0]-mouse_pix[0])**2 + (check_points_pix[:,1]-mouse_pix[1])**2)
                min_dist_idx = np.argmin(pixel_distances)
                if pixel_distances[min_dist_idx] < min_pixel_dist:
                    min_pixel_dist = pixel_distances[min_dist_idx]
                    closest_point = check_points[min_dist_idx]
        
        # 2. 检查所有线条中的节点（从self.lines列表）
        for line in self.lines:
            if line == self.current_line:
                continue  # 已经检查过当前线条
            if len(line.get("points", [])) == 0:
                continue
            line_points = np.array(line["points"])
            points_pix = self.ax.transData.transform(line_points)
            pixel_distances = np.sqrt((points_pix[:,0]-mouse_pix[0])**2 + (points_pix[:,1]-mouse_pix[1])**2)
            min_dist_idx = np.argmin(pixel_distances)
            if pixel_distances[min_dist_idx] < min_pixel_dist:
                min_pixel_dist = pixel_distances[min_dist_idx]
                closest_point = line_points[min_dist_idx]
        
        # 3. 检查图层管理器中的节点（保留原有逻辑）
        for layer in self.model.layer_manager.layers:
            if len(layer.points) == 0:
                continue
            layer_points = np.array(layer.points)
            points_pix = self.ax.transData.transform(layer_points)
            pixel_distances = np.sqrt((points_pix[:,0]-mouse_pix[0])**2 + (points_pix[:,1]-mouse_pix[1])**2)
            min_dist_idx = np.argmin(pixel_distances)
            if pixel_distances[min_dist_idx] < min_pixel_dist:
                min_pixel_dist = pixel_distances[min_dist_idx]
                closest_point = layer_points[min_dist_idx]

        if closest_point is not None:
            # 吸附到节点后，坐标与节点完全一致
            x, z = closest_point
            return x, z, -1, None

        # 线条吸附 - 使用像素距离计算，确保缩放时准确
        # 优先吸附到线条的端点，确保坐标完全重叠
        closest_point_on_line = None
        min_pixel_dist_to_line = pixel_snap_threshold
        snapped_segment_layer = None
        snapped_segment_idx = -1
        
        # 1. 检查self.lines列表中的所有线条（包括当前线条）
        for line in self.lines:
            if len(line.get("points", [])) < 2:
                continue
            line_points = np.array(line["points"])
            points_pix = self.ax.transData.transform(line_points)
            draw_mode = line.get("draw_mode", "polyline")
            
            # 首先检查线条的所有端点，优先吸附到端点
            for i in range(len(line_points)):
                point_pix = points_pix[i]
                pixel_dist = np.sqrt((point_pix[0] - mouse_pix[0])**2 + (point_pix[1] - mouse_pix[1])**2)
                
                if pixel_dist < min_pixel_dist_to_line:
                    min_pixel_dist_to_line = pixel_dist
                    # 直接吸附到端点，确保坐标完全重叠
                    closest_point_on_line = line_points[i]
                    snapped_segment_idx = i-1 if i > 0 else 0
                    snapped_segment_layer = line.get("layer")
            
            # 如果已经吸附到端点，跳过中间点检测
            if closest_point_on_line is not None:
                continue
            
            # 根据线条的绘制模式进行吸附
            if draw_mode == 'b-spline' and len(line_points) >= 2:
                # 对于B样条曲线，使用实际生成的曲线进行采样
                
                # 生成实际的B样条曲线采样点（500个点，确保精度）
                x_new, z_new = b_spline(line_points, num_samples=500, closed=False)
                bspline_points = np.column_stack((x_new, z_new))
                
                # 转换为像素坐标
                bspline_points_pix = self.ax.transData.transform(bspline_points)
                
                # 计算鼠标到所有采样点的最小距离
                for i, point_pix in enumerate(bspline_points_pix):
                    pixel_dist = np.sqrt((point_pix[0] - mouse_pix[0])**2 + (point_pix[1] - mouse_pix[1])**2)
                    
                    if pixel_dist < min_pixel_dist_to_line:
                        min_pixel_dist_to_line = pixel_dist
                        # 将像素坐标转换回数据坐标
                        closest_point_on_line = bspline_points[i]
                        snapped_segment_idx = 0  # B样条曲线作为整体处理
                        snapped_segment_layer = line.get("layer")
            else:
                # 折线的吸附逻辑
                for i in range(len(line_points) - 1):
                    # 将线段转换为像素坐标进行计算
                    p1_pix = points_pix[i]
                    p2_pix = points_pix[i+1]
                    
                    dx = p2_pix[0] - p1_pix[0]
                    dz = p2_pix[1] - p1_pix[1]
                    t = ((mouse_pix[0] - p1_pix[0]) * dx + (mouse_pix[1] - p1_pix[1]) * dz) / (dx*dx + dz*dz)
                    t = max(0, min(1, t))
                    
                    closest_pix_x = p1_pix[0] + t * dx
                    closest_pix_z = p1_pix[1] + t * dz
                    
                    pixel_dist = np.sqrt((closest_pix_x - mouse_pix[0])**2 + (closest_pix_z - mouse_pix[1])**2)
                    
                    if pixel_dist < min_pixel_dist_to_line:
                        min_pixel_dist_to_line = pixel_dist
                        # 将像素坐标转换回数据坐标
                        closest_point_on_line = self.ax.transData.inverted().transform((closest_pix_x, closest_pix_z))
                        snapped_segment_idx = i
                        snapped_segment_layer = line.get("layer")
        
        # 2. 检查图层管理器中的线条（保留原有逻辑）
        for layer in self.model.layer_manager.layers:
            if len(layer.points) < 2:
                continue
                
            layer_points = np.array(layer.points)
            points_pix = self.ax.transData.transform(layer_points)
            
            # 首先检查线条的所有端点，优先吸附到端点
            for i in range(len(layer_points)):
                point_pix = points_pix[i]
                pixel_dist = np.sqrt((point_pix[0] - mouse_pix[0])**2 + (point_pix[1] - mouse_pix[1])**2)
                
                if pixel_dist < min_pixel_dist_to_line:
                    min_pixel_dist_to_line = pixel_dist
                    # 直接吸附到端点，确保坐标完全重叠
                    closest_point_on_line = layer_points[i]
                    snapped_segment_idx = i-1 if i > 0 else 0
                    snapped_segment_layer = layer
            
            # 如果已经吸附到端点，跳过中间点检测
            if closest_point_on_line is not None:
                continue
                
            # 获取当前图层的绘制模式（折线或B样条曲线）
            draw_mode = getattr(layer, 'draw_mode', 'polyline')
            
            if draw_mode == 'b-spline' and len(layer_points) >= 2:
                # 对于B样条曲线，使用实际生成的曲线进行采样
                
                # 生成实际的B样条曲线采样点（500个点，确保精度）
                x_new, z_new = b_spline(layer_points, num_samples=500, closed=False)
                bspline_points = np.column_stack((x_new, z_new))
                
                # 转换为像素坐标
                bspline_points_pix = self.ax.transData.transform(bspline_points)
                
                # 计算鼠标到所有采样点的最小距离
                for i, point_pix in enumerate(bspline_points_pix):
                    pixel_dist = np.sqrt((point_pix[0] - mouse_pix[0])**2 + (point_pix[1] - mouse_pix[1])**2)
                    
                    if pixel_dist < min_pixel_dist_to_line:
                        min_pixel_dist_to_line = pixel_dist
                        # 将像素坐标转换回数据坐标
                        closest_point_on_line = bspline_points[i]
                        snapped_segment_idx = 0  # B样条曲线作为整体处理
                        snapped_segment_layer = layer
            else:
                # 折线的吸附逻辑
                for i in range(len(layer_points) - 1):
                    # 将线段转换为像素坐标进行计算
                    p1_pix = points_pix[i]
                    p2_pix = points_pix[i+1]
                    
                    dx = p2_pix[0] - p1_pix[0]
                    dz = p2_pix[1] - p1_pix[1]
                    t = ((mouse_pix[0] - p1_pix[0]) * dx + (mouse_pix[1] - p1_pix[1]) * dz) / (dx*dx + dz*dz)
                    t = max(0, min(1, t))
                    
                    closest_pix_x = p1_pix[0] + t * dx
                    closest_pix_z = p1_pix[1] + t * dz
                    
                    pixel_dist = np.sqrt((closest_pix_x - mouse_pix[0])**2 + (closest_pix_z - mouse_pix[1])**2)
                    
                    if pixel_dist < min_pixel_dist_to_line:
                        min_pixel_dist_to_line = pixel_dist
                        # 将像素坐标转换回数据坐标
                        closest_point_on_line = self.ax.transData.inverted().transform((closest_pix_x, closest_pix_z))
                        snapped_segment_idx = i
                        snapped_segment_layer = layer

        if closest_point_on_line is not None:
            x, z = closest_point_on_line
            return x, z, snapped_segment_idx, snapped_segment_layer

        return x, z, -1, None

    # ========== 核心功能方法 ==========
    def set_draw_mode(self, mode):
        """设置绘制模式"""
        self.draw_mode = mode
        current_layer = self.model.layer_manager.get_current_layer()
        current_layer_name = current_layer.name if current_layer else "无"
        
        # 同步更新当前图层的draw_mode（仅影响新线条的默认模式）
        if current_layer:
            current_layer.draw_mode = mode
            # 注意：不在这里设置layer.line_draw_mode，因为这是线条的属性，不是图层的属性
        
        # 如果当前处于绘制状态，退出绘制模式
        if self.is_drawing:
            self.exit_draw_mode()
        
        # 切换模式时清除当前线条，确保开始新的绘制
        self.current_line = None
        self.current_line_id = -1
        
        self.status_bar.showMessage(
            f"就绪 | 当前图层: {current_layer_name} | 绘制模式: {'折线' if mode=='polyline' else 'B-Spline曲线'} | 缩放{self.scale_factor:.1f}倍 | Ctrl+Z撤销"
        )

    def init_shortcuts(self):
        """初始化快捷键"""
        # 创建全局快捷键（使用ApplicationShortcut上下文）
        # 这样无论画布是否有焦点，快捷键都能正常工作
        # 这些快捷键与主窗口工具栏的快捷键共享，但它们会直接调用编辑器的方法
        
        # 撤销快捷键 - 使用ApplicationShortcut，确保画布有焦点时也能工作
        undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        undo_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        undo_shortcut.activated.connect(lambda: self.undo())
        
        # 重做快捷键
        redo_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        redo_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        redo_shortcut.activated.connect(lambda: self.redo())
        
        # 复制快捷键
        copy_shortcut = QShortcut(QKeySequence("Ctrl+C"), self)
        copy_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        copy_shortcut.activated.connect(self.copy_selected_line)
        
        # 粘贴快捷键
        paste_shortcut = QShortcut(QKeySequence("Ctrl+V"), self)
        paste_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        paste_shortcut.activated.connect(self.paste_line_at_position)
        
        # 重置视图快捷键
        reset_shortcut = QShortcut(QKeySequence("Ctrl+R"), self)
        reset_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        reset_shortcut.activated.connect(self.reset_canvas_view)
        
        # 缩放快捷键
        zoom_in_shortcut = QShortcut(QKeySequence("Ctrl++"), self)
        zoom_in_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        zoom_in_shortcut.activated.connect(lambda: self.zoom_canvas(1))
        
        zoom_out_shortcut = QShortcut(QKeySequence("Ctrl+-"), self)
        zoom_out_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        zoom_out_shortcut.activated.connect(lambda: self.zoom_canvas(-1))

    def init_post_load(self):
        """初始化视图"""
        if not hasattr(self.model, 'extent'):
            self.model.x_range = [0.0, 100.0]
            self.model.z_range = [0.0, 100.0]
            self.model.extent = [0.0, 100.0, 0.0, 100.0]
        self.reset_canvas_view()
        self.update_plot()
        # 使用模型的实际范围更新状态栏
        xmin, xmax, zmin, zmax = self.model.extent
        self.status_bar.showMessage(f"就绪 | 模型范围: X[{xmin:.0f},{xmax:.0f}] Z[{zmin:.0f},{zmax:.0f}] m")

    def undo(self):
        """撤销上一步操作"""
        can_undo = self.op_history.can_undo()
        
        if can_undo:
            if CAD2DEditor.DEBUG_MODE:
                history_len = len(self.op_history.history) if hasattr(self.op_history, 'history') else 0
                print(f"undo()被调用 - 历史记录长度: {history_len}")
            success = self.op_history.undo(self)
            if success:
                self.update_plot()
                self.status_bar.showMessage("已撤销")
                # 标记工程已修改（因为撤销也是修改）
                self._mark_project_modified()
            else:
                if CAD2DEditor.DEBUG_MODE:
                    print(f"撤销操作失败")
                self.status_bar.showMessage("撤销失败")
        else:
            if CAD2DEditor.DEBUG_MODE:
                print(f"不能撤销，历史记录为空")
            self.status_bar.showMessage("没有可撤销的操作")

    def redo(self):
        """重做上一步操作"""
        # 添加调试信息
        can_redo = self.op_history.can_redo()
        redo_len = len(self.op_history.redo_stack) if hasattr(self.op_history, 'redo_stack') else 0
        
        if can_redo:
            success = self.op_history.redo(self)
            if success:
                self.update_plot()
                self.status_bar.showMessage("已重做")
                # 标记工程已修改（因为重做也是修改）
                self._mark_project_modified()
            else:
                self.status_bar.showMessage("重做失败")
        else:
            self.status_bar.showMessage("没有可重做的操作")

    def update_model(self, model):
        """更新模型数据并同步到编辑器视图"""
        self.model = model
        # 更新MeshManager的模型引用
        if self.mesh_manager:
            self.mesh_manager.model = model
        # 从模型中获取图层数据并更新
        if self.model and hasattr(self.model, 'layer_manager'):
            self.layer_manager = self.model.layer_manager
        # 更新模型范围
        if self.model and hasattr(self.model, 'extent'):
            xmin, xmax, zmin, zmax = self.model.extent
            # 更新UI范围控件
            if hasattr(self, 'xmin_spin'):
                self.xmin_spin.setValue(xmin)
                self.xmax_spin.setValue(xmax)
                self.zmin_spin.setValue(zmin)
                self.zmax_spin.setValue(zmax)
            # 更新画布视图（确保ax和canvas已初始化）
            if hasattr(self, 'ax') and self.ax is not None:
                self.ax.set_xlim(xmin, xmax)
                self.ax.set_ylim(zmin, zmax)
                # 刷新画布以应用新的范围
                if hasattr(self, 'canvas') and self.canvas is not None:
                    self.canvas.draw()
        # 更新画布（确保ax和canvas已初始化）
        if hasattr(self, 'ax') and self.ax is not None:
            self.update_plot()

    def set_extent_locked(self, locked):
        """设置模型范围锁定状态"""
        self.extent_locked = locked
        # 模型范围已移至菜单栏"文件"->"模型属性"中显示

    def toggle_edit_mode(self):
        """切换线属性编辑模式"""
        # 如果进入编辑模式，取消块体标注编辑按钮的选中状态
        if self.is_block_annotating:
            self.block_annotation_btn.setChecked(False)
            self.is_block_annotating = False
        # 如果进入编辑模式，退出整体移动模式并清除选中状态
        if self.is_moving_line:
            self.move_line_btn.setChecked(False)
            self.is_moving_line = False
            self._clear_selected_line_for_move()
        
        self.is_editing = self.edit_btn.isChecked()
        
        if self.is_editing:
            # 检查是否有线条处于绘制状态
            if self.is_drawing and self.current_line and len(self.current_line.get("points", [])) > 0:
                # 如果有线条处于绘制状态，弹出坐标编辑窗口
                points = self.current_line["points"]
                dialog = PointEditDialog(points, parent=self)
                if dialog.exec():
                    # 用户点击了确定，更新线条的节点坐标
                    modified_points = dialog.get_modified_points()
                    if len(modified_points) == len(points):
                        # 记录修改前的坐标用于撤销
                        old_points = [pt.copy() for pt in points]
                        # 更新坐标
                        self.current_line["points"] = modified_points
                        # 更新画布
                        self.update_plot()
                        self.status_bar.showMessage(
                            f"节点坐标已更新 | 线条ID: {self.current_line_id} | 节点数: {len(modified_points)}"
                        )
                    else:
                        QMessageBox.warning(self, "警告", "节点数量不匹配，无法更新坐标")
                else:
                    # 用户取消了编辑，恢复按钮状态
                    self.edit_btn.setChecked(False)
                    self.is_editing = False
            else:
                # 没有线条处于绘制状态，提示选择需要查看的线条
                QMessageBox.information(
                    self, 
                    "提示", 
                    "当前没有线条处于绘制状态。\n请先选择需要查看的线条，或进入绘制模式后再点击\"线属性\"。"
                )
                # 恢复按钮状态
                self.edit_btn.setChecked(False)
                self.is_editing = False
        else:
            # 退出编辑模式
            self.status_bar.showMessage(
                f"线属性编辑模式已退出 | 点击绘制按钮进入绘制模式"
            )
        
        self.update_plot()

    def toggle_move_line_mode(self):
        """切换整体移动线条模式"""
        self.is_moving_line = self.move_line_btn.isChecked()
        
        if self.is_moving_line:
            # 如果进入整体移动模式，退出绘制和编辑模式
            if self.is_drawing:
                self.draw_btn.setChecked(False)
                self.is_drawing = False
                self.exit_draw_mode()
            if self.is_editing:
                self.edit_btn.setChecked(False)
                self.is_editing = False
            if self.is_block_annotating:
                self.block_annotation_btn.setChecked(False)
                self.is_block_annotating = False
            
            self.status_bar.showMessage(
                "整体移动线条模式已激活 | 点击线条选中（高亮显示）后按住鼠标左键拖动移动整条线 | 再次点击按钮退出"
            )
        else:
            # 退出整体移动模式，清除选中状态
            self.is_dragging_line = False
            self.moving_line_id = -1
            self.move_line_start_pos = None
            self.move_line_original_points = None
            self.selected_line_for_move = None  # 清除选中状态
            
            self.status_bar.showMessage(
                "整体移动线条模式已退出"
            )
        
        self.update_plot()
    
    def _clear_selected_line_for_move(self):
        """清除整体移动模式下的选中线条"""
        self.selected_line_for_move = None
        self.moving_line_id = -1
        self.is_dragging_line = False
        self.move_line_start_pos = None
        self.move_line_original_points = None
        if self.is_moving_line:
            self.update_plot()

    def open_param_setting(self):
        """打开参数设置对话框（观测点和频率设置）"""
        try:
            dialog = SurveyParamsDialog(self.model, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.status_bar.showMessage("参数设置已保存")
                # 如果当前显示观测点，更新画布以显示新的观测点
                if self.show_survey_points:
                    self.update_plot()
        except Exception as e:
            error_msg = f"打开参数设置对话框时出错: {str(e)}\n{traceback.format_exc()}"
            print(error_msg)
            self.status_bar.showMessage("打开参数设置对话框失败")
            QMessageBox.critical(self, "错误", f"打开参数设置对话框时出错:\n{str(e)}")

    def export_data(self):
        """导出数据（网格和参数）"""
        if self.mesh_manager:
            success = self.mesh_manager.export_data()
            if success:
                # 导出成功后更新画布
                self.update_plot()
        else:
            QMessageBox.warning(self, "错误", "网格管理器未初始化，无法导出数据")

    def export_mesh(self):
        """导出网格和参数（保留兼容性，调用export_data）"""
        self.export_data()

    def generate_struct_mesh(self):
        """生成结构化网格"""
        if self.mesh_manager:
            success = self.mesh_manager.generate_struct_mesh(self.closed_regions)
            if success:
                # 网格生成成功后，强制恢复网格可见性（即使在地层线编辑模式下）
                self.model._mesh_visible = True
                                # 网格生成成功后更新画布
                self.update_plot()
        else:
            QMessageBox.warning(self, "错误", "网格管理器未初始化，无法生成网格")

    def map_params_to_mesh(self):
        """映射物理参数到网格"""
        self.status_bar.showMessage("参数映射功能尚未实现")
    
    def generate_adaptive_triangular_mesh(self):
        """生成自适应三角网格（基于电阻率梯度的自适应三角形网格剖分）"""
        if self.mesh_manager:
            success = self.mesh_manager.generate_adaptive_triangular_mesh(self.closed_regions)
            if success:
                # 网格生成成功后，强制恢复网格可见性（即使在地层线编辑模式下）
                self.model._mesh_visible = True
                                # 网格生成成功后更新画布
                self.update_plot()
        else:
            QMessageBox.warning(self, "错误", "网格管理器未初始化，无法生成网格")
    
    def open_create_block_dialog(self):
        """创建块体：自动给闭合区域赋块体值（颜色填充），不生成网格"""
        # 退出绘制模式
        if self.is_drawing:
            self.draw_btn.setChecked(False)
            self.is_drawing = False
            self.exit_draw_mode()
        
        # 退出编辑模式
        if self.is_editing:
            self.edit_btn.setChecked(False)
            self.is_editing = False
        
        # 取消块体标注编辑按钮的选中状态
        if self.is_block_annotating:
            self.block_annotation_btn.setChecked(False)
            self.is_block_annotating = False
        
        # 退出整体移动模式并清除选中状态
        if self.is_moving_line:
            self.move_line_btn.setChecked(False)
            self.is_moving_line = False
            self._clear_selected_line_for_move()
        
        # 直接执行，不使用异步（便于调试）
        self.status_bar.showMessage("正在创建块体，请稍候...")
        QApplication.processEvents()  # 处理UI事件，确保状态栏更新
        self.create_blocks_and_mesh()
    
    def create_blocks_and_mesh(self):
        """创建块体区域并填充颜色（不生成网格，网格生成由'生成自适应三角网格'按钮完成）"""
        try:
            # 创建块体生成器
            generator = BlockGenerator(
                model=self.model,
                lines=self.lines,
                status_bar=self.status_bar,
                parent=self
            )
            
            # 生成块体 - 临时关闭地层线编辑模式以自动填充颜色
            original_stratum_mode = getattr(self, 'stratum_line_edit_mode', False)
            
            # 临时关闭地层线编辑模式
            self.stratum_line_edit_mode = False
            
            result = generator.generate_blocks(
                stratum_line_edit_mode=False
            )
            
            # 恢复原始的地层线编辑模式设置
            self.stratum_line_edit_mode = original_stratum_mode
            
            # 处理结果
            if result['success']:
                # 保存结果
                self.closed_regions = result['closed_regions']
                self.region_fills = result['region_fills']
                
                # 更新画布
                self.update_plot()
                
                # 显示成功消息
                if result['message']:
                    self.status_bar.showMessage(result['message'])
                
            else:
                # 处理错误
                error_msg = result['error'] or "块体生成失败"
                self.status_bar.showMessage(error_msg)
                
                # 如果是用户错误，显示提示对话框
                if "请先绘制线条" in error_msg:
                    QMessageBox.warning(self, "提示", error_msg)
                elif "未检测到闭合区域" in error_msg:
                    QMessageBox.information(self, "提示", error_msg)
                else:
                    QMessageBox.critical(self, "错误", f"创建块体时出错:\n{error_msg}\n\n详细信息请查看控制台输出")
                
        except Exception as e:
            error_msg = f"创建块体时出错: {str(e)}\n{traceback.format_exc()}"
            print(error_msg)  # 调试输出到控制台
            self.status_bar.showMessage(error_msg)
            QMessageBox.critical(self, "错误", f"创建块体时出错:\n{str(e)}\n\n详细信息请查看控制台输出")
    
    def _assign_block_properties_to_regions(self):
        """根据块体标注为闭合区域分配属性"""
        if not hasattr(self.model, 'block_annotations') or not self.model.block_annotations:
            # 如果没有标注，使用默认属性
            for region in self.closed_regions:
                region["color"] = (200, 200, 200)  # 灰色
                region["resistivity"] = 100.0
                region["block_name"] = "默认"
            return
        
        if not hasattr(self.model, 'blocks') or not self.model.blocks:
            # 如果没有块体定义，使用默认属性
            for region in self.closed_regions:
                region["color"] = (200, 200, 200)  # 灰色
                region["resistivity"] = 100.0
                region["block_name"] = "默认"
            return
        
        # 创建块体名称到属性的映射
        block_map = {}
        for block in self.model.blocks:
            block_map[block.get("name", "")] = {
                "color": block.get("color", (255, 255, 0)),
                "resistivity": block.get("resistivity", 100.0)
            }
        
        # 使用shapely进行精确的点在多边形内判断
        try:
            
            # 为每个闭合区域查找包含的块体标注
            for region_idx, region in enumerate(self.closed_regions):
                # 优先使用存储的shapely多边形对象
                poly = region.get("shapely_polygon")
                
                if poly is None:
                    # 如果没有存储的shapely对象，从boundary创建
                    boundary = np.array(region["boundary"])
                    if len(boundary) < 3:
                        # 默认属性
                        region["color"] = (200, 200, 200)
                        region["resistivity"] = 100.0
                        region["block_name"] = "默认"
                        continue
                    
                    # 创建多边形（只取前两列作为x,z坐标）
                    if boundary.ndim == 2 and boundary.shape[1] >= 2:
                        poly_coords = [(p[0], p[1]) for p in boundary]
                    else:
                        poly_coords = [(p[0], p[1]) if len(p) >= 2 else (p[0], p[0]) for p in boundary]
                    
                    try:
                        poly = Polygon(poly_coords)
                        if not poly.is_valid:
                            # 如果多边形无效，尝试修复
                            poly = poly.buffer(0)
                    except:
                        # 如果创建多边形失败，使用默认属性
                        region["color"] = (200, 200, 200)
                        region["resistivity"] = 100.0
                        region["block_name"] = "默认"
                        continue
                
                # 查找区域内的块体标注
                annotations_in_region = []
                
                # 确保多边形有效
                if not poly.is_valid:
                    try:
                        poly = poly.buffer(0)
                    except:
                        region["color"] = (200, 200, 200)
                        region["resistivity"] = 100.0
                        region["block_name"] = "默认"
                        print(f"区域多边形无效且无法修复，使用默认颜色")
                        continue
                
                # 检查所有标注点
                print(f"检查区域 {region_idx + 1}，共有 {len(self.model.block_annotations)} 个标注点")
                for annotation in self.model.block_annotations:
                    pos = annotation.get("position", [0, 0])
                    if len(pos) < 2:
                        continue
                    
                    point = Point(pos[0], pos[1])
                    
                    # 使用contains判断点是否在区域内
                    try:
                        if poly.contains(point):
                            block_name = annotation.get("block_name", "")
                            print(f"  找到标注点 ({pos[0]:.1f}, {pos[1]:.1f}) 在区域内，块体名称: {block_name}")
                            if block_name and block_name in block_map:
                                annotations_in_region.append({
                                    "name": block_name,
                                    "properties": block_map[block_name],
                                    "position": pos
                                })
                                print(f"    添加到匹配列表，颜色: {block_map[block_name]['color']}")
                            else:
                                print(f"    警告：块体名称 '{block_name}' 不在block_map中")
                    except Exception as e:
                        # 如果判断失败，跳过这个标注
                        print(f"判断标注点是否在区域内时出错: {e}")
                        continue
                
                # 如果找到标注，需要智能分配
                # 关键：如果一个区域匹配了多个种子点，说明可能包含了多个子区域
                # 需要检查是否有更小的区域包含这些种子点
                if annotations_in_region:
                    if len(annotations_in_region) > 1:
                        # 检查是否有其他更小的区域也包含这些种子点
                        # 如果有，说明这些种子点应该属于那些更小的区域
                        valid_annotations = []
                        for ann in annotations_in_region:
                            ann_pos = ann["position"]
                            # 检查该种子点是否在其他更小的区域中
                            found_in_smaller = False
                            for other_idx, other_region in enumerate(self.closed_regions):
                                if other_idx == region_idx:
                                    continue
                                other_poly = other_region.get("shapely_polygon")
                                if other_poly and other_poly.area < poly.area:
                                    try:
                                        if other_poly.contains(Point(ann_pos[0], ann_pos[1])):
                                            found_in_smaller = True
                                            print(f"  种子点 {ann['name']} @ ({ann_pos[0]:.1f}, {ann_pos[1]:.1f}) 在其他更小区域{other_idx+1}中，从区域{region_idx+1}中移除")
                                            break
                                    except:
                                        pass
                            if not found_in_smaller:
                                valid_annotations.append(ann)
                        
                        # 使用剩余的标注（排除已被更小区域匹配的）
                        if len(valid_annotations) > 0:
                            annotations_in_region = valid_annotations
                        
                        # 如果仍然有多个标注，选择距离区域中心最近的
                        if len(annotations_in_region) > 1:
                            # 计算区域中心
                            try:
                                centroid = poly.centroid
                                # 选择距离中心最近的标注
                                min_dist = float('inf')
                                closest_annotation = annotations_in_region[0]
                                for ann in annotations_in_region:
                                    ann_pos = ann["position"]
                                    dist = np.sqrt((ann_pos[0] - centroid.x)**2 + (ann_pos[1] - centroid.y)**2)
                                    if dist < min_dist:
                                        min_dist = dist
                                        closest_annotation = ann
                                props = closest_annotation["properties"]
                                region["color"] = props["color"]
                                region["resistivity"] = props["resistivity"]
                                region["block_name"] = closest_annotation["name"]
                                print(f"区域 {region_idx + 1} 使用最近标注（从{len(annotations_in_region)}个中选），颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {closest_annotation['name']}")
                            except:
                                # 如果计算中心失败，使用第一个标注
                                props = annotations_in_region[0]["properties"]
                                region["color"] = props["color"]
                                region["resistivity"] = props["resistivity"]
                                region["block_name"] = annotations_in_region[0]["name"]
                                print(f"区域 {region_idx + 1} 使用第一个标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {annotations_in_region[0]['name']}")
                        elif len(annotations_in_region) == 1:
                            # 只剩一个标注，使用它
                            props = annotations_in_region[0]["properties"]
                            region["color"] = props["color"]
                            region["resistivity"] = props["resistivity"]
                            region["block_name"] = annotations_in_region[0]["name"]
                            print(f"区域 {region_idx + 1} 使用唯一标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {annotations_in_region[0]['name']}")
                    else:
                        props = annotations_in_region[0]["properties"]
                        region["color"] = props["color"]
                        region["resistivity"] = props["resistivity"]
                        region["block_name"] = annotations_in_region[0]["name"]
                        print(f"区域 {region_idx + 1} 使用标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {annotations_in_region[0]['name']}")
                else:
                    # 如果没有找到标注，使用默认灰色填充（帮助用户识别区域是否被正确检测）
                    region["color"] = (200, 200, 200)  # 灰色
                    region["resistivity"] = 100.0
                    region["block_name"] = f"未标注区域{region_idx + 1}"
                    print(f"区域 {region_idx + 1} 未找到标注，使用默认灰色填充（用于显示区域边界）")
        except ImportError:
            # 如果没有shapely，使用原来的方法
            for region in self.closed_regions:
                boundary = np.array(region["boundary"])
                if len(boundary) < 3:
                    continue
                
                # 查找区域内的块体标注
                annotations_in_region = []
                for annotation in self.model.block_annotations:
                    pos = annotation.get("position", [0, 0])
                    if self._point_in_polygon(pos[0], pos[1], boundary):
                        block_name = annotation.get("block_name", "")
                        if block_name in block_map:
                            annotations_in_region.append({
                                "name": block_name,
                                "properties": block_map[block_name]
                            })
                
                # 如果找到标注，使用第一个标注的属性
                if annotations_in_region:
                    props = annotations_in_region[0]["properties"]
                    region["color"] = props["color"]
                    region["resistivity"] = props["resistivity"]
                    region["block_name"] = annotations_in_region[0]["name"]
                else:
                    # 默认属性
                    region["color"] = (200, 200, 200)  # 灰色
                    region["resistivity"] = 100.0
                    region["block_name"] = "默认"
    
    def _point_in_polygon(self, x, z, polygon):
        """判断点是否在多边形内（射线法）"""
        n = len(polygon)
        if n < 3:
            return False
        
        inside = False
        j = n - 1
        for i in range(n):
            xi, zi = polygon[i]
            xj, zj = polygon[j]
            if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi) + xi):
                inside = not inside
            j = i
        return inside
    
    def _simplify_polygon(self, points, tolerance=0.01):
        """简化多边形（Douglas-Peucker算法的简化版本）"""
        if len(points) <= 3:
            return points
        
        # 简化实现：每隔几个点取一个点
        step = max(1, len(points) // 200)
        simplified = points[::step]
        
        # 确保首尾相连
        if len(simplified) > 0 and not np.allclose(simplified[0], simplified[-1]):
            simplified = np.vstack([simplified, simplified[0:1]])
        
        return simplified
    
    def _prepare_region_fills(self):
        """准备区域填充数据用于绘制"""
        self.region_fills = []
        print(f"准备区域填充数据，共有 {len(self.closed_regions)} 个区域")
        for idx, region in enumerate(self.closed_regions):
            if "boundary" in region and len(region["boundary"]) >= 3:
                color = region.get("color")
                block_name = region.get("block_name")
                
                # 如果区域没有标注，使用默认颜色填充（帮助用户识别区域是否被正确检测）
                if color is None or block_name is None:
                    print(f"区域 {idx+1} 没有标注，使用默认灰色填充（用于显示区域边界）")
                    color = (200, 200, 200)  # 灰色
                    block_name = f"未标注区域{idx+1}"
                
                print(f"处理区域 {idx+1}: 块体名称={block_name}, 颜色={color}, 边界点数={len(region['boundary'])}")
                
                # 确保颜色是RGB格式（0-255范围）
                if isinstance(color, (list, tuple)) and len(color) >= 3:
                    # 如果颜色值在0-1范围，转换为0-255范围
                    if all(0 <= c <= 1 for c in color[:3]):
                        color = tuple(int(c * 255) for c in color[:3])
                    else:
                        color = tuple(int(c) for c in color[:3])
                else:
                    print(f"区域 {idx+1} 颜色格式错误，跳过填充")
                    continue
                
                # 优先使用shapely多边形生成精确的边界点
                boundary = None
                
                # 首先从region中获取has_holes和inner_rings信息（所有情况都需要）
                has_holes = region.get("has_holes", False)
                inner_rings = region.get("inner_rings", [])
                
                # 如果存储了shapely多边形，直接使用它来生成精确的边界点
                if "shapely_polygon" in region and region["shapely_polygon"]:
                    poly = region["shapely_polygon"]
                    if poly.is_valid:
                        # 检查是否是自闭合区域（区域10）
                        # 优先检查region中的is_self_closed标志
                        is_self_closed = region.get("is_self_closed", False)
                        # 如果没有标志，检查是否有_original_boundary_points属性（自闭合区域的标志）
                        if not is_self_closed and hasattr(poly, '_original_boundary_points'):
                            is_self_closed = True
                        
                        if is_self_closed:
                            # 对于自闭合区域，优先使用保存的原始边界点（确保精确匹配原始线条）
                            original_points = None
                            if hasattr(poly, '_original_boundary_points') and poly._original_boundary_points:
                                original_points = poly._original_boundary_points
                            
                            # 如果polygon对象上没有，尝试从region的_original_boundary_points引用获取
                            if not original_points and "_original_boundary_points" in region:
                                original_points = region["_original_boundary_points"]
                            
                            if original_points:
                                # 对于自闭合区域，即使有原始边界点，也需要进行密集采样以确保填充精确
                                # 因为边界点太少（如只有5个点）会导致matplotlib填充不准确
                                # 关键：使用shapely polygon的边界进行等距离采样，确保采样点严格在边界上
                                
                                # 获取polygon的边界长度和采样参数
                                boundary_length = poly.exterior.length
                                xmin, xmax, zmin, zmax = self.model.extent
                                
                                # 使用高精度采样：每0.1米一个点，确保边界精确
                                # 最少1000个点，最多5000个点
                                exterior_coords = list(poly.exterior.coords)
                                # 确保坐标列表闭合
                                if exterior_coords[0] != exterior_coords[-1]:
                                    exterior_coords = list(exterior_coords) + [exterior_coords[0]]
                                
                                # 创建边界线用于采样
                                exterior_line = LineString(exterior_coords)
                                
                                # 等距离采样：确保曲线部分有足够的采样点
                                sample_distance = 0.1  # 采样间隔（米），非常密集
                                num_samples = max(1000, int(boundary_length / sample_distance))
                                num_samples = min(num_samples, 5000)
                                
                                # 在polygon边界上进行等距离采样
                                dense_coords = []
                                for i in range(num_samples):
                                    if i < num_samples - 1:
                                        # 使用等距离采样（而不是等比例），确保所有部分都有均匀的采样点
                                        distance = (i / (num_samples - 1)) * boundary_length if num_samples > 1 else 0
                                        point_on_line = exterior_line.interpolate(distance, normalized=False)
                                        dense_coords.append([point_on_line.x, point_on_line.y])
                                    else:
                                        # 最后一个点使用起始点，确保严格闭合
                                        dense_coords.append([exterior_coords[0][0], exterior_coords[0][1]])
                                
                                boundary_points = dense_coords
                                
                                # 裁剪边界点到模型范围内（虽然理论上应该在范围内，但为了安全还是裁剪）
                                boundary_points = [
                                    [max(xmin, min(xmax, p[0])), max(zmin, min(zmax, p[1]))] 
                                    for p in boundary_points
                                ]
                                
                                print(f"  自闭合区域：使用密集采样边界点，共 {len(boundary_points)} 个点（严格在polygon边界上，采样间隔={sample_distance}m）")
                            else:
                                # 如果没有保存的原始点，使用region中存储的boundary（如果有）
                                if "boundary" in region and len(region["boundary"]) >= 3:
                                    boundary_points = [[float(c[0]), float(c[1])] for c in region["boundary"]]
                                    # 裁剪边界点到模型范围
                                    xmin, xmax, zmin, zmax = self.model.extent
                                    boundary_points = [
                                        [max(xmin, min(xmax, p[0])), max(zmin, min(zmax, p[1]))] 
                                        for p in boundary_points
                                    ]
                                    print(f"  自闭合区域：使用region中存储的boundary，共 {len(boundary_points)} 个点（已裁剪到模型范围）")
                                else:
                                    # 最后才使用polygon的exterior坐标（不插值）
                                    exterior_coords = list(poly.exterior.coords)
                                    # 移除重复的最后一个点
                                    if len(exterior_coords) > 1 and exterior_coords[0] == exterior_coords[-1]:
                                        exterior_coords = exterior_coords[:-1]
                                    boundary_points = [[float(c[0]), float(c[1])] for c in exterior_coords]
                                    # 裁剪边界点到模型范围
                                    xmin, xmax, zmin, zmax = self.model.extent
                                    boundary_points = [
                                        [max(xmin, min(xmax, p[0])), max(zmin, min(zmax, p[1]))] 
                                        for p in boundary_points
                                    ]
                                    print(f"  自闭合区域：使用polygon exterior坐标，共 {len(boundary_points)} 个点（已裁剪到模型范围）")
                            
                            # 确保闭合（首尾相同）
                            if len(boundary_points) > 0:
                                if abs(boundary_points[0][0] - boundary_points[-1][0]) > 1e-6 or \
                                   abs(boundary_points[0][1] - boundary_points[-1][1]) > 1e-6:
                                    boundary_points.append(boundary_points[0])
                            
                            boundary = np.array(boundary_points)
                        else:
                            try:
                                # 对于非自闭合区域，使用密集采样以确保填充完整
                                boundary_length = poly.exterior.length
                                xmin, xmax, zmin, zmax = self.model.extent
                                max_range = max(xmax - xmin, zmax - zmin)
                                
                                # 统一使用高精度采样方法：对所有多边形都进行密集等距离采样
                                # 这确保边界点严格在polygon边界上，使用shapely的interpolate方法保证精度
                                
                                # 获取多边形的外边界坐标
                                exterior_coords = list(poly.exterior.coords)
                                
                                # 确保坐标列表闭合
                                if exterior_coords[0] != exterior_coords[-1]:
                                    exterior_coords = list(exterior_coords) + [exterior_coords[0]]
                                
                                # 创建边界线用于采样
                                exterior_line = LineString(exterior_coords)
                                
                                # 超高精度采样参数：每0.1米一个点，确保边界识别极其精准
                                # 最小采样点数：1000（确保简单多边形也有足够点数用于精确填充）
                                # 最大采样点数：5000（提高精度，特别是曲线部分）
                                sample_distance = 0.1  # 采样间隔（米），非常密集
                                num_samples = max(1000, int(boundary_length / sample_distance))
                                num_samples = min(num_samples, 5000)
                                
                                # 等距离采样：确保曲线部分有足够的采样点
                                dense_coords = []
                                for i in range(num_samples):
                                    if i < num_samples - 1:
                                        # 使用等距离采样（而不是等比例），确保所有部分都有均匀的采样点
                                        distance = (i / (num_samples - 1)) * boundary_length if num_samples > 1 else 0
                                        point_on_line = exterior_line.interpolate(distance, normalized=False)
                                        dense_coords.append([point_on_line.x, point_on_line.y])
                                    else:
                                        # 最后一个点使用起始点，确保严格闭合
                                        dense_coords.append([exterior_coords[0][0], exterior_coords[0][1]])
                                
                                # 验证边界点数量和质量
                                if len(dense_coords) < 500:
                                    print(f"  警告：区域 {idx+1} 边界点数过少（{len(dense_coords)}），可能影响填充精度")
                                
                                boundary = np.array(dense_coords)
                                print(f"  从shapely多边形生成边界点: {len(boundary)} 个点, 边界长度={boundary_length:.2f}m, 采样间隔={sample_distance:.1f}m")
                            except Exception as e:
                                print(f"  从shapely多边形生成边界点失败: {e}，使用region中的boundary")
                                # 如果失败，使用region中存储的boundary
                                if "boundary" in region and len(region["boundary"]) >= 3:
                                    boundary = np.array(region["boundary"])
                
                # 如果没有shapely多边形，使用region中存储的boundary
                if boundary is None:
                    if "boundary" in region and len(region["boundary"]) >= 3:
                        boundary = np.array(region["boundary"])
                    else:
                        print(f"区域 {idx+1} 没有有效的边界数据，跳过")
                        continue
                
                # 保存内环信息（如果有孔洞）
                fill_data = {
                    "boundary": boundary,
                    "color": color,
                    "block_name": block_name
                }
                
                # 如果有孔洞，保存内环边界信息
                if has_holes and inner_rings:
                    inner_boundaries = []
                    for inner_poly in inner_rings:
                        try:
                            inner_coords = list(inner_poly.exterior.coords)
                            if len(inner_coords) > 1 and inner_coords[0] == inner_coords[-1]:
                                inner_coords = inner_coords[:-1]
                            inner_boundaries.append(np.array([[float(c[0]), float(c[1])] for c in inner_coords]))
                        except:
                            pass
                    fill_data["inner_boundaries"] = inner_boundaries
                    fill_data["has_holes"] = True
                
                self.region_fills.append(fill_data)
                
                # 调试输出
                print(f"区域 {idx+1} 填充数据已添加: 块体名称={block_name}, 颜色RGB={color}, 边界点数={len(boundary)}")
            else:
                print(f"区域 {idx+1} 跳过: boundary不存在或点数不足 (boundary存在={('boundary' in region)}, 点数={len(region.get('boundary', []))})")
        
        print(f"区域填充数据准备完成，共 {len(self.region_fills)} 个区域")
    
    def _add_remaining_region_to_closed_regions(self):
        """将剩余区域添加到closed_regions（如果有标注），以便进行网格剖分"""
        if not self.closed_regions:
            return
        
        try:
            
            xmin, xmax, zmin, zmax = self.model.extent
            
            # 创建模型范围的多边形
            model_polygon = Polygon([
                (xmin, zmin), (xmax, zmin), (xmax, zmax), (xmin, zmax)
            ])
            
            # 获取所有已检测区域的shapely多边形（排除剩余区域）
            detected_polys = []
            for region in self.closed_regions:
                # 跳过已经添加的剩余区域
                if region.get("type") == "remaining":
                    continue
                if "shapely_polygon" in region and region["shapely_polygon"]:
                    poly = region["shapely_polygon"]
                    if poly.is_valid:
                        detected_polys.append(poly)
            
            if not detected_polys:
                return
            
            # 合并所有已检测的区域
            if len(detected_polys) > 1:
                union_poly = unary_union(detected_polys)
            else:
                union_poly = detected_polys[0]
            
            # 计算剩余区域 = 模型范围 - 已检测区域
            try:
                remaining_poly = model_polygon.difference(union_poly)
                
                # 如果剩余区域是MultiPolygon，只取最大的那个
                if hasattr(remaining_poly, 'geoms'):
                    remaining_poly = max(remaining_poly.geoms, key=lambda p: p.area)
                
                if remaining_poly.is_valid and remaining_poly.area > 100:  # 面积至少100
                    # 查找剩余区域内的标注（必须有标注才能添加到closed_regions）
                    remaining_color = None
                    remaining_resistivity = None
                    remaining_block_name = None
                    
                    if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
                        for annotation in self.model.block_annotations:
                            pos = annotation.get("position", [0, 0])
                            if len(pos) < 2:
                                continue
                            point = Point(pos[0], pos[1])
                            if remaining_poly.contains(point):
                                block_name = annotation.get("block_name", "")
                                if block_name:
                                    # 查找块体属性
                                    if hasattr(self.model, 'blocks') and self.model.blocks:
                                        for block in self.model.blocks:
                                            if block.get("name") == block_name:
                                                remaining_color = block.get("color", (255, 255, 0))
                                                remaining_resistivity = block.get("resistivity", 100.0)
                                                remaining_block_name = block_name
                                                break
                                # 找到第一个标注就退出
                                if remaining_color is not None:
                                    break
                    
                    # 如果剩余区域有标注，添加到closed_regions以便进行网格剖分
                    if remaining_color is not None and remaining_block_name is not None:
                        # 生成边界点
                        exterior_coords = list(remaining_poly.exterior.coords)
                        boundary = np.array([[p[0], p[1]] for p in exterior_coords])
                        
                        self.closed_regions.append({
                            "type": "remaining",
                            "boundary": boundary,
                            "resistivity": remaining_resistivity,
                            "color": remaining_color,
                            "block_name": remaining_block_name,
                            "shapely_polygon": remaining_poly
                        })
                        print(f"剩余区域已添加到closed_regions: 块体名称={remaining_block_name}, 面积={remaining_poly.area:.2f}")
                    else:
                        print(f"剩余区域没有标注，不添加到closed_regions进行网格剖分")
            except Exception as e:
                print(f"计算剩余区域时出错: {e}")
                traceback.print_exc()
        except Exception as e:
            print(f"添加剩余区域到closed_regions时出错: {e}")
            traceback.print_exc()
    
    def _prepare_remaining_region_fill(self):
        """准备剩余区域的填充（模型范围减去已检测的区域）"""
        if not self.closed_regions:
            return
        
        # 检查是否已经有剩余区域被添加到closed_regions
        # 如果已经添加，说明已经在_prepare_region_fills中处理过了，这里不需要再次添加
        has_remaining_region = False
        for region in self.closed_regions:
            if region.get("type") == "remaining":
                has_remaining_region = True
                break
        
        # 如果剩余区域已经在closed_regions中，说明已经在_prepare_region_fills中处理过了
        if has_remaining_region:
            print("剩余区域已在closed_regions中，跳过重复填充")
            return
        
        try:
            
            xmin, xmax, zmin, zmax = self.model.extent
            
            # 查找closed_regions中是否已有剩余区域
            remaining_region = None
            for region in self.closed_regions:
                if region.get("type") == "remaining":
                    remaining_region = region
                    break
            
            # 如果剩余区域已经在closed_regions中，直接使用它
            if remaining_region and "shapely_polygon" in remaining_region:
                remaining_poly = remaining_region["shapely_polygon"]
                remaining_color = remaining_region.get("color")
                remaining_block_name = remaining_region.get("block_name")
            else:
                # 创建模型范围的多边形
                model_polygon = Polygon([
                    (xmin, zmin), (xmax, zmin), (xmax, zmax), (xmin, zmax)
                ])
                
                # 获取所有已检测区域的shapely多边形（排除剩余区域）
                detected_polys = []
                for region in self.closed_regions:
                    if region.get("type") == "remaining":
                        continue
                    if "shapely_polygon" in region and region["shapely_polygon"]:
                        poly = region["shapely_polygon"]
                        if poly.is_valid:
                            detected_polys.append(poly)
                
                if not detected_polys:
                    return
                
                # 合并所有已检测的区域
                if len(detected_polys) > 1:
                    union_poly = unary_union(detected_polys)
                else:
                    union_poly = detected_polys[0]
                
                # 计算剩余区域 = 模型范围 - 已检测区域
                try:
                    remaining_poly = model_polygon.difference(union_poly)
                    
                    # 如果剩余区域是MultiPolygon，只取最大的那个
                    if hasattr(remaining_poly, 'geoms'):
                        remaining_poly = max(remaining_poly.geoms, key=lambda p: p.area)
                    
                    if not (remaining_poly.is_valid and remaining_poly.area > 100):
                        return
                
                    # 查找剩余区域内的标注（必须有标注才能填充）
                    remaining_color = None
                    remaining_resistivity = None
                    remaining_block_name = None
                    
                    if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
                        for annotation in self.model.block_annotations:
                            pos = annotation.get("position", [0, 0])
                            if len(pos) < 2:
                                continue
                            point = Point(pos[0], pos[1])
                            if remaining_poly.contains(point):
                                block_name = annotation.get("block_name", "")
                                if block_name:
                                    # 查找块体属性
                                    if hasattr(self.model, 'blocks') and self.model.blocks:
                                        for block in self.model.blocks:
                                            if block.get("name") == block_name:
                                                remaining_color = block.get("color", (255, 255, 0))
                                                remaining_resistivity = block.get("resistivity", 100.0)
                                                remaining_block_name = block_name
                                                break
                                # 找到第一个标注就退出
                                if remaining_color is not None:
                                    break
                    
                    # 如果剩余区域没有标注，不填充（根据用户要求）
                    if remaining_color is None or remaining_block_name is None:
                        return
                
                except Exception as e:
                    print(f"计算剩余区域时出错: {e}")
                    return
            
            # 生成剩余区域的填充数据
            if remaining_poly.is_valid and remaining_poly.area > 100:
                # 如果剩余区域没有颜色信息，不填充（根据用户要求）
                if remaining_color is None or remaining_block_name is None:
                    print(f"剩余区域没有标注，跳过填充")
                    return
                
                # 生成密集边界点
                exterior_coords = list(remaining_poly.exterior.coords)
                boundary_length = remaining_poly.exterior.length
                max_range = max(xmax - xmin, zmax - zmin)
                num_samples = max(500, int(boundary_length / (max_range * 0.002)))
                num_samples = min(num_samples, 2000)
                
                if len(exterior_coords) < num_samples:
                    exterior_line = LineString(exterior_coords)
                    dense_coords = []
                    for i in range(num_samples):
                        point_on_line = exterior_line.interpolate(i / (num_samples - 1), normalized=True)
                        dense_coords.append([point_on_line.x, point_on_line.y])
                    boundary = np.array(dense_coords)
                else:
                    boundary = np.array(exterior_coords)
                
                # 添加到填充列表
                self.region_fills.append({
                    "boundary": boundary,
                    "color": remaining_color,
                    "block_name": remaining_block_name
                })
                print(f"剩余区域填充数据已添加: 面积={remaining_poly.area:.2f}, 颜色={remaining_color}, 边界点数={len(boundary)}")
        except Exception as e:
            print(f"准备剩余区域填充时出错: {e}")
    
    def _clear_block_creation_results(self):
        """清除块体创建的结果（颜色填充和网格剖分）"""
        # 清除闭合区域
        self.closed_regions = []
        
        # 清除区域填充数据
        self.region_fills = []
        
        # 清除网格
        if hasattr(self.model, 'mesh'):
            self.model.mesh = None
        
        # 清除网格参数
        if hasattr(self.model, 'cell_params'):
            self.model.cell_params = None
        
        # 清除网格生成器
        if hasattr(self, 'mesh_generator'):
            self.mesh_generator = None
        
        # 更新画布
        self.update_plot()
    
    def toggle_block_annotation_mode(self):
        """切换块体标注编辑模式"""
        self.is_block_annotating = self.block_annotation_btn.isChecked()
        
        if self.is_block_annotating:
            # 如果进入标注模式，先保存当前正在绘制的线条，然后退出绘制模式
            if self.is_drawing:
                # 保存当前线条到lines列表，转为非编辑状态
                self.save_current_line_to_lines()
                self.draw_btn.setChecked(False)
                self.is_drawing = False
            if self.is_editing:
                self.edit_btn.setChecked(False)
                self.is_editing = False
            # 退出整体移动模式并清除选中状态
            if self.is_moving_line:
                self.move_line_btn.setChecked(False)
                self.is_moving_line = False
                self._clear_selected_line_for_move()
            
            self.status_bar.showMessage(
                "块体标注编辑模式已激活 | 点击画布添加块体标注 | 再次点击按钮退出"
            )
        else:
            # 退出标注模式时，也确保退出绘制模式
            if self.is_drawing:
                # 保存当前线条到lines列表，转为非编辑状态
                self.save_current_line_to_lines()
                self.draw_btn.setChecked(False)
                self.is_drawing = False
            if self.is_editing:
                self.edit_btn.setChecked(False)
                self.is_editing = False
            
        
        self.update_plot()

    def toggle_draw_mode(self):
        """切换绘制模式"""
        # 如果进入绘制模式，取消块体标注编辑按钮的选中状态
        if self.is_block_annotating:
            self.block_annotation_btn.setChecked(False)
            self.is_block_annotating = False
        # 如果进入绘制模式，退出整体移动模式并清除选中状态
        if self.is_moving_line:
            self.move_line_btn.setChecked(False)
            self.is_moving_line = False
            self._clear_selected_line_for_move()
        
        if self.draw_btn.isChecked():
            # 如果当前已经处于绘制模式，点击按钮应退出绘制模式
            if self.is_drawing:
                self.exit_draw_mode()
                return
            
            # 如果正在绘制其他线条，先保存当前线条
            if self.current_line:
                self.save_current_line_to_lines()
                self.update_plot()
            
            # 清除块体创建的结果（颜色填充和网格剖分）
            self._clear_block_creation_results()
            
            # 退出绘制后重新开始绘制，总是创建新线条
            self.current_line = None
            self.current_line_id = -1
            self.enable_draw_mode()
        else:
            # 如果按钮未被选中，确保退出绘制模式
            self.exit_draw_mode()

    def enable_draw_mode(self):
        """启用绘制模式，初始化绘制状态"""
        # 如果进入绘制模式，取消块体标注编辑按钮的选中状态
        if self.is_block_annotating:
            self.block_annotation_btn.setChecked(False)
            self.is_block_annotating = False
        
        # 清除块体创建的结果（颜色填充和网格剖分）
        self._clear_block_creation_results()
        
        current_layer = self.model.layer_manager.get_current_layer()
        if not current_layer:
            QMessageBox.warning(self, "提示", "请先创建或选择一个图层！")
            self.draw_btn.setChecked(False)
            return
        
        # 确保设置绘制状态标志
        self.is_drawing = True
        
        # 检查是否是选中已有线条（通过特殊标志判断）
        if hasattr(self, '_selecting_existing_line') and self._selecting_existing_line:
            # 如果是选中已有线条，从lines列表中找到该线条并设置为current_line
            if hasattr(self, '_selected_line_id') and self._selected_line_id is not None:
                # 在lines列表中查找要选中的线条
                found_line = None
                for line in self.lines:
                    if line["id"] == self._selected_line_id:
                        found_line = line
                        break
                
                if found_line:
                    # 设置为当前线条
                    self.current_line = found_line
                    self.current_line_id = found_line["id"]
                else:
                    # 如果找不到，创建新线条
                    self.current_line_id = self.line_id_counter
                    self.line_id_counter += 1
                    self.current_line = {
                        "id": self.current_line_id,
                        "points": [],
                        "color": self.current_color,
                        "layer": current_layer,
                        "draw_mode": self.draw_mode
                    }
                    if self.current_line not in self.lines:
                        self.lines.append(self.current_line)
            elif self.current_line and len(self.current_line.get("points", [])) > 0:
                # 如果current_line已经设置且有节点，直接使用
                if not any(line["id"] == self.current_line["id"] for line in self.lines):
                    self.lines.append(self.current_line)
            else:
                # 如果current_line无效，创建新线条
                self.current_line_id = self.line_id_counter
                self.line_id_counter += 1
                self.current_line = {
                    "id": self.current_line_id,
                    "points": [],
                    "color": self.current_color,
                    "layer": current_layer,
                    "draw_mode": self.draw_mode
                }
                if self.current_line not in self.lines:
                    self.lines.append(self.current_line)
        else:
            # 进入绘制模式时，创建新线条（之前退出绘制模式的线条不会显示节点）
            self.current_line_id = self.line_id_counter
            self.line_id_counter += 1
            
            self.current_line = {
                "id": self.current_line_id,
                "points": [],
                "color": self.current_color,
                "layer": current_layer,
                "draw_mode": self.draw_mode
            }
            
            if self.current_line not in self.lines:
                self.lines.append(self.current_line)
        
        self.is_drawing = True
        
        self.update_plot()
        
        mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}绘制模式已激活 | 点击画布添加节点 | ESC/右键退出绘制 | Ctrl+Z撤销 | Ctrl+C复制 | Ctrl+V粘贴"
        )

    def delete_selected_point(self):
        """删除选中的节点（仅在绘制状态下可用）"""
        if not self.is_drawing:
            self.status_bar.showMessage("请先进入绘制模式才能删除节点")
            return
        
        if not self.current_line:
            return
        
        if self.selected_point_idx != -1 and 0 <= self.selected_point_idx < len(self.current_line["points"]):
            # 记录删除操作以便撤销
            self.op_history.record_delete_point(
                self.current_line_id, 
                self.current_line["points"][self.selected_point_idx], 
                self.selected_point_idx
            )
            
            # 标记工程已修改
            self._mark_project_modified()
            
            # 删除节点
            self.current_line["points"].pop(self.selected_point_idx)
            
            # 更新选中节点索引
            if self.selected_point_idx >= len(self.current_line["points"]):
                self.selected_point_idx = len(self.current_line["points"]) - 1
            
            self.update_plot()
            
            # 更新状态提示
            mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
            self.status_bar.showMessage(
                f"{mode_text}绘制模式 | 已删除节点 | 当前节点数: {len(self.current_line['points'])} | 缩放{self.scale_factor:.1f}倍 | 点击画布添加节点"
            )
    
    def copy_line(self):
        """复制当前线条（仅在绘制状态下可用）"""
        if not self.is_drawing:
            self.status_bar.showMessage("请先进入绘制模式")
            return
        
        if not self.current_line or len(self.current_line.get("points", [])) == 0:
            self.status_bar.showMessage("没有可复制的线条")
            return
        
        # 深拷贝当前线条数据
        self.copied_line = {
            "points": [[pt[0], pt[1]] for pt in self.current_line["points"]],  # 深拷贝点列表
            "color": self.current_line.get("color", "#FF0000"),
            "draw_mode": self.current_line.get("draw_mode", "polyline")
        }
        
        mode_text = "折线" if self.current_line.get("draw_mode") == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}已复制 | 节点数: {len(self.copied_line['points'])} | 按Ctrl+V粘贴"
        )
    
    def paste_line(self):
        """粘贴复制的线条（仅在绘制状态下可用）"""
        if not self.is_drawing:
            self.status_bar.showMessage("请先进入绘制模式")
            return
        
        if self.copied_line is None:
            self.status_bar.showMessage("没有可粘贴的线条")
            return
        
        # 创建新线条
        current_layer = self.model.layer_manager.get_current_layer()
        if not current_layer:
            QMessageBox.warning(self, "提示", "请先创建或选择一个图层！")
            return
        
        # 计算偏移量（将复制的线条偏移一定距离，避免重叠）
        xmin, xmax, zmin, zmax = self.model.extent
        range_size = max(xmax - xmin, zmax - zmin)
        offset_x = range_size * 0.05  # 偏移5%的范围
        offset_z = range_size * 0.05
        
        # 创建新线条ID
        new_line_id = self.line_id_counter
        self.line_id_counter += 1
        
        # 创建新线条，应用偏移
        new_points = [[pt[0] + offset_x, pt[1] + offset_z] for pt in self.copied_line["points"]]
        
        new_line = {
            "id": new_line_id,
            "points": new_points,
            "color": self.copied_line["color"],
            "layer": current_layer,
            "draw_mode": self.copied_line["draw_mode"]
        }
        
        # 添加到线条列表
        self.lines.append(new_line)
        
        # 记录添加线条操作到历史（用于撤销/重做）
        self.op_history.record_add_line(new_line)
        
        # 标记工程已修改
        self._mark_project_modified()
        
        # 设置为当前线条
        self.current_line = new_line
        self.current_line_id = new_line_id
        
        # 记录操作历史（每个节点的添加）
        for idx, point in enumerate(new_points):
            self.op_history.record_add_point(new_line_id, point, idx)
        
        # 更新画布
        self.update_plot()
        
        mode_text = "折线" if self.copied_line["draw_mode"] == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}已粘贴 | 节点数: {len(new_points)} | 位置已偏移避免重叠 | Ctrl+Z可撤销"
            )
    
    def clear_current_layer_points(self):
        """清空当前图层的所有节点（仅在绘制状态下可用）"""
        if not self.is_drawing:
            self.status_bar.showMessage("请先进入绘制模式才能清空节点")
            return
        
        if not self.current_line or len(self.current_line["points"]) == 0:
            return
        
        # 记录清空操作以便撤销
        self.op_history.record_clear_points(self.current_line_id, self.current_line["points"][:])
        
        # 清空节点
        self.current_line["points"] = []
        self.selected_point_idx = -1
        
        # 如果该线条在整体移动模式下被选中，清除选中状态
        if self.selected_line_for_move == self.current_line:
            self.selected_line_for_move = None
            self.moving_line_id = -1
        
        # 如果线条没有节点了，从lines列表中删除该线条（避免显示空线条）
        if self.current_line in self.lines:
            self.lines.remove(self.current_line)
        
        # 清除current_line引用
        self.current_line = None
        self.current_line_id = -1
        
        self.update_plot()
        
        # 更新状态提示
        mode_text = "折线" if self.draw_mode == "polyline" else "B-Spline曲线"
        self.status_bar.showMessage(
            f"{mode_text}绘制模式 | 已清空所有节点 | 缩放{self.scale_factor:.1f}倍 | 点击画布添加节点"
        )
    
    def _detect_and_show_gaps(self):
        """
        检测非闭合边界并生成缺口提示线
        实时检测当前绘制线条的端点是否形成闭合环
        """
        self.gap_hint_lines = []
        
        if not self.current_line or len(self.current_line.get("points", [])) < 2:
            return
        
        points = self.current_line["points"]
        if len(points) < 2:
            return
        
        # 获取起点和终点
        start_point = points[0]
        end_point = points[-1]
        
        # 检查起点和终点是否重合（闭合）
        start_x, start_z = start_point[0], start_point[1]
        end_x, end_z = end_point[0], end_point[1]
        
        distance = np.sqrt((end_x - start_x)**2 + (end_z - start_z)**2)
        
        # 如果距离大于阈值（例如1米），认为有缺口
        if distance > 1.0:  # 1米容差
            # 生成缺口提示线（红色虚线）
            self.gap_hint_lines.append({
                "start": [start_x, start_z],
                "end": [end_x, end_z],
                "distance": distance
            })
            
            # 在状态栏显示提示
            if self.is_drawing:
                self.status_bar.showMessage(
                    f"检测到非闭合边界，缺口距离: {distance:.2f}m | 请连接端点以闭合区域",
                    3000  # 显示3秒
                )
    
    def _throttled_update_plot(self, delay_ms=None):
        """节流更新画布（减少重绘频率，提升性能）
        
        如果正在拖拽/缩放图像，使用更长的延迟（50ms，约20fps）以减少卡顿
        否则使用较短的延迟（16ms，约60fps）
        """
        if delay_ms is None:
            # 根据是否正在拖拽/缩放图像来动态调整延迟
            if self.is_dragging_image or self.is_resizing_image:
                delay_ms = 50  # 拖拽/缩放时使用50ms延迟（约20fps），减少卡顿
            else:
                delay_ms = 16  # 正常操作使用16ms延迟（约60fps）
        
        self.pending_update = True
        if not self.update_plot_timer.isActive():
            self.update_plot_timer.start(delay_ms)
    
    def _delayed_update_plot(self):
        """延迟更新画布（由定时器触发）"""
        if self.pending_update:
            self.pending_update = False
            self.update_plot()
    
    def update_plot(self):
        """更新画布（核心修改：直接从self.lines列表绘制所有线条）"""
        # 停止节流定时器（如果正在运行）
        if self.update_plot_timer.isActive():
            self.update_plot_timer.stop()
        self.pending_update = False
        
                
        current_xlim = self.ax.get_xlim()
        current_ylim = self.ax.get_ylim()
        
        self.ax.clear()
        self.ax.grid(True, linestyle='--', alpha=0.2, color='gray')
        self.ax.set_xlabel("X (m)")
        self.ax.set_ylabel("Z (m)")
        
        # 绘制模型红色外框 - 使用点单位线宽，确保缩放时保持一致粗细（检查可见性）
        # 优先使用画布图层（stratum）的可见性，如果没有则使用_model_border_visible
        canvas_layer_visible = True
        if hasattr(self.model, 'layer_manager'):
            for layer in self.model.layer_manager.layers:
                if getattr(layer, 'layer_type', 'stratum') == 'stratum':
                    canvas_layer_visible = getattr(layer, 'visible', True)
                    break
        
        # 如果画布图层不可见，则不显示模型外框
        model_border_visible = getattr(self.model, '_model_border_visible', True)
        if canvas_layer_visible and model_border_visible:
            xmin, xmax, zmin, zmax = self.model.extent
            
            # 直接使用plot函数的linewidth参数，matplotlib默认使用点单位(1点=1/72英寸)
            # 这种单位会自动根据DPI转换为像素，在不同缩放级别下保持一致的视觉粗细
            self.ax.plot([xmin, xmax, xmax, xmin, xmin], [zmin, zmin, zmax, zmax, zmin], 
                        color='#FF0000', linewidth=1.5, alpha=0.9, linestyle='-', label='模型外框')
        
        self.ax.set_xlim(current_xlim)
        self.ax.set_ylim(current_ylim)
        
        # 绘制观测点（测点布设）
        if self.show_survey_points:
            if hasattr(self.model, 'survey_x_positions') and self.model.survey_x_positions is not None:
                x_positions = self.model.survey_x_positions
                # 如果是numpy数组，转换为列表
                if hasattr(x_positions, '__iter__') and not isinstance(x_positions, (str, bytes)):
                    x_positions = list(x_positions)
                else:
                    x_positions = []
                
                if len(x_positions) > 0:
                    xmin, xmax, zmin, zmax = self.model.extent
                    # 观测点位置：在模型外框上方（顶部，zmin上方约一个模型深度 + 3%的偏移）
                    # 整体向上移动一个模型深度（zmax - zmin）
                    survey_z = zmin + (zmax - zmin) * 1.01
                    triangle_size = (zmax - zmin) * 0.015
                    # 计算观测点三角形的范围，用于扩展画布显示范围
                    survey_z_min = survey_z + triangle_size
                    
                    # 绘制绿色向下的三角形标记（指向模型）
                    for x in x_positions:
                        # 绘制所有观测点（不限制范围，因为可能有些点在范围外但仍需要显示）
                        # 定义三角形（向下指向模型），大小约为模型深度的1.5%
                        # 三角形顶点在survey_z，底部两个点在survey_z下方
                        triangle_x = [x, x - triangle_size/2, x + triangle_size/2, x]
                        triangle_z = [survey_z, survey_z + triangle_size, survey_z + triangle_size, survey_z]
                        
                        self.ax.fill(triangle_x, triangle_z, color='green', edgecolor='darkgreen', 
                                   linewidth=1, zorder=20, alpha=0.8)
                    
                    # 扩展Y轴范围以包含观测点（如果当前范围不包含）
                    current_ylim = self.ax.get_ylim()
                    if survey_z < current_ylim[0]:
                        # 观测点在当前范围上方，扩展范围
                        new_ymin = survey_z - (zmax - zmin) * 0.1  # 额外留出10%的边距
                        self.ax.set_ylim(new_ymin, current_ylim[1])
        
        # 绘制标注线
        if hasattr(self, 'annotation_lines') and self.annotation_lines:
            for ann_line in self.annotation_lines:
                points = ann_line.get("points", [])
                if len(points) < 2:
                    continue
                
                # 绘制线条
                points_array = np.array(points)
                line_width = ann_line.get("line_width", 1)
                color = ann_line.get("color", "#000000")
                line_style = ann_line.get("line_style", "solid")
                
                # 设置线条样式
                linestyle_map = {"solid": "-", "dashed": "--", "dotted": ":"}
                linestyle = linestyle_map.get(line_style, "-")
                
                # 绘制线条
                self.ax.plot(points_array[:, 0], points_array[:, 1], 
                           color=color, linewidth=line_width, linestyle=linestyle, zorder=20)
                
                # 绘制节点标记（红色方块）
                point_size = 60
                for px, pz in points:
                    self.ax.scatter(px, pz, color='red', s=point_size, 
                                  facecolors='red', edgecolors='red', linewidth=1, marker='s', zorder=21)
                
                # 绘制箭头
                if len(points) >= 2:
                    # 起始端箭头
                    start_arrow_type = ann_line.get("start_arrow_type", "none")
                    start_arrow_size = ann_line.get("start_arrow_size", 70)
                    if start_arrow_type != "none":
                        self._draw_arrow(points[0], points[1] if len(points) > 1 else points[0],
                                       start_arrow_type, start_arrow_size, color, line_width, is_start=True)
                    
                    # 终止端箭头
                    end_arrow_type = ann_line.get("end_arrow_type", "none")
                    end_arrow_size = ann_line.get("end_arrow_size", 70)
                    if end_arrow_type != "none":
                        last_idx = len(points) - 1
                        self._draw_arrow(points[last_idx], points[last_idx - 1] if last_idx > 0 else points[last_idx],
                                       end_arrow_type, end_arrow_size, color, line_width, is_start=False)
        
        # 绘制当前正在绘制的标注线
        if self.is_drawing_annotation_line and self.current_annotation_line:
            points = self.current_annotation_line.get("points", [])
            if len(points) >= 2:
                points_array = np.array(points)
                line_width = self.current_annotation_line.get("line_width", 1)
                color = self.current_annotation_line.get("color", "#000000")
                line_style = self.current_annotation_line.get("line_style", "solid")
                
                # 设置线条样式
                linestyle_map = {"solid": "-", "dashed": "--", "dotted": ":"}
                linestyle = linestyle_map.get(line_style, "-")
                
                # 绘制线条
                self.ax.plot(points_array[:, 0], points_array[:, 1], 
                           color=color, linewidth=line_width, linestyle=linestyle, zorder=20)
                
                # 绘制节点标记（红色方块）
                point_size = 60
                for px, pz in points:
                    self.ax.scatter(px, pz, color='red', s=point_size, 
                                  facecolors='red', edgecolors='red', linewidth=1, marker='s', zorder=21)
                
                # 绘制箭头（如果有至少2个点）
                if len(points) >= 2:
                    # 起始端箭头
                    start_arrow_type = self.current_annotation_line.get("start_arrow_type", "none")
                    start_arrow_size = self.current_annotation_line.get("start_arrow_size", 70)
                    if start_arrow_type != "none":
                        self._draw_arrow(points[0], points[1] if len(points) > 1 else points[0],
                                       start_arrow_type, start_arrow_size, color, line_width, is_start=True)
                    
                    # 终止端箭头
                    end_arrow_type = self.current_annotation_line.get("end_arrow_type", "none")
                    end_arrow_size = self.current_annotation_line.get("end_arrow_size", 70)
                    if end_arrow_type != "none":
                        last_idx = len(points) - 1
                        self._draw_arrow(points[last_idx], points[last_idx - 1] if last_idx > 0 else points[last_idx],
                                       end_arrow_type, end_arrow_size, color, line_width, is_start=False)
        
        # 定义线条宽度（全局使用）
        line_width = 1.5  # 固定线条宽度
        
        # 绘制所有已完成的线条（检查可见性）
        draw_lines_visible = getattr(self.model, '_draw_lines_visible', True)
        if draw_lines_visible:
            for line in self.lines:
                # 跳过当前正在绘制的线条（后面单独处理），使用ID比较更安全
                if self.current_line and line.get("id") == self.current_line.get("id"):
                    continue
                    
                points = line.get("points", [])
                if len(points) < 2:
                    continue
                    
                try:
                    points = np.array(points)
                except Exception:
                    continue
                    
                color = line.get("color", "#FF0000")
                draw_mode = line.get("draw_mode", "polyline")
                layer = line.get("layer")
                
                # 确定线条的透明度和颜色（如果是选中的线条，高亮显示）
                # 安全地访问图层信息
                is_current_layer = False
                if hasattr(self.model, 'layer_manager') and layer:
                    try:
                        current_layer = self.model.layer_manager.get_current_layer()
                        if current_layer and hasattr(layer, 'layer_id') and hasattr(current_layer, 'layer_id'):
                            is_current_layer = (layer.layer_id == current_layer.layer_id)
                    except Exception:
                        pass
                
                is_selected_for_move = (self.is_moving_line and line == self.selected_line_for_move)
                # 检查是否是当前选中的线条（通过current_line_id判断）
                is_selected_line = (self.current_line_id != -1 and line.get("id") == self.current_line_id)
                
                if is_selected_for_move or is_selected_line:
                    # 选中的线条用黄色高亮显示，线宽更粗
                    highlight_color = 'yellow'
                    highlight_width = line_width * 2
                    highlight_alpha = 1.0
                else:
                    highlight_color = color
                    highlight_width = line_width
                    highlight_alpha = 1.0 if is_current_layer else 0.5
                
                try:
                    # 根据线条的绘制模式绘制
                    # 线条使用较低的zorder（10），确保图像图层（zorder=100）可以挡住它
                    line_zorder = 10
                    if draw_mode == "polyline":
                        # 绘制折线
                        self.ax.plot(points[:,0], points[:,1], 
                                            color=highlight_color, linewidth=highlight_width, alpha=highlight_alpha, zorder=line_zorder)
                    elif draw_mode == "b-spline":
                        # 绘制B-Spline曲线
                        x_new, z_new = b_spline(points, num_samples=200, closed=False)
                        self.ax.plot(x_new, z_new, 
                                            color=highlight_color, linewidth=highlight_width, alpha=highlight_alpha, zorder=line_zorder)
                except Exception as e:
                    # 如果绘制出错，回退到简单的折线绘制
                    self.ax.plot(points[:,0], points[:,1], 
                                        color=highlight_color, linewidth=highlight_width, alpha=highlight_alpha)
        
        # 绘制非闭合边界提示（红色虚线）
        # 注意：绘制模式下不显示，避免干扰
        if self.show_gap_hints and self.gap_hint_lines and not self.is_drawing:
            for gap_line in self.gap_hint_lines:
                start = gap_line["start"]
                end = gap_line["end"]
                # 绘制红色虚线，表示缺口
                self.ax.plot(
                    [start[0], end[0]], 
                    [start[1], end[1]], 
                    color='red', 
                    linestyle='--', 
                    linewidth=2, 
                    alpha=0.7,
                    zorder=100,  # 确保在最上层
                    label='缺口提示'
                )
                # 在中间位置显示提示文字
                mid_x = (start[0] + end[0]) / 2
                mid_z = (start[1] + end[1]) / 2
                distance = gap_line.get("distance", 0)
                self.ax.text(
                    mid_x, mid_z, 
                    f"缺口: {distance:.1f}m", 
                    color='red', 
                    fontsize=8,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.7),
                    zorder=101
                )
        
        # 绘制当前正在绘制的线条
        if self.current_line and len(self.current_line["points"]) > 0:
            current_points = np.array(self.current_line["points"])
            color = self.current_line["color"]
            draw_mode = self.current_line["draw_mode"]
            
            # 绘制节点（仅在绘制模式或编辑模式下）
            if self.is_drawing or self.is_editing:
                point_size = 40  # 固定节点大小
                selected_point_size = 60  # 固定选中节点大小
                
                for idx, (px, pz) in enumerate(current_points):
                    if idx == self.selected_point_idx:
                        self.ax.scatter(px, pz, color='yellow', s=selected_point_size, 
                                    edgecolors='red', linewidth=2, marker='s')
                    else:
                        self.ax.scatter(px, pz, color='red', s=point_size, 
                                    facecolors='none', edgecolors='red', linewidth=2, marker='s')
            
            # 绘制线条
            # 当前正在绘制的线条使用较低的zorder（10），确保图像图层可以挡住它
            line_zorder = 10
            if len(current_points) >= 2:
                try:
                    if draw_mode == "polyline":
                        # 绘制折线
                        self.ax.plot(current_points[:,0], current_points[:,1], 
                                    color=color, linewidth=line_width, alpha=1.0, zorder=line_zorder)
                    elif draw_mode == "b-spline":
                        # 绘制B-Spline曲线
                        x_new, z_new = b_spline(current_points, num_samples=200, closed=False)
                        self.ax.plot(x_new, z_new, 
                                    color=color, linewidth=line_width, alpha=1.0, zorder=line_zorder)
                except Exception as e:
                    # 如果绘制出错，回退到简单的折线绘制
                    self.ax.plot(current_points[:,0], current_points[:,1], 
                                color=color, linewidth=line_width, alpha=1.0)
        
        # 绘制所有图层
        current_layer = self.model.layer_manager.get_current_layer()
        current_layer_id = current_layer.layer_id if current_layer else None
        
        for layer in self.model.layer_manager.layers:
            if len(layer.points) > 0:
                points = np.array(layer.points)
                is_current_layer = layer.layer_id == current_layer_id
                
                # 节点大小固定，确保在任何缩放级别下视觉效果一致
                point_size = 40  # 减小节点大小
                selected_point_size = 60  # 减小选中节点大小
                
                # 显示当前图层节点（只显示当前正在绘制的线条的节点，不显示已退出绘制模式的线条的节点）
                if is_current_layer:
                    # 显示节点的条件：仅在绘制模式或编辑模式下，且只显示当前线条的节点
                    # 不显示图层的所有点，因为图层可能包含多条已完成的线条
                    should_show_nodes = (self.is_drawing or self.is_editing) and self.current_line is not None
                    
                    if should_show_nodes:
                        # 只显示当前线条的节点，不显示图层中其他已完成线条的节点
                        current_line_points = np.array(self.current_line["points"])
                        for idx, (px, pz) in enumerate(current_line_points):
                            if idx == self.selected_point_idx:
                                self.ax.scatter(px, pz, color='yellow', s=selected_point_size, 
                                            edgecolors='red', linewidth=2, marker='s')
                            else:
                                self.ax.scatter(px, pz, color='red', s=point_size, 
                                            facecolors='none', edgecolors='red', linewidth=2, marker='s')
                
                # 绘制线条 - 固定宽度，确保在任何缩放级别下视觉效果一致
                line_width = 1.5  # 固定线条宽度，设置为较小的值
                if len(points) >= 2:
                    layer_color = getattr(layer, 'color', 'gray') if not is_current_layer else getattr(layer, 'color', 'red')
                    layer_alpha = 0.5 if not is_current_layer else 1.0
                    
                    # 绘制线条 - 根据线条类型分别处理
                    # 对于当前图层的当前线条
                    if is_current_layer and self.current_line:
                        plot_points = np.array(self.current_line["points"])
                        line_draw_mode = self.current_line["draw_mode"]
                    else:
                        # 对于普通图层的线条（这里需要注意：线条数据应该存储在线条对象中，而不是图层中）
                        # 由于当前实现中线条数据同时存储在self.lines和图层的points中，
                        # 我们需要确保正确获取线条的绘制模式
                        plot_points = np.array(layer.points)
                        # 尝试从当前线条中获取绘制模式（如果有匹配的线条）
                        line_draw_mode = None
                        for line in self.lines:
                            if line["layer"] == layer and len(line["points"]) == len(layer.points):
                                line_draw_mode = line["draw_mode"]
                                break
                        # 如果没有找到匹配的线条，使用图层的draw_mode
                        if line_draw_mode is None:
                            line_draw_mode = getattr(layer, 'draw_mode', self.draw_mode)
                    
                    # 确保layer_color变量在异常处理中也能使用
                    fallback_layer_color = getattr(layer, 'color', 'gray') if not is_current_layer else getattr(layer, 'color', 'red')
                    fallback_layer_alpha = 0.5 if not is_current_layer else 1.0
                    
                    try:
                        # 绘制基础线条
                        if line_draw_mode == "polyline" or len(plot_points) < 2:
                            # 折线模式或点数不足时使用线性绘制
                            self.ax.plot(plot_points[:,0], plot_points[:,1], 
                                        color=layer_color, 
                                        linewidth=line_width, alpha=layer_alpha)
                        elif line_draw_mode == "b-spline":
                            # 使用B-Spline曲线绘制
                            x_new, z_new = b_spline(plot_points, num_samples=200, closed=False)
                            self.ax.plot(x_new, z_new, 
                                        color=layer_color, 
                                        linewidth=line_width, alpha=layer_alpha)
                        else:
                            # 兼容其他曲线模式
                            x = plot_points[:, 0]
                            z = plot_points[:, 1]
                            t = np.linspace(0, 1, len(plot_points))
                            t_new = np.linspace(0, 1, max(50, len(x) * 10))
                            
                            if len(x) >= 3:
                                akima_x = Akima1DInterpolator(t, x)
                                akima_z = Akima1DInterpolator(t, z)
                                x_new = akima_x(t_new)
                                z_new = akima_z(t_new)
                                x_min, x_max = np.min(x), np.max(x)
                                z_min, z_max = np.min(z), np.max(z)
                                x_new = np.clip(x_new, x_min, x_max)
                                z_new = np.clip(z_new, z_min, z_max)
                                self.ax.plot(x_new, z_new, 
                                            color=layer_color, 
                                            linewidth=line_width, alpha=layer_alpha)
                            else:
                                self.ax.plot(plot_points[:,0], plot_points[:,1], 
                                            color=layer_color, 
                                            linewidth=line_width, alpha=layer_alpha)
                        
                        # 线上拖拽时绘制临时拖拽点
                        if is_current_layer and self.is_dragging_on_line and hasattr(self, 'drag_line_start') and self.drag_line_start:
                            # 绘制临时拖拽点
                            temp_point_size = max(15, min(250, 60 * self.scale_factor))
                            self.ax.scatter(self.drag_line_start[0], self.drag_line_start[1], 
                                        color='yellow', s=temp_point_size, 
                                        edgecolors='red', linewidth=2, marker='o')
                    except Exception as e:
                        # 使用fallback值确保变量已定义
                        self.ax.plot(points[:,0], points[:,1], 
                                    color=fallback_layer_color, 
                                    linewidth=line_width, alpha=fallback_layer_alpha)
        
        # 绘制块体标注（检查可见性）
        if hasattr(self.model, '_block_annotation_visible') and not self.model._block_annotation_visible:
            pass  # 块体标注图层隐藏，跳过绘制
        elif hasattr(self.model, 'block_annotations') and self.model.block_annotations:
            for idx, annotation in enumerate(self.model.block_annotations):
                pos = annotation.get("position", [0, 0])
                # 如果没有text_position，使用默认偏移计算
                if "text_position" not in annotation:
                    xmin, xmax, zmin, zmax = self.model.extent
                    range_size = max(xmax - xmin, zmax - zmin)
                    text_offset = range_size * 0.02
                    text_pos = [pos[0], pos[1] + text_offset]
                    annotation["text_position"] = text_pos  # 保存默认值
                else:
                    text_pos = annotation.get("text_position", pos)
                
                block_name = annotation.get("block_name", "")
                font = annotation.get("font", "Times New Roman")
                font_size = annotation.get("font_size", 10)
                draw_line = annotation.get("draw_line", False)
                
                marker_x, marker_z = pos[0], pos[1]
                text_x, text_z = text_pos[0], text_pos[1]
                
                # 查找块体的颜色
                block_color = (255, 255, 0)  # 默认黄色
                if hasattr(self.model, 'blocks'):
                    for block in self.model.blocks:
                        if block.get("name") == block_name:
                            block_color = block.get("color", (255, 255, 0))
                            break
                
                # 绘制颜色标记（方块）- 去掉黑色外框
                color_rgb = tuple(c / 255.0 for c in block_color)  # 转换为0-1范围
                # 使用Rectangle绘制方块，确保没有边框
                # 计算方块大小（基于数据坐标）
                xmin, xmax, zmin, zmax = self.model.extent
                range_size = max(xmax - xmin, zmax - zmin)
                square_size = range_size * 0.015  # 方块大小为模型范围的1.5%
                square = Rectangle((marker_x - square_size/2, marker_z - square_size/2), 
                                  square_size, square_size,
                                  facecolor=color_rgb, edgecolor='none', 
                                  linewidth=0, zorder=10)
                self.ax.add_patch(square)
                
                # 绘制文本标注（使用单独的文字位置，无外框）
                self.ax.text(text_x, text_z, block_name, fontsize=font_size, 
                           fontfamily=font, ha='center', va='bottom',
                           zorder=11)
                
                # 如果启用连接线，绘制从颜色方块到文字的连接线
                if draw_line:
                    self.ax.plot([marker_x, text_x], [marker_z, text_z], color='black', linewidth=1, 
                               linestyle='--', alpha=0.5, zorder=9)
        
        # 绘制块体区域填充（检查可见性）
        if hasattr(self.model, '_block_fill_visible') and not self.model._block_fill_visible:
            pass  # 块体填充图层隐藏，跳过绘制
        elif hasattr(self, 'region_fills') and self.region_fills:
            # 只在区域数量较少时输出详细信息，避免大量输出
            if len(self.region_fills) <= 20:
                print(f"准备绘制 {len(self.region_fills)} 个区域填充")
            else:
                print(f"准备绘制 {len(self.region_fills)} 个区域填充（区域数量较多，仅输出汇总信息）")
            for idx, fill_data in enumerate(self.region_fills):
                try:
                    boundary = fill_data["boundary"]
                    color = fill_data["color"]
                    block_name = fill_data.get("block_name", "未知")
                    
                    # 确保boundary是numpy数组
                    if not isinstance(boundary, np.ndarray):
                        boundary = np.array(boundary)
                    
                    # 检查边界数据格式
                    if boundary.ndim != 2 or boundary.shape[1] < 2:
                        print(f"区域 {idx+1} ({block_name}) 边界格式错误: ndim={boundary.ndim}, shape={boundary.shape}")
                        continue
                    
                    if len(boundary) < 3:
                        print(f"区域 {idx+1} ({block_name}) 边界点数太少: {len(boundary)}")
                        continue
                    
                    # 转换为0-1范围的RGB
                    if isinstance(color, (list, tuple)) and len(color) >= 3:
                        # 确保颜色值在0-255范围
                        if all(0 <= c <= 1 for c in color[:3]):
                            # 如果已经是0-1范围，直接使用
                            color_rgb = tuple(color[:3])
                        else:
                            # 如果是0-255范围，转换为0-1
                            color_rgb = tuple(c / 255.0 for c in color[:3])
                    else:
                        color_rgb = (0.8, 0.8, 0.8)  # 默认灰色
                    
                    # 确保闭合（首尾相连）
                    if len(boundary) > 0:
                        first_pt = boundary[0]
                        last_pt = boundary[-1]
                        if not np.allclose(first_pt[:2], last_pt[:2], atol=1e-3):
                            closed_boundary = np.vstack([boundary, boundary[0:1]])
                        else:
                            closed_boundary = boundary
                        
                        # 提取X和Z坐标
                        x_coords = closed_boundary[:, 0]
                        z_coords = closed_boundary[:, 1] if closed_boundary.shape[1] >= 2 else closed_boundary[:, 0]
                        
                        # 检查坐标是否有效
                        if np.any(np.isnan(x_coords)) or np.any(np.isnan(z_coords)) or \
                           np.any(np.isinf(x_coords)) or np.any(np.isinf(z_coords)):
                            print(f"区域 {idx+1} ({block_name}) 坐标包含NaN或Inf，跳过绘制")
                            continue
                        
                        # 只在区域数量较少（<=20）时才输出每个区域的详细信息
                        if len(self.region_fills) <= 20:
                            print(f"绘制区域 {idx+1} ({block_name}): 边界点数={len(closed_boundary)}, 颜色RGB={color_rgb}, X范围=[{x_coords.min():.1f}, {x_coords.max():.1f}], Z范围=[{z_coords.min():.1f}, {z_coords.max():.1f}]")
                        elif idx == 0:
                            # 区域数量多时，只输出第一个区域的信息作为示例
                            print(f"绘制区域 1/{len(self.region_fills)} ({block_name}): 边界点数={len(closed_boundary)}, X范围=[{x_coords.min():.1f}, {x_coords.max():.1f}], Z范围=[{z_coords.min():.1f}, {z_coords.max():.1f}] ... (省略其他{len(self.region_fills)-1}个区域)")
                        
                        # 绘制填充区域（去掉黑色边界线）
                        # 使用alpha=1.0避免混色，使用递增的zorder确保后绘制的区域（小区域）覆盖先绘制的区域（大区域）
                        fill_zorder = 2 + idx  # 索引越大，zorder越高，越在上层
                        try:
                            # 检查是否有孔洞（内环）
                            has_holes = fill_data.get("has_holes", False)
                            inner_boundaries = fill_data.get("inner_boundaries", [])
                            
                            # 如果有shapely多边形且它有interiors，优先使用interiors（最准确）
                            # 从self.closed_regions获取对应的region数据
                            if idx < len(self.closed_regions):
                                region = self.closed_regions[idx]
                                poly = region.get("shapely_polygon")
                                if poly and hasattr(poly, 'interiors') and poly.interiors and len(poly.interiors) > 0:
                                    has_holes = True
                                    # 从poly.interiors获取内环坐标
                                    inner_boundaries = []
                                    for interior in poly.interiors:
                                        interior_coords = list(interior.coords)
                                        # 移除重复的最后一个点（如果存在）
                                        if len(interior_coords) > 1 and interior_coords[0] == interior_coords[-1]:
                                            interior_coords = interior_coords[:-1]
                                        # 转换为numpy数组格式
                                        inner_boundaries.append(np.array([[float(c[0]), float(c[1])] for c in interior_coords]))
                                    print(f"  从shapely多边形获取内环: 孔洞数={len(inner_boundaries)}")
                            
                            if has_holes and inner_boundaries:
                                # 带孔洞的多边形：使用matplotlib的Path和PathPatch来绘制
                                
                                # 创建外环路径
                                vertices = closed_boundary.tolist()
                                codes = [Path.MOVETO] + [Path.LINETO] * (len(vertices) - 2) + [Path.CLOSEPOLY]
                                
                                # 添加内环（孔洞）路径
                                for inner_boundary in inner_boundaries:
                                    if len(inner_boundary) >= 3:
                                        # 确保内环闭合
                                        inner_vertices = inner_boundary.tolist()
                                        if len(inner_vertices) > 0:
                                            first = inner_vertices[0]
                                            last = inner_vertices[-1]
                                            if abs(first[0] - last[0]) > 1e-6 or abs(first[1] - last[1]) > 1e-6:
                                                inner_vertices.append(first)
                                        
                                        vertices.extend(inner_vertices)
                                        inner_codes = [Path.MOVETO] + [Path.LINETO] * (len(inner_vertices) - 2) + [Path.CLOSEPOLY]
                                        codes.extend(inner_codes)
                                
                                # 创建路径并绘制
                                path = Path(vertices, codes)
                                patch = PathPatch(path, facecolor=color_rgb, edgecolor='none', zorder=fill_zorder)
                                self.ax.add_patch(patch)
                                print(f"  带孔洞区域: 外环点数={len(closed_boundary)}, 孔洞数={len(inner_boundaries)}")
                            else:
                                # 普通多边形：直接使用fill
                                self.ax.fill(x_coords, z_coords, 
                                           color=color_rgb, alpha=1.0, zorder=fill_zorder, edgecolor='none')
                        except Exception as fill_error:
                            print(f"区域 {idx+1} ({block_name}) fill()调用失败: {fill_error}")
                            # 如果fill失败，尝试使用plot绘制边界
                            try:
                                self.ax.plot(x_coords, z_coords, color=color_rgb, linewidth=2, zorder=2)
                            except:
                                pass
                except Exception as e:
                    # 如果绘制出错，打印错误信息
                    # 错误信息总是输出，但简化格式
                    if len(self.region_fills) <= 20:
                        print(f"绘制区域 {idx+1} 时出错: {e}")
                    else:
                        print(f"绘制区域 {idx+1}/{len(self.region_fills)} 时出错: {e}")
                    traceback.print_exc()
                    continue
        
        # 绘制网格（检查可见性）
        if hasattr(self.model, '_mesh_visible') and not self.model._mesh_visible:
            pass  # 网格图层隐藏，跳过绘制
        elif self.model.mesh and hasattr(self.model.mesh, 'extract_all_edges'):
            try:
                edges = self.model.mesh.extract_all_edges()
                if edges.n_points > 0:
                    edge_lines = edges.lines
                    edge_points = edges.points
                    # 批量收集所有边的坐标，使用 LineCollection 提升性能
                    segments = []
                    i = 0
                    while i < len(edge_lines):
                        n_pts = edge_lines[i]
                        if n_pts == 2 and i + 2 < len(edge_lines):
                            idx1 = edge_lines[i + 1]
                            idx2 = edge_lines[i + 2]
                            if idx1 < len(edge_points) and idx2 < len(edge_points):
                                p1 = edge_points[idx1]
                                p2 = edge_points[idx2]
                                segments.append([(p1[0], p1[2]), (p2[0], p2[2])])
                        i += n_pts + 1
                    if segments:
                        from matplotlib.collections import LineCollection
                        lc = LineCollection(segments, colors='black', linewidths=0.5, alpha=0.7, zorder=15)
                        self.ax.add_collection(lc)
            except Exception as e:
                print(f"  绘制网格时出错: {e}")
        
        # 绘制新建图层类型（图像、等值线、比例尺、图例）
        # 注意：按照layer_manager.layers的反向顺序绘制，这样列表前面的图层会遮挡后面的图层
        # 即：列表第1位的图层最后绘制，显示在最上层
        if hasattr(self.model, 'layer_manager'):
            # 反向遍历，确保列表中排在前面的图层绘制在后面（显示在上层）
            for layer in reversed(self.model.layer_manager.layers):
                if not getattr(layer, 'visible', True):
                    continue
                
                layer_type = getattr(layer, 'layer_type', '')
                if layer_type == 'image':
                    self._draw_image_layer(layer)
                elif layer_type == 'contour':
                    self._draw_contour_layer(layer)
                elif layer_type == 'scale':
                    self._draw_scale_layer(layer)
                elif layer_type == 'legend':
                    self._draw_legend_layer(layer)
        
        if hasattr(self.fig.canvas, 'toolbar') and self.fig.canvas.toolbar is not None:
            self.fig.canvas.toolbar.pack_forget()
        
        self.canvas.draw()

    def _draw_image_layer(self, layer):
        """绘制图像图层（优化：降低分辨率以提升性能）"""
        try:
            image_file = getattr(layer, 'image_file', None)
            if not image_file:
                return
            
            if not os.path.exists(image_file):
                return
            
            # 检查缓存
            if image_file in self.image_cache:
                img = self.image_cache[image_file]
            else:
                # 读取原始图像
                original_img = imread(image_file)
                img_height, img_width = original_img.shape[:2]
                
                # 如果图像太大，进行降采样
                if img_height > self.max_image_size[1] or img_width > self.max_image_size[0]:
                    # 计算缩放比例
                    scale = min(self.max_image_size[0] / img_width, self.max_image_size[1] / img_height)
                    new_width = int(img_width * scale)
                    new_height = int(img_height * scale)
                    
                    # 使用PIL进行高质量降采样
                    try:
                        # 处理图像格式（确保是uint8）
                        if original_img.max() <= 1.0:
                            pil_img = Image.fromarray((original_img * 255).astype(np.uint8))
                        else:
                            pil_img = Image.fromarray(original_img.astype(np.uint8))
                        pil_img = pil_img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                        if original_img.max() <= 1.0:
                            img = np.array(pil_img) / 255.0
                        else:
                            img = np.array(pil_img)
                    except ImportError:
                        # 如果PIL不可用，使用简单的数组切片降采样
                        step_x = max(1, img_width // new_width)
                        step_y = max(1, img_height // new_height)
                        img = original_img[::step_y, ::step_x]
                    except Exception as e:
                        # 降采样失败，使用原始图像
                        img = original_img
                    
                    # 缓存降采样后的图像
                    self.image_cache[image_file] = img
                else:
                    img = original_img
                    self.image_cache[image_file] = img
            
            img_height, img_width = img.shape[:2]  # 获取图像的像素尺寸
            
            min_x = getattr(layer, 'min_x', 0.0)
            max_z = getattr(layer, 'max_z', 0.0)
            width = getattr(layer, 'width', 0.0)
            depth = getattr(layer, 'depth', 0.0)
            
            # 如果宽度或深度为0，使用默认值（基于图像宽高比和模型范围）
            if width <= 0 or depth <= 0:
                xmin, xmax, zmin, zmax = self.model.extent
                model_width = xmax - xmin
                model_depth = zmax - zmin
                
                # 保持图像宽高比，默认占模型范围的30%
                aspect_ratio = img_width / img_height
                default_size = min(model_width, model_depth) * 0.3
                
                if width <= 0:
                    if depth > 0:
                        width = depth * aspect_ratio
                    else:
                        width = default_size
                
                if depth <= 0:
                    if width > 0:
                        depth = width / aspect_ratio
                    else:
                        depth = default_size
                
                # 如果min_x和max_z也为0，设置默认位置（画布中心偏上）
                if min_x == 0.0 and max_z == 0.0:
                    min_x = xmin + (model_width - width) / 2
                    max_z = zmax - (model_depth - depth) / 4  # 偏上一点
                    layer.min_x = min_x
                    layer.max_z = max_z
                
                # 保存计算出的默认值
                layer.width = width
                layer.depth = depth
            
            # 计算图像位置（注意：imshow的extent参数是[left, right, bottom, top]）
            # 我们的坐标系统：min_x是左边界，min_x+width是右边界，max_z-depth是下边界，max_z是上边界
            # 使用高zorder确保图像图层在最上层（会遮挡其他图层）
            # 如果图像图层排第1位，使用更高的zorder（100），确保它在最上层
            topmost_image_layer = self._get_topmost_image_layer()
            if layer == topmost_image_layer:
                # 排第1位的图像图层使用最高zorder，确保在最上层，挡住其他图层
                image_zorder = 100
            else:
                # 非第1位的图像图层使用较低的zorder，会被其他图层遮挡
                image_zorder = 50
            # 性能优化：如果正在拖拽/缩放，使用更快的插值方法
            interpolation = 'nearest' if self.is_dragging_or_resizing else 'bilinear'
            
            self.ax.imshow(img, extent=[min_x, min_x + width, max_z - depth, max_z], 
                          aspect='auto', alpha=0.8, zorder=image_zorder,
                          interpolation=interpolation,  # 拖拽/缩放时使用'nearest'（最快），否则使用'bilinear'（更平滑）
                          origin='upper')  # 图像的origin是'upper'，这样max_z对应图像顶部
            
            # 只有排在第一位的图像图层才显示选中边框和控制点
            # 注意：不要自动选中图像图层，只有在用户明确点击时才选中
            topmost_image_layer = self._get_topmost_image_layer()
            
            # 绘制时验证：如果当前选中的图层不是排第一位的，清除选中状态和所有编辑状态
            if self.selected_image_layer:
                if not topmost_image_layer or self.selected_image_layer != topmost_image_layer:
                    # 清除选中状态和所有编辑操作状态
                    self.selected_image_layer = None
                    self.is_dragging_image = False
                    self.is_resizing_image = False
                    self.image_drag_start_pos = None
                    self.image_resize_corner = None
                    self.image_original_params = None
            
            # 只有排在第一位的图像图层才显示选中边框和控制点，且不在绘制模式下
            if layer == topmost_image_layer and not self.is_drawing:
                # 如果用户已经选中了这个图层，才显示选中边框和控制点
                if self.selected_image_layer == layer:
                    self._draw_image_selection_border(layer, min_x, max_z, width, depth)
            
            # 移除频繁的打印输出以提升性能
            # print(f"成功绘制图像图层 '{getattr(layer, 'name', '未知')}': {image_file}, 位置: X[{min_x}, {min_x+width}], Z[{max_z-depth}, {max_z}]")
        except Exception as e:
            print(f"绘制图像图层失败: {e}")
            traceback.print_exc()
    
    def _draw_image_selection_border(self, layer, min_x, max_z, width, depth):
        """绘制选中图像的边框和控制点（每边3个点，共12个控制点）"""
        
        max_x = min_x + width
        min_z = max_z - depth
        
        # 绘制边框（实线，线宽更细）
        border_rect = Rectangle((min_x, min_z), width, depth, 
                               linewidth=1, edgecolor='blue', 
                               facecolor='none', linestyle='-', zorder=100)
        self.ax.add_patch(border_rect)
        
        # 控制点大小
        point_size = max(width, depth) * 0.01  # 控制点大小（1%）
        
        # 每边3个点，共12个控制点
        # 上边：从左到右
        top_points = [
            (min_x, max_z, 'tl'),  # 左上角
            (min_x + width / 2, max_z, 'tm'),  # 上边中点
            (max_x, max_z, 'tr'),  # 右上角
        ]
        # 右边：从上到下
        right_points = [
            (max_x, max_z, 'tr'),  # 右上角（已在上边）
            (max_x, max_z - depth / 2, 'rm'),  # 右边中点
            (max_x, min_z, 'br'),  # 右下角
        ]
        # 下边：从右到左
        bottom_points = [
            (max_x, min_z, 'br'),  # 右下角（已在右边）
            (min_x + width / 2, min_z, 'bm'),  # 下边中点
            (min_x, min_z, 'bl'),  # 左下角
        ]
        # 左边：从下到上
        left_points = [
            (min_x, min_z, 'bl'),  # 左下角（已在下边）
            (min_x, max_z - depth / 2, 'lm'),  # 左边中点
            (min_x, max_z, 'tl'),  # 左上角（已在上边）
        ]
        
        # 合并所有控制点（去重，因为角点会重复）
        all_points = []
        seen = set()
        for points_list in [top_points, right_points, bottom_points, left_points]:
            for x, z, label in points_list:
                key = (round(x, 6), round(z, 6))  # 使用坐标作为键去重
                if key not in seen:
                    seen.add(key)
                    all_points.append((x, z, label))
        
        # 绘制所有控制点
        for x, z, label in all_points:
            circle = Circle((x, z), point_size, color='blue', 
                           fill=True, zorder=101)
            self.ax.add_patch(circle)
    
    def _get_topmost_layer(self):
        """获取排第1位的可编辑图层（图层列表中的第一个图层）
        
        只有排第1位的图层可以操作编辑。
        图层列表的顺序 = 画布显示顺序（第1位在最上层）
        """
        if not hasattr(self.model, 'layer_manager'):
            return None
        
        layer_manager = self.model.layer_manager
        all_layers = layer_manager.layers
        
        if len(all_layers) == 0:
            return None
        
        # 返回第一个图层（排第1位）
        return all_layers[0] if all_layers else None
    
    def _is_layer_topmost(self, layer):
        """检查图层是否是排第1位的（可编辑）"""
        topmost_layer = self._get_topmost_layer()
        return layer == topmost_layer
    
    def _get_topmost_image_layer(self):
        """获取可编辑的图像图层（必须是图层列表中的第一个图像图层）"""
        if not hasattr(self.model, 'layer_manager'):
            return None
        
        layer_manager = self.model.layer_manager
        all_layers = layer_manager.layers
        
        if len(all_layers) == 0:
            return None
        
        # 找到第一个图像类型的图层（在图层列表中排第一的图像图层）
        for layer in all_layers:
            layer_type = getattr(layer, 'layer_type', 'stratum')
            if layer_type == 'image' and getattr(layer, 'visible', True):
                # 这是第一个图像图层，检查它是否真的是排第1位
                if self._is_layer_topmost(layer):
                    return layer
                # 如果不是排第1位，返回None（不能被编辑）
                return None
        
        # 如果没有找到图像图层，返回None
        return None
    
    def _can_edit_draw_lines(self):
        """检查绘制线条图层是否可以编辑（只有排第1位时可以编辑）"""
        # 检查"绘制线条图层"是否在图层列表中排第1位
        # 如果"绘制线条图层"的位置是0或None（表示在所有自定义图层之后），则不能编辑
        if not hasattr(self.model, '_draw_lines_layer_position'):
            return False
        
        draw_lines_position = self.model._draw_lines_layer_position
        # 如果位置是0，说明"绘制线条图层"排第1位，可以编辑
        return draw_lines_position == 0
    
    def _point_in_image_layer(self, x, z, layer):
        """检测点是否在图像图层范围内"""
        min_x = getattr(layer, 'min_x', 0.0)
        max_z = getattr(layer, 'max_z', 0.0)
        width = getattr(layer, 'width', 0.0)
        depth = getattr(layer, 'depth', 0.0)
        
        max_x = min_x + width
        min_z = max_z - depth
        
        return min_x <= x <= max_x and min_z <= z <= max_z
    
    def _get_resize_corner(self, x, z, layer):
        """检测鼠标是否在控制点附近，返回控制点标识（每边3个点：'tl', 'tm', 'tr', 'rm', 'br', 'bm', 'bl', 'lm'）或None"""
        min_x = getattr(layer, 'min_x', 0.0)
        max_z = getattr(layer, 'max_z', 0.0)
        width = getattr(layer, 'width', 0.0)
        depth = getattr(layer, 'depth', 0.0)
        
        max_x = min_x + width
        min_z = max_z - depth
        
        # 控制点检测阈值（1.5%的最大尺寸）
        threshold = max(width, depth) * 0.015
        
        # 每边3个控制点，共8个唯一控制点（4个角点 + 4个边中点）
        control_points = [
            (min_x, max_z, 'tl'),  # 左上角
            (min_x + width / 2, max_z, 'tm'),  # 上边中点
            (max_x, max_z, 'tr'),  # 右上角
            (max_x, max_z - depth / 2, 'rm'),  # 右边中点
            (max_x, min_z, 'br'),  # 右下角
            (min_x + width / 2, min_z, 'bm'),  # 下边中点
            (min_x, min_z, 'bl'),  # 左下角
            (min_x, max_z - depth / 2, 'lm'),  # 左边中点
        ]
        
        # 检查每个控制点
        for point_x, point_z, point_label in control_points:
            dist = np.sqrt((x - point_x)**2 + (z - point_z)**2)
            if dist < threshold:
                return point_label
        
        return None
    
    def _draw_contour_layer(self, layer):
        """绘制等值线图层"""
        try:
            grid_file = getattr(layer, 'grid_file', None)
            if not grid_file or not os.path.exists(grid_file):
                return
            
            # TODO: 实现等值线绘制
            # 这里需要读取网格文件并绘制等值线
            print(f"等值线图层绘制功能待实现: {grid_file}")
        except Exception as e:
            print(f"绘制等值线图层失败: {e}")
    
    def _draw_scale_layer(self, layer):
        """绘制比例尺图层"""
        try:
            unit_length = getattr(layer, 'unit_length', 300)
            segments = getattr(layer, 'segments', 4)
            
            xmin, xmax, zmin, zmax = self.model.extent
            # 在右下角绘制比例尺
            scale_x = xmax - (xmax - xmin) * 0.15
            scale_z = zmin + (zmax - zmin) * 0.05
            
            total_length = unit_length * segments
            # 绘制比例尺
            for i in range(segments + 1):
                x = scale_x + (total_length / segments) * i
                self.ax.plot([x, x], [scale_z, scale_z - (zmax - zmin) * 0.01], 
                           color='black', linewidth=1.5, zorder=100)
            
            self.ax.plot([scale_x, scale_x + total_length], [scale_z, scale_z], 
                        color='black', linewidth=2, zorder=100)
            # 添加标签
            self.ax.text(scale_x + total_length / 2, scale_z - (zmax - zmin) * 0.02, 
                        f'{total_length}m', ha='center', va='top', fontsize=8, zorder=100)
        except Exception as e:
            print(f"绘制比例尺图层失败: {e}")
    
    def _draw_legend_layer(self, layer):
        """绘制图例图层"""
        try:
            columns = getattr(layer, 'columns', 1)
            
            xmin, xmax, zmin, zmax = self.model.extent
            # 在右上角绘制图例
            legend_x = xmax - (xmax - xmin) * 0.15
            legend_z = zmax - (zmax - zmin) * 0.1
            
            # 根据块体数据绘制图例
            if hasattr(self.model, 'blocks') and self.model.blocks:
                block_height = (zmax - zmin) * 0.03
                for i, block in enumerate(self.model.blocks[:columns * 5]):  # 最多显示5行
                    row = i // columns
                    col = i % columns
                    block_color = block.get('color', (255, 255, 0))
                    color_rgb = tuple(c / 255.0 for c in block_color[:3])
                    block_name = block.get('name', '未知')
                    
                    y_pos = legend_z - row * block_height * 1.2
                    x_pos = legend_x + col * (xmax - xmin) * 0.08
                    
                    # 绘制颜色方块
                    square = Rectangle((x_pos, y_pos - block_height), 
                                      (xmax - xmin) * 0.02, block_height,
                                      facecolor=color_rgb, edgecolor='black', 
                                      linewidth=0.5, zorder=100)
                    self.ax.add_patch(square)
                    # 添加标签
                    self.ax.text(x_pos + (xmax - xmin) * 0.025, y_pos - block_height / 2, 
                                block_name, fontsize=8, va='center', zorder=100)
        except Exception as e:
            print(f"绘制图例图层失败: {e}")

    def _draw_arrow(self, point, next_point, arrow_type, arrow_size, color, line_width, is_start=True):
        """绘制箭头
        Args:
            point: 箭头所在位置 [x, z]
            next_point: 下一个点（用于确定箭头方向）[x, z]
            arrow_type: 箭头类型 "none", "simple", "filled"
            arrow_size: 箭头尺寸
            color: 箭头颜色
            line_width: 线条宽度
            is_start: 是否为起始端（True表示起始端，False表示终止端）
        """
        if arrow_type == "none":
            return
        
        # 计算箭头方向
        dx = next_point[0] - point[0]
        dz = next_point[1] - point[1]
        length = math.sqrt(dx*dx + dz*dz)
        if length < 1e-6:
            return  # 两个点太近，无法确定方向
        
        # 归一化方向向量
        dx_norm = dx / length
        dz_norm = dz / length
        
        # 计算箭头大小（转换为数据坐标）
        xmin, xmax, zmin, zmax = self.model.extent
        range_size = max(xmax - xmin, zmax - zmin)
        arrow_pixel_size = (arrow_size / 100.0) * range_size * 0.03  # 转换为数据坐标
        
        # 箭头角度（45度）
        angle = math.radians(45)
        cos_angle = math.cos(angle)
        sin_angle = math.sin(angle)
        
        # 计算箭头方向（如果是起始端，箭头指向next_point；如果是终止端，箭头指向point）
        if is_start:
            # 起始端：箭头指向next_point方向
            arrow_dir_x = dx_norm
            arrow_dir_z = dz_norm
        else:
            # 终止端：箭头指向point方向（与线条方向相反）
            arrow_dir_x = -dx_norm
            arrow_dir_z = -dz_norm
        
        # 计算垂直向量（用于箭头的两个边）
        perp_x = -arrow_dir_z
        perp_z = arrow_dir_x
        
        # 计算箭头三个顶点的位置
        if arrow_type == "filled":
            # 填充箭头：使用三角形
            arrow_tip_x = point[0]
            arrow_tip_z = point[1]
            
            # 箭头两个底角的坐标
            base_offset = arrow_pixel_size * cos_angle
            side_offset = arrow_pixel_size * sin_angle
            
            base_x = arrow_tip_x - arrow_dir_x * base_offset
            base_z = arrow_tip_z - arrow_dir_z * base_offset
            
            corner1_x = base_x + perp_x * side_offset
            corner1_z = base_z + perp_z * side_offset
            
            corner2_x = base_x - perp_x * side_offset
            corner2_z = base_z - perp_z * side_offset
            
            # 绘制填充三角形
            arrow_points = np.array([
                [arrow_tip_x, arrow_tip_z],
                [corner1_x, corner1_z],
                [corner2_x, corner2_z]
            ])
            arrow_poly = Polygon(arrow_points, closed=True, facecolor=color, 
                               edgecolor=color, linewidth=line_width, zorder=22)
            self.ax.add_patch(arrow_poly)
        else:
            # 简单箭头：使用两条线
            arrow_tip_x = point[0]
            arrow_tip_z = point[1]
            
            # 箭头两个边的终点
            side_length = arrow_pixel_size
            side1_x = arrow_tip_x - arrow_dir_x * side_length * cos_angle + perp_x * side_length * sin_angle
            side1_z = arrow_tip_z - arrow_dir_z * side_length * cos_angle + perp_z * side_length * sin_angle
            
            side2_x = arrow_tip_x - arrow_dir_x * side_length * cos_angle - perp_x * side_length * sin_angle
            side2_z = arrow_tip_z - arrow_dir_z * side_length * cos_angle - perp_z * side_length * sin_angle
            
            # 绘制两条线
            self.ax.plot([arrow_tip_x, side1_x], [arrow_tip_z, side1_z], 
                        color=color, linewidth=line_width, zorder=22)
            self.ax.plot([arrow_tip_x, side2_x], [arrow_tip_z, side2_z], 
                        color=color, linewidth=line_width, zorder=22)


# ========== 测试用例（完整可运行） ==========
class TestLayer:
    layer_id_counter = 0
    def __init__(self, name="测试图层", color="red", draw_mode="polyline"):
        self.id = TestLayer.layer_id_counter
        TestLayer.layer_id_counter += 1
        self.name = name
        self.points = []
        self.visible = True
        self.color = color
        self.draw_mode = draw_mode
        self.type = "stratum"
    def add_point(self, pt, validate=True):
        if validate:
            x = max(pt[0], 0.0)
            z = max(pt[1], 0.0)
            self.points.append([x, z])
        else:
            self.points.append(pt)
    def delete_point(self, idx):
        if 0 <= idx < len(self.points):
            self.points.pop(idx)
    def is_closed(self, model_extent=None, all_layers=None):
        return len(self.points) >= 3 and np.allclose(self.points[0], self.points[-1])

class TestLayerManager:
    def __init__(self):
        self.layers = []
        self.current_idx = -1
    def new_layer(self, name=None, color="red", draw_mode="polyline"):
        layer_name = name if name else f"图层{len(self.layers)+1}"
        new_layer = TestLayer(layer_name, color=color, draw_mode=draw_mode)
        self.layers.append(new_layer)
        self.current_idx = len(self.layers)-1
    def get_current_layer(self):
        return self.layers[self.current_idx] if self.layers else None
    def set_current_layer(self, layer_id):
        """设置当前图层"""
        for i, layer in enumerate(self.layers):
            if hasattr(layer, 'id') and layer.id == layer_id:
                self.current_idx = i
                return True
        return False
    def create_layer(self, name=None, layer_type="stratum", color="red", draw_mode="polyline"):
        """添加与真实LayerManager兼容的create_layer方法"""
        layer_name = name if name else f"图层{len(self.layers)+1}"
        new_layer = TestLayer(layer_name, color=color, draw_mode=draw_mode)
        self.layers.append(new_layer)
        self.current_idx = len(self.layers)-1
    def undo(self): return False
    def redo(self): return False

class TestModel:
    def __init__(self):
        self.x_range = [0.0, 100.0]
        self.z_range = [0.0, 100.0]
        self.extent = [0.0, 100.0, 0.0, 100.0]
        self.layer_manager = TestLayerManager()
        self.mesh = None
        self.cell_params = None
    def set_extent(self, xmin, xmax, zmin, zmax):
        self.x_range = [xmin, xmax]
        self.z_range = [zmin, zmax]
        self.extent = [xmin, xmax, zmin, zmax]

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = QMainWindow()
    model = TestModel()
    editor = CAD2DEditor(model)
    window.setCentralWidget(editor)
    window.resize(1200, 800)
    window.setWindowTitle("2D地质建模编辑器")
    window.show()
    sys.exit(app.exec())  