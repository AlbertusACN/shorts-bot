"""'Kotak lego' adegan 3D. Setiap fungsi membangun satu adegan F frame dari parameter p.

p['_beats'] = daftar detik ketukan (mis. saat kata label diucapkan) yang diisi perencana.
Semua template memakai gaya yang sama: latar biru gelap berkabut, sinar cahaya, partikel.
"""
import bpy, math, random, json
from mathutils import Vector
from . import gaya as g, benda

SAMPLES = 8


def _beats(p, n, F, a=0.15, b=0.7):
    bt = [x for x in (p.get('_beats') or []) if x is not None]
    dur = F / g.FPS
    out = []
    for i in range(n):
        if i < len(bt) and bt[i] is not None:
            out.append(g.T(max(0.2, min(dur - 0.6, bt[i]))))
        else:
            out.append(g.T(dur * (a + (b - a) * (i / max(1, n - 1) if n > 1 else 0))))
    return out


def _mulai(F, p, center=(0, 0, 0), floor_z=None, spread=12):
    g.reset(samples=SAMPLES); g.frames(F)
    g.env(F, center=center, floor_z=floor_z, spread=spread, laut=p.get('_tema', 'laut') == 'laut')


def _col(p, key='color', d='#45e0ff'):
    return g.warna(p.get(key) or d)


# ------------------------------------------------------------------ 1. hero: satu benda diputar perlahan
def hero(F, p):
    _mulai(F, p)
    root, objs = benda.build(p.get('object'), 'hero', max_size=3.2)
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box] or [-1.2]
    if (p.get('_tema') or 'studio') == 'laut':
        g.seabed(F, z=min(zs) - 0.6)
    else:
        g.lantai(min(zs) - 0.01)  # benda berdiri di lantai mengilap
    root.rotation_euler = (0, 0, math.radians(-25)); root.keyframe_insert('rotation_euler', frame=0)
    root.rotation_euler = (0, 0, math.radians(-25 + p.get('spin_deg', 50))); root.keyframe_insert('rotation_euler', frame=F - 1)
    g.linearize(root)
    cam = g.camera(30)
    labels = [str(x) for x in (p.get('labels') or [])][:4]
    bt = _beats(p, max(1, len(labels)), F)
    if p.get('explode'):
        f0 = bt[0] if labels else g.T(F / g.FPS * 0.35)
        for o in objs:
            d = Vector(o.location)
            if d.length < 0.05:
                continue
            o.keyframe_insert('location', frame=f0)
            o.location = d * 1.7; o.keyframe_insert('location', frame=f0 + 18)
    top = max(zs) if zs else 1.3
    for i, t in enumerate(labels):  # label bertumpuk di atas benda (selalu masuk bingkai)
        lb = g.teks3d(t, (0, -0.3, top + 0.55 + 0.55 * (len(labels) - 1 - i)), size=0.34, cam=cam, name=f'lb{i}')
        g.muncul(lb, bt[i])
    xs = [(o.matrix_world @ Vector(c)).x for o in objs for c in o.bound_box] or [0]
    ys = [(o.matrix_world @ Vector(c)).y for o in objs for c in o.bound_box] or [0]
    hz, lw = max(zs) - min(zs), max(max(xs) - min(xs), max(ys) - min(ys))
    jarak = max(hz / 0.62, lw / 0.58, 3.2) + 0.5  # benda mengisi bingkai (detail terlihat)
    tz = (max(zs) + min(zs)) / 2 + (0.25 if labels else 0)
    g.sinema(cam, F, (0, 0, tz), max(hz, 1.0), p.get('_shot', 'push'), p.get('_ang', 30), jarak=jarak)


# ------------------------------------------------------------------ 2. globe: bumi + titik + busur koneksi
def _latlon(lat, lon, r):
    la, lo = math.radians(lat), math.radians(lon)
    return Vector((r * math.cos(la) * math.sin(lo), -r * math.cos(la) * math.cos(lo), r * math.sin(la)))


