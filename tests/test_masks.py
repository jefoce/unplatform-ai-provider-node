"""UPAI Mask node, mask request parsing and mask capability tests."""

from __future__ import annotations

import base64
import io
import json
import re
import struct
import time
import zlib
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from conftest import load_fixture
from PIL import Image
from test_export_support import copy_prompt, image_prompt, node
from test_nodes_support import set_directories

from upai_provider.export_graph import derive_export
from upai_provider.nodes.mask import UPaiMask
from upai_provider.nodes.mask_ops import blur_mask, grow_mask
from upai_provider.protocol import (
    ImageJobRequest,
    InputReference,
    MaskRequest,
    Model,
    Pricing,
    ProtocolError,
    parse_image_job_request,
)
from upai_provider.protocol.constants import (
    MASK_AREAS_MAX,
    MASK_MAX_BYTES,
    MASK_MAX_PIXELS,
    MASK_MAX_PROMPT_CHARS,
)
from upai_provider.uploads import UploadStore
from upai_provider.validation import check_mask_files
from upai_provider.validation_image import validate_image

SHA_A = "a" * 64
SHA_B = "b" * 64
WIDGET_TYPES = frozenset({"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO"})
MASK_TOOL_INPUTS = (
    "tool_brush",
    "tool_segment",
    "tool_ellipse",
    "tool_rect",
    "tool_eraser",
    "tool_invert",
    "tool_refine",
)


def derive(prompt: dict[str, Any]):
    return derive_export(
        source="workflows/demo.json",
        prompt=prompt,
        source_mtime=100.0,
        exported_at="2026-11-06T00:00:00Z",
        comfy_version="0.43.0",
    )


def protocol_model(prompt: dict[str, Any]) -> Model:
    exported = derive(prompt).export.models[0]

    return Model(
        id=exported.model_id,
        name=exported.name,
        description=exported.description,
        kind=exported.kind,
        status="ready",
        status_reason=None,
        updated_at="2026-11-06T00:00:00Z",
        pricing=Pricing(per_run_usd=0),
        capabilities=exported.capabilities,
    )


def masked_image_prompt(*, index: int = 1, required: bool = False) -> dict[str, Any]:
    prompt = copy_prompt(image_prompt())
    prompt["7"] = node(
        "UPAIMask",
        index=index,
        image_index=1,
        required=required,
        invert=False,
        grow=0,
        blur=0,
        mask="",
    )
    prompt["5"]["inputs"]["mask"] = ["7", 0]

    return prompt


def areas_image_prompt(*, required: bool = False) -> dict[str, Any]:
    prompt = copy_prompt(image_prompt())
    prompt["7"] = node(
        "UPAIMask",
        mode="areas",
        index=1,
        image_index=1,
        required=required,
        invert=False,
        grow=0,
        blur=0,
        mask="",
    )
    prompt["5"]["inputs"]["mask"] = ["7", 0]

    return prompt


def png_bytes(width: int, height: int, mode: str, value: int = 255) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, (width, height), value).save(buffer, format="PNG")

    return buffer.getvalue()


def test_node_schema_has_the_mask_inputs_and_outputs() -> None:
    schema = UPaiMask.define_schema()

    assert schema.node_id == "UPAIMask"
    assert schema.display_name == "UPAI Mask"
    assert [item.id for item in schema.inputs] == [
        "mode",
        "index",
        "image_index",
        "required",
        "invert",
        "grow",
        "blur",
        "mask",
        "ref_size",
        "clip",
        "conditioning",
        "area_strength",
        "area_bounds",
        "upai_areas",
        "tool_brush",
        "tool_segment",
        "tool_ellipse",
        "tool_rect",
        "tool_eraser",
        "tool_invert",
        "tool_refine",
    ]
    assert [item.id for item in schema.outputs] == [
        "mask",
        "image",
        "present",
        "area_masks",
        "area_count",
        "area_prompt",
        "area_refs",
        "area_ref_present",
        "area_ref_slots",
        "conditioning",
        "bbox_mask",
        "bbox_union",
    ]


def test_saved_mask_widgets_keep_their_positions() -> None:
    fixture = Path(__file__).resolve().parent / "fixtures" / "mask-widgets-0.2.0.json"
    saved = json.loads(fixture.read_text(encoding="utf-8"))
    assert saved["node_id"] == 97
    saved_widgets = saved["widgets_values"]
    schema = UPaiMask.define_schema()
    widget_inputs = [item for item in schema.inputs if item.io_type in WIDGET_TYPES]

    assert [item.id for item in widget_inputs[: len(saved_widgets)]] == [
        "mode",
        "index",
        "image_index",
        "required",
        "invert",
        "grow",
        "blur",
        "mask",
        "ref_size",
        "area_strength",
        "area_bounds",
        "upai_areas",
    ]
    assert saved_widgets == ["areas", 1, 1, True, False, 0, 0, "", 1024, 1.0, "default", ""]

    new_inputs = widget_inputs[len(saved_widgets) :]
    assert [item.id for item in new_inputs] == list(MASK_TOOL_INPUTS)
    assert all(item.io_type == "BOOLEAN" for item in new_inputs)
    assert all(item.kwargs["default"] is True for item in new_inputs)

    tool_values = [True, False, True, False, False, True, False]
    saved_with_tools = [*saved_widgets, *tool_values]
    assert len(saved_with_tools) == len(widget_inputs)
    read_back = dict(zip((item.id for item in widget_inputs), saved_with_tools, strict=True))
    assert [read_back[name] for name in MASK_TOOL_INPUTS] == tool_values
    assert read_back["mode"] == "areas"


# These modules drive external tools under test and may spawn processes.
_EXTERNAL_TOOL_TESTS = frozenset(
    {
        "e2e/conftest.py",
        "test_release_version_script.py",
        "test_web_paths.py",
        "test_web_toggle.py",
    }
)


