"""Consistency checks across protocol enums, fixtures, docs and constants."""

import json
import re
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

from conftest import FIXTURE_DIR, SCHEMA_DIR, assert_schema, load_fixture
from test_nodes_support import install
from test_schema import _FIXTURE_SCHEMAS, _INVALID_FIXTURE_SCHEMAS

import upai_provider.protocol.constants as protocol_constants
from upai_provider.config import Config
from upai_provider.constants import (
    CONTENT_TYPES,
    DISK_FREE_REFRESH_SEC,
    ERROR_TEXT_MAX_CHARS,
    INLINE_JSON_MARGIN,
    MAX_JOBS_STORED,
    MAX_UPLOAD_BYTES_DEFAULT,
    MAX_VIDEO_UPLOAD_BYTES,
    MIN_FREE_DISK_BYTES,
    MISSING_POLL_LIMIT,
    MOCK_COMPLETE_SEC,
    MOCK_FAIL_SEC,
    MOCK_PENDING_SEC,
    MOCK_SLOW_SEC,
    MOCK_TICK_SEC,
    REFERENCE_MAX_BYTES,
    REGISTER_OUTPUT_TIMEOUT,
    RESULTS_QUOTA_BYTES,
    SCHEDULER_TICK_SEC,
    SWEEP_INTERVAL_SEC,
    UPLOAD_QUOTA_BYTES,
)
from upai_provider.protocol import (
    ERROR_CODES,
    REFERENCE_LABEL_KINDS,
    REFERENCE_LABEL_MAX_CHARS,
)
from upai_provider.protocol.shapes import (
    MAX_PENDING_DEFAULT,
    RESULT_TTL_HOURS_DEFAULT,
    SYNC_TIMEOUT_SEC_DEFAULT,
)

ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE = ROOT / "docs" / "ARCHITECTURE.md"
MASK_DOC = ROOT / "docs" / "user" / "nodes" / "upai-mask.md"
FIXTURE_README = FIXTURE_DIR / "README.md"

_BOUND_ROWS: dict[str, float] = {
    "Max pending jobs": MAX_PENDING_DEFAULT,
    "Max running": protocol_constants.MAX_RUNNING_DEFAULT,
    "Result TTL": RESULT_TTL_HOURS_DEFAULT,
    "Sync wait": SYNC_TIMEOUT_SEC_DEFAULT,
    "Max upload": MAX_UPLOAD_BYTES_DEFAULT,
    "Upload quota": UPLOAD_QUOTA_BYTES,
    "Min free disk": MIN_FREE_DISK_BYTES,
    "Results quota": RESULTS_QUOTA_BYTES,
    "Inline JSON margin": INLINE_JSON_MARGIN,
    "Stored jobs": MAX_JOBS_STORED,
    "Sweep interval": SWEEP_INTERVAL_SEC,
    "Disk free refresh": DISK_FREE_REFRESH_SEC,
    "Scheduler tick": SCHEDULER_TICK_SEC,
    "Register output timeout": REGISTER_OUTPUT_TIMEOUT,
    "Error text": ERROR_TEXT_MAX_CHARS,
    "Missing poll": MISSING_POLL_LIMIT,
    "Reference max": REFERENCE_MAX_BYTES,
    "Video and audio reference max": MAX_VIDEO_UPLOAD_BYTES,
    "Mock complete": MOCK_COMPLETE_SEC,
    "Mock fail": MOCK_FAIL_SEC,
    "Mock slow": MOCK_SLOW_SEC,
    "Mock pending": MOCK_PENDING_SEC,
    "Mock tick": MOCK_TICK_SEC,
}


def _leading_number(value: str) -> float:
    """Extract the leading number from a Bounds value cell."""
    match = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)", value)
    if match is None:
        raise AssertionError(f"no leading number in bounds value: {value!r}")

    return float(match.group(1))


def _bounds_rows() -> dict[str, str]:
    """Map Bounds row labels to their raw value cells."""
    text = ARCHITECTURE.read_text(encoding="utf-8")
    section = text.split("## Bounds", 1)[1].split("\n## ", 1)[0]
    rows: dict[str, str] = {}
    for line in section.splitlines():
        match = re.match(r"\| ([^|]+?) \| ([^|]+?) \|$", line)
        if match is None:
            continue

        label = match.group(1).strip()
        value = match.group(2).strip()
        if label == "Name" or value in {"Value", "---"}:
            continue

        rows[label] = value

    return rows


def test_error_codes_match_schema_and_fixtures() -> None:
    schema = cast(
        dict[str, Any],
        json.loads((SCHEMA_DIR / "error.schema.json").read_text(encoding="utf-8")),
    )
    enum = set(schema["properties"]["error"]["properties"]["code"]["enum"])
    assert enum == set(ERROR_CODES), f"schema enum differs from ERROR_CODES: {enum!r}"

    for code in ERROR_CODES:
        fixture = f"error-{code}.json"
        assert (FIXTURE_DIR / fixture).is_file(), f"missing fixture: {fixture}"
        assert_schema(load_fixture(fixture), "error")

    for path in sorted(FIXTURE_DIR.glob("error-*.json")):
        assert path.stem.removeprefix("error-") in ERROR_CODES, f"orphan fixture: {path.name}"