def globe(F, p):
    g.FOG_DENS = 0.02
    _mulai(F, p, center=(0, 3, 0), spread=14)
    pts = [x for x in (p.get('points') or []) if isinstance(x, (list, tuple)) and len(x) >= 2][:8]
    if not pts:
        random.seed(3); pts = [[random.uniform(-40, 55), random.uniform(-120, 140)] for _ in range(6)]
    # putar bumi supaya rata-rata titik menghadap kamera
    mlon = sum(float(x[1]) for x in pts) / len(pts)
    mlat = sum(float(x[0]) for x in pts) / len(pts)
    spin = bpy.data.objects.new('spin', None); bpy.context.collection.objects.link(spin)
    tilt = bpy.data.objects.new('tilt', None); bpy.context.collection.objects.link(tilt)
    spin.parent = tilt
    tilt.rotation_euler = (math.radians(-mlat * 0.6), 0, 0)
    spin.rotation_euler = (0, 0, math.radians(-mlon + 25)); spin.keyframe_insert('rotation_euler', frame=0)
    spin.rotation_euler = (0, 0, math.radians(-mlon - 20)); spin.keyframe_insert('rotation_euler', frame=F - 1)
    g.linearize(spin)
    R = 3.0
    gl = benda.globe_obj(R); gl.parent = spin
    col = _col(p)
    dot_m = g.emit_mat('titik', col, 6)
    arc_m = g.emit_mat('busur', col, 4)
    P = [_latlon(float(a), float(b), R) for a, b, *_ in pts]
    labels = [str(x[2]) for x in pts if len(x) > 2 and x[2]]
    conns = p.get('connections') or [[i, i + 1] for i in range(len(P) - 1)]
    bt = _beats(p, max(1, len(conns)), F, 0.12, 0.75)
    for i, v in enumerate(P):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, location=v); d = bpy.context.object
        d.data.materials.append(dot_m); d.parent = spin
        g.muncul(d, max(0, bt[0] - 12 + i * 2), 8)
    for k, c in enumerate(conns[:10]):
        try:
            a, b = P[int(c[0])], P[int(c[1])]
        except Exception:
            continue
        ang = a.angle(b) if a.length and b.length else 0
        h = 0.25 + 0.6 * ang / math.pi
        arc = []
        for j in range(49):
            u = j / 48
            v = a.lerp(b, u).normalized() * (R * (1 + h * math.sin(math.pi * u)))
            if a.angle(b) > 3.0:  # hampir berseberangan
                v = (a.slerp(b, u) if hasattr(a, 'slerp') else a.lerp(b, u)).normalized() * R * (1 + h * math.sin(math.pi * u))
            arc.append(tuple(v))
        o = g.poly_curve(f'arc{k}', arc, 0.025, arc_m); o.parent = spin
        g.grow(o.data, bt[min(k, len(bt) - 1)], bt[min(k, len(bt) - 1)] + 20)
    cam = g.camera(30)
    for i, t in enumerate(labels[:4]):
        lb = g.teks3d(t, (-1.6 + 3.2 * (i % 2), -3.4, 3.6 - 0.8 * (i // 2)), size=0.34, cam=cam, name=f'gl{i}')
        g.muncul(lb, bt[min(i, len(bt) - 1)])
    g.cam_path(cam, [(0, (0.0, -9.5, 1.2), (0, 0, 0.3), 30), (F - 1, (0.6, -12.5, 1.8), (0, 0, 0.1), 31)])
    g.dof(cam, [(0, (0, -2.8, 0.4)), (F - 1, (0, -2.8, 0.2))], 5.6)


# ------------------------------------------------------------------ 3. layers: lapisan menyala satu per satu
def layers(F, p):
    _mulai(F, p, center=(0, 2, 0), floor_z=-3.0)
    ly = [x for x in (p.get('layers') or []) if isinstance(x, dict)][:6] or [
        {"name": "core", "color": "#45e0ff"}, {"name": "shell", "color": "#8a7dff"}, {"name": "outer", "color": "#2b2f36"}]
    shape = p.get('shape', 'cylinder')
    n = len(ly)
    bt = _beats(p, n, F)
    cam = g.camera(30)
    for i, L in enumerate(ly):  # i=0 paling dalam
        col = g.warna(L.get('color') or '#45e0ff')
        m = g.mat(f'ly{i}', color=col, rough=0.35, coat=0.5, emit=col, emit_str=0.0)
        if shape == 'slab':
            th = 0.45
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -1.2 + i * (th + 0.04)))
            o = bpy.context.object; o.scale = (3.2, 3.2, th)
            bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.04; bv.segments = 3
            # lapisan naik terpisah saat disebut
            z0 = o.location.z; o.keyframe_insert('location', frame=bt[i] - 1)
            o.location.z = z0 + 0.25 * i + 0.1; o.keyframe_insert('location', frame=bt[i] + 12)
            lab_loc = (2.3, -1.7, -1.0 + i * 0.75 + 0.25 * i)
        elif shape == 'sphere':
            r = 0.6 + i * (2.0 / max(1, n - 1) if n > 1 else 1)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=96, ring_count=48)
            o = bpy.context.object
            import bmesh
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -0.01 and v.co.y < -0.01], context='VERTS')
            bm.to_mesh(o.data); bm.free()
            sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.12
            lab_loc = (-0.5 - r * 0.7, -2.2, 2.6 - i * 0.7)
        else:  # cylinder: potongan bertingkat seperti kabel
            r = 0.35 + i * 0.42
            x1 = 4.5 - i * 1.4
            bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=r, depth=x1 + 30, location=((x1 - 30) / 2, 0, 0),
                                                rotation=(0, math.pi / 2, 0))
            o = bpy.context.object
            lab_loc = (x1 - 0.5, -1.2, r + 0.55 + (0.35 if i % 2 else 0))
        bpy.ops.object.shade_smooth()
        o.data.materials.append(m)
        g.nyalakan(m, bt[i], 0.0, 0.45)
        if L.get('name'):
            lb = g.teks3d(str(L['name']), lab_loc, size=0.34, col=tuple(min(1, c * 1.3 + 0.25) for c in col), cam=cam, name=f'll{i}')
            g.muncul(lb, bt[i])
    if shape == 'slab':
        g.cam_path(cam, [(0, (5.5, -8.5, 3.5), (0, 0, 0.2), 30), (F - 1, (3.0, -7.5, 2.2), (0.4, 0, 0.6), 32)])
    elif shape == 'sphere':
        g.cam_path(cam, [(0, (-5.0, -9.5, 3.0), (0, 0, 0.3), 30), (F - 1, (-3.6, -7.6, 2.0), (0, 0, 0.3), 32)])
    else:
        g.cam_path(cam, [(0, (6.5, -6.5, 2.6), (1.5, 0, 0.3), 28), (F - 1, (4.5, -5.6, 1.8), (1.0, 0, 0.3), 30)])
    g.dof(cam, [(0, (1.0, 0, 0.3)), (F - 1, (0.8, 0, 0.3))], 5.6)