def test_tests_do_not_shell_out() -> None:
    subprocess_word = "sub" + "process"  # avoid matching this test itself
    git_word = "git"
    pattern = re.compile(rf"\b{subprocess_word}\b|\b{git_word}\s")
    tests_dir = Path(__file__).resolve().parent
    offenders = sorted(
        relative
        for path in tests_dir.rglob("*.py")
        if (relative := path.relative_to(tests_dir).as_posix()) not in _EXTERNAL_TOOL_TESTS
        and pattern.search(path.read_text(encoding="utf-8"))
    )

    assert not offenders, f"forbidden {subprocess_word} or {git_word} call in tests: {offenders}"


@pytest.mark.parametrize(
    "name",
    ["qwen-2-1-upai.json"],
)
def test_saved_graph_mask_link_resolves_to_the_same_output_slot(name: str) -> None:
    schema = UPaiMask.define_schema()
    path = Path(__file__).resolve().parents[1] / "workflows" / name
    graph = json.loads(path.read_text(encoding="utf-8"))
    source = next(item for item in graph["nodes"] if item["type"] == "UPAIMask")

    saved_outputs = source["outputs"]
    assert [output.id for output in schema.outputs[: len(saved_outputs)]] == [
        output["name"] for output in saved_outputs
    ]
    for link in graph["links"]:
        if link[1] != source["id"]:
            continue

        output = schema.outputs[link[2]]
        assert output.id == saved_outputs[link[2]]["name"]
        assert output.io_type == link[5]


