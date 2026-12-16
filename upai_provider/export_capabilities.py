"""Derive per-model capabilities from the graph and UPAI Limits."""

from collections.abc import Mapping
from dataclasses import dataclass

from .constants import (
    ALLOWED_IMAGE_FORMATS,
    IMAGE_RESOLUTIONS,
    REFERENCE_MAX_BYTES,
    VIDEO_RESOLUTIONS,
)
from .export_capability_limits import (
    _bool,
    _count,
    _duration,
    _frames,
    _inputs,
    _int,
    _number,
    _reference,
    _text,
)
from .export_sizing import (
    aspect_warnings,
    build_sizes,
    override_resolutions,
    override_warnings,
)
from .export_types import ModelGraph
from .protocol import (
    Capabilities,
    CountCapability,
    DurationCapability,
    FrameRule,
    MasksCapability,
    ModelRole,
    PromptCapability,
    ReferenceCapability,
    ReferenceLimit,
    ReferenceLimits,
    ReferencesCapability,
    RestoreCapability,
    ToolOption,
    split_reference_labels,
    validate_reference_label,
)
from .protocol.constants import (
    MASK_AREAS_MAX,
    MASK_MAX_PROMPT_CHARS,
    MASK_TOOLS,
    RESTORE_DESCRIPTION_MAX_CHARS,
    RESTORE_LABEL_MAX_CHARS,
    TOOL_OPTION_CHOICE_PATTERN,
    TOOL_OPTION_CHOICES_MAX,
    TOOL_OPTION_LABEL_MAX_CHARS,
    TOOL_OPTION_NAME_PATTERN,
)
from .protocol.export import intersect_mask_tools

_RESOLUTION_LABELS = {"video": VIDEO_RESOLUTIONS, "image": IMAGE_RESOLUTIONS}
_REFERENCE_LABEL_PREFIX = "prompt_reference_label_"


@dataclass(frozen=True)
class CapabilityResult:
    capabilities: Capabilities
    invalid_reason: str | None
    warnings: tuple[str, ...]


def _filter_resolutions(
    kind: str,
    resolutions: tuple[str, ...],
    warnings: list[str],
    *,
    extra_labels: frozenset[str] = frozenset(),
) -> tuple[str, ...]:
    allowed = _RESOLUTION_LABELS.get(kind, ())
    kept: list[str] = []
    for label in resolutions:
        if label in allowed or label in extra_labels:
            kept.append(label)
        else:
            warnings.append(f"resolution {label} is not a {kind} label")
    return tuple(kept)


def _labels(inputs: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = inputs.get(name)
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(",") if item.strip())

    if isinstance(value, (list, tuple)):
        return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())

    return ()


def _empty_entry_warnings(raw: object, field: str) -> tuple[str, ...]:
    """Warn about an empty entry between commas. An empty value has no entries."""
    if not isinstance(raw, str) or raw == "":
        return ()

    return tuple(f"{field} has an empty entry" for item in raw.split(",") if not item.strip())


def _reference_limits() -> ReferenceLimits:
    return ReferenceLimits(ReferenceLimit(REFERENCE_MAX_BYTES, ALLOWED_IMAGE_FORMATS))


def _has_link(inputs: Mapping[str, object], name: str) -> bool:
    value = inputs.get(name)
    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and isinstance(value[0], str)
        and isinstance(value[1], int)
    )


def _choice_warnings(inputs: Mapping[str, object], name: str, warnings: list[str]) -> None:
    """Warn about the choice entries a saved graph can hold without validation."""
    raw = _text(inputs, "choices")
    choices = _labels(inputs, "choices")
    if raw == "":
        warnings.append(f"tool option {name} choices is empty")
    elif any(not item.strip() for item in raw.split(",")):
        warnings.append(f"tool option {name} choices has an empty entry")

    for choice in choices:
        if TOOL_OPTION_CHOICE_PATTERN.fullmatch(choice) is None:
            warnings.append(
                f"tool option {name} choices entry {choice!r} must match [a-z0-9_]{{1,16}}"
            )
    if len(choices) > TOOL_OPTION_CHOICES_MAX:
        warnings.append(
            f"tool option {name} choices has more than {TOOL_OPTION_CHOICES_MAX} entries"
        )


