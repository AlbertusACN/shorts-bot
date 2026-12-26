"""Mode ONE TAKE: seluruh video = satu dunia 3D dan satu kamera yang terbang tanpa potong.

Teknik (seperti video 'oner' / FPV di sinema):
- Satu dunia yang sama dibangun di setiap adegan (deterministik), jadi sambungan antar adegan tak terlihat.
- Waktu dunia memakai frame GLOBAL (_f_awal): partikel, sinar, denyut pipa berlanjut mulus melewati batas adegan.
- Kamera adegan i mulai PERSIS di pose akhir adegan i-1, lalu terbang (ease) ke titik fokus berikutnya,
  kemudian melayang pelan (drift) sampai akhir adegan. Fokus kamera (DOF) ikut pindah: rack focus.
- 'reveal': cangkang benda memudar jadi tembus pandang (efek x-ray) saat kamera masuk ke dalam.
- Label muncul dekat bagian yang dibahas dan mengecil hilang sebelum kamera pindah.
"""
import bpy, math, json
from mathutils import Vector
from . import gaya as g, benda

JARAK = {'wide': 1.9, 'medium': 1.7, 'close': 1.25, 'detail': 0.95}
TINGGI = {'wide': 18, 'medium': 14, 'close': 10, 'detail': 8}


def _dunia(world, F_total, f_awal, tersembunyi, reveal, F):
    ank = {}
    for i, it in enumerate(world):
        if not isinstance(it, dict):
            continue
        wid = str(it.get('id') or f'w{i}')
        pos = [float(x) for x in (it.get('pos') or [0, 0, 0])][:3] + [0] * (3 - len((it.get('pos') or [0, 0, 0])[:3]))
        root, objs = benda.build(it.get('object'), f'w_{wid}', root_loc=tuple(pos), skala=float(it.get('scale') or 1.8))
        if it.get('turn'):
            root.rotation_euler = (0, 0, math.radians(float(it['turn'])))
        a = json.loads(root.get('ankor') or '{}')
        for n, v in a.items():
            ank[wid if n == '_semua' else f'{wid}.{n}'] = v
        if wid in tersembunyi:
            for o in objs:
                o.hide_render = True
        elif wid == reveal:
            _pudar(objs, f_awal + g.T(0.6), f_awal + g.T(min(2.2, F / g.FPS * 0.55)))  # waktu global (digeser nanti)
    return ank


def _pudar(objs, f0, f1):
    """Cangkang memudar jadi transparan (bahan disalin supaya bahan bersama tidak ikut pudar)."""
    salinan = {}
    for o in objs:
        if not hasattr(o.data, 'materials'):
            continue
        for k, m in enumerate(o.data.materials):
            if m is None:
                continue
            if m.name not in salinan:
                c = m.copy(); nt = c.node_tree; out = nt.nodes['Material Output']
                lama = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].links else None
                if lama is None:
                    salinan[m.name] = m; continue
                tr = nt.nodes.new('ShaderNodeBsdfTransparent')
                mx = nt.nodes.new('ShaderNodeMixShader')
                nt.links.new(lama, mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
                nt.links.new(mx.outputs[0], out.inputs['Surface'])
                fac = mx.inputs[0]
                fac.default_value = 0.0; fac.keyframe_insert('default_value', frame=f0)
                fac.default_value = 1.0; fac.keyframe_insert('default_value', frame=f1)
                salinan[m.name] = c
            o.data.materials[k] = salinan[m.name]
        o.visible_shadow = False


def _geser_waktu(off):
    """Animasi dunia memakai waktu global: geser semua kunci animasi yang sudah ada sebesar -off."""
    if not off:
        return
    for act in bpy.data.actions:
        for fc in g._fcurves(act):
            for kp in fc.keyframe_points:
                kp.co.x -= off; kp.handle_left.x -= off; kp.handle_right.x -= off
            for md in fc.modifiers:
                if md.type == 'NOISE':
                    md.offset += off


def pose(ank, fokus, shot='medium', ang=0.0, drift=0.0):
    a = ank.get(fokus) or ank.get(str(fokus).split('.')[0]) or next(iter(ank.values()), [[0, 0, 1], 2, 0])
    P = Vector(a[0]); S = max(0.15, float(a[1])); yaw = math.radians(float(a[2]) + ang + drift * 7)
    d = (S * JARAK.get(shot, 1.7) + 0.6) * (1 - 0.1 * drift)
    el = math.radians(TINGGI.get(shot, 14) - drift * 3)
    loc = P + Vector((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))) * d
    return loc, P, S


