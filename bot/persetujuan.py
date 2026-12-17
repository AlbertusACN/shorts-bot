"""Alur persetujuan: video menunggu di data/pending.json sampai pemilik channel menyetujui lewat Telegram.

python -m bot.persetujuan cek   -> baca jawaban Telegram, tulis 'aksi' (upload|ulang|none) ke GITHUB_OUTPUT
"""
from __future__ import annotations

import json
from html import escape as esc
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import pelajaran, pola
from . import status as st
from . import telegram

ROOT = Path(__file__).resolve().parent.parent
PENDING = ROOT / "data" / "pending.json"
OFFSET = ROOT / "data" / "telegram_offset.json"
WIB = timezone(timedelta(hours=7))
MAKS_ULANG = int(os.getenv("MAKS_BUAT_ULANG", "3"))
JAM_PENGINGAT = 18  # WIB
JAM_KEDALUWARSA = 23  # WIB: lewat jam ini video hari itu tidak diposting


def baca() -> dict | None:
    if PENDING.exists():
        d = json.loads(PENDING.read_text())
        return d or None
    return None


def simpan(d: dict | None):
    PENDING.write_text(json.dumps(d or {}, ensure_ascii=False, indent=2))


def tombol(run_id: str):
    return [[("✅ Setujui", f"ok:{run_id}")], [("🔁 Buat ulang", f"ulang:{run_id}"), ("⏭ Lewati hari ini", f"skip:{run_id}")]]


def minta(pending: dict, video: Path):
    """Simpan status menunggu dan kirim pratinjau ke Telegram."""
    pending["status"] = "menunggu"
    simpan(pending)
    if not telegram.aktif():
        print("[persetujuan] TELEGRAM_* belum diatur, pratinjau tidak dikirim.")
        return
    from .upload import label_tayang
    caption = (
        f"🎬 <b>Video hari ini siap ditinjau</b>\n\n"
        f"<b>Judul:</b> {esc(pending['judul'])}\n"
        f"<b>Topik:</b> {esc(pending['topik'])}\n"
        f"<b>Sumber:</b> {esc(', '.join(pending.get('sumber', [])[:2])) or '-'}\n\n"
        f"Kalau disetujui, tayang {label_tayang()}, jam ramai penonton di Amerika. Batas setuju jam 23:00 WIB.\n"
        f"Mau ada yang diubah? Ketik catatanmu di chat ini dulu, lalu tekan Buat ulang."
    )
    if pending.get("percobaan", 1) > 1:
        caption = f"(Versi ke-{pending['percobaan']})\n" + caption
    telegram.kirim_video(video, caption, tombol(pending["run_id"]))


