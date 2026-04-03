from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class TwitchConfig:
    channel: str | None = None
    client_id: str = ""
    client_secret: str = ""
    poll_interval_minutes: int = 60
    min_duration_seconds: int = 1800


@dataclass(slots=True)
class YouTubeConfig:
    credentials_file: Path = Path("client_secrets.json")
    token_file: Path = Path(".secrets/youtube_token.json")
    privacy: str = "private"
    category_id: str = "20"
    title_template: str = "[VOD] {title} | {date}"
    description_template: str = "Originally streamed on Twitch: {url}\n\n{description}"
    tags: list[str] = field(default_factory=lambda: ["vod", "archive"])
    language: str = "en"
    upload_thumbnail: bool = False


@dataclass(slots=True)
class PipelineConfig:
    download_dir: Path = Path("data/downloads")
    state_db: Path = Path("data/vod2yt.sqlite")
    chunk_size_mb: int = 8
    max_retries: int = 3
    delete_after_upload: bool = False
    log_level: str = "INFO"


@dataclass(slots=True)
class AppConfig:
    twitch: TwitchConfig
    youtube: YouTubeConfig
    pipeline: PipelineConfig
    source_path: Path

    def resolve_path(self, value: Path) -> Path:
        if value.is_absolute():
            return value
        return (self.source_path.parent / value).resolve()


def _expand(value: str | os.PathLike[str]) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(str(value)))).resolve()


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config root must be a mapping: {path}")
    return data


def load_config(config_path: str | Path | None) -> AppConfig:
    raw_path = config_path or os.environ.get("VOD2YT_CONFIG") or "config.yaml"
    path = _expand(raw_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    raw = _read_yaml(path)
    twitch = raw.get("twitch", {})
    youtube = raw.get("youtube", {})
    pipeline = raw.get("pipeline", {})

    cfg = AppConfig(
        twitch=TwitchConfig(
            channel=twitch.get("channel"),
            client_id=twitch.get("client_id", ""),
            client_secret=twitch.get("client_secret", ""),
            poll_interval_minutes=int(twitch.get("poll_interval_minutes", 60)),
            min_duration_seconds=int(twitch.get("min_duration_seconds", 1800)),
        ),
        youtube=YouTubeConfig(
            credentials_file=Path(youtube.get("credentials_file", "client_secrets.json")),
            token_file=Path(youtube.get("token_file", ".secrets/youtube_token.json")),
            privacy=youtube.get("privacy", "private"),
            category_id=str(youtube.get("category_id", "20")),
            title_template=youtube.get("title_template", "[VOD] {title} | {date}"),
            description_template=youtube.get(
                "description_template",
                "Originally streamed on Twitch: {url}\n\n{description}",
            ),
            tags=list(youtube.get("tags", ["vod", "archive"])),
            language=youtube.get("language", "en"),
            upload_thumbnail=bool(youtube.get("upload_thumbnail", False)),
        ),
        pipeline=PipelineConfig(
            download_dir=Path(pipeline.get("download_dir", "data/downloads")),
            state_db=Path(pipeline.get("state_db", "data/vod2yt.sqlite")),
            chunk_size_mb=int(pipeline.get("chunk_size_mb", 8)),
            max_retries=int(pipeline.get("max_retries", 3)),
            delete_after_upload=bool(pipeline.get("delete_after_upload", False)),
            log_level=str(pipeline.get("log_level", "INFO")).upper(),
        ),
        source_path=path,
    )

    cfg.youtube.credentials_file = cfg.resolve_path(cfg.youtube.credentials_file)
    cfg.youtube.token_file = cfg.resolve_path(cfg.youtube.token_file)
    cfg.pipeline.download_dir = cfg.resolve_path(cfg.pipeline.download_dir)
    cfg.pipeline.state_db = cfg.resolve_path(cfg.pipeline.state_db)
    return cfg
