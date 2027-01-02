"""Sesi belajar mingguan: baca performa video di YouTube + masukan pemilik, lalu perbarui memori tim.

python -m bot.belajar            # jalankan sesi belajar
python -m bot.belajar --contoh   # uji tanpa API YouTube (data contoh)
"""
from __future__ import annotations

import argparse
import json
from html import escape as esc
from datetime import datetime, timedelta, timezone

from . import llm, pelajaran, pola, telegram
from . import status as st

WIB = timezone(timedelta(hours=7))

SYSTEM = (
    "Kamu analis konten YouTube Shorts untuk channel berbahasa Inggris (penonton global) tentang fakta unik dari "
    "hal sederhana. Arahan untuk Rara dan Nara tulis dalam bahasa Inggris. Tugasmu: menarik pelajaran yang bisa langsung dipakai tim (Rara si periset dan "
    "Nara si penulis naskah) dari data performa dan masukan pemilik channel. Jujur soal ketidakpastian: "
    "dengan sedikit video, sebut pola sebagai dugaan, jangan kesimpulan pasti. Setiap poin singkat (maks 20 kata) "
    "dan bisa ditindaklanjuti."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "ringkasan": {"type": "string", "description": "2-3 kalimat ringkasan pelajaran minggu ini"},
        "yang_berhasil": {"type": "array", "items": {"type": "string"}, "description": "maks 6 poin"},
        "yang_kurang": {"type": "array", "items": {"type": "string"}, "description": "maks 6 poin"},
        "aturan_riset": {"type": "array", "items": {"type": "string"}, "description": "maks 6 arahan untuk Rara"},
        "aturan_naskah": {"type": "array", "items": {"type": "string"}, "description": "maks 6 arahan untuk Nara (hook, gaya visual/ilustrasi, gaya bahasa, panjang)"},
        "kategori_favorit": {"type": "array", "items": {"type": "string"}, "description": "maks 5 kategori topik dengan performa terbaik"},
        "topik_dihindari": {"type": "array", "items": {"type": "string"}, "description": "maks 6 jenis topik yang sebaiknya dihindari"},
        "poin_dashboard": {"type": "array", "items": {"type": "string"}, "description": "3 poin super singkat (maks 8 kata) untuk ditampilkan di dashboard"},
        "penilaian_pola": {
            "type": "array",
            "description": "Penilaian untuk setiap pola berstatus 'dicoba' atau 'terbukti' yang ada datanya",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "status": {"type": "string", "enum": ["terbukti", "gagal", "dicoba"],
                               "description": "dicoba = data belum cukup"},
                    "alasan": {"type": "string", "description": "maks 20 kata"},
                },
                "required": ["id", "status", "alasan"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["ringkasan", "yang_berhasil", "yang_kurang", "aturan_riset", "aturan_naskah",
                 "kategori_favorit", "topik_dihindari", "poin_dashboard", "penilaian_pola"],
    "additionalProperties": False,
}


def kumpulkan_data(history: dict) -> list[dict]:
    """Statistik tiap video (maks 30 terakhir). Analytics dipakai bila izinnya ada, kalau tidak hanya statistik dasar."""
    from . import upload
    posted = [p for p in history["posted"] if p.get("video_id")][-30:]
    if not posted:
        return []
    yt = upload._youtube()
    ids = [p["video_id"] for p in posted]
    stat = {}
    r = yt.videos().list(part="statistics,contentDetails", id=",".join(ids)).execute()
    for it in r.get("items", []):
        s = it["statistics"]
        stat[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                          "komentar": int(s.get("commentCount", 0))}
    analytics = upload.analytics_per_video(ids, posted[0]["tanggal"][:10])
    data = []
    for p in posted:
        vid = p["video_id"]
        komentar = upload.komentar_teratas(vid, 8)
        data.append({
            "tanggal": p["tanggal"][:10], "topik": p["topik"], "judul": p["judul"], "kategori": p.get("kategori"),
            "pola_dipakai": p.get("pola", []),
            **stat.get(vid, {}), **analytics.get(vid, {}), "contoh_komentar": komentar,
        })
    return data


DATA_CONTOH = [
    {"tanggal": "2026-11-20", "topik": "Lubang di tutup pulpen", "judul": "Lubang kecil di tutup pulpen ternyata menyelamatkan nyawa!",
     "kategori": "alat tulis dan sekolah", "views": 4200, "likes": 310, "komentar": 54, "rata_detik_ditonton": 48.0,
     "persen_ditonton": 71.0, "subscriber_baru": 22, "contoh_komentar": ["B! aku tau dong", "baru tau sumpah"]},
    {"tanggal": "2026-11-21", "topik": "Sejarah huruf QWERTY", "judul": "Kenapa huruf di keyboard diacak?",
     "kategori": "teknologi yang kita pakai tiap hari", "views": 900, "likes": 40, "komentar": 6, "rata_detik_ditonton": 22.0,
     "persen_ditonton": 32.0, "subscriber_baru": 1, "contoh_komentar": ["udah tau"]},
]


def run(contoh: bool = False) -> dict:
    from .main import load_history
    history = load_history()
    data = DATA_CONTOH if contoh else kumpulkan_data(history)
    masukan = pelajaran.baca_masukan(60)
    lama = pelajaran.baca()
    buku = pola.baca()
    dinilai = [{k: p[k] for k in ("id", "agent", "nama", "instruksi", "status", "dipakai")}
               for p in buku["pola"] if p["status"] in ("dicoba", "terbukti")]
    if not data and not masukan:
        print("[belajar] Belum ada video atau masukan untuk dipelajari.")
        return lama

    prompt = f"""Data performa video (terbaru di bawah):
{json.dumps(data, ensure_ascii=False, indent=1)}

Masukan pemilik channel 60 hari terakhir (catatan revisi, video yang dibuat ulang, dilewati, disetujui):
{json.dumps(masukan, ensure_ascii=False, indent=1)}

Pelajaran minggu lalu (perbarui, jangan sekadar diulang; buang yang tidak terbukti):
{json.dumps({k: lama[k] for k in ("ringkasan", "yang_berhasil", "yang_kurang", "aturan_riset", "aturan_naskah", "kategori_favorit", "topik_dihindari")}, ensure_ascii=False, indent=1)}

Aturan pemilik yang sudah permanen (jangan diubah, cukup jangan bertentangan):
{json.dumps(lama["aturan_pemilik"], ensure_ascii=False)}

Buku pola (dipelajari tiap pagi dari Shorts yang lagi ramai, lalu dicoba di video kita).
'dipakai' = tanggal video yang memakainya; cocokkan dengan 'pola_dipakai' di data performa:
{json.dumps(dinilai, ensure_ascii=False, indent=1)}
Nilai tiap pola: 'terbukti' kalau video yang memakainya lebih bagus dari rata-rata channel (terutama
persen_ditonton), 'gagal' kalau jelas lebih buruk, 'dicoba' kalau datanya belum cukup (mis. baru 1 video).

Petunjuk membaca data: 'persen_ditonton' dan 'rata_detik_ditonton' paling penting untuk Shorts
(seberapa lama orang bertahan), lalu views, komentar (tanda penonton terlibat), dan subscriber_baru.
Masukan pemilik yang berulang (mis. sering minta topik tertentu, atau sering membuat ulang karena alasan sama)
harus jadi arahan."""
    baru = llm.ask_json(SYSTEM, prompt, SCHEMA, effort="high")
    poin = baru.pop("poin_dashboard", [])[:3]
    penilaian = baru.pop("penilaian_pola", [])
    hasil = {**lama, **baru, "diperbarui": datetime.now(WIB).isoformat(timespec="seconds"),
             "video_dianalisis": len(data)}
    if not contoh:
        pelajaran.simpan(hasil)
        n_pola = pola.nilai(penilaian)
        if n_pola:
            print(f"[belajar] {n_pola} pola dinilai ulang")
        s = st.Status.lanjutkan()
        s.data["pelajaran"] = {"diperbarui": hasil["diperbarui"], "poin": poin, "video_dianalisis": len(data)}
        s.log("riset", "Sesi belajar mingguan selesai: " + (poin[0] if poin else "memori diperbarui"))
        s.write(push=True)
        if telegram.aktif():
            telegram.kirim_pesan(
                f"🧠 <b>Laporan belajar mingguan</b> ({len(data)} video)\n\n{esc(hasil['ringkasan'])}\n\n"
                + "<b>Yang berhasil:</b>\n" + "\n".join(f"• {esc(x)}" for x in hasil["yang_berhasil"][:4])
                + "\n\n<b>Perubahan untuk minggu depan:</b>\n"
                + "\n".join(f"• {esc(x)}" for x in (hasil["aturan_riset"][:2] + hasil["aturan_naskah"][:2]))
                + (f"\n\n📚 Buku pola: {n_pola} pola dinilai ulang. Ketik /pola untuk lihat." if n_pola else "")
                + "\n\nKetik /pelajaran untuk detail, atau /aturan &lt;teks&gt; untuk menambah aturan permanen."
            )
    return {**hasil, "poin_dashboard": poin}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--contoh", action="store_true")
    a = ap.parse_args()
    print(json.dumps(run(a.contoh), ensure_ascii=False, indent=2))
