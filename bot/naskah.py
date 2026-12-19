"""Nara (naskah): ubah hasil riset jadi naskah Shorts bahasa Inggris 65-85 detik, dipecah per adegan.

Setiap adegan punya narasi (dibacakan Sora) dan deskripsi gambar (dibuat jadi ilustrasi
lalu dianimasikan Edo), supaya gambar selalu memperlihatkan apa yang sedang diceritakan.
"""
from __future__ import annotations

import json

from . import llm, pelajaran, pola

SYSTEM = (
    "You are Nara, the scriptwriter for an English-language YouTube Shorts channel with a global "
    "audience. Style: casual and friendly (talk to 'you'), short punchy sentences, easy to say out loud, "
    "plain international English, no emoji, no abbreviations or roman numerals a text-to-speech voice "
    "would misread. Never add claims that are not in the research. You are also the visual director: "
    "for every scene you write an image description that clearly shows what is being narrated."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "judul": {"type": "string", "description": "English YouTube title, max 70 characters, sparks curiosity, honest (no clickbait lies)"},
        "tokoh": {
            "type": "string",
            "description": "Short description of the main object/character that appears repeatedly (color, shape, distinctive features), so it looks consistent in every image. Leave empty if none.",
        },
        "adegan": {
            "type": "array",
            "description": "12-16 scenes in order. The first scene is a surprising hook. Last two scenes: the conclusion, then a call to follow for tomorrow's fact.",
            "items": {
                "type": "object",
                "properties": {
                    "narasi": {"type": "string", "description": "English narration, 1-2 short sentences, max 24 words in total"},
                    "visual": {
                        "type": "string",
                        "description": "15-40 words. One explainer cartoon scene (2D educational video style) that shows the narration: a simple cartoon character acting or reacting, or a funny visual metaphor (e.g. a brain struck by lightning for 'understanding'), simple background, camera angle. No text or letters in the image. Avoid real people's faces and brand logos.",
                    },
                },
                "required": ["narasi", "visual"],
                "additionalProperties": False,
            },
        },
        "deskripsi": {"type": "string", "description": "English YouTube description, 2-4 sentences, cite the source at the end"},
        "tags": {"type": "array", "items": {"type": "string"}, "description": "8-12 English tags"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "3-5 English hashtags including #Shorts, each starting with #"},
    },
    "required": ["judul", "tokoh", "adegan", "deskripsi", "tags", "hashtags"],
    "additionalProperties": False,
}

MIN_KATA = 165


def jumlah_kata(n: dict) -> int:
    return sum(len(a["narasi"].split()) for a in n["adegan"])


def run(riset: dict, catatan: str = "") -> dict:
    prompt = f"""Research from Rara:
{json.dumps(riset, ensure_ascii=False, indent=2)}

Write an English Shorts script of 65-85 seconds (total narration 175-210 words), split into 12-16 scenes.
Flow: surprising hook -> explain the fact step by step -> 2-3 details that amaze ->
conclusion -> call to follow. Every scene = one image, so break the explanation up so each
image can clearly show one thing (e.g. a process, a comparison, before-after,
close-up of a small part, a historical scene)."""
    prompt += pelajaran.untuk_prompt("naskah")
    prompt += pola.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must be followed; it may be in Indonesian): {catatan}"
    data = llm.ask_json(SYSTEM, prompt, SCHEMA)
    if jumlah_kata(data) < MIN_KATA:
        data = llm.ask_json(SYSTEM, prompt + f"\n\nIMPORTANT: the previous version had only {jumlah_kata(data)} words. "
                            f"Add scenes or interesting details until the narration is at least 180 words.", SCHEMA)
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
