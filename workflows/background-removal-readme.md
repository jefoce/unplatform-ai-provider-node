# Background Removal UPAI flow

## What it does

Removes the background from one reference image with BiRefNet. `UPAI Image Ref 1` supplies the picture. `LoadRembgByBiRefNetModel` loads the weights, `RembgByBiRefNet` returns a cutout with alpha and the matching mask. `UPAI Output` writes the cutout and, because `mask_output` is on, the mask next to it. The mask is also wired to the `mask` input of `UPAI Output`, so the app can show and download it.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference image | `UPAI Image Ref 1` | yes |

No prompt and no mask input. The mask comes from the model.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install the BiRefNet pack `ComfyUI_BiRefNet_ll` by lldacing, from https://github.com/lldacing/ComfyUI_BiRefNet_ll or the ComfyUI Manager.
3. Put the BiRefNet weights in `models/BiRefNet`.
4. Open `background-removal-upai.json` in ComfyUI.
5. Pick the weight file in node 3. The default value is `General.safetensors`.
6. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
7. Check `GET /upai/api/v1/health`.

The graph opens without the BiRefNet pack. Nodes 3 and 4 show red and the run stops until the pack is installed.

## Nodes

| Node | Id | Class | Pack |
|---|---|---|---|
| `UPAI Model` | 1 | `UPAIModel`, role `remove_background` | `unplatform-ai-provider-node` |
| `Image Ref 1` | 2 | `UPAIImageRef`, index 1 | `unplatform-ai-provider-node` |
| `BIREFNET MODEL` | 3 | `LoadRembgByBiRefNetModel` | `ComfyUI_BiRefNet_ll` |
| `BIREFNET REMOVE BACKGROUND` | 4 | `RembgByBiRefNet` | `ComfyUI_BiRefNet_ll` |
| `UPAI Output` | 5 | `UPAIOutput` | `unplatform-ai-provider-node` |
| `UPAI Settings` | 6 | `UPAISettings` | `unplatform-ai-provider-node` |

Pack name `ComfyUI_BiRefNet_ll`, author lldacing, license MIT. Node names `LoadRembgByBiRefNetModel` and `RembgByBiRefNet`.

The pack needs `numpy`, `opencv-python` and `timm`. Install it through the ComfyUI Manager, which resolves the dependencies.

## Models

| File | Folder | Loader |
|---|---|---|
| `General.safetensors` | `models/BiRefNet` | `LoadRembgByBiRefNetModel` |

The loader value is a plain file name. Replace it with the weight file you have. Other BiRefNet weights work, including the lighter `General-Lite.safetensors`.

License:

- BiRefNet weights: License: MIT. Source: https://huggingface.co/ZhengPeng7/BiRefNet
- `ComfyUI_BiRefNet_ll` pack: License: MIT. Source: https://github.com/lldacing/ComfyUI_BiRefNet_ll

## Settings

| Control | Value |
|---|---|
| Model | `General.safetensors` |
| Device | `AUTO` |
| Use weight | off |
| Dtype | `float32` |
| Output format | `png`, keeps alpha |
| UPAI Output `mask_output` | on |
| UPAI Output `mask` input | connected to node 4 |

The `UPAI Settings` node 6 is required by the export and its size labels do not change the output, the cutout follows the reference size.

`float16` halves the weight memory. `AUTO` runs on the GPU when one is available. Node 3 is the loader and node 4 does the removal, so a rerun with the same model stays cached.

Hard edges on hair and fur: use `General-HR.safetensors` or `Matting.safetensors` from the same pack. Both keep the same node layout.

VRAM: 4 GB is an estimate for the general weights at 1 megapixel.

## Troubleshooting

- `BIREFNET MODEL` or `BIREFNET REMOVE BACKGROUND` red or missing: install `ComfyUI_BiRefNet_ll` and restart ComfyUI.
- Loader red with the pack installed: the weight file is not in `models/BiRefNet` or the name does not match.
- Mask is empty: some weights need `float32`. Leave dtype at `float32` first.
- Edges look cut: switch to a matting weight or run the mask through a blur before use.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
