"""Rara (riset): cari satu fakta unik dari benda/kebiasaan sehari-hari, lalu verifikasi lewat web.

Video dibuat dalam bahasa Inggris untuk penonton global.
"""
from __future__ import annotations

import random

from . import llm, pelajaran, pola

# Kategori "hal sederhana" supaya topik bervariasi setiap hari.
KATEGORI = [
    "kitchen objects", "everyday food and drinks", "the human body", "pets",
    "bathroom objects", "school and stationery", "clothes and accessories", "money and shopping",
    "sleep habits", "weather and the sky", "plants around the house", "everyday transport",
    "technology we use every day", "simple sports", "colors and shapes",
    "everyday words and language", "childhood toys", "fruits and vegetables",
]

SYSTEM = (
    "You are Rara, the researcher for an English-language YouTube Shorts channel about surprising, "
    "little-known facts hidden in simple everyday things. You only pick facts that are true and can be "
    "verified from trustworthy sources (encyclopedias, scientific institutions, major media). Avoid "
    "popular myths that have been debunked, unless the fact is the debunking itself."
)


def run(history_topics: list[str], catatan: str = "") -> dict:
    favorit = pelajaran.baca().get("kategori_favorit", [])
    # 50% pilih kategori favorit penonton (hasil belajar), sisanya acak supaya tetap bervariasi
    kategori = random.choice(favorit) if favorit and random.random() < 0.5 else random.choice(KATEGORI)
    recent = "\n".join(f"- {t}" for t in history_topics[-60:]) or "- (none yet)"
    prompt = f"""Find ONE surprising, little-known fact about the category: {kategori}.

Requirements:
- About a simple object or thing that people all over the world know.
- Makes viewers think "wait, really?" within the first 3 seconds.
- Verify it with web search, at least 1 trustworthy source.
- Do NOT repeat a topic that has already been used:
{recent}

End your answer with one ```json``` block containing:
{{"topik": "short topic name in English", "fakta": "the full fact in 2-4 sentences", "detail_pendukung": ["2-4 interesting details"], "sumber": ["url"], "kata_kunci_visual": ["3-5 English keywords for stock footage, e.g. 'banana close up'"]}}"""
    prompt += pelajaran.untuk_prompt("riset")
    prompt += pola.untuk_prompt("riset")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must be followed; it may be in Indonesian): {catatan}"
    text = llm.research_with_web(SYSTEM, prompt)
    data = llm.extract_json_block(text)
    data["kategori"] = kategori
    return data
