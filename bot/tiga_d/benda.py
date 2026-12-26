"""Merakit benda 3D dari bentuk dasar (bola, kubus, tabung, ...) sesuai resep JSON dari Nara.

Resep: {"preset": "battery"} atau {"parts": [{"shape": "sphere", "pos": [0,0,0], "size": [1,1,1],
"rot": [0,0,0], "color": "#33ccff", "material": "matte|metal|glass|glow"}]}
Koordinat dalam kotak kira-kira -1.5..1.5 (z ke atas, kamera melihat dari -y).
"""
import bpy, math, json
from mathutils import Vector
from . import gaya, model

BENTUK = ('sphere', 'cube', 'rounded_box', 'cylinder', 'cone', 'torus', 'capsule', 'pyramid')
BAHAN = ('matte', 'metal', 'glass', 'glow', 'plastic', 'wood', 'soil', 'water', 'hole', 'leaf')

PRESET = {
    'battery': [
        {"shape": "cylinder", "pos": [0, 0, 0], "size": [0.6, 0.6, 2.0], "color": "#2b2f36", "material": "metal"},
        {"shape": "cylinder", "pos": [0, 0, 0.55], "size": [0.61, 0.61, 0.9], "color": "#f2b233", "material": "plastic"},
        {"shape": "cylinder", "pos": [0, 0, 1.08], "size": [0.22, 0.22, 0.16], "color": "#c9ccd1", "material": "metal"},
    ],
    'lightbulb': [
        {"shape": "sphere", "pos": [0, 0, 0.45], "size": [1.0, 1.0, 1.05], "color": "#ffe9a8", "material": "glass"},
        {"shape": "torus", "pos": [0, 0, 0.45], "size": [0.25, 0.25, 0.25], "rot": [90, 0, 0], "color": "#ffcf5a", "material": "glow"},
        {"shape": "cylinder", "pos": [0, 0, -0.55], "size": [0.5, 0.5, 0.6], "color": "#b8bcc4", "material": "metal"},
    ],
    'chip': [
        {"shape": "rounded_box", "pos": [0, 0, 0], "size": [1.8, 1.8, 0.25], "color": "#1d2330", "material": "plastic"},
        {"shape": "rounded_box", "pos": [0, 0, 0.14], "size": [0.9, 0.9, 0.06], "color": "#45e0ff", "material": "glow"},
    ] + [{"shape": "cube", "pos": [x, s * 1.0, 0], "size": [0.12, 0.3, 0.06], "color": "#d9b15a", "material": "metal"}
         for x in (-0.7, -0.35, 0, 0.35, 0.7) for s in (-1, 1)],
    'gear': [
        {"shape": "cylinder", "pos": [0, 0, 0], "size": [1.6, 1.6, 0.35], "rot": [90, 0, 0], "color": "#9aa4b1", "material": "metal"},
        {"shape": "cylinder", "pos": [0, 0, 0], "size": [0.5, 0.5, 0.4], "rot": [90, 0, 0], "color": "#2b2f36", "material": "metal"},
    ] + [{"shape": "cube", "pos": [0.95 * math.cos(a), 0, 0.95 * math.sin(a)], "size": [0.35, 0.33, 0.3],
          "rot": [0, -math.degrees(a), 0], "color": "#9aa4b1", "material": "metal"} for a in [i * math.pi / 5 for i in range(10)]],
    'water_drop': [
        {"shape": "sphere", "pos": [0, 0, -0.3], "size": [1.2, 1.2, 1.2], "color": "#4fc3ff", "material": "glass"},
        {"shape": "cone", "pos": [0, 0, 0.55], "size": [0.85, 0.85, 1.0], "color": "#4fc3ff", "material": "glass"},
    ],
    'atom': [
        {"shape": "sphere", "pos": [0, 0, 0], "size": [0.6, 0.6, 0.6], "color": "#ff7a59", "material": "glow"},
        {"shape": "torus", "pos": [0, 0, 0], "size": [1.4, 1.4, 1.4], "rot": [90, 0, 0], "color": "#45e0ff", "material": "glow"},
        {"shape": "torus", "pos": [0, 0, 0], "size": [1.4, 1.4, 1.4], "rot": [90, 60, 0], "color": "#45e0ff", "material": "glow"},
        {"shape": "torus", "pos": [0, 0, 0], "size": [1.4, 1.4, 1.4], "rot": [90, -60, 0], "color": "#45e0ff", "material": "glow"},
    ],
    'house': [
        {"shape": "cube", "pos": [0, 0, -0.3], "size": [1.6, 1.4, 1.2], "color": "#e8e2d4", "material": "matte"},
        {"shape": "pyramid", "pos": [0, 0, 0.65], "size": [1.9, 1.7, 0.8], "color": "#c4553d", "material": "matte"},
        {"shape": "cube", "pos": [0, -0.71, -0.55], "size": [0.35, 0.05, 0.7], "color": "#6b4a32", "material": "matte"},
        {"shape": "cube", "pos": [0.45, -0.71, -0.15], "size": [0.35, 0.05, 0.35], "color": "#ffd76a", "material": "glow"},
    ],
    'phone': [
        {"shape": "rounded_box", "pos": [0, 0, 0], "size": [1.1, 0.12, 2.2], "color": "#1b1e24", "material": "metal"},
        {"shape": "rounded_box", "pos": [0, -0.07, 0], "size": [0.98, 0.02, 2.05], "color": "#3aa7ff", "material": "glow"},
    ],
    'tree': [
        {"shape": "cylinder", "pos": [0, 0, -0.7], "size": [0.3, 0.3, 1.2], "color": "#6b4a32", "material": "matte"},
        {"shape": "sphere", "pos": [0, 0, 0.35], "size": [1.5, 1.5, 1.4], "color": "#3fae5a", "material": "matte"},
        {"shape": "sphere", "pos": [0.45, -0.1, 0.0], "size": [0.9, 0.9, 0.8], "color": "#2f9a4c", "material": "matte"},
    ],
    'rocket': [
        {"shape": "cylinder", "pos": [0, 0, 0], "size": [0.6, 0.6, 1.8], "color": "#eef1f5", "material": "metal"},
        {"shape": "cone", "pos": [0, 0, 1.2], "size": [0.6, 0.6, 0.65], "color": "#e0483e", "material": "plastic"},
        {"shape": "cube", "pos": [0.4, 0, -0.75], "size": [0.35, 0.06, 0.5], "color": "#e0483e", "material": "plastic"},
        {"shape": "cube", "pos": [-0.4, 0, -0.75], "size": [0.35, 0.06, 0.5], "color": "#e0483e", "material": "plastic"},
        {"shape": "cone", "pos": [0, 0, -1.15], "size": [0.35, 0.35, 0.4], "rot": [180, 0, 0], "color": "#ffb347", "material": "glow"},
    ],
    'cell': [
        {"shape": "sphere", "pos": [0, 0, 0], "size": [2.4, 2.4, 2.0], "color": "#7ef0c4", "material": "glass"},
        {"shape": "sphere", "pos": [0.2, 0, 0.1], "size": [0.8, 0.8, 0.8], "color": "#a35cff", "material": "glow"},
        {"shape": "capsule", "pos": [-0.6, 0, -0.4], "size": [0.5, 0.25, 0.25], "rot": [0, 30, 0], "color": "#ff9b5c", "material": "matte"},
        {"shape": "capsule", "pos": [0.5, 0.2, -0.5], "size": [0.4, 0.2, 0.2], "rot": [0, -20, 40], "color": "#ff9b5c", "material": "matte"},
    ],
    'coin': [
        {"shape": "cylinder", "pos": [0, 0, 0], "size": [1.6, 1.6, 0.18], "rot": [90, 0, 0], "color": "#e3b341", "material": "metal"},
        {"shape": "torus", "pos": [0, -0.06, 0], "size": [1.25, 1.25, 0.4], "rot": [90, 0, 0], "color": "#f5d27a", "material": "metal"},
    ],
    'magnet': [
        {"shape": "torus", "pos": [0, 0, 0.2], "size": [1.6, 1.6, 2.2], "rot": [90, 0, 0], "color": "#d8413a", "material": "plastic"},
        {"shape": "cube", "pos": [-0.62, 0, -0.75], "size": [0.38, 0.4, 0.4], "color": "#c9ccd1", "material": "metal"},
        {"shape": "cube", "pos": [0.62, 0, -0.75], "size": [0.38, 0.4, 0.4], "color": "#c9ccd1", "material": "metal"},
    ],
}
# magnet: torus terpotong separuh bawah diatur di _potong_bawah


