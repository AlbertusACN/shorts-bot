"""Audio video 3D: narasi ElevenLabs + efek suara yang jatuh pas di ketukan animasi + musik latar sintetis.

Semua efek & musik dibuat dengan matematika (numpy), jadi gratis dan bebas hak cipta.
"""
from __future__ import annotations

import math
import subprocess
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
rng = np.random.default_rng(11)


def t_(d): return np.arange(int(d * SR)) / SR
def flt(x, kind, f, order=2): return sosfilt(butter(order, f, kind, fs=SR, output='sos'), x)
def lp(x, f, o=2): return flt(x, 'lowpass', f, o)
def hp(x, f, o=2): return flt(x, 'highpass', f, o)
def bp(x, f1, f2, o=2): return flt(x, 'bandpass', [f1, f2], o)
def noise(d): return rng.standard_normal(int(d * SR))


def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR; e = np.exp(-np.maximum(t - a, 0) / max(d, 1e-4))
    na = max(1, int(a * SR)); e[:na] = np.linspace(0, 1, na); return e


def fade(x, a=0.01, r=0.05):
    x = x.copy(); na = min(len(x), max(1, int(a * SR))); nr = min(len(x), max(1, int(r * SR)))
    x[:na] *= np.linspace(0, 1, na); x[-nr:] *= np.linspace(1, 0, nr); return x


def sweep(f0, f1, d):
    t = t_(d); f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ------------------------------------------------------------------ efek
def whoosh(d=0.8):
    x = noise(d); n = len(x); out = np.zeros(n); seg = 2048
    for s in range(0, n, seg):
        u = s / n; fc = 300 + 2600 * math.sin(math.pi * u) ** 2
        out[s:s + seg] = bp(x[s:s + seg + 0], max(80, fc * 0.6), min(SR / 2 - 100, fc * 1.4))[:len(out[s:s + seg])]
    return fade(out * np.sin(np.pi * np.linspace(0, 1, n)) ** 2 * 0.6, 0.02, 0.1)


def bell(f, d=1.4):
    t = t_(d); y = np.zeros_like(t)
    for r, dec, a in zip((1, 2.0, 3.0, 4.16), (1.0, 0.6, 0.4, 0.25), (1, 0.5, 0.3, 0.2)):
        y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (d * dec * 0.35))
    return fade(y / 2.0, 0.002, 0.1)


def pop():
    t = t_(0.18); f = 900 * np.exp(-t * 18) + 220
    return fade(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22) * 0.9, 0.001, 0.03)


def thud(d=0.6):
    t = t_(d); y = np.sin(2 * np.pi * (60 + 50 * np.exp(-t * 15)) * t) * np.exp(-t * 7)
    return fade(y + lp(noise(d), 300) * np.exp(-t * 20) * 0.3, 0.002, 0.05)


def build():
    """Bunyi 'tok-tok' membangun (kayu/logam ringan)."""
    out = np.zeros(int(0.5 * SR))
    for k, f in enumerate((520, 680)):
        t = t_(0.18); y = bp(noise(0.18), f, f * 2.2) * np.exp(-t * 40) * 1.6 + np.sin(2 * np.pi * f * t) * np.exp(-t * 30) * 0.4
        s = int(k * 0.12 * SR); out[s:s + len(y)] += y
    return out


def riser(d=1.5, f0=200, f1=1400):
    y = sweep(f0, f1, d) * 0.3 + bp(noise(d), 800, 5000) * 0.25
    return fade(y * np.linspace(0, 1, len(y)) ** 2, 0.05, 0.03)


def boom(d=1.8):
    t = t_(d); y = np.sin(2 * np.pi * np.cumsum(70 * (32 / 70) ** (t / d)) / SR) * np.exp(-t * 2.5)
    return fade(y + lp(noise(d), 150) * np.exp(-t * 4) * 0.5, 0.003, 0.2)


def alarm():
    out = np.zeros(int(0.9 * SR))
    for k in range(2):
        t = t_(0.22); y = np.sign(np.sin(2 * np.pi * 740 * t)) * 0.25 + np.sin(2 * np.pi * 555 * t) * 0.3
        y = lp(y, 2500) * env(len(t), 0.005, 0.12)
        s = int(k * 0.3 * SR); out[s:s + len(y)] += y
    return out


def buzz(d=2.0):
    t = t_(d); f = 210 + 30 * np.sin(2 * np.pi * 7 * t) + 15 * np.sin(2 * np.pi * 13.3 * t)
    y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.15
    return fade(lp(y, 1800) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * t) ** 2), 0.3, 0.4)


