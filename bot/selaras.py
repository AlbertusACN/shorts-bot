"""Cocokkan satu MP3 narasi (semua kalimat naskah, berurutan) dengan naskah dan adegan video.

Tanpa pengenalan suara: hanya memakai jeda hening, jumlah suku kata, dan lembah energi suara.
  1. MP3 dipotong jadi segmen bicara (dipisah hening >= 0.12 dtk).
  2. Naskah dipecah jadi frasa (kalimat dipotong di koma, titik dua, elipsis, dll.).
  3. Pemrograman dinamis mencocokkan frasa <-> segmen: satu segmen boleh berisi beberapa frasa
     (pembicara tidak berhenti), satu frasa boleh terbelah jeda (jarang, diberi penalti).
     Durasi tiap pasangan dibandingkan dengan model durasi = a + b * suku_kata (dipas ulang 2 kali).
  4. Kalimat yang diucapkan tanpa jeda di antaranya digabung jadi satu "unit" supaya alirannya tetap alami.
  5. Unit ditempatkan di linimasa: kata kunci (anchor) jatuh tepat di detik kejadian di layar,
     unit lain mengisi di antaranya; bila terlalu padat, unit dipercepat (maks 1.15x).
"""
import math, re
import numpy as np

GAP_MIN = 0.12      # hening minimal yang dihitung sebagai jeda (dtk)
THR_DB = -38.0      # ambang hening relatif terhadap persentil 95 energi
SEP = 0.12          # jarak minimal antar unit di linimasa (dtk)
MAX_SPEED = 1.15


