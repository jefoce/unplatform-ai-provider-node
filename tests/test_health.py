"""Health, model listing and capability route tests."""

import threading
import uuid
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient
from conftest import assert_schema, load_schema, make_client, make_runtime
from helpers import HEALTH, json_body

import upai_provider.diskutil as diskutil_module
import upai_provider.endpoints.system as system_module
from upai_provider.config import Config
from upai_provider.constants import INLINE_JSON_MARGIN
from upai_provider.runtime import Runtime


async def test_health(client: TestClient, runtime: Runtime) -> None:
    response = await client.get(HEALTH)
    assert response.status == 200
    body = await json_body(response)
    assert_schema(body, "health")
    assert body["protocol"] == 1
    assert body["server"] == "mock"
    assert body["auth_required"] is False
    assert body["lan_allowed"] is False
    assert body["upload_quota_bytes"] == runtime.uploads.max_total_bytes
    assert body["instance_id"] == ""
    assert body["max_running"] == 1
    assert body["max_pending"] == runtime.config.max_pending
    assert body["max_inline_bytes"] == (body["max_upload_bytes"] - INLINE_JSON_MARGIN) * 3 // 4
    assert body["disk_free_bytes"] > 0
    assert body["result_delete"] is True
    assert body["features"] == [
        "tools.v1",
        "masks.v1",
        "outputs.v1",
        "range.v1",
        "masks.v2",
        "tools.v2",
        "mask_tools.v1",
    ]


async def test_health_advertises_mask_tools_once_and_last(client: TestClient) -> None:
    body = await json_body(await client.get(HEALTH))
    features = body["features"]

    assert features.count("mask_tools.v1") == 1
    assert features[-1] == "mask_tools.v1"

    schema = load_schema("models")
    assert schema["type"] == "object"
    assert schema["properties"]["data"]["type"] == "array"


async def test_health_reports_features(
    aiohttp_client: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(system_module, "FEATURES", ("tools.v1",))
    runtime = make_runtime(tmp_path)
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))
    assert body["features"] == ["tools.v1"]


async def test_health_reports_instance_and_max_running(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path, config=Config(max_running=3))
    runtime.instance_id = str(uuid.uuid4())
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))
    assert_schema(body, "health")
    assert body["instance_id"] == runtime.instance_id
    assert body["max_running"] == 3


async def test_health_reports_lan_allowed(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path, config=Config(allow_lan=True))
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))
    assert_schema(body, "health")
    assert body["lan_allowed"] is True


async def test_health_reports_tightest_pack_volume(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path)
    runtime.input_root = tmp_path / "input"
    runtime.result_root = tmp_path / "temp"
    free = {runtime.input_root: 900, runtime.result_root: 500, runtime.data_dir: 300}
    runtime.free_space = lambda path: free[path]
    runtime.refresh_disk_free()
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))
    assert body["disk_free_bytes"] == 300


async def test_health_reads_cache_without_disk_usage(
    aiohttp_client: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = make_runtime(tmp_path)
    runtime.free_space = None
    runtime.disk_free_bytes = 123

    def fail(path: Path) -> Any:
        raise OSError("disk usage should not run on the event loop")

    monkeypatch.setattr(diskutil_module.shutil, "disk_usage", fail)
    client = await make_client(aiohttp_client, runtime)

    response = await client.get(HEALTH)
    body = await json_body(response)
    assert response.status == 200
    assert body["disk_free_bytes"] == 123


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/upai/api/v1/videos/models", ["wan22-i2v", "wan22-t2v"]),
        ("/upai/api/v1/images/models", ["sdxl-image"]),
    ],
)
async def test_models(client: TestClient, path: str, expected: list[str]) -> None:
    response = await client.get(path)
    assert response.status == 200
    body = await json_body(response)
    assert_schema(body, "models")
    assert [model["id"] for model in body["data"]] == expected


async def test_tools_models(client: TestClient) -> None:
    response = await client.get("/upai/api/v1/tools/models")
    assert response.status == 200
    body = await json_body(response)
    assert_schema(body, "models")
    roles = {model["role"] for model in body["data"]}
    assert {"clean_up", "restore", "blur_background", "interpolate"} <= roles
    kinds = {model["role"]: (model["input_kind"], model["output_kind"]) for model in body["data"]}
    assert kinds["clean_up"] == ("image", "image")
    assert kinds["restore"] == ("image", "image")
    assert kinds["blur_background"] == ("image", "image")
    assert kinds["interpolate"] == ("video", "video")


async def test_catalog_runs_off_event_loop(
    aiohttp_client: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = make_runtime(tmp_path)
    original = runtime.catalog
    threads: list[threading.Thread] = []

    def recording(kind: Any) -> Any:
        threads.append(threading.current_thread())
        return original(kind)

    monkeypatch.setattr(runtime, "catalog", recording)
    client = await make_client(aiohttp_client, runtime)

    response = await client.get("/upai/api/v1/videos/models")
    assert response.status == 200
    assert threads
    assert threads[0] is not threading.main_thread()


async def test_health_warns_below_the_comfyui_floor(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path)
    runtime.server_version = "0.39.2"
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))

    assert_schema(body, "health")
    assert body["feature_warnings"] == ["running ComfyUI 0.39.2, supported 0.43.0 or newer"]


async def test_health_omits_the_warning_at_the_floor(aiohttp_client: Any, tmp_path: Path) -> None:
    runtime = make_runtime(tmp_path)
    runtime.server_version = "0.43.0"
    client = await make_client(aiohttp_client, runtime)

    body = await json_body(await client.get(HEALTH))

    assert_schema(body, "health")
    assert "feature_warnings" not in body
