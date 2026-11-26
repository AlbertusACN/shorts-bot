"""Efek suara sederhana yang dibuat sendiri (tanpa file berlisensi): tik, ding, pop, whoosh."""
from __future__ import annotations

import math
import random
import wave
from array import array
from pathlib import Path

SR = 44100


def _tik(i: int) -> float:
    t = i / SR
    return math.sin(2 * math.pi * 1250 * t) * math.exp(-t * 60)


def _ding(i: int) -> float:
    t = i / SR
    return (0.6 * math.sin(2 * math.pi * 880 * t) + 0.4 * math.sin(2 * math.pi * 1320 * t)) * math.exp(-t * 5)


def _pop(i: int) -> float:
    t = i / SR
    f = 380 + 5200 * t
    return math.sin(2 * math.pi * f * t) * math.exp(-t * 35)


class _Whoosh:
    def __init__(self):
        self.y = 0.0
        self.rnd = random.Random(7)

    def __call__(self, i: int) -> float:
        t = i / SR
        a = 0.08 + 0.5 * min(t / 0.35, 1)  # filter makin terbuka
        self.y += a * (self.rnd.uniform(-1, 1) - self.y)
        env = math.sin(math.pi * min(t / 0.45, 1))
        return self.y * env


BUNYI = {"tik": (_tik, 0.10, 0.45), "ding": (_ding, 0.9, 0.40), "pop": (_pop, 0.12, 0.30), "whoosh": (None, 0.45, 0.35)}


def buat_track(kejadian: list[tuple[float, str]], total: float, out: Path) -> Path:
    """kejadian: [(detik, nama_bunyi)]. Hasil WAV stereo sepanjang total detik."""
    n = int(total * SR) + SR
    buf = array("f", bytes(4 * n))
    for detik, nama in kejadian:
        fn, panjang, vol = BUNYI[nama]
        if fn is None:
            fn = _Whoosh()
        mulai = int(detik * SR)
        for i in range(int(panjang * SR)):
            if mulai + i >= n:
                break
            buf[mulai + i] += vol * fn(i)
    pcm = array("h", (max(-32767, min(32767, int(s * 32767))) for s in buf for _ in (0, 1)))
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return out
