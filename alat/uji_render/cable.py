"""Kabel laut dengan potongan bertingkat (stepped cutaway) + serat berdenyut cahaya."""
import bpy, math
from mathutils import Vector
import lib

FIBER_COLS = [(0.05, 0.25, 0.9), (0.95, 0.45, 0.05), (0.1, 0.7, 0.2), (0.55, 0.3, 0.12),
              (0.6, 0.6, 0.65), (0.9, 0.9, 0.9), (0.85, 0.05, 0.08), (0.9, 0.8, 0.1)]

def tube(r_out, r_in, x0, x1, m, name, verts=96):
    """Tabung berongga sepanjang sumbu X dari x0 ke x1."""
    L = x1 - x0
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r_out, depth=L, location=((x0 + x1) / 2, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    o = bpy.context.object; o.name = name
    if r_in > 0:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r_in, depth=L + 0.02, location=((x0 + x1) / 2, 0, 0),
                                            rotation=(0, math.pi / 2, 0))
        c = bpy.context.object
        b = o.modifiers.new('b', 'BOOLEAN'); b.object = c; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier='b')
        bpy.data.objects.remove(c)
    bev = o.modifiers.new('bv', 'BEVEL'); bev.width = 0.006; bev.segments = 2; bev.limit_method = 'ANGLE'
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40)) if hasattr(bpy.ops.object, 'shade_smooth_by_angle') else bpy.ops.object.shade_smooth()
    o.data.materials.clear(); o.data.materials.append(m)
    return o

