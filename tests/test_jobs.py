"""Job store, boot repair, sweep and mock timeline tests."""

import asyncio
import io
import json
import logging
import uuid
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from conftest import FakeClock, make_client, make_runtime
from helpers import json_body, upload
from PIL import Image

import upai_provider.encoder as encoder
import upai_provider.jobs as jobs_module
import upai_provider.jobs_file as jobs_file_module
import upai_provider.jobs_output as jobs_output
import upai_provider.runtime as runtime_module
from upai_provider.config import Config
from upai_provider.job_service import create_job
from upai_provider.jobs import JobStore
from upai_provider.jobs_sweep import SweepResult
from upai_provider.mock import MockTimings, mock_state
from upai_provider.protocol import (
    Job,
    JobProgress,
    JobStatus,
    ProtocolError,
    build_outputs,
    format_run_id,
    job_to_wire,
    parse_job,
)

CREATED = "2026-01-01T00:00:00Z"


def _uuid(index: int) -> str:
    return str(uuid.UUID(int=index, version=4))


def _job(
    job_id: str,
    *,
    status: JobStatus = "pending",
    created_at: str = CREATED,
    expires_at: int | None = None,
    urls: tuple[str, ...] | None = None,
    queue_position: int | None = None,
    bound: tuple[int, int] | None = None,
) -> Job:
    return Job(
        id=job_id,
        kind="video",
        model="wan22-t2v",
        status=status,
        progress=JobProgress(0, None, 0, 0, queue_position),
        seed=1,
        urls=urls,
        error=None,
        usage_cost=0.0,
        created_at=created_at,
        started_at=None,
        finished_at=None,
        expires_at=expires_at,
        bound_width=bound[0] if bound is not None else None,
        bound_height=bound[1] if bound is not None else None,
    )


def _store(tmp_path: Path, clock: FakeClock, *, max_jobs: int | None = None) -> JobStore:
    if max_jobs is None:
        return JobStore(tmp_path / "jobs.json", clock=clock, ttl_seconds=3600)

    return JobStore(
        tmp_path / "jobs.json",
        clock=clock,
        ttl_seconds=3600,
        max_jobs=max_jobs,
    )


def _write_video(path: Path, rate: float) -> None:
    frames = np.zeros((4, 64, 64, 3), dtype=np.float32)
    encoder.encode_mp4(path, frames, rate, None, 18)


async def test_register_output_from_thread_merges_files(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())

    await asyncio.to_thread(jobs_output.register_output, job.id, ("a.mp4",))
    await asyncio.to_thread(jobs_output.register_output, job.id, ("a.mp4", "b.mp4"))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == ("a.mp4", "b.mp4")
    assert stored.output_roles == ("primary", "primary")


async def test_register_output_orders_run_then_batch(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())

    for run, names in (
        (2, ("2-0.mp4", "2-1.mp4")),
        (0, ("0-0.mp4", "0-1.mp4")),
        (1, ("1-0.mp4",)),
    ):
        await asyncio.to_thread(jobs_output.register_output, format_run_id(job.id, run), names)

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == ("0-0.mp4", "0-1.mp4", "1-0.mp4", "2-0.mp4", "2-1.mp4")

    await store.finalize(job.id, "completed")
    await asyncio.to_thread(jobs_output.register_output, format_run_id(job.id, 3), ("3-0.mp4",))

    final = await store.get(job.id)
    assert final is not None
    assert final.files == stored.files


async def test_register_output_ignores_final_jobs(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    await store.finalize(job.id, "completed")

    await asyncio.to_thread(jobs_output.register_output, job.id, ("a.mp4",))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == ()


async def test_register_output_resizes_bound_result(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1), bound=(4, 3)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "result.png"
    Image.new("RGB", (8, 6)).save(path)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    with Image.open(path) as image:
        assert image.size == (4, 3)


async def test_register_output_keeps_other_results_untouched(
    tmp_path: Path, clock: FakeClock
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "result.png"
    Image.new("RGB", (8, 6)).save(path)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    with Image.open(path) as image:
        assert image.size == (8, 6)


async def test_register_output_keeps_unreadable_file_registered(
    tmp_path: Path, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1), bound=(4, 3)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "broken.png"
    path.write_bytes(b"not an image")

    with caplog.at_level(logging.WARNING):
        await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))
    await store.finalize(job.id, "completed")

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.status == "completed"
    assert stored.files == (str(path),)
    assert job.id in caplog.text


async def test_register_output_resize_leaves_no_temp_file(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1), bound=(4, 3)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    folder = tmp_path / "out"
    folder.mkdir()
    path = folder / "result.png"
    Image.new("RGB", (8, 6)).save(path)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    assert [item.name for item in folder.iterdir()] == ["result.png"]


