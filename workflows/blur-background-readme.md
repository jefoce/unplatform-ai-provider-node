# Blur Background UPAI flow

## What it does

Blurs the background of one reference image and keeps the subject sharp. `UPAI Image Ref 1` supplies the picture. `DepthAnythingV2Preprocessor` estimates a depth map, `ImageToMask` turns it into a mask, `InvertMask` selects the far side and `ImageCompositeMasked` lays the blurred copy over the original only where the mask is bright. `UPAI Output` returns the composite. The UPAI Model role is `blur_background`.

The whole chain uses core nodes for the mask and the composite. The only custom node is the depth preprocessor.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference image | `UPAI Image Ref 1` | yes |

No prompt and no mask input. The mask comes from the depth pass.

## Tool option

`UPAI Tool Option` node 9 is named `strength`, kind `number`, min 0, max 100, step 1, default 50, label `Strength`.

The core `Blur Image` node accepts a radius from 1 to 31, so the integer output feeds two core `Math Expression` nodes:

| Control | Expression |
|---|---|
| `blur_radius` | `max(1, min(31, round(a * 31 / 100)))` |
| `sigma` | `max(0.5, min(10, a / 10))` |

A strength of 0 still uses radius 1, the smallest value the Blur node accepts. A strength of 100 uses radius 31 and sigma 10. These limits are measured from the node schema.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `comfyui_controlnet_aux` by Fannovel16 from https://github.com/Fannovel16/comfyui_controlnet_aux or the ComfyUI Manager.
3. Open `blur-background-upai.json` in ComfyUI.
4. Pick `depth_anything_v2_vits.pth` in node 4. It is the Depth Anything V2 Small weight.
5. Save the workflow once so UPAI exports it.
6. Check `GET /upai/api/v1/health`.

The graph opens without the depth pack. Node 4 shows red and the run stops until the pack and the weight are present.

## Nodes

| Node | Id | Class | Pack |
|---|---|---|---|
| `UPAI Model` | 1 | `UPAIModel`, role `blur_background` | `unplatform-ai-provider-node` |
| `UPAI Settings` | 2 | `UPAISettings` | `unplatform-ai-provider-node` |
| `Image Ref 1` | 3 | `UPAIImageRef`, index 1 | `unplatform-ai-provider-node` |
| `Depth Anything V2 Small` | 4 | `DepthAnythingV2Preprocessor` | `comfyui_controlnet_aux` |
| `Depth to Mask` | 5 | `ImageToMask` | ComfyUI core |
| `Background Mask` | 6 | `InvertMask` | ComfyUI core |
| `Blur Image` | 7 | `ImageBlur` | ComfyUI core |
| `Composite` | 8 | `ImageCompositeMasked` | ComfyUI core |
| `Strength` | 9 | `UPAIToolOption` | `unplatform-ai-provider-node` |
| `Radius from Strength` | 10 | `ComfyMathExpression` | ComfyUI core |
| `Sigma from Strength` | 11 | `ComfyMathExpression` | ComfyUI core |
| `UPAI Output` | 12 | `UPAIOutput` | `unplatform-ai-provider-node` |

## Packs and licenses

| Pack | License | Source |
|---|---|---|
| `comfyui_controlnet_aux` | Apache-2.0 | https://github.com/Fannovel16/comfyui_controlnet_aux/blob/main/LICENSE.txt |
| ComfyUI core | GPL-3.0 | https://github.com/comfyanonymous/ComfyUI/blob/master/LICENSE |

## Models

| File | Folder | Loader |
|---|---|---|
| `depth_anything_v2_vits.pth` | `custom_nodes/comfyui_controlnet_aux/ckpts` | `DepthAnythingV2Preprocessor` |

The preprocessor reads its checkpoint folder from its own config. Pick the file in node 4. Only the Small weight is used.

License:

- Depth Anything V2 code: Apache-2.0, https://github.com/DepthAnything/Depth-Anything-V2/blob/main/LICENSE
- Depth Anything V2 Small weights: Apache-2.0, https://huggingface.co/depth-anything/Depth-Anything-V2-Small

The Small weights are the only variant this flow uses. The license stays Apache-2.0 for those weights.

## Settings

| Control | Value |
|---|---|
| Depth checkpoint | `depth_anything_v2_vits.pth` |
| Depth resolution | 1024 |
| Mask channel | `red` |
| Composite x and y | 0 |
| Composite resize source | off |
| UPAI Output format | `png` |
| `strength` | 50 |

The output keeps the reference size. The depth pass runs at 1024 pixels on the long edge and the mask is scaled back to the reference size by the composite.

The depth map is a soft gradient, so the composite already has a soft edge. No extra mask blur is in the graph.

VRAM: 4 GB is an estimate for the Small depth weight at 1024 pixels plus the two image passes.

## Troubleshooting

- Node 4 red or missing: install `comfyui_controlnet_aux` and restart ComfyUI.
- Node 4 red with the pack installed: the Small weight is not in the depth model folder.
- Subject edge is soft: lower `strength`, or raise the depth resolution to keep finer depth detail.
- Background still sharp: the depth map can read a busy background as near. Try a different reference.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
