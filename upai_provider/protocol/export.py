"""Frozen shapes for one exported workflow and its models."""

from collections.abc import Mapping
from dataclasses import dataclass

from .capabilities import Capabilities
from .constants import MASK_TOOLS
from .shapes import ModelKind, ModelRole


@dataclass(frozen=True)
class RefBinding:
    node: str
    index: int
    required: bool


@dataclass(frozen=True)
class MaskBinding:
    node: str
    index: int
    image_index: int
    required: bool
    mode: str = "single"
    tools: tuple[str, ...] = MASK_TOOLS


def intersect_mask_tools(masks: tuple[MaskBinding, ...]) -> tuple[str, ...]:
    """Return the tools enabled on every mask node, in MASK_TOOLS order."""
    enabled = set(MASK_TOOLS)
    for mask in masks:
        enabled &= set(mask.tools)

    return tuple(tool for tool in MASK_TOOLS if tool in enabled)


@dataclass(frozen=True)
class ModelBinding:
    workflow: str
    prompt: str | None
    settings: str | None
    output: str
    start: str | None
    end: str | None
    refs: Mapping[str, tuple[RefBinding, ...]]
    masks: tuple[MaskBinding, ...] = ()


@dataclass(frozen=True)
class ExportModel:
    model_id: str
    name: str
    description: str
    kind: ModelKind
    enabled: bool
    output_node: str
    bindings: ModelBinding
    capabilities: Capabilities
    price_per_run_usd: float = 0.0
    role: ModelRole = "generate"
    input_kind: ModelKind | None = None
    output_kind: ModelKind | None = None


@dataclass(frozen=True)
class Export:
    workflow_id: str
    workflow_name: str
    source: str
    source_mtime: float
    exported_at: str
    comfy_version: str
    models: tuple[ExportModel, ...]
    prompt: Mapping[str, object]
