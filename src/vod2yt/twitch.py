from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from vod2yt.models import VodMetadata

LOGGER = logging.getLogger(__name__)


def parse_duration_to_seconds(raw: str) -> int:
    value = 0
    number = ""
    multipliers = {"h": 3600, "m": 60, "s": 1}
    for char in raw.lower():
        if char.isdigit():
            number += char
            continue
        if char in multipliers and number:
            value += int(number) * multipliers[char]
            number = ""
    return value


@dataclass(slots=True)
class TwitchToken:
    access_token: str
    expires_at: datetime


class TwitchClient:
    base_url = "https://api.twitch.tv/helix"
    auth_url = "https://id.twitch.tv/oauth2/token"

    def __init__(self, client_id: str, client_secret: str, session: requests.Session | None = None) -> None:
        if not client_id or not client_secret:
            raise ValueError("Twitch client_id and client_secret are required")
        self.client_id = client_id
        self.client_secret = client_secret
        self.session = session or requests.Session()
        self._token: TwitchToken | None = None

    def _get_access_token(self) -> str:
        if self._token and self._token.expires_at > datetime.now(timezone.utc) + timedelta(minutes=2):
            return self._token.access_token

        response = self.session.post(
            self.auth_url,
            params={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        self._token = TwitchToken(
            access_token=payload["access_token"],
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=int(payload.get("expires_in", 0))),
        )
        return self._token.access_token

    def _headers(self) -> dict[str, str]:
        return {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {self._get_access_token()}",
        }

    def get_user(self, channel: str) -> dict[str, Any]:
        response = self.session.get(
            f"{self.base_url}/users",
            headers=self._headers(),
            params={"login": channel},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()["data"]
        if not data:
            raise ValueError(f"Twitch channel not found: {channel}")
        return data[0]

    def get_vod(self, video_id: str) -> VodMetadata:
        response = self.session.get(
            f"{self.base_url}/videos",
            headers=self._headers(),
            params={"id": video_id},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()["data"]
        if not data:
            raise ValueError(f"Twitch VOD not found: {video_id}")
        return self._to_metadata(data[0])

    def list_vods(self, channel: str, *, limit: int = 20) -> list[VodMetadata]:
        user = self.get_user(channel)
        response = self.session.get(
            f"{self.base_url}/videos",
            headers=self._headers(),
            params={"user_id": user["id"], "type": "archive", "first": max(1, min(limit, 100))},
            timeout=30,
        )
        response.raise_for_status()
        return [self._to_metadata(item) for item in response.json().get("data", [])]

    def download_vod(self, metadata: VodMetadata, destination_dir: Path) -> Path:
        try:
            from yt_dlp import YoutubeDL
        except ImportError as exc:
            raise RuntimeError("yt-dlp is not installed. Run `pip install -e .`.") from exc

        destination_dir.mkdir(parents=True, exist_ok=True)
        template = str(destination_dir / "%(title)s-%(id)s.%(ext)s")
        with YoutubeDL(
            {
                "outtmpl": template,
                "format": "bestvideo+bestaudio/best",
                "continuedl": True,
                "noplaylist": True,
                "quiet": False,
                "merge_output_format": "mp4",
            }
        ) as ydl:
            info = ydl.extract_info(metadata.url, download=True)
            return self._resolve_downloaded_file(info, ydl.prepare_filename(info), destination_dir)

    @staticmethod
    def _to_metadata(item: dict[str, Any]) -> VodMetadata:
        created = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00"))
        return VodMetadata(
            video_id=item["id"],
            user_id=item["user_id"],
            user_login=item.get("user_login", ""),
            user_name=item.get("user_name", ""),
            title=item.get("title", "").strip(),
            description=item.get("description", "").strip(),
            created_at=created,
            duration=item.get("duration", ""),
            duration_seconds=parse_duration_to_seconds(item.get("duration", "")),
            url=item["url"],
            thumbnail_url=item.get("thumbnail_url"),
            view_count=item.get("view_count"),
            language=item.get("language"),
        )

    @staticmethod
    def _resolve_downloaded_file(info: dict[str, Any], prepared_filename: str, destination_dir: Path) -> Path:
        candidates: list[Path] = []

        requested = info.get("requested_downloads") or []
        for item in requested:
            filepath = item.get("filepath")
            if filepath:
                candidates.append(Path(filepath))

        filepath = info.get("filepath")
        if filepath:
            candidates.append(Path(filepath))

        prepared = Path(prepared_filename)
        candidates.append(prepared)
        candidates.append(prepared.with_suffix(".mp4"))
        candidates.append(prepared.with_suffix(".mkv"))
        candidates.append(prepared.with_suffix(".webm"))

        seen: set[Path] = set()
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            if candidate.exists():
                return candidate

        stem = prepared.stem
        matches = sorted(destination_dir.glob(f"{stem}.*"))
        for match in matches:
            if match.is_file():
                return match

        raise FileNotFoundError(f"Downloaded file not found for prepared output {prepared_filename}")
