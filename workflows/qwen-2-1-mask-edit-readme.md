# Qwen 2.1 Mask Edit UPAI flow

## What it does

Masked image edit with one reference image. `UPAI Image Ref 1` supplies the picture, `UPAI Mask 1` supplies the painted area. The mask is feathered, the reference becomes the inpaint latent and the sampler changes only the masked region. The decoded result is composited back onto the original, so pixels outside the mask stay untouched. `UPAI Output` returns one image.

## Inputs

| Input | Node | Required |
|---|---|---|
| Prompt | `UPAI Prompt` | yes |
| Reference image | `UPAI Image Ref 1` | yes |
| Mask | `UPAI Mask 1` | yes |

The mask is aligned by `image_index = 1`, the same slot as `UPAI Image Ref 1`. Draw it at the reference resolution. Painted areas are replaced, unpainted areas are kept.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `ComfyUI-KJNodes`, Manager id `comfyui-kjnodes`, for the `GrowMaskWithBlur` node.
3. Open `qwen-2-1-mask-edit-upai.json` in ComfyUI.
4. Pick the three model files in the loaders. The graph loads without them but the loaders stay red.
5. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
6. Check `GET /upai/api/v1/health`.

## Nodes

| Node | Id | Pack |
|---|---|---|
| `UPAIModel`, `UPAI Image Ref`, `UPAI Mask`, `UPAI Prompt`, `UPAI Output`, `UPAISettings` | 1, 2, 3, 4, 15, 16 | `unplatform-ai-provider-node` |
| `UNETLoader`, `CLIPLoader`, `VAELoader`, `TextEncodeQwenImageEditPlus`, `KSampler`, `VAEDecode` | 5, 6, 7, 8, 9, 12, 13 | core |
| `GrowMaskWithBlur` | 10 | `ComfyUI-KJNodes` |
| `InpaintModelConditioning` | 11 | core |
| `ImageCompositeMasked` | 14 | core |

The missing `ComfyUI-KJNodes` pack does not stop the graph from opening. Node 10 shows red and the run stops until the pack is installed.

## Models

| File | Folder | Loader |
|---|---|---|
| `qwen_image_2.1_int8_convrot.safetensors` | `models/diffusion_models` | `UNETLoader` |
| `qwen3vl_8b_int8_convrot.safetensors` | `models/text_encoders` | `CLIPLoader`, type `qwen_image` |
| `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors` | `models/vae` | `VAELoader` |

The loader values are plain file names. Replace them with the files you have.

Licenses:

- `qwen_image_2.1_int8_convrot.safetensors`: License: Qwen Research License. Source: https://huggingface.co/Qwen/Qwen-Image-2.1
- `qwen3vl_8b_int8_convrot.safetensors`: License: Apache-2.0. Source: https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct
- `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors`: License: Qwen Research License. Source: https://huggingface.co/madebyollin/texture-fix-vae-for-qwen-image-2.1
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
| UPAI Output `mask_output` | off |
| Seed | 0, fixed, or from UPAI Settings |

CFG above 1 uses the negative encode. The negative branch takes `UPAI Prompt` negative and no image. Raise CFG for stronger prompt adherence, lower it toward 1.0 for a closer copy of the reference. Seed comes from the `UPAI Settings` node 16. Its resolution and aspect labels do not change the output, the edit runs at the reference size. To pin one seed, unlink node 16 and type the value in `SAMPLE`.

VRAM: 12 GB at this size is an estimate. Lower it with a smaller quant of the same model.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- `MASK FEATHER` red: install `ComfyUI-KJNodes` and hard reload the tab.
- `TextEncodeQwenImageEditPlus` missing: update ComfyUI, the node ships with Qwen image support.
- Mask does nothing: check that both `UPAI Mask 1` and `UPAI Image Ref 1` use slot 1, and that the mask was painted at the reference resolution.
- Edit bleeds outside the mask: raise the blur radius or lower CFG toward 2.0.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
