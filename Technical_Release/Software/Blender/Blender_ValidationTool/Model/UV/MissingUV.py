# -*- coding: utf-8 -*-
"""
Missing UV - mesh không có UV map nào, hoặc có face mà UV bị dồn về 1
điểm (diện tích UV = 0) trong khi face 3D có diện tích. Unreal cần UV0
cho texture và để sinh lightmap UV.

check_object(obj) -> list[int] face index | ["no UV map"] | None
"""

from .._util import bmesh_of, is_mesh, highlight_components

UV_AREA_EPS = 1e-12


def _uv_area(face, uv_layer):
    uvs = [l[uv_layer].uv for l in face.loops]
    area = 0.0
    n = len(uvs)
    for i in range(n):
        a, b = uvs[i], uvs[(i + 1) % n]
        area += a.x * b.y - b.x * a.y
    return abs(area) * 0.5


def check_object(obj):
    if not is_mesh(obj):
        return None
    if len(obj.data.uv_layers) == 0:
        return ["no UV map"] if len(obj.data.polygons) else []
    bad = []
    with bmesh_of(obj) as bm:
        uv_layer = bm.loops.layers.uv.active
        if uv_layer is None:
            return ["no UV map"]
        for f in bm.faces:
            if f.calc_area() > 1e-10 and _uv_area(f, uv_layer) <= UV_AREA_EPS:
                bad.append(f.index)
    return bad


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'FACE')
