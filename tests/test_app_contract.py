"""Contract checks between the pack wire values and the app parser."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, cast, get_args

from conftest import make_runtime
from test_export_support import clean_up_prompt, image_prompt
from test_workflow_examples import WORKFLOW_DIR
from test_workflow_examples import _derive as _derive_workflow

from upai_provider.execution_patch import build_prompt
from upai_provider.export_file import load_export
from upai_provider.export_graph import derive_export
from upai_provider.export_registry import ExportRegistry
from upai_provider.export_serialize import export_from_data, export_to_data
from upai_provider.job_service import create_job, wait_for_job
from upai_provider.jobs import JobStore
from upai_provider.materialize import MaterializedMedia
from upai_provider.protocol import (
    FEATURES,
    JOB_STATUSES,
    MODEL_ROLES,
    OUTPUT_ROLES,
    JobOutput,
    MasksCapability,
    Model,
    models_to_wire,
    parse_image_job_request,
)
from upai_provider.protocol.constants import MASK_TOOLS, OUTPUT_MEDIA_TYPES, media_type_for
from upai_provider.protocol.parse_requests import _parse_masks
from upai_provider.protocol.shapes import ModelKind
from upai_provider.validation import validate_mask_request

FIXTURES = Path(__file__).resolve().parent / "fixtures"
LEGACY_JOB_ID = "3b241101-e2bb-4a8b-9b6c-6f1f8f0d3e11"
MASK_URL = f"upai-upload:{'a' * 64}"

# Literals copied from the app at `/Users/jefoce/Documents/AI/VideoGen`, branch 0.6.0.
# src/core/protocol/upai.ts:65
APP_JOB_KINDS = ("video", "image")
# src/core/protocol/upai.ts:46-53
APP_JOB_STATUSES = (
    "pending",
    "in_progress",
    "completed",
    "failed",
    "cancelled",
    "expired",
)
# src/core/protocol/upai-masks.ts:3-11
APP_MASK_TOOLS = (
    "brush",
    "segment",
    "ellipse",
    "rect",
    "eraser",
    "invert",
    "refine",
)
# src/core/tools/tool-types.ts:80
APP_OUTPUT_ROLES = ("primary", "mask")
# src/core/tools/tool-types.ts:273-282
APP_PROTOCOL_TOOL_ROLES = {
    "upscale": "upscale",
    "remove_background": "remove_background",
    "matting": "remove_background",
    "segment": "segment",
    "clean_up": "clean_up",
    "restore": "restore",
    "blur_background": "blur_background",
    "interpolate": "smooth_motion",
}
# src/core/tools/tool-types.ts:318
APP_V2_ONLY_ROLES = ("remove_background", "restore", "blur_background", "interpolate")
# tools.v1, tools.v2 and range.v1 from src/core/tools/tool-types.ts:94-104.
# mask_tools.v1 from src/core/protocol/upai-masks.ts:15.
# masks.v1, outputs.v1 and masks.v2 from docs/protocol/upai-1/spec.md:168.
APP_FEATURES = frozenset(
    {
        "tools.v1",
        "tools.v2",
        "mask_tools.v1",
        "range.v1",
        "outputs.v1",
        "masks.v1",
        "masks.v2",
    }
)
# src/core/media/media-kinds.ts:35-48
APP_CONTENT_MEDIA_TYPES = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "video/mp4",
        "video/quicktime",
        "video/webm",
        "audio/mpeg",
        "audio/wav",
        "audio/mp4",
        "audio/aac",
        "audio/ogg",
    }
)
# src/core/schemas/image-record.ts:36
APP_IMAGE_MEDIA_TYPES = frozenset({"image/png", "image/jpeg", "image/webp"})
# Extensions the UPAI Output node writes, from upai_provider/nodes/output.py:26-31.
# Video is always mp4 and audio is always wav, see the same file for the encoders.
PACK_OUTPUT_EXTENSIONS = (
    ("png", "image"),
    ("jpg", "image"),
    ("jpeg", "image"),
    ("webp", "image"),
    ("mp4", "video"),
    ("wav", "audio"),
)


def _export_dir(tmp_path: Path) -> Path:
    exports = tmp_path / "exports"
    exports.mkdir(exist_ok=True)
    (exports / "legacy.json").write_text(
        (FIXTURES / "export-0.1.1.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return exports


def _registry_models(tmp_path: Path) -> tuple[Model, ...]:
    return ExportRegistry(_export_dir(tmp_path)).catalog("image")


def _derive(prompt: dict[str, Any]):
    return derive_export(
        source="workflows/demo.json",
        prompt=prompt,
        source_mtime=0.0,
        exported_at="2026-11-06T00:00:00Z",
        comfy_version="0.43.0",
    )


def _with_mask_block(*, areas: bool):
    capabilities = _derive(image_prompt()).export.models[0].capabilities
    block = MasksCapability(
        max=2,
        required=False,
        prompts=areas,
        areas=areas,
        max_prompt_chars=200,
    )

    return replace(capabilities, masks=block)


def test_pack_job_kinds_match_the_app_enum() -> None:
    assert get_args(ModelKind) == APP_JOB_KINDS


def test_pack_model_status_is_ready_by_default_and_stale_survives_wire(
    tmp_path: Path,
) -> None:
    model = _registry_models(tmp_path)[0]

    assert model.status == "ready"

    stale = replace(model, status="stale", status_reason="source workflow is newer")
    data = cast(list[dict[str, object]], models_to_wire((stale,))["data"])
    assert data[0]["status"] == "stale"


def test_pack_mask_tools_match_the_app_enum_in_order() -> None:
    assert MASK_TOOLS == APP_MASK_TOOLS


def test_pack_job_statuses_match_the_app_enum() -> None:
    assert JOB_STATUSES == APP_JOB_STATUSES


def test_pack_output_roles_match_the_app_enum() -> None:
    assert OUTPUT_ROLES == APP_OUTPUT_ROLES


def test_pack_output_media_types_are_accepted_by_the_app() -> None:
    for suffix, kind in PACK_OUTPUT_EXTENSIONS:
        media = media_type_for(f"result.{suffix}", kind)
        assert media in APP_CONTENT_MEDIA_TYPES, media
        if media.startswith("image/"):
            assert media in APP_IMAGE_MEDIA_TYPES, media


def test_pack_audio_media_types_are_lower_case() -> None:
    audio = [media for media in OUTPUT_MEDIA_TYPES.values() if media.startswith("audio/")]

    assert audio
    for media in audio:
        assert media == media.lower()


def test_every_pack_feature_is_known_to_the_app() -> None:
    assert set(FEATURES) <= APP_FEATURES


def test_every_non_generate_role_maps_to_an_app_role() -> None:
    tool_roles = [role for role in MODEL_ROLES if role != "generate"]

    for role in tool_roles:
        assert role in APP_PROTOCOL_TOOL_ROLES, role
        assert APP_PROTOCOL_TOOL_ROLES[role] is not None, role

    assert set(APP_V2_ONLY_ROLES) == {
        "remove_background",
        "restore",
        "blur_background",
        "interpolate",
    }


def test_no_shipped_workflow_declares_a_clean_up_model() -> None:
    for path in sorted(WORKFLOW_DIR.glob("*-upai.json")):
        assert "clean_up" not in path.read_text(encoding="utf-8"), path.name


def test_a_synthetic_clean_up_export_keeps_the_role() -> None:
    build = derive_export(
        source="workflows/clean-up.json",
        prompt=clean_up_prompt(),
        source_mtime=0.0,
        exported_at="2026-11-06T00:00:00Z",
        comfy_version="0.43.0",
    )
    data = export_to_data(build.export, build.invalid_reasons, build.warnings)
    loaded = export_from_data(data)

    assert loaded.export.models[0].role == "clean_up"


def test_object_remover_needs_no_prompt_and_runs_its_baked_prompt(tmp_path: Path) -> None:
    build = _derive_workflow("qwen-2-1-upai.json")
    remover = next(
        model for model in build.export.models if model.model_id == "qwen-2-1-object-remover"
    )
    assert remover.capabilities.prompt.required is False

    graph = json.loads((WORKFLOW_DIR / "qwen-2-1-upai.json").read_text(encoding="utf-8"))
    baked = next(
        node
        for node in graph["nodes"]
        if node["type"] == "PrimitiveStringMultiline"
        and str(node["widgets_values"][0]).startswith("remove the object")
    )
    node_id = str(baked["id"])
    saved_prompt = baked["widgets_values"][0]

    prompt = cast(dict[str, object], dict(build.export.prompt))
    cast(dict[str, object], prompt[node_id])["inputs"] = {"value": saved_prompt}

    request = parse_image_job_request({"model": "qwen-2-1-object-remover", "prompt": ""})
    built = build_prompt(
        prompt,
        remover,
        request,
        MaterializedMedia(job_dir=tmp_path, inputs=()),
        job_id="job",
        seed=0,
        count=1,
    )

    assert request.prompt == ""
    inputs = cast(dict[str, object], cast(dict[str, object], built[node_id])["inputs"])
    assert inputs["value"] == saved_prompt


def test_app_mask_body_without_optional_fields_passes_validation() -> None:
    masks = _parse_masks([{"index": 1, "image_index": 1, "url": MASK_URL}])

    assert masks[0].image_index == 1
    assert masks[0].prompt is None
    assert masks[0].ref_index is None

    for areas in (False, True):
        validate_mask_request(masks, _with_mask_block(areas=areas), image_reference_count=2)


def test_app_mask_body_with_an_empty_prompt_passes_validation() -> None:
    masks = _parse_masks([{"index": 1, "image_index": 1, "url": MASK_URL, "prompt": ""}])

    assert masks[0].prompt == ""

    for areas in (False, True):
        validate_mask_request(masks, _with_mask_block(areas=areas), image_reference_count=2)


def test_0_1_1_export_loads_with_the_shape_defaults(tmp_path: Path) -> None:
    exports = _export_dir(tmp_path)
    loaded = load_export(exports / "legacy.json")

    assert loaded is not None
    model = loaded.export.models[0]
    assert model.role == "generate"
    assert model.input_kind is None
    assert model.output_kind is None
    # The stored mask entry has no mode or tools, so the shape defaults apply.
    assert model.capabilities.masks is not None
    assert model.capabilities.masks.tools == ()
    assert model.bindings.masks[0].mode == "single"


async def test_0_1_1_export_model_completes_in_mock(tmp_path: Path) -> None:
    model = _registry_models(tmp_path)[0]
    runtime = make_runtime(tmp_path)

    created = await create_job(
        runtime,
        kind=model.kind,
        model=model.id,
        prompt="",
        seed=1,
        count=1,
        base_url="",
        request={},
    )
    job = await wait_for_job(runtime, created.id)

    assert job.status == "completed"
    assert job.model == model.id


async def test_0_1_1_job_file_loads_outputs_from_urls(tmp_path: Path) -> None:
    path = tmp_path / "jobs.json"
    path.write_text((FIXTURES / "job-0.1.1.json").read_text(encoding="utf-8"), encoding="utf-8")
    store = JobStore(path, clock=lambda: 1_790_000_000.0, ttl_seconds=86_400.0)

    await store.load()
    job = await store.get(LEGACY_JOB_ID)

    assert job is not None
    assert job.outputs == (
        JobOutput(
            index=0,
            url=(f"http://127.0.0.1:8188/upai/api/v1/jobs/{LEGACY_JOB_ID}/results/result-0.png"),
            media_type="image/png",
            role="primary",
        ),
    )
