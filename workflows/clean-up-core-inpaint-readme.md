# Clean Up Core Inpaint UPAI flow

## What it does

Object removal with core nodes only. `UPAI Model` uses role `clean_up`, so the exported model takes one required image and one required mask, advertises an optional prompt, and returns the cleaned image at the input size. `UPAI Image Ref 1` supplies the picture, `UPAI Mask` in single mode supplies the painted region, and `VAEEncodeForInpaint` builds the latent from the mask. The prompt is empty on purpose: SDXL inpainting with an empty prompt rebuilds what the surrounding pixels imply. `KSampler`, `VAEDecode` and `UPAI Output` finish the chain.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference image | `UPAI Image Ref 1` | yes |
| Mask | `UPAI Mask`, mode `single` | yes, slot 1 |
| Prompt | `UPAI Prompt` | no, stays empty |

This graph leaves the text empty. The prompt node is optional, its `required` flag is off, and its text reaches the positive encoder as an empty string. Send no prompt to keep the fill driven by the surrounding pixels. The clean-up route accepts the painted mask, runs the chain and returns one image. The pack resizes the result to the reference size before it becomes the job output.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Open `clean-up-core-inpaint-upai.json` in ComfyUI.
3. Pick `sd_xl_base_1.0.safetensors` in `SDXL CHECKPOINT`. The graph loads without it but the loader stays red.
4. Save the workflow once so UPAI exports it.
5. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Prompt`, `UPAI Mask`, `UPAI Output`, `UPAISettings` | 1 to 4, 11, 12 | `unplatform-ai-provider-node` |
| `CheckpointLoaderSimple`, `CLIPTextEncode`, `VAEEncodeForInpaint`, `KSampler`, `VAEDecode` | 5 to 10 | core |

No extra node pack is needed. The whole chain is core.

## Models

| File | Folder | Loader |
|---|---|---|
| `sd_xl_base_1.0.safetensors` | `models/checkpoints` | `CheckpointLoaderSimple` |

License: SDXL base 1.0, CreativeML Open RAIL++-M. Source: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0

## Why not LaMa

The file name on purpose is not `lama-*`. The dedicated inpaint pack `Acly/comfyui-inpaint-nodes` is GPL-3.0 (https://github.com/Acly/comfyui-inpaint-nodes/blob/main/LICENSE) and the license for the `big-lama.pt` weights it uses is not confirmed (https://github.com/Sanster/models/releases/download/add_big_lama/big-lama.pt). The LaMa code itself is Apache-2.0 (https://github.com/advimman/lama/blob/main/LICENSE), but a GPL pack plus weights with no confirmed license is not something this set redistributes, so this example stays on the core chain and the SDXL checkpoint.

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
| Mask mode | `single` |
| Mask image index | 1 |
| Mask required | on |
| UPAI Output `mask_output` | off |
| Seed | 0, fixed, or from UPAI Settings |

VRAM: 8 GB at 1K is an estimate. Time: 3 to 6 seconds per image on an 8 GB card is an estimate. Setup effort: one checkpoint, low, an estimate.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- The fill follows the prompt: this example sends an empty prompt so the region is rebuilt from nearby pixels.
- Mask is rejected: the mask must be mode `single`, `required` on, image index 1.
- Object stays: paint the whole object plus a margin, raise the inpaint grow value, or raise steps.
- Background looks invented: lower the inpaint grow value and keep the mask tight to the object.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.

