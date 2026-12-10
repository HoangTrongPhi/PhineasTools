bl_info = {
    "name": "AI Asset Prep (Unreal)",
    "author": "HuangFei",
    "version": (0, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > AI Asset Prep",
    "description": "Đưa asset sinh bằng AI (Meshy, Tripo...) về chuẩn Unreal: "
                   "cleanup, decimate, LOD, lightmap UV, collision UCX_, ORM, export FBX",
    "category": "Import-Export",
}

import json
import os

import bpy
from bpy.props import (CollectionProperty, EnumProperty, FloatProperty,
                       PointerProperty, StringProperty)
from bpy_extras.io_utils import ImportHelper

from . import Config
from .Core import decimate, pipeline


def _preset_items(self, context):
    return Config.preset_items()


class AIPREP_Props(bpy.types.PropertyGroup):
    preset: EnumProperty(name="Preset", items=_preset_items)
    height: FloatProperty(name="Chiều cao (m)", default=0.0, min=0.0,
                          description="Scale asset về chiều cao này. 0 = giữ nguyên")
    output_dir: StringProperty(name="Thư mục xuất", subtype='DIR_PATH', default="//Unreal_Export/")


def _props(context):
    return context.scene.ai_asset_prep


def _selected_meshes(context):
    return [o for o in context.selected_objects
            if o.type == 'MESH' and not o.name.startswith("UCX_") and "_LOD" not in o.name]


def _out_dir(context, obj):
    root = bpy.path.abspath(_props(context).output_dir or "//Unreal_Export/")
    return os.path.join(root, obj.name)


class _StepOperator(bpy.types.Operator):
    bl_options = {'REGISTER', 'UNDO'}
    steps = set()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(_selected_meshes(context))

    def execute(self, context):
        props = _props(context)
        preset = Config.get_preset(props.preset)
        needs_dir = bool(self.steps & {"textures", "export"})
        if needs_dir and not bpy.data.filepath and props.output_dir.startswith("//"):
            self.report({'ERROR'}, "Hãy lưu file .blend hoặc chọn thư mục xuất tuyệt đối")
            return {'CANCELLED'}
        reports = []
        for obj in _selected_meshes(context):
            rep = pipeline.process_object(
                obj, preset, out_dir=_out_dir(context, obj) if needs_dir else None,
                height_m=props.height, steps=set(self.steps))
            reports.append(rep)
        self.report({'INFO'}, f"{self.bl_label}: xong {len(reports)} asset")
        print(json.dumps(reports, indent=2, ensure_ascii=False, default=str))
        return {'FINISHED'}


class AIPREP_OT_run_all(_StepOperator):
    bl_idname = "aiprep.run_all"
    bl_label = "Run All + Export"
    bl_description = "Chạy toàn bộ các bước rồi xuất FBX + texture cho Unreal"
    steps = {"normalize", "cleanup", "decimate", "lightmap", "lods", "collision", "textures", "export"}


class AIPREP_OT_normalize(_StepOperator):
    bl_idname = "aiprep.normalize"
    bl_label = "Normalize"
    bl_description = "Apply transform, scale theo chiều cao, pivot về đáy-giữa, đặt tên SM_"
    steps = {"normalize"}


class AIPREP_OT_cleanup(_StepOperator):
    bl_idname = "aiprep.cleanup"
    bl_label = "Cleanup Mesh"
    bl_description = "Merge vertex trùng, xoá geometry rời, mặt diện tích 0, mảnh nhỏ; tính lại normal"
    steps = {"cleanup"}


class AIPREP_OT_decimate(_StepOperator):
    bl_idname = "aiprep.decimate"
    bl_label = "Decimate to Budget"
    bl_description = "Giảm số tam giác về budget của preset"
    steps = {"decimate"}


class AIPREP_OT_lightmap(_StepOperator):
    bl_idname = "aiprep.lightmap"
    bl_label = "Lightmap UV"
    bl_description = "Tạo UV kênh 2 (LightmapUV) không chồng lấp"
    steps = {"lightmap"}


class AIPREP_OT_lods(_StepOperator):
    bl_idname = "aiprep.lods"
    bl_label = "Generate LODs"
    bl_description = "Tạo LOD1..N theo preset, gom vào LodGroup cho FBX"
    steps = {"lods"}


class AIPREP_OT_collision(_StepOperator):
    bl_idname = "aiprep.collision"
    bl_label = "Generate UCX Collision"
    bl_description = "Tạo collision UCX_ (convex hull hoặc box theo preset)"
    steps = {"collision"}


class AIPREP_OT_textures(_StepOperator):
    bl_idname = "aiprep.textures"
    bl_label = "Textures → Unreal"
    bl_description = "Xuất T_*_BaseColor / _Normal (DirectX) / _ORM, resize lũy thừa của 2"
    steps = {"textures"}


class AIPREP_OT_import(bpy.types.Operator, ImportHelper):
    bl_idname = "aiprep.import_files"
    bl_label = "Import AI Assets"
    bl_description = "Import GLB/glTF/FBX/OBJ từ Meshy, Tripo..., gộp mesh và normalize"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: StringProperty(default="*.glb;*.gltf;*.fbx;*.obj", options={'HIDDEN'})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement)
    directory: StringProperty(subtype='DIR_PATH')

    def execute(self, context):
        props = _props(context)
        names = [f.name for f in self.files] or [os.path.basename(self.filepath)]
        done = []
        for name in names:
            path = os.path.join(self.directory or os.path.dirname(self.filepath), name)
            try:
                obj = pipeline.import_file(path)
            except Exception as exc:
                self.report({'WARNING'}, f"{name}: {exc}")
                continue
            pipeline.process_object(obj, Config.get_preset(props.preset),
                                    height_m=props.height, steps={"normalize"})
            done.append(obj)
        for o in context.selected_objects:
            o.select_set(False)
        for o in done:
            o.select_set(True)
        if done:
            context.view_layer.objects.active = done[0]
        self.report({'INFO'}, f"Đã import {len(done)} asset")
        return {'FINISHED'}