def test_execute_returns_the_mask_at_file_size(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    image = Image.new("L", (8, 6), 0)
    image.paste(255, (0, 0, 4, 6))
    image.save(tmp_path / "mask.png")

    result = UPaiMask.execute(
        index=1,
        image_index=1,
        required=False,
        invert=False,
        grow=0,
        blur=0,
        mask="mask.png",
    )

    mask, preview, present = result.args[:3]
    assert present is True
    assert mask.shape == (1, 6, 8)
    assert preview.shape == (1, 6, 8, 3)
    assert mask[0, 0, 0] == pytest.approx(1.0)
    assert mask[0, 0, 7] == pytest.approx(0.0)


@pytest.mark.parametrize("mode", ["1", "LA", "RGB", "RGBA"])
def test_converted_masks_match_the_l_plane(tmp_path: Path, mode: str) -> None:
    set_directories(input=tmp_path)
    base = Image.new("L", (8, 6), 0)
    base.paste(255, (0, 0, 4, 6))
    base.save(tmp_path / "base.png")
    base.convert(mode).save(tmp_path / "converted.png")

    def plane(name: str) -> np.ndarray:
        result = UPaiMask.execute(
            index=1,
            image_index=1,
            required=False,
            invert=False,
            grow=0,
            blur=0,
            mask=name,
        )

        return np.asarray(result.args[0][0])

    np.testing.assert_array_equal(plane("converted.png"), plane("base.png"))


def test_execute_without_a_mask_returns_zeros(tmp_path: Path) -> None:
    set_directories(input=tmp_path)

    result = UPaiMask.execute(
        index=1,
        image_index=1,
        required=False,
        invert=False,
        grow=0,
        blur=0,
        mask="",
    )

    mask, _, present = result.args[:3]
    assert present is False
    assert not mask.any()


def _area_mask(path: Path, *, left: bool) -> None:
    image = Image.new("L", (8, 6), 0)
    image.paste(255, (0, 0, 4, 6) if left else (4, 0, 8, 6))
    image.save(path)


def _mask_file(
    path: Path,
    box: tuple[int, int, int, int],
    *,
    size: tuple[int, int] = (8, 6),
    value: int = 255,
) -> None:
    image = Image.new("L", size, 0)
    image.paste(value, box)
    image.save(path)


class FakeClip:
    def tokenize(self, text: str) -> str:
        return text

    def encode_from_tokens_scheduled(self, tokens: str) -> list[Any]:
        return [[{"tokens": tokens}, {}]]


def test_execute_areas_builds_the_union_and_prompts(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _area_mask(tmp_path / "left.png", left=True)
    _area_mask(tmp_path / "right.png", left=False)
    ref = tmp_path / "ref.png"
    Image.new("RGB", (16, 8), (255, 0, 0)).save(ref)

    areas = [
        {
            "index": 2,
            "mask": str(tmp_path / "right.png"),
            "prompt": "right",
            "ref": str(ref),
            "ref_index": 2,
        },
        {
            "index": 1,
            "mask": str(tmp_path / "left.png"),
            "prompt": "left",
            "ref": str(ref),
            "ref_index": 1,
        },
    ]
    result = UPaiMask.execute(
        mode="areas",
        ref_size=8,
        upai_areas=json.dumps(areas),
    )

    mask, preview, present, area_masks, count, prompt, refs, ref_present, slots, combined = (
        result.args[:10]
    )
    bbox_mask = result.args[10]
    assert present is True
    assert count == 2
    assert mask.shape == (1, 6, 8)
    assert preview.shape == (1, 6, 8, 3)
    assert area_masks.shape == (2, 6, 8)
    assert bbox_mask.shape == (2, 6, 8)
    assert prompt == "Area 1: left\nArea 2: right"
    assert refs.shape == (2, 8, 8, 3)
    assert ref_present == "1,1"
    assert slots == "1,2"
    assert combined is None
    assert mask[0, 0, 0] == pytest.approx(1.0)
    assert mask[0, 0, 7] == pytest.approx(1.0)


def test_execute_areas_adds_masked_conditioning(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _area_mask(tmp_path / "left.png", left=True)
    areas = [{"index": 1, "mask": str(tmp_path / "left.png"), "prompt": "a sky", "ref": None}]
    base = [[{"tokens": "base"}, {"weight": 1.0}]]

    result = UPaiMask.execute(
        mode="areas",
        clip=FakeClip(),
        conditioning=base,
        area_strength=0.5,
        area_bounds="mask bounds",
        ref_size=8,
        upai_areas=json.dumps(areas),
    )

    combined = result.args[9]
    assert len(combined) == 2
    assert combined[0] is base[0]
    assert combined[1][0] == {"tokens": "a sky"}
    assert combined[1][1]["mask_strength"] == pytest.approx(0.5)
    assert combined[1][1]["set_area_to_bounds"] is True
    assert combined[1][1]["mask"].shape == (1, 6, 8)


def test_execute_single_mode_keeps_the_input_conditioning(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    base: list[Any] = [[{"tokens": "base"}, {}]]

    result = UPaiMask.execute(mode="single", conditioning=base, mask="")

    assert result.args[9] is base


def test_bbox_mask_single_fills_the_known_bounds(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (1, 1, 5, 4))

    result = UPaiMask.execute(mask="mask.png")

    bbox = np.asarray(result.args[10][0])
    expected = np.zeros((6, 8), dtype=np.float32)
    expected[1:4, 1:5] = 1.0
    np.testing.assert_array_equal(bbox, expected)


def test_bbox_mask_single_offset_mask_uses_expected_rows_and_columns(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (2, 1, 6, 5))

    result = UPaiMask.execute(mask="mask.png")

    bbox = np.asarray(result.args[10][0])
    assert list(np.flatnonzero(bbox.any(axis=1))) == [1, 2, 3, 4]
    assert list(np.flatnonzero(bbox.any(axis=0))) == [2, 3, 4, 5]
    assert bbox[1:5, 2:6].all()
    assert bbox.sum() == pytest.approx(16.0)


def test_bbox_mask_single_empty_mask_is_zeros(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (0, 0, 0, 0))

    result = UPaiMask.execute(mask="mask.png")

    bbox = np.asarray(result.args[10])
    assert bbox.shape == (1, 6, 8)
    assert not bbox.any()


def test_bbox_mask_areas_batches_one_rect_per_area_in_index_order(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 2, 2))
    _mask_file(tmp_path / "two.png", (2, 1, 5, 4))
    _mask_file(tmp_path / "three.png", (5, 3, 8, 6))
    areas = [
        {"index": 3, "mask": str(tmp_path / "three.png")},
        {"index": 1, "mask": str(tmp_path / "one.png")},
        {"index": 2, "mask": str(tmp_path / "two.png")},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    bbox = np.asarray(result.args[10])
    assert bbox.shape == (3, 6, 8)
    assert list(np.flatnonzero(bbox[0].any(axis=1))) == [0, 1]
    assert list(np.flatnonzero(bbox[0].any(axis=0))) == [0, 1]
    assert list(np.flatnonzero(bbox[1].any(axis=1))) == [1, 2, 3]
    assert list(np.flatnonzero(bbox[1].any(axis=0))) == [2, 3, 4]
    assert list(np.flatnonzero(bbox[2].any(axis=1))) == [3, 4, 5]
    assert list(np.flatnonzero(bbox[2].any(axis=0))) == [5, 6, 7]


def test_bbox_mask_single_grow_uses_the_grown_bounds(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (2, 2, 3, 3))

    result = UPaiMask.execute(mask="mask.png", grow=1)

    bbox = np.asarray(result.args[10][0])
    assert list(np.flatnonzero(bbox.any(axis=1))) == [1, 2, 3]
    assert list(np.flatnonzero(bbox.any(axis=0))) == [1, 2, 3]
    assert bbox.sum() == pytest.approx(9.0)


def test_bbox_union_single_equals_bbox_mask(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (2, 1, 6, 5))

    result = UPaiMask.execute(mask="mask.png")

    bbox_mask = np.asarray(result.args[10])
    bbox_union = np.asarray(result.args[11])
    assert bbox_union.shape == (1, 6, 8)
    np.testing.assert_array_equal(bbox_union, bbox_mask)


def test_bbox_union_areas_draws_both_rectangles_without_a_bridge(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 2, 2))
    _mask_file(tmp_path / "two.png", (6, 4, 8, 6))
    areas = [
        {"index": 1, "mask": str(tmp_path / "one.png")},
        {"index": 2, "mask": str(tmp_path / "two.png")},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    bbox_union = np.asarray(result.args[11])
    assert bbox_union.shape == (1, 6, 8)
    frame = bbox_union[0]
    assert list(np.flatnonzero(frame.any(axis=1))) == [0, 1, 4, 5]
    assert list(np.flatnonzero(frame.any(axis=0))) == [0, 1, 6, 7]
    assert not frame[2:4].any()
    assert not frame[:, 2:6].any()
    assert frame[0:2, 0:2].all()
    assert frame[4:6, 6:8].all()
    np.testing.assert_array_equal(frame, np.maximum.reduce(np.asarray(result.args[10])))


def test_bbox_union_empty_input_is_zeros(tmp_path: Path) -> None:
    set_directories(input=tmp_path)

    areas = UPaiMask.execute(mode="areas", ref_size=8, upai_areas="")
    single = UPaiMask.execute(mask="")

    for result in (areas, single):
        bbox_union = np.asarray(result.args[11])
        assert bbox_union.shape == (1, 64, 64)
        assert not bbox_union.any()


def test_three_areas_build_a_union_equal_to_the_element_wise_max(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 4, 3), value=255)
    _mask_file(tmp_path / "two.png", (2, 1, 6, 5), value=200)
    _mask_file(tmp_path / "three.png", (4, 3, 8, 6), value=100)
    areas = [
        {"index": 2, "mask": str(tmp_path / "two.png")},
        {"index": 3, "mask": str(tmp_path / "three.png")},
        {"index": 1, "mask": str(tmp_path / "one.png")},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    union, area_masks = result.args[0], result.args[3]
    assert area_masks.shape == (3, 6, 8)
    np.testing.assert_allclose(np.asarray(union[0]), np.maximum.reduce(np.asarray(area_masks)))
    assert np.asarray(area_masks[0]).max() == pytest.approx(1.0)
    assert np.asarray(area_masks[1]).max() == pytest.approx(200 / 255)
    assert np.asarray(area_masks[2]).max() == pytest.approx(100 / 255)


def test_grow_and_blur_apply_to_each_area_mask(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (1, 1, 2, 2), size=(9, 9))
    _mask_file(tmp_path / "two.png", (7, 7, 8, 8), size=(9, 9))
    areas = [
        {"index": 1, "mask": str(tmp_path / "one.png")},
        {"index": 2, "mask": str(tmp_path / "two.png")},
    ]

    result = UPaiMask.execute(
        mode="areas",
        grow=1,
        blur=1,
        ref_size=8,
        upai_areas=json.dumps(areas),
    )

    union = np.asarray(result.args[0][0])
    first, second = np.asarray(result.args[3])
    assert first.sum() == pytest.approx(9.0)
    assert second.sum() == pytest.approx(9.0)
    assert first[3, 3] > 0
    assert first[4, 4] == pytest.approx(0.0)
    assert second[5, 5] > 0
    assert second[4, 4] == pytest.approx(0.0)

    np.testing.assert_allclose(union, np.maximum(first, second))
    assert union.sum() == pytest.approx(first.sum() + second.sum())


def test_areas_without_masks_and_required_off_report_nothing(tmp_path: Path) -> None:
    set_directories(input=tmp_path)

    result = UPaiMask.execute(mode="areas", required=False, ref_size=8, upai_areas="")

    mask, _, present, area_masks, count, prompt, refs, ref_present, slots, _ = result.args[:10]
    bbox_mask = result.args[10]
    assert present is False
    assert count == 0
    assert prompt == ""
    assert area_masks.shape[0] == 0
    assert bbox_mask.shape[0] == 0
    assert refs.shape == (0, 8, 8, 3)
    assert ref_present == ""
    assert slots == ""
    assert not np.asarray(mask).any()


def test_conditioning_adds_one_entry_per_prompted_area(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 2, 6))
    _mask_file(tmp_path / "two.png", (3, 0, 5, 6))
    _mask_file(tmp_path / "three.png", (6, 0, 8, 6))
    areas = [
        {"index": 1, "mask": str(tmp_path / "one.png"), "prompt": "left"},
        {"index": 2, "mask": str(tmp_path / "two.png"), "prompt": ""},
        {"index": 3, "mask": str(tmp_path / "three.png"), "prompt": "right"},
    ]
    base: list[Any] = [[{"tokens": "base"}, {"weight": 1.0}], [{"tokens": "neg"}, {}]]

    result = UPaiMask.execute(
        mode="areas",
        clip=FakeClip(),
        conditioning=base,
        area_strength=0.25,
        area_bounds="default",
        ref_size=8,
        upai_areas=json.dumps(areas),
    )

    combined = result.args[9]
    assert len(combined) == len(base) + 2
    assert combined[: len(base)] == base
    added = combined[len(base) :]
    assert [entry[0]["tokens"] for entry in added] == ["left", "right"]
    for entry in added:
        assert set(entry[1]) >= {"mask", "mask_strength", "set_area_to_bounds"}
        assert entry[1]["mask"].shape == (1, 6, 8)
        assert entry[1]["mask_strength"] == pytest.approx(0.25)
        assert entry[1]["set_area_to_bounds"] is False


def test_area_prompt_lists_prompted_areas_in_index_order(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 2, 6))
    _mask_file(tmp_path / "two.png", (3, 0, 5, 6))
    _mask_file(tmp_path / "three.png", (6, 0, 8, 6))
    areas = [
        {"index": 3, "mask": str(tmp_path / "three.png"), "prompt": "tree"},
        {"index": 1, "mask": str(tmp_path / "one.png"), "prompt": "sky"},
        {"index": 2, "mask": str(tmp_path / "two.png"), "prompt": ""},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    assert result.args[5] == "Area 1: sky\nArea 3: tree"


def test_area_refs_are_black_without_a_ref_and_cover_fitted_with_one(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 4, 6))
    _mask_file(tmp_path / "two.png", (4, 0, 8, 6))
    ref = tmp_path / "red.png"
    Image.new("RGB", (16, 8), (255, 0, 0)).save(ref)
    areas = [
        {"index": 1, "mask": str(tmp_path / "one.png"), "ref": str(ref), "ref_index": 2},
        {"index": 2, "mask": str(tmp_path / "two.png")},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    refs = np.asarray(result.args[6])
    assert refs.shape == (2, 8, 8, 3)
    np.testing.assert_allclose(refs[0, :, :, 0], np.ones((8, 8)), atol=1e-6)
    np.testing.assert_allclose(refs[0, :, :, 1:], np.zeros((8, 8, 2)))
    assert not refs[1].any()
    assert result.args[7] == "1,0"
    assert result.args[8] == "2,0"


def test_area_ref_present_and_slots_name_each_area(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "one.png", (0, 0, 2, 6))
    _mask_file(tmp_path / "two.png", (3, 0, 5, 6))
    _mask_file(tmp_path / "three.png", (6, 0, 8, 6))
    red = tmp_path / "red.png"
    blue = tmp_path / "blue.png"
    Image.new("RGB", (8, 8), (255, 0, 0)).save(red)
    Image.new("RGB", (8, 8), (0, 0, 255)).save(blue)
    areas = [
        {"index": 1, "mask": str(tmp_path / "one.png"), "ref": str(red), "ref_index": 2},
        {"index": 2, "mask": str(tmp_path / "two.png")},
        {"index": 3, "mask": str(tmp_path / "three.png"), "ref": str(blue), "ref_index": 3},
    ]

    result = UPaiMask.execute(mode="areas", ref_size=4, upai_areas=json.dumps(areas))

    assert result.args[7] == "1,0,1"
    assert result.args[8] == "2,0,3"


def test_single_mask_and_area_ref_inside_the_input_directory_are_read(
    tmp_path: Path,
) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (0, 0, 4, 6))
    ref = tmp_path / "ref.png"
    Image.new("RGB", (8, 8), (255, 0, 0)).save(ref)

    single = UPaiMask.execute(mode="single", mask=str(tmp_path / "mask.png"))
    assert single.args[2] is True

    areas = [{"index": 1, "mask": str(tmp_path / "mask.png"), "ref": str(ref)}]
    result = UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))
    assert result.args[4] == 1
    assert result.args[7] == "1"


