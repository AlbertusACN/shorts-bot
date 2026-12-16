"""Adegan tambahan v2 (90 detik): g1 bumi dililit kabel, a1 lapisan kabel, w1 warna cahaya (WDM), n1 jangkar kapal.
Pakai: python scenes2.py <nama> -> /tmp/fo/<nama>.blend"""
import sys; sys.path.insert(0, '/tmp/fo')
import bpy, math, random, bmesh
from mathutils import Vector
import lib, cable
from scenes import env, cyl, emit_mat, dof, frames

FPS = 30
def T(sec): return int(round(sec * FPS))

def keys(sock, pts, interp='LINEAR'):
    """Keyframe nilai socket node: pts = [(frame, value), ...]."""
    for f, v in pts:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)

def set_interp(idblock, interp='LINEAR', path_contains=None):
    ad = idblock.animation_data
    if not ad or not ad.action: return
    for fc in lib._fcurves(ad.action):
        if path_contains and path_contains not in fc.data_path: continue
        for k in fc.keyframe_points: k.interpolation = interp

def principled(mname):
    return [n for n in bpy.data.materials[mname].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]

def pulse_node(m):
    return [n for n in m.node_tree.nodes if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD'][0]

def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object; o.name = name
    return o

def poly_curve(name, pts, r, m, cyclic=False):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (p[0], p[1], p[2], 1)
    sp.use_cyclic_u = cyclic
    cu.bevel_depth = r; cu.bevel_resolution = 3; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    return o

def grow(cu, f0, f1):
    cu.bevel_factor_end = 0.0; cu.keyframe_insert('bevel_factor_end', frame=f0)
    cu.bevel_factor_end = 1.0; cu.keyframe_insert('bevel_factor_end', frame=f1)
    lib.linearize(cu)

# ---------------------------------------------------------------- G: bumi dililit kabel 37x
def g1(F=300):
    lib.FOG_DENS = 0.02
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 3, 0), floor_z=None, spread=14)
    lib.bubbles(((-6, 6), (-9, -4), (-4, 4)), count=18, frames=F, seed=21)
    rot = bpy.data.objects.new('rot', None); bpy.context.collection.objects.link(rot)
    rot.rotation_euler = (math.radians(23.4), 0, 0)
    spin = bpy.data.objects.new('spin', None); bpy.context.collection.objects.link(spin); spin.parent = rot
    spin.rotation_euler = (0, 0, 0); spin.keyframe_insert('rotation_euler', frame=0)
    spin.rotation_euler = (0, 0, math.radians(45)); spin.keyframe_insert('rotation_euler', frame=F - 1)
    lib.linearize(spin)
    # bola bumi (gaya ilustrasi: laut biru + daratan prosedural + atmosfer)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=3.0)
    globe = bpy.context.object; bpy.ops.object.shade_smooth(); globe.parent = spin
    m = bpy.data.materials.new('bumi'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord')
    no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 1.0
    no.inputs['Detail'].default_value = 8; no.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], no.inputs['Vector'])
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
    nt.links.new(lib._fog_wrap(nt, add.outputs[0]), n['Material Output'].inputs['Surface'])
    globe.data.materials.append(m)
    # 37 lilitan kabel bercahaya, makin lama makin cepat
    lm = emit_mat('lilitan', (0.08, 0.8, 1.0), 3.0)
    random.seed(5)
    R = 3.03
    for k in range(37):
        a = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
        u = a.cross(Vector((0.3, 0.5, 0.8)).normalized()).normalized(); v = a.cross(u)
        ph = random.uniform(0, 2 * math.pi)
        pts = [tuple(R * (math.cos(ph + 2 * math.pi * i / 128) * u + math.sin(ph + 2 * math.pi * i / 128) * v)) for i in range(129)]
        o = poly_curve(f'lilit{k}', pts, 0.014, lm); o.parent = spin
        s = 20 + 210 * (k / 36) ** 0.75; d = 40 - 28 * (k / 36)
        grow(o.data, int(s), int(s + d))
    cam = lib.camera(30)
    lib.cam_path(cam, [(0, (0.0, -6.4, 1.1), (0, 0, 0.5), 30), (150, (0.8, -10.5, 1.8), (0, 0, 0.2), 31),
                       (F - 1, (0.0, -15.5, 2.4), (0, 0, 0.0), 32)])
    dof(cam, [(0, (0, -3.0, 0.6)), (150, (0, -2.8, 0.3)), (F - 1, (0, -2.6, 0.2))], 5.6)

