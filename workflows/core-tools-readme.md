# Core tools UPAI flow

Model-independent tools with confirmed permissive licenses. One group per model id. The `SHARED` group holds one UPAI Settings node.

| Model id | Role | Kind | Input | Output | VRAM |
|---|---|---|---|---|---|
| `core-upscale-image-7b` | `upscale` | image | 1 image | 1 image, SeedVR2 7B | 24 GB estimate |
| `core-upscale-image-3b` | `upscale` | image | 1 image | 1 image, SeedVR2 3B | 12 GB estimate |
| `core-upscale-video` | `upscale` | video | 1 video | 1 mp4, SeedVR2 3B | 24 GB estimate |
| `core-restore` | `restore` | image | 1 image | 1 image, SeedVR2 3B | 12 GB estimate |
| `core-remove-background` | `remove_background` | image | 1 image | 1 PNG with alpha and 1 mask | 8 GB estimate |
| `core-interpolate` | `interpolate` | video | 1 video | 1 mp4, FILM x2/x4/slow | 8 GB estimate |

VRAM numbers are estimates. They assume fp8 or fp16 weights and one 2K image or one 1080p video in a batch. Lower the SeedVR2 `resolution` or `batch_size` on smaller cards.

## `core-upscale-image-7b`

SeedVR2 7B image upscale with one required image reference.

| Setting | Value |
|---|---|
| DiT weights | `seedvr2_ema_7b_fp8_e4m3fn_mixed_block35_fp16.safetensors` |
| VAE weights | `ema_vae_fp16.safetensors` |
| Target | shortest edge 2048 |
| Batch | 1 |
| Seed | UPAI Settings `seed` |
| Color correction | `lab` |

Input: UPAI Image Ref 1, required.
Output: one image at the SeedVR2 target size, PNG.
VRAM: 24 GB estimate.

Pack: `numz/ComfyUI-SeedVR2_VideoUpscaler`, Apache-2.0, https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler/blob/main/LICENSE
Weights: Apache-2.0, https://huggingface.co/AInVFX/SeedVR2_comfyUI

## `core-upscale-image-3b`

Same graph as the 7B image tool with 3B weights.

| Setting | Value |
|---|---|
| DiT weights | `seedvr2_ema_3b_fp8_e4m3fn.safetensors` |
| VAE weights | `ema_vae_fp16.safetensors` |
| Target | shortest edge 2048 |
| Batch | 1 |
| Seed | UPAI Settings `seed` |
| Color correction | `lab` |

Input: UPAI Image Ref 1, required.
Output: one image at the SeedVR2 target size, PNG.
VRAM: 12 GB estimate.

Pack: `numz/ComfyUI-SeedVR2_VideoUpscaler`, Apache-2.0, https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler/blob/main/LICENSE
Weights: Apache-2.0, https://huggingface.co/numz/SeedVR2_comfyUI

## `core-upscale-video`

SeedVR2 3B video upscale with one required video reference.

| Setting | Value |
|---|---|
| DiT weights | `seedvr2_ema_3b_fp8_e4m3fn.safetensors` |
| VAE weights | `ema_vae_fp16.safetensors` |
| Target | shortest edge 1080 |
| Batch | 5 frames, uniform batch |
| Seed | UPAI Settings `seed` |
| Output fps | source fps from Get Video Components |
| Container | mp4, CRF 19 |

Input: UPAI Video Ref 1, required.
Output: one mp4. Source audio is passed through to the output mp4 when the input has audio.
VRAM: 24 GB estimate.

Pack: `numz/ComfyUI-SeedVR2_VideoUpscaler`, Apache-2.0, https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler/blob/main/LICENSE
Weights: Apache-2.0, https://huggingface.co/numz/SeedVR2_comfyUI

## `core-restore`

SeedVR2 3B as a detail restore with the UPAI Settings restore label.

| Setting | Value |
|---|---|
| DiT weights | `seedvr2_ema_3b_fp8_e4m3fn.safetensors` |
| VAE weights | `ema_vae_fp16.safetensors` |
| Target | shortest edge 1024 |
| Batch | 1 |
| Seed | UPAI Settings `seed` |
| Restore label | `Detail restore (SeedVR2)` |

SeedVR2 has no scale factor input. It resizes the shortest edge to `resolution`. This group sets 1024, so a 1024 px source gets a 1:1 pass. A larger source is reduced to a 1024 shortest edge.

Input: UPAI Image Ref 1, required.
Output: one restored image, PNG.
VRAM: 12 GB estimate.

Pack: `numz/ComfyUI-SeedVR2_VideoUpscaler`, Apache-2.0, https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler/blob/main/LICENSE
Weights: Apache-2.0, https://huggingface.co/numz/SeedVR2_comfyUI

## `core-remove-background`

BiRefNet HR matte at 2048 with one required image reference.

| Setting | Value |
|---|---|
| Model | `General-HR`, the pack maps it to `ZhengPeng7/BiRefNet_HR` |
| Device | `AUTO` |
| Dtype | `float16` |
| Matte size | width and height from UPAI Settings, 2K 1:1 = 2048x2048 |
| Upscale method | `bilinear` |
| Mask threshold | 0.0 |
| Output | PNG with alpha plus a mask file |