def shimmer(base=1046.5, n=5, gap=0.05):
    out = np.zeros(int((n * gap + 1.4) * SR))
    for k in range(n):
        b = bell(base * 2 ** ((k * 3 % 12) / 12), 1.2); s = int(k * gap * SR); out[s:s + len(b)] += b * 0.5
    return out


def stream(d, rate=12, fmin=1400, fmax=3600):
    out = np.zeros(int(d * SR))
    for s in np.sort(rng.uniform(0, d - 0.1, int(rate * d))):
        f = rng.uniform(fmin, fmax); t = t_(0.05)
        y = np.sin(2 * np.pi * f * t) * np.exp(-t * 90); i = int(s * SR); out[i:i + len(y)] += y * 0.35
    return out


def tick():
    t = t_(0.04); return bp(noise(0.04), 2000, 6000) * np.exp(-t * 150)


# ------------------------------------------------------------------ musik
def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)


def pad(notes, d):
    t = t_(d); y = np.zeros_like(t)
    for m in notes:
        for det in (-0.06, 0.0, 0.06):
            y += 2 * ((mtof(m + det) * t + rng.uniform(0, 1)) % 1.0) - 1
    return fade(lp(y, 900, 2) / (len(notes) * 3), min(1.2, d / 3), min(1.5, d / 3))


def pluck(f, d=1.0, decay=0.996):
    Np = max(2, int(SR / f)); n = int(d * SR)
    y = np.zeros(n + Np + 1); y[:Np + 1] = lp(rng.uniform(-1, 1, Np + 1), 4000)
    for s in range(Np + 1, n + Np + 1, Np):
        e = min(s + Np, n + Np + 1)
        y[s:e] = decay * 0.5 * (y[s - Np:e - Np] + y[s - Np - 1:e - Np - 1])
    return fade(y[Np + 1:Np + 1 + n], 0.002, 0.2)


class Bus:
    def __init__(self, n): self.L = np.zeros(n); self.R = np.zeros(n); self.n = n

    def add(self, sig, t, gain=1.0, pan=0.0):
        s = int(t * SR)
        if s >= self.n or len(sig) == 0: return
        if s < 0: sig = sig[-s:]; s = 0
        e = min(self.n, s + len(sig)); sig = sig[:e - s]
        a = (pan + 1) * math.pi / 4
        self.L[s:e] += sig * gain * math.cos(a); self.R[s:e] += sig * gain * math.sin(a)


def _decode(path):
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.int16).astype(np.float64) / 32768


def _efek_adegan(sfx, a, sedih):
    t0 = a['mulai']; dur = a['durasi']; tpl = a['template']
    p = a['params']; beats = [b for b in (a.get('_beats') or []) if b is not None]
    if t0 > 0.1:
        sfx.add(whoosh(0.8), t0 - 0.45, 0.35, pan=rng.uniform(-0.4, 0.4))
    if tpl == 'diorama':
        for k, b in enumerate(beats):
            sfx.add(pop(), t0 + b, 0.45, pan=rng.uniform(-0.3, 0.3))
            sfx.add(build(), t0 + b + 0.12, 0.35)
            sfx.add(bell(1318.5 if k % 2 else 1568, 1.0), t0 + b + 0.25, 0.12)
        pr = p.get('problem')
        if isinstance(pr, dict):
            tb = pr.get('_beat') if pr.get('_beat') is not None else dur * 0.25
            sfx.add(alarm(), t0 + tb, 0.35)
            if (pr.get('kind') or '') in ('flies', 'pests'):
                sfx.add(buzz(max(1.0, dur - tb - 0.3)), t0 + tb + 0.2, 0.25)
            if (pr.get('kind') or '') in ('flood', 'water', 'rain'):
                sfx.add(lp(noise(max(1.0, dur - tb)), 1200) * 0.2, t0 + tb, 0.4)
        elif beats:
            sfx.add(shimmer(1046.5, 4), t0 + beats[-1] + 0.5, 0.18)
        num = p.get('number')
        if isinstance(num, dict):
            end = num.get('_beat') if num.get('_beat') is not None else dur * 0.55
            st0 = max(0.3, end - 1.6)
            sfx.add(riser(max(0.6, end - st0)), t0 + st0, 0.25)
            for k in range(int((end - st0) * 14)):
                sfx.add(tick(), t0 + st0 + k / 14, 0.22)
            sfx.add(boom(), t0 + end, 0.4); sfx.add(bell(1568, 1.6), t0 + end, 0.22)
        ef = p.get('effect')
        if isinstance(ef, dict):
            te = ef.get('_beat') if ef.get('_beat') is not None else dur * 0.2
            kind = (ef.get('kind') or '')
            if kind in ('water', 'rain', 'flow'):
                sfx.add(stream(max(1.0, dur - te - 0.2), 18, 2500, 5000), t0 + te, 0.15)
            else:
                sfx.add(shimmer(784, 6, 0.09), t0 + te, 0.2)
    elif tpl == 'counter':
        end = beats[0] if beats else dur * 0.55
        sfx.add(riser(max(0.6, end - 0.3)), t0 + 0.3, 0.3)
        for k in range(int((end - 0.3) * 14)):
            sfx.add(tick(), t0 + 0.3 + k / 14, 0.25)
        sfx.add(boom(), t0 + end, 0.45); sfx.add(bell(1568, 1.6), t0 + end, 0.25)
    elif tpl in ('layers', 'steps', 'compare', 'globe', 'hero', 'one_take'):
        for k, b in enumerate(beats):
            sfx.add(bell([1046.5, 1174.7, 1318.5, 1568, 1760, 2093][k % 6], 1.0), t0 + b, 0.2, pan=-0.5 + k * 0.25)
            sfx.add(pop(), t0 + b, 0.25)
    elif tpl == 'flow':
        sfx.add(stream(max(1.0, dur - 0.4)), t0 + 0.2, 0.18)
    elif tpl == 'swarm':
        sfx.add(shimmer(784, 6, 0.09), t0 + 0.3, 0.2)


