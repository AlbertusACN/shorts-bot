"""Render sebagian frame dari .blend untuk uji kecepatan.
Pakai: python render_potong.py <nama> <engine: cycles|eevee> <frame_awal> <jumlah>"""
import bpy, sys, os, time
nama, engine, f0, n = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
bpy.ops.wm.open_mainfile(filepath=f'/tmp/fo/{nama}.blend')
s = bpy.context.scene
s.render.resolution_percentage = 80
if engine == 'eevee':
    s.render.engine = 'BLENDER_EEVEE'
    try:
        s.eevee.taa_render_samples = 16
    except Exception as e:
        print('eevee setting', e)
d = f'/tmp/fo/out_{nama}_{engine}'; os.makedirs(d, exist_ok=True)
waktu = []
for f in range(f0, min(f0 + n, s.frame_end + 1)):
    t = time.time()
    s.frame_set(f); s.render.filepath = f'{d}/f_{f:04d}.jpg'
    bpy.ops.render.render(write_still=True)
    waktu.append(time.time() - t)
    print(f'FRAME {f} {waktu[-1]:.1f}s', flush=True)
rata = sum(waktu[1:]) / max(1, len(waktu) - 1)
line = f'| {nama} | {engine} | {len(waktu)} | {waktu[0]:.1f} | {rata:.1f} | {s.frame_end - s.frame_start + 1} |'
print(line)
with open(os.environ.get('GITHUB_STEP_SUMMARY', '/dev/null'), 'a') as fh:
    fh.write('| adegan | mesin | frame | frame pertama (s) | rata-rata (s/frame) | total frame adegan |\n|---|---|---|---|---|---|\n' + line + '\n')
