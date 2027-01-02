"""Pembantu panggilan Claude API (dipakai Rara si riset dan Nara si naskah)."""
from __future__ import annotations

import json
import os
import re

import anthropic

MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _check(resp) -> None:
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude menolak permintaan ini (refusal).")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Jawaban Claude terpotong (max_tokens).")


def ask_json(system: str, prompt: str | list, schema: dict, effort: str = "medium") -> dict:
    """Satu panggilan dengan structured output: hasil dijamin JSON sesuai schema.
    prompt boleh berupa teks, atau daftar content block (mis. gambar + teks)."""
    resp = client().beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=system,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": prompt}],
    )
    _check(resp)
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)


def research_with_web(system: str, prompt: str, effort: str = "medium") -> str:
    """Panggilan dengan web search (server tool) untuk memverifikasi fakta. Mengembalikan teks."""
    messages = [{"role": "user", "content": prompt}]
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 5}]
    for _ in range(4):  # lanjutkan bila server mengembalikan pause_turn
        resp = client().beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=system,
            tools=tools,
            output_config={"effort": effort},
            messages=messages,
        )
        if resp.stop_reason == "pause_turn":
            messages = messages + [{"role": "assistant", "content": resp.content}]
            continue
        _check(resp)
        return "\n".join(b.text for b in resp.content if b.type == "text")
    raise RuntimeError("Riset web tidak selesai setelah beberapa putaran.")


def extract_json_block(text: str) -> dict:
    """Ambil objek JSON terakhir dari teks (blok ```json``` atau {...})."""
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates = blocks or re.findall(r"(\{.*\})", text, re.S)
    for c in reversed(candidates):
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            continue
    raise ValueError("Tidak menemukan JSON valid di jawaban riset.")
