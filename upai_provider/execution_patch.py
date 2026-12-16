"""Patch an exported prompt with job values."""

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from .constants import NODE_UPAI_TOOL_OPTION
from .materialize import MaterializedMedia
from .protocol import ExportModel, ImageJobRequest, ToolOption, VideoJobRequest

PROMPT_INPUT = "text"
NEGATIVE_INPUT = "negative"
FRAME_INPUT = "image"
MASK_INPUT = "mask"
AREAS_INPUT = "upai_areas"
OUTPUT_INPUT = "upai_job"
TOOL_NAME_INPUT = "name"
TOOL_VALUE_INPUT = "value"
SETTINGS_RESOLUTION = "test_resolution"
SETTINGS_ASPECT = "test_aspect_ratio"
SETTINGS_DURATION = "test_duration"
SETTINGS_COUNT = "test_count"
SETTINGS_SEED = "test_seed"


@dataclass(frozen=True)
class PromptRun:
    """One prompt id and the patched prompt document sent for it."""

    prompt_id: str
    prompt: Mapping[str, object]
    seed: int
    count: int


def _node_inputs(document: dict[str, object], node_id: str) -> dict[str, object]:
    from .execution_errors import WorkflowInvalidError

    node = document.get(node_id)
    if not isinstance(node, dict):
        raise WorkflowInvalidError(
            f"bound node {node_id} is missing",
            {node_id: {"message": "bound node is missing"}},
        )

    inputs = node.get("inputs")
    if not isinstance(inputs, dict):
        inputs = {}
        node["inputs"] = inputs

    return cast(dict[str, object], inputs)


def _patch_settings(
    inputs: dict[str, object],
    model: ExportModel,
    request: VideoJobRequest | ImageJobRequest,
    *,
    seed: int,
    count: int,
) -> None:
    capabilities = model.capabilities
    inputs[SETTINGS_RESOLUTION] = request.resolution or capabilities.default_resolution
    inputs[SETTINGS_ASPECT] = request.aspect_ratio or capabilities.default_aspect_ratio
    inputs[SETTINGS_COUNT] = count
    inputs[SETTINGS_SEED] = seed

    if capabilities.duration is not None:
        duration = request.duration if isinstance(request, VideoJobRequest) else None
        inputs[SETTINGS_DURATION] = capabilities.duration.default if duration is None else duration


def _patch_areas(
    document: dict[str, object],
    node_id: str,
    request: VideoJobRequest | ImageJobRequest,
    media: MaterializedMedia,
) -> None:
    entries: list[dict[str, object]] = []
    for mask in request.masks:
        mask_path = media.reference_path("mask", mask.index)
        ref_path = (
            media.reference_path("image", mask.ref_index) if mask.ref_index is not None else None
        )
        # Areas bind to image 1, so the entry carries no image_index
        entries.append(
            {
                "index": mask.index,
                "mask": "" if mask_path is None else str(mask_path),
                "prompt": mask.prompt or "",
                "ref": None if ref_path is None else str(ref_path),
                "ref_index": mask.ref_index,
            }
        )

    entries.sort(key=lambda entry: cast(int, entry["index"]))
    inputs = _node_inputs(document, node_id)
    inputs[MASK_INPUT] = ""
    inputs[AREAS_INPUT] = json.dumps(entries, separators=(",", ":"))


def _patch_tool_options(
    document: dict[str, object],
    model: ExportModel,
    request: VideoJobRequest | ImageJobRequest,
) -> None:
    if not model.capabilities.tool_options:
        return

    for option in model.capabilities.tool_options:
        text = _tool_text(option, request.tool_options.get(option.name, option.default))
        for node in document.values():
            if not isinstance(node, dict) or node.get("class_type") != NODE_UPAI_TOOL_OPTION:
                continue
            inputs = node.get("inputs")
            if not isinstance(inputs, dict) or inputs.get(TOOL_NAME_INPUT) != option.name:
                continue
            inputs[TOOL_VALUE_INPUT] = text


def _tool_text(option: ToolOption, raw: float | str) -> str:
    if option.kind == "choice":
        text = str(raw)
        return text if text in (option.choices or ()) else option.default
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return option.default

    return str(int(number)) if number.is_integer() else repr(number)


def build_prompt(
    prompt: Mapping[str, object],
    model: ExportModel,
    request: VideoJobRequest | ImageJobRequest,
    media: MaterializedMedia,
    *,
    job_id: str,
    seed: int,
    count: int,
    run_id: str | None = None,
) -> dict[str, object]:
    """Deep-copy the export prompt and patch every bound job value."""
    document = copy.deepcopy(dict(prompt))
    bindings = model.bindings

    if bindings.prompt is not None:
        inputs = _node_inputs(document, bindings.prompt)
        inputs[PROMPT_INPUT] = request.prompt
        if request.negative_prompt is not None:
            inputs[NEGATIVE_INPUT] = request.negative_prompt

    if bindings.settings is not None:
        _patch_settings(
            _node_inputs(document, bindings.settings),
            model,
            request,
            seed=seed,
            count=count,
        )

    for kind, refs in bindings.refs.items():
        for binding in refs:
            inputs = _node_inputs(document, binding.node)
            path = media.reference_path(kind, binding.index)
            inputs[kind] = "" if path is None else str(path)

    area_masks = [binding for binding in bindings.masks if binding.mode == "areas"]
    if area_masks:
        _patch_areas(document, area_masks[0].node, request, media)
    else:
        for binding in bindings.masks:
            path = media.reference_path("mask", binding.index)
            _node_inputs(document, binding.node)[MASK_INPUT] = "" if path is None else str(path)

    frames = request.frame_images if isinstance(request, VideoJobRequest) else ()
    for frame_type, node_id in (("first_frame", bindings.start), ("last_frame", bindings.end)):
        if node_id is None:
            continue

        frame = next((item for item in frames if item.frame_type == frame_type), None)
        path = media.frame_path(frame_type, 1 if frame is None else frame.slot)
        _node_inputs(document, node_id)[FRAME_INPUT] = "" if path is None else str(path)

    _patch_tool_options(document, model, request)
    _node_inputs(document, model.output_node)[OUTPUT_INPUT] = run_id or job_id
    return document
