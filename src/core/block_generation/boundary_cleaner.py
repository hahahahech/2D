"""
边界线清洗工具
第一步：清洗边界线，消除识别的源头错误
"""
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, unary_union


class BoundaryCleaner:
    """边界线清洗器"""
    
    def __init__(self, tolerance=1.0):
        """
        初始化清洗器
        """
        self.tolerance = tolerance
    
    def clean_lines(self, line_data):
        """
        清洗线条数据（目前只做标记，不实际删除，避免误删）
        """
        if not line_data:
            return [], 0
        
        print(f"开始清洗边界线，共有 {len(line_data)} 条线条")
        
        # 暂时不删除重复线条，只标记（避免误删导致区域识别错误）
        # 后续可以根据需要启用实际的删除功能
        duplicate_count = 0
        for i, line1 in enumerate(line_data):
            for j in range(i + 1, len(line_data)):
                line2 = line_data[j]
                if self._are_lines_duplicate(line1, line2):
                    duplicate_count += 1
                    print(f"  警告：发现可能重复的线条: 线条{i+1}和线条{j+1}（当前仅标记，不删除）")
        
        # 返回所有原始线条（不删除）
        print(f"清洗检查完成：发现 {duplicate_count} 对可能重复的线条，保留所有 {len(line_data)} 条线条")
        return line_data, 0  # 不删除，返回0
    
    def snap_line_endpoints(self, line_data, model_extent=None):
        """
        强制线条端点精准衔接
        使用shapely的intersection方法找到线条与边界的真实交点
        如果端点不在边界上，延长线条到边界并取交点
        """
        if not line_data:
            return [], 0
        
        print(f"开始端点精准衔接，容差={self.tolerance}米")
        
        if not model_extent:
            return line_data, 0
        
        xmin, xmax, zmin, zmax = model_extent
        from shapely.geometry import LineString, Point
        
        # 创建模型边界线段
        boundaries = {
            'top': LineString([(xmin, zmax), (xmax, zmax)]),
            'bottom': LineString([(xmin, zmin), (xmax, zmin)]),
            'left': LineString([(xmin, zmin), (xmin, zmax)]),
            'right': LineString([(xmax, zmin), (xmax, zmax)])
        }
        
        snapped_lines = []
        snap_count = 0
        
        for i, line in enumerate(line_data):
            points = np.array(line.get("points", [])).copy()
            
            if len(points) < 2:
                snapped_lines.append(line)
                continue
            
            draw_mode = line.get("draw_mode", "polyline")
            
            # 对于B样条曲线，先生成密集采样点
            if draw_mode == "b-spline":
                from src.utils.geo_calc import b_spline
                try:
                    x_new, z_new = b_spline(points, num_samples=500, closed=False)
                    dense_pts = np.column_stack((x_new, z_new))
                    points = dense_pts
                except:
                    pass
            
            start_pt = points[0]
            end_pt = points[-1]
            
            # 检查起点是否在边界上（容差50米）
            snap_tol = max(50.0, self.tolerance * 10)  # 增大容差
            
            # 处理起点
            start_on_boundary = False
            if (abs(start_pt[0] - xmin) < snap_tol or abs(start_pt[0] - xmax) < snap_tol or
                abs(start_pt[1] - zmin) < snap_tol or abs(start_pt[1] - zmax) < snap_tol):
                start_on_boundary = True
                # Snap到最近的边界
                dist_to_left = abs(start_pt[0] - xmin)
                dist_to_right = abs(start_pt[0] - xmax)
                dist_to_bottom = abs(start_pt[1] - zmin)
                dist_to_top = abs(start_pt[1] - zmax)
                min_dist = min(dist_to_left, dist_to_right, dist_to_bottom, dist_to_top)
                
                if min_dist == dist_to_left:
                    start_pt[0] = xmin
                elif min_dist == dist_to_right:
                    start_pt[0] = xmax
                elif min_dist == dist_to_bottom:
                    start_pt[1] = zmin
                elif min_dist == dist_to_top:
                    start_pt[1] = zmax
                snap_count += 1
            else:
                # 起点不在边界上，尝试找到线条与边界的交点
                # 延长线条（从起点向起点方向延长1000米）
                line_dir = points[1] - points[0] if len(points) > 1 else np.array([1, 0])
                line_dir = line_dir / (np.linalg.norm(line_dir) + 1e-10)
                extended_start = start_pt - line_dir * 1000.0
                
                extended_line = LineString([extended_start, end_pt if len(points) == 2 else points[1]])
                
                # 检查与各边界的交点
                for boundary_name, boundary_line in boundaries.items():
                    intersection = extended_line.intersection(boundary_line)
                    if not intersection.is_empty:
                        if hasattr(intersection, 'coords'):
                            coords = list(intersection.coords)
                            if len(coords) > 0:
                                start_pt = np.array(coords[0])
                                start_on_boundary = True
                                snap_count += 1
                                break
                        elif hasattr(intersection, 'x'):
                            start_pt = np.array([intersection.x, intersection.y])
                            start_on_boundary = True
                            snap_count += 1
                            break
            
            # 处理终点（同样的逻辑）
            end_on_boundary = False
            if (abs(end_pt[0] - xmin) < snap_tol or abs(end_pt[0] - xmax) < snap_tol or
                abs(end_pt[1] - zmin) < snap_tol or abs(end_pt[1] - zmax) < snap_tol):
                end_on_boundary = True
                # Snap到最近的边界
                dist_to_left = abs(end_pt[0] - xmin)
                dist_to_right = abs(end_pt[0] - xmax)
                dist_to_bottom = abs(end_pt[1] - zmin)
                dist_to_top = abs(end_pt[1] - zmax)
                min_dist = min(dist_to_left, dist_to_right, dist_to_bottom, dist_to_top)
                
                if min_dist == dist_to_left:
                    end_pt[0] = xmin
                elif min_dist == dist_to_right:
                    end_pt[0] = xmax
                elif min_dist == dist_to_bottom:
                    end_pt[1] = zmin
                elif min_dist == dist_to_top:
                    end_pt[1] = zmax
                snap_count += 1
            else:
                # 终点不在边界上，尝试找到线条与边界的交点
                if len(points) > 1:
                    line_dir = points[-1] - points[-2]
                    line_dir = line_dir / (np.linalg.norm(line_dir) + 1e-10)
                    extended_end = end_pt + line_dir * 1000.0
                    
                    extended_line = LineString([start_pt if len(points) == 2 else points[-2], extended_end])
                    
                    # 检查与各边界的交点
                    for boundary_name, boundary_line in boundaries.items():
                        intersection = extended_line.intersection(boundary_line)
                        if not intersection.is_empty:
                            if hasattr(intersection, 'coords'):
                                coords = list(intersection.coords)
                                if len(coords) > 0:
                                    end_pt = np.array(coords[0])
                                    end_on_boundary = True
                                    snap_count += 1
                                    break
                            elif hasattr(intersection, 'x'):
                                end_pt = np.array([intersection.x, intersection.y])
                                end_on_boundary = True
                                snap_count += 1
                                break
            
            # 更新points数组
            if points.ndim == 2:
                points[0] = start_pt
                points[-1] = end_pt
            else:
                if len(points) > 2:
                    points = np.vstack([start_pt, points[1:-1], end_pt])
                else:
                    points = np.vstack([start_pt, end_pt])
            
            # 创建新的线条数据
            new_line = line.copy()
            new_line["points"] = points.tolist()
            snapped_lines.append(new_line)
            
            if not start_on_boundary or not end_on_boundary:
                print(f"  警告：线条{i+1}端点未完全连接到边界: 起点=({start_pt[0]:.1f}, {start_pt[1]:.1f}), 终点=({end_pt[0]:.1f}, {end_pt[1]:.1f})")
        
        print(f"端点衔接完成：捕捉了 {snap_count} 个端点")
        return snapped_lines, snap_count
    
    def _are_lines_duplicate(self, line1, line2):
        """判断两条线是否重复（重叠）"""
        pts1 = np.array(line1.get("points", []))
        pts2 = np.array(line2.get("points", []))
        
        if len(pts1) < 2 or len(pts2) < 2:
            return False
        
        try:
            # 创建LineString对象
            ls1 = LineString(pts1)
            ls2 = LineString(pts2)
            
            # 计算两条线的距离
            distance = ls1.distance(ls2)
            
            # 如果距离很小，且长度接近，认为是重复的
            if distance < self.tolerance:
                len1 = ls1.length
                len2 = ls2.length
                len_ratio = min(len1, len2) / max(len1, len2) if max(len1, len2) > 0 else 0
                if len_ratio > 0.9:  # 长度相似度>90%
                    return True
            
            return False
        except:
            return False


def clean_and_snap_lines(line_data, model_extent=None, tolerance=1.0):
    """
    清洗线条并强制端点精准衔接（一站式工具）
    
    Args:
        line_data: 线条数据列表
        model_extent: 模型范围
        tolerance: 容差（米）
    
    Returns:
        cleaned_lines: 清洗后的线条列表
        stats: 统计信息 {"removed": count, "snapped": count}
    """
    cleaner = BoundaryCleaner(tolerance=tolerance)
    
    # 第一步：去重
    cleaned_lines, removed_count = cleaner.clean_lines(line_data)
    
    # 第二步：端点衔接
    snapped_lines, snap_count = cleaner.snap_line_endpoints(cleaned_lines, model_extent)
    
    stats = {
        "removed": removed_count,
        "snapped": snap_count
    }
    
    return snapped_lines, stats

