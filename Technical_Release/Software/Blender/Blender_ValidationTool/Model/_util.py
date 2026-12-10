# -*- coding: utf-8 -*-
"""
Blender_ValidationTool/Model/_util.py

Helper dùng chung cho các check mới (Geometry / UV / Texture / Scene / Naming).

- bmesh_of(obj): context manager trả về bmesh đọc được ở cả Object Mode lẫn
  Edit Mode, tự free khi xong.
- setting(name, default): đọc ngưỡng cấu hình từ scene.validation (panel
  Settings), fallback về default khi chạy ngoài UI (test, script).
- highlight_components(objs, issues, elem): workflow "Run Check" chung cho
  các check trả về index component: vào Edit Mode, select đúng phần lỗi.
- select_objects(objs, issues): workflow chung cho các check cấp object:
  select đúng các object lỗi ở Object Mode.
"""

from contextlib import contextmanager

import bpy
import bmesh


# ---------------------------------------------------------------------------
# bmesh access
# ---------------------------------------------------------------------------
@contextmanager
def bmesh_of(obj):
    me = obj.data
    if obj.mode == 'EDIT':
        bm = bmesh.from_edit_mesh(me)
        owned = False
    else:
        bm = bmesh.new()
        bm.from_mesh(me)
        owned = True
    try:
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        yield bm
    finally:
        if owned:
            bm.free()


def is_mesh(obj):
    return obj is not None and obj.type == 'MESH' and obj.data is not None


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def setting(name, default):
    """Đọc giá trị cấu hình từ scene.validation, fallback default."""
    try:
        props = bpy.context.scene.validation
    except AttributeError:
        return default
    return getattr(props, name, default)


# ---------------------------------------------------------------------------
# Highlight workflows
# ---------------------------------------------------------------------------
def _ensure_object_mode():
    if bpy.context.mode != 'OBJECT':
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except RuntimeError:
            pass


def _run_checks(objs, check_func):
    valid = [o for o in (objs or []) if is_mesh(o)]
    if not valid:
        return None, []
    issues = {}
    for obj in valid:
        result = check_func(obj)
        if result:
            issues[obj.name] = result
    return issues, valid


def highlight_components(objs, check_func, elem='FACE'):
    """Chạy check_func trên từng mesh, nếu có lỗi thì vào Edit Mode và
    select đúng component lỗi (elem = 'VERT' | 'EDGE' | 'FACE').

    Không đổi selection của user khi mọi mesh đều sạch.
    """
    _ensure_object_mode()
    issues, valid = _run_checks(objs, check_func)
    if issues is None:
        return None
    if not issues:
        return {}

    bad = [o for o in valid if o.name in issues]
    try:
        bpy.ops.object.select_all(action='DESELECT')
    except RuntimeError:
        pass
    for o in bad:
        o.select_set(True)
    bpy.context.view_layer.objects.active = bad[0]

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type=elem)
    bpy.ops.mesh.select_all(action='DESELECT')

    for o in bad:
        bm = bmesh.from_edit_mesh(o.data)
        seq = {'VERT': bm.verts, 'EDGE': bm.edges, 'FACE': bm.faces}[elem]
        seq.ensure_lookup_table()
        n = len(seq)
        for idx in issues[o.name]:
            if isinstance(idx, int) and 0 <= idx < n:
                seq[idx].select = True
        bm.select_flush_mode()
        bmesh.update_edit_mesh(o.data)
    return issues


def select_objects(objs, check_func):
    """Chạy check_func trên từng mesh, select riêng các object lỗi.

    Không đổi selection của user khi mọi mesh đều sạch.
    """
    _ensure_object_mode()
    issues, valid = _run_checks(objs, check_func)
    if issues is None:
        return None
    if not issues:
        return {}
    try:
        bpy.ops.object.select_all(action='DESELECT')
    except RuntimeError:
        pass
    bad = [o for o in valid if o.name in issues]
    for o in bad:
        try:
            o.select_set(True)
        except RuntimeError:
            pass
    bpy.context.view_layer.objects.active = bad[0]
    return issues


# ---------------------------------------------------------------------------
# Material / texture helpers
# ---------------------------------------------------------------------------
def material_images(mat):
    """Trả list (node, image) của mọi Image Texture node trong material."""
    out = []
    if mat is None or not mat.use_nodes or mat.node_tree is None:
        return out
    stack = [mat.node_tree]
    seen = set()
    while stack:
        tree = stack.pop()
        if tree is None or tree.name in seen:
            continue
        seen.add(tree.name)
        for node in tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image is not None:
                out.append((node, node.image))
            elif node.type == 'GROUP' and node.node_tree is not None:
                stack.append(node.node_tree)
    return out


def object_images(obj):
    imgs = []
    seen = set()
    for slot in obj.material_slots:
        for _node, img in material_images(slot.material):
            if img.name not in seen:
                seen.add(img.name)
                imgs.append(img)
    return imgs
