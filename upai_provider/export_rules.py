"""Validate one model graph and collect its UPAI nodes."""

from collections.abc import Mapping

from .constants import (
    NODE_UPAI_AUDIO_REF,
    NODE_UPAI_END_FRAME,
    NODE_UPAI_IMAGE_REF,
    NODE_UPAI_LIMITS,
    NODE_UPAI_MASK,
    NODE_UPAI_PROMPT,
    NODE_UPAI_SETTINGS,
    NODE_UPAI_START_FRAME,
    NODE_UPAI_TOOL_OPTION,
    NODE_UPAI_VIDEO_REF,
)
from .export_graph import (
    _bool,
    _inputs,
    _int,
    _linked_output_used,
    _node,
    _node_class,
    _text,
    ancestor_ids,
    link_nodes,
)
from .export_types import ModelGraph, NodeMap
from .protocol import MaskBinding, RefBinding
from .protocol.constants import MASK_DRAWING_TOOLS, MASK_IMAGE_INDEX_MAX, MASK_INDEX_MAX, MASK_TOOLS
from .protocol.export import intersect_mask_tools
from .protocol.shapes import ModelKind, ModelRole

_REF_CLASSES = {
    NODE_UPAI_IMAGE_REF: "image",
    NODE_UPAI_VIDEO_REF: "video",
    NODE_UPAI_AUDIO_REF: "audio",
}


def _enabled_tools(inputs: Mapping[str, object]) -> tuple[str, ...]:
    return tuple(tool for tool in MASK_TOOLS if inputs.get(f"tool_{tool}") is not False)


