# Image Upscale UPAI flow

## What it does

Upscales one reference image with an ESRGAN class upscale model. `UPAI Image Ref 1` supplies the picture, `UpscaleModelLoader` loads the weights, `ImageUpscaleWithModel` runs them and `UPAI Output` returns the larger image. No prompt is used. The UPAI Model role is `upscale`.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference image | `UPAI Image Ref 1` | yes |

The output keeps the reference aspect ratio. A 4x model turns 1024 pixels into 4096 pixels on the long edge.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Open `image-upscale-upai.json` in ComfyUI.
3. Put your upscale model in `models/upscale_models` and pick it in `UPSCALE MODEL`.
4. Restart ComfyUI after a pack update. Save the workflow once so UPAI exports it.
5. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Output`, `UPAISettings` | 1, 2, 5, 6 | `unplatform-ai-provider-node` |
| `UpscaleModelLoader`, `ImageUpscaleWithModel` | 3, 4 | core |

No custom node pack is required.

## Models

| File | Folder | Loader |
|---|---|---|
| `RealESRGAN_x4plus.pth` | `models/upscale_models` | `UpscaleModelLoader` |

The loader value is a plain file name and the default of this graph. Replace it with the upscale model you have. The factor is a property of the file, the graph has no scale widget.

License: `RealESRGAN_x4plus.pth`: BSD-3-Clause. Source: https://github.com/xinntao/Real-ESRGAN

## Settings

| Control | Value |
|---|---|
| UPAI Model role | `upscale` |
| UPAI Output format | `png` |
| UPAI Output `mask_output` | off |
| Seed | not used |

PNG keeps the full detail. `jpg` and `webp` cut quality at 4x sizes. The `UPAI Settings` node 6 is required by the export and its size labels do not change the output, the upscale follows the reference size.

VRAM: 4 GB is an estimate for a 4x run on a 1K input. Tiled upscalers need less.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- `UPSCALE MODEL` red: the file is not in `models/upscale_models`.
- Out of memory: upscale in steps, or use a lighter 2x model.
- Output larger than expected: the factor comes from the model file, not from the graph.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
