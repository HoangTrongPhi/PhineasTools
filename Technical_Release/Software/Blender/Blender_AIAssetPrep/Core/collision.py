# Tạo collision UCX_ cho Unreal.
#
# Unreal nhận collision tuỳ biến khi FBX chứa mesh tên UCX_<TênMesh>_NN.
# Mỗi UCX phải là một khối lồi (convex), nên ở đây dựng convex hull bằng bmesh
# và giảm số vertex để collision nhẹ.
import bpy
import bmesh
from mathutils import Vector

from .. import Config


def _ucx_name(obj, index):
    return f"UCX_{obj.name}_{index:02d}"


def remove_collisions(obj):
    """Xoá các UCX_ cũ của obj (để chạy lại không bị trùng)."""
    prefix = f"UCX_{obj.name}_"
    for o in list(bpy.data.objects):
        if o.name.startswith(prefix):
            mesh = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if mesh and mesh.users == 0:
                bpy.data.meshes.remove(mesh)


def _new_object_like(obj, name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    col_obj = bpy.data.objects.new(name, mesh)
    for coll in obj.users_collection:
        coll.objects.link(col_obj)
    col_obj.matrix_world = obj.matrix_world.copy()
    col_obj.display_type = 'WIRE'
    col_obj.hide_render = True
    return col_obj


def _world_bbox_local(obj):
    """Bounding box theo toạ độ local của obj (sau modifier)."""
    xs, ys, zs = zip(*(Vector(c) for c in obj.bound_box))
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def _hull(bm):
    """Dựng convex hull trên bm, xoá các vertex nằm bên trong."""
    res = bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    inner = list({id(v): v for v in res["geom_interior"] + res["geom_unused"]
                  if isinstance(v, bmesh.types.BMVert) and v.is_valid}.values())
    if inner:
        bmesh.ops.delete(bm, geom=inner, context='VERTS')


def make_box(obj):
    remove_collisions(obj)
    lo, hi = _world_bbox_local(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    size = hi - lo
    center = (hi + lo) / 2
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z)) + center
    return [_new_object_like(obj, _ucx_name(obj, 0), bm)]


def make_hull(obj, max_verts=None):
    """Một convex hull bao toàn bộ mesh, giảm về <= max_verts vertex."""
    max_verts = max_verts or Config.MAX_HULL_VERTS
    remove_collisions(obj)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    src = eval_obj.to_mesh()
    points = [v.co.copy() for v in src.vertices]
    eval_obj.to_mesh_clear()
    if len(points) < 4:
        return make_box(obj)

    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bm.verts.ensure_lookup_table()
    _hull(bm)

    col_obj = _new_object_like(obj, _ucx_name(obj, 0), bm)

    # Decimate rồi dựng hull lại (để chắc chắn vẫn lồi) tới khi đủ nhẹ.
    for _ in range(6):
        n = len(col_obj.data.vertices)
        if n <= max_verts:
            break
        mod = col_obj.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = max(0.01, 0.9 * max_verts / n)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        ev = col_obj.evaluated_get(depsgraph)
        tmp = ev.to_mesh()
        pts = [v.co.copy() for v in tmp.vertices]
        ev.to_mesh_clear()
        col_obj.modifiers.remove(mod)
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        _hull(bm)
        bm.to_mesh(col_obj.data)
        bm.free()
        col_obj.data.update()
    return [col_obj]


def generate(obj, mode="HULL"):
    """mode: HULL | BOX | NONE. Trả về list object UCX_ đã tạo."""
    mode = (mode or "NONE").upper()
    if mode == "HULL":
        return make_hull(obj)
    if mode == "BOX":
        return make_box(obj)
    remove_collisions(obj)
    return []
