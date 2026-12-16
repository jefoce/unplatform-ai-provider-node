"""Regional conditioning copied from the ComfyUI core nodes.

Copied from ComfyUI v0.45.2 (commit 6e8488ef986067631e9c86e2a14360644b105663).
The source nodes are CLIPTextEncode, ConditioningSetMask and ConditioningCombine.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def _encode(clip: Any, prompt: str) -> list[Any]:
    tokens = clip.tokenize(prompt)
    return clip.encode_from_tokens_scheduled(tokens)


def _set_mask(
    conditioning: Sequence[Any],
    mask: Any,
    strength: float,
    bounds: str,
) -> list[Any]:
    set_area_to_bounds = bounds != "default"
    if len(mask.shape) < 3:
        mask = mask.unsqueeze(0)

    result: list[Any] = []
    for entry in conditioning:
        item = [entry[0], entry[1].copy()]
        item[1]["mask"] = mask
        item[1]["set_area_to_bounds"] = set_area_to_bounds
        item[1]["mask_strength"] = strength
        result.append(item)

    return result


def regional_conditioning(
    clip: Any,
    conditioning: Sequence[Any],
    mask: Any,
    strength: float,
    bounds: str,
    *,
    prompt: str = "",
) -> list[Any]:
    """Return the base conditioning plus one masked area prompt."""
    if not prompt:
        return list(conditioning)

    return list(conditioning) + _set_mask(_encode(clip, prompt), mask, strength, bounds)
