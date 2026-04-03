from __future__ import annotations

import logging
import time

from vod2yt.config import AppConfig
from vod2yt.models import JobStatus, TransferJob, VodMetadata
from vod2yt.state import StateStore
from vod2yt.template import render_template
from vod2yt.twitch import TwitchClient
from vod2yt.youtube import YouTubeAuthManager, YouTubeUploader

LOGGER = logging.getLogger(__name__)


class TransferPipeline:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.state = StateStore(config.pipeline.state_db)
        self.twitch = TwitchClient(config.twitch.client_id, config.twitch.client_secret)
        self.auth = YouTubeAuthManager(config.youtube)

    def authenticate_youtube(self, *, force: bool = False) -> None:
        self.auth.authenticate(force=force)

    def inspect_vod(self, video_id: str) -> VodMetadata:
        return self.twitch.get_vod(video_id)

    def list_vods(self, channel: str, *, limit: int = 20) -> list[VodMetadata]:
        vods = self.twitch.list_vods(channel, limit=limit)
        minimum = self.config.twitch.min_duration_seconds
        return [vod for vod in vods if vod.duration_seconds >= minimum]

    def transfer(self, video_id: str, *, dry_run: bool = False) -> TransferJob:
        metadata = self.inspect_vod(video_id)
        job = self.state.get_job(video_id) or TransferJob(vod_id=video_id)
        job.title = render_template(self.config.youtube.title_template, metadata)
        job.description = render_template(self.config.youtube.description_template, metadata)
        job = self.state.upsert_job(job)

        if dry_run:
            return job

        try:
            job.status = JobStatus.DOWNLOADING
            self.state.upsert_job(job)
            if job.local_file and job.local_file.exists():
                local_path = job.local_file
            else:
                local_path = self.twitch.download_vod(metadata, self.config.pipeline.download_dir)
            job.local_path = str(local_path)
            job.status = JobStatus.DOWNLOAD_COMPLETE
            self.state.upsert_job(job)

            uploader = YouTubeUploader(
                self.config.youtube,
                chunk_size_mb=self.config.pipeline.chunk_size_mb,
                creds=self.auth.authenticate(),
            )
            job.status = JobStatus.UPLOADING
            self.state.upsert_job(job)
            result = uploader.upload_video(
                file_path=local_path,
                title=job.title or metadata.title,
                description=job.description or metadata.description,
                tags=self.config.youtube.tags,
                upload_uri=job.upload_uri,
                privacy=self.config.youtube.privacy,
                language=metadata.language or self.config.youtube.language,
                progress_callback=lambda uri: self._persist_upload_uri(job, uri),
            )
            job.youtube_video_id = result.youtube_video_id
            job.upload_uri = result.upload_uri
            job.status = JobStatus.UPLOAD_COMPLETE
            self.state.upsert_job(job)

            if self.config.pipeline.delete_after_upload and local_path.exists():
                local_path.unlink()
                job.local_path = None

            job.status = JobStatus.DONE
            job.last_error = None
            self.state.upsert_job(job)
            return job
        except Exception as exc:
            LOGGER.exception("Transfer failed for VOD %s", video_id)
            job.last_error = str(exc)
            job.retry_count += 1
            job.status = JobStatus.FAILED
            return self.state.upsert_job(job)

    def sync_channel(self, channel: str, *, limit: int = 20, dry_run: bool = False) -> list[TransferJob]:
        results: list[TransferJob] = []
        for vod in self.list_vods(channel, limit=limit):
            existing = self.state.get_job(vod.video_id)
            if existing and existing.status == JobStatus.DONE:
                continue
            results.append(self.transfer(vod.video_id, dry_run=dry_run))
        return results

    def list_jobs(self, *, status: JobStatus | None = None) -> list[TransferJob]:
        statuses = [status] if status else None
        return self.state.list_jobs(statuses=statuses)

    def run_daemon(self, channel: str, *, once: bool = False, dry_run: bool = False) -> None:
        interval = max(1, self.config.twitch.poll_interval_minutes) * 60
        while True:
            LOGGER.info("Polling Twitch channel %s", channel)
            self.sync_channel(channel, dry_run=dry_run)
            if once:
                return
            time.sleep(interval)

    def _persist_upload_uri(self, job: TransferJob, upload_uri: str | None) -> None:
        if not upload_uri or job.upload_uri == upload_uri:
            return
        job.upload_uri = upload_uri
        self.state.upsert_job(job)
