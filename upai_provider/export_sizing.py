"""Compute model sizes from resolutions, aspect ratios and overrides."""

from collections.abc import Mapping

from .sizing import parse_override_line, parse_ratio, parse_size_overrides, resolve_size


def _size_for(
    resolution: str,
    aspect_ratio: str,
    align: int,
    overrides: dict[tuple[str, str], tuple[int, int]],
) -> str | None:
    try:
        width, height = resolve_size(resolution, aspect_ratio, align=align, overrides=overrides)
    except ValueError:
        return None

    return f"{width}x{height}"


def override_resolutions(text: str) -> frozenset[str]:
    """Resolution labels present in parsed size overrides."""
    return frozenset(resolution for resolution, _ in parse_size_overrides(text))


def override_warnings(
    text: str,
    resolutions: tuple[str, ...],
    aspect_ratios: tuple[str, ...],
    align: int,
) -> tuple[str, ...]:
    """One warning per size override line that is skipped or ignored."""
    known_resolutions = set(resolutions)
    known_aspects = set(aspect_ratios)
    seen: set[tuple[str, str]] = set()
    warnings: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        parsed = parse_override_line(line)
        if parsed is None:
            warnings.append(f"size_overrides line {number}: {line.strip()} is malformed")
            continue

        key = f"{parsed.resolution} x {parsed.aspect}"
        missing_resolution = parsed.resolution not in known_resolutions
        missing_aspect = parsed.aspect not in known_aspects
        if missing_resolution and missing_aspect:
            warnings.append(
                f"size_overrides line {number}: {key} is not a known resolution and aspect"
            )
            continue
        if missing_resolution:
            warnings.append(f"size_overrides line {number}: {key} is not a known resolution")
            continue
        if missing_aspect:
            warnings.append(f"size_overrides line {number}: {key} is not a known aspect")
            continue
        if parsed.width % align or parsed.height % align:
            warnings.append(
                f"size_overrides line {number}: {key} = {parsed.width}x{parsed.height} "
                f"is not a multiple of {align}"
            )
            continue

        pair = (parsed.resolution, parsed.aspect)
        if pair in seen:
            warnings.append(f"size_overrides line {number}: {key} repeats an earlier size")
            continue
        seen.add(pair)

    return tuple(warnings)


def aspect_warnings(aspect_ratios: tuple[str, ...], overrides: str) -> tuple[str, ...]:
    """Warn about aspect labels that are neither a ratio nor override-backed."""
    backed = {aspect for _, aspect in parse_size_overrides(overrides)}
    warnings: list[str] = []
    for aspect in aspect_ratios:
        if aspect in backed:
            continue
        try:
            parse_ratio(aspect)
        except ValueError:
            warnings.append(f"aspect_ratios entry {aspect} is not a width:height ratio")
    return tuple(warnings)


def build_sizes(
    resolutions: tuple[str, ...],
    aspect_ratios: tuple[str, ...],
    align: int,
    text: str,
) -> Mapping[str, Mapping[str, str]]:
    """Build the resolution to aspect ratio size table."""
    overrides = parse_size_overrides(text)
    table: dict[str, dict[str, str]] = {}
    for resolution in resolutions:
        row: dict[str, str] = {}
        for aspect in aspect_ratios:
            size = _size_for(resolution, aspect, align, overrides)
            if size is not None:
                row[aspect] = size

        table[resolution] = row

    return table
