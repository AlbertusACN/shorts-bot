"""Pembuat ilustrasi AI untuk setiap adegan (dipakai Edo si editor).

Penyedia gambar diatur lewat variabel IMAGE_PROVIDER:
- "pollinations" (bawaan): gratis, tanpa kunci. Token opsional POLLINATIONS_TOKEN untuk antrean lebih cepat.
- "replicate": model FLUX schnell, perlu REPLICATE_API_TOKEN, sekitar Rp 50 per gambar.
Kalau penyedia gagal, Edo memakai foto stok Pexels (PEXELS_API_KEY), lalu latar warna polos.
"""
from __future__ import annotations

import os
import random
import time
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
GAYA = os.getenv("IMAGE_STYLE") or (
    "flat 2D vector cartoon, educational explainer animation style, simple cute characters with round heads "
    "and dot eyes, thick clean shapes, minimal shading, soft warm pastel colors, simple uncluttered background, "
    "vertical composition, no text, no letters, no watermark"
)
PENYEDIA = (os.getenv("IMAGE_PROVIDER") or "pollinations").lower()


def _prompt(visual: str) -> str:
    from . import pola
    tambahan = pola.pengaturan("editor").get("gaya_tambahan", "")
    gaya = f"{GAYA}, {tambahan}" if tambahan else GAYA
    return f"{visual.strip().rstrip('.')}. Style: {gaya}"


def _simpan(data: bytes, path: Path) -> Path:
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    img = Image.open(tmp).convert("RGB")
    if img.width < 400:
        raise ValueError("gambar terlalu kecil")
    img = _isi_bingkai(img)
    img.save(path, quality=92)
    tmp.unlink(missing_ok=True)
    return path


def _isi_bingkai(img: Image.Image) -> Image.Image:
    """Pastikan 1080x1920. Gambar yang tidak vertikal diletakkan di atas versi buram dirinya."""
    r = img.width / img.height
    if abs(r - W / H) < 0.03:
        return img.resize((W, H), Image.LANCZOS)
    latar = img.copy()
    s = max(W / latar.width, H / latar.height)
    latar = latar.resize((int(latar.width * s) + 1, int(latar.height * s) + 1), Image.LANCZOS)
    latar = latar.crop(((latar.width - W) // 2, (latar.height - H) // 2, (latar.width - W) // 2 + W,
                        (latar.height - H) // 2 + H)).filter(ImageFilter.GaussianBlur(40))
    s = min(W / img.width, H / img.height)
    depan = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    latar.paste(depan, ((W - depan.width) // 2, (H - depan.height) // 2))
    return latar


def _pollinations(visual: str, seed: int) -> bytes:
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(_prompt(visual))
    params = {"width": W, "height": H, "model": os.getenv("POLLINATIONS_MODEL", "flux"),
              "seed": seed, "nologo": "true", "enhance": "false", "safe": "true"}
    headers = {}
    if os.getenv("POLLINATIONS_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["POLLINATIONS_TOKEN"]
    r = requests.get(url, params=params, headers=headers, timeout=180)
    r.raise_for_status()
    if not r.headers.get("content-type", "").startswith("image/"):
        raise ValueError("jawaban bukan gambar")
    return r.content


def _replicate(visual: str, seed: int) -> bytes:
    r = requests.post(
        "https://api.replicate.com/v1/models/black-forest-labs/flux-schnell/predictions",
        headers={"Authorization": "Bearer " + os.environ["REPLICATE_API_TOKEN"], "Prefer": "wait"},
        json={"input": {"prompt": _prompt(visual), "aspect_ratio": "9:16", "seed": seed,
                        "output_format": "jpg", "output_quality": 92, "num_outputs": 1}},
        timeout=120,
    )
    r.raise_for_status()
    pred = r.json()
    for _ in range(40):  # tunggu bila belum selesai
        if pred.get("status") == "succeeded":
            break
        if pred.get("status") in ("failed", "canceled"):
            raise RuntimeError(pred.get("error") or "replicate gagal")
        time.sleep(2)
        pred = requests.get(pred["urls"]["get"], timeout=30,
                            headers={"Authorization": "Bearer " + os.environ["REPLICATE_API_TOKEN"]}).json()
    out = pred["output"]
    return requests.get(out[0] if isinstance(out, list) else out, timeout=60).content


def _pexels_foto(kata_kunci: str) -> bytes:
    key = os.environ["PEXELS_API_KEY"]
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key},
                     params={"query": kata_kunci, "orientation": "portrait", "per_page": 5}, timeout=30)
    r.raise_for_status()
    foto = r.json().get("photos", [])
    if not foto:
        raise ValueError("tidak ada foto")
    pilih = random.choice(foto[:3])
    return requests.get(pilih["src"]["large2x"], timeout=60).content


def latar_polos(path: Path, i: int) -> Path:
    warna = [((37, 99, 235), (192, 38, 211)), ((13, 148, 136), (37, 99, 235)),
             ((234, 88, 12), (219, 39, 119)), ((124, 58, 237), (8, 145, 178))][i % 4]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(*warna)))
    img.save(path, quality=92)
    return path


def buat(adegan: list[dict], kata_kunci: list[str], workdir: Path, on_progress=None) -> list[Path]:
    """Hasil: satu file gambar 1080x1920 per adegan yang punya 'visual'."""
    hasil: list[Path] = []
    seed0 = random.randint(1, 10_000_000)
    sumber = {"ai": 0, "foto": 0, "polos": 0}
    dengan_visual = [a for a in adegan if a.get("visual")]
    for i, a in enumerate(dengan_visual):
        path = workdir / f"gambar_{i:02d}.jpg"
        ok = False
        for coba in range(3):
            try:
                fn = _replicate if PENYEDIA == "replicate" and os.getenv("REPLICATE_API_TOKEN") else _pollinations
                _simpan(fn(a["visual"], seed0 + i * 7 + coba), path)
                sumber["ai"] += 1
                ok = True
                break
            except Exception as e:  # noqa: BLE001
                print(f"[gambar] adegan {i + 1} percobaan {coba + 1} gagal: {str(e)[:120]}")
                time.sleep(4 + 4 * coba)
        if not ok and os.getenv("PEXELS_API_KEY"):
            try:
                kk = kata_kunci[i % len(kata_kunci)] if kata_kunci else "everyday object close up"
                _simpan(_pexels_foto(kk), path)
                sumber["foto"] += 1
                ok = True
            except Exception as e:  # noqa: BLE001
                print(f"[gambar] foto Pexels gagal: {str(e)[:120]}")
        if not ok:
            latar_polos(path, i)
            sumber["polos"] += 1
        a["gambar"] = path
        hasil.append(path)
        if PENYEDIA == "pollinations" and i + 1 < len(dengan_visual):
            time.sleep(float(os.getenv("POLLINATIONS_JEDA", "3")))  # layanan gratis: jangan terlalu cepat
        if on_progress:
            on_progress((i + 1) / len(dengan_visual))
    print(f"[gambar] sumber gambar: {sumber}")
    return hasil
