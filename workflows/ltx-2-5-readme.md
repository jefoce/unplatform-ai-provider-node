# LTX 2.5 UPAI flow

![LTX 2.5 workflow in ComfyUI](../docs/images/ltx-2-5-workflow.png)

## What it does

Three UPAI video models: `ltx-2-5` (text, start and end frame video), `ltx-2-5-extend` (extend a source video) and `ltx-2-5-upscale` (upscale a source video). The `ltx-2-5` graph has three paths selected by the optional start and end frames: text-to-video, image-to-video and first-last-frame video. Audio is generated and muxed into the final MP4 by UPAI Output.

To turn a model off and skip its nodes, see [Turn models off](../docs/user/build-a-workflow.md#turn-models-off).

## Modes

| Start | End | Mode |
|---|---|---|
| no | any | text-to-video |
| yes | no | image-to-video |
| yes | yes | first-last-frame video |

`UPAI StartFrame.present` and `UPAI EndFrame.present` drive lazy core `ComfySwitchNode` switches in the `PATH SELECT` group. Only the selected branch runs. Both frame inputs are optional. `UPAI EndFrame` without `UPAI StartFrame` still runs text-to-video by design.

## Extend

Model id `ltx-2-5-extend`, name `LTX 2.5 Extend`, kind `video`. Video reference 1 is the source. The last 3 seconds of the source are the reference window. The model generates up to 10 seconds of new video, default 5 seconds. Total output is source plus new. Audio continues from the source and new audio is appended. The source video is required.

The `EXTEND` group inlines the reference extender graph. It uses the same model, CLIP, video VAE, audio VAE and latent upscale files as `ltx-2-5`. No new model files.

Extend needs the `ComfyUI-KJNodes` pack, Manager id `comfyui-kjnodes`. It uses `GetImageRangeFromBatch`, `ImageBatchMulti`, `ImageResizeKJv2`, `GetImageSizeAndCount`, `LTXVAudioVideoMask`, `SimpleCalculatorKJ` and `INTConstant`.

Memory estimate: the same files as `ltx-2-5`. The peak is sampling the new segment, not the whole source. At 1080p and 5 s the estimate is 24.96 GiB, the same as the base flow, and it grows with the new duration. Use a 32 GB card, or 720p and a shorter extension on a smaller card.

## Upscale

Model id `ltx-2-5-upscale`, name `LTX 2.5 Upscale`, kind `video`. Video reference 1 is the source. The target is the longest edge, 720p (1280), 1080p (1920) or 4K (3840), default 1080p. Aspect ratio comes from the source. Audio passes through unchanged. The source video is required.

The `UPSCALE` group runs the Refine Details IC-LoRA through `LTXAddVideoICLoRAGuide` and `LTXVTiledFusionSampler`. It uses the same model, CLIP and video VAE files as `ltx-2-5`, plus `ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors`.

The Refine Details LoRA is applied at strength 1.0, with cfg 1 and the seed from UPAI Settings. Tiled fusion uses 1024x576 tiles, `overlap_frac` 0.5, `blend_var` 0.05 and `tile_frames` 97. The guide runs with streaming on and tiled encode off.

The 4K option targets a 3840 longest edge. Its label says 3840x2160, which keeps 2160 off the 32-pixel grid, so the pack ladder resolves the canvas as 3840x2176.

The Refine Details repo on Hugging Face is gated. Click Agree and Access before the workflow download works.

Upscale needs the `ComfyUI-LTXVideo` pack, Manager id `ComfyUI-LTXVideo`. It uses `LTXAddVideoICLoRAGuide`, `LTXVTiledFusionSampler` and `LTXVSpatioTemporalTiledVAEDecode`.

Memory estimate: the same files as `ltx-2-5` plus the Refine Details LoRA. Sampling runs over the source length at the target longest edge in 1024x576 tiles. At 1080p and 121 frames the estimate is 24.96 GiB and it grows with the source length and with the 4K target. Use a 32 GB card, or 720p on a smaller card.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Open `ltx-2-5-upai.json` in ComfyUI.
3. ComfyUI reads the download and install links from the workflow. Open the right-side Error tab and click Install for missing packs and Download for missing models. No copy-paste from this readme.
4. This flow uses no GGUF. All model files are auto-downloaded from the workflow.
5. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
6. Check `GET /upai/api/v1/health`.

The `ltx-2-5` graph uses core ComfyUI 0.43.0 LTX nodes only. Extend adds `ComfyUI-KJNodes`, upscale adds `ComfyUI-LTXVideo`. Install both through the ComfyUI Manager or the Error tab before opening those groups.

## Memory

Full speed means the largest phase fits in VRAM. Smaller cards run with offload to system RAM, slower. System RAM must hold the model files.

| Phase | Weights | Headroom | Total |
|---|---:|---:|---:|
| Text encode | 14.32 GiB | 0.50 GiB | 14.82 GiB |
| Sampling, 1080p, 121 frames | 20.96 GiB | 4.00 GiB | 24.96 GiB |
| Decode, VAEDecodeTiled | 1.69 GiB | 1.50 GiB | 3.19 GiB |

Full-speed VRAM: 32 GB card. System RAM: 48 GB.

| File | Size | Note |
|---|---:|---|
| `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors` | 20.03 GiB | estimate |
| `gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors` | 14.32 GiB | estimate |
| `ltx-2.5-video-vae-conv-bf16.safetensors` | 1.35 GiB | estimate |
| `ltx-2.5-audio-vae-bf16.safetensors` | 0.34 GiB | estimate |
| `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | 0.93 GiB | estimate |
| `ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors` | 2.8 GiB | estimate, not resident |

The upscaler runs in the sampling phase. The Refine Details LoRA patches the model and does not stay resident.

Low VRAM:

- In UPAI Settings, set `default_resolution` to `720p` (node id 1) and lower `duration_max`.
- On `VAEDecodeTiled` nodes 118, 222 and 328, set `tile_size` from 512 to 256 or 384, keep `overlap` 64, set `temporal_size` from 64 to 16 or 32, and keep `temporal_overlap` 8.
- The Refine Details LoRA does not add VRAM. Bypass it only to save time.
- The 4K target needs more VRAM. Use 1080p on a smaller card.
- Start ComfyUI with `--fast-disk` and `--cache-none`.
- If decode still runs out of memory, start ComfyUI with `--cpu-vae`. That moves `VAEDecodeTiled` and `LTXVAudioVAEDecode` to system RAM.

## Models

| File | Folder | Size | Note |
|---|---|---:|---|
| `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors` | `models/diffusion_models` | 20.03 GiB | auto |
| `gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors` | `models/text_encoders` | 14.32 GiB | auto |
| `ltx-2.5-video-vae-conv-bf16.safetensors` | `models/vae` | 1.35 GiB | auto |
| `ltx-2.5-audio-vae-bf16.safetensors` | `models/vae` | 0.34 GiB | auto |
| `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | `models/latent_upscale_models` | 0.93 GiB | auto |
| `ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors` | `models/loras` | 2.8 GiB | auto |

No GGUF file is used. The Refine Details LoRA is applied at strength 1.0. Its Hugging Face repo is gated: click Agree and Access before the workflow download works.

Licenses:

- `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors`, `ltx-2.5-video-vae-conv-bf16.safetensors`, `ltx-2.5-audio-vae-bf16.safetensors`, `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors`: Author: Lightricks. License: LTX-2.x Community License Agreement. Source: https://huggingface.co/Lightricks/LTX-2.5
- `gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors`: Author: Google. License: Apache-2.0. Source: https://huggingface.co/google/gemma-4-12B
- `ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors`: Author: Lightricks. License: LTX-2.x Community License. Source: https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Refine-Details (gated)
- `ComfyUI-KJNodes` pack: GPL-3.0. Source: https://github.com/kijai/ComfyUI-KJNodes/blob/main/LICENSE
- `ComfyUI-LTXVideo` pack: LTX-2 Community License. Source: https://github.com/Lightricks/ComfyUI-LTXVideo/blob/main/LICENSE

## Settings

| Control | Value |
|---|---|
| Sampling | two stages, 8 steps then 3 steps |
| CFG | 1 for video and audio |
| Sampler | `euler_ancestral` |
| Sigmas | manual lists |
| Stage 1 sigmas | `1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0` |
| Stage 2 sigmas | `0.85, 0.7250, 0.4219, 0.0` |
| fps | 24 |
| Frames | 121 at 5 s (`5 * 24 + 1`) |
| Duration | 1 to 5 s in 0.25 steps |
| Frame modulus | 8, offset 1 |
| Prompt budget | UPAI Prompt caps at 4000 characters |
| Negative prompt | not linked |

Stage 1 runs at half the final size and a 2x latent upscale returns the exact final size. UPAI Settings defaults are `1080p`, `16:9`, duration `5` and count `1`.

Final sizes sit on the 32-pixel grid. Stage 1 runs at half.

- 720p 16:9: 1280x736
- 720p 9:16: 736x1280
- 1080p 16:9: 1920x1088
- 1080p 9:16: 1088x1920

## Troubleshooting

- Unknown node type: update ComfyUI to 0.43.0 and install the unplatform pack.
- Model not found: filenames must match the table exactly, including the `conv` video VAE name.
- Out of memory: use 720p and a shorter duration.
- Silent video: confirm the audio VAE is present and the audio decode is connected.
- Start frame ignored: confirm `UPAI StartFrame` has an image, the switch uses its `present` output.
- Negative prompt has no effect: it is not linked on purpose.
- Weak motion or drift: write a longer descriptive paragraph and keep the camera move explicit.
