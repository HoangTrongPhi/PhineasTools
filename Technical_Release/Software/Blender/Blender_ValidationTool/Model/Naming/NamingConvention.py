# -*- coding: utf-8 -*-
"""
Naming Convention (Unreal) - theo quy ước phổ biến của Unreal:
  - Object mesh:  SM_<Name>   (collision: UCX_/UBX_/USP_/UCP_<SM name>_NN)
  - Material:     M_<Name> hoặc MI_<Name>
  - Texture:      T_<Name>_<Suffix>   (BC/D, N, ORM, R, M, AO, E...)
  - Chỉ dùng A-Z a-z 0-9 _ (không dấu cách, dấu chấm, tiếng Việt có dấu)

Prefix có thể đổi trong Settings.

check_object(obj) -> list[str] | None
"""

import re

from .._util import is_mesh, object_images, setting, select_objects

VALID_CHARS = re.compile(r"^[A-Za-z0-9_]+$")
COLLISION_PREFIXES = ("UCX_", "UBX_", "USP_", "UCP_")


def _bad_chars(name):
    return not VALID_CHARS.match(name)


def check_object(obj):
    if not is_mesh(obj):
        return None
    sm = setting("prefix_mesh", "SM_")
    mprefixes = tuple(p.strip() for p in setting("prefix_material", "M_,MI_").split(",") if p.strip())
    tp = setting("prefix_texture", "T_")
    issues = []

    name = obj.name
    if not (name.startswith(sm) or name.startswith(COLLISION_PREFIXES)):
        issues.append(f"object '{name}' should start with {sm}")
    if _bad_chars(name):
        issues.append(f"object '{name}' has invalid characters")

    for slot in obj.material_slots:
        mat = slot.material
        if mat is None:
            continue
        if mprefixes and not mat.name.startswith(mprefixes):
            issues.append(f"material '{mat.name}' should start with {'/'.join(mprefixes)}")
        if _bad_chars(mat.name):
            issues.append(f"material '{mat.name}' has invalid characters")

    for img in object_images(obj):
        if not img.name.startswith(tp):
            issues.append(f"texture '{img.name}' should start with {tp}")
        base = img.name.rsplit(".", 1)[0] if img.name.lower().endswith((".png", ".jpg", ".jpeg", ".tga", ".exr")) else img.name
        if _bad_chars(base):
            issues.append(f"texture '{img.name}' has invalid characters")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