# ------------------------------------------------------------------ 4. flow: aliran cahaya/partikel di jalur
def _jalur(kind, n=80):
    pts = []
    for i in range(n + 1):
        u = i / n; x = -7 + 14 * u
        if kind == 'zigzag':
            z = 0.9 * (1 - abs((u * 6) % 2 - 1) * 2)
        elif kind == 'wave':
            z = 0.8 * math.sin(u * math.pi * 3)
        elif kind == 'spiral':
            a = u * math.pi * 6; x = -6 + 12 * u
            pts.append((x, 1.0 * math.sin(a), 1.0 * math.cos(a))); continue
        elif kind == 'loop':
            a = u * math.pi * 2
            pts.append((3.2 * math.cos(a), 1.2 * math.sin(a), 1.8 * math.sin(a) * 0.6)); continue
        else:
            z = 0.0
        pts.append((x, 0.0, z))
    return pts


def flow(F, p):
    _mulai(F, p, center=(0, 2, 0), floor_z=-2.6)
    col = _col(p)
    path = _jalur(p.get('path', 'straight'))
    tube_m = g.xray('pipa', tuple(min(1, c * 0.8 + 0.2) for c in col), alpha=0.06, rim=1.0)
    g.poly_curve('pipa', path, 0.32, tube_m, cyclic=p.get('path') == 'loop')
    core = g.emit_mat('inti', col, 2.0)
    g.poly_curve('inti', path, 0.06, core, cyclic=p.get('path') == 'loop')
    # partikel bergerak lewat Follow Path
    cu = bpy.data.curves.new('jalur', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); sp.points.add(len(path) - 1)
    for i, q in enumerate(path): sp.points[i].co = (*q, 1)
    sp.use_cyclic_u = p.get('path') == 'loop'
    jal = bpy.data.objects.new('jalur', cu); bpy.context.collection.objects.link(jal)
    jal.hide_render = True
    cu.use_path = True; cu.path_duration = 100
    speed = max(0.3, min(3.0, float(p.get('speed', 1.0) or 1.0)))
    orb_m = g.emit_mat('orb', col, 9)
    nparts = 14
    shape = p.get('particle', 'sphere')
    for k in range(nparts):
        if shape == 'cube':
            bpy.ops.mesh.primitive_cube_add(size=0.18)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, segments=16, ring_count=8)
        o = bpy.context.object; o.data.materials.append(orb_m); o.visible_shadow = False
        c = o.constraints.new('FOLLOW_PATH'); c.target = jal; c.use_fixed_location = True
        off = k / nparts
        c.offset_factor = off; c.keyframe_insert('offset_factor', frame=0)
        c.offset_factor = off + speed * F / g.FPS * 0.06; c.keyframe_insert('offset_factor', frame=F - 1)
        if not sp.use_cyclic_u:
            fc = None
        o.location = (0, random.uniform(-0.12, 0.12), random.uniform(-0.12, 0.12))
    for ob in bpy.data.objects:
        if ob.animation_data and ob.animation_data.action:
            for fcv in g._fcurves(ob.animation_data.action):
                if 'offset_factor' in fcv.data_path:
                    for kp in fcv.keyframe_points: kp.interpolation = 'LINEAR'
                    fcv.modifiers.new('CYCLES')
    cam = g.camera(28)
    ends = [p.get('from_object'), p.get('to_object')]
    for j, e in enumerate(ends):
        if e:
            root, _ = benda.build(e, f'ujung{j}', root_loc=(path[0] if j == 0 else path[-1]), max_size=1.8)
            root.location.z += 1.3
    bt = _beats(p, 2, F)
    for j, key in enumerate(('label_start', 'label_end')):
        if p.get(key):
            q = path[0] if j == 0 else path[-1]
            lb = g.teks3d(str(p[key]), (q[0] * 0.8, -1.2, 2.6), size=0.38, cam=cam, name=key)
            g.muncul(lb, bt[j])
    if p.get('label'):
        lb = g.teks3d(str(p['label']), (0, -1.4, 2.4), size=0.42, cam=cam, name='lbl')
        g.muncul(lb, bt[0])
    g.cam_path(cam, [(0, (-5.0, -8.0, 2.0), (-2.5, 0, 0.3), 28), (F - 1, (4.0, -9.0, 2.4), (1.5, 0, 0.3), 28)])
    g.dof(cam, [(0, (-2.5, 0, 0)), (F - 1, (1.5, 0, 0))], 5.0)


# ------------------------------------------------------------------ 5. compare: batang/benda dibandingkan
def compare(F, p):
    _mulai(F, p, center=(0, 2, 0), floor_z=-1.6)
    items = [x for x in (p.get('items') or []) if isinstance(x, dict)][:4] or [
        {"label": "A", "value": 1, "color": "#45e0ff"}, {"label": "B", "value": 3, "color": "#ffb347"}]
    vals = [max(1e-9, abs(float(x.get('value') or 1))) for x in items]
    vmax = max(vals)
    logk = vmax / min(vals) > 30
    def h(v):
        if logk:
            return 0.25 + 3.2 * (math.log10(v) - math.log10(min(vals))) / max(1e-6, math.log10(vmax) - math.log10(min(vals)))
        return 0.15 + 3.4 * v / vmax
    n = len(items)
    bt = _beats(p, n, F)
    cam = g.camera(30)
    gap = 1.9
    shape = p.get('shape', 'bar')
    for i, it in enumerate(items):
        x = (i - (n - 1) / 2) * gap
        col = g.warna(it.get('color') or ['#45e0ff', '#ffb347', '#8a7dff', '#7ef0c4'][i % 4])
        m = g.mat(f'c{i}', color=col, rough=0.3, coat=0.6, emit=col, emit_str=0.6)
        H = h(vals[i])
        if shape == 'sphere':
            r = 0.25 + 0.75 * (vals[i] / vmax) ** (1 / 3)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, 0, -1.4 + r), segments=48, ring_count=24)
            o = bpy.context.object; bpy.ops.object.shade_smooth(); top = -1.4 + 2 * r
            o.data.materials.append(m); g.muncul(o, bt[i], 14)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, -1.4))
            o = bpy.context.object
            bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.05; bv.segments = 3
            o.data.materials.append(m)
            # tumbuh dari bawah: geser origin ke dasar
            for v in o.data.vertices: v.co.z += 0.5
            o.scale = (1.0, 1.0, 0.001); o.keyframe_insert('scale', frame=bt[i] - 1)
            o.scale = (1.0, 1.0, H); o.keyframe_insert('scale', frame=bt[i] + 18)
            top = -1.4 + H
        g.nyalakan(m, bt[i], 0.0, 0.6)
        tv = it.get('value_text') or ''
        if tv:
            lv = g.teks3d(str(tv), (x, -0.4, top + 0.5), size=0.42, cam=cam, name=f'v{i}')
            g.muncul(lv, bt[i] + 14)
        if it.get('label'):
            lb = g.teks3d(str(it['label']), (x, -1.1, -1.15), size=0.3, cam=cam, name=f'k{i}')
            g.muncul(lb, bt[i])
    g.sinema(cam, F, (0, 0, 0.4), 3.4, p.get('_shot', 'push') if p.get('_shot') != 'orbit_low' else 'push', p.get('_ang', 15) * 0.5)