def test_mask_and_ref_outside_the_input_directory_raise(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_directories(input=tmp_path)
    outside = tmp_path_factory.mktemp("outside")
    outside_mask = outside / "outside-mask.png"
    outside_ref = outside / "outside-ref.png"
    _mask_file(outside_mask, (0, 0, 4, 6))
    Image.new("RGB", (8, 8), (255, 0, 0)).save(outside_ref)

    opened: list[str] = []
    real_open = Image.open

    def spy_open(fp: Any, *args: Any, **kwargs: Any) -> Any:
        opened.append(Path(fp).name)
        return real_open(fp, *args, **kwargs)

    monkeypatch.setattr(Image, "open", spy_open)

    with pytest.raises(RuntimeError, match=r"mask file outside-mask\.png"):
        UPaiMask.execute(mode="single", mask=str(outside_mask))

    areas = [{"index": 3, "mask": str(outside_mask)}]
    with pytest.raises(RuntimeError, match=r"area 3 mask outside-mask\.png"):
        UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))

    assert opened == []


def test_area_ref_outside_the_input_directory_raises(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    set_directories(input=tmp_path)
    _mask_file(tmp_path / "mask.png", (0, 0, 4, 6))
    outside_ref = tmp_path_factory.mktemp("outside") / "outside-ref.png"
    Image.new("RGB", (8, 8), (255, 0, 0)).save(outside_ref)
    areas = [{"index": 2, "mask": "mask.png", "ref": str(outside_ref)}]

    with pytest.raises(RuntimeError, match=r"area 2 ref outside-ref\.png"):
        UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))


