"""Nara (naskah): ubah hasil riset jadi naskah Shorts 65-85 detik, dipecah per adegan.

Setiap adegan punya narasi (dibacakan Sora) dan deskripsi gambar (dibuat jadi ilustrasi
lalu dianimasikan Edo), supaya gambar selalu memperlihatkan apa yang sedang diceritakan.
"""
from __future__ import annotations

import json

from . import llm, pelajaran

SYSTEM = (
    "Kamu Nara, penulis naskah YouTube Shorts berbahasa Indonesia yang santai dan akrab "
    "(pakai 'kamu', bukan 'Anda'). Gaya: kalimat pendek, energik, mudah diucapkan, tanpa emoji, "
    "tanpa singkatan atau angka romawi yang sulit dibaca mesin suara. Jangan menambah klaim yang "
    "tidak ada di hasil riset. Kamu juga sutradara visual: untuk setiap adegan kamu menulis "
    "deskripsi gambar yang memperlihatkan dengan jelas apa yang sedang dinarasikan."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "judul": {"type": "string", "description": "Judul YouTube maks 70 karakter, memancing rasa penasaran, jujur"},
        "tokoh": {
            "type": "string",
            "description": "Bahasa Inggris. Deskripsi singkat benda/tokoh utama yang muncul berulang (warna, bentuk, ciri khas), supaya tampilannya konsisten di semua gambar. Kosongkan bila tidak ada.",
        },
        "adegan": {
            "type": "array",
            "description": "12-16 adegan berurutan. Adegan pertama adalah hook yang mengejutkan. Dua adegan terakhir: kesimpulan, lalu ajakan follow untuk fakta unik besok.",
            "items": {
                "type": "object",
                "properties": {
                    "narasi": {"type": "string", "description": "1-2 kalimat pendek, total maks 24 kata"},
                    "visual": {
                        "type": "string",
                        "description": "Bahasa Inggris, 15-40 kata. Satu adegan kartun penjelasan (gaya video edukasi 2D) yang memperlihatkan isi narasi: tokoh kartun sederhana yang sedang beraksi/berekspresi, atau metafora visual yang lucu (mis. otak tersambar petir untuk 'paham'), latar sederhana, sudut kamera. Tanpa tulisan/huruf di gambar. Hindari wajah orang nyata dan logo merek.",
                    },
                },
                "required": ["narasi", "visual"],
                "additionalProperties": False,
            },
        },
        "deskripsi": {"type": "string", "description": "Deskripsi YouTube 2-4 kalimat, sebut sumber di akhir"},
        "tags": {"type": "array", "items": {"type": "string"}, "description": "8-12 tag"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "3-5 hashtag termasuk #Shorts, diawali #"},
    },
    "required": ["judul", "tokoh", "adegan", "deskripsi", "tags", "hashtags"],
    "additionalProperties": False,
}

MIN_KATA = 165


def jumlah_kata(n: dict) -> int:
    return sum(len(a["narasi"].split()) for a in n["adegan"])


def run(riset: dict, catatan: str = "") -> dict:
    prompt = f"""Hasil riset dari Rara:
{json.dumps(riset, ensure_ascii=False, indent=2)}

Tulis naskah Shorts berdurasi 65-85 detik (total narasi 175-210 kata), dipecah jadi 12-16 adegan.
Alur: hook mengejutkan -> penjelasan fakta langkah demi langkah -> 2-3 detail yang bikin kagum ->
kesimpulan -> ajakan follow. Setiap adegan = satu gambar, jadi pecah penjelasan supaya tiap
gambar bisa memperlihatkan satu hal dengan jelas (mis. proses, perbandingan, sebelum-sesudah,
close-up bagian kecil, adegan sejarah)."""
    prompt += pelajaran.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nCatatan dari pemilik channel untuk video ini (wajib diikuti): {catatan}"
    data = llm.ask_json(SYSTEM, prompt, SCHEMA)
    if jumlah_kata(data) < MIN_KATA:
        data = llm.ask_json(SYSTEM, prompt + f"\n\nPENTING: versi sebelumnya hanya {jumlah_kata(data)} kata. "
                            f"Tambahkan adegan atau detail menarik sampai total narasi minimal 180 kata.", SCHEMA)
    if "#Shorts" not in data["hashtags"]:
        data["hashtags"].append("#Shorts")
    return data


def ke_adegan(n: dict) -> list[dict]:
    """Ubah naskah jadi daftar adegan untuk Sora (suara) dan Edo (editor)."""
    tokoh = n.get("tokoh", "").strip()
    out = []
    for i, a in enumerate(n["adegan"]):
        visual = a["visual"].strip()
        if tokoh and tokoh.lower()[:20] not in visual.lower():
            visual = f"{visual}. Main subject looks like: {tokoh}"
        out.append({"jenis": "narasi", "teks": a["narasi"].strip(), "visual": visual,
                    "bagian": "hook" if i == 0 else "isi"})
    return out
