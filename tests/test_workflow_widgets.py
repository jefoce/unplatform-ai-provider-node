"""Widget layout checks for every saved example workflow."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest
from widget_layout import (
    POWER_LORA,
    PRIMITIVE_LAYOUTS,
    build_layout,
    check_named_values,
    check_unavailable_node,
    matched_slots,
    validate_node_widgets,
)

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "object_info"


def _load_definitions() -> dict[str, dict[str, Any]]:
    definitions: dict[str, dict[str, Any]] = {}
    for path in sorted(FIXTURE_DIR.glob("*.json")):
        if path.name.startswith("_") or path.name == "packs.json":
            continue
        payload = cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
        assert isinstance(payload.get("_provenance"), str), path.name
        for node_type, info in payload.items():
            if node_type == "_provenance":
                continue
            assert node_type not in definitions, f"duplicate definition for {node_type}"
            definitions[node_type] = cast(dict[str, Any], info)
    return definitions


def _load_unavailable() -> dict[str, list[str]]:
    payload = cast(
        dict[str, Any],
        json.loads((FIXTURE_DIR / "_unavailable.json").read_text(encoding="utf-8")),
    )
    assert isinstance(payload.get("_provenance"), str)
    packs = cast(dict[str, list[str]], payload["packs"])
    return packs


DEFINITIONS = _load_definitions()
UNAVAILABLE_PACKS = _load_unavailable()
UNAVAILABLE_TYPES = {
    node_type for node_types in UNAVAILABLE_PACKS.values() for node_type in node_types
}
WORKFLOWS = sorted(path.name for path in WORKFLOW_DIR.glob("*-upai.json"))


def _graph(name: str) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8")))


def _nodes(graph: dict[str, Any]) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], graph["nodes"])


def _validate_all_nodes(name: str) -> None:
    for node in _nodes(_graph(name)):
        node_type = str(node["type"])
        check_named_values(node)
        if node_type == POWER_LORA or node_type in PRIMITIVE_LAYOUTS:
            validate_node_widgets(node, DEFINITIONS.get(node_type))
            continue
        definition = DEFINITIONS.get(node_type)
        if definition is not None:
            if definition.get("partial"):
                continue
            validate_node_widgets(node, definition)
            continue
        if node_type in UNAVAILABLE_TYPES:
            check_unavailable_node(node)
            continue
        raise AssertionError(
            f"{name}: node {node.get('id')} type {node_type} has no snapshot or unavailable entry"
        )


@pytest.mark.parametrize("name", WORKFLOWS)
def test_workflow_widget_layouts(name: str) -> None:
    _validate_all_nodes(name)


def test_snapshots_cover_workflow_types() -> None:
    used: set[str] = set()
    for name in WORKFLOWS:
        used.update(str(node["type"]) for node in _nodes(_graph(name)))
    missing = used - set(DEFINITIONS) - UNAVAILABLE_TYPES
    assert missing == set()
    assert set(DEFINITIONS) & UNAVAILABLE_TYPES == set()


def test_seedvr2_video_upscaler_layout() -> None:
    definition = DEFINITIONS["SeedVR2VideoUpscaler"]
    layout = build_layout(
        {"type": "SeedVR2VideoUpscaler", "inputs": [], "widgets_values": []}, definition
    )
    assert layout is not None
    assert len(layout) == 13
    assert [slot.name for slot in layout] == [
        "seed",
        "control_after_generate",
        "resolution",
        "max_resolution",
        "batch_size",
        "uniform_batch_size",
        "color_correction",
        "temporal_overlap",
        "prepend_frames",
        "input_noise_scale",
        "latent_noise_scale",
        "offload_device",
        "enable_debug",
    ]

    graph = _graph("core-tools-upai.json")
    upscalers = {
        int(node["id"]): node for node in _nodes(graph) if node["type"] == "SeedVR2VideoUpscaler"
    }
    assert set(upscalers) == {6, 12, 19, 26}
    for node in upscalers.values():
        validate_node_widgets(node, definition)


def test_seedvr2_saved_arrays_use_required_first_widget_order() -> None:
    definition = DEFINITIONS["SeedVR2VideoUpscaler"]
    graph = _graph("core-tools-upai.json")
    upscalers = {
        int(node["id"]): node for node in _nodes(graph) if node["type"] == "SeedVR2VideoUpscaler"
    }
    for node in upscalers.values():
        pairs = matched_slots(node, definition)
        assert pairs is not None
        values = {slot.name: value for slot, value in pairs}
        assert values["color_correction"] == "lab"
        assert values["temporal_overlap"] == 0
        assert values["prepend_frames"] == 0
        assert values["input_noise_scale"] == 0.0
        assert values["latent_noise_scale"] == 0.0
        assert values["offload_device"] == "cpu"
        assert values["enable_debug"] is False

    old_order = {
        "id": 12,
        "type": "SeedVR2VideoUpscaler",
        "inputs": [],
        "widgets_values": [42, "fixed", 2048, 0, 1, False, 0, 0, "lab", 0.0, 0.0, "cpu", False],
    }
    with pytest.raises(AssertionError) as error:
        validate_node_widgets(old_order, definition)
    assert str(error.value) == (
        "node 12 SeedVR2VideoUpscaler: first mismatched input color_correction expected "
        "Combo in ['lab', 'wavelet', 'wavelet_adaptive', 'hsv', 'adain', 'none'], got 0; "
        "mismatched input prepend_frames expected Int within 0..32, got 'lab'"
    )


def test_broken_seedvr2_widget_array_reports_first_mismatch() -> None:
    definition = DEFINITIONS["SeedVR2VideoUpscaler"]
    node = {
        "id": 6,
        "type": "SeedVR2VideoUpscaler",
        "inputs": [],
        "widgets_values": [42, 2048, 0, 1, False, 0, 0, "lab", 0.0, 0.0, "cpu", False],
    }

    with pytest.raises(AssertionError) as error:
        validate_node_widgets(node, definition)

    message = str(error.value)
    assert "6" in message
    assert "SeedVR2VideoUpscaler" in message
    assert "seed control missing" in message
    assert "resolution expected Int within 16..16384, got control slot shift" in message


def test_seedvr2_loader_layouts_are_skipped() -> None:
    partial = sorted(node_type for node_type, info in DEFINITIONS.items() if info.get("partial"))
    assert partial == ["SeedVR2LoadDiTModel", "SeedVR2LoadVAEModel"]
    pytest.skip(f"partial SeedVR2 loader definitions skipped: {', '.join(partial)}")


def test_power_lora_loader_frontend_layout() -> None:
    count = 0
    for name in WORKFLOWS:
        for node in _nodes(_graph(name)):
            if node["type"] != POWER_LORA:
                continue
            count += 1
            validate_node_widgets(node, None)
    assert count > 0


def test_primitive_frontend_layouts() -> None:
    int_layout = build_layout({"type": "PrimitiveInt"}, None)
    assert int_layout is not None
    assert [slot.name for slot in int_layout] == ["value", "control_after_generate"]

    for node_type in ("PrimitiveFloat", "PrimitiveBoolean", "PrimitiveString"):
        layout = build_layout({"type": node_type}, None)
        assert layout is not None
        assert [slot.name for slot in layout] == ["value"]

    for name in WORKFLOWS:
        for node in _nodes(_graph(name)):
            if node["type"] in PRIMITIVE_LAYOUTS:
                validate_node_widgets(node, DEFINITIONS.get(str(node["type"])))


def test_unavailable_seed_control_rule() -> None:
    broken = {
        "id": 1113,
        "type": "LTXVTiledFusionSampler",
        "inputs": [{"name": "seed", "type": "INT", "link": 1, "widget": {"name": "seed"}}],
        "widgets_values": [0, 1],
    }
    with pytest.raises(AssertionError, match="seed control missing"):
        check_unavailable_node(broken)

    shifted = {
        "id": 1,
        "type": "AutoDownloadBiRefNetModel",
        "inputs": [],
        "widgets_values": ["fixed"],
    }
    with pytest.raises(AssertionError, match="unknown control slot shift"):
        check_unavailable_node(shifted)
