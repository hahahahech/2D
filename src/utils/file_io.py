import json
import os
from src.model.layer_manager import LayerManager
from src.model.em2d_model import EM2DModel
from src.model.em3d_model import EM3DModel

class ProjectIO:
    """工程文件保存/加载工具（未加密JSON格式）"""
    
    def __init__(self):
        # 不再使用加密，直接使用JSON格式
        pass

    def save_project(self, filepath, data):
        """保存工程文件（JSON格式，未加密）"""
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"保存失败: {e}")
            return False

    def load_project(self, filepath):
        """加载工程文件（JSON格式，支持向后兼容加密文件）"""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"文件不存在: {filepath}")
        
        # 首先尝试作为JSON文件加载
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                project_data = json.load(f)
            return project_data
        except (json.JSONDecodeError, UnicodeDecodeError) as json_error:
            # JSON加载失败，可能是旧版本的加密文件
            # 尝试作为加密文件加载（向后兼容）
            try:
                from cryptography.fernet import Fernet
                # 尝试使用默认密钥解密（向后兼容）
                default_key = b'26aBivMPBCLPN2a7NLDnQ2XJtBHDGxsUF6EVnheeIq0='
                cipher = Fernet(default_key)
                with open(filepath, "rb") as f:
                    encrypted_data = f.read()
                decrypted_data = cipher.decrypt(encrypted_data)
                project_data = json.loads(decrypted_data.decode("utf-8"))
                print("提示：检测到旧版本加密文件，已成功加载。建议重新保存为新的JSON格式。")
                return project_data
            except Exception as decrypt_error:
                # 既不是JSON文件，也不是可解密的加密文件
                raise ValueError(f"无法加载文件: JSON格式错误({json_error})，尝试解密也失败({decrypt_error})。文件可能已损坏或格式不正确。")
        except (FileNotFoundError, ValueError):
            # 重新抛出这些异常
            raise
        except Exception as e:
            raise ValueError(f"加载文件时发生未知错误: {str(e)}")

    def export_project_json(self, filepath, data):
        """导出未加密JSON格式（用于调试）"""
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"JSON导出失败: {e}")
            return False

    def import_project_json(self, filepath):
        """导入未加密JSON格式"""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"JSON导入失败: {e}")
            return None