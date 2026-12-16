"""Adegan 2-6 video penuh. Pakai: python scenes.py <nama> -> /tmp/fo/<nama>.blend"""
import sys; sys.path.insert(0, '/tmp/fo')
import bpy, math, random
from mathutils import Vector
import lib, cable

def env(F, center=(0, 0, 0), floor_z=None, spread=12):
    lib.light_setup()
    if floor_z is not None:
        lib.seabed(F, z=floor_z)
    cx, cy, cz = center
    lib.god_rays(center=(cx - 3, cy + 5, cz), n=10, spread=spread, frames=F)
    lib.bubbles(((cx - 10, cx + 10), (cy - 3, cy + 6), (cz - 1, cz + 5)), count=40, frames=F)
    lib.specks(((cx - 14, cx + 14), (cy - 6, cy + 8), (cz - 2, cz + 6)), frames=F)

def cyl(r, x0, x1, m, verts=64, y=0, z=0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=x1 - x0, location=((x0 + x1) / 2, y, z),
                                        rotation=(0, math.pi / 2, 0))
    o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.clear(); o.data.materials.append(m)
    return o

def glass_mat(name, tint=(0.8, 1, 1), rough=0.03):
    return lib.mat(name, color=tint, rough=rough, transmission=1.0, fog=True)

def emit_mat(name, col, s, fog=False):
    return lib.mat(name, color=col, emit=col, emit_str=s, fog=fog)

def dof(cam, pts, fstop=2.8):
    bpy.ops.object.empty_add(location=pts[0][1]); e = bpy.context.object
    for f, l in pts:
        e.location = l; e.keyframe_insert('location', frame=f)
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_object = e

def frames(F):
    s = bpy.context.scene; s.frame_start = 0; s.frame_end = F - 1

# ---------------------------------------------------------------- S2: satu helai serat (makro)
def s2(F=240):
    lib.reset(samples=8); frames(F)
    env(F, center=(2, 0, 0), floor_z=-3.0)
    coat = lib.mat('lapisan_biru', color=(0.03, 0.18, 0.85), rough=0.3, coat=0.8)
    buf = lib.mat('buffer', color=(0.85, 0.85, 0.82), rough=0.5)
    cyl(1.0, -40, 0, coat, 96)
    cyl(0.78, -40, 2.0, buf, 96)
    clad = lib.xray('cladding', (0.3, 0.85, 1.0), alpha=0.05, rim=0.9)
    cl = cyl(0.62, -40, 9.0, clad, 96)
    core = cyl(0.14, -40, 9.02, cable.pulse_mat('inti', F, speed=3.0, axis='Z', freq=0.9, gain=4, floor=0.4, base=(0.05, 0.75, 1.0)), 32)
    # muka ujung: cincin tipis bercahaya penanda core/cladding
    bpy.ops.mesh.primitive_torus_add(major_radius=0.62, minor_radius=0.012, location=(9.0, 0, 0), rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(emit_mat('tepi', (0.4, 0.9, 1), 4))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(9.03, 0, 0)); bpy.context.object.scale = (0.25, 1, 1)
    bpy.context.object.data.materials.append(emit_mat('sinar_ujung', (0.35, 0.95, 1), 25))
    cam = lib.camera(30)
    lib.cam_path(cam, [(0, (-6, -3.2, 1.4), (-1, 0, 0), 30), (120, (3.5, -2.8, 1.0), (5, 0, 0), 32),
                       (F - 1, (13.5, -2.6, 0.8), (8.6, 0, 0), 34)])
    dof(cam, [(0, (-1, 0, 0)), (120, (4.5, 0, 0)), (F - 1, (9, 0, 0))], 3.5)

# ---------------------------------------------------------------- S3: pemantulan internal total
def zigzag(x0, x1, amp, n):
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        pts.append(Vector((x, 0, amp if i % 2 == 0 else -amp)))
    return pts

