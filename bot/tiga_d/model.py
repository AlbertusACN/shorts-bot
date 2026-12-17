"""Model 3D detail buatan tangan (prosedural) untuk komponen yang sering muncul di video "cara kerja".

Berbeda dari resep "parts" Nara (kotak/bola sederhana), model di sini dibangun bagian demi bagian
seperti barang aslinya: baut, las, pipa tembaga yang ditekuk, sirip, kabel, stiker, dll.
Dipanggil lewat benda.build({"preset": "<nama>"}). Satuan kira-kira meter, z ke atas,
kamera melihat dari -y. benda.build menskalakan hasilnya supaya muat di bingkai.
"""
import bpy, math
from mathutils import Vector
from . import gaya as g

# warna bahan nyata
TEMBAGA = '#c8794a'
CAT_HITAM = '#24272d'
BAJA = '#8d939b'
KROM = '#d9dde2'
KARET = '#101113'
ALUMINIUM = '#c7ced6'
STAINLESS = '#b9bfc6'
PUTIH = '#eef1f4'


# ------------------------------------------------------------------ bahan
def bahan(kind, hexcol, **kw):
    """Bahan dengan nama tetap per (jenis, warna) supaya dipakai ulang antar bagian."""
    nama = f'md_{kind}_{hexcol}'
    m = bpy.data.materials.get(nama)
    if m:
        return m
    col = g.warna(hexcol)
    if kind == 'logam':
        m = g.mat(nama, color=col, metal=1.0, rough=kw.get('rough', 0.3), coat=kw.get('coat', 0.0))
        g.detail(m, skala=kw.get('skala', 40.0), kuat=0.02, kasar=0.08)
    elif kind == 'cat':  # logam dicat (kompresor hitam, pelat)
        m = g.mat(nama, color=col, metal=0.15, rough=0.38, coat=0.5)
        g.detail(m, skala=60.0, kuat=0.03, kasar=0.1)
    elif kind == 'sikat':  # stainless brushed: goresan memanjang vertikal
        m = g.mat(nama, color=col, metal=1.0, rough=0.32)
        _goresan(m)
    elif kind == 'plastik':
        m = g.mat(nama, color=col, rough=0.35, coat=0.4)
        g.detail(m, skala=80.0, kuat=0.015, kasar=0.06)
    elif kind == 'karet':
        m = g.mat(nama, color=col, rough=0.8)
    elif kind == 'kaca_hitam':
        m = g.mat(nama, color=col, rough=0.05, coat=1.0)
    elif kind == 'nyala':
        m = g.mat(nama, color=col, emit=col, emit_str=kw.get('kuat', 5.0))
    elif kind == 'xray':
        m = g.xray(nama, col, alpha=kw.get('alpha', 0.06), rim=kw.get('rim', 1.6))
    elif kind == 'stiker':
        m = g.mat(nama, color=col, rough=0.6)
    else:
        m = g.mat(nama, color=col, rough=0.5)
    m.name = nama
    return m


