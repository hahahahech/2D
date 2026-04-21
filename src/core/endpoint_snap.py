"""
端点吸附工具模块
用于在绘制线段时自动吸附到已有线段的端点
"""
import numpy as np
from shapely.geometry import Point


class EndpointSnap:
    """端点吸附工具"""
    
    def __init__(self, snap_threshold_pixels=2, scale_factor=1.0):
        """
        初始化端点吸附工具
        
        Args:
            snap_threshold_pixels: 吸附阈值（像素）
            scale_factor: 坐标到像素的缩放因子
        """
        self.snap_threshold_pixels = snap_threshold_pixels
        self.scale_factor = scale_factor
        self.snap_threshold_coords = snap_threshold_pixels / scale_factor if scale_factor > 0 else snap_threshold_pixels
    
    def update_scale_factor(self, scale_factor):
        """更新缩放因子"""
        self.scale_factor = scale_factor
        if scale_factor > 0:
            self.snap_threshold_coords = self.snap_threshold_pixels / scale_factor
        else:
            self.snap_threshold_coords = self.snap_threshold_pixels
    
    def get_all_endpoints(self, lines):
        """
        获取所有线段的端点
        
        Args:
            lines: 线段列表，每个元素是dict，包含"points"字段
            
        Returns:
            endpoints: 端点列表，每个元素是(x, z)元组
            endpoint_to_line: 端点到线段索引的映射
        """
        endpoints = []
        endpoint_to_line = {}
        
        for line_idx, line in enumerate(lines):
            points = line.get("points", [])
            if len(points) == 0:
                continue
            
            # 起点
            start_point = tuple(points[0][:2]) if len(points[0]) >= 2 else (points[0][0], 0.0)
            endpoints.append(start_point)
            if start_point not in endpoint_to_line:
                endpoint_to_line[start_point] = []
            endpoint_to_line[start_point].append((line_idx, 0))  # 0表示起点
            
            # 终点（如果不是闭合线段）
            if len(points) > 1:
                end_point = tuple(points[-1][:2]) if len(points[-1]) >= 2 else (points[-1][0], 0.0)
                # 如果起点和终点不同，才添加终点
                if abs(start_point[0] - end_point[0]) > 1e-6 or abs(start_point[1] - end_point[1]) > 1e-6:
                    endpoints.append(end_point)
                    if end_point not in endpoint_to_line:
                        endpoint_to_line[end_point] = []
                    endpoint_to_line[end_point].append((line_idx, -1))  # -1表示终点
        
        return endpoints, endpoint_to_line
    
    def find_snap_point(self, mouse_pos, lines, exclude_line_idx=None):
        """
        查找最近的吸附点
        
        Args:
            mouse_pos: 鼠标位置 (x, z)
            lines: 线段列表
            exclude_line_idx: 排除的线段索引（当前正在编辑的线段）
            
        Returns:
            snap_point: 吸附点坐标 (x, z)，如果没有找到则返回None
            distance: 距离（坐标单位）
        """
        if len(lines) == 0:
            return None, float('inf')
        
        endpoints, _ = self.get_all_endpoints(lines)
        
        if len(endpoints) == 0:
            return None, float('inf')
        
        mouse_x, mouse_z = mouse_pos[0], mouse_pos[1]
        min_distance = float('inf')
        closest_point = None
        
        for endpoint in endpoints:
            # 计算距离
            distance = np.sqrt((endpoint[0] - mouse_x)**2 + (endpoint[1] - mouse_z)**2)
            
            if distance < min_distance and distance <= self.snap_threshold_coords:
                min_distance = distance
                closest_point = endpoint
        
        if closest_point is not None:
            return closest_point, min_distance
        
        return None, float('inf')
    
    def snap_if_near(self, mouse_pos, lines, exclude_line_idx=None):
        """
        如果鼠标位置靠近端点，返回吸附后的位置；否则返回原位置
        
        Args:
            mouse_pos: 鼠标位置 (x, z)
            lines: 线段列表
            exclude_line_idx: 排除的线段索引
            
        Returns:
            snapped_pos: 吸附后的位置
            is_snapped: 是否发生了吸附
        """
        snap_point, distance = self.find_snap_point(mouse_pos, lines, exclude_line_idx)
        
        if snap_point is not None:
            return snap_point, True
        
        return mouse_pos, False




