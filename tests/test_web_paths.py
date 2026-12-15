"""Checks for the save route helpers in the editor bundle."""

from __future__ import annotations

import re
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
import { versionBelow, versionMismatch } from "__MODULE__";

assert.equal(versionMismatch("0.1.9", "0.2.0"), true);
assert.equal(versionMismatch("0.2.0", "0.2.0"), false);
assert.equal(versionMismatch(undefined, "0.2.0"), false);

assert.equal(versionBelow("0.39.2", "0.43.0"), true);
assert.equal(versionBelow("0.43.0", "0.43.0"), false);
assert.equal(versionBelow("0.44.1", "0.43.0"), false);
assert.equal(versionBelow("mock", "0.43.0"), false);
assert.equal(versionBelow(undefined, "0.43.0"), false);
"""

_LOAD_SCRIPT = r"""
import assert from "node:assert/strict";
import { DOUBLE_LOAD_MESSAGE, beginLoad, finishLoad } from "__MODULE__";

const scope = {};
const reports = [];
assert.equal(beginLoad(scope, (message) => reports.push(message)), true);
finishLoad(scope);
assert.equal(scope.__upaiLoaded, true);
assert.equal(beginLoad(scope, (message) => reports.push(message)), false);
assert.deepEqual(reports, [DOUBLE_LOAD_MESSAGE]);
assert.equal(
  DOUBLE_LOAD_MESSAGE,
  "Unplatform AI Provider loaded twice, remove the duplicate custom_nodes folder",
);

const failed = {};
try {
  assert.equal(beginLoad(failed, () => {}), true);
  throw new Error("setup failed");
} catch {
  finishLoad(failed);
}
assert.equal(failed.__upaiLoaded, true);
"""


_ORDER_SCRIPT = r"""
import assert from "node:assert/strict";
import { remapWidgets } from "__MODULE__";

const maskCurrent = [
  1,
  1,
  true,
  false,
  0,
  0,
  "",
  "single",
  1024,
  1.0,
  "default",
  "",
  true,
  true,
  true,
  true,
  true,
  true,
  true,
];

assert.deepEqual(
  remapWidgets("UPAIMask", ["single", 1, 1, true, false, 0, 0, "", 1024, 1.0, "default", ""]),
  maskCurrent,
);
assert.deepEqual(remapWidgets("UPAIMask", [1, 1, true, false, 0, 0, ""]), maskCurrent);
assert.equal(remapWidgets("UPAIMask", maskCurrent), maskCurrent);

const modelCurrent = [
  "qwen-2-1",
  "Qwen 2.1",
  "Text to image",
  "image",
  true,
  0.0,
  "generate",
  "",
  "<image{n}>",
  "",
  "",
];
const modelLegacy = [
  "qwen-2-1",
  "Qwen 2.1",
  "Text to image",
  "image",
  "generate",
  true,
  0.0,
  "",
  "<image{n}>",
  "",
  "",
];
assert.deepEqual(remapWidgets("UPAIModel", modelLegacy), modelCurrent);
assert.equal(remapWidgets("UPAIModel", modelCurrent), modelCurrent);
assert.deepEqual(
  remapWidgets("UPAIModel", [
    "qwen-2-1",
    "Qwen 2.1",
    "Text to image",
    "image",
    true,
    0.0,
    "",
    "<image{n}>",
    "",
    "",
  ]),
  modelCurrent,
);