def _goresan(m):
    nt = m.node_tree; n = nt.nodes
    p = [x for x in n if x.type == 'BSDF_PRINCIPLED'][0]
    tc = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (400.0, 400.0, 3.0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    no = n.new('ShaderNodeTexNoise'); no.inputs['Detail'].default_value = 4
    nt.links.new(mp.outputs[0], no.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.2; mr.inputs['To Max'].default_value = 0.42
    nt.links.new(no.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs[0], p.inputs['Roughness'])
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.04; bump.inputs['Distance'].default_value = 0.002
    nt.links.new(no.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])


def bahan_alir(nama, dasar_hex, nyala_hex, cepat=1.0, rapat=10.0):
    """Pipa dengan denyut cahaya yang mengalir sepanjang pipa (menunjukkan arah aliran refrigeran)."""
    m = bpy.data.materials.new(nama); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']
    p.inputs['Base Color'].default_value = (*g.warna(dasar_hex), 1)
    p.inputs['Metallic'].default_value = 1.0; p.inputs['Roughness'].default_value = 0.3
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'], sep.inputs[0])
    vt = n.new('ShaderNodeValue'); vt.name = 'waktu'
    vt.outputs[0].default_value = 0.0
    fc = vt.outputs[0]
    ad = n.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'
    ad.inputs[1].default_value = rapat
    nt.links.new(sep.outputs['X'], ad.inputs[0]); nt.links.new(vt.outputs[0], ad.inputs[2])
    fr = n.new('ShaderNodeMath'); fr.operation = 'FRACT'; nt.links.new(ad.outputs[0], fr.inputs[0])
    pw = n.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 6.0
    nt.links.new(fr.outputs[0], pw.inputs[0])
    p.inputs['Emission Color'].default_value = (*g.warna(nyala_hex), 1)
    ms = n.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 9.0
    nt.links.new(pw.outputs[0], ms.inputs[0]); nt.links.new(ms.outputs[0], p.inputs['Emission Strength'])
    nt.links.new(g._fog_wrap(nt, p.outputs[0]), n['Material Output'].inputs['Surface'])
    # animasi: nilai waktu naik linear terus (diulang lewat extrapolation)
    vt.outputs[0].default_value = 0.0
    vt.outputs[0].keyframe_insert('default_value', frame=0)
    vt.outputs[0].default_value = -cepat * 4.0
    vt.outputs[0].keyframe_insert('default_value', frame=96)
    act = nt.animation_data.action
    for fcv in g._fcurves(act):
        for kp in fcv.keyframe_points:
            kp.interpolation = 'LINEAR'
        fcv.extrapolation = 'LINEAR'
    return m


# ------------------------------------------------------------------ bentuk dasar
_semua = []
ANKOR = {}  # nama: ((x, y, z), ukuran, arah_kamera_derajat) titik yang bisa dituju kamera


def _daftar(o, m=None):
    if m is not None:
        o.data.materials.append(m)
    _semua.append(o)
    return o


def _halus(o, sudut=35):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth()
    try:
        o.data.set_sharp_from_angle(angle=math.radians(sudut))
    except Exception:  # noqa: BLE001
        pass


def box(size, loc, m, bev=0.01, rot=(0, 0, 0), seg=3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bev > 0:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = seg; b.limit_method = 'ANGLE'
    _halus(o)
    return _daftar(o, m)


def cyl(r, h, loc, m, rot=(0, 0, 0), v=48, bev=0.003, seg=2):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=v, location=loc,
                                        rotation=[math.radians(a) for a in rot])
    o = bpy.context.object
    if bev > 0:
        b = o.modifiers.new('b', 'BEVEL'); b.width = min(bev, r * 0.4); b.segments = seg; b.limit_method = 'ANGLE'
    _halus(o)
    return _daftar(o, m)


def sph(r, loc, m, skala=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    o = bpy.context.object; o.scale = skala
    _halus(o, 80)
    return _daftar(o, m)


def tor(R, r, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, major_segments=64,
                                     minor_segments=12, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; _halus(o, 80)
    return _daftar(o, m)


def baut(loc, r, m, rot=(0, 0, 0)):
    """Kepala baut segi enam + ring."""
    rr = [math.radians(a) for a in rot]
    cyl(r * 1.6, r * 0.25, loc, m, rot=rot, v=32, bev=r * 0.1)
    up = Vector((0, 0, r * 0.45)); up.rotate(__import__('mathutils').Euler(rr))
    cyl(r, r * 0.7, tuple(Vector(loc) + up), m, rot=rot, v=6, bev=r * 0.12)


def bubut(profil, loc, m, skala=(1, 1, 1), langkah=64):
    """Benda putar (lathe) dari profil [(radius, z), ...] mengelilingi sumbu z."""
    me = bpy.data.meshes.new('bubut')
    vs = [(r, 0, z) for r, z in profil]
    me.from_pydata(vs, [(i, i + 1) for i in range(len(vs) - 1)], [])
    o = bpy.data.objects.new('bubut', me); bpy.context.collection.objects.link(o)
    s = o.modifiers.new('s', 'SCREW'); s.steps = langkah; s.render_steps = langkah
    s.use_merge_vertices = True; s.use_smooth_shade = True; s.use_normal_calculate = True
    o.location = loc; o.scale = skala
    return _daftar(o, m)


def _bulatkan(pts, rad):
    """Sudut patah pada polyline dibulatkan (tikungan pipa)."""
    if len(pts) < 3 or rad <= 0:
        return [Vector(p) for p in pts]
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d1 = (a - b); d2 = (c - b)
        r = min(rad, d1.length * 0.45, d2.length * 0.45)
        if d1.length < 1e-6 or d2.length < 1e-6:
            continue
        p0 = b + d1.normalized() * r; p1 = b + d2.normalized() * r
        for k in range(9):
            t = k / 8
            out.append((1 - t) ** 2 * p0 + 2 * (1 - t) * t * b + t ** 2 * p1)
    out.append(P[-1])
    return out


def pipa(pts, r, m, tekuk=0.04, ujung=True, nama='pipa'):
    """Pipa ditekuk mengikuti titik-titik; UV x mengalir sepanjang pipa (untuk bahan_alir)."""
    P = _bulatkan(pts, tekuk)
    cu = bpy.data.curves.new(nama, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); sp.points.add(len(P) - 1)
    for i, q in enumerate(P):
        sp.points[i].co = (q.x, q.y, q.z, 1)
    cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = ujung
    try:
        cu.use_uv_as_generated = False
    except Exception:  # noqa: BLE001
        pass
    o = bpy.data.objects.new(nama, cu); bpy.context.collection.objects.link(o)
    return _daftar(o, m)


def heliks(c, R, r, tinggi, putaran, m, sumbu='z', n=24):
    pts = []
    N = int(putaran * n)
    for i in range(N + 1):
        a = 2 * math.pi * i / n
        h = tinggi * i / N - tinggi / 2
        if sumbu == 'z':
            pts.append((c[0] + R * math.cos(a), c[1] + R * math.sin(a), c[2] + h))
        else:  # sumbu x
            pts.append((c[0] + h, c[1] + R * math.cos(a), c[2] + R * math.sin(a)))
    return pipa(pts, r, m, tekuk=0, nama='heliks')


def tulisan(teks, loc, ukuran, m, rot=(90, 0, 0), tebal=0.0):
    cu = bpy.data.curves.new('tulis', 'FONT'); cu.body = teks; cu.font = g.font(); cu.size = ukuran
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = tebal
    o = bpy.data.objects.new('tulis', cu); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
    o.visible_shadow = False
    return _daftar(o, m)


def larik(o, n, jarak):
    """Gandakan objek n kali dengan jarak (Array modifier, murah dirender)."""
    a = o.modifiers.new('a', 'ARRAY'); a.count = n
    a.use_relative_offset = False; a.use_constant_offset = True; a.constant_offset_displace = jarak
    o.modifiers.move(len(o.modifiers) - 1, 0)
    return o


# ------------------------------------------------------------------ model: kompresor kulkas (hermetik)
def _cangkang_kompresor(m, cx=0.0, cy=0.0, z0=0.06):
    prof = [(0.0, 0.0), (0.10, 0.0), (0.135, 0.008), (0.152, 0.03), (0.158, 0.06), (0.158, 0.135),
            (0.166, 0.137), (0.168, 0.15), (0.166, 0.158), (0.157, 0.16), (0.156, 0.205), (0.146, 0.245),
            (0.122, 0.278), (0.085, 0.298), (0.04, 0.306), (0.0, 0.308)]
    return bubut(prof, (cx, cy, z0), m, skala=(1.28, 1.0, 1.0))


def kompresor(dalam=False):
    hitam = bahan('cat', CAT_HITAM)
    baja = bahan('cat', '#3b3f45')
    krom = bahan('logam', KROM, rough=0.18)
    cu = bahan('logam', TEMBAGA, rough=0.28)
    karet = bahan('karet', KARET)
    z0 = 0.06
    kulit = _cangkang_kompresor(bahan('xray', '#9fdcff', alpha=0.05, rim=1.4) if dalam else hitam, z0=z0)
    # pelat dudukan + 4 kaki karet + baut
    box((0.46, 0.27, 0.012), (0, 0, z0 + 0.004), baja, bev=0.004)
    for sx in (-1, 1):
        box((0.06, 0.29, 0.03), (sx * 0.2, 0, z0 - 0.008), baja, bev=0.004)
        for sy in (-1, 1):
            p = (sx * 0.2, sy * 0.11, 0.0)
            cyl(0.026, 0.05, (p[0], p[1], 0.025), karet, v=32, bev=0.006)
            tor(0.021, 0.006, (p[0], p[1], z0 + 0.012), karet)
            baut((p[0], p[1], z0 + 0.016), 0.009, krom)
    # pipa tembaga: hisap (besar), buang, servis (ujung dipipihkan)
    pipa([(0.08, -0.06, z0 + 0.12), (0.26, -0.06, z0 + 0.12), (0.30, -0.06, z0 + 0.20), (0.30, -0.06, z0 + 0.32)],
         0.0085, cu, tekuk=0.05, nama='hisap')
    cyl(0.0115, 0.03, (0.30, -0.06, z0 + 0.30), cu, v=32)
    pipa([(0.10, 0.03, z0 + 0.10), (0.25, 0.03, z0 + 0.10), (0.25, 0.03, z0 + 0.26)], 0.0055, cu, tekuk=0.04, nama='buang')
    cyl(0.008, 0.025, (0.25, 0.03, z0 + 0.25), cu, v=32)
    pipa([(0.06, 0.08, z0 + 0.13), (0.24, 0.11, z0 + 0.13), (0.27, 0.11, z0 + 0.22)], 0.0055, cu, tekuk=0.04, nama='servis')
    sph(0.008, (0.27, 0.11, z0 + 0.225), cu, skala=(1.4, 0.5, 1.0))
    # kotak terminal + relai di sisi depan + kabel
    tb = box((0.11, 0.05, 0.10), (-0.07, -0.165, z0 + 0.12), bahan('plastik', '#1d2026'), bev=0.008)
    box((0.115, 0.012, 0.105), (-0.07, -0.192, z0 + 0.12), bahan('plastik', '#25292f'), bev=0.004)
    for k in range(4):
        box((0.06, 0.004, 0.006), (-0.07, -0.199, z0 + 0.15 - k * 0.015), bahan('karet', '#0b0c0e'), bev=0.001)
    baut((-0.07, -0.199, z0 + 0.085), 0.006, krom, rot=(90, 0, 0))
    for j, (wh, dx) in enumerate((('#c0392b', -0.02), ('#2d6cdf', 0.0), ('#f0f0f0', 0.02))):
        pipa([(-0.07 + dx, -0.18, z0 + 0.07), (-0.07 + dx, -0.20, z0 + 0.0), (-0.10 + dx * 2, -0.25, 0.012),
              (-0.20 + dx, -0.30, 0.012)], 0.0045, bahan('plastik', wh), tekuk=0.05, nama=f'kabel{j}')
    # stiker label di kubah
    st = box((0.13, 0.002, 0.06), (0.06, -0.16, z0 + 0.22), bahan('stiker', '#e9e6dc'), bev=0.0, rot=(-14, 0, 0))
    hitam_t = bahan('stiker', '#202020')
    tulisan('R600a', (0.06, -0.1625, z0 + 0.235), 0.022, hitam_t, rot=(76, 0, 0))
    tulisan('220-240V ~ 50Hz', (0.06, -0.1615, z0 + 0.212), 0.011, hitam_t, rot=(76, 0, 0))
    ANKOR.update({'terminal': ((-0.07, -0.17, z0 + 0.12), 0.18, -20), 'pipes': ((0.26, 0.0, z0 + 0.2), 0.22, 50),
                  'label': ((0.06, -0.16, z0 + 0.22), 0.16, 0)})
    if dalam:
        _isi_kompresor(z0)
        ANKOR.update({'motor': ((0, 0, z0 + 0.1), 0.24, 10), 'piston': ((0.1, 0, z0 + 0.2), 0.16, 25)})
    return st


def _isi_kompresor(z0):
    """Bagian dalam: motor (stator + lilitan tembaga), poros engkol, piston, silinder, pegas."""
    baja = bahan('logam', '#7d848d', rough=0.35)
    krom = bahan('logam', KROM, rough=0.15)
    lilit = bahan('logam', '#d0773d', rough=0.25)
    # stator berlapis (larik pelat tipis)
    st = cyl(0.105, 0.006, (0, 0, z0 + 0.06), baja, v=48, bev=0.001)
    larik(st, 10, (0, 0, 0.0075))
    for zz in (z0 + 0.052, z0 + 0.14):
        tor(0.075, 0.018, (0, 0, zz), lilit)
    cyl(0.055, 0.1, (0, 0, z0 + 0.1), bahan('logam', '#5b6169', rough=0.4), v=48)  # rotor
    cyl(0.012, 0.22, (0, 0, z0 + 0.13), krom, v=24)  # poros
    # blok silinder + piston di atas
    box((0.2, 0.09, 0.05), (0.03, 0, z0 + 0.2), bahan('logam', '#9aa1aa', rough=0.4), bev=0.006)
    cyl(0.03, 0.07, (0.13, 0, z0 + 0.2), bahan('logam', '#a8afb7', rough=0.3), rot=(0, 90, 0), v=40)
    cyl(0.022, 0.03, (0.105, 0, z0 + 0.2), krom, rot=(0, 90, 0), v=32)  # piston
    box((0.08, 0.012, 0.012), (0.05, 0, z0 + 0.2), krom, bev=0.003)  # batang penghubung
    # pegas penyangga
    for sx, sy in ((-0.1, -0.06), (0.1, -0.06), (-0.1, 0.06), (0.1, 0.06)):
        heliks((sx, sy, z0 + 0.035), 0.012, 0.0022, 0.04, 6, krom)


# ------------------------------------------------------------------ model: kondensor kawat (belakang kulkas)
def kondensor(lebar=0.56, tinggi=1.0, lintasan=14, kawat=24):
    tabung = bahan('cat', '#1b1d21')
    batang = bahan('cat', '#2a2d33')
    pts = []
    for i in range(lintasan):
        z = tinggi / 2 - i * tinggi / (lintasan - 1)
        xa, xb = (-lebar / 2, lebar / 2) if i % 2 == 0 else (lebar / 2, -lebar / 2)
        pts += [(xa, 0, z), (xb, 0, z)]
    pipa([(-lebar / 2 - 0.08, 0, tinggi / 2 + 0.06)] + pts + [(-lebar / 2 - 0.08, 0, -tinggi / 2)], 0.0055,
         tabung, tekuk=tinggi / (lintasan - 1) / 2.05, nama='kondensor')
    for side in (-1, 1):  # kawat vertikal dilas di kedua sisi
        w = cyl(0.0022, tinggi + 0.04, (-lebar / 2 + 0.01, side * 0.0075, 0), batang, v=8, bev=0)
        larik(w, kawat, ((lebar - 0.02) / (kawat - 1), 0, 0))
    for sx in (-1, 1):  # siku dudukan
        box((0.03, 0.03, tinggi + 0.06), (sx * (lebar / 2 + 0.035), 0.012, 0), bahan('cat', '#3b3f45'), bev=0.003)
        for sz in (-1, 1):
            baut((sx * (lebar / 2 + 0.035), -0.006, sz * tinggi * 0.45), 0.007, bahan('logam', KROM), rot=(90, 0, 0))


# ------------------------------------------------------------------ model: evaporator bersirip
def evaporator(panjang=0.5, tinggi=0.3, kolom=2, baris=6, sirip=56):
    cu = bahan('logam', TEMBAGA, rough=0.28)
    al = bahan('logam', ALUMINIUM, rough=0.25)
    tebal = 0.07
    # sirip aluminium (pelat tipis, diulang)
    f = box((0.0016, tebal, tinggi), (-panjang / 2, 0, 0), al, bev=0)
    larik(f, sirip, (panjang / (sirip - 1), 0, 0))
    for sx in (-1, 1):  # pelat ujung
        box((0.01, tebal + 0.01, tinggi + 0.02), (sx * (panjang / 2 + 0.015), 0, 0), bahan('logam', '#a7afb8', rough=0.35), bev=0.002)
    # pipa tembaga berliku menembus sirip, tikungan U di luar pelat ujung
    for c in range(kolom):
        y = (c - (kolom - 1) / 2) * tebal * 0.5
        pts = []
        for i in range(baris):
            z = tinggi / 2 - 0.03 - i * (tinggi - 0.06) / (baris - 1)
            xa, xb = (-panjang / 2 - 0.05, panjang / 2 + 0.05) if i % 2 == 0 else (panjang / 2 + 0.05, -panjang / 2 - 0.05)
            pts += [(xa, y, z), (xb, y, z)]
        pipa(pts, 0.0085, cu, tekuk=(tinggi - 0.06) / (baris - 1) / 2.05, nama=f'evap{c}')
    # embun beku tipis di bawah
    box((panjang + 0.02, tebal + 0.002, 0.012), (0, 0, -tinggi / 2 - 0.004), bahan('plastik', '#eaf6ff'), bev=0.004)


# ------------------------------------------------------------------ model: pipa kapiler + filter pengering
def kapiler():
    cu = bahan('logam', TEMBAGA, rough=0.26)
    # filter pengering: tabung tembaga dengan ujung meruncing
    bubut([(0.0, -0.11), (0.005, -0.11), (0.006, -0.095), (0.019, -0.07), (0.02, -0.06), (0.02, 0.06),
           (0.019, 0.07), (0.006, 0.095), (0.005, 0.11), (0.0, 0.11)], (0, 0, 0.18), cu, skala=(1, 1, 1))
    for z in (0.12, 0.24):
        tor(0.0205, 0.0018, (0, 0, z), bahan('logam', '#b7b0a1', rough=0.35))  # bekas las perak
    pipa([(0, 0, 0.42), (0, 0, 0.29)], 0.005, cu, nama='masuk')
    heliks((0.0, 0.0, -0.02), 0.06, 0.0022, 0.12, 9, cu)
    pipa([(0, 0, 0.07), (0, 0, 0.04), (0.06, 0, 0.04)], 0.0022, cu, tekuk=0.02, nama='kapiler')
    pipa([(0.06, 0, -0.08), (0.06, 0, -0.14), (0.18, 0, -0.14)], 0.0022, cu, tekuk=0.03, nama='keluar')


# ------------------------------------------------------------------ model: kipas
def kipas(r=0.12):
    abu = bahan('plastik', '#2a2e35')
    bil = bahan('plastik', '#3c434d')
    cyl(0.03, 0.04, (0, 0, 0), abu, rot=(90, 0, 0), v=48, bev=0.006)
    from mathutils import Matrix
    for i in range(5):  # bilah: memanjang keluar dari poros, dimiringkan 28 derajat
        o = box((r * 0.82, 0.004, r * 0.36), (0, 0, 0), bil, bev=0.01)
        o.matrix_world = (Matrix.Rotation(math.radians(i * 72), 4, 'Y') @ Matrix.Translation((r * 0.5, 0, 0))
                          @ Matrix.Rotation(math.radians(28), 4, 'X'))
    tor(r + 0.012, 0.0035, (0, 0, 0), abu, rot=(90, 0, 0))
    for i in range(4):
        a = math.radians(45 + i * 90)
        box((r * 1.05, 0.008, 0.012), (math.cos(a) * r * 0.55, 0.03, math.sin(a) * r * 0.55), abu, bev=0.003,
            rot=(0, -math.degrees(a), 0))
    cyl(0.04, 0.06, (0, 0.05, 0), bahan('logam', '#6b7079', rough=0.35), rot=(90, 0, 0), v=40)


# ------------------------------------------------------------------ model: kulkas 2 pintu (tampak depan)
def kulkas():
    W, D, H = 0.7, 0.66, 1.75
    kz = 0.06
    badan = bahan('plastik', PUTIH)  # pintu enamel putih mengilap
    sisi = bahan('cat', '#c9ced5')
    karet = bahan('karet', '#1c1e21')
    krom = bahan('logam', KROM, rough=0.15)
    box((W, D, H - kz), (0, 0.0, kz + (H - kz) / 2), sisi, bev=0.012)
    yd = -D / 2 - 0.035
    hf = (H - kz) * 0.3
    for nama, z0, h in (('atas', H - hf, hf), ('bawah', kz + 0.002, H - kz - hf - 0.008)):
        box((W - 0.004, 0.008, h - 0.002), (0, -D / 2 - 0.006, z0 + h / 2), karet, bev=0.003)  # gasket
        box((W, 0.06, h - 0.01), (0, yd, z0 + h / 2), badan, bev=0.018)
        hl = h * (0.55 if nama == 'atas' else 0.42)
        zc = z0 + (h * 0.32 if nama == 'atas' else h * 0.78)
        xh = -W / 2 + 0.065
        cyl(0.012, hl, (xh, yd - 0.075, zc), krom, v=32, bev=0.004)  # gagang
        for s in (-1, 1):
            cyl(0.008, 0.045, (xh, yd - 0.05, zc + s * hl * 0.42), krom, rot=(90, 0, 0), v=24)
    # panel tampilan suhu di pintu bawah
    zp = kz + (H - kz - hf) * 0.78
    box((0.16, 0.006, 0.07), (0.12, yd - 0.032, zp), bahan('kaca_hitam', '#07090c'), bev=0.006)
    tulisan('4°', (0.1, yd - 0.036, zp), 0.04, bahan('nyala', '#5fd4ff', kuat=6))
    tulisan('-18°', (0.165, yd - 0.036, zp + 0.012), 0.016, bahan('nyala', '#9fe8ff', kuat=4))
    sph(0.004, (0.165, yd - 0.035, zp - 0.016), bahan('nyala', '#7ef0c4', kuat=8))
    box((0.08, 0.003, 0.012), (0, yd - 0.031, H - hf * 0.18), krom, bev=0.002)  # logo
    for z in (H - 0.004, H - hf - 0.004):  # engsel
        box((0.05, 0.07, 0.014), (W / 2 - 0.03, yd + 0.01, z), krom, bev=0.004)
    # kisi ventilasi bawah + kaki
    box((W - 0.04, 0.01, kz - 0.012), (0, -D / 2 + 0.01, kz / 2 + 0.004), bahan('plastik', '#15171a'), bev=0.004)
    sl = box((0.03, 0.006, 0.012), (-W / 2 + 0.06, -D / 2 + 0.003, kz / 2 + 0.004), karet, bev=0.002)
    larik(sl, 14, (0.042, 0, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(0.02, 0.02, (sx * (W / 2 - 0.05), sy * (D / 2 - 0.06), 0.01), karet, v=24)
    ANKOR.update({'door': ((0, -D / 2, H * 0.55), 1.2, 0), 'display': ((0.12, yd - 0.03, zp), 0.3, 0),
                  'handle': ((-W / 2 + 0.065, yd - 0.07, zp), 0.45, -30)})


# ------------------------------------------------------------------ model: sistem pendingin lengkap (kulkas tembus pandang)
def sistem_kulkas():
    """Kulkas tembus pandang dengan seluruh siklus: kompresor -> kondensor -> filter -> kapiler -> evaporator -> kembali.
    Pipa berdenyut cahaya: oranye = panas/tekanan tinggi, biru = dingin."""
    W, D, H = 0.7, 0.66, 1.75
    kaca = bahan('xray', '#9fdcff', alpha=0.035, rim=1.1)
    box((W, D, H), (0, 0, H / 2), kaca, bev=0.015)
    box((W - 0.03, 0.01, H * 0.3 - 0.02), (0, -D / 2 - 0.02, H * 0.85), kaca, bev=0.01)
    box((W - 0.03, 0.01, H * 0.68), (0, -D / 2 - 0.02, H * 0.36), kaca, bev=0.01)
    box((W - 0.06, D - 0.06, 0.006), (0, 0, H * 0.69), bahan('xray', '#cfefff', alpha=0.08, rim=1.3), bev=0)  # sekat
    for z in (0.45, 0.8):  # rak kaca
        box((W - 0.07, D - 0.12, 0.006), (0, -0.02, z), bahan('xray', '#cfefff', alpha=0.05, rim=1.0), bev=0)
    # kompresor di ruang belakang bawah
    import bpy as _b  # noqa: F401
    n0 = len(_semua)
    kompresor()
    for o in _semua[n0:]:
        o.location = Vector(o.location) * 0.62 + Vector((-0.08, D / 2 - 0.12, 0.0))
        o.scale = Vector(o.scale) * 0.62
    # evaporator di dinding belakang ruang beku
    n0 = len(_semua)
    evaporator(panjang=0.5, tinggi=0.26, kolom=1, baris=5, sirip=40)
    for o in _semua[n0:]:
        o.location = Vector(o.location) + Vector((0, D / 2 - 0.08, H * 0.86))
    # kondensor di luar dinding belakang
    n0 = len(_semua)
    kondensor(lebar=0.5, tinggi=1.1, lintasan=14, kawat=18)
    for o in _semua[n0:]:
        o.location = Vector(o.location) + Vector((0, D / 2 + 0.05, H * 0.5))
    panas = bahan_alir('alir_panas', TEMBAGA, '#ff7a3c', cepat=1.0, rapat=14)
    hangat = bahan_alir('alir_hangat', TEMBAGA, '#ffc15c', cepat=1.0, rapat=14)
    dingin = bahan_alir('alir_dingin', TEMBAGA, '#4fc3ff', cepat=1.0, rapat=14)
    yb = D / 2
    # kompresor (buang) -> atas kondensor
    pipa([(0.08, yb - 0.10, 0.22), (0.08, yb + 0.05, 0.22), (0.34, yb + 0.05, 0.25), (0.34, yb + 0.05, 1.42),
          (-0.33, yb + 0.05, 1.42), (-0.33, yb + 0.05, H * 0.5 + 0.55 + 0.06)], 0.009, panas, tekuk=0.05, nama='a_buang')
    # bawah kondensor -> filter -> kapiler ke evaporator
    pipa([(-0.33, yb + 0.05, H * 0.5 - 0.55), (-0.33, yb + 0.05, 0.3), (-0.29, yb - 0.02, 0.3),
          (-0.29, yb - 0.02, 0.55)], 0.009, hangat, tekuk=0.05, nama='a_cair')
    cyl(0.02, 0.12, (-0.29, yb - 0.02, 0.62), bahan('logam', TEMBAGA, rough=0.26), v=32, bev=0.008)  # filter pengering
    pipa([(-0.29, yb - 0.02, 0.68), (-0.29, yb - 0.04, 1.30), (-0.3, yb - 0.05, H * 0.86 - 0.11),
          (-0.3, yb - 0.08, H * 0.86 - 0.11)], 0.0035, hangat, tekuk=0.04, nama='a_kapiler')
    # keluar evaporator (dingin) -> kembali ke kompresor (hisap)
    pipa([(0.3, yb - 0.08, H * 0.86 + 0.1), (0.31, yb - 0.04, H * 0.86 + 0.1), (0.31, yb - 0.04, 0.4),
          (0.22, yb - 0.04, 0.3), (0.0, yb - 0.11, 0.3), (0.0, yb - 0.11, 0.2)], 0.011, dingin, tekuk=0.06, nama='a_hisap')
    ANKOR.clear()
    ANKOR.update({'compressor': ((-0.08, D / 2 - 0.12, 0.13), 0.34, 30),
                  'condenser': ((0, D / 2 + 0.05, H * 0.5), 1.25, 180),
                  'evaporator': ((0, D / 2 - 0.08, H * 0.86), 0.6, 0),
                  'filter': ((-0.29, yb - 0.02, 0.62), 0.32, -40),
                  'capillary': ((-0.29, yb - 0.04, 1.0), 0.5, -40),
                  'cold_pipe': ((0.31, yb - 0.04, 0.9), 0.6, 35)})
    # evaporator sendiri berwarna dingin berdenyut
    for o in _semua:
        if o.name.startswith('evap'):
            o.data.materials.clear(); o.data.materials.append(dingin)
        if o.name.startswith('kondensor') and o.type == 'CURVE':
            o.data.materials.clear(); o.data.materials.append(bahan_alir('alir_kond', '#2a1a14', '#ff9a4c', 1.0, 40))


MODEL = {
    'fridge': kulkas, 'kulkas': kulkas, 'refrigerator': kulkas,
    'compressor': kompresor, 'kompresor': kompresor,
    'compressor_inside': lambda: kompresor(dalam=True), 'compressor_cutaway': lambda: kompresor(dalam=True),
    'condenser': kondensor, 'kondensor': kondensor,
    'evaporator': evaporator,
    'capillary_tube': kapiler, 'expansion_valve': kapiler, 'kapiler': kapiler,
    'fan': kipas, 'kipas': kipas,
    'fridge_system': sistem_kulkas, 'refrigeration_cycle': sistem_kulkas,
}


def bangun(nama):
    """Bangun model berdetail; kembalikan daftar objek level atas (atau None kalau tidak ada)."""
    fn = MODEL.get((nama or '').strip().lower())
    if not fn:
        return None
    _semua.clear(); ANKOR.clear()
    fn()
    return list(_semua)