# ------------------------------------------------------------------ 6. counter: angka besar menghitung naik
def counter(F, p):
    _mulai(F, p, center=(0, 2, 0), floor_z=-2.8)
    col = _col(p)
    cam = g.camera(30)
    cu = bpy.data.curves.new('angka', 'FONT'); cu.font = g.font(); cu.size = 1.25
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.12; cu.bevel_depth = 0.02
    cu.body = '0'
    o = bpy.data.objects.new('angka', cu); bpy.context.collection.objects.link(o)
    o.location = (0, 0, 1.0); o.rotation_euler = (math.radians(90), 0, 0)
    m = g.mat('angka_m', color=col, emit=col, emit_str=3.5, coat=0.5, fog=False); o.data.materials.append(m)
    bt = _beats(p, 1, F, 0.55)
    f1 = bt[0]
    f0 = max(0, min(g.T(0.3), f1 - g.T(1.0)))
    bpy.context.scene['penghitung'] = json.dumps({
        'obj': 'angka', 'value': float(p.get('value') or 100), 'prefix': str(p.get('prefix') or ''),
        'suffix': str(p.get('suffix') or ''), 'decimals': int(p.get('decimals') or 0), 'f0': f0, 'f1': f1})
    # cincin denyut saat angka berhenti
    ring_m = g.emit_mat('cincin', col, 5)
    for k in range(3):
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.02, location=(0, 0.3, 1.0), rotation=(math.radians(90), 0, 0))
        r = bpy.context.object; r.data.materials.append(ring_m)
        fk = f1 + k * 5
        r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=fk - 1)
        r.scale = (1.2,) * 3; r.keyframe_insert('scale', frame=fk)
        r.scale = (4.5,) * 3; r.keyframe_insert('scale', frame=fk + 25)
        r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=fk + 26)
    if p.get('label'):
        lb = g.teks3d(str(p['label']), (0, 0, 0.0), size=0.4, cam=None, name='lbl')
        g.muncul(lb, max(1, f0))
    sub = p.get('object')
    if sub:
        root, _ = benda.build(sub, 'ikon', root_loc=(0, 1.5, 2.6), max_size=1.4)
        root.rotation_euler = (0, 0, 0); root.keyframe_insert('rotation_euler', frame=0)
        root.rotation_euler = (0, 0, math.radians(120)); root.keyframe_insert('rotation_euler', frame=F - 1)
    g.cam_path(cam, [(0, (-1.2, -9.0, 0.4), (0, 0, 0.7), 32), (F - 1, (0.8, -7.4, 0.2), (0, 0, 0.7), 34)])
    g.handheld(cam)
    g.dof(cam, [(0, (0, 0, 0.7)), (F - 1, (0, 0, 0.7))], 4.0)


