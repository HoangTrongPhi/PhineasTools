# -*- coding: utf-8 -*-
"""
UV Out of Range - face có UV nằm ngoài [0, 1]. Asset AI dùng texture
unique (không tiling) nên UV phải nằm trong 0-1; nằm ngoài sẽ lấy nhầm
pixel khi Unreal clamp/wrap.

check_object(obj) -> list[int] face index | None
"""

from .._util import bmesh_of, is_mesh, highlight_components

EPS = 1e-4


def check_object(obj):
    if not is_mesh(obj):
        return None
    if len(obj.data.uv_layers) == 0:
        return []
    bad = []
    with bmesh_of(obj) as bm:
        uv_layer = bm.loops.layers.uv.active
        if uv_layer is None:
            return []
        lo, hi = -EPS, 1.0 + EPS
        for f in bm.faces:
            for l in f.loops:
                u, v = l[uv_layer].uv
                if u < lo or u > hi or v < lo or v > hi:
                    bad.append(f.index)
                    break
    return bad


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'FACE')