# ---------------------------------------------------------------- A: lapisan kabel menyala satu per satu
def a1(F=330):
    lib.reset(samples=8); frames(F)
    lib.light_setup()
    lib.seabed(F, z=-0.72)
    col, fibers = cable.build(F)
    lib.god_rays(center=(-4, 4, 0), n=10, spread=12, frames=F)
    lib.bubbles(((-8, 6), (-3, 5), (-0.5, 4)), count=35, frames=F)
    lib.specks(((-10, 8), (-5, 6), (-0.6, 5)), frames=F)
    # BAJA menyala di 2,3 dtk
    sp = principled('baja'); sp.inputs['Emission Color'].default_value = (0.55, 0.9, 1.0, 1)
    keys(sp.inputs['Emission Strength'], [(0, 0.0), (T(2.25), 0.0), (T(2.45), 3.0), (T(3.4), 0.8), (T(4.4), 0.0)])
    # TEMBAGA menyala + percikan listrik 4,8 - 8,2 dtk
    cp = principled('tembaga'); cp.inputs['Emission Color'].default_value = (1.0, 0.42, 0.12, 1)
    keys(cp.inputs['Emission Strength'], [(0, 0.0), (T(4.75), 0.0), (T(4.95), 1.5), (T(8.2), 0.8), (T(9.0), 0.0)])
    for mn in ('baja', 'tembaga'): lib.linearize(bpy.data.materials[mn].node_tree)
    bpy.data.objects['tembaga'].visible_glossy = False  # cahaya oranye tidak memantul ke kawat baja
    arc_m = emit_mat('busur', (0.55, 0.85, 1.0), 14)
    random.seed(9)
    arc_flicks = []
    for j in range(14):
        a0 = random.uniform(0, 2 * math.pi); x0 = random.uniform(0.5, 0.85)
        pts = []
        for s in range(9):
            r = 0.405 + 0.045 * s + random.uniform(-0.02, 0.02)
            aa = a0 + random.uniform(-0.2, 0.2)
            pts.append((x0 + random.uniform(-0.05, 0.05), r * math.cos(aa), r * math.sin(aa)))
        o = poly_curve(f'busur{j}', pts, 0.006, arc_m)
        o.hide_render = True; o.keyframe_insert('hide_render', frame=0)
        f = T(4.8); state = False
        while f < T(8.2):
            new = random.random() < 0.45
            if new != state:
                o.hide_render = not new; o.keyframe_insert('hide_render', frame=f); state = new
                if new: arc_flicks.append(f)
            f += random.choice([1, 2, 2, 3])
        o.hide_render = True; o.keyframe_insert('hide_render', frame=T(8.2))
    # SERAT KACA menyala di 9,9 dtk
    for i in range(len(cable.FIBER_COLS)):
        up = principled(f'ujung{i}')
        keys(up.inputs['Emission Strength'], [(0, 14.0), (T(9.85), 14.0), (T(10.05), 40.0), (T(11.0), 24.0)])
        lib.linearize(bpy.data.materials[f'ujung{i}'].node_tree)
        pn = pulse_node(bpy.data.materials[f'inti{i}'])
        keys(pn.inputs[1], [(0, 5.0), (T(9.85), 5.0), (T(10.1), 11.0)])
        lib.linearize(bpy.data.materials[f'inti{i}'].node_tree)
    cam = lib.camera(28)
    lib.cam_path(cam, [(0, (-4.2, -3.9, 1.9), (-0.6, 0, 0), 28), (75, (-1.0, -2.7, 1.05), (0.25, 0, 0.1), 30),
                       (165, (0.3, -2.4, 0.95), (0.75, 0, 0.1), 32), (250, (1.6, -2.2, 0.8), (1.6, 0, 0.05), 32),
                       (F - 1, (4.6, -1.6, 0.6), (2.5, 0, 0.0), 32)])
    dof(cam, [(0, (-0.6, 0, 0)), (75, (0.25, 0, 0.1)), (165, (0.75, 0, 0.1)), (250, (1.6, 0, 0.05)), (F - 1, (2.6, 0, 0))], 4.0)
    with open('/tmp/fo/a1_arcs.txt', 'w') as fh: fh.write(','.join(map(str, sorted(arc_flicks))))

