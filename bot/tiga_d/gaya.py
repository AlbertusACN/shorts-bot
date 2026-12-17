"""Gaya visual 3D (dipakai Blender/bpy): latar biru gelap berkabut, sinar cahaya, partikel melayang.

Diambil dari video "Cara Kerja Fiber Optik" yang disukai pemilik channel, lalu dibuat umum
supaya bisa dipakai untuk topik apa saja. File ini hanya berjalan di dalam Python Blender (bpy).
"""
import bpy, math, random, bmesh, os
from mathutils import Vector

FOG_COL = (0.006, 0.05, 0.10)
FOG_DENS = 0.035
FPS = 30
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'N.ttf')
def reset(res=(720, 1280), fps=30, samples=24):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.denoiser = 'OPENIMAGEDENOISE'
    s.cycles.max_bounces = 6
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 3
    s.cycles.transmission_bounces = 4
    s.cycles.transparent_max_bounces = 64
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.blur_glossy = 1.0
    s.render.use_persistent_data = True
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.04
    s.cycles.volume_bounces = 0
    s.render.resolution_x, s.render.resolution_y = res
    s.render.fps = fps
    s.render.image_settings.file_format = 'JPEG'
    s.render.image_settings.quality = 92
    s.view_settings.view_transform = 'Khronos PBR Neutral'
    s.view_settings.look = 'None'
    world()
    return s

