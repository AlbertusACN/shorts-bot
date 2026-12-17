"""Format EDUKASI 3D (bahasa Inggris): Rara mencari topik "cara kerja sesuatu", Nara menulis naskah + adegan 3D.

Gaya (pemilik channel, 2026-12-16): edukasi murni seperti video "How the Internet Crosses the Ocean"
(fiber optik): hook pertanyaan, penjelasan langkah demi langkah, 2-3 fakta yang bikin kagum, penutup.
(Konsep cerita "naik level" sempat dicoba lalu dibatalkan pemilik channel.)
"""
from __future__ import annotations

import json
import random

from . import llm, pelajaran

# Bidang topik supaya bervariasi (Rara bebas memilih topik lain yang sejenis)
BIDANG = [
    "internet and communication infrastructure", "electricity and power grids", "water supply and sewage",
    "the human body", "everyday household devices", "transportation (planes, ships, trains, cars)",
    "space and satellites", "weather and climate", "oceans and deep sea", "food production and factories",
    "construction and giant structures", "computers and chips", "medicine and vaccines", "energy (solar, wind, nuclear)",
    "animals with amazing abilities", "earth and geology (volcanoes, earthquakes)", "money and payments",
    "recycling and waste", "light, sound and physics around us", "farming and plants",
]

SYSTEM_RISET = (
    "You are Rara, the researcher for an English-language YouTube Shorts channel of 3D animated explainers "
    "about how things work (like 'How the Internet Crosses the Ocean'). You pick topics people use or see every "
    "day but never understood, with a strong 'wow' angle, and you verify every fact with web search "
    "(encyclopedias, universities, engineering sources, agencies, reputable media). Prefer numbers people can "
    "picture (speeds, distances, sizes, counts)."
)

SYSTEM_NASKAH = (
    "You are Nara, scriptwriter and 3D director for an English-language YouTube Shorts channel. "
    "Voice: warm, curious documentary narrator talking to 'you'. Short punchy sentences that are easy to say "
    "aloud. No emojis, no hashtags or symbols in narration, write numbers so they read naturally "
    "(e.g. '2 by 2 meters', '50 kilograms'). Never invent facts beyond the research."
)

ONE_TAKE_DOC = """
world_json = JSON array of world items (max 6), all standing on one floor, about 2 to 4 units apart if separate:
  [{"id": "fridge", "object": OBJECT, "pos": [x, y, 0], "scale": 1.8}]
  Prefer ONE detailed preset as the whole world (e.g. fridge_system). To start outside and then see inside, add a
  second item with the closed version at the SAME pos (e.g. {"id": "shell", "object": {"preset": "fridge"}}) and
  reveal it in scene 2.
one_take params (per scene): {"focus": "id" or "id.part", "shot": "wide|medium|close|detail",
  "angle": degrees around the focus (-60..60; 180 = from behind), "labels": ["up to 2 short labels"],
  "reveal": "id" (optional: that item fades to see-through in this scene and stays hidden after)}
  Parts you can focus on: fridge: door, display, handle | fridge_system: compressor, condenser, evaporator,
  filter, capillary, cold_pipe | compressor: terminal, pipes, label | compressor_inside: motor, piston,
  terminal, pipes. Any item id alone = the whole item.
  Vary shots like a cinematographer: wide establishing -> medium -> close/detail on what the sentence names ->
  wide at the end. Change angle a little each scene so the camera always glides. focus_words = the label words.
"""

