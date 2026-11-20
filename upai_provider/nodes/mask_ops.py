"""Grow and blur helpers for a 2D float mask. No ComfyUI imports."""

from __future__ import annotations

import numpy as np


def grow_mask(mask: np.ndarray, pixels: int) -> np.ndarray:
    """Dilate a positive radius and erode a negative one, one pixel per step."""
    radius = abs(int(pixels))
    if radius == 0:
        return mask

    result = np.asarray(mask, dtype=np.float32)
    height, width = result.shape
    for _ in range(radius):
        padded = np.pad(result, 1, mode="edge")
        neighbours = [padded[y : y + height, x : x + width] for y in range(3) for x in range(3)]
        result = np.maximum.reduce(neighbours) if pixels > 0 else np.minimum.reduce(neighbours)

    return result


def blur_mask(mask: np.ndarray, pixels: int) -> np.ndarray:
    """Apply a box blur with a window of 2 * pixels + 1 on both axes."""
    radius = int(pixels)
    if radius <= 0:
        return mask

    result = _box_blur(np.asarray(mask, dtype=np.float32), radius, 0)
    return _box_blur(result, radius, 1)


def _box_blur(mask: np.ndarray, radius: int, axis: int) -> np.ndarray:
    padding = [(0, 0), (0, 0)]
    padding[axis] = (radius, radius)
    padded = np.pad(mask, padding, mode="edge")

    cumulative = np.cumsum(padded, axis=axis, dtype=np.float64)
    zero_shape = list(cumulative.shape)
    zero_shape[axis] = 1
    cumulative = np.concatenate([np.zeros(zero_shape), cumulative], axis=axis)

    window = 2 * radius + 1
    high = _slice(axis, window, cumulative.shape[axis])
    low = _slice(axis, 0, cumulative.shape[axis] - window)
    return ((cumulative[high] - cumulative[low]) / window).astype(np.float32)


def _slice(axis: int, start: int, stop: int) -> tuple[slice, slice]:
    index = [slice(None), slice(None)]
    index[axis] = slice(start, stop)
    return index[0], index[1]