def _fog_wrap(nt, shader_out, dens=None, col=None):
    """Campur shader dengan warna kabut menurut jarak kamera (kabut murah tanpa volume)."""
    dens = FOG_DENS if dens is None else dens
    col = FOG_COL if col is None else col
    n = nt.nodes
    cam = n.new('ShaderNodeCameraData')
    mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -dens
    nt.links.new(cam.outputs['View Distance'], mul.inputs[0])
    ex = n.new('ShaderNodeMath'); ex.operation = 'EXPONENT'
    nt.links.new(mul.outputs[0], ex.inputs[0])
    inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(ex.outputs[0], inv.inputs[1])
    # hanya untuk sinar kamera (pantulan tidak ikut berkabut ganda)
    lp = n.new('ShaderNodeLightPath')
    m2 = n.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'
    nt.links.new(inv.outputs[0], m2.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], m2.inputs[1])
    em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*col, 1)
    mix = n.new('ShaderNodeMixShader')
    nt.links.new(m2.outputs[0], mix.inputs[0])
    nt.links.new(shader_out, mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    return mix.outputs[0]

def mat(name, color=(0.5, 0.5, 0.5), metal=0.0, rough=0.4, emit=None, emit_str=0.0,
        coat=0.0, fog=True, transmission=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; n = nt.nodes
    out = n['Material Output']; p = n['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Transmission Weight'].default_value = transmission
    p.inputs['Alpha'].default_value = alpha
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = emit_str
    sh = p.outputs[0]
    if fog:
        sh = _fog_wrap(nt, sh)
    nt.links.new(sh, out.inputs['Surface'])
    return m

def world():
    w = bpy.data.worlds.new('W'); bpy.context.scene.world = w
    w.use_nodes = True; nt = w.node_tree; n = nt.nodes
    bg = n['Background']
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Window'], sep.inputs[0])
    ramp = n.new('ShaderNodeValToRGB')
    nt.links.new(sep.outputs['Y'], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.004, 0.02, 0.05, 1)
    e[1].position = 1.0; e[1].color = (0.10, 0.55, 0.75, 1)
    mid = e.new(0.55); mid.color = (*FOG_COL, 1)
    # cahaya lingkungan (bukan untuk kamera) lebih lembut
    lp = n.new('ShaderNodeLightPath')
    mix = n.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (0.015, 0.06, 0.11, 1)
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(ramp.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0

def light_setup():
    """Pencahayaan sinematik: matahari lembut dari atas, key light hangat, fill dingin, rim light kuat dari belakang."""
    bpy.ops.object.light_add(type='SUN', location=(0, 0, 20))
    sun = bpy.context.object; sun.data.energy = 2.2; sun.data.color = (0.7, 0.92, 1.0)
    sun.rotation_euler = (math.radians(15), math.radians(-10), 0); sun.data.angle = math.radians(8)
    # key: depan-kiri atas, sedikit hangat supaya benda tidak 'abu-abu datar'
    bpy.ops.object.light_add(type='AREA', location=(-5, -6, 5))
    k = bpy.context.object; k.data.energy = 650; k.data.size = 5; k.data.color = (1.0, 0.86, 0.72)
    look_at(k, (0, 0, 0.3))
    # fill: kanan, dingin & lemah
    bpy.ops.object.light_add(type='AREA', location=(6, -5, 2))
    fl = bpy.context.object; fl.data.energy = 220; fl.data.size = 6; fl.data.color = (0.5, 0.8, 1.0)
    look_at(fl, (0, 0, 0.3))
    # rim: belakang-atas, kuat, cyan -> garis terang di tepi benda
    bpy.ops.object.light_add(type='AREA', location=(1.5, 6, 4.5))
    r = bpy.context.object; r.data.energy = 1400; r.data.size = 3; r.data.color = (0.45, 0.9, 1.0)
    look_at(r, (0, 0, 0.5))
    # aksen ungu dari bawah-belakang
    bpy.ops.object.light_add(type='AREA', location=(-4, 5, -1.5))
    u = bpy.context.object; u.data.energy = 500; u.data.size = 4; u.data.color = (0.75, 0.4, 1.0)
    look_at(u, (0, 0, 0.3))
    for L in (k, fl, r, u):  # panel lampu tidak terlihat kamera / pantulan lantai
        L.visible_camera = False
        if L is not k:
            L.visible_glossy = False
    return sun


def _anim_value(node, f0, f1, v0, v1):
    node.outputs[0].default_value = v0; node.outputs[0].keyframe_insert('default_value', frame=f0)
    node.outputs[0].default_value = v1; node.outputs[0].keyframe_insert('default_value', frame=f1)

def linearize(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action: return
    for fc in _fcurves(ad.action):
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'

def _fcurves(action):
    if hasattr(action, 'fcurves'):
        return list(action.fcurves)
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out

def seabed(frames, size=80, z=-1.2):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    pl = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=120); bpy.ops.object.mode_set(mode='OBJECT')
    tex = bpy.data.textures.new('dune', 'CLOUDS'); tex.noise_scale = 2.5
    d = pl.modifiers.new('d', 'DISPLACE'); d.texture = tex; d.strength = 0.35
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new('pasir'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']; p.inputs['Base Color'].default_value = (0.025, 0.07, 0.12, 1); p.inputs['Roughness'].default_value = 0.9
    # kaustik: voronoi 4D bergerak -> emisi di dasar laut
    tc = n.new('ShaderNodeTexCoord')
    vo = n.new('ShaderNodeTexVoronoi'); vo.voronoi_dimensions = '4D'; vo.feature = 'DISTANCE_TO_EDGE'
    vo.inputs['Scale'].default_value = 2.2
    no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], no.inputs['Vector'])
    mx = n.new('ShaderNodeMixRGB'); mx.inputs[0].default_value = 0.35
    nt.links.new(tc.outputs['Object'], mx.inputs[1]); nt.links.new(no.outputs['Color'], mx.inputs[2])
    nt.links.new(mx.outputs[0], vo.inputs['Vector'])
    val = n.new('ShaderNodeValue'); _anim_value(val, 0, frames, 0.0, frames / 30 * 0.35)
    nt.links.new(val.outputs[0], vo.inputs['W'])
    ramp = n.new('ShaderNodeValToRGB'); nt.links.new(vo.outputs['Distance'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.35, 0.9, 1.0, 1)
    ramp.color_ramp.elements[1].position = 0.045; ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(ramp.outputs[0], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 0.10
    sh = _fog_wrap(nt, p.outputs[0])
    nt.links.new(sh, n['Material Output'].inputs['Surface'])
    linearize(m.node_tree)
    pl.data.materials.append(m)
    return pl

def god_rays(center=(0, 0, 0), n=9, spread=14, seed=3, frames=300):
    random.seed(seed)
    m = bpy.data.materials.new('sinar'); m.use_nodes = True; nt = m.node_tree; nd = nt.nodes
    nd.remove(nd['Principled BSDF'])
    tc = nd.new('ShaderNodeTexCoord')
    sep = nd.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'], sep.inputs[0])
    # fade ke bawah (V) dan ke tepi (U)
    rv = nd.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Y'], rv.inputs[0])
    rv.color_ramp.elements[0].color = (0, 0, 0, 1); rv.color_ramp.elements[1].position = 1.0
    rv.color_ramp.elements[1].color = (1, 1, 1, 1)
    gu = nd.new('ShaderNodeMath'); gu.operation = 'PINGPONG'; gu.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs['X'], gu.inputs[0])
    ru = nd.new('ShaderNodeValToRGB'); nt.links.new(gu.outputs[0], ru.inputs[0])
    ru.color_ramp.elements[0].color = (0, 0, 0, 1); ru.color_ramp.elements[1].position = 0.5
    mul = nd.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
    nt.links.new(rv.outputs[0], mul.inputs[1]); nt.links.new(ru.outputs[0], mul.inputs[2])
    em = nd.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.45, 0.9, 1.0, 1)
    sm = nd.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; sm.inputs[1].default_value = 0.55
    nt.links.new(mul.outputs[0], sm.inputs[0]); nt.links.new(sm.outputs[0], em.inputs['Strength'])
    tr = nd.new('ShaderNodeBsdfTransparent')
    add = nd.new('ShaderNodeAddShader'); nt.links.new(em.outputs[0], add.inputs[0]); nt.links.new(tr.outputs[0], add.inputs[1])
    lp = nd.new('ShaderNodeLightPath')
    mx = nd.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(add.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nd['Material Output'].inputs['Surface'])
    m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None
    objs = []
    for i in range(n):
        x = center[0] + random.uniform(-spread, spread); y = center[1] + random.uniform(-spread, spread)
        w = random.uniform(0.6, 2.2); h = 22
        bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, center[2] + 6))
        o = bpy.context.object; o.scale = (w, h, 1)
        o.rotation_euler = (math.radians(90) + random.uniform(-0.25, 0.25), random.uniform(-0.2, 0.2), random.uniform(0, math.pi))
        o.data.materials.append(m)
        o.visible_shadow = False; o.visible_diffuse = False; o.visible_glossy = False; o.visible_transmission = False
        # bergoyang pelan
        o.keyframe_insert('rotation_euler', frame=0)
        o.rotation_euler[1] += random.uniform(-0.12, 0.12)
        o.keyframe_insert('rotation_euler', frame=frames)
        objs.append(o)
    return objs

