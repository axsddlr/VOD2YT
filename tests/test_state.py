from pathlib import Path

from vod2yt.models import JobStatus, TransferJob
from vod2yt.state import StateStore


def test_state_store_round_trip(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.sqlite")
    created = store.upsert_job(TransferJob(vod_id="123", status=JobStatus.DOWNLOADING))
    loaded = store.get_job("123")

    assert loaded is not None
    assert loaded.vod_id == created.vod_id
    assert loaded.status == JobStatus.DOWNLOADING
