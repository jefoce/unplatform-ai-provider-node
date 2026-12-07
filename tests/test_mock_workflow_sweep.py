"""Drive every shipped workflow model through the mock job routes."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, cast

from aiohttp.test_utils import TestClient
from conftest import make_client, make_runtime, wait_for_status
from helpers import json_body, upload
from PIL import Image
from test_workflow_examples import WORKFLOW_DIR, _derive

from upai_provider.export_file import write_export
from upai_provider.export_registry import ExportRegistry
from upai_provider.mock import MockTimings
from upai_provider.protocol import Model
from upai_provider.protocol.constants import media_type_for
from upai_provider.runtime import Runtime

SWEEP_TIMINGS = MockTimings(
    complete_sec=0.05,
    fail_sec=0.05,
    slow_sec=0.10,
    pending_sec=0.01,
    tick_sec=0.005,
)
MODEL_ROUTES = (
    ("image", "/upai/api/v1/images/models"),
    ("video", "/upai/api/v1/videos/models"),
    ("tools", "/upai/api/v1/tools/models"),
)
RESULT_SUFFIX = {"image": "png", "video": "mp4"}
FINAL = ("completed", "failed", "cancelled")


def _png(mode: str, color: int | tuple[int, int, int]) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, (4, 4), color).save(buffer, format="PNG")
    return buffer.getvalue()


def _register(runtime: Runtime, registry: ExportRegistry) -> None:
    runtime.exports = registry
    # The mock driver still runs jobs, the exported catalog serves the models.
    cast(Any, runtime).catalog = registry.catalog
    cast(Any, runtime).tools = registry.tools


def _reference(kind: str, url: str) -> dict[str, Any]:
    return {"type": f"{kind}_url", f"{kind}_url": {"url": url}}


def _smallest_body(model: Model, refs: dict[str, str]) -> dict[str, Any]:
    capabilities = model.capabilities
    body: dict[str, Any] = {"model": model.id}
    if model.kind == "video":
        body["prompt"] = "sweep" if capabilities.prompt.required else ""
    elif capabilities.prompt.required:
        body["prompt"] = "sweep"

    body["resolution"] = (
        "1K" if "1K" in capabilities.resolutions else capabilities.default_resolution
    )
    body["aspect_ratio"] = capabilities.default_aspect_ratio
    if capabilities.tool_options:
        body["tool_options"] = {option.name: option.default for option in capabilities.tool_options}

    references: list[dict[str, Any]] = []
    for kind in ("image", "video", "audio"):
        required = getattr(capabilities.references, kind).required
        references.extend(_reference(kind, refs[kind]) for _ in range(required))
    if references:
        body["input_references"] = references

    if capabilities.masks is not None and capabilities.masks.required:
        body["masks"] = [{"index": 1, "image_index": 1, "url": refs["mask"]}]

    return body


async def _upload_refs(client: TestClient) -> dict[str, str]:
    sources = {
        "image": (_png("RGB", (255, 0, 0)), "ref.png", "image/png"),
        "mask": (_png("L", 255), "mask.png", "image/png"),
        "video": (b"sweep video", "clip.mp4", "video/mp4"),
        "audio": (b"sweep audio", "clip.wav", "audio/wav"),
    }
    refs: dict[str, str] = {}
    for kind, (data, filename, content_type) in sources.items():
        response = await upload(client, data, filename=filename, content_type=content_type)
        body = await json_body(response)
        assert response.status == 201, f"{kind} upload failed: {body}"
        refs[kind] = cast(str, body["ref"])
    return refs


async def _assert_model_lists(client: TestClient, builds: dict[str, Any]) -> None:
    listed: dict[str, list[dict[str, Any]]] = {}
    for name, path in MODEL_ROUTES:
        response = await client.get(path)
        assert response.status == 200, f"{name} model list failed: {response.status}"
        body = await json_body(response)
        listed[name] = cast(list[dict[str, Any]], body["data"])

    for build in builds.values():
        for model in build.export.models:
            if not model.enabled:
                continue
            full_id = f"{build.export.workflow_id}.{model.model_id}"
            found = [
                (name, item)
                for name, items in listed.items()
                for item in items
                if item["id"] == full_id
            ]
            assert len(found) == 1, f"{full_id} appears in {[name for name, _ in found]}"
            name, item = found[0]
            assert item["role"] == model.role, f"{full_id} role is {item['role']}"
            assert item["kind"] == model.kind, f"{full_id} kind is {item['kind']}"
            expected_list = model.kind if model.role == "generate" else "tools"
            assert name == expected_list, f"{full_id} is listed under {name}"


def _assert_outputs(body: dict[str, Any], kind: str, model_id: str) -> None:
    assert body["status"] == "completed", f"{model_id} did not complete: {body}"
    assert body["error"] is None, f"{model_id} reported {body['error']}"
    assert body["urls"], f"{model_id} has no urls"
    outputs = body["outputs"]
    assert outputs, f"{model_id} has no outputs"
    expected_media = media_type_for(f"result.{RESULT_SUFFIX[kind]}", kind)
    for index, output in enumerate(outputs):
        assert output["index"] == index, f"{model_id} index {output['index']} is not {index}"
        expected_role = "primary" if index == 0 else "mask"
        assert output["role"] == expected_role, f"{model_id} role is {output['role']}"
        assert output["media_type"] == expected_media, f"{model_id} media is {output['media_type']}"


async def test_every_shipped_workflow_model_completes_in_mock(
    aiohttp_client: Any, tmp_path: Path
) -> None:
    builds = {path.name: _derive(path.name) for path in sorted(WORKFLOW_DIR.glob("*-upai.json"))}
    exports_dir = tmp_path / "exports"
    for build in builds.values():
        write_export(
            exports_dir / f"{build.export.workflow_id}.json",
            build.export,
            build.invalid_reasons,
            build.warnings,
        )

    registry = ExportRegistry(exports_dir)
    runtime = make_runtime(tmp_path, timings=SWEEP_TIMINGS)
    _register(runtime, registry)
    client = await make_client(aiohttp_client, runtime)

    refs = await _upload_refs(client)
    await _assert_model_lists(client, builds)

    models = sorted(
        registry.catalog("image") + registry.catalog("video") + registry.tools(),
        key=lambda model: model.id,
    )
    assert models, "no exported models found"

    completed: list[str] = []
    for model in models:
        body = _smallest_body(model, refs)
        path = "/upai/api/v1/videos" if model.kind == "video" else "/upai/api/v1/images/jobs"
        response = await client.post(path, json=body)
        created = await json_body(response)
        assert response.status == 202, f"{model.id} create failed: {body} -> {created}"
        job = await wait_for_status(client, created["polling_url"], FINAL)
        _assert_outputs(job, model.kind, model.id)
        completed.append(model.id)

    assert len(completed) == len(models)