def bubbles(region, count=40, frames=300, seed=7, rmin=0.03, rmax=0.16):
    """region = ((x0,x1),(y0,y1),(z0,z1)); naik pelan sambil bergoyang."""
    random.seed(seed)
    m = bpy.data.materials.new('gelembung'); m.use_nodes = True; nt = m.node_tree; nd = nt.nodes
    p = nd['Principled BSDF']
    p.inputs['Base Color'].default_value = (0.85, 1, 1, 1)
    p.inputs['Transmission Weight'].default_value = 1.0
    p.inputs['Roughness'].default_value = 0.0
    p.inputs['IOR'].default_value = 1.0 / 1.33
    lw = nd.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.25
    em = nd.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.6, 0.95, 1, 1)
    sm = nd.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; sm.inputs[1].default_value = 2.5
    pw = nd.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 3
    nt.links.new(lw.outputs['Facing'], pw.inputs[0]); nt.links.new(pw.outputs[0], sm.inputs[0])
    nt.links.new(sm.outputs[0], em.inputs['Strength'])
    add = nd.new('ShaderNodeAddShader'); nt.links.new(p.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    sh = _fog_wrap(nt, add.outputs[0])
    nt.links.new(sh, nd['Material Output'].inputs['Surface'])
    (x0, x1), (y0, y1), (z0, z1) = region
    out = []
    for i in range(count):
        r = random.uniform(rmin, rmax) * (1 if random.random() < 0.8 else 1.8)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=12,
                                             location=(random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(z0, z1)))
        o = bpy.context.object; bpy.ops.object.shade_smooth()
        o.scale = (1, 1, 0.85)
        o.data.materials.append(m)
        o.visible_shadow = False
        speed = random.uniform(0.25, 0.7) * (0.6 + r * 3)
        o.keyframe_insert('location', frame=0)
        o.location.z += speed * frames / 30
        o.keyframe_insert('location', frame=frames)
        ad = o.animation_data
        for fc in _fcurves(ad.action):
            for k in fc.keyframe_points: k.interpolation = 'LINEAR'
            if fc.array_index in (0, 1):
                nm = fc.modifiers.new('NOISE'); nm.scale = random.uniform(25, 45); nm.strength = 0.25; nm.phase = random.uniform(0, 100)
        out.append(o)
    return out