# ---------------------------------------------------------------- W: puluhan warna cahaya (WDM) + prisma
W_COLS = [(0.05, 0.75, 1.0), (1.0, 0.06, 0.04), (1.0, 0.42, 0.02), (1.0, 0.85, 0.03), (0.08, 1.0, 0.15), (0.12, 0.2, 1.0), (0.65, 0.08, 1.0)]
W_SPEC = [1, 2, 3, 4, 0, 5, 6]   # urutan spektrum (merah -> ungu)

def w1(F=300):
    lib.reset(samples=8); frames(F)
    env(F, center=(3, 2, 0), floor_z=-4.5)
    cyl(0.85, -30, 4.0, lib.xray('core_w', (0.2, 0.85, 1.0), alpha=0.05, rim=0.8), 96)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.85, minor_radius=0.012, location=(4.0, 0, 0), rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(emit_mat('tepi_w', (0.3, 0.85, 1), 3))
    for k, c in enumerate(W_COLS):
        if k == 0: y, z = 0.0, 0.0
        else:
            a = math.radians(60 * (k - 1) + 30); y, z = 0.42 * math.cos(a), 0.42 * math.sin(a)
        m = cable.pulse_mat(f'w{k}', F, speed=3.0 + 0.3 * k, axis='Z', freq=1.1 + 0.17 * k, gain=3.5, floor=0.35, base=c)
        o = cyl(0.06, -30, 4.0, m, 16, y, z)
        if k > 0:
            fa = T(2.2 + 0.37 * (k - 1))
            o.scale = (0.001, 0.001, 1); o.keyframe_insert('scale', frame=fa - 1)
            o.scale = (1, 1, 1); o.keyframe_insert('scale', frame=fa + 5)
    # prisma
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.95, depth=1.4, location=(6.0, 0, 0))
    pr = bpy.context.object; pr.rotation_mode = 'ZXY'; pr.rotation_euler = (math.radians(90), 0, math.radians(90))
    bv = pr.modifiers.new('b', 'BEVEL'); bv.width = 0.04; bv.segments = 3
    pr.data.materials.append(lib.xray('prisma', (0.75, 0.9, 1.0), alpha=0.12, rim=1.2))
    # sinar masuk (putih) + titik terang di dalam prisma
    o = poly_curve('masuk', [(4.05, 0, 0), (5.45, 0, 0)], 0.07, emit_mat('putih', (0.85, 0.95, 1.0), 4))
    grow(o.data, T(7.4), T(7.6))
    # kipas warna keluar
    for idx, k in enumerate(W_SPEC):
        th = 0.30 - 0.10 * idx
        L = 11.0
        o = poly_curve(f'kipas{k}', [(6.5, 0, 0), (6.5 + L * math.cos(th), 0, L * math.sin(th))], 0.055,
                       emit_mat(f'kipas_m{k}', W_COLS[k], 3.5))
        grow(o.data, T(7.6), T(7.6) + 20)
    cam = lib.camera(32)
    lib.cam_path(cam, [(0, (-1.2, -4.4, 0.9), (0.2, 0, 0), 32), (120, (0.6, -5.2, 1.0), (1.2, 0, 0), 32),
                       (210, (3.4, -6.4, 1.2), (4.2, 0, 0.2), 30), (F - 1, (8.0, -10.8, 2.0), (8.5, 0, 0.4), 30)])
    dof(cam, [(0, (0.2, 0, 0)), (120, (1.2, 0, 0)), (210, (4.4, 0, 0)), (F - 1, (7.5, 0, 0.3))], 5.0)

