# Restore Faces UPAI flow

## What it does

Restores faces in one reference image with GFPGAN. `UPAI Image Ref 1` supplies the picture, `GFPGANRestorer` runs the model and `UPAI Output` returns the restored image. The UPAI Model role is `restore` and `UPAI Settings` sets `restore_label` to `Faces (GFPGAN)`. No prompt is used.

The graph keeps the reference size. Faces are detected, restored and pasted back, so the rest of the picture is unchanged.

CodeFormer (S-Lab 1.0, non-commercial, https://github.com/sczhou/CodeFormer/blob/master/LICENSE) is not in this graph.

## Inputs

| Input | Node | Required |
|---|---|---|
| Reference image | `UPAI Image Ref 1` | yes |

One image with at least one visible face. No prompt and no mask input.

## Quick start

1. Install ComfyUI 0.43.0 or newer and the `unplatform-ai-provider-node` pack.
2. Install `comfyui_gfpgan` from https://github.com/comfyorg/comfyui_gfpgan through the ComfyUI Manager.
3. Restart ComfyUI.
4. Open `restore-faces-upai.json`.
5. Pick `GFPGANv1.4.pth` in the `GFPGAN Face Restore` node. It is the default.
6. Save the workflow once so UPAI exports it.
7. Check `GET /upai/api/v1/health`.

The graph opens without the pack. The `GFPGAN Face Restore` node shows red and the run stops until the pack is installed.

## Nodes

| Node | Id | Class | Pack |
|---|---|---|---|
| `UPAI Model` | 1 | `UPAIModel`, role `restore` | `unplatform-ai-provider-node` |
| `UPAI Settings` | 2 | `UPAISettings`, `restore_label` `Faces (GFPGAN)` | `unplatform-ai-provider-node` |
| `Image Ref 1` | 3 | `UPAIImageRef`, index 1, required | `unplatform-ai-provider-node` |
| `GFPGAN Face Restore` | 4 | `GFPGANRestorer` | `comfyui_gfpgan` |
| `UPAI Output` | 5 | `UPAIOutput` | `unplatform-ai-provider-node` |

## Packs and licenses

| Item | License | Source |
|---|---|---|
| `comfyui_gfpgan` | Apache-2.0, https://github.com/comfyorg/comfyui_gfpgan/blob/main/LICENSE | https://github.com/comfyorg/comfyui_gfpgan |
| GFPGAN code and v1.3 and v1.4 weights | Apache-2.0, https://github.com/TencentARC/GFPGAN/blob/master/LICENSE | https://github.com/TencentARC/GFPGAN |

## Models

| File | Folder | Loader |
|---|---|---|
| `GFPGANv1.4.pth` | `models/face_restoration` | `GFPGANRestorer` |

The loader value is a plain file name. The pack reads the chosen restoration weight from `models/face_restoration`.

The pack also uses facexlib weights in `models/face_detection`: `detection_Resnet50_Final.pth` and `parsing_parsenet.pth`. License: MIT per the facexlib README, https://github.com/xinntao/facexlib. Detection source: https://github.com/biubug6/Pytorch_Retinaface. Parsing source: https://github.com/zllrunning/face-parsing.PyTorch.

License: GFPGAN v1.3 and v1.4 weights are Apache-2.0, https://github.com/TencentARC/GFPGAN/blob/master/LICENSE. Source: https://github.com/TencentARC/GFPGAN.

## Settings

| Control | Value |
|---|---|
| `UPAI Settings` `restore_label` | `Faces (GFPGAN)` |
| `UPAI Settings` `restore_description` | `Restores faces with GFPGAN v1.4.` |
| `GFPGANRestorer` `model_name` | `GFPGANv1.4.pth` |
| `UPAI Output` format | `png` |
| `UPAI Output` fps input | from `UPAI Settings` fps |

The `UPAI Settings` size labels do not resize the output. The restored image follows the reference size. `fps` is inert for an image tool and only keeps the export valid.

VRAM: 4 GB is an estimate for one image at 1 megapixel. GFPGAN loads the whole picture and the detector at once, so a large source needs more.

## Troubleshooting

- `GFPGAN Face Restore` red or missing: install `comfyui_gfpgan` and restart ComfyUI.
- Weights missing: place `GFPGANv1.4.pth` in `models/face_restoration`.
- No face found: the node returns the input unchanged. Check the detector weights in `models/face_detection`.
- Over-smoothed skin: lower the reference resolution before the run. GFPGAN has no weight slider in this graph.
- Health check: `curl http://127.0.0.1:8188/upai/api/v1/health`.