def _output(aksi: str, pending: dict | None):
    print(f"[persetujuan] aksi = {aksi}")
    out = os.getenv("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"aksi={aksi}\n")
            if pending:
                f.write(f"run_id={pending.get('run_id', '')}\n")
                f.write(f"gh_run_id={pending.get('gh_run_id', '')}\n")
                f.write(f"catatan={(pending.get('catatan') or '').replace(chr(10), ' ')[:500]}\n")


def _status_upload(task: str, status: str = "queued", log: str | None = None):
    s = st.Status.lanjutkan()
    s.set("upload", status, task, 0, log)


BANTUAN = (
    "🤖 <b>Perintah tim</b>\n"
    "/aturan &lt;teks&gt; – tambah aturan permanen (mis. /aturan jangan bahas topik horor)\n"
    "/aturan – lihat semua aturan\n"
    "/hapus &lt;nomor&gt; – hapus aturan\n"
    "/pelajaran – lihat hasil belajar tim\n"
    "/pola – lihat hal baru yang dipelajari tim hari ini\n\n"
    "Saat ada video menunggu, pesan biasa dianggap catatan revisi untuk tombol Buat ulang."
)


def _perintah(teks: str):
    cmd, _, arg = teks.strip().partition(" ")
    cmd = cmd.split("@")[0].lower()
    if cmd == "/aturan" and arg.strip():
        n = pelajaran.tambah_aturan(arg)
        telegram.kirim_pesan(f"📌 Aturan #{n} disimpan. Semua video berikutnya akan mengikutinya.")
    elif cmd == "/aturan":
        a = pelajaran.baca()["aturan_pemilik"]
        telegram.kirim_pesan("📌 <b>Aturan permanen</b>\n" + ("\n".join(f"{i + 1}. {esc(x)}" for i, x in enumerate(a))
                                                            or "Belum ada. Tambah dengan /aturan &lt;teks&gt;"))
    elif cmd == "/hapus":
        lama = pelajaran.hapus_aturan(int(arg)) if arg.strip().isdigit() else None
        telegram.kirim_pesan(f"🗑 Aturan dihapus: {esc(lama)}" if lama else "Nomor aturan tidak ditemukan. Cek dengan /aturan")
    elif cmd == "/pelajaran":
        p = pelajaran.baca()
        if not p.get("diperbarui"):
            telegram.kirim_pesan("🧠 Tim belum punya hasil belajar. Sesi belajar berjalan tiap Minggu setelah ada video yang tayang.")
        else:
            telegram.kirim_pesan(
                f"🧠 <b>Hasil belajar</b> ({p['video_dianalisis']} video, {p['diperbarui'][:10]})\n\n{esc(p['ringkasan'])}\n\n"
                + "<b>Berhasil:</b>\n" + "\n".join(f"• {esc(x)}" for x in p["yang_berhasil"])
                + "\n\n<b>Kurang:</b>\n" + "\n".join(f"• {esc(x)}" for x in p["yang_kurang"]))
    elif cmd == "/pola":
        d = pola.baca()
        hari = pola.pola_hari_ini(d)
        r = pola.ringkas(d)
        telegram.kirim_pesan(
            "📚 <b>Buku pola tim</b>\n\n"
            + ("<b>Dipelajari hari ini:</b>\n" + "\n".join(
                f"• {pola.AGENTS[p['agent']]}: {esc(p['nama'])}. {esc(p['instruksi'])}" for p in hari)
               if hari else "Belum ada pola baru hari ini (sesi belajar jalan tiap 06:00 WIB).")
            + "\n\n<b>Total per karyawan</b> (✅ terbukti / 🧪 dicoba / ❌ gagal):\n"
            + "\n".join(f"• {n}: {r[a]['total']} pola (✅{r[a]['terbukti']} 🧪{r[a]['dicoba'] + r[a]['baru']} ❌{r[a]['gagal']})"
                        for a, n in pola.AGENTS.items()))
    else:
        telegram.kirim_pesan(BANTUAN)


def cek() -> str:
    pending = baca()
    if not telegram.aktif():
        _output("none", pending)
        return "none"

    offset = json.loads(OFFSET.read_text())["offset"] if OFFSET.exists() else 0
    jawaban, offset = telegram.ambil_jawaban(offset)
    OFFSET.write_text(json.dumps({"offset": offset}))
    menunggu = bool(pending) and pending.get("status") == "menunggu"
    rid = (pending or {}).get("run_id")
    aksi = "none"

    for j in jawaban:
        if j["jenis"] == "teks":
            if j["data"].startswith("/"):
                _perintah(j["data"])
            elif pending and pending.get("status") == "menunggu":
                pending["catatan"] = j["data"][:500]
                pelajaran.catat_masukan("catatan", j["data"][:500], pending)
                telegram.kirim_pesan("📝 Catatan disimpan dan jadi bahan belajar tim. Tekan <b>🔁 Buat ulang</b> "
                                     "di video tadi supaya dipakai sekarang. Mau berlaku untuk semua video? "
                                     "Kirim sebagai /aturan &lt;teks&gt;.")
            else:
                pelajaran.catat_masukan("catatan", j["data"][:500])
                telegram.kirim_pesan("📝 Masukan dicatat untuk sesi belajar tim. Supaya langsung berlaku di semua "
                                     "video, kirim sebagai /aturan &lt;teks&gt;.")
            continue
        perintah, _, target = j["data"].partition(":")
        if not pending or target != rid or pending.get("status") != "menunggu":
            telegram.jawab_tombol(j["id"], "Video ini sudah tidak berlaku atau sudah diproses.")
            continue
        if perintah == "ok":
            pending["status"] = "disetujui"
            pelajaran.catat_masukan("setuju", "", pending)
            telegram.jawab_tombol(j["id"], "Disetujui! Uli segera mengunggah.")
            telegram.kirim_pesan(f"✅ Disetujui. Uli mengunggah <b>{esc(pending['judul'])}</b> sekarang.")
            aksi = "upload"
        elif perintah == "ulang":
            if pending.get("percobaan", 1) >= MAKS_ULANG:
                telegram.jawab_tombol(j["id"], f"Batas {MAKS_ULANG} versi per hari tercapai.")
                telegram.kirim_pesan(f"⚠️ Sudah {MAKS_ULANG} versi hari ini. Pilih Setujui atau Lewati.")
                continue
            pending["status"] = "buat_ulang"
            pelajaran.catat_masukan("buat_ulang", pending.get("catatan", ""), pending)
            telegram.jawab_tombol(j["id"], "Oke, dibuat ulang.")
            telegram.kirim_pesan("🔁 Siap! Tim membuat versi baru, sekitar 10 menit lagi dikirim ke sini.")
            aksi = "ulang"
        elif perintah == "skip":
            pending["status"] = "dilewati"
            pelajaran.catat_masukan("lewati", pending.get("catatan", ""), pending)
            telegram.jawab_tombol(j["id"], "Oke, hari ini tidak posting.")
            telegram.kirim_pesan("⏭ Video hari ini dilewati. Besok tim bekerja lagi seperti biasa.")
            _status_upload("Dilewati hari ini", "idle", "Video hari ini dilewati oleh pemilik channel")

    sekarang = datetime.now(WIB)
    if menunggu and pending["status"] == "menunggu":
        if sekarang.hour >= JAM_KEDALUWARSA:
            pending["status"] = "kedaluwarsa"
            pelajaran.catat_masukan("kedaluwarsa", "", pending)
            telegram.kirim_pesan("⌛ Video hari ini tidak disetujui sampai jam 23:00, jadi tidak diposting.")
            _status_upload("Tidak disetujui hari ini", "idle", "Video kedaluwarsa tanpa persetujuan")
        elif sekarang.hour >= JAM_PENGINGAT and not pending.get("diingatkan"):
            pending["diingatkan"] = True
            telegram.kirim_pesan(f"⏰ Pengingat: video <b>{esc(pending['judul'])}</b> belum disetujui. Tayang "
                                 f"{label_tayang()} kalau disetujui sekarang.",
                                 tombol(rid))
    if pending:
        simpan(pending)
    _output(aksi, pending)
    return aksi


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "cek":
        cek()
    else:
        print(__doc__)