def beam_curve(pts, r, m, F0, F1):
    cu = bpy.data.curves.new('beam', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    o = bpy.data.objects.new('beam', cu); bpy.context.collection.objects.link(o); o.data.materials.append(m)
    cu.bevel_factor_end = 0.0; cu.keyframe_insert('bevel_factor_end', frame=F0)
    cu.bevel_factor_end = 1.0; cu.keyframe_insert('bevel_factor_end', frame=F1)
    lib.linearize(cu)
    return o

def path_pos(pts, u):
    seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    L = sum(seg); d = u * L
    for i, s in enumerate(seg):
        if d <= s: return pts[i].lerp(pts[i + 1], d / s)
        d -= s
    return pts[-1]

def s3(F=270):
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 2, 0), floor_z=-4.5)
    X0, X1 = -14, 14
    clad = cyl(1.3, X0, X1, lib.xray('clad', (0.35, 0.75, 1.0), alpha=0.03, rim=0.6), 96)
    core = cyl(0.62, X0, X1, lib.xray('core', (0.2, 0.85, 1.0), alpha=0.07, rim=1.1), 96)
    # sumber laser di kiri
    las = lib.mat('laser_body', color=(0.08, 0.09, 0.12), metal=0.8, rough=0.3)
    cyl(0.9, X0 - 3, X0 - 0.4, las, 48)
    cyl(0.35, X0 - 0.4, X0 + 0.0, lib.mat('lensa', color=(0.9, 0.3, 0.3), metal=1, rough=0.1), 32)
    pts = [Vector((X0 + 0.05, 0, 0))] + zigzag(X0 + 2.0, X1, 0.56, 11)
    pts[1] = Vector((X0 + 1.6, 0, 0.56))
    beam_m = emit_mat('beam', (0.05, 0.75, 1.0), 3)
    beam_curve(pts, 0.07, beam_m, 15, F - 20)
    # kepala sinar + kilatan di titik pantul
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13); head = bpy.context.object
    head.data.materials.append(emit_mat('kepala', (0.2, 0.85, 1), 5))
    for f in range(15, F - 19, 2):
        u = (f - 15) / (F - 35); head.location = path_pos(pts, u); head.keyframe_insert('location', frame=f)
    head.scale = (0, 0, 0); head.keyframe_insert('scale', frame=14); head.scale = (1, 1, 1); head.keyframe_insert('scale', frame=15)
    seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]; L = sum(seg); acc = 0
    for i in range(1, len(pts) - 1):
        acc += seg[i - 1]; fh = 15 + acc / L * (F - 35)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.25, minor_radius=0.02, location=pts[i],
                                         rotation=(0, 0, 0))
        ring = bpy.context.object; ring.data.materials.append(emit_mat(f'kilat{i}', (0.2, 0.85, 1), 6))
        ring.scale = (0.01, 0.01, 0.01); ring.keyframe_insert('scale', frame=int(fh))
        ring.scale = (1.4, 1.4, 1.4); ring.keyframe_insert('scale', frame=int(fh) + 6)
        ring.scale = (0.01, 0.01, 0.01); ring.keyframe_insert('scale', frame=int(fh) + 14)
    cam = lib.camera(30)
    keys = []
    for f in [0, 60, 130, 200, F - 1]:
        u = max(0, (f - 15) / (F - 35)); p = path_pos(pts, min(1, u))
        keys.append((f, (p.x - 1.2, -4.6, 1.1), (p.x + 0.5, 0, 0), 30))
    keys[0] = (0, (X0 - 2.5, -5.0, 1.6), (X0 + 0.5, 0, 0), 28)
    keys[-1] = (F - 1, (X1 - 1, -8.0, 1.8), (X1 - 4, 0, 0), 30)
    lib.cam_path(cam, keys)
    dof(cam, [(k[0], (k[2][0], 0, 0)) for k in keys], 4.0)

# ---------------------------------------------------------------- S4: nyala = 1, mati = 0
BITS = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1]

def s4(F=210):
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 2, 0), floor_z=-4.5)
    cyl(0.85, -30, 30, lib.xray('core4', (0.2, 0.85, 1.0), alpha=0.05, rim=0.8), 96)
    on_m = emit_mat('bit1', (0.05, 0.75, 1.0), 5)
    off_m = lib.mat('bit0', color=(0.02, 0.06, 0.1), rough=0.3, transmission=0.0, coat=0.5)
    fnt = bpy.data.fonts.load('/tmp/fo/fonts/N.ttf')
    dig_on = emit_mat('angka1', (0.3, 0.9, 1), 4); dig_off = emit_mat('angka0', (0.25, 0.35, 0.45), 1.5)
    step = 1.6; speed = 1.9  # unit per detik
    root = bpy.data.objects.new('kereta', None); bpy.context.collection.objects.link(root)
    for i, b in enumerate(BITS):
        x = -6 - i * step + 14
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0)); blk = bpy.context.object
        blk.scale = (0.55, 0.5, 0.5)
        bv = blk.modifiers.new('b', 'BEVEL'); bv.width = 0.12; bv.segments = 3
        bpy.ops.object.shade_smooth()
        blk.data.materials.append(on_m if b else off_m)
        if not b: blk.scale = (0.5, 0.42, 0.42)
        blk.parent = root
        cu = bpy.data.curves.new(f'd{i}', 'FONT'); cu.body = str(b); cu.font = fnt; cu.size = 1.1
        cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.06; cu.bevel_depth = 0.01
        t = bpy.data.objects.new(f'd{i}', cu); bpy.context.collection.objects.link(t)
        t.location = (x, 0, 1.75); t.rotation_euler = (math.radians(90), 0, 0)
        t.data.materials.append(dig_on if b else dig_off); t.parent = root
    root.keyframe_insert('location', frame=0); root.location.x += speed * F / 30; root.keyframe_insert('location', frame=F - 1)
    lib.linearize(root)
    cam = lib.camera(32)
    lib.cam_path(cam, [(0, (2.5, -7.5, 1.6), (-0.5, 0, 0.5), 30), (F - 1, (-1.5, -6.0, 0.7), (1.5, 0, 0.6), 34)])
    dof(cam, [(0, (0, 0, 0.5)), (F - 1, (0.5, 0, 0.5))], 4.0)

