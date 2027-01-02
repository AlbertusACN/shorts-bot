"""Sora (suara): bacakan tiap adegan dengan suara bahasa Inggris (Microsoft Edge TTS),
sekaligus mencatat waktu tiap kata supaya teks di video bisa menyala kata per kata."""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
from pathlib import Path

import edge_tts

from . import pola

VOICE = os.getenv("TTS_VOICE") or "en-US-AndrewNeural"  # alternatif: en-US-BrianNeural, en-US-AvaNeural, en-GB-RyanNeural
RATE = os.getenv("TTS_RATE") or "+5%"
PITCH = "+0Hz"


def _setelan() -> tuple[str, str]:
    """Kecepatan & nada suara. Pola harian dari sesi belajar (bila ada) menimpa bawaan."""
    p = pola.pengaturan("suara")
    return p.get("rate") or RATE, p.get("pitch") or PITCH
JEDA = 0.22  # detik hening setelah tiap kalimat


def durasi(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def _norm(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


def selaraskan(tokens: list[str], batas: list[tuple[str, float, float]], total: float) -> list[dict]:
    """Cocokkan kata dari naskah dengan waktu kata dari TTS. Kata yang tidak cocok diinterpolasi."""
    waktu: list[tuple[float, float] | None] = [None] * len(tokens)
    j = 0
    for i, tok in enumerate(tokens):
        t = _norm(tok)
        for k in range(j, min(j + 3, len(batas))):  # toleransi sedikit loncatan
            b = _norm(batas[k][0])
            if b and t and (b == t or t.startswith(b) or b.startswith(t)):
                waktu[i] = (batas[k][1], batas[k][1] + batas[k][2])
                j = k + 1
                break
    # Interpolasi berdasarkan panjang huruf untuk yang kosong
    bobot = [max(len(_norm(t)), 1) + 1 for t in tokens]
    i = 0
    while i < len(tokens):
        if waktu[i] is not None:
            i += 1
            continue
        a = i
        while i < len(tokens) and waktu[i] is None:
            i += 1
        mulai = waktu[a - 1][1] if a > 0 else 0.0
        akhir = waktu[i][0] if i < len(tokens) else total
        if akhir <= mulai:
            akhir = mulai + 0.25 * (i - a)
        jumlah = sum(bobot[a:i])
        t0 = mulai
        for k in range(a, i):
            d = (akhir - mulai) * bobot[k] / jumlah
            waktu[k] = (t0, t0 + d)
            t0 += d
    return [{"kata": tok, "mulai": w[0], "akhir": w[1]} for tok, w in zip(tokens, waktu)]


async def _tts(text: str, path: Path) -> list[tuple[str, float, float]]:
    rate, pitch = _setelan()
    com = edge_tts.Communicate(text, VOICE, rate=rate, pitch=pitch, boundary="WordBoundary")
    batas = []
    with open(path, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                batas.append((ch["text"], ch["offset"] / 1e7, ch["duration"] / 1e7))
    return batas


def _ke_wav(src: Path | None, dst: Path, dur_tambah: float, dur_hening: float | None = None):
    """Seragamkan audio jadi WAV 44.1kHz stereo + jeda di belakang."""
    if src is None:
        args = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{dur_hening:.3f}"]
    else:
        args = ["-i", str(src), "-af", f"apad=pad_dur={dur_tambah:.3f}"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-ar", "44100", "-ac", "2",
                    "-c:a", "pcm_s16le", str(dst)], check=True)


def _gabung(wavs: list[Path], out: Path):
    daftar = out.with_suffix(".txt")
    daftar.write_text("".join(f"file '{p.resolve()}'\n" for p in wavs))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(daftar),
                    "-c", "copy", str(out)], check=True)


def run(adegan: list[dict], workdir: Path, on_progress=None, hening: bool = False, min_total: float = 61.0) -> Path:
    """Isi tiap adegan dengan 'mulai', 'durasi', 'kata'. Hasil: satu file narasi.wav."""
    wavs = []
    t = 0.0
    for i, a in enumerate(adegan):
        wav = workdir / f"narasi_{i:02d}.wav"
        if "teks" not in a:  # adegan tanpa suara, mis. hitung mundur
            _ke_wav(None, wav, 0, a["durasi_tetap"])
            a["kata"] = []
        else:
            tokens = a["teks"].split()
            if hening:  # mode uji tanpa internet
                dur = max(1.5, len(tokens) * 0.36)
                _ke_wav(None, wav, 0, dur)
                a["kata"] = selaraskan(tokens, [], dur)
            else:
                mp3 = workdir / f"narasi_{i:02d}.mp3"
                for attempt in range(3):
                    try:
                        batas = asyncio.run(_tts(a["teks"], mp3))
                        break
                    except Exception:  # noqa: BLE001
                        if attempt == 2:
                            raise
                d_suara = durasi(mp3)
                _ke_wav(mp3, wav, JEDA)
                a["kata"] = selaraskan(tokens, batas, d_suara)
        a["mulai"] = t
        a["durasi"] = durasi(wav)
        for k in a["kata"]:
            k["mulai"] += t
            k["akhir"] += t
        t += a["durasi"]
        wavs.append(wav)
        if on_progress:
            on_progress((i + 1) / len(adegan))
    if t < min_total:  # pastikan video minimal 1 menit: tambah kartu penutup
        wav = workdir / "narasi_penutup.wav"
        d = min_total - t + 0.5
        _ke_wav(None, wav, 0, d)
        adegan.append({"jenis": "kartu_akhir", "mulai": t, "durasi": durasi(wav), "kata": []})
        wavs.append(wav)
    out = workdir / "narasi.wav"
    _gabung(wavs, out)
    return out
