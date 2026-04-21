import os
import numpy as np
import meshio
import pyvista as pv
import json

class MeshExporter:
    """多格式网格导出工具"""
    @staticmethod
    def export_vtk(mesh, filepath, params=None):
        """导出VTK格式（带参数）"""
        if params:
            for key, value in params.items():
                mesh[key] = value
        mesh.save(filepath)

    @staticmethod
    def export_gmsh(mesh, filepath, cell_type):
        """导出Gmsh格式"""
        if isinstance(mesh, pv.PolyData):
            cells = []
            if cell_type == "quad":
                cells = [("quad", mesh.faces.reshape(-1, 5)[:, 1:])]
            elif cell_type == "tri":
                cells = [("triangle", mesh.faces.reshape(-1, 4)[:, 1:])]
            meshio.write(filepath, meshio.Mesh(mesh.points, cells))
        elif isinstance(mesh, pv.UnstructuredGrid):
            cell_data = mesh.cells_dict
            cells = []
            for ctype, cdata in cell_data.items():
                if ctype == "hexahedron":
                    cells.append(("hexahedron", cdata))
                elif ctype == "tetra":
                    cells.append(("tetra", cdata))
            meshio.write(filepath, meshio.Mesh(mesh.points, cells))

    @staticmethod
    def export_csv(mesh, filepath):
        """导出节点坐标CSV"""
        points = mesh.points
        header = "x,z" if points.shape[1] == 2 else "x,y,z"
        np.savetxt(filepath, points, delimiter=",", header=header, comments="")

    @staticmethod
    def export_dzt(mesh, filepath, params=None):
        """导出IDS设备兼容DZT格式"""
        # 写入头信息
        header = {
            "n_samples": len(mesh.points),
            "n_traces": mesh.n_cells,
            "dim": mesh.points.shape[1],
            "cell_type": "quad" if mesh.n_cells == (mesh.n_points - int(np.sqrt(mesh.n_points)))**2 else "tri"
        }
        # 写入二进制数据
        with open(filepath, "wb") as f:
            # 1024字节头
            header_bytes = json.dumps(header).encode("utf-8")
            f.write(header_bytes)
            f.write(b"\x00" * (1024 - len(header_bytes)))
            # 节点数据
            f.write(mesh.points.astype(np.float32).tobytes())
            # 单元数据
            if isinstance(mesh, pv.PolyData):
                f.write(mesh.faces.astype(np.int32).tobytes())
            elif isinstance(mesh, pv.UnstructuredGrid):
                f.write(mesh.cells.astype(np.int32).tobytes())
            # 参数数据
            if params:
                for key, value in params.items():
                    f.write(np.array(value, dtype=np.float32).tobytes())

    @staticmethod
    def export_param_file(filepath, params, param_type="rho"):
        """导出参数文本文件"""
        if param_type in params:
            np.savetxt(filepath, params[param_type], fmt="%.4f", header=param_type, comments="")

    @staticmethod
    def export_all(mesh, base_path, params=None):
        """一键导出所有格式"""
        # 创建导出目录
        os.makedirs(os.path.dirname(base_path), exist_ok=True)
        
        # 导出VTK
        vtk_path = f"{base_path}.vtk"
        MeshExporter.export_vtk(mesh, vtk_path, params)
        
        # 导出Gmsh
        gmsh_path = f"{base_path}.msh"
        cell_type = "quad" if mesh.n_cells == (mesh.n_points - int(np.sqrt(mesh.n_points)))**2 else "tri"
        MeshExporter.export_gmsh(mesh, gmsh_path, cell_type)
        
        # 导出CSV
        csv_path = f"{base_path}.csv"
        MeshExporter.export_csv(mesh, csv_path)
        
        # 导出参数
        if params and "rho" in params:
            param_path = f"{base_path}_rho.txt"
            MeshExporter.export_param_file(param_path, params, "rho")
        
        return {
            "vtk": vtk_path,
            "gmsh": gmsh_path,
            "csv": csv_path,
            "param": param_path if params else None
        }