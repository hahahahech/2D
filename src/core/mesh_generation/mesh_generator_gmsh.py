"""
基于 Gmsh 的网格生成器

使用 Gmsh Built-in 内核实现 2D 地质剖面的网格生成，包括：
- Step 1: 初始化与内核选择
- Step 2: B-Rep 几何定义（点、线、闭合环、面）
- Step 3: Physical Groups 物理组定义（地层属性映射）
- Step 4: Size Fields 自适应加密（距离场、阈值场）
- Step 5: 网格生成与优化（Delaunay/Frontal + 平滑）
- Step 6: 数据回传（getNodes/getElements -> PyVista）
"""

import numpy as np
import pyvista as pv
from shapely.geometry import Polygon, Point
from typing import List, Dict, Tuple, Optional
import traceback

try:
    import gmsh
    HAS_GMSH = True
except ImportError:
    HAS_GMSH = False
    print("警告：gmsh 未安装，网格生成功能不可用。请运行 pip install gmsh")


class MeshGenerator:
    """基于 Gmsh 的 2D 网格生成器"""

    def __init__(self, extent, dim=2):
        """
        初始化网格生成器

        :param extent: 模型范围 [xmin, xmax, zmin, zmax]
        :param dim: 维度（目前仅支持2D）
        """
        self.extent = extent  # [xmin, xmax, zmin, zmax]
        self.dim = dim
        self.mesh = None
        self.cell_params = {}  # {resistivity: np.array, ...}

        # 自适应参数
        self.boundary_refine_factor = 0.2   # 边界附近网格尺寸 = base_size * factor（适度加密）
        self.boundary_influence_dist = 0.2  # 边界影响范围（模型范围的百分比，适度范围）
        self.min_mesh_size_ratio = 0.02     # 最小网格尺寸（模型范围的百分比，避免过小）
        self.max_mesh_size_ratio = 0.25     # 最大网格尺寸（模型范围的百分比）
        self.smoothing_steps = 10           # 平滑迭代次数

    def _update_extent_from_regions(self, closed_regions):
        """根据 closed_regions 的实际坐标范围更新 self.extent，避免 model.extent 与数据不一致"""
        all_x, all_z = [], []
        for region in closed_regions:
            boundary = np.array(region.get("boundary", []))
            if len(boundary) >= 3:
                all_x.extend(boundary[:, 0])
                all_z.extend(boundary[:, 1])
        if all_x and all_z:
            actual_extent = [min(all_x), max(all_x), min(all_z), max(all_z)]
            old_extent = self.extent
            # 如果实际数据范围远大于 model.extent，使用实际范围
            actual_range = max(actual_extent[1] - actual_extent[0], actual_extent[3] - actual_extent[2])
            model_range = max(old_extent[1] - old_extent[0], old_extent[3] - old_extent[2])
            if actual_range > model_range * 1.5:
                self.extent = actual_extent
                print(f"  [注意] extent 已从 {old_extent} 更新为 {actual_extent}（匹配实际数据范围）")

    # ================================================================
    # 公共接口
    # ================================================================

    def generate_adaptive_mesh(self, closed_regions, base_resolution=(50, 50)):
        """
        生成自适应三角网格（Gmsh Frontal-Delaunay）

        :param closed_regions: 闭合区域列表，每个区域包含 boundary, resistivity, color, block_name 等
        :param base_resolution: 基础分辨率（未使用，保留兼容性）
        :return: pv.UnstructuredGrid 或 None
        """
        if not HAS_GMSH:
            print("错误：gmsh 未安装")
            return None

        if not closed_regions:
            print("警告：没有闭合区域，无法生成网格")
            return None

        self._update_extent_from_regions(closed_regions)

        print("=" * 60)
        print("开始基于 Gmsh 的自适应三角网格生成")
        print("=" * 60)

        try:
            # Step 1: 初始化 Gmsh
            gmsh.initialize()
            gmsh.option.setNumber("General.Terminal", 0)  # 关闭终端输出
            gmsh.model.add("geo2d")

            # 准备区域数据
            regions = self._prepare_regions(closed_regions)
            if not regions:
                print("错误：没有有效的闭合区域")
                gmsh.finalize()
                return None

            # 阶段1：拓扑层级重构
            self._build_hierarchy(regions)

            # 阶段2+3：B-Rep 几何定义 + 缝合
            surface_tags, region_map = self._build_geometry(regions)
            if not surface_tags:
                print("错误：几何构建失败")
                gmsh.finalize()
                return None

            # 阶段4：Physical Groups
            self._define_physical_groups(surface_tags, region_map, regions)

            # Size Fields 自适应加密
            print("\n设置 Size Fields（自适应加密）...")
            self._setup_size_fields(regions)

            # 网格生成与优化
            print("\n生成网格（Frontal-Delaunay + 平滑优化）...")
            self._configure_mesh_options()
            gmsh.model.mesh.generate(2)

            # Step 6: 数据回传
            print("\nStep 6: 提取网格数据 -> PyVista...")
            mesh = self._extract_to_pyvista(regions)

            gmsh.finalize()

            if mesh is not None:
                self.mesh = mesh
                print(f"\n网格生成完成: {mesh.n_cells} 个三角形, {mesh.n_points} 个节点")
                print("=" * 60)
            return mesh

        except Exception as e:
            print(f"Gmsh 网格生成失败: {e}")
            traceback.print_exc()
            try:
                gmsh.finalize()
            except:
                pass
            return None

    def generate_structured_mesh(self, closed_regions, resolution=(50, 50)):
        """
        生成结构化网格（基于 Gmsh 地层几何 + 均匀网格尺寸 + Recombine 四边形）

        与自适应网格共用同一套 B-Rep 几何和 Physical Groups，
        但使用均匀网格尺寸和 Recombine 生成近似结构化的四边形网格。
        每个单元通过 Physical Group 自动携带地层电阻率。

        :param closed_regions: 闭合区域列表
        :param resolution: 网格分辨率 (nx, nz)
        :return: pv.UnstructuredGrid 或 None
        """
        if not HAS_GMSH:
            print("错误：gmsh 未安装")
            return None

        if self.dim != 2:
            print("错误：结构化网格生成目前只支持2D")
            return None

        self._update_extent_from_regions(closed_regions)

        print("=" * 60)
        print(f"开始基于 Gmsh 的结构化网格生成（分辨率: {resolution[0]} x {resolution[1]}）")
        print("=" * 60)

        try:
            # Step 1: 初始化 Gmsh
            gmsh.initialize()
            gmsh.option.setNumber("General.Terminal", 0)
            gmsh.model.add("struct2d")

            # 准备区域数据
            regions = self._prepare_regions(closed_regions)
            if not regions:
                print("错误：没有有效的闭合区域")
                gmsh.finalize()
                return None

            # 计算均匀网格尺寸（提前计算，用于控制边界简化）
            xmin, xmax, zmin, zmax = self.extent
            nx, nz = resolution
            mesh_size_x = (xmax - xmin) / nx
            mesh_size_z = (zmax - zmin) / nz
            uniform_size = max(mesh_size_x, mesh_size_z)

            # 阶段1：拓扑层级重构
            self._build_hierarchy(regions)

            # 阶段2+3：B-Rep 几何定义 + 缝合
            surface_tags, region_map = self._build_geometry(regions, target_mesh_size=uniform_size)
            if not surface_tags:
                print("错误：几何构建失败")
                gmsh.finalize()
                return None

            # 阶段4：Physical Groups
            self._define_physical_groups(surface_tags, region_map, regions)

            print(f"\n  均匀网格尺寸: {uniform_size:.2f} m")

            gmsh.option.setNumber("Mesh.MeshSizeMin", uniform_size * 0.8)
            gmsh.option.setNumber("Mesh.MeshSizeMax", uniform_size * 1.2)
            gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 1)
            gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 1)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)

            # 生成均匀三角网格
            print("\n生成网格（Frontal-Delaunay 三角形）...")
            gmsh.option.setNumber("Mesh.Algorithm", 6)  # 6 = Frontal-Delaunay
            gmsh.option.setNumber("Mesh.RecombineAll", 0)
            gmsh.option.setNumber("Mesh.Smoothing", 5)

            gmsh.model.mesh.generate(2)

            # Step 6: 提取数据
            print("\nStep 6: 提取网格数据 -> PyVista...")
            mesh = self._extract_to_pyvista_all(regions)

            gmsh.finalize()

            if mesh is not None:
                self.mesh = mesh
                print(f"\n结构化网格生成完成: {mesh.n_cells} 个单元, {mesh.n_points} 个节点")
                print("=" * 60)
            return mesh

        except Exception as e:
            print(f"Gmsh 结构化网格生成失败: {e}")
            traceback.print_exc()
            try:
                gmsh.finalize()
            except:
                pass
            return None

    # ================================================================
    # Step 2: B-Rep 几何定义
    # ================================================================

    def _prepare_regions(self, closed_regions):
        """预处理闭合区域数据，构建 Shapely 多边形并按面积降序排列"""
        regions = []
        for idx, region in enumerate(closed_regions):
            boundary = np.array(region.get("boundary", []))
            if len(boundary) < 3:
                print(f"  警告：区域 {idx} 边界点不足，跳过")
                continue

            try:
                coords = [(p[0], p[1]) for p in boundary]
                poly = Polygon(coords)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if not poly.is_valid or poly.is_empty:
                    print(f"  警告：区域 {idx} 多边形无效，跳过")
                    continue

                rho = region.get("resistivity", 100.0)
                if rho is None:
                    rho = 100.0

                regions.append({
                    "idx": idx,
                    "boundary": boundary,
                    "poly": poly,
                    "resistivity": rho,
                    "color": region.get("color"),
                    "block_name": region.get("block_name", f"region_{idx}"),
                    "area": poly.area,
                    "children": [],   # 直接子区域索引列表
                    "parent": -1,     # 直接父区域索引（-1 = 顶层）
                })
            except Exception as e:
                print(f"  警告：区域 {idx} 处理失败: {e}")
                continue

        # 按面积从大到小排序（大区域在前，便于构建层级树）
        regions.sort(key=lambda r: r["area"], reverse=True)
        print(f"  有效区域数: {len(regions)}")
        for i, r in enumerate(regions):
            print(f"    [{i}] 区域 {r['idx']}: 面积={r['area']:.1f}, 电阻率={r['resistivity']} Ω·m, 名称={r['block_name']}")
        return regions

    def _build_hierarchy(self, regions):
        """
        阶段1：拓扑层级重构 (Hierarchy Reconstruction)
        
        面积降序排列后，为每个区域找到直接父级（面积最小的包含它的长辈），
        并将其注册为父级的孔洞（Hole）。
        
        :param regions: 按面积降序排列的区域列表
        """
        n = len(regions)
        print(f"\n  --- 阶段1：拓扑层级重构 ---")
        print(f"  区域数: {n}（已按面积降序排列）")

        for i in range(n):
            child_poly = regions[i]["poly"]
            child_rep = child_poly.representative_point()  # 保证在多边形内部的点

            # 向前遍历比它大的区域（索引更小 = 面积更大），寻找直接父级
            best_parent = -1
            best_parent_area = float('inf')

            for j in range(i):  # j < i，面积 >= regions[i]
                parent_poly = regions[j]["poly"]
                try:
                    if parent_poly.contains(child_rep):
                        # 在所有包含它的长辈中，面积最小的才是直接父亲
                        if regions[j]["area"] < best_parent_area:
                            best_parent = j
                            best_parent_area = regions[j]["area"]
                except Exception:
                    continue

            if best_parent >= 0:
                regions[i]["parent"] = best_parent
                regions[best_parent]["children"].append(i)
                print(f"    [{i}] '{regions[i]['block_name']}' (面积={regions[i]['area']:.1f})"
                      f" -> 父级 [{best_parent}] '{regions[best_parent]['block_name']}' (面积={regions[best_parent]['area']:.1f})")
            else:
                print(f"    [{i}] '{regions[i]['block_name']}' (面积={regions[i]['area']:.1f}) -> 顶层（无父级）")

    def _build_geometry(self, regions, target_mesh_size=None):
        """
        阶段2+3+4：几何定义、缝合与物理属性映射
        
        1. 为每个区域创建 Curve Loop
        2. 定义 Surface 时，将直接子区域的 Loop 作为孔洞传入
        3. removeAllDuplicates 实现几何一致性缝合
        4. 同步创建 Physical Groups
        
        :param regions: 预处理后的区域列表（已含层级信息）
        :param target_mesh_size: 目标网格尺寸
        返回:
            surface_tags: 每个区域对应的 Gmsh surface tag 列表
            region_map: {surface_tag: region_index} 映射
        """
        surface_tags = []
        region_map = {}
        
        # 全局点缓存（Single Source of Truth）
        # key = (round(x,6), round(z,6)) -> gmsh_point_tag
        # 保证相邻区域共享边界点时拿到同一个 ID
        point_cache = {}

        xmin, xmax, zmin, zmax = self.extent
        max_range = max(xmax - xmin, zmax - zmin)
        
        if target_mesh_size is not None:
            base_lc = target_mesh_size
        else:
            base_lc = max_range * self.max_mesh_size_ratio

        # --- 阶段2a：为每个区域创建 Curve Loop ---
        # 注意：不对边界做任何简化，忠实保留上游拓扑数据
        print(f"\n  --- 阶段2：几何定义与挖洞 ---")
        loop_tags = {}  # region_index -> gmsh_loop_tag

        for region_idx, region in enumerate(regions):
            poly = region["poly"]
            exterior_coords = list(poly.exterior.coords[:-1])
            if len(exterior_coords) < 3:
                print(f"  警告：区域 [{region_idx}] '{region['block_name']}' 外环点不足，跳过")
                continue

            outer_point_tags = []
            for x, z in exterior_coords:
                pt_tag = self._get_or_create_point(x, z, base_lc, point_cache)
                outer_point_tags.append(pt_tag)

            outer_line_tags = self._create_lines(outer_point_tags)
            if not outer_line_tags:
                print(f"  警告：区域 [{region_idx}] '{region['block_name']}' 创建线段失败，跳过")
                continue

            loop = gmsh.model.geo.addCurveLoop(outer_line_tags)
            loop_tags[region_idx] = loop
            print(f"  CurveLoop [{region_idx}] '{region['block_name']}': loop={loop}, 点数={len(exterior_coords)}")

        # --- 阶段2b：定义带孔 Surface ---
        print(f"\n  --- 定义 Surfaces（带孔洞） ---")
        for region_idx, region in enumerate(regions):
            if region_idx not in loop_tags:
                continue

            outer_loop = loop_tags[region_idx]

            # 收集直接子区域的 Loop 作为孔洞
            hole_loops = []
            for child_idx in region["children"]:
                if child_idx in loop_tags:
                    hole_loops.append(loop_tags[child_idx])

            all_loops = [outer_loop] + hole_loops
            try:
                surf = gmsh.model.geo.addPlaneSurface(all_loops)
                surface_tags.append(surf)
                region_map[surf] = region_idx
                if hole_loops:
                    print(f"  Surface [{region_idx}] '{region['block_name']}': surf={surf}, "
                          f"孔洞={len(hole_loops)} ({[regions[c]['block_name'] for c in region['children'] if c in loop_tags]})")
                else:
                    print(f"  Surface [{region_idx}] '{region['block_name']}': surf={surf}")
            except Exception as e:
                print(f"  警告：区域 [{region_idx}] '{region['block_name']}' 创建面失败: {e}")
                continue

        # --- 阶段3：几何一致性缝合 ---
        print(f"\n  --- 阶段3：几何一致性缝合 (removeAllDuplicates) ---")
        gmsh.model.geo.synchronize()
        gmsh.model.geo.removeAllDuplicates()
        gmsh.model.geo.synchronize()
        print(f"  缝合完成，共 {len(surface_tags)} 个面")

        return surface_tags, region_map

    def _get_or_create_point(self, x, z, lc, cache):
        """
        获取或创建 Gmsh 点（全局去重）
        
        坐标标准化为 6 位小数作为缓存 Key，对抗浮点误差，
        确保相邻区域共享边界点时拿到同一个 Gmsh 点 ID。
        """
        key = (round(x, 6), round(z, 6))
        if key in cache:
            return cache[key]
        tag = gmsh.model.geo.addPoint(x, z, 0, lc)
        cache[key] = tag
        return tag

    def _create_lines(self, point_tags):
        """根据点标签列表创建首尾相连的线段"""
        if len(point_tags) < 3:
            return []
        
        line_tags = []
        n = len(point_tags)
        for i in range(n):
            p1 = point_tags[i]
            p2 = point_tags[(i + 1) % n]
            if p1 == p2:
                continue  # 跳过退化线段
            try:
                line = gmsh.model.geo.addLine(p1, p2)
                line_tags.append(line)
            except Exception as e:
                # 线段可能已存在（共享边），尝试查找
                pass
        return line_tags

    # ================================================================
    # Step 3: Physical Groups
    # ================================================================

    def _define_physical_groups(self, surface_tags, region_map, regions):
        """
        阶段4：物理属性一步映射
        
        为每个 Surface 创建 Physical Group，将 Region Index 直接烙印到网格单元上。
        """
        print(f"\n  --- 阶段4：Physical Group 映射 ---")
        for surf_tag, region_idx in region_map.items():
            region = regions[region_idx]
            group_tag = region_idx + 1  # Physical Group tag 从 1 开始
            name = region.get("block_name", f"region_{region['idx']}")
            
            gmsh.model.addPhysicalGroup(2, [surf_tag], tag=group_tag)
            gmsh.model.setPhysicalName(2, group_tag, name)
            print(f"  Physical Group {group_tag}: '{name}', 电阻率={region['resistivity']} Ω·m")

    # ================================================================
    # Step 4: Size Fields
    # ================================================================

    def _is_edge_on_extent(self, curve_tag):
        """
        判断一条曲线是否完全贴在 extent 边缘上（象征无限延伸的边界）。
        
        判断方法：获取曲线两端点坐标，如果两端点都在 extent 的同一条边上，
        则认为该曲线是边缘线，不应参与 Size Field 加密。
        """
        xmin, xmax, zmin, zmax = self.extent
        tol = max(xmax - xmin, zmax - zmin) * 1e-4  # 容差
        
        try:
            # 获取曲线的边界点（两个端点）
            bounds = gmsh.model.getBoundary([(1, curve_tag)], oriented=False)
            if len(bounds) < 2:
                return False
            
            coords = []
            for dim, pt_tag in bounds:
                bb = gmsh.model.getBoundingBox(dim, pt_tag)
                # bb = (xmin, ymin, zmin, xmax, ymax, zmax)，对于点来说 min==max
                coords.append((bb[0], bb[1]))  # (x, z) — Gmsh 中 y 对应我们的 z
            
            (x1, z1), (x2, z2) = coords[0], coords[1]
            
            # 两端点都在同一条 extent 边上
            on_left   = abs(x1 - xmin) < tol and abs(x2 - xmin) < tol
            on_right  = abs(x1 - xmax) < tol and abs(x2 - xmax) < tol
            on_bottom = abs(z1 - zmin) < tol and abs(z2 - zmin) < tol
            on_top    = abs(z1 - zmax) < tol and abs(z2 - zmax) < tol
            
            return on_left or on_right or on_bottom or on_top
        except Exception:
            return False

    def _setup_size_fields(self, regions):
        """
        设置 Gmsh Size Fields 实现自适应加密。
        
        只对内部地质界线加密，画布边缘的线（贴在 extent 上的线）
        不参与加密，象征无限延伸的边界。
        """
        xmin, xmax, zmin, zmax = self.extent
        max_range = max(xmax - xmin, zmax - zmin)

        min_size = max_range * self.min_mesh_size_ratio
        max_size = max_range * self.max_mesh_size_ratio
        boundary_dist = max_range * self.boundary_influence_dist

        print(f"  网格尺寸范围: {min_size:.2f} - {max_size:.2f} m")
        print(f"  边界影响距离: {boundary_dist:.2f} m")

        field_ids = []

        # 收集所有曲线，过滤掉贴在 extent 边缘上的线（无限延伸边界）
        all_curves = gmsh.model.getEntities(1)
        if all_curves:
            internal_curves = []
            edge_curves = []
            for dim, tag in all_curves:
                if self._is_edge_on_extent(tag):
                    edge_curves.append(tag)
                else:
                    internal_curves.append(tag)
            
            print(f"  总曲线数: {len(all_curves)}, 内部界线: {len(internal_curves)}, 边缘线(不加密): {len(edge_curves)}")

            if internal_curves:
                # Field 1: 到内部地质界线的距离场
                dist_field = gmsh.model.mesh.field.add("Distance")
                gmsh.model.mesh.field.setNumbers(dist_field, "CurvesList", internal_curves)
                gmsh.model.mesh.field.setNumber(dist_field, "Sampling", 100)
                field_ids.append(dist_field)

                # Field 2: 阈值场 - 靠近内部界线网格密，远离则稀疏
                threshold_field = gmsh.model.mesh.field.add("Threshold")
                gmsh.model.mesh.field.setNumber(threshold_field, "InField", dist_field)
                gmsh.model.mesh.field.setNumber(threshold_field, "SizeMin", min_size)
                gmsh.model.mesh.field.setNumber(threshold_field, "SizeMax", max_size)
                gmsh.model.mesh.field.setNumber(threshold_field, "DistMin", min_size)
                gmsh.model.mesh.field.setNumber(threshold_field, "DistMax", boundary_dist)
                field_ids.append(threshold_field)
            else:
                print(f"  无内部地质界线，使用均匀网格")

        # 设置 Background Field
        if len(field_ids) >= 2:
            min_field = gmsh.model.mesh.field.add("Min")
            gmsh.model.mesh.field.setNumbers(min_field, "FieldsList", field_ids)
            gmsh.model.mesh.field.setAsBackgroundMesh(min_field)
        elif len(field_ids) == 1:
            gmsh.model.mesh.field.setAsBackgroundMesh(field_ids[0])

        # 禁用默认的基于特征长度的网格尺寸控制（使用 Field 代替）
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)

    # ================================================================
    # Step 5: 网格生成与优化
    # ================================================================

    def _configure_mesh_options(self):
        """配置 Gmsh 网格生成选项"""
        # 使用 Frontal-Delaunay 算法（高质量各向同性三角形）
        gmsh.option.setNumber("Mesh.Algorithm", 6)  # 6 = Frontal-Delaunay

        # 平滑优化
        gmsh.option.setNumber("Mesh.Smoothing", self.smoothing_steps)

        # 优化网格质量
        gmsh.option.setNumber("Mesh.OptimizeNetgen", 1)

        # 最小/最大网格尺寸
        xmin, xmax, zmin, zmax = self.extent
        max_range = max(xmax - xmin, zmax - zmin)
        gmsh.option.setNumber("Mesh.MeshSizeMin", max_range * self.min_mesh_size_ratio)
        gmsh.option.setNumber("Mesh.MeshSizeMax", max_range * self.max_mesh_size_ratio)

        print(f"  算法: Frontal-Delaunay")
        print(f"  平滑步数: {self.smoothing_steps}")

    # ================================================================
    # Step 6: 数据回传
    # ================================================================

    def _extract_to_pyvista(self, regions):
        """
        从 Gmsh 提取网格数据并转换为 PyVista UnstructuredGrid
        
        每个三角形通过 Physical Group 自动携带地层 ID，
        无需后续使用 shapely.contains 判断归属。
        """
        # 获取所有节点
        node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
        
        if len(node_tags) == 0:
            print("错误：Gmsh 没有生成任何节点")
            return None

        # 构建节点映射: gmsh_tag -> 连续索引
        tag_to_idx = {}
        n_nodes = len(node_tags)
        points = np.zeros((n_nodes, 3))
        
        for i, tag in enumerate(node_tags):
            tag_to_idx[int(tag)] = i
            # Gmsh 坐标: (x, z, 0) -> PyVista: (x, 0, z)
            points[i, 0] = node_coords[3 * i]      # x
            points[i, 1] = 0.0                       # y = 0
            points[i, 2] = node_coords[3 * i + 1]   # z (Gmsh 的 y 坐标)

        print(f"  节点数: {n_nodes}")

        # 获取所有 Physical Groups 的三角形单元
        cells = []
        cell_types = []
        cell_resistivity = []

        # 构建 Physical Group -> region 映射
        phys_groups = gmsh.model.getPhysicalGroups(2)
        
        for dim, phys_tag in phys_groups:
            # 获取该 Physical Group 对应的区域
            region_idx = phys_tag - 1  # tag 从 1 开始
            if region_idx < 0 or region_idx >= len(regions):
                continue
            
            rho = regions[region_idx]["resistivity"]
            
            # 获取该 Physical Group 包含的实体
            entities = gmsh.model.getEntitiesForPhysicalGroup(dim, phys_tag)
            
            for entity_tag in entities:
                # 获取该实体的三角形单元
                elem_types, elem_tags, elem_node_tags = gmsh.model.mesh.getElements(dim, entity_tag)
                
                for etype, etags, enodes in zip(elem_types, elem_tags, elem_node_tags):
                    if etype == 2:  # 三角形 (3-node)
                        n_elem = len(etags)
                        nodes_per_elem = 3
                        for j in range(n_elem):
                            n1 = int(enodes[j * nodes_per_elem])
                            n2 = int(enodes[j * nodes_per_elem + 1])
                            n3 = int(enodes[j * nodes_per_elem + 2])
                            
                            if n1 in tag_to_idx and n2 in tag_to_idx and n3 in tag_to_idx:
                                cells.append(3)  # 三角形有3个顶点
                                cells.append(tag_to_idx[n1])
                                cells.append(tag_to_idx[n2])
                                cells.append(tag_to_idx[n3])
                                cell_types.append(pv.CellType.TRIANGLE)
                                cell_resistivity.append(rho)

        if len(cells) == 0:
            print("错误：没有提取到三角形单元")
            return None

        n_triangles = len(cell_types)
        print(f"  三角形数: {n_triangles}")

        # 打印每个区域的统计
        for i, region in enumerate(regions):
            count = sum(1 for r in cell_resistivity if abs(r - region["resistivity"]) < 1e-6)
            # 更精确的统计：按 Physical Group
        region_counts = {}
        for rho in cell_resistivity:
            region_counts[rho] = region_counts.get(rho, 0) + 1
        for rho, count in sorted(region_counts.items()):
            print(f"    电阻率 {rho} Ω·m: {count} 个三角形")

        # 创建 PyVista UnstructuredGrid
        cells_array = np.array(cells)
        cell_types_array = np.array(cell_types)
        
        mesh = pv.UnstructuredGrid(cells_array, cell_types_array, points)

        # 设置电阻率属性
        resistivity_array = np.array(cell_resistivity)
        mesh.cell_data["resistivity"] = resistivity_array
        self.cell_params["resistivity"] = resistivity_array

        print(f"  电阻率范围: {resistivity_array.min():.2f} - {resistivity_array.max():.2f} Ω·m")

        return mesh

    def _extract_to_pyvista_all(self, regions):
        """
        从 Gmsh 提取网格数据（支持三角形+四边形混合），通过 Physical Groups 映射电阻率。
        用于结构化网格（Recombine 四边形）。
        """
        # 获取所有节点
        node_tags, node_coords, _ = gmsh.model.mesh.getNodes()

        if len(node_tags) == 0:
            print("错误：Gmsh 没有生成任何节点")
            return None

        tag_to_idx = {}
        n_nodes = len(node_tags)
        points = np.zeros((n_nodes, 3))

        for i, tag in enumerate(node_tags):
            tag_to_idx[int(tag)] = i
            points[i, 0] = node_coords[3 * i]      # x
            points[i, 1] = 0.0                       # y = 0
            points[i, 2] = node_coords[3 * i + 1]   # z

        print(f"  节点数: {n_nodes}")

        cells = []
        cell_types = []
        cell_resistivity = []

        phys_groups = gmsh.model.getPhysicalGroups(2)

        n_quads = 0
        n_tris = 0

        for dim, phys_tag in phys_groups:
            region_idx = phys_tag - 1
            if region_idx < 0 or region_idx >= len(regions):
                continue

            rho = regions[region_idx]["resistivity"]
            entities = gmsh.model.getEntitiesForPhysicalGroup(dim, phys_tag)

            for entity_tag in entities:
                elem_types, elem_tags, elem_node_tags = gmsh.model.mesh.getElements(dim, entity_tag)

                for etype, etags, enodes in zip(elem_types, elem_tags, elem_node_tags):
                    n_elem = len(etags)
                    if etype == 3:  # 四边形 (4-node)
                        for j in range(n_elem):
                            ns = [int(enodes[j * 4 + k]) for k in range(4)]
                            if all(n in tag_to_idx for n in ns):
                                cells.append(4)
                                cells.extend(tag_to_idx[n] for n in ns)
                                cell_types.append(pv.CellType.QUAD)
                                cell_resistivity.append(rho)
                                n_quads += 1
                    elif etype == 2:  # 三角形 (3-node)
                        for j in range(n_elem):
                            ns = [int(enodes[j * 3 + k]) for k in range(3)]
                            if all(n in tag_to_idx for n in ns):
                                cells.append(3)
                                cells.extend(tag_to_idx[n] for n in ns)
                                cell_types.append(pv.CellType.TRIANGLE)
                                cell_resistivity.append(rho)
                                n_tris += 1

        if len(cells) == 0:
            print("错误：没有提取到单元")
            return None

        print(f"  四边形: {n_quads}, 三角形: {n_tris}")

        region_counts = {}
        for rho in cell_resistivity:
            region_counts[rho] = region_counts.get(rho, 0) + 1
        for rho, count in sorted(region_counts.items()):
            print(f"    电阻率 {rho} Ω·m: {count} 个单元")

        cells_array = np.array(cells)
        cell_types_array = np.array(cell_types)
        mesh = pv.UnstructuredGrid(cells_array, cell_types_array, points)

        resistivity_array = np.array(cell_resistivity)
        mesh.cell_data["resistivity"] = resistivity_array
        self.cell_params["resistivity"] = resistivity_array

        print(f"  电阻率范围: {resistivity_array.min():.2f} - {resistivity_array.max():.2f} Ω·m")
        return mesh

    # ================================================================
    # 导出功能（保留兼容性）
    # ================================================================

    def export_mesh(self, filepath, fmt="vtk", survey_x_positions=None, survey_frequencies=None):
        """导出网格"""
        if self.mesh is None:
            raise ValueError("请先生成网格！")

        if fmt == "vtk":
            self.mesh.save(filepath)
        elif fmt == "txt":
            self._export_txt(filepath)
        elif fmt == "em2d":
            self._export_em2d_format(filepath, survey_x_positions, survey_frequencies)
        else:
            raise ValueError(f"不支持的导出格式: {fmt}")

    def _export_txt(self, filepath):
        """导出为文本格式"""
        points = self.mesh.points[:, [0, 2]]  # X, Z
        
        # 提取单元连接
        cells_data = []
        offset = 0
        for i in range(self.mesh.n_cells):
            cell = self.mesh.get_cell(i)
            point_ids = cell.point_ids
            if len(point_ids) == 3:
                cells_data.append(point_ids)
            elif len(point_ids) == 4:
                # 四边形拆为两个三角形
                cells_data.append([point_ids[0], point_ids[1], point_ids[2]])
                cells_data.append([point_ids[0], point_ids[2], point_ids[3]])

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"POINTS {len(points)} float\n")
            for pt in points:
                f.write(f"{pt[0]:.2f} {pt[1]:.2f}\n")

            f.write(f"\nCELLS {len(cells_data)} {len(cells_data) * 3}\n")
            for cell in cells_data:
                f.write(f"{int(cell[0])} {int(cell[1])} {int(cell[2])}\n")

            f.write(f"\nCELL_DATA {len(cells_data)}\n")
            f.write("SCALARS resistivity float 1\n")
            f.write("LOOKUP_TABLE default\n")
            resistivity = self.cell_params.get("resistivity", np.ones(self.mesh.n_cells) * 100.0)
            for rho in resistivity:
                f.write(f"{rho:.2f}\n")

    def _export_em2d_format(self, filepath, survey_x_positions=None, survey_frequencies=None):
        """导出EM2D正演格式"""
        if self.mesh is None:
            raise ValueError("请先生成网格！")

        points = self.mesh.points[:, [0, 2]]
        
        cells_data = []
        for i in range(self.mesh.n_cells):
            cell = self.mesh.get_cell(i)
            point_ids = cell.point_ids
            if len(point_ids) == 3:
                cells_data.append(point_ids)
            elif len(point_ids) == 4:
                cells_data.append([point_ids[0], point_ids[1], point_ids[2]])
                cells_data.append([point_ids[0], point_ids[2], point_ids[3]])

        resistivity = self.cell_params.get("resistivity", np.ones(len(cells_data)) * 100.0)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("# EM2D Forward Modeling Mesh File\n")
            f.write("# Generated by GeoModel (Gmsh)\n\n")

            f.write(f"# Number of nodes: {len(points)}\n")
            f.write(f"# Number of elements: {len(cells_data)}\n\n")

            f.write(f"POINTS {len(points)}\n")
            for i, pt in enumerate(points):
                f.write(f"{i + 1:8d}  {pt[0]:15.6f}  {pt[1]:15.6f}\n")
            f.write("\n")

            f.write(f"ELEMENTS {len(cells_data)}\n")
            for i, cell in enumerate(cells_data):
                f.write(f"{i + 1:8d}  {int(cell[0]) + 1:8d}  {int(cell[1]) + 1:8d}  {int(cell[2]) + 1:8d}\n")
            f.write("\n")

            f.write(f"RESISTIVITY {len(cells_data)}\n")
            for i, rho in enumerate(resistivity):
                f.write(f"{i + 1:8d}  {rho:15.6f}\n")
            f.write("\n")

            if survey_x_positions is not None and len(survey_x_positions) > 0:
                f.write(f"SURVEY_POSITIONS {len(survey_x_positions)}\n")
                for i, x_pos in enumerate(survey_x_positions):
                    f.write(f"{i + 1:8d}  {x_pos:15.6f}\n")
                f.write("\n")

            if survey_frequencies is not None and len(survey_frequencies) > 0:
                f.write(f"SURVEY_FREQUENCIES {len(survey_frequencies)}\n")
                for i, freq in enumerate(survey_frequencies):
                    f.write(f"{i + 1:8d}  {freq:15.6f}\n")
                f.write("\n")

            f.write("# End of file\n")