# ------------------------------------------------------------------ 7. steps: proses langkah demi langkah
def steps(F, p):
    _mulai(F, p, center=(0, 2, 0), floor_z=-1.8)
    st = [x for x in (p.get('steps') or []) if isinstance(x, dict)][:5] or [{"label": "1"}, {"label": "2"}, {"label": "3"}]
    n = len(st)
    col = _col(p)
    bt = _beats(p, n, F, 0.08, 0.8)
    gap = 3.4
    xs = [(i - (n - 1) / 2) * gap for i in range(n)]
    cam = g.camera(28)
    line_pts = [(xs[0] + (xs[-1] - xs[0]) * u / 60, 0, -0.9 + 0.25 * math.sin(u / 60 * math.pi * (n - 1))) for u in range(61)]
    lm = g.emit_mat('garis', col, 2.5)
    ln = g.poly_curve('garis', line_pts, 0.03, lm)
    g.grow(ln.data, bt[0], bt[-1])
    for i, s in enumerate(st):
        c = g.warna(s.get('color') or '#45e0ff')
        if s.get('object'):
            root, _ = benda.build(s['object'], f'st{i}', root_loc=(xs[i], 0, 0.2), max_size=1.7)
            g.muncul(root, bt[i], 12, skala=(1, 1, 1))
        bpy.ops.mesh.primitive_cylinder_add(radius=0.85, depth=0.16, location=(xs[i], 0, -0.95), vertices=64)
        pl = bpy.context.object; bpy.ops.object.shade_smooth()
        m = g.mat(f'pl{i}', color=c, rough=0.3, coat=0.6, emit=c, emit_str=0.0)
        pl.data.materials.append(m); g.nyalakan(m, bt[i], 0.0, 2.5)
        if not s.get('object'):
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.45, subdivisions=3, location=(xs[i], 0, 0.0))
            ic = bpy.context.object; bpy.ops.object.shade_smooth()
            ic.data.materials.append(g.xray(f'ic{i}', c, alpha=0.1, rim=2.5)); g.muncul(ic, bt[i])
        if s.get('label'):
            lb = g.teks3d(str(s['label']), (xs[i], -1.0, 1.55 + (0.35 if i % 2 else 0)), size=0.36, cam=cam, name=f'sl{i}')
            g.muncul(lb, bt[i])
    # bola cahaya berjalan dari langkah ke langkah
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(xs[0], -0.2, -0.75))
    orb = bpy.context.object; orb.data.materials.append(g.emit_mat('orb', col, 12)); orb.visible_shadow = False
    for i in range(n):
        orb.location = (xs[i], -0.2, -0.75); orb.keyframe_insert('location', frame=bt[i])
        if i + 1 < n:
            orb.keyframe_insert('location', frame=max(bt[i] + 1, bt[i + 1] - 10))
    keys = []
    for i in range(n):
        keys.append((max(0, bt[i] - 8) if i else 0, (xs[i] * 0.6, -10.5, 1.8), (xs[i] * 0.6, 0, 0.0), 28))
    keys.append((F - 1, (xs[-1] * 0.6, -10.0, 1.9), (xs[-1] * 0.5, 0, 0.0), 28))
    ks, last = [], -1
    for k in keys:
        if k[0] > last:
            ks.append(k); last = k[0]
    g.cam_path(cam, ks)


# ------------------------------------------------------------------ 8. swarm: dunia mikro, banyak benda kecil
def swarm(F, p):
    _mulai(F, p, center=(0, 4, 0), spread=10)
    col = _col(p)
    random.seed(7)
    count = int(max(20, min(220, p.get('count') or 120)))
    shape = p.get('shape', 'sphere')
    m = g.mat('kecil', color=col, rough=0.3, coat=0.6, emit=col, emit_str=0.8)
    m2 = g.xray('kecil2', col, alpha=0.1, rim=2.0)
    base = []
    if shape == 'cube':
        bpy.ops.mesh.primitive_cube_add(size=0.4)
    elif shape == 'capsule':
        o = benda._bentuk('capsule'); o.scale = (0.5, 0.22, 0.22); bpy.ops.object.transform_apply(scale=True)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, segments=24, ring_count=12)
    proto = bpy.context.object; bpy.ops.object.shade_smooth(); proto.data.materials.append(m)
    proto.location = (0, 40, 0)
    for k in range(count):
        o = proto.copy(); bpy.context.collection.objects.link(o)
        if k % 4 == 0:
            o.data = proto.data.copy(); o.data.materials[0] = m2
        o.location = (random.uniform(-5, 5), random.uniform(-3, 12), random.uniform(-4, 5))
        s = random.uniform(0.6, 1.5); o.scale = (s, s, s)
        o.rotation_euler = (random.uniform(0, 6), random.uniform(0, 6), random.uniform(0, 6))
        o.keyframe_insert('location', frame=0); o.keyframe_insert('rotation_euler', frame=0)
        o.location.z += random.uniform(-0.6, 0.6); o.location.x += random.uniform(-0.6, 0.6)
        o.rotation_euler[2] += random.uniform(-1.5, 1.5)
        o.keyframe_insert('location', frame=F - 1); o.keyframe_insert('rotation_euler', frame=F - 1)
        g.linearize(o)
    big = p.get('object')
    if big:
        root, _ = benda.build(big, 'pusat', root_loc=(0, 1.0, 0.4), max_size=2.4)
        root.rotation_euler = (0, 0, 0); root.keyframe_insert('rotation_euler', frame=0)
        root.rotation_euler = (0, 0, math.radians(70)); root.keyframe_insert('rotation_euler', frame=F - 1)
    cam = g.camera(26)
    if p.get('label'):
        lb = g.teks3d(str(p['label']), (0, -2.2, 2.2), size=0.4, cam=cam, name='lbl')
        g.muncul(lb, _beats(p, 1, F, 0.3)[0])
    g.cam_path(cam, [(0, (0.0, -12.0, 0.8), (0, 2, 0.4), 26), (F - 1, (0.3, -5.5, 0.6), (0, 4, 0.4), 30)])
    g.dof(cam, [(0, (0, -1, 0.4)), (F - 1, (0, 1.0, 0.4))], 3.2)


TEMPLATES = {'hero': hero, 'globe': globe, 'layers': layers, 'flow': flow, 'compare': compare,
             'counter': counter, 'steps': steps, 'swarm': swarm}


# ------------------------------------------------------------------ 9. diorama: sepetak dunia yang "naik level"
# p['_dunia'] = benda yang SUDAH ada dari tahap sebelumnya; p['add'] = benda baru tahap ini;
# p['problem'] = masalah yang muncul (efek merah); p['_beats'] = detik munculnya tiap benda baru.
TANAH = {'grass': ('#4c9a4a', '#6b4a32'), 'soil': ('#7a5636', '#5a3c25'), 'sand': ('#d8c08a', '#a68a5b'),
         'concrete': ('#9aa0a6', '#6e7379'), 'water': ('#2d7fb8', '#1d4f73')}


