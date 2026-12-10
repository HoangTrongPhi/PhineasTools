# Test headless:  python -m pytest tests  (cần `pip install bpy`)
#            hoặc blender -b --python tests/test_pipeline.py
import json
import os
import sys
import tempfile

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(ADDON))
sys.path.insert(0, HERE)

import make_sample  # noqa: E402
import Blender_AIAssetPrep as addon  # noqa: E402
from Blender_AIAssetPrep import batch  # noqa: E402
from Blender_AIAssetPrep.Core import naming  # noqa: E402


def test_naming():
    assert naming.clean_base_name("tripo_node_Chair.001") == "Chair"
    assert naming.clean_base_name("SM_Rock_LOD2") == "Rock"
    assert naming.clean_base_name("Mesh_0") == "Asset"


def test_register():
    addon.register()
    try:
        assert hasattr(bpy.types.Scene, "ai_asset_prep")
        assert hasattr(bpy.ops.aiprep, "run_all")
    finally:
        addon.unregister()


def test_batch_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in")
        out = os.path.join(tmp, "out")
        os.makedirs(src)
        make_sample.build(os.path.join(src, "tripo_chair.glb"))
        results = batch.run(src, out, "prop_small", height=0.9)
        r = results[0]
        assert r["ok"], r.get("trace")
        assert r["asset"] == "SM_Chair"
        assert r["tris_after"] <= 5000 * 1.05 and r["tris_before"] > 50000
        assert r["cleanup"]["small_islands"] == 1
        assert r["collision"] == ["UCX_SM_Chair_00"]
        assert len(r["lods"]) == 4 and r["lods"][0] > r["lods"][-1]
        tex = list(r["textures"].values())[0]
        assert set(tex) == {"base_color", "normal", "orm"}
        for p in tex.values():
            assert os.path.exists(p)
        assert os.path.exists(r["fbx"])
        rep = json.load(open(os.path.join(out, "report.json"), encoding="utf-8"))
        assert rep["assets"][0]["ok"]

        # Kiểm tra lại ORM và normal đã lật.
        import numpy as np
        orm = bpy.data.images.load(tex["orm"])
        px = np.empty(orm.size[0] * orm.size[1] * 4, np.float32)
        orm.pixels.foreach_get(px)
        assert orm.size[0] == 1024 or orm.size[0] == 512
        r_, g_, b_ = px[0], px[1], px[2]
        assert abs(r_ - 1.0) < 0.02 and abs(g_ - 0.7) < 0.02 and abs(b_ - 0.3) < 0.02, (r_, g_, b_)
        nm = bpy.data.images.load(tex["normal"])
        px = np.empty(nm.size[0] * nm.size[1] * 4, np.float32)
        nm.pixels.foreach_get(px)
        assert abs(px[1] - 0.4) < 0.02, px[:4]

        # Re-import FBX: phải có LOD group, collision, đúng kích thước.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=r["fbx"])
        names = {o.name for o in bpy.data.objects}
        assert "UCX_SM_Chair_00" in names, names
        assert len(bpy.data.objects["UCX_SM_Chair_00"].data.vertices) <= 64
        assert {"SM_Chair_LOD1", "SM_Chair_LOD3"} <= names, names
        main = bpy.data.objects["SM_Chair"]
        assert abs(main.dimensions.z - 0.9) < 0.02, main.dimensions
        assert "LightmapUV" in main.data.uv_layers


def test_ui_operators():
    with tempfile.TemporaryDirectory() as tmp:
        glb = os.path.join(tmp, "meshy_Lamp.glb")
        make_sample.build(glb)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        addon.register()
        try:
            props = bpy.context.scene.ai_asset_prep
            props.preset = "prop_large"
            props.output_dir = os.path.join(tmp, "export")
            assert bpy.ops.aiprep.import_files(filepath=glb, directory=tmp,
                                               files=[{"name": "meshy_Lamp.glb"}]) == {'FINISHED'}
            obj = bpy.context.active_object
            assert obj.name == "SM_Lamp"
            assert bpy.ops.aiprep.collision() == {'FINISHED'}
            assert "UCX_SM_Lamp_00" in bpy.data.objects
            assert bpy.ops.aiprep.run_all() == {'FINISHED'}
            assert os.path.exists(os.path.join(tmp, "export", "SM_Lamp", "SM_Lamp.fbx"))
        finally:
            addon.unregister()


def test_output_passes_validation_extras():
    """Asset sau AI Asset Prep phải qua các check Lightmap UV / UCX / PBR
    của Blender_ValidationTool."""
    from Blender_ValidationTool import Config as VConfig
    with tempfile.TemporaryDirectory() as tmp:
        glb = os.path.join(tmp, "tripo_Crate.glb")
        make_sample.build(glb)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        from Blender_AIAssetPrep import Config
        from Blender_AIAssetPrep.Core import pipeline
        obj = pipeline.import_file(glb)
        pipeline.process_object(obj, Config.get_preset("prop_small"),
                                out_dir=os.path.join(tmp, "out"))
        for key in ("uv_lightmap", "scn_collision", "tex_pbr", "uv_multi", "uv_missing"):
            assert VConfig.CHECK_FUNCTIONS[key](obj) == [], (key, VConfig.CHECK_FUNCTIONS[key](obj))


if __name__ == "__main__":
    test_naming(); test_register(); test_batch_end_to_end(); test_ui_operators()
    test_output_passes_validation_extras()
    print("ALL PASSED")
