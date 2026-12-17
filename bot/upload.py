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


def jadwal_tayang() -> str | None:
    """YT_PUBLISH_TIME='19:00' (WIB) -> waktu tayang hari ini dalam ISO UTC.
    None bila tidak diatur atau jamnya sudah lewat (video langsung tayang)."""
    jam = os.getenv("YT_PUBLISH_TIME", "").strip()
    if not jam:
        return None
    wib = timezone(timedelta(hours=7))
    h, m = (int(x) for x in jam.split(":"))
    now = datetime.now(wib)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if target - now < timedelta(minutes=5):
        return None
    return target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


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
