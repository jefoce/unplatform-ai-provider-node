"""Capability and request validation for the upai/1 protocol. No ComfyUI imports."""

import asyncio
import base64
import binascii
import io
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from aiohttp import web
from PIL import Image, ImageOps, UnidentifiedImageError

from .media_sniff import detect_image_format, normalize_image_format
from .protocol import (
    Capabilities,
    FrameImage,
    InputReference,
    MaskRequest,
    ProtocolError,
    ReferenceCapability,
    ReferenceLimit,
    Upload,
)
from .protocol.constants import (
    MASK_AREAS_MAX,
    MASK_MAX_BYTES,
    MASK_MAX_PIXELS,
    MASK_MAX_PROMPT_CHARS,
)

_SNIFF_BYTES = 16
MASK_MODES = ("L", "1", "LA")


class _UploadLookup(Protocol):
    """Minimal upload store surface used to read reference files."""

    def head(self, sha256: str) -> Upload | None: ...

    async def head_async(self, sha256: str) -> Upload | None: ...

    def path(self, sha256: str) -> Path | None: ...


async def read_json(request: web.Request) -> object:
    """Parse the request body as JSON or raise a protocol error."""
    try:
        return await request.json()
    except (ValueError, UnicodeDecodeError) as exc:
        raise ProtocolError(
            "invalid_request",
            "body must be valid JSON",
            details={"field": "body"},
        ) from exc


def validate_prompt(prompt: str, capabilities: Capabilities) -> None:
    """Check prompt presence and length against model capabilities."""
    if not prompt and capabilities.prompt.required:
        raise ProtocolError(
            "invalid_request",
            "prompt is required",
            details={"field": "prompt"},
        )

    if len(prompt) > capabilities.prompt.max_chars:
        raise ProtocolError(
            "invalid_request",
            f"prompt exceeds {capabilities.prompt.max_chars} characters",
            details={"field": "prompt"},
        )


def validate_negative_prompt(negative_prompt: str | None, capabilities: Capabilities) -> None:
    """Reject a negative prompt when the model has no wired negative input."""
    if negative_prompt and not capabilities.negative_prompt:
        raise ProtocolError(
            "invalid_request",
            "model does not accept a negative prompt",
            details={"field": "negative_prompt"},
        )


def validate_seed(seed: int | None, capabilities: Capabilities) -> None:
    """Reject a seed when the model does not accept one."""
    if seed is not None and not capabilities.seed:
        raise ProtocolError(
            "invalid_request",
            "model does not accept a seed",
            details={"field": "seed"},
        )


def validate_tool_options(provided: Mapping[str, float | str], capabilities: Capabilities) -> None:
    """Validate provided tool values against the model capability. Defaults fill the rest."""
    if not provided or not capabilities.tool_options:
        return

    options = {option.name: option for option in capabilities.tool_options}
    for name, raw in provided.items():
        field = f"tool_options.{name}"
        option = options.get(name)
        if option is None:
            raise ProtocolError(
                "invalid_request",
                f"unknown tool option {name}",
                details={"field": field},
            )

        if option.kind == "choice":
            choices = option.choices or ()
            if not isinstance(raw, str) or raw not in choices:
                raise ProtocolError(
                    "invalid_request",
                    f"{name} must be one of {', '.join(choices)}",
                    details={"field": field},
                )
            continue

        number = _tool_number(raw)
        if number is None:
            raise ProtocolError(
                "invalid_request",
                f"{name} must be a number",
                details={"field": field},
            )
        if option.min is not None and number < option.min:
            raise ProtocolError(
                "invalid_request",
                f"{name} must be between {option.min} and {option.max}",
                details={"field": field},
            )
        if option.max is not None and number > option.max:
            raise ProtocolError(
                "invalid_request",
                f"{name} must be between {option.min} and {option.max}",
                details={"field": field},
            )
        if option.step is not None and option.step > 0:
            steps = (number - (option.min or 0.0)) / option.step
            if abs(steps - round(steps)) > 1e-6:
                raise ProtocolError(
                    "invalid_request",
                    f"{name} must be a multiple of {option.step}",
                    details={"field": field},
                )


def _tool_number(value: float | str) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None

    return number if math.isfinite(number) else None


def validate_resolution_and_aspect(
    capabilities: Capabilities, *, resolution: str | None, aspect_ratio: str | None
) -> None:
    """Check requested resolution and aspect ratio against capabilities."""
    chosen_resolution = capabilities.default_resolution if resolution is None else resolution
    if chosen_resolution not in capabilities.resolutions:
        raise ProtocolError(
            "invalid_request",
            "resolution is not supported",
            details={"field": "resolution"},
        )

    chosen_aspect = capabilities.default_aspect_ratio if aspect_ratio is None else aspect_ratio
    if chosen_aspect not in capabilities.aspect_ratios:
        raise ProtocolError(
            "invalid_request",
            "aspect_ratio is not supported",
            details={"field": "aspect_ratio"},
        )


