# -*- coding: utf-8 -*-
"""
Degenerate Geometry - face có diện tích ~0 hoặc chứa cạnh độ dài ~0.
Gây lỗi tangent / shading đen trong Unreal và bị UE cảnh báo
"degenerate triangles" khi build mesh.

check_object(obj) -> list[int] face index | None
"""

from .._util import bmesh_of, is_mesh, highlight_components

AREA_EPS = 1e-10
LENGTH_EPS = 1e-6


def check_object(obj):
    if not is_mesh(obj):
        return None
    bad = []
    with bmesh_of(obj) as bm:
        for f in bm.faces:
            if f.calc_area() <= AREA_EPS:
                bad.append(f.index)
                continue
            for e in f.edges:
                if e.calc_length() <= LENGTH_EPS:
                    bad.append(f.index)
                    break
    return bad


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'FACE')