async def test_register_output_skips_wav_primary(
    tmp_path: Path, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1), bound=(4, 3)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "voice.wav"
    path.write_bytes(b"RIFF0000WAVEfmt ")

    with caplog.at_level(logging.WARNING):
        await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == (str(path),)
    assert path.read_bytes() == b"RIFF0000WAVEfmt "
    assert job.id in caplog.text


async def test_append_output_merges_roles_without_losing_files(
    tmp_path: Path, clock: FakeClock
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))

    first = await store.append_output(job.id, ("result.png",), role="primary")
    second = await store.append_output(job.id, ("mask.png",), role="mask")

    assert first is not None
    assert first.files == ("result.png",)
    assert second is not None
    assert set(second.files) == {"result.png", "mask.png"}
    roles = dict(zip(second.files, second.output_roles, strict=True))
    assert roles == {"result.png": "primary", "mask.png": "mask"}


async def test_append_output_ignores_final_job(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    await store.finalize(job.id, "completed")

    after = await store.append_output(job.id, ("late.png",), role="primary")

    assert after is not None
    assert after.files == ()
    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == ()


async def test_append_output_defaults_missing_role_to_primary(
    tmp_path: Path, clock: FakeClock
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(replace(_job(_uuid(1)), files=("a.png",), output_roles=()))

    merged = await store.append_output(job.id, ("b.png",), role="mask")

    assert merged is not None
    assert merged.files == ("a.png", "b.png")
    assert merged.output_roles == ("primary", "mask")


async def test_register_output_resizes_mask_companion(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1), bound=(4, 3)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    primary = tmp_path / "result.png"
    mask = tmp_path / "mask.png"
    Image.new("RGB", (8, 6)).save(primary)
    Image.new("L", (8, 6)).save(mask)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(primary),))
    await asyncio.to_thread(jobs_output.register_output, job.id, (str(mask),), role="mask")

    with Image.open(primary) as image:
        assert image.size == (4, 3)
    with Image.open(mask) as image:
        assert image.size == (4, 3)


async def test_registered_video_rate_reaches_the_wire(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "clip.mp4"
    await asyncio.to_thread(_write_video, path, 24.0)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.output_fps == (24.0,)
    urls = ("http://example.test/0.mp4",)
    completed = replace(
        stored,
        urls=urls,
        outputs=build_outputs(
            urls,
            kind="video",
            files=stored.files,
            roles=stored.output_roles,
            fps=stored.output_fps,
        ),
    )
    outputs = cast(list[dict[str, object]], job_to_wire(completed)["outputs"])
    assert outputs[0]["fps"] == 24.0


def test_image_output_wire_has_no_fps() -> None:
    urls = ("http://example.test/0.png",)
    outputs = build_outputs(urls, kind="image", files=("0.png",))
    job = replace(_job(_uuid(1), status="completed", urls=urls), outputs=outputs)

    wire_outputs = cast(list[dict[str, object]], job_to_wire(job)["outputs"])

    assert "fps" not in wire_outputs[0]


async def test_video_fps_stays_aligned_after_mask_append(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    video = tmp_path / "0.mp4"
    mask = tmp_path / "0-mask.png"
    await asyncio.to_thread(_write_video, video, 24.0)
    Image.new("L", (8, 6)).save(mask)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(video),))
    await asyncio.to_thread(jobs_output.register_output, job.id, (str(mask),), role="mask")

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.files == (str(video), str(mask))
    assert stored.output_fps == (24.0, None)


async def test_probe_failure_leaves_fps_absent_without_failing_job(
    tmp_path: Path, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "broken.mp4"
    path.write_bytes(b"not a video")

    with caplog.at_level(logging.DEBUG, logger=jobs_output.__name__):
        await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.status == "pending"
    assert stored.files == (str(path),)
    assert stored.output_fps == (None,)
    assert job.id in caplog.text


async def test_video_stream_without_rate_leaves_fps_absent(
    tmp_path: Path, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Stream:
        average_rate = None

    class _Streams:
        video = [_Stream()]

    class _Container:
        streams = _Streams()

        def __enter__(self) -> "_Container":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    path = tmp_path / "0.mp4"
    path.write_bytes(b"")
    monkeypatch.setattr(jobs_output.av, "open", lambda *args, **kwargs: _Container())

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(path),))

    stored = await store.get(job.id)
    assert stored is not None
    assert stored.output_fps == (None,)


