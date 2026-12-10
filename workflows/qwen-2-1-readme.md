Qwen-Image 2.1 weights are under the Qwen Research License, non-commercial use only.

# Qwen 2.1 UPAI flow

![Qwen 2.1 workflow in ComfyUI](../docs/images/qwen-2-1-workflow.png)

One UPAI image workflow for Qwen Image 2.1 with seven model ids. Every model id has its own group. `SHARED` holds the text encoder, VAE and reference gates used by several models. Each model keeps its own diffusion loader, LoRA wiring, UPAI Settings, UPAI Model and UPAI Output.

To turn a model off and skip its nodes, see [Turn models off](../docs/user/build-a-workflow.md#turn-models-off).

**Models and files.**

| File | Folder | Note |
|---|---|---|
| `qwen3vl_8b_int8_convrot.safetensors` | `models/text_encoders` | auto |
| `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors` | `models/vae` | auto |
| `qwen_image_2.1_int8_convrot.safetensors` | `models/diffusion_models` | auto |
| `qwen-image-2.1-fix-1.0-comfy.safetensors` | `models/loras` | auto |
| `lenovo_qwen21.safetensors` | `models/loras` | auto |
| `bfs_head_v1.1_qwen_2.1.safetensors` | `models/loras` | auto |
| `bfs_body_swap_v1.0_qwen_2.1.safetensors` | `models/loras` | auto |
| `qwen-image-2.1-outpaint-v2.safetensors` | `models/loras` | auto, 152 MiB |
| `Qwen-Image-2.1-Object-Remover-Bbox-turbo-4000.safetensors` | `models/loras` | auto |
| `Qwen-Image-2.1-Object-Mover-Bbox-turbo-4000.safetensors` | `models/loras` | auto |

No GGUF file is used. There is no fp8 or lite variant.

**Settings.**

All models decode through `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors`. The sampler is `euler` and the scheduler is `simple` for every model.

| Model id | Steps | CFG | Sampler | Scheduler | LoRA |
|---|---:|---:|---|---|---|
| `qwen-2-1` | 25 | 1 | `euler` | `simple` | `qwen-image-2.1-fix-1.0-comfy` with no refs, `lenovo_qwen21` with any ref |
| `qwen-2-1-head-swap` | 25 | 1 | `euler` | `simple` | `bfs_head_v1.1_qwen_2.1` |
| `qwen-2-1-body-swap` | 25 | 1 | `euler` | `simple` | `bfs_body_swap_v1.0_qwen_2.1` |
| `qwen-2-1-outpaint` | 25 | 1 | `euler` | `simple` | `qwen-image-2.1-outpaint-v2` |
| `qwen-2-1-mask-areas` | 25 | 1 | `euler` | `simple` | none |
| `qwen-2-1-object-remover` | 8 | 1 | `euler` | `simple` | `Qwen-Image-2.1-Object-Remover-Bbox-turbo-4000` turbo LoRA |
| `qwen-2-1-object-mover` | 8 | 1 | `euler` | `simple` | `Qwen-Image-2.1-Object-Mover-Bbox-turbo-4000` turbo LoRA |

**Licenses.**

- `qwen3vl_8b_int8_convrot.safetensors`: Apache-2.0. Source: https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct
- `texture_fix_vae_for_qwen_image_2.1_bf16.safetensors`: Qwen Research License. Source: https://huggingface.co/madebyollin/texture-fix-vae-for-qwen-image-2.1
- `qwen_image_2.1_int8_convrot.safetensors`: Qwen Research License. Source: https://huggingface.co/Qwen/Qwen-Image-2.1
- `qwen-image-2.1-fix-1.0-comfy.safetensors`: not stated on the model card. Source: https://huggingface.co/e-n-v-y/Qwen-Image-2.1-Fix
- `lenovo_qwen21.safetensors`: Apache-2.0. Source: https://huggingface.co/Danrisi/Lenovo_Qwen
- `bfs_head_v1.1_qwen_2.1.safetensors` and `bfs_body_swap_v1.0_qwen_2.1.safetensors`: MIT. Source: https://huggingface.co/Alissonerdx/BFS-Best-Face-Swap
- `qwen-image-2.1-outpaint-v2.safetensors`: Author ausboss, Qwen Research License. Source: https://huggingface.co/ausboss/Qwen-Image-2.1-Outpaint-LoRA
- `Qwen-Image-2.1-Object-Remover-Bbox-turbo-4000.safetensors` ([card](https://huggingface.co/prithivMLmods/Qwen-Image-2.1-Object-Remover-Bbox-turbo)) and `Qwen-Image-2.1-Object-Mover-Bbox-turbo-4000.safetensors` ([card](https://huggingface.co/prithivMLmods/Qwen-Image-2.1-Object-Mover-Bbox-turbo)): both defer to the Qwen-Image 2.1 license, qwen-research, non-commercial use only. Neither card states a fill or outline rule or a width, so the pack scales the source image to a 1 MP edit canvas and draws a 6 px outline in pure `#FF0000` there.
- `rgthree-comfy` pack: MIT. Source: https://github.com/rgthree/rgthree-comfy/blob/main/LICENSE
- `ComfyUI-KJNodes` pack: GPL-3.0. Source: https://github.com/kijai/ComfyUI-KJNodes/blob/main/LICENSE

`qwen-2-1-background-remover` is not in this file. The pack ships BiRefNet HR for that role, and the Qwen path cannot return RGBA without a separate keying step that is unverified.

**Quick start.**

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `rgthree-comfy` for the `REF LORAs`, `OBJECT LORA` and `MOVE LORA` loaders.
3. Install `ComfyUI-KJNodes`, Manager id `comfyui-kjnodes`, for `GrowMaskWithBlur` used by `qwen-2-1-mask-areas`.
4. Open `qwen-2-1-upai.json` in ComfyUI.
5. ComfyUI reads the download and install links from the workflow. Open the right-side Error tab and click Install for missing packs and Download for missing models.
6. Restart ComfyUI after installing a pack. Save the workflow once so UPAI exports it.
7. Check `GET /upai/api/v1/health`.

**Memory.** Full speed means the largest phase fits in VRAM. Smaller cards run with offload to system RAM, slower. System RAM must hold the model files.

| Phase | Weights | Headroom | Total |
|---|---:|---:|---:|
| Text encode | 8.71 GiB | 0.50 GiB | 9.21 GiB |
| Sampling, 1K | 6.76 GiB | 2.00 GiB | 8.76 GiB |
| Decode | 0.63 GiB | 0.00 GiB | 0.63 GiB |

Full-speed VRAM: 12 GB card. System RAM: 24 GB. These are estimates. LoRAs patch the model and do not stay resident. The object and mask-areas models load the same base files and have the same estimate. 2K and 4K need more sampling memory.

**Troubleshooting.**

- UPAI nodes missing: install `unplatform-ai-provider-node` and restart ComfyUI.
- `REF LORAs`, `OBJECT LORA` or `MOVE LORA` missing: install `rgthree-comfy` and restart.
- `MASK FEATHER` red: install `ComfyUI-KJNodes` and hard reload the tab.
- Loader red: the model file is in the wrong folder or missing.
- 4K slow or fails: use 2K and close other GPU apps.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.

## qwen-2-1

Text-to-image with no references, image edit with one to ten references. Role `generate`.

- Settings: 25 steps, CFG 1, `euler`, `simple`, denoise 1, default 1K at 1:1.
- Sizes: 512, 768, 1K, 1.5K, 2K and 4K across 1:1, 4:3, 3:4, 16:9, 9:16, 3:2 and 2:3.
- Prompt: UPAI Prompt, required, up to 2000 characters. No negative prompt.
- References: 0 to 10 image refs.
- LoRA switch: no refs loads `qwen-image-2.1-fix-1.0-comfy`, any ref loads the `REF LORAs` list with `lenovo_qwen21`. The ten reference gates drive the switch.
- 4K is experimental at 2x the 2K dimensions. Use 2K when 4K fails.
- License: Qwen Research License on the Qwen-Image 2.1 weights, non-commercial use only. The fix and ref LoRAs do not change that.

## qwen-2-1-head-swap

Head swap with exactly two references. Role `generate`.

- References: image 1 is the base scene, image 2 is the head and face.
- Settings: 25 steps, CFG 1, `euler`, `simple`, denoise 1.
- Aspect: `Auto`. The selected resolution sets the shorter edge, and the output aspect follows image 1.
- LoRA: `bfs_head_v1.1_qwen_2.1`.
- Prompt: none. The UPAI Prompt is ignored and the prompt is static in the graph.
- License: Qwen Research License on the Qwen-Image 2.1 weights, non-commercial use only. The MIT head LoRA does not change that.

## qwen-2-1-body-swap

Body swap with exactly two references. Role `generate`.

- References: image 1 is the base scene, image 2 is the body, clothing, shape and proportions.
- Settings: 25 steps, CFG 1, `euler`, `simple`, denoise 1.
- Aspect: `Auto`. The selected resolution sets the shorter edge, and the output aspect follows image 1.
- LoRA: `bfs_body_swap_v1.0_qwen_2.1`.
- Prompt: none. The UPAI Prompt is ignored and the prompt is static in the graph.
- License: Qwen Research License on the Qwen-Image 2.1 weights, non-commercial use only. The MIT body LoRA does not change that.

## qwen-2-1-outpaint

Extends one image to the selected resolution and aspect. Role `generate`.

- References: exactly 1, no prompt. The prompt is baked in: "Outpaint the image: replace the solid gray areas with a seamless continuation of the scene, keeping the existing picture unchanged."
- Resolution and aspect use the same lists as `qwen-2-1`. The selected resolution is the output resolution.
- The input image is centered on the target canvas. Pick a resolution larger than the input, a smaller resolution crops.
- The new area is padded with gray `#808080`. The original picture is stitched back with an 8 px feathered mask.
- Settings: 25 steps, CFG 1, `euler`, `simple`, denoise 1.
- LoRA: `qwen-image-2.1-outpaint-v2.safetensors`, 152 MiB. It reuses the base UNET and VAE.
- License: Qwen Research License on the Qwen-Image 2.1 weights and the outpaint LoRA, non-commercial use only.

## qwen-2-1-mask-areas

Masked image edit with one mask per area. Role `generate`.

- Prompt: UPAI Prompt, required, up to 2000 characters.
- References: UPAI Image Ref 1 is required and supplies the picture.
- Mask: UPAI Mask in `areas` mode, required, 1 to 8 areas, every mask bound to image 1. Area prompts are optional and add `Area k: <text>` after the global prompt through `StringConcatenate`.
- Area refs: `area_refs` feeds the first three edit image slots. Areas past three still paint but supply no reference picture.
- Settings: 25 steps, CFG 1, `euler`, `simple`, denoise 1, area strength 1.0, bounds `default`.
- Mask feather: expand 0, blur radius 4.0, inpaint noise mask on. The decoded result is composited back so pixels outside the union stay untouched.
- Packs: `ComfyUI-KJNodes` for `GrowMaskWithBlur`.
- License: Qwen Research License on the Qwen-Image 2.1 weights, non-commercial use only.

## qwen-2-1-object-remover

Removes one masked object. Mode `I2I + mask`. Role `generate`.

- References: exactly 1, required.
- Mask: UPAI Mask named `Object Mask`, `single` mode, required, bound to image 1, grow 0, blur 0.
- Operation: paint the mask over the object. The pack scales the source image to a 1 MP canvas with `lanczos`, scales the box mask to the same size, and draws a pure red `#FF0000` box around the mask with a 6 px outline there. The text encoder receives that boxed canvas as its image 1 and the plain VAE Encode receives it as its pixels.
- Back-composite: the boxed canvas runs through a plain VAE Encode with no latent mask. After decode the result is scaled with `lanczos` back to the original size, then composited into the original image inside the mask grown 16 px, then 4 px more, both `Grow Mask` with tapered corners, so pixels outside the mask stay unchanged.
- Prompt: none. The baked prompt removes the object and fills the area with the surrounding background.
- Settings: 8 steps, CFG 1, `euler`, `simple`, denoise 1.
- LoRA: `Qwen-Image-2.1-Object-Remover-Bbox-turbo-4000.safetensors` through `Power Lora Loader (rgthree)`, strength 1.0 on model and clip. Its turbo step count is 8.
- License: Qwen Research License on the Qwen-Image 2.1 weights and the remover LoRA, non-commercial use only.

## qwen-2-1-object-mover

Moves one masked object to another place in the same image. Role `generate`.

- References: exactly 1, required.
- Mask: UPAI Mask named `Move Mask`, `areas` mode, required, two areas. Area 1 is the object to move, area 2 is the target location.
- Operation: mark the object and the target with the two area masks. The pack scales the source image to a 1 MP canvas with `lanczos`, scales the box mask to the same size, and draws a pure red `#FF0000` box around each area with a 6 px outline there. The text encoder receives that boxed canvas as its image 1 and the plain VAE Encode receives it as its pixels.
- Back-composite: the boxed canvas runs through a plain VAE Encode with no latent mask. After decode the result is scaled with `lanczos` back to the original size, then composited into the original image inside the union of the two areas grown 16 px, then 4 px more, both `Grow Mask` with tapered corners, so pixels outside the areas stay unchanged.
- Prompt: none. The baked prompt moves the object in the first red box to the second red box and keeps the rest of the image unchanged.
- Settings: 8 steps, CFG 1, `euler`, `simple`, denoise 1.
- LoRA: `Qwen-Image-2.1-Object-Mover-Bbox-turbo-4000.safetensors` through `Power Lora Loader (rgthree)`, strength 1.0 on model and clip. Its turbo step count is 8.
- License: Qwen Research License on the Qwen-Image 2.1 weights and the mover LoRA, non-commercial use only.
