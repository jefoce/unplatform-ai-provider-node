"""Checks for the save route helpers in the editor bundle."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
NODE = shutil.which("node")

_PATHS_SCRIPT = r"""
import assert from "node:assert/strict";
import { exportedPathFor, savedWorkflowPath } from "__MODULE__";

const cases = [
  ["/userdata/workflows/x.json", "workflows/x.json"],
  ["/userdata/workflows/x.json?overwrite=true&full_info=true", "workflows/x.json"],
  ["/userdata/workflows/x.json#frag", "workflows/x.json"],
  ["/api/userdata/workflows/x.json", "workflows/x.json"],
  ["userdata/workflows/x.json", "workflows/x.json"],
  ["/userdata/workflows%2Fx.json", "workflows/x.json"],
  ["/userdata/workflows%252Fx.json", "workflows/x.json"],
  ["/userdata/workflows/group/x.json", "workflows/group/x.json"],
  ["/userdata\\workflows\\x.json", "workflows/x.json"],
  ["/userdata/x.json", null],
  ["/userdata/workflows/a.json/move/b.json", null],
  ["/userdata/workflows/a.json/move/workflows/b.json", null],
  ["/userdata/upai%2Fconfig.json", null],
];

for (const [input, expected] of cases) {
  assert.equal(savedWorkflowPath(input), expected, input);
}

assert.equal(exportedPathFor("workflows/group/x.json"), "workflows/group/x.json");
assert.equal(exportedPathFor("/userdata/workflows/x.json"), "workflows/x.json");
assert.equal(exportedPathFor("/userdata/workflows/a.json/move/workflows/b.json"), null);
assert.equal(exportedPathFor("/userdata/upai/config.json"), null);
"""

_VERSION_SCRIPT = r"""
import assert from "node:assert/strict";
import { versionMismatch } from "__MODULE__";

assert.equal(versionMismatch("0.1.9", "0.2.0"), true);
assert.equal(versionMismatch("0.2.0", "0.2.0"), false);
assert.equal(versionMismatch(undefined, "0.2.0"), false);
"""


def _run_script(module: Path, script: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    body = script.replace("__MODULE__", module.resolve().as_uri())
    path = tmp_path / "case.mjs"
    path.write_text(body, encoding="utf-8")

    return subprocess.run(  # noqa: S603
        [NODE or "node", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS save route case skipped")
def test_save_routes_in_node(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-paths.js", _PATHS_SCRIPT, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS version case skipped")
def test_version_mismatch_in_node(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-version.js", _VERSION_SCRIPT, tmp_path)

    assert result.returncode == 0, result.stderr


def test_toast_falls_back_to_console_warn() -> None:
    source = (WEB / "upai.js").read_text(encoding="utf-8")
    start = source.index("function showToast")
    end = source.index("\nfunction ", start + 1)

    assert "console.warn" in source[start:end]
