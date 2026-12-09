# -*- coding: utf-8 -*-
"""
Default Names - tên mặc định do Blender hoặc tool AI sinh ra, vô nghĩa
khi vào Content Browser của Unreal: Cube, Mesh_0, geometry_0, node_0,
Material.001, tripo_..., meshy_..., hoặc tên có hậu tố ".001".

Kiểm tra object, mesh data và material.

check_object(obj) -> list[str] | None
"""

import re

from .._util import is_mesh, select_objects

DEFAULT_RE = re.compile(
    r"^(?:SM_|M_|MI_)?(cube|sphere|plane|cylinder|cone|torus|icosphere|suzanne|"
    r"mesh|object|geometry|geom|node|model|default|defaultmaterial|material|mat|untitled|"
    r"scene|root|tripo|meshy|rodin|hunyuan|world)"
    r"(?:[._ -]?\d+)?$",
    re.IGNORECASE,
)
AI_PREFIX_RE = re.compile(r"^(tripo|meshy|rodin|hunyuan)[_-]", re.IGNORECASE)
DUP_SUFFIX_RE = re.compile(r"\.\d{3}$")


def is_default_name(name):
    return bool(DEFAULT_RE.match(name) or AI_PREFIX_RE.match(name) or DUP_SUFFIX_RE.search(name))


def check_object(obj):
    if not is_mesh(obj):
        return None
    issues = []
    if is_default_name(obj.name):
        issues.append(f"object '{obj.name}' has a default name")
    if obj.data.name != obj.name and is_default_name(obj.data.name):
        issues.append(f"mesh data '{obj.data.name}' has a default name")
    for slot in obj.material_slots:
        if slot.material and is_default_name(slot.material.name):
            issues.append(f"material '{slot.material.name}' has a default name")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
