"""Parsing and validation helpers for the UPAI Tool Option node."""

import math

from ..protocol.constants import (
    TOOL_OPTION_CHOICE_PATTERN,
    TOOL_OPTION_CHOICES_MAX,
    TOOL_OPTION_LABEL_MAX_CHARS,
    TOOL_OPTION_NAME_PATTERN,
)

NUMBER = "number"
CHOICE = "choice"
KINDS = (NUMBER, CHOICE)


def parse_choices(raw: str) -> tuple[str, ...]:
    """Split a comma list into choice tokens."""
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def validate_option(
    *,
    name: str,
    kind: str,
    minimum: float,
    maximum: float,
    step: float,
    choices: tuple[str, ...],
    label: str,
) -> None:
    """Raise ValueError for the first broken tool option rule."""
    if kind not in KINDS:
        raise ValueError("kind must be number or choice")
    if TOOL_OPTION_NAME_PATTERN.fullmatch(name) is None:
        raise ValueError("name must match [a-z_.]{1,32}")
    if len(label) > TOOL_OPTION_LABEL_MAX_CHARS:
        raise ValueError(f"label must be at most {TOOL_OPTION_LABEL_MAX_CHARS} characters")
    if kind == NUMBER:
        if minimum >= maximum:
            raise ValueError("min must be below max")
        if step <= 0:
            raise ValueError("step must be above 0")
        return
    if len(choices) > TOOL_OPTION_CHOICES_MAX:
        raise ValueError(f"choices must be at most {TOOL_OPTION_CHOICES_MAX} items")
    if not choices:
        raise ValueError("choice kind needs at least one choice")
    for choice in choices:
        if TOOL_OPTION_CHOICE_PATTERN.fullmatch(choice) is None:
            raise ValueError(f"choice {choice!r} must match [a-z0-9_]{{1,16}}")


def resolve_option(
    kind: str,
    value: str,
    default: str,
    minimum: float,
    choices: tuple[str, ...],
) -> tuple[float, int, str]:
    """Return the number, integer and text outputs for one option."""
    chosen = value.strip() or default.strip()
    if kind == CHOICE:
        text = chosen if chosen in choices else (choices[0] if choices else "")
        return 0.0, 0, text

    number = _number(chosen, minimum)
    return number, int(number), number_text(number)


def number_text(number: float) -> str:
    """Format a number without a trailing zero fraction."""
    if number.is_integer():
        return str(int(number))
    return repr(number)


def _number(text: str, fallback: float) -> float:
    try:
        number = float(text)
    except ValueError:
        return fallback
    return number if math.isfinite(number) else fallback
