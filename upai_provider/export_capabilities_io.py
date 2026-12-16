"""Encode and decode capability objects in the stored export shape."""

import logging

from .constants import ALLOWED_IMAGE_FORMATS
from .export_fields import (
    _bool,
    _float,
    _int,
    _obj,
    _optional_str,
    _optional_strings,
    _str,
    _string_map,
    _strings,
)
from .protocol import (
    Capabilities,
    CountCapability,
    DurationCapability,
    FrameRule,
    FramesCapability,
    MasksCapability,
    PromptCapability,
    ReferenceCapability,
    ReferenceLimit,
    ReferenceLimits,
    ReferencesCapability,
    RestoreCapability,
    ToolOption,
    capabilities_to_wire,
    split_reference_labels,
)
from .protocol.constants import MASK_TOOLS

logger = logging.getLogger(__name__)

_REF_KINDS = ("image", "video", "audio")


def capabilities_to_data(capabilities: Capabilities) -> dict[str, object]:
    """Encode capabilities in the stored export shape via the wire serializer."""
    return capabilities_to_wire(capabilities)


def _tool_options_from_data(value: object) -> tuple[ToolOption, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValueError("capabilities.tool_options must be a list")

    options: list[ToolOption] = []
    for index, raw in enumerate(value):
        field = f"capabilities.tool_options[{index}]"
        entry = _obj(raw, field)
        options.append(
            ToolOption(
                name=_str(entry, "name"),
                kind=_str(entry, "kind"),
                label=_str(entry, "label"),
                default=_str(entry, "default"),
                min=_float(entry, "min") if entry.get("min") is not None else None,
                max=_float(entry, "max") if entry.get("max") is not None else None,
                step=_float(entry, "step") if entry.get("step") is not None else None,
                choices=_strings(entry.get("choices"), f"{field}.choices")
                if entry.get("choices") is not None
                else None,
            )
        )

    return tuple(options)


def _filter_mask_tools(tools: tuple[str, ...], export_id: str) -> tuple[str, ...]:
    known = set(MASK_TOOLS)
    dropped = [tool for tool in tools if tool not in known]
    kept = {tool for tool in tools if tool in known}
    if dropped:
        logger.debug("export %s dropped unknown mask tools %s", export_id, dropped)

    return tuple(tool for tool in MASK_TOOLS if tool in kept)


def capabilities_from_data(value: object, *, export_id: str = "") -> Capabilities:
    obj = _obj(value, "capabilities")
    prompt = _obj(obj.get("prompt"), "capabilities.prompt")
    refs = _obj(obj.get("references"), "capabilities.references")
    limits = _obj(obj.get("reference_limits"), "capabilities.reference_limits")
    image_limit = _obj(limits.get("image"), "capabilities.reference_limits.image")
    sizes = _obj(obj.get("sizes"), "capabilities.sizes")

    references = {
        name: ReferenceCapability(
            _int(_obj(refs.get(name), f"capabilities.references.{name}"), "max"),
            _int(_obj(refs.get(name), f"capabilities.references.{name}"), "required"),
        )
        for name in _REF_KINDS
    }

    frames = None
    if obj.get("frames") is not None:
        frames_obj = _obj(obj.get("frames"), "capabilities.frames")
        frames = FramesCapability(
            _bool(frames_obj, "start"),
            _bool(frames_obj, "end"),
            _bool(frames_obj, "start_required"),
            _bool(frames_obj, "end_required"),
        )

    duration = None
    if obj.get("duration") is not None:
        duration_obj = _obj(obj.get("duration"), "capabilities.duration")
        duration = DurationCapability(
            _float(duration_obj, "min"),
            _float(duration_obj, "max"),
            _float(duration_obj, "default"),
            _float(duration_obj, "step"),
        )

    frame_rule = None
    if obj.get("frame_rule") is not None:
        rule_obj = _obj(obj.get("frame_rule"), "capabilities.frame_rule")
        frame_rule = FrameRule(_int(rule_obj, "mod"), _int(rule_obj, "add"))

    count = None
    if obj.get("count") is not None:
        count = CountCapability(_int(_obj(obj.get("count"), "capabilities.count"), "max"))

    masks = None
    if obj.get("masks") is not None:
        masks_obj = _obj(obj.get("masks"), "capabilities.masks")
        masks = MasksCapability(
            _int(masks_obj, "max"),
            _bool(masks_obj, "required"),
            _bool(masks_obj, "prompts"),
            _bool(masks_obj, "areas"),
            _int(masks_obj, "max_prompt_chars")
            if masks_obj.get("max_prompt_chars") is not None
            else None,
            tools=_filter_mask_tools(_optional_strings(masks_obj, "tools"), export_id),
        )

    restore = None
    if obj.get("restore") is not None:
        restore_obj = _obj(obj.get("restore"), "capabilities.restore")
        restore = RestoreCapability(
            label=_str(restore_obj, "label"),
            description=_optional_str(restore_obj, "description"),
        )

    fps = _float(obj, "fps") if obj.get("fps") is not None else None
    audio_output = _bool(obj, "audio_output") if obj.get("audio_output") is not None else None

    reference_labels, label_warnings, label_errors = split_reference_labels(
        prompt.get("reference_labels")
    )
    for message in (*label_warnings, *label_errors):
        logger.warning(message)

    return Capabilities(
        prompt=PromptCapability(
            _bool(prompt, "required"),
            _int(prompt, "max_chars"),
            _optional_str(prompt, "reference_label"),
            reference_labels or None,
        ),
        negative_prompt=_bool(obj, "negative_prompt"),
        references=ReferencesCapability(
            image=references["image"], video=references["video"], audio=references["audio"]
        ),
        resolutions=_strings(obj.get("resolutions"), "capabilities.resolutions"),
        default_resolution=_str(obj, "default_resolution"),
        aspect_ratios=_strings(obj.get("aspect_ratios"), "capabilities.aspect_ratios"),
        default_aspect_ratio=_str(obj, "default_aspect_ratio"),
        sizes={key: _string_map(row, f"capabilities.sizes.{key}") for key, row in sizes.items()},
        seed=_bool(obj, "seed"),
        reference_limits=ReferenceLimits(
            ReferenceLimit(
                _int(image_limit, "max_bytes"),
                _strings(image_limit.get("formats"), "formats")
                if image_limit.get("formats") is not None
                else ALLOWED_IMAGE_FORMATS,
            )
        ),
        frames=frames,
        duration=duration,
        fps=fps,
        frame_rule=frame_rule,
        audio_output=audio_output,
        count=count,
        masks=masks,
        restore=restore,
        tool_options=_tool_options_from_data(obj.get("tool_options")),
    )
