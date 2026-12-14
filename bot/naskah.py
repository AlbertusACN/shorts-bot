"""Nara (naskah): ubah hasil riset jadi naskah Shorts 60-70 detik ala OhTernyata, dipecah per adegan.

Konsep (dipilih pemilik channel 2026-12-14): narator seperti teman yang bercerita, hook pakai 5 rumus,
jawaban ditahan sampai ~60% video, penutup "Oh, ternyata ..." yang menyambung ke hook, dan maskot Ohi
yang bereaksi di tiap adegan (kolom "ohi").

Setiap adegan punya narasi (dibacakan Sora) dan deskripsi gambar (dibuat jadi ilustrasi
lalu dianimasikan Edo), supaya gambar selalu memperlihatkan apa yang sedang diceritakan.
"""
from __future__ import annotations

import json

from . import llm, pelajaran

EKSPRESI_OHI = ["senang", "kaget", "mikir", "nunjuk", "ketawa", "bingung", "bangga"]

SYSTEM = (
    "Kamu Nara, penulis naskah channel YouTube Shorts 'OhTernyata' (fakta unik dari hal sederhana). "
    "Gaya bicaramu seperti teman yang baru nemu fakta seru dan nggak sabar cerita: santai, akrab, pakai "
    "'kamu', kalimat pendek yang enak diucapkan, ada naik-turun emosi. Kamu bercerita, bukan membacakan "
    "ensiklopedia: pakai pertanyaan retoris, kata sambung lisan ('Nah,', 'Tapi tunggu.', 'Yang lebih "
    "gila,'), dan tahan jawabannya supaya penonton penasaran. Tanpa emoji, tanpa singkatan, tanpa angka "
    "romawi. Jangan menambah klaim yang tidak ada di hasil riset.\n\n"
    "Channel punya maskot bernama Ohi, gelembung ungu kecil yang penasaran. Ohi tidak bicara; ia muncul "
    "di pojok kanan bawah layar dan bereaksi terhadap setiap adegan. Untuk tiap adegan kamu memilih "
    "ekspresi Ohi yang paling pas.\n\n"
    "Kamu juga sutradara visual: tiap adegan punya deskripsi gambar yang memperlihatkan isi narasinya."
)

HOOK = """RUMUS HOOK (adegan 1, maksimal 12 kata, pilih SATU yang paling kuat untuk topik ini):
1. salah_kaprah: patahkan anggapan umum. Contoh: "Ketchup pertama di dunia sama sekali nggak pakai tomat."
2. pertanyaan_polos: pertanyaan sederhana yang ternyata susah dijawab. Contoh: "Kenapa kecap manis, tapi ketchup asam? Padahal namanya kembar."
3. angka_nekat: angka atau klaim yang terdengar mustahil. Contoh: "Tiap pagi badan kamu satu senti lebih tinggi."
4. benda_di_rumah: tunjuk benda yang pasti dimiliki penonton. Contoh: "Botol di kulkas kamu ini dulunya saus ikan busuk."
5. potongan_cerita: mulai di tengah kejadian. Contoh: "Tahun 1812, seorang dokter Amerika menuang tomat ke resep saus ikan."
DILARANG membuka dengan "Tahukah kamu", "Halo", "Hai guys", "Di video ini", "Pernahkah kamu", atau menyebut nama channel.
Hook TIDAK boleh langsung membocorkan jawabannya."""

