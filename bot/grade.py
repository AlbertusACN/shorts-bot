"""Color grading sinematik untuk frame render 3D (dijalankan di Python biasa, bukan Blender).

bloom (cahaya terang berpendar) -> kurva kontras -> split toning (bayangan teal, sorotan hangat)
-> saturasi -> vignette. Film grain ditambahkan setelah diperbesar ke 1080x1920.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

_cache: dict = {}


def _vignette(w, h, kuat=0.45):
    key = ("v", w, h)
    if key not in _cache:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (x - w / 2) / (w / 2); ny = (y - h * 0.45) / (h / 2)
        r = np.sqrt(nx * nx * 1.1 + ny * ny * 0.9)
        _cache[key] = (1 - kuat * np.clip(r - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
    return _cache[key]


def _kurva(x):
    # S-curve lembut, hitam sedikit diangkat (filmic)
    x = np.clip(x, 0, 1)
    s = x * x * (3 - 2 * x)
    return 0.02 + 0.97 * (0.75 * s + 0.25 * x)


def grade(im: Image.Image, bloom=0.55, sat=1.12) -> Image.Image:
    w, h = im.size
    a = np.asarray(im, dtype=np.float32) / 255.0
    # bloom: bagian terang diburamkan di resolusi kecil lalu ditambahkan
    luma = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    terang = a * np.clip((luma - 0.68) / 0.32, 0, 1)[..., None]
    small = Image.fromarray((terang * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.BILINEAR)
    b1 = small.filter(ImageFilter.GaussianBlur(3)); b2 = small.filter(ImageFilter.GaussianBlur(10))
    glow = (np.asarray(b1.resize((w, h), Image.BILINEAR), np.float32) * 0.6
            + np.asarray(b2.resize((w, h), Image.BILINEAR), np.float32) * 0.8) / 255.0
    a = a + glow * bloom
    a = np.clip(a, 0, 1)
    a = _kurva(a)
    # split toning
    luma = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    shadow = np.array([-0.015, 0.012, 0.03], np.float32); high = np.array([0.03, 0.012, -0.02], np.float32)
    a = a + shadow * (1 - luma) ** 2 + high * luma ** 2
    # saturasi
    luma = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    a = luma + (a - luma) * sat
    a = a * _vignette(w, h)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def grain(im: Image.Image, i: int, kuat=5.0) -> Image.Image:
    w, h = im.size
    key = ("g", w, h)
    if key not in _cache:
        rng = np.random.default_rng(3)
        _cache[key] = [rng.normal(0, kuat, (h // 2, w // 2, 1)).astype(np.float32) for _ in range(6)]
    n = _cache[key][i % 6]
    n = np.repeat(np.repeat(n, 2, 0), 2, 1)[:h, :w]
    a = np.asarray(im, np.float32) + n
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