# ---------------------------------------------------------------- S5: repeater (penguat)
def s5(F=240):
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 2, 0), floor_z=-0.72)
    jacket = lib.mat('jaket', color=(0.015, 0.018, 0.025), rough=0.35, coat=0.6)
    stripe = lib.mat('garis', color=(0.9, 0.75, 0.1), rough=0.4)
    cyl(0.6, -40, 40, jacket, 96)
    # pod repeater
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1)
    pod = bpy.context.object; pod.scale = (3.2, 1.25, 1.25); pod.location = (0, 0, 0.15); bpy.ops.object.shade_smooth()
    pod.data.materials.append(lib.mat('pod', color=(0.75, 0.78, 0.82), metal=1.0, rough=0.2))
    for i, x in enumerate([-1.6, 0, 1.6]):
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0 if x == 0 else 0.92, minor_radius=0.05, location=(x, 0, 0.15),
                                         rotation=(0, math.pi / 2, 0), major_segments=96)
        r = bpy.context.object; r.scale = (1, 1.25 * (1 if x == 0 else 0.92) / (1.0 if x == 0 else 0.92), 1.25 * 1)
        r.scale = (1.25, 1.25, 1) if x == 0 else (1.13, 1.13, 1)
        m = emit_mat(f'cincin{i}', (0.05, 0.75, 1.0), 1.0)
        n = m.node_tree.nodes; em = [k for k in n if k.type == 'BSDF_PRINCIPLED'][0]
        for f in range(0, F, 30):
            em.inputs['Emission Strength'].default_value = 1.0; em.inputs['Emission Strength'].keyframe_insert('default_value', frame=f + (i * 5))
            em.inputs['Emission Strength'].default_value = 6.0; em.inputs['Emission Strength'].keyframe_insert('default_value', frame=f + 6 + (i * 5))
            em.inputs['Emission Strength'].default_value = 1.0; em.inputs['Emission Strength'].keyframe_insert('default_value', frame=f + 20 + (i * 5))
        r.data.materials.append(m)
    # jalur cahaya di atas kabel: redup sebelum pod, terang sesudah
    dim = cable.pulse_mat('redup', F, speed=4, axis='Z', freq=1.2, gain=1.2, floor=0.05, base=(0.25, 0.6, 0.8))
    bright = cable.pulse_mat('terang', F, speed=4, axis='Z', freq=1.2, gain=6, floor=0.5, base=(0.05, 0.75, 1.0))
    cyl(0.07, -40, -2.6, dim, 16, z=0.6)
    cyl(0.07, 2.6, 40, bright, 16, z=0.6)
    cam = lib.camera(28)
    lib.cam_path(cam, [(0, (-9, -5.5, 2.6), (-3, 0, 0.2), 26), (130, (-1.5, -5.2, 1.8), (0.5, 0, 0.3), 28),
                       (F - 1, (8.5, -4.2, 1.5), (4.5, 0, 0.4), 28)])
    dof(cam, [(0, (-2, 0, 0)), (130, (0, 0, 0)), (F - 1, (4.5, 0, 0.4))], 4.0)