def _tool_options(
    graph: ModelGraph, invalid: list[str], warnings: list[str]
) -> tuple[ToolOption, ...]:
    options: list[ToolOption] = []
    seen: set[str] = set()
    for node_id in graph.tool_nodes:
        inputs = _inputs(graph.nodes.get(node_id))
        name = _text(inputs, "name").strip()
        if TOOL_OPTION_NAME_PATTERN.fullmatch(name) is None:
            invalid.append(f"tool option {node_id} needs a name matching [a-z_.]{{1,32}}")
            continue
        if name in seen:
            continue
        seen.add(name)

        label = _text(inputs, "label").strip()
        if len(label) > TOOL_OPTION_LABEL_MAX_CHARS:
            invalid.append(
                f"tool option {name} label must be at most {TOOL_OPTION_LABEL_MAX_CHARS} characters"
            )
            continue

        kind = _text(inputs, "kind").strip() or "number"
        if kind == "choice":
            _choice_warnings(inputs, name, warnings)
            choices = _labels(inputs, "choices")
            default = _text(inputs, "default").strip()
            options.append(
                ToolOption(
                    name=name,
                    kind=kind,
                    label=label,
                    default=default if default in choices else (choices[0] if choices else ""),
                    choices=choices,
                )
            )
            continue

        minimum = _number(inputs, "min")
        maximum = _number(inputs, "max")
        step = _number(inputs, "step")
        low = minimum if minimum is not None else 0.0
        high = maximum if maximum is not None else 100.0
        size = step if step is not None else 1.0
        default = _text(inputs, "default").strip()
        options.append(
            ToolOption(
                name=name,
                kind="number",
                label=label,
                default=_number_text(default, low),
                min=low,
                max=high,
                step=size,
            )
        )

    options.sort(key=lambda option: option.name)
    return tuple(options)


def _number_text(text: str, fallback: float) -> str:
    try:
        number = float(text)
    except ValueError:
        number = fallback
    return str(int(number)) if number.is_integer() else repr(number)


def _prompt(graph: ModelGraph, invalid: list[str], warnings: list[str]) -> PromptCapability:
    inputs = _inputs(graph.nodes.get(graph.model_node))
    raw_label = _text(inputs, "prompt_reference_label").strip()
    reference_label: str | None = None
    if raw_label:
        error = validate_reference_label(raw_label)
        if error is not None:
            invalid.append(error)
        else:
            reference_label = raw_label

    raw_labels = {
        key[len(_REFERENCE_LABEL_PREFIX) :]: value.strip()
        for key, value in inputs.items()
        if isinstance(key, str)
        and key.startswith(_REFERENCE_LABEL_PREFIX)
        and isinstance(value, str)
        and value.strip()
    }
    labels, label_warnings, label_errors = split_reference_labels(raw_labels)
    warnings.extend(label_warnings)
    invalid.extend(label_errors)
    reference_labels = labels or None

    if graph.prompt_node is None:
        return PromptCapability(False, 0, reference_label, reference_labels)

    prompt_inputs = _inputs(graph.nodes.get(graph.prompt_node))
    required = _bool(prompt_inputs, "required")
    max_chars = _int(prompt_inputs, "max_chars", 0) or 0
    return PromptCapability(required, max(max_chars, 0), reference_label, reference_labels)


def _settings(
    graph: ModelGraph, warnings: list[str]
) -> tuple[Mapping[str, object], tuple[str, ...], tuple[str, ...], int, str]:
    if graph.settings_node is None:
        return {}, (), (), 16, ""

    inputs = _inputs(graph.nodes.get(graph.settings_node))
    warnings.extend(_empty_entry_warnings(inputs.get("resolutions"), "resolutions"))
    warnings.extend(_empty_entry_warnings(inputs.get("aspect_ratios"), "aspect_ratios"))
    resolutions = _labels(inputs, "resolutions")
    aspect_ratios = _labels(inputs, "aspect_ratios")
    align = _int(inputs, "align", 16) or 16
    overrides = _text(inputs, "size_overrides")
    return inputs, resolutions, aspect_ratios, max(1, align), overrides


