# Tạo asset giả lập output Meshy/Tripo: mesh dày, mảnh rời, vertex trùng,
# scale lạ, texture glTF (BaseColor + MetallicRoughness + Normal). Xuất GLB.
import os
import sys
import bpy
import numpy as np


def make_image(name, color, size=1000, non_color=False):
    img = bpy.data.images.new(name, size, size, alpha=False, is_data=non_color)
    px = np.tile(np.array(color, np.float32), size * size)
    img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    img.pixels.foreach_set(px)
    img.update()
    return img


def build(out_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256, radius=37.0, ring_count=128)
    body = bpy.context.active_object
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(80, 0, 0))  # mảnh bay lơ lửng
    bpy.context.active_object.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = "tripo_node_Chair"

    mat = bpy.data.materials.new("Material_0")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bc = nt.nodes.new("ShaderNodeTexImage"); bc.image = make_image("texture_0", (0.8, 0.2, 0.1, 1))
    mr = nt.nodes.new("ShaderNodeTexImage"); mr.image = make_image("texture_1", (0, 0.7, 0.3, 1), non_color=True)
    nm = nt.nodes.new("ShaderNodeTexImage"); nm.image = make_image("texture_2", (0.5, 0.6, 1, 1), non_color=True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(mr.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    body.data.materials.append(mat)
    tex_dir = os.path.join(os.path.dirname(out_path), "_src_tex")
    os.makedirs(tex_dir, exist_ok=True)
    for img in (bc.image, mr.image, nm.image):
        img.filepath_raw = os.path.join(tex_dir, img.name + ".png")
        img.file_format = 'PNG'
        img.save()
    bpy.ops.export_scene.gltf(filepath=out_path, export_format='GLB')


if __name__ == "__main__":
    build(sys.argv[1])
