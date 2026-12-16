# upai/1 fixtures

Example documents for `upai/1`. Every fixture outside the schema-invalid, runtime-invalid and forward-compatibility tables is valid JSON and validates against the schema listed here. The forward-compatibility fixtures are collected in their own table at the end.

| Fixture | Schema |
|---|---|
| `health.json` | `../schema/health.schema.json` |
| `health-features.json` | `../schema/health.schema.json` |
| `health-features-masks-v2.json` | `../schema/health.schema.json` |
| `health-features-tools-v2.json` | `../schema/health.schema.json` |
| `health-features-mask-tools.json` | `../schema/health.schema.json` |
| `models-video.json` | `../schema/models.schema.json` |
| `models-image.json` | `../schema/models.schema.json` |
| `models-mask-areas.json` | `../schema/models.schema.json` |
| `models-mask-tools-all.json` | `../schema/models.schema.json` |
| `models-mask-tools-brush-eraser.json` | `../schema/models.schema.json` |
| `models-mask-tools-segment-off.json` | `../schema/models.schema.json` |
| `models-tool-options.json` | `../schema/models.schema.json` |
| `models-invalid.json` | `../schema/models.schema.json` |
| `tools-models.json` | `../schema/models.schema.json` |
| `tools-models-clean-up.json` | `../schema/models.schema.json` |
| `tools-models-new-roles.json` | `../schema/models.schema.json` |
| `job-pending.json` | `../schema/job.schema.json` |
| `job-in_progress.json` | `../schema/job.schema.json` |
| `job-completed.json` | `../schema/job.schema.json` |
| `job-image-outputs-mask.json` | `../schema/job.schema.json` |
| `job-interpolate-output-fps.json` | `../schema/job.schema.json` |
| `job-failed.json` | `../schema/job.schema.json` |
| `job-cancelled.json` | `../schema/job.schema.json` |
| `job-expired.json` | `../schema/job.schema.json` |
| `upload.json` | `../schema/upload.schema.json` |
| `create-job-video.json` | `../schema/create-job.schema.json` |
| `create-job-image.json` | `../schema/create-job.schema.json` |
| `request-masks.json` | `../schema/create-job-request.schema.json` |
| `request-masks-areas.json` | `../schema/create-job-request.schema.json` |
| `request-masks-areas-image-index.json` | `../schema/create-job-request.schema.json` |
| `request-masks-areas-duplicate-index.json` | `../schema/create-job-request.schema.json` |
| `request-masks-size-mismatch.json` | `../schema/create-job-request.schema.json` |
| `request-masks-missing-image.json` | `../schema/create-job-request.schema.json` |
| `request-tool-options.json` | `../schema/create-job-request.schema.json` |
| `sync-images.json` | `../schema/sync-images.schema.json` |
| `error-invalid_request.json` | `../schema/error.schema.json` |
| `error-unauthorized.json` | `../schema/error.schema.json` |
| `error-forbidden.json` | `../schema/error.schema.json` |
| `error-config_invalid.json` | `../schema/error.schema.json` |
| `error-model_not_found.json` | `../schema/error.schema.json` |
| `error-job_not_found.json` | `../schema/error.schema.json` |
| `error-upload_not_found.json` | `../schema/error.schema.json` |
| `error-not_found.json` | `../schema/error.schema.json` |
| `error-method_not_allowed.json` | `../schema/error.schema.json` |
| `error-too_large.json` | `../schema/error.schema.json` |
| `error-insufficient_storage.json` | `../schema/error.schema.json` |
| `error-workflow_invalid.json` | `../schema/error.schema.json` |
| `error-queue_full.json` | `../schema/error.schema.json` |
| `error-comfy_unavailable.json` | `../schema/error.schema.json` |
| `error-job_failed.json` | `../schema/error.schema.json` |
| `error-internal.json` | `../schema/error.schema.json` |
| `error-timeout.json` | `../schema/error.schema.json` |

Invalid request fixtures are bodies the pack rejects. They fail the schema below.

| Fixture | Schema | Rejected for |
|---|---|---|
| `request-masks-areas-bad-ref-index.json` | `../schema/create-job-request.schema.json` | `ref_index` below 2 |
| `request-masks-areas-prompt-too-long.json` | `../schema/create-job-request.schema.json` | mask `prompt` over 500 characters |

A duplicate mask index is a runtime rule the schema cannot express, so its fixture validates above and the validator tests cover it.

These fixtures validate against the schema. The pack rejects them at runtime because the rule lives outside the schema.

| Fixture | Schema | Rejected by | For |
|---|---|---|---|
| `request-tool-options-unknown-name.json` | `../schema/create-job-request.schema.json` | validator | tool option name the model does not declare |
| `request-tool-options-out-of-range.json` | `../schema/create-job-request.schema.json` | validator | number above the option maximum |
| `request-tool-options-bad-choice.json` | `../schema/create-job-request.schema.json` | validator | value outside the option choices |
| `models-tool-options-on-generate.json` | `../schema/models.schema.json` | export | tool option on a `generate` model |

`models-tool-options-on-generate.json` is rejected by the export, not the schema.

Forward-compatibility fixtures describe documents this pack never produces. They test client tolerance for values a future `upai/1` server may add, so they are not listed above and do not validate against the strict enums in the schemas.

| Fixture | Target | Note |
|---|---|---|
| `forward-model-unknown-status.json` | model `status` | Client tolerance fixture. The value is not one this pack emits. |
| `forward-job-unknown-waiting-on.json` | job `progress.waiting_on` | Client tolerance fixture. The value is not one this pack emits. |
| `forward-job-unknown-kind.json` | job `kind` | Client tolerance fixture. This pack rejects an unknown kind. |

All model and job fixtures use fixed timestamps. `models-video.json` and `models-image.json` are generated from the reference mock catalog with `updated_at` set to `2026-11-05T12:00:00Z`. Job fixtures use the fixed id `11111111-1111-4111-8111-111111111111`.

Validate with a Draft 2020-12 validator, for example:

```python
import json
from pathlib import Path
from jsonschema import Draft202012Validator

schema = json.loads(Path("schema/job.schema.json").read_text())
document = json.loads(Path("fixtures/job-completed.json").read_text())
Draft202012Validator(schema).validate(document)
```