def test_area_mask_deleted_before_run_raises(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    path = tmp_path / "gone.png"
    _mask_file(path, (0, 0, 4, 6))
    path.unlink()
    areas = [{"index": 2, "mask": str(path)}]

    with pytest.raises(RuntimeError, match=r"area 2 mask gone\.png"):
        UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))


def test_single_mask_deleted_before_run_raises(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    path = tmp_path / "gone.png"
    _mask_file(path, (0, 0, 4, 6))
    path.unlink()

    with pytest.raises(RuntimeError, match=r"mask file gone\.png"):
        UPaiMask.execute(mode="single", mask="gone.png")


def test_mask_symlink_outside_the_input_directory_raises(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    set_directories(input=tmp_path)
    outside = tmp_path_factory.mktemp("outside") / "real.png"
    _mask_file(outside, (0, 0, 4, 6))
    link = tmp_path / "link.png"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks are not available")

    with pytest.raises(RuntimeError, match=r"mask file link\.png"):
        UPaiMask.execute(mode="single", mask="link.png")

    areas = [{"index": 1, "mask": "link.png"}]
    with pytest.raises(RuntimeError, match=r"area 1 mask link\.png"):
        UPaiMask.execute(mode="areas", ref_size=8, upai_areas=json.dumps(areas))


def test_grow_blur_and_erode_on_a_known_mask() -> None:
    mask = np.zeros((5, 5), dtype=np.float32)
    mask[2, 2] = 1.0

    grown = grow_mask(mask, 1)
    assert grown[1:4, 1:4].sum() == pytest.approx(9.0)

    eroded = grow_mask(np.ones((5, 5), dtype=np.float32), -1)
    assert eroded[1:4, 1:4].sum() == pytest.approx(9.0)

    blurred = blur_mask(mask, 1)
    assert blurred[1:4, 1:4] == pytest.approx(1.0 / 9.0)


def reference_grow(mask: np.ndarray, pixels: int) -> np.ndarray:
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


@pytest.mark.parametrize("size", [(1, 1), (3, 4), (7, 9), (32, 16)])
@pytest.mark.parametrize("radius", [0, 1, 2, 5, 64])
@pytest.mark.parametrize("sign", [1, -1])
def test_grow_mask_matches_a_step_loop_on_random_masks(
    size: tuple[int, int], radius: int, sign: int
) -> None:
    mask = np.random.default_rng(radius + size[0]).random(size, dtype=np.float32)
    pixels = sign * radius

    np.testing.assert_array_equal(grow_mask(mask, pixels), reference_grow(mask, pixels))


def test_grow_mask_radius_64_on_256_square_completes_under_a_generous_bound() -> None:
    mask = np.random.default_rng(0).random((256, 256), dtype=np.float32)
    grow_mask(mask, 64)  # Warm the allocation path before timing it

    started = time.perf_counter()
    grow_mask(mask, 64)
    elapsed = time.perf_counter() - started

    assert elapsed < 0.05


def test_parse_masks_applies_defaults() -> None:
    request = parse_image_job_request(
        {
            "model": "sdxl",
            "prompt": "a car",
            "masks": [{"index": 2, "url": f"upai-upload:{SHA_A}"}],
        }
    )

    assert request.masks == (MaskRequest(index=2, image_index=1, url=f"upai-upload:{SHA_A}"),)


def test_parse_masks_reads_prompt_and_ref_index() -> None:
    request = parse_image_job_request(
        {
            "model": "sdxl",
            "prompt": "a car",
            "masks": [
                {
                    "index": 1,
                    "image_index": 2,
                    "url": f"upai-upload:{SHA_A}",
                    "prompt": "a clear sky",
                    "ref_index": 3,
                }
            ],
        }
    )

    assert request.masks == (
        MaskRequest(
            index=1,
            image_index=2,
            url=f"upai-upload:{SHA_A}",
            prompt="a clear sky",
            ref_index=3,
        ),
    )


def test_parse_masks_accepts_an_empty_prompt() -> None:
    request = parse_image_job_request(
        {
            "model": "sdxl",
            "prompt": "a car",
            "masks": [{"index": 1, "url": f"upai-upload:{SHA_A}", "prompt": ""}],
        }
    )

    assert request.masks[0].prompt == ""


@pytest.mark.parametrize(
    "entry",
    [
        {"index": 0, "url": f"upai-upload:{SHA_A}"},
        {"index": 9, "url": f"upai-upload:{SHA_A}"},
        {"index": 1, "image_index": 5, "url": f"upai-upload:{SHA_A}"},
        {"index": 1, "url": "https://example.com/mask.png"},
        {"index": 1, "url": f"upai-upload:{'z' * 64}"},
    ],
)
def test_parse_masks_rejects_bad_entries(entry: dict[str, Any]) -> None:
    with pytest.raises(ProtocolError):
        parse_image_job_request(
            {"model": "sdxl", "prompt": "a car", "masks": [entry]},
        )


def test_capability_reports_the_highest_index_and_required() -> None:
    model = derive(masked_image_prompt(index=3, required=True)).export.models[0]

    assert model.capabilities.masks is not None
    assert model.capabilities.masks.max == 3
    assert model.capabilities.masks.required is True


def test_capability_is_absent_without_a_mask_node() -> None:
    model = derive(image_prompt()).export.models[0]

    assert model.capabilities.masks is None


def test_areas_mode_reports_prompts_and_areas() -> None:
    model = derive(areas_image_prompt(required=True)).export.models[0]

    assert model.capabilities.masks is not None
    masks = model.capabilities.masks
    assert masks.max == 8
    assert masks.required is True
    assert masks.prompts is True
    assert masks.areas is True
    assert masks.max_prompt_chars == MASK_MAX_PROMPT_CHARS


@pytest.mark.parametrize("required", [False, True])
def test_areas_capability_follows_the_required_input(required: bool) -> None:
    model = derive(areas_image_prompt(required=required)).export.models[0]

    assert model.capabilities.masks is not None
    masks = model.capabilities.masks
    assert masks.max == MASK_AREAS_MAX
    assert masks.required is required
    assert masks.prompts is True
    assert masks.areas is True
    assert masks.max_prompt_chars == MASK_MAX_PROMPT_CHARS


def test_single_capability_omits_prompt_and_area_fields() -> None:
    model = derive(masked_image_prompt(index=2, required=True)).export.models[0]

    assert model.capabilities.masks is not None
    masks = model.capabilities.masks
    assert masks.max == 2
    assert masks.required is True
    assert masks.prompts is False
    assert masks.areas is False
    assert masks.max_prompt_chars is None


def test_two_areas_nodes_are_invalid() -> None:
    prompt = areas_image_prompt()
    prompt["8"] = node("UPAIMask", mode="areas", index=2, image_index=1)
    prompt["7"]["inputs"]["mask"] = ["8", 0]

    build = derive(prompt)

    assert set(build.invalid_reasons.values()) == {"Use one UPAI Mask in areas mode per workflow."}


def test_areas_and_single_nodes_are_invalid() -> None:
    prompt = areas_image_prompt()
    prompt["8"] = node("UPAIMask", mode="single", index=2, image_index=1)
    prompt["7"]["inputs"]["mask"] = ["8", 0]

    build = derive(prompt)

    assert set(build.invalid_reasons.values()) == {"Use one mask mode per workflow."}


def test_missing_required_mask_returns_the_exact_message() -> None:
    model = protocol_model(masked_image_prompt(required=True))

    with pytest.raises(ProtocolError) as raised:
        validate_image(ImageJobRequest(model="sdxl", prompt="a car"), model)

    assert raised.value.message == "This model needs a mask"


def test_a_request_without_masks_still_validates() -> None:
    model = protocol_model(image_prompt())

    assert validate_image(ImageJobRequest(model="sdxl", prompt="a car"), model) == 1


def areas_model(*, areas: bool = True) -> Model:
    """Image model with room for two image references and area support."""
    model = protocol_model(masked_image_prompt())
    capabilities = model.capabilities
    references = replace(
        capabilities.references,
        image=replace(capabilities.references.image, max=4),
    )
    assert capabilities.masks is not None
    masks = replace(
        capabilities.masks,
        prompts=True,
        areas=areas,
        max_prompt_chars=MASK_MAX_PROMPT_CHARS,
    )

    return replace(
        model,
        capabilities=replace(capabilities, references=references, masks=masks),
    )


def mask_areas_fixture_model() -> Model:
    """Image model matching models-mask-areas.json."""
    model = areas_model()
    capabilities = model.capabilities
    assert capabilities.masks is not None

    return replace(
        model,
        capabilities=replace(
            capabilities,
            masks=replace(capabilities.masks, max=MASK_AREAS_MAX),
        ),
    )


def area_request(
    *,
    prompt: str | None = None,
    ref_index: int | None = None,
    image_index: int = 1,
) -> ImageJobRequest:
    return ImageJobRequest(
        model="sdxl",
        prompt="a car",
        input_references=(
            InputReference(kind="image", url=f"upai-upload:{SHA_A}", slot=1),
            InputReference(kind="image", url=f"upai-upload:{SHA_B}", slot=2),
        ),
        masks=(
            MaskRequest(
                index=1,
                image_index=image_index,
                url=f"upai-upload:{SHA_A}",
                prompt=prompt,
                ref_index=ref_index,
            ),
        ),
    )


def test_empty_area_prompt_is_treated_as_absent() -> None:
    request = area_request(prompt="")
    validate_image(request, areas_model())

    assert request.masks[0].prompt == ""


def test_long_area_prompt_is_rejected() -> None:
    prompt = "x" * (MASK_MAX_PROMPT_CHARS + 1)

    with pytest.raises(ProtocolError) as raised:
        validate_image(area_request(prompt=prompt), areas_model())

    assert raised.value.code == "invalid_request"
    assert raised.value.message == f"mask prompt exceeds {MASK_MAX_PROMPT_CHARS} characters"
    assert raised.value.details["field"] == "masks[0].prompt"


def test_duplicate_mask_indexes_are_rejected() -> None:
    request = ImageJobRequest(
        model="sdxl",
        prompt="a car",
        input_references=(
            InputReference(kind="image", url=f"upai-upload:{SHA_A}", slot=1),
            InputReference(kind="image", url=f"upai-upload:{SHA_B}", slot=2),
        ),
        masks=(
            MaskRequest(
                index=1,
                image_index=1,
                url=f"upai-upload:{SHA_A}",
                prompt="left",
                ref_index=2,
            ),
            MaskRequest(
                index=1,
                image_index=1,
                url=f"upai-upload:{SHA_B}",
                prompt="right",
                ref_index=2,
            ),
        ),
    )

    model = areas_model()
    assert model.capabilities.masks is not None
    masks = replace(model.capabilities.masks, max=3)
    model = replace(model, capabilities=replace(model.capabilities, masks=masks))

    with pytest.raises(ProtocolError) as raised:
        validate_image(request, model)

    assert raised.value.message == "mask indexes must be unique"
    assert raised.value.details["field"] == "masks[1].index"


@pytest.mark.parametrize(
    ("fixture", "field"),
    [
        ("request-masks-areas-bad-ref-index.json", "masks[0].ref_index"),
        ("request-masks-areas-duplicate-index.json", "masks[1].index"),
        ("request-masks-areas-prompt-too-long.json", "masks[0].prompt"),
    ],
)
def test_invalid_area_fixture_is_rejected_by_the_validator(fixture: str, field: str) -> None:
    request = parse_image_job_request(load_fixture(fixture))

    with pytest.raises(ProtocolError) as raised:
        validate_image(request, mask_areas_fixture_model())

    assert raised.value.code == "invalid_request"
    assert raised.value.status == 400
    assert raised.value.details["field"] == field


@pytest.mark.parametrize("ref_index", [1, 3])
def test_ref_index_outside_the_image_references_is_rejected(ref_index: int) -> None:
    with pytest.raises(ProtocolError) as raised:
        validate_image(area_request(ref_index=ref_index), areas_model())

    assert raised.value.code == "invalid_request"
    assert (
        raised.value.message == "mask ref_index must be between 2 and 2 and differ from image_index"
    )
    assert raised.value.details["field"] == "masks[0].ref_index"


def test_areas_reject_an_image_index_other_than_one() -> None:
    with pytest.raises(ProtocolError) as raised:
        validate_image(area_request(ref_index=2, image_index=2), areas_model())

    assert raised.value.code == "invalid_request"
    assert raised.value.status == 400
    assert raised.value.message == "areas bind to image 1"
    assert raised.value.details["field"] == "masks[0].image_index"


def test_areas_fixture_with_image_index_two_is_rejected() -> None:
    request = parse_image_job_request(load_fixture("request-masks-areas-image-index.json"))

    with pytest.raises(ProtocolError) as raised:
        validate_image(request, mask_areas_fixture_model())

    assert raised.value.code == "invalid_request"
    assert raised.value.status == 400
    assert raised.value.message == "areas bind to image 1"
    assert raised.value.details["field"] == "masks[0].image_index"


@pytest.mark.parametrize("image_index", [None, 1])
def test_areas_accept_an_absent_or_one_image_index(image_index: int | None) -> None:
    body = load_fixture("request-masks-areas.json")
    if image_index is None:
        for mask in body["masks"]:
            mask.pop("image_index")
    else:
        for mask in body["masks"]:
            mask["image_index"] = image_index
    request = parse_image_job_request(body)

    assert validate_image(request, mask_areas_fixture_model()) == 1


def test_a_valid_area_passes() -> None:
    assert validate_image(area_request(prompt="a clear sky", ref_index=2), areas_model()) == 1


def test_single_mode_ignores_prompt_and_ref_index() -> None:
    model = areas_model(areas=False)

    assert validate_image(area_request(prompt="", ref_index=1), model) == 1


async def test_size_mismatch_names_the_mask_url(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(32, 32, "RGB"))
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))
    references = (InputReference(kind="image", url=image.ref, slot=1),)
    masks = (MaskRequest(index=1, image_index=1, url=mask.ref),)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(masks=masks, references=references, uploads=uploads)

    assert raised.value.code == "invalid_request"
    assert raised.value.details["field"] == "masks[0].url"


