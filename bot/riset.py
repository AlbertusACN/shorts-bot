"""Rara (riset): cari satu fakta unik dari benda/kebiasaan sehari-hari, lalu verifikasi lewat web."""
from __future__ import annotations

import random

from . import llm, pelajaran

# Kategori "hal sederhana" supaya topik bervariasi setiap hari.
KATEGORI = [
    "benda di dapur", "makanan dan minuman sehari-hari", "tubuh manusia", "hewan peliharaan",
    "benda di kamar mandi", "alat tulis dan sekolah", "pakaian dan aksesori", "uang dan belanja",
    "kebiasaan tidur", "cuaca dan langit", "tanaman di sekitar rumah", "transportasi sehari-hari",
    "teknologi yang kita pakai tiap hari", "olahraga sederhana", "warna dan bentuk",
    "kata dan bahasa sehari-hari", "mainan masa kecil", "buah dan sayur",
]

SYSTEM = (
    "Kamu Rara, peneliti konten untuk channel YouTube Shorts berbahasa Indonesia tentang "
    "fakta unik yang jarang diketahui dari hal-hal sederhana sehari-hari. Kamu hanya memilih "
    "fakta yang benar dan bisa diverifikasi dari sumber tepercaya (ensiklopedia, lembaga "
    "ilmiah, media besar). Hindari mitos populer yang sudah dibantah, kecuali faktanya adalah "
    "bantahan itu sendiri."
)


def run(history_topics: list[str], catatan: str = "") -> dict:
    favorit = pelajaran.baca().get("kategori_favorit", [])
    # 50% pilih kategori favorit penonton (hasil belajar), sisanya acak supaya tetap bervariasi
    kategori = random.choice(favorit) if favorit and random.random() < 0.5 else random.choice(KATEGORI)
    recent = "\n".join(f"- {t}" for t in history_topics[-60:]) or "- (belum ada)"
    prompt = f"""Cari SATU fakta unik yang jarang diketahui orang tentang kategori: {kategori}.

Syarat:
- Tentang benda atau hal sederhana yang dikenal semua orang Indonesia.
- Membuat penonton berpikir "lho, masa sih?" dalam 3 detik pertama.
- Verifikasi dengan web search, minimal 1 sumber tepercaya.
- JANGAN mengulang topik yang sudah pernah dipakai:
{recent}

Tutup jawabanmu dengan satu blok ```json``` berisi:
{{"topik": "nama singkat topik", "fakta": "fakta lengkap 2-4 kalimat", "anggapan_umum": "apa yang biasanya dikira orang (untuk hook salah kaprah), kosongkan bila tidak ada", "cerita": "siapa/kapan/bagaimana fakta ini ditemukan atau terjadi, 1-3 kalimat, bila ada", "detail_pendukung": ["2-4 detail menarik"], "sumber": ["url"], "kata_kunci_visual": ["3-5 kata kunci bahasa Inggris untuk mencari video stok, mis. 'banana close up'"]}}"""
    prompt += pelajaran.untuk_prompt("riset")
    if catatan:
        prompt += f"\n\nCatatan dari pemilik channel untuk video ini (wajib diikuti): {catatan}"
    text = llm.research_with_web(SYSTEM, prompt)
    data = llm.extract_json_block(text)
    data["kategori"] = kategori
    return data
