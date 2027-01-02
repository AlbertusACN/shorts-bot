"""Edo versi 3D: rakit frame hasil render paralel jadi video 1080x1920 + subtitle per kata + audio."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import audio3d, grade

W, H = 1080, 1920
FONT = str(Path(__file__).resolve().parent / "tiga_d" / "fonts" / "N.ttf")
CAP_SCALE = 0.6      # pemilik channel suka subtitle kecil (2026-12-16)
CAP_Y = 0.72         # posisi vertikal subtitle (proporsi tinggi layar)
_fc: dict = {}
_lc: dict = {}


def font(size):
    if size not in _fc:
        f = ImageFont.truetype(FONT, size)
        try:
            f.set_variation_by_name("Black")
        except Exception:  # noqa: BLE001
            pass
        _fc[size] = f
    return _fc[size]


def layer(word, hl, size):
    key = (word, hl, size)
    if key in _lc:
        return _lc[key]
    f = font(size)
    while f.getlength(word) > W - 120 and size > 30:
        size -= 4; f = font(size)
    pad = int(size * 0.34); sh_w = max(4, round(size * 0.085)); blur = max(5, size * 0.12)
    st_w = max(2, round(size * 0.025)); top = int(size * 0.25); dy = max(3, round(size * 0.05))
    tw = int(f.getlength(word)) + 2 * pad; th = int(size * 1.76)
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); sh = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad, top), word, font=f, fill=(0, 10, 25, 200), stroke_width=sh_w, stroke_fill=(0, 10, 25, 200))
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    col = (120, 240, 255, 255) if hl else (255, 255, 255, 255)
    ImageDraw.Draw(lay).text((pad, top - dy), word, font=f, fill=col, stroke_width=st_w, stroke_fill=(20, 40, 60, 255))
    _lc[key] = lay
    return lay


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def subtitle(rencana) -> list[dict]:
    caps = []
    for a in rencana["adegan"]:
        kunci = {_norm(x) for x in (a.get("focus_words") or [])}
        for p in (a["params"].get("add") or []) if isinstance(a["params"].get("add"), list) else []:
            for w in str((p or {}).get("label", "")).split():
                kunci.add(_norm(w))
        ws = a["words"]
        for j, (w, t0, t1) in enumerate(ws):
            nxt = ws[j + 1][1] if j + 1 < len(ws) else t1 + 0.5
            hl = bool(re.search(r"\d", w)) or _norm(w) in kunci
            caps.append({"w": w.strip('"'), "t0": a["mulai"] + t0, "t1": a["mulai"] + min(nxt, t1 + 0.6), "hl": hl})
    return caps


def run(rencana: dict, frames_dir: Path, workdir: Path, out: Path, on_progress=None) -> Path:
    fps = rencana["fps"]
    wav = workdir / "audio_final.wav"
    audio3d.buat(rencana, str(wav))
    caps = subtitle(rencana)
    total_frames = sum(a["frames"] for a in rencana["adegan"])
    fps_out = int(rencana.get("fps_keluar") or fps)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(fps_out), "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                            "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    hilang = 0

    def dasar():  # frame render yang sudah di-grade & 1080x1920, berurutan
        nonlocal hilang
        last = None
        for idx, a in enumerate(rencana["adegan"]):
            for f in range(a["frames"]):
                p = frames_dir / f"a{idx:02d}_f{f:04d}.jpg"
                if p.exists():
                    im = grade.grade(Image.open(p).convert("RGB"))
                    if im.size != (W, H):
                        im = im.resize((W, H), Image.LANCZOS)
                    last = im
                else:
                    hilang += 1
                    im = last if last is not None else Image.new("RGB", (W, H), (2, 14, 28))
                yield im

    def halus(src):  # frame tambahan (motion interpolation) supaya 60 fps: gerak kamera sangat mulus
        if fps_out == fps:
            yield from src
            return
        mi = subprocess.Popen(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                               "-i", "-", "-vf", f"minterpolate=fps={fps_out}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
                               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        import threading

        def isi():
            for im in src:
                mi.stdin.write(im.tobytes())
            mi.stdin.close()
        th = threading.Thread(target=isi, daemon=True); th.start()
        n = W * H * 3
        while True:
            b = mi.stdout.read(n)
            if len(b) < n:
                break
            yield Image.frombytes("RGB", (W, H), b)
        th.join(); mi.wait()

    total_out = int(total_frames * fps_out / fps)
    i = 0
    for im in halus(dasar()):
        t = i / fps_out
        fr = im.convert("RGBA")
        for c in caps:
            if c["t0"] <= t < c["t1"]:
                lay = layer(c["w"], c["hl"], int(round(118 * CAP_SCALE)))
                k = min(1.0, (t - c["t0"]) / 0.12); sc = 0.82 + 0.18 * (1 - (1 - k) ** 3)
                l2 = lay.resize((max(1, int(lay.width * sc)), max(1, int(lay.height * sc))), Image.BICUBIC) if sc < 1 else lay
                if k < 1:
                    l2 = l2.copy(); l2.putalpha(l2.getchannel("A").point(lambda v: int(v * min(1, k * 1.6))))
                fr.alpha_composite(l2, (W // 2 - l2.width // 2, int(H * CAP_Y) - l2.height // 2))
                break
        enc.stdin.write(grade.grain(fr.convert("RGB"), i).tobytes())
        i += 1
        if on_progress and i % 100 == 0:
            on_progress(min(1.0, i / total_out))
    enc.stdin.close(); enc.wait()
    if enc.returncode:
        raise RuntimeError("ffmpeg gagal merakit video")
    if hilang:
        print(f"[rakit] PERINGATAN: {hilang} frame tidak ada, diganti frame sebelumnya")
    return out
