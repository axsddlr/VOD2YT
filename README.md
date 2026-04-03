# vod2yt

`vod2yt` is a Python CLI for downloading Twitch VODs and uploading them to YouTube with reusable metadata templates and persistent SQLite job state.

## What It Does

- Looks up Twitch VOD metadata through the Helix API
- Downloads VODs with `yt-dlp`
- Uploads videos to YouTube with resumable uploads
- Persists transfer state so repeated runs can inspect or resume work
- Supports manual transfers, channel syncs, polling, and job inspection

## Current Status

This project is at an MVP stage.

Implemented:

- `auth youtube`
- `twitch inspect`
- `twitch list`
- `transfer`
- `sync`
- `daemon`
- `jobs`

Verified locally:

- package install with Python 3.11
- test suite passes
- CLI help works
- `jobs --json` works against the example config

Not yet verified here:

- a real Twitch download
- a real YouTube upload
- unattended long-running daemon use

## Requirements

- Python 3.11+
- `ffmpeg` on `PATH`
- Twitch application credentials
- Google OAuth desktop credentials with YouTube Data API v3 enabled

## Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

If `python` is not on `PATH`, use your full interpreter path instead.

Example:

```powershell
& 'C:\Users\aincrad\AppData\Local\Programs\Python\Python311\python.exe' -m pip install -e .[dev]
```

## Configuration

Copy `config.example.yaml` to `config.yaml` and fill in your values.

```yaml
twitch:
  channel: "your_channel_name"
  client_id: "your_twitch_client_id"
  client_secret: "your_twitch_client_secret"
  poll_interval_minutes: 60
  min_duration_seconds: 1800

youtube:
  credentials_file: "client_secrets.json"
  token_file: ".secrets/youtube_token.json"
  privacy: "private"
  category_id: "20"
  title_template: "[VOD] {title} | {date}"
  description_template: |
    Originally streamed on Twitch: {url}
    Streamed at: {created_at}

    {description}
  tags:
    - "vod"
    - "archive"
  language: "en"
  upload_thumbnail: false

pipeline:
  download_dir: "data/downloads"
  state_db: "data/vod2yt.sqlite"
  chunk_size_mb: 8
  max_retries: 3
  delete_after_upload: false
  log_level: "INFO"
```

You can point the CLI at a config file with either:

- `--config path\to\config.yaml`
- `VOD2YT_CONFIG=path\to\config.yaml`

## Setup Checklist

1. Create a Twitch app and collect `client_id` and `client_secret`.
2. Enable YouTube Data API v3 in Google Cloud.
3. Create OAuth desktop credentials and save the file as `client_secrets.json` or update `youtube.credentials_file`.
4. Install `ffmpeg`.
5. Copy `config.example.yaml` to `config.yaml`.
6. Run YouTube auth once before the first transfer.

## CLI Usage

Authenticate YouTube:

```powershell
vod2yt auth youtube
```

Inspect one Twitch VOD:

```powershell
vod2yt twitch inspect --video-id 123456789 --json
```

List recent VODs for a channel:

```powershell
vod2yt twitch list --channel your_channel --limit 10 --json
```

Dry-run a transfer:

```powershell
vod2yt transfer --video-id 123456789 --dry-run
```

Transfer a single VOD:

```powershell
vod2yt transfer --video-id 123456789
```

Sync unseen VODs from a channel:

```powershell
vod2yt sync --channel your_channel --limit 5
```

Run one polling pass:

```powershell
vod2yt daemon --channel your_channel --once
```

Inspect persisted jobs:

```powershell
vod2yt jobs --json
vod2yt jobs --status FAILED --json
```

## Template Variables

These placeholders are currently supported in title and description templates:

- `{id}`
- `{title}`
- `{description}`
- `{date}`
- `{created_at}`
- `{url}`
- `{channel}`
- `{channel_name}`
- `{duration}`
- `{language}`

Unknown placeholders are left unchanged.

## Development

Run tests:

```powershell
pytest -q
```

Or with an explicit interpreter:

```powershell
& 'C:\Users\aincrad\AppData\Local\Programs\Python\Python311\python.exe' -m pytest -q
```

Run the CLI without installing the script entrypoint:

```powershell
python -m vod2yt --help
```

## Notes and Limitations

- This tool is intended for archiving your own Twitch broadcasts.
- Public or unlisted YouTube uploads may require a verified OAuth app or a test-user setup in Google Cloud.
- Large VODs need significant local disk space.
- The upload path is resumable, but real-world recovery behavior still needs validation with interrupted uploads.
- The current implementation is serialized and processes one transfer at a time.
