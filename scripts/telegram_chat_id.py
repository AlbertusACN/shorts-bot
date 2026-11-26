"""Cari TELEGRAM_CHAT_ID kamu.

1. Di Telegram, chat @BotFather -> /newbot -> ikuti langkahnya -> salin token.
2. Buka bot barumu dan kirim pesan apa saja (mis. "halo").
3. Jalankan:  python scripts/telegram_chat_id.py <TOKEN>
"""
import sys

import requests

token = sys.argv[1] if len(sys.argv) > 1 else input("Token bot: ").strip()
r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).json()
ids = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "") for u in r.get("result", []) if "message" in u}
if not ids:
    print("Belum ada pesan. Kirim pesan dulu ke bot kamu, lalu jalankan lagi.")
for cid, nama in ids.items():
    print(f"TELEGRAM_CHAT_ID = {cid}   ({nama})")
