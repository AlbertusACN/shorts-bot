"""Sora versi ElevenLabs: narasi bahasa Inggris per adegan + waktu tiap kata (untuk subtitle & ketukan animasi).

Butuh secret ELEVENLABS_API_KEY. Suara default "Max" (Elearning and Documentary); bisa diganti lewat
variabel ELEVENLABS_VOICE (nama) atau ELEVENLABS_VOICE_ID.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path

import requests

API = "https://api.elevenlabs.io"
MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")
NAMA_SUARA = os.getenv("ELEVENLABS_VOICE", "Max")
SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True, "speed": 1.0}


def _h():
    k = os.getenv("ELEVENLABS_API_KEY")
    if not k:
        raise RuntimeError("Secret ELEVENLABS_API_KEY belum diisi di GitHub.")
    return {"xi-api-key": k, "Content-Type": "application/json"}


def _api(method, path, **kw):
    r = requests.request(method, API + path, headers=_h(), timeout=180, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"ElevenLabs {path}: HTTP {r.status_code} {r.text[:300]}")
    return r.json()


def pilih_suara() -> str:
    vid = os.getenv("ELEVENLABS_VOICE_ID")
    if vid:
        return vid
    nama = NAMA_SUARA.lower()
    # 1. suara yang sudah ada di akun (My Voices)
    try:
        vs = _api("GET", "/v2/voices", params={"search": NAMA_SUARA, "page_size": 50}).get("voices", [])
    except RuntimeError:
        vs = _api("GET", "/v1/voices").get("voices", [])
    cocok = [v for v in vs if v["name"].lower().startswith(nama)]
    cocok.sort(key=lambda v: ("documentary" not in v["name"].lower(), len(v["name"])))
    if cocok:
        print(f"[suara] pakai suara akun: {cocok[0]['name']}")
        return cocok[0]["voice_id"]
    # 2. perpustakaan suara publik -> tambahkan ke akun
    sv = _api("GET", "/v1/shared-voices", params={"search": f"{NAMA_SUARA} documentary", "page_size": 20}).get("voices", [])
    sv = [v for v in sv if v.get("name", "").lower().startswith(nama)] or sv
    if sv:
        v = sv[0]
        _api("POST", f"/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}", json={"new_name": v["name"][:60]})
        print(f"[suara] suara publik ditambahkan ke akun: {v['name']}")
        return v["voice_id"]
    raise RuntimeError(f"Suara '{NAMA_SUARA}' tidak ditemukan di ElevenLabs.")


def kata_dari(al: dict) -> list[list]:
    """Huruf -> kata: [[kata, mulai, selesai], ...]"""
    out, cur, ws, we = [], "", 0.0, 0.0
    for c, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            if cur:
                out.append([cur, ws, we]); cur = ""
            continue
        if not cur:
            ws = a
        cur += c; we = b
    if cur:
        out.append([cur, ws, we])
    return out


def durasi(path: Path) -> float:
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(o.stdout.strip())


def _hening(teks: str, path: Path) -> dict:
    """Mode uji tanpa API: audio hening + perkiraan waktu kata (≈ 2.6 kata/detik)."""
    kata = teks.split(); t = 0.0; words = []
    for w in kata:
        d = 0.12 + 0.055 * len(w)
        words.append([w, t, t + d]); t += d + 0.05
        if w[-1] in ".,!?;:":
            t += 0.25
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{t + 0.2:.2f}",
                    "-q:a", "4", str(path)], check=True)
    return {"file": str(path), "dur": t + 0.2, "words": words}


def run(narasi: list[str], workdir: Path, hening: bool = False, on_progress=None) -> list[dict]:
    out_dir = workdir / "suara"; out_dir.mkdir(parents=True, exist_ok=True)
    hasil = []
    vid = None if hening else pilih_suara()
    for i, teks in enumerate(narasi):
        mp3 = out_dir / f"n{i:02d}.mp3"
        if hening:
            hasil.append(_hening(teks, mp3))
        else:
            body = {"text": teks, "model_id": MODEL, "voice_settings": SETTINGS}
            if i > 0:
                body["previous_text"] = narasi[i - 1]
            if i + 1 < len(narasi):
                body["next_text"] = narasi[i + 1]
            res = _api("POST", f"/v1/text-to-speech/{vid}/with-timestamps", json=body,
                       params={"output_format": "mp3_44100_128"})
            mp3.write_bytes(base64.b64decode(res["audio_base64"]))
            al = res.get("alignment") or res.get("normalized_alignment")
            words = kata_dari(al)
            hasil.append({"file": str(mp3), "dur": durasi(mp3), "words": words})
        if on_progress:
            on_progress((i + 1) / len(narasi))
    (out_dir / "waktu.json").write_text(json.dumps(hasil, indent=1))
    return hasil
