# -*- coding: utf-8 -*-
"""
Test cho Blender_ValidationTool/headless_validate.py (bước Blender của Poseidon).

    python Technical_Release/Software/Blender/tests/test_headless_validate.py
"""

import json
import os
import sys
import tempfile
import unittest

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Blender_ValidationTool"))
sys.path.insert(0, os.path.dirname(HERE))

import headless_validate as hv  # noqa: E402


def export_sphere(path, name="Sphere"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    bpy.context.active_object.name = name
    bpy.ops.export_scene.fbx(filepath=path)


class HeadlessValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.fbx = os.path.join(self.dir, "sphere.fbx")
        export_sphere(self.fbx)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *extra):
        report = os.path.join(self.dir, "r.json")
        code = hv.main(["--input", self.fbx, "--report", report, *extra])
        with open(report, encoding="utf-8") as f:
            return code, json.load(f)

    def test_report_groups_problems_per_object_and_check(self):
        code, rep = self.run_main("--set", "tri_budget=100")
        self.assertEqual(code, 0)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["objects"], ["Sphere"])
        checks = {p["check"] for p in rep["problems"]}
        self.assertIn("geo_budget", checks)
        self.assertIn("name_default", checks)
        self.assertEqual(len(checks), len(rep["problems"]), "one line per object + check")

    def test_strict_and_check_list(self):
        code, rep = self.run_main("--checks", "geo_budget", "--strict")
        self.assertEqual((code, rep["problems"]), (0, []), "960 tris fits the 100k default")
        code, rep = self.run_main("--checks", "geo_budget", "--set", "tri_budget=10", "--strict")
        self.assertEqual(code, 1)
        self.assertEqual(rep["problems"][0]["check"], "geo_budget")

    def test_errors_exit_2_with_report(self):
        code, rep = self.run_main("--checks", "nope")
        self.assertEqual(code, 2)
        self.assertIn("Unknown check", rep["error"])
        self.fbx = os.path.join(self.dir, "missing.fbx")
        code, rep = self.run_main()
        self.assertEqual(code, 2)
        self.assertFalse(rep["ok"])


if __name__ == "__main__":
    argv = [sys.argv[0]] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main(argv=argv)
