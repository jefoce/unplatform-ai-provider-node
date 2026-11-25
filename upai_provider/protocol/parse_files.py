"""Parsers for files and stored records."""

from collections.abc import Mapping
from dataclasses import fields
from typing import cast

from .constants import MAX_RUNNING_MAX, MAX_RUNNING_MIN
from .errors import ProtocolError
from .ids import JOB_ID_PATTERN
from .parse_common import (
    _object,
    _optional_bool,
    _optional_int,
    _optional_number,
    _optional_str,
    _optional_timestamp,
    _parse_progress,
    _raise,
    _required_str,
    _required_timestamp,
    _string_tuple,
)
from .shapes import (
    OUTPUT_ROLES,
    Job,
    JobOutput,
    ModelKind,
    OutputRole,
    RawConfig,
    build_outputs,
)
from .status import is_job_status


def _parse_output(value: object, field: str) -> JobOutput:
    """Parse one output entry. The index is zero-based and matches the content route."""
    obj = _object(value, field)
    index = _optional_int(obj, "index", minimum=0)
    if index is None:
        _raise(f"{field}.index", f"{field}.index is required")

    role = obj.get("role")
    if role not in OUTPUT_ROLES:
        _raise(f"{field}.role", "role must be primary or mask")

    fps = _optional_number(obj, "fps")
    if fps is not None and fps < 0:
        _raise(f"{field}.fps", "fps must be non-negative")

    return JobOutput(
        index=index,
        url=_required_str(obj, "url"),
        media_type=_required_str(obj, "media_type"),
        role=cast(OutputRole, role),
        fps=fps,
    )


def _parse_outputs(value: object) -> tuple[JobOutput, ...]:
    if value is None:
        return ()

    if not isinstance(value, (list, tuple)):
        _raise("outputs", "outputs must be a list")

    return tuple(_parse_output(item, f"outputs[{index}]") for index, item in enumerate(value))


def _parse_output_roles(value: object) -> tuple[OutputRole, ...]:
    if value is None:
        return ()

    if not isinstance(value, (list, tuple)):
        _raise("output_roles", "output_roles must be a list")

    roles: list[OutputRole] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or item not in OUTPUT_ROLES:
            _raise(f"output_roles[{index}]", "role must be primary or mask")

        roles.append(cast(OutputRole, item))

    return tuple(roles)


def _parse_output_fps(value: object) -> tuple[float | None, ...]:
    if value is None:
        return ()

    if not isinstance(value, (list, tuple)):
        _raise("output_fps", "output_fps must be a list")

    fps: list[float | None] = []
    for index, item in enumerate(value):
        field = f"output_fps[{index}]"
        rate = _optional_number({"fps": item}, field)
        if rate is not None and rate < 0:
            _raise(field, "fps must be non-negative")

        fps.append(rate)

    return tuple(fps)


def parse_job(raw: object) -> Job:
    """Parse one stored or serialized job record."""
    obj = _object(raw, "job")
    job_id = _required_str(obj, "id")
    if not JOB_ID_PATTERN.match(job_id):
        _raise("id", "id must be a lowercase UUID4")

    kind = obj.get("kind")
    if kind not in ("video", "image"):
        _raise("kind", f"kind must be video or image, got {kind!r}")
    job_kind = cast(ModelKind, kind)

    status = obj.get("status")
    if not is_job_status(status):
        _raise("status", "status is not a known job status")

    usage_cost = _optional_number(obj, "usage_cost")
    urls = _string_tuple(obj.get("urls"), "urls")
    files = _string_tuple(obj.get("files"), "files") or ()
    output_roles = _parse_output_roles(obj.get("output_roles"))
    output_fps = _parse_output_fps(obj.get("output_fps"))
    if "outputs" in obj:
        outputs = _parse_outputs(obj["outputs"])
    else:
        outputs = build_outputs(
            urls or (), kind=job_kind, files=files, roles=output_roles, fps=output_fps
        )

    return Job(
        id=job_id,
        kind=job_kind,
        model=_required_str(obj, "model"),
        status=status,
        progress=_parse_progress(obj.get("progress")),
        seed=_optional_int(obj, "seed", minimum=0, maximum=2**31 - 1),
        urls=urls,
        error=_optional_str(obj, "error"),
        usage_cost=0.0 if usage_cost is None else usage_cost,
        created_at=_required_timestamp(obj, "created_at"),
        started_at=_optional_timestamp(obj, "started_at"),
        finished_at=_optional_timestamp(obj, "finished_at"),
        expires_at=_optional_int(obj, "expires_at"),
        files=files,
        outputs=outputs,
        output_roles=output_roles,
        output_fps=output_fps,
        base_url=_optional_str(obj, "base_url") or "",
        sequence=_optional_int(obj, "sequence", minimum=0) or 0,
        bound_width=_optional_int(obj, "bound_width", minimum=1),
        bound_height=_optional_int(obj, "bound_height", minimum=1),
    )


