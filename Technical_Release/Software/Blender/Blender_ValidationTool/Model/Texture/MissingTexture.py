# -*- coding: utf-8 -*-
"""
Missing / Invalid Texture - Image Texture node trống, image có đường dẫn
không tồn tại trên đĩa, hoặc image không có pixel data. Unreal sẽ import
material thiếu texture (màu checker / đen).

Image đã pack vào .blend (thường gặp khi import GLB từ Meshy/Tripo) được
coi là hợp lệ - nút Export for Unreal sẽ tự ghi chúng ra file.

check_object(obj) -> list[str] | None
"""

import os

import bpy

from .._util import is_mesh, material_images, select_objects


def image_problem(img):
    """Trả mô tả lỗi của 1 image, hoặc None nếu ổn."""
    if img.source in {'GENERATED', 'VIEWER'}:
        return None
    if img.packed_file is not None:
        return None
    path = bpy.path.abspath(img.filepath) if img.filepath else ""
    if not path:
        return f"image '{img.name}' has no file path"
    if img.source == 'FILE' and not os.path.isfile(path):
        return f"image '{img.name}' file not found: {img.filepath}"
    return None


def check_object(obj):
    if not is_mesh(obj):
        return None
    issues = []
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None or not mat.use_nodes or mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image is None:
                issues.append(f"material '{mat.name}': empty Image Texture node '{node.name}'")
        for _node, img in material_images(mat):
            msg = image_problem(img)
            if msg and msg not in issues:
                issues.append(msg)
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
