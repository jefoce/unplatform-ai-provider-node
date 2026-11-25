"""Tests for the UPAI Tool Option node."""

import pytest
import test_nodes_support as support

from upai_provider.constants import NODE_UPAI_TOOL_OPTION
from upai_provider.nodes.io_types import CATEGORY
from upai_provider.nodes.tool_option import UPaiToolOption

support.install()

NUMBER = {
    "name": "blur_background.strength",
    "kind": "number",
    "min": 0.0,
    "max": 100.0,
    "step": 1.0,
    "choices": "",
    "default": "",
    "label": "Strength",
    "value": "",
}


def test_schema_exposes_the_tool_contract() -> None:
    schema = UPaiToolOption.define_schema()

    assert schema.node_id == NODE_UPAI_TOOL_OPTION
    assert schema.display_name == "UPAI Tool Option"
    assert schema.category == CATEGORY
    assert schema.kwargs["version"] == "1.0.0"
    assert [item.id for item in schema.inputs] == [
        "name",
        "kind",
        "min",
        "max",
        "step",
        "choices",
        "default",
        "label",
        "value",
    ]
    assert [item.id for item in schema.outputs] == ["number", "integer", "text"]


def test_execute_number_reads_the_value() -> None:
    output = UPaiToolOption.execute(**{**NUMBER, "value": "42"})

    assert output.args == (42.0, 42, "42")


def test_execute_number_falls_back_to_default_then_min() -> None:
    with_default = UPaiToolOption.execute(**{**NUMBER, "default": "12.5"})
    with_min = UPaiToolOption.execute(**{**NUMBER, "min": 5.0})

    assert with_default.args == (12.5, 12, "12.5")
    assert with_min.args == (5.0, 5, "5")


def test_execute_choice_reads_the_value_and_defaults() -> None:
    params = {**NUMBER, "kind": "choice", "choices": "x2,x4,slow"}
    chosen = UPaiToolOption.execute(**{**params, "value": "x4"})
    first = UPaiToolOption.execute(**params)
    default = UPaiToolOption.execute(**{**params, "default": "slow"})

    assert chosen.args == (0.0, 0, "x4")
    assert first.args == (0.0, 0, "x2")
    assert default.args == (0.0, 0, "slow")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": ""}, "name must match"),
        ({"name": "Bad-Name"}, "name must match"),
        ({"min": 100.0}, "min must be below max"),
        ({"step": 0.0}, "step must be above 0"),
        ({"kind": "choice", "choices": "a,b,c,d,e,f,g,h,i"}, "choices must be at most"),
        ({"kind": "choice", "choices": "ok,Bad"}, "must match"),
        ({"label": "x" * 25}, "label must be at most"),
    ],
)
def test_validate_inputs_raises_for_each_rule(changes: dict[str, object], message: str) -> None:
    params = {**NUMBER, **changes}

    with pytest.raises(ValueError, match=message):
        UPaiToolOption.validate_inputs(**params)
