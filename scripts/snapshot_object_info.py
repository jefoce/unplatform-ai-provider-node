"""Dev-only snapshot of ComfyUI /object_info filtered to workflow node types."""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"
DEFAULT_PACKS = ROOT / "tests" / "fixtures" / "object_info" / "packs.json"


def fetch_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def workflow_node_types(workflow_dir: Path = WORKFLOW_DIR) -> set[str]:
    node_types: set[str] = set()
    for path in sorted(workflow_dir.glob("*-upai.json")):
        graph = json.loads(path.read_text(encoding="utf-8"))
        for node in graph.get("nodes", []):
            node_types.add(str(node["type"]))
    return node_types


def _server_version(stats: Any) -> str:
    if isinstance(stats, dict):
        system = stats.get("system")
        if isinstance(system, dict):
            for key in ("comfyui_version", "version"):
                value = system.get(key)
                if isinstance(value, str) and value:
                    return value
    return "unknown"


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-") or "pack"


def snapshot_object_info(
    url: str,
    out_dir: Path,
    packs: dict[str, str],
    *,
    commit: str | None = None,
    fetch: Callable[[str], Any] = fetch_json,
    today: str | None = None,
    workflow_dir: Path = WORKFLOW_DIR,
) -> list[Path]:
    """Write one object_info snapshot JSON per pack prefix mapping."""
    base_url = url.rstrip("/")
    object_info = fetch(f"{base_url}/object_info")
    stats = fetch(f"{base_url}/system_stats")
    if not isinstance(object_info, dict):
        raise ValueError("object_info response must be an object")
    version = _server_version(stats)
    used_types = workflow_node_types(workflow_dir)
    grouped: dict[str, dict[str, Any]] = {}
    for node_type in sorted(used_types):
        info = object_info.get(node_type)
        if info is None:
            continue
        pack = packs.get(node_type)
        if pack is None:
            raise ValueError(f"missing pack mapping for node type {node_type}")
        grouped.setdefault(pack, {})[node_type] = info
    snapshot_date = today or date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    for pack, entries in sorted(grouped.items()):
        provenance = (
            f"{pack} object_info from {base_url}/object_info, ComfyUI {version}, "
            f"snapshot {snapshot_date}"
        )
        if commit:
            provenance += f", commit {commit}"
        payload = {"_provenance": provenance, **entries}
        path = out_dir / f"{_safe_name(pack)}-{_safe_name(version)}.json"
        path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        files.append(path)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", required=True, help="ComfyUI server URL, e.g. http://127.0.0.1:8189"
    )
    parser.add_argument("--out", required=True, type=Path, help="output fixture directory")
    parser.add_argument(
        "--packs", type=Path, default=DEFAULT_PACKS, help="type-to-pack JSON mapping"
    )
    parser.add_argument("--commit", help="optional commit recorded in _provenance")
    args = parser.parse_args(argv)
    raw_packs = json.loads(args.packs.read_text(encoding="utf-8"))
    if not isinstance(raw_packs, dict):
        raise ValueError("packs file must be a JSON object mapping node type to pack")
    packs = {str(key): str(value) for key, value in raw_packs.items()}
    snapshot_object_info(args.url, args.out, packs, commit=args.commit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