def reference_count(references: tuple[InputReference, ...], kind: str) -> int:
    """Count references of one kind."""
    return sum(1 for reference in references if reference.kind == kind)


def _check_reference_kind(
    references: tuple[InputReference, ...],
    kind: str,
    capability: ReferenceCapability,
    field: str,
) -> None:
    """Check one reference kind against its capability bounds."""
    count = reference_count(references, kind)
    if count < capability.required or count > capability.max:
        raise ProtocolError(
            "invalid_request",
            f"{kind} references must be between {capability.required} and {capability.max}",
            details={"field": field},
        )


def check_references(
    references: tuple[InputReference, ...],
    capabilities: Capabilities,
    field: str = "input_references",
) -> None:
    """Check every reference kind against its capability bounds."""
    for kind, capability in (
        ("image", capabilities.references.image),
        ("video", capabilities.references.video),
        ("audio", capabilities.references.audio),
    ):
        _check_reference_kind(references, kind, capability, field)


def check_invalid_prompt(prompt: str) -> None:
    """Raise the workflow error for the mock invalid marker."""
    if "[invalid]" in prompt:
        raise ProtocolError(
            "workflow_invalid",
            "workflow rejected by the backend",
            details={"node_errors": {}},
            status=422,
        )


def _read_prefix(path: Path) -> bytes:
    with path.open("rb") as file:
        return file.read(_SNIFF_BYTES)


def _decode_data_url(url: str, field: str) -> bytes:
    payload = url.partition(";base64,")[2]
    try:
        return base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ProtocolError(
            "invalid_request",
            "data URL must carry valid base64",
            details={"field": field},
        ) from exc


def _too_large(message: str, field: str) -> ProtocolError:
    return ProtocolError(
        "too_large",
        message,
        details={"field": field},
        status=413,
    )


def _check_size(size: int, limit: ReferenceLimit, field: str) -> None:
    if size > limit.max_bytes:
        raise _too_large(f"image reference exceeds {limit.max_bytes} bytes", field)


def _check_format(data: bytes, limit: ReferenceLimit, field: str) -> None:
    detected = detect_image_format(data)
    allowed = {normalize_image_format(item) for item in limit.formats}
    if detected is None or detected not in allowed:
        raise ProtocolError(
            "invalid_request",
            "image reference format is not supported",
            details={"field": field},
        )


async def _check_image_reference(
    url: str,
    limit: ReferenceLimit,
    uploads: _UploadLookup,
    field: str,
) -> None:
    if url.startswith("data:"):
        data = _decode_data_url(url, field)
        _check_size(len(data), limit, field)
        _check_format(data, limit, field)
        return

    if not url.startswith("upai-upload:"):
        return

    sha256 = url.removeprefix("upai-upload:")
    record = await uploads.head_async(sha256)
    path = await asyncio.to_thread(uploads.path, sha256)
    if record is None or path is None:
        raise ProtocolError(
            "upload_not_found",
            "upload not found",
            details={"field": field, "ref": url},
            status=404,
        )

    _check_size(record.size, limit, field)
    prefix = await asyncio.to_thread(_read_prefix, path)
    _check_format(prefix, limit, field)


async def check_image_reference_limits(
    *,
    references: tuple[InputReference, ...],
    frames: tuple[FrameImage, ...],
    limit: ReferenceLimit,
    uploads: _UploadLookup,
) -> None:
    """Check image reference size and magic-byte format before job creation."""
    for frame in frames:
        await _check_image_reference(frame.url, limit, uploads, "frame_images")

    for reference in references:
        if reference.kind == "image":
            await _check_image_reference(reference.url, limit, uploads, "input_references")


def validate_mask_request(
    masks: tuple[MaskRequest, ...],
    capabilities: Capabilities,
    *,
    image_reference_count: int,
) -> None:
    """Check mask presence and indexes against the model capability block."""
    block = capabilities.masks
    if block is None:
        if masks:
            raise ProtocolError(
                "invalid_request",
                "model does not accept a mask",
                details={"field": "masks"},
            )
        return

    if block.required and not masks:
        raise ProtocolError(
            "invalid_request",
            "This model needs a mask",
            details={"field": "masks"},
        )

    if block.areas and len(masks) > MASK_AREAS_MAX:
        raise ProtocolError(
            "invalid_request",
            f"masks must have at most {MASK_AREAS_MAX} entries",
            details={"field": "masks"},
        )

    if len(masks) > block.max:
        raise ProtocolError(
            "invalid_request",
            f"masks must have at most {block.max} entries",
            details={"field": "masks"},
        )

    seen: set[int] = set()
    for position, mask in enumerate(masks):
        if mask.index < 1 or mask.index > block.max:
            raise ProtocolError(
                "invalid_request",
                f"mask index must be between 1 and {block.max}",
                details={"field": f"masks[{position}].index"},
            )
        if mask.index in seen:
            raise ProtocolError(
                "invalid_request",
                "mask indexes must be unique",
                details={"field": f"masks[{position}].index"},
            )
        seen.add(mask.index)

        if block.areas and mask.image_index != 1:
            raise ProtocolError(
                "invalid_request",
                "areas bind to image 1",
                details={"field": f"masks[{position}].image_index"},
            )

        if block.areas and mask.prompt is not None:
            if not mask.prompt:
                raise ProtocolError(
                    "invalid_request",
                    "mask prompt must not be empty",
                    details={"field": f"masks[{position}].prompt"},
                )
            if len(mask.prompt) > MASK_MAX_PROMPT_CHARS:
                raise ProtocolError(
                    "invalid_request",
                    f"mask prompt exceeds {MASK_MAX_PROMPT_CHARS} characters",
                    details={"field": f"masks[{position}].prompt"},
                )

        if (
            block.areas
            and mask.ref_index is not None
            and (
                mask.ref_index < 2
                or mask.ref_index > image_reference_count
                or mask.ref_index == mask.image_index
            )
        ):
            raise ProtocolError(
                "invalid_request",
                f"mask ref_index must be between 2 and {image_reference_count} "
                "and differ from image_index",
                details={"field": f"masks[{position}].ref_index"},
            )


