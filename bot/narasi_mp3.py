"""Pakai MP3 narasi buatan pemilik channel (dibuat sendiri di elevenlabs.io) sebagai suara video 3D.

MP3 berisi semua kalimat naskah berurutan. selaras.py mencocokkannya dengan naskah memakai jeda hening,
suku kata, dan lembah energi (tanpa pengenalan suara), lalu file dipotong per adegan dengan waktu tiap kata.
Hasilnya berformat sama dengan suara_el.run: [{"file", "dur", "words": [[kata, mulai, akhir], ...]}].
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

from . import selaras

SR = 44100


def _suku_kata(w: str) -> int:
    c = w.strip('.,!?:;…"\'').lower()
    v = re.findall(r"[aeiouy]+", c)
    return max(1, len(v) - (1 if c.endswith("e") and len(v) > 1 else 0))


def run(mp3: Path, narasi: list[str], workdir: Path) -> list[dict]:
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                                     capture_output=True, check=True).stdout, np.int16).astype(np.float64) / 32768
    lines = [{"text": t} for t in narasi]
    _, P = selaras.align(y, SR, lines, _suku_kata)
    out = workdir / "suara"; out.mkdir(parents=True, exist_ok=True)
    hasil = []
    for li in range(len(lines)):
        ps = [p for p in P if p["line"] == li]
        t0 = max(0.0, ps[0]["t"][0] - 0.04); t1 = ps[-1]["t"][1] + 0.08
        f = out / f"s{li:02d}.wav"
        seg = (np.clip(y[int(t0 * SR):int(t1 * SR)], -1, 1) * 32767).astype(np.int16).tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", str(f)],
                       input=seg, check=True)
        hasil.append({"file": str(f), "dur": round(t1 - t0, 3),
                      "words": [[w, round(a - t0, 3), round(b - t0, 3)] for p in ps for (w, a, b) in p["words"]]})
    return hasil
