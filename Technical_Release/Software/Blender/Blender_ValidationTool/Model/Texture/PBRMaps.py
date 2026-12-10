# -*- coding: utf-8 -*-
"""
Missing BaseColor / Normal / ORM - material chuẩn Unreal cho asset AI cần
đủ 3 map: BaseColor, Normal, và Roughness + Metallic (+ AO) - đóng gói
thành ORM. Asset AI hay thiếu normal map hoặc chỉ có màu phẳng.

Kiểm trên Principled BSDF của mỗi material:
  - Base Color phải lấy từ Image Texture.
  - Normal phải lấy từ Image Texture (qua Normal Map node)
    - tắt bằng "Require Normal Map" trong Settings.
  - Roughness và Metallic phải lấy từ Image Texture (ORM / MetallicRoughness)
    - tắt bằng "Require ORM" trong Settings.

Tạo ORM / Normal chuẩn: add-on AI Asset Prep > "Textures -> Unreal".

check_object(obj) -> list[str] | None
"""

from .._util import is_mesh, select_objects, setting


def _principled(mat):
    if mat is None or mat.node_tree is None:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return None


def _has_image(socket, depth=5):
    """Socket có (gián tiếp) nhận dữ liệu từ Image Texture có ảnh không."""
    if socket is None or not socket.is_linked or depth <= 0:
        return False
    node = socket.links[0].from_node
    if node.type == 'TEX_IMAGE':
        return node.image is not None
    if node.type == 'GROUP' and node.node_tree is not None:
        # Không đi vào group: coi như có nếu group nhận image ở input bất kỳ.
        return any(_has_image(i, depth - 1) for i in node.inputs)
    return any(_has_image(i, depth - 1) for i in node.inputs)


def material_issues(mat):
    bsdf = _principled(mat)
    if bsdf is None:
        return [f"material '{mat.name}': no Principled BSDF"]
    out = []
    if not _has_image(bsdf.inputs.get("Base Color")):
        out.append(f"material '{mat.name}': missing BaseColor texture")
    if setting("require_normal_map", True) and not _has_image(bsdf.inputs.get("Normal")):
        out.append(f"material '{mat.name}': missing Normal map")
    if setting("require_orm", True):
        for sock in ("Roughness", "Metallic"):
            if not _has_image(bsdf.inputs.get(sock)):
                out.append(f"material '{mat.name}': missing {sock} (ORM) texture")
    return out


def check_object(obj):
    if not is_mesh(obj):
        return None
    if obj.name.startswith(("UCX_", "UBX_", "USP_", "UCP_")):
        return []
    issues = []
    for slot in obj.material_slots:
        if slot.material is None:
            continue  # slot trống đã do check Unused / Empty Materials báo
        for msg in material_issues(slot.material):
            if msg not in issues:
                issues.append(msg)
    return issues


def check_and_highlight(objs):
    return select_objects(objs, check_object)
