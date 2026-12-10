# Tạo UV kênh 2 (lightmap) cho Unreal: không chồng lấp, nằm trong 0-1,
# có margin theo độ phân giải lightmap.
import bpy

from .. import Config


def ensure_lightmap_uv(obj, resolution=64):
    """Tạo/ghi đè UV map Config.LIGHTMAP_UV_NAME ở index 1 rồi Lightmap Pack."""
    if obj.type != 'MESH':
        return None
    uvs = obj.data.uv_layers
    if len(uvs) == 0:
        uvs.new(name="UVMap")
    layer = uvs.get(Config.LIGHTMAP_UV_NAME)
    if layer is None:
        if len(uvs) >= 2:
            # Kênh 2 đã có tên khác: dùng lại kênh đó, đổi tên cho rõ.
            layer = uvs[1]
            layer.name = Config.LIGHTMAP_UV_NAME
        else:
            layer = uvs.new(name=Config.LIGHTMAP_UV_NAME)
    first_name = uvs[0].name
    uvs.active = layer

    # Margin ~ 2 texel ở độ phân giải lightmap.
    margin = min(0.2, max(0.01, 2.0 / max(resolution, 1)))

    view_layer = bpy.context.view_layer
    prev_active = view_layer.objects.active
    prev_sel = [o for o in bpy.context.selected_objects]
    for o in prev_sel:
        o.select_set(False)
    obj.select_set(True)
    view_layer.objects.active = obj
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.lightmap_pack(PREF_CONTEXT='ALL_FACES', PREF_PACK_IN_ONE=True,
                                 PREF_NEW_UVLAYER=False, PREF_MARGIN_DIV=margin)
        bpy.ops.object.mode_set(mode='OBJECT')
    finally:
        obj.select_set(False)
        for o in prev_sel:
            o.select_set(True)
        view_layer.objects.active = prev_active

    # Edit Mode tạo lại dữ liệu mesh: mọi reference UV layer cũ đã chết,
    # phải lấy lại theo tên (giữ reference cũ có thể làm Blender crash).
    uvs = obj.data.uv_layers
    first = uvs[first_name]
    uvs.active = first          # kênh 0 vẫn là UV render
    first.active_render = True
    return uvs[Config.LIGHTMAP_UV_NAME]