def parse_jobs_records(raw: object) -> tuple[tuple[Job, ...], int]:
    """Parse job records one by one. Returns the valid jobs and the skip count."""
    obj = _object(raw, "jobs_file")
    jobs = obj.get("jobs")
    if not isinstance(jobs, list):
        _raise("jobs", "jobs must be a list")

    parsed: list[Job] = []
    skipped = 0
    for item in jobs:
        try:
            parsed.append(parse_job(item))
        except ProtocolError:
            skipped += 1

    return tuple(parsed), skipped


def parse_config_file(raw: object) -> RawConfig:
    """Parse config.json. Unknown keys are ignored."""
    obj = _object(raw, "config")
    max_pending = _optional_int(obj, "max_pending", minimum=1)
    max_running = _optional_int(
        obj, "max_running", minimum=MAX_RUNNING_MIN, maximum=MAX_RUNNING_MAX
    )
    min_free_disk_bytes = _optional_int(obj, "min_free_disk_bytes", minimum=0)
    results_quota_bytes = _optional_int(obj, "results_quota_bytes", minimum=0)
    return RawConfig(
        token=_optional_str(obj, "token") or "",
        allow_remote=_optional_bool(obj, "allow_remote") or False,
        allow_lan=_optional_bool(obj, "allow_lan") or False,
        allowed_origins=_string_tuple(obj.get("allowed_origins"), "allowed_origins") or (),
        allowed_hosts=_string_tuple(obj.get("allowed_hosts"), "allowed_hosts") or (),
        allow_url_fetch=_optional_bool(obj, "allow_url_fetch") or False,
        result_ttl_hours=_optional_number(obj, "result_ttl_hours", positive=True)
        or RawConfig.result_ttl_hours,
        max_pending=max_pending or RawConfig.max_pending,
        sync_timeout_sec=_optional_number(obj, "sync_timeout_sec", positive=True)
        or RawConfig.sync_timeout_sec,
        max_running=max_running or RawConfig.max_running,
        min_free_disk_bytes=(
            RawConfig.min_free_disk_bytes if min_free_disk_bytes is None else min_free_disk_bytes
        ),
        results_quota_bytes=(
            RawConfig.results_quota_bytes if results_quota_bytes is None else results_quota_bytes
        ),
    )


def parse_config_fields(raw: object) -> tuple[RawConfig, tuple[str, ...], bool]:
    """Parse config.json one field at a time. Bad fields fall back to defaults.

    Returns the config, the invalid field names, and whether the file must fail
    closed (a bad token field or a file that is not a JSON object).
    """
    if not isinstance(raw, dict):
        return RawConfig(), (), True

    obj = cast(Mapping[str, object], raw)
    values: dict[str, object] = {}
    invalid: list[str] = []
    for field in fields(RawConfig):
        name = field.name
        if name not in obj:
            continue

        value = obj[name]
        if name == "token":
            if isinstance(value, str):
                values[name] = value
            else:
                invalid.append(name)
            continue

        try:
            parsed = parse_config_file({name: value})
        except ProtocolError:
            invalid.append(name)
            continue

        values[name] = getattr(parsed, name)

    config = RawConfig(
        token=cast(str, values.get("token", "")),
        allow_remote=cast(bool, values.get("allow_remote", False)),
        allow_lan=cast(bool, values.get("allow_lan", False)),
        allowed_origins=cast(tuple[str, ...], values.get("allowed_origins", ())),
        allowed_hosts=cast(tuple[str, ...], values.get("allowed_hosts", ())),
        allow_url_fetch=cast(bool, values.get("allow_url_fetch", False)),
        result_ttl_hours=cast(float, values.get("result_ttl_hours", RawConfig.result_ttl_hours)),
        max_pending=cast(int, values.get("max_pending", RawConfig.max_pending)),
        sync_timeout_sec=cast(float, values.get("sync_timeout_sec", RawConfig.sync_timeout_sec)),
        max_running=cast(int, values.get("max_running", RawConfig.max_running)),
        min_free_disk_bytes=cast(
            int, values.get("min_free_disk_bytes", RawConfig.min_free_disk_bytes)
        ),
        results_quota_bytes=cast(
            int, values.get("results_quota_bytes", RawConfig.results_quota_bytes)
        ),
    )
    return config, tuple(invalid), "token" in invalid
