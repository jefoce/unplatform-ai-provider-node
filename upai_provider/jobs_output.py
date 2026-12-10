"""Record job output files from the ComfyUI worker thread."""

import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path

import av
from av.error import FFmpegError
from PIL import Image, UnidentifiedImageError

from .constants import REGISTER_OUTPUT_TIMEOUT
from .fileutil import replace_file, temp_path
from .jobs import JobStore
from .protocol import FINAL_JOB_STATUSES, JOB_ID_PATTERN, OutputRole, parse_run_id
from .protocol.constants import media_type_for

logger = logging.getLogger(__name__)

_active_store: JobStore | None = None
_active_loop: asyncio.AbstractEventLoop | None = None


def configure_output(store: JobStore, loop: asyncio.AbstractEventLoop) -> None:
    """Point the worker-thread output hook at the running store and loop."""
    global _active_store, _active_loop
    _active_store = store
    _active_loop = loop


def _resize_files(job_id: str, files: Sequence[str], size: tuple[int, int]) -> bool:
    changed = False
    for name in files:
        path = Path(name)
        try:
            image = Image.open(path)
        except (UnidentifiedImageError, OSError) as exc:
            logger.warning("cannot open output for job %s: %s", job_id, exc)
            continue

        with image:
            if image.size == size:
                continue

            resized = image.resize(size, Image.Resampling.LANCZOS)
            image_format = image.format or Image.registered_extensions().get(path.suffix.lower())
            temp = temp_path(path)
            try:
                resized.save(temp, format=image_format)
                replace_file(temp, path)
            finally:
                temp.unlink(missing_ok=True)
            changed = True

    return changed


def _file_fps(job_id: str, name: str) -> float | None:
    if not media_type_for(name, "video").startswith("video/"):
        return None

    try:
        with av.open(name) as container:
            streams = container.streams.video
            if not streams:
                return None

            average_rate = streams[0].average_rate
    except (OSError, ValueError, FFmpegError) as exc:
        # A missing rate is cosmetic, so the job keeps its file and status.
        logger.debug("cannot read fps for job %s file %s: %s", job_id, name, exc)
        return None

    if average_rate is None:
        return None

    rate = float(average_rate)
    return round(rate, 3) if rate > 0 else None


def _probe_fps(job_id: str, files: Sequence[str]) -> tuple[float | None, ...]:
    return tuple(_file_fps(job_id, name) for name in files)


async def _register_output(job_id: str, files: Sequence[str], role: OutputRole) -> None:
    if _active_store is None:
        return

    fps = await asyncio.to_thread(_probe_fps, job_id, files)
    job = await _active_store.append_output(job_id, files, role=role, fps=fps)
    if job is None or job.status in FINAL_JOB_STATUSES:
        return

    if job.bound_width is not None and job.bound_height is not None:
        try:
            changed = await asyncio.to_thread(
                _resize_files, job_id, files, (job.bound_width, job.bound_height)
            )
        except (OSError, ValueError) as exc:
            logger.warning("resize failed for job %s: %s", job_id, exc)
        else:
            if changed:
                logger.info("resized bound output for job %s", job_id)


def register_output(job_id: str, files: Sequence[str], *, role: OutputRole = "primary") -> None:
    """Record output files for a job run from the ComfyUI worker thread."""
    parsed = parse_run_id(job_id)
    base_id = parsed[0] if parsed is not None else job_id
    if not JOB_ID_PATTERN.match(base_id) or _active_loop is None or _active_store is None:
        return

    future = asyncio.run_coroutine_threadsafe(_register_output(base_id, files, role), _active_loop)
    try:
        future.result(timeout=REGISTER_OUTPUT_TIMEOUT)
    except Exception as exc:
        logger.warning("register_output failed for job %s: %s", base_id, exc)