def pulse_mat(name, frames, speed=6.0, base=(0.3, 0.95, 1.0), axis='Z', freq=3.0, gain=5.0, floor=0.5, coord='Object'):
    """Material inti serat: denyut cahaya bergerak sepanjang +X (data 1/0)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    n.remove(n['Principled BSDF'])
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs[coord], sep.inputs[0])
    val = n.new('ShaderNodeValue'); lib._anim_value(val, 0, frames, 0.0, -speed * frames / 30)
    add = n.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(sep.outputs[axis], add.inputs[0]); nt.links.new(val.outputs[0], add.inputs[1])
    # pola bit tidak teratur: dua gelombang kotak dikalikan
    s1 = n.new('ShaderNodeMath'); s1.operation = 'MULTIPLY'; s1.inputs[1].default_value = freq
    nt.links.new(add.outputs[0], s1.inputs[0])
    fr = n.new('ShaderNodeMath'); fr.operation = 'FRACT'; nt.links.new(s1.outputs[0], fr.inputs[0])
    gt = n.new('ShaderNodeMath'); gt.operation = 'LESS_THAN'; gt.inputs[1].default_value = 0.35
    nt.links.new(fr.outputs[0], gt.inputs[0])
    s2 = n.new('ShaderNodeMath'); s2.operation = 'MULTIPLY'; s2.inputs[1].default_value = 1.13
    nt.links.new(add.outputs[0], s2.inputs[0])
    sn = n.new('ShaderNodeMath'); sn.operation = 'SINE'; nt.links.new(s2.outputs[0], sn.inputs[0])
    gt2 = n.new('ShaderNodeMath'); gt2.operation = 'GREATER_THAN'; gt2.inputs[1].default_value = -0.3
    nt.links.new(sn.outputs[0], gt2.inputs[0])
    mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    nt.links.new(gt.outputs[0], mul.inputs[0]); nt.links.new(gt2.outputs[0], mul.inputs[1])
    sc = n.new('ShaderNodeMath'); sc.operation = 'MULTIPLY_ADD'; sc.inputs[1].default_value = gain; sc.inputs[2].default_value = floor
    nt.links.new(mul.outputs[0], sc.inputs[0])
    em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*base, 1)
    nt.links.new(sc.outputs[0], em.inputs['Strength'])
    nt.links.new(em.outputs[0], n['Material Output'].inputs['Surface'])
    lib.linearize(m.node_tree)
    return m

def build(frames, x_back=-40.0):
    """Kabel berbaring di dasar laut sepanjang -X, ujung terpotong di x=0..1.6."""
    col = bpy.data.collections.new('kabel'); bpy.context.scene.collection.children.link(col)
    jacket = lib.mat('jaket', color=(0.015, 0.018, 0.025), rough=0.35, coat=0.6)
    stripe = lib.mat('garis', color=(0.9, 0.75, 0.1), rough=0.4)
    steel = lib.mat('baja', color=(0.75, 0.78, 0.82), metal=1.0, rough=0.25)
    copper = lib.mat('tembaga', color=(0.95, 0.5, 0.3), metal=1.0, rough=0.22)
    tubem = lib.mat('tabung', color=(0.7, 0.72, 0.75), metal=1.0, rough=0.15)
    gel = lib.mat('gel', color=(0.9, 0.6, 0.2), rough=0.1, transmission=0.7, coat=1.0)
    parts = []
    parts.append(tube(0.60, 0.50, x_back, 0.0, jacket, 'jaket'))
    # garis kuning di jaket
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.603, depth=-x_back, location=(x_back / 2, 0, 0), rotation=(0, math.pi / 2, 0))
    st = bpy.context.object; st.scale = (1, 1, 1)
    parts.append(st)
    # pita tipis: pakai boolean irisan sederhana -> cukup pakai plane melengkung: pakai cylinder dipotong via bisect
    bpy.context.view_layer.objects.active = st
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bisect(plane_co=(0, 0, 0.56), plane_no=(0, 0, 1), clear_inner=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    st.data.materials.append(stripe)
    # kabel baja (armor) melingkar
    n_w = 22
    for i in range(n_w):
        a = 2 * math.pi * i / n_w
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=-x_back + 0.45,
                                            location=((x_back + 0.45) / 2, 0.46 * math.cos(a), 0.46 * math.sin(a)),
                                            rotation=(0, math.pi / 2, 0))
        w = bpy.context.object; bpy.ops.object.shade_smooth(); w.data.materials.append(steel); parts.append(w)
    parts.append(tube(0.40, 0.35, x_back, 0.9, copper, 'tembaga'))
    parts.append(tube(0.35, 0.24, x_back, 1.25, gel, 'gel'))
    parts.append(tube(0.24, 0.20, x_back, 1.55, tubem, 'tabung_baja'))
    # serat optik: lapisan warna + inti bercahaya
    fibers = []
    for i, c in enumerate(FIBER_COLS):
        a = 2 * math.pi * i / len(FIBER_COLS)
        y, z = 0.115 * math.cos(a), 0.115 * math.sin(a)
        L_end = 2.2 + 0.25 * ((i * 3) % 5)
        coat = lib.mat(f'serat{i}', color=c, rough=0.3, coat=0.5)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.042, depth=L_end - x_back,
                                            location=((x_back + L_end) / 2, y, z), rotation=(0, math.pi / 2, 0))
        fo = bpy.context.object; bpy.ops.object.shade_smooth(); fo.data.materials.append(coat); parts.append(fo)
        # ujung kaca telanjang (cladding bening) + inti berdenyut
        glass = lib.mat(f'kaca{i}', color=(0.85, 1, 1), rough=0.02, transmission=1.0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.026, depth=0.45, location=(L_end + 0.22, y, z), rotation=(0, math.pi / 2, 0))
        g = bpy.context.object; bpy.ops.object.shade_smooth(); g.data.materials.append(glass); parts.append(g)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.016, depth=0.47, location=(L_end + 0.22, y, z), rotation=(0, math.pi / 2, 0))
        core = bpy.context.object; core.data.materials.append(pulse_mat(f'inti{i}', frames, speed=2.0 + 0.4 * i))
        parts.append(core); fibers.append((L_end + 0.45, y, z))
        # titik cahaya di ujung serat
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(L_end + 0.455, y, z))
        tip = bpy.context.object
        tip.data.materials.append(lib.mat(f'ujung{i}', color=(0.4, 1, 1), emit=(0.3, 0.95, 1), emit_str=14, fog=False))
        parts.append(tip)
    for o in parts:
        for c in o.users_collection: c.objects.unlink(o)
        col.objects.link(o)
    return col, fibers