def _tanah(kind, half):
    top, side = TANAH.get(kind, TANAH['grass'])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.5))
    o = bpy.context.object; o.scale = (half * 2, half * 2, 1.0)
    bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.06; bv.segments = 3
    m_side = g.mat('tanah_sisi', color=g.warna(side), rough=0.95)
    m_top = g.mat('tanah_atas', color=g.warna(top), rough=0.8)
    o.data.materials.append(m_side); o.data.materials.append(m_top)
    for poly in o.data.polygons:
        poly.material_index = 1 if poly.normal.z > 0.5 else 0
    return o


def _taruh(spec, i, half, nama):
    pos = benda._vec(spec.get('pos'), 2, 0.0)
    x = max(-half + 0.3, min(half - 0.3, pos[0])); y = max(-half + 0.3, min(half - 0.3, pos[1]))
    size = max(0.3, min(half * 1.6, float(spec.get('size') or 1.5)))
    root, objs = benda.build(spec.get('object') or spec, nama, root_loc=(0, 0, 0), max_size=size)
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box] or [0]
    flat = spec.get('flat') or (spec.get('object') or {}).get('flat')
    root.location = (x, y, (0.012 if flat else 0.0) - min(zs))
    root.rotation_euler = (0, 0, math.radians(float(spec.get('turn') or 0)))
    tinggi = max(zs) - min(zs)
    return root, Vector((x, y, tinggi))


def _efek_masalah(F, prob, target, f0, cam):
    kind = (prob.get('kind') or 'warning').lower()
    red = (1.0, 0.12, 0.08)
    bpy.ops.object.light_add(type='POINT', location=(target.x, target.y - 0.5, target.z + 1.4))
    L = bpy.context.object; L.data.color = red; L.data.shadow_soft_size = 0.6
    for f in range(f0, F, 12):
        L.data.energy = 30; L.data.keyframe_insert('energy', frame=f)
        L.data.energy = 900; L.data.keyframe_insert('energy', frame=f + 6)
    L.data.energy = 0; L.data.keyframe_insert('energy', frame=max(0, f0 - 1))
    # cincin merah berdenyut di tanah
    rm = g.emit_mat('cincin_merah', red, 6)
    for k in range(2):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.025, location=(target.x, target.y, 0.03))
        r = bpy.context.object; r.data.materials.append(rm)
        for f in range(f0 + k * 10, F, 20):
            r.scale = (0.3,) * 3; r.keyframe_insert('scale', frame=f)
            r.scale = (1.6,) * 3; r.keyframe_insert('scale', frame=f + 19)
        r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=max(0, f0 - 1))
    # tanda seru melayang
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.42, depth=0.06, location=(target.x, target.y - 0.3, target.z + 1.1),
                                    rotation=(math.radians(90), 0, 0))
    tri = bpy.context.object; tri.data.materials.append(g.emit_mat('segitiga', (1.0, 0.25, 0.05), 5))
    c = tri.constraints.new('DAMPED_TRACK'); c.target = cam; c.track_axis = 'TRACK_Z'
    g.muncul(tri, f0, 8)
    ex = g.teks3d('!', (target.x, target.y - 0.36, target.z + 1.06), size=0.5, col=(1, 1, 1), strength=4, cam=cam, name='seru')
    g.muncul(ex, f0, 8)
    random.seed(13)
    if kind in ('flies', 'pests', 'smell', 'gas', 'smoke'):
        dark = kind in ('flies', 'pests')
        m = g.mat('partikel_masalah', color=(0.02, 0.02, 0.02) if dark else (0.45, 0.75, 0.25),
                  emit=None if dark else (0.4, 0.8, 0.2), emit_str=0.0 if dark else 1.2,
                  alpha=1.0 if dark else 0.5)
        for k in range(18 if dark else 14):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.08 if dark else random.uniform(0.12, 0.25), segments=12, ring_count=6)
            o = bpy.context.object; o.data.materials.append(m); o.visible_shadow = False
            base = Vector((target.x + random.uniform(-0.8, 0.8), target.y + random.uniform(-0.8, 0.8), random.uniform(0.3, 1.0) + target.z * 0.6))
            o.location = base; o.scale = (0.001,) * 3; o.keyframe_insert('scale', frame=max(0, f0 - 1))
            o.scale = (1, 1, 1); o.keyframe_insert('scale', frame=f0 + 6)
            o.keyframe_insert('location', frame=f0)
            if dark:
                o.location = base + Vector((0, 0, 0.2)); o.keyframe_insert('location', frame=F - 1)
                for fc in g._fcurves(o.animation_data.action):
                    if fc.data_path == 'location':
                        nm = fc.modifiers.new('NOISE'); nm.scale = 6; nm.strength = 1.2; nm.phase = random.uniform(0, 99)
            else:
                o.location = base + Vector((random.uniform(-0.3, 0.3), 0, 2.2)); o.keyframe_insert('location', frame=F - 1)
                o.scale = (2.2,) * 3; o.keyframe_insert('scale', frame=F - 1)
    elif kind in ('flood', 'water', 'rain'):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.0))
        w = bpy.context.object; w.scale = (5.9, 5.9, 1)
        w.data.materials.append(g.mat('banjir', color=(0.1, 0.35, 0.6), rough=0.05, coat=1, emit=(0.1, 0.4, 0.7), emit_str=0.3))
        w.location.z = -0.05; w.keyframe_insert('location', frame=f0)
        w.location.z = 0.35; w.keyframe_insert('location', frame=min(F - 1, f0 + 50))
    elif kind in ('heat', 'fire', 'hot'):
        L2 = bpy.context.object
        bpy.ops.object.light_add(type='POINT', location=(target.x, target.y, 0.6))
        h = bpy.context.object; h.data.color = (1, 0.45, 0.1); h.data.energy = 0; h.data.keyframe_insert('energy', frame=f0)
        h.data.energy = 1500; h.data.keyframe_insert('energy', frame=f0 + 15)


