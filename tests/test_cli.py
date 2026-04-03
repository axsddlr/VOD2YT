from pathlib import Path

import pytest

from vod2yt.cli import load_and_prepare_config


def test_load_and_prepare_config_requires_youtube_credentials_for_transfer(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "\n".join(
            [
                "twitch:",
                "  client_id: abc",
                "  client_secret: def",
                "youtube:",
                f"  credentials_file: {tmp_path / 'missing.json'}",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(FileNotFoundError):
        load_and_prepare_config(str(config_path), command="transfer")


def test_load_and_prepare_config_allows_inspect_without_youtube_credentials(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "\n".join(
            [
                "twitch:",
                "  client_id: abc",
                "  client_secret: def",
            ]
        ),
        encoding="utf-8",
    )

    config = load_and_prepare_config(str(config_path), command="twitch")

    assert config.twitch.client_id == "abc"
