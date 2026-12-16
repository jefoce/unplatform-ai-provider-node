"""Tools and model lists driven by exported workflows."""

import json
from pathlib import Path
from typing import Any, cast

from aiohttp.test_utils import TestClient
from conftest import make_client, make_runtime
from helpers import json_body
from test_export_support import copy_prompt, image_prompt, node, restore_prompt

from upai_provider.export_graph import derive_export
from upai_provider.export_registry import ExportRegistry
from upai_provider.export_serialize import export_to_data
from upai_provider.protocol.constants import MASK_AREAS_MAX

SOURCE = "workflows/demo.json"


async def _client(aiohttp_client: Any, tmp_path: Path) -> TestClient:
    runtime = make_runtime(tmp_path)
    runtime.is_mock = False
    data_dir = tmp_path / "user"
    data_dir.mkdir()
    runtime.data_dir = data_dir
    runtime.exports = ExportRegistry(data_dir / "exports", source_root=tmp_path)
    (tmp_path / "workflows").mkdir()
    (tmp_path / "workflows" / "demo.json").write_text("{}", encoding="utf-8")

    return await make_client(aiohttp_client, runtime)


async def _export(client: TestClient, prompt: dict[str, Any]) -> dict[str, Any]:
    origin = str(client.make_url("/")).rstrip("/")
    response = await client.post(
        "/upai/internal/export",
        json={"source": SOURCE, "prompt": prompt, "saved_at": 100.0},
        headers={"Origin": origin},
    )
    assert response.status == 200

    return await json_body(response)


async def _list(client: TestClient, route: str) -> list[dict[str, Any]]:
    body = await json_body(await client.get(route))

    return cast(list[dict[str, Any]], body["data"])


def _model(models: list[dict[str, Any]]) -> dict[str, Any]:
    return next(model for model in models if str(model["id"]).endswith(".sdxl"))


async def test_upscale_role_lists_as_a_tool(aiohttp_client: Any, tmp_path: Path) -> None:
    client = await _client(aiohttp_client, tmp_path)
    prompt = copy_prompt(image_prompt())
    prompt["1"]["inputs"]["role"] = "upscale"
    prompt["4"]["inputs"]["required"] = True

    await _export(client, prompt)

    model = _model(await _list(client, "/upai/api/v1/tools/models"))
    assert model["role"] == "upscale"
    assert model["input_kind"] == "image"
    assert model["output_kind"] == "image"
    images = await _list(client, "/upai/api/v1/images/models")
    assert not any(str(entry["id"]).endswith(".sdxl") for entry in images)


async def test_areas_mask_reports_its_capabilities(aiohttp_client: Any, tmp_path: Path) -> None:
    client = await _client(aiohttp_client, tmp_path)
    prompt = copy_prompt(image_prompt())
    prompt["7"] = node(
        "UPAIMask",
        mode="areas",
        index=1,
        image_index=1,
        required=True,
        invert=False,
        grow=0,
        blur=0,
        mask="",
    )
    prompt["5"]["inputs"]["mask"] = ["7", 0]

    await _export(client, prompt)

    model = _model(await _list(client, "/upai/api/v1/images/models"))
    masks = model["capabilities"]["masks"]
    assert masks["areas"] is True
    assert masks["prompts"] is True
    assert masks["max"] == MASK_AREAS_MAX
    assert "tools" not in masks


async def test_restore_export_moves_the_model_without_a_reload(
    aiohttp_client: Any, tmp_path: Path
) -> None:
    client = await _client(aiohttp_client, tmp_path)
    source = tmp_path / "workflows" / "demo.json"
    stored = derive_export(
        source=SOURCE,
        prompt=image_prompt(),
        source_mtime=source.stat().st_mtime,
        exported_at="2026-12-01T00:00:00Z",
        comfy_version="0.43.0",
    )
    data = export_to_data(stored.export, {}, ())
    models = cast(list[dict[str, Any]], data["models"])
    del models[0]["role"]
    exports = tmp_path / "user" / "exports"
    exports.mkdir()
    (exports / "demo.json").write_text(json.dumps(data), encoding="utf-8")

    image = _model(await _list(client, "/upai/api/v1/images/models"))
    assert image["role"] == "generate"

    await _export(client, restore_prompt())

    tools = await _list(client, "/upai/api/v1/tools/models")
    assert _model(tools)["role"] == "restore"
    images = await _list(client, "/upai/api/v1/images/models")
    assert not any(str(entry["id"]).endswith(".sdxl") for entry in images)
