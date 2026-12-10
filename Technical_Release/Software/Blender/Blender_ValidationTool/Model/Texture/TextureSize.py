# -*- coding: utf-8 -*-
"""
Texture Size - kích thước texture phải là lũy thừa của 2 (mipmap/streaming
trong Unreal) và không vượt `max_tex_size` trong Settings (mặc định 4096).

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, object_images, setting, select_objects


def _pow2(n):
    return n > 0 and (n & (n - 1)) == 0


def check_object(obj):
    if not is_mesh(obj):
        return None
    max_size = int(setting("max_tex_size", 4096))
    issues = []
    for img in object_images(obj):
        w, h = img.size[0], img.size[1]
        if w == 0 or h == 0:
            continue  # không đọc được pixel -> MissingTexture lo
        if not (_pow2(w) and _pow2(h)):
            issues.append(f"'{img.name}' {w}x{h} is not power of two")
        if max_size > 0 and max(w, h) > max_size:
            issues.append(f"'{img.name}' {w}x{h} > max {max_size}")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
