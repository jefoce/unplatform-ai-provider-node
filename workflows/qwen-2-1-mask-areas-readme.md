# Qwen 2.1 Mask Areas UPAI flow

## What it does

Masked image edit with one mask per area. `UPAI Image Ref 1` supplies the picture, `UPAI Mask` in areas mode returns the union of the area masks and one PNG per area. The mask node writes one line per area, `Area k: <text>`, and `StringConcatenate` joins those lines to the `UPAI Prompt` text. The joined string runs the positive Qwen edit encode. The negative encoder keeps only the negative field. `area_refs` is split into the three edit image slots, so area 1 to 3 can carry their own reference picture. The decoded result is composited back onto the original, so pixels outside the union stay untouched.

## Inputs

| Input | Node | Required |
|---|---|---|
| Prompt | `UPAI Prompt` | yes |
| Reference image | `UPAI Image Ref 1` | yes |
| Area masks | `UPAI Mask`, mode `areas` | yes, 1 to 8 areas |
| Area prompts | mask items, `prompt` field | no |
| Area references | image reference slots 2 and up | no |

Areas mode takes one PNG per area. Every mask must match the reference resolution and `image_index = 1`. An area with a mask and no prompt is still part of the union. An area with a prompt adds `Area k: <text>` after the global prompt. An area with no `ref_index` gets a black ref frame, which is the pack behavior.

This graph declares one image reference, so the three edit image slots receive black frames from `area_refs`. To use real area refs, add `UPAI Image Ref 2` and connect its `image` output into the model graph, then send `ref_index: 2` on an area. Only the first three area refs reach the encode. Areas past three still paint but do not supply a reference picture.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `ComfyUI-KJNodes`, Manager id `comfyui-kjnodes`, for `GrowMaskWithBlur`.
3. Open `qwen-2-1-mask-areas-upai.json` in ComfyUI.
4. Pick the three model files in the loaders. The graph loads without them but the loaders stay red.
5. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
6. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Prompt`, `UPAI Mask`, `UPAI Output`, `UPAISettings` | 1, 2, 3, 4, 19, 20 | `unplatform-ai-provider-node` |
| `UNETLoader`, `CLIPLoader`, `VAELoader`, `TextEncodeQwenImageEditPlus`, `KSampler`, `VAEDecode`, `ImageCompositeMasked`, `ImageFromBatch` | 6 to 13, 16 to 18 | core |
| `StringConcatenate` | 5 | core |
| `GrowMaskWithBlur` | 14 | `ComfyUI-KJNodes` |
| `InpaintModelConditioning` | 15 | core |

The missing `ComfyUI-KJNodes` pack does not stop the graph from opening. Node 14 shows red and the run stops until the pack is installed.

## Models

| File | Folder | Loader |
|---|---|---|
| `qwen_image_2.1_int8_convrot.safetensors` | `models/diffusion_models` | `UNETLoader` |
| `qwen3vl_8b_int8_convrot.safetensors` | `models/text_encoders` | `CLIPLoader`, type `qwen_image` |
| `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors` | `models/vae` | `VAELoader` |

The loader values are plain file names. Replace them with the files you have.

Licenses:

- `qwen_image_2.1_int8_convrot.safetensors`: Qwen Research License. Source: https://huggingface.co/Qwen/Qwen-Image-2.1
- `qwen3vl_8b_int8_convrot.safetensors`: Apache-2.0. Source: https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct
- `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors`: Qwen Research License. Source: https://huggingface.co/madebyollin/texture-fix-vae-for-qwen-image-2.1
- `Qwen-Image-Edit-2509`, an alternative edit checkpoint this graph does not load: Apache-2.0. Source: https://huggingface.co/Qwen/Qwen-Image-Edit-2509
- `ComfyUI-KJNodes` pack: GPL-3.0. Source: https://github.com/kijai/ComfyUI-KJNodes/blob/main/LICENSE

## Settings

| Control | Value |
|---|---|
| Steps | 20 |
| CFG | 2.5 |
| Sampler | `euler` |
| Scheduler | `simple` |
| Denoise | 1.0 |
| Mask feather, expand | 0 |
| Mask feather, blur radius | 4.0 |
| Inpaint noise mask | on |
| Area strength, bounds | 1.0, `default` |
| UPAI Output `mask_output` | off |
| Seed | 0, fixed, or from UPAI Settings |

The `StringConcatenate` delimiter is one space. The mask node already separates its own lines with newlines. Global text goes first, then `Area 1`, `Area 2` and so on.

VRAM: 12 GB at 1K is an estimate. Time: 4 to 8 seconds per image on a 12 GB card is an estimate. Setup effort: one extra pack install, low, an estimate.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- `MASK FEATHER` red: install `ComfyUI-KJNodes` and hard reload the tab.
- Areas ignored: check that `UPAI Mask` shows mode `areas` and that every mask is bound to image 1.
- Area text missing: an area with an empty `prompt` adds no line to the text prompt.
- Black area reference: the area has no `ref_index`, or the reference slot is not declared in the graph.
- Edit bleeds outside the union: raise the blur radius or lower CFG toward 2.0.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