def _bahan(kind, col, nama):
    m = _bahan_dasar(kind, col, nama)
    if kind in ('metal', 'matte', 'plastic', 'wood', 'soil', 'leaf'):
        gaya.detail(m, skala={'wood': 6.0, 'soil': 30.0}.get(kind, 18.0),
                    kuat={'metal': 0.04, 'plastic': 0.03}.get(kind, 0.1), kasar=0.12)
    return m


def _bahan_dasar(kind, col, nama):
    if kind == 'metal':
        return gaya.mat(nama, color=col, metal=0.9, rough=0.28, coat=0.2)
    if kind == 'glass':
        return gaya.xray(nama, col, alpha=0.12, rim=2.0)
    if kind == 'glow':
        return gaya.mat(nama, color=col, emit=col, emit_str=4.0)
    if kind == 'wood':
        return gaya.mat(nama, color=col, rough=0.7)
    if kind == 'soil':
        return gaya.mat(nama, color=col, rough=0.95)
    if kind == 'leaf':
        return gaya.mat(nama, color=col, rough=0.45, coat=0.3)
    if kind == 'water':
        return gaya.mat(nama, color=col, rough=0.05, coat=1.0, emit=col, emit_str=0.25)
    if kind == 'hole':
        return gaya.mat(nama, color=(0.012, 0.008, 0.005), rough=1.0)
    if kind == 'plastic':
        return gaya.mat(nama, color=col, rough=0.3, coat=0.6)
    return gaya.mat(nama, color=col, rough=0.55)


