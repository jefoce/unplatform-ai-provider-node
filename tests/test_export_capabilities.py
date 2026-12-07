"""Tests for derived mask tool capabilities and their stored shape."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from conftest import assert_schema, load_fixture
from test_export_support import clean_up_prompt, copy_prompt, image_prompt, node

from upai_provider.export_capabilities_io import capabilities_from_data, capabilities_to_data
from upai_provider.export_file import load_export, write_export
from upai_provider.export_graph import derive_export
from upai_provider.export_registry import ExportRegistry
from upai_provider.export_serialize import export_to_data
from upai_provider.protocol import capabilities_to_wire
from upai_provider.protocol.constants import MASK_TOOLS

ERROR = "Enable at least one drawing tool on UPAI Mask"
ALL_OFF_DRAWING = {
    "tool_brush": False,
    "tool_segment": False,
    "tool_ellipse": False,
    "tool_rect": False,
}
BRUSH_ELLIPSE = {
    "tool_brush": True,
    "tool_segment": False,
    "tool_ellipse": True,
    "tool_rect": False,
    "tool_eraser": False,
    "tool_invert": False,
    "tool_refine": False,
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


def _two_model_mask_prompt(first: dict[str, Any]) -> dict[str, Any]:
    prompt = _mask_prompt(first)
    prompt["8"] = node(
        "UPAIModel",
        id="second",
        name="Second",
        description="",
        kind="image",
        enabled=True,
        price_per_run_usd=0,
    )
    prompt["9"] = node("UPAIMask", index=1, image_index=1, mode="single", required=False)
    prompt["10"] = node(
        "VAEDecode",
        text=["2", 0],
        image=["4", 0],
        latent=["3", 0],
        mask=["9", 0],
    )
    prompt["11"] = node(
        "UPAIOutput",
        model=["8", 0],
        images=["10", 0],
        format="png",
        crf=0,
        preview=False,
        upai_job="",
    )

    return prompt


def _tool_capabilities(tools: list[str]):
    build = _derive(_mask_prompt())
    data = capabilities_to_data(build.export.models[0].capabilities)
    masks = cast(dict[str, object], data["masks"])
    masks["tools"] = tools

    return capabilities_from_data(data)


def test_unknown_mask_tool_is_dropped_on_read() -> None:
    capabilities = _tool_capabilities(["brush", "spray"])

    assert capabilities.masks is not None
    assert capabilities.masks.tools == ("brush",)
    masks = cast(dict[str, object], capabilities_to_wire(capabilities)["masks"])
    assert masks["tools"] == ["brush"]


def test_all_unknown_mask_tools_read_as_all_on() -> None:
    unknown = [f"unknown_{index}" for index in range(len(MASK_TOOLS))]

    capabilities = _tool_capabilities(unknown)

    assert capabilities.masks is not None
    assert capabilities.masks.tools == ()
    masks = cast(dict[str, object], capabilities_to_wire(capabilities)["masks"])
    assert "tools" not in masks


def test_duplicate_known_mask_tool_dedupes_on_read() -> None:
    capabilities = _tool_capabilities(["rect", "brush", "rect"])

    assert capabilities.masks is not None
    assert capabilities.masks.tools == ("brush", "rect")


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


def test_mask_tools_survive_a_registry_reload(tmp_path: Path) -> None:
    build = _derive(_two_model_mask_prompt(BRUSH_ELLIPSE))
    assert build.invalid_reasons == {}
    path = tmp_path / "exports" / "demo.json"
    write_export(path, build.export, build.invalid_reasons, build.warnings)

    loaded = load_export(path)
    assert loaded is not None
    first, second = loaded.export.models
    assert first.capabilities.masks is not None
    assert first.capabilities.masks.tools == ("brush", "ellipse")
    assert second.capabilities.masks is not None
    assert second.capabilities.masks.tools == ()

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["models"][0]["capabilities"]["masks"]["tools"] == ["brush", "ellipse"]
    assert "tools" not in data["models"][1]["capabilities"]["masks"]

    models = {model.id: model for model in ExportRegistry(path.parent).catalog("image")}
    assert models["demo.sdxl"].capabilities.masks is not None
    assert models["demo.sdxl"].capabilities.masks.tools == ("brush", "ellipse")
    assert models["demo.second"].capabilities.masks is not None
    assert models["demo.second"].capabilities.masks.tools == ()


def test_export_fails_when_the_last_drawing_tool_is_removed(tmp_path: Path) -> None:
    prompt = _two_model_mask_prompt(BRUSH_ELLIPSE)
    prompt["7"]["inputs"].update({"tool_brush": False, "tool_ellipse": False})
    build = _derive(prompt)

    assert build.invalid_reasons["sdxl"] == ERROR

    path = tmp_path / "exports" / "demo.json"
    write_export(path, build.export, build.invalid_reasons, build.warnings)

    models = {model.id: model for model in ExportRegistry(path.parent).catalog("image")}
    assert models["demo.sdxl"].status == "invalid"
    assert models["demo.sdxl"].status_reason == ERROR
    assert models["demo.second"].status == "ready"


def test_stored_mask_without_tools_reads_empty_and_emits_no_key(tmp_path: Path) -> None:
    build = _derive(_mask_prompt({"tool_brush": False}))
    data = json.loads(
        json.dumps(export_to_data(build.export, build.invalid_reasons, build.warnings))
    )
    del data["models"][0]["capabilities"]["masks"]["tools"]
    path = tmp_path / "demo.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    loaded = load_export(path)
    assert loaded is not None
    masks = loaded.export.models[0].capabilities.masks
    assert masks is not None
    assert masks.tools == ()

    reserialized = export_to_data(loaded.export, {}, ())
    reserialized_models = cast(list[dict[str, object]], reserialized["models"])
    reserialized_capabilities = cast(dict[str, object], reserialized_models[0]["capabilities"])
    reserialized_masks = cast(dict[str, object], reserialized_capabilities["masks"])
    assert "tools" not in reserialized_masks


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


def test_clean_up_model_requires_one_single_mask() -> None:
    build = _derive(clean_up_prompt())

    assert build.invalid_reasons == {}

    masks = build.export.models[0].capabilities.masks
    assert masks is not None
    assert masks.max == 1
    assert masks.required is True
