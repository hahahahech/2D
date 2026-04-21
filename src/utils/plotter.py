import numpy as np
import pyvista as pv
from PyQt6.QtWidgets import QWidget

class PlotUtils:
    """可视化渲染工具类"""
    @staticmethod
    def create_2d_plotter(parent: QWidget = None):
        """创建2D绘图器"""
        plotter = pv.Plotter(off_screen=parent is None)
        plotter.set_background("#f0f0f0")
        plotter.add_axes(xlabel="X (m)", ylabel="Z (m)")
        plotter.show_grid()
        plotter.view_xy()
        return plotter

    @staticmethod
    def create_3d_plotter(parent: QWidget = None):
        """创建3D绘图器"""
        plotter = pv.Plotter(off_screen=parent is None)
        plotter.set_background("#f0f0f0")
        plotter.add_axes(xlabel="X (m)", ylabel="Y (m)", zlabel="Z (m)")
        plotter.show_grid()
        plotter.enable_trackball_style()
        return plotter

    @staticmethod
    def plot_layer(plotter, layer):
        """绘制单个图层"""
        if len(layer.points) == 0:
            return
        
        points = np.array(layer.points)
        # 绘制节点
        plotter.add_points(points, color=layer.color, point_size=10, render_points_as_spheres=True)
        # 绘制边线
        if len(points) >= 2:
            plotter.add_lines(points, color=layer.color, line_width=3)
        # 填充闭合区域
        if layer.is_closed():
            poly = pv.PolyData(points)
            poly = poly.delaunay_2d()
            plotter.add_mesh(poly, color=layer.color, opacity=0.3, show_edges=True)

    @staticmethod
    def plot_mesh(plotter, mesh, params=None):
        """绘制网格（带参数可视化）"""
        if mesh is None:
            return
        
        # 基础网格绘制
        plotter.add_mesh(mesh, color="#1f77b4", opacity=0.5, show_edges=True)
        
        # 参数可视化
        if params is not None and "rho" in params:
            mesh["rho"] = params["rho"]
            plotter.add_mesh(mesh, scalars="rho", cmap="jet", opacity=0.7, show_edges=True)
            plotter.add_color_bar(title="电阻率 (Ω·m)")

    @staticmethod
    def save_screenshot(plotter, filepath, size=(1920, 1080)):
        """保存截图"""
        plotter.screenshot(filepath, window_size=size, return_img=False)