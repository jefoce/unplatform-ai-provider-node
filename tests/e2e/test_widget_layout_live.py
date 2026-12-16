"""Live widget layout and prompt validation against a running ComfyUI."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, cast

import pytest
from widget_layout import api_prompt_for_workflow, validate_node_widgets

pytestmark = pytest.mark.comfy

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_DIR = ROOT / "workflows"
TOOL_WORKFLOWS = ("core-tools-upai.json",)
FORBIDDEN_PROMPT_ERRORS = (
    "Value not in list",
    "Required input is missing",
    "smaller than min",
    "Failed to convert",
)


def _graph(name: str) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8")))


def _nodes(graph: dict[str, Any]) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], graph["nodes"])


def _prompt_error_class(status: int, body: Any) -> str:
    if status == 200:
        return "accepted"
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            error_type = error.get("type") or error.get("code")
            if isinstance(error_type, str) and error_type:
                return error_type
        if isinstance(error, str) and error:
            return error
    return f"HTTP {status}"


def test_live_workflow_widget_layouts(comfy_server: Any) -> None:
    object_info = cast(dict[str, Any], comfy_server.object_info())
    missing: set[str] = set()
    checked = 0
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = _graph(path.name)
        for node in _nodes(graph):
            node_type = str(node["type"])
            definition = object_info.get(node_type)
            if not isinstance(definition, dict):
                missing.add(node_type)
                continue
            validate_node_widgets(node, definition)
            checked += 1
    assert checked > 0
    if missing:
        pytest.skip(f"missing node types on server: {', '.join(sorted(missing))}")


@pytest.mark.parametrize("name", TOOL_WORKFLOWS)
def test_tool_workflow_prompt_has_no_widget_errors(comfy_server: Any, name: str) -> None:
    object_info = cast(dict[str, Any], comfy_server.object_info())
    graph = _graph(name)
    missing = sorted(
        {
            str(node["type"])
            for node in _nodes(graph)
            if not isinstance(object_info.get(str(node["type"])), dict)
        }
    )
    if missing:
        pytest.skip(f"missing node types on server: {', '.join(missing)}")

    for node in _nodes(graph):
        validate_node_widgets(node, cast(dict[str, Any], object_info[str(node["type"])]))
    prompt = api_prompt_for_workflow(graph, object_info)
    status, body = comfy_server.json(
        "POST",
        "/prompt",
        payload={
            "prompt": prompt,
            "client_id": "upai-widgets",
            "prompt_id": str(uuid.uuid4()),
            "partial_execution_targets": [],
        },
        timeout=30.0,
    )
    text = json.dumps(body)
    for forbidden in FORBIDDEN_PROMPT_ERRORS:
        assert forbidden not in text, f"{name}: {forbidden} in prompt response: {body}"
    if status != 200:
        pytest.skip(f"allowed prompt error class: {_prompt_error_class(status, body)}")
