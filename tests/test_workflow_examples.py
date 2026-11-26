"""Export checks over the saved example workflows."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_nodes_support import install

from upai_provider.export_graph import derive_export
from upai_provider.protocol import ToolOption
from upai_provider.protocol.constants import MASK_AREAS_MAX, MASK_MAX_PROMPT_CHARS

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"
GRAPH_DIR = Path(__file__).resolve().parent / "graphs"
FROZEN_SKILL_COMMIT = "1aa0568"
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
        if saved["type"] == "UPAIMask" and not widget_names:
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


def _saved_graph(name: str):
    return json.loads((GRAPH_DIR / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("name", "model_id", "role", "areas"),
    [
        ("sdxl-mask-areas-upai.json", "sdxl-mask-areas", "generate", True),
        ("clean-up-core-inpaint-upai.json", "clean-up-core-inpaint", "clean_up", False),
        ("background-removal-upai.json", "background-removal", "remove_background", None),
        ("image-upscale-upai.json", "image-upscale", "upscale", None),
        ("sd-inpaint-upai.json", "sd-inpaint", "generate", False),
    ],
)
def test_saved_example_workflow_exports(
    name: str, model_id: str, role: str, areas: bool | None
) -> None:
    build = _derive(name)

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert len(build.export.models) == 1

    model = build.export.models[0]
    assert model.model_id == model_id
    assert model.role == role
    assert model.kind == "image"

    masks = model.capabilities.masks
    if areas is None:
        assert masks is None
        return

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


@pytest.mark.parametrize(
    ("name", "model_ids"),
    [
        (
            "qwen-2-1-upai.json",
            (
                "qwen-2-1",
                "qwen-2-1-head-swap",
                "qwen-2-1-body-swap",
                "qwen-2-1-outpaint",
                "qwen-2-1-mask-areas",
                "qwen-2-1-object-remover",
                "qwen-2-1-object-mover",
            ),
        ),
        ("minimax-h3-image-upai.json", ("minimax-h3-image", "minimax-h3-image-fast")),
    ],
)
def test_saved_merged_workflow_exports(name: str, model_ids: tuple[str, ...]) -> None:
    build = _derive(name)

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert {model.model_id for model in build.export.models} == set(model_ids)
    assert all(model.kind == "image" for model in build.export.models)


@pytest.mark.parametrize(
    ("name", "areas"),
    [
        ("mask-single-export.json", False),
        ("mask-areas-export.json", True),
    ],
)
def test_synthetic_mask_graphs_export_without_workflow_errors(name: str, areas: bool) -> None:
    build = derive_export(
        source=f"graphs/{name}",
        prompt=_saved_graph(name),
        source_mtime=0.0,
        exported_at="2026-11-25T00:00:00Z",
        comfy_version="0.43.0",
    )

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert len(build.export.models) == 1

    masks = build.export.models[0].capabilities.masks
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


def _git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        check=False,
    )


def _skill_files() -> set[str]:
    return {path.name for path in WORKFLOW_DIR.glob("*-skill.md")}


def _skill_files_at(commit: str) -> set[str]:
    result = _git("ls-tree", "--name-only", f"{commit}:workflows")
    result.check_returncode()

    return {
        Path(line).name
        for line in result.stdout.decode().splitlines()
        if line.endswith("-skill.md")
    }


def test_skill_files_are_frozen_at_0_1_1() -> None:
    if (
        _git("rev-parse", "--verify", "--quiet", f"{FROZEN_SKILL_COMMIT}^{{commit}}").returncode
        != 0
    ):
        pytest.skip(f"commit {FROZEN_SKILL_COMMIT} is not in this checkout")

    assert _skill_files() == _skill_files_at(FROZEN_SKILL_COMMIT)
    for name in sorted(_skill_files()):
        frozen = _git("show", f"{FROZEN_SKILL_COMMIT}:workflows/{name}")
        frozen.check_returncode()
        assert (WORKFLOW_DIR / name).read_bytes() == frozen.stdout, name


@pytest.mark.parametrize(
    ("name", "model_id", "role", "kind"),
    [
        ("restore-faces-upai.json", "restore-faces", "restore", "image"),
        ("blur-background-upai.json", "blur-background", "blur_background", "image"),
        ("interpolate-rife-upai.json", "interpolate-rife", "interpolate", "video"),
    ],
)
def test_saved_tool_workflow_exports(name: str, model_id: str, role: str, kind: str) -> None:
    build = _derive(name)

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert len(build.export.models) == 1

    model = build.export.models[0]
    assert model.model_id == model_id
    assert model.role == role
    assert model.kind == kind
    assert model.input_kind == kind
    assert model.output_kind == kind
    assert model.capabilities.masks is None


def test_saved_restore_workflow_reports_label() -> None:
    model = _derive("restore-faces-upai.json").export.models[0]
    restore = model.capabilities.restore

    assert restore is not None
    assert restore.label == "Faces (GFPGAN)"
    assert restore.description == "Restores faces with GFPGAN v1.4."
    assert model.capabilities.tool_options == ()


def test_saved_blur_background_workflow_reports_strength() -> None:
    model = _derive("blur-background-upai.json").export.models[0]

    assert model.capabilities.restore is None
    assert model.capabilities.tool_options == (
        ToolOption(
            name="strength",
            kind="number",
            label="Strength",
            default="50",
            min=0.0,
            max=100.0,
            step=1.0,
        ),
    )


def test_saved_interpolate_workflow_reports_mode() -> None:
    model = _derive("interpolate-rife-upai.json").export.models[0]

    assert model.capabilities.restore is None
    assert model.capabilities.tool_options == (
        ToolOption(
            name="mode",
            kind="choice",
            label="Mode",
            default="x2",
            choices=("x2", "x4", "slow"),
        ),
    )