def jpeg_with_orientation(width: int, height: int, orientation: int) -> bytes:
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = orientation
    Image.new("RGB", (width, height), (0, 128, 0)).save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


async def test_mask_bound_size_uses_the_exif_transposed_size(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.jpg", "image/jpeg", jpeg_with_orientation(16, 8, 6))
    references = (InputReference(kind="image", url=image.ref, slot=1),)

    matching = await uploads.save("matching.png", "image/png", png_bytes(8, 16, "L"))
    await check_mask_files(
        masks=(MaskRequest(index=1, image_index=1, url=matching.ref),),
        references=references,
        uploads=uploads,
    )

    raw = await uploads.save("raw.png", "image/png", png_bytes(16, 8, "L"))
    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(
            masks=(MaskRequest(index=1, image_index=1, url=raw.ref),),
            references=references,
            uploads=uploads,
        )

    assert raised.value.code == "invalid_request"
    assert raised.value.message == "mask size must match the bound image"
    assert raised.value.details["field"] == "masks[0].url"


def test_transparent_rgba_mask_reads_rgb_luminance(tmp_path: Path) -> None:
    set_directories(input=tmp_path)
    # Alpha is ignored by design because the app server reads luminance too.
    Image.new("RGBA", (8, 6), (255, 255, 255, 0)).save(tmp_path / "mask.png")

    result = UPaiMask.execute(
        index=1,
        image_index=1,
        required=False,
        invert=False,
        grow=0,
        blur=0,
        mask="mask.png",
    )

    assert result.args[0][0, 0, 0] == pytest.approx(1.0)


@pytest.mark.parametrize("mode", ["1", "LA", "RGB", "RGBA"])
async def test_supported_mask_modes_are_accepted(tmp_path: Path, mode: str) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    base = Image.new("L", (16, 16), 0)
    base.paste(255, (0, 0, 8, 16))
    buffer = io.BytesIO()
    base.convert(mode).save(buffer, format="PNG")
    mask = await uploads.save("mask.png", "image/png", buffer.getvalue())

    await check_mask_files(
        masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
        references=(InputReference(kind="image", url=image.ref, slot=1),),
        uploads=uploads,
    )


@pytest.mark.parametrize("mode", ["P", "I;16"])
async def test_unsupported_mask_modes_are_rejected(tmp_path: Path, mode: str) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, mode))

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(
            masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
            references=(InputReference(kind="image", url=image.ref, slot=1),),
            uploads=uploads,
        )

    assert raised.value.code == "invalid_request"
    assert raised.value.details["field"] == "masks[0].url"
    assert raised.value.message == "mask must be L, 1, LA, RGB or RGBA PNG"


