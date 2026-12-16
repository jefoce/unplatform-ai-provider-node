"""Check that the generated header SVGs center the cap height on the icon."""

import importlib.util
import re
import sys
from pathlib import Path
from typing import Any

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
HEADERS = (
    ROOT / "docs" / "images" / "header-light.svg",
    ROOT / "docs" / "images" / "header-dark.svg",
)
FONT = ROOT / "docs" / "images" / "fonts" / "InterVariable.ttf"
TOLERANCE_PX = 0.05
TEXT_TRANSFORM = re.compile(
    r'transform="translate\(([-\d.]+) ([-\d.]+)\) scale\(([-\d.]+) -[-\d.]+\)"'
)


def _load_script() -> Any:
    """Load scripts/make_hero.py to read its header constants."""
    spec = importlib.util.spec_from_file_location("make_hero", ROOT / "scripts" / "make_hero.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["make_hero"] = module
    spec.loader.exec_module(module)
    return module


def _font_metrics() -> tuple[int, int]:
    """Return unitsPerEm and sCapHeight from the shipped Inter font."""
    font = TTFont(str(FONT))
    units = int(font["head"].unitsPerEm)  # type: ignore[attr-defined]
    cap_units = int(font["OS/2"].sCapHeight)  # type: ignore[attr-defined]
    return units, cap_units


def test_header_baseline_centers_cap_height() -> None:
    script = _load_script()
    units, cap_units = _font_metrics()
    for path in HEADERS:
        svg = path.read_text(encoding="utf-8")
        transform = TEXT_TRANSFORM.search(svg)
        assert transform is not None, path.name
        # First wordmark path: translate x and baseline y, scale is size per font unit.
        baseline_y = float(transform.group(2))
        font_size = float(transform.group(3)) * units
        assert font_size == script.HEADER_SIZE
        expected = script.HEADER_CENTER_Y + cap_units / units * font_size / 2
        delta = abs(baseline_y - expected)
        assert delta <= TOLERANCE_PX, f"{path.name}: baseline {baseline_y} != {expected}"