def envelope(y, sr, hop=0.005, win=0.02):
    h = int(hop * sr); w = int(win * sr)
    nfr = max(1, (len(y) - w) // h)
    idx = np.arange(w)[None, :] + h * np.arange(nfr)[:, None]
    e = np.sqrt(np.mean(y[idx] ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(e)
    return db - np.percentile(db, 95), hop


def speech_segments(db, hop):
    sil = db < THR_DB
    segs = []; i = 0; n = len(sil)
    # cari segmen bicara: dipisah hening yang panjangnya >= GAP_MIN
    start = None; j = 0
    while j < n:
        if not sil[j]:
            if start is None: start = j
            j += 1; continue
        k = j
        while k < n and sil[k]: k += 1
        if start is not None and ((k - j) * hop >= GAP_MIN or k >= n):
            segs.append([start * hop, j * hop]); start = None
        j = k
    if start is not None: segs.append([start * hop, n * hop])
    # buang letupan sangat pendek (napas/klik) yang berdiri sendiri
    return [s for s in segs if s[1] - s[0] >= 0.08]


def phrases_from(lines, syl):
    out = []
    for li, L in enumerate(lines):
        toks = L['text'].split(); cur = []
        for t_i, t in enumerate(toks):
            cur.append(t)
            last = t_i == len(toks) - 1
            if last or t.endswith((',', '...', '…', ':', '?', '!', ';')) or (t.endswith('.') and not re.search(r'\d\.$', t)):
                out.append({'line': li, 'toks': cur, 'syl': sum(syl(x) for x in cur), 'end_of_line': last})
                cur = []
    return out


def _align(P, S, a, b):
    n, m = len(P), len(S)
    INF = 1e18
    cost = np.full((n + 1, m + 1), INF); back = {}
    cost[0][0] = 0.0
    sd = [s[1] - s[0] for s in S]

    def dc(actual, syll, k=1):
        exp = k * a + b * syll
        return (math.log(max(0.05, actual) / max(0.05, exp)) / 0.35) ** 2

    for i in range(n + 1):
        for j in range(m + 1):
            c0 = cost[i][j]
            if c0 >= INF: continue
            # k frasa -> 1 segmen
            for k in range(1, 5):
                if i + k > n or j + 1 > m: break
                syll = sum(P[x]['syl'] for x in range(i, i + k))
                pen = 0.0
                for x in range(i, i + k - 1):
                    pen += 0.6 if P[x]['end_of_line'] else 0.35
                c = c0 + dc(sd[j], syll, k) + pen
                if c < cost[i + k][j + 1]:
                    cost[i + k][j + 1] = c; back[(i + k, j + 1)] = (i, j)
            # 1 frasa -> r segmen (ada jeda di tengah frasa)
            for r in range(2, 4):
                if i + 1 > n or j + r > m: break
                span = S[j + r - 1][1] - S[j][0]
                inner = sum(S[x + 1][0] - S[x][1] for x in range(j, j + r - 1))
                c = c0 + dc(span - 0.5 * inner, P[i]['syl']) + 1.5 * (r - 1)
                if c < cost[i + 1][j + r]:
                    cost[i + 1][j + r] = c; back[(i + 1, j + r)] = (i, j)
    if cost[n][m] >= INF:
        raise SystemExit('Narasi tidak bisa dicocokkan dengan naskah (jumlah jeda terlalu sedikit/banyak).')
    pairs = []; ij = (n, m)
    while ij != (0, 0):
        pi = back[ij]; pairs.append(((pi[0], ij[0]), (pi[1], ij[1]))); ij = pi
    return pairs[::-1], cost[n][m]


def _valley(db, hop, t_est, radius):
    """Titik energi terendah di sekitar t_est (dtk)."""
    a = max(0, int((t_est - radius) / hop)); b = min(len(db) - 1, int((t_est + radius) / hop))
    if b <= a: return t_est, 0.0
    seg = np.convolve(db[a:b + 1], np.ones(3) / 3, mode='same')
    k = int(np.argmin(seg))
    depth = max(seg[:k + 1].max() if k > 0 else seg[k], seg[k:].max()) - seg[k]
    return (a + k) * hop, depth


def align(y, sr, lines, syl, log=print):
    db, hop = envelope(y, sr)
    S = speech_segments(db, hop)
    P = phrases_from(lines, syl)
    tot_syl = sum(p['syl'] for p in P); tot_sp = sum(s[1] - s[0] for s in S)
    a, b = 0.0, tot_sp / tot_syl
    for it in range(3):
        pairs, c = _align(P, S, a, b)
        # pas ulang model durasi dari pasangan 1 frasa <-> 1 segmen
        xs, ys = [], []
        for (p0, p1), (s0, s1) in pairs:
            if p1 - p0 == 1 and s1 - s0 == 1:
                xs.append(P[p0]['syl']); ys.append(S[s0][1] - S[s0][0])
        if len(xs) >= 6:
            bb, aa = np.polyfit(xs, ys, 1)
            if bb > 0.03: a, b = max(0.0, min(0.6, aa)), bb
    log(f'  segmen bicara: {len(S)}, frasa: {len(P)}, model durasi: {a:.2f} + {b:.3f} x suku kata, biaya {c:.1f}')
    # waktu tiap frasa
    for (p0, p1), (s0, s1) in pairs:
        t0, t1 = S[s0][0], S[s1 - 1][1]
        if p1 - p0 == 1:
            P[p0]['t'] = [t0, t1]
            P[p0]['inner_gaps'] = [(S[x][1], S[x + 1][0]) for x in range(s0, s1 - 1)]
            continue
        # beberapa frasa dalam satu segmen: belah di lembah energi dekat perkiraan proporsional
        w = [a + b * P[x]['syl'] for x in range(p0, p1)]; tw = sum(w)
        cuts = []; acc = 0
        for x in range(len(w) - 1):
            acc += w[x]
            est = t0 + (t1 - t0) * acc / tw
            tc, depth = _valley(db, hop, est, min(0.25, 0.2 * (t1 - t0)))
            cuts.append(tc if depth > 4 else est)
        bounds = [t0] + cuts + [t1]
        for x, px in enumerate(range(p0, p1)):
            P[px]['t'] = [bounds[x], bounds[x + 1]]; P[px]['inner_gaps'] = []
            P[px]['merged_with_next'] = x < p1 - p0 - 1
    # kata: bagi waktu frasa menurut suku kata, lalu geser batas kata ke lembah energi terdekat
    for p in P:
        pa, pb = p['t']
        gaps_in = p.get('inner_gaps', [])
        speech = (pb - pa) - sum(g1 - g0 for g0, g1 in gaps_in)
        ww = [syl(t) for t in p['toks']]; tot = sum(ww)

        def at(frac):  # waktu bicara -> waktu file (lewati jeda di dalam frasa)
            t = pa + frac * speech
            for g0, g1 in gaps_in:
                if t >= g0: t += g1 - g0
            return t
        edges = [pa]; acc = 0
        for k in range(len(ww) - 1):
            acc += ww[k]
            est = at(acc / tot)
            wd = min(ww[k], ww[k + 1]) * speech / tot
            tc, depth = _valley(db, hop, est, min(0.12, 0.4 * wd))
            t = tc if depth > 3 else est
            edges.append(max(edges[-1] + 0.06, t))
        edges.append(pb)
        p['words'] = [(tok, edges[k], max(edges[k] + 0.06, edges[k + 1])) for k, tok in enumerate(p['toks'])]
    return S, P


def build_units(P, lines):
    """Gabung kalimat yang diucapkan tanpa jeda di antaranya."""
    units = []; cur = None
    for p in P:
        if cur is None:
            cur = {'lines': [p['line']], 'phrases': [p]}
        else:
            if p['line'] not in cur['lines']: cur['lines'].append(p['line'])
            cur['phrases'].append(p)
        if p['end_of_line'] and not p.get('merged_with_next'):
            units.append(cur); cur = None
    if cur: units.append(cur)
    for u in units:
        u['t0'] = u['phrases'][0]['t'][0]; u['t1'] = u['phrases'][-1]['t'][1]
        u['words'] = [w for p in u['phrases'] for w in p['words']]
        u['word_line'] = [p['line'] for p in u['phrases'] for _ in p['words']]
    return units


def place(units, lines, OFF, SCENE_END, DUR, clean, log=print):
    """Tentukan detik mulai + kecepatan tiap unit."""
    U = len(units)
    for u in units:
        u['d'] = u['clip_len']
        u['anchored'] = False
        first = lines[u['lines'][0]]; sc = first['scene']
        u['scene0'] = sc; u['scene1'] = lines[u['lines'][-1]]['scene']
        u['target'] = OFF[sc] + first.get('start', 0.0)
        for li in u['lines']:
            L = lines[li]
            if 'anchor' in L:
                hit = [w for w, l in zip(u['words'], u['word_line']) if l == li and clean(w[0]) == clean(L['anchor'])]
                if hit:
                    u['anchored'] = True; u['anchor_word'] = L['anchor']
                    u['anchor_off'] = hit[0][1] - u['clip_t0']
                    u['target'] = OFF[L['scene']] + L['at'] - u['anchor_off']
                    break
    # mundur: batas mulai paling lambat supaya unit sesudahnya tetap tepat waktu
    nxt = DUR - 0.3
    for k in range(U - 1, -1, -1):
        u = units[k]
        cap = nxt - SEP - u['d']
        cap = min(cap, SCENE_END[u['scene1']] + 0.6 - u['d'])
        if u['anchored']: cap = min(cap, u['target'] + 0.08)
        u['latest'] = cap; nxt = cap
    # maju
    prev_end = -1.0
    for k, u in enumerate(units):
        earliest = max(prev_end + SEP, OFF[u['scene0']] - 0.35, 0.1)
        if u['anchored']:
            s = max(u['target'], earliest)
        else:
            s = max(min(u['target'], u['latest']), earliest)
        room = (units[k + 1]['latest'] - SEP if k + 1 < U else DUR - 0.3) - s
        sp = 1.0
        if u['d'] > room:
            sp = min(MAX_SPEED, u['d'] / max(0.3, room))
            if u['anchored'] and s <= u['target'] + 1e-6:
                # dipercepat: geser mulai supaya kata kunci tetap jatuh tepat di detiknya
                E = s + room; off = u['anchor_off']
                sp = min(MAX_SPEED, max(1.0, (u['d'] - off) / max(0.2, E - u['target'] - off)))
                s = max(earliest, u['target'] + off * (1 - 1 / sp))
        u['start'] = s; u['speed'] = sp; prev_end = s + u['d'] / sp
        late = (s + u['anchor_off'] / sp) - (u['target'] + u['anchor_off']) if u['anchored'] else 0.0
        txt = ' / '.join(lines[i]['text'] for i in u['lines'])
        flag = f'  anchor "{u["anchor_word"]}" telat {late:+.2f}s' if u['anchored'] and abs(late) > 0.05 else ''
        log(f'{k:2d} [{u["scene0"]}] {s:6.2f}-{prev_end:6.2f}s speed {sp:.2f}  {txt}{flag}')
    return units


def run(path, lines, OFF, SCENE_END, DUR, sr, decode, stretch, syl, clean, log=print):
    """MP3 -> daftar unit siap campur: {'start', 'audio', 'words', 'line': {'hl'}, 'speed'}."""
    y = decode(path)
    S, P = align(y, sr, lines, syl, log)
    units = build_units(P, lines)
    log('  pemetaan frasa (detik di MP3):')
    for p in P:
        tag = ' +' if p.get('merged_with_next') else ''
        log(f'    {p["t"][0]:6.2f}-{p["t"][1]:6.2f}  [{p["line"] + 1:2d}] {" ".join(p["toks"])}{tag}')
    nf = int(0.008 * sr)
    for k, u in enumerate(units):
        lo = units[k - 1]['t1'] + 0.01 if k else 0.0
        hi = units[k + 1]['t0'] - 0.01 if k + 1 < len(units) else len(y) / sr
        c0 = max(lo, u['t0'] - 0.04); c1 = min(hi, u['t1'] + 0.12)
        clip = y[int(c0 * sr):int(c1 * sr)].copy()
        clip[:nf] *= np.linspace(0, 1, nf); clip[-nf:] *= np.linspace(1, 0, nf)
        u['clip_t0'] = c0; u['clip'] = clip; u['clip_len'] = len(clip) / sr
    place(units, lines, OFF, SCENE_END, DUR, clean, log)
    placed = []
    for k, u in enumerate(units):
        clip = u['clip']; ws = [(w, a - u['clip_t0'], b - u['clip_t0']) for w, a, b in u['words']]
        if u['speed'] > 1.001:
            clip = stretch(clip, u['speed']); ws = [(w, a / u['speed'], b / u['speed']) for w, a, b in ws]
        hl = [h for li in u['lines'] for h in lines[li].get('hl', [])]
        placed.append({'i': k, 'start': u['start'], 'audio': clip, 'words': ws, 'line': {'hl': hl},
                       'speed': u['speed'], 'lines': u['lines']})
    return placed
