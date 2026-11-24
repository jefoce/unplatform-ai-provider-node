"""Area helpers for UPAI Mask: parse the route JSON and build per-area media."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .mask_ops import blur_mask, grow_mask

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Area:
    """One area written by the job route into upai_areas."""

    index: int
    mask: str
    prompt: str
    ref: str | None


@dataclass(frozen=True)
class AreaBundle:
    """Loaded area media, ready for the node outputs."""

    masks: np.ndarray
    union: np.ndarray
    prompts: tuple[str, ...]
    refs: np.ndarray
    ref_slots: str

    @property
    def count(self) -> int:
        return len(self.prompts)

    @property
    def has_refs(self) -> bool:
        return len(self.refs) > 0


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
        areas.append(
            Area(
                index=index,
                mask=mask if isinstance(mask, str) else "",
                prompt=prompt if isinstance(prompt, str) else "",
                ref=ref if isinstance(ref, str) and ref else None,
            )
        )

    return tuple(sorted(areas, key=lambda area: area.index))


def _load_mask(value: str) -> np.ndarray | None:
    path = Path(value)
    if not value or not path.is_absolute():
        return None

    try:
        with Image.open(path) as source:
            return np.asarray(source.convert("L"), dtype=np.float32) / 255.0
    except (OSError, ValueError):
        logger.warning("UPAI Mask: area mask could not be read")
        return None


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


def _cover_fit(value: str | None, size: int) -> np.ndarray | None:
    if value is None:
        return None

    path = Path(value)
    if not path.is_absolute():
        return None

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
    except (OSError, ValueError):
        logger.warning("UPAI Mask: area ref could not be read")
        return None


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
        mask = _load_mask(area.mask)
        if mask is None:
            continue

        loaded.append((area, _apply(mask, invert, grow, blur)))

    if not loaded:
        return AreaBundle(
            masks=np.zeros((0, 0, 0), dtype=np.float32),
            union=np.zeros((0, 0), dtype=np.float32),
            prompts=(),
            refs=np.zeros((0, ref_size, ref_size, 3), dtype=np.float32),
            ref_slots="",
        )

    shape = loaded[0][1].shape
    masks = [_resize(mask, shape) for _, mask in loaded]
    union = np.maximum.reduce(masks)
    prompts = tuple(area.prompt for area, _ in loaded)

    frames: list[np.ndarray] = []
    slots: list[str] = []
    for area, _ in loaded:
        frame = _cover_fit(area.ref, ref_size)
        if frame is None:
            continue

        frames.append(frame)
        slots.append(str(area.index))

    refs = np.stack(frames) if frames else np.zeros((0, ref_size, ref_size, 3), dtype=np.float32)
    return AreaBundle(
        masks=np.stack(masks),
        union=union,
        prompts=prompts,
        refs=refs,
        ref_slots=",".join(slots),
    )
