# -*- coding: utf-8 -*-
"""
Chạy Validation Tool không cần mở giao diện Blender (headless), cho batch và
cho Poseidon (bước recipe `blenderScript`).

    blender -b --factory-startup --python headless_validate.py -- \
        --input  D:/AI_Assets/SM_Chair.fbx  \
        --report D:/AI_Assets/SM_Chair.validation.json \
        [--checks unreal_ai | all | geo_budget,uv_missing,...] \
        [--set tri_budget=20000 --set max_uv_sets=2] [--strict]

--input nhận .fbx / .glb / .gltf / .obj (import vào scene trống) hoặc .blend
(mở file). Mọi mesh trong scene đều được kiểm tra; file gốc không bị sửa.

Giao thức với Poseidon (giống headless_pack.py):
  - stdout: `PP_PROGRESS <done>/<total> <message>` cho thanh tiến độ,
    `PP_PROBLEM <file>: <object>: <check>: <message>` cho từng lỗi.
  - --report: JSON {"ok", "file", "checks", "objects", "problems", "summary",
    "error"}; mỗi problem là {"file", "object", "check", "label", "message",
    "count", "items"} (một dòng cho mỗi object + check).
  - Exit code: 0 khi chạy xong (kể cả khi có lỗi asset), 1 khi có lỗi asset
    và bật --strict, 2 khi không đọc được file / tham số sai.
"""

import argparse
import importlib
import json
import os
import sys
import traceback

import bpy

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

# Tên package = tên thư mục add-on (bản cài dạng extension có thể đổi tên).
addon = importlib.import_module(os.path.basename(_HERE))
Config = importlib.import_module(addon.__name__ + ".Config")

IMPORTERS = {
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
}
SUPPORTED = tuple(IMPORTERS) + (".blend",)
MAX_ITEMS = 50  # số index/thông điệp giữ lại trong report cho mỗi problem


def progress(done, total, msg):
    print(f"PP_PROGRESS {done}/{total} {msg}", flush=True)


def parse_args(argv):
    p = argparse.ArgumentParser(prog="headless_validate")
    p.add_argument("--input", required=True, help="File asset (.fbx/.glb/.gltf/.obj/.blend)")
    p.add_argument("--report", help="Ghi kết quả ra file JSON")
    p.add_argument("--checks", default="unreal_ai",
                   help="unreal_ai (mặc định), all, hoặc danh sách key cách nhau dấu phẩy")
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                   help="Ghi đè ngưỡng trong Settings, ví dụ tri_budget=20000")
    p.add_argument("--strict", action="store_true",
                   help="Exit code 1 nếu có bất kỳ lỗi asset nào")
    return p.parse_args(argv)


def resolve_checks(spec):
    labels = dict(Config.iter_checks())
    if spec == "unreal_ai":
        keys = list(Config.UNREAL_AI_PRESET)
    elif spec == "all":
        keys = Config.all_keys()
    else:
        keys = [k.strip() for k in spec.split(",") if k.strip()]
    unknown = [k for k in keys if k not in Config.CHECK_FUNCTIONS]
    if unknown:
        raise ValueError(f"Unknown check(s): {', '.join(unknown)}. Known: {', '.join(Config.all_keys())}")
    return [(k, labels.get(k, k)) for k in keys]


def load_input(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    elif ext in IMPORTERS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        IMPORTERS[ext](path)
    else:
        raise ValueError(f"Unsupported file type {ext} (use {', '.join(SUPPORTED)})")


def register_addon():
    """Đăng ký add-on để scene.validation (Settings) tồn tại; bỏ qua nếu đã có."""
    if not hasattr(bpy.types.Scene, "validation"):
        addon.register()


def apply_settings(pairs):
    props = getattr(bpy.context.scene, "validation", None)
    for pair in pairs:
        key, sep, raw = pair.partition("=")
        key = key.strip()
        if not sep or props is None or not hasattr(props, key):
            raise ValueError(f"Unknown setting {pair!r}")
        current = getattr(props, key)
        if isinstance(current, bool):
            value = raw.strip().lower() in {"1", "true", "yes", "on"}
        elif isinstance(current, int):
            value = int(raw)
        elif isinstance(current, float):
            value = float(raw)
        else:
            value = raw
        setattr(props, key, value)


def as_messages(result):
    if not result:
        return []
    if isinstance(result, (list, tuple, set)):
        return [str(r) for r in result]
    return [str(result)]


def validate(path, checks):
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data is not None]
    problems = []
    total = max(len(checks), 1)
    name = os.path.basename(path)
    for i, (key, label) in enumerate(checks):
        progress(i, total, label)
        func = Config.CHECK_FUNCTIONS[key]
        for obj in meshes:
            try:
                messages = as_messages(func(obj))
            except Exception as exc:  # 1 check hỏng không làm dừng cả file
                messages = [f"check crashed: {type(exc).__name__}: {exc}"]
            if not messages:
                continue
            # Nhiều check trả về index của từng face/vertex lỗi: gộp thành 1 dòng.
            if len(messages) == 1:
                msg = messages[0]
            elif all(m.isdigit() for m in messages):
                msg = f"{len(messages)} element(s), e.g. {', '.join(messages[:5])}"
            else:
                msg = f"{len(messages)} issue(s): {'; '.join(messages[:3])}"
            problems.append({"file": name, "object": obj.name, "check": key, "label": label,
                             "message": msg, "count": len(messages), "items": messages[:MAX_ITEMS]})
            print(f"PP_PROBLEM {name}: {obj.name}: {label}: {msg}", flush=True)
    progress(total, total, "Done")
    return meshes, problems


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    try:
        args = parse_args(argv)
    except SystemExit:
        return 2
    path = os.path.abspath(args.input)
    report = {"ok": False, "file": path, "checks": [], "objects": [], "problems": [], "summary": "", "error": None}
    code = 0
    try:
        checks = resolve_checks(args.checks)
        report["checks"] = [k for k, _ in checks]
        if not os.path.isfile(path):
            raise FileNotFoundError(f"File not found: {path}")
        load_input(path)
        register_addon()
        apply_settings(args.set)
        meshes, problems = validate(path, checks)
        report["objects"] = [o.name for o in meshes]
        report["problems"] = problems
        report["ok"] = True
        failed = sorted({p["label"] for p in problems})
        report["summary"] = (
            f"{len(meshes)} mesh(es), {len(checks)} check(s), {len(problems)} problem(s)"
            + (f": {', '.join(failed)}" if failed else "")
        )
        if not meshes:
            report["summary"] = "No mesh found"
        code = 1 if (args.strict and problems) else 0
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["trace"] = traceback.format_exc()
        print(f"PP_ERROR {report['error']}", flush=True)
        code = 2
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)) or ".", exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    print(report["summary"] or report["error"], flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
