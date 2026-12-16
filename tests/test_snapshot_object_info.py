"""Unit test for the dev-only object_info snapshot script."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "snapshot_object_info.py"


def _load_script() -> Any:
    spec = importlib.util.spec_from_file_location("snapshot_object_info", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_snapshot_filters_used_types_and_writes_provenance(tmp_path: Path) -> None:
    script = _load_script()
    requests: list[str] = []
    responses = {
        "http://stub/object_info": {
            "KSampler": {
                "input": {"required": {}, "optional": {}},
                "input_order": {"required": [], "optional": []},
            },
            "UnusedNode": {
                "input": {"required": {}, "optional": {}},
                "input_order": {"required": [], "optional": []},
            },
        },
        "http://stub/system_stats": {"system": {"comfyui_version": "9.9.9"}},
    }

    def fake_fetch(url: str) -> Any:
        requests.append(url)
        return responses[url]

    files = script.snapshot_object_info(
        "http://stub",
        tmp_path,
        {"KSampler": "comfy-core"},
        commit="abc123",
        fetch=fake_fetch,
        today="2026-12-16",
    )

    assert files == [tmp_path / "comfy-core-9.9.9.json"]
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    assert list(payload) == ["_provenance", "KSampler"]
    provenance = payload["_provenance"]
    assert "http://stub/object_info" in provenance
    assert "9.9.9" in provenance
    assert "2026-12-16" in provenance
    assert "abc123" in provenance
    assert set(requests) == {"http://stub/object_info", "http://stub/system_stats"}
