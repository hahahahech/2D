from src.model.layer import Layer

class LayerManager:
    def __init__(self, dim=2):
        self.layers = []
        self.history = []  # 撤销历史
        self.redo_stack = []  # 重做栈
        self.dim = dim  # 存储模型维度：2D或3D

    def add_layer(self, layer):
        self.layers.append(layer)
        self.history.append(("add", layer.layer_id))
        self.redo_stack.clear()

    def remove_layer(self, layer_id):
        for idx, layer in enumerate(self.layers):
            if layer.layer_id == layer_id:
                removed = self.layers.pop(idx)
                self.history.append(("remove", removed))
                self.redo_stack.clear()
                return removed
        return None

    def get_current_layer(self):
        if self.layers:
            return self.layers[-1]
        return None

    def set_current_layer(self, layer_id):
        """设置当前图层（通过移动图层到列表末尾实现）
        :param layer_id: 要设置为当前的图层ID
        :return: 设置是否成功
        """
        for i, layer in enumerate(self.layers):
            if layer.layer_id == layer_id:
                # 将图层移到列表末尾，使其成为当前图层
                self.layers.append(self.layers.pop(i))
                return True
        return False

    def get_layer_by_id(self, layer_id):
        # 新增：按ID查找图层
        for layer in self.layers:
            if layer.layer_id == layer_id:
                return layer
        return None

    def clear_layers(self):
        self.layers.clear()
        self.history.clear()
        self.redo_stack.clear()

    def create_layer(self, name, color="#FF0000", draw_mode="polyline", layer_type="stratum"):
        """创建新图层并添加到图层管理器
        :param name: 图层名称
        :param color: 图层颜色
        :param draw_mode: 绘制模式 (polyline/b-spline)
        :param layer_type: 图层类型 (stratum/fault/anomaly/terrain)
        :return: 新创建的图层对象
        """
        layer_id = len(self.layers) + 1
        layer = Layer(layer_id, draw_mode)
        layer.name = name
        layer.color = color
        layer.layer_type = layer_type
        self.add_layer(layer)
        return layer

    def to_dict(self):
        """序列化为字典（支持工程保存）"""
        return {
            "dim": self.dim,
            "layers": [layer.to_dict() for layer in self.layers if hasattr(layer, 'to_dict')],
            "history": self.history,
            "redo_stack": self.redo_stack
        }

    @classmethod
    def from_dict(cls, data):
        """从字典反序列化（支持工程加载）"""
        manager = cls(dim=data.get("dim", 2))
        manager.history = data.get("history", [])
        manager.redo_stack = data.get("redo_stack", [])
        
        # 恢复图层数据
        for layer_data in data.get("layers", []):
            if isinstance(layer_data, dict):
                # 尝试从字典恢复图层
                layer_id = layer_data.get("layer_id", 1)
                draw_mode = layer_data.get("draw_mode", "polyline")
                layer = Layer(layer_id, draw_mode)
                
                # 设置图层属性
                layer.points = layer_data.get("points", [])
                layer.resistivity = layer_data.get("resistivity")
                layer.is_closed = layer_data.get("is_closed", False)
                layer.visible = layer_data.get("visible", True)
                layer.name = layer_data.get("name")
                layer.color = layer_data.get("color", "#FF0000")
                layer.layer_type = layer_data.get("layer_type", "stratum")
                
                manager.layers.append(layer)
        
        return manager

    def undo(self):
        if not self.history:
            return None
        op, data = self.history.pop()
        if op == "add":
            self.remove_layer(data)
            self.redo_stack.append(("add", data))
        elif op == "remove":
            self.add_layer(data)
            self.redo_stack.append(("remove", data))
        return op

    def redo(self):
        if not self.redo_stack:
            return None
        op, data = self.redo_stack.pop()
        if op == "add":
            self.add_layer(data)
            self.history.append(("add", data.layer_id))
        elif op == "remove":
            self.remove_layer(data)
            self.history.append(("remove", data))
        return op