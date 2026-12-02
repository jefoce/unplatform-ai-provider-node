"""Protocol bounds shared by shapes, parsers and config. Stdlib only."""

import re
from pathlib import Path

REFERENCE_LABEL_MAX_CHARS = 64
RESTORE_LABEL_MAX_CHARS = 40
RESTORE_DESCRIPTION_MAX_CHARS = 80

# Wire feature strings, appended only once the matching route or field exists.
FEATURES: tuple[str, ...] = (
    "tools.v1",
    "masks.v1",
    "outputs.v1",
    "range.v1",
    "masks.v2",
    "tools.v2",
    "mask_tools.v1",
)

MASK_INDEX_MAX = 8
MASK_INDEX_MIN = 1
MASK_IMAGE_INDEX_MAX = 4
MASK_IMAGE_INDEX_MIN = 1
MASK_GROW_MIN = -64
MASK_GROW_MAX = 64
MASK_BLUR_MIN = 0
MASK_BLUR_MAX = 64
MASK_REF_SIZE_MIN = 256
MASK_REF_SIZE_MAX = 2048
MASK_REF_SIZE_DEFAULT = 1024
MASK_AREA_STRENGTH_MIN = 0.0
MASK_AREA_STRENGTH_MAX = 2.0
MASK_AREA_STRENGTH_DEFAULT = 1.0
MASK_MAX_BYTES = 20_971_520
MASK_MAX_PIXELS = 16_000_000
MASK_MAX_PROMPT_CHARS = 500
MASK_AREAS_MAX = 8
MASK_TOOLS: tuple[str, ...] = (
    "brush",
    "segment",
    "ellipse",
    "rect",
    "eraser",
    "invert",
    "refine",
)
MASK_DRAWING_TOOLS: tuple[str, ...] = ("brush", "segment", "ellipse", "rect")
TOOL_OPTIONS_MAX = 8
TOOL_OPTION_CHOICES_MAX = 8
TOOL_OPTION_LABEL_MAX_CHARS = 24
TOOL_OPTION_NAME_PATTERN = re.compile(r"[a-z_.]{1,32}")
TOOL_OPTION_CHOICE_PATTERN = re.compile(r"[a-z0-9_]{1,16}")
MAX_RUNNING_DEFAULT = 1
MAX_RUNNING_MIN = 1
MAX_RUNNING_MAX = 8
MIN_FREE_DISK_BYTES = 5 * 1024**3
RESULTS_QUOTA_BYTES = 20 * 1024**3

OUTPUT_MEDIA_TYPES: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "flac": "audio/flac",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
}
DEFAULT_MEDIA_TYPES: dict[str, str] = {
    "image": "image/png",
    "video": "video/mp4",
}


def media_type_for(name: str, kind: str) -> str:
    """Return a media type from the file suffix, or the kind default."""
    suffix = Path(name).suffix.lower().lstrip(".")
    media_type = OUTPUT_MEDIA_TYPES.get(suffix)
    if media_type is not None:
        return media_type

    return DEFAULT_MEDIA_TYPES.get(kind, "application/octet-stream")
