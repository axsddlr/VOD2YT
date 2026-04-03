from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path


class JobStatus(StrEnum):
    PENDING = "PENDING"
    DOWNLOADING = "DOWNLOADING"
    DOWNLOAD_COMPLETE = "DOWNLOAD_COMPLETE"
    UPLOADING = "UPLOADING"
    UPLOAD_COMPLETE = "UPLOAD_COMPLETE"
    DONE = "DONE"
    FAILED = "FAILED"


@dataclass(slots=True)
class VodMetadata:
    video_id: str
    user_id: str
    user_login: str
    user_name: str
    title: str
    description: str
    created_at: datetime
    duration: str
    duration_seconds: int
    url: str
    thumbnail_url: str | None = None
    view_count: int | None = None
    language: str | None = None


@dataclass(slots=True)
class UploadResult:
    youtube_video_id: str
    upload_uri: str | None = None


@dataclass(slots=True)
class TransferJob:
    vod_id: str
    status: JobStatus = JobStatus.PENDING
    local_path: str | None = None
    youtube_video_id: str | None = None
    upload_uri: str | None = None
    title: str | None = None
    description: str | None = None
    retry_count: int = 0
    last_error: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def local_file(self) -> Path | None:
        return Path(self.local_path) if self.local_path else None
