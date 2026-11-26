"""Nara (naskah): ubah hasil riset jadi naskah Shorts 65-85 detik dengan kuis tebak-tebakan."""
from __future__ import annotations

import json

from . import llm, pelajaran

SYSTEM = (
    "Kamu Nara, penulis naskah YouTube Shorts berbahasa Indonesia yang santai dan akrab "
    "(pakai 'kamu', bukan 'Anda'). Gaya: kalimat pendek, energik, mudah diucapkan, tanpa emoji, "
    "tanpa singkatan atau angka romawi yang sulit dibaca mesin suara. Jangan menambah klaim yang "
    "tidak ada di hasil riset."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "judul": {"type": "string", "description": "Judul YouTube maks 70 karakter, memancing rasa penasaran, jujur"},
        "hook": {"type": "string", "description": "Satu kalimat pembuka yang mengejutkan, maks 14 kata"},
        "kuis": {
            "type": "object",
            "properties": {
                "pertanyaan": {"type": "string", "description": "Pertanyaan tebak-tebakan tentang fakta utama, maks 12 kata"},
                "pilihan": {"type": "array", "items": {"type": "string"}, "description": "Tepat 3 pilihan jawaban, masing-masing maks 5 kata"},
                "jawaban": {"type": "integer", "description": "Indeks jawaban benar: 0, 1, atau 2"},
                "penjelasan": {"type": "string", "description": "1-2 kalimat pendek yang membuka jawaban"},
            },
            "required": ["pertanyaan", "pilihan", "jawaban", "penjelasan"],
            "additionalProperties": False,
        },
        "isi": {
            "type": "array", "items": {"type": "string"},
            "description": "10-15 kalimat pendek (maks 14 kata) yang menjelaskan fakta, alasan ilmiah/sejarahnya, dan 2-3 detail tambahan yang bikin kagum",
        },
        "penutup": {
            "type": "array", "items": {"type": "string"},
            "description": "2 kalimat: ajak penonton menulis jawaban kuis/pendapat di komentar, lalu ajak follow untuk fakta unik besok",
        },
        "deskripsi": {"type": "string", "description": "Deskripsi YouTube 2-4 kalimat, sebut sumber di akhir"},
        "tags": {"type": "array", "items": {"type": "string"}, "description": "8-12 tag"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "3-5 hashtag termasuk #Shorts, diawali #"},
    },
    "required": ["judul", "hook", "kuis", "isi", "penutup", "deskripsi", "tags", "hashtags"],
    "additionalProperties": False,
}

MIN_KATA = 165


def jumlah_kata(n: dict) -> int:
    k = n["kuis"]
    teks = [n["hook"], k["pertanyaan"], *k["pilihan"], k["penjelasan"], *n["isi"], *n["penutup"]]
    return sum(len(t.split()) for t in teks)


def run(riset: dict, catatan: str = "") -> dict:
    prompt = f"""Hasil riset dari Rara:
{json.dumps(riset, ensure_ascii=False, indent=2)}

Tulis naskah Shorts INTERAKTIF berdurasi 65-85 detik (total 175-210 kata).
Alur: hook mengejutkan -> kuis tebak-tebakan (penonton diberi 3 detik menebak) ->
jawaban -> penjelasan dan detail tambahan -> ajakan komentar dan follow.
Pilihan jawaban yang salah harus masuk akal supaya penonton benar-benar berpikir."""
    prompt += pelajaran.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nCatatan dari pemilik channel untuk video ini (wajib diikuti): {catatan}"
    data = llm.ask_json(SYSTEM, prompt, SCHEMA)
    if jumlah_kata(data) < MIN_KATA:
        data = llm.ask_json(SYSTEM, prompt + f"\n\nPENTING: versi sebelumnya hanya {jumlah_kata(data)} kata. "
                            f"Tambahkan detail menarik di 'isi' sampai total minimal 180 kata.", SCHEMA)
    k = data["kuis"]
    k["pilihan"] = (k["pilihan"] + ["", "", ""])[:3]
    k["jawaban"] = min(max(int(k["jawaban"]), 0), 2)
    if "#Shorts" not in data["hashtags"]:
        data["hashtags"].append("#Shorts")
    return data


def ke_adegan(n: dict) -> list[dict]:
    """Ubah naskah jadi daftar adegan untuk Sora (suara) dan Edo (editor)."""
    k = n["kuis"]
    huruf = "ABC"
    tanya = k["pertanyaan"] + " " + " ".join(
        f"{huruf[i]}, {p}{'?' if i == 2 else '.'}" if i < 2 else f"atau {huruf[i]}, {p}?"
        for i, p in enumerate(k["pilihan"])
    )
    adegan = [{"jenis": "narasi", "teks": n["hook"], "bagian": "hook"}]
    adegan.append({"jenis": "kuis_tanya", "teks": tanya, "kuis": k})
    adegan.append({"jenis": "hitung", "durasi_tetap": 3.0, "kuis": k})
    adegan.append({"jenis": "kuis_jawab", "teks": f"Jawabannya {huruf[k['jawaban']]}! {k['penjelasan']}", "kuis": k})
    adegan += [{"jenis": "narasi", "teks": t, "bagian": "isi"} for t in n["isi"]]
    adegan += [{"jenis": "narasi", "teks": t, "bagian": "penutup"} for t in n["penutup"]]
    return adegan
