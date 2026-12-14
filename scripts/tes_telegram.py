"""Cek apakah TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID cocok.

Dipakai oleh workflow "Tes Telegram". Tidak mencetak token.
"""
import os

import requests

token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip().strip("\"'")
chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip().strip("\"'").strip()
api = f"https://api.telegram.org/bot{token}/"

me = requests.get(api + "getMe", timeout=30).json()
if not me.get("ok"):
    raise SystemExit(f"TOKEN SALAH: {me.get('description')}. Salin ulang token dari @BotFather.")
print(f"Token ini milik bot: @{me['result']['username']}  <- pastikan kamu chat ke bot INI")
print(f"TELEGRAM_CHAT_ID yang tersimpan: {chat or '(kosong)'} ({len(chat)} karakter)")

ids = {}
for u in requests.get(api + "getUpdates", timeout=30).json().get("result", []):
    m = u.get("message") or u.get("callback_query", {}).get("message")
    if m:
        ids[m["chat"]["id"]] = m["chat"].get("first_name") or m["chat"].get("title", "")
for cid, nama in ids.items():
    print(f"Chat yang terlihat oleh bot: {cid} ({nama})")
if not ids:
    print("Bot belum melihat pesan baru. Kirim 'halo' ke bot di atas lalu jalankan lagi.")

r = requests.post(api + "sendMessage", data={"chat_id": chat, "text": "✅ Tes dari shorts-bot: Telegram tersambung!"}, timeout=30).json()
if r.get("ok"):
    print("BERHASIL: pesan tes terkirim ke Telegram.")
else:
    raise SystemExit(f"GAGAL kirim ke chat {chat}: {r.get('description')}. "
                     "Ganti TELEGRAM_CHAT_ID dengan angka 'Chat yang terlihat oleh bot' di atas.")
