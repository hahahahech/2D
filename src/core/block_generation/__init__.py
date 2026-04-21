"""
块体生成模块 (Block Generation Module)

该模块包含了从线条检测闭合空间到生成块体的完整功能。

核心组件：
- topology_region_detector.py: 拓扑闭合区域检测器（五阶段流程）
- block_generator.py: 块体生成器（调用检测器并分配属性）
- line_intersection_checker.py: 线段相交检测器

使用示例：
    from src.core.block_generation import BlockGenerator
    
    generator = BlockGenerator(model, lines, status_bar)
    result = generator.generate_blocks()
"""

from .topology_region_detector import TopologyRegionDetector
from .block_generator import BlockGenerator
from .line_intersection_checker import LineIntersectionChecker

__all__ = [
    'TopologyRegionDetector',
    'BlockGenerator',
    'LineIntersectionChecker',
]
