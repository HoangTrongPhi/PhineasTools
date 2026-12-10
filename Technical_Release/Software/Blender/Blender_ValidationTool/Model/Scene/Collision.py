# -*- coding: utf-8 -*-
"""
UCX Collision - mesh SM_<Name> nên có collision tuỳ biến đặt tên
UCX_/UBX_/USP_/UCP_<SM_Name>[_NN] để Unreal không phải tự sinh (thường
thô hoặc quá nặng với mesh AI). Mỗi UCX_ phải là khối LỒI, nếu không
Unreal sẽ bỏ qua hoặc tự bọc convex hull sai hình.

- Thiếu collision chỉ là lỗi khi bật "Require Collision" trong Settings
  (mặc định bật).
- Collision có nhưng không lồi -> lỗi.
- Object là collision thì bỏ qua.

Tạo collision: add-on AI Asset Prep > "Generate UCX Collision".

check_object(obj) -> list[str] | None
"""

import re

import bpy

from .._util import bmesh_of, is_mesh, select_objects, setting

COLLISION_PREFIXES = ("UCX_", "UBX_", "USP_", "UCP_")
CONVEX_EPS = 1e-4


def collisions_for(obj):
    """Các object collision gắn với obj theo quy tắc đặt tên của Unreal."""
    pat = re.compile(r"^(UCX|UBX|USP|UCP)_" + re.escape(obj.name) + r"(_\d+)?(\.\d{3})?$")
    return [o for o in bpy.data.objects if pat.match(o.name)]


def is_convex(col_obj):
    """Mọi vertex đều nằm phía sau (hoặc trên) mặt phẳng của mọi face."""
    with bmesh_of(col_obj) as bm:
        if len(bm.faces) < 4:
            return False
        bm.normal_update()
        size = max(col_obj.dimensions) or 1.0
        eps = CONVEX_EPS * size
        coords = [v.co.copy() for v in bm.verts]
        # Normal có thể quay vào trong: chấp nhận nếu toàn bộ cùng một phía.
        for sign in (1.0, -1.0):
            ok = True
            for f in bm.faces:
                n = f.normal * sign
                d = n.dot(f.verts[0].co)
                if any(n.dot(c) - d > eps for c in coords):
                    ok = False
                    break
            if ok:
                return True
    return False


def check_object(obj):
    if not is_mesh(obj):
        return None
    if obj.name.startswith(COLLISION_PREFIXES):
        return []
    cols = collisions_for(obj)
    if not cols:
        if setting("require_collision", True):
            return [f"no collision (expected UCX_{obj.name}_00)"]
        return []
    issues = []
    for c in cols:
        if c.type != 'MESH' or c.data is None:
            issues.append(f"'{c.name}' is not a mesh")
        elif c.name.startswith("UCX_") and not is_convex(c):
            issues.append(f"'{c.name}' is not convex")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