async def test_single_mode_with_image_index_two_binds_the_second_image(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    first = await uploads.save("first.png", "image/png", png_bytes(16, 16, "RGB"))
    second = await uploads.save("second.png", "image/png", png_bytes(24, 24, "RGB"))
    mask = await uploads.save("mask.png", "image/png", png_bytes(24, 24, "L"))
    references = (
        InputReference(kind="image", url=first.ref, slot=1),
        InputReference(kind="image", url=second.ref, slot=2),
    )
    request = ImageJobRequest(
        model="sdxl",
        prompt="a car",
        input_references=references,
        masks=(MaskRequest(index=1, image_index=2, url=mask.ref),),
    )

    assert validate_image(request, areas_model(areas=False)) == 1
    await check_mask_files(masks=request.masks, references=references, uploads=uploads)


async def test_data_bound_reference_size_is_measured(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    payload = base64.b64encode(png_bytes(16, 16, "RGB")).decode("ascii")
    reference = InputReference(kind="image", url=f"data:image/png;base64,{payload}", slot=1)
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))

    await check_mask_files(
        masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
        references=(reference,),
        uploads=uploads,
    )


async def test_unmeasurable_bound_reference_names_the_mask_url(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    reference = InputReference(kind="image", url="https://example.com/image.png", slot=1)
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(
            masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
            references=(reference,),
            uploads=uploads,
        )

    assert raised.value.code == "invalid_request"
    assert raised.value.details["field"] == "masks[0].url"


async def test_absent_image_reference_names_the_image_index(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))
    references = (InputReference(kind="image", url=image.ref, slot=1),)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(
            masks=(MaskRequest(index=1, image_index=3, url=mask.ref),),
            references=references,
            uploads=uploads,
        )

    assert raised.value.status == 400
    assert raised.value.message == "mask needs image reference 3"
    assert raised.value.details["field"] == "masks[0].image_index"