class AIPREP_PT_panel(bpy.types.Panel):
    bl_label = "AI Asset Prep (Unreal)"
    bl_idname = "VIEW3D_PT_ai_asset_prep"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "AI Asset Prep"

    def draw(self, context):
        layout = self.layout
        props = _props(context)
        preset = Config.get_preset(props.preset)

        col = layout.column(align=True)
        col.prop(props, "preset")
        info = col.box()
        info.label(text=f"Budget: {preset['target_tris'] or 'giữ nguyên'} tris")
        info.label(text=f"LOD: {preset['lod_ratios'] or 'không'}  |  Tex max: {preset['max_texture']}")
        info.label(text=f"Lightmap: {preset['lightmap_resolution'] or 'không'}  |  Collision: {preset['collision']}")
        col.prop(props, "height")
        col.prop(props, "output_dir")

        layout.operator("aiprep.import_files", icon='IMPORT')
        layout.operator("aiprep.run_all", icon='PLAY')

        box = layout.box()
        box.label(text="Từng bước")
        for op in ("aiprep.normalize", "aiprep.cleanup", "aiprep.decimate", "aiprep.lightmap",
                   "aiprep.lods", "aiprep.collision", "aiprep.textures"):
            box.operator(op)

        obj = context.active_object
        if obj and obj.type == 'MESH':
            stat = layout.box()
            stat.label(text=f"{obj.name}: {decimate.tri_count(obj):,} tris")
            stat.label(text=f"UV: {len(obj.data.uv_layers)}  |  Material: {len(obj.material_slots)}")


classes = (
    AIPREP_Props,
    AIPREP_OT_run_all, AIPREP_OT_normalize, AIPREP_OT_cleanup, AIPREP_OT_decimate,
    AIPREP_OT_lightmap, AIPREP_OT_lods, AIPREP_OT_collision, AIPREP_OT_textures,
    AIPREP_OT_import,
    AIPREP_PT_panel,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ai_asset_prep = PointerProperty(type=AIPREP_Props)


def unregister():
    del bpy.types.Scene.ai_asset_prep
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
