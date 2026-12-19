"""Buku pola: hal baru yang dipelajari tim setiap hari dari Shorts yang lagi ramai (bot/tren.py).

Setiap pola milik satu karyawan dan punya status:
  baru      -> baru dipelajari pagi ini, wajib dicoba di video hari ini
  dicoba    -> sudah dipakai di video, menunggu penilaian sesi mingguan
  terbukti  -> retensi/views video yang memakainya bagus, dipakai terus
  gagal     -> tidak membantu, tidak dipakai lagi

data/pola.json  -> dibaca Rara, Nara, Sora, dan Edo saat membuat video
data/POLA.md    -> versi mudah dibaca manusia
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLA = ROOT / "data" / "pola.json"
MD = ROOT / "data" / "POLA.md"
WIB = timezone(timedelta(hours=7))
AGENTS = {"riset": "Rara", "naskah": "Nara", "suara": "Sora", "editor": "Edo", "upload": "Uli"}
MAKS_TERBUKTI = 8  # pola terbukti per karyawan yang tetap disisipkan ke prompt

KOSONG = {"pola": [], "hari_ini": {"tanggal": None, "ids": []}, "laporan": [], "video_dipelajari": []}


def hari_ini() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%d")


def baca() -> dict:
    if POLA.exists():
        return {**KOSONG, **json.loads(POLA.read_text())}
    return json.loads(json.dumps(KOSONG))


def simpan(d: dict):
    d["laporan"] = d["laporan"][-60:]
    d["video_dipelajari"] = d["video_dipelajari"][-600:]
    POLA.write_text(json.dumps(d, ensure_ascii=False, indent=2))
    MD.write_text(ke_markdown(d))


def id_baru(d: dict) -> str:
    n = max((int(p["id"][1:]) for p in d["pola"]), default=0) + 1
    return f"P{n:04d}"


def pola_hari_ini(d: dict | None = None) -> list[dict]:
    d = d or baca()
    if d["hari_ini"].get("tanggal") != hari_ini():
        return []
    ids = set(d["hari_ini"]["ids"])
    return [p for p in d["pola"] if p["id"] in ids]


def _terbukti(d: dict, agent: str) -> list[dict]:
    return [p for p in d["pola"] if p["agent"] == agent and p["status"] == "terbukti"][-MAKS_TERBUKTI:]


def untuk_prompt(peran: str) -> str:
    """Teks pola untuk prompt Rara ('riset') atau Nara ('naskah').
    Nara juga membawa pola Edo (arahan visual) dan Uli (judul, deskripsi, hashtag), karena dia yang menulisnya."""
    d = baca()
    agen = ["riset"] if peran == "riset" else ["naskah", "editor", "upload"]
    baru = [p for p in pola_hari_ini(d) if p["agent"] in agen]
    lama = [p for a in agen for p in _terbukti(d, a)]
    if not baru and not lama:
        return ""
    teks = "\n\n=== Patterns learned from trending Shorts (learn the pattern, never copy anyone's content) ===\n"
    if baru:
        teks += "NEW pattern(s) to apply in THIS video (required):\n" + "".join(
            f"- [{AGENTS[p['agent']]}] {p['nama']}: {p['instruksi']}\n" for p in baru)
    if lama:
        teks += "Proven patterns that worked on our own channel (keep using):\n" + "".join(
            f"- [{AGENTS[p['agent']]}] {p['nama']}: {p['instruksi']}\n" for p in lama)
    return teks


_RATE = re.compile(r"^[+-]\d{1,2}%$")
_PITCH = re.compile(r"^[+-]\d{1,2}Hz$")


def bersihkan_pengaturan(agent: str, p: dict) -> dict:
    """Hanya izinkan pengaturan yang aman: kecepatan & nada untuk Sora, tambahan gaya gambar untuk Edo."""
    out = {}
    if agent == "suara":
        r = (p.get("rate") or "").strip()
        if _RATE.match(r) and -10 <= int(r[:-1]) <= 25:
            out["rate"] = r
        pt = (p.get("pitch") or "").strip()
        if _PITCH.match(pt) and -20 <= int(pt[:-2]) <= 20:
            out["pitch"] = pt
    elif agent == "editor":
        g = (p.get("gaya_tambahan") or "").strip()
        if g:
            out["gaya_tambahan"] = g[:160]
    return out


def pengaturan(agent: str) -> dict:
    """Pengaturan Sora/Edo hari ini: pola baru hari ini, kalau tidak ada pakai pola terbukti terakhir."""
    d = baca()
    for p in pola_hari_ini(d) + list(reversed(_terbukti(d, agent))):
        if p["agent"] == agent and p.get("pengaturan"):
            return p["pengaturan"]
    return {}


def tandai_dipakai(tanggal: str) -> list[str]:
    """Catat bahwa pola hari ini dipakai di video ini. Kembalikan id pola yang dipakai."""
    d = baca()
    ids = []
    for p in pola_hari_ini(d) + [p for a in AGENTS for p in _terbukti(d, a)]:
        if p["id"] in ids:
            continue
        ids.append(p["id"])
        if tanggal not in p["dipakai"]:
            p["dipakai"].append(tanggal)
        if p["status"] == "baru":
            p["status"] = "dicoba"
    if ids:
        simpan(d)
    return ids


def nilai(penilaian: list[dict]) -> int:
    """Terapkan penilaian sesi mingguan: [{id, status, alasan}]."""
    d = baca()
    per_id = {p["id"]: p for p in d["pola"]}
    n = 0
    for x in penilaian:
        p = per_id.get(x.get("id"))
        if p and x.get("status") in ("terbukti", "gagal", "dicoba") and p["status"] != x["status"]:
            p["status"] = x["status"]
            p["catatan_penilaian"] = (x.get("alasan") or "")[:200]
            n += 1
    if n:
        simpan(d)
    return n


def ringkas(d: dict) -> dict:
    """Jumlah pola per karyawan per status, untuk dashboard/tracker."""
    out = {a: {"total": 0, "terbukti": 0, "gagal": 0, "dicoba": 0, "baru": 0} for a in AGENTS}
    for p in d["pola"]:
        o = out[p["agent"]]
        o["total"] += 1
        o[p["status"]] += 1
    return out


def ke_markdown(d: dict) -> str:
    ikon = {"baru": "🆕", "dicoba": "🧪", "terbukti": "✅", "gagal": "❌"}
    teks = "# Buku pola tim\n\nHal baru yang dipelajari tiap pagi dari Shorts yang lagi ramai. " \
           "✅ terbukti · 🧪 sedang dicoba · 🆕 baru · ❌ gagal\n\n"
    for a, nama in AGENTS.items():
        isi = [p for p in d["pola"] if p["agent"] == a]
        teks += f"## {nama} ({a})\n"
        teks += "".join(f"- {ikon[p['status']]} **{p['nama']}** ({p['tanggal']}): {p['instruksi']}\n"
                        for p in reversed(isi)) or "_(belum ada)_\n"
        teks += "\n"
    return teks
