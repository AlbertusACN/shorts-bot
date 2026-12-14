"""Edo (editor): rakit video vertikal 1080x1920 dari ilustrasi AI yang dianimasikan.

- Setiap adegan punya satu ilustrasi (bot/gambar.py) yang memperlihatkan isi narasinya
- Ilustrasi bergerak pelan (zoom masuk, zoom keluar, geser kiri-kanan, geser atas-bawah)
- Transisi halus antar adegan (fade/geser) dengan efek suara whoosh
- Teks narasi di bagian bawah, kata yang sedang diucapkan menyala kuning
- Progress bar di atas, logo OhTernyata (assets/watermark.png), musik latar opsional (assets/music.mp3)
- Maskot Ohi (assets/ohi/<ekspresi>.png) di kanan bawah: ganti ekspresi tiap adegan sesuai naskah,
  muncul dengan efek "pop" dan bergerak pelan supaya terasa hidup. Matikan dengan variabel OHI=0.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import gambar as gambar_mod
from . import sfx, video_ai

W, H = 1080, 1920
FPS = 30
TRANSISI = 0.4  # detik
ZOOM = 1.12
ROOT = Path(__file__).resolve().parent.parent
FONT_CANDIDATES = [
    os.getenv("CAPTION_FONT", ""),
    str(ROOT / "assets" / "font.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
KUNING = (250, 204, 21)
JENIS_TRANSISI = ["fade", "smoothleft", "fade", "circleopen", "fade", "smoothup"]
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


# ======================= Animasi gambar =======================

def _gerak(k: int, n: int) -> tuple[str, str, str]:
    """Ekspresi zoompan (z, x, y) untuk gerakan ke-k; n = jumlah frame - 1."""
    p = f"(on/{max(n, 1)})"
    tengah_x, tengah_y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    pilihan = [
        (f"1+{ZOOM - 1:.3f}*{p}", tengah_x, tengah_y),                       # zoom masuk
        (f"{ZOOM:.3f}-{ZOOM - 1:.3f}*{p}", tengah_x, tengah_y),              # zoom keluar
        (f"{ZOOM:.3f}", f"(iw-iw/zoom)*{p}", tengah_y),                       # geser ke kanan
        (f"{ZOOM:.3f}", tengah_x, f"(ih-ih/zoom)*(1-{p})"),                   # geser ke atas
        (f"{ZOOM:.3f}", f"(iw-iw/zoom)*(1-{p})", tengah_y),                   # geser ke kiri
    ]
    return pilihan[k % len(pilihan)]


def animasikan(img: Path, durasi: float, k: int, out: Path) -> Path:
    frames = max(2, round(durasi * FPS))
    z, x, y = _gerak(k, frames - 1)
    _ffmpeg([
        "-i", str(img),
        # diperbesar 2x dulu supaya gerakan pelan tetap halus (tidak bergetar)
        "-vf", f"scale={W * 2}:{H * 2}:flags=lanczos,zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},"
               f"setsar=1,format=yuv420p",
        "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(out),
    ])
    return out


def klip_video(src: Path, durasi: float, out: Path) -> Path:
    """Klip video AI -> 1080x1920 sepanjang durasi adegan (diperlambat sedikit bila kurang panjang)."""
    faktor = max(1.0, min(durasi / max(_durasi(src), 0.5), 1.6))
    _ffmpeg([
        "-i", str(src), "-an",
        "-vf", f"setpts=PTS*{faktor:.3f},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
               f"crop={W}:{H},fps={FPS},tpad=stop_mode=clone:stop_duration=30,setsar=1,format=yuv420p",
        "-t", f"{durasi:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(out),
    ])
    return out


# ======================= Teks =======================

def _bungkus(kata: list[str], f: ImageFont.FreeTypeFont, lebar: int, d: ImageDraw.ImageDraw) -> list[list[int]]:
    baris, cur = [], []
    for i, _ in enumerate(kata):
        coba = " ".join(kata[j] for j in cur + [i])
        if cur and d.textlength(coba, font=f) > lebar:
            baris.append(cur)
            cur = []
        cur.append(i)
    if cur:
        baris.append(cur)
    return baris


def _teks_karaoke(d: ImageDraw.ImageDraw, kata: list[str], aktif: int, y_tengah: float, ukuran: int, lebar: int = 920):
    f = font(ukuran)
    spasi = d.textlength(" ", font=f)
    baris = _bungkus(kata, f, lebar, d)
    tinggi = ukuran * 1.3
    y = y_tengah - (len(baris) - 1) * tinggi / 2
    for b in baris:
        lebar_b = sum(d.textlength(kata[i], font=f) for i in b) + spasi * (len(b) - 1)
        x = (W - lebar_b) / 2
        for i in b:
            wl = d.textlength(kata[i], font=f)
            if i == aktif:
                pad = ukuran * 0.15
                d.rounded_rectangle([x - pad, y - ukuran * 0.62, x + wl + pad, y + ukuran * 0.62],
                                    radius=int(ukuran * 0.2), fill=KUNING + (255,))
                d.text((x, y), kata[i], font=f, fill=(17, 24, 39), anchor="lm")
            else:
                d.text((x, y), kata[i], font=f, fill="white", anchor="lm", stroke_width=max(4, ukuran // 11),
                       stroke_fill="black")
            x += wl + spasi
        y += tinggi


_BAYANGAN: Image.Image | None = None
_WM: list = []


def _watermark() -> Image.Image | None:
    if not _WM:
        p = ROOT / "assets" / "watermark.png"
        _WM.append(Image.open(p).convert("RGBA") if p.exists() and not os.getenv("CHANNEL_LABEL") else None)
    return _WM[0]


def _bayangan_bawah() -> Image.Image:
    """Gradasi gelap di bagian bawah supaya teks selalu terbaca (dibuat sekali)."""
    global _BAYANGAN
    if _BAYANGAN is None:
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        mulai = int(H * 0.58)
        for y in range(mulai, H):
            a = int(185 * ((y - mulai) / (H - mulai)) ** 1.2)
            d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
        _BAYANGAN = img
    return _BAYANGAN.copy()


def _kanvas(t: float, total: float) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = _bayangan_bawah()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 12], fill=(0, 0, 0, 110))
    d.rectangle([0, 0, int(W * min(t / total, 1)), 12], fill=KUNING + (255,))
    wm = _watermark()
    if wm is not None:
        img.alpha_composite(wm, ((W - wm.width) // 2, 70))
        return img, d
    label = os.getenv("CHANNEL_LABEL", "FAKTA UNIK")
    f = font(36)
    lw = d.textlength(label, font=f)
    x0, y0 = (W - lw) / 2 - 24, 96
    d.rounded_rectangle([x0, y0, x0 + lw + 48, y0 + 62], radius=31, fill=KUNING + (235,))
    d.text((W / 2, y0 + 31), label, font=f, fill=(17, 24, 39), anchor="mm")
    return img, d


def gambar_narasi(t, total, kata, aktif, besar=False) -> Image.Image:
    img, d = _kanvas(t, total)
    _teks_karaoke(d, kata, aktif, 1440 if besar else 1480, 88 if besar else 76)
    return img


def gambar_kartu_akhir(t, total) -> Image.Image:
    img, d = _kanvas(t, total)
    ohi = ohi_gambar("bangga", 560) if OHI_AKTIF else None
    if ohi is not None:
        img.alpha_composite(ohi, ((W - ohi.width) // 2, 640))
    _teks_karaoke(d, "Oh, ternyata!".split(), 1, 1400, 96)
    _teks_karaoke(d, "Follow OhTernyata, besok ada fakta lain".split(), -1, 1580, 56)
    _teks_karaoke(d, "Tulis di komentar: kamu sudah tahu belum?".split(), -1, 1770, 46)
    return img


# ======================= Maskot Ohi =======================

OHI_DIR = ROOT / "assets" / "ohi"
OHI_AKTIF = os.getenv("OHI", "1") != "0" and (OHI_DIR / "senang.png").exists()
OHI_LEBAR = 330                      # lebar Ohi di video (px)
OHI_KOTAK = (440, 480)               # kanvas tiap frame Ohi (ada ruang untuk membal & miring)
OHI_POS = (W - OHI_KOTAK[0] + 30, 1345 - OHI_KOTAK[1])  # kanan bawah, di atas teks
_ohi_cache: dict[tuple[str, int], Image.Image] = {}


def ohi_gambar(ekspresi: str, lebar: int) -> Image.Image | None:
    p = OHI_DIR / f"{ekspresi}.png"
    if not p.exists():
        p = OHI_DIR / "senang.png"
    if not p.exists():
        return None
    key = (p.stem, lebar)
    if key not in _ohi_cache:
        im = Image.open(p).convert("RGBA")
        _ohi_cache[key] = im.resize((lebar, round(im.height * lebar / im.width)), Image.LANCZOS)
    return _ohi_cache[key]


def _membal(x: float) -> float:
    """0..1 -> 0..1 dengan sedikit lewat (easeOutBack) untuk efek 'pop'."""
    c = 1.9
    x -= 1
    return 1 + (c + 1) * x ** 3 + c * x ** 2


def buat_ohi(adegan: list[dict], total: float, folder: Path) -> Path | None:
    """Deretan PNG (30 fps) berisi Ohi yang bereaksi per adegan. Hasil: pola nama file untuk ffmpeg."""
    import math
    if not OHI_AKTIF:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    dasar = OHI_LEBAR + 40  # dibuat sedikit lebih besar lalu diperkecil per frame
    kosong = Image.new("RGBA", OHI_KOTAK, (0, 0, 0, 0))
    jadwal = [(a["mulai"], a.get("ohi") or "senang", a["jenis"] == "kartu_akhir") for a in adegan]
    n_frame = math.ceil(total * FPS) + 1
    idx = 0
    for f in range(n_frame):
        t = f / FPS
        while idx + 1 < len(jadwal) and jadwal[idx + 1][0] <= t:
            idx += 1
        mulai, eks, sembunyi = jadwal[idx]
        if sembunyi:
            kosong.save(folder / f"{f:05d}.png", compress_level=1)
            continue
        dt = t - mulai
        skala = 0.55 + 0.45 * _membal(dt / 0.35) if dt < 0.35 else 1.0
        napas = math.sin(2 * math.pi * 1.6 * t)
        sx, sy = skala * (1 + 0.025 * napas), skala * (1 - 0.025 * napas)
        im = ohi_gambar(eks, dasar)
        lebar = round(OHI_LEBAR * sx)
        tinggi = round(im.height * OHI_LEBAR / im.width * sy)
        im = im.resize((max(lebar, 2), max(tinggi, 2)), Image.BICUBIC)
        miring = 3.5 * math.sin(2 * math.pi * 0.45 * t) + (8 * (1 - dt / 0.35) if dt < 0.35 else 0)
        im = im.rotate(miring, resample=Image.BICUBIC, expand=True)
        naik = 10 * math.sin(2 * math.pi * 0.8 * t)
        kanvas = kosong.copy()
        x = (OHI_KOTAK[0] - im.width) // 2
        y = OHI_KOTAK[1] - im.height - 20 + round(naik)
        kanvas.alpha_composite(im, (x, max(y, 0)))
        kanvas.save(folder / f"{f:05d}.png", compress_level=1)
    return folder / "%05d.png"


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
    """Hasil: daftar (waktu, fungsi_gambar) untuk overlay teks, dan daftar efek suara (waktu, nama)."""
    lapisan, bunyi = [], [(0.0, "pop")]
    for n, a in enumerate(adegan):
        m = a["mulai"]
        if n > 0 and n % 2 == 0:
            bunyi.append((max(m - TRANSISI, 0), "whoosh"))
        if a["jenis"] == "kartu_akhir":
            bunyi.append((m, "pop"))
            lapisan.append((m, lambda t=m: gambar_kartu_akhir(t, total)))
            continue
        if a.get("ohi") == "kaget" and n > 0:
            bunyi.append((m + 0.05, "pop"))
        besar = a.get("bagian") == "hook"
        for g in _kelompok(a["kata"]):
            teks = [a["kata"][i]["kata"] for i in g]
            for k, i in enumerate(g):
                t = m if i == 0 else a["kata"][i]["mulai"]
                lapisan.append((t, lambda t=t, teks=teks, k=k, besar=besar: gambar_narasi(t, total, teks, k, besar)))
    lapisan.sort(key=lambda x: x[0])
    return lapisan, bunyi


def _klip_adegan(adegan: list[dict], total: float, workdir: Path, prog) -> list[tuple[Path, float]]:
    """Satu klip animasi per adegan. Klip diperpanjang TRANSISI detik agar bisa saling tumpang (xfade)."""
    klip = []
    gambar_terakhir = None
    for n, a in enumerate(adegan):
        akhir = adegan[n + 1]["mulai"] if n + 1 < len(adegan) else total
        dur = max(akhir - a["mulai"], 0.5)
        img = a.get("gambar") or gambar_terakhir
        if img is None:
            img = gambar_mod.latar_polos(workdir / "polos.jpg", 0)
        gambar_terakhir = img
        tambah = TRANSISI if n + 1 < len(adegan) else 0.3
        out = workdir / f"klip_{n:02d}.mp4"
        if a.get("video"):
            try:
                klip_video(Path(a["video"]), dur + tambah, out)
                klip.append((out, dur))
                prog(n + 1)
                continue
            except Exception as e:  # noqa: BLE001
                print(f"[editor] klip video adegan {n + 1} gagal, pakai gambar diam: {e}")
        animasikan(img, dur + tambah, n, out)
        klip.append((out, dur))
        prog(n + 1)
    return klip


def _gabung_klip(klip: list[tuple[Path, float]], out: Path) -> Path:
    if len(klip) == 1:
        return klip[0][0]
    args, filt = [], []
    for p, _ in klip:
        args += ["-i", str(p)]
    sebelum, offset = "[0:v]", 0.0
    for i in range(1, len(klip)):
        offset += klip[i - 1][1]
        label = f"[x{i}]"
        filt.append(f"{sebelum}[{i}:v]xfade=transition={JENIS_TRANSISI[i % len(JENIS_TRANSISI)]}:"
                    f"duration={TRANSISI}:offset={offset:.3f}{label}")
        sebelum = label
    _ffmpeg([*args, "-filter_complex", ";".join(filt), "-map", sebelum, "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "19", "-pix_fmt", "yuv420p", str(out)])
    return out


def run(adegan: list[dict], narasi: Path, kata_kunci: list[str], workdir: Path, out_path: Path, on_progress=None) -> Path:
    total = _durasi(narasi)
    prog = on_progress or (lambda p: None)

    # 1. ilustrasi AI per adegan (bisa sudah dibuat sebelumnya)
    if not any(a.get("gambar") for a in adegan):
        gambar_mod.buat(adegan, kata_kunci, workdir, on_progress=lambda p: prog(0.35 * p))
    prog(0.35)
    # 1b. mode video AI (opsional, berbayar): gambar dihidupkan jadi klip bergerak
    if video_ai.aktif():
        video_ai.buat(adegan, workdir, on_progress=lambda p: prog(0.35 + 0.1 * p))
    prog(0.45)

    # 2. animasikan & sambung dengan transisi
    klip = _klip_adegan(adegan, total, workdir, lambda n: prog(0.45 + 0.3 * n / len(adegan)))
    latar = _gabung_klip(klip, workdir / "latar.mp4")
    prog(0.8)

    # 3. lapisan teks (deretan PNG dengan durasi masing-masing)
    lapisan, bunyi = susun_kejadian(adegan, total)
    if not lapisan or lapisan[0][0] > 0:
        lapisan.insert(0, (0.0, lambda: _kanvas(0, total)[0]))
    baris = ["ffconcat version 1.0"]
    p = None
    for n, (t, fn) in enumerate(lapisan):
        p = workdir / f"ov_{n:03d}.png"
        fn().save(p, compress_level=1)
        akhir = lapisan[n + 1][0] if n + 1 < len(lapisan) else total
        baris += [f"file '{p.resolve()}'", f"duration {max(akhir - t, 0.001):.3f}"]
    baris.append(f"file '{p.resolve()}'")
    daftar = workdir / "overlay.txt"
    daftar.write_text("\n".join(baris) + "\n")

    # 4. efek suara (+ musik opsional) lalu gabung semua
    track_sfx = sfx.buat_track(bunyi, total, workdir / "sfx.wav")
    musik = ROOT / "assets" / "music.mp3"
    prog(0.85)
    args = ["-i", str(latar), "-f", "concat", "-safe", "0", "-i", str(daftar), "-i", str(narasi), "-i", str(track_sfx)]
    mix = "[3:a]volume=0.6[s];[2:a][s]amix=inputs=2:normalize=0:duration=first"
    if musik.exists():
        args += ["-stream_loop", "-1", "-i", str(musik)]
        mix = "[3:a]volume=0.6[s];[4:a]volume=0.10[m];[2:a][s][m]amix=inputs=3:normalize=0:duration=first"
    video = "[1:v]format=rgba[ov];[0:v][ov]overlay=0:0:format=auto,format=yuv420p[v]"
    pola_ohi = buat_ohi(adegan, total, workdir / "ohi")
    if pola_ohi:
        i_ohi = 5 if musik.exists() else 4
        args += ["-framerate", str(FPS), "-i", str(pola_ohi)]
        video = (f"[1:v]format=rgba[ov];[0:v][ov]overlay=0:0:format=auto[b];"
                 f"[b][{i_ohi}:v]overlay={OHI_POS[0]}:{OHI_POS[1]}:format=auto,format=yuv420p[v]")
    _ffmpeg([
        *args,
        "-filter_complex", f"{video};{mix},alimiter=limit=0.95[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(out_path),
    ])
    prog(1.0)
    return out_path
