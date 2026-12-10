# -*- coding: utf-8 -*-
"""
Loose Geometry - đỉnh không thuộc cạnh nào và cạnh không thuộc face nào.
Rác thường gặp sau khi decimate / remesh asset AI; Unreal bỏ qua nhưng
làm sai bounds và pivot.

check_object(obj) -> list[int] vert index | None
"""

from .._util import bmesh_of, is_mesh, highlight_components


def check_object(obj):
    if not is_mesh(obj):
        return None
    bad = set()
    with bmesh_of(obj) as bm:
        for v in bm.verts:
            if not v.link_edges:
                bad.add(v.index)
        for e in bm.edges:
            if not e.link_faces:
                bad.update(v.index for v in e.verts)
    return sorted(bad)


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'VERT')
