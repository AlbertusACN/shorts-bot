"""Edo (editor): rakit video vertikal 1080x1920 yang hidup dan interaktif.

- Latar video stok (Pexels) yang bergeser/zoom pelan dan berganti tiap beberapa detik
- Teks besar menyala kata per kata mengikuti suara
- Kuis: pertanyaan, 3 kartu pilihan muncul satu-satu, hitung mundur 3-2-1, jawaban benar menyala hijau
- Progress bar di atas, efek suara (pop, tik, ding, whoosh), musik latar opsional (assets/music.mp3)
"""
from __future__ import annotations

import os
import random
import re
import subprocess
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from . import sfx

W, H = 1080, 1920
FPS = 30
ZOOM = 1.18
ROOT = Path(__file__).resolve().parent.parent
FONT_CANDIDATES = [
    os.getenv("CAPTION_FONT", ""),
    str(ROOT / "assets" / "font.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
KUNING = (250, 204, 21)
HIJAU = (34, 197, 94)
MERAH = (239, 68, 68)
WARNA_LATAR = [("0x2563eb", "0xc026d3"), ("0x0d9488", "0x2563eb"), ("0xea580c", "0xdb2777"), ("0x7c3aed", "0x0891b2")]
_fonts: dict[int, ImageFont.FreeTypeFont] = {}


def font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _fonts:
        for p in FONT_CANDIDATES:
            if p and Path(p).exists():
                _fonts[size] = ImageFont.truetype(p, size)
                break
        else:
            _fonts[size] = ImageFont.load_default(size)
    return _fonts[size]


def _ffmpeg(args: list[str]):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def _durasi(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip() or 0)


# ======================= Latar =======================

def ambil_video_stok(kata_kunci: list[str], workdir: Path, maks: int = 8) -> list[Path]:
    """Unduh video stok vertikal dari Pexels (gratis, perlu PEXELS_API_KEY)."""
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return []
    hasil: list[Path] = []
    per_kk = max(2, maks // max(len(kata_kunci), 1) + 1)
    for kk in kata_kunci:
        if len(hasil) >= maks:
            break
        try:
            r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                             params={"query": kk, "orientation": "portrait", "per_page": 6, "size": "medium"}, timeout=30)
            r.raise_for_status()
            videos = r.json().get("videos", [])
        except requests.RequestException as e:
            print(f"[editor] Pexels gagal untuk '{kk}': {e}")
            continue
        for v in videos[:per_kk]:
            files = [f for f in v.get("video_files", [])
                     if f.get("height") and f["height"] >= 1280 and f.get("file_type") == "video/mp4"]
            if not files:
                continue
            f = min(files, key=lambda f: f["height"])
            path = workdir / f"stok_{len(hasil):02d}.mp4"
            try:
                with requests.get(f["link"], stream=True, timeout=60) as d:
                    d.raise_for_status()
                    with open(path, "wb") as out:
                        for chunk in d.iter_content(1 << 16):
                            out.write(chunk)
                hasil.append(path)
            except requests.RequestException:
                continue
            if len(hasil) >= maks:
                break
    return hasil


def latar_gradien(workdir: Path, durasi: float) -> Path:
    c0, c1 = random.choice(WARNA_LATAR)
    path = workdir / "latar_gradien.mp4"
    _ffmpeg(["-f", "lavfi", "-i", f"gradients=s={int(W * ZOOM) // 2 * 2}x{int(H * ZOOM) // 2 * 2}:c0={c0}:c1={c1}:speed=0.02:r={FPS}:d={durasi:.2f}",
             "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(path)])
    return path


def potongan_latar(adegan: list[dict], total: float) -> list[tuple[float, float]]:
    """Bagi timeline jadi potongan 3-6 detik, sebisa mungkin dipotong di awal adegan."""
    batas = [a["mulai"] for a in adegan] + [total]
    pot, mulai = [], 0.0
    for b in batas[1:]:
        while b - mulai > 6.5:
            pot.append((mulai, mulai + 5.0))
            mulai += 5.0
        if b - mulai >= 3.0 or b == total:
            pot.append((mulai, b))
            mulai = b
    return [(a, b) for a, b in pot if b - a > 0.05]


def buat_latar(klip: list[Path], potongan: list[tuple[float, float]], workdir: Path) -> Path:
    zw, zh = int(W * ZOOM) // 2 * 2, int(H * ZOOM) // 2 * 2
    dur_klip = {p: _durasi(p) for p in klip}
    parts = []
    for k, (a, b) in enumerate(potongan):
        d = b - a
        src = klip[k % len(klip)]
        ss = (k * 2.7) % max(dur_klip[src] - d - 0.2, 0.1) if dur_klip[src] > d + 0.3 else 0
        arah = k % 4
        x = ["(iw-ow)*t/{d}", "(iw-ow)*(1-t/{d})", "(iw-ow)/2", "(iw-ow)/2"][arah].format(d=d)
        y = ["(ih-oh)/2", "(ih-oh)/2", "(ih-oh)*t/{d}", "(ih-oh)*(1-t/{d})"][arah].format(d=d)
        frames = max(1, round(b * FPS) - round(a * FPS))
        out = workdir / f"latar_{k:02d}.mp4"
        _ffmpeg([
            "-ss", f"{ss:.2f}", "-stream_loop", "-1", "-i", str(src),
            "-vf", f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh},fps={FPS},"
                   f"crop={W}:{H}:x='{x}':y='{y}',setsar=1,eq=brightness=-0.13:saturation=1.15,vignette=PI/5",
            "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", str(out),
        ])
        parts.append(out)
    daftar = workdir / "latar.txt"
    daftar.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    out = workdir / "latar.mp4"
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", str(daftar), "-c", "copy", str(out)])
    return out


# ======================= Gambar teks & kuis =======================

def _kanvas(t: float, total: float, label: str, warna_label=KUNING) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # progress bar
    d.rectangle([0, 0, W, 14], fill=(0, 0, 0, 120))
    d.rectangle([0, 0, int(W * min(t / total, 1)), 14], fill=KUNING + (255,))
    # label
    f = font(46)
    lw = d.textlength(label, font=f)
    x0, y0 = (W - lw) / 2 - 30, 150
    d.rounded_rectangle([x0, y0, x0 + lw + 60, y0 + 80], radius=40, fill=warna_label + (240,))
    d.text((W / 2, y0 + 40), label, font=f, fill=(17, 24, 39), anchor="mm")
    return img, d


def _bungkus(kata: list[str], f: ImageFont.FreeTypeFont, lebar: int, d: ImageDraw.ImageDraw) -> list[list[int]]:
    baris, cur = [], []
    for i, k in enumerate(kata):
        coba = " ".join(kata[j] for j in cur + [i])
        if cur and d.textlength(coba, font=f) > lebar:
            baris.append(cur)
            cur = []
        cur.append(i)
    if cur:
        baris.append(cur)
    return baris


def _teks_karaoke(d: ImageDraw.ImageDraw, kata: list[str], aktif: int, y_tengah: float, ukuran: int, lebar: int = 900):
    f = font(ukuran)
    spasi = d.textlength(" ", font=f)
    baris = _bungkus(kata, f, lebar, d)
    tinggi = ukuran * 1.32
    y = y_tengah - (len(baris) - 1) * tinggi / 2
    for b in baris:
        lebar_b = sum(d.textlength(kata[i], font=f) for i in b) + spasi * (len(b) - 1)
        x = (W - lebar_b) / 2
        for i in b:
            wl = d.textlength(kata[i], font=f)
            if i == aktif:
                pad = ukuran * 0.16
                d.rounded_rectangle([x - pad, y - ukuran * 0.62, x + wl + pad, y + ukuran * 0.62],
                                    radius=int(ukuran * 0.2), fill=KUNING + (255,))
                d.text((x, y), kata[i], font=f, fill=(17, 24, 39), anchor="lm")
            else:
                d.text((x, y), kata[i], font=f, fill="white", anchor="lm", stroke_width=max(4, ukuran // 11),
                       stroke_fill="black")
            x += wl + spasi
        y += tinggi


def _kotak_pertanyaan(d: ImageDraw.ImageDraw, teks: str):
    f = font(60)
    kata = teks.split()
    baris = [" ".join(kata[i] for i in b) for b in _bungkus(kata, f, 860, d)]
    tinggi = 78 * len(baris) + 60
    y0 = 300
    d.rounded_rectangle([70, y0, W - 70, y0 + tinggi], radius=34, fill=(255, 255, 255, 235))
    for i, b in enumerate(baris):
        d.text((W / 2, y0 + 30 + 39 + i * 78), b, font=f, fill=(17, 24, 39), anchor="mm")
    return y0 + tinggi


def _kartu(d: ImageDraw.ImageDraw, idx: int, teks: str, y: float, keadaan: str):
    """keadaan: normal | benar | redup"""
    x0, x1, h = 100, W - 100, 150
    isi, garis, teks_w, alpha = (0, 0, 0, 175), (255, 255, 255, 230), "white", 255
    if keadaan == "benar":
        isi, garis = HIJAU + (245,), (255, 255, 255, 255)
    elif keadaan == "redup":
        isi, garis, alpha = (0, 0, 0, 110), (255, 255, 255, 90), 110
    d.rounded_rectangle([x0, y, x1, y + h], radius=34, fill=isi, outline=garis, width=5)
    cx, cy = x0 + 85, y + h / 2
    d.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], fill=(KUNING if keadaan != "redup" else (120, 110, 60)) + (255,))
    d.text((cx, cy), "ABC"[idx], font=font(56), fill=(17, 24, 39), anchor="mm")
    f = font(54)
    while d.textlength(teks, font=f) > x1 - x0 - 230 and f.size > 34:
        f = font(f.size - 4)
    d.text((x0 + 165, cy), teks, font=f, fill=teks_w if alpha == 255 else (200, 200, 200), anchor="lm")
    if keadaan == "benar":
        d.text((x1 - 60, cy), "✓", font=font(70), fill="white", anchor="mm")


def gambar_kuis(t, total, kuis, terlihat: int, angka: int | None, jawab: bool, kata=None, aktif=-1) -> Image.Image:
    img, d = _kanvas(t, total, "JAWABANNYA..." if jawab else "TEBAK DULU!", HIJAU if jawab else MERAH)
    y = _kotak_pertanyaan(d, kuis["pertanyaan"]) + 60
    for i, p in enumerate(kuis["pilihan"]):
        if i < terlihat:
            keadaan = "normal" if not jawab else ("benar" if i == kuis["jawaban"] else "redup")
            _kartu(d, i, p, y + i * 185, keadaan)
    if angka is not None:
        cx, cy = W / 2, 1450
        d.ellipse([cx - 120, cy - 120, cx + 120, cy + 120], fill=MERAH + (245,), outline="white", width=8)
        d.text((cx, cy), str(angka), font=font(150), fill="white", anchor="mm")
    if jawab and kata:
        _teks_karaoke(d, kata, aktif, 1490, 64)
    return img


def gambar_narasi(t, total, kata, aktif, besar=False) -> Image.Image:
    img, _ = _kanvas(t, total, "FAKTA UNIK")
    d = ImageDraw.Draw(img)
    _teks_karaoke(d, kata, aktif, 900 if besar else 1050, 98 if besar else 84)
    return img


def gambar_kartu_akhir(t, total) -> Image.Image:
    img, d = _kanvas(t, total, "SAMPAI JUMPA BESOK")
    _teks_karaoke(d, "Follow buat fakta unik setiap hari!".split(), 0, 880, 92)
    _teks_karaoke(d, "Tulis jawaban kuismu di kolom komentar".split(), -1, 1180, 62)
    return img


def _kelompok(kata: list[dict], maks: int = 4) -> list[list[int]]:
    """Bagi kata jadi kelompok 2-4 kata, utamakan berhenti setelah tanda baca."""
    grup, cur = [], []
    for i, k in enumerate(kata):
        cur.append(i)
        if len(cur) >= maks or re.search(r"[.,!?;:]$", k["kata"]):
            grup.append(cur)
            cur = []
    if cur:
        grup.append(cur)
    rapi: list[list[int]] = []
    for g in grup:  # jangan biarkan satu kata sendirian
        if len(g) == 1 and rapi and len(rapi[-1]) <= maks:
            rapi[-1] = rapi[-1] + g
        else:
            rapi.append(g)
    return rapi


# ======================= Timeline =======================

def susun_kejadian(adegan: list[dict], total: float):
    """Hasil: daftar (waktu, fungsi_gambar) untuk overlay, dan daftar efek suara (waktu, nama)."""
    gambar, bunyi = [], []
    for a in adegan:
        j, m = a["jenis"], a["mulai"]
        if j == "narasi":
            besar = a.get("bagian") == "hook"
            if besar:
                bunyi.append((m, "pop"))
            if a.get("bagian") == "isi" and a is next(x for x in adegan if x.get("bagian") == "isi"):
                bunyi.append((max(m - 0.15, 0), "whoosh"))
            for g in _kelompok(a["kata"]):
                teks = [a["kata"][i]["kata"] for i in g]
                for n, i in enumerate(g):
                    t = m if i == 0 else a["kata"][i]["mulai"]
                    gambar.append((t, lambda t=t, teks=teks, n=n, besar=besar: gambar_narasi(t, total, teks, n, besar)))
        elif j == "kuis_tanya":
            k = a["kuis"]
            bunyi.append((max(m - 0.15, 0), "whoosh"))
            gambar.append((m, lambda t=m, k=k: gambar_kuis(t, total, k, 0, None, False)))
            # kartu muncul saat hurufnya dibacakan ("A," "B." "C,")
            huruf = [i for i, w in enumerate(a["kata"]) if re.fullmatch(r"[ABC][,.]?", w["kata"])]
            for n, idx in enumerate(huruf[:3]):
                t = a["kata"][idx]["mulai"]
                bunyi.append((t, "pop"))
                gambar.append((t, lambda t=t, k=k, n=n: gambar_kuis(t, total, k, n + 1, None, False)))
        elif j == "hitung":
            k = a["kuis"]
            for n in range(3):
                t = m + n * a["durasi"] / 3
                bunyi.append((t, "tik"))
                gambar.append((t, lambda t=t, k=k, n=n: gambar_kuis(t, total, k, 3, 3 - n, False)))
        elif j == "kuis_jawab":
            k = a["kuis"]
            bunyi.append((m, "ding"))
            for g in _kelompok(a["kata"]):
                teks = [a["kata"][i]["kata"] for i in g]
                for n, i in enumerate(g):
                    t = m if (i == 0) else a["kata"][i]["mulai"]
                    gambar.append((t, lambda t=t, k=k, teks=teks, n=n: gambar_kuis(t, total, k, 3, None, True, teks, n)))
        elif j == "kartu_akhir":
            bunyi.append((m, "pop"))
            gambar.append((m, lambda t=m: gambar_kartu_akhir(t, total)))
    gambar.sort(key=lambda x: x[0])
    return gambar, bunyi


def run(adegan: list[dict], narasi: Path, kata_kunci: list[str], workdir: Path, out_path: Path, on_progress=None) -> Path:
    total = _durasi(narasi)
    prog = on_progress or (lambda p: None)

    # 1. latar
    klip = ambil_video_stok(kata_kunci, workdir) or [latar_gradien(workdir, total + 1)]
    prog(0.1)
    latar = buat_latar(klip, potongan_latar(adegan, total), workdir)
    prog(0.35)

    # 2. overlay teks/kuis (deretan PNG dengan durasi masing-masing)
    gambar, bunyi = susun_kejadian(adegan, total)
    if not gambar or gambar[0][0] > 0:
        gambar.insert(0, (0.0, lambda: Image.new("RGBA", (W, H), (0, 0, 0, 0))))
    baris = ["ffconcat version 1.0"]
    for n, (t, fn) in enumerate(gambar):
        p = workdir / f"ov_{n:03d}.png"
        fn().save(p, compress_level=1)
        akhir = gambar[n + 1][0] if n + 1 < len(gambar) else total
        baris += [f"file '{p.resolve()}'", f"duration {max(akhir - t, 0.001):.3f}"]
        if n % 20 == 0:
            prog(0.35 + 0.4 * n / len(gambar))
    baris.append(f"file '{p.resolve()}'")
    daftar = workdir / "overlay.txt"
    daftar.write_text("\n".join(baris) + "\n")

    # 3. efek suara (+ musik opsional)
    track_sfx = sfx.buat_track(bunyi, total, workdir / "sfx.wav")
    musik = ROOT / "assets" / "music.mp3"
    prog(0.8)

    # 4. gabung semua
    args = ["-i", str(latar), "-f", "concat", "-safe", "0", "-i", str(daftar), "-i", str(narasi), "-i", str(track_sfx)]
    mix = "[2:a][3:a]amix=inputs=2:normalize=0:duration=first"
    if musik.exists():
        args += ["-stream_loop", "-1", "-i", str(musik)]
        mix = "[4:a]volume=0.10[m];[2:a][3:a][m]amix=inputs=3:normalize=0:duration=first"
    _ffmpeg([
        *args,
        "-filter_complex", f"[1:v]format=rgba[ov];[0:v][ov]overlay=0:0:format=auto,format=yuv420p[v];{mix},alimiter=limit=0.95[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(out_path),
    ])
    prog(1.0)
    return out_path
