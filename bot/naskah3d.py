"""Format EDUKASI 3D (bahasa Inggris): Rara mencari ide 'naik level', Nara menulis naskah + rencana adegan 3D.

Gaya cerita (permintaan pemilik channel, 2026-12-16): mulai dari sesuatu yang kecil/kosong
("Congrats, you now have ..."), lalu muncul MASALAH, lalu SOLUSI, ulangi, sampai jadi sistem
yang bermanfaat dan efisien. Visualnya satu diorama 3D yang terus bertambah isinya.
"""
from __future__ import annotations

import json
import random

from . import llm, pelajaran

# Ide awal supaya topik bervariasi (Rara bebas memilih ide lain yang sejenis)
BENIH = [
    "an empty backyard", "a small balcony", "a single rain barrel", "one solar panel", "a tiny fish pond",
    "an empty rooftop", "a pile of kitchen scraps", "a dry patch of land", "an old shipping container",
    "a single beehive", "a small chicken coop", "a broken bicycle", "a bucket of plastic bottles",
    "an empty classroom garden", "a small stream next to a village", "a single cow on a farm",
    "a vacant city lot", "a home with high electricity bills", "a village without clean water",
    "a small coffee stall", "a flat roof in a hot city", "a garage full of junk",
    "a tiny empty island", "a patch of desert", "a bare mountain slope", "a flooded rice field",
    "an abandoned mine", "a single tree in a hot city", "a small boat and an empty sea", "one drop of seawater",
    "a cave", "a cold room in winter", "a pile of old phones", "an empty space station module",
    "a dead coral reef", "a muddy road in the rainy season", "a village at night with no electricity",
]

SYSTEM_RISET = (
    "You are Rara, the researcher for an English-language YouTube Shorts channel of 3D animated explainers. "
    "Every video is an 'upgrade chain' story: start with something small or empty, then a real problem appears, "
    "then a practical solution, repeated, until it becomes a useful and efficient system. Every step must be "
    "realistic and backed by facts you verify with web search (agriculture agencies, universities, engineering "
    "sources, NGOs, encyclopedias). Prefer numbers people can picture (kg per month, liters, days, percent)."
)

SYSTEM_NASKAH = (
    "You are Nara, scriptwriter and 3D director for an English-language YouTube Shorts channel. "
    "Voice: warm, curious documentary narrator talking to 'you'. Short punchy sentences that are easy to say "
    "aloud. No emojis, no hashtags or symbols in narration, write numbers so they read naturally "
    "(e.g. '2 by 2 meters', '50 kilograms'). Never invent facts beyond the research."
)

TEMPLATE_DOC = """
ONE LANDSCAPE PER VIDEO (owner's rule): every scene uses the "diorama" template, the same floating square plot
of ground that keeps everything added before. Explain numbers, insides and processes ON this diorama
(floating number, effects on an object, camera focus), never by cutting to another place.

diorama params (params_json):
  {"ground": "grass|soil|sand|concrete|water" (first scene only; the plot is 6x6 units, x and y from -3 to 3,
             camera looks from -y),
   "add": [up to 3 new things: {"id": "short_id", "label": "2-3 words", "pos": [x, y], "size": 0.5-3.0,
           "flat": true only for holes/mats lying on the ground, "turn": degrees, "object": OBJECT}],
   "remove": ["id", ...] (things replaced by an upgrade),
   "problem": {"kind": "flies|smell|smoke|flood|heat|pests|warning", "label": "2-4 words", "target": "id"} or omit,
   "effect": {"kind": "bacteria|heat|energy|water|sparkle", "label": "2-3 words", "target": "id"} or omit
             (a positive process happening at a thing: microbes working, heat, power, water, growth),
   "number": {"value": 50, "prefix": "", "suffix": " kg", "decimals": 0, "label": "compost per month",
              "color": "#7ef0c4"} or omit (big glowing number counting up above the diorama),
   "focus": "id" or omit (camera stays close on that thing instead of pulling back to the whole plot),
   "show_final": true or omit (shows the FINISHED system; use it for the hook scene, then the next scene
                 starts the story on the empty plot)}
Plan positions so things do not overlap; keep the middle readable. A problem scene usually adds nothing and sets
problem; the next scene adds the fix (problem effects disappear automatically).

OBJECT = {"preset": "battery|lightbulb|chip|gear|water_drop|atom|house|phone|tree|rocket|cell|coin|magnet|globe"}
  or build it from simple parts (preferred for specific things like a compost bin, a pit, a solar panel):
  {"parts": [{"shape": "sphere|cube|rounded_box|cylinder|cone|torus|capsule|pyramid", "pos": [x, y, z],
  "size": [sx, sy, sz], "rot": [deg_x, deg_y, deg_z], "color": "#rrggbb",
  "material": "matte|plastic|metal|glass|glow|wood|soil|water|leaf|hole"}]}
  Parts use a local box about -1.5..1.5 with z up; the object is scaled to its "size" automatically.
  Use 2-10 parts, recognizable silhouettes, friendly saturated colors. A hole in the ground = one flat cube
  with material "hole" (and "flat": true on the diorama item). Water surface = flat cube material "water".
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "YouTube title, max 70 chars, curiosity + honest"},
        "theme": {"type": "string", "enum": ["studio", "ocean"],
                  "description": "ocean only if the topic happens underwater"},
        "scenes": {
            "type": "array",
            "description": "9-13 scenes in order",
            "items": {
                "type": "object",
                "properties": {
                    "narration": {"type": "string", "description": "1-3 short sentences, max 32 words"},
                    "template": {"type": "string", "enum": ["diorama"]},
                    "params_json": {"type": "string", "description": "JSON object with the template params"},
                    "focus_words": {"type": "array", "items": {"type": "string"},
                                    "description": "In this order: one word from THIS narration for each 'add' thing, then the problem, then the number (when it should stop counting), then the effect, spoken at the moment it should appear"},
                    "sfx": {"type": "string", "enum": ["auto", "build", "problem", "success", "whoosh", "calm"]},
                },
                "required": ["narration", "template", "params_json", "focus_words", "sfx"],
                "additionalProperties": False,
            },
        },
        "description": {"type": "string", "description": "YouTube description 2-4 sentences, sources at the end"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "theme", "scenes", "description", "tags", "hashtags"],
    "additionalProperties": False,
}


def riset(history_topics: list[str], catatan: str = "") -> dict:
    benih = random.sample(BENIH, 4)
    recent = "\n".join(f"- {t}" for t in history_topics[-60:]) or "- (none yet)"
    prompt = f"""Find ONE upgrade-chain story for today's video. The examples below are only inspiration: pick whatever