# ---------------------------------------------------------------- N: musuh terbesar = jangkar kapal
def anchor_model(m):
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.11, depth=2.9, location=(0, 0, 1.65)); parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(0, 0, 0.2)); parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.95, minor_radius=0.09, location=(0, 0, 1.0), rotation=(math.pi / 2, 0, 0),
                                     major_segments=64, minor_segments=12)
    t = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bisect(plane_co=(0, 0, 0.75), plane_no=(0, 0, 1), clear_outer=True)
    bpy.ops.object.mode_set(mode='OBJECT'); parts.append(t)
    for s in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.34, radius2=0.0, depth=0.8, location=(s * 0.93, 0, 0.98),
                                        rotation=(0, s * 0.35, math.radians(45)))
        c = bpy.context.object; c.scale = (1, 0.35, 1); parts.append(c)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.22, minor_radius=0.05, location=(0, 0, 3.3), rotation=(math.pi / 2, 0, 0))
    parts.append(bpy.context.object)
    a = join(parts, 'jangkar'); bpy.ops.object.shade_smooth()
    a.data.materials.clear(); a.data.materials.append(m)
    links = []
    for j in range(50):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.16, minor_radius=0.04, location=(0, 0, 3.58 + 0.27 * j),
                                         rotation=(math.pi / 2, 0, (math.pi / 2) * (j % 2)), major_segments=16, minor_segments=8)
        links.append(bpy.context.object)
    ch = join(links, 'rantai'); bpy.ops.object.shade_smooth()
    ch.data.materials.clear(); ch.data.materials.append(m)
    return a, ch

def shark_model(m):
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0); b = bpy.context.object
    b.scale = (2.4, 0.42, 0.5); parts.append(b)
    def fin(loc, rot, sc, r1=0.6, depth=0.9):
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=r1, radius2=0.0, depth=depth, location=loc, rotation=rot)
        f = bpy.context.object; f.scale = sc; parts.append(f)
    fin((0.25, 0, 0.62), (0, -0.45, 0), (0.8, 0.12, 1))            # sirip punggung
    fin((-2.55, 0, 0.42), (0, -0.75, 0), (0.6, 0.1, 1.1))           # ekor atas
    fin((-2.5, 0, -0.32), (0, -2.3, 0), (0.5, 0.1, 0.8))            # ekor bawah
    fin((0.7, 0.38, -0.35), (0.9, 0.4, 0), (0.6, 0.1, 0.8), 0.45, 0.8)   # sirip dada
    fin((0.7, -0.38, -0.35), (-0.9, 0.4, 0), (0.6, 0.1, 0.8), 0.45, 0.8)
    s = join(parts, 'hiu'); bpy.ops.object.shade_smooth()
    s.data.materials.clear(); s.data.materials.append(m)
    return s

