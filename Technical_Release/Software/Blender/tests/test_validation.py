# -*- coding: utf-8 -*-
"""
Headless tests cho Blender_ValidationTool.

Chạy (không cần mở Blender):
    pip install bpy            # bản bpy khớp Python của bạn
    python Technical_Release/Software/Blender/tests/test_validation.py

hoặc bằng Blender:
    blender -b --factory-startup --python Technical_Release/Software/Blender/tests/test_validation.py
"""

import os
import sys
import tempfile
import time
import unittest

import bpy
import bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import Blender_ValidationTool as addon  # noqa: E402
from Blender_ValidationTool import Config  # noqa: E402


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mesh(name, verts, faces, uv=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if uv:
        me.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


def cube(name="SM_Box", size=1.0):
    bpy.ops.mesh.primitive_cube_add(size=size)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = name
    return obj


def add_material(obj, name="M_Box", image=None, link_to="Base Color", colorspace=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        if colorspace:
            image.colorspace_settings.name = colorspace
        if link_to == "Normal":
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs[link_to])
    obj.data.materials.append(mat)
    return mat


def check(key, obj):
    return Config.CHECK_FUNCTIONS[key](obj)


class Base(unittest.TestCase):
    def setUp(self):
        reset_scene()


class TestRegistration(Base):
    def test_all_checks_implemented(self):
        for key in Config.all_keys():
            self.assertIn(key, Config.CHECK_FUNCTIONS, key)
        for key in Config.UNREAL_AI_PRESET:
            self.assertIn(key, Config.all_keys())

    def test_panel_and_operators(self):
        for op in ("run_all", "run_single", "refresh", "preset_unreal",
                   "prepare_unreal", "export_unreal"):
            self.assertTrue(hasattr(bpy.ops.validation, op), op)
        self.assertTrue(hasattr(bpy.context.scene, "validation"))


class TestGeometry(Base):
    def test_clean_cube(self):
        obj = cube()
        for key in ("geo_concave", "geo_lamina", "geo_overlapvertex", "geo_nonmanifold",
                    "geo_degenerate", "geo_loose", "geo_normals", "geo_budget"):
            self.assertEqual(check(key, obj), [], key)

    def test_nonmanifold(self):
        verts = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
        obj = make_mesh("NM", verts, [(0, 1, 2), (1, 0, 3), (0, 1, 4)])
        self.assertTrue(check("geo_nonmanifold", obj))

    def test_degenerate(self):
        obj = make_mesh("Deg", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0)],
                        [(0, 1, 2), (0, 1, 3)])
        self.assertEqual(check("geo_degenerate", obj), [0])

    def test_loose(self):
        obj = make_mesh("Loose", [(0, 0, 0), (1, 0, 0), (0, 1, 0), (5, 5, 5)], [(0, 1, 2)])
        self.assertEqual(check("geo_loose", obj), [3])

    def test_flipped_face(self):
        obj = cube()
        obj.data.polygons[0].flip()
        self.assertTrue(check("geo_normals", obj))

    def test_inside_out(self):
        obj = cube()
        for p in obj.data.polygons:
            p.flip()
        self.assertEqual(len(check("geo_normals", obj)), 6)

    def test_overlap_vertex(self):
        obj = make_mesh("Dup", [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0)],
                        [(0, 1, 2), (3, 4, 2)])
        self.assertEqual(check("geo_overlapvertex", obj), [1, 3])

    def test_budget(self):
        obj = cube()
        bpy.context.scene.validation.tri_budget = 10
        self.assertTrue(check("geo_budget", obj))
        bpy.context.scene.validation.tri_budget = 12
        self.assertEqual(check("geo_budget", obj), [])