def _image_size(source: Path | io.BytesIO) -> tuple[int, int] | None:
    try:
        with Image.open(source) as image:
            return ImageOps.exif_transpose(image).size
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        return None


def _upload_image_size(url: str, uploads: _UploadLookup) -> tuple[int, int] | None:
    if url.startswith("data:"):
        try:
            data = _decode_data_url(url, "input_references")
        except ProtocolError:
            return None
        return _image_size(io.BytesIO(data))

    if not url.startswith("upai-upload:"):
        return None

    path = uploads.path(url.removeprefix("upai-upload:"))
    if path is None:
        return None

    return _image_size(path)


def _check_mask_file(path: Path, field: str, bound: tuple[int, int] | None) -> None:
    if path.stat().st_size > MASK_MAX_BYTES:
        raise _too_large(f"mask exceeds {MASK_MAX_BYTES} bytes", field)

    if detect_image_format(_read_prefix(path)) != "png":
        raise ProtocolError(
            "invalid_request",
            "mask must be a PNG",
            details={"field": field},
        )

    width, height = 0, 0
    try:
        with Image.open(path) as image:
            if image.format != "PNG":
                raise ProtocolError(
                    "invalid_request",
                    "mask must be a PNG",
                    details={"field": field},
                )
            if image.mode not in MASK_MODES:
                raise ProtocolError(
                    "invalid_request",
                    "mask must be L, 1 or LA PNG",
                    details={"field": field},
                )
            width, height = image.size
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ProtocolError(
            "invalid_request",
            "mask could not be read as a PNG",
            details={"field": field},
        ) from exc

    if width * height > MASK_MAX_PIXELS:
        raise _too_large(f"mask exceeds {MASK_MAX_PIXELS} pixels", field)

    if bound is not None and (width, height) != bound:
        raise ProtocolError(
            "invalid_request",
            "mask size must match the bound image",
            details={"field": field},
        )


async def check_mask_files(
    *,
    masks: tuple[MaskRequest, ...],
    references: tuple[InputReference, ...],
    uploads: _UploadLookup,
) -> tuple[int, int] | None:
    """Check PNG magic, L, 1 or LA mode and the bound image size for every mask."""
    sizes: dict[int, tuple[int, int] | None] = {}
    for reference in references:
        if reference.kind != "image":
            continue
        sizes[reference.slot] = await asyncio.to_thread(_upload_image_size, reference.url, uploads)

    measured: tuple[int, int] | None = None
    for position, mask in enumerate(masks):
        field = f"masks[{position}].url"
        path = await asyncio.to_thread(uploads.path, mask.url.removeprefix("upai-upload:"))
        if path is None:
            raise ProtocolError(
                "upload_not_found",
                "upload not found",
                details={"field": field, "ref": mask.url},
                status=404,
            )

        bound = sizes.get(mask.image_index)
        if mask.image_index not in sizes:
            raise ProtocolError(
                "invalid_request",
                f"mask needs image reference {mask.image_index}",
                details={"field": f"masks[{position}].image_index"},
            )

        if bound is None:
            raise ProtocolError(
                "invalid_request",
                "mask bound image size cannot be measured",
                details={"field": field},
            )

        await asyncio.to_thread(_check_mask_file, path, field, bound)
        if measured is None:
            measured = bound

    return measured


async def image_reference_size(
    *,
    references: tuple[InputReference, ...],
    uploads: _UploadLookup,
    slot: int,
) -> tuple[int, int] | None:
    """Measure the image at one reference slot, or None when it cannot be read."""
    for reference in references:
        if reference.kind == "image" and reference.slot == slot:
            return await asyncio.to_thread(_upload_image_size, reference.url, uploads)

    return None
