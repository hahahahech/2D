import numpy as np
from .layer_manager import LayerManager  # 确保 Layer 类和 LayerManager 已正确实现

class EM2DModel:
    """2D 电磁模型核心类（支持范围设置、图层管理、参数校验）"""
    def __init__(self, x_range=None, z_range=None):
        # 初始化图层管理器（指定2D维度）
        self.layer_manager = LayerManager(dim=2)
        
        # 模型范围初始化（兼容传入值/默认值）
        self._x_range = x_range if x_range is not None else [0.0, 100.0]
        self._z_range = z_range if z_range is not None else [0.0, 100.0]
        
        # 自动创建默认图层，方便用户直接绘制
        self.layer_manager.create_layer("默认图层", color="#FF0000")
        
        # 核心：extent 属性（可自由赋值，同步 x/z 范围）
        self._extent = [
            self._x_range[0], self._x_range[1],
            self._z_range[0], self._z_range[1]
        ]
        
        # 网格和参数相关属性
        self.mesh = None  # 存储网格数据
        self.cell_params = None  # 存储网格单元参数
    
        # 块体数据存储
        self.blocks = []  # 存储块体属性 [{"name": str, "color": (r, g, b), "resistivity": float, ...}, ...]
        self.block_annotations = []  # 存储块体标注 [{"position": [x, z], "block_name": str, "font": str, "font_size": int, "draw_line": bool}, ...]
        
        # 观测点和频率数据
        self.survey_x_positions = None  # 观测点X位置数组
        self.survey_frequencies = None  # 观测频率数组
        
        # 绘制线条图层的位置索引（控制虚拟图层在图层列表中的位置）
        # 表示"绘制线条图层"应该插入到layer_manager.layers的第几个位置之后（0表示在所有图层之前）
        self._draw_lines_layer_position = None  # None表示使用默认位置（所有自定义图层之后）
        
        # 标记某个图层为"显示在系统图层之后"（用于图层列表显示）
        self._layer_after_system = None  # None表示没有图层显示在系统图层之后
        self._layer_after_system_index = None  # 表示显示在第几个系统图层之后（0表示第一个系统图层之后）
    
    @property
    def x_range(self):
        return self._x_range
    
    @x_range.setter
    def x_range(self, value):
        """设置X范围"""
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError("X范围必须是长度为2的列表：[min, max]")
        xmin, xmax = value
        if xmin >= xmax:
            raise ValueError(f"X范围不合法：最小值({xmin}) >= 最大值({xmax})")
        self._x_range = [xmin, xmax]
        self._update_extent()
    
    @property
    def z_range(self):
        return self._z_range
    
    @z_range.setter
    def z_range(self, value):
        """设置Z范围"""
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError("Z范围必须是长度为2的列表：[min, max]")
        zmin, zmax = value
        if zmin >= zmax:
            raise ValueError(f"Z范围不合法：最小值({zmin}) >= 最大值({zmax})")
        self._z_range = [zmin, zmax]
        self._update_extent()
    
    @property
    def extent(self):
        """获取2D范围（xmin, xmax, zmin, zmax）"""
        return self._extent
    
    @extent.setter
    def extent(self, value):
        """设置2D范围（核心方法，兼容主窗口赋值逻辑）"""
        # 校验范围格式
        if not isinstance(value, list) or len(value) != 4:
            raise ValueError("2D模型范围必须是长度为4的列表：[xmin, xmax, zmin, zmax]")
        
        # 校验数值合法性
        xmin, xmax, zmin, zmax = value
        if xmin >= xmax:
            raise ValueError(f"X范围不合法：最小值({xmin}) >= 最大值({xmax})")
        if zmin >= zmax:
            raise ValueError(f"Z范围不合法：最小值({zmin}) >= 最大值({zmax})")
        
        # 更新x/z_range和extent（双向同步）
        self._x_range = [xmin, xmax]
        self._z_range = [zmin, zmax]
        self._update_extent()
    
    def _update_extent(self):
        """同步更新extent（内部调用）"""
        self._extent = [
            self._x_range[0], self._x_range[1],
            self._z_range[0], self._z_range[1]
        ]
    
    def set_extent(self, extent):
        """
        设置2D模型范围（兼容旧代码）
        :param extent: 列表 [xmin, xmax, zmin, zmax]
        """
        self.extent = extent

    def validate_layer_points(self):
        """校验所有图层节点是否在模型范围内"""
        errors = []
        # 空范围跳过校验
        if self.extent is None or len(self.extent) != 4:
            return errors
        
        xmin, xmax, zmin, zmax = self.extent
        for layer in self.layer_manager.layers:
            for idx, point in enumerate(layer.points):
                # 兼容2D节点格式（仅取x,z）
                if len(point) < 2:
                    errors.append(f"图层 [{layer.name}] 节点 {idx+1} 坐标格式错误：{point}")
                    continue
                x, z = point[0], point[1]
                if not (xmin <= x <= xmax and zmin <= z <= zmax):
                    errors.append(
                        f"图层 [{layer.name}] 节点 {idx+1} ({x:.2f}, {z:.2f}) 超出模型范围！\n"
                        f"范围限制：X[{xmin:.2f}, {xmax:.2f}] Z[{zmin:.2f}, {zmax:.2f}]"
                    )
        return errors

    def to_dict(self):
        """序列化为字典（支持工程保存）"""
        return {
            "x_range": self.x_range,
            "z_range": self.z_range,
            "extent": self.extent,  # 新增extent序列化
            "layer_manager": self.layer_manager.to_dict(),
            "has_mesh": self.mesh is not None,
            "cell_params": self.cell_params.tolist() if self.cell_params is not None else None,
            "blocks": self.blocks,  # 保存块体数据
            "block_annotations": self.block_annotations,  # 保存块体标注
            "survey_x_positions": self.survey_x_positions.tolist() if self.survey_x_positions is not None else None,  # 保存观测点X位置
            "survey_frequencies": self.survey_frequencies.tolist() if self.survey_frequencies is not None else None,  # 保存观测频率
            "_model_border_visible": getattr(self, '_model_border_visible', True),  # 保存模型外框可见性
            "_draw_lines_visible": getattr(self, '_draw_lines_visible', True),  # 保存绘制线条可见性
            "_block_fill_visible": getattr(self, '_block_fill_visible', True),  # 保存块体填充可见性
            "_mesh_visible": getattr(self, '_mesh_visible', True),  # 保存网格可见性
            "_resistivity_visible": getattr(self, '_resistivity_visible', True)  # 保存电阻率可见性
        }

    @staticmethod
    def from_dict(data):
        """从字典反序列化（支持工程加载）"""
        # 初始化模型（兼容旧数据）
        x_range = data.get("x_range", [0.0, 100.0])
        z_range = data.get("z_range", [0.0, 100.0])
        model = EM2DModel(x_range=x_range, z_range=z_range)
        
        # 恢复extent（优先用extent字段，兼容主窗口逻辑）
        if "extent" in data:
            model.set_extent(data["extent"])  # 用set_extent保证校验
        
        # 恢复图层管理器
        if "layer_manager" in data:
            model.layer_manager = LayerManager.from_dict(data["layer_manager"])
        
        # 恢复网格和参数
        model.mesh = data.get("mesh")
        model.cell_params = np.array(data["cell_params"]) if data.get("cell_params") is not None else None
        
        # 恢复块体数据和标注
        model.blocks = data.get("blocks", [])
        model.block_annotations = data.get("block_annotations", [])
        
        # 恢复观测点和频率数据
        if data.get("survey_x_positions") is not None:
            model.survey_x_positions = np.array(data["survey_x_positions"])
        if data.get("survey_frequencies") is not None:
            model.survey_frequencies = np.array(data["survey_frequencies"])
        
        # 恢复图层可见性设置
        model._model_border_visible = data.get("_model_border_visible", True)
        model._draw_lines_visible = data.get("_draw_lines_visible", True)
        model._block_fill_visible = data.get("_block_fill_visible", True)
        model._mesh_visible = data.get("_mesh_visible", True)
        model._resistivity_visible = data.get("_resistivity_visible", True)
        model._block_annotation_visible = data.get("_block_annotation_visible", True)
        
        return model

    def __repr__(self):
        """打印模型信息（调试用）"""
        return (
            f"EM2DModel(\n"
            f"  extent={self.extent},\n"
            f"  图层数量={len(self.layer_manager.layers)},\n"
            f"  已生成网格={self.mesh is not None}\n"
            f")"
        )