from pathlib import Path

from vod2yt.twitch import TwitchClient


def test_resolve_downloaded_file_prefers_existing_requested_download(tmp_path: Path) -> None:
    file_path = tmp_path / "video.mp4"
    file_path.write_text("x", encoding="utf-8")
    info = {"requested_downloads": [{"filepath": str(file_path)}]}

    resolved = TwitchClient._resolve_downloaded_file(info, str(tmp_path / "ignored.webm"), tmp_path)

    assert resolved == file_path


def test_resolve_downloaded_file_falls_back_to_matching_stem(tmp_path: Path) -> None:
    file_path = tmp_path / "stream-123.mkv"
    file_path.write_text("x", encoding="utf-8")

    resolved = TwitchClient._resolve_downloaded_file({}, str(tmp_path / "stream-123.webm"), tmp_path)

    assert resolved == file_path
