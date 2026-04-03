# vod2yt

`vod2yt` is a Python CLI for downloading Twitch VODs and uploading them to YouTube with reusable metadata templates and persistent job state.

## Status

This repository now contains an MVP skeleton with Twitch lookup, `yt-dlp` downloads, YouTube OAuth + resumable upload, SQLite job state, and CLI commands for manual transfer, polling, and job inspection.

## Requirements

- Python 3.11+
- `ffmpeg` on `PATH`
- Twitch application credentials
- Google OAuth desktop credentials with YouTube Data API v3 enabled

## Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

If `python` is not on `PATH`, install Python 3.11+ first and rerun the commands above.

## Configuration

Copy `config.example.yaml` to `config.yaml` and fill in the values. Set the config path with `--config` or `VOD2YT_CONFIG`.

## CLI

```powershell
vod2yt auth youtube
vod2yt twitch inspect --video-id 123456789
vod2yt twitch list --channel your_channel --limit 10
vod2yt transfer --video-id 123456789
vod2yt sync --channel your_channel --limit 5
vod2yt daemon --channel your_channel
vod2yt jobs --status FAILED --json
```
