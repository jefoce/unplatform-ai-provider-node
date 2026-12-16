"""Widget layout computation and checks for saved workflow nodes."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any, cast

WIDGET_TYPES = frozenset({"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO"})
CONTROL_VALUES = frozenset({"fixed", "increment", "decrement", "randomize"})
SEED_NAMES = frozenset({"seed", "noise_seed"})
POWER_LORA = "Power Lora Loader (rgthree)"
PRIMITIVE_LAYOUTS: dict[str, tuple[str, bool]] = {
    "PrimitiveInt": ("INT", True),
    "PrimitiveFloat": ("FLOAT", False),
    "PrimitiveBoolean": ("BOOLEAN", False),
    "PrimitiveString": ("STRING", False),
    "PrimitiveStringMultiline": ("STRING", False),
}
KNOWN_SNAPSHOT_DRIFT = frozenset({("KSampler", "scheduler", "bong_tangent")})
_TYPE_LABELS = {
    "INT": "Int",
    "FLOAT": "Float",
    "BOOLEAN": "Boolean",
    "STRING": "String",
    "COMBO": "Combo",
}


@dataclass(frozen=True)
class WidgetSlot:
    name: str
    type: str
    options: dict[str, Any]
    choices: tuple[Any, ...] | None = None
    optional: bool = False
    kind: str = "widget"
    input_name: str | None = None

    def describe(self) -> str:
        if self.type in ("INT", "FLOAT"):
            label = _TYPE_LABELS[self.type]
            min_value = self.options.get("min")
            max_value = self.options.get("max")
            has_min = isinstance(min_value, (int, float)) and not isinstance(min_value, bool)
            has_max = isinstance(max_value, (int, float)) and not isinstance(max_value, bool)
            if has_min and has_max:
                assert isinstance(min_value, (int, float)) and isinstance(max_value, (int, float))
                return f"{label} within {_format_number(min_value)}..{_format_number(max_value)}"
            if has_min:
                assert isinstance(min_value, (int, float))
                return f"{label} >= {_format_number(min_value)}"
            if has_max:
                assert isinstance(max_value, (int, float))
                return f"{label} <= {_format_number(max_value)}"
        if self.type == "COMBO" and self.choices:
            return f"{_TYPE_LABELS[self.type]} in {list(self.choices)}"
        return _TYPE_LABELS.get(self.type, self.type.title())


def _format_number(value: int | float) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(value)
    return str(value)


def _actual_values(node: dict[str, Any]) -> list[Any]:
    values = node.get("widgets_values")
    return values if isinstance(values, list) else []


def _parse_input(entry: Any) -> tuple[str, dict[str, Any], tuple[Any, ...] | None]:
    if not isinstance(entry, (list, tuple)) or not entry:
        return "", {}, None
    spec = entry[0]
    options = entry[1] if len(entry) > 1 and isinstance(entry[1], dict) else {}
    if isinstance(spec, (list, tuple)):
        return "COMBO", options, tuple(spec)
    if not isinstance(spec, str):
        return "", options, None
    if spec == "COMBO":
        choices = options.get("options") or options.get("choices") or []
        return "COMBO", options, tuple(choices) if isinstance(choices, list) else ()
    if spec == "COMFY_DYNAMICCOMBO_V3":
        return "DYNAMIC_COMBO", options, None
    if "," in spec and isinstance(options.get("widgetType"), str):
        return str(options["widgetType"]), options, None
    return spec, options, None


def _order_for(inp: dict[str, Any], order: Any, section: str) -> list[str]:
    if isinstance(order, dict) and isinstance(order.get(section), list):
        return [str(name) for name in order[section]]
    mapping = inp.get(section)
    return list(mapping.keys()) if isinstance(mapping, dict) else []


def _input_widget_slots(
    inp: dict[str, Any],
    order: Any,
    *,
    linked_names: set[str],
    actual: list[Any],
) -> list[WidgetSlot]:
    slots: list[WidgetSlot] = []
    for section in ("required", "optional"):
        mapping = inp.get(section)
        if not isinstance(mapping, dict):
            continue
        for name in _order_for(inp, order, section):
            entry = mapping.get(name)
            if entry is None:
                continue
            entry_type, options, choices = _parse_input(entry)
            if entry_type == "DYNAMIC_COMBO":
                slots.extend(_dynamic_combo_slots(name, options, section, linked_names, actual))
                continue
            if entry_type not in WIDGET_TYPES:
                continue
            is_optional = section == "optional" or (name in linked_names and name not in SEED_NAMES)
            slots.append(
                WidgetSlot(
                    name=name,
                    type=entry_type,
                    options=options,
                    choices=choices,
                    optional=is_optional,
                    input_name=name,
                )
            )
            is_seed = entry_type == "INT" and (
                name in SEED_NAMES or "control_after_generate" in options
            )
            if is_seed:
                slots.append(
                    WidgetSlot(
                        name="control_after_generate",
                        type="CONTROL",
                        options={},
                        optional=is_optional,
                        kind="control",
                        input_name=name,
                    )
                )
            if entry_type == "COMBO" and _has_upload(options):
                slots.append(
                    WidgetSlot(
                        name=f"{name}_upload",
                        type="UPLOAD",
                        options={},
                        optional=True,
                        kind="upload",
                    )
                )
    return slots


def _dynamic_combo_slots(
    name: str,
    options: dict[str, Any],
    section: str,
    linked_names: set[str],
    actual: list[Any],
) -> list[WidgetSlot]:
    raw_options = options.get("options")
    if not isinstance(raw_options, list):
        return [WidgetSlot(name, "COMBO", options, (), section == "optional", input_name=name)]
    option_entries = [item for item in raw_options if isinstance(item, dict)]
    keys = tuple(str(item["key"]) for item in option_entries if "key" in item)
    slots = [
        WidgetSlot(
            name=name,
            type="COMBO",
            options=options,
            choices=keys,
            optional=section == "optional" or name in linked_names,
            input_name=name,
        )
    ]
    chosen = next((value for value in actual if isinstance(value, str) and value in keys), None)
    selected = next((item for item in option_entries if item.get("key") == chosen), None)
    if selected is None:
        return slots
    sub_inputs = selected.get("inputs")
    if isinstance(sub_inputs, dict):
        slots.extend(
            _input_widget_slots(
                sub_inputs,
                sub_inputs.get("input_order"),
                linked_names=linked_names,
                actual=actual,
            )
        )
    return slots


def build_layout(
    node: dict[str, Any], definition: dict[str, Any] | None
) -> list[WidgetSlot] | None:
    """Compute the expected widget values slots for one saved node."""
    node_type = str(node.get("type", ""))
    if node_type == POWER_LORA:
        return None
    if node_type in PRIMITIVE_LAYOUTS:
        value_type, has_control = PRIMITIVE_LAYOUTS[node_type]
        slots = [WidgetSlot("value", value_type, {}, None, False, "widget", "value")]
        if has_control:
            slots.append(
                WidgetSlot("control_after_generate", "CONTROL", {}, None, False, "control", "value")
            )
        return slots
    if definition is None:
        return None
    inp = definition.get("input")
    if not isinstance(inp, dict):
        return []
    inputs = node.get("inputs")
    linked_names = (
        {
            str(entry.get("name"))
            for entry in inputs
            if isinstance(entry, dict) and entry.get("link") is not None
        }
        if isinstance(inputs, list)
        else set()
    )
    return _input_widget_slots(
        inp,
        definition.get("input_order"),
        linked_names=linked_names,
        actual=_actual_values(node),
    )


def _choice_equal(choice: Any, value: Any) -> bool:
    if isinstance(choice, bool) != isinstance(value, bool):
        return False
    return bool(choice == value)


def value_matches(slot: WidgetSlot, value: Any, node_type: str) -> bool:
    """Check type, bounds and combo choices for one widget value."""
    if slot.kind == "control":
        return isinstance(value, str) and value in CONTROL_VALUES
    if slot.kind == "upload":
        return isinstance(value, str)
    if slot.type == "INT":
        if not isinstance(value, int) or isinstance(value, bool):
            return False
    elif slot.type == "FLOAT":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
    elif slot.type == "BOOLEAN":
        if not isinstance(value, bool):
            return False
    elif slot.type == "STRING":
        if not isinstance(value, str):
            return False
    elif slot.type == "COMBO":
        choices = slot.choices or ()
        if _has_upload(slot.options) and value == "":
            return True
        if _skips_combo_check(slot, choices, node_type, value):
            return True
        return any(_choice_equal(choice, value) for choice in choices)
    else:
        return False
    if slot.type in ("INT", "FLOAT"):
        number = cast(int | float, value)
        min_value = slot.options.get("min")
        if (
            isinstance(min_value, (int, float))
            and not isinstance(min_value, bool)
            and number < min_value
        ):
            return False
        max_value = slot.options.get("max")
        if (
            isinstance(max_value, (int, float))
            and not isinstance(max_value, bool)
            and number > max_value
        ):
            return False
    return True


def _has_upload(options: dict[str, Any]) -> bool:
    if options.get("upload"):
        return True
    return any(key.endswith("_upload") and value is True for key, value in options.items())


def _skips_combo_check(
    slot: WidgetSlot,
    choices: tuple[Any, ...],
    node_type: str,
    value: Any,
) -> bool:
    if not choices:
        return True
    if choices == ("pixel_space",):
        return True
    return (node_type, slot.input_name or "", value) in KNOWN_SNAPSHOT_DRIFT


def _match_layout(
    layout: list[WidgetSlot],
    actual: list[Any],
    node_type: str,
) -> list[tuple[int, int]] | None:
    slot_count = len(layout)
    value_count = len(actual)

    @cache
    def solve(slot_index: int, value_index: int) -> tuple[tuple[int, int], ...] | None:
        if slot_index == slot_count:
            return () if value_index == value_count else None
        slot = layout[slot_index]
        if value_index < value_count and value_matches(slot, actual[value_index], node_type):
            rest = solve(slot_index + 1, value_index + 1)
            if rest is not None:
                return ((slot_index, value_index), *rest)
        if slot.optional:
            return solve(slot_index + 1, value_index)
        return None

    result = solve(0, 0)
    return None if result is None else list(result)


def matched_slots(
    node: dict[str, Any],
    definition: dict[str, Any] | None,
) -> list[tuple[WidgetSlot, Any]] | None:
    layout = build_layout(node, definition)
    if layout is None:
        return None
    actual = _actual_values(node)
    pairs = _match_layout(layout, actual, str(node.get("type", "")))
    if pairs is None:
        return None
    return [(layout[slot_index], actual[value_index]) for slot_index, value_index in pairs]


def check_named_values(node: dict[str, Any]) -> None:
    if "widgets_values_named" not in node:
        return
    named = node["widgets_values_named"]
    actual = _actual_values(node)
    node_id = node.get("id")
    node_type = node.get("type")
    if not isinstance(named, dict):
        raise AssertionError(f"node {node_id} {node_type}: widgets_values_named must be an object")
    if len(named) != len(actual):
        raise AssertionError(
            f"node {node_id} {node_type}: widgets_values_named has {len(named)} keys "
            f"for {len(actual)} widgets_values"
        )
    if list(named.values()) != actual:
        raise AssertionError(
            f"node {node_id} {node_type}: widgets_values_named values differ from widgets_values"
        )


def validate_power_lora(node: dict[str, Any]) -> None:
    values = node.get("widgets_values")
    node_id = node.get("id")
    if not isinstance(values, list) or len(values) < 4:
        raise AssertionError(
            f"node {node_id} {POWER_LORA}: expected at least 4 widgets_values, got {values!r}"
        )
    rows = len(values) - 4
    if not isinstance(values[0], dict) or values[0] != {}:
        raise AssertionError(
            f"node {node_id} {POWER_LORA}: index 0 must be {{}}, got {values[0]!r}"
        )
    header = {"type": "PowerLoraLoaderHeaderWidget"}
    if values[1] != header:
        raise AssertionError(
            f"node {node_id} {POWER_LORA}: index 1 must be header, got {values[1]!r}"
        )
    for offset, row in enumerate(values[2 : 2 + rows], start=1):
        if not isinstance(row, dict):
            raise AssertionError(f"node {node_id} {POWER_LORA}: lora row {offset} is not an object")
        if not isinstance(row.get("on"), bool):
            raise AssertionError(f"node {node_id} {POWER_LORA}: lora row {offset} on is not bool")
        if not isinstance(row.get("lora"), str):
            raise AssertionError(f"node {node_id} {POWER_LORA}: lora row {offset} lora is not str")
        strength = row.get("strength")
        if not isinstance(strength, (int, float)) or isinstance(strength, bool):
            raise AssertionError(
                f"node {node_id} {POWER_LORA}: lora row {offset} strength is not numeric"
            )
        strength_two = row.get("strengthTwo")
        if strength_two is not None and (
            not isinstance(strength_two, (int, float)) or isinstance(strength_two, bool)
        ):
            raise AssertionError(
                f"node {node_id} {POWER_LORA}: lora row {offset} strengthTwo is not numeric"
            )
    if values[2 + rows] != {}:
        raise AssertionError(
            f"node {node_id} {POWER_LORA}: trailing divider must be {{}}, got {values[2 + rows]!r}"
        )
    if values[3 + rows] != "":
        button = values[3 + rows]
        raise AssertionError(
            f"node {node_id} {POWER_LORA}: trailing button must be empty string, got {button!r}"
        )


def _diagnostic(
    node: dict[str, Any],
    layout: list[WidgetSlot],
    actual: list[Any],
) -> str:
    node_type = str(node.get("type", ""))
    missing_controls: list[str] = []
    first_mismatch: str | None = None
    shifted = False
    for index, slot in enumerate(layout):
        if index >= len(actual):
            if slot.optional:
                continue
            if slot.kind == "control":
                name = slot.input_name or slot.name
                missing_controls.append(f"{name} control missing at index {index}")
                shifted = True
            elif first_mismatch is None:
                if shifted:
                    first_mismatch = (
                        f"{slot.name} expected {slot.describe()}, got control slot shift"
                    )
                else:
                    first_mismatch = f"{slot.name} expected {slot.describe()}, got missing"
            continue
        value = actual[index]
        if value_matches(slot, value, node_type):
            continue
        if slot.optional:
            continue
        if slot.kind == "control":
            name = slot.input_name or slot.name
            missing_controls.append(f"{name} control missing at index {index}")
            shifted = True
            continue
        if first_mismatch is None:
            if shifted:
                first_mismatch = f"{slot.name} expected {slot.describe()}, got control slot shift"
            else:
                first_mismatch = f"{slot.name} expected {slot.describe()}, got {value!r}"
    parts = []
    if missing_controls:
        parts.append("; ".join(missing_controls))
    if first_mismatch is not None:
        parts.append(f"first mismatched input {first_mismatch}")
    if len(actual) > len(layout):
        parts.append(f"unexpected extra values at index {len(layout)}")
    if not parts:
        parts.append(f"expected {len(layout)} values, got {len(actual)}")
    return f"node {node.get('id')} {node_type}: " + "; ".join(parts)


def validate_node_widgets(
    node: dict[str, Any],
    definition: dict[str, Any] | None,
) -> None:
    """Validate one saved node's widgets_values against its object_info definition."""
    node_type = str(node.get("type", ""))
    if node_type == POWER_LORA:
        validate_power_lora(node)
        check_named_values(node)
        return
    layout = build_layout(node, definition)
    if layout is None:
        raise AssertionError(
            f"node {node.get('id')} {node_type}: no object_info definition for layout check"
        )
    actual = _actual_values(node)
    pairs = _match_layout(layout, actual, node_type)
    if pairs is None:
        raise AssertionError(_diagnostic(node, layout, actual))
    check_named_values(node)
    if "widgets_values_named" in node and isinstance(node["widgets_values_named"], dict):
        named = cast(dict[str, Any], node["widgets_values_named"])
        expected_names = [layout[slot_index].name for slot_index, _ in pairs]
        if list(named.keys()) != expected_names:
            raise AssertionError(
                f"node {node.get('id')} {node_type}: widgets_values_named keys "
                f"{list(named.keys())} do not match layout names {expected_names}"
            )