async def test_register_output_times_out_safely(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = _store(tmp_path, clock)
    job = await store.create(_job(_uuid(1)))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    monkeypatch.setattr(jobs_output, "REGISTER_OUTPUT_TIMEOUT", 0.01)

    with caplog.at_level(logging.WARNING):
        jobs_output.register_output(job.id, ("a.mp4",))

    assert "register_output failed" in caplog.text
    await asyncio.sleep(0)


async def test_sweep_expires_with_fake_clock(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 10)
    await store.create(job)

    clock.advance(11)
    result = await store.sweep()

    assert result.expired == (job.id,)
    assert result.removed == ()
    stored = await store.get(job.id)
    assert stored is not None
    assert stored.status == "expired"


async def test_boot_repair(tmp_path: Path, clock: FakeClock) -> None:
    pending = _job(_uuid(1))
    done = _job(_uuid(2), status="completed", expires_at=int(clock.now) - 1)
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps({"jobs": [asdict(pending), asdict(done)]}), encoding="utf-8")

    store = _store(tmp_path, clock)
    await store.load()

    repaired = await store.get(pending.id)
    assert repaired is not None
    assert repaired.status == "failed"
    assert repaired.error == "ComfyUI restarted"

    expired = await store.get(done.id)
    assert expired is not None
    assert expired.status == "expired"


async def test_old_job_file_without_outputs_loads(tmp_path: Path, clock: FakeClock) -> None:
    job = _job(
        _uuid(1),
        status="completed",
        urls=("http://example.test/0.mp4", "http://example.test/1.mp4"),
        expires_at=int(clock.now) + 3600,
    )
    record = asdict(job)
    record.pop("outputs")
    record.pop("output_roles")
    record.pop("output_fps")
    record["files"] = ["0.mp4", "1.mp4"]
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps({"jobs": [record]}), encoding="utf-8")

    store = _store(tmp_path, clock)
    await store.load()

    loaded = await store.get(job.id)
    assert loaded is not None
    assert loaded.output_fps == ()
    assert [(output.index, output.role) for output in loaded.outputs] == [
        (0, "primary"),
        (1, "primary"),
    ]
    outputs = cast(list[dict[str, object]], job_to_wire(loaded)["outputs"])
    assert [output["index"] for output in outputs] == [0, 1]


def test_output_media_type_follows_the_file_suffix() -> None:
    record = asdict(_job(_uuid(1), status="completed", urls=("http://example.test/1.wav",)))
    record.pop("outputs")
    record["files"] = ["1.wav"]

    wav = parse_job(record)
    assert [(output.media_type, output.role) for output in wav.outputs] == [
        ("audio/wav", "primary")
    ]

    record["urls"] = ["http://example.test/1.png"]
    record["files"] = ["1.png"]

    png = parse_job(record)
    assert [(output.media_type, output.role) for output in png.outputs] == [
        ("image/png", "primary")
    ]


async def test_old_job_file_without_bound_size_skips_resize(
    tmp_path: Path, clock: FakeClock
) -> None:
    job = _job(
        _uuid(1),
        status="completed",
        expires_at=int(clock.now) + 3600,
    )
    record = asdict(job)
    record.pop("bound_width")
    record.pop("bound_height")
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps({"jobs": [record]}), encoding="utf-8")

    store = _store(tmp_path, clock)
    await store.load()

    loaded = await store.get(job.id)
    assert loaded is not None
    assert loaded.bound_width is None
    assert loaded.bound_height is None

    await store.create(replace(loaded, status="pending"))
    jobs_output.configure_output(store, asyncio.get_running_loop())
    result = tmp_path / "result.png"
    Image.new("RGB", (8, 6)).save(result)

    await asyncio.to_thread(jobs_output.register_output, job.id, (str(result),))

    with Image.open(result) as image:
        assert image.size == (8, 6)


