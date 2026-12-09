# -*- coding: utf-8 -*-
"""
Texture Color Space - map dữ liệu (Normal, Roughness, Metallic, AO, ORM)
phải là Non-Color; Base Color phải là sRGB. Sai color space thì Unreal
import với cờ sRGB sai -> material quá sáng/tối hoặc normal hỏng.

Phát hiện dựa trên node mà Image Texture nối vào:
  - Normal Map node / input Normal / Roughness / Metallic / Separate Color
    -> cần Non-Color
  - input Base Color của Principled BSDF -> cần sRGB

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, select_objects

DATA_INPUTS = {"Normal", "Roughness", "Metallic", "Alpha", "Specular",
               "Specular IOR Level", "Coat Roughness", "Displacement", "Height"}
DATA_NODES = {"NORMAL_MAP", "SEPRGB", "SEPARATE_COLOR", "SEPXYZ", "BUMP",
              "DISPLACEMENT"}


def _usage(node):
    """'data' | 'color' | None, dựa trên các link đầu ra của node."""
    usage = None
    for out in node.outputs:
        if out.name == "Alpha":
            continue
        for link in out.links:
            to_node, to_sock = link.to_node, link.to_socket
            if to_node.type in DATA_NODES or to_sock.name in DATA_INPUTS:
                return 'data'
            if to_node.type == 'BSDF_PRINCIPLED' and to_sock.name == "Base Color":
                usage = 'color'
    return usage


def check_object(obj):
    if not is_mesh(obj):
        return None
    issues = []
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None or not mat.use_nodes or mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type != 'TEX_IMAGE' or node.image is None:
                continue
            cs = node.image.colorspace_settings.name
            usage = _usage(node)
            if usage == 'data' and cs not in {"Non-Color", "Raw", "Linear Rec.709", "Linear"}:
                issues.append(f"'{node.image.name}' used as data but color space is {cs} (need Non-Color)")
            elif usage == 'color' and cs in {"Non-Color", "Raw"}:
                issues.append(f"'{node.image.name}' used as Base Color but color space is {cs} (need sRGB)")
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
