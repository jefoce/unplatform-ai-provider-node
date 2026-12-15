"""Export checks over the saved example workflows."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, cast

import pytest
from test_nodes_support import install

from upai_provider.export_graph import derive_export
from upai_provider.protocol import MODEL_ROLES
from upai_provider.protocol.constants import MASK_AREAS_MAX, MASK_MAX_PROMPT_CHARS

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"
GRAPH_DIR = Path(__file__).resolve().parent / "graphs"
SKILL_HASHES = Path(__file__).resolve().parent / "fixtures" / "skill-hashes-0.1.1.json"
_WIDGET_TYPES = frozenset({"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO"})
# GMFSS Fortuna VFI fetches its weights into ckpts/gmfss_fortuna, not models.
_DOWNLOAD_EXEMPT_NODE_TYPES = frozenset({"GMFSS Fortuna VFI"})
# Model loaders whose type name does not contain "Loader".
_EXTRA_MODEL_LOADERS = frozenset(
    {"SeedVR2LoadDiTModel", "SeedVR2LoadVAEModel", "AutoDownloadBiRefNetModel"}
)
_MODEL_FILE_SUFFIXES = (".safetensors", ".gguf", ".ckpt", ".pt", ".pth", ".bin")


def _api_prompt(
    graph: dict[str, Any],
    remap: Callable[[str, Any], Any] | None = None,
) -> dict[str, Any]:
    """Turn a saved UI graph into the API prompt graphToPrompt would post."""
    links = {link[0]: (str(link[1]), link[2]) for link in graph["links"]}
    prompt: dict[str, Any] = {}
    for saved in graph["nodes"]:
        inputs: dict[str, Any] = {}
        if saved["type"].startswith("UPAI"):
            values = saved.get("widgets_values", [])
            if remap is not None:
                values = remap(saved["type"], values)
            names = _comfy_widget_names(saved["type"])
            for name, value in zip(names, values, strict=False):
                inputs[name] = value

        for entry in saved["inputs"]:
            link_id = entry.get("link")
            if link_id is not None:
                inputs[entry["name"]] = list(links[link_id])

        prompt[str(saved["id"])] = {"class_type": saved["type"], "inputs": inputs}

    return prompt


_COMFY_WIDGET_ORDER: dict[str, tuple[str, ...]] = {}


def _comfy_widget_names(node_id: str) -> tuple[str, ...]:
    """Return the widgets ComfyUI builds for a node, required first."""
    if node_id in _COMFY_WIDGET_ORDER:
        return _COMFY_WIDGET_ORDER[node_id]

    install()
    from upai_provider.nodes.extension import NODE_CLASSES

    names: tuple[str, ...] = ()
    for node_class in NODE_CLASSES:
        schema = node_class.define_schema()
        if schema.node_id != node_id:
            continue

        widgets = [item for item in schema.inputs if item.io_type in _WIDGET_TYPES]
        names = tuple(item.id for item in widgets if not item.optional) + tuple(
            item.id for item in widgets if item.optional
        )
        break

    _COMFY_WIDGET_ORDER[node_id] = names
    return names


def _broken_api_prompt(graph: dict[str, Any]) -> dict[str, Any]:
    """Build the prompt ComfyUI posts when saved values map onto the current order."""
    return _api_prompt(graph)


_ORDER_SOURCE = (ROOT / "web" / "upai-order.js").read_text(encoding="utf-8")
_WIDGET_DEFAULTS: dict[str, dict[str, Any]] = {}


def _legacy_order() -> dict[str, dict[str, list[str]]]:
    match = re.search(r"export const LEGACY_WIDGET_ORDER = (\{.*?\});", _ORDER_SOURCE, re.S)
    assert match is not None
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", match.group(1)))


_LEGACY_ORDER = _legacy_order()


def _widget_defaults(node_id: str) -> dict[str, Any]:
    if node_id in _WIDGET_DEFAULTS:
        return _WIDGET_DEFAULTS[node_id]

    install()
    from upai_provider.nodes.extension import NODE_CLASSES

    defaults: dict[str, Any] = {}
    for node_class in NODE_CLASSES:
        schema = node_class.define_schema()
        if schema.node_id != node_id:
            continue

        defaults = {
            item.id: item.kwargs["default"]
            for item in schema.inputs
            if item.io_type in _WIDGET_TYPES and "default" in item.kwargs
        }
        break

    _WIDGET_DEFAULTS[node_id] = defaults
    return defaults


def _remap_by_order(node_type: str, values: list[Any], legacy: list[str]) -> list[Any]:
    current = _comfy_widget_names(node_type)
    defaults = _widget_defaults(node_type)
    remapped: list[Any] = []
    for name in current:
        if name in legacy:
            index = legacy.index(name)
            if index < len(values):
                remapped.append(values[index])
                continue
        if name in defaults:
            remapped.append(defaults[name])
            continue
        remapped.append(values[current.index(name)])

    return remapped


def _remap_legacy(node_type: str, values: Any) -> Any:
    if not isinstance(values, list):
        return values
    if node_type == "UPAIMask":
        if values and values[0] in ("single", "areas"):
            key = "12" if len(values) == 12 else "19"
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type][key])
        if len(values) == 7:
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type]["7"])
        return values
    if node_type == "UPAIModel":
        if len(values) == 10:
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type]["10"])
        role_index = _comfy_widget_names(node_type).index("role")
        has_role_elsewhere = any(
            isinstance(value, str) and value in MODEL_ROLES
            for index, value in enumerate(values)
            if index != role_index
        )
        current_role = values[role_index] if role_index < len(values) else None
        if (
            not (isinstance(current_role, str) and current_role in MODEL_ROLES)
            and has_role_elsewhere
        ):
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type]["11"])
        return values
    if node_type == "UPAIOutput":
        if len(values) == 4:
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type]["4"])
        mask_index = _comfy_widget_names(node_type).index("mask_output")
        has_boolean_elsewhere = any(
            isinstance(value, bool) for index, value in enumerate(values) if index != mask_index
        )
        current_mask = values[mask_index] if mask_index < len(values) else None
        if not isinstance(current_mask, bool) and has_boolean_elsewhere:
            return _remap_by_order(node_type, values, _LEGACY_ORDER[node_type]["6"])
        return values
    return values


def _legacy_remapped_api_prompt(graph: dict[str, Any]) -> dict[str, Any]:
    return _api_prompt(graph, remap=_remap_legacy)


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
    return _comfy_widget_names("UPAIMask").index(name)


def test_saved_upai_areas_are_empty() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        for node in graph["nodes"]:
            if node["type"] != "UPAIMask":
                continue

            index = _saved_mask_widget_index(node, "upai_areas")
            assert node["widgets_values"][index] == "", path.name


def test_saved_widget_arrays_are_current_order() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        for node in graph["nodes"]:
            if node["type"] not in ("UPAIMask", "UPAIModel", "UPAIOutput"):
                continue

            values = node["widgets_values"]
            assert _remap_legacy(node["type"], values) == values, (path.name, node["id"])


def test_legacy_widget_arrays_still_remap() -> None:
    fixture = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "mask-widgets-0.2.0.json").read_text(
            encoding="utf-8"
        )
    )
    mask = _remap_legacy("UPAIMask", fixture["widgets_values"])
    assert mask == [
        1,
        1,
        True,
        False,
        0,
        0,
        "",
        "areas",
        1024,
        1.0,
        "default",
        "",
        *[True] * 7,
    ]
    assert _remap_legacy("UPAIMask", mask) == mask

    model = [
        "qwen-2-1",
        "Qwen 2.1",
        "Qwen image model.",
        "image",
        True,
        0.0,
        "",
        "<image{n}>",
        "",
        "",
    ]
    expected_model = [
        "qwen-2-1",
        "Qwen 2.1",
        "Qwen image model.",
        "image",
        True,
        0.0,
        "generate",
        "",
        "<image{n}>",
        "",
        "",
    ]
    assert _remap_legacy("UPAIModel", model) == expected_model
    assert _remap_legacy("UPAIModel", expected_model) == expected_model

    output = ["png", 0, True, ""]
    expected_output = ["png", 0, True, "", False, 24.0]
    assert _remap_legacy("UPAIOutput", output) == expected_output
    assert _remap_legacy("UPAIOutput", expected_output) == expected_output


@pytest.mark.parametrize(
    "name",
    sorted(path.name for path in WORKFLOW_DIR.glob("*-upai.json")),
)
def test_saved_widget_order_migrates_on_export(name: str) -> None:
    graph = json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8"))

    for prompt in (_broken_api_prompt(graph), _legacy_remapped_api_prompt(graph)):
        build = derive_export(
            source=f"workflows/{name}",
            prompt=prompt,
            source_mtime=0.0,
            exported_at="2026-11-25T00:00:00Z",
            comfy_version="0.43.0",
        )

        assert build.workflow_errors == ()
        assert build.invalid_reasons == {}, path_errors(build.invalid_reasons)
        assert build.warnings == ()


def path_errors(reasons: Mapping[str, str]) -> str:
    return "; ".join(f"{model}: {reason}" for model, reason in reasons.items())


def test_qwen_mask_123_broken_inputs_export() -> None:
    name = "qwen-2-1-upai.json"
    graph = json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8"))
    prompt = _api_prompt(graph)
    names = _comfy_widget_names("UPAIMask")
    legacy = ["single", 1, 1, True, False, 0, 0, "", 1024, 1.0, "default", ""]
    inputs = cast(dict[str, Any], prompt["123"]["inputs"])
    for name_to_clear in names:
        inputs.pop(name_to_clear, None)
    for name_to_set, value in zip(names, legacy, strict=False):
        inputs[name_to_set] = value

    assert inputs["index"] == "single"

    build = derive_export(
        source=f"workflows/{name}",
        prompt=prompt,
        source_mtime=0.0,
        exported_at="2026-11-25T00:00:00Z",
        comfy_version="0.43.0",
    )

    assert build.invalid_reasons == {}
    inputs = cast(dict[str, Any], cast(dict[str, Any], build.export.prompt["123"])["inputs"])
    assert inputs["index"] == 1
    assert inputs["mode"] == "single"
    assert inputs["mask"] == ""


def test_model_descriptions_are_short_and_set() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        for node in graph["nodes"]:
            if node["type"] != "UPAIModel":
                continue

            widget_names = _comfy_widget_names("UPAIModel")
            description = node["widgets_values"][widget_names.index("description")]
            assert description, path.name
            assert len(description) <= 100, (path.name, description)
            assert ";" not in description, path.name
            assert "\u2014" not in description, path.name


def _is_model_loader(node_type: str) -> bool:
    return "Loader" in node_type or node_type in _EXTRA_MODEL_LOADERS


def _model_files(node: dict[str, Any]) -> set[str]:
    # Loader widgets keep the model file name among scalar widget values.
    return {
        value
        for value in node.get("widgets_values") or []
        if isinstance(value, str) and value.endswith(_MODEL_FILE_SUFFIXES)
    }


def test_model_loaders_carry_download_metadata() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        nodes = graph["nodes"]
        # A loader may reuse a file another loader already declares with metadata.
        declared = {
            entry["name"]
            for node in nodes
            for entry in (node.get("properties") or {}).get("models") or []
            if isinstance(entry, dict) and entry.get("name")
        }
        for node in nodes:
            node_type = node["type"]
            if not _is_model_loader(node_type) or node_type in _DOWNLOAD_EXEMPT_NODE_TYPES:
                continue

            models = (node.get("properties") or {}).get("models")
            if not models:
                loaded = _model_files(node)
                assert loaded and loaded <= declared, (path.name, node["id"], node_type)
                continue

            assert isinstance(models, list), (path.name, node["id"], node_type)
            for entry in models:
                assert entry.get("name"), (path.name, node["id"], node_type)
                assert entry.get("directory"), (path.name, node["id"], node_type)
                url = entry.get("url")
                assert isinstance(url, str) and url.startswith("https://"), (
                    path.name,
                    node["id"],
                    node_type,
                )

    core = json.loads((WORKFLOW_DIR / "core-tools-upai.json").read_text(encoding="utf-8"))
    node_36 = next(node for node in core["nodes"] if node["id"] == 36)
    assert node_36["type"] in _DOWNLOAD_EXEMPT_NODE_TYPES
    assert "models" not in (node_36.get("properties") or {})


def test_ltx_upscale_exports_with_refine_details_lora() -> None:
    build = _derive("ltx-2-5-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}
    assert "ltx-2-5-upscale" in {model.model_id for model in build.export.models}

    text = (WORKFLOW_DIR / "ltx-2-5-upai.json").read_text(encoding="utf-8")
    assert "ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors" in text
    assert "ltx-2-19b-ic-lora-detailer" not in text


def test_qwen_object_remover_exports_as_generate() -> None:
    build = _derive("qwen-2-1-upai.json")

    assert build.workflow_errors == ()
    assert build.invalid_reasons == {}

    remover = next(
        model for model in build.export.models if model.model_id == "qwen-2-1-object-remover"
    )
    assert remover.role == "generate"
    assert remover.kind == "image"

    image_models = [
        model.model_id
        for model in build.export.models
        if model.kind == "image" and model.role == "generate"
    ]
    tool_models = [model.model_id for model in build.export.models if model.role != "generate"]
    assert "qwen-2-1-object-remover" in image_models
    assert "qwen-2-1-object-remover" not in tool_models

    masks = remover.capabilities.masks
    assert masks is not None
    assert masks.max == 1
    assert masks.required is True
    assert remover.capabilities.prompt.required is False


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

    def output_targets(mask_name: str) -> list[dict[str, Any]]:
        targets: list[dict[str, Any]] = []
        for node in graph["nodes"]:
            if node["type"] != "UPAIMask":
                continue
            for output in node.get("outputs", []):
                if output.get("name") != mask_name:
                    continue
                for link_id in output.get("links") or []:
                    targets.append(nodes[links[link_id][3]])
        return targets

    # The box mask reaches the canvas as an image before the outline is drawn.
    # The mover also keeps feeding its 16 px grow chain straight from bbox_union.
    for mask_name in ("bbox_mask", "bbox_union"):
        targets = output_targets(mask_name)
        assert sum(target["type"] == "MaskToImage" for target in targets) == 1
        assert all(
            target["type"] == "MaskToImage"
            or (target["type"] == "GrowMask" and target["widgets_values"][0] == 16)
            for target in targets
        )

    canvases = [node for node in graph["nodes"] if node["type"] == "ImageScaleToTotalPixels"]
    assert len(canvases) == 2
    assert all(node["widgets_values"] == ["lanczos", 1.0, 1] for node in canvases)

    # Both outlines erode 6 px on the 1 MP canvas.
    erodes = [
        node["widgets_values"][0]
        for node in graph["nodes"]
        if node["type"] == "GrowMask" and node["widgets_values"][0] < 0
    ]
    assert erodes == [-6, -6]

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

    # Encoder 117 feeds the remover (paste 152, output 126).
    # Encoder 131 feeds the mover (paste 155, output 140).
    for encoder_id, paste_id, output_id in ((117, 152, 126), (131, 155, 140)):
        assert nodes[encoder_id]["type"] == "TextEncodeQwenImage21"

        # The encoder reads a red box painted on a 1 MP lanczos canvas.
        boxed = origin(encoder_id, "images.image_1")
        assert boxed["type"] == "ImageCompositeMasked"
        red = origin(boxed["id"], "source")
        assert red["type"] == "EmptyImage"
        assert red["widgets_values"][3] == 16711680

        canvas = origin(boxed["id"], "destination")
        assert canvas["type"] == "ImageScaleToTotalPixels"
        assert canvas["widgets_values"][0] == "lanczos"
        assert canvas["widgets_values"][1] == 1.0

        # The box mask enters an ImageScale sized by a GetImageSize of the canvas.
        joint = origin(boxed["id"], "mask")
        assert joint["type"] == "MaskComposite"
        outline = origin(joint["id"], "source")
        assert outline["type"] == "GrowMask"
        assert outline["widgets_values"][0] == -6

        tinted = origin(joint["id"], "destination")
        assert tinted["type"] == "ImageToMask"
        scaled = origin(tinted["id"], "image")
        assert scaled["type"] == "ImageScale"
        mask_image = origin(scaled["id"], "image")
        assert mask_image["type"] == "MaskToImage"
        assert origin(mask_image["id"], "mask")["type"] == "UPAIMask"

        size = origin(scaled["id"], "width")
        assert size["type"] == "GetImageSize"
        assert origin(size["id"], "image")["id"] == canvas["id"]
        assert origin(scaled["id"], "height")["id"] == size["id"]

        # The decoded result is scaled back to the original size before the paste.
        original = origin(paste_id, "destination")
        assert original["type"] == "UPAIImageRef"

        restored = origin(paste_id, "source")
        assert restored["type"] == "ImageScale"
        assert origin(restored["id"], "image")["type"] == "VAEDecode"

        restore_size = origin(restored["id"], "width")
        assert restore_size["type"] == "GetImageSize"
        assert origin(restore_size["id"], "image")["id"] == original["id"]
        assert origin(restored["id"], "height")["id"] == restore_size["id"]

        # The paste-back mask grows the original mask 16 then 4 px.
        tight = origin(paste_id, "mask")
        assert tight["type"] == "GrowMask"
        assert tight["widgets_values"] == [4, True]
        wide = origin(tight["id"], "mask")
        assert wide["type"] == "GrowMask"
        assert wide["widgets_values"] == [16, True]

        # The output reads the paste composite, not the scaled result.
        output = origin(output_id, "images")
        assert output["id"] == paste_id
        assert output["type"] == "ImageCompositeMasked"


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


def _skill_hashes() -> dict[str, str]:
    return json.loads(SKILL_HASHES.read_text(encoding="utf-8"))


def _skill_digest(data: bytes) -> str:
    # The frozen hashes were taken from LF. Fold CRLF so a Windows checkout matches.
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_skill_files_are_frozen_at_0_1_1() -> None:
    expected = _skill_hashes()
    found = {f"workflows/{path.name}" for path in WORKFLOW_DIR.glob("*-skill.md")}

    assert found == set(expected)
    for name in sorted(found):
        digest = _skill_digest((ROOT / name).read_bytes())
        assert digest == expected[name], name


def test_skill_freeze_accepts_a_crlf_checkout() -> None:
    expected = _skill_hashes()
    name = "workflows/qwen-2-1-skill.md"
    lf = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")

    assert b"\r\n" in crlf
    assert _skill_digest(crlf) == expected[name]


@pytest.mark.parametrize(
    "name",
    sorted(path.name for path in WORKFLOW_DIR.glob("*-upai.json")),
)
def test_saved_workflows_export_without_settings_warnings(name: str) -> None:
    build = _derive(name)

    assert [
        warning
        for warning in build.warnings
        if "size_overrides" in warning
        or "resolution" in warning
        or "aspect" in warning
        or "choice" in warning
    ] == []
