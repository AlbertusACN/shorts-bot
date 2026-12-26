"""Perencana: gabungkan naskah Nara + waktu suara Sora jadi rencana render 3D.

- Durasi tiap adegan mengikuti panjang narasinya (tanpa memotong suara).
- Ketukan animasi (benda muncul, lapisan menyala, angka berhenti) jatuh tepat saat kata kuncinya diucapkan.
- Diorama: benda dari tahap sebelumnya dibawa terus, jadi 'dunia' tumbuh dari adegan ke adegan.
- Membagi frame jadi potongan untuk dirender paralel oleh banyak komputer GitHub.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

FPS = 24
JEDA = 0.35          # detik jeda setelah tiap adegan
EKOR = 1.6           # detik tambahan di akhir video
MAKS_JOB = 20        # komputer render paralel (batas gratis GitHub 20)
MIN_POTONG = 50      # frame minimum per potongan


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _cari(words: list, kunci: str, mulai: int) -> tuple[float | None, int]:
    k = _norm(kunci.split()[0]) if kunci.strip() else ""
    if not k:
        return None, mulai
    for j in range(mulai, len(words)):
        w = _norm(words[j][0])
        if w == k or (len(k) > 3 and (w.startswith(k) or k.startswith(w) and len(w) > 3)):
            return words[j][1], j + 1
    return None, mulai


def _ketukan(words: list, focus: list[str], n: int) -> list:
    out, j = [], 0
    for i in range(n):
        t = None
        if i < len(focus):
            t, j = _cari(words, focus[i], j)
        out.append(t)
    return out


def jumlah_ketukan(tpl: str, p: dict) -> int:
    if tpl == 'diorama':
        return (len(p.get('add') or []) + (1 if p.get('problem') else 0) + (1 if p.get('number') else 0)
                + (1 if p.get('effect') else 0))
    if tpl == 'layers':
        return len(p.get('layers') or [])
    if tpl == 'steps':
        return len(p.get('steps') or [])
    if tpl == 'compare':
        return len(p.get('items') or [])
    if tpl == 'globe':
        return len(p.get('connections') or []) or max(0, len(p.get('points') or []) - 1)
    if tpl in ('hero', 'one_take'):
        return len(p.get('labels') or []) or 1
    return 1


def buat(naskah: dict, suara: list[dict]) -> dict:
    adegan, t, dunia, tanah = [], 0.0, [], 'grass'
    tema = 'laut' if naskah.get('theme') == 'ocean' else 'studio'
    cam = 35
    scenes = naskah['scenes']
    world = naskah.get('world') if isinstance(naskah.get('world'), list) and naskah.get('world') else None
    f_awal, prev, hidden = 0, None, []
    for i, (sc, sv) in enumerate(zip(scenes, suara)):
        dur = sv['dur'] + (EKOR if i == len(scenes) - 1 else JEDA)
        if i == 0:
            dur += 0.25  # sedikit napas sebelum suara mulai
        frames = max(int(math.ceil(dur * FPS)), FPS)
        tpl = 'one_take' if world else (sc.get('template') or 'hero')
        p = dict(sc.get('params') or {})
        if world:  # one take: satu dunia, kamera menyambung dari adegan sebelumnya
            p.update({'_world': world, '_prev': prev, '_f_awal': f_awal, '_hidden': list(hidden)})
            prev = {k: p.get(k) for k in ('focus', 'shot', 'angle')}
            if p.get('reveal'):
                hidden.append(p['reveal'])
            f_awal += frames
        lead = 0.25 if i == 0 else 0.0
        words = [[w, a + lead, b + lead] for w, a, b in sv['words']]
        n = jumlah_ketukan(tpl, p)
        beats = _ketukan(words, sc.get('focus_words') or [], n)
        a = {'template': tpl, 'frames': frames, 'focus_words': sc.get('focus_words') or [], 'mulai': round(t, 3), 'durasi': round(frames / FPS, 3),
             'narasi': sc['narration'], 'words': words, 'audio': sv['file'], 'audio_mulai': round(t + lead, 3),
             'sfx': sc.get('sfx', 'auto'), 'params': p}
        p['_shot'] = ['push', 'orbit_low', 'crane', 'arc_high'][i % 4]
        p['_ang'] = [30, -25, 15, -35][i % 4]
        if tpl == 'diorama':
            tanah = p.get('ground') or tanah
            p['ground'] = tanah
            k = len(p.get('add') or [])
            a['_beats'] = beats[:k]
            for key in ('problem', 'number', 'effect'):
                if p.get(key) and isinstance(p[key], dict):
                    p[key]['_beat'] = beats[k] if len(beats) > k else None
                    k += 1
            a['_dunia'] = [d for d in dunia]
            p['_cam_angle'] = cam
            cam = -cam if cam > 0 else abs(cam) + 5  # ganti sisi supaya tidak monoton
            hapus = set(p.get('remove') or [])
            dunia = [d for d in dunia if d.get('id') not in hapus] + [x for x in (p.get('add') or []) if isinstance(x, dict)]
        else:
            a['_beats'] = beats
        adegan.append(a)
        t += frames / FPS
    # hook 'Selamat, kamu sudah punya ...': tampilkan diorama versi akhir sebagai cuplikan
    for a in adegan:
        if a['template'] == 'diorama' and a['params'].get('show_final'):
            a['_dunia'] = [d for d in dunia]
            a['params']['add'] = []
    for a in adegan:
        if a['template'] == 'one_take':
            a['params']['_total'] = f_awal
    rencana = {'fps': FPS, 'tema': tema, 'samples': 8, 'resolusi_persen': 150, 'fps_keluar': 60, 'total': round(t, 3), 'adegan': adegan}
    rencana['potongan'] = potong(adegan)
    return rencana


def potong(adegan: list[dict]) -> list[dict]:
    total = sum(a['frames'] for a in adegan)
    ukuran = max(MIN_POTONG, math.ceil(total / MAKS_JOB))
    out = []
    for i, a in enumerate(adegan):
        n = max(1, round(a['frames'] / ukuran))
        step = math.ceil(a['frames'] / n)
        for f0 in range(0, a['frames'], step):
            out.append({'adegan': i, 'f0': f0, 'f1': min(a['frames'], f0 + step) - 1})
    # gabungkan sampai muat batas job: render tiap job bisa memuat beberapa potongan berurutan
    while len(out) > MAKS_JOB:
        k = min(range(len(out) - 1), key=lambda j: (out[j]['f1'] - out[j]['f0']) + (out[j + 1]['f1'] - out[j + 1]['f0']))
        a, b = out[k], out[k + 1]
        gab = {'bagian': (a.get('bagian') or [a]) + (b.get('bagian') or [b])}
        out[k:k + 2] = [gab | {'adegan': -1, 'f0': 0, 'f1': sum(x['f1'] - x['f0'] + 1 for x in gab['bagian']) - 1}]
    for j, c in enumerate(out):
        c['job'] = j
        c.setdefault('bagian', [{'adegan': c['adegan'], 'f0': c['f0'], 'f1': c['f1']}])
    return [{'job': c['job'], 'bagian': c['bagian']} for c in out]


def simpan(rencana: dict, path: Path):
    path.write_text(json.dumps(rencana, ensure_ascii=False, indent=1))


def matrix(rencana: dict) -> str:
    return json.dumps({'job': [c['job'] for c in rencana['potongan']]})
