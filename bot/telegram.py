"""Kirim pratinjau video ke Telegram dengan tombol persetujuan, dan baca jawabannya.

Butuh TELEGRAM_BOT_TOKEN (dari @BotFather) dan TELEGRAM_CHAT_ID (chat kamu dengan bot).
Tidak butuh server: jawaban dibaca dengan getUpdates oleh workflow yang jalan tiap 10 menit.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import requests

API = "https://api.telegram.org/bot{token}/{method}"


def aktif() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def _call(method: str, files=None, **params):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip().strip('"\'')
    url = API.format(token=token, method=method)
    data = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()}
    r = requests.post(url, data=data, files=files, timeout=180)
    body = r.json()
    if not body.get("ok"):
        raise RuntimeError(f"Telegram {method} gagal: {body.get('description')}")
    return body["result"]


def chat_id() -> str:
    # Buang spasi/enter/tanda kutip yang ikut tertempel di GitHub Secrets.
    return os.environ["TELEGRAM_CHAT_ID"].strip().strip('"\'').strip()


def kirim_pesan(teks: str, tombol: list[list[tuple[str, str]]] | None = None):
    params = {"chat_id": chat_id(), "text": teks[:4000], "parse_mode": "HTML", "disable_web_page_preview": True}
    if tombol:
        params["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": c} for t, c in baris] for baris in tombol]}
    return _call("sendMessage", **params)


def kirim_video(video: Path, caption: str, tombol: list[list[tuple[str, str]]]):
    markup = {"inline_keyboard": [[{"text": t, "callback_data": c} for t, c in baris] for baris in tombol]}
    params = {"chat_id": chat_id(), "caption": caption[:1000], "parse_mode": "HTML",
              "supports_streaming": True, "reply_markup": markup}
    if video.stat().st_size < 49 * 1024 * 1024:
        with open(video, "rb") as f:
            return _call("sendVideo", files={"video": (video.name, f, "video/mp4")}, **params)
    # Terlalu besar untuk Telegram: kirim teks saja
    return kirim_pesan(caption + "\n\n(Video terlalu besar untuk Telegram, cek di tab Actions GitHub.)", tombol)


def ambil_jawaban(offset: int) -> tuple[list[dict], int]:
    """Kembalikan daftar klik tombol / pesan dari chat pemilik, dan offset berikutnya."""
    updates = _call("getUpdates", offset=offset, timeout=0, allowed_updates=["callback_query", "message"])
    hasil, nxt = [], offset
    for u in updates:
        nxt = max(nxt, u["update_id"] + 1)
        cq = u.get("callback_query")
        if cq and str(cq["message"]["chat"]["id"]) == str(chat_id()):
            hasil.append({"jenis": "tombol", "data": cq.get("data", ""), "id": cq["id"]})
        msg = u.get("message")
        if msg and str(msg["chat"]["id"]) == str(chat_id()) and msg.get("text"):
            hasil.append({"jenis": "teks", "data": msg["text"]})
    return hasil, nxt


def jawab_tombol(callback_id: str, teks: str):
    try:
        _call("answerCallbackQuery", callback_query_id=callback_id, text=teks[:190])
    except RuntimeError:
        pass  # tombol lama yang sudah kedaluwarsa