def n1(F=300):
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 2, 2), floor_z=-0.72)
    jacket = lib.mat('jaket', color=(0.015, 0.018, 0.025), rough=0.35, coat=0.6)
    cyl(0.6, -40, 40, jacket, 96)
    HIT = (1.2, -0.62, 0.05); FH = T(7.4)
    left = cable.pulse_mat('kiri', F, speed=4, axis='Z', freq=1.2, gain=6, floor=0.5, base=(0.05, 0.75, 1.0))
    right = cable.pulse_mat('kanan', F, speed=4, axis='Z', freq=1.2, gain=6, floor=0.5, base=(0.05, 0.75, 1.0))
    cyl(0.07, -40, HIT[0], left, 16, z=0.6)
    cyl(0.07, HIT[0], 40, right, 16, z=0.6)
    pn = pulse_node(right)
    for f, g, fl in [(0, 6, 0.5), (FH, 6, 0.5), (FH + 2, 0, 0), (FH + 4, 6, 0.5), (FH + 7, 0, 0), (FH + 10, 2.5, 0.2), (FH + 14, 0, 0)]:
        pn.inputs[1].default_value = g; pn.inputs[1].keyframe_insert('default_value', frame=f)
        pn.inputs[2].default_value = fl; pn.inputs[2].keyframe_insert('default_value', frame=f)
    set_interp(right.node_tree, 'CONSTANT')
    # jangkar + rantai
    metal = lib.mat('besi', color=(0.10, 0.10, 0.11), metal=0.85, rough=0.45)
    anc, chain = anchor_model(metal)
    rig = bpy.data.objects.new('rig_jangkar', None); bpy.context.collection.objects.link(rig)
    anc.parent = rig; chain.parent = rig
    LAND = T(3.5)
    kf = [(0, (1.2, -3.2, 8.5), (0.12, -0.08, 0.3)), (LAND, (1.2, -3.2, -0.62), (0.05, 0.0, 0.3)),
          (LAND + 3, (1.2, -3.2, -0.50), (0.08, 0.0, 0.3)), (LAND + 7, (1.2, -3.2, -0.60), (0.12, 0.0, 0.3)),
          (LAND + 15, (1.2, -3.1, -0.60), (0.35, 0.0, 0.3)), (FH, (1.2, -0.95, -0.55), (0.55, 0.0, 0.3)),
          (FH + 8, (1.2, -0.55, -0.25), (0.75, 0.0, 0.3)), (F - 1, (1.2, -0.35, -0.2), (0.8, 0.0, 0.3))]
    for f, loc, r in kf:
        rig.location = loc; rig.rotation_euler = r
        rig.keyframe_insert('location', frame=f); rig.keyframe_insert('rotation_euler', frame=f)
    for fc in lib._fcurves(rig.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            if i == 0: k.interpolation = 'QUAD'; k.easing = 'EASE_IN'
            elif int(k.co[0]) in (FH, FH + 8): k.interpolation = 'LINEAR'
            else: k.interpolation = 'BEZIER'
    # debu pasir saat jangkar mendarat
    dm = bpy.data.materials.new('debu'); dm.use_nodes = True; nt = dm.node_tree; n = nt.nodes
    p = n['Principled BSDF']; p.inputs['Base Color'].default_value = (0.25, 0.33, 0.37, 1); p.inputs['Roughness'].default_value = 0.9
    tr = n.new('ShaderNodeBsdfTransparent')
    lw = n.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], inv.inputs[1])
    pw = n.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.0; nt.links.new(inv.outputs[0], pw.inputs[0])
    no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 3.0; no.inputs['Detail'].default_value = 4
    m1 = n.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; nt.links.new(pw.outputs[0], m1.inputs[0]); nt.links.new(no.outputs['Fac'], m1.inputs[1])
    amp = n.new('ShaderNodeValue')
    keys(amp.outputs[0], [(0, 0.0), (LAND - 1, 0.0), (LAND + 1, 0.6), (LAND + 60, 0.0)])
    m2 = n.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(amp.outputs[0], m2.inputs[1])
    mix = n.new('ShaderNodeMixShader'); nt.links.new(m2.outputs[0], mix.inputs[0])
    # kabut hanya pada bagian debu yang terlihat (kalau dibungkus seluruhnya, bola transparan tampak seperti kubah keruh)
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(lib._fog_wrap(nt, p.outputs[0]), mix.inputs[2])
    nt.links.new(mix.outputs[0], n['Material Output'].inputs['Surface'])
    lib.linearize(dm.node_tree)
    random.seed(4)
    for j in range(16):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=random.uniform(0.35, 0.7),
                                             location=(1.2 + random.uniform(-0.9, 0.9), -3.2 + random.uniform(-0.9, 0.9), -0.55))
        d = bpy.context.object; bpy.ops.object.shade_smooth(); d.data.materials.append(dm); d.visible_shadow = False
        d.scale = (0.3, 0.3, 0.3); d.keyframe_insert('scale', frame=LAND)
        d.scale = (1.7, 1.7, 1.2); d.keyframe_insert('scale', frame=LAND + 45)
        d.keyframe_insert('location', frame=LAND); d.location.z += 0.5; d.keyframe_insert('location', frame=LAND + 60)
        for f, h in [(0, True), (LAND - 1, False), (LAND + 61, True)]:
            d.hide_render = h; d.keyframe_insert('hide_render', frame=f)
    # percikan listrik saat jangkar mengenai kabel
    sm = emit_mat('percik', (0.5, 0.9, 1.0), 25)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=HIT); fl = bpy.context.object; fl.data.materials.append(sm)
    for f, s in [(0, 0.001), (FH - 1, 0.001), (FH + 1, 1.4), (FH + 4, 0.6), (FH + 6, 1.1), (FH + 12, 0.001)]:
        fl.scale = (s, s, s); fl.keyframe_insert('scale', frame=f)
    bpy.ops.object.light_add(type='POINT', location=(HIT[0], HIT[1] - 0.3, HIT[2] + 0.2)); lt = bpy.context.object
    lt.data.color = (0.5, 0.85, 1.0)
    for f, e in [(0, 0), (FH - 1, 0), (FH + 1, 700), (FH + 4, 200), (FH + 6, 500), (FH + 14, 0)]:
        lt.data.energy = e; lt.data.keyframe_insert('energy', frame=f)
    for j in range(16):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, location=HIT); sp = bpy.context.object; sp.data.materials.append(sm)
        dvec = Vector((random.uniform(-1, 1), random.uniform(-1, -0.2), random.uniform(0.1, 1))).normalized() * random.uniform(0.8, 1.8)
        sp.scale = (0.001,) * 3; sp.keyframe_insert('scale', frame=FH - 1)
        sp.scale = (1, 1, 1); sp.keyframe_insert('scale', frame=FH + 1); sp.keyframe_insert('location', frame=FH + 1)
        sp.location = Vector(HIT) + dvec; sp.keyframe_insert('location', frame=FH + 12)
        sp.scale = (0.001,) * 3; sp.keyframe_insert('scale', frame=FH + 13)
    # hiu lewat di kejauhan ("bukan hiu...")
    sh = shark_model(lib.mat('hiu_m', color=(0.03, 0.05, 0.07), rough=0.6))
    sh.location = (-20, 9, 4.8); sh.keyframe_insert('location', frame=T(1.0))
    sh.location = (20, 9, 4.2); sh.keyframe_insert('location', frame=T(5.0))
    lib.linearize(sh)
    sh.rotation_euler = (0, 0, 0); sh.keyframe_insert('rotation_euler', frame=0)
    for fc in lib._fcurves(sh.animation_data.action):
        if fc.data_path == 'rotation_euler' and fc.array_index == 2:
            nm = fc.modifiers.new('NOISE'); nm.scale = 8; nm.strength = 0.25
    cam = lib.camera(26)
    lib.cam_path(cam, [(0, (-1.2, -12.0, 1.4), (1.2, -3.2, 4.0), 26), (80, (-1.0, -11.2, 1.5), (1.2, -3.2, 1.5), 27),
                       (110, (-0.6, -10.5, 1.5), (1.2, -3.0, 0.0), 28), (200, (5.0, -7.2, 2.0), (1.2, -1.4, 0.0), 30),
                       (F - 1, (4.4, -5.0, 1.4), (1.2, -0.6, 0.1), 32)])
    dof(cam, [(0, (1.2, -3.2, 5.0)), (80, (1.2, -3.2, 1.5)), (110, (1.2, -3.0, -0.3)), (200, (1.2, -1.4, 0.0)), (F - 1, (1.2, -0.6, 0.1))], 4.0)
    # 16 bola debu bertumpuk = >16 lapisan transparan; batas bawaan bikin gumpalan hitam
    bpy.context.scene.cycles.transparent_max_bounces = 64

if __name__ == '__main__':
    name = sys.argv[-1]
    globals()[name]()
    bpy.ops.wm.save_as_mainfile(filepath=f'/tmp/fo/{name}.blend')
    print('saved', name)
