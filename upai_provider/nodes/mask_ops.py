"""Grow and blur helpers for a 2D float mask. No ComfyUI imports."""

from __future__ import annotations

import numpy as np


def grow_mask(mask: np.ndarray, pixels: int) -> np.ndarray:
    """Dilate a positive radius and erode a negative one, one window per axis."""
    radius = abs(int(pixels))
    if radius == 0:
        return mask

    result = np.asarray(mask, dtype=np.float32)
    keep_max = pixels > 0
    result = _window_extreme(result, radius, 0, keep_max)

    return _window_extreme(result, radius, 1, keep_max)


def _window_extreme(mask: np.ndarray, radius: int, axis: int, keep_max: bool) -> np.ndarray:
    """Running max or min over a 2 * radius + 1 window on one axis."""
    window = 2 * radius + 1
    combine = np.maximum if keep_max else np.minimum
    fill = -np.inf if keep_max else np.inf

    moved = np.moveaxis(mask, axis, -1)
    padding = [(0, 0)] * moved.ndim
    padding[-1] = (radius, radius)
    padded = np.pad(moved, padding, mode="edge")

    length = padded.shape[-1]
    blocks = -(-length // window)  # ceil division so every block is full
    extra = blocks * window - length
    if extra:
        tail = [(0, 0)] * padded.ndim
        tail[-1] = (0, extra)
        padded = np.pad(padded, tail, constant_values=fill)

    shaped = padded.reshape(padded.shape[:-1] + (blocks, window))
    prefix = combine.accumulate(shaped, axis=-1)
    suffix = np.flip(combine.accumulate(np.flip(shaped, axis=-1), axis=-1), axis=-1)
    flat_shape = padded.shape[:-1] + (blocks * window,)
    result = combine(
        suffix.reshape(flat_shape)[..., : length - window + 1],
        prefix.reshape(flat_shape)[..., window - 1 : length],
    )

    return np.moveaxis(result, -1, axis)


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
