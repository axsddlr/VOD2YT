from __future__ import annotations

from collections import UserDict
from datetime import timezone

from vod2yt.models import VodMetadata


class SafeTemplateDict(UserDict[str, str]):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_template(template: str, metadata: VodMetadata) -> str:
    created = metadata.created_at.astimezone(timezone.utc)
    values = SafeTemplateDict(
        {
            "id": metadata.video_id,
            "title": metadata.title,
            "description": metadata.description or "",
            "date": created.strftime("%Y-%m-%d"),
            "created_at": created.isoformat(),
            "url": metadata.url,
            "channel": metadata.user_login,
            "channel_name": metadata.user_name,
            "duration": metadata.duration,
            "language": metadata.language or "",
        }
    )
    return template.format_map(values).strip()
