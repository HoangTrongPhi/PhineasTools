# -*- coding: utf-8 -*-
"""
Flipped Normals - hai trường hợp:
  1. Winding không nhất quán: 2 face kề nhau đi qua cạnh chung cùng chiều
     -> một trong hai bị lật. Báo các face nằm 2 bên cạnh đó.
  2. Mesh kín (không có boundary) nhưng thể tích có dấu < 0 -> toàn bộ
     mesh bị lộn trong ra ngoài. Báo mọi face.

Unreal render backface culling nên face lật sẽ "biến mất".
Fix: Edit Mode > Mesh > Normals > Recalculate Outside (Shift+N), hoặc nút
"Prepare for Unreal".

check_object(obj) -> list[int] face index | None
"""

from .._util import bmesh_of, is_mesh, highlight_components


def check_object(obj):
    if not is_mesh(obj):
        return None
    bad = set()
    with bmesh_of(obj) as bm:
        closed = True
        for e in bm.edges:
            lf = e.link_faces
            if len(lf) == 1:
                closed = False
            if len(lf) != 2:
                continue
            l1 = next(l for l in e.link_loops if l.face == lf[0])
            l2 = next(l for l in e.link_loops if l.face == lf[1])
            if l1.vert == l2.vert:
                bad.add(lf[0].index)
                bad.add(lf[1].index)
        if not bad and closed and bm.faces:
            try:
                if bm.calc_volume(signed=True) < 0:
                    bad.update(f.index for f in bm.faces)
            except (ValueError, RuntimeError):
                pass
    return sorted(bad)


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'FACE')