def _efek_positif(F, ef, target, f0, cam):
    kind = (ef.get('kind') or 'sparkle').lower()
    random.seed(21)
    if kind in ('bacteria', 'microbes', 'worms', 'roots'):
        col = g.warna(ef.get('color') or '#ff9b5c')
        m = g.mat('mikro', color=col, rough=0.3, coat=0.5, emit=col, emit_str=1.5)
        for k in range(40):
            o = benda._bentuk('capsule'); o.data.materials.append(m); o.visible_shadow = False
            s0 = random.uniform(0.08, 0.16); o.scale = (s0, s0 * 0.45, s0 * 0.45)
            base = Vector((target.x + random.uniform(-0.9, 0.9), target.y + random.uniform(-0.9, 0.9), random.uniform(0.1, 0.9)))
            o.location = base; o.rotation_euler = (random.uniform(0, 6), random.uniform(0, 6), random.uniform(0, 6))
            g.muncul(o, f0 + k // 4, 8, skala=tuple(o.scale))
            o.keyframe_insert('rotation_euler', frame=f0)
            o.rotation_euler[2] += random.uniform(-3, 3); o.keyframe_insert('rotation_euler', frame=F - 1)
            o.keyframe_insert('location', frame=f0)
            o.location = base + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.3)))
            o.keyframe_insert('location', frame=F - 1)
    elif kind in ('heat', 'warm', 'sun', 'energy', 'power'):
        c = (1, 0.55, 0.15) if kind != 'energy' and kind != 'power' else (0.3, 0.85, 1.0)
        bpy.ops.object.light_add(type='POINT', location=(target.x, target.y - 0.4, target.z + 0.8))
        h = bpy.context.object; h.data.color = c
        h.data.energy = 0; h.data.keyframe_insert('energy', frame=max(0, f0 - 1))
        for f in range(f0, F, 16):
            h.data.energy = 700; h.data.keyframe_insert('energy', frame=f)
            h.data.energy = 350; h.data.keyframe_insert('energy', frame=f + 8)
        rm = g.emit_mat('cincin_hangat', c, 5)
        for k in range(2):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.8, minor_radius=0.02, location=(target.x, target.y, 0.04))
            r = bpy.context.object; r.data.materials.append(rm)
            r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=max(0, f0 - 1))
            for f in range(f0 + k * 12, F, 24):
                r.scale = (0.3,) * 3; r.keyframe_insert('scale', frame=f)
                r.scale = (1.7,) * 3; r.keyframe_insert('scale', frame=f + 23)
    elif kind in ('water', 'rain', 'flow'):
        m = g.emit_mat('tetes', (0.3, 0.75, 1.0), 4)
        for k in range(30):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, segments=10, ring_count=5)
            o = bpy.context.object; o.data.materials.append(m); o.visible_shadow = False
            x, y = target.x + random.uniform(-0.8, 0.8), target.y + random.uniform(-0.8, 0.8)
            o.scale = (0.001,) * 3; o.keyframe_insert('scale', frame=max(0, f0 - 1)); o.scale = (1, 1, 2.5)
            o.keyframe_insert('scale', frame=f0)
            o.location = (x, y, 3.5 + random.uniform(0, 2)); o.keyframe_insert('location', frame=f0)
            o.location = (x, y, 0.1); o.keyframe_insert('location', frame=f0 + 20)
            for fc in g._fcurves(o.animation_data.action):
                if fc.data_path == 'location':
                    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
                    fc.modifiers.new('CYCLES')
    else:  # sparkle: kilau hijau naik
        m = g.emit_mat('kilau_naik', (0.4, 1.0, 0.6), 6)
        for k in range(26):
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.04, subdivisions=1)
            o = bpy.context.object; o.data.materials.append(m); o.visible_shadow = False
            base = Vector((target.x + random.uniform(-0.8, 0.8), target.y + random.uniform(-0.8, 0.8), random.uniform(0.1, 0.6)))
            o.location = base; o.scale = (0.001,) * 3; o.keyframe_insert('scale', frame=max(0, f0 - 1))
            o.scale = (1, 1, 1); o.keyframe_insert('scale', frame=f0 + 4)
            o.keyframe_insert('location', frame=f0); o.location = base + Vector((0, 0, 2.2)); o.keyframe_insert('location', frame=F - 1)


