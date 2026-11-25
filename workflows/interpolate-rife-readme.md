# Interpolate RIFE UPAI flow

## What it does

Interpolates frames of one reference video with RIFE VFI. `UPAI Video Ref 1` supplies the clip, `GetVideoComponents` splits it into frames, `RIFE VFI` inserts frames and `UPAI Output` writes a new video at the computed frame rate. The UPAI Model role is `interpolate`. `UPAI Tool Option` adds a `Mode` control with the choices `x2`, `x4` and `slow`. The tool edits the `multiplier` input of `RIFE VFI` through core string compare and switch nodes.

Expected frame rate: `x2` doubles the frame rate and keeps the duration, `x4` quadruples it, `slow` inserts one frame between each pair and keeps the source frame rate so playback runs at half speed.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference video | `UPAI Video Ref 1` | yes |
| Mode | `UPAI Tool Option` named `mode` | no, defaults to `x2` |

No prompt and no mask input. The output is silent. The audio stream of the reference is not carried through.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `ComfyUI-Frame-Interpolation` from https://github.com/Fannovel16/ComfyUI-Frame-Interpolation or the ComfyUI Manager.
3. Put the RIFE weight in `custom_nodes/ComfyUI-Frame-Interpolation/ckpts/rife`.
4. Open `interpolate-rife-upai.json` in ComfyUI.
5. Leave `ckpt_name` at `rife49.pth` or pick another RIFE file the pack lists.
6. Restart ComfyUI after installing the pack. Save the workflow once so UPAI exports it.
7. Check `GET /upai/api/v1/health`.

The graph opens without the RIFE pack. Node 5 shows red and the run stops until the pack is installed.

## Nodes

| Node | Id | Class | Pack |
|---|---|---|---|
| `UPAI Model` | 1 | `UPAIModel`, role `interpolate` | `unplatform-ai-provider-node` |
| `UPAI Settings` | 2 | `UPAISettings` | `unplatform-ai-provider-node` |
| `Video Ref 1` | 3 | `UPAIVideoRef`, index 1 | `unplatform-ai-provider-node` |
| `Video to Frames` | 4 | `GetVideoComponents` | ComfyUI core |
| `RIFE VFI` | 5 | `RIFE_VFI` | `ComfyUI-Frame-Interpolation` |
| `Mode` | 6 | `UPAIToolOption`, kind `choice` | `unplatform-ai-provider-node` |
| `Mode x4` | 7 | `StringCompare` | ComfyUI core |
| `Mode slow` | 8 | `StringCompare` | ComfyUI core |
| `Multiplier 2` | 9 | `PrimitiveInt` | ComfyUI core |
| `Multiplier 4` | 10 | `PrimitiveInt` | ComfyUI core |
| `Multiplier` | 11 | `ComfySwitchNode` | ComfyUI core |
| `FPS x Speed` | 12 | `ComfyMathExpression` | ComfyUI core |
| `Output FPS` | 13 | `ComfySwitchNode` | ComfyUI core |
| `UPAI Output` | 14 | `UPAIOutput` | `unplatform-ai-provider-node` |
| `Base FPS` | 15 | `ComfySwitchNode` | ComfyUI core |

`ComfySwitchNode` is marked experimental in ComfyUI. A future ComfyUI release may rename it.

## Packs and licenses

| Pack | License | Source |
|---|---|---|
| ComfyUI core | GPL-3.0 | https://github.com/comfyanonymous/ComfyUI/blob/master/LICENSE |
| `ComfyUI-Frame-Interpolation` | MIT, https://github.com/Fannovel16/ComfyUI-Frame-Interpolation/blob/main/LICENSE | https://github.com/Fannovel16/ComfyUI-Frame-Interpolation |

`Practical-RIFE` code is MIT, https://github.com/hzwer/Practical-RIFE/blob/main/LICENSE, and its README states the weights carry the same MIT license.

## Models

| File | Folder | Loader |
|---|---|---|
| `rife49.pth` | `custom_nodes/ComfyUI-Frame-Interpolation/ckpts/rife` | `RIFE_VFI` |

`rife49.pth` is the default. Other RIFE files in the pack list, such as `rife47.pth` and `rife426.pth`, load through the same node.

License: Practical-RIFE weights MIT. Source: https://github.com/hzwer/Practical-RIFE

## Settings

| Control | Value |
|---|---|
| Mode | `x2`, `x4` or `slow`, default `x2` |
| `ckpt_name` | `rife49.pth` |
| `clear_cache_after_n_frames` | 10 |
| `fast_mode` | on |
| `ensemble` | on |
| `scale_factor` | 1.0 |
| `dtype` | `float32` |
| `torch_compile` | off |
| `batch_size` | 1 |
| Output fps | computed from the source frame rate and the mode |

The `UPAI Settings` node is required by the export. Its `fps` value is the fallback used only when no video reference is present. Real runs read the frame rate from the reference through node 15. The resolution labels do not resize the clip, the output keeps the source size and the labels only satisfy the video export rules.

`slow` runs `RIFE VFI` with multiplier 2 and keeps the source frame rate, so the clip lasts twice as long. `x2` and `x4` keep the duration. The output is silent in every mode.

VRAM: 8 GB is an estimate at 1080p with `batch_size` 1. Longer clips do not raise VRAM because the clear cache setting releases frames.

## Troubleshooting

- `RIFE VFI` red or missing: install `ComfyUI-Frame-Interpolation` and restart ComfyUI.
- Loader red with the pack installed: the weight file is not in the pack checkpoint folder or the name does not match.
- Mode does nothing: the `mode` output of node 6 must reach nodes 7 and 8. A renamed tool option breaks the compare nodes.
- Output frame rate wrong: check that node 3 reports a frame rate. Node 15 falls back to the settings value when no reference is present.
- Output is silent: the reference audio is not connected. Add an audio path only when the mode keeps the duration.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
