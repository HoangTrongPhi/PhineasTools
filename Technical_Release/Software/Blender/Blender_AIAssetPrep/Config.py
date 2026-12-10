# Blender_AIAssetPrep/Config.py
#
# Preset cho từng loại asset. Mọi bước xử lý (decimate, LOD, texture,
# collision, lightmap) đọc giá trị từ đây, nên muốn đổi chuẩn dự án chỉ cần
# sửa file này hoặc truyền file JSON qua --preset-file khi chạy batch.

PRESETS = {
    # key: (label, settings)
    "prop_small": {
        "label": "Prop nhỏ (< 1 m)",
        "target_tris": 5000,
        "lod_ratios": [0.5, 0.25, 0.1],
        "max_texture": 1024,
        "lightmap_resolution": 64,
        "collision": "HULL",      # HULL | BOX | NONE
        "nanite": False,
    },
    "prop_large": {
        "label": "Prop lớn / kiến trúc",
        "target_tris": 20000,
        "lod_ratios": [0.5, 0.25, 0.125],
        "max_texture": 2048,
        "lightmap_resolution": 128,
        "collision": "HULL",
        "nanite": False,
    },
    "hero": {
        "label": "Hero asset",
        "target_tris": 50000,
        "lod_ratios": [0.5, 0.25],
        "max_texture": 4096,
        "lightmap_resolution": 256,
        "collision": "HULL",
        "nanite": False,
    },
    "nanite": {
        "label": "Nanite (giữ high-poly)",
        "target_tris": 0,          # 0 = không decimate
        "lod_ratios": [],          # Nanite không cần LOD
        "max_texture": 4096,
        "lightmap_resolution": 0,  # 0 = không tạo lightmap UV (dùng Lumen)
        "collision": "HULL",
        "nanite": True,
    },
}

DEFAULT_PRESET = "prop_small"

# Giới hạn số vertex mỗi convex hull (Unreal khuyến nghị collision đơn giản).
MAX_HULL_VERTS = 64

# Tên UV map dùng cho lightmap (kênh UV thứ 2, index 1 trong Unreal).
LIGHTMAP_UV_NAME = "LightmapUV"

# Hậu tố texture theo chuẩn Unreal.
TEX_SUFFIX = {
    "base_color": "BaseColor",
    "normal": "Normal",
    "orm": "ORM",
    "emissive": "Emissive",
}


def get_preset(key):
    return dict(PRESETS.get(key) or PRESETS[DEFAULT_PRESET])


def preset_items():
    """Items cho EnumProperty trong UI."""
    return [(k, v["label"], "") for k, v in PRESETS.items()]