def derive_capabilities(
    graph: ModelGraph,
    *,
    role: ModelRole = "generate",
    name: str = "",
    description: str = "",
) -> CapabilityResult:
    """Build capabilities for one model, applying UPAI Limits when wired."""
    invalid: list[str] = []
    warnings: list[str] = []
    limits = _inputs(graph.nodes.get(graph.limits_node)) if graph.limits_node else {}

    settings, resolutions, aspect_ratios, align, overrides = _settings(graph, warnings)
    raw_resolutions = resolutions
    warnings.extend(override_warnings(overrides, raw_resolutions, aspect_ratios, align))
    warnings.extend(aspect_warnings(aspect_ratios, overrides))
    if graph.settings_node is None:
        invalid.append("model has no UPAI Settings node")

    resolutions = _filter_resolutions(
        graph.kind, resolutions, warnings, extra_labels=override_resolutions(overrides)
    )
    if graph.settings_node is not None and not resolutions:
        invalid.append(f"model has no valid {graph.kind} resolution labels")

    if graph.settings_node is not None and not aspect_ratios:
        invalid.append("model has no aspect ratio labels")

    default_resolution = _text(settings, "default_resolution")
    if default_resolution not in resolutions:
        default_resolution = resolutions[0] if resolutions else ""

    default_aspect = _text(settings, "default_aspect_ratio")
    if default_aspect not in aspect_ratios:
        default_aspect = aspect_ratios[0] if aspect_ratios else ""

    refs = graph.refs
    image = _reference(
        "image",
        ReferenceCapability(
            len(refs.get("image", ())), sum(1 for r in refs.get("image", ()) if r.required)
        ),
        limits,
        invalid,
        warnings,
    )
    video = _reference(
        "video",
        ReferenceCapability(
            len(refs.get("video", ())), sum(1 for r in refs.get("video", ()) if r.required)
        ),
        limits,
        invalid,
        warnings,
    )
    audio = _reference(
        "audio",
        ReferenceCapability(
            len(refs.get("audio", ())), sum(1 for r in refs.get("audio", ()) if r.required)
        ),
        limits,
        invalid,
        warnings,
    )

    frames = _frames(graph, limits, invalid)
    seed = graph.settings_node is not None
    duration: DurationCapability | None = None
    fps: float | None = None
    frame_rule: FrameRule | None = None
    count: CountCapability | None = None
    audio_output: bool | None = None
    masks: MasksCapability | None = None
    if graph.masks:
        tools = intersect_mask_tools(graph.masks)
        tools = () if tools == MASK_TOOLS else tools
        if any(binding.mode == "areas" for binding in graph.masks):
            masks = MasksCapability(
                MASK_AREAS_MAX,
                any(binding.required for binding in graph.masks),
                prompts=True,
                areas=True,
                max_prompt_chars=MASK_MAX_PROMPT_CHARS,
                tools=tools,
            )
        else:
            masks = MasksCapability(
                max(binding.index for binding in graph.masks),
                any(binding.required for binding in graph.masks),
                tools=tools,
            )

    restore: RestoreCapability | None = None
    if role == "restore":
        raw_label = _text(settings, "restore_label").strip()
        raw_description = _text(settings, "restore_description").strip()
        label = (raw_label or name)[:RESTORE_LABEL_MAX_CHARS]
        fallback = description.strip() or label
        restore_description = (raw_description or fallback)[:RESTORE_DESCRIPTION_MAX_CHARS]
        restore = RestoreCapability(label=label, description=restore_description)

    if graph.kind == "video":
        duration = _duration(
            DurationCapability(
                min=max(_number(settings, "duration_min", 0.0) or 0.0, 0.0),
                max=max(_number(settings, "duration_max", 0.0) or 0.0, 0.0),
                default=max(_number(settings, "duration_default", 0.0) or 0.0, 0.0),
                step=max(_number(settings, "duration_step", 0.0) or 0.0, 0.0),
            ),
            limits,
            invalid,
            warnings,
        )
        raw_fps = _number(settings, "fps")
        fps = raw_fps if raw_fps and raw_fps > 0 else None
        mod = _int(settings, "frame_mod")
        add = _int(settings, "frame_add")
        if mod is not None and mod > 0:
            frame_rule = FrameRule(mod, max(add or 0, 0))
        output = _inputs(graph.nodes.get(graph.output_node))
        audio_output = _has_link(output, "audio")
        frames = frames if graph.start_node or graph.end_node or limits else None
    else:
        count = CountCapability(max(_int(settings, "count_max", 1) or 1, 1))
        count = _count(count, limits, warnings)
        frames = None

    capabilities = Capabilities(
        prompt=_prompt(graph, invalid, warnings),
        negative_prompt=graph.prompt_negative_used,
        references=ReferencesCapability(image=image, video=video, audio=audio),
        resolutions=resolutions,
        default_resolution=default_resolution,
        aspect_ratios=aspect_ratios,
        default_aspect_ratio=default_aspect,
        sizes=build_sizes(resolutions, aspect_ratios, align, overrides),
        seed=seed,
        reference_limits=_reference_limits(),
        frames=frames,
        duration=duration,
        fps=fps,
        frame_rule=frame_rule,
        audio_output=audio_output,
        count=count,
        masks=masks,
        restore=restore,
        tool_options=_tool_options(graph, invalid, warnings),
    )
    reason = "; ".join(invalid) if invalid else None
    return CapabilityResult(capabilities, reason, tuple(warnings))
