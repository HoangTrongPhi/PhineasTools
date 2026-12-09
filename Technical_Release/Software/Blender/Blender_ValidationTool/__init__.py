bl_info = {
    "name": "PhineasTools Validation",
    "author": "HuangFei",
    "version": (2, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > Validation Tools",
    "description": "Validate meshes (incl. AI-generated Meshy/Tripo assets) "
                   "and prepare/export them for Unreal Engine",
    "category": "3D View",
}

import sys
import importlib

import bpy

# ---- Modules ----
from . import Config, Status, Properties
from .Controller import (
    Refresh, RunAll, RunSingle, UnhideHidden, ApplyHistory, Unreal,
)

# Dev hot-reload: khi bật, mỗi lần reload add-on (F3 > Reload Scripts) sẽ
# nạp lại toàn bộ module con. Model phải reload TRƯỚC Config vì Config bind
# hàm vào dispatch table. Để False khi phát hành.
DEV_MODE = False
if DEV_MODE:
    _pkg = __name__
    for _name in sorted(n for n in list(sys.modules) if n.startswith(_pkg + ".Model")):
        importlib.reload(sys.modules[_name])
    for _m in (Config, Status, Properties, UnhideHidden, ApplyHistory,
               Refresh, RunAll, RunSingle, Unreal):
        importlib.reload(_m)


# =========================================================
# PANELS
# =========================================================
class VALIDATION_PT_panel(bpy.types.Panel):
    bl_label = "Validation Tools"
    bl_idname = "VIEW3D_PT_validation_tools"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Validation Tools"

    def draw(self, context):
        layout = self.layout
        props = context.scene.validation

        row = layout.row(align=True)
        row.operator("validation.run_all", icon='PLAY')
        row.operator("validation.refresh", icon='FILE_REFRESH')
        layout.operator("validation.preset_unreal", icon='PRESET')

        for title, items in Config.CHECKS:
            box = layout.box()
            box.label(text=title)
            for key, label in items:
                self._draw_item(box, props, key, label)

    @staticmethod
    def _draw_item(layout, props, key, label):
        row = layout.row(align=True)
        status = getattr(props, f"stt_{key}", Status.STATUS_NONE)
        row.prop(props, key, text="")
        row.label(text=label)
        Status.draw_status(row, status)
        op = row.operator("validation.run_single", text="", icon='PLAY')
        op.check_name = key


class VALIDATION_PT_unreal(bpy.types.Panel):
    bl_label = "Unreal Export"
    bl_idname = "VIEW3D_PT_validation_unreal"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Validation Tools"
    bl_parent_id = "VIEW3D_PT_validation_tools"

    def draw(self, context):
        layout = self.layout
        props = context.scene.validation
        layout.operator("validation.prepare_unreal", icon='MODIFIER')
        layout.prop(props, "export_dir")
        layout.prop(props, "export_flip_green")
        layout.operator("validation.export_unreal", icon='EXPORT')


class VALIDATION_PT_settings(bpy.types.Panel):
    bl_label = "Settings"
    bl_idname = "VIEW3D_PT_validation_settings"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Validation Tools"
    bl_parent_id = "VIEW3D_PT_validation_tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        props = context.scene.validation
        col = layout.column(align=True)
        for name in ("tri_budget", "max_uv_sets", "max_tex_size",
                     "min_size_m", "max_size_m",
                     "prefix_mesh", "prefix_material", "prefix_texture"):
            col.prop(props, name)


_PANELS = (VALIDATION_PT_panel, VALIDATION_PT_unreal, VALIDATION_PT_settings)
_MODULES = (Status, Properties, UnhideHidden, ApplyHistory, Refresh,
            RunAll, RunSingle, Unreal)


def register():
    for m in _MODULES:
        m.register()
    for p in _PANELS:
        bpy.utils.register_class(p)


def unregister():
    for p in reversed(_PANELS):
        bpy.utils.unregister_class(p)
    for m in reversed(_MODULES):
        m.unregister()


if __name__ == "__main__":
    register()
