"""Checks for the model on/off toggle in the editor."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
GRAPH_DIR = Path(__file__).resolve().parent / "graphs"
NODE = shutil.which("node")

_SCRIPT = """
import assert from "node:assert/strict";
import * as toggle from "__MODULE__";

function node(id, type, pos, size, value) {
  const widgets = [{ name: "id", value: "m" + id }];
  if (type === "UPAIModel") widgets.push({ name: "enabled", value });
  return {
    id,
    type,
    title: "m" + id,
    mode: 0,
    pos,
    size,
    widgets,
    inputs: [],
    outputs: [],
  };
}

function build(withGroups, sharedInGroup) {
  const shared = node(100, "UPAISettings", sharedInGroup ? [15, 15] : [500, 15], [20, 20]);
  const modelA = node(1, "UPAIModel", [15, 45], [20, 20], true);
  const loaderA = node(2, "UPAILoader", [15, 80], [20, 20]);
  const outA = node(3, "UPAIOutput", [15, 115], [20, 20]);
  const modelB = node(4, "UPAIModel", [315, 45], [20, 20], true);
  const loaderB = node(5, "UPAILoader", [315, 80], [20, 20]);
  const outB = node(6, "UPAIOutput", [315, 115], [20, 20]);
  const links = [
    [1, 100, 0, 3, 0, "SETTINGS"],
    [2, 2, 0, 3, 1, "IMAGE"],
    [3, 1, 0, 3, 2, "MODEL"],
    [4, 100, 0, 6, 0, "SETTINGS"],
    [5, 5, 0, 6, 1, "IMAGE"],
    [6, 4, 0, 6, 2, "MODEL"],
  ];
  const groups = withGroups
    ? [
        { title: "m1", bounding: [0, 0, 120, 150] },
        { title: "m4", bounding: [300, 0, 120, 150] },
      ]
    : [];
  return {
    nodes: [shared, modelA, loaderA, outA, modelB, loaderB, outB],
    links,
    groups,
    shared,
    modelA,
    loaderA,
    outA,
    modelB,
    loaderB,
    outB,
  };
}

function ids(nodes) {
  return nodes.map((entry) => entry.id).sort((a, b) => a - b);
}

const noGroup = build(false, false);
assert.deepEqual(ids(toggle.bypassTargets(noGroup, noGroup.modelA)), [2]);
assert.equal(ids([...toggle.modelAncestors(noGroup, noGroup.modelA)]).includes(1), false);

const grouped = build(true, false);
assert.deepEqual(ids(toggle.bypassTargets(grouped, grouped.modelA)), [1, 2, 3]);

const overlapped = build(true, true);
const overlappedIds = ids(toggle.bypassTargets(overlapped, overlapped.modelA));
assert.deepEqual(overlappedIds, [1, 2, 3]);
assert.equal(overlappedIds.includes(100), false);

const foreign = {
  id: 200,
  type: "PreviewImage",
  mode: 4,
  pos: [900, 900],
  size: [10, 10],
  widgets: [],
};
grouped.nodes.push(foreign);
const changed = toggle.toggleModel(grouped, grouped.modelA, false);
assert.deepEqual(ids(changed), [1, 2, 3]);
for (const entry of changed) assert.equal(entry.mode, 4);
assert.equal(grouped.shared.mode, 0);
assert.equal(grouped.modelB.mode, 0);
assert.equal(grouped.loaderB.mode, 0);
assert.equal(grouped.outB.mode, 0);
assert.equal(foreign.mode, 4);

toggle.toggleModel(grouped, grouped.modelA, true);
for (const entry of changed) assert.equal(entry.mode, 0);
assert.equal(foreign.mode, 4);
assert.equal(grouped.shared.mode, 0);

// A SHARED group holds a loader used by enabled modelB and a loader nobody uses.
function buildShared() {
  const modelA = node(1, "UPAIModel", [15, 45], [20, 20], false);
  const loaderA = node(2, "UPAILoader", [15, 80], [20, 20]);
  const outA = node(3, "UPAIOutput", [15, 115], [20, 20]);
  const modelB = node(4, "UPAIModel", [315, 45], [20, 20], true);
  const loaderB = node(5, "UPAILoader", [315, 80], [20, 20]);
  const outB = node(6, "UPAIOutput", [315, 115], [20, 20]);
  const sharedLoader = node(200, "UPAILoader", [615, 80], [20, 20]);
  const orphan = node(201, "UPAILoader", [615, 15], [20, 20]);
  const links = [
    [2, 1, 0, 3, 2, "MODEL"],
    [3, 2, 0, 3, 1, "IMAGE"],
    [4, 4, 0, 6, 2, "MODEL"],
    [5, 5, 0, 6, 1, "IMAGE"],
    [6, 200, 0, 6, 3, "IMAGE"],
  ];
  return {
    nodes: [modelA, loaderA, outA, modelB, loaderB, outB, sharedLoader, orphan],
    links,
    groups: [
      { title: "m1", bounding: [0, 0, 120, 150] },
      { title: "m4", bounding: [300, 0, 120, 150] },
      { title: "SHARED", bounding: [600, 0, 120, 150] },
    ],
    modelA,
    loaderA,
    outA,
    modelB,
    loaderB,
    outB,
    sharedLoader,
    orphan,
  };
}