TEMPLATE_DOC = """
SCENE TEMPLATES (pick one per scene; params_json is a JSON object string):
- hero: one object turning slowly, optional exploded view. {"object": OBJECT, "labels": ["up to 4"], "explode": false}
- layers: layers that light up one by one (the inside of something). {"shape": "slab|cylinder|sphere",
  "layers": [{"name": "Core", "color": "#45e0ff"}] (innermost/bottom first, 2-6)}
- flow: glowing particles moving through a pipe/path (light, water, air, electricity, data). {"path":
  "straight|wave|zigzag|spiral|loop", "color": "#4fc3ff", "speed": 1.0, "label": "", "label_start": "",
  "label_end": "", "from_object": OBJECT, "to_object": OBJECT}
- steps: 2-5 stations along a line, a glowing orb travels between them (a process). {"steps": [{"label": "Phone",
  "color": "#45e0ff", "object": OBJECT}], "color": "#45e0ff"}
- counter: a big glowing number counting up. {"value": 200000, "prefix": "", "suffix": " km/s", "decimals": 0,
  "label": "speed of light in glass", "color": "#7ef0c4", "object": OBJECT or omitted}
- compare: 2-4 bars or spheres growing to their values. {"items": [{"label": "Copper", "value": 1,
  "value_text": "1x", "color": "#ff7a59"}], "shape": "bar|sphere"}
- globe: Earth with glowing points and arcs. {"points": [[lat, lon, "label"]], "connections": [[0, 1]],
  "color": "#45e0ff"}
- swarm: a micro world of many small floating things (molecules, cells, electrons). {"shape":
  "sphere|capsule|cube", "color": "#ff9b5c", "count": 120, "label": "Electrons", "object": OBJECT}
- diorama: a floating square plot of ground where things appear (good for places: a house, a city block, a farm,
  a power plant). It keeps things added in earlier diorama scenes. Params below.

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
  DETAILED real-looking models (bolts, welds, copper pipes, fins, cables) - ALWAYS use these when the topic
  involves them, ideally in a "hero" scene so the detail is seen up close:
  {"preset": "fridge|fridge_system|compressor|compressor_inside|condenser|evaporator|capillary_tube|fan"}
  (fridge_system = see-through fridge with the whole cooling loop and glowing flow in the pipes;
  compressor_inside = see-through shell showing motor, piston and springs)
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
        "world_json": {"type": "string", "description": "JSON array: the one 3D world for the one-take video"},
        "scenes": {
            "type": "array",
            "description": "9-13 scenes in order",
            "items": {
                "type": "object",
                "properties": {
                    "narration": {"type": "string", "description": "1-3 short sentences, max 32 words"},
                    "template": {"type": "string",
                                 "enum": ["one_take", "hero", "layers", "flow", "steps", "counter", "compare", "globe", "swarm", "diorama"]},
                    "params_json": {"type": "string", "description": "JSON object with the template params"},
                    "focus_words": {"type": "array", "items": {"type": "string"},
                                    "description": "One word from THIS narration for each item that appears, in order, spoken at the moment it should appear (each label/layer/step/bar/arc; counter: when it stops; diorama: each 'add', then problem, number, effect)"},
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
    "required": ["title", "theme", "world_json", "scenes", "description", "tags", "hashtags"],
    "additionalProperties": False,
}


def riset(history_topics: list[str], catatan: str = "") -> dict:
    bidang = random.sample(BIDANG, 3)
    recent = "\n".join(f"- {t}" for t in history_topics[-60:]) or "- (none yet)"
    prompt = f"""Find ONE "how does it work" topic for today's video. Inspiration areas (or pick anything more
fascinating): {', '.join(bidang)}.

Requirements:
- Something people know but don't understand (e.g. how the internet crosses the ocean, how a fridge makes cold,
  how planes stay up, how your phone finds you on a map).
- A hook that makes people stop scrolling in 3 seconds (a surprising question or fact).
- 4-6 clear explanation steps that can be SHOWN with simple 3D objects (cut-away views, flows, layers, globes).
- 3-5 verified 'wow' facts with numbers.
- Do NOT repeat these topics:
{recent}

End your answer with one ```json``` block:
{{"topik": "short topic name", "hook": "surprising opening question/fact",
  "langkah": ["explanation step 1", "..."], "fakta_kunci": ["3-5 verified facts with numbers"],
  "sumber": ["urls"]}}"""
    prompt += pelajaran.untuk_prompt("riset")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must follow; may be in Indonesian): {catatan}"
    data = llm.extract_json_block(llm.research_with_web(SYSTEM_RISET, prompt))
    data["kategori"] = "edukasi3d"
    return data


def naskah(riset_data: dict, catatan: str = "") -> dict:
    prompt = f"""Research from Rara:
{json.dumps(riset_data, ensure_ascii=False, indent=2)}

Write a 70-90 second Short (190-240 words of narration total) that explains how it works, in the style of
"How the Internet Crosses the Ocean":
1. Hook (scene 1): a surprising question or fact that makes people stop scrolling.
2. Explain step by step, one idea per scene, going from the familiar outside to the hidden inside.
3. Add 2-3 'wow' facts with numbers (speed, size, distance, count).
4. Close with one memorable summary line, then a short invitation to follow for the next "how it works".

Direct it as ONE TAKE (the channel owner wants a single continuous shot, no cuts): build ONE 3D world in
world_json and use template "one_take" for EVERY scene. The camera flies without cutting from part to part,
like a drone/FPV 'oner': outside -> through the shell (x-ray reveal) -> each component in the order the
explanation follows (ideally following the flow, e.g. along the pipes) -> pull back wide at the end.
{ONE_TAKE_DOC}
{TEMPLATE_DOC}"""
    prompt += pelajaran.untuk_prompt("naskah")
    if catatan:
        prompt += f"\n\nNote from the channel owner for this video (must follow; may be in Indonesian): {catatan}"
    data = llm.ask_json(SYSTEM_NASKAH, prompt, SCHEMA, effort="high")
    try:
        w = json.loads(data.pop("world_json", "") or "[]")
        data["world"] = [x for x in w if isinstance(x, dict)][:6] if isinstance(w, list) else []
    except json.JSONDecodeError:
        data["world"] = []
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
