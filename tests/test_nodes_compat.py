"""Compatibility checks: prompts saved before the 0.2 inputs still load."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import test_nodes_support as support

from upai_provider.nodes import extension

support.install()

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORDER_SOURCE = (ROOT / "web" / "upai-order.js").read_text(encoding="utf-8")
BASELINE = json.loads((FIXTURES / "node-inputs-0.1.1.json").read_text(encoding="utf-8"))
PROMPT = json.loads((FIXTURES / "prompt-0.1.1.json").read_text(encoding="utf-8"))
SCHEMAS = {
    schema.node_id: schema for schema in (node.define_schema() for node in extension.NODE_CLASSES)
}
WIDGET_TYPES = frozenset({"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO"})


def _js_table(name: str) -> dict[str, Any]:
    match = re.search(rf"export const {name} = (\{{.*?\}});", ORDER_SOURCE, re.S)
    assert match is not None, f"missing {name} in web/upai-order.js"

    body = re.sub(r",(\s*[}\]])", r"\1", match.group(1))

    return json.loads(body)


def _widget_inputs(schema: support.Schema) -> list[support.InputSpec]:
    return [item for item in schema.inputs if item.io_type in WIDGET_TYPES]


def _declaration_order(schema: support.Schema) -> list[str]:
    return [item.id for item in _widget_inputs(schema)]


def _required_first_order(schema: support.Schema) -> list[str]:
    widgets = _widget_inputs(schema)
    return [item.id for item in widgets if not item.optional] + [
        item.id for item in widgets if item.optional
    ]


def test_inputs_added_after_0_1_1_are_optional() -> None:
    offenders: dict[str, list[str]] = {}
    for node_id, schema in SCHEMAS.items():
        stored = set(BASELINE.get(node_id, ()))
        missing = [item.id for item in schema.inputs if item.id not in stored and not item.optional]
        if missing:
            offenders[node_id] = missing

    assert not offenders, f"inputs added after 0.1.1 must be optional: {offenders}"


def test_stored_0_1_1_prompt_passes_node_schemas() -> None:
    for node_id, node in PROMPT.items():
        schema = SCHEMAS[node["class_type"]]
        present = set(node["inputs"])
        missing = [
            item.id for item in schema.inputs if not item.optional and item.id not in present
        ]

        assert not missing, f"{schema.node_id} {node_id} misses required inputs: {missing}"


def test_input_widget_order_is_unchanged() -> None:
    offenders: dict[str, list[str]] = {}
    for node_id, schema in SCHEMAS.items():
        current = [item.id for item in schema.inputs]
        stored = BASELINE.get(node_id, [])
        # New inputs may be inserted, so the stored order is checked as a subsequence.
        positions = [current.index(name) for name in stored if name in current]
        if positions != sorted(positions):
            offenders[node_id] = stored

    assert not offenders, f"stored input order changed: {offenders}"


def test_js_widget_order_tables_match_schemas() -> None:
    current = _js_table("CURRENT_WIDGET_ORDER")
    legacy = _js_table("LEGACY_WIDGET_ORDER")

    for node_id, names in current.items():
        assert node_id in SCHEMAS, node_id
        assert names == _required_first_order(SCHEMAS[node_id]), node_id

    for node_id, schema in SCHEMAS.items():
        if _declaration_order(schema) != _required_first_order(schema):
            assert node_id in current, f"missing current order for {node_id}"

    for node_id, entries in legacy.items():
        assert node_id in SCHEMAS, node_id
        declaration = set(_declaration_order(SCHEMAS[node_id]))
        for length, names in entries.items():
            assert len(names) == int(length), f"{node_id} length {length}"
            assert len(set(names)) == len(names), f"{node_id} duplicate names"
            assert set(names) <= declaration, f"{node_id} unknown names in length {length}"

    assert legacy["UPAIMask"]["19"] == _declaration_order(SCHEMAS["UPAIMask"])
    assert legacy["UPAIModel"]["11"] == _declaration_order(SCHEMAS["UPAIModel"])
    assert legacy["UPAIModel"]["10"] == [
        name for name in _declaration_order(SCHEMAS["UPAIModel"]) if name != "role"
    ]


def test_comfy_widget_order_is_covered_by_the_js_migration() -> None:
    current = _js_table("CURRENT_WIDGET_ORDER")
    legacy = _js_table("LEGACY_WIDGET_ORDER")
    missing: dict[str, list[str]] = {}

    for node_id, schema in SCHEMAS.items():
        declaration = _declaration_order(schema)
        comfy_order = _required_first_order(schema)
        assert sorted(comfy_order) == sorted(declaration), f"{node_id} is not a permutation"
        if comfy_order == declaration:
            if node_id in current:
                assert current[node_id] == comfy_order, node_id
            continue

        if current.get(node_id) != comfy_order or not legacy.get(node_id):
            missing[node_id] = comfy_order

    assert not missing, f"nodes need a widget order migration entry: {missing}"