class MeshQualityChecker:
    """网格质量检查工具"""
    def __init__(self, mesh_generator):
        self.generator = mesh_generator
        self.quality_metrics = {}

    def check_quality(self):
        """检查网格质量"""
        if self.generator.mesh is None:
            return {}

        mesh = self.generator.mesh
        
        # 计算每个三角形的长宽比
        aspect_ratios = []
        for i in range(mesh.n_cells):
            cell = mesh.get_cell(i)
            pts = cell.points
            if len(pts) >= 3:
                edges = [
                    np.linalg.norm(pts[0] - pts[1]),
                    np.linalg.norm(pts[1] - pts[2]),
                    np.linalg.norm(pts[2] - pts[0])
                ]
                aspect_ratios.append(max(edges) / (min(edges) + 1e-10))

        areas = mesh.compute_cell_sizes(area=True)["Area"]

        self.quality_metrics = {
            "aspect_ratio": aspect_ratios,
            "area": areas,
            "avg_aspect_ratio": np.mean(aspect_ratios) if aspect_ratios else 0,
            "min_area": np.min(areas) if len(areas) > 0 else 0,
            "max_area": np.max(areas) if len(areas) > 0 else 0
        }
        return self.quality_metrics

    def get_report(self):
        """生成质量检查报告"""
        if not self.quality_metrics:
            return "未进行网格质量检查！"

        report = f"""
        网格质量报告
        ============
        单元总数：{len(self.quality_metrics['aspect_ratio'])}
        平均长宽比：{self.quality_metrics['avg_aspect_ratio']:.2f}（理想值≈1）
        最小单元面积：{self.quality_metrics['min_area']:.2f} m²
        最大单元面积：{self.quality_metrics['max_area']:.2f} m²
        质量评级：{'优秀' if self.quality_metrics['avg_aspect_ratio'] < 2 else '良好' if self.quality_metrics['avg_aspect_ratio'] < 3 else '较差'}
        """
        return report
