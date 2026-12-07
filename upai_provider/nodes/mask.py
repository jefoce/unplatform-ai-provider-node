"""UPAI Mask node: one uploaded alpha mask aligned to an image reference."""

from __future__ import annotations

from pathlib import PurePath
from typing import Any

import numpy as np
import torch  # pyright: ignore[reportMissingImports]
from comfy_api.latest import io  # pyright: ignore[reportMissingImports]
from PIL import Image

from ..constants import NODE_UPAI_MASK
from ..protocol.constants import (
    MASK_AREA_STRENGTH_DEFAULT,
    MASK_AREA_STRENGTH_MAX,
    MASK_AREA_STRENGTH_MIN,
    MASK_BLUR_MAX,
    MASK_BLUR_MIN,
    MASK_GROW_MAX,
    MASK_GROW_MIN,
    MASK_IMAGE_INDEX_MAX,
    MASK_IMAGE_INDEX_MIN,
    MASK_INDEX_MAX,
    MASK_INDEX_MIN,
    MASK_REF_SIZE_DEFAULT,
    MASK_REF_SIZE_MAX,
    MASK_REF_SIZE_MIN,
)
from .io_types import CATEGORY
from .mask_areas import bbox_frames, bbox_union_frame, bounding_rect, build_areas, parse_areas
from .mask_cond import regional_conditioning
from .mask_ops import blur_mask, grow_mask
from .media import input_files, placeholder_image, resolve_file


def _load_mask(value: str | None) -> np.ndarray | None:
    if not value or not value.strip():
        return None

    path = resolve_file(value)
    if path is None:
        raise RuntimeError(f"UPAI Mask: mask file {PurePath(value).name} could not be read")

    try:
        with Image.open(path) as source:
            return np.asarray(source.convert("L"), dtype=np.float32) / 255.0
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            f"UPAI Mask: mask file {PurePath(value).name} could not be read"
        ) from exc