def buat(rencana: dict, out_wav: str):
    total = rencana['total']; n = int((total + 0.5) * SR)
    voice, sfx, send, music = Bus(n), Bus(n), Bus(n), Bus(n)
    for a in rencana['adegan']:
        voice.add(_decode(a['audio']), a['audio_mulai'], 1.0)
        _efek_adegan(sfx, a, False)
    # musik: akor tenang, petikan masuk setelah hook, gelap saat ada masalah
    BEAT = 60 / 92; BAR = BEAT * 8
    PROG = [[57, 60, 64, 71], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 69]]
    masalah = [(a['mulai'], a['mulai'] + a['durasi']) for a in rencana['adegan']
               if isinstance(a['params'].get('problem'), dict)]
    for c in range(int(total / BAR) + 1):
        t0 = c * BAR; ch = PROG[c % 4]
        gelap = any(s - 0.3 <= t0 + BAR / 2 < e for s, e in masalah)
        if gelap: ch = [45, 48, 52, 53]
        music.add(pad(ch, BAR + 1.5), t0, 0.5 if not gelap else 0.32)
        if c >= 1 and not gelap:
            arp = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12, ch[1] + 12, ch[2] + 12, ch[3] + 12]
            for i in range(16):
                music.add(pluck(mtof(arp[i % 8]), 1.0), t0 + i * BEAT / 2, 0.14 * (1.0 if i % 2 == 0 else 0.7), pan=0.35 * math.sin(i))
        if c >= 2:
            for i in range(0, 8, 2):
                tb = t_(BEAT * 1.6)
                music.add(np.sin(2 * np.pi * mtof(PROG[c % 4][0] - 24) * tb) * env(len(tb), 0.01, 0.35), t0 + i * BEAT, 0.2)
    # reverb ringan untuk efek
    k = int(2.0 * SR); tt = np.arange(k) / SR
    irL = lp(rng.standard_normal(k), 5000) * np.exp(-tt * 5.5); irL /= np.abs(irL).sum() / 30
    irR = lp(rng.standard_normal(k), 5000) * np.exp(-tt * 5.5); irR /= np.abs(irR).sum() / 30
    sL = sfx.L + fftconvolve(sfx.L, irL)[:n] * 0.25; sR = sfx.R + fftconvolve(sfx.R, irR)[:n] * 0.25
    # ducking: musik turun saat narasi bicara
    v = np.abs(voice.L) + np.abs(voice.R)
    ve = lp(v, 4, 1); ve /= max(ve.max(), 1e-9)
    duck = 1.0 - 0.55 * np.clip(ve * 3, 0, 1)
    mL = lp(music.L, 6000) * duck; mR = lp(music.R, 6000) * duck
    L = voice.L * 1.0 + sL * 0.8 + mL * 0.45; R = voice.R * 1.0 + sR * 0.8 + mR * 0.45
    fo = int(1.2 * SR); L[-fo:] *= np.linspace(1, 0, fo); R[-fo:] *= np.linspace(1, 0, fo)
    st = np.stack([L, R], 1); pk = np.abs(st).max() or 1
    st = np.tanh(st / pk * 1.4) / np.tanh(1.4) * 0.9
    with wave.open(out_wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    return out_wav