// Enable recomputes from the graph, so a node added since disable is restored.
const grown = build(true, false);
toggle.toggleModel(grown, grown.modelA, false);
const late = node(7, "UPAILoader", [15, 10], [20, 20]);
late.mode = 4;
grown.nodes.push(late);
toggle.toggleModel(grown, grown.modelA, true);
assert.equal(late.mode, 0);
assert.equal(grown.modelA.mode, 0);

// Load sync applies a saved enabled false.
const loaded = build(true, false);
loaded.modelA.widgets.find((widget) => widget.name === "enabled").value = false;
toggle.syncModel(loaded.modelA, { graph: loaded });
for (const id of [1, 2, 3]) {
  assert.equal(loaded.nodes.find((entry) => entry.id === id).mode, 4);
}
assert.equal(loaded.shared.mode, 0);
assert.equal(loaded.modelB.mode, 0);

// A SHARED loader an enabled model needs stays active, an unused SHARED node is bypassed.
const shared = buildShared();
const sharedIds = ids(toggle.bypassTargets(shared, shared.modelA));
assert.equal(sharedIds.includes(200), false);
assert.equal(sharedIds.includes(201), true);
toggle.syncModel(shared.modelA, { graph: shared });
assert.equal(shared.sharedLoader.mode, 0);
assert.equal(shared.orphan.mode, 4);
assert.equal(shared.modelB.mode, 0);

// A node that is not a UPAI Model is ignored by load sync.
assert.deepEqual(toggle.syncModel(shared.loaderA, { graph: shared }), []);
"""


def _run_toggle_script(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    module_url = (WEB / "upai-toggle.js").resolve().as_uri()
    script = _SCRIPT.replace("__MODULE__", module_url)
    path = tmp_path / "toggle.mjs"
    path.write_text(script, encoding="utf-8")

    return subprocess.run(  # noqa: S603
        [NODE or "node", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.skipif(NODE is None, reason="node is not on PATH, JS helper case skipped")
def test_toggle_rules_in_node(tmp_path: Path) -> None:
    result = _run_toggle_script(tmp_path)

    assert result.returncode == 0, result.stderr


def test_toggle_source_contract() -> None:
    source = (WEB / "upai.js").read_text(encoding="utf-8")
    toggle = (WEB / "upai-toggle.js").read_text(encoding="utf-8")
    combined = source + toggle

    assert "./upai-toggle.js" in source
    assert "attachModelToggle(node, app, showToast)" in source
    assert "loadedGraphNode" in source
    assert "syncModel" in combined
    assert "refreshMissingModels" in combined
    assert "MODE_BYPASS = 4" in combined


def _incoming(prompt: dict[str, Any]) -> dict[str, set[str]]:
    incoming: dict[str, set[str]] = {}
    for node_id, node in prompt.items():
        for value in node.get("inputs", {}).values():
            if isinstance(value, list) and len(value) == 2:
                incoming.setdefault(node_id, set()).add(value[0])
    return incoming


def _ancestors(incoming: dict[str, set[str]], node_id: str) -> set[str]:
    seen: set[str] = set()
    stack = list(incoming.get(node_id, ()))
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        stack.extend(incoming.get(current, ()))
    return seen


@pytest.mark.skipif(NODE is not None, reason="node is on PATH, JS helper case runs")
def test_toggle_rules_from_saved_graphs() -> None:
    for path in sorted(GRAPH_DIR.glob("*.json")):
        prompt = json.loads(path.read_text(encoding="utf-8"))
        incoming = _incoming(prompt)
        model_ids = {
            node_id for node_id, node in prompt.items() if node.get("class_type") == "UPAIModel"
        }
        output_ids = {
            node_id for node_id, node in prompt.items() if node.get("class_type") == "UPAIOutput"
        }

        assert model_ids, path.name
        assert output_ids, path.name
        for output_id in output_ids:
            ancestors = _ancestors(incoming, output_id)
            assert ancestors & model_ids, path.name
            exclusive = ancestors - model_ids
            assert exclusive, path.name
