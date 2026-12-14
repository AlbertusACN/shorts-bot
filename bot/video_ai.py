"""Mode video AI (opsional, berbayar): ilustrasi tiap adegan dihidupkan jadi klip bergerak.

Aktif bila variabel VIDEO_MODE=ai DAN secret REPLICATE_API_TOKEN ada. Bawaan: mati
(Edo memakai gerakan zoom/geser gratis pada gambar diam).

Pengaturan (GitHub > Settings > Secrets and variables > Actions > Variables):
- VIDEO_MODE      : "ai" untuk menyalakan, kosong/"diam" untuk mematikan.
- VIDEO_MODEL     : model image-to-video di Replicate. Bawaan "wan-video/wan-2.2-i2v-fast".
- VIDEO_RESOLUSI  : "480p" (paling murah) atau "720p". Bawaan "480p".
- VIDEO_AI_MAKS   : batas jumlah adegan yang dihidupkan per video (hemat biaya). Bawaan 16.
Adegan yang gagal dibuat otomatis kembali ke mode gambar diam, jadi video tetap jadi.
"""
from __future__ import annotations

import base64
import io
import os
import time
from pathlib import Path

import requests
from PIL import Image

API = "https://api.replicate.com/v1"
GERAK = ("smooth natural motion, subtle cinematic camera movement, lively animated characters, "
         "consistent style, no text")


def aktif() -> bool:
    return (os.getenv("VIDEO_MODE") or "").strip().lower() == "ai" and bool(os.getenv("REPLICATE_API_TOKEN"))


def _hdr() -> dict:
    return {"Authorization": "Bearer " + os.environ["REPLICATE_API_TOKEN"].strip()}


def _data_uri(img: Path) -> str:
    im = Image.open(img).convert("RGB")
    im.thumbnail((720, 1280))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _mulai(img: Path, visual: str) -> dict:
    model = (os.getenv("VIDEO_MODEL") or "wan-video/wan-2.2-i2v-fast").strip()
    inp = {
        "image": _data_uri(img),
        "prompt": f"{visual.strip().rstrip('.')}. {GERAK}",
        "resolution": (os.getenv("VIDEO_RESOLUSI") or "480p").strip(),
    }
    r = requests.post(f"{API}/models/{model}/predictions", headers=_hdr(), json={"input": inp}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r.json()


def buat(adegan: list[dict], workdir: Path, on_progress=None) -> int:
    """Isi a['video'] (mp4) untuk adegan yang punya gambar. Hasil: jumlah klip yang berhasil."""
    prog = on_progress or (lambda p: None)
    maks = int(os.getenv("VIDEO_AI_MAKS") or 16)
    target = [a for a in adegan if a.get("gambar")][:maks]
    if not target:
        return 0

    # kirim semua sekaligus supaya dikerjakan paralel di Replicate
    jalan: dict[int, dict] = {}
    for i, a in enumerate(target):
        try:
            jalan[i] = _mulai(Path(a["gambar"]), a.get("visual") or "")
        except Exception as e:  # noqa: BLE001
            print(f"[video_ai] adegan {i + 1} gagal dikirim: {str(e)[:160]}")

    berhasil, selesai = 0, set()
    batas = time.time() + 20 * 60
    while len(selesai) < len(jalan) and time.time() < batas:
        for i, pred in jalan.items():
            if i in selesai:
                continue
            try:
                if pred.get("status") not in ("succeeded", "failed", "canceled"):
                    pred = jalan[i] = requests.get(pred["urls"]["get"], headers=_hdr(), timeout=30).json()
                st = pred.get("status")
                if st == "succeeded":
                    out = pred["output"]
                    url = out[0] if isinstance(out, list) else out
                    path = workdir / f"video_{i:02d}.mp4"
                    path.write_bytes(requests.get(url, timeout=120).content)
                    target[i]["video"] = path
                    berhasil += 1
                    selesai.add(i)
                elif st in ("failed", "canceled"):
                    print(f"[video_ai] adegan {i + 1} gagal: {str(pred.get('error'))[:160]}")
                    selesai.add(i)
            except Exception as e:  # noqa: BLE001
                print(f"[video_ai] cek adegan {i + 1} error: {str(e)[:160]}")
        prog(len(selesai) / max(len(target), 1))
        if len(selesai) < len(jalan):
            time.sleep(5)
    print(f"[video_ai] klip bergerak: {berhasil}/{len(target)} adegan (sisanya gambar diam)")
    return berhasil