async def test_invalid_jobs_file_is_ignored(tmp_path: Path, clock: FakeClock) -> None:
    path = tmp_path / "jobs.json"
    path.write_text("{not json", encoding="utf-8")

    store = _store(tmp_path, clock)
    await store.load()

    assert await store.list() == ()
    corrupt = list(tmp_path.glob("jobs.json.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_text(encoding="utf-8") == "{not json"
    assert json.loads(path.read_text(encoding="utf-8")) == {"jobs": []}


async def test_bad_record_keeps_valid_jobs(
    tmp_path: Path,
    clock: FakeClock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "jobs.json"
    first = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 3600)
    second = _job(_uuid(2), status="completed", expires_at=int(clock.now) + 3600)
    bad = asdict(_job(_uuid(3)))
    bad["status"] = "bogus"
    original = json.dumps({"jobs": [asdict(first), bad, asdict(second)]})
    path.write_text(original, encoding="utf-8")

    store = _store(tmp_path, clock)
    with caplog.at_level(logging.WARNING):
        await store.load()

    remaining = await store.list()
    assert {job.id for job in remaining} == {first.id, second.id}
    corrupt = list(tmp_path.glob("jobs.json.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_text(encoding="utf-8") == original
    assert "skipped 1 invalid job records" in caplog.text


async def test_non_utf8_jobs_file_is_quarantined(tmp_path: Path, clock: FakeClock) -> None:
    path = tmp_path / "jobs.json"
    path.write_bytes(b"\xff\xfe")

    store = _store(tmp_path, clock)
    await store.load()

    assert await store.list() == ()
    corrupt = list(tmp_path.glob("jobs.json.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_bytes() == b"\xff\xfe"
    assert json.loads(path.read_text(encoding="utf-8")) == {"jobs": []}


async def test_non_object_jobs_file_is_quarantined(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    path = tmp_path / "jobs.json"
    path.write_text("[]", encoding="utf-8")

    store = _store(tmp_path, clock)
    await store.load()

    assert await store.list() == ()
    corrupt = list(tmp_path.glob("jobs.json.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_text(encoding="utf-8") == "[]"
    assert json.loads(path.read_text(encoding="utf-8")) == {"jobs": []}


async def test_unreadable_jobs_path_is_left_untouched(tmp_path: Path, clock: FakeClock) -> None:
    path = tmp_path / "jobs.json"
    path.mkdir()

    store = _store(tmp_path, clock)
    await store.load()

    assert await store.list() == ()
    assert path.is_dir()


async def test_sweep_trims_to_max_jobs(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock, max_jobs=3)
    ids = []
    for index in range(1, 6):
        job = _job(
            _uuid(index),
            status="completed",
            created_at=f"2026-01-01T00:00:0{index}Z",
            expires_at=int(clock.now) + 3600,
        )
        await store.create(job)
        ids.append(job.id)

    result = await store.sweep()

    assert result.expired == ()
    assert set(result.removed) == set(ids[:2])
    remaining = await store.list()
    assert len(remaining) == 3
    assert {job.id for job in remaining} == set(ids[2:])


async def test_update_cannot_revive_cancelled_job(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = _job(_uuid(1))
    await store.create(job)
    assert await store.get(job.id) is not None

    cancelled = await store.cancel(job.id)
    assert cancelled is not None
    finished_at = cancelled.finished_at

    updated = await store.update(
        job.id,
        status="in_progress",
        progress=JobProgress(50, "MockSampler", 50, 100, None),
    )
    stored = await store.get(job.id)

    assert updated is not None
    assert updated.status == "cancelled"
    assert updated.finished_at == finished_at
    assert stored == cancelled


async def test_progress_only_update_stays_in_memory(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path, clock)
    saves = 0
    original = store._persist

    async def counting_persist(version: int, jobs: tuple[Job, ...]) -> None:
        nonlocal saves
        saves += 1
        await original(version, jobs)

    monkeypatch.setattr(store, "_persist", counting_persist)
    job = _job(_uuid(1))
    await store.create(job)
    assert saves == 1

    await store.update(job.id, progress=JobProgress(10, "MockSampler", 10, 100, None))
    assert saves == 1

    await store.update(job.id, status="in_progress")
    assert saves == 2


async def test_final_job_rejects_every_write(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = _job(_uuid(1))
    await store.create(job)

    done = await store.finalize(job.id, "completed", urls=("http://example.test/out",))
    assert done is not None

    updated = await store.update(
        job.id,
        urls=("http://example.test/other",),
        progress=JobProgress(50, "MockSampler", 50, 100, None),
        status="expired",
    )

    assert updated == done
    assert await store.get(job.id) == done


async def test_sweep_saves_only_on_change(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saves = 0
    original = jobs_module.save_jobs

    async def counting_save(path: Path, jobs: object) -> None:
        nonlocal saves
        saves += 1
        await original(path, jobs)  # type: ignore[arg-type]

    monkeypatch.setattr(jobs_module, "save_jobs", counting_save)
    store = _store(tmp_path, clock)
    await store.create(_job(_uuid(1), status="pending"))

    saves = 0
    await store.sweep()
    assert saves == 0

    expiring = _job(
        _uuid(2),
        status="completed",
        expires_at=int(clock.now) - 1,
    )
    await store.create(expiring)
    saves = 0
    await store.sweep()
    assert saves == 1


async def test_sweep_trim_uses_insertion_sequence(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock, max_jobs=2)
    ids = []
    for index in (4, 3, 2, 1):
        job = _job(
            _uuid(index),
            status="completed",
            created_at=CREATED,
            expires_at=int(clock.now) + 3600,
        )
        await store.create(job)
        ids.append(job.id)

    await store.sweep()

    remaining = await store.list()
    assert {job.id for job in remaining} == set(ids[-2:])


async def test_max_pending_is_capped_by_max_jobs(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def no_save(path: Path, jobs: object) -> None:
        return None

    monkeypatch.setattr(jobs_module, "save_jobs", no_save)
    store = _store(tmp_path, clock, max_jobs=500)
    for index in range(1, 501):
        accepted = await store.create_pending(_job(_uuid(index)), max_pending=600)
        assert accepted is not None

    rejected = await store.create_pending(_job(_uuid(501)), max_pending=600)
    assert rejected is None


async def test_sweep_keeps_non_final_jobs(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock, max_jobs=1)
    running = _job(_uuid(1), status="in_progress")
    done = _job(_uuid(2), status="completed", expires_at=int(clock.now) + 3600)
    await store.create(running)
    await store.create(done)

    await store.sweep()

    remaining = await store.list()
    assert [job.id for job in remaining] == [running.id]


async def test_runtime_keeps_requests_in_memory(tmp_path: Path, clock: FakeClock) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    body = {"model": "wan22-t2v", "prompt": "in-memory"}

    assert runtime.request_for("missing") is None
    runtime.remember_request(_uuid(1), body)
    assert runtime.request_for(_uuid(1)) == body

    runtime.forget_request(_uuid(1))
    assert runtime.request_for(_uuid(1)) is None


@pytest.mark.parametrize("status", ["completed", "failed"])
async def test_request_forgotten_when_job_final(
    tmp_path: Path,
    clock: FakeClock,
    status: JobStatus,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    job = await runtime.store.create(_job(_uuid(1)))
    runtime.remember_request(job.id, {"prompt": "kept"})

    await runtime.store.finalize(job.id, status)

    assert runtime.request_for(job.id) is None


async def test_request_forgotten_when_job_cancelled(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    job = await runtime.store.create(_job(_uuid(1)))
    runtime.remember_request(job.id, {"prompt": "kept"})

    await runtime.store.cancel(job.id)

    assert runtime.request_for(job.id) is None


async def test_request_forgotten_when_job_expired(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    job = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 10)
    await runtime.store.create(job)
    runtime.remember_request(job.id, {"prompt": "kept"})

    clock.advance(11)
    await runtime.sweep_once()

    assert runtime.request_for(job.id) is None


async def test_request_forgotten_when_job_trimmed(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.store = _store(tmp_path, clock, max_jobs=1)
    runtime.store.on_final = runtime.forget_request
    old = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 3600)
    new = _job(_uuid(2), status="completed", expires_at=int(clock.now) + 3600)
    await runtime.store.create(old)
    await runtime.store.create(new)
    runtime.remember_request(old.id, {"prompt": "old"})
    runtime.remember_request(new.id, {"prompt": "new"})

    await runtime.sweep_once()

    assert runtime.request_for(old.id) is None
    assert runtime.request_for(new.id) == {"prompt": "new"}


async def test_sweep_once_removes_expired_job_files(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.input_root = tmp_path / "input"
    runtime.result_root = tmp_path / "temp"
    job = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 10)
    await runtime.store.create(job)

    shared = runtime.input_root / "uploads" / "keep.png"
    shared.parent.mkdir(parents=True)
    shared.write_bytes(b"keep")
    for root in (runtime.input_root, runtime.result_root):
        folder = root / job.id
        folder.mkdir(parents=True)
        (folder / "0.bin").write_bytes(b"x")

    clock.advance(11)
    await runtime.sweep_once()

    assert not (runtime.input_root / job.id).exists()
    assert not (runtime.result_root / job.id).exists()
    assert shared.read_bytes() == b"keep"


async def test_sweep_once_removes_trimmed_job_files(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.store = _store(tmp_path, clock, max_jobs=1)
    runtime.store.on_final = runtime.forget_request
    runtime.input_root = tmp_path / "input"
    runtime.result_root = tmp_path / "temp"
    old = _job(_uuid(1), status="completed", expires_at=int(clock.now) + 3600)
    new = _job(_uuid(2), status="completed", expires_at=int(clock.now) + 3600)
    for job in (old, new):
        await runtime.store.create(job)
        (runtime.input_root / job.id).mkdir(parents=True)
        (runtime.result_root / job.id).mkdir(parents=True)

    await runtime.sweep_once()

    assert not (runtime.input_root / old.id).exists()
    assert not (runtime.result_root / old.id).exists()
    assert (runtime.input_root / new.id).exists()
    assert (runtime.result_root / new.id).exists()


async def test_large_data_url_stays_out_of_jobs_file(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.timings = MockTimings(
        complete_sec=99.0,
        fail_sec=99.0,
        slow_sec=99.0,
        pending_sec=99.0,
        tick_sec=1.0,
    )
    data_url = "data:image/png;base64," + "A" * (5 * 1024 * 1024)
    body = {
        "model": "sdxl-image",
        "prompt": "big",
        "input_references": [{"kind": "image", "slot": 1, "url": data_url}],
    }

    try:
        job = await create_job(
            runtime,
            kind="image",
            model="sdxl-image",
            prompt="big",
            seed=1,
            count=1,
            base_url="http://127.0.0.1:8188",
            request=body,
        )
        assert runtime.request_for(job.id) == body

        path = tmp_path / "jobs.json"
        size = path.stat().st_size
        assert size < 100 * 1024, f"jobs.json grew to {size} bytes"
        assert "base64" not in path.read_text(encoding="utf-8")
    finally:
        for task in list(runtime.tasks):
            task.cancel()
        await asyncio.gather(*runtime.tasks, return_exceptions=True)


async def test_request_is_stored_before_create_pending(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.is_mock = False
    seen: list[object] = []
    original = runtime.store.create_pending

    async def create_pending(job: Job, max_pending: int) -> Job | None:
        seen.append(runtime.request_for(job.id))
        return await original(job, max_pending)

    monkeypatch.setattr(runtime.store, "create_pending", create_pending)
    body = {"model": "sdxl-image", "prompt": "stored first"}

    job = await create_job(
        runtime,
        kind="image",
        model="sdxl-image",
        prompt="stored first",
        seed=1,
        count=1,
        base_url="http://127.0.0.1:8188",
        request=body,
    )

    assert seen == [body]
    assert runtime.request_for(job.id) == body


async def test_queue_full_leaves_no_request(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock, config=Config(max_pending=1))
    runtime.is_mock = False
    first = await create_job(
        runtime,
        kind="image",
        model="sdxl-image",
        prompt="one",
        seed=1,
        count=1,
        base_url="http://127.0.0.1:8188",
        request={"model": "sdxl-image", "prompt": "one"},
    )
    attempted: list[str] = []
    original = runtime.store.create_pending

    async def create_pending(job: Job, max_pending: int) -> Job | None:
        attempted.append(job.id)
        return await original(job, max_pending)

    monkeypatch.setattr(runtime.store, "create_pending", create_pending)
    with pytest.raises(ProtocolError) as raised:
        await create_job(
            runtime,
            kind="image",
            model="sdxl-image",
            prompt="two",
            seed=1,
            count=1,
            base_url="http://127.0.0.1:8188",
            request={"model": "sdxl-image", "prompt": "two"},
        )

    assert raised.value.code == "queue_full"
    assert attempted
    assert runtime.request_for(attempted[0]) is None
    assert runtime.request_for(first.id) is not None


async def test_sequence_survives_reload(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    await store.create(_job(_uuid(1), status="completed", expires_at=int(clock.now) + 3600))
    await store.create(_job(_uuid(2), status="completed", expires_at=int(clock.now) + 3600))

    reloaded = _store(tmp_path, clock)
    await reloaded.load()
    created = await reloaded.create(
        _job(_uuid(3), status="completed", expires_at=int(clock.now) + 3600)
    )

    assert created.sequence == 3


async def test_driver_error_finalizes_failed(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    job = _job(_uuid(1))
    await runtime.store.create(job)

    def boom(*_: object) -> None:
        raise RuntimeError("driver exploded")

    monkeypatch.setattr(runtime_module, "mock_state", boom)
    with caplog.at_level(logging.ERROR):
        await runtime._run_mock_job(job, "plain", clock(), 1)

    stored = await runtime.store.get(job.id)
    assert stored is not None
    assert stored.status == "failed"
    assert stored.error == "driver exploded"
    assert job.id in caplog.text


async def test_sweep_loop_survives_exception(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    calls = 0
    done = asyncio.Event()

    async def flaky_sweep() -> SweepResult:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("sweep exploded")
        if calls >= 2:
            done.set()
        return SweepResult()

    monkeypatch.setattr(runtime.store, "sweep", flaky_sweep)
    monkeypatch.setattr(runtime_module, "SWEEP_INTERVAL_SEC", 0.0)
    task = asyncio.create_task(runtime.sweep_loop())
    await asyncio.wait_for(done.wait(), 1.0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)

    assert calls >= 2


async def test_mock_pending_keeps_queue_position(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.timings = MockTimings(
        complete_sec=20.0,
        fail_sec=20.0,
        slow_sec=20.0,
        pending_sec=10.0,
        tick_sec=0.01,
    )
    job = _job(_uuid(1), queue_position=2)
    await runtime.store.create(job)

    task = asyncio.create_task(runtime._run_mock_job(job, "plain", clock(), 1))
    await asyncio.sleep(0.03)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)

    stored = await runtime.store.get(job.id)
    assert stored is not None
    assert stored.status == "pending"
    assert stored.progress is not None
    assert stored.progress.queue_position == 2


async def test_get_does_not_wait_for_disk_write(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow_save(path: Path, jobs: object) -> None:
        started.set()
        await release.wait()

    monkeypatch.setattr(jobs_module, "save_jobs", slow_save)
    store = _store(tmp_path, clock)
    job = _job(_uuid(1))

    creating = asyncio.create_task(store.create(job))
    await asyncio.wait_for(started.wait(), 1.0)

    fetched = await asyncio.wait_for(store.get(job.id), 0.2)
    assert fetched is not None
    assert fetched.id == job.id
    assert fetched.sequence == 1

    release.set()
    created = await asyncio.wait_for(creating, 1.0)
    assert created.id == job.id
    assert created.sequence == 1


async def test_stale_snapshot_does_not_overwrite_newer(
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    writes: list[tuple[str, ...]] = []
    first_started = asyncio.Event()
    release_first = asyncio.Event()

    async def ordered_save(path: Path, jobs: object) -> None:
        snapshot = tuple(job.id for job in jobs)  # type: ignore[union-attr]
        writes.append(snapshot)
        if len(writes) == 1:
            first_started.set()
            await release_first.wait()

    monkeypatch.setattr(jobs_module, "save_jobs", ordered_save)
    store = _store(tmp_path, clock)
    first = _job(_uuid(1))
    second = _job(_uuid(2))

    task = asyncio.create_task(store.create(first))
    await asyncio.wait_for(first_started.wait(), 1.0)
    second_task = asyncio.create_task(store.create(second))
    await asyncio.sleep(0.01)
    release_first.set()
    await task
    await second_task

    assert writes[-1] == (first.id, second.id)


async def test_cancel_pending_is_idempotent(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = _job(_uuid(1))
    await store.create(job)

    cancelled = await store.cancel(job.id)
    assert cancelled is not None
    assert cancelled.status == "cancelled"
    assert cancelled.finished_at is not None
    assert cancelled.expires_at is not None

    again = await store.cancel(job.id)
    assert again == cancelled


async def test_remove_deletes_record_and_notifies(tmp_path: Path, clock: FakeClock) -> None:
    store = _store(tmp_path, clock)
    job = _job(_uuid(1))
    await store.create(job)
    notified: list[str] = []
    store.on_final = notified.append

    removed = await store.remove(job.id)
    assert removed is not None
    assert removed.id == job.id
    assert await store.get(job.id) is None
    assert notified == [job.id]
    assert await store.remove(job.id) is None
    assert await store.remove("not-an-id") is None

    reloaded = _store(tmp_path, clock)
    await reloaded.load()
    assert await reloaded.get(job.id) is None


def test_mock_timeline_defaults() -> None:
    timings = MockTimings()

    assert mock_state(0.0, "plain", timings).status == "pending"
    assert mock_state(1.0, "plain", timings).status == "in_progress"
    assert mock_state(6.1, "plain", timings).status == "completed"
    assert mock_state(timings.complete_sec + 0.1, "plain", timings).status == "completed"

    failed = mock_state(3.1, "[fail]", timings)
    assert failed.status == "failed"
    assert failed.error == "MockSampler: simulated failure"

    assert mock_state(10.0, "[slow]", timings).status == "in_progress"
    assert mock_state(60.1, "[slow]", timings).status == "completed"


def test_mock_percent_rises() -> None:
    timings = MockTimings()
    early = mock_state(1.0, "plain", timings)
    later = mock_state(3.0, "plain", timings)

    assert early.status == "in_progress"
    assert later.status == "in_progress"
    assert early.percent < later.percent


async def test_store_percent_is_monotonic_until_completed(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    runtime = make_runtime(tmp_path, clock=clock)
    runtime.timings = MockTimings(
        complete_sec=0.08,
        fail_sec=0.08,
        slow_sec=0.2,
        pending_sec=0.01,
        tick_sec=0.005,
    )
    job = await runtime.store.create(_job(_uuid(1)))
    task = asyncio.create_task(runtime._run_mock_job(job, "plain", clock(), 1))
    percents: list[int] = []
    current = job
    try:
        for _ in range(200):
            clock.advance(0.01)
            await asyncio.sleep(0.002)
            stored = await runtime.store.get(job.id)
            assert stored is not None
            current = stored
            if stored.progress is not None:
                percent = stored.progress.percent
                percents.append(percent)
                if percent == 100:
                    assert stored.status == "completed"
            if stored.status in ("completed", "failed", "cancelled", "expired"):
                break
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    assert percents == sorted(percents)
    assert percents[-1] == 100
    assert current.status == "completed"


async def test_jobs_save_uses_replace_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Path, Path]] = []
    original = jobs_file_module.replace_file

    def fake(source: Path, target: Path) -> None:
        calls.append((Path(source), Path(target)))
        original(source, target)

    monkeypatch.setattr(jobs_file_module, "replace_file", fake)
    path = tmp_path / "jobs.json"

    await jobs_file_module.save_jobs(path, ())

    assert len(calls) == 1
    assert calls[0][1] == path
    assert list(tmp_path.glob(".jobs-*")) == []


async def _bound_image_job(aiohttp_client: Any, tmp_path: Path, model: str) -> tuple[Any, Any]:
    runtime = make_runtime(tmp_path, timings=MockTimings(complete_sec=60))
    client = await make_client(aiohttp_client, runtime)
    buffer = io.BytesIO()
    Image.new("RGB", (16, 8), (0, 128, 0)).save(buffer, format="PNG")
    stored = await json_body(await upload(client, buffer.getvalue()))

    response = await client.post(
        "/upai/api/v1/images/jobs",
        json={
            "model": model,
            "input_references": [{"type": "image_url", "image_url": {"url": stored["ref"]}}],
        },
    )

    assert response.status == 202
    created = await json_body(response)
    job = await runtime.store.get(created["id"])
    assert job is not None
    return runtime, job


async def test_restore_job_resizes_to_bound_size(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime, job = await _bound_image_job(aiohttp_client, tmp_path, "restore-image")
    assert (job.bound_width, job.bound_height) == (16, 8)

    jobs_output.configure_output(runtime.store, asyncio.get_running_loop())
    result = tmp_path / "restore.png"
    Image.new("RGB", (32, 16)).save(result)
    await asyncio.to_thread(jobs_output.register_output, job.id, (str(result),))

    with Image.open(result) as resized:
        assert resized.size == (16, 8)


async def test_blur_background_job_resizes_to_bound_size(
    aiohttp_client: Any, tmp_path: Path
) -> None:
    runtime, job = await _bound_image_job(aiohttp_client, tmp_path, "blur-background-image")
    assert (job.bound_width, job.bound_height) == (16, 8)

    jobs_output.configure_output(runtime.store, asyncio.get_running_loop())
    result = tmp_path / "blur.png"
    Image.new("RGB", (32, 16)).save(result)
    await asyncio.to_thread(jobs_output.register_output, job.id, (str(result),))

    with Image.open(result) as resized:
        assert resized.size == (16, 8)


async def test_interpolate_job_never_resizes(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path, timings=MockTimings(complete_sec=60))
    client = await make_client(aiohttp_client, runtime)

    response = await client.post(
        "/upai/api/v1/videos",
        json={
            "model": "interpolate-video",
            "prompt": "",
            "input_references": [
                {"type": "video_url", "video_url": {"url": "data:video/mp4;base64,AAAA"}}
            ],
        },
    )

    assert response.status == 202
    created = await json_body(response)
    job = await runtime.store.get(created["id"])
    assert job is not None
    assert job.bound_width is None
    assert job.bound_height is None

    jobs_output.configure_output(runtime.store, asyncio.get_running_loop())
    result = tmp_path / "frame.png"
    Image.new("RGB", (32, 16)).save(result)
    await asyncio.to_thread(jobs_output.register_output, job.id, (str(result),))

    with Image.open(result) as kept:
        assert kept.size == (32, 16)


async def test_jobs_quarantine_uses_replace_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Path, Path]] = []
    original = jobs_file_module.replace_file

    def fake(source: Path, target: Path) -> None:
        calls.append((Path(source), Path(target)))
        original(source, target)

    monkeypatch.setattr(jobs_file_module, "replace_file", fake)
    path = tmp_path / "jobs.json"
    path.write_text("{not json", encoding="utf-8")

    await jobs_file_module.load_jobs(path, clock=lambda: 123.0, ttl_seconds=3600)

    assert any(target.name == "jobs.json.corrupt-123" for _, target in calls)
    assert list(tmp_path.glob(".jobs-*")) == []
