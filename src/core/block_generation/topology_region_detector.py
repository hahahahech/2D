"""
拓扑闭合区域检测器 (Topology-based Region Detector)

基于严格的拓扑学方法检测闭合区域，替代原有的启发式算法。

三阶段流程：
1. 几何原子化 (Atomization) - snap 吸附 + unary_union 打断交点
2. 最小闭合环提取 (Polygonization) - shapely.ops.polygonize 提取原子多边形
3. 属性映射 (Attribute Mapping) - 种子点 Point-in-Polygon 匹配
"""

import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from shapely.geometry import LineString, LinearRing, Polygon, Point
from shapely.ops import polygonize, unary_union, snap


class TopologyRegionDetector:
    """基于拓扑学的闭合区域检测器"""

    def __init__(self, snap_tolerance: float = 1.0, node_tolerance: float = 1e-6):
        """
        Args:
            snap_tolerance: 模糊吸附容差（米），用于合并距离很近的端点
            node_tolerance: 打断容差（米），用于判断交点是否重合
        """
        self.snap_tolerance = snap_tolerance
        self.node_tolerance = node_tolerance

    def detect(
        self,
        line_data: List[Dict],
        model_extent: List[float],
        seed_points: Optional[List[Tuple[float, float]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        主入口：检测所有闭合区域

        Args:
            line_data: 线条数据列表 [{"points": np.array, "draw_mode": str, ...}, ...]
            model_extent: 模型范围 [xmin, xmax, zmin, zmax]
            seed_points: 种子点列表 [(x, z), ...]

        Returns:
            闭合区域列表，每个元素:
            {
                "shapely_polygon": Polygon,
                "boundary": np.ndarray,
                "area": float,
                "matching_seeds": list,
                "is_outer_ring": bool,
                "has_holes": bool,
                "depth": int,
            }
        """
        xmin, xmax, zmin, zmax = model_extent

        # ── 阶段 1：几何原子化 ──
        print("=" * 60)
        print("阶段1：几何原子化（Atomization）")
        print("=" * 60)
        atomic_edges = self._atomize(line_data, xmin, xmax, zmin, zmax)
        if not atomic_edges:
            print("  警告：原子化后没有有效线段")
            return []
        print(f"  原子化完成：{len(atomic_edges)} 条原子线段")

        # ── 阶段 2：最小闭合环提取 ──
        print("=" * 60)
        print("阶段2：最小闭合环提取（Polygonization）")
        print("=" * 60)
        raw_polygons = self._polygonize(atomic_edges)
        if not raw_polygons:
            print("  警告：未检测到任何闭合环")
            return []
        print(f"  提取到 {len(raw_polygons)} 个原子多边形")

        # ── 阶段 3：属性映射 ──
        print("=" * 60)
        print("阶段3：属性映射（Attribute Mapping）")
        print("=" * 60)
        regions = self._map_attributes(raw_polygons, seed_points)
        print(f"  属性映射完成：{len(regions)} 个闭合区域")

        return regions

    # ================================================================
    #  阶段 1：几何原子化
    # ================================================================

    def _atomize(
        self,
        line_data: List[Dict],
        xmin: float, xmax: float,
        zmin: float, zmax: float,
    ) -> List[LineString]:
        """
        将用户线条 + 模型边界转化为互不相交的原子线段。

        步骤：
        1. 收集所有 LineString（用户线 + 边界线）
        2. 模糊吸附（snap）
        3. unary_union 全量打断
        4. 提取结果中的原子线段
        """
        # ── 1.1 收集所有线条 ──
        all_lines = self._collect_linestrings(line_data)
        print(f"  收集到 {len(all_lines)} 条用户线条")

        # ── 1.2 添加模型边界 ──
        boundary_lines = self._make_boundary_lines(xmin, xmax, zmin, zmax)
        all_lines.extend(boundary_lines)
        print(f"  添加 {len(boundary_lines)} 条模型边界线，共 {len(all_lines)} 条")

        # ── 1.3 模糊吸附 ──
        all_lines = self._fuzzy_snap(all_lines)
        print(f"  模糊吸附完成")

        # ── 1.4 全量打断 (unary_union) ──
        atomic_edges = self._noding(all_lines)
        print(f"  全量打断完成：{len(atomic_edges)} 条原子线段")

        # ── 1.5 去除退化线段 ──
        valid_edges = [e for e in atomic_edges if e.length > self.node_tolerance]
        if len(valid_edges) < len(atomic_edges):
            print(f"  去除 {len(atomic_edges) - len(valid_edges)} 条退化线段")
        
        return valid_edges

    def _collect_linestrings(self, line_data: List[Dict]) -> List[LineString]:
        """从线条数据中收集 LineString 对象"""
        result = []
        for line in line_data:
            pts = np.array(line.get("points", []))
            if len(pts) < 2:
                continue

            draw_mode = line.get("draw_mode", "polyline")

            # B样条曲线：生成密集采样点
            if draw_mode == "b-spline":
                pts = self._sample_bspline(pts)

            # 确保坐标是二维的
            if pts.ndim != 2 or pts.shape[1] < 2:
                continue

            coords = [(float(p[0]), float(p[1])) for p in pts]
            if len(coords) < 2:
                continue

            # 检测起终点是否重合（自相交闭合曲线）
            start, end = coords[0], coords[-1]
            dist = np.sqrt((start[0]-end[0])**2 + (start[1]-end[1])**2)
            
            if dist < self.snap_tolerance and len(coords) >= 4:
                # 起终点重合：强制闭合为 LinearRing，再转回 LineString
                # 这样 unary_union 和 polygonize 才能正确处理
                closed_coords = list(coords)
                # 确保最后一个点与第一个点完全相同
                closed_coords[-1] = closed_coords[0]
                try:
                    ring = LinearRing(closed_coords)
                    if ring.is_valid and ring.length > 0:
                        # 将 LinearRing 转为 LineString（polygonize 需要 LineString）
                        ls = LineString(ring.coords)
                        result.append(ls)
                        print(f"  闭合曲线: 点数={len(coords)}, 起终距离={dist:.4f}m -> 转为闭合环")
                        continue
                except Exception:
                    pass  # 闭合失败，回退到普通 LineString

            ls = LineString(coords)
            if ls.is_valid and ls.length > 0:
                result.append(ls)

        return result

    def _sample_bspline(self, pts: np.ndarray, num_samples: int = 50) -> np.ndarray:
        """对B样条曲线进行密集采样"""
        try:
            from src.utils.geo_calc import b_spline
            x_new, z_new = b_spline(pts, num_samples=num_samples, closed=False)
            return np.column_stack((x_new, z_new))
        except Exception:
            return pts

    def _make_boundary_lines(
        self, xmin: float, xmax: float, zmin: float, zmax: float
    ) -> List[LineString]:
        """创建模型边界的四条线段"""
        return [
            LineString([(xmin, zmin), (xmax, zmin)]),  # 底边
            LineString([(xmax, zmin), (xmax, zmax)]),  # 右边
            LineString([(xmax, zmax), (xmin, zmax)]),  # 顶边
            LineString([(xmin, zmax), (xmin, zmin)]),  # 左边
        ]

    def _fuzzy_snap(self, lines: List[LineString]) -> List[LineString]:
        """
        模糊吸附：将所有线段端点在容差范围内合并。

        利用 shapely.snap 将每条线向整体几何集合吸附。
        """
        if not lines or self.snap_tolerance <= 0:
            return lines

        # 构建所有端点的集合
        endpoints = []
        for ls in lines:
            coords = list(ls.coords)
            endpoints.append(Point(coords[0]))
            endpoints.append(Point(coords[-1]))

        if not endpoints:
            return lines

        # 创建端点的 MultiPoint 作为吸附目标
        target = unary_union(endpoints)

        # 对每条线进行吸附
        snapped = []
        for ls in lines:
            try:
                s = snap(ls, target, self.snap_tolerance)
                if s.is_valid and s.length > 0:
                    snapped.append(s)
                else:
                    snapped.append(ls)
            except Exception:
                snapped.append(ls)

        return snapped

    def _noding(self, lines: List[LineString]) -> List[LineString]:
        """
        全量打断：利用 unary_union 在所有交点处打断线段。

        unary_union 的副作用：
        - 计算并打断所有交点（X型、T型）
        - 移除完全重叠的线段
        - 返回互不相交的原子线段集合
        """
        if not lines:
            return []

        try:
            merged = unary_union(lines)
        except Exception as e:
            print(f"  unary_union 失败: {e}，尝试逐条合并")
            # 回退：逐条合并
            merged = lines[0]
            for ls in lines[1:]:
                try:
                    merged = merged.union(ls)
                except Exception:
                    continue

        # 从结果中提取所有原子线段
        return self._extract_linestrings(merged)

    def _extract_linestrings(self, geom) -> List[LineString]:
        """从任意 shapely 几何体中递归提取所有 LineString"""
        result = []
        if geom.is_empty:
            return result

        geom_type = geom.geom_type

        if geom_type == "LineString":
            if geom.length > 0:
                result.append(geom)
        elif geom_type == "MultiLineString":
            for part in geom.geoms:
                result.extend(self._extract_linestrings(part))
        elif geom_type == "GeometryCollection":
            for part in geom.geoms:
                result.extend(self._extract_linestrings(part))
        # 忽略 Point / MultiPoint 等

        return result

    # ================================================================
    #  阶段 2：最小闭合环提取
    # ================================================================

    def _polygonize(self, edges: List[LineString]) -> List[Polygon]:
        """
        利用 shapely.ops.polygonize 从原子线段中提取所有最小闭合环。

        polygonize 内部实现了左转算法（Left-Turn Algorithm），
        自动从平面图中提取所有最小面。
        """
        raw = list(polygonize(edges))

        # 过滤无效多边形
        valid = []
        for poly in raw:
            if poly.is_valid and poly.area > self.node_tolerance:
                valid.append(poly)
            elif not poly.is_valid:
                # 尝试修复
                fixed = poly.buffer(0)
                if fixed.is_valid and fixed.area > self.node_tolerance:
                    if fixed.geom_type == "Polygon":
                        valid.append(fixed)
                    elif fixed.geom_type == "MultiPolygon":
                        for p in fixed.geoms:
                            if p.is_valid and p.area > self.node_tolerance:
                                valid.append(p)

        for i, poly in enumerate(valid):
            print(f"  原子多边形 {i+1}: 面积={poly.area:.2f}, "
                  f"边界点数={len(poly.exterior.coords)}")

        return valid

    # ================================================================
    #  阶段 3：属性映射
    # ================================================================

    def _map_attributes(
        self,
        polygons: List[Polygon],
        seed_points: Optional[List[Tuple[float, float]]],
    ) -> List[Dict[str, Any]]:
        """
        将原子多边形转换为闭合区域格式，并映射种子点。

        polygonize 返回的原子多边形已经是最小面，互不重叠，
        每个都是独立的实体区域。
        """
        regions = []

        for poly in polygons:
            # 提取边界点
            boundary = np.array(poly.exterior.coords[:-1])  # 去掉重复的闭合点

            # 查找匹配的种子点
            matching_seeds = []
            if seed_points:
                for sp in seed_points:
                    try:
                        pt = Point(sp[0], sp[1])
                        if poly.contains(pt):
                            matching_seeds.append(sp)
                    except Exception:
                        continue

            region = {
                "shapely_polygon": poly,
                "boundary": boundary,
                "area": poly.area,
                "matching_seeds": matching_seeds,
                "is_outer_ring": True,
                "has_holes": False,
                "depth": 0,
            }
            regions.append(region)

            if matching_seeds:
                print(f"  区域 {len(regions)}: 面积={poly.area:.2f}, "
                      f"匹配种子点={len(matching_seeds)}")
            else:
                print(f"  区域 {len(regions)}: 面积={poly.area:.2f}, 无匹配种子点")

        return regions
