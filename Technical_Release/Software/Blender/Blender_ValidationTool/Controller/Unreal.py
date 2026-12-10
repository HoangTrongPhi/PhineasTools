# -*- coding: utf-8 -*-
"""
Blender_ValidationTool/Controller/Unreal.py

Operator cho pipeline asset AI (Meshy / Tripo / ...) -> Unreal Engine:

    validation.preset_unreal   Bật các check nên dùng cho Unreal, tắt phần còn lại.
    validation.prepare_unreal  Tự sửa các lỗi phổ biến của asset AI trên các
                               mesh đang chọn (có Ctrl+Z).
    validation.export_unreal   Export từng mesh ra SM_<name>.fbx + texture
                               T_<...>.png vào Export Folder.
"""

import os
import re

import bpy
from mathutils import Matrix, Vector

from .. import Config
from ..Model._util import is_mesh, material_images, object_images, setting
from ..Model.Naming.DefaultName import is_default_name
from ..Status import STATUS_NONE


# ---------------------------------------------------------------------------
# Naming helpers
# ---------------------------------------------------------------------------
_INVALID = re.compile(r"[^A-Za-z0-9_]+")
_KNOWN_PREFIX = re.compile(r"^(SM|SK|M|MI|T)_", re.IGNORECASE)
_DUP_SUFFIX = re.compile(r"\.\d{3}$")


def clean_name(name):
    """'Mesh.001 ghế gỗ' -> 'Mesh_ghe_go' (chỉ còn A-Z a-z 0-9 _)."""
    import unicodedata
    name = _DUP_SUFFIX.sub("", name)
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = _INVALID.sub("_", name).strip("_")
    return re.sub(r"_+", "_", name) or "Asset"


def base_name(name):
    return _KNOWN_PREFIX.sub("", clean_name(name)) or "Asset"


def asset_base(obj, override=""):
    """Tên gốc của asset: tên nhập tay > tên object nếu có nghĩa > tên file .blend."""
    if override.strip():
        return base_name(override)
    if not is_default_name(obj.name):
        return base_name(obj.name)
    blend = bpy.path.display_name_from_filepath(bpy.data.filepath)
    if blend:
        return base_name(blend)
    return base_name(obj.name)


# Đoán hậu tố texture theo socket mà Image Texture nối vào.
def texture_suffix(node):
    for out in node.outputs:
        for link in out.links:
            to_node, sock = link.to_node, link.to_socket.name
            if to_node.type == 'NORMAL_MAP' or sock == "Normal":
                return "N"
            if to_node.type in {'SEPRGB', 'SEPARATE_COLOR'}:
                return "ORM"   # glTF metallicRoughness: G=Roughness, B=Metallic
            if sock == "Base Color":
                return "BC"
            if sock == "Roughness":
                return "R"
            if sock == "Metallic":
                return "M"
            if sock in {"Emission", "Emission Color"}:
                return "E"
            if sock == "Alpha":
                return "A"
    # Không đoán được qua node (vd material unlit của glTF) -> đoán theo tên
    # file do Meshy/Tripo/Sketchfab đặt.
    name = (node.image.name if node.image else "").lower()
    for hint, suffix in (("basecolor", "BC"), ("base_color", "BC"), ("albedo", "BC"),
                         ("diffuse", "BC"), ("normal", "N"), ("metallicroughness", "ORM"),
                         ("orm", "ORM"), ("roughness", "R"), ("metal", "M"),
                         ("emissive", "E"), ("emission", "E"), ("occlusion", "AO")):
        if hint in name:
            return suffix
    return "D"


def is_normal_map(node):
    return texture_suffix(node) == "N"


# ---------------------------------------------------------------------------
# Preset
# ---------------------------------------------------------------------------
class VALIDATION_OT_preset_unreal(bpy.types.Operator):
    bl_idname = "validation.preset_unreal"
    bl_label = "Unreal AI Preset"
    bl_description = ("Bật các check cần cho asset AI (Meshy/Tripo) vào Unreal, "
                      "tắt Concave/Lamina (asset AI luôn là tam giác)")

    def execute(self, context):
        props = context.scene.validation
        preset = set(Config.UNREAL_AI_PRESET)
        for key in Config.all_keys():
            setattr(props, key, key in preset)
            setattr(props, f"stt_{key}", STATUS_NONE)
        self.report({'INFO'}, f"Enabled {len(preset)} Unreal checks")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Prepare
