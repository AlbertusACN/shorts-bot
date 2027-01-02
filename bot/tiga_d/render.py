"""Bangun satu adegan 3D dari rencana lalu render sebagian frame-nya (dijalankan di Python Blender/bpy).

Pakai: python -m bot.tiga_d.render <rencana.json> <indeks_adegan> <frame_awal> <frame_akhir> <folder_keluar>
Contoh uji cepat satu gambar: ... --cepat (sampel lebih sedikit, resolusi kecil)
"""
import json, os, sys, time, traceback

import bpy

from . import gaya, template


def _hitung(scene, f):
    info = scene.get('penghitung')
    if not info:
        return
    d = json.loads(info)
    o = bpy.data.objects.get(d['obj'])
    if not o:
        return
    u = min(1.0, max(0.0, (f - d['f0']) / max(1, d['f1'] - d['f0'])))
    u = 1 - (1 - u) ** 3  # melambat di akhir
    v = d['value'] * u
    teks = f"{v:,.{d['decimals']}f}"
    o.data.body = f"{d['prefix']}{teks}{d['suffix']}"


def bangun(adegan, tema):
    p = dict(adegan.get('params') or {})
    p['_tema'] = tema
    for k in ('_beats', '_dunia'):
        if k in adegan:
            p[k] = adegan[k]
    F = int(adegan['frames'])
    nama = adegan.get('template', 'hero')
    fn = template.TEMPLATES.get(nama, template.hero)
    gaya.FOG_DENS = 0.035
    try:
        fn(F, p)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print(f'[render] template {nama} gagal, pakai hero', flush=True)
        gaya.FOG_DENS = 0.035
        template.hero(F, {'_tema': tema, 'object': p.get('object') or {'preset': 'globe'}})
    return F


def render_bagian(rencana, idx, f0, f1, out, cepat=False):
    adegan = rencana['adegan'][idx]
    template.SAMPLES = 4 if cepat else int(rencana.get('samples', 8))
    gaya.FPS = int(rencana.get('fps', 24))
    F = bangun(adegan, rencana.get('tema', 'laut'))
    s = bpy.context.scene
    s.render.fps = gaya.FPS
    s.render.resolution_percentage = 40 if cepat else int(rencana.get('resolusi_persen', 80))
    for f in range(f0, min(f1, F - 1) + 1):
        p = os.path.join(out, f'a{idx:02d}_f{f:04d}.jpg')
        if os.path.exists(p):
            continue
        t = time.time()
        s.frame_set(f)
        _hitung(s, f)
        s.render.filepath = p
        bpy.ops.render.render(write_still=True)
        print(f'[render] adegan {idx} frame {f}/{F - 1} {time.time() - t:.1f}s', flush=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cepat = '--cepat' in sys.argv
    rencana = json.load(open(args[0]))
    if '--job' in sys.argv:  # render semua bagian milik satu komputer
        job, out = int(args[1]), args[2]
        os.makedirs(out, exist_ok=True)
        for b in rencana['potongan'][job]['bagian']:
            render_bagian(rencana, b['adegan'], b['f0'], b['f1'], out, cepat)
        return
    idx, f0, f1, out = int(args[1]), int(args[2]), int(args[3]), args[4]
    os.makedirs(out, exist_ok=True)
    render_bagian(rencana, idx, f0, f1, out, cepat)


if __name__ == '__main__':
    main()
