"""Sesi belajar harian (06:00 WIB): pelajari Shorts yang lagi ramai, ambil 1 pola baru per karyawan.

Tim belajar POLA (hook, struktur, tempo, gaya visual, judul), bukan menyalin video orang.
Footage, naskah, dan suara orang lain tidak pernah dipakai ulang: itu bisa kena copyright
strike dan ditandai "reused content" oleh YouTube.

Sumber data: YouTube Data API (judul, deskripsi, statistik, durasi, komentar teratas, thumbnail).
Analisis: Claude (thumbnail dilihat langsung sebagai gambar).

python -m bot.tren            # jalankan sesi belajar harian
python -m bot.tren --contoh   # uji dengan data contoh, tanpa YouTube API (tetap memanggil Claude)
"""
from __future__ import annotations

import argparse
import json
import random
import re
from datetime import datetime, timedelta, timezone
from html import escape as esc

from . import llm, pola, telegram
from . import status as st

# Kata kunci pencarian. Tiap hari dipilih 3 secara acak supaya sumber belajarnya bervariasi.
KATA_KUNCI = [
    "did you know facts", "fun facts", "facts you didn't know", "everyday science facts",
    "random facts", "history facts", "weird facts", "food facts", "animal facts",
    "human body facts", "how it's made", "why does this happen", "mind blowing facts",
]
JUMLAH_DIANALISIS = 12
JUMLAH_THUMBNAIL = 6

SYSTEM = (
    "You are the head coach of a small AI team that makes English YouTube Shorts about surprising facts "
    "hidden in everyday things. Every morning you study today's trending Shorts and teach each team member "
    "ONE new, concrete, reusable pattern. You teach patterns (hook formulas, story structure, pacing, visual "
    "style, title formats), never content: the team must never copy anyone's script, footage, voice, "
    "characters, or exact titles, and must never reuse another creator's facts without verifying them "
    "independently. Be specific and actionable: a pattern must be something the member can apply tomorrow."
)

