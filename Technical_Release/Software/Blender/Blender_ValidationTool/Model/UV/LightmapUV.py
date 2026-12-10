# -*- coding: utf-8 -*-
"""
Lightmap UV (UV channel 2) - Unreal dùng UV index 1 cho lightmap khi bake
ánh sáng tĩnh. Lightmap UV phải nằm trong 0-1 và KHÔNG được chồng lấp,
nếu không bóng đổ sẽ lem.

- Thiếu UV kênh 2 chỉ là lỗi khi bật "Require Lightmap UV" trong Settings
  (mặc định tắt: Unreal tự sinh lightmap UV khi import, và asset dùng
  Lumen/Nanite không cần).
- Nếu đã có UV kênh 2 thì luôn kiểm: ngoài 0-1 hoặc chồng lấp -> lỗi.

Tạo lightmap UV: add-on AI Asset Prep > "Lightmap UV".

check_object(obj) -> list[int] face index | ["no lightmap UV ..."] | None
"""

from .._util import bmesh_of, is_mesh, highlight_components, setting
from . import OverlapUV

LIGHTMAP_INDEX = 1
EPS = 1e-4


def _out_of_range(obj):
    bad = []
    with bmesh_of(obj) as bm:
        layers = bm.loops.layers.uv
        if len(layers) <= LIGHTMAP_INDEX:
            return bad
        uv = layers[LIGHTMAP_INDEX]
        lo, hi = -EPS, 1.0 + EPS
        for f in bm.faces:
            for l in f.loops:
                u, v = l[uv].uv
                if u < lo or u > hi or v < lo or v > hi:
                    bad.append(f.index)
                    break
    return bad


def check_object(obj):
    if not is_mesh(obj):
        return None
    if obj.name.startswith(("UCX_", "UBX_", "USP_", "UCP_")):
        return []
    if len(obj.data.uv_layers) <= LIGHTMAP_INDEX:
        if setting("require_lightmap_uv", False) and len(obj.data.polygons):
            return ["no lightmap UV (UV channel 2)"]
        return []
    bad = set(_out_of_range(obj))
    bad.update(OverlapUV.check_object(obj, uv_index=LIGHTMAP_INDEX) or [])
    return sorted(bad)


def check_and_highlight(objs):
    return highlight_components(objs, check_object, 'FACE')
