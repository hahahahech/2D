import numpy as np
from .layer_manager import LayerManager  # 引入外部 LayerManager（替代内部定义）

class EM3DModel:
    """3D电磁模型类（0,0,0起始坐标+任意范围，适配CAD3DEditor）"""
    def __init__(self, x_range=None, y_range=None, z_range=None):
        # 初始化3D范围（兼容传入值/默认值，强制≥0）
        self._x_range = x_range if x_range is not None else [0.0, 100.0]    # X轴范围
        self._y_range = y_range if y_range is not None else [0.0, 100.0]    # Y轴范围
        self._z_range = z_range if z_range is not None else [0.0, 100.0]    # Z轴范围
        
        # 初始化时校验范围合法性（避免非法值）
        self._validate_range(self._x_range, "X")
        self._validate_range(self._y_range, "Y")
        self._validate_range(self._z_range, "Z")
        
        # 3D范围聚合（xmin,xmax,ymin,ymax,zmin,zmax）- 可直接赋值
        self._extent = [
            self._x_range[0], self._x_range[1],
            self._y_range[0], self._y_range[1],
            self._z_range[0], self._z_range[1]
        ]
        
        # 图层管理器（复用外部 LayerManager，指定3D维度）
        self.layer_manager = LayerManager(dim=3)
        
        # 自动创建默认图层，方便用户直接绘制
        self.layer_manager.create_layer("默认图层", color="#FF0000")
        
        # 网格和参数相关
        self.mesh = None                # 3D网格数据
        self.cell_params = None         # 网格单元参数（如电阻率）
        self.refine_regions = []        # 网格细化区域

    def _validate_range(self, range_list, axis):
        """校验单轴范围合法性（≥0且max>min）"""
        if not isinstance(range_list, list) or len(range_list) != 2:
            raise ValueError(f"{axis}范围必须是长度为2的列表：[min, max]")
        min_val, max_val = range_list
        # 强制最小值≥0，最大值>最小值
        if min_val < 0.0:
            setattr(self, f"_{axis.lower()}_range", [0.0, max(max_val, 0.1)])
            print(f"警告：{axis}最小值<0，已重置为0.0")
        if max_val <= min_val:
            setattr(self, f"_{axis.lower()}_range", [min_val, min_val + 0.1])
            print(f"警告：{axis}最大值≤最小值，已重置为[{min_val}, {min_val+0.1}]")

    # ========== 范围属性封装（支持直接赋值，避免报错） ==========
    @property
    def x_range(self):
        return self._x_range
    
    @x_range.setter
    def x_range(self, value):
        """设置X范围（强制≥0且max>min）"""
        self._validate_range(value, "X")
        self._x_range = [max(value[0], 0.0), max(value[1], value[0] + 0.1)]
        self._update_extent()
    
    @property
    def y_range(self):
        return self._y_range
    
    @y_range.setter
    def y_range(self, value):
        """设置Y范围（强制≥0且max>min）"""
        self._validate_range(value, "Y")
        self._y_range = [max(value[0], 0.0), max(value[1], value[0] + 0.1)]
        self._update_extent()
    
    @property
    def z_range(self):
        return self._z_range
    
    @z_range.setter
    def z_range(self, value):
        """设置Z范围（强制≥0且max>min）"""
        self._validate_range(value, "Z")
        self._z_range = [max(value[0], 0.0), max(value[1], value[0] + 0.1)]
        self._update_extent()
    
    @property
    def extent(self):
        """获取3D范围（xmin,xmax,ymin,ymax,zmin,zmax）"""
        return self._extent
    
    @extent.setter
    def extent(self, value):
        """核心：支持直接赋值extent（兼容主窗口逻辑）"""
        if not isinstance(value, list) or len(value) != 6:
            raise ValueError("3D模型范围必须是长度为6的列表：[xmin, xmax, ymin, ymax, zmin, zmax]")
        # 拆分并校验各轴范围
        xmin, xmax, ymin, ymax, zmin, zmax = value
        self.x_range = [xmin, xmax]
        self.y_range = [ymin, ymax]
        self.z_range = [zmin, zmax]
        # 同步更新extent
        self._update_extent()

    def _update_extent(self):
        """同步更新extent（内部调用）"""
        self._extent = [
            self._x_range[0], self._x_range[1],
            self._y_range[0], self._y_range[1],
            self._z_range[0], self._z_range[1]
        ]

    # ========== 核心功能方法 ==========
    def set_extent(self, xmin, xmax, ymin, ymax, zmin, zmax):
        """设置3D范围（对外接口，强制≥0）"""
        self.extent = [xmin, xmax, ymin, ymax, zmin, zmax]

    def validate_layer_points(self):
        """校验所有图层节点是否在模型范围内（核心兼容主窗口）"""
        errors = []
        # 空范围跳过校验
        if self.extent is None or len(self.extent) != 6:
            return errors
        
        xmin, xmax, ymin, ymax, zmin, zmax = self.extent
        for layer in self.layer_manager.layers:
            for idx, point in enumerate(layer.points):
                # 校验3D坐标格式
                if len(point) < 3:
                    errors.append(f"图层 [{layer.name}] 节点 {idx+1} 坐标格式错误：{point}（需3D坐标）")
                    continue
                x, y, z = point[0], point[1], point[2]
                # 校验坐标是否在范围内（强制≥0）
                out_of_range = []
                if not (xmin <= x <= xmax) or x < 0:
                    out_of_range.append(f"X({x:.2f}) [范围：{xmin:.2f}~{xmax:.2f}]")
                if not (ymin <= y <= ymax) or y < 0:
                    out_of_range.append(f"Y({y:.2f}) [范围：{ymin:.2f}~{ymax:.2f}]")
                if not (zmin <= z <= zmax) or z < 0:
                    out_of_range.append(f"Z({z:.2f}) [范围：{zmin:.2f}~{zmax:.2f}]")
                
                if out_of_range:
                    errors.append(
                        f"图层 [{layer.name}] 节点 {idx+1} 超出模型范围：\n"
                        f"  坐标：({x:.2f}, {y:.2f}, {z:.2f})\n"
                        f"  超限项：{'; '.join(out_of_range)}"
                    )
        return errors

    def is_volume_closed(self, layer):
        """判断图层是否为闭合3D体"""
        if not hasattr(layer, 'points'):
            return False
        # 3D闭合至少需要4个点且首尾相连
        if len(layer.points) < 4:
            return False
        return np.allclose(layer.points[0], layer.points[-1], rtol=1e-3)

    def add_refine_region(self, region):
        """添加网格细化区域（支持图层级细化）"""
        if isinstance(region, tuple) and len(region) == 2:
            self.refine_regions.append(region)

    def clear_mesh(self):
        """清空网格数据"""
        self.mesh = None
        self.cell_params = None
        self.refine_regions = []

    # ========== 序列化/反序列化（兼容工程保存/加载） ==========
    def to_dict(self):
        """序列化为字典"""
        return {
            "x_range": self.x_range,
            "y_range": self.y_range,
            "z_range": self.z_range,
            "extent": self.extent,
            "layer_manager": self.layer_manager.to_dict(),
            "has_mesh": self.mesh is not None,
            "cell_params": self.cell_params.tolist() if self.cell_params is not None else None,
            "refine_regions": self.refine_regions
        }

    @staticmethod
    def from_dict(data):
        """从字典反序列化"""
        # 初始化模型
        model = EM3DModel(
            x_range=data.get("x_range", [0.0, 100.0]),
            y_range=data.get("y_range", [0.0, 100.0]),
            z_range=data.get("z_range", [0.0, 100.0])
        )
        # 恢复extent（优先使用extent字段）
        if "extent" in data:
            model.extent = data["extent"]
        # 恢复图层管理器
        if "layer_manager" in data:
            model.layer_manager = LayerManager.from_dict(data["layer_manager"])
        # 恢复网格和参数
        model.mesh = data.get("mesh")
        model.cell_params = np.array(data["cell_params"]) if data.get("cell_params") is not None else None
        model.refine_regions = data.get("refine_regions", [])
        return model

    def __repr__(self):
        """打印模型信息（调试友好）"""
        return (
            f"EM3DModel(\n"
            f"  extent={self.extent},\n"
            f"  图层数量={len(self.layer_manager.layers)},\n"
            f"  已生成网格={self.mesh is not None},\n"
            f"  细化区域数={len(self.refine_regions)}\n"
            f")"
        )

# ========== 测试验证 ==========
if __name__ == "__main__":
    # 初始化3D模型
    model = EM3DModel()
    print("=== 初始模型 ===")
    print(model)
    
    # 测试直接赋值extent（核心修复点）
    model.extent = [0.0, 200.0, 0.0, 150.0, 0.0, 100.0]
    print("\n=== 赋值extent后 ===")
    print(model)
    
    # 测试非法范围（自动校正）
    try:
        model.extent = [-50, 50, -20, 30, -10, 20]
    except Exception as e:
        print(f"\n=== 非法范围测试 ===")
        print(f"错误提示：{e}")
    print("校正后范围：", model.extent)
    
    # 测试图层节点校验
    current_layer = model.layer_manager.get_current_layer()
    current_layer.add_point([250, 50, 50])  # X超出范围
    current_layer.add_point([50, 200, 50])  # Y超出范围
    errors = model.validate_layer_points()
    print("\n=== 节点校验结果 ===")
    for err in errors:
        print(err)
    
    # 测试序列化/反序列化
    model_dict = model.to_dict()
    new_model = EM3DModel.from_dict(model_dict)
    print("\n=== 反序列化后 ===")
    print(new_model)