def diorama(F, p):
    g.FOG_DENS = 0.018
    _mulai(F, dict(p, _tema='studio'), center=(0, 4, 0), spread=14)
    half = 3.0
    _tanah(p.get('ground') or 'grass', half)
    cam = g.camera(30)
    lama = [x for x in (p.get('_dunia') or []) if isinstance(x, dict)]
    baru = [x for x in (p.get('add') or []) if isinstance(x, dict)][:4]
    hapus = set(p.get('remove') or [])
    posisi = {}
    for i, sp in enumerate(lama):
        if sp.get('id') in hapus:
            continue
        root, top = _taruh(sp, i, half, f'lama{i}')
        posisi[sp.get('id')] = top
    bt = _beats(p, max(1, len(baru)), F, 0.12, 0.6)
    fokus = []
    for i, sp in enumerate(baru):
        root, top = _taruh(sp, i, half, f'baru{i}')
        posisi[sp.get('id')] = top
        g.muncul(root, bt[i], 12, skala=(1, 1, 1))
        # kilau hijau saat muncul (tanda solusi)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.8, minor_radius=0.03, location=(top.x, top.y, 0.04))
        r = bpy.context.object; r.data.materials.append(g.emit_mat(f'kilau{i}', (0.3, 1.0, 0.6), 6))
        r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=bt[i])
        r.scale = (1.0,) * 3; r.keyframe_insert('scale', frame=bt[i] + 2)
        r.scale = (2.4,) * 3; r.keyframe_insert('scale', frame=bt[i] + 20)
        r.scale = (0.001,) * 3; r.keyframe_insert('scale', frame=bt[i] + 21)
        if sp.get('label'):
            lb = g.teks3d(str(sp['label']), (top.x, top.y - 0.4, top.z + 0.55), size=0.5, cam=cam, name=f'dl{i}')
            g.muncul(lb, bt[i] + 4)
        fokus.append(top)
    prob = p.get('problem')
    if isinstance(prob, dict) and (prob.get('label') or prob.get('kind')):
        tgt = posisi.get(prob.get('target')) or (fokus[-1] if fokus else Vector((0, 0, 0.5)))
        fp = _beats({'_beats': [prob.get('_beat')]}, 1, F, 0.25)[0]
        _efek_masalah(F, prob, tgt, fp, cam)
        if prob.get('label'):
            lb = g.teks3d(str(prob['label']), (tgt.x, tgt.y - 0.6, tgt.z + 2.3), size=0.5, col=(1.0, 0.35, 0.25),
                          strength=5, cam=cam, name='masalah')
            g.muncul(lb, fp + 4)
        fokus.append(tgt)
    # angka besar melayang di atas diorama (pengganti adegan 'counter')
    num = p.get('number')
    if isinstance(num, dict) and num.get('value') is not None:
        col = g.warna(num.get('color') or '#7ef0c4')
        cu = bpy.data.curves.new('angka', 'FONT'); cu.font = g.font(); cu.size = 0.95
        cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.08; cu.bevel_depth = 0.015; cu.body = '0'
        o = bpy.data.objects.new('angka', cu); bpy.context.collection.objects.link(o)
        o.location = (0, 0.6, 3.3); o.rotation_euler = (math.radians(90), 0, 0)
        o.data.materials.append(g.mat('angka_m', color=col, emit=col, emit_str=3.5, coat=0.5, fog=False))
        c2 = o.constraints.new('DAMPED_TRACK'); c2.target = cam; c2.track_axis = 'TRACK_Z'
        f1 = _beats({'_beats': [num.get('_beat')]}, 1, F, 0.55)[0]
        f0 = max(1, min(g.T(0.4), f1 - g.T(1.0)))
        g.muncul(o, f0, 8, skala=(1, 1, 1))
        bpy.context.scene['penghitung'] = json.dumps({
            'obj': 'angka', 'value': float(num.get('value') or 0), 'prefix': str(num.get('prefix') or ''),
            'suffix': str(num.get('suffix') or ''), 'decimals': int(num.get('decimals') or 0), 'f0': f0, 'f1': f1})
        if num.get('label'):
            lb = g.teks3d(str(num['label']), (0, 0.6, 2.55), size=0.36, col=col, cam=cam, name='angka_lbl')
            g.muncul(lb, f0)
    # efek positif pada satu benda: bakteri bekerja, panas, kilau, air mengalir
    ef = p.get('effect')
    if isinstance(ef, dict) and ef.get('kind'):
        tgt = posisi.get(ef.get('target')) or Vector((0, 0, 0.5))
        fe = _beats({'_beats': [ef.get('_beat')]}, 1, F, 0.2)[0]
        _efek_positif(F, ef, tgt, fe, cam)
        if ef.get('label'):
            lb = g.teks3d(str(ef['label']), (tgt.x, tgt.y - 0.6, tgt.z + 1.5), size=0.34, cam=cam, name='efek_lbl')
            g.muncul(lb, fe + 4)
        if not p.get('focus'):
            fokus.append(tgt)
    # kamera: mulai dekat bagian yang berubah, lalu mundur memperlihatkan seluruh diorama
    c = fokus[0] if fokus else Vector((0, 0, 0.5))
    ang = math.radians(float(p.get('_cam_angle', 35)))
    def pos(r, h, a):
        return (r * math.sin(a), -r * math.cos(a), h)
    if p.get('focus') in posisi:  # tetap dekat satu bagian (melihat 'ke dalam')
        c = posisi[p['focus']]
        g.cam_path(cam, [
            (0, (c.x + pos(5.2, 3.4, ang)[0], c.y + pos(5.2, 3.4, ang)[1], 3.4), (c.x, c.y, 0.2), 30),
            (F - 1, (c.x + pos(4.2, 2.6, ang + math.radians(25))[0], c.y + pos(4.2, 2.6, ang + math.radians(25))[1], 2.6),
             (c.x, c.y, 0.3), 30)])
        g.dof(cam, [(0, (c.x, c.y, 0.3)), (F - 1, (c.x, c.y, 0.3))], 5.0)
        return
    g.cam_path(cam, [
        (0, (c.x * 0.5 + pos(7.0, 5.0, ang)[0], c.y * 0.5 + pos(7.0, 5.0, ang)[1], 5.0), (c.x * 0.7, c.y * 0.7, -0.4), 30),
        (F - 1, pos(8.4, 7.6, ang + math.radians(18)), (0, 0, -0.9), 30)])
    g.dof(cam, [(0, (c.x, c.y, 0.4)), (F - 1, (0, 0, 0.3))], 8.0)


TEMPLATES['diorama'] = diorama

from .satu_take import satu_take  # noqa: E402
TEMPLATES['one_take'] = satu_take