is most fascinating and surprising (home projects, farming, energy, water, cities, nature restoration,
survival, space, science, engineering marvels). Possible starting points:
{', '.join(benih)}.

Requirements:
- Start small and concrete (e.g. "an empty backyard"). First upgrade gives a satisfying "Congrats, you now have X".
- Then 4-6 rounds of: a real problem that appears -> the practical fix (with a real number or fact each time).
- End with a useful, efficient system and one surprising number (money saved, kg produced, water collected...).
- Everything must be physically buildable by a normal person or a village; verify with web search.
- Do NOT repeat these topics:
{recent}

End your answer with one ```json``` block:
{{"topik": "short topic name", "awal": "starting point", "akhir": "final system",
  "tahap": [{{"masalah": "problem (empty for the first build)", "solusi": "fix", "fakta": "verified fact/number"}}],
  "fakta_kunci": ["3-5 verified facts with numbers"], "sumber": ["urls"]}}"""
    prompt += pelajaran.untuk_prompt("riset")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must follow; may be in Indonesian): {catatan}"
    data = llm.extract_json_block(llm.research_with_web(SYSTEM_RISET, prompt))
    data["kategori"] = "edukasi3d"
    return data


def naskah(riset_data: dict, catatan: str = "") -> dict:
    prompt = f"""Research from Rara:
{json.dumps(riset_data, ensure_ascii=False, indent=2)}

Write a 70-90 second Short (190-240 words of narration total) as an UPGRADE CHAIN:
1. Hook (scene 1): open with the payoff or the first win, e.g. "Congratulations. You now own a machine that
   turns garbage into gold." Make the viewer want to see how.
2. Start small: the empty starting point, then the first simple build ("Dig a hole, 2 by 2 meters...").
3. Repeat: a problem appears ("But soon... flies. And the smell.") -> the fix ("So you add...").
   Each round should feel like leveling up. 4-6 rounds.
4. Finale: the whole efficient system, with one satisfying number.
5. Last line: a short question or invitation to follow for the next build (no "like and subscribe" spam).

Direct it visually: ONE diorama for the whole video. The same plot grows scene by scene; numbers float above it,
processes show as effects on its objects, and the camera can focus on one part.
{TEMPLATE_DOC}"""
    prompt += pelajaran.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must follow; may be in Indonesian): {catatan}"
    data = llm.ask_json(SYSTEM_NASKAH, prompt, SCHEMA, effort="high")
    for sc in data["scenes"]:
        try:
            sc["params"] = json.loads(sc.pop("params_json") or "{}")
            if not isinstance(sc["params"], dict):
                sc["params"] = {}
        except json.JSONDecodeError:
            sc["params"] = {}
    if "#Shorts" not in data["hashtags"]:
        data["hashtags"].append("#Shorts")
    # bentuk yang dipakai bagian lain bot (judul/deskripsi/tags)
    data["judul"] = data["title"][:100]
    data["deskripsi"] = data["description"]
    return data
