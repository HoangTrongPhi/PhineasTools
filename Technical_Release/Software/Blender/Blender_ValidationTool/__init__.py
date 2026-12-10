bl_info = {
    "name": "PhineasTools Validation",
    "author": "HuangFei",
    "version": (2, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > Validation Tools",
    "description": "Validate meshes (incl. AI-generated Meshy/Tripo assets) "
                   "and prepare/export them for Unreal Engine",
    "category": "3D View",
}

import sys

import bpy

# ---- Modules ----
from . import Config, Status, Properties
from .Controller import (
    Refresh, RunAll, RunSingle, UnhideHidden, ApplyHistory, Unreal,
)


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
                     "prefix_mesh", "prefix_material", "prefix_texture",
                     "require_lightmap_uv", "require_collision",
                     "require_normal_map", "require_orm"):
            col.prop(props, name)
        layout.separator()
        layout.operator("validation.reload_addon", icon='FILE_REFRESH')


def reload_addon_code():
    """Tắt add-on, xoá mọi module của package khỏi sys.modules rồi bật lại.

    F3 > Reload Scripts chỉ reload khi __init__.py đổi và không nạp lại
    module con (Model/Controller), nên sửa code ở đó sẽ không có tác dụng.
    """
    import addon_utils
    pkg = __name__
    addon_utils.disable(pkg, default_set=False)
    for name in [n for n in sys.modules if n == pkg or n.startswith(pkg + ".")]:
        del sys.modules[name]
    addon_utils.enable(pkg, default_set=False)
    print(f"[PhineasTools] Reloaded {pkg}")
    return None


class VALIDATION_OT_reload_addon(bpy.types.Operator):
    """Nạp lại toàn bộ code add-on từ ổ đĩa (dùng khi đang sửa code)"""
    bl_idname = "validation.reload_addon"
    bl_label = "Reload Add-on Code"

    def execute(self, context):
        # Chạy qua timer để operator này kết thúc trước khi class của nó
        # bị unregister.
        bpy.app.timers.register(reload_addon_code, first_interval=0.01)
        self.report({'INFO'}, "Reloading add-on code...")
        return {'FINISHED'}


_PANELS = (VALIDATION_PT_panel, VALIDATION_PT_unreal, VALIDATION_PT_settings)
_MODULES = (Status, Properties, UnhideHidden, ApplyHistory, Refresh,
            RunAll, RunSingle, Unreal)


def register():
    for m in _MODULES:
        m.register()
    bpy.utils.register_class(VALIDATION_OT_reload_addon)
    for p in _PANELS:
        bpy.utils.register_class(p)


def unregister():
    for p in reversed(_PANELS):
        bpy.utils.unregister_class(p)
    bpy.utils.unregister_class(VALIDATION_OT_reload_addon)
    for m in reversed(_MODULES):
        m.unregister()


if __name__ == "__main__":
    register()
