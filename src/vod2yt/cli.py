from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from vod2yt.config import AppConfig, load_config
from vod2yt.logging_utils import configure_logging
from vod2yt.models import JobStatus
from vod2yt.pipeline import TransferPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vod2yt", description="Archive Twitch VODs to YouTube")
    parser.add_argument("--config", help="Path to config YAML file")

    subparsers = parser.add_subparsers(dest="command", required=True)

    auth = subparsers.add_parser("auth", help="Authentication commands")
    auth_sub = auth.add_subparsers(dest="auth_command", required=True)
    auth_yt = auth_sub.add_parser("youtube", help="Authenticate YouTube OAuth")
    auth_yt.add_argument("--force", action="store_true")

    twitch = subparsers.add_parser("twitch", help="Twitch inspection commands")
    twitch_sub = twitch.add_subparsers(dest="twitch_command", required=True)
    inspect_cmd = twitch_sub.add_parser("inspect", help="Inspect a Twitch VOD")
    inspect_cmd.add_argument("--video-id", required=True)
    inspect_cmd.add_argument("--json", action="store_true", dest="json_output")

    list_cmd = twitch_sub.add_parser("list", help="List Twitch VODs for a channel")
    list_cmd.add_argument("--channel", required=True)
    list_cmd.add_argument("--limit", type=int, default=10)
    list_cmd.add_argument("--json", action="store_true", dest="json_output")

    transfer = subparsers.add_parser("transfer", help="Download and upload a VOD")
    transfer.add_argument("--video-id", required=True)
    transfer.add_argument("--dry-run", action="store_true")

    sync = subparsers.add_parser("sync", help="Transfer unseen VODs from a channel")
    sync.add_argument("--channel")
    sync.add_argument("--limit", type=int, default=10)
    sync.add_argument("--dry-run", action="store_true")

    daemon = subparsers.add_parser("daemon", help="Poll and sync Twitch VODs on an interval")
    daemon.add_argument("--channel")
    daemon.add_argument("--once", action="store_true")
    daemon.add_argument("--dry-run", action="store_true")

    jobs = subparsers.add_parser("jobs", help="Inspect persisted transfer jobs")
    jobs.add_argument(
        "--status",
        choices=[status.value for status in JobStatus],
        help="Filter jobs by status",
    )
    jobs.add_argument("--json", action="store_true", dest="json_output")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_and_prepare_config(args.config, command=args.command)
    pipeline = TransferPipeline(config)

    if args.command == "auth":
        pipeline.authenticate_youtube(force=args.force)
        print(f"YouTube token ready at {config.youtube.token_file}")
        return 0

    if args.command == "twitch" and args.twitch_command == "inspect":
        return _print_data(pipeline.inspect_vod(args.video_id), args.json_output)

    if args.command == "twitch" and args.twitch_command == "list":
        return _print_data(pipeline.list_vods(args.channel, limit=args.limit), args.json_output)

    if args.command == "transfer":
        job = pipeline.transfer(args.video_id, dry_run=args.dry_run)
        print(_format_job(job))
        return 0 if job.status in {JobStatus.DONE, JobStatus.PENDING} else 1

    if args.command == "sync":
        channel = args.channel or config.twitch.channel
        if not channel:
            parser.error("sync requires --channel or twitch.channel in config")
        jobs = pipeline.sync_channel(channel, limit=args.limit, dry_run=args.dry_run)
        for job in jobs:
            print(_format_job(job))
        return 0

    if args.command == "daemon":
        channel = args.channel or config.twitch.channel
        if not channel:
            parser.error("daemon requires --channel or twitch.channel in config")
        pipeline.run_daemon(channel, once=args.once, dry_run=args.dry_run)
        return 0

    if args.command == "jobs":
        status = JobStatus(args.status) if args.status else None
        return _print_data(pipeline.list_jobs(status=status), args.json_output)

    parser.error("Unknown command")
    return 2


def load_and_prepare_config(path: str | None, *, command: str) -> AppConfig:
    config = load_config(path)
    _validate_paths(config, command=command)
    config.pipeline.download_dir.mkdir(parents=True, exist_ok=True)
    config.pipeline.state_db.parent.mkdir(parents=True, exist_ok=True)
    config.youtube.token_file.parent.mkdir(parents=True, exist_ok=True)
    configure_logging(config.pipeline.log_level)
    return config


def _validate_paths(config: AppConfig, *, command: str) -> None:
    _ensure_parent(config.youtube.token_file)
    _ensure_parent(config.pipeline.state_db)
    needs_youtube_credentials = command in {"auth", "transfer", "sync", "daemon"}
    if needs_youtube_credentials and not config.youtube.credentials_file.exists():
        raise FileNotFoundError(
            f"YouTube OAuth client secrets file not found: {config.youtube.credentials_file}"
        )


def _ensure_parent(path: Path) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)


def _print_data(data: Any, as_json: bool) -> int:
    if as_json:
        print(json.dumps(_normalize(data), indent=2, sort_keys=True))
    else:
        if isinstance(data, list):
            for item in data:
                print(item)
        else:
            print(data)
    return 0


def _normalize(value: Any) -> Any:
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    if hasattr(value, "__dataclass_fields__"):
        normalized = asdict(value)
        for key, item in list(normalized.items()):
            if hasattr(item, "isoformat"):
                normalized[key] = item.isoformat()
        return normalized
    return value


def _format_job(job: Any) -> str:
    return (
        f"vod_id={job.vod_id} "
        f"status={job.status} "
        f"youtube_video_id={job.youtube_video_id or '-'} "
        f"local_path={job.local_path or '-'}"
    )
