"""Jalankan satu putaran pipeline: riset -> naskah -> suara -> editor -> upload.

Contoh:
  python -m bot.main                  # putaran penuh (dipakai GitHub Actions)
  python -m bot.main --dry-run        # buat video tapi tidak upload
  python -m bot.main --sample --dry-run --silent-audio   # uji render tanpa API apa pun
  python -m bot.main --refresh-views  # hanya perbarui jumlah view di dashboard
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import status as st

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "history.json"
WORK = ROOT / "work"
WIB = timezone(timedelta(hours=7))

SAMPLE_RISET = {
    "topik": "Lubang kecil di tutup pulpen",
    "fakta": "Banyak tutup pulpen punya lubang kecil di ujungnya supaya udara tetap bisa lewat bila tutupnya tidak sengaja tertelan.",
    "detail_pendukung": ["Desain ini dipakai produsen besar sejak lama", "Tujuannya mengurangi risiko tersedak"],
    "sumber": ["https://www.bicworld.com"],
    "kata_kunci_visual": ["pen close up", "writing notebook"],
}
SAMPLE_NASKAH = {
    "judul": "Lubang kecil di tutup pulpen ternyata bisa menyelamatkan nyawa!",
    "tokoh": "a classic blue ballpoint pen with a transparent body and a blue cap with a tiny hole at the tip",
    "adegan": [
        {"narasi": "Benda kecil di meja kamu ini ternyata dirancang untuk menyelamatkan nyawa.",
         "visual": "A blue ballpoint pen lying on a wooden study desk next to a notebook, dramatic spotlight, close-up"},
        {"narasi": "Coba lihat ujung tutup pulpen. Ada lubang kecil di sana.",
         "visual": "Extreme macro close-up of the tip of a blue pen cap showing a tiny hole"},
        {"narasi": "Banyak orang mengira lubang itu untuk menjaga tinta tetap lancar.",
         "visual": "A curious cartoon student scratching head while looking at a pen, thought bubble with ink drops"},
        {"narasi": "Padahal alasannya jauh lebih penting dari itu.",
         "visual": "A pen cap glowing on a dark background like an important discovery"},
        {"narasi": "Banyak orang punya kebiasaan menggigit tutup pulpen saat berpikir.",
         "visual": "A cartoon teenager in a classroom chewing on a pen cap while thinking"},
        {"narasi": "Kadang tutup itu bisa tergelincir dan masuk ke tenggorokan.",
         "visual": "Simple friendly medical diagram of a throat with a small pen cap slipping down, side view"},
        {"narasi": "Kalau tutupnya rapat, saluran napas bisa tertutup total.",
         "visual": "Medical illustration of an airway blocked by a pen cap, red warning glow"},
        {"narasi": "Karena itu, produsen pulpen menambahkan lubang kecil di ujungnya.",
         "visual": "A factory engineer designing a pen cap on a blueprint, cozy workshop"},
        {"narasi": "Lubang ini memberi celah supaya udara masih bisa masuk ke paru-paru.",
         "visual": "Medical illustration of air flowing through a tiny hole in a pen cap into lungs, blue airflow arrows"},
        {"narasi": "Waktu yang sedikit itu sangat berharga untuk pertolongan pertama.",
         "visual": "A teacher helping a student with first aid in a bright classroom, stopwatch floating"},
        {"narasi": "Ada juga tutup pulpen berbentuk sirip dengan celah di samping. Fungsinya sama.",
         "visual": "Several different pen caps with vents and fins arranged neatly on white background"},
        {"narasi": "Desain sesederhana ini sudah menyelamatkan banyak anak di seluruh dunia.",
         "visual": "Happy children from around the world holding pens in front of a globe"},
        {"narasi": "Mulai sekarang, coba perhatikan tutup pulpen di sekitarmu.",
         "visual": "A hand holding a pen cap up to the light near a window, warm sunlight"},
        {"narasi": "Follow supaya tidak ketinggalan fakta unik besok!",
         "visual": "A cheerful cartoon pen character waving goodbye on a colorful desk"},
    ],
    "deskripsi": "Lubang kecil di tutup pulpen ternyata punya fungsi penting. Sumber: bicworld.com",
    "tags": ["fakta unik", "pulpen", "tahukah kamu"],
    "hashtags": ["#faktaunik", "#tahukahkamu", "#Shorts"],
}


def load_history() -> dict:
    if HISTORY.exists():
        return json.loads(HISTORY.read_text())
    return {"posted": []}


def save_history(h: dict):
    HISTORY.write_text(json.dumps(h, ensure_ascii=False, indent=2))


def refresh_views(history: dict, s: st.Status):
    from . import upload
    ids = [p["video_id"] for p in history["posted"] if p.get("video_id")]
    if not ids:
        return
    v = upload.views(ids[-50:])
    for p in history["posted"]:
        if p.get("video_id") in v:
            p["views"] = v[p["video_id"]]
    last = history["posted"][-1]
    s.set_latest(last["judul"], last.get("views", 0), posted_total=len(ids))


def unggah_disetujui(history: dict, posted_total: int) -> int:
    from . import persetujuan, telegram, upload
    pending = persetujuan.baca()
    if not pending or pending.get("status") != "disetujui":
        print("Tidak ada video yang disetujui.")
        return 0
    s = st.Status.lanjutkan()
    video = WORK / pending["run_id"] / "short.mp4"
    try:
        s.set("upload", "working", "Mengunggah ke YouTube", 0.05, "Disetujui, mulai mengunggah")
        vid = upload.run(video, pending["judul"], pending["deskripsi"], pending["tags"],
                         on_progress=lambda p: s.set("upload", "working", "Mengunggah ke YouTube", p))
        jadwal = upload.jadwal_tayang()
        info = f"tayang {os.getenv('YT_PUBLISH_TIME', '19:00')} WIB" if jadwal else "langsung tayang"
        s.set("upload", "done", f"Terunggah: youtu.be/{vid}", 1, f"Terunggah youtu.be/{vid} ({info})")
        s.set_latest(pending["judul"], 0, posted_total=posted_total + 1)
        history["posted"].append({k: pending.get(k) for k in ("tanggal", "topik", "judul", "sumber", "kategori")} | {"video_id": vid})
        save_history(history)
        pending["status"] = "diunggah"
        pending["video_id"] = vid
        persetujuan.simpan(pending)
        if telegram.aktif():
            telegram.kirim_pesan(f"🚀 Terunggah: https://youtu.be/{vid} ({info}).")
        s.idle_all()
        return 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        s.set("upload", "error", f"Gagal: {str(e)[:120]}", 0, f"ERROR upload: {str(e)[:200]}")
        if telegram.aktif():
            telegram.kirim_pesan("❌ Upload gagal: " + str(e)[:300].replace("<", "(").replace(">", ")"))
        return 1


# ====================================================================== format EDUKASI 3D
def _gh_output(**kv):
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def tahap_rencana_3d(args, history: dict, posted_total: int) -> int:
    """Rara -> Nara -> Sora (ElevenLabs) -> rencana render. Hasil: work/<run_id>/rencana.json"""
    from . import naskah3d, persetujuan, rencana3d, suara_el
    run_id = datetime.now(WIB).strftime("%Y-%m-%d-%H%M")
    sebelumnya = persetujuan.baca() if args.pratinjau else None
    hari_ini = datetime.now(WIB).strftime("%Y-%m-%d")
    lanjut = sebelumnya if sebelumnya and sebelumnya.get("tanggal") == hari_ini else None
    hindari = [p["topik"] for p in history["posted"]] + (lanjut or {}).get("topik_ditolak", [])
    s = st.Status(run_id, posted_total)
    workdir = WORK / run_id
    workdir.mkdir(parents=True, exist_ok=True)
    current = "riset"
    try:
        s.set("riset", "working", "Mencari ide cerita 'naik level'", 0.2, "Mulai riset topik baru")
        if args.sample:
            riset = json.loads((ROOT / "data" / "contoh3d" / "riset.json").read_text())
        else:
            riset = naskah3d.riset(hindari, args.catatan)
        (workdir / "riset.json").write_text(json.dumps(riset, ensure_ascii=False, indent=2))
        s.set("riset", "done", f"Topik: {riset['topik']}", 1, f"Topik terpilih: {riset['topik']}")
        current = "naskah"
        s.set("naskah", "working", f"Menulis naskah & adegan 3D: {riset['topik']}", 0.3)
        if args.sample:
            naskah = json.loads((ROOT / "data" / "contoh3d" / "naskah.json").read_text())
        else:
            naskah = naskah3d.naskah(riset, args.catatan)
        (workdir / "naskah.json").write_text(json.dumps(naskah, ensure_ascii=False, indent=2))
        s.set("naskah", "done", naskah["judul"], 1, f"Naskah siap, {len(naskah['scenes'])} adegan 3D")
        current = "suara"
        s.set("suara", "working", "Merekam narasi ElevenLabs", 0.05)
        mp3 = ROOT / "data" / "contoh3d" / "narasi.mp3"
        if args.sample and mp3.exists():  # narasi buatan pemilik channel untuk video contoh
            from . import narasi_mp3
            suara = narasi_mp3.run(mp3, [sc["narration"] for sc in naskah["scenes"]], workdir)
        else:
            suara = suara_el.run([sc["narration"] for sc in naskah["scenes"]], workdir, hening=args.silent_audio,
                                 on_progress=lambda p: s.set("suara", "working", "Merekam narasi ElevenLabs", p))
        rencana = rencana3d.buat(naskah, suara)
        rencana3d.simpan(rencana, workdir / "rencana.json")
        s.set("suara", "done", f"Narasi {rencana['total']:.0f} detik", 1,
              f"Suara selesai, {rencana['total']:.0f} detik, dibagi ke {len(rencana['potongan'])} komputer render")
        s.set("editor", "working", f"Merender 3D di {len(rencana['potongan'])} komputer sekaligus", 0.05)
        (workdir / "meta.json").write_text(json.dumps({
            "run_id": run_id, "hari_ini": hari_ini, "topik": riset["topik"], "sumber": riset.get("sumber", []),
            "kategori": riset.get("kategori"), "lanjut": lanjut}, ensure_ascii=False))
        _gh_output(run_id=run_id, matrix=rencana3d.matrix(rencana))
        print(f"[3d] rencana siap: {rencana['total']:.1f} s, {len(rencana['potongan'])} job render")
        return 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        s.set(current, "error", f"Gagal: {str(e)[:120]}", 0, f"ERROR: {str(e)[:200]}")
        return 1


def tahap_rakit_3d(args, history: dict, posted_total: int) -> int:
    """Gabungkan frame render + audio + subtitle, lalu kirim pratinjau Telegram / upload."""
    from . import persetujuan, rakit3d
    workdir = WORK / args.run_id
    rencana = json.loads((workdir / "rencana.json").read_text())
    naskah = json.loads((workdir / "naskah.json").read_text())
    meta = json.loads((workdir / "meta.json").read_text())
    s = st.Status.lanjutkan()
    current = "editor"
    try:
        s.set("editor", "working", "Menggabungkan video, subtitle, efek suara & musik", 0.6)
        out = workdir / "short.mp4"
        rakit3d.run(rencana, workdir / "frames", workdir, out,
                    on_progress=lambda p: s.set("editor", "working", "Menggabungkan video & subtitle", 0.6 + 0.4 * p))
        s.set("editor", "done", "Video 3D siap", 1, f"Render selesai ({out.stat().st_size / 1e6:.1f} MB)")
        current = "upload"
        deskripsi = naskah["deskripsi"] + "\n\n" + " ".join(naskah["hashtags"])
        entry = {"tanggal": args.run_id, "topik": meta["topik"], "judul": naskah["judul"], "kategori": meta.get("kategori"),
                 "sumber": meta.get("sumber", []), "video_id": None}
        if args.pratinjau:
            lanjut = meta.get("lanjut")
            pending = {
                **entry, "run_id": args.run_id, "tanggal": meta["hari_ini"], "gh_run_id": os.getenv("GITHUB_RUN_ID", ""),
                "deskripsi": deskripsi, "tags": naskah["tags"], "catatan": "",
                "percobaan": (lanjut or {}).get("percobaan", 0) + 1,
                "topik_ditolak": (lanjut or {}).get("topik_ditolak", []) + ([lanjut["topik"]] if lanjut else []),
            }
            persetujuan.minta(pending, out)
            s.set("upload", "queued", "Menunggu persetujuan", 0, "Pratinjau dikirim, menunggu persetujuan")
            return 0
        if args.dry_run:
            s.set("upload", "done", "Mode uji: tidak diunggah", 1, f"Dry run, video ada di {out}")
            s.idle_all()
            return 0
        from . import upload
        vid = upload.run(out, naskah["judul"], deskripsi, naskah["tags"],
                         on_progress=lambda p: s.set("upload", "working", "Mengunggah ke YouTube", p))
        entry["video_id"] = vid
        s.set("upload", "done", f"Terunggah: youtu.be/{vid}", 1, f"Terunggah youtu.be/{vid}")
        history["posted"].append(entry)
        save_history(history)
        s.set_latest(naskah["judul"], 0, posted_total=posted_total + 1)
        s.idle_all()
        return 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        s.set(current, "error", f"Gagal: {str(e)[:120]}", 0, f"ERROR: {str(e)[:200]}")
        return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="jangan upload ke YouTube")
    ap.add_argument("--sample", action="store_true", help="pakai naskah contoh, tanpa Claude API")
    ap.add_argument("--silent-audio", action="store_true", help="pakai audio hening, tanpa TTS")
    ap.add_argument("--refresh-views", action="store_true", help="hanya perbarui view di dashboard")
    ap.add_argument("--pratinjau", action="store_true",
                    help="buat video lalu kirim ke Telegram untuk disetujui (tidak langsung upload)")
    ap.add_argument("--unggah-disetujui", action="store_true", help="unggah video yang sudah disetujui")
    ap.add_argument("--catatan", default="", help="catatan revisi dari pemilik channel")
    ap.add_argument("--tahap", choices=["rencana3d", "rakit3d"], help="format edukasi 3D: tahap yang dijalankan")
    ap.add_argument("--run-id", default="", help="untuk --tahap rakit3d: folder work/<run_id>")
    args = ap.parse_args()

    history = load_history()
    posted_total = sum(1 for p in history["posted"] if p.get("video_id"))
    run_id = datetime.now(WIB).strftime("%Y-%m-%d-%H%M")

    if args.refresh_views:
        s = st.Status(run_id, posted_total)
        s.idle_all()
        refresh_views(history, s)
        save_history(history)
        return 0

    if args.unggah_disetujui:
        return unggah_disetujui(history, posted_total)

    if args.tahap == "rencana3d":
        return tahap_rencana_3d(args, history, posted_total)
    if args.tahap == "rakit3d":
        return tahap_rakit_3d(args, history, posted_total)

    from . import persetujuan
    sebelumnya = persetujuan.baca() if args.pratinjau else None
    hari_ini = datetime.now(WIB).strftime("%Y-%m-%d")
    lanjut = sebelumnya if sebelumnya and sebelumnya.get("tanggal") == hari_ini else None
    hindari = [p["topik"] for p in history["posted"]] + (lanjut or {}).get("topik_ditolak", [])

    s = st.Status(run_id, posted_total)
    WORK.mkdir(exist_ok=True)
    workdir = WORK / run_id
    workdir.mkdir(exist_ok=True)
    current = "riset"
    try:
        # 1. Rara - riset
        s.set("riset", "working", "Mencari fakta unik hari ini", 0.2, "Mulai riset topik baru")
        if args.sample:
            riset = SAMPLE_RISET
        else:
            from . import riset as riset_mod
            riset = riset_mod.run(hindari, args.catatan)
        (workdir / "riset.json").write_text(json.dumps(riset, ensure_ascii=False, indent=2))
        s.set("riset", "done", f"Topik: {riset['topik']}", 1, f"Topik terpilih: {riset['topik']}")

        # 2. Nara - naskah
        current = "naskah"
        s.set("naskah", "working", f"Menulis naskah: {riset['topik']}", 0.3)
        if args.sample:
            naskah = SAMPLE_NASKAH
        else:
            from . import naskah as naskah_mod
            naskah = naskah_mod.run(riset, args.catatan)
        (workdir / "naskah.json").write_text(json.dumps(naskah, ensure_ascii=False, indent=2))
        s.set("naskah", "done", naskah["judul"], 1, f"Naskah siap, {len(naskah['adegan'])} adegan")

        # 3. Sora - suara
        current = "suara"
        from . import naskah as naskah_mod2, suara
        adegan = naskah_mod2.ke_adegan(naskah)
        s.set("suara", "working", "Merekam suara narasi", 0.05)
        narasi = suara.run(adegan, workdir, hening=args.silent_audio,
                           on_progress=lambda p: s.set("suara", "working", "Merekam suara narasi", p))
        total = suara.durasi(narasi)
        s.set("suara", "done", f"Narasi {total:.0f} detik", 1, f"Suara selesai, {total:.0f} detik")

        # 4. Edo - editor
        current = "editor"
        from . import editor
        s.set("editor", "working", "Membuat ilustrasi tiap adegan", 0.05)
        out = workdir / "short.mp4"
        editor.run(adegan, narasi, riset.get("kata_kunci_visual", []), workdir, out,
                   on_progress=lambda p: s.set("editor", "working", ("Membuat ilustrasi tiap adegan" if p < 0.35
                                                 else "Menghidupkan gambar jadi video AI" if p < 0.45
                                                 else "Menganimasikan & merender video"), p))
        s.set("editor", "done", "Video siap", 1, f"Render selesai ({out.stat().st_size / 1e6:.1f} MB)")

        # 5. Uli - upload
        current = "upload"
        deskripsi = naskah["deskripsi"] + "\n\n" + " ".join(naskah["hashtags"])
        entry = {
            "tanggal": run_id, "topik": riset["topik"], "judul": naskah["judul"], "kategori": riset.get("kategori"),
            "sumber": riset.get("sumber", []), "video_id": None,
        }
        if args.pratinjau:
            pending = {
                **entry, "run_id": run_id, "tanggal": hari_ini, "gh_run_id": os.getenv("GITHUB_RUN_ID", ""),
                "deskripsi": deskripsi, "tags": naskah["tags"], "catatan": "",
                "percobaan": (lanjut or {}).get("percobaan", 0) + 1,
                "topik_ditolak": (lanjut or {}).get("topik_ditolak", []) + ([lanjut["topik"]] if lanjut else []),
            }
            persetujuan.minta(pending, out)
            s.set("upload", "queued", "Menunggu persetujuan", 0, "Pratinjau dikirim, menunggu persetujuan")
            return 0
        if args.dry_run:
            s.set("upload", "done", "Mode uji: tidak diunggah", 1, f"Dry run, video ada di {out}")
        else:
            from . import upload
            s.set("upload", "working", "Mengunggah ke YouTube", 0.05)
            vid = upload.run(out, naskah["judul"], deskripsi, naskah["tags"],
                             on_progress=lambda p: s.set("upload", "working", "Mengunggah ke YouTube", p))
            entry["video_id"] = vid
            jadwal = upload.jadwal_tayang()
            info = f"tayang {jadwal}" if jadwal else "langsung tayang"
            s.set("upload", "done", f"Terunggah: youtu.be/{vid}", 1, f"Terunggah youtu.be/{vid} ({info})")
            posted_total += 1
            s.set_latest(naskah["judul"], 0, posted_total=posted_total)

        if not args.sample:
            history["posted"].append(entry)
            save_history(history)
        s.idle_all()
        return 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        s.set(current, "error", f"Gagal: {str(e)[:120]}", 0, f"ERROR: {str(e)[:200]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
