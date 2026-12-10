# -*- coding: utf-8 -*-
"""
Unused / Empty Materials - mỗi material slot sẽ thành 1 element (draw call)
trong Unreal, nên phải sạch:
  - object không có material nào
  - slot rỗng (không gán material)
  - slot có material nhưng không face nào dùng
  - cùng 1 material bị gán ở nhiều slot

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, select_objects


def check_object(obj):
    if not is_mesh(obj):
        return None
    slots = obj.material_slots
    if len(slots) == 0:
        return ["no material assigned"]
    used = set(p.material_index for p in obj.data.polygons)
    issues = []
    seen = {}
    for i, slot in enumerate(slots):
        if slot.material is None:
            issues.append(f"slot {i} is empty")
            continue
        if i not in used:
            issues.append(f"slot {i} '{slot.material.name}' not used by any face")
        name = slot.material.name
        if name in seen:
            issues.append(f"material '{name}' duplicated in slots {seen[name]} and {i}")
        else:
            seen[name] = i
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
