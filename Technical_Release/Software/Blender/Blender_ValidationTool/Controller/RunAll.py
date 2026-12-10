# Blender_ValidationTool/Controller/RunAll.py

import bpy
# --- modules ---
from .. import Config
from ..Status import STATUS_NONE, STATUS_OK, STATUS_WARNING, STATUS_ERROR

REPORT_TEXT = "Validation_Report"
_MAX_DETAIL = 10   # số item tối đa in ra cho mỗi object / check


def _fmt(items):
    """Rút gọn list lỗi để in report."""
    if all(isinstance(i, int) for i in items):
        head = ", ".join(str(i) for i in items[:_MAX_DETAIL])
        more = f" ... (+{len(items) - _MAX_DETAIL})" if len(items) > _MAX_DETAIL else ""
        return f"{len(items)} element(s): {head}{more}"
    lines = [str(i) for i in items[:_MAX_DETAIL]]
    if len(items) > _MAX_DETAIL:
        lines.append(f"... (+{len(items) - _MAX_DETAIL})")
    return "; ".join(lines)


def write_report(results, meshes):
    """Ghi kết quả vào Text datablock 'Validation_Report' (xem ở Text Editor)."""
    txt = bpy.data.texts.get(REPORT_TEXT) or bpy.data.texts.new(REPORT_TEXT)
    txt.clear()
    names = ", ".join(o.name for o in meshes)
    txt.write(f"Validation Report - {len(meshes)} mesh: {names}\n")
    txt.write("=" * 60 + "\n")
    labels = dict(Config.iter_checks())
    for key, status, per_obj in results:
        txt.write(f"[{status.upper():7}] {labels.get(key, key)}\n")
        for obj_name, items in per_obj.items():
            txt.write(f"          - {obj_name}: {_fmt(items)}\n")
    return txt


class VALIDATION_OT_run_all(bpy.types.Operator):
    bl_idname = "validation.run_all"
    bl_label = "Run All"
    bl_description = ("Chạy mọi check đang bật trên các mesh đang chọn, "
                      "ghi chi tiết vào Text 'Validation_Report'")

    def execute(self, context):
        props = context.scene.validation

        # Lấy danh sách mesh trong selection. Light/Camera/Empty/Curve/...
        # bị lọc thẳng từ đây để mọi check phía sau không cần phòng thân.
        meshes = Config.selected_meshes(context)

        # Không có mesh nào -> set WARNING cho mọi check enabled và return.
        if not meshes:
            for key, _ in Config.iter_checks():
                if getattr(props, key, False):
                    setattr(props, f"stt_{key}", STATUS_WARNING)
                else:
                    setattr(props, f"stt_{key}", STATUS_NONE)
            self.report({'WARNING'}, "No mesh selected (Light/Camera/... ignored)")
            return {'CANCELLED'}

        # Hidden object không thể nằm trong selection -> check này quét
        # toàn bộ mesh của scene (giống RunSingle).
        scene_meshes = [
            o for o in context.scene.objects
            if o.type == 'MESH' and o.data is not None
        ]

        ran = 0
        failed = 0
        results = []
        for key, _ in Config.iter_checks():
            # Checkbox off -> skip và clear status.
            if not getattr(props, key, False):
                setattr(props, f"stt_{key}", STATUS_NONE)
                continue

            func = Config.CHECK_FUNCTIONS.get(key)
            if func is None:
                # Chưa có implementation: KHÔNG được báo OK giả.
                setattr(props, f"stt_{key}", STATUS_NONE)
                continue

            targets = scene_meshes if key == "scn_hidden" else meshes

            # Aggregate qua mọi mesh.
            # - per_obj:       {obj_name: [items]} cho obj có lỗi -> ERROR.
            # - had_exception: bất kỳ obj nào ném exception -> WARNING.
            per_obj = {}
            had_exception = False
            for obj in targets:
                try:
                    result = func(obj)
                except Exception as e:
                    had_exception = True
                    per_obj[obj.name] = [f"check failed: {e}"]
                    continue
                if result:
                    per_obj[obj.name] = list(result)

            if had_exception:
                status = STATUS_WARNING
            elif per_obj:
                status = STATUS_ERROR
                failed += 1
            else:
                status = STATUS_OK

            setattr(props, f"stt_{key}", status)
            results.append((key, status, per_obj))
            ran += 1

        write_report(results, meshes)
        level = {'WARNING'} if failed else {'INFO'}
        self.report(
            level,
            f"Run all: {ran} checks on {len(meshes)} mesh, {failed} failed "
            f"(details in Text Editor > {REPORT_TEXT})",
        )
        return {'FINISHED'}


def register():
    bpy.utils.register_class(VALIDATION_OT_run_all)


def unregister():
    bpy.utils.unregister_class(VALIDATION_OT_run_all)
