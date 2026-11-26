"""Jalankan SEKALI di laptop untuk mendapatkan YT_REFRESH_TOKEN.

1. Unduh file OAuth client (tipe "Desktop app") dari Google Cloud Console,
   simpan sebagai client_secret.json di folder ini.
2. pip install google-auth-oauthlib
3. python scripts/get_refresh_token.py
4. Login dengan akun Google pemilik channel, izinkan akses.
5. Salin tiga nilai yang dicetak ke GitHub Secrets.
"""
import json
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

path = Path(sys.argv[1] if len(sys.argv) > 1 else "client_secret.json")
flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.loads(path.read_text()).get("installed", {})
print("\nSalin ke GitHub > Settings > Secrets and variables > Actions:\n")
print("YT_CLIENT_ID     =", info.get("client_id"))
print("YT_CLIENT_SECRET =", info.get("client_secret"))
print("YT_REFRESH_TOKEN =", creds.refresh_token)
