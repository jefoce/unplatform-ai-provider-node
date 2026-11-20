# SD Inpaint UPAI flow

## What it does

Core ComfyUI inpainting on an SD or SDXL class checkpoint. `UPAI Image Ref 1` supplies the picture, `UPAI Mask 1` supplies the painted area. `VAEEncodeForInpaint` encodes the reference with the mask grown by 6 pixels, the sampler redraws that region and `UPAI Output` returns the full image. No stitch node is needed, the decoder returns the whole canvas.

## Inputs

| Input | Node | Required |
|---|---|---|
| Prompt | `UPAI Prompt` | yes |
| Reference image | `UPAI Image Ref 1` | yes |
| Mask | `UPAI Mask 1` | yes |

The mask is aligned by `image_index = 1`, the same slot as `UPAI Image Ref 1`. Painted areas are redrawn, unpainted areas are kept.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Open `sd-inpaint-upai.json` in ComfyUI.
3. Put your checkpoint in `models/checkpoints` and pick it in `CHECKPOINT`.
4. Restart ComfyUI after a pack update. Save the workflow once so UPAI exports it.
5. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Mask`, `UPAI Prompt`, `UPAI Output`, `UPAISettings` | 1, 2, 3, 4, 11, 12 | `unplatform-ai-provider-node` |
| `CheckpointLoaderSimple`, `CLIPTextEncode`, `VAEEncodeForInpaint`, `KSampler`, `VAEDecode` | 5, 6, 7, 8, 9, 10 | core |

No custom node pack is required.

## Models

| File | Folder | Loader |
|---|---|---|
| `sd_xl_base_1.0.safetensors` | `models/checkpoints` | `CheckpointLoaderSimple` |

The loader value is a plain file name and the default of this graph. Replace it with any SD 1.5 or SDXL checkpoint, inpainting variants work too.

License: `sd_xl_base_1.0.safetensors`: CreativeML Open RAIL++-M. Source: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0

## Settings

| Control | Value |
|---|---|
| Steps | 25 |
| CFG | 7.0 |
| Sampler | `euler` |
| Scheduler | `normal` |
| Denoise | 1.0 |
| `grow_mask_by` | 6 |
| UPAI Output `mask_output` | off |
| Seed | from UPAI Settings |

The prompt describes only the new content inside the mask. The negative encode is wired to `UPAI Prompt` negative, so write an empty negative for most edits. Raise `grow_mask_by` when a seam shows at the mask edge. Seed comes from the `UPAI Settings` node 12. Its resolution and aspect labels do not change the output, the inpaint runs at the reference size.

VRAM: 8 GB is an estimate for SDXL at 1024 pixels. SD 1.5 needs less.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- `CHECKPOINT` red: the file is not in `models/checkpoints`.
- Seam at the mask edge: raise `grow_mask_by` to 12 or 24, or soften the mask with the `blur` widget on `UPAI Mask 1`.
- Result ignores the prompt: raise CFG to 8.0, keep the prompt short.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
