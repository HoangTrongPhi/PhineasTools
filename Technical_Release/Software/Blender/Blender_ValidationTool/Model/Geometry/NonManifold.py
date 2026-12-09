# -*- coding: utf-8 -*-
"""
Non-Manifold - cạnh có > 2 face, cạnh wire (không face), và đỉnh "bowtie"
(2 khối chỉ chạm nhau tại 1 đỉnh). Unreal vẫn import được nhưng sẽ hỏng
normal/tangent, Nanite và lightmap UV generation. Asset AI (Meshy/Tripo)
hay dính lỗi này ở chỗ các mảnh dính nhau.

Cạnh biên (boundary, chỉ 1 face) KHÔNG bị tính - mesh hở là hợp lệ.

check_object(obj) -> list[int] edge index | None
"""

from .._util import bmesh_of, is_mesh, highlight_components


def check_object(obj):
    if not is_mesh(obj):
        return None
    bad = set()
    with bmesh_of(obj) as bm:
        for e in bm.edges:
            n = len(e.link_faces)
            if n == 0 or n > 2:
                bad.add(e.index)
        for v in bm.verts:
            if v.link_faces and not v.is_manifold and not v.is_boundary:
                for e in v.link_edges:
                    bad.add(e.index)
    return sorted(bad)


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'EDGE')