SCHEMA = {
    "type": "object",
    "properties": {
        "judul": {"type": "string", "description": "Judul YouTube maks 60 karakter, bikin penasaran tapi jujur, jangan sama persis dengan hook"},
        "jenis_hook": {"type": "string", "enum": ["salah_kaprah", "pertanyaan_polos", "angka_nekat", "benda_di_rumah", "potongan_cerita"]},
        "tokoh": {
            "type": "string",
            "description": "Bahasa Inggris. Deskripsi singkat benda/tokoh utama yang muncul berulang (warna, bentuk, ciri khas), supaya tampilannya konsisten di semua gambar. Kosongkan bila tidak ada.",
        },
        "adegan": {
            "type": "array",
            "description": "10-13 adegan berurutan mengikuti alur yang diminta.",
            "items": {
                "type": "object",
                "properties": {
                    "narasi": {"type": "string", "description": "1-2 kalimat pendek, total maks 20 kata"},
                    "ohi": {"type": "string", "enum": EKSPRESI_OHI,
                            "description": "Reaksi Ohi di adegan ini. Variasikan; jangan pakai ekspresi yang sama 3 adegan berturut-turut."},
                    "visual": {
                        "type": "string",
                        "description": "Bahasa Inggris, 15-40 kata. Satu adegan kartun penjelasan (gaya video edukasi 2D) yang memperlihatkan isi narasi: tokoh kartun sederhana yang sedang beraksi/berekspresi, atau metafora visual yang lucu (mis. otak tersambar petir untuk 'paham'), latar sederhana. Letakkan subjek utama di tengah atas gambar (bagian kanan bawah akan tertutup maskot dan teks). Tanpa tulisan/huruf di gambar. Hindari wajah orang nyata dan logo merek.",
                    },
                },
                "required": ["narasi", "ohi", "visual"],
                "additionalProperties": False,
            },
        },
        "deskripsi": {"type": "string", "description": "Deskripsi YouTube 2-4 kalimat, sebut sumber di akhir"},
        "tags": {"type": "array", "items": {"type": "string"}, "description": "8-12 tag"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "3-5 hashtag termasuk #Shorts, diawali #"},
    },
    "required": ["judul", "jenis_hook", "tokoh", "adegan", "deskripsi", "tags", "hashtags"],
    "additionalProperties": False,
}

MIN_KATA = 135
MAKS_KATA = 185


def jumlah_kata(n: dict) -> int:
    return sum(len(a["narasi"].split()) for a in n["adegan"])


def run(riset: dict, catatan: str = "") -> dict:
    prompt = f"""Hasil riset dari Rara:
{json.dumps(riset, ensure_ascii=False, indent=2)}

Tulis naskah Shorts 60-70 detik (total narasi 145-170 kata), dipecah jadi 10-13 adegan.

{HOOK}

ALUR:
- Adegan 1, HOOK: pakai rumus di atas. Ohi: kaget, mikir, atau bingung.
- Adegan 2, BUKA RASA PENASARAN: kenapa ini menarik, janjikan jawabannya ("dan jawabannya bakal bikin kamu lihat ... dengan cara beda").
- Adegan 3 sampai kira-kira 60% video, CERITA: jelaskan langkah demi langkah seperti cerita (siapa, kapan, apa yang terjadi). Sisipkan satu kejutan kecil tiap 2-3 adegan supaya penonton tetap bertahan. Jawaban utama baru dibuka di sekitar 60% video.
- Setelah itu, BONUS: satu detail tambahan yang bikin kagum ("Yang lebih gila, ...").
- Adegan terakhir, PENUTUP: kalimat pertama WAJIB diawali "Oh, ternyata" lalu ringkasan fakta dalam satu kalimat yang menyambung balik ke hook (supaya video enak ditonton ulang), lalu ajakan singkat: "Follow OhTernyata, besok ada fakta lain." Ohi: bangga.

Setiap adegan = satu gambar, jadi pecah penjelasan supaya tiap gambar memperlihatkan satu hal dengan jelas (proses, perbandingan, sebelum-sesudah, close-up, adegan sejarah)."""
    prompt += pelajaran.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nCatatan dari pemilik channel untuk video ini (wajib diikuti): {catatan}"
    data = llm.ask_json(SYSTEM, prompt, SCHEMA)
    n = jumlah_kata(data)
    if n < MIN_KATA or n > MAKS_KATA:
        arah = "Tambahkan detail menarik" if n < MIN_KATA else "Padatkan dan buang kalimat yang tidak perlu"
        data = llm.ask_json(SYSTEM, prompt + f"\n\nPENTING: versi sebelumnya {n} kata. {arah} "
                            f"sampai total narasi 150-165 kata.", SCHEMA)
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
                    "ohi": a.get("ohi") or "senang",
                    "bagian": "hook" if i == 0 else ("penutup" if i == len(n["adegan"]) - 1 else "isi")})
    return out
