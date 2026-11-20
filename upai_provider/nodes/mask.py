"""UPAI Mask node: one uploaded alpha mask aligned to an image reference."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import torch  # pyright: ignore[reportMissingImports]
from comfy_api.latest import io  # pyright: ignore[reportMissingImports]
from PIL import Image

from ..constants import NODE_UPAI_MASK
from ..protocol.constants import MASK_IMAGE_INDEX_MAX, MASK_INDEX_MAX
from .io_types import CATEGORY
from .mask_ops import blur_mask, grow_mask
from .media import input_files, placeholder_image, resolve_file

logger = logging.getLogger(__name__)


def _load_mask(value: str | None) -> np.ndarray | None:
    path = resolve_file(value)
    if path is None:
        return None

    try:
        with Image.open(path) as source:
            return np.asarray(source.convert("L"), dtype=np.float32) / 255.0
    except (OSError, ValueError):
        logger.warning("UPAI Mask: test file could not be read")
        return None


class UPaiMask(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id=NODE_UPAI_MASK,
            display_name="UPAI Mask",
            category=CATEGORY,
            inputs=[
                io.Int.Input("index", default=1, min=1, max=MASK_INDEX_MAX, step=1),
                io.Int.Input(
                    "image_index",
                    default=1,
                    min=1,
                    max=MASK_IMAGE_INDEX_MAX,
                    step=1,
                ),
                io.Boolean.Input("required", default=False),
                io.Boolean.Input("invert", default=False),
                io.Int.Input("grow", default=0, min=-64, max=64, step=1),
                io.Int.Input("blur", default=0, min=0, max=64, step=1),
                io.Combo.Input(
                    "mask",
                    options=input_files(("png",)),
                    upload=io.UploadType.image,
                ),
            ],
            outputs=[
                io.Mask.Output("mask"),
                io.Image.Output("image"),
                io.Boolean.Output("present"),
            ],
        )

    @classmethod
    def validate_inputs(cls, index: int, image_index: int, **kwargs: Any) -> bool | str:
        if int(index) < 1 or int(index) > MASK_INDEX_MAX:
            return f"index must be between 1 and {MASK_INDEX_MAX}"
        if int(image_index) < 1 or int(image_index) > MASK_IMAGE_INDEX_MAX:
            return f"image_index must be between 1 and {MASK_IMAGE_INDEX_MAX}"

        return True

    @classmethod
    def execute(
        cls,
        index: int,
        image_index: int,
        required: bool,
        invert: bool,
        grow: int,
        blur: int,
        mask: str,
    ) -> io.NodeOutput:
        del index, image_index, required
        array = _load_mask(mask)
        if array is None:
            image, empty = placeholder_image()
            return io.NodeOutput(empty, image, False)

        if invert:
            array = 1.0 - array

        array = blur_mask(grow_mask(array, grow), blur)
        array = np.clip(array, 0.0, 1.0).astype(np.float32)
        mask_tensor = torch.from_numpy(np.ascontiguousarray(array))[None,]
        preview = np.repeat(array[:, :, None], 3, axis=2)
        image_tensor = torch.from_numpy(np.ascontiguousarray(preview))[None,]

        return io.NodeOutput(mask_tensor, image_tensor, True)
