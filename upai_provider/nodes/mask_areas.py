"""Area helpers for UPAI Mask: parse the route JSON and build per-area media."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import PurePath

import numpy as np
from PIL import Image, ImageOps

from .mask_ops import blur_mask, grow_mask
from .media import resolve_file

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Area:
    """One area written by the job route into upai_areas."""

    index: int
    mask: str
    prompt: str
    ref: str | None
    ref_index: int | None


@dataclass(frozen=True)
class AreaBundle:
    """Loaded area media, ready for the node outputs."""

    masks: np.ndarray
    union: np.ndarray
    prompts: tuple[str, ...]
    prompt_text: str
    refs: np.ndarray
    ref_present: str
    ref_slots: str

    @property
    def count(self) -> int:
        return len(self.prompts)


def parse_areas(value: str) -> tuple[Area, ...]:
    """Parse the route JSON, skipping malformed entries and sorting by index."""
    if not value.strip():
        return ()

    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        logger.warning("UPAI Mask: upai_areas is not valid JSON")
        return ()

    if not isinstance(data, list):
        return ()

    areas: list[Area] = []
    for item in data:
        if not isinstance(item, dict):
            continue

        index = item.get("index")
        if isinstance(index, bool) or not isinstance(index, int) or index < 1:
            continue

        mask = item.get("mask")
        prompt = item.get("prompt")
        ref = item.get("ref")
        ref_index = item.get("ref_index")
        areas.append(
            Area(
                index=index,
                mask=mask if isinstance(mask, str) else "",
                prompt=prompt if isinstance(prompt, str) else "",
                ref=ref if isinstance(ref, str) and ref else None,
                ref_index=(
                    ref_index
                    if isinstance(ref_index, int)
                    and not isinstance(ref_index, bool)
                    and ref_index >= 1
                    else None
                ),
            )
        )

    return tuple(sorted(areas, key=lambda area: area.index))


def _unreadable(kind: str, index: int, value: str) -> RuntimeError:
    return RuntimeError(f"UPAI Mask: area {index} {kind} {PurePath(value).name} could not be read")


def _load_mask(index: int, value: str) -> np.ndarray | None:
    if not value.strip():
        return None

    path = resolve_file(value)
    if path is None:
        raise _unreadable("mask", index, value)

    try:
        with Image.open(path) as source:
            return np.asarray(source.convert("L"), dtype=np.float32) / 255.0
    except (OSError, ValueError) as exc:
        raise _unreadable("mask", index, value) from exc


def _apply(mask: np.ndarray, invert: bool, grow: int, blur: int) -> np.ndarray:
    if invert:
        mask = 1.0 - mask

    mask = blur_mask(grow_mask(mask, grow), blur)
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def _resize(mask: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    if mask.shape == shape:
        return mask

    height, width = shape
    image = Image.fromarray(mask, mode="F")
    return np.asarray(image.resize((width, height), Image.Resampling.BILINEAR), dtype=np.float32)


def _cover_fit(index: int, value: str | None, size: int) -> np.ndarray | None:
    if value is None or not value.strip():
        return None

    path = resolve_file(value)
    if path is None:
        raise _unreadable("ref", index, value)

    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            width, height = image.size
            scale = max(size / width, size / height)
            resized = image.resize(
                (max(1, round(width * scale)), max(1, round(height * scale))),
                Image.Resampling.LANCZOS,
            )
            left = (resized.width - size) // 2
            top = (resized.height - size) // 2
            frame = resized.crop((left, top, left + size, top + size))
            return np.asarray(frame, dtype=np.float32) / 255.0
    except (OSError, ValueError) as exc:
        raise _unreadable("ref", index, value) from exc


def bounding_rect(mask: np.ndarray) -> np.ndarray:
    """Fill one rectangle over the rows and columns that hold a nonzero pixel."""
    array = np.asarray(mask, dtype=np.float32)
    rect = np.zeros(array.shape, dtype=np.float32)
    rows = np.flatnonzero(array.any(axis=1))
    cols = np.flatnonzero(array.any(axis=0))
    if rows.size == 0 or cols.size == 0:
        return rect

    rect[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1] = 1.0
    return rect


def bbox_frames(masks: np.ndarray) -> np.ndarray:
    """Stack one filled rectangle per 2D mask."""
    array = np.asarray(masks, dtype=np.float32)
    if array.shape[0] == 0:
        return np.zeros(array.shape, dtype=np.float32)

    return np.stack([bounding_rect(frame) for frame in array])


def bbox_union_frame(masks: np.ndarray) -> np.ndarray:
    """Return one frame that fills every area rectangle."""
    frames = bbox_frames(masks)

    if frames.shape[0] == 0:
        return np.zeros(frames.shape[1:], dtype=np.float32)

    return np.maximum.reduce(frames)


def build_areas(
    areas: tuple[Area, ...],
    *,
    invert: bool,
    grow: int,
    blur: int,
    ref_size: int,
) -> AreaBundle:
    """Load every area mask and ref frame, then build the union and slot list."""
    loaded: list[tuple[Area, np.ndarray]] = []
    for area in areas:
        mask = _load_mask(area.index, area.mask)
        if mask is None:
            continue

        loaded.append((area, _apply(mask, invert, grow, blur)))

    if not loaded:
        return AreaBundle(
            masks=np.zeros((0, 0, 0), dtype=np.float32),
            union=np.zeros((0, 0), dtype=np.float32),
            prompts=(),
            prompt_text="",
            refs=np.zeros((0, ref_size, ref_size, 3), dtype=np.float32),
            ref_present="",
            ref_slots="",
        )

    shape = loaded[0][1].shape
    masks = [_resize(mask, shape) for _, mask in loaded]
    union = np.maximum.reduce(masks)
    prompts = tuple(area.prompt for area, _ in loaded)
    prompt_text = "\n".join(
        f"Area {area.index}: {area.prompt}" for area, _ in loaded if area.prompt
    )

    frames: list[np.ndarray] = []
    present: list[str] = []
    slots: list[str] = []
    for area, _ in loaded:
        frame = _cover_fit(area.index, area.ref, ref_size)
        if frame is None:
            frames.append(np.zeros((ref_size, ref_size, 3), dtype=np.float32))
            present.append("0")
            slots.append("0")
            continue

        frames.append(frame)
        present.append("1")
        slots.append("0" if area.ref_index is None else str(area.ref_index))

    return AreaBundle(
        masks=np.stack(masks),
        union=union,
        prompts=prompts,
        prompt_text=prompt_text,
        refs=np.stack(frames),
        ref_present=",".join(present),
        ref_slots=",".join(slots),
    )
