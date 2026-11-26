# MiniMax H3 Image UPAI flow

## What it does

One UPAI image workflow for MiniMax H3 Image. It ships two model ids, `minimax-h3-image` at 6 steps and `minimax-h3-image-fast` at 2 steps with the pDMD LoRA. Both do text-to-image when no reference is set and reference editing when one or more references are set. Output is a PNG.

To turn a model off and skip its nodes, see [Turn models off](../docs/user/build-a-workflow.md#turn-models-off).

The video presets `minimax-h3`, `minimax-h3-fast` and `minimax-h3-extend` live in `minimax-h3-upai.json`. See [minimax-h3-readme.md](minimax-h3-readme.md).

## Modes

| Model id | Mode | Steps | LoRA |
|---|---|---:|---|
| `minimax-h3-image` | text-to-image with no refs, edit with 1 to 16 refs | 6 | none |
| `minimax-h3-image-fast` | same as `minimax-h3-image` | 2 | `minimax_h3_pdmd_2nfe_comfyui.safetensors`, strength 1.0 |

No refs means text-to-image. One or more refs means an edit. Picture 1 is the edit canvas. Pictures 2 to 16 are references. There is no mask, depth or control input. Pose Studio is optional, not required.

## Inputs

| Input | Required | Notes |
|---|---|---|
| Prompt | yes | up to 8000 characters |
| Image ref 1 | no | edit canvas when set |
| Image refs 2 to 16 | no | reference pictures |

## Settings

| Control | Value |
|---|---|
| Steps | 6 for `minimax-h3-image`, 2 for `minimax-h3-image-fast` |
| CFG | 1 |
| Sampler | `euler` |
| Scheduler | `simple` |
| Denoise | 1 |
| LoRA | none for `minimax-h3-image`, `minimax_h3_pdmd_2nfe_comfyui.safetensors` at strength 1.0 for `minimax-h3-image-fast` |
| Default size | 4MP at 1:1 |
| Resolutions | 4MP, 8MP, 16MP |
| Aspect ratios | 1:1, 4:3, 3:4, 3:2, 2:3, 16:9, 9:16, 21:9 |
| Negative prompt | none |

Raise the fast preset to 3 or 4 steps if quality drops. Both presets share the same prompt, references and sizes.

These values were checked against the graph and already matched. The base preset matches the official MiniMax-H3-Image template: 6 steps, `euler`, `simple`, CFG 1. Source: https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_minimax_h3_image_t2i.json

## License

MiniMax H3 Image license excludes use in the US, EU, UK and South Korea. Check the license before use.

The license defines the Excluded Territories as: "'Excluded Territories' means the European Union, the United Kingdom, the Republic of Korea and the United States of America." Full text: https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE

## Models

| File | Folder | Size | Note |
|---|---|---:|---|
| `minimax_h3_image_pruned_int8_convrot.safetensors` | `models/diffusion_models` | 19.54 GiB | auto |
| `minimax_h3_image_vae_fp16.safetensors` | `models/vae` | 1.09 GiB | auto |
| `qwen3vl_32b_minimax_h3_int8_convrot.safetensors` | `models/text_encoders` | 25.28 GiB | auto, shared with the video presets |
| `minimax_h3_pdmd_2nfe_comfyui.safetensors` | `models/loras` | 1.82 GiB | auto, fast preset |
| `qwen3.5_9b_w4a8_gptq.safetensors` | `models/text_encoders` | 6.84 GiB | optional prompt helper |

No GGUF file is used. The workflow reads the download links.

Links:

- Image UNET: https://huggingface.co/Comfy-Org/MiniMax-H3-Image/resolve/main/diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors
- Image VAE: https://huggingface.co/Comfy-Org/MiniMax-H3-Image/resolve/main/vae/minimax_h3_image_vae_fp16.safetensors
- Shared text encoder: https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors
- pDMD LoRA: https://huggingface.co/akhaliq/minimax-h3-image-pdmd-2step/resolve/main/minimax_h3_pdmd_2nfe_comfyui.safetensors
- Optional Qwen3.5 9B prompt helper: https://huggingface.co/Comfy-Org/Qwen3.5/resolve/main/text_encoders/qwen3.5_9b_w4a8_gptq.safetensors

Credits:

- `minimax_h3_image_pruned_int8_convrot.safetensors`, `minimax_h3_image_vae_fp16.safetensors`: Author: MiniMaxAI. Repack: Comfy-Org. License: MiniMax H3 Image Community License Agreement. Source: https://huggingface.co/MiniMaxAI/MiniMax-H3-Image
- `qwen3vl_32b_minimax_h3_int8_convrot.safetensors`: Author: MiniMaxAI. The H3 encoder uses the full Qwen3-VL-32B weights, base model by Qwen. Repack: Comfy-Org. License: MiniMax H3 Community License Agreement. Source: https://huggingface.co/MiniMaxAI/MiniMax-H3
- `minimax_h3_pdmd_2nfe_comfyui.safetensors`: Original pDMD 2-NFE LoRA: pdmd2026/pdmd_2NFE_lora. ComfyUI conversion: Iwannapose/minimax_h3_pdmd_2nfe_comfyui. License: Apache-2.0. The workflow downloads the akhaliq mirror, which states it copies the Iwannapose conversion. Source: https://huggingface.co/pdmd2026/pdmd_2NFE_lora and https://huggingface.co/Iwannapose/minimax_h3_pdmd_2nfe_comfyui
- `qwen3.5_9b_w4a8_gptq.safetensors`: Author: Qwen. Repack: Comfy-Org. License: Apache-2.0. Source: https://huggingface.co/Qwen/Qwen3.5-9B

## Memory

| Phase | Weights | Headroom | Total |
|---|---:|---:|---:|
| Text encode | 25.28 GiB | 0.50 GiB | 25.78 GiB |
| Sampling, 4MP | 19.54 GiB | 2.00 GiB | 21.54 GiB |
| Decode | 1.09 GiB | 0.00 GiB | 1.09 GiB |

These are estimates. Use a 32 GB card and 64 GB system RAM. The sampling headroom grows with the resolution, so 8MP and 16MP are heavier than the 4MP estimate. The fast LoRA patches the model and does not stay resident.

## Quick start

1. Install ComfyUI 0.45.0 or newer for `MiniMaxH3ImageConditioning`, and the `unplatform-ai-provider-node` pack.
2. Open `minimax-h3-image-upai.json` in ComfyUI.
3. Open the right-side Error tab and click Install for missing packs and Download for missing models.
4. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
5. Check `GET /upai/api/v1/health`.

## Prompting

The image modes write one paragraph per prompt. Read [minimax-h3-skill.md](minimax-h3-skill.md) for the image prompt rules, reference tags and quality checks.

## Troubleshooting

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- Loader red: the H3 image file is missing from the listed folder.
- Out of memory: use 4MP or a lower resolution, use the fast preset, and close other GPU apps. The fast preset lowers steps, not model size.
- Fast preset quality drops: raise steps to 3 or 4.
- References ignored: set the image in a UPAI Image Ref node. Picture 1 is the edit canvas.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