class UPaiMask(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id=NODE_UPAI_MASK,
            display_name="UPAI Mask",
            category=CATEGORY,
            inputs=[
                io.Combo.Input(
                    "mode", options=["single", "areas"], default="single", optional=True
                ),
                io.Int.Input(
                    "index",
                    default=1,
                    min=MASK_INDEX_MIN,
                    max=MASK_INDEX_MAX,
                    step=1,
                    tooltip="Single mode only.",
                ),
                io.Int.Input(
                    "image_index",
                    default=1,
                    min=MASK_IMAGE_INDEX_MIN,
                    max=MASK_IMAGE_INDEX_MAX,
                    step=1,
                    tooltip="Single mode only.",
                ),
                io.Boolean.Input("required", default=False),
                io.Boolean.Input("invert", default=False),
                io.Int.Input("grow", default=0, min=MASK_GROW_MIN, max=MASK_GROW_MAX, step=1),
                io.Int.Input("blur", default=0, min=MASK_BLUR_MIN, max=MASK_BLUR_MAX, step=1),
                io.Combo.Input(
                    "mask",
                    options=input_files(("png",)),
                    upload=io.UploadType.image,
                ),
                io.Int.Input(
                    "ref_size",
                    default=MASK_REF_SIZE_DEFAULT,
                    min=MASK_REF_SIZE_MIN,
                    max=MASK_REF_SIZE_MAX,
                    step=1,
                    optional=True,
                ),
                io.Clip.Input("clip", optional=True),
                io.Conditioning.Input("conditioning", optional=True),
                io.Float.Input(
                    "area_strength",
                    default=MASK_AREA_STRENGTH_DEFAULT,
                    min=MASK_AREA_STRENGTH_MIN,
                    max=MASK_AREA_STRENGTH_MAX,
                    step=0.01,
                    optional=True,
                ),
                io.Combo.Input(
                    "area_bounds",
                    options=["default", "mask bounds"],
                    default="default",
                    optional=True,
                ),
                io.String.Input(
                    "upai_areas",
                    default="",
                    optional=True,
                    tooltip="Set by the job route, never typed by users.",
                ),
                io.Boolean.Input(
                    "tool_brush",
                    default=True,
                    optional=True,
                    tooltip="Show the brush tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_segment",
                    default=True,
                    optional=True,
                    tooltip="Show the segment tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_ellipse",
                    default=True,
                    optional=True,
                    tooltip="Show the ellipse tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_rect",
                    default=True,
                    optional=True,
                    tooltip="Show the rectangle tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_eraser",
                    default=True,
                    optional=True,
                    tooltip="Show the eraser tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_invert",
                    default=True,
                    optional=True,
                    tooltip="Show the invert tool in the mask editor.",
                ),
                io.Boolean.Input(
                    "tool_refine",
                    default=True,
                    optional=True,
                    tooltip="Show the refine tool in the mask editor.",
                ),
            ],
            outputs=[
                io.Mask.Output("mask"),
                io.Image.Output("image"),
                io.Boolean.Output("present"),
                io.Mask.Output("area_masks"),
                io.Int.Output("area_count"),
                io.String.Output("area_prompt"),
                io.Image.Output("area_refs"),
                io.String.Output("area_ref_present"),
                io.String.Output("area_ref_slots"),
                io.Conditioning.Output("conditioning"),
                io.Mask.Output("bbox_mask"),
                io.Mask.Output("bbox_union"),
            ],
        )

    @classmethod
    def validate_inputs(
        cls,
        index: int,
        image_index: int,
        mode: str = "single",
        ref_size: int = 1024,
        **kwargs: Any,
    ) -> bool | str:
        if mode not in ("single", "areas"):
            return "mode must be single or areas"
        if int(index) < MASK_INDEX_MIN or int(index) > MASK_INDEX_MAX:
            return f"index must be between {MASK_INDEX_MIN} and {MASK_INDEX_MAX}"
        if int(image_index) < MASK_IMAGE_INDEX_MIN or int(image_index) > MASK_IMAGE_INDEX_MAX:
            return f"image_index must be between {MASK_IMAGE_INDEX_MIN} and {MASK_IMAGE_INDEX_MAX}"
        if int(ref_size) < MASK_REF_SIZE_MIN or int(ref_size) > MASK_REF_SIZE_MAX:
            return f"ref_size must be between {MASK_REF_SIZE_MIN} and {MASK_REF_SIZE_MAX}"

        return True

    @classmethod
    def execute(
        cls,
        mode: str = "single",
        index: int = 1,
        image_index: int = 1,
        required: bool = False,
        invert: bool = False,
        grow: int = 0,
        blur: int = 0,
        mask: str = "",
        ref_size: int = 1024,
        clip: Any = None,
        conditioning: Any = None,
        area_strength: float = 1.0,
        area_bounds: str = "default",
        upai_areas: str = "",
        tool_brush: bool = True,
        tool_segment: bool = True,
        tool_ellipse: bool = True,
        tool_rect: bool = True,
        tool_eraser: bool = True,
        tool_invert: bool = True,
        tool_refine: bool = True,
    ) -> io.NodeOutput:
        del (
            index,
            image_index,
            required,
            tool_brush,
            tool_segment,
            tool_ellipse,
            tool_rect,
            tool_eraser,
            tool_invert,
            tool_refine,
        )
        if mode == "areas":
            return cls._execute_areas(
                invert=invert,
                grow=grow,
                blur=blur,
                ref_size=ref_size,
                clip=clip,
                conditioning=conditioning,
                area_strength=area_strength,
                area_bounds=area_bounds,
                upai_areas=upai_areas,
            )

        array = _load_mask(mask)
        if array is None:
            image, empty = placeholder_image()
            return io.NodeOutput(
                empty,
                image,
                False,
                empty[:0],
                0,
                "",
                _empty_refs(ref_size),
                "0",
                "",
                conditioning,
                empty,
                empty,
            )

        if invert:
            array = 1.0 - array

        array = blur_mask(grow_mask(array, grow), blur)
        array = np.clip(array, 0.0, 1.0).astype(np.float32)
        mask_tensor = torch.from_numpy(np.ascontiguousarray(array))[None,]
        preview = np.repeat(array[:, :, None], 3, axis=2)
        image_tensor = torch.from_numpy(np.ascontiguousarray(preview))[None,]
        bbox_tensor = torch.from_numpy(np.ascontiguousarray(bounding_rect(array)))[None,]

        return io.NodeOutput(
            mask_tensor,
            image_tensor,
            True,
            mask_tensor[:0],
            0,
            "",
            _empty_refs(ref_size),
            "0",
            "",
            conditioning,
            bbox_tensor,
            bbox_tensor,
        )

    @classmethod
    def _execute_areas(
        cls,
        *,
        invert: bool,
        grow: int,
        blur: int,
        ref_size: int,
        clip: Any,
        conditioning: Any,
        area_strength: float,
        area_bounds: str,
        upai_areas: str,
    ) -> io.NodeOutput:
        bundle = build_areas(
            parse_areas(upai_areas),
            invert=invert,
            grow=grow,
            blur=blur,
            ref_size=ref_size,
        )
        if bundle.count == 0:
            image, empty = placeholder_image()
            return io.NodeOutput(
                empty,
                image,
                False,
                empty[:0],
                0,
                "",
                _empty_refs(ref_size),
                "",
                "",
                conditioning,
                empty[:0],
                empty,
            )

        mask_tensor = torch.from_numpy(np.ascontiguousarray(bundle.union))[None,]
        preview = np.repeat(bundle.union[:, :, None], 3, axis=2)
        image_tensor = torch.from_numpy(np.ascontiguousarray(preview))[None,]
        area_masks = torch.from_numpy(np.ascontiguousarray(bundle.masks))
        area_refs = torch.from_numpy(np.ascontiguousarray(bundle.refs))
        bbox_masks = torch.from_numpy(np.ascontiguousarray(bbox_frames(bundle.masks)))
        bbox_union = torch.from_numpy(np.ascontiguousarray(bbox_union_frame(bundle.masks)))[None,]

        combined = _area_conditioning(
            clip,
            conditioning,
            bundle.masks,
            bundle.prompts,
            area_strength,
            area_bounds,
        )
        return io.NodeOutput(
            mask_tensor,
            image_tensor,
            True,
            area_masks,
            bundle.count,
            bundle.prompt_text,
            area_refs,
            bundle.ref_present,
            bundle.ref_slots,
            combined,
            bbox_masks,
            bbox_union,
        )


def _empty_refs(size: int) -> Any:
    return torch.zeros((0, size, size, 3))


def _area_conditioning(
    clip: Any,
    conditioning: Any,
    masks: np.ndarray,
    prompts: tuple[str, ...],
    strength: float,
    bounds: str,
) -> Any:
    if clip is None or conditioning is None:
        return conditioning

    base = list(conditioning)
    combined = list(base)
    for array, prompt in zip(masks, prompts, strict=False):
        if not prompt:
            continue

        tensor = torch.from_numpy(np.ascontiguousarray(array))[None,]
        result = regional_conditioning(clip, base, tensor, strength, bounds, prompt=prompt)
        combined.extend(result[len(base) :])

    return combined if len(combined) > len(base) else conditioning
