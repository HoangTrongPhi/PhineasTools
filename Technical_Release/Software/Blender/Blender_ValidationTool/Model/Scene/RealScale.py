# -*- coding: utf-8 -*-
"""
Units & Real Scale - Unreal dùng cm, Blender export FBX đúng tỉ lệ khi
scene là Metric với Unit Scale = 1.0 (1 Blender unit = 1 m = 100 UU).

Kiểm tra:
  - Scene Unit System = METRIC, Unit Scale = 1.0
  - Kích thước lớn nhất của object (world, m) nằm trong
    [min_size_m, max_size_m] của Settings. Asset AI thường bị chuẩn hoá
    về hộp ~1-2 m hoặc 0.01 m bất kể vật thật lớn cỡ nào -> cần scale lại.

check_object(obj) -> list[str] | None
"""

import bpy

from .._util import is_mesh, setting, select_objects


def scene_unit_issues(scene):
    us = scene.unit_settings
    issues = []
    if us.system != 'METRIC':
        issues.append(f"scene unit system is {us.system} (need METRIC)")
    if abs(us.scale_length - 1.0) > 1e-6:
        issues.append(f"scene unit scale is {us.scale_length:g} (need 1.0)")
    return issues


def check_object(obj):
    if not is_mesh(obj):
        return None
    issues = scene_unit_issues(bpy.context.scene)
    lo = float(setting("min_size_m", 0.01))
    hi = float(setting("max_size_m", 100.0))
    size = max(obj.dimensions)
    if size <= 0:
        return issues
    if size < lo:
        issues.append(f"size {size:.4f} m < min {lo:g} m")
    elif size > hi:
        issues.append(f"size {size:.2f} m > max {hi:g} m")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
