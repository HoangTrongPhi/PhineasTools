# Đặt tên chuẩn Unreal cho asset AI (Meshy/Tripo hay để tên như "Mesh_0",
# "tripo_node_xxx", "texture_0").
import re

_PREFIXES = ("SM_", "SK_", "UCX_", "UBX_", "USP_", "UCP_")


def clean_base_name(name):
    """'tripo_node_Chair.001' -> 'Chair'; 'SM_Chair_LOD1' -> 'Chair'."""
    base = re.sub(r"\.\d{3}$", "", name)
    for p in _PREFIXES:
        if base.startswith(p):
            base = base[len(p):]
    base = re.sub(r"_LOD\d+$", "", base)
    prev = None
    while prev != base:  # "tripo_node_Chair" -> "Chair"
        prev = base
        base = re.sub(r"^(tripo|meshy|hunyuan|rodin|node|mesh|geometry|model|object)[_\-]+",
                      "", base, flags=re.I)
    base = re.sub(r"[^A-Za-z0-9_]", "_", base).strip("_")
    base = re.sub(r"_+", "_", base)
    if not base or base.isdigit():
        base = "Asset"
    return base[0].upper() + base[1:]


def mesh_name(base):
    return f"SM_{base}"


def texture_name(base, suffix):
    return f"T_{base}_{suffix}"


def material_name(base):
    return f"M_{base}"