def test_every_fixture_is_mapped() -> None:
    # forward-* fixtures are client tolerance documents and have no schema.
    fixtures = {
        path.name for path in FIXTURE_DIR.glob("*.json") if not path.name.startswith("forward-")
    }
    mapped = set(_FIXTURE_SCHEMAS) | set(_INVALID_FIXTURE_SCHEMAS)

    unmapped = sorted(fixtures - mapped)
    assert not unmapped, f"fixtures without a schema mapping: {unmapped}"

    missing = sorted(mapped - fixtures)
    assert not missing, f"schema mappings without a fixture: {missing}"


def _fixture_readme_names() -> list[str]:
    """Return the fixture names listed as table rows in the fixtures README."""
    names: list[str] = []
    for line in FIXTURE_README.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\| `([^`]+\.json)` \|", line)
        if match is not None:
            names.append(match.group(1))
    return names


def test_fixture_readme_lists_every_fixture() -> None:
    fixtures = {path.name for path in FIXTURE_DIR.glob("*.json")}
    counts = Counter(_fixture_readme_names())

    duplicates = sorted(name for name, count in counts.items() if count > 1)
    assert not duplicates, f"fixtures listed more than once: {duplicates}"

    missing = sorted(fixtures - set(counts))
    assert not missing, f"fixtures missing from README: {missing}"

    extra = sorted(set(counts) - fixtures)
    assert not extra, f"README lists missing fixtures: {extra}"


def test_architecture_bounds_match_constants() -> None:
    rows = _bounds_rows()

    for label, expected in _BOUND_ROWS.items():
        assert label in rows, f"missing Bounds row: {label}"
        actual = _leading_number(rows[label])
        assert actual == expected, (
            f"Bounds row {label!r} says {rows[label]!r} ({actual}), constant is {expected}"
        )


_MASK_BOUNDS: dict[str, tuple[float, float]] = {
    "index": (protocol_constants.MASK_INDEX_MIN, protocol_constants.MASK_INDEX_MAX),
    "image_index": (
        protocol_constants.MASK_IMAGE_INDEX_MIN,
        protocol_constants.MASK_IMAGE_INDEX_MAX,
    ),
    "grow": (protocol_constants.MASK_GROW_MIN, protocol_constants.MASK_GROW_MAX),
    "blur": (protocol_constants.MASK_BLUR_MIN, protocol_constants.MASK_BLUR_MAX),
    "ref_size": (protocol_constants.MASK_REF_SIZE_MIN, protocol_constants.MASK_REF_SIZE_MAX),
    "area_strength": (
        protocol_constants.MASK_AREA_STRENGTH_MIN,
        protocol_constants.MASK_AREA_STRENGTH_MAX,
    ),
}


def _mask_doc_rows() -> dict[str, tuple[float, float]]:
    """Map UPAI Mask input rows to their Range cells."""
    text = MASK_DOC.read_text(encoding="utf-8")
    section = text.split("## Inputs", 1)[1].split("\n## ", 1)[0]
    rows: dict[str, tuple[float, float]] = {}
    for line in section.splitlines():
        if not line.startswith("|"):
            continue

        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5 or not cells[0].startswith("`"):
            continue

        match = re.match(r"(-?\d+(?:\.\d+)?) to (-?\d+(?:\.\d+)?)", cells[4])
        if match is None:
            continue

        rows[cells[0].strip("`")] = (float(match.group(1)), float(match.group(2)))

    return rows


def test_mask_bounds_match_docs_schema_and_constants() -> None:
    rows = _mask_doc_rows()
    assert set(rows) == set(_MASK_BOUNDS)
    for name, expected in _MASK_BOUNDS.items():
        assert rows[name] == expected, f"mask row {name!r} says {rows[name]}, constant {expected}"

    schema = cast(
        dict[str, Any],
        json.loads((SCHEMA_DIR / "create-job-request.schema.json").read_text(encoding="utf-8")),
    )
    mask_schema = schema["properties"]["masks"]["items"]["properties"]
    for name in ("index", "image_index"):
        low, high = _MASK_BOUNDS[name]
        assert (mask_schema[name]["minimum"], mask_schema[name]["maximum"]) == (low, high), (
            f"schema {name} bounds differ from the mask constants"
        )

    install()
    from upai_provider.nodes.mask import UPaiMask

    inputs = {item.id: item for item in UPaiMask.define_schema().inputs}
    node_ranges: dict[str, tuple[float, float]] = {
        "index": (inputs["index"].kwargs["min"], inputs["index"].kwargs["max"]),
        "image_index": (inputs["image_index"].kwargs["min"], inputs["image_index"].kwargs["max"]),
        "grow": (inputs["grow"].kwargs["min"], inputs["grow"].kwargs["max"]),
        "blur": (inputs["blur"].kwargs["min"], inputs["blur"].kwargs["max"]),
        "ref_size": (inputs["ref_size"].kwargs["min"], inputs["ref_size"].kwargs["max"]),
        "area_strength": (
            inputs["area_strength"].kwargs["min"],
            inputs["area_strength"].kwargs["max"],
        ),
    }
    assert node_ranges == _MASK_BOUNDS


