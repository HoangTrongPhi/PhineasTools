# Xử lý texture PBR của asset AI cho Unreal.
#
# - glTF (Meshy/Tripo) dùng ảnh MetallicRoughness: G = Roughness, B = Metallic.
#   Unreal dùng ORM: R = AO, G = Roughness, B = Metallic.
# - Normal map glTF theo chuẩn OpenGL (Y+), Unreal theo DirectX (Y-): lật kênh G.
# - Đổi tên T_<Asset>_BaseColor / _Normal / _ORM, resize về lũy thừa của 2.
import os

import bpy

try:
    import numpy as np
except ImportError:  # Blender luôn có numpy, phòng trường hợp chạy ngoài
    np = None


# ---------------------------------------------------------------
# Đọc cấu trúc material
# ---------------------------------------------------------------
def _principled(mat):
    if not mat or not getattr(mat, "node_tree", None):
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return None


def _upstream_image(socket, max_depth=4):
    """Đi ngược link từ socket tới node Image Texture gần nhất.
    Trả về (image_node, tên output socket của Separate Color nếu có)."""
    channel = None
    node_socket = socket
    for _ in range(max_depth):
        if not node_socket.is_linked:
            return None, channel
        link = node_socket.links[0]
        node = link.from_node
        if node.type == 'TEX_IMAGE':
            return node, channel
        if node.type in {'SEPRGB', 'SEPARATE_COLOR', 'SEPARATE_RGB'}:
            channel = link.from_socket.name  # 'Red'/'Green'/'Blue' hoặc 'R'/'G'/'B'
        if node.type == 'NORMAL_MAP':
            node_socket = node.inputs.get("Color")
        else:
            node_socket = node.inputs[0] if node.inputs else None
        if node_socket is None:
            return None, channel
    return None, channel


def find_pbr_images(mat):
    """Trả về dict: base_color, normal, roughness, metallic, ao, emissive -> bpy.types.Image
    cùng 'roughness_channel'/'metallic_channel' ('R'/'G'/'B' hoặc None = ảnh xám)."""
    out = {}
    bsdf = _principled(mat)
    if bsdf is None:
        return out
    mapping = {
        "base_color": "Base Color",
        "roughness": "Roughness",
        "metallic": "Metallic",
        "normal": "Normal",
        "emissive": "Emission Color" if "Emission Color" in bsdf.inputs else "Emission",
    }
    for key, sock_name in mapping.items():
        sock = bsdf.inputs.get(sock_name)
        if sock is None:
            continue
        node, channel = _upstream_image(sock)
        if node and node.image:
            out[key] = node.image
            if channel:
                out[key + "_channel"] = channel[0].upper()
    # glTF importer để AO trong group "glTF Material Output"/"glTF Settings".
    for n in mat.node_tree.nodes:
        if n.type == 'GROUP' and n.node_tree and "gltf" in n.node_tree.name.lower():
            occ = n.inputs.get("Occlusion")
            if occ is not None:
                node, channel = _upstream_image(occ)
                if node and node.image:
                    out["ao"] = node.image
                    if channel:
                        out["ao_channel"] = channel[0].upper()
    return out


# ---------------------------------------------------------------
# Pixel helpers
# ---------------------------------------------------------------
_CH = {"R": 0, "G": 1, "B": 2, "A": 3}


def _pixels(img, size=None):
    """Đọc pixel float RGBA (h, w, 4). size=(w, h) để resize trên bản sao."""
    if size and tuple(img.size) != tuple(size):
        img = img.copy()
        img.scale(size[0], size[1])
        arr = np.empty(size[0] * size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        bpy.data.images.remove(img)
        return arr.reshape(size[1], size[0], 4)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(h, w, 4)


def _channel(img, channel, size):
    px = _pixels(img, size)
    if channel:
        return px[..., _CH[channel]]
    # Ảnh xám: lấy R.
    return px[..., 0]


def pow2_floor(n, max_size):
    p = 1
    while p * 2 <= n:
        p *= 2
    return max(4, min(p if n >= 4 else 4, max_size))


def target_size(img, max_size):
    w, h = img.size
    return pow2_floor(w, max_size), pow2_floor(h, max_size)


def _new_image(name, size, data, non_color):
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, width=size[0], height=size[1], alpha=False,
                              float_buffer=False, is_data=non_color)
    # Đặt color space TRƯỚC khi ghi pixel: đổi color space sau đó sẽ làm
    # Blender nạp lại ảnh generated và xoá sạch pixel vừa ghi.
    img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    img.pixels.foreach_set(data.astype(np.float32).ravel())
    img.update()
    return img


def _save(img, out_dir):
    path = os.path.join(out_dir, img.name + ".png")
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return path


# ---------------------------------------------------------------
# Public API
# ---------------------------------------------------------------
def pack_orm(images, size):
    """Tạo mảng ORM (h, w, 4) từ dict images của find_pbr_images."""
    h_w = (size[1], size[0])
    ao = (_channel(images["ao"], images.get("ao_channel") or "R", size)
          if "ao" in images else np.ones(h_w, np.float32))
    rough = (_channel(images["roughness"], images.get("roughness_channel"), size)
             if "roughness" in images else np.full(h_w, 0.5, np.float32))
    metal = (_channel(images["metallic"], images.get("metallic_channel"), size)
             if "metallic" in images else np.zeros(h_w, np.float32))
    return np.dstack([ao, rough, metal, np.ones(h_w, np.float32)])


def flip_green(px):
    out = px.copy()
    out[..., 1] = 1.0 - out[..., 1]
    return out


def process_material(mat, base_name, out_dir, max_size=2048, flip_normal=True):
    """Xuất texture chuẩn Unreal cho 1 material. Trả về dict tên -> đường dẫn
    và cập nhật node tree để trỏ tới ảnh mới (để FBX export đúng texture)."""
    if np is None:
        raise RuntimeError("numpy không có sẵn")
    os.makedirs(out_dir, exist_ok=True)
    images = find_pbr_images(mat)
    result = {}
    ref = images.get("base_color") or images.get("normal") or images.get("roughness")
    if ref is None:
        return result
    size = target_size(ref, max_size)

    from .naming import texture_name
    from .. import Config

    if "base_color" in images:
        px = _pixels(images["base_color"], size)
        img = _new_image(texture_name(base_name, Config.TEX_SUFFIX["base_color"]), size, px, False)
        result["base_color"] = _save(img, out_dir)
        _relink(mat, images["base_color"], img)

    if "normal" in images:
        px = _pixels(images["normal"], size)
        if flip_normal:
            px = flip_green(px)
        img = _new_image(texture_name(base_name, Config.TEX_SUFFIX["normal"]), size, px, True)
        result["normal"] = _save(img, out_dir)
        # Không relink normal đã lật vào Blender (Blender dùng OpenGL),
        # chỉ xuất file cho Unreal.

    if any(k in images for k in ("roughness", "metallic", "ao")):
        px = pack_orm(images, size)
        img = _new_image(texture_name(base_name, Config.TEX_SUFFIX["orm"]), size, px, True)
        result["orm"] = _save(img, out_dir)

    if "emissive" in images:
        px = _pixels(images["emissive"], size)
        img = _new_image(texture_name(base_name, Config.TEX_SUFFIX["emissive"]), size, px, False)
        result["emissive"] = _save(img, out_dir)
    return result


def _relink(mat, old_img, new_img):
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image == old_img:
            n.image = new_img
