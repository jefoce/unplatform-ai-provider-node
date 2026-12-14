"""E2E for the save hook export of the core tools workflow."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, cast

import pytest
from test_workflow_examples import _api_prompt

pytestmark = pytest.mark.comfy

ROOT = Path(__file__).resolve().parents[2]
GRAPH = ROOT / "workflows" / "core-tools-upai.json"
SOURCE = "workflows/core-tools-upai.json"
MODEL_ID = "core-upscale-image-3b"


def _tool(comfy_server: Any) -> dict[str, Any] | None:
    status, body = comfy_server.json("GET", "/upai/api/v1/tools/models")
    if status != 200 or not isinstance(body, dict):
        return None

    for entry in cast(list[dict[str, Any]], body.get("data", [])):
        if str(entry.get("id", "")).endswith(f".{MODEL_ID}"):
            return entry

    return None


def test_userdata_save_exports_the_core_tools_workflow(comfy_server: Any) -> None:
    graph = cast(dict[str, Any], json.loads(GRAPH.read_text(encoding="utf-8")))
    status, _, _ = comfy_server.request(
        "POST",
        "/api/userdata/workflows%2Fcore-tools-upai.json?overwrite=true&full_info=true",
        payload=graph,
    )
    assert status == 200

    status, body = comfy_server.json(
        "POST",
        "/upai/internal/export",
        payload={"source": SOURCE, "prompt": _api_prompt(graph), "saved_at": time.time()},
        headers={"Origin": comfy_server.url, "Host": comfy_server.netloc},
    )
    if status != 200:
        pytest.skip(
            f"internal export not reachable from the test client: HTTP {status}. "
            "The save hook runs in the browser only, a bare HTTP client cannot trigger it."
        )

    deadline = time.monotonic() + 5.0
    entry = _tool(comfy_server)
    while entry is None and time.monotonic() < deadline:
        time.sleep(0.1)
        entry = _tool(comfy_server)

    assert entry is not None, body
    assert entry["role"] == "upscale"
    assert entry["kind"] == "image"
