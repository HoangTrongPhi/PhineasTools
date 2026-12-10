# Chạy hàng loạt (headless) cho cả thư mục asset AI.
#
#   blender -b --factory-startup --python batch.py -- \
#       --input  D:/AI_Assets/raw \
#       --output D:/AI_Assets/unreal \
#       --preset prop_small [--height 1.0] [--preset-file my_presets.json]
#
# Mỗi file .glb/.gltf/.fbx/.obj -> <output>/<SM_Tên>/SM_Tên.fbx + Textures/,
# kèm report.json tổng hợp.
import argparse
import json
import os
import sys
import traceback

import bpy

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

from Blender_AIAssetPrep import Config  # noqa: E402
from Blender_AIAssetPrep.Core import pipeline  # noqa: E402

EXTS = tuple(pipeline.IMPORTERS.keys())


def _reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def run(input_dir, output_dir, preset_key, height=0.0, preset_file=None):
    preset = Config.get_preset(preset_key)
    if preset_file:
        with open(preset_file, encoding="utf-8") as f:
            preset.update(json.load(f))
    files = sorted(
        os.path.join(input_dir, f) for f in os.listdir(input_dir)
        if f.lower().endswith(EXTS)
    )
    results = []
    for path in files:
        _reset_scene()
        entry = {"source": path, "ok": False}
        try:
            obj = pipeline.import_file(path)
            out = os.path.join(output_dir, obj.name)
            pipeline.process_object(obj, preset, out_dir=out, height_m=height, report=entry)
            entry["ok"] = True
        except Exception as exc:  # 1 file lỗi không làm dừng cả batch
            entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["trace"] = traceback.format_exc()
        results.append(entry)
        print(("[OK]   " if entry["ok"] else "[FAIL] ") + path)

    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, "report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({"preset": preset_key, "settings": preset, "assets": results},
                  f, indent=2, ensure_ascii=False)
    print(f"Report: {report_path}")
    return results


def main(argv=None):
    argv = argv if argv is not None else (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    ap = argparse.ArgumentParser(description="AI asset -> Unreal batch")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--preset", default=Config.DEFAULT_PRESET, choices=list(Config.PRESETS))
    ap.add_argument("--height", type=float, default=0.0, help="Chiều cao mục tiêu (m), 0 = giữ nguyên")
    ap.add_argument("--preset-file", default=None)
    args = ap.parse_args(argv)
    results = run(args.input, args.output, args.preset, args.height, args.preset_file)
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