def _bentuk(shape):
    if shape == 'sphere':
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=48, ring_count=24)
    elif shape in ('cube', 'rounded_box'):
        bpy.ops.mesh.primitive_cube_add(size=1)
        bv = bpy.context.object.modifiers.new('b', 'BEVEL'); bv.limit_method = 'ANGLE'
        bv.width, bv.segments = (0.08, 4) if shape == 'rounded_box' else (0.025, 2)
    elif shape == 'cylinder':
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1, vertices=64)
        bv = bpy.context.object.modifiers.new('b', 'BEVEL'); bv.width = 0.02; bv.segments = 2; bv.limit_method = 'ANGLE'
    elif shape == 'cone':
        bpy.ops.mesh.primitive_cone_add(radius1=0.5, depth=1, vertices=64)
    elif shape == 'pyramid':
        bpy.ops.mesh.primitive_cone_add(radius1=0.7071, depth=1, vertices=4, rotation=(0, 0, math.pi / 4))
        bpy.ops.object.transform_apply(rotation=True)
    elif shape == 'torus':
        bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.08, major_segments=64, minor_segments=16)
    elif shape == 'capsule':
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=32, ring_count=16)
        o = bpy.context.object
        for v in o.data.vertices:
            v.co.x += 0.5 if v.co.x > 0 else -0.5
            v.co.x *= 0.5
    else:
        bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    if shape not in ('pyramid',):
        bpy.ops.object.shade_smooth()
        try:
            o.data.set_sharp_from_angle(angle=math.radians(40))
        except Exception:  # noqa: BLE001
            pass
    return o


def _vec(v, n=3, d=0.0):
    try:
        v = [float(x) for x in v][:n]
    except Exception:
        v = []
    return v + [d] * (n - len(v))


