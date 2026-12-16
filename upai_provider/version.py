"""Pack version and the ComfyUI floor check."""

from .constants import COMFYUI_MIN_VERSION

__version__ = "0.2.0"


def _parts(value: str) -> tuple[int, int, int] | None:
    head = value.split("-", 1)[0]
    numbers: list[int] = []
    for part in head.split(".")[:3]:
        if not part.isdigit():
            return None
        numbers.append(int(part))

    while len(numbers) < 3:
        numbers.append(0)

    return (numbers[0], numbers[1], numbers[2])


_FLOOR = _parts(COMFYUI_MIN_VERSION)


def comfyui_warning(server_version: str) -> str | None:
    """Return the boot warning for a ComfyUI version below the floor."""
    current = _parts(server_version)
    if current is None or _FLOOR is None or current >= _FLOOR:
        return None

    return f"running ComfyUI {server_version}, supported {COMFYUI_MIN_VERSION} or newer"