const outputCurrent = ["png", 18, true, "", false, 24.0];
assert.deepEqual(remapWidgets("UPAIOutput", [false, "png", 18, true, "", 24.0]), outputCurrent);
assert.deepEqual(remapWidgets("UPAIOutput", ["png", 18, true, ""]), outputCurrent);
assert.equal(remapWidgets("UPAIOutput", outputCurrent), outputCurrent);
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


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS load guard case skipped")
def test_double_load_guard_in_node(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-load.js", _LOAD_SCRIPT, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS widget order case skipped")
def test_legacy_widget_order_remaps_in_node(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-order.js", _ORDER_SCRIPT, tmp_path)

    assert result.returncode == 0, result.stderr


def test_toast_falls_back_to_console_warn() -> None:
    source = (WEB / "upai.js").read_text(encoding="utf-8")
    start = source.index("function showToast")
    end = source.index("\nfunction ", start + 1)

    assert "console.warn" in source[start:end]


_STALE_ALL_READY = r"""
import assert from "node:assert/strict";
import { staleCount } from "__MODULE__";

assert.equal(
  staleCount([
    { data: [{ status: "ready" }, { status: "ready" }] },
    { data: [{ status: "ready" }] },
  ]),
  0,
);
"""

_STALE_ONE_STALE = r"""
import assert from "node:assert/strict";
import { staleCount } from "__MODULE__";

assert.equal(
  staleCount([
    { data: [{ status: "ready" }, { status: "stale" }] },
    { data: [{ status: "ready" }] },
  ]),
  1,
);
"""

_STALE_UNKNOWN = r"""
import assert from "node:assert/strict";
import { staleCount } from "__MODULE__";

assert.equal(staleCount([{ data: [{ id: "a" }, { status: "invalid" }] }]), 2);
"""

_STALE_MESSAGE = r"""
import assert from "node:assert/strict";
import { staleMessage } from "__MODULE__";

assert.equal(staleMessage(1), "1 Unplatform model is out of date");
assert.equal(staleMessage(3), "3 Unplatform models are out of date");
"""


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS stale count skipped")
def test_stale_count_all_ready(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-stale.js", _STALE_ALL_READY, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS stale count skipped")
def test_stale_count_one_stale(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-stale.js", _STALE_ONE_STALE, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS stale count skipped")
def test_stale_count_unknown_status_is_stale(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-stale.js", _STALE_UNKNOWN, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS stale message skipped")
def test_stale_message_singular(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-stale.js", _STALE_MESSAGE, tmp_path)

    assert result.returncode == 0, result.stderr


_WORKFLOW_PATHS = r"""
import assert from "node:assert/strict";
import { workflowPaths } from "__MODULE__";

assert.deepEqual(
  workflowPaths([
    { path: "b.json" },
    { path: "img.png" },
    { path: "sub/a.json" },
    { path: "workflows/c.json" },
    { path: "noext" },
    {},
    null,
  ]),
  ["b.json", "c.json", "sub/a.json"],
);
"""

_EXPORT_SUMMARY = r"""
import assert from "node:assert/strict";
import { exportSummary } from "__MODULE__";

assert.equal(
  exportSummary({ exported: 3, invalid: 1, failed: 2 }),
  "Exported 3, invalid 1, failed 2",
);
"""

_EXPORT_REQUEST = r"""
import assert from "node:assert/strict";
import { exportRequest } from "__MODULE__";

const body = exportRequest(
  "workflows/group/x.json",
  { "1": { class_type: "KSampler" } },
  1700000000123,
);

assert.deepEqual(Object.keys(body).sort(), ["prompt", "saved_at", "source"]);
assert.deepEqual(body, {
  source: "workflows/group/x.json",
  prompt: { "1": { class_type: "KSampler" } },
  saved_at: 1700000000,
});
assert.equal(Number.isInteger(body.saved_at), true);
"""


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS workflow list skipped")
def test_workflow_paths_filter_and_sort(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-reexport.js", _WORKFLOW_PATHS, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS export summary skipped")
def test_export_summary_counts(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-reexport.js", _EXPORT_SUMMARY, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS export request skipped")
def test_export_request_body(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-reexport.js", _EXPORT_REQUEST, tmp_path)

    assert result.returncode == 0, result.stderr


_SETTINGS_PATCH_SCRIPT = r"""
import assert from "node:assert/strict";
import {
  allowLanPatch,
  allowRemotePatch,
  hostsPatch,
  tokenPatch,
  tokenStatus,
} from "__MODULE__";

assert.deepEqual(tokenPatch(""), {});
assert.deepEqual(tokenPatch("   "), {});
assert.deepEqual(tokenPatch(" abc "), { token: "abc" });

assert.deepEqual(hostsPatch("A.local, .b.local,,c "), {
  allowed_hosts: ["a.local", ".b.local", "c"],
});
assert.deepEqual(hostsPatch(""), { allowed_hosts: [] });

assert.deepEqual(allowLanPatch(true), { allow_lan: true });
assert.deepEqual(allowLanPatch(false), { allow_lan: false });
assert.deepEqual(allowLanPatch("yes"), { allow_lan: false });

assert.deepEqual(allowRemotePatch(true), { allow_remote: true });
assert.deepEqual(allowRemotePatch(false), { allow_remote: false });
assert.deepEqual(allowRemotePatch(1), { allow_remote: false });

assert.equal(tokenStatus(true), "Token set");
assert.equal(tokenStatus(false), "No token");
"""


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS settings patch skipped")
def test_settings_patch_helpers_in_node(tmp_path: Path) -> None:
    result = _run_script(WEB / "upai-settings.js", _SETTINGS_PATCH_SCRIPT, tmp_path)

    assert result.returncode == 0, result.stderr


def test_settings_panel_never_shows_or_clears_token_from_text_input() -> None:
    source = (WEB / "upai.js").read_text(encoding="utf-8")
    token_start = source.index("id: SETTING_TOKEN")
    token_end = source.index("id: SETTING_ALLOW_LAN")
    token_section = source[token_start:token_end]

    assert "defaultValue: null" in token_section
    assert 'type: "text"' not in token_section
    assert "onChange" not in token_section
    assert not re.search(r"defaultValue\s*:[^\n]*token", source, re.IGNORECASE)
    assert not re.search(r"persistOnChange\([^)]*token", source)
    assert not re.search(r"setting\.set\([^)]*token", source)
