# Blender_ValidationTool/Properties.py
#
# Builds ValidationProps dynamically from Config.CHECKS.
# For every check key K, two properties are created:
#   - K           : BoolProperty  (the checkbox)
#   - stt_K       : EnumProperty  (the status)
# No need to ever edit this file when adding a new check —
# edit Config.CHECKS instead.

import bpy

# --- modules ---
from . import Config
from .Status import STATUS_ITEMS, STATUS_NONE

def _build_annotations():
    annotations = {}
    for key, label in Config.iter_checks():
        annotations[key] = bpy.props.BoolProperty(
            name=label, default=False
        )
        annotations[f"stt_{key}"] = bpy.props.EnumProperty(
            items=STATUS_ITEMS, default=STATUS_NONE
        )
    annotations.update(_settings_annotations())
    return annotations


def _settings_annotations():
    """Ngưỡng cấu hình cho các check + tuỳ chọn export Unreal."""
    P = bpy.props
    return {
        "tri_budget": P.IntProperty(
            name="Triangle Budget", default=100000, min=0,
            description="Số tam giác tối đa mỗi mesh (0 = không giới hạn). "
                        "Mesh dùng Nanite có thể đặt 0"),
        "max_uv_sets": P.IntProperty(
            name="Max UV Sets", default=1, min=1, max=8,
            description="Số UV map tối đa. Đặt 2 nếu có lightmap UV riêng"),
        "max_tex_size": P.IntProperty(
            name="Max Texture Size", default=4096, min=0,
            description="Cạnh texture lớn nhất cho phép (0 = không giới hạn)"),
        "min_size_m": P.FloatProperty(
            name="Min Size (m)", default=0.01, min=0.0, precision=3,
            description="Kích thước lớn nhất của object phải >= giá trị này"),
        "max_size_m": P.FloatProperty(
            name="Max Size (m)", default=100.0, min=0.0,
            description="Kích thước lớn nhất của object phải <= giá trị này"),
        "require_lightmap_uv": P.BoolProperty(
            name="Require Lightmap UV", default=False,
            description="Bắt buộc có UV kênh 2 cho lightmap. Tắt nếu dùng Lumen/Nanite "
                        "hoặc để Unreal tự sinh khi import"),
        "require_collision": P.BoolProperty(
            name="Require UCX Collision", default=True,
            description="Bắt buộc có collision UCX_<Mesh>_NN đi kèm mesh"),
        "require_normal_map": P.BoolProperty(
            name="Require Normal Map", default=True,
            description="Material phải có Normal map"),
        "require_orm": P.BoolProperty(
            name="Require ORM", default=True,
            description="Roughness và Metallic phải lấy từ texture (ORM / MetallicRoughness)"),
        "prefix_mesh": P.StringProperty(name="Mesh Prefix", default="SM_"),
        "prefix_material": P.StringProperty(
            name="Material Prefixes", default="M_,MI_",
            description="Các prefix hợp lệ, cách nhau bằng dấu phẩy"),
        "prefix_texture": P.StringProperty(name="Texture Prefix", default="T_"),
        "export_dir": P.StringProperty(
            name="Export Folder", subtype='DIR_PATH', default="//Unreal_Export/",
            description="Thư mục ghi file FBX và texture cho Unreal"),
        "export_flip_green": P.BoolProperty(
            name="Flip Normal Green (OpenGL -> DirectX)", default=True,
            description="Asset GLB (Meshy/Tripo) dùng normal map OpenGL; "
                        "Unreal dùng DirectX. Bật để lật kênh G khi export"),
    }


# Dynamically construct the PropertyGroup. Blender registers properties
# from __annotations__, so injecting them via type() works the same as
# declaring them by hand in a class body.
ValidationProps = type(
    "ValidationProps",
    (bpy.types.PropertyGroup,),
    {"__annotations__": _build_annotations()},
)


def register():
    bpy.utils.register_class(ValidationProps)
    bpy.types.Scene.validation = bpy.props.PointerProperty(type=ValidationProps)


def unregister():
    if hasattr(bpy.types.Scene, "validation"):
        del bpy.types.Scene.validation
    bpy.utils.unregister_class(ValidationProps)