def build(resep, nama='benda', root_loc=(0, 0, 0), max_size=3.0, skala=None):
    """Kembalikan (root_empty, [objek bagian]). Benda diskalakan supaya muat dalam max_size
    (atau dikali skala tetap dari titik asal model, dipakai dunia one take). root['ankor'] = titik penting."""
    resep = resep or {}
    parts = resep.get('parts') if isinstance(resep, dict) else None
    preset = (resep.get('preset') or '').strip().lower() if isinstance(resep, dict) else ''
    if not parts:
        parts = PRESET.get(preset) or PRESET['chip'] if preset not in ('globe',) else []
    root = bpy.data.objects.new(nama, None); bpy.context.collection.objects.link(root)
    objs = []
    detail = model.bangun(preset) if not resep.get('parts') else None
    if detail:  # model berdetail buatan tangan (kompresor, kulkas, ...)
        for o in detail:
            o.parent = root
        objs, parts = detail, []
    if preset == 'globe' and not resep.get('parts'):
        g = globe_obj(1.4); g.parent = root; objs.append(g)
    for i, p in enumerate(parts[:24]):
        shape = p.get('shape', 'cube'); shape = shape if shape in BENTUK else 'cube'
        o = _bentuk(shape); o.name = f'{nama}_{i}'
        sx, sy, sz = [max(0.02, min(4.0, abs(x))) for x in _vec(p.get('size'), 3, 1.0)]
        o.scale = (sx, sy, sz)
        o.rotation_euler = [math.radians(a) for a in _vec(p.get('rot'), 3, 0.0)]
        o.location = [max(-3, min(3, x)) for x in _vec(p.get('pos'), 3, 0.0)]
        kind = p.get('material', 'matte'); kind = kind if kind in BAHAN else 'matte'
        o.data.materials.append(_bahan(kind, gaya.warna(p.get('color', '#45e0ff')), f'{nama}_m{i}'))
        o.parent = root
        objs.append(o)
    if preset == 'magnet' and not resep.get('parts'):
        _potong_bawah(objs[0])
    # skala supaya muat
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    if pts:
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        size = max((hi - lo).length / 1.25, 0.1)
        k = max_size / size
        c = (lo + hi) / 2
        if skala:
            k, c = float(skala), Vector((0, 0, 0))
        ank = {'_semua': [list((lo + hi) / 2), max((hi - lo).x, (hi - lo).y, (hi - lo).z), 0]}
        if detail:
            ank.update({n: [list(Vector(a[0])), a[1], a[2]] for n, a in model.ANKOR.items()})
        root['ankor'] = json.dumps({n: [list((Vector(a[0]) - c) * k + Vector(root_loc)), a[1] * k, a[2]]
                                    for n, a in ank.items()})
        for o in objs:
            o.location = (o.location - c) * k
            o.scale = o.scale * k
    root.location = root_loc
    return root, objs


def _potong_bawah(o):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -0.05], context='VERTS')
    bm.to_mesh(o.data); bm.free()


def globe_obj(radius=3.0, spin=None):
    """Bola bumi gaya ilustrasi (laut biru, daratan prosedural, atmosfer bercahaya)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=radius)
    globe = bpy.context.object; bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new('bumi'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (3.0 / radius,) * 3
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 1.0
    no.inputs['Detail'].default_value = 8; no.inputs['Roughness'].default_value = 0.62
    nt.links.new(mp.outputs[0], no.inputs['Vector'])
    ramp = n.new('ShaderNodeValToRGB'); nt.links.new(no.outputs['Fac'], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position = 0.545; e[0].color = (0.010, 0.07, 0.26, 1)
    e[1].position = 0.56; e[1].color = (0.07, 0.36, 0.27, 1)
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    r2 = n.new('ShaderNodeValToRGB'); nt.links.new(no.outputs['Fac'], r2.inputs[0])
    r2.color_ramp.elements[0].position = 0.545; r2.color_ramp.elements[0].color = (0.22, 0.22, 0.22, 1)
    r2.color_ramp.elements[1].position = 0.56; r2.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1)
    nt.links.new(r2.outputs[0], p.inputs['Roughness'])
    lw = n.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.3
    pw = n.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.5
    nt.links.new(lw.outputs['Facing'], pw.inputs[0])
    em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.2, 0.75, 1.0, 1)
    ms = n.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 1.6
    nt.links.new(pw.outputs[0], ms.inputs[0]); nt.links.new(ms.outputs[0], em.inputs['Strength'])
    add = n.new('ShaderNodeAddShader'); nt.links.new(p.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(gaya._fog_wrap(nt, add.outputs[0]), n['Material Output'].inputs['Surface'])
    globe.data.materials.append(m)
    return globe
