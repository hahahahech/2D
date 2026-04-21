import numpy as np
from scipy.interpolate import splprep, splev

def b_spline(points, num_samples=500, closed=False):
    """生成B样条曲线"""
    points = np.array(points)
    if len(points) < 2:
        return points[:, 0], points[:, 1]
    
    x = points[:, 0]
    z = points[:, 1]
    
    if closed and len(points) >= 3:
        tck, u = splprep([x, z], s=0, k=3, per=1)
        u_new = np.linspace(0, 1, num_samples)
        x_new, z_new = splev(u_new, tck)
        return x_new, z_new
    
    if len(x) == 2:
        x_new = np.linspace(x[0], x[-1], num_samples)
        z_new = np.linspace(z[0], z[-1], num_samples)
    elif len(x) == 3:
        try:
            tck, u = splprep([x, z], s=0, k=2, per=0)
            u_new = np.linspace(0, 1, num_samples)
            x_new, z_new = splev(u_new, tck)
        except:
            x_new = np.linspace(x[0], x[-1], num_samples)
            z_new = np.linspace(z[0], z[-1], num_samples)
    else:
        try:
            tck, u = splprep([x, z], s=0, k=3, per=0)
            u_new = np.linspace(0, 1, num_samples)
            x_new, z_new = splev(u_new, tck)
        except:
            x_new = np.linspace(x[0], x[-1], num_samples)
            z_new = np.linspace(z[0], z[-1], num_samples)
    
    return x_new, z_new

def line_to_dense_points(line_points, draw_mode, num_samples=500):
    """将折线/B样条转为密集点集"""
    line_points = np.array(line_points)
    if draw_mode == "polyline":
        t = np.linspace(0, len(line_points)-1, num_samples)
        x = np.interp(t, np.arange(len(line_points)), line_points[:, 0])
        z = np.interp(t, np.arange(len(line_points)), line_points[:, 1])
        return np.column_stack((x, z))
    elif draw_mode == "b-spline":
        if len(line_points) < 2:
            return line_points
        tck, u = splprep([line_points[:, 0], line_points[:, 1]], s=0, k=3, per=0)
        u_new = np.linspace(0, 1, num_samples)
        x_new, z_new = splev(u_new, tck)
        return np.column_stack((x_new, z_new))

def is_close(p1, p2, tol=1e-3):
    """判断两点是否接近"""
    return np.linalg.norm(p1 - p2) < tol

def find_intersections(pts1, pts2, tol=1e-3):
    """检测两组点集的交点"""
    intersections = []
    for p1 in pts1:
        for p2 in pts2:
            if is_close(p1, p2):
                intersections.append(p1)
    return np.unique(np.array(intersections), axis=0) if intersections else np.array([])