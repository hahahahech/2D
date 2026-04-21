"""
块体生成器 (Block Generator)

从 CAD2DEditor 中提取的块体生成逻辑，封装为独立的类。

主要功能：
1. 检测闭合区域
2. 分配块体属性
3. 准备填充数据
4. 处理剩余区域

使用示例：
    generator = BlockGenerator(model, lines, status_bar)
    result = generator.generate_blocks()
    
    # 获取结果
    closed_regions = result['closed_regions']
    region_fills = result['region_fills']
"""

import numpy as np
from typing import List, Dict, Any, Tuple, Optional, TYPE_CHECKING
from PyQt6.QtWidgets import QApplication, QMessageBox

from .topology_region_detector import TopologyRegionDetector

# 导入 shapely 几何库
from shapely.geometry import Polygon, Point


class BlockGenerator:
    """块体生成器类
    
    负责从线条数据检测闭合区域并生成块体填充数据。
    """
    
    def __init__(self, model, lines, status_bar=None, parent=None):
        """
        初始化块体生成器
        
        Args:
            model: 模型对象，包含 extent、block_annotations、blocks 等属性
            lines: 线条数据列表，格式为 [{"id": int, "points": [[x, z], ...], "draw_mode": str, ...}, ...]
            status_bar: 状态栏对象，用于显示进度信息
            parent: 父对象（可选，用于引用）
        """
        self.model = model
        self.lines = lines
        self.status_bar = status_bar
        self.parent = parent  # 保存父对象引用，但不用于Qt继承
        
        # 结果存储
        self.closed_regions = []
        self.region_fills = []
    
    def generate_blocks(self, stratum_line_edit_mode=False) -> Dict[str, Any]:
        """
        生成块体的主方法
        
        Args:
            stratum_line_edit_mode: 是否处于地层线编辑模式
            
        Returns:
            Dict[str, Any]: 包含生成结果的字典
                {
                    'success': bool,           # 是否成功
                    'closed_regions': list,    # 闭合区域列表
                    'region_fills': list,      # 填充数据列表
                    'message': str,            # 状态消息
                    'error': str,              # 错误信息（如果有）
                }
        """
        try:
            # 0. 检查地层线编辑模式
            if stratum_line_edit_mode:
                return self._handle_stratum_mode()
            
            # 1. 检查基本条件
            if not self.lines:
                return self._return_error("请先绘制线条以形成闭合区域")
            
            # 2. 检测闭合区域
            regions_result = self._detect_closed_regions()
            if not regions_result['success']:
                return regions_result
            
            # 3. 分配块体属性
            self._assign_block_properties_to_regions()
            
            # 4. 添加剩余区域
            self._add_remaining_region_to_closed_regions()
            
            # 5. 准备填充数据
            self._prepare_region_fills()
            
            # 6. 准备剩余区域填充
            self._prepare_remaining_region_fill()
            
            # 7. 排序填充数据
            self._sort_region_fills()
            
            # 8. 生成成功消息
            message = self._generate_success_message()
            
            return {
                'success': True,
                'closed_regions': self.closed_regions,
                'region_fills': self.region_fills,
                'message': message,
                'error': None
            }
            
        except Exception as e:
            import traceback
            error_msg = f"创建块体时出错: {str(e)}\n{traceback.format_exc()}"
            print(error_msg)
            
            if self.status_bar:
                self.status_bar.showMessage(error_msg)
            
            return {
                'success': False,
                'closed_regions': [],
                'region_fills': [],
                'message': None,
                'error': error_msg
            }
    
    def _handle_stratum_mode(self) -> Dict[str, Any]:
        """处理地层线编辑模式"""
        if self.status_bar:
            self.status_bar.showMessage("地层线编辑模式已激活，已清除块体填充颜色")
        
        return {
            'success': True,
            'closed_regions': [],
            'region_fills': [],
            'message': "地层线编辑模式已激活，已清除块体填充颜色",
            'error': None
        }
    
    def _return_error(self, message: str) -> Dict[str, Any]:
        """返回错误结果"""
        if self.status_bar:
            self.status_bar.showMessage(message)
        
        return {
            'success': False,
            'closed_regions': [],
            'region_fills': [],
            'message': None,
            'error': message
        }
    
    def _detect_closed_regions(self) -> Dict[str, Any]:
        """
        检测闭合区域（五阶段拓扑算法）
        
        流程：
        1. 准备线条数据和种子点
        2. 使用 TopologyRegionDetector 执行五阶段检测：
           - 阶段1：几何原子化（打断交点、吸附缝隙）
           - 阶段2：最小闭合环提取（polygonize / 左转算法）
           - 阶段3：空间层级树构建（包含关系 + 奇偶规则）
           - 阶段4：最终几何重构（组装 Shell 和 Holes）
           - 阶段5：属性映射（种子点匹配）
        3. 回退到旧算法（如果新算法失败）
        """
        try:
            print("开始创建块体...")
            print(f"检测到 {len(self.lines)} 条线条")
            
            # 1. 准备线条数据
            raw_line_data = self._prepare_raw_line_data()
            if not raw_line_data:
                return self._return_error("没有有效的线条数据")
            
            # 2. 准备种子点数据
            seed_points_list = self._prepare_seed_points()
            
            # 3. 使用拓扑区域检测器（五阶段算法）
            xmin, xmax, zmin, zmax = self.model.extent
            
            detector = TopologyRegionDetector(
                snap_tolerance=1.0,
                node_tolerance=1e-6
            )
            
            detected_regions = detector.detect(
                raw_line_data,
                [xmin, xmax, zmin, zmax],
                seed_points_list
            )
            
            if detected_regions:
                self.closed_regions = detected_regions
                print(f"拓扑算法检测到 {len(self.closed_regions)} 个闭合区域")
                for i, region in enumerate(self.closed_regions):
                    print(f"  区域 {i+1}: 面积={region['area']:.2f}, "
                          f"边界点数={len(region.get('boundary', []))}, "
                          f"种子点={len(region.get('matching_seeds', []))}")
                return {'success': True}
            else:
                return self._return_error("未检测到闭合区域，请检查线条是否形成封闭空间")
                
        except Exception as e:
            import traceback
            print(f"拓扑算法异常: {e}")
            traceback.print_exc()
            return self._return_error(f"检测闭合区域时出错: {str(e)}")
    
    def _prepare_raw_line_data(self) -> List[Dict]:
        """准备原始线条数据"""
        raw_line_data = []
        for line in self.lines:
            if len(line.get("points", [])) >= 2:
                raw_line_data.append({
                    "id": line.get("id", -1),
                    "points": np.array(line["points"]),
                    "draw_mode": line.get("draw_mode", "polyline"),
                    "color": line.get("color"),
                    "layer": line.get("layer")
                })
        return raw_line_data
    
    def _prepare_seed_points(self) -> Optional[List[Tuple[float, float]]]:
        """准备种子点数据"""
        seed_points_list = None
        
        if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
            seed_points_list = []
            print(f"第二步：准备种子点数据，共 {len(self.model.block_annotations)} 个种子点:")
            
            for idx, ann in enumerate(self.model.block_annotations):
                pos = ann.get("position", [0, 0])
                block_name = ann.get("block_name", "")
                if len(pos) >= 2:
                    seed_points_list.append((pos[0], pos[1]))
                    print(f"  种子点 {idx+1}: {block_name} @ ({pos[0]:.1f}, {pos[1]:.1f})")
        
        return seed_points_list
    
    def _assign_block_properties_to_regions(self):
        """根据块体标注为闭合区域分配属性"""
        if self.status_bar:
            self.status_bar.showMessage("正在分配块体属性...")
        QApplication.processEvents()
        
        # 检查是否有标注和块体定义
        has_annotations = hasattr(self.model, 'block_annotations') and self.model.block_annotations
        has_blocks = hasattr(self.model, 'blocks') and self.model.blocks
        
        if not has_annotations or not has_blocks:
            # 使用默认属性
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
            from shapely.geometry import Polygon, Point
            
            for region_idx, region in enumerate(self.closed_regions):
                # 获取多边形对象
                poly = region.get("shapely_polygon")
                if poly is None:
                    # 从boundary创建多边形
                    boundary = np.array(region["boundary"])
                    if len(boundary) < 3:
                        self._assign_default_properties(region, "默认")
                        continue
                    
                    poly_coords = [(p[0], p[1]) for p in boundary]
                    try:
                        poly = Polygon(poly_coords)
                        if not poly.is_valid:
                            poly = poly.buffer(0)
                    except:
                        self._assign_default_properties(region, "默认")
                        continue
                
                # 查找区域内的块体标注
                annotations_in_region = self._find_annotations_in_region(poly, block_map)
                
                # 分配属性
                if annotations_in_region:
                    self._assign_properties_from_annotations(region, annotations_in_region, poly, region_idx)
                else:
                    self._assign_default_properties(region, f"未标注区域{region_idx + 1}")
                    
        except ImportError:
            # 如果没有shapely，使用原来的方法
            self._assign_properties_without_shapely(block_map)
    
    def _find_annotations_in_region(self, poly, block_map: Dict) -> List[Dict]:
        """查找区域内的块体标注"""
        annotations_in_region = []
        
        for annotation in self.model.block_annotations:
            pos = annotation.get("position", [0, 0])
            if len(pos) < 2:
                continue
            
            from shapely.geometry import Point
            point = Point(pos[0], pos[1])
            
            try:
                if poly.contains(point):
                    block_name = annotation.get("block_name", "")
                    if block_name and block_name in block_map:
                        annotations_in_region.append({
                            "name": block_name,
                            "properties": block_map[block_name],
                            "position": pos
                        })
            except Exception as e:
                print(f"判断标注点是否在区域内时出错: {e}")
                continue
        
        return annotations_in_region
    
    def _assign_properties_from_annotations(self, region: Dict, annotations_in_region: List[Dict], poly, region_idx: int):
        """从标注分配属性"""
        if len(annotations_in_region) > 1:
            # 智能分配：排除被更小区域包含的标注点
            valid_annotations = self._filter_annotations_by_area(annotations_in_region, poly, region_idx)
            
            if len(valid_annotations) > 1:
                # 选择距离区域中心最近的标注
                closest_annotation = self._find_closest_annotation(valid_annotations, poly)
                props = closest_annotation["properties"]
                region["color"] = props["color"]
                region["resistivity"] = props["resistivity"]
                region["block_name"] = closest_annotation["name"]
                print(f"区域 {region_idx + 1} 使用最近标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {closest_annotation['name']}")
            elif len(valid_annotations) == 1:
                props = valid_annotations[0]["properties"]
                region["color"] = props["color"]
                region["resistivity"] = props["resistivity"]
                region["block_name"] = valid_annotations[0]["name"]
                print(f"区域 {region_idx + 1} 使用唯一标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {valid_annotations[0]['name']}")
        else:
            props = annotations_in_region[0]["properties"]
            region["color"] = props["color"]
            region["resistivity"] = props["resistivity"]
            region["block_name"] = annotations_in_region[0]["name"]
            print(f"区域 {region_idx + 1} 使用标注，颜色: {props['color']}, 电阻率: {props['resistivity']} Ω·m, 块体: {annotations_in_region[0]['name']}")
    
    def _filter_annotations_by_area(self, annotations_in_region: List[Dict], poly, region_idx: int) -> List[Dict]:
        """过滤掉被更小区域包含的标注点"""
        valid_annotations = []
        
        for ann in annotations_in_region:
            ann_pos = ann["position"]
            found_in_smaller = False
            
            # 检查该种子点是否在其他更小的区域中
            for other_idx, other_region in enumerate(self.closed_regions):
                if other_idx == region_idx:
                    continue
                
                other_poly = other_region.get("shapely_polygon")
                if other_poly and other_poly.area < poly.area:
                    try:
                        from shapely.geometry import Point
                        if other_poly.contains(Point(ann_pos[0], ann_pos[1])):
                            found_in_smaller = True
                            print(f"  种子点 {ann['name']} @ ({ann_pos[0]:.1f}, {ann_pos[1]:.1f}) 在其他更小区域{other_idx+1}中，从区域{region_idx+1}中移除")
                            break
                    except:
                        pass
            
            if not found_in_smaller:
                valid_annotations.append(ann)
        
        return valid_annotations
    
    def _find_closest_annotation(self, annotations_in_region: List[Dict], poly) -> Dict:
        """找到距离区域中心最近的标注"""
        try:
            centroid = poly.centroid
            closest_annotation = annotations_in_region[0]
            min_dist = float('inf')
            
            for ann in annotations_in_region:
                ann_pos = ann["position"]
                dist = np.sqrt((ann_pos[0] - centroid.x)**2 + (ann_pos[1] - centroid.y)**2)
                if dist < min_dist:
                    min_dist = dist
                    closest_annotation = ann
            
            return closest_annotation
        except:
            return annotations_in_region[0]
    
    def _assign_default_properties(self, region: Dict, block_name: str):
        """分配默认属性"""
        region["color"] = (200, 200, 200)  # 灰色
        region["resistivity"] = 100.0
        region["block_name"] = block_name
        print(f"区域 {block_name} 未找到标注，使用默认灰色填充")
    
    def _assign_properties_without_shapely(self, block_map: Dict):
        """没有shapely时的属性分配"""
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
            
            # 分配属性
            if annotations_in_region:
                props = annotations_in_region[0]["properties"]
                region["color"] = props["color"]
                region["resistivity"] = props["resistivity"]
                region["block_name"] = annotations_in_region[0]["name"]
            else:
                self._assign_default_properties(region, "默认")
    
    def _point_in_polygon(self, x: float, z: float, polygon: np.ndarray) -> bool:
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
    
    def _add_remaining_region_to_closed_regions(self):
        """将剩余区域添加到closed_regions"""
        # 这里可以添加剩余区域的处理逻辑
        # 暂时保持为空，可以根据需要实现
        pass
    
    def _prepare_region_fills(self):
        """准备区域填充数据用于绘制"""
        if self.status_bar:
            self.status_bar.showMessage("正在准备绘制数据...")
        QApplication.processEvents()
        
        self.region_fills = []
        print(f"准备区域填充数据，共有 {len(self.closed_regions)} 个区域")
        
        for idx, region in enumerate(self.closed_regions):
            if "boundary" in region and len(region["boundary"]) >= 3:
                color = region.get("color")
                block_name = region.get("block_name")
                
                # 如果区域没有标注，使用默认颜色填充
                if color is None or block_name is None:
                    print(f"区域 {idx+1} 没有标注，使用默认灰色填充")
                    color = (200, 200, 200)  # 灰色
                    block_name = f"未标注区域{idx+1}"
                
                print(f"处理区域 {idx+1}: 块体名称={block_name}, 颜色={color}, 边界点数={len(region['boundary'])}")
                
                # 确保颜色是RGB格式
                color = self._normalize_color(color)
                
                # 简化边界点（如果需要）
                boundary = self._simplify_boundary(region["boundary"])
                
                # 创建填充数据
                self.region_fills.append({
                    "boundary": boundary,
                    "color": color,
                    "block_name": block_name,
                    "resistivity": region.get("resistivity", 100.0),
                    "alpha": 1.0,  # 完全不透明
                    "zorder": 10   # 较高的绘制层级
                })
        
        print(f"区域填充数据准备完成，共 {len(self.region_fills)} 个区域")
    
    def _normalize_color(self, color) -> Tuple[int, int, int]:
        """标准化颜色格式为RGB(0-255)"""
        if isinstance(color, (list, tuple)) and len(color) >= 3:
            # 如果颜色值在0-1范围，转换为0-255范围
            if all(0 <= c <= 1 for c in color[:3]):
                return tuple(int(c * 255) for c in color[:3])
            else:
                return tuple(int(c) for c in color[:3])
        else:
            return (200, 200, 200)  # 默认灰色
    
    def _simplify_boundary(self, boundary: np.ndarray) -> np.ndarray:
        """简化边界点"""
        # 如果边界点太多，进行简化
        if len(boundary) > 1000:
            # 使用简单的采样方法
            step = max(1, len(boundary) // 200)
            simplified = boundary[::step]
            
            # 确保首尾相连
            if len(simplified) > 0 and not np.allclose(simplified[0], simplified[-1]):
                simplified = np.vstack([simplified, simplified[0:1]])
            
            return simplified
        
        return boundary
    
    def _prepare_remaining_region_fill(self):
        """准备剩余区域的填充"""
        # 这里可以添加剩余区域的填充逻辑
        # 暂时保持为空，可以根据需要实现
        pass
    
    def _sort_region_fills(self):
        """对region_fills按面积排序"""
        if self.region_fills:
            def get_area(fill_data):
                boundary = fill_data.get("boundary", [])
                if len(boundary) < 3:
                    return 0
                try:
                    from shapely.geometry import Polygon
                    poly = Polygon(boundary)
                    return poly.area
                except:
                    return 0
            
            # 按面积从大到小排序（大区域先绘制，小区域后绘制）
            self.region_fills.sort(key=get_area, reverse=True)
    
    def _generate_success_message(self) -> str:
        """生成成功消息"""
        # 输出详细的调试信息
        debug_info = []
        for i, region in enumerate(self.closed_regions):
            block_name = region.get("block_name", "默认")
            color = region.get("color", (200, 200, 200))
            boundary = region.get("boundary", [])
            area = len(boundary)
            debug_info.append(f"区域{i+1}: {block_name}, 颜色RGB: {color}, 边界点数: {area}")
        
        # 输出块体标注信息
        annotation_info = []
        if hasattr(self.model, 'block_annotations') and self.model.block_annotations:
            for ann in self.model.block_annotations:
                pos = ann.get("position", [0, 0])
                name = ann.get("block_name", "")
                annotation_info.append(f"{name}@({pos[0]:.1f},{pos[1]:.1f})")
        
        message = (
            f"块体创建完成 | 检测到 {len(self.closed_regions)} 个闭合区域 | "
            f"标注: {', '.join(annotation_info)} | {', '.join(debug_info[:2])}"
        )
        
        if self.status_bar:
            self.status_bar.showMessage(message)
        
        return message
