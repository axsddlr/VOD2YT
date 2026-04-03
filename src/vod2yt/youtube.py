from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Callable

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow

from vod2yt.config import YouTubeConfig
from vod2yt.models import UploadResult

LOGGER = logging.getLogger(__name__)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
RETRIABLE_STATUS_CODES = {500, 502, 503, 504}


class YouTubeAuthManager:
    def __init__(self, config: YouTubeConfig) -> None:
        self.config = config

    def authenticate(self, *, force: bool = False) -> Credentials:
        token_file = self.config.token_file
        token_file.parent.mkdir(parents=True, exist_ok=True)
        creds: Credentials | None = None

        if token_file.exists() and not force:
            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_credentials(creds)
            return creds

        if creds and creds.valid:
            return creds

        flow = InstalledAppFlow.from_client_secrets_file(str(self.config.credentials_file), SCOPES)
        creds = flow.run_local_server(port=0)
        self._save_credentials(creds)
        return creds

    def _save_credentials(self, creds: Credentials) -> None:
        self.config.token_file.write_text(creds.to_json(), encoding="utf-8")


class YouTubeUploader:
    def __init__(self, config: YouTubeConfig, *, chunk_size_mb: int, creds: Credentials) -> None:
        self.config = config
        self.chunk_size_mb = chunk_size_mb
        self.client = build("youtube", "v3", credentials=creds, cache_discovery=False)

    def upload_video(
        self,
        *,
        file_path: Path,
        title: str,
        description: str,
        tags: list[str],
        upload_uri: str | None = None,
        privacy: str | None = None,
        language: str | None = None,
        progress_callback: Callable[[str | None], None] | None = None,
    ) -> UploadResult:
        body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": self.config.category_id,
                "defaultLanguage": language or self.config.language,
                "defaultAudioLanguage": language or self.config.language,
            },
            "status": {
                "privacyStatus": privacy or self.config.privacy,
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(
            str(file_path),
            chunksize=max(1, self.chunk_size_mb) * 1024 * 1024,
            resumable=True,
        )
        request = self.client.videos().insert(part="snippet,status", body=body, media_body=media)
        if upload_uri:
            setattr(request, "resumable_uri", upload_uri)
            if progress_callback:
                progress_callback(upload_uri)

        response = None
        retry = 0
        while response is None:
            try:
                status, response = request.next_chunk()
                current_uri = getattr(request, "resumable_uri", None)
                if progress_callback:
                    progress_callback(current_uri)
                if status:
                    LOGGER.info("Upload progress %.1f%%", status.progress() * 100)
                if response is not None:
                    return UploadResult(youtube_video_id=response["id"], upload_uri=current_uri)
            except HttpError as exc:
                if exc.resp.status not in RETRIABLE_STATUS_CODES:
                    raise
                retry += 1
                self._sleep_backoff(retry)
            except OSError:
                retry += 1
                self._sleep_backoff(retry)

        raise RuntimeError("Unexpected empty response from YouTube upload")

    def upload_thumbnail(self, *, video_id: str, thumbnail_path: Path) -> None:
        media = MediaFileUpload(str(thumbnail_path), resumable=False)
        self.client.thumbnails().set(videoId=video_id, media_body=media).execute()

    @staticmethod
    def _sleep_backoff(retry: int) -> None:
        delay = min(60, 2**retry)
        LOGGER.warning("Retrying YouTube upload in %s seconds", delay)
        time.sleep(delay)
