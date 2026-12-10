"""UPAI Tool Option node: one client-settable value for a tool model."""

from typing import Any

from comfy_api.latest import io  # pyright: ignore[reportMissingImports]

from ..constants import NODE_UPAI_TOOL_OPTION
from .io_types import CATEGORY
from .tool_option_ops import KINDS, NUMBER, parse_choices, resolve_option, validate_option


class UPaiToolOption(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id=NODE_UPAI_TOOL_OPTION,
            display_name="UPAI Tool Option",
            category=CATEGORY,
            version="1.0.0",
            inputs=[
                io.String.Input(
                    "name",
                    default="",
                    optional=True,
                    tooltip="[a-z_.]{1,32}, unique per graph",
                ),
                io.Combo.Input("kind", options=list(KINDS), default=NUMBER, optional=True),
                io.Float.Input("min", default=0.0, optional=True),
                io.Float.Input("max", default=100.0, optional=True),
                io.Float.Input("step", default=1.0, optional=True),
                io.String.Input(
                    "choices",
                    default="",
                    optional=True,
                    tooltip="Comma list, at most 8, each [a-z0-9_]{1,16}",
                ),
                io.String.Input("default", default="", optional=True),
                io.String.Input(
                    "label", default="", optional=True, tooltip="At most 24 characters"
                ),
                io.String.Input(
                    "value",
                    default="",
                    optional=True,
                    tooltip="Set by the job route, never typed",
                ),
            ],
            outputs=[
                io.Float.Output("number"),
                io.Int.Output("integer"),
                io.String.Output("text"),
            ],
        )

    @classmethod
    def validate_inputs(
        cls,
        name: str = "",
        kind: str = NUMBER,
        min: float = 0.0,
        max: float = 100.0,
        step: float = 1.0,
        choices: str = "",
        label: str = "",
        **kwargs: Any,
    ) -> bool:
        validate_option(
            name=name.strip(),
            kind=kind,
            minimum=min,
            maximum=max,
            step=step,
            choices=parse_choices(choices),
            label=label,
        )
        return True

    @classmethod
    def execute(
        cls,
        name: str = "",
        kind: str = NUMBER,
        min: float = 0.0,
        max: float = 100.0,
        step: float = 1.0,
        choices: str = "",
        default: str = "",
        label: str = "",
        value: str = "",
    ) -> io.NodeOutput:
        number, integer, text = resolve_option(kind, value, default, min, parse_choices(choices))
        return io.NodeOutput(number, integer, text)
