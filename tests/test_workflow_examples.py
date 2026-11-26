"""Export checks over the saved example workflows."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_nodes_support import install

from upai_provider.export_graph import derive_export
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


def _saved_mask_widget_index(saved: dict[str, Any], name: str) -> int:
    sockets = {entry["name"] for entry in saved.get("inputs", [])}
    widget_names = [entry["name"] for entry in saved.get("inputs", []) if "widget" in entry]
    if not widget_names:
        widget_names = [item for item in _mask_widget_names() if item not in sockets]

    return widget_names.index(name)


def test_saved_upai_areas_are_empty() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        for node in graph["nodes"]:
            if node["type"] != "UPAIMask":
                continue

            index = _saved_mask_widget_index(node, "upai_areas")
            assert node["widgets_values"][index] == "", path.name


def test_ltx_upscale_exports_with_refine_details_lora() -> None:
    build = _derive("ltx-2-5-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert "ltx-2-5-upscale" in {model.model_id for model in build.export.models}

    text = (WORKFLOW_DIR / "ltx-2-5-upai.json").read_text(encoding="utf-8")
    assert "ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors" in text
    assert "ltx-2-19b-ic-lora-detailer" not in text


def test_qwen_mask_areas_steps_match_the_template() -> None:
    build = _derive("qwen-2-1-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert {model.model_id for model in build.export.models} == {
        "qwen-2-1",
        "qwen-2-1-object-remover",
        "qwen-2-1-object-mover",
        "qwen-2-1-head-swap",
        "qwen-2-1-body-swap",
        "qwen-2-1-outpaint",
        "qwen-2-1-mask-areas",
    }

    graph = json.loads((WORKFLOW_DIR / "qwen-2-1-upai.json").read_text(encoding="utf-8"))
    samplers = {
        node["id"]: node["widgets_values"] for node in graph["nodes"] if node["type"] == "KSampler"
    }
    # Node 109 feeds qwen-2-1-mask-areas. Nodes 118 and 132 feed the two turbo models.
    assert samplers[109][2:4] == [25, 1]
    assert samplers[118][2] == 8
    assert samplers[132][2] == 8


def test_qwen_object_models_draw_boxes_from_masks() -> None:
    build = _derive("qwen-2-1-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    model_ids = {model.model_id for model in build.export.models}
    assert {"qwen-2-1-object-remover", "qwen-2-1-object-mover"} <= model_ids

    graph = json.loads((WORKFLOW_DIR / "qwen-2-1-upai.json").read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in graph["nodes"]}
    links = {link[0]: link for link in graph["links"]}

    def grow_expands(mask_name: str) -> list[int]:
        expands: list[int] = []
        for node in graph["nodes"]:
            if node["type"] != "UPAIMask":
                continue
            for output in node.get("outputs", []):
                if output.get("name") != mask_name:
                    continue
                for link_id in output.get("links") or []:
                    target = nodes[links[link_id][3]]
                    if target["type"] == "GrowMask":
                        expands.append(target["widgets_values"][0])
        return expands

    assert -8 in grow_expands("bbox_mask")
    assert -8 in grow_expands("bbox_union")

    red_boxes = [
        node
        for node in graph["nodes"]
        if node["type"] == "EmptyImage" and node["widgets_values"][3] == 16711680
    ]
    assert len(red_boxes) == 2

    graph_text = (WORKFLOW_DIR / "qwen-2-1-upai.json").read_text(encoding="utf-8")
    readme = (WORKFLOW_DIR / "qwen-2-1-readme.md").read_text(encoding="utf-8")
    for phrase in ("draw a pure red", "draw two pure red"):
        assert phrase not in graph_text
        assert phrase not in readme


def test_qwen_object_models_edit_the_boxed_image() -> None:
    graph = json.loads((WORKFLOW_DIR / "qwen-2-1-upai.json").read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in graph["nodes"]}
    links = {link[0]: link for link in graph["links"]}

    assert all(node["type"] != "VAEEncodeForInpaint" for node in graph["nodes"])

    def origin(node_id: int, input_name: str) -> dict[str, Any]:
        entry = next(item for item in nodes[node_id]["inputs"] if item["name"] == input_name)
        return nodes[links[entry["link"]][1]]

    # Encoders 117 and 131 feed the remover and the mover.
    for encoder_id in (117, 131):
        assert nodes[encoder_id]["type"] == "TextEncodeQwenImage21"
        boxed = origin(encoder_id, "images.image_1")
        assert boxed["type"] == "ImageCompositeMasked"
        red = origin(boxed["id"], "source")
        assert red["type"] == "EmptyImage"
        assert red["widgets_values"][3] == 16711680

    # Composites 152 and 155 blend the result back over the mask grown 16 then 4 px.
    for composite_id in (152, 155):
        assert nodes[composite_id]["type"] == "ImageCompositeMasked"
        tight = origin(composite_id, "mask")
        assert tight["type"] == "GrowMask"
        assert tight["widgets_values"] == [4, True]
        wide = origin(tight["id"], "mask")
        assert wide["type"] == "GrowMask"
        assert wide["widgets_values"] == [16, True]


@pytest.mark.parametrize(
    ("model_id", "role", "kind", "label"),
    [
        ("core-upscale-image-7b", "upscale", "image", None),
        ("core-upscale-image-3b", "upscale", "image", None),
        ("core-upscale-video", "upscale", "video", None),
        ("core-restore", "restore", "image", "Detail restore (SeedVR2)"),
        ("core-remove-background", "remove_background", "image", None),
        ("core-interpolate", "interpolate", "video", None),
    ],
)
def test_core_tools_exports(model_id: str, role: str, kind: str, label: str | None) -> None:
    build = _derive("core-tools-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    models = {model.model_id: model for model in build.export.models}
    model = models[model_id]
    assert model.role == role
    assert model.kind == kind
    restore = model.capabilities.restore
    assert (restore.label if restore else None) == label
    if model_id == "core-remove-background":
        output = build.export.prompt[model.output_node]
        assert isinstance(output, dict)
        inputs = output.get("inputs")
        assert isinstance(inputs, dict)
        assert isinstance(inputs.get("mask"), list)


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
