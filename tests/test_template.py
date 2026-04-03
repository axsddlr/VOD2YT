from datetime import datetime, timezone

from vod2yt.models import VodMetadata
from vod2yt.template import render_template


def test_render_template_leaves_unknown_tokens() -> None:
    metadata = VodMetadata(
        video_id="1",
        user_id="u1",
        user_login="streamer",
        user_name="Streamer",
        title="Test Stream",
        description="Hello",
        created_at=datetime(2026, 4, 1, tzinfo=timezone.utc),
        duration="1h2m",
        duration_seconds=3720,
        url="https://twitch.tv/videos/1",
    )

    assert render_template("{title} {missing}", metadata) == "Test Stream {missing}"