def specks(region, count=900, frames=300, seed=11):
    """Partikel kecil melayang (marine snow) dalam satu mesh."""
    random.seed(seed)
    bm = bmesh.new()
    (x0, x1), (y0, y1), (z0, z1) = region
    for i in range(count):
        s = random.uniform(0.006, 0.02)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
        off = Vector((random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(z0, z1)))
        bmesh.ops.translate(bm, verts=res['verts'], vec=off)
    me = bpy.data.meshes.new('specks'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('specks', me); bpy.context.collection.objects.link(o)
    m = mat('speck', color=(0.6, 0.9, 1), emit=(0.55, 0.9, 1), emit_str=3.0, rough=0.5)
    o.data.materials.append(m); o.visible_shadow = False
    o.keyframe_insert('location', frame=0); o.location.z += 0.4; o.location.x += 0.3
    o.keyframe_insert('location', frame=frames)
    linearize(o)
    return o

def camera(lens=28):
    bpy.ops.object.camera_add()
    c = bpy.context.object; c.data.lens = lens; c.data.clip_end = 300
    bpy.context.scene.camera = c
    return c

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def cam_path(cam, keys, smooth=True):
    """keys: list of (frame, location, target, lens?)"""
    for k in keys:
        f, loc, tgt = k[0], k[1], k[2]
        cam.location = loc; look_at(cam, tgt)
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
        if len(k) > 3:
            cam.data.lens = k[3]; cam.data.keyframe_insert('lens', frame=f)
    for fc in _fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'; kp.easing = 'AUTO'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'

def xray(name, col=(0.5, 0.95, 1.0), alpha=0.15, rim=2.5, rim_pow=2.0, dim=0.35):
    """Kaca 'ilustrasi': transparan + tepi bercahaya (fresnel). Lebih terbaca daripada kaca asli."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']
    p.inputs['Base Color'].default_value = tuple(c * dim for c in col) + (1,); p.inputs['Roughness'].default_value = 0.05
    tr = n.new('ShaderNodeBsdfTransparent')
    lw = n.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    pw = n.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = rim_pow
    nt.links.new(lw.outputs['Facing'], pw.inputs[0])
    fa = n.new('ShaderNodeMath'); fa.operation = 'MULTIPLY_ADD'; fa.inputs[1].default_value = 1 - alpha; fa.inputs[2].default_value = alpha
    nt.links.new(pw.outputs[0], fa.inputs[0])
    mix = n.new('ShaderNodeMixShader'); nt.links.new(fa.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(p.outputs[0], mix.inputs[2])
    em = n.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*col, 1)
    es = n.new('ShaderNodeMath'); es.operation = 'MULTIPLY'; es.inputs[1].default_value = rim
    nt.links.new(pw.outputs[0], es.inputs[0]); nt.links.new(es.outputs[0], em.inputs['Strength'])
    add = n.new('ShaderNodeAddShader'); nt.links.new(mix.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], n['Material Output'].inputs['Surface'])
    return m


# ------------------------------------------------------------------ pembantu umum
def frames(F):
    s = bpy.context.scene; s.frame_start = 0; s.frame_end = F - 1


def T(sec):
    return int(round(sec * FPS))


def env(F, center=(0, 0, 0), floor_z=None, spread=12, laut=True):
    """Cahaya + sinar + partikel. laut=True menambah dasar laut & gelembung."""
    light_setup()
    if floor_z is not None and laut:
        seabed(F, z=floor_z)
    elif floor_z is not None:
        lantai(floor_z)
    cx, cy, cz = center
    god_rays(center=(cx - 3, cy + 5, cz), n=10 if laut else 6, spread=spread, frames=F)
    if laut:
        bubbles(((cx - 10, cx + 10), (cy - 3, cy + 6), (cz - 1, cz + 5)), count=30, frames=F)
    specks(((cx - 14, cx + 14), (cy - 6, cy + 8), (cz - 2, cz + 6)), frames=F)


def emit_mat(name, col, s, fog=False):
    return mat(name, color=col, emit=col, emit_str=s, fog=fog)


def dof(cam, pts, fstop=2.8):
    bpy.ops.object.empty_add(location=pts[0][1]); e = bpy.context.object
    for f, l in pts:
        e.location = l; e.keyframe_insert('location', frame=f)
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_object = e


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
    cu.bevel_factor_end = 0.0; cu.keyframe_insert('bevel_factor_end', frame=max(0, f0))
    cu.bevel_factor_end = 1.0; cu.keyframe_insert('bevel_factor_end', frame=max(f0 + 1, f1))
    linearize(cu)


_font = None


def font():
    global _font
    if _font is None:
        _font = bpy.data.fonts.load(FONT)
    return _font


def teks3d(body, loc, size=0.6, col=(0.55, 0.95, 1.0), strength=3.0, cam=None, name='label'):
    """Tulisan 3D bercahaya yang selalu menghadap kamera."""
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body[:40]; cu.font = font(); cu.size = size
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.02 * size / 0.6; cu.bevel_depth = 0.006
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (math.radians(90), 0, 0)
    o.data.materials.append(emit_mat(name + '_m', col, strength))
    o.visible_shadow = False
    if cam is not None:
        c = o.constraints.new('DAMPED_TRACK'); c.target = cam; c.track_axis = 'TRACK_Z'
    return o


def muncul(o, f, d=10, skala=None):
    """Animasi muncul: skala 0 -> penuh (sedikit memantul)."""
    s = tuple(skala or o.scale)
    o.scale = (0.001,) * 3; o.keyframe_insert('scale', frame=max(0, f - 1))
    o.scale = tuple(v * 1.12 for v in s); o.keyframe_insert('scale', frame=f + int(d * 0.7))
    o.scale = s; o.keyframe_insert('scale', frame=f + d)


def nyalakan(m, f, s0, s1, d=8):
    """Animasi kekuatan cahaya (emission) pada material buatan mat()/emit_mat()."""
    p = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    inp = p.inputs['Emission Strength']
    inp.default_value = s0; inp.keyframe_insert('default_value', frame=max(0, f - 1))
    inp.default_value = s1 * 1.6; inp.keyframe_insert('default_value', frame=f + d // 2)
    inp.default_value = s1; inp.keyframe_insert('default_value', frame=f + d)


def warna(hexs, default=(0.3, 0.85, 1.0)):
    """'#33ccff' -> warna linear untuk Blender."""
    try:
        h = hexs.strip().lstrip('#')
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)
    except Exception:
        return default


def lantai(z, jauh=22.0):
    """Lantai studio gelap mengilap: bayangan kontak & pantulan. Memudar transparan menjauhi kamera
    supaya tidak ada garis cakrawala yang kaku."""
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, z))
    o = bpy.context.object
    m = bpy.data.materials.new('lantai'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    p = n['Principled BSDF']
    p.inputs['Base Color'].default_value = (0.012, 0.035, 0.06, 1)
    p.inputs['Roughness'].default_value = 0.22; p.inputs['Coat Weight'].default_value = 0.6
    cam = n.new('ShaderNodeCameraData')
    mr = n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = jauh * 0.45
    mr.inputs['From Max'].default_value = jauh
    nt.links.new(cam.outputs['View Distance'], mr.inputs['Value'])
    tr = n.new('ShaderNodeBsdfTransparent')
    mix = n.new('ShaderNodeMixShader')
    nt.links.new(mr.outputs[0], mix.inputs[0]); nt.links.new(p.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], n['Material Output'].inputs['Surface'])
    o.data.materials.append(m)
    return o


def handheld(cam, kuat=0.006):
    """Goyangan kamera halus seperti dipegang tangan (sinematik)."""
    ad = cam.animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad.action):
        if fc.data_path == 'rotation_euler':
            nm = fc.modifiers.new('NOISE'); nm.scale = 45; nm.strength = kuat; nm.phase = fc.array_index * 17.0


SHOTS = ('orbit_low', 'push', 'crane', 'arc_high')


def sinema(cam, F, target, size=3.0, shot='push', ang=30, lens=35, jarak=None):
    """Gerak kamera sinematik di sekitar target. size = perkiraan tinggi benda (untuk jarak)."""
    tx, ty, tz = target
    d = jarak or (2.3 * size + 1.5)
    a0 = math.radians(ang)
    def p(r, h, a):
        return (tx + r * math.sin(a), ty - r * math.cos(a), tz + h)
    if shot == 'orbit_low':
        keys = [(0, p(d, -0.25 * size, a0 - 0.45), (tx, ty, tz + 0.15 * size), lens),
                (F - 1, p(d * 0.92, -0.15 * size, a0 + 0.35), (tx, ty, tz + 0.15 * size), lens)]
    elif shot == 'crane':
        keys = [(0, p(d * 1.05, 1.3 * size, a0), (tx, ty, tz - 0.1 * size), lens),
                (F - 1, p(d * 0.9, 0.15 * size, a0 + 0.2), (tx, ty, tz + 0.05 * size), lens)]
    elif shot == 'arc_high':
        keys = [(0, p(d, 0.8 * size, a0 + 0.6), (tx, ty, tz), lens),
                (F - 1, p(d, 0.6 * size, a0 - 0.5), (tx, ty, tz), lens)]
    else:  # push: dorong masuk pelan
        keys = [(0, p(d * 1.25, 0.35 * size, a0), (tx, ty, tz), lens - 3),
                (F - 1, p(d * 0.85, 0.2 * size, a0 + 0.12), (tx, ty, tz), lens + 3)]
    cam_path(cam, keys)
    handheld(cam)
    dof(cam, [(0, target), (F - 1, target)], 2.8)


def detail(m, skala=18.0, kuat=0.08, kasar=0.15):
    """Tekstur permukaan halus: bump noise + variasi kekasaran (goresan/serat), supaya tidak terlihat 'plastik CG'."""
    nt = m.node_tree; n = nt.nodes
    ps = [x for x in n if x.type == 'BSDF_PRINCIPLED']
    if not ps:
        return m
    p = ps[0]
    tc = n.new('ShaderNodeTexCoord')
    no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = skala; no.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], no.inputs['Vector'])
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = kuat; bump.inputs['Distance'].default_value = 0.02
    nt.links.new(no.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    r0 = p.inputs['Roughness'].default_value
    mr = n.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = max(0.02, r0 - kasar)
    mr.inputs['To Max'].default_value = min(1.0, r0 + kasar)
    nt.links.new(no.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs[0], p.inputs['Roughness'])
    return m
