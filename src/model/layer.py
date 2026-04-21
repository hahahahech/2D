import numpy as np

class Layer:
    def __init__(self, layer_id, draw_mode="polyline"):
        self.layer_id = layer_id
        self.draw_mode = draw_mode  # polyline/b-spline
        self.points = []  # 存储节点坐标 [[x1,z1], [x2,z2], ...]
        self.resistivity = None  # 新增：存储电阻率值
        self.is_closed = False   # 新增：标记是否参与闭合区域
        self.visible = True  # 图层可见性
        self.name = None  # 图层名称
        self.color = "#FF0000"  # 图层颜色
        self.layer_type = "stratum"  # 图层类型

    def add_point(self, point):
        self.points.append(np.array(point))

    def remove_point(self, idx):
        if 0 <= idx < len(self.points):
            self.points.pop(idx)

    def move_point(self, idx, new_point):
        if 0 <= idx < len(self.points):
            self.points[idx] = np.array(new_point)

    def set_resistivity(self, value):
        # 新增：电阻率范围校验
        if 0.1 <= value <= 1e6:
            self.resistivity = value
        else:
            raise ValueError("电阻率值需在0.1~1e6 Ω·m之间")

    def get_resistivity(self):
        return self.resistivity

    def clear_points(self):
        self.points = []

    def to_dict(self):
        """序列化为字典（支持工程保存）"""
        return {
            "layer_id": self.layer_id,
            "draw_mode": self.draw_mode,
            "points": [point.tolist() if hasattr(point, 'tolist') else list(point) for point in self.points],
            "resistivity": self.resistivity,
            "is_closed": self.is_closed,
            "visible": self.visible,
            "name": self.name,
            "color": self.color,
            "layer_type": self.layer_type
        }