"""
线段相交检测模块
使用Sweep Line算法检测线段之间的相交和重叠
"""
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import linemerge


class LineIntersectionChecker:
    """线段相交检测器（使用改进的算法）"""
    
    def __init__(self, tolerance=1e-6):
        """
        初始化相交检测器
        
        Args:
            tolerance: 浮点数比较容差
        """
        self.tolerance = tolerance
    
    def check_endpoint_coincidence(self, lines):
        """
        检查端点重合性
        
        Args:
            lines: 线段列表，每个元素是dict，包含"points"字段
            
        Returns:
            coincident_endpoints: 重合的端点列表 [(line1_idx, point1_idx, line2_idx, point2_idx, point), ...]
            warnings: 警告信息列表
        """
        coincident_endpoints = []
        warnings = []
        
        # 收集所有端点
        endpoints = []  # [(line_idx, point_idx, point_coords), ...]
        
        for line_idx, line in enumerate(lines):
            points = line.get("points", [])
            if len(points) == 0:
                continue
            
            # 起点
            start_pt = tuple(points[0][:2]) if len(points[0]) >= 2 else (points[0][0], 0.0)
            endpoints.append((line_idx, 0, start_pt))
            
            # 终点
            if len(points) > 1:
                end_pt = tuple(points[-1][:2]) if len(points[-1]) >= 2 else (points[-1][0], 0.0)
                endpoints.append((line_idx, -1, end_pt))
        
        # 检查端点是否重合
        for i in range(len(endpoints)):
            for j in range(i + 1, len(endpoints)):
                line1_idx, pt1_idx, pt1 = endpoints[i]
                line2_idx, pt2_idx, pt2 = endpoints[j]
                
                # 跳过同一条线段的起点和终点（可能是闭合线段）
                if line1_idx == line2_idx:
                    continue
                
                # 计算距离
                distance = np.sqrt((pt1[0] - pt2[0])**2 + (pt1[1] - pt2[1])**2)
                
                if distance <= self.tolerance:
                    coincident_endpoints.append((line1_idx, pt1_idx, line2_idx, pt2_idx, pt1))
                    warnings.append(
                        f"线段{line1_idx+1}的{'起点' if pt1_idx == 0 else '终点'}与线段{line2_idx+1}的{'起点' if pt2_idx == 0 else '终点'}重合于 ({pt1[0]:.2f}, {pt1[1]:.2f})"
                    )
        
        return coincident_endpoints, warnings
    
    def check_intersections(self, lines):
        """
        检测线段之间的相交
        
        Args:
            lines: 线段列表，每个元素是dict，包含"points"字段
            
        Returns:
            intersections: 相交点列表 [(line1_idx, line2_idx, intersection_point), ...]
            overlaps: 重叠线段列表 [(line1_idx, line2_idx), ...]
            warnings: 警告信息列表
        """
        intersections = []
        overlaps = []
        warnings = []
        
        # 将线段转换为Shapely LineString对象
        linestrings = []
        for line_idx, line in enumerate(lines):
            points = line.get("points", [])
            if len(points) < 2:
                continue
            
            coords = [(float(p[0]), float(p[1])) if len(p) >= 2 else (float(p[0]), 0.0) for p in points]
            try:
                ls = LineString(coords)
                if ls.is_valid:
                    linestrings.append((line_idx, ls))
            except Exception as e:
                warnings.append(f"线段{line_idx+1}转换失败: {e}")
                continue
        
        # 检查每对线段之间的相交
        for i in range(len(linestrings)):
            line1_idx, ls1 = linestrings[i]
            for j in range(i + 1, len(linestrings)):
                line2_idx, ls2 = linestrings[j]
                
                # 检查是否相交
                if not ls1.intersects(ls2):
                    continue
                
                intersection = ls1.intersection(ls2)
                
                # 处理不同类型的相交结果
                if intersection.is_empty:
                    continue
                
                if hasattr(intersection, 'geom_type'):
                    geom_type = intersection.geom_type
                    
                    if geom_type == 'Point':
                        # 点相交
                        intersections.append((line1_idx, line2_idx, (intersection.x, intersection.y)))
                        warnings.append(
                            f"线段{line1_idx+1}与线段{line2_idx+1}在点 ({intersection.x:.2f}, {intersection.y:.2f}) 相交"
                        )
                    elif geom_type == 'LineString' or geom_type == 'MultiLineString':
                        # 重叠
                        overlaps.append((line1_idx, line2_idx))
                        warnings.append(
                            f"线段{line1_idx+1}与线段{line2_idx+1}存在重叠部分"
                        )
                    elif geom_type == 'MultiPoint':
                        # 多点相交
                        for point in intersection.geoms:
                            intersections.append((line1_idx, line2_idx, (point.x, point.y)))
                        warnings.append(
                            f"线段{line1_idx+1}与线段{line2_idx+1}在多个点相交"
                        )
        
        return intersections, overlaps, warnings
    
    def check_all(self, lines):
        """
        执行所有检查：端点重合性 + 线段相交
        
        Args:
            lines: 线段列表
            
        Returns:
            result: 检查结果字典
        """
        result = {
            "coincident_endpoints": [],
            "intersections": [],
            "overlaps": [],
            "warnings": [],
            "has_issues": False
        }
        
        # 检查端点重合性
        coincident, warnings1 = self.check_endpoint_coincidence(lines)
        result["coincident_endpoints"] = coincident
        result["warnings"].extend(warnings1)
        
        # 检查线段相交
        intersections, overlaps, warnings2 = self.check_intersections(lines)
        result["intersections"] = intersections
        result["overlaps"] = overlaps
        result["warnings"].extend(warnings2)
        
        result["has_issues"] = len(result["warnings"]) > 0
        
        return result




