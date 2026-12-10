# Chuỗi xử lý 1 asset AI -> sẵn sàng cho Unreal.
# Dùng chung cho nút bấm trong UI và cho batch headless.
import os

import bpy
import bmesh
from mathutils import Matrix, Vector

from . import collision, decimate, lightmap, naming, textures


# ---------------------------------------------------------------
# Import
# ---------------------------------------------------------------
IMPORTERS = {
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
}


def import_file(path):
    """Import file, gộp toàn bộ mesh thành 1 object, xoá empty/camera/light thừa.
    Trả về object mesh."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORTERS:
        raise ValueError(f"Định dạng không hỗ trợ: {ext}")
    before = set(bpy.data.objects)
    IMPORTERS[ext](path)
    new_objs = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new_objs if o.type == 'MESH']
    if not meshes:
        raise RuntimeError(f"Không tìm thấy mesh trong {path}")

    # Bỏ parent (glTF hay bọc trong empty) nhưng giữ transform world.
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in new_objs:
        if o.type != 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)

    obj = join(meshes)
    obj.name = naming.mesh_name(naming.clean_base_name(os.path.splitext(os.path.basename(path))[0]))
    obj.data.name = obj.name
    return obj


def join(meshes):
    if len(meshes) == 1:
        return meshes[0]
    with bpy.context.temp_override(active_object=meshes[0], selected_editable_objects=meshes,
                                   selected_objects=meshes):
        bpy.ops.object.join()
    return meshes[0]


# ---------------------------------------------------------------
# Normalize / cleanup
# ---------------------------------------------------------------
def apply_transforms(obj):
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)


def scale_to_height(obj, height_m):
    """Scale đều để chiều cao (trục Z) = height_m. 0 = giữ nguyên."""
    if not height_m:
        return
    zs = [v.co.z for v in obj.data.vertices]
    h = (max(zs) - min(zs)) if zs else 0
    if h <= 1e-6:
        return
    s = height_m / h
    obj.data.transform(Matrix.Scale(s, 4))


def origin_bottom_center(obj):
    """Pivot về đáy-giữa bounding box, đặt object tại gốc toạ độ."""
    co = [v.co for v in obj.data.vertices]
    if not co:
        return
    lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    obj.data.transform(Matrix.Translation(-pivot))
    obj.matrix_world = Matrix.Identity(4)


def cleanup(obj, merge_dist=0.0001, min_island_ratio=0.0):
    """Merge vertex trùng, xoá vertex/edge rời, xoá mặt diện tích 0,
    tính lại normal hướng ra ngoài. Trả về dict thống kê."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_dist)
    merged = v0 - len(bm.verts)

    loose_edges = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=loose_edges, context='EDGES_FACES')
    loose_verts = [v for v in bm.verts if not v.link_edges]
    bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')

    degenerate = [f for f in bm.faces if f.calc_area() < 1e-10]
    bmesh.ops.delete(bm, geom=degenerate, context='FACES_ONLY')
    stray = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=stray, context='VERTS')

    removed_islands = 0
    if min_island_ratio > 0 and bm.faces:
        removed_islands = _remove_small_islands(bm, min_island_ratio)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {"merged_verts": merged, "loose_removed": len(loose_edges) + len(loose_verts),
            "degenerate_faces": len(degenerate), "small_islands": removed_islands}


def _remove_small_islands(bm, min_ratio):
    """Xoá các mảnh rời có số face < min_ratio * tổng face (mảnh bay lơ lửng)."""
    bm.faces.ensure_lookup_table()
    seen = set()
    islands = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            cur = stack.pop()
            isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        stack.append(nf)
        islands.append(isl)
    total = len(bm.faces)
    small = [isl for isl in islands if len(isl) < total * min_ratio]
    if len(small) == len(islands):
        return 0
    faces = [f for isl in small for f in isl]
    bmesh.ops.delete(bm, geom=faces, context='FACES')
    stray = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=stray, context='VERTS')
    return len(small)


# ---------------------------------------------------------------
# Export
# ---------------------------------------------------------------
def export_fbx(objs, path):
    """FBX cho Unreal: 1 unit = 1 m, smoothing Face, không leaf bone/anim."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with bpy.context.temp_override(selected_objects=objs):
        for o in bpy.context.view_layer.objects:
            o.select_set(o in objs)
        bpy.ops.export_scene.fbx(
            filepath=path,
            use_selection=True,
            object_types={'MESH', 'EMPTY'},
            apply_unit_scale=True,
            apply_scale_options='FBX_SCALE_UNITS',
            mesh_smooth_type='FACE',
            use_mesh_modifiers=True,
            use_tspace=True,
            add_leaf_bones=False,
            bake_anim=False,
            path_mode='STRIP',
            axis_forward='-Z',
            axis_up='Y',
        )
    return path


# ---------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------
def process_object(obj, preset, out_dir=None, height_m=0.0, steps=None, report=None):
    """Chạy toàn bộ các bước cho 1 object. steps: set tên bước cần chạy
    (mặc định tất cả). Trả về dict báo cáo."""
    steps = steps or {"normalize", "cleanup", "decimate", "lightmap", "lods",
                      "collision", "textures", "export"}
    report = report if report is not None else {}
    base = naming.clean_base_name(obj.name)
    if not obj.name.startswith("SM_"):
        obj.name = naming.mesh_name(base)
    report["asset"] = obj.name

    if "normalize" in steps:
        apply_transforms(obj)
        scale_to_height(obj, height_m)
        origin_bottom_center(obj)
    if "cleanup" in steps:
        report["cleanup"] = cleanup(obj, min_island_ratio=0.001)
    if "decimate" in steps:
        before, after = decimate.decimate_to_budget(obj, preset.get("target_tris", 0))
        report["tris_before"], report["tris_after"] = before, after
    if "lightmap" in steps and preset.get("lightmap_resolution"):
        lightmap.ensure_lightmap_uv(obj, preset["lightmap_resolution"])
        report["lightmap_uv"] = True

    export_objs = [obj]
    if "lods" in steps and preset.get("lod_ratios"):
        group, lods = decimate.make_lods(obj, preset["lod_ratios"])
        report["lods"] = [decimate.tri_count(o) for o in lods]
        export_objs = [group] + lods
    if "collision" in steps:
        cols = collision.generate(obj, preset.get("collision", "HULL"))
        report["collision"] = [c.name for c in cols]
        export_objs += cols

    if "textures" in steps and out_dir:
        tex_dir = os.path.join(out_dir, "Textures")
        report["textures"] = {}
        for i, slot in enumerate(obj.material_slots):
            mat = slot.material
            if not mat:
                continue
            tex_base = base if len(obj.material_slots) == 1 else f"{base}_{i:02d}"
            report["textures"][mat.name] = textures.process_material(
                mat, tex_base, tex_dir, preset.get("max_texture", 2048))
            mat.name = naming.material_name(tex_base)

    if "export" in steps and out_dir:
        fbx_path = os.path.join(out_dir, obj.name + ".fbx")
        export_fbx(export_objs, fbx_path)
        report["fbx"] = fbx_path
    report["nanite"] = bool(preset.get("nanite"))
    return report
