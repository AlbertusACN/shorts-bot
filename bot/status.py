"""Menulis docs/status.json untuk dashboard 3D "karyawan AI".

Bentuk file mengikuti kontrak dashboard:
{"run_id", "updated_at", "agents": [{id, status, task, progress}], "log": [...],
 "posted_total", "latest_video": {"title", "views"}}
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

AGENTS = ["riset", "naskah", "suara", "editor", "upload"]
ROOT = Path(__file__).resolve().parent.parent
STATUS_PATH = ROOT / "docs" / "status.json"
MAX_LOG = 40


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Status:
    def __init__(self, run_id: str, posted_total: int = 0, latest_video: dict | None = None):
        prev = {}
        if STATUS_PATH.exists():
            try:
                prev = json.loads(STATUS_PATH.read_text())
            except json.JSONDecodeError:
                prev = {}
        self.data = {
            "run_id": run_id,
            "updated_at": _now(),
            "agents": [
                {"id": a, "status": "queued", "task": "Menunggu giliran", "progress": 0}
                for a in AGENTS
            ],
            "log": prev.get("log", [])[-MAX_LOG:],
            "posted_total": posted_total,
        }
        lv = latest_video or prev.get("latest_video")
        if lv:
            self.data["latest_video"] = lv
        # Push status ke GitHub selama run supaya dashboard bergerak "live".
        self.live_push = os.getenv("STATUS_LIVE_PUSH") == "1"
        self.write()

    @classmethod
    def lanjutkan(cls) -> "Status":
        """Lanjutkan status.json yang ada tanpa mengatur ulang para karyawan."""
        obj = cls.__new__(cls)
        try:
            obj.data = json.loads(STATUS_PATH.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return cls("lanjutan")
        obj.live_push = os.getenv("STATUS_LIVE_PUSH") == "1"
        return obj

    def _agent(self, agent_id: str) -> dict:
        return next(a for a in self.data["agents"] if a["id"] == agent_id)

    def set(self, agent_id: str, status: str, task: str, progress: float, msg: str | None = None):
        a = self._agent(agent_id)
        berubah = a.get("status") != status or a.get("task") != task
        a.update(status=status, task=task, progress=round(max(0.0, min(1.0, progress)), 2))
        if msg:
            self.log(agent_id, msg)
        # Push saat status/tugas berganti (mis. Edo mulai kerja), dan selama
        # bekerja paling sering tiap 60 detik supaya progres terlihat di dashboard.
        sekarang = time.monotonic()
        push = status in ("done", "error") or berubah or \
            sekarang - getattr(self, "_push_terakhir", 0.0) >= 60
        if push:
            self._push_terakhir = sekarang
        self.write(push=push)

    def log(self, agent_id: str, msg: str):
        self.data["log"].append({"t": _now(), "agent": agent_id, "msg": msg})
        self.data["log"] = self.data["log"][-MAX_LOG:]
        print(f"[{agent_id}] {msg}", flush=True)

    def set_latest(self, title: str, views: int, posted_total: int | None = None):
        self.data["latest_video"] = {"title": title, "views": int(views)}
        if posted_total is not None:
            self.data["posted_total"] = posted_total
        self.write(push=True)

    def idle_all(self):
        for a in self.data["agents"]:
            if a["status"] not in ("error",):
                a.update(status="idle", task="Istirahat sampai jadwal berikutnya", progress=0)
        self.write(push=True)

    def write(self, push: bool = False):
        self.data["updated_at"] = _now()
        STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATUS_PATH.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        if push and self.live_push:
            _git_push(["docs/status.json"], "status: " + self.data["run_id"])


def _git_push(paths: list[str], message: str):
    """Commit & push file tertentu. Gagal push tidak menghentikan pipeline."""
    try:
        subprocess.run(["git", "add", *paths], cwd=ROOT, check=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
        if diff.returncode == 0:
            return
        subprocess.run(["git", "commit", "-q", "-m", message], cwd=ROOT, check=True)
        for _ in range(3):
            if subprocess.run(["git", "pull", "-q", "--rebase"], cwd=ROOT).returncode == 0 and \
               subprocess.run(["git", "push", "-q"], cwd=ROOT).returncode == 0:
                return
    except Exception as e:  # noqa: BLE001
        print(f"[status] push gagal: {e}", flush=True)