def test_protocol_disk_bounds_match_pack_constants() -> None:
    assert protocol_constants.MIN_FREE_DISK_BYTES == MIN_FREE_DISK_BYTES
    assert protocol_constants.RESULTS_QUOTA_BYTES == RESULTS_QUOTA_BYTES


def test_output_media_types_match_content_route_and_schema() -> None:
    output_types = protocol_constants.OUTPUT_MEDIA_TYPES
    for suffix, media_type in output_types.items():
        if suffix in CONTENT_TYPES:
            assert media_type == CONTENT_TYPES[suffix], f"{suffix} media type differs"

    schema = cast(
        dict[str, Any],
        json.loads((SCHEMA_DIR / "job.schema.json").read_text(encoding="utf-8")),
    )
    enum = set(schema["properties"]["outputs"]["items"]["properties"]["media_type"]["enum"])
    assert enum <= set(output_types.values()), (
        f"schema enum drift: {enum - set(output_types.values())}"
    )


_SPEC_BOUND_RE = re.compile(r"reference_label[^\n]*at most (\d+) characters")

_CONFIG_ENV: dict[str, str] = {
    "token": "UPAI_TOKEN",
    "allow_remote": "UPAI_ALLOW_REMOTE",
    "allow_lan": "UPAI_ALLOW_LAN",
    "allowed_origins": "",
    "allowed_hosts": "UPAI_ALLOWED_HOSTS",
    "allow_url_fetch": "",
    "result_ttl_hours": "",
    "max_pending": "",
    "sync_timeout_sec": "",
    "max_running": "UPAI_MAX_RUNNING",
    "min_free_disk_bytes": "UPAI_MIN_FREE_DISK",
    "results_quota_bytes": "UPAI_RESULTS_QUOTA",
}


def _config_rows() -> dict[str, tuple[str, str]]:
    """Map Config table keys to their Env and Default cells."""
    text = ARCHITECTURE.read_text(encoding="utf-8")
    section = text.split("## Config", 1)[1].split("\n## ", 1)[0]
    rows: dict[str, tuple[str, str]] = {}
    for line in section.splitlines():
        if not line.startswith("|"):
            continue

        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not cells[0].startswith("`"):
            continue

        rows[cells[0].strip("`")] = (cells[1].strip("`"), cells[2])

    return rows


def _config_default_matches(cell: str, value: object) -> bool:
    """Compare a Default cell with a Config field value."""
    if cell == "empty":
        return value == "" or value == ()

    if cell in ("true", "false"):
        return isinstance(value, bool) and value is (cell == "true")

    match = re.match(r"([0-9]+(?:\.[0-9]+)?)", cell)
    if match is None:
        return cell == str(value)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False

    return float(match.group(1)) == float(value)


def test_reference_label_bound_matches_schema_and_spec() -> None:
    schema = cast(
        dict[str, Any],
        json.loads((SCHEMA_DIR / "models.schema.json").read_text(encoding="utf-8")),
    )
    max_length = schema["$defs"]["prompt"]["properties"]["reference_label"]["maxLength"]
    assert max_length == REFERENCE_LABEL_MAX_CHARS

    spec = (ROOT / "protocol" / "spec.md").read_text(encoding="utf-8")
    match = _SPEC_BOUND_RE.search(spec)
    assert match is not None, "spec does not state the reference_label bound"
    assert int(match.group(1)) == REFERENCE_LABEL_MAX_CHARS


def test_reference_label_kinds_match_schema() -> None:
    schema = cast(
        dict[str, Any],
        json.loads((SCHEMA_DIR / "models.schema.json").read_text(encoding="utf-8")),
    )
    labels = schema["$defs"]["prompt"]["properties"]["reference_labels"]

    extra = labels["additionalProperties"]
    assert extra["type"] == ["string", "null"]
    assert extra["maxLength"] == REFERENCE_LABEL_MAX_CHARS
    assert tuple(labels["properties"]) == REFERENCE_LABEL_KINDS
    for kind in REFERENCE_LABEL_KINDS:
        assert labels["properties"][kind]["maxLength"] == REFERENCE_LABEL_MAX_CHARS


def test_architecture_config_matches_config_fields() -> None:
    rows = _config_rows()
    defaults = asdict(Config())
    config_source = (ROOT / "upai_provider" / "config.py").read_text(encoding="utf-8")

    expected = set(defaults) - {"is_config_invalid"}
    assert set(rows) == expected, f"Config table drift: {set(rows) ^ expected}"

    for key, value in defaults.items():
        if key == "is_config_invalid":
            continue

        env, default_cell = rows[key]
        assert env == _CONFIG_ENV[key], f"{key} env {env!r} != {_CONFIG_ENV[key]!r}"
        if env:
            assert f'"{env}"' in config_source, f"{key} env {env} not read in config.py"

        assert _config_default_matches(default_cell, value), (
            f"{key} default {default_cell!r} does not match {value!r}"
        )
