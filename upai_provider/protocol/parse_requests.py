"""Parsers for incoming job request bodies."""

from .constants import MASK_IMAGE_INDEX_MAX, MASK_INDEX_MAX
from .ids import SHA256_PATTERN
from .parse_common import (
    _int,
    _object,
    _optional_int,
    _optional_number,
    _optional_str,
    _parse_frame_images,
    _parse_input_references,
    _raise,
    _required_str,
    _str,
)
from .shapes import ImageJobRequest, MaskRequest, VideoJobRequest


def _parse_masks(value: object) -> tuple[MaskRequest, ...]:
    if value is None:
        return ()

    if not isinstance(value, list):
        _raise("masks", "masks must be a list")

    items: list[MaskRequest] = []
    for position, raw in enumerate(value):
        field = f"masks[{position}]"
        entry = _object(raw, field)
        if "index" not in entry:
            _raise(f"{field}.index", f"{field}.index is required")
        if "url" not in entry:
            _raise(f"{field}.url", f"{field}.url is required")

        url = _str(entry.get("url"), f"{field}.url")
        if not url.startswith("upai-upload:") or not SHA256_PATTERN.match(
            url.removeprefix("upai-upload:")
        ):
            _raise(f"{field}.url", "unsupported media URL")

        items.append(
            MaskRequest(
                index=_int(entry.get("index"), f"{field}.index", minimum=1, maximum=MASK_INDEX_MAX),
                image_index=_optional_int(
                    entry,
                    "image_index",
                    minimum=1,
                    maximum=MASK_IMAGE_INDEX_MAX,
                )
                or 1,
                url=url,
                prompt=_optional_str(entry, "prompt"),
                ref_index=_optional_int(entry, "ref_index"),
            )
        )

    return tuple(items)


def _parse_tool_options(value: object) -> dict[str, float | str]:
    if value is None:
        return {}

    entry = _object(value, "tool_options")
    options: dict[str, float | str] = {}
    for name, raw in entry.items():
        field = f"tool_options.{name}"
        if isinstance(raw, bool):
            _raise(field, f"{field} must be a number or string")
        if isinstance(raw, (int, float)):
            options[name] = float(raw)
        elif isinstance(raw, str):
            options[name] = raw
        else:
            _raise(field, f"{field} must be a number or string")

    return options


def parse_video_job_request(raw: object) -> VideoJobRequest:
    """Parse a POST /videos body."""
    obj = _object(raw, "body")
    return VideoJobRequest(
        model=_required_str(obj, "model"),
        prompt=_required_str(obj, "prompt"),
        negative_prompt=_optional_str(obj, "negative_prompt"),
        duration=_optional_number(obj, "duration", positive=True),
        resolution=_optional_str(obj, "resolution"),
        aspect_ratio=_optional_str(obj, "aspect_ratio"),
        seed=_optional_int(obj, "seed", minimum=0, maximum=2**31 - 1),
        frame_images=_parse_frame_images(obj.get("frame_images")),
        input_references=_parse_input_references(obj.get("input_references")),
        masks=_parse_masks(obj.get("masks")),
        tool_options=_parse_tool_options(obj.get("tool_options")),
    )


def parse_image_job_request(raw: object) -> ImageJobRequest:
    """Parse a POST /images or /images/jobs body."""
    obj = _object(raw, "body")
    return ImageJobRequest(
        model=_required_str(obj, "model"),
        prompt=_optional_str(obj, "prompt") or "",
        negative_prompt=_optional_str(obj, "negative_prompt"),
        n=_optional_int(obj, "n", minimum=0),
        resolution=_optional_str(obj, "resolution"),
        aspect_ratio=_optional_str(obj, "aspect_ratio"),
        seed=_optional_int(obj, "seed", minimum=0, maximum=2**31 - 1),
        input_references=_parse_input_references(obj.get("input_references"), images_only=True),
        masks=_parse_masks(obj.get("masks")),
        tool_options=_parse_tool_options(obj.get("tool_options")),
    )
