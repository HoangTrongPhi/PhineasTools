# Giảm poly về budget và tạo LOD cho mesh AI (thường 100k-500k tris).
import bpy


def tri_count(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


def _apply_decimate(obj, ratio):
    mod = obj.modifiers.new("AIPrep_Decimate", 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = max(0.001, min(1.0, ratio))
    mod.use_collapse_triangulate = True
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(ev)
    obj.modifiers.remove(mod)
    old = obj.data
    obj.data = new_mesh
    new_mesh.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def decimate_to_budget(obj, target_tris):
    """Decimate obj tại chỗ về khoảng target_tris. 0 = bỏ qua.
    Trả về (tris_trước, tris_sau)."""
    before = tri_count(obj)
    if not target_tris or before <= target_tris:
        return before, before
    # Collapse không chính xác tuyệt đối, chạy tối đa 3 lần cho sát budget.
    for _ in range(3):
        cur = tri_count(obj)
        if cur <= target_tris * 1.05:
            break
        _apply_decimate(obj, target_tris / cur)
    return before, tri_count(obj)


def make_lods(obj, ratios):
    """Tạo LOD1..N từ obj, gom dưới một Empty 'LodGroup' để FBX xuất ra
    thành LOD group mà Unreal nhận trực tiếp.
    Trả về (empty, [lod0, lod1, ...]) hoặc (None, [obj]) nếu không có ratio."""
    if not ratios:
        return None, [obj]
    base = obj.name
    for o in list(bpy.data.objects):
        if o.name.startswith(base + "_LOD") and o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    old_group = bpy.data.objects.get(base + "_LODGroup")
    if old_group:
        bpy.data.objects.remove(old_group, do_unlink=True)

    empty = bpy.data.objects.new(base + "_LODGroup", None)
    for coll in obj.users_collection:
        coll.objects.link(empty)
    empty["fbx_type"] = "LodGroup"   # Blender FBX exporter đọc custom prop này
    empty.matrix_world = obj.matrix_world.copy()

    mw = obj.matrix_world.copy()
    lods = [obj]
    for i, r in enumerate(ratios, start=1):
        lod = obj.copy()
        lod.data = obj.data.copy()
        lod.name = f"{base}_LOD{i}"
        for coll in obj.users_collection:
            coll.objects.link(lod)
        _apply_decimate(lod, r)
        lods.append(lod)

    for i, o in enumerate(lods):
        o.parent = empty
        o.matrix_parent_inverse = empty.matrix_world.inverted()
        o.matrix_world = mw
    # LOD0 giữ nguyên tên mesh để collision UCX_<tên>_NN vẫn khớp.
    return empty, lods