def model_graph(
    node_map: NodeMap,
    *,
    model_node: str,
    kind: ModelKind,
    output_node: str,
    role: ModelRole = "generate",
) -> tuple[ModelGraph, list[str]]:
    """Build the graph for one model and list its issues."""
    invalid: list[str] = []
    if role == "segment" and kind != "image":
        invalid.append("segment models must be image kind")

    output = _node(node_map, output_node)
    model = _node(node_map, model_node)
    members = ancestor_ids(node_map, output_node if output is not None else model_node)

    prompts = sorted(
        node_id for node_id in members if _node_class(node_map.get(node_id)) == NODE_UPAI_PROMPT
    )
    settings = sorted(
        node_id for node_id in members if _node_class(node_map.get(node_id)) == NODE_UPAI_SETTINGS
    )
    starts = sorted(
        node_id
        for node_id in members
        if _node_class(node_map.get(node_id)) == NODE_UPAI_START_FRAME
    )
    ends = sorted(
        node_id for node_id in members if _node_class(node_map.get(node_id)) == NODE_UPAI_END_FRAME
    )

    for label, found in (
        ("UPAI Prompt", prompts),
        ("UPAI Settings", settings),
        ("UPAI Start Frame", starts),
        ("UPAI End Frame", ends),
    ):
        if len(found) > 1:
            invalid.append(f"model has more than one {label} node")

    refs: dict[str, list[RefBinding]] = {"image": [], "video": [], "audio": []}
    for node_id in sorted(members):
        kind_name = _REF_CLASSES.get(_node_class(node_map.get(node_id)) or "")
        if kind_name is None:
            continue

        inputs = _inputs(node_map.get(node_id))
        index = _int(inputs, "index")
        if index is None or not 1 <= index <= 16:
            invalid.append(f"{kind_name} reference {node_id} needs an index from 1 to 16")
            index = 0

        refs[kind_name].append(RefBinding(node_id, index, _bool(inputs, "required")))

    for kind_name, bindings in refs.items():
        indexes = sorted(binding.index for binding in bindings)
        expected = list(range(1, len(indexes) + 1))
        if indexes != expected:
            invalid.append(f"{kind_name} reference indexes must be unique and contiguous from 1")

    masks: list[MaskBinding] = []
    for node_id in sorted(members):
        if _node_class(node_map.get(node_id)) != NODE_UPAI_MASK:
            continue

        inputs = _inputs(node_map.get(node_id))
        index = _int(inputs, "index")
        if index is None or not 1 <= index <= MASK_INDEX_MAX:
            invalid.append(f"mask node {node_id} needs an index from 1 to {MASK_INDEX_MAX}")
            index = 1

        image_index = _int(inputs, "image_index") or 1
        if not 1 <= image_index <= MASK_IMAGE_INDEX_MAX:
            invalid.append(
                f"mask node {node_id} needs an image_index from 1 to {MASK_IMAGE_INDEX_MAX}"
            )
            image_index = 1

        masks.append(
            MaskBinding(
                node_id,
                index,
                image_index,
                _bool(inputs, "required"),
                _text(inputs, "mode") or "single",
                _enabled_tools(inputs),
            )
        )

    mask_indexes = sorted(binding.index for binding in masks)
    if mask_indexes != list(range(1, len(mask_indexes) + 1)):
        invalid.append("mask indexes must be unique and contiguous from 1")

    area_masks = [binding for binding in masks if binding.mode == "areas"]
    single_masks = [binding for binding in masks if binding.mode != "areas"]
    if len(area_masks) > 1:
        invalid.append("Use one UPAI Mask in areas mode per workflow.")
    elif area_masks and single_masks:
        invalid.append("Use one mask mode per workflow.")

    if masks and not any(tool in MASK_DRAWING_TOOLS for tool in intersect_mask_tools(tuple(masks))):
        invalid.append("Enable at least one drawing tool on UPAI Mask")

    tool_nodes = tuple(
        sorted(
            node_id
            for node_id in members
            if _node_class(node_map.get(node_id)) == NODE_UPAI_TOOL_OPTION
        )
    )
    if role == "generate" and tool_nodes:
        invalid.append("tool options are only allowed on tool roles")
    names = [_text(_inputs(node_map.get(node_id)), "name").strip() for node_id in tool_nodes]
    if len(names) != len(set(names)):
        invalid.append("tool option names must be unique")

    if role == "clean_up":
        invalid.extend(_clean_up_issues(refs["image"], masks))
    else:
        invalid.extend(_ref_role_issues(role, refs))

    limits_sources = link_nodes(_inputs(model).get("limits"), set(node_map))
    limits_node: str | None = None
    if len(limits_sources) > 1:
        invalid.append("model has more than one UPAI Limits node")
    elif limits_sources:
        limits_node = limits_sources[0]
        if _node_class(node_map.get(limits_node)) != NODE_UPAI_LIMITS:
            invalid.append("model limits input is not a UPAI Limits node")
            limits_node = None

    prompt_node = prompts[0] if prompts else None
    negative_used = False
    if prompt_node is not None:
        negative_used = _linked_output_used(node_map, members, prompt_node, 1)

    start_node = starts[0] if starts else None
    end_node = ends[0] if ends else None
    refs_tuple = {name: tuple(items) for name, items in refs.items()}

    graph = ModelGraph(
        model_node=model_node,
        kind=kind,
        output_node=output_node,
        prompt_node=prompt_node,
        settings_node=settings[0] if settings else None,
        start_node=start_node,
        end_node=end_node,
        limits_node=limits_node,
        refs=refs_tuple,
        prompt_negative_used=negative_used,
        nodes=node_map,
        masks=tuple(masks),
        tool_nodes=tool_nodes,
    )

    output_inputs = _inputs(output)
    if kind == "image":
        if refs["video"] or refs["audio"]:
            invalid.append("image models cannot have video or audio references")
        if not link_nodes(output_inputs.get("images"), set(node_map)):
            invalid.append("image model output needs an image input")
    elif not (
        link_nodes(output_inputs.get("video"), set(node_map))
        or link_nodes(output_inputs.get("images"), set(node_map))
    ):
        invalid.append("video model output needs a video or image input")

    return graph, invalid


_REF_ROLE_RULES: dict[str, tuple[str, str]] = {
    "restore": ("image", "restore needs one Image Ref at slot 1 with required on"),
    "blur_background": (
        "image",
        "blur_background needs one Image Ref at slot 1 with required on",
    ),
    "interpolate": ("video", "interpolate needs one Video Ref at slot 1 with required on"),
}


def _ref_role_issues(role: ModelRole, refs: Mapping[str, list[RefBinding]]) -> list[str]:
    rule = _REF_ROLE_RULES.get(role)
    if rule is None:
        return []

    kind, message = rule
    bound = [ref for ref in refs[kind] if ref.index == 1 and ref.required]
    return [] if len(bound) == 1 else [message]


def _clean_up_issues(refs: list[RefBinding], masks: list[MaskBinding]) -> list[str]:
    issues: list[str] = []
    bound_refs = [ref for ref in refs if ref.index == 1 and ref.required]
    if len(bound_refs) != 1:
        issues.append("clean_up needs one Image Ref at slot 1 with required on")

    if not masks:
        issues.append("clean_up needs one UPAI Mask in single mode")
        return issues

    if len(masks) > 1:
        issues.append("clean_up needs exactly one UPAI Mask")
        return issues

    mask = masks[0]
    if mask.mode != "single":
        issues.append("clean_up needs one UPAI Mask in single mode")
    if not mask.required:
        issues.append("clean_up needs the UPAI Mask with required on")
    if mask.image_index != 1:
        issues.append("clean_up needs the UPAI Mask bound to image 1")

    return issues