PERAN = {
    "riset": "Rara (researcher): picks the topic/fact. Patterns about which kinds of topics, angles, or "
             "'curiosity gaps' are getting views right now.",
    "naskah": "Nara (scriptwriter): writes 12-16 short narrated scenes (65-85 s). Patterns about the hook "
              "(first 3 seconds), story structure, pacing of reveals, endings, loops, calls to action.",
    "suara": "Sora (voice): an English text-to-speech voice. It can only change speaking rate "
             "(between -10% and +25%) and pitch (between -20Hz and +20Hz). Patterns about delivery speed "
             "and energy. Put the exact values in pengaturan.rate / pengaturan.pitch.",
    "editor": "Edo (editor): turns each scene into an AI illustration with slow zoom/pan, word-by-word "
              "captions, transitions. Patterns about visual style, color, composition, and what to show "
              "on screen. Put an extra image-style phrase (English, max 20 words) in "
              "pengaturan.gaya_tambahan if the pattern changes the look.",
    "upload": "Uli (publisher): title, description, tags, hashtags. Patterns about title formats, "
              "description structure, and hashtags.",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "ringkasan": {"type": "string", "description": "Indonesian, 2-3 casual sentences: what today's trending Shorts have in common"},
        "pola": {
            "type": "array",
            "description": "Exactly 5 patterns: one for each agent riset, naskah, suara, editor, upload",
            "items": {
                "type": "object",
                "properties": {
                    "agent": {"type": "string", "enum": list(pola.AGENTS)},
                    "nama": {"type": "string", "description": "Short English name of the pattern, max 6 words"},
                    "instruksi": {"type": "string", "description": "English instruction the agent follows tomorrow, max 40 words"},
                    "alasan": {"type": "string", "description": "Indonesian, max 25 words: what you saw in the trending videos"},
                    "contoh": {"type": "array", "items": {"type": "integer"}, "description": "Numbers of the videos that show this pattern"},
                    "pengaturan": {
                        "type": "object",
                        "properties": {
                            "rate": {"type": "string", "description": "suara only, e.g. '+10%'; else empty"},
                            "pitch": {"type": "string", "description": "suara only, e.g. '+5Hz'; else empty"},
                            "gaya_tambahan": {"type": "string", "description": "editor only; else empty"},
                        },
                        "required": ["rate", "pitch", "gaya_tambahan"],
                        "additionalProperties": False,
                    },
                },
                "required": ["agent", "nama", "instruksi", "alasan", "contoh", "pengaturan"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["ringkasan", "pola"],
    "additionalProperties": False,
}

DATA_CONTOH = [
    {"id": "contoh1", "judul": "Why do pens have a hole in the cap? 🤯", "channel": "FactBox",
     "views": 2400000, "likes": 98000, "komentar": 1200, "durasi_detik": 38, "jam_sejak_upload": 30,
     "views_per_jam": 80000, "deskripsi": "It's not for the ink... #shorts #facts",
     "komentar_teratas": ["I chewed pen caps my whole life 💀", "wait WHAT"], "thumbnail": None},
    {"id": "contoh2", "judul": "Your fridge light is lying to you", "channel": "Everyday Science",
     "views": 900000, "likes": 41000, "komentar": 800, "durasi_detik": 52, "jam_sejak_upload": 40,
     "views_per_jam": 22500, "deskripsi": "The truth about fridge lights #science",
     "komentar_teratas": ["now I need to know", "ok but how did they test this"], "thumbnail": None},
]


def _detik(iso: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def cari_tren(sudah: set[str]) -> list[dict]:
    """Shorts paling cepat naik dalam 48 jam terakhir (±320 unit kuota YouTube API)."""
    from . import upload
    yt = upload._youtube()
    sejak = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: list[str] = []
    for q in random.sample(KATA_KUNCI, 3):
        r = yt.search().list(part="id", q=q + " #shorts", type="video", videoDuration="short", order="viewCount",
                             publishedAfter=sejak, relevanceLanguage="en", maxResults=15).execute()
        ids += [it["id"]["videoId"] for it in r.get("items", []) if it["id"]["videoId"] not in sudah]
    ids = list(dict.fromkeys(ids))[:50]
    if not ids:
        return []
    r = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids)).execute()
    sekarang = datetime.now(timezone.utc)
    video = []
    for it in r.get("items", []):
        dur = _detik(it["contentDetails"].get("duration", ""))
        if not 10 <= dur <= 180:
            continue
        sn, s = it["snippet"], it["statistics"]
        jam = max(1.0, (sekarang - datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 3600)
        views = int(s.get("viewCount", 0))
        thumbs = sn.get("thumbnails", {})
        video.append({
            "id": it["id"], "judul": sn["title"], "channel": sn.get("channelTitle"), "views": views,
            "likes": int(s.get("likeCount", 0)), "komentar": int(s.get("commentCount", 0)), "durasi_detik": dur,
            "jam_sejak_upload": round(jam), "views_per_jam": round(views / jam),
            "deskripsi": (sn.get("description") or "")[:300],
            "thumbnail": (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url"),
        })
    video.sort(key=lambda v: v["views_per_jam"], reverse=True)
    video = video[:JUMLAH_DIANALISIS]
    for v in video[:8]:
        v["komentar_teratas"] = upload.komentar_teratas(v["id"], 5)
    return video


def _konten(video: list[dict], prompt: str, pakai_gambar: bool) -> list[dict]:
    blok = []
    if pakai_gambar:
        for i, v in enumerate(video[:JUMLAH_THUMBNAIL]):
            if v.get("thumbnail"):
                blok.append({"type": "text", "text": f"Thumbnail of video #{i + 1}:"})
                blok.append({"type": "image", "source": {"type": "url", "url": v["thumbnail"]}})
    blok.append({"type": "text", "text": prompt})
    return blok


def analisis(video: list[dict], d: dict) -> dict:
    data = [{"no": i + 1, **{k: v for k, v in x.items() if k not in ("thumbnail", "id")}} for i, x in enumerate(video)]
    sudah = [{"agent": p["agent"], "nama": p["nama"], "status": p["status"]} for p in d["pola"]][-120:]
    prompt = f"""Today's fastest-growing Shorts in our niche (sorted by views per hour):
{json.dumps(data, ensure_ascii=False, indent=1)}

The team:
{json.dumps(PERAN, ensure_ascii=False, indent=1)}

Patterns the team already learned (do NOT repeat these or close variations; 'gagal' ones failed on our channel):
{json.dumps(sudah, ensure_ascii=False, indent=1)}

Teach each of the 5 members exactly ONE new pattern they can apply in tomorrow's video.
Base every pattern on what you actually see in the data above (titles, durations, comments, thumbnails).
Remember: patterns only, never copying content."""
    try:
        return llm.ask_json(SYSTEM, _konten(video, prompt, True), SCHEMA, effort="high")
    except Exception as e:  # noqa: BLE001  thumbnail gagal diambil -> ulang tanpa gambar
        print(f"[tren] analisis dengan thumbnail gagal ({str(e)[:120]}), ulang tanpa gambar")
        return llm.ask_json(SYSTEM, prompt, SCHEMA, effort="high")


def run(contoh: bool = False) -> dict:
    d = pola.baca()
    tanggal = pola.hari_ini()
    if d["hari_ini"].get("tanggal") == tanggal and d["hari_ini"]["ids"]:
        print("[tren] Sesi belajar hari ini sudah jalan.")
        return d
    video = DATA_CONTOH if contoh else cari_tren(set(d["video_dipelajari"]))
    if not video:
        print("[tren] Tidak ada Shorts baru untuk dipelajari hari ini.")
        return d
    hasil = analisis(video, d)

    baru, dipakai = [], set()
    for p in hasil["pola"]:
        if p["agent"] in dipakai:  # maksimal 1 pola per karyawan per hari
            continue
        dipakai.add(p["agent"])
        contoh_v = [video[i - 1] for i in p.get("contoh", []) if 1 <= i <= len(video)][:3]
        baru.append({
            "id": pola.id_baru({"pola": d["pola"] + baru}), "tanggal": tanggal, "agent": p["agent"],
            "nama": p["nama"].strip()[:60], "instruksi": p["instruksi"].strip()[:300], "alasan": p["alasan"].strip()[:200],
            "contoh_video": [{"judul": v["judul"], "url": f"https://youtube.com/shorts/{v['id']}", "views": v["views"]}
                             for v in contoh_v],
            "pengaturan": pola.bersihkan_pengaturan(p["agent"], p.get("pengaturan") or {}),
            "status": "baru", "dipakai": [],
        })
    if contoh:
        return {"ringkasan": hasil["ringkasan"], "pola": baru}

    d["pola"] += baru
    d["hari_ini"] = {"tanggal": tanggal, "ids": [p["id"] for p in baru]}
    d["video_dipelajari"] += [v["id"] for v in video]
    d["laporan"].append({"tanggal": tanggal, "ringkasan": hasil["ringkasan"], "video_dipelajari": len(video),
                         "pola": [p["id"] for p in baru]})
    pola.simpan(d)

    s = st.Status.lanjutkan()
    s.data["belajar_harian"] = {"tanggal": tanggal, "ringkasan": hasil["ringkasan"],
                                "pola": [{"agent": p["agent"], "nama": p["nama"]} for p in baru],
                                "ringkas": pola.ringkas(d)}
    s.log("riset", f"Belajar harian: {len(baru)} pola baru dari {len(video)} Shorts trending")
    s.write(push=True)

    if telegram.aktif():
        telegram.kirim_pesan(
            f"📚 <b>Hari ini tim belajar</b> (dari {len(video)} Shorts yang lagi ramai)\n\n{esc(hasil['ringkasan'])}\n\n"
            + "\n".join(f"• <b>{pola.AGENTS[p['agent']]}</b>: {esc(p['nama'])}. {esc(p['alasan'])}" for p in baru)
            + "\n\nSemua pola ini dicoba di video siang ini. Ketik /pola untuk lihat buku pola."
        )
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--contoh", action="store_true")
    a = ap.parse_args()
    out = run(a.contoh)
    print(json.dumps(out.get("pola", out)[-5:] if isinstance(out, dict) else out, ensure_ascii=False, indent=2))
