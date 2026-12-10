# -*- coding: utf-8 -*-
"""
Đóng gói Blender_ValidationTool thành file .zip cài được trong Blender 4.2+.

    python Technical_Release/Software/Blender/build_addon.py

Kết quả: Technical_Release/Software/Blender/dist/PhineasTools_Validation-<version>.zip
Cài: Blender > Edit > Preferences > Get Extensions > (menu ˅ góc phải) > Install from Disk...
"""

import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Blender_ValidationTool")
DIST = os.path.join(HERE, "dist")
SKIP_DIRS = {"__pycache__", ".git", ".idea"}
SKIP_EXT = {".pyc", ".pyo", ".blend1"}


def version():
    with open(os.path.join(SRC, "blender_manifest.toml"), encoding="utf-8") as f:
        return re.search(r'^version\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def build():
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"PhineasTools_Validation-{version()}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(SRC):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if os.path.splitext(name)[1] in SKIP_EXT:
                    continue
                path = os.path.join(root, name)
                # Extension format: blender_manifest.toml nằm ở gốc zip.
                zf.write(path, os.path.relpath(path, SRC))
    print(out)
    return out


if __name__ == "__main__":
    build()