async def test_present_image_reference_at_image_index_one_passes(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))

    await check_mask_files(
        masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
        references=(InputReference(kind="image", url=image.ref, slot=1),),
        uploads=uploads,
    )


async def test_mask_over_byte_cap_returns_too_large(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    sha = "b" * 64
    path = uploads.root / f"{sha}.png"
    with path.open("wb") as file:
        file.truncate(MASK_MAX_BYTES + 1)
    references = (InputReference(kind="image", url=image.ref, slot=1),)
    masks = (MaskRequest(index=1, image_index=1, url=f"upai-upload:{sha}"),)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(masks=masks, references=references, uploads=uploads)

    assert raised.value.status == 413
    assert raised.value.code == "too_large"
    assert raised.value.details["field"] == "masks[0].url"


async def test_mask_over_pixel_cap_returns_too_large(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    width = MASK_MAX_PIXELS // 4000 + 1
    mask = await uploads.save("mask.png", "image/png", png_bytes(width, 4000, "L"))
    references = (InputReference(kind="image", url=image.ref, slot=1),)
    masks = (MaskRequest(index=1, image_index=1, url=mask.ref),)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(masks=masks, references=references, uploads=uploads)

    assert raised.value.status == 413
    assert raised.value.code == "too_large"
    assert raised.value.details["field"] == "masks[0].url"


def png_header_with_empty_idat(width: int, height: int) -> bytes:
    """Craft a PNG whose header claims a size but whose IDAT cannot decode."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", b"") + chunk(b"IEND", b"")


async def test_mask_pixel_cap_is_read_from_the_header(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    width = MASK_MAX_PIXELS // 4000 + 1
    mask = await uploads.save("mask.png", "image/png", png_header_with_empty_idat(width, 4000))
    references = (InputReference(kind="image", url=image.ref, slot=1),)
    masks = (MaskRequest(index=1, image_index=1, url=mask.ref),)

    # The empty IDAT fails a decode, so a 413 proves only the header was read.
    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(masks=masks, references=references, uploads=uploads)

    assert raised.value.status == 413
    assert raised.value.code == "too_large"
    assert raised.value.details["field"] == "masks[0].url"


async def test_malformed_png_stays_invalid_request(tmp_path: Path) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    image = await uploads.save("image.png", "image/png", png_bytes(16, 16, "RGB"))
    mask = await uploads.save("mask.png", "image/png", b"not a png")
    references = (InputReference(kind="image", url=image.ref, slot=1),)
    masks = (MaskRequest(index=1, image_index=1, url=mask.ref),)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(masks=masks, references=references, uploads=uploads)

    assert raised.value.status == 400
    assert raised.value.code == "invalid_request"
    assert raised.value.details["field"] == "masks[0].url"


async def test_decompression_bomb_mask_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    uploads = UploadStore(
        tmp_path / "uploads",
        max_bytes=20_971_520,
        clock=lambda: 0.0,
    )
    mask = await uploads.save("mask.png", "image/png", png_bytes(16, 16, "L"))
    payload = base64.b64encode(png_bytes(1, 1, "RGB")).decode("ascii")
    reference = InputReference(kind="image", url=f"data:image/png;base64,{payload}", slot=1)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1)

    with pytest.raises(ProtocolError) as raised:
        await check_mask_files(
            masks=(MaskRequest(index=1, image_index=1, url=mask.ref),),
            references=(reference,),
            uploads=uploads,
        )

    assert raised.value.code == "invalid_request"
    assert raised.value.details["field"] == "masks[0].url"