class TestUV(Base):
    def test_missing_uv(self):
        obj = make_mesh("NoUV", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)], uv=False)
        self.assertEqual(check("uv_missing", obj), ["no UV map"])
        layer = obj.data.uv_layers.new()
        for d in layer.data:          # dồn mọi UV về 1 điểm -> diện tích UV = 0
            d.uv = (0.0, 0.0)
        self.assertEqual(check("uv_missing", obj), [0])

    def test_uv_out_of_range(self):
        obj = cube()
        self.assertEqual(check("uv_out", obj), [])
        obj.data.uv_layers.active.data[0].uv = (1.5, 0.5)
        self.assertTrue(check("uv_out", obj))

    def test_multi_uv_setting(self):
        obj = cube()
        obj.data.uv_layers.new(name="Lightmap")
        self.assertEqual(check("uv_multi", obj), [1])
        bpy.context.scene.validation.max_uv_sets = 2
        self.assertEqual(check("uv_multi", obj), [])

    def test_overlap_uv(self):
        verts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                 (3, 0, 0), (4, 0, 0), (4, 1, 0), (3, 1, 0),
                 (6, 0, 0), (7, 0, 0), (7, 1, 0), (6, 1, 0)]
        obj = make_mesh("UVO", verts, [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)])
        uv = obj.data.uv_layers.active.data
        quads = [[(0, 0), (.5, 0), (.5, .5), (0, .5)],
                 [(.25, .25), (.75, .25), (.75, .75), (.25, .75)],   # chồng quad 0
                 [(.8, .8), (1, .8), (1, 1), (.8, 1)]]                # tách riêng
        for f, q in enumerate(quads):
            for k in range(4):
                uv[f * 4 + k].uv = q[k]
        self.assertEqual(check("uv_overlap", obj), [0, 1])

    def test_overlap_uv_performance(self):
        # Asset AI cỡ 100k tam giác, UV mỗi tam giác 1 island (worst case).
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7)   # 81,920 tris
        obj = bpy.context.active_object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.reset()                       # mỗi face = 1 island
        bpy.ops.uv.pack_islands(margin=0.001)
        bpy.ops.object.mode_set(mode='OBJECT')
        t = time.time()
        result = check("uv_overlap", obj)
        elapsed = time.time() - t
        print(f"\n    overlap_uv on {len(obj.data.polygons)} faces: {elapsed:.1f}s, {len(result)} bad")
        self.assertLess(elapsed, 60)

    def test_overlap_uv_all_stacked(self):
        # Worst case: mọi face UV chồng lên nhau (mesh chưa unwrap).
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6)
        obj = bpy.context.active_object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.reset()
        bpy.ops.object.mode_set(mode='OBJECT')
        t = time.time()
        result = check("uv_overlap", obj)
        self.assertEqual(len(result), len(obj.data.polygons))
        self.assertLess(time.time() - t, 30)


class TestTexture(Base):
    def test_no_material(self):
        obj = cube()
        self.assertEqual(check("tex_unused", obj), ["no material assigned"])

    def test_unused_slot(self):
        obj = cube()
        add_material(obj, "M_A")
        add_material(obj, "M_B")
        res = check("tex_unused", obj)
        self.assertEqual(len(res), 1)
        self.assertIn("slot 1", res[0])

    def test_missing_texture(self):
        obj = cube()
        img = bpy.data.images.new("T_Box_BC", 64, 64)
        img.source = 'FILE'
        img.filepath = "/nonexistent/T_Box_BC.png"
        add_material(obj, image=img)
        self.assertTrue(check("tex_invalid", obj))

    def test_texture_size(self):
        obj = cube()
        add_material(obj, image=bpy.data.images.new("T_Box_BC", 1000, 1000))
        self.assertTrue(check("tex_size", obj))

    def test_colorspace(self):
        obj = cube()
        img = bpy.data.images.new("T_Box_N", 64, 64)
        add_material(obj, image=img, link_to="Normal", colorspace="sRGB")
        self.assertTrue(check("tex_colorspace", obj))
        img.colorspace_settings.name = "Non-Color"
        self.assertEqual(check("tex_colorspace", obj), [])


class TestSceneAndNaming(Base):
    def test_pivot(self):
        obj = cube()
        self.assertTrue(check("scn_pivot", obj))   # origin ở tâm
        obj.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0.5)))
        self.assertEqual(check("scn_pivot", obj), [])

    def test_scale(self):
        obj = cube(size=0.001)
        self.assertTrue(check("scn_scale", obj))
        bpy.context.scene.unit_settings.scale_length = 0.01
        big = cube(size=2)
        self.assertTrue(any("unit scale" in s for s in check("scn_scale", big)))

    def test_naming(self):
        obj = cube(name="Mesh_0")
        add_material(obj, "Material_0")
        self.assertTrue(check("name_default", obj))
        self.assertTrue(check("name_convention", obj))
        obj.name = "SM_Chair"
        obj.data.name = "SM_Chair"
        obj.material_slots[0].material.name = "M_Chair"
        self.assertEqual(check("name_default", obj), [])
        self.assertEqual(check("name_convention", obj), [])

    def test_frozen_flags_parent(self):
        parent = bpy.data.objects.new("Sketchfab_model", None)
        bpy.context.scene.collection.objects.link(parent)
        obj = cube("SM_Child")
        obj.parent = parent
        self.assertTrue(any("parented" in i for i in check("scn_frozen", obj)))

    def test_default_material_name(self):
        obj = cube(name="defaultMaterial")
        self.assertTrue(check("name_default", obj))

    def test_frozen_clean_keeps_selection(self):
        a = cube("SM_A")
        b = cube("SM_B")
        a.select_set(True)
        b.select_set(True)
        from Blender_ValidationTool.Model.Scene import FrozenTransform
        a.location = b.location = (0, 0, 0)
        self.assertEqual(FrozenTransform.check_and_highlight([a, b]), {})
        self.assertTrue(a.select_get() and b.select_get())


