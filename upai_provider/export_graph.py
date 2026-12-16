"""Walk an API prompt into models, bindings and capabilities."""

import re
from collections.abc import Iterator, Mapping
from pathlib import PurePosixPath
from typing import cast

from .constants import NODE_UPAI_MASK, NODE_UPAI_MODEL, NODE_UPAI_OUTPUT
from .export_capabilities import derive_capabilities
from .export_types import ExportBuild, NodeMap
from .protocol import MODEL_ROLES, Export, ExportModel, ModelBinding
from .protocol.ids import MODEL_ID_PATTERN
from .protocol.shapes import ModelKind, ModelRole


def slugify(text: str) -> str:
    """Return a protocol-safe id derived from text."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug[:64] or "workflow"


def _node(node_map: NodeMap, node_id: str | None) -> Mapping[str, object] | None:
    if node_id is None:
        return None

    return node_map.get(node_id)


def _inputs(node: object) -> Mapping[str, object]:
    if not isinstance(node, dict):
        return {}

    value = node.get("inputs")
    return value if isinstance(value, dict) else {}


def _node_class(node: object) -> str | None:
    if not isinstance(node, dict):
        return None

    value = node.get("class_type")
    return value if isinstance(value, str) else None


def _text(inputs: Mapping[str, object], name: str) -> str:
    value = inputs.get(name)
    return value if isinstance(value, str) else ""


def _int(inputs: Mapping[str, object], name: str) -> int | None:
    value = inputs.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        return None

    return value


def _float(inputs: Mapping[str, object], name: str) -> float:
    value = inputs.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0

    return float(value)


def _bool(inputs: Mapping[str, object], name: str) -> bool:
    value = inputs.get(name)
    return value if isinstance(value, bool) else False


def _pairs(value: object, node_ids: set[str]) -> Iterator[tuple[str, int]]:
    if not isinstance(value, (list, tuple)):
        return

    if (
        len(value) == 2
        and isinstance(value[0], str)
        and value[0] in node_ids
        and isinstance(value[1], int)
        and not isinstance(value[1], bool)
    ):
        yield value[0], value[1]
        return

    for item in value:
        yield from _pairs(item, node_ids)


def link_nodes(value: object, node_ids: set[str]) -> tuple[str, ...]:
    """Return node ids referenced by an input value."""
    return tuple(node for node, _ in _pairs(value, node_ids))


def _linked_output_used(node_map: NodeMap, node_ids: set[str], source: str, slot: int) -> bool:
    for node_id in node_ids:
        for value in _inputs(node_map.get(node_id)).values():
            if (source, slot) in _pairs(value, set(node_map)):
                return True

    return False


def ancestor_ids(node_map: Mapping[str, object], start: str | None) -> set[str]:
    """Return the node ids reachable from start through input links."""
    if start is None or start not in node_map:
        return set()

    seen: set[str] = set()
    pending = [start]
    node_ids = set(node_map)
    while pending:
        current = pending.pop()
        if current in seen:
            continue

        seen.add(current)
        for value in _inputs(node_map.get(current)).values():
            pending.extend(source for source in link_nodes(value, node_ids) if source not in seen)

    return seen


def _enabled(inputs: Mapping[str, object]) -> bool:
    value = inputs.get("enabled")
    return value if isinstance(value, bool) else True


def _workflow_meta(source: str) -> tuple[str, str]:
    stem = PurePosixPath(source).stem
    return slugify(stem), stem


def _kind(value: str) -> ModelKind | None:
    return cast(ModelKind, value) if value in ("video", "image") else None


def _role(value: str) -> ModelRole | None:
    return cast(ModelRole, value) if value in MODEL_ROLES else None


# Commit 6a2a4f9 made late inputs optional, so ComfyUI builds widgets required first.
_MASK_WIDGETS = (
    "index",
    "image_index",
    "required",
    "invert",
    "grow",
    "blur",
    "mask",
    "mode",
    "ref_size",
    "area_strength",
    "area_bounds",
    "upai_areas",
    "tool_brush",
    "tool_segment",
    "tool_ellipse",
    "tool_rect",
    "tool_eraser",
    "tool_invert",
    "tool_refine",
)
_MASK_DEFAULTS: dict[str, object] = {
    "mode": "single",
    "ref_size": 1024,
    "area_strength": 1.0,
    "area_bounds": "default",
    "upai_areas": "",
    "tool_brush": True,
    "tool_segment": True,
    "tool_ellipse": True,
    "tool_rect": True,
    "tool_eraser": True,
    "tool_invert": True,
    "tool_refine": True,
}
_MODEL_WIDGETS = (
    "id",
    "name",
    "description",
    "kind",
    "enabled",
    "price_per_run_usd",
    "role",
    "prompt_reference_label",
    "prompt_reference_label_image",
    "prompt_reference_label_video",
    "prompt_reference_label_audio",
)
_MODEL_DEFAULTS: dict[str, object] = {
    "id": "",
    "name": "",
    "description": "",
    "kind": "",
    "enabled": True,
    "price_per_run_usd": 0.0,
    "role": "generate",
    "prompt_reference_label": "",
    "prompt_reference_label_image": "",
    "prompt_reference_label_video": "",
    "prompt_reference_label_audio": "",
}
_OUTPUT_WIDGETS = ("format", "crf", "preview", "upai_job", "mask_output", "fps")
_OUTPUT_DEFAULTS: dict[str, object] = {
    "format": "png",
    "crf": 0,
    "preview": True,
    "upai_job": "",
    "mask_output": False,
    "fps": 24.0,
}


def _widget_values(
    inputs: Mapping[str, object], names: tuple[str, ...], defaults: Mapping[str, object]
) -> list[object]:
    return [inputs.get(name, defaults.get(name)) for name in names]


def _merge_widgets(
    inputs: Mapping[str, object], names: tuple[str, ...], values: list[object]
) -> Mapping[str, object]:
    merged = dict(inputs)
    merged.update(zip(names, values, strict=True))
    return merged


def _is_role(value: object) -> bool:
    return isinstance(value, str) and value in MODEL_ROLES


def _normalize_mask(inputs: Mapping[str, object]) -> Mapping[str, object]:
    if inputs.get("index") not in ("single", "areas"):
        return inputs

    values = _widget_values(inputs, _MASK_WIDGETS, _MASK_DEFAULTS)
    repaired = [
        values[1],
        values[2],
        values[3],
        values[4],
        values[5],
        values[6],
        values[7],
        values[0],
        *values[8:],
    ]
    return _merge_widgets(inputs, _MASK_WIDGETS, repaired)


def _normalize_model(inputs: Mapping[str, object]) -> Mapping[str, object]:
    values = _widget_values(inputs, _MODEL_WIDGETS, _MODEL_DEFAULTS)
    if _is_role(values[6]):
        return inputs
    if not any(_is_role(value) for index, value in enumerate(values) if index != 6):
        return inputs

    repaired = [
        values[0],
        values[1],
        values[2],
        values[3],
        values[5],
        values[6],
        values[4],
        *values[7:],
    ]
    return _merge_widgets(inputs, _MODEL_WIDGETS, repaired)


def _normalize_output(inputs: Mapping[str, object]) -> Mapping[str, object]:
    values = _widget_values(inputs, _OUTPUT_WIDGETS, _OUTPUT_DEFAULTS)
    if isinstance(values[4], bool):
        return inputs
    if not any(isinstance(value, bool) for index, value in enumerate(values) if index != 4):
        return inputs

    repaired = [values[1], values[2], values[3], values[4], values[0], values[5]]
    return _merge_widgets(inputs, _OUTPUT_WIDGETS, repaired)


def _normalize_inputs(class_type: str | None, inputs: Mapping[str, object]) -> Mapping[str, object]:
    if class_type == NODE_UPAI_MASK:
        return _normalize_mask(inputs)
    if class_type == NODE_UPAI_MODEL:
        return _normalize_model(inputs)
    if class_type == NODE_UPAI_OUTPUT:
        return _normalize_output(inputs)
    return inputs


_MEDIA_ROLE_KINDS = ("upscale", "remove_background", "interpolate")
_ROLE_KINDS: dict[str, tuple[ModelKind, ModelKind]] = {
    "segment": ("image", "image"),
    "clean_up": ("image", "image"),
    "restore": ("image", "image"),
    "blur_background": ("image", "image"),
}


def derive_export(
    *,
    source: str,
    prompt: Mapping[str, object],
    source_mtime: float,
    exported_at: str,
    comfy_version: str,
) -> ExportBuild:
    """Derive one export from the API prompt produced by graphToPrompt."""
    from .export_rules import model_graph

    normalized_prompt: dict[str, object] = dict(prompt)
    node_map: dict[str, Mapping[str, object]] = {}
    for node_id, node in prompt.items():
        if not isinstance(node, dict):
            continue

        raw_inputs = _inputs(node)
        node_inputs = _normalize_inputs(_node_class(node), raw_inputs)
        current: object = node
        if node_inputs is not raw_inputs:
            current = {**node, "inputs": node_inputs}
            normalized_prompt[str(node_id)] = current
        node_map[str(node_id)] = cast(Mapping[str, object], current)
    workflow_id, workflow_name = _workflow_meta(source)
    node_ids = set(node_map)
    model_nodes = sorted(
        node_id for node_id in node_ids if _node_class(node_map.get(node_id)) == NODE_UPAI_MODEL
    )
    output_nodes = sorted(
        node_id for node_id in node_ids if _node_class(node_map.get(node_id)) == NODE_UPAI_OUTPUT
    )

    workflow_errors: list[str] = []
    if not model_nodes:
        workflow_errors.append("no UPAI Model node found")

    outputs_by_model: dict[str, list[str]] = {}
    for output_node in output_nodes:
        sources = link_nodes(_inputs(node_map.get(output_node)).get("model"), node_ids)
        if len(sources) != 1 or _node_class(node_map.get(sources[0])) != NODE_UPAI_MODEL:
            workflow_errors.append(f"output {output_node} is not connected to a UPAI Model node")
            continue

        outputs_by_model.setdefault(sources[0], []).append(output_node)

    models: list[ExportModel] = []
    invalid_reasons: dict[str, str] = {}
    seen_models: set[str] = set()
    warnings: list[str] = []

    for model_node in model_nodes:
        inputs = _inputs(node_map.get(model_node))
        raw_id = _text(inputs, "id")
        name = _text(inputs, "name")
        description = _text(inputs, "description")
        raw_kind = _text(inputs, "kind")
        kind = _kind(raw_kind) or "video"
        raw_role = _text(inputs, "role") or "generate"
        role = _role(raw_role) or "generate"
        price = _float(inputs, "price_per_run_usd")

        if raw_id:
            candidate = raw_id
        elif name.strip():
            candidate = slugify(name)
        else:
            candidate = workflow_id
        model_id = candidate if MODEL_ID_PATTERN.match(candidate) else slugify(candidate)
        issues: list[str] = []
        if model_id != candidate:
            issues.append(f"model id {candidate!r} is not a valid slug")

        if _kind(raw_kind) is None:
            issues.append(f"model {model_id} has an unknown kind")

        if _role(raw_role) is None:
            issues.append(f"model {model_id} has an unknown role {raw_role!r}")

        outputs = sorted(outputs_by_model.get(model_node, ()))
        if not outputs:
            issues.append("model has no UPAI Output node")
        elif len(outputs) > 1:
            issues.append("model connects to more than one UPAI Output node")

        output_node = outputs[0] if outputs else ""
        graph, graph_issues = model_graph(
            node_map,
            model_node=model_node,
            kind=kind,
            output_node=output_node,
            role=role,
        )
        issues.extend(graph_issues)
        result = derive_capabilities(
            graph, role=role, name=name or model_id, description=description
        )
        if result.invalid_reason:
            issues.append(result.invalid_reason)
        warnings.extend(result.warnings)
        kinds = (kind, kind) if role in _MEDIA_ROLE_KINDS else _ROLE_KINDS.get(role)

        bindings = ModelBinding(
            workflow=model_node,
            prompt=graph.prompt_node,
            settings=graph.settings_node,
            output=output_node,
            start=graph.start_node,
            end=graph.end_node,
            refs=graph.refs,
            masks=graph.masks,
        )
        model = ExportModel(
            model_id=model_id,
            name=name or model_id,
            description=description,
            kind=kind,
            enabled=_enabled(inputs),
            output_node=output_node,
            bindings=bindings,
            capabilities=result.capabilities,
            price_per_run_usd=price,
            role=role,
            input_kind=kinds[0] if kinds else None,
            output_kind=kinds[1] if kinds else None,
        )

        if model_id in seen_models:
            invalid_reasons[model_id] = _join(
                invalid_reasons.get(model_id, ""), "model id is not unique"
            )
            continue

        seen_models.add(model_id)
        if issues:
            invalid_reasons[model_id] = "; ".join(issues)
        models.append(model)

    export = Export(
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        source=source,
        source_mtime=source_mtime,
        exported_at=exported_at,
        comfy_version=comfy_version,
        models=tuple(models),
        prompt=normalized_prompt,
    )
    return ExportBuild(export, invalid_reasons, tuple(warnings), tuple(workflow_errors))


def _join(first: str, second: str) -> str:
    return f"{first}; {second}" if first else second