# ---------------------------------------------------------------- S6: sampai di layar kamu
def s6(F=270):
    lib.reset(samples=8); frames(F)
    env(F, center=(0, 2, 1), floor_z=-3.0)
    jacket = lib.mat('jaket', color=(0.015, 0.018, 0.025), rough=0.35, coat=0.6)
    # kabel melengkung naik dari dasar ke HP
    cu = bpy.data.curves.new('kabel', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER'); pts = [(-20, 6, -2.6), (-6, 3, -2.6), (-1.0, 0.3, -1.3), (0, 0, -0.2)]
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.bevel_depth = 0.12; cu.bevel_resolution = 6
    k = bpy.data.objects.new('kabel', cu); bpy.context.collection.objects.link(k); k.data.materials.append(jacket)
    # garis cahaya di kabel (pakai koordinat UV kurva -> X sepanjang kurva)
    cu2 = cu.copy(); cu2.bevel_depth = 0.135
    glow = cable.pulse_mat('aliran', F, speed=0.6, axis='X', freq=6, gain=5, floor=0.2, coord='UV', base=(0.05, 0.75, 1.0))
    m2 = glow
    k2 = bpy.data.objects.new('aliran', cu2); bpy.context.collection.objects.link(k2)
    # cuma tampilkan garis sempit: gunakan transparan + emisi
    nt = m2.node_tree; n = nt.nodes
    em = [x for x in n if x.type == 'EMISSION'][0]
    tr = n.new('ShaderNodeBsdfTransparent'); mix = n.new('ShaderNodeMixShader')
    tc = [x for x in n if x.type == 'TEX_COORD'][0]
    sep2 = n.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'], sep2.inputs[0])
    band = n.new('ShaderNodeMath'); band.operation = 'COMPARE'; band.inputs[1].default_value = 0.25; band.inputs[2].default_value = 0.06
    nt.links.new(sep2.outputs['Y'], band.inputs[0])
    nt.links.new(band.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], n['Material Output'].inputs['Surface'])
    k2.data.materials.append(m2)
    # HP
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.4)); ph = bpy.context.object
    ph.scale = (1.5, 0.16, 3.1)
    bv = ph.modifiers.new('b', 'BEVEL'); bv.width = 0.25; bv.segments = 8; bv.affect = 'EDGES'
    bpy.ops.object.shade_smooth()
    ph.data.materials.append(lib.mat('hp', color=(0.04, 0.05, 0.07), metal=0.6, rough=0.25, coat=1.0))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.085, 1.4), rotation=(math.radians(90), 0, 0))
    scr = bpy.context.object; scr.scale = (1.36, 2.92, 1)
    sm = bpy.data.materials.new('layar'); sm.use_nodes = True; nt = sm.node_tree; n = nt.nodes
    n.remove(n['Principled BSDF'])
    tc = n.new('ShaderNodeTexCoord'); g = n.new('ShaderNodeTexGradient'); g.gradient_type = 'LINEAR'
    mp = n.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(90))
    nt.links.new(tc.outputs['UV'], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0])
    rp = n.new('ShaderNodeValToRGB'); nt.links.new(g.outputs[1], rp.inputs[0])
    rp.color_ramp.elements[0].color = (0.05, 0.35, 0.75, 1); rp.color_ramp.elements[1].color = (0.25, 0.9, 1.0, 1)
    em = n.new('ShaderNodeEmission'); nt.links.new(rp.outputs[0], em.inputs['Color'])
    st = em.inputs['Strength']
    st.default_value = 0.0; st.keyframe_insert('default_value', frame=150)
    st.default_value = 1.6; st.keyframe_insert('default_value', frame=165)
    nt.links.new(em.outputs[0], n['Material Output'].inputs['Surface'])
    scr.data.materials.append(sm)
    # ikon play
    import bmesh
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(-0.22, -0.1, 1.68), (-0.22, -0.1, 1.12), (0.28, -0.1, 1.4)]]
    bm.faces.new(v); me = bpy.data.meshes.new('play'); bm.to_mesh(me); bm.free()
    pl = bpy.data.objects.new('play', me); bpy.context.collection.objects.link(pl)
    pm = emit_mat('play', (1, 1, 1), 6); pl.data.materials.append(pm)
    pl.scale = (0.01, 0.01, 0.01); pl.keyframe_insert('scale', frame=160)
    pl.scale = (1.15, 1.15, 1.15); pl.keyframe_insert('scale', frame=170); pl.scale = (1, 1, 1); pl.keyframe_insert('scale', frame=176)
    for o in (ph, scr, pl):
        pass
    # HP melayang pelan
    grp = bpy.data.objects.new('hpgrp', None); bpy.context.collection.objects.link(grp)
    for o in (ph, scr, pl): o.parent = grp
    grp.rotation_euler = (0, 0, math.radians(-12)); grp.keyframe_insert('rotation_euler', frame=0)
    grp.rotation_euler = (0, 0, math.radians(8)); grp.keyframe_insert('rotation_euler', frame=F - 1)
    cam = lib.camera(30)
    lib.cam_path(cam, [(0, (-10, -6, -1.4), (-4, 2, -2.2), 26), (120, (-3.0, -7.0, 0.2), (-0.5, 0, 0.0), 30),
                       (F - 1, (0.4, -7.6, 1.5), (0, 0, 1.2), 40)])
    dof(cam, [(0, (-4, 1.5, -2.2)), (120, (0, 0, 0.8)), (F - 1, (0, 0, 1.4))], 3.2)

if __name__ == '__main__':
    name = sys.argv[-1]
    globals()[name]()
    bpy.ops.wm.save_as_mainfile(filepath=f'/tmp/fo/{name}.blend')
    print('saved', name)
