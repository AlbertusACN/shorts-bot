"""Memori jangka panjang tim: aturan dari pemilik channel + pelajaran dari performa video.

data/pelajaran.json  -> dibaca Rara & Nara setiap membuat video
data/masukan.json    -> log semua masukan pemilik (catatan, buat ulang, lewati, setujui)
data/PELAJARAN.md    -> versi mudah dibaca manusia
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PELAJARAN = ROOT / "data" / "pelajaran.json"
MASUKAN = ROOT / "data" / "masukan.json"
MD = ROOT / "data" / "PELAJARAN.md"
WIB = timezone(timedelta(hours=7))
MAKS_ATURAN = 25

KOSONG = {
    "diperbarui": None,
    "video_dianalisis": 0,
    "aturan_pemilik": [],       # ditulis kamu lewat /aturan, selalu dipatuhi
    "ringkasan": "",            # ringkasan pelajaran mingguan
    "yang_berhasil": [],
    "yang_kurang": [],
    "aturan_riset": [],         # untuk Rara
    "aturan_naskah": [],        # untuk Nara
    "kategori_favorit": [],     # kategori yang performanya bagus
    "topik_dihindari": [],
}


def _now() -> str:
    return datetime.now(WIB).isoformat(timespec="seconds")


def baca() -> dict:
    if PELAJARAN.exists():
        return {**KOSONG, **json.loads(PELAJARAN.read_text())}
    return dict(KOSONG)


def simpan(p: dict):
    PELAJARAN.write_text(json.dumps(p, ensure_ascii=False, indent=2))
    MD.write_text(ke_markdown(p))


def catat_masukan(jenis: str, teks: str = "", pending: dict | None = None):
    log = json.loads(MASUKAN.read_text()) if MASUKAN.exists() else []
    log.append({"t": _now(), "jenis": jenis, "teks": teks,
                "topik": (pending or {}).get("topik"), "judul": (pending or {}).get("judul")})
    MASUKAN.write_text(json.dumps(log[-300:], ensure_ascii=False, indent=2))


def baca_masukan(hari: int = 60) -> list[dict]:
    if not MASUKAN.exists():
        return []
    batas = (datetime.now(WIB) - timedelta(days=hari)).isoformat()
    return [m for m in json.loads(MASUKAN.read_text()) if m["t"] >= batas]


def tambah_aturan(teks: str) -> int:
    p = baca()
    p["aturan_pemilik"] = (p["aturan_pemilik"] + [teks.strip()[:200]])[-MAKS_ATURAN:]
    simpan(p)
    catat_masukan("aturan", teks)
    return len(p["aturan_pemilik"])


def hapus_aturan(nomor: int) -> str | None:
    p = baca()
    if 1 <= nomor <= len(p["aturan_pemilik"]):
        lama = p["aturan_pemilik"].pop(nomor - 1)
        simpan(p)
        return lama
    return None


def _daftar(judul: str, isi: list[str]) -> str:
    return f"{judul}:\n" + "\n".join(f"- {x}" for x in isi) + "\n" if isi else ""


def untuk_prompt(peran: str) -> str:
    """Teks yang disisipkan ke prompt Rara ('riset') atau Nara ('naskah')."""
    p = baca()
    bagian = [_daftar("Aturan dari pemilik channel (WAJIB dipatuhi)", p["aturan_pemilik"])]
    if p["ringkasan"]:
        bagian.append(f"Pelajaran dari performa video sebelumnya: {p['ringkasan']}\n")
    bagian.append(_daftar("Yang terbukti berhasil", p["yang_berhasil"]))
    bagian.append(_daftar("Yang kurang berhasil, hindari", p["yang_kurang"]))
    if peran == "riset":
        bagian.append(_daftar("Arahan riset", p["aturan_riset"]))
        bagian.append(_daftar("Topik/jenis topik yang sebaiknya dihindari", p["topik_dihindari"]))
    else:
        bagian.append(_daftar("Arahan penulisan naskah", p["aturan_naskah"]))
    teks = "".join(b for b in bagian if b)
    return f"\n\n=== Memori tim (hasil belajar) ===\n{teks}" if teks else ""


def ke_markdown(p: dict) -> str:
    def blok(judul, isi):
        return f"## {judul}\n" + ("\n".join(f"- {x}" for x in isi) if isi else "_(belum ada)_") + "\n\n"
    return (
        f"# Pelajaran tim karyawan AI\n\nDiperbarui: {p.get('diperbarui') or '-'} · "
        f"Video dianalisis: {p.get('video_dianalisis', 0)}\n\n"
        f"{p.get('ringkasan') or ''}\n\n"
        + blok("Aturan dari pemilik channel (kirim /aturan di Telegram)", p["aturan_pemilik"])
        + blok("Yang berhasil", p["yang_berhasil"])
        + blok("Yang kurang berhasil", p["yang_kurang"])
        + blok("Arahan untuk Rara (riset)", p["aturan_riset"])
        + blok("Arahan untuk Nara (naskah)", p["aturan_naskah"])
        + blok("Kategori favorit penonton", p["kategori_favorit"])
        + blok("Topik dihindari", p["topik_dihindari"])
    )