def make_ai_like_asset():
    """Giả lập asset GLB từ Meshy/Tripo: tam giác, vertex trùng, pivot ở tâm,
    tên mặc định, có transform, normal map OpenGL packed, texture không pow2."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
    obj = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.mesh.edge_split(type='EDGE')          # vertex trùng như GLB
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    me = obj.data
    me.vertices.add(1)                             # 1 vertex rời
    me.update()
    obj.name = "Mesh_0"
    obj.location = (2, 3, 1)
    obj.rotation_euler = (1.5708, 0, 0)            # glTF Y-up
    obj.scale = (1.7, 1.7, 1.7)
    bc = bpy.data.images.new("Image_0", 1000, 1000)
    bc.generated_color = (0.8, 0.2, 0.1, 1.0)
    jpg = os.path.join(tempfile.mkdtemp(), "Material_0_baseColor.jpeg")
    bc.filepath_raw = jpg
    bc.file_format = 'JPEG'
    bc.save()
    bc = bpy.data.images.load(jpg)      # giống texture JPEG của GLB/Sketchfab
    bc.pack()
    nrm = bpy.data.images.new("Image_1", 512, 512)
    nrm.generated_color = (0.5, 0.25, 1.0, 1.0)
    add_material(obj, "Material_0", image=bc)
    mat = obj.material_slots[0].material
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = nrm
    nrm.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return obj


class TestEngineReadyExtras(Base):
    """Lightmap UV, UCX collision, BaseColor/Normal/ORM."""

    def test_lightmap_optional_by_default(self):
        obj = cube()
        self.assertEqual(check("uv_lightmap", obj), [])

    def test_lightmap_required(self):
        obj = cube()
        bpy.context.scene.validation.require_lightmap_uv = True
        try:
            self.assertTrue(check("uv_lightmap", obj))
        finally:
            bpy.context.scene.validation.require_lightmap_uv = False

    def test_lightmap_overlap(self):
        obj = cube()
        obj.data.uv_layers.new(name="LightmapUV")  # mọi face chồng ở 0-1
        lm = obj.data.uv_layers[1]
        for i, loop in enumerate(obj.data.loops):
            lm.data[i].uv = [(0, 0), (1, 0), (1, 1), (0, 1)][i % 4]
        self.assertTrue(check("uv_lightmap", obj))
        # UV kênh 2 tên LightmapUV không bị tính là UV thừa.
        self.assertEqual(check("uv_multi", obj), [])

    def test_collision_required(self):
        obj = cube()
        self.assertTrue(check("scn_collision", obj))

    def test_collision_convex_ok(self):
        obj = cube()
        col = cube("UCX_SM_Box_00", size=1.1)
        self.assertEqual(check("scn_collision", obj), [])
        self.assertEqual(check("scn_collision", col), [])

    def test_collision_concave(self):
        obj = cube()
        col = cube("UCX_SM_Box_00")
        bm = bmesh.new()
        bm.from_mesh(col.data)
        bm.verts.ensure_lookup_table()
        # Đẩy 1 mặt vào trong -> lõm.
        top = [v for v in bm.verts if v.co.z > 0]
        bmesh.ops.translate(bm, verts=top, vec=(0, 0, -0.2))
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
        center = [v for v in bm.verts if v.co.z > 0 and abs(v.co.x) < 1e-6 and abs(v.co.y) < 1e-6]
        bmesh.ops.translate(bm, verts=center, vec=(0, 0, -0.5))
        bm.to_mesh(col.data)
        bm.free()
        self.assertTrue(any("not convex" in m for m in check("scn_collision", obj)))

    def test_pbr_missing(self):
        obj = cube()
        img = bpy.data.images.new("T_Box_BaseColor", 8, 8)
        add_material(obj, image=img)
        issues = check("tex_pbr", obj)
        self.assertTrue(any("Normal" in m for m in issues))
        self.assertTrue(any("Roughness" in m for m in issues))
        self.assertFalse(any("BaseColor" in m for m in issues))

    def test_pbr_complete(self):
        obj = cube()
        mat = add_material(obj, image=bpy.data.images.new("T_Box_BaseColor", 8, 8))
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        nm_tex = nt.nodes.new("ShaderNodeTexImage")
        nm_tex.image = bpy.data.images.new("T_Box_Normal", 8, 8)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nm_tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        orm = nt.nodes.new("ShaderNodeTexImage")
        orm.image = bpy.data.images.new("T_Box_ORM", 8, 8)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(orm.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        self.assertEqual(check("tex_pbr", obj), [])


class TestUnrealPipeline(Base):
    def run_all(self):
        bpy.ops.validation.run_all()
        props = bpy.context.scene.validation
        return {k: getattr(props, f"stt_{k}") for k in Config.UNREAL_AI_PRESET}

    def test_ai_asset_end_to_end(self):
        obj = make_ai_like_asset()
        bc_red = bpy.data.images["Material_0_baseColor.jpeg"].pixels[0]
        bpy.ops.validation.preset_unreal()
        before = self.run_all()
        for key in ("geo_overlapvertex", "geo_loose", "scn_frozen", "scn_pivot",
                    "name_default", "name_convention", "tex_size"):
            self.assertEqual(before[key], "error", key)
        report = bpy.data.texts["Validation_Report"].as_string()
        self.assertIn("Overlap Vertex", report)

        bpy.ops.validation.prepare_unreal(asset_name="Chair")
        obj = bpy.context.active_object
        self.assertEqual(obj.name, "SM_Chair")
        after = self.run_all()
        for key in ("geo_overlapvertex", "geo_loose", "geo_normals", "scn_frozen",
                    "scn_pivot", "name_default", "name_convention", "scn_history"):
            self.assertEqual(after[key], "ok", f"{key}: {after[key]}")
        self.assertEqual(after["tex_size"], "error")   # 1000px: Prepare không resize
        self.assertAlmostEqual(max(obj.dimensions), 1.7, places=3)

        out = tempfile.mkdtemp()
        bpy.context.scene.validation.export_dir = out
        bpy.ops.validation.export_unreal()
        files = os.listdir(out)
        self.assertIn(f"{obj.name}.fbx", files)
        texs = sorted(os.listdir(os.path.join(out, "Textures")))
        self.assertEqual(len(texs), 2, texs)
        self.assertTrue(any(t.endswith("_N.png") for t in texs), texs)
        self.assertTrue(any(t.endswith("_BC.png") for t in texs), texs)
        for t in texs:
            with open(os.path.join(out, "Textures", t), "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n", t)
        n = bpy.data.images.load(os.path.join(out, "Textures", [t for t in texs if t.endswith("_N.png")][0]))
        self.assertAlmostEqual(n.pixels[1], 0.75, places=1)   # G đã lật: 1-0.25
        b = bpy.data.images.load(os.path.join(out, "Textures", [t for t in texs if t.endswith("_BC.png")][0]))
        self.assertEqual(tuple(b.size), (1000, 1000))
        self.assertAlmostEqual(b.pixels[0], bc_red, places=1)

    def test_run_single_every_check(self):
        make_ai_like_asset()
        bpy.ops.validation.preset_unreal()
        props = bpy.context.scene.validation
        for key in Config.all_keys():
            setattr(props, key, True)
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            obj = bpy.data.objects["Mesh_0"]
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            if key in ("scn_history", "scn_frozen"):
                continue   # lần 2 sẽ apply -> đổi dữ liệu, đã test ở module riêng
            bpy.ops.validation.run_single(check_name=key)
            self.assertNotEqual(getattr(props, f"stt_{key}"), "warning", key)
        bpy.ops.validation.refresh()
        self.assertEqual(props.stt_geo_loose, "none")

    def test_prepare_join_and_unparent(self):
        # Kiểu file Sketchfab/glTF: 2 mảnh mesh dưới Empty cha có xoay trục.
        root = bpy.data.objects.new("Sketchfab_model", None)
        bpy.context.scene.collection.objects.link(root)
        root.rotation_euler = (1.5708, 0, 0)
        a = cube("defaultMaterial")
        b = cube("defaultMaterial.001")
        b.location = (0, 0, 2)
        for o in (a, b):
            o.parent = root
            add_material(o, "Material_0")
        bpy.ops.object.select_all(action='DESELECT')
        a.select_set(True)
        b.select_set(True)
        bpy.context.view_layer.objects.active = a
        bpy.ops.validation.prepare_unreal(asset_name="Girl", join_meshes=True)
        meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        self.assertEqual(len(meshes), 1)
        obj = meshes[0]
        self.assertEqual(obj.name, "SM_Girl")
        self.assertIsNone(obj.parent)
        self.assertEqual(check("scn_frozen", obj), [])
        self.assertEqual(check("scn_pivot", obj), [])
        self.assertAlmostEqual(obj.dimensions.y, 3.0, places=3)   # xoay 90° quanh X: Z cũ -> Y

    def test_run_all_hidden_scans_scene(self):
        a = cube("SM_A")
        b = cube("SM_Hidden")
        b.hide_set(True)
        a.select_set(True)
        bpy.context.view_layer.objects.active = a
        bpy.context.scene.validation.scn_hidden = True
        bpy.ops.validation.run_all()
        self.assertEqual(bpy.context.scene.validation.stt_scn_hidden, "error")


if __name__ == "__main__":
    addon.register()
    try:
        argv = [sys.argv[0]] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
        prog = unittest.main(argv=argv, exit=False, verbosity=2)
    finally:
        addon.unregister()
    sys.exit(0 if prog.result.wasSuccessful() else 1)
