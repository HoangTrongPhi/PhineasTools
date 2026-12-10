# -*- coding: utf-8 -*-
"""
Triangle Budget - tổng số tam giác (sau triangulate) vượt ngưỡng
`tri_budget` trong panel Settings. Asset AI thường ra 200k-1M tris; với
mesh không dùng Nanite cần decimate / retopo trước khi vào Unreal.

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, setting, select_objects


def triangle_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def check_object(obj):
    if not is_mesh(obj):
        return None
    budget = int(setting("tri_budget", 100000))
    tris = triangle_count(obj)
    if budget > 0 and tris > budget:
        return [f"{tris} tris > budget {budget}"]
    return []


def check_and_highlight(objs):
    return select_objects(objs, check_object)