def satu_take(F, p):
    world = p.get('_world') or [{'id': 'main', 'object': p.get('object') or {'preset': 'chip'}}]
    off = int(p.get('_f_awal') or 0)
    tot = int(p.get('_total') or F)
    tema = p.get('_tema', 'studio')
    from . import template as _t
    g.reset(samples=_t.SAMPLES); g.frames(F)
    # lingkungan dibuat untuk seluruh durasi video lalu digeser ke waktu adegan ini
    g.env(tot, center=(0, 1.5, 0), floor_z=None, spread=12, laut=tema == 'laut')
    ank = _dunia(world, tot, off, set(p.get('_hidden') or []), p.get('reveal'), F)
    z0 = min([float((it.get('pos') or [0, 0, 0])[2]) if len(it.get('pos') or []) > 2 else 0.0
              for it in world if isinstance(it, dict)] or [0.0])
    if tema == 'laut':
        g.seabed(tot, z=z0 - 0.05)
    else:
        g.lantai(z0 - 0.005)
    _geser_waktu(off)
    # kamera + titik bidik (Track To) supaya putaran kamera tidak 'terbalik' saat pindah sisi
    cam = g.camera(32)
    bidik = bpy.data.objects.new('bidik', None); bpy.context.collection.objects.link(bidik)
    c = cam.constraints.new('TRACK_TO'); c.target = bidik; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    fokus = p.get('focus') or next(iter(ank))
    shot = p.get('shot') or 'medium'; ang = float(p.get('angle') or 0)
    prev = p.get('_prev')
    tiba = g.T(min(1.8, max(0.8, F / g.FPS * 0.32)))
    if prev:
        l0, t0, _ = pose(ank, prev.get('focus'), prev.get('shot') or 'medium', float(prev.get('angle') or 0), 1.0)
    else:  # pembuka: mulai sedikit lebih jauh lalu mendekat
        l1, t1, S = pose(ank, fokus, shot, ang)
        l0, t0 = t1 + (l1 - t1) * 1.25 + Vector((0, 0, 0.15 * S)), t1
    l1, t1, S = pose(ank, fokus, shot, ang)
    l2, t2, _ = pose(ank, fokus, shot, ang, 1.0)
    for f, l, t in ((0, l0, t0), (tiba, l1, t1), (F - 1, l2, t2)):
        cam.location = l; cam.keyframe_insert('location', frame=f)
        bidik.location = t; bidik.keyframe_insert('location', frame=f)
    for o in (cam, bidik):
        for fc in g._fcurves(o.animation_data.action):
            k = fc.keyframe_points
            for kp in k:
                kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            if len(k) == 3:  # drift tetap bergerak sampai potongan berikut (tidak berhenti di tengah)
                k[1].handle_left_type = k[1].handle_right_type = 'AUTO'
    # goyangan tangan halus pada titik bidik, waktu global supaya mulus antar adegan
    for fc in g._fcurves(bidik.animation_data.action):
        nm = fc.modifiers.new('NOISE'); nm.scale = 40; nm.strength = 0.012 * S; nm.phase = fc.array_index * 13; nm.offset = -off
    cam.data.dof.use_dof = True; cam.data.dof.focus_object = bidik
    cam.data.dof.aperture_fstop = 2.2 if shot in ('close', 'detail') else 3.5
    # label menempel di layar bagian atas (ikut kamera, selalu terbaca dan tajam di jarak fokus)
    labels = [str(x) for x in (p.get('labels') or [])][:3]
    from .template import _beats
    bt = _beats(p, max(1, len(labels)), F, 0.3, 0.7)
    dz = max(0.8, (l1 - t1).length * 0.92)  # dekat bidang fokus supaya tajam
    tinggi = dz * 2 * 18 / cam.data.lens  # tinggi bidang pandang pada jarak fokus
    for i, t in enumerate(labels):
        lb = g.teks3d(t, (0, tinggi * (0.3 - 0.09 * i), -dz), size=tinggi * 0.075, strength=2.0, name=f'lb{i}')
        lb.rotation_euler = (0, 0, 0); lb.parent = cam
        lb.visible_glossy = False; lb.visible_transmission = False
        g.muncul(lb, max(bt[i], tiba - 4))
        lb.keyframe_insert('scale', frame=F - 10)
        lb.scale = (0.001,) * 3; lb.keyframe_insert('scale', frame=F - 2)
    return ank
