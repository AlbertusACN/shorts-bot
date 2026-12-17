"""Uli (upload): unggah video ke YouTube lewat YouTube Data API v3."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",  # untuk sesi belajar mingguan
]


def _creds() -> Credentials:
    # scopes sengaja tidak diisi: token dipakai dengan izin apa pun yang dulu diberikan,
    # jadi token lama (tanpa izin Analytics) tetap bisa upload.
    return Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )


def _youtube():
    return build("youtube", "v3", credentials=_creds(), cache_discovery=False)


def run(video: Path, judul: str, deskripsi: str, tags: list[str], on_progress=None) -> str:
    """Kembalikan video id. Privasi diatur lewat YT_PRIVACY (public|unlisted|private)."""
    yt = _youtube()
    body = {
        "snippet": {
            "title": judul[:100],
            "description": deskripsi[:4900],
            "tags": tags[:15],
            "categoryId": os.getenv("YT_CATEGORY", "27"),  # 27 = Education
            "defaultLanguage": os.getenv("YT_LANG", "en"),
            "defaultAudioLanguage": os.getenv("YT_LANG", "en"),
        },
        "status": {
            "privacyStatus": os.getenv("YT_PRIVACY", "public"),
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # suara AI: wajib diungkapkan menurut kebijakan YouTube
        },
    }
    publish_at = jadwal_tayang()
    if publish_at:
        # YouTube menayangkan otomatis tepat di jam ini (video harus 'private' sampai saat itu).
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = publish_at
    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status and on_progress:
            on_progress(status.progress())
    return resp["id"]


WIB = timezone(timedelta(hours=7))
# Jam tayang bawaan: 13:00 waktu New York (siang di pantai timur AS, pagi 10:00 di pantai barat),
# yaitu 01:00 WIB saat musim dingin AS dan 00:00 WIB saat musim panas AS (otomatis ikut DST).
JAM_AS = os.getenv("YT_PUBLISH_TIME_AS") or "13:00"
ZONA_AS = "America/New_York"


def _zona_as():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(ZONA_AS)
    except Exception:  # noqa: BLE001  tanpa data zona waktu: anggap EST
        return timezone(timedelta(hours=-5))


def waktu_tayang() -> datetime | None:
    """Waktu tayang berikutnya (datetime ber-zona), atau None kalau tinggal <5 menit (langsung tayang).

    YT_PUBLISH_TIME='19:00' -> jam WIB (cara lama). Kalau kosong, pakai YT_PUBLISH_TIME_AS (jam New York,
    bawaan 13:00). Kalau jam itu sudah lewat hari ini, video dijadwalkan besok di jam yang sama."""
    jam_wib = os.getenv("YT_PUBLISH_TIME", "").strip()
    zona, jam = (WIB, jam_wib) if jam_wib else (_zona_as(), JAM_AS.strip())
    if not jam or jam.lower() in ("0", "off", "langsung"):
        return None
    h, m = (int(x) for x in jam.split(":"))
    now = datetime.now(zona)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if target <= now:
        target = (target + timedelta(days=1)).replace(hour=h, minute=m)
    if target - now < timedelta(minutes=5):
        return None
    return target


def jadwal_tayang() -> str | None:
    """Waktu tayang dalam ISO UTC untuk YouTube (publishAt)."""
    t = waktu_tayang()
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z") if t else None


def label_tayang() -> str:
    """Mis. '01:00 WIB (13:00 New York)'. Dipakai di pesan Telegram."""
    t = waktu_tayang()
    if not t:
        return "langsung"
    return f"{t.astimezone(WIB):%H:%M} WIB ({t.astimezone(_zona_as()):%H:%M} New York)"


def views(video_ids: list[str]) -> dict[str, int]:
    """Jumlah view per video (untuk TV di dashboard)."""
    if not video_ids:
        return {}
    yt = _youtube()
    out = {}
    for i in range(0, len(video_ids), 50):
        r = yt.videos().list(part="statistics", id=",".join(video_ids[i:i + 50])).execute()
        for it in r.get("items", []):
            out[it["id"]] = int(it["statistics"].get("viewCount", 0))
    return out


def analytics_per_video(video_ids: list[str], mulai: str) -> dict[str, dict]:
    """Retensi per video dari YouTube Analytics. Kosong bila izin yt-analytics belum diberikan."""
    if not video_ids:
        return {}
    try:
        ya = build("youtubeAnalytics", "v2", credentials=_creds(), cache_discovery=False)
        r = ya.reports().query(
            ids="channel==MINE", startDate=mulai, endDate=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            metrics="views,averageViewDuration,averageViewPercentage,subscribersGained",
            dimensions="video", filters="video==" + ",".join(video_ids[:200]), maxResults=200,
        ).execute()
    except Exception as e:  # noqa: BLE001
        print(f"[belajar] YouTube Analytics tidak tersedia ({str(e)[:120]}). Pakai statistik dasar saja.")
        return {}
    kolom = [h["name"] for h in r.get("columnHeaders", [])]
    out = {}
    for row in r.get("rows", []):
        d = dict(zip(kolom, row))
        out[d["video"]] = {"rata_detik_ditonton": d.get("averageViewDuration"),
                           "persen_ditonton": d.get("averageViewPercentage"),
                           "subscriber_baru": d.get("subscribersGained")}
    return out


def komentar_teratas(video_id: str, n: int = 8) -> list[str]:
    try:
        r = _youtube().commentThreads().list(part="snippet", videoId=video_id, maxResults=n,
                                            order="relevance", textFormat="plainText").execute()
    except Exception:  # noqa: BLE001
        return []
    return [it["snippet"]["topLevelComment"]["snippet"]["textDisplay"][:200] for it in r.get("items", [])]