# ---------------------------------------------------------------------------
class VALIDATION_OT_prepare_unreal(bpy.types.Operator):
    bl_idname = "validation.prepare_unreal"
    bl_label = "Prepare for Unreal"
    bl_description = ("Tự sửa lỗi phổ biến của asset AI trên các mesh đang chọn: "
                      "apply modifier, merge vertex trùng, xoá geometry rời, "
                      "sửa normal, apply transform, pivot về đáy, đổi tên theo chuẩn UE")
    bl_options = {'REGISTER', 'UNDO'}

    join_meshes: bpy.props.BoolProperty(
        name="Join Selected Into One Mesh", default=False,
        description="Gộp các mesh đang chọn thành 1 static mesh (asset AI/Sketchfab "
                    "hay bị tách nhiều mảnh)")
    unparent: bpy.props.BoolProperty(
        name="Clear Parent (Keep Transform)", default=True,
        description="Bỏ các Empty cha (vd Sketchfab_model) nhưng giữ vị trí")
    apply_modifiers: bpy.props.BoolProperty(name="Apply Modifiers", default=True)
    merge_distance: bpy.props.FloatProperty(
        name="Merge Distance", default=0.0001, min=0.0, precision=5,
        description="Merge by Distance (0 = bỏ qua)")
    delete_loose: bpy.props.BoolProperty(name="Delete Loose Geometry", default=True)
    dissolve_degenerate: bpy.props.BoolProperty(name="Dissolve Degenerate", default=True)
    recalc_normals: bpy.props.BoolProperty(name="Recalculate Normals Outside", default=True)
    apply_transform: bpy.props.BoolProperty(name="Apply Rotation & Scale", default=True)
    pivot_bottom: bpy.props.BoolProperty(
        name="Pivot to Bottom-Center + World Origin", default=True)
    remove_unused_slots: bpy.props.BoolProperty(name="Remove Unused Material Slots", default=True)
    rename: bpy.props.BoolProperty(name="Rename (SM_ / M_ / T_)", default=True)
    asset_name: bpy.props.StringProperty(
        name="Asset Name",
        description="Tên asset (vd Chair). Để trống: dùng tên object, hoặc tên "
                    "file .blend nếu object đang mang tên mặc định (Mesh_0...). "
                    "Khi chọn nhiều mesh sẽ thêm hậu tố _01, _02...")

    @classmethod
    def poll(cls, context):
        return any(is_mesh(o) for o in context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        meshes = [o for o in context.selected_objects if is_mesh(o)]
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')

        if self.unparent:
            bpy.ops.object.select_all(action='DESELECT')
            for obj in meshes:
                obj.select_set(True)
            context.view_layer.objects.active = meshes[0]
            bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')

        if self.join_meshes and len(meshes) > 1:
            bpy.ops.object.select_all(action='DESELECT')
            for obj in meshes:
                obj.select_set(True)
            context.view_layer.objects.active = meshes[0]
            # Bake transform trước khi join để mảnh nào cũng đúng vị trí.
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            bpy.ops.object.join()
            meshes = [context.view_layer.objects.active]

        for i, obj in enumerate(meshes):
            self._index = i if len(meshes) > 1 else None
            self._prepare(context, obj)

        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        context.view_layer.objects.active = meshes[0]
        self.report({'INFO'}, f"Prepared {len(meshes)} mesh for Unreal")
        return {'FINISHED'}

    def _isolate(self, context, obj):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        context.view_layer.objects.active = obj

    def _prepare(self, context, obj):
        self._isolate(context, obj)

        if self.apply_modifiers:
            for mod in [m.name for m in obj.modifiers]:
                try:
                    bpy.ops.object.modifier_apply(modifier=mod)
                except RuntimeError as e:
                    print(f"[PrepareUnreal] {obj.name}.{mod}: {e}")

        # Multi-user mesh data -> tách riêng để apply transform được.
        if obj.data.users > 1:
            obj.data = obj.data.copy()

        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.reveal()
        bpy.ops.mesh.select_all(action='SELECT')
        if self.merge_distance > 0:
            bpy.ops.mesh.remove_doubles(threshold=self.merge_distance)
        if self.dissolve_degenerate:
            bpy.ops.mesh.dissolve_degenerate(threshold=1e-6)
        if self.delete_loose:
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.delete_loose(use_verts=True, use_edges=True, use_faces=False)
        if self.recalc_normals:
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')

        if self.apply_transform:
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        if self.pivot_bottom and obj.data.vertices:
            # Dời mesh sao cho đáy-giữa bbox (local) trùng origin, rồi đặt
            # object về world origin.
            cos = [v.co for v in obj.data.vertices]
            mn = Vector((min(c.x for c in cos), min(c.y for c in cos), min(c.z for c in cos)))
            mx = Vector((max(c.x for c in cos), max(c.y for c in cos), max(c.z for c in cos)))
            pivot = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
            obj.data.transform(Matrix.Translation(-pivot))
            obj.data.update()
            obj.location = (0.0, 0.0, 0.0)

        if self.remove_unused_slots and len(obj.material_slots) > 1:
            try:
                bpy.ops.object.material_slot_remove_unused()
            except RuntimeError:
                pass

        if self.rename:
            self._rename(obj)

    def _rename(self, obj):
        base = asset_base(obj, self.asset_name)
        if self.asset_name.strip() and self._index is not None:
            base = f"{base}_{self._index + 1:02d}"
        sm = setting("prefix_mesh", "SM_")
        mp = (setting("prefix_material", "M_,MI_").split(",")[0].strip() or "M_")
        tp = setting("prefix_texture", "T_")

        obj.name = f"{sm}{base}"
        obj.data.name = obj.name

        mats = [s.material for s in obj.material_slots if s.material]
        for i, mat in enumerate(mats):
            if mat.users > 1 and not is_default_name(mat.name):
                # Material dùng chung giữa nhiều asset: chỉ chuẩn hoá prefix.
                target = f"{mp}{base_name(mat.name)}"
            else:
                target = f"{mp}{base}" + (f"_{i:02d}" if len(mats) > 1 else "")
            if mat.name != target:
                mat.name = target

            used = {}
            for node, img in material_images(mat):
                suffix = texture_suffix(node)
                stem = f"{tp}{base}" + (f"_{i:02d}" if len(mats) > 1 else "")
                n = used.get(suffix, 0)
                used[suffix] = n + 1
                target_img = f"{stem}_{suffix}" + (f"{n + 1}" if n else "")
                if img.name != target_img and img.users <= len(mats) + 1:
                    img.name = target_img


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def _write_image(img, path, flip_green):
    """Ghi image ra PNG (kể cả image packed / JPEG trong GLB). Trả True nếu OK.

    Không dùng img.copy().save(): Blender giữ nguyên định dạng gốc (JPEG)
    dù đổi file_format. Thay vào đó tạo image mới rồi copy pixel sang.
    """
    import numpy as np
    w, h = img.size[0], img.size[1]
    if w == 0 or h == 0:
        return False
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    if flip_green:
        px[1::4] = 1.0 - px[1::4]
    out = bpy.data.images.new("__ue_export_tmp", w, h, alpha=True)
    try:
        # Đặt color space TRƯỚC khi ghi pixel, nếu không Blender xoá buffer.
        out.colorspace_settings.name = img.colorspace_settings.name
        out.pixels.foreach_set(px)
        out.filepath_raw = path
        out.file_format = 'PNG'
        out.save()
        return True
    finally:
        bpy.data.images.remove(out)


class VALIDATION_OT_export_unreal(bpy.types.Operator):
    bl_idname = "validation.export_unreal"
    bl_label = "Export FBX for Unreal"
    bl_description = ("Export từng mesh đang chọn ra <Export Folder>/<name>.fbx "
                      "(scale 1 m = 100 UU, không leaf bone, smoothing Face) "
                      "kèm texture PNG")

    @classmethod
    def poll(cls, context):
        return any(is_mesh(o) for o in context.selected_objects)

    def execute(self, context):
        meshes = [o for o in context.selected_objects if is_mesh(o)]
        out_dir = bpy.path.abspath(setting("export_dir", "//Unreal_Export/"))
        if not out_dir or out_dir.startswith("//"):
            self.report({'ERROR'}, "Save the .blend file or set an absolute Export Folder")
            return {'CANCELLED'}
        os.makedirs(out_dir, exist_ok=True)
        tex_dir = os.path.join(out_dir, "Textures")
        flip = bool(setting("export_flip_green", True))

        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')

        exported, tex_count = [], 0
        for obj in meshes:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            context.view_layer.objects.active = obj
            path = os.path.join(out_dir, f"{clean_name(obj.name)}.fbx")
            bpy.ops.export_scene.fbx(
                filepath=path,
                use_selection=True,
                object_types={'MESH'},
                apply_unit_scale=True,
                apply_scale_options='FBX_SCALE_NONE',
                mesh_smooth_type='FACE',
                use_mesh_modifiers=True,
                use_tspace=True,
                add_leaf_bones=False,
                bake_anim=False,
                path_mode='STRIP',
                embed_textures=False,
            )
            exported.append(path)

            for slot in obj.material_slots:
                for node, img in material_images(slot.material):
                    os.makedirs(tex_dir, exist_ok=True)
                    dst = os.path.join(tex_dir, f"{clean_name(img.name.rsplit('.', 1)[0] if img.name.lower().endswith(('.png', '.jpg', '.jpeg')) else img.name)}.png")
                    try:
                        if _write_image(img, dst, flip and is_normal_map(node)):
                            tex_count += 1
                    except (RuntimeError, OSError) as e:
                        print(f"[ExportUnreal] texture {img.name}: {e}")

        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        self.report({'INFO'}, f"Exported {len(exported)} FBX + {tex_count} texture(s) to {out_dir}")
        return {'FINISHED'}


_CLASSES = (
    VALIDATION_OT_preset_unreal,
    VALIDATION_OT_prepare_unreal,
    VALIDATION_OT_export_unreal,
)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
