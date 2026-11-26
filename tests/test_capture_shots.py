"""Unit checks over the workflow capture helpers, no browser."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _load_script() -> Any:
    """Load scripts/capture_shots.py without starting Playwright."""
    spec = importlib.util.spec_from_file_location(
        "capture_shots", ROOT / "scripts" / "capture_shots.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["capture_shots"] = module
    spec.loader.exec_module(module)
    return module


def test_discover_slugs_reads_workflow_stems(tmp_path: Path) -> None:
    (tmp_path / "alpha-upai.json").write_text("{}", encoding="utf-8")
    (tmp_path / "beta-upai.json").write_text("{}", encoding="utf-8")
    (tmp_path / "alpha-readme.md").write_text("", encoding="utf-8")

    assert _load_script().discover_slugs(tmp_path) == ("alpha", "beta")


def test_group_shot_name_uses_double_dash() -> None:
    script = _load_script()

    assert script.group_shot_name("qwen-2-1", "Object Remover") == "qwen-2-1--object-remover.png"
    assert script.group_shot_name("qwen-2-1", "SHARED") == "qwen-2-1--shared.png"


def test_check_node_types_maps_packs_and_signals_failure() -> None:
    script = _load_script()
    graph = {
        "nodes": [
            {"type": "KSampler"},
            {"type": "Power Lora Loader (rgthree)"},
            {"type": "LTXVTiledFusionSampler"},
            {"type": "MiniMaxH3CropTo32"},
            {"type": "MysteryNode"},
        ]
    }

    missing, exit_code = script.check_node_types(graph, {"KSampler": {}})

    assert ("Power Lora Loader (rgthree)", "rgthree-comfy") in missing
    assert ("LTXVTiledFusionSampler", "ComfyUI-LTXVideo") in missing
    assert ("MiniMaxH3CropTo32", "ComfyUI-H3-Motion-Context-MultiRef") in missing
    assert ("MysteryNode", "pack unknown") in missing
    assert all(node_type != "KSampler" for node_type, _ in missing)
    assert exit_code != 0


def test_check_node_types_passes_when_all_present() -> None:
    script = _load_script()

    missing, exit_code = script.check_node_types(
        {"nodes": [{"type": "UPAIModel"}]}, {"UPAIModel": {}}
    )

    assert missing == []
    assert exit_code == 0
