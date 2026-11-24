# SDXL Mask Areas UPAI flow

## What it does

Regional inpainting with one mask per area. `UPAI Image Ref 1` supplies the picture, `UPAI Mask` in areas mode returns the union mask and one PNG per area, each carrying its own prompt and strength. The global prompt is encoded once to a base positive. The mask node takes that conditioning and returns it with one masked prompt per area, so each region follows its own line while the whole image shares one base prompt. The union mask drives `VAEEncodeForInpaint`, the sampler repaints the union, and `UPAI Output` returns the image. No area references: the regional content comes from the prompt and the surrounding pixels.

## Inputs

| Input | Node | Required |
|---|---|---|
| Prompt | `UPAI Prompt` | yes |
| Reference image | `UPAI Image Ref 1` | yes |
| Area masks | `UPAI Mask`, mode `areas` | yes, 1 to 8 areas |
| Area prompts | mask items, `prompt` field | no |

Every mask must match the reference resolution and `image_index = 1`. An area with a mask and no prompt still joins the union. An area with a prompt adds a line to the global text and one masked conditioning item. `ref_index` is ignored here because the graph declares no area references.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Open `sdxl-mask-areas-upai.json` in ComfyUI.
3. Pick `sd_xl_base_1.0.safetensors` in `SDXL CHECKPOINT`. The graph loads without it but the loader stays red.
4. Save the workflow once so UPAI exports it.
5. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Prompt`, `UPAI Mask`, `UPAI Output`, `UPAISettings` | 1 to 4, 11, 12 | `unplatform-ai-provider-node` |
| `CheckpointLoaderSimple`, `CLIPTextEncode`, `VAEEncodeForInpaint`, `KSampler`, `VAEDecode` | 5 to 10 | core |

No extra node pack is needed.

## Models

| File | Folder | Loader |
|---|---|---|
| `sd_xl_base_1.0.safetensors` | `models/checkpoints` | `CheckpointLoaderSimple` |

The loader value is a plain file name. Replace it with the file you have.

License: SDXL base 1.0, CreativeML Open RAIL++-M. Source: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0

## Settings

| Control | Value |
|---|---|
| Steps | 25 |
| CFG | 7.0 |
| Sampler | `euler` |
| Scheduler | `simple` |
| Denoise | 1.0 |
| Inpaint grow | 6 |
| Mask expand, blur | 0 |
| Area strength, bounds | 1.0, `default` |
| UPAI Output `mask_output` | off |
| Seed | 0, fixed, or from UPAI Settings |

The positive encoder takes the global `UPAI Prompt` text only. Area lines reach the model through the mask node conditioning. Keep the global prompt short so the area lines stay visible.

VRAM: 8 GB at 1024 pixels is an estimate. Time: 3 to 6 seconds per image on an 8 GB card is an estimate. Setup effort: one checkpoint download, low, an estimate.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- Areas ignored: check that `UPAI Mask` shows mode `areas` and that every mask is bound to image 1.
- Region does not change: the area strength is 0, or the area prompt is empty and the global prompt does not mention the object.
- Seams at the union edge: raise CFG in small steps or add one surrounding fact to each area prompt.
- Whole image changes: lower the inpaint grow value and check that the mask covers only the objects.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
