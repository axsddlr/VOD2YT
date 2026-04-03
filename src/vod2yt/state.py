from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from vod2yt.models import JobStatus, TransferJob


class StateStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    vod_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    local_path TEXT,
                    youtube_video_id TEXT,
                    upload_uri TEXT,
                    title TEXT,
                    description TEXT,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def get_job(self, vod_id: str) -> TransferJob | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE vod_id = ?", (vod_id,)).fetchone()
        return self._row_to_job(row) if row else None

    def upsert_job(self, job: TransferJob) -> TransferJob:
        now = datetime.utcnow()
        job.updated_at = now
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    vod_id, status, local_path, youtube_video_id, upload_uri,
                    title, description, retry_count, last_error, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(vod_id) DO UPDATE SET
                    status=excluded.status,
                    local_path=excluded.local_path,
                    youtube_video_id=excluded.youtube_video_id,
                    upload_uri=excluded.upload_uri,
                    title=excluded.title,
                    description=excluded.description,
                    retry_count=excluded.retry_count,
                    last_error=excluded.last_error,
                    updated_at=excluded.updated_at
                """,
                (
                    job.vod_id,
                    job.status.value,
                    job.local_path,
                    job.youtube_video_id,
                    job.upload_uri,
                    job.title,
                    job.description,
                    job.retry_count,
                    job.last_error,
                    job.created_at.isoformat(),
                    job.updated_at.isoformat(),
                ),
            )
        return job

    def mark_failed(self, vod_id: str, error: str) -> TransferJob:
        job = self.get_job(vod_id) or TransferJob(vod_id=vod_id)
        job.status = JobStatus.FAILED
        job.retry_count += 1
        job.last_error = error
        return self.upsert_job(job)

    def list_jobs(self, *, statuses: list[JobStatus] | None = None) -> list[TransferJob]:
        query = "SELECT * FROM jobs"
        params: list[str] = []
        if statuses:
            placeholders = ",".join("?" for _ in statuses)
            query += f" WHERE status IN ({placeholders})"
            params.extend(status.value for status in statuses)
        query += " ORDER BY updated_at DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_job(row) for row in rows]

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> TransferJob:
        return TransferJob(
            vod_id=row["vod_id"],
            status=JobStatus(row["status"]),
            local_path=row["local_path"],
            youtube_video_id=row["youtube_video_id"],
            upload_uri=row["upload_uri"],
            title=row["title"],
            description=row["description"],
            retry_count=row["retry_count"],
            last_error=row["last_error"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