The UPAI Output `mask` input is connected. `mask_output` is true.

Input: UPAI Image Ref 1, required.
Output: one PNG with the alpha matte and one mask file.
VRAM: 8 GB estimate at 2048x2048.

Pack: `lldacing/ComfyUI_BiRefNet_ll`, MIT, https://github.com/lldacing/ComfyUI_BiRefNet_ll/blob/main/LICENSE
Weights: `ZhengPeng7/BiRefNet_HR`, MIT, https://huggingface.co/ZhengPeng7/BiRefNet_HR

## `core-interpolate`

FILM frame interpolation with one required video reference.

| Setting | Value |
|---|---|
| Checkpoint | `film_net_fp32.pt` |
| Mode | UPAI Tool Option `mode`, `x2`, `x4` or `slow`, default `x2` |
| Multiplier | `2` for `x2` and `slow`, `4` for `x4` |
| Cache clear | every 10 frames |
| Output fps | source fps x multiplier for `x2` and `x4`, source fps for `slow` |
| Container | mp4, CRF 19 |

The `mode` option drives String Compare, Switch and Math Expression nodes. `x2` doubles the frame rate and keeps the duration, `x4` quadruples the frame rate and keeps the duration, and `slow` adds 2x frames at the source frame rate for slow motion. The output fps comes from Get Video Components when a video is present, otherwise from the shared settings `fps`. Source audio is passed through to the output mp4 when the input has audio, and is not stretched to the new speed, keeping its original length.

Input: UPAI Video Ref 1, required.
Output: one mp4. `slow` has 2x frames at the source frame rate, `x2` and `x4` raise the frame rate.
VRAM: 8 GB estimate.

Pack: `Fannovel16/ComfyUI-Frame-Interpolation`, MIT, https://github.com/Fannovel16/ComfyUI-Frame-Interpolation/blob/main/LICENSE
Weights: `film_net_fp32.pt` from the pack GitHub release, FILM weights Apache-2.0, https://github.com/google-research/frame-interpolation

GIMM-VFI was rejected because it uses the S-Lab non-commercial license. GMFSS was dropped because its splatting ops import `cupy` and fail with `No module named 'cupy'` when cupy is not installed. FILM VFI uses plain PyTorch and needs no cupy. RIFE VFI in the same pack is MIT and also avoids cupy, but FILM is preferred.

## Shared settings

| Control | Value |
|---|---|
| Resolutions | `2K,4K` |
| Aspect ratios | `1:1,16:9,9:16` |
| Default resolution | `2K` |
| Default aspect ratio | `1:1` |
| Size override | `2K 1:1 = 2048x2048` |
| Duration | 1 to 10 s, default 5 s, step 0.5 |
| FPS | 48 |
| Frame rule | mod 1, add 0 |
| Count max | 1 |
| Test seed | 42 |
| Restore label | `Detail restore (SeedVR2)` |

The 2K 1:1 override drives the BiRefNet matte to 2048x2048. All other tools use their own fixed target sizes.

## Pack versions read

| Pack | Version | Commit read |
|---|---|---|
| `numz/ComfyUI-SeedVR2_VideoUpscaler` | 2.5.24 | `4490bd1f482e` |
| `lldacing/ComfyUI_BiRefNet_ll` | 1.1.4 | `5443a2aa16cf` |
| `Fannovel16/ComfyUI-Frame-Interpolation` | 1.0.11 | `26545cc2dd95` |

## Licenses

| Item | License | URL |
|---|---|---|
| SeedVR2 pack | Apache-2.0 | https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler/blob/main/LICENSE |
| SeedVR2 weights | Apache-2.0 | https://huggingface.co/numz/SeedVR2_comfyUI |
| SeedVR2 extra 7B weights | Apache-2.0 | https://huggingface.co/AInVFX/SeedVR2_comfyUI |
| BiRefNet_ll pack | MIT | https://github.com/lldacing/ComfyUI_BiRefNet_ll/blob/main/LICENSE |
| BiRefNet_HR weights | MIT | https://huggingface.co/ZhengPeng7/BiRefNet_HR |
| Frame-Interpolation pack | MIT | https://github.com/Fannovel16/ComfyUI-Frame-Interpolation/blob/main/LICENSE |
| FILM weights | Apache-2.0 | https://github.com/google-research/frame-interpolation |

No segment group is included. SAM 3.1 uses the Meta SAM License, which is not permissive.

## Notes

- The SeedVR2 device widgets are set to `cuda:0`. Change them to `mps` or `cpu` when that is the device you use.
- The workflow references model file names only. It contains no model files and no absolute paths.
- The SeedVR2 and BiRefNet loaders carry download links for the workflow error tab, while the Frame-Interpolation pack fetches its own FILM weights into `ckpts/film`, not `models`, so the models dialog does not offer them. The 7B mixed block35 file may need a manual download from the AInVFX repository.
