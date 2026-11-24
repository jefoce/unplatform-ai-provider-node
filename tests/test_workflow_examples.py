"""Export checks over the saved example workflows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_nodes_support import install

from upai_provider.export_graph import derive_export
from upai_provider.protocol.constants import MASK_AREAS_MAX, MASK_MAX_PROMPT_CHARS

WORKFLOW_DIR = Path(__file__).resolve().parents[1] / "workflows"
_WIDGET_TYPES = frozenset({"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO"})


def _mask_widget_names() -> tuple[str, ...]:
    install()
    from upai_provider.nodes.mask import UPaiMask

    return tuple(
        item.id for item in UPaiMask.define_schema().inputs if item.io_type in _WIDGET_TYPES
    )


def _api_prompt(graph: dict[str, Any]) -> dict[str, Any]:
    """Turn a saved UI graph into the API prompt graphToPrompt would post."""
    links = {link[0]: (str(link[1]), link[2]) for link in graph["links"]}
    mask_widgets = _mask_widget_names()
    prompt: dict[str, Any] = {}
    for saved in graph["nodes"]:
        sockets = {entry["name"] for entry in saved["inputs"]}
        widget_names = [entry["name"] for entry in saved["inputs"] if "widget" in entry]
        if saved["type"] == "UPAIMask":
            widget_names = [name for name in mask_widgets if name not in sockets]

        inputs: dict[str, Any] = {}
        if saved["type"].startswith("UPAI"):
            for name, value in zip(widget_names, saved.get("widgets_values", []), strict=False):
                inputs[name] = value

        for entry in saved["inputs"]:
            link_id = entry.get("link")
            if link_id is not None:
                inputs[entry["name"]] = list(links[link_id])

        prompt[str(saved["id"])] = {"class_type": saved["type"], "inputs": inputs}

    return prompt


def _derive(name: str):
    graph = json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8"))

    return derive_export(
        source=f"workflows/{name}",
        prompt=_api_prompt(graph),
        source_mtime=0.0,
        exported_at="2026-11-25T00:00:00Z",
        comfy_version="0.43.0",
    )


@pytest.mark.parametrize(
    ("name", "model_id", "role", "areas"),
    [
        ("qwen-2-1-mask-areas-upai.json", "qwen-2-1-mask-areas", "generate", True),
        ("sdxl-mask-areas-upai.json", "sdxl-mask-areas", "generate", True),
        ("clean-up-core-inpaint-upai.json", "clean-up-core-inpaint", "clean_up", False),
    ],
)
def test_saved_example_workflow_exports(name: str, model_id: str, role: str, areas: bool) -> None:
    build = _derive(name)

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert len(build.export.models) == 1

    model = build.export.models[0]
    assert model.model_id == model_id
    assert model.role == role
    assert model.kind == "image"

    masks = model.capabilities.masks
    assert masks is not None
    assert masks.required is True
    if areas:
        assert masks.max == MASK_AREAS_MAX
        assert masks.prompts is True
        assert masks.areas is True
        assert masks.max_prompt_chars == MASK_MAX_PROMPT_CHARS
    else:
        assert masks.max == 1
        assert masks.prompts is False
        assert masks.areas is False
        assert masks.max_prompt_chars is None
        assert model.input_kind == "image"
        assert model.output_kind == "image"
