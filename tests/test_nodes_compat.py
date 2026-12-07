"""Compatibility checks: prompts saved before the 0.2 inputs still load."""

from __future__ import annotations

import json
from pathlib import Path

import test_nodes_support as support

from upai_provider.nodes import extension

support.install()

FIXTURES = Path(__file__).resolve().parent / "fixtures"
BASELINE = json.loads((FIXTURES / "node-inputs-0.1.1.json").read_text(encoding="utf-8"))
PROMPT = json.loads((FIXTURES / "prompt-0.1.1.json").read_text(encoding="utf-8"))
SCHEMAS = {
    schema.node_id: schema for schema in (node.define_schema() for node in extension.NODE_CLASSES)
}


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