def check_unavailable_node(node: dict[str, Any]) -> None:
    """Apply universal widget rules to a node without a stored object_info definition."""
    check_named_values(node)
    node_id = node.get("id")
    node_type = node.get("type")
    inputs = node.get("inputs")
    widget_entries = (
        [entry for entry in inputs if isinstance(entry, dict) and "widget" in entry]
        if isinstance(inputs, list)
        else []
    )
    actual = _actual_values(node)
    allowed_control_indices: set[int] = set()
    for widget_index, entry in enumerate(widget_entries):
        name = str(entry.get("name", ""))
        if name not in SEED_NAMES:
            continue
        control_index = widget_index + 1
        allowed_control_indices.add(control_index)
        if not (
            control_index < len(actual)
            and isinstance(actual[control_index], str)
            and actual[control_index] in CONTROL_VALUES
        ):
            raise AssertionError(
                f"node {node_id} {node_type}: {name} control missing at index {control_index}"
            )
    for index, value in enumerate(actual):
        if (
            isinstance(value, str)
            and value in CONTROL_VALUES
            and index not in allowed_control_indices
        ):
            raise AssertionError(
                f"node {node_id} {node_type}: unknown control slot shift at index {index}"
            )


def api_prompt_for_workflow(
    graph: dict[str, Any],
    object_info: dict[str, Any],
) -> dict[str, Any]:
    """Turn a saved UI graph into the API prompt graphToPrompt would post."""
    links = {
        link[0]: (str(link[1]), int(link[2]))
        for link in graph.get("links", [])
        if isinstance(link, list) and len(link) >= 5
    }
    prompt: dict[str, Any] = {}
    for node in graph.get("nodes", []):
        node_type = str(node["type"])
        definition = object_info.get(node_type)
        pairs = matched_slots(node, definition) if isinstance(definition, dict) else None
        if pairs is None:
            raise AssertionError(
                f"node {node.get('id')} {node_type}: no matching object_info widget layout"
            )
        inputs: dict[str, Any] = {}
        for slot, value in pairs:
            if slot.kind in ("control", "upload"):
                continue
            if slot.input_name is not None:
                inputs[slot.input_name] = value
        for entry in node.get("inputs", []):
            if not isinstance(entry, dict):
                continue
            link_id = entry.get("link")
            if link_id is None:
                continue
            target = links.get(link_id)
            name = entry.get("name")
            if target is not None and isinstance(name, str):
                inputs[name] = [target[0], target[1]]
        prompt[str(node["id"])] = {"class_type": node_type, "inputs": inputs}
    return prompt
