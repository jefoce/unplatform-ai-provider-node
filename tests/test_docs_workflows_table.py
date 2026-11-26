"""Check the compact workflow tables match the workflows folder and their links resolve."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / "workflows"
README = ROOT / "README.md"
WORKFLOWS_README = WORKFLOWS / "README.md"
TABLE = re.compile(r"<table>.*?</table>", re.S)
LINK = re.compile(r'(?:href|src)="([^"]+)"')


def _links(readme: Path) -> list[str]:
    """Every href and src inside the HTML tables of one readme."""
    text = readme.read_text(encoding="utf-8")
    return [target for table in TABLE.findall(text) for target in LINK.findall(table)]


def test_every_workflow_json_listed_once() -> None:
    text = WORKFLOWS_README.read_text(encoding="utf-8")
    for workflow in sorted(WORKFLOWS.glob("*-upai.json")):
        assert text.count(workflow.name) == 1, workflow.name


def test_table_links_resolve() -> None:
    for readme in (WORKFLOWS_README, README):
        for target in _links(readme):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            relative = target.split("#", 1)[0]
            if not relative:
                continue
            resolved = readme.parent / relative
            assert resolved.is_file(), f"{readme.name}: {target}"
