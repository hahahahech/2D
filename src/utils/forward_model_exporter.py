"""
正演模型导出模块
用于将建模数据导出为正演计算所需的格式
"""

import os
import logging
import numpy as np
from typing import Dict, List, Tuple, Optional


class ForwardModelExporter:
    """正演模型导出器"""
    
    def __init__(self):
        """初始化导出器"""
        self.logger = logging.getLogger(__name__)
    
    def _export_forward_format(self, model, filepath: str) -> bool:
        """
        导出正演模型格式 (.forward文件)
        
        格式要求：
        第1行: 测点个数 频率点个数
        第2行: 测点间距（第一个数代表第一第二个测点的间距，以此类推）
        第3行: 频率点数列
        第4行: 1
        第5行开始: 每行一个测点在不同频率位置的电阻率值（空格分隔）
        
        Args:
            model: EM2DModel对象
            filepath: 导出文件路径
            
        Returns:
            bool: 导出是否成功
        """
        try:
            # 确保导出目录存在
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            # 获取测点数据
            survey_x_positions = model.survey_x_positions
            survey_frequencies = model.survey_frequencies
            
            if survey_x_positions is None or len(survey_x_positions) == 0:
                self.logger.error("没有测点数据，无法导出")
                return False
            
            if survey_frequencies is None or len(survey_frequencies) == 0:
                self.logger.error("没有频率数据，无法导出")
                return False
            
            # 计算测点个数和频率点个数
            num_survey_points = len(survey_x_positions)
            num_frequencies = len(survey_frequencies)
            
            # 计算测点间距（相邻测点之间的距离）
            survey_spacing = []
            if num_survey_points > 1:
                # 对测点位置进行排序
                sorted_positions = np.sort(survey_x_positions)
                for i in range(num_survey_points - 1):
                    spacing = sorted_positions[i + 1] - sorted_positions[i]
                    survey_spacing.append(spacing)
            else:
                survey_spacing = [0.0]  # 如果只有一个测点，间距为0
            
            with open(filepath, 'w', encoding='utf-8') as f:
                # 第1行: 测点个数 频率点个数
                f.write(f"{num_survey_points} {num_frequencies}\n")
                
                # 第2行: 测点间距（空格分隔）
                spacing_str = " ".join([f"{spacing:.6f}" for spacing in survey_spacing])
                f.write(f"{spacing_str}\n")
                
                # 第3行: 频率点数列（空格分隔）
                freq_str = " ".join([f"{freq:.6f}" for freq in survey_frequencies])
                f.write(f"{freq_str}\n")
                
                # 第4行: 1
                f.write("1\n")
                
                # 第5行开始: 每个测点在不同频率位置的电阻率值
                # 格式: 每行代表一个测点，包含该测点在所有频率点的电阻率值
                for i in range(num_survey_points):
                    # 为每个测点生成电阻率值（这里使用示例值，实际应该从模型中获取）
                    resistivity_values = []
                    for j in range(num_frequencies):
                        # TODO: 根据实际模型计算或获取电阻率值
                        # 这里使用默认值作为示例
                        resistivity = 100.0  # 默认电阻率值
                        resistivity_values.append(resistivity)
                    
                    # 写入该测点的电阻率值（空格分隔）
                    resistivity_str = " ".join([f"{r:.6f}" for r in resistivity_values])
                    f.write(f"{resistivity_str}\n")
            
            self.logger.info(f"正演模型已导出至: {filepath}")
            self.logger.info(f"测点个数: {num_survey_points}, 频率点个数: {num_frequencies}")
            self.logger.info(f"已输出 {num_survey_points} 行电阻率数据")
            return True
            
        except Exception as e:
            self.logger.error(f"导出正演格式失败: {str(e)}")
            return False
    

