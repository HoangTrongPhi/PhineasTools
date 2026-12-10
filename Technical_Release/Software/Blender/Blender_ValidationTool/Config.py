# Blender_ValidationTool/Config.py
#
# Single source of truth for all validation checks.
# To add a new check:
#   1. Add (key, label) to CHECKS in the correct category.
#   2. Implement a check function in Model/... with signature: func(obj) -> list | None
#      (return a list of problems, or empty/None if clean)
#   3. Map the key to that function in CHECK_FUNCTIONS.
# UI, Properties, RunAll, RunSingle, Refresh will all pick it up automatically.

# ---- Model imports for dispatch table ----
from .Model.Geometry import (
    Concave, LaminaFaces, OverlapVertex,
    NonManifold, Degenerate, LooseGeometry, FlippedNormals, PolyBudget,
)
from .Model.UV import Multi_UVset, OverlapUV, MissingUV, UVOutRange, LightmapUV
from .Model.Texture import MissingTexture, UnusedMaterial, TextureSize, ColorSpace, PBRMaps
from .Model.Scene import (
    History, FrozenTransform, HiddenObject, PivotBase, RealScale, Collision,
)
from .Model.Naming import NamingConvention, DefaultName

# ---- Check catalog ----
# Structure: [ (category_title, [ (prop_key, display_label), ... ]) , ... ]
CHECKS = [
    ("Geometry", [
        ("geo_concave",       "Concave Faces"),
        ("geo_lamina",        "Lamina Faces"),
        ("geo_overlapvertex", "Overlap Vertex"),
        ("geo_nonmanifold",   "Non Manifold"),
        ("geo_degenerate",    "Zero Area / Zero Edge"),
        ("geo_loose",         "Loose Geometry"),
        ("geo_normals",       "Flipped Normals"),
        ("geo_budget",        "Triangle Budget"),
    ]),
    ("UV", [
        ("uv_missing",  "Missing UV"),
        ("uv_multi",    "Multiple UV Sets"),
        ("uv_overlap",  "Overlap UV"),
        ("uv_out",      "UV Out of Range"),
        ("uv_lightmap", "Lightmap UV (Channel 2)"),
    ]),
    ("Texture", [
        ("tex_invalid",    "Missing / Invalid Texture"),
        ("tex_unused",     "Unused / Empty Materials"),
        ("tex_size",       "Texture Size (Power of 2)"),
        ("tex_colorspace", "Texture Color Space"),
        ("tex_pbr",        "BaseColor / Normal / ORM"),
    ]),
    ("Scene", [
        ("scn_hidden",  "Hidden Objects"),
        ("scn_frozen",  "Frozen Transform"),
        ("scn_history", "History"),
        ("scn_pivot",   "Pivot Bottom-Center"),
        ("scn_scale",   "Units & Real Scale"),
        ("scn_collision", "UCX Collision"),
    ]),
    ("Naming", [
        ("name_default",    "Default Name"),
        ("name_convention", "Naming Convention (UE)"),
    ]),
]


# ---- Dispatch table: prop_key -> check function ----
# Dùng cho RunAll / batch / report. Không side-effect lên viewport.
_MODULES = {
    "geo_concave": Concave,
    "geo_lamina": LaminaFaces,
    "geo_overlapvertex": OverlapVertex,
    "geo_nonmanifold": NonManifold,
    "geo_degenerate": Degenerate,
    "geo_loose": LooseGeometry,
    "geo_normals": FlippedNormals,
    "geo_budget": PolyBudget,

    "uv_missing": MissingUV,
    "uv_multi": Multi_UVset,
    "uv_overlap": OverlapUV,
    "uv_out": UVOutRange,
    "uv_lightmap": LightmapUV,

    "tex_invalid": MissingTexture,
    "tex_unused": UnusedMaterial,
    "tex_size": TextureSize,
    "tex_colorspace": ColorSpace,
    "tex_pbr": PBRMaps,

    "scn_hidden": HiddenObject,
    "scn_frozen": FrozenTransform,
    "scn_history": History,
    "scn_pivot": PivotBase,
    "scn_scale": RealScale,
    "scn_collision": Collision,

    "name_default": DefaultName,
    "name_convention": NamingConvention,
}

CHECK_FUNCTIONS = {k: m.check_object for k, m in _MODULES.items()}

# ---- Dispatch table: prop_key -> highlight workflow function ----
# Dùng cho RunSingle / button "Run Check" trên UI. Có side-effect:
# vào Edit Mode / select phần lỗi.
CHECK_HIGHLIGHT_FUNCTIONS = {
    k: m.check_and_highlight for k, m in _MODULES.items()
    if hasattr(m, "check_and_highlight")
}

# ---- Preset: các check nên bật cho asset AI (Meshy/Tripo/...) -> Unreal ----
# Concave / Lamina bỏ ra vì asset AI luôn là tam giác (concave vô nghĩa).
UNREAL_AI_PRESET = [
    "geo_overlapvertex", "geo_nonmanifold", "geo_degenerate", "geo_loose",
    "geo_normals", "geo_budget",
    "uv_missing", "uv_multi", "uv_overlap", "uv_out", "uv_lightmap",
    "tex_invalid", "tex_unused", "tex_size", "tex_colorspace", "tex_pbr",
    "scn_hidden", "scn_frozen", "scn_history", "scn_pivot", "scn_scale",
    "scn_collision",
    "name_default", "name_convention",
]

# ---- Helpers ----
def iter_checks():
    """Yield (key, label) for every check, ignoring categories."""
    for _, items in CHECKS:
        for key, label in items:
            yield key, label

def all_keys():
    """Flat list of all check keys."""
    return [key for key, _ in iter_checks()]

def selected_meshes(context):
    """Selected objects, lọc bỏ Light/Camera/Empty/Curve... — chỉ giữ MESH có data.

    Dùng cho mọi controller: validation pipeline chỉ thao tác mesh, các loại
    object khác bị bỏ qua một cách tường minh thay vì âm thầm trả None.
    """
    return [
        o for o in context.selected_objects
        if o is not None and o.type == 'MESH' and o.data is not None
    ]
