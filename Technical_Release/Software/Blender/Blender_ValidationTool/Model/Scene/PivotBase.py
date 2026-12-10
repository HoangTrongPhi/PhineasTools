# -*- coding: utf-8 -*-
"""
Pivot Bottom-Center - với static mesh trong Unreal, pivot nên nằm ở đáy,
chính giữa (để đặt asset xuống sàn và snap đúng). Asset AI (Meshy/Tripo)
thường có pivot ở tâm bounding box.

Kiểm tra trong local space của mesh:
  - tâm X, Y của bounding box ~ 0
  - đáy Z của bounding box  ~ 0
Sai số = 1% kích thước lớn nhất (tối thiểu 0.1 mm).

Fix: nút "Prepare for Unreal" (Origin -> Bottom Center).

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, select_objects


def local_bounds(obj):
    vs = obj.data.vertices
    if not vs:
        return None
    xs = [v.co.x for v in vs]
    ys = [v.co.y for v in vs]
    zs = [v.co.z for v in vs]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def check_object(obj):
    if not is_mesh(obj):
        return None
    b = local_bounds(obj)
    if b is None:
        return []
    (x0, y0, z0), (x1, y1, z1) = b
    size = max(x1 - x0, y1 - y0, z1 - z0)
    tol = max(size * 0.01, 1e-4)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    issues = []
    if abs(cx) > tol or abs(cy) > tol:
        issues.append(f"pivot not centered on X/Y (offset {cx:.3f}, {cy:.3f})")
    if abs(z0) > tol:
        issues.append(f"pivot not at bottom (min Z = {z0:.3f})")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
