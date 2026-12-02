"""Tests for derived mask tool capabilities and their stored shape."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

import pytest
from conftest import assert_schema, load_fixture
from test_export_support import clean_up_prompt, copy_prompt, image_prompt, node

from upai_provider.export_capabilities_io import capabilities_from_data, capabilities_to_data
from upai_provider.export_graph import derive_export
from upai_provider.protocol import capabilities_to_wire
from upai_provider.protocol.constants import MASK_TOOLS

ERROR = "Enable at least one drawing tool on UPAI Mask"
ALL_OFF_DRAWING = {
    "tool_brush": False,
    "tool_segment": False,
    "tool_ellipse": False,
    "tool_rect": False,
}


def _derive(prompt: dict[str, Any]):
    return derive_export(
        source="workflows/demo.json",
        prompt=prompt,
        source_mtime=100.0,
        exported_at="2026-11-06T00:00:00Z",
        comfy_version="0.43.0",
    )


def _mask_prompt(
    first: dict[str, Any] | None = None,
    second: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prompt = copy_prompt(image_prompt())
    prompt["7"] = node(
        "UPAIMask",
        index=1,
        image_index=1,
        mode="single",
        required=False,
        **(first or {}),
    )
    prompt["5"]["inputs"]["mask"] = ["7", 0]
    if second is not None:
        prompt["8"] = node(
            "UPAIMask",
            index=2,
            image_index=1,
            mode="single",
            required=False,
            **second,
        )
        prompt["5"]["inputs"]["mask_second"] = ["8", 0]

    return prompt


def _mask_wire(build: Any) -> dict[str, object]:
    masks = capabilities_to_wire(build.export.models[0].capabilities)["masks"]

    return cast(dict[str, object], masks)


def test_default_mask_tools_emit_no_field() -> None:
    build = _derive(_mask_prompt())
    masks = build.export.models[0].capabilities.masks

    assert masks is not None
    assert masks.tools == ()
    assert "tools" not in _mask_wire(build)


def test_some_tools_off_emit_the_ordered_names() -> None:
    build = _derive(_mask_prompt({"tool_brush": False, "tool_ellipse": False}))

    assert _mask_wire(build)["tools"] == [
        "segment",
        "rect",
        "eraser",
        "invert",
        "refine",
    ]


def test_two_nodes_intersect_in_mask_tool_order() -> None:
    build = _derive(_mask_prompt({"tool_brush": False}, {"tool_rect": False, "tool_eraser": False}))

    masks = build.export.models[0].capabilities.masks

    assert masks is not None
    assert masks.tools == ("segment", "ellipse", "invert", "refine")
    assert _mask_wire(build)["tools"] == ["segment", "ellipse", "invert", "refine"]


def test_brush_only_on_one_node_limits_the_other() -> None:
    brush_only = {f"tool_{tool}": False for tool in MASK_TOOLS if tool != "brush"}
    build = _derive(_mask_prompt(brush_only, {}))

    masks = build.export.models[0].capabilities.masks

    assert masks is not None
    assert masks.tools == ("brush",)


@pytest.mark.parametrize("role", ["generate", "clean_up"])
def test_all_drawing_tools_off_fail(role: str) -> None:
    if role == "clean_up":
        prompt = copy_prompt(clean_up_prompt())
        prompt["7"]["inputs"].update(ALL_OFF_DRAWING)
    else:
        prompt = _mask_prompt(ALL_OFF_DRAWING)

    build = _derive(prompt)

    assert ERROR in build.invalid_reasons["sdxl"]


def test_only_non_drawing_tools_fail() -> None:
    prompt = _mask_prompt(
        {
            **ALL_OFF_DRAWING,
            "tool_eraser": True,
            "tool_invert": True,
            "tool_refine": True,
        }
    )

    build = _derive(prompt)

    assert ERROR in build.invalid_reasons["sdxl"]


def test_mask_tools_round_trip() -> None:
    build = _derive(_mask_prompt({"tool_brush": False}))
    model = build.export.models[0]
    masks = model.capabilities.masks
    assert masks is not None

    capabilities = replace(model.capabilities, masks=replace(masks, tools=("brush", "eraser")))
    data = capabilities_to_data(capabilities)
    restored = capabilities_from_data(data)

    assert restored.masks is not None
    assert restored.masks.tools == ("brush", "eraser")


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        ("models-mask-tools-all.json", None),
        ("models-mask-tools-brush-eraser.json", ["brush", "eraser"]),
        (
            "models-mask-tools-segment-off.json",
            ["brush", "ellipse", "rect", "eraser", "invert", "refine"],
        ),
    ],
)
def test_mask_tool_fixtures_parse_and_wire(fixture: str, expected: list[str] | None) -> None:
    document = load_fixture(fixture)
    assert_schema(document, "models")
    capabilities = capabilities_from_data(document["data"][0]["capabilities"])
    masks = cast(dict[str, object], capabilities_to_wire(capabilities)["masks"])

    assert masks.get("tools") == expected
