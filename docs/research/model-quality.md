# Model quality study

Graph settings checked against current model templates and community sources.

## LTX 2.5

| Field | Current | Recommended | Source | Decision |
| --- | --- | --- | --- | --- |
| Upscale detailer | `ltx-2-19b-ic-lora-detailer` on an LTX-2 adapter | Refine Details IC-LoRA with `LTXVTiledFusionSampler` | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md), [wiki](https://comfyui-wiki.com/en/news/2026-09-29-ltx-2-5-native-resolution) | applied, current pipeline |
| `tile_size` | n/a | 1024x576 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| `overlap_frac` | n/a | 0.5 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| `blend_var` | n/a | 0.05 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| `tile_frames` | n/a | 97 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| Streaming | off | on | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| Tiled encode | on | off | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| CFG | n/a | 1 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| Refine steps | n/a | 3 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | applied |
| 4K target | n/a | 3840x2176 | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md), [wiki](https://comfyui-wiki.com/en/news/2026-09-29-ltx-2-5-native-resolution) | applied |
| 4K size swap | 3840x2176 | 3840x2160 estimate | [Lightricks](https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.5/README.md) | GPU test, compare 3840x2160 against 3840x2176 |

## MiniMax H3

| Field | Current | Recommended | Source | Decision |
| --- | --- | --- | --- | --- |
| Sampler | res_multistep simple | res_multistep simple | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Steps | 20 | 20 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| CFG | 1 | 1 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Video shift | 12 | 12 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Audio shift | 3 | 3 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| FPS | 24 | 24 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Frame grid | 17n+5 | 17n+5 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Base resolution | 1344x768 | 1344x768 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Fast steps | 8 | 8 | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | applied, matches source |
| Regenerate-2K stage | n/a | 2K regen pass | [seedance](https://www.seedance.tv/blog/best-minimax-h3-settings), [virse](https://www.virse.ai/blog/best-minimax-h3-workflow) | rejected, no open weights graph confirmed |

## MiniMax H3 Image

| Field | Current | Recommended | Source | Decision |
| --- | --- | --- | --- | --- |
| Base sampler | euler simple | euler simple | Comfy-Org template | applied, template match |
| Base steps | 6 | 6 | Comfy-Org template | applied, template match |
| CFG | 1 | 1 | Comfy-Org template | applied, template match |
| Fast sampler | pDMD 2-NFE | pDMD 2-NFE | Comfy-Org template | applied, template match |
| Fast steps | 2 | 2 | Comfy-Org template | applied, template match |
| Fast variant | 2 | 4 steps estimate | Comfy-Org template | GPU test, compare 2 against 4 steps |

## Qwen 2.1

| Field | Current | Recommended | Source | Decision |
| --- | --- | --- | --- | --- |
| Mask-areas sampler | euler simple | euler simple | Comfy-Org Qwen-Image 2.1 template | applied |
| Mask-areas steps | 4 | 25 | Comfy-Org Qwen-Image 2.1 template | GPU test, compare 4 against 25 |
| Mask-areas CFG | 2.5 | 1 | Comfy-Org Qwen-Image 2.1 template | GPU test, compare 2.5 against 1 |
| Object remover steps | 8 | 8 | Comfy-Org Qwen-Image 2.1 template | applied, turbo LoRA |
| Object mover steps | 8 | 8 | Comfy-Org Qwen-Image 2.1 template | applied, turbo LoRA |
| Texture-fix VAE | confirmed | confirmed | Comfy-Org Qwen-Image 2.1 template | applied |

## Unchanged

- FLUX.2 Klein: no source found, graph unchanged.
- Ideogram 4: no source found, graph unchanged.
- Krea 2: no source found, graph unchanged.
- Moss Image: no source found, graph unchanged.
- Wan 2.2: no source found, graph unchanged.
- Z-Image: no source found, graph unchanged.

## GPU A/B list

| Test | Seeds | Prompt | Resolution | Steps and CFG pair | Images to compare |
| --- | --- | --- | --- | --- | --- |
| Qwen mask-areas steps | 101, 202, 303 | replace the red car in the area with a blue bicycle, same lighting and shadows | 1328x1328 | 4 / 2.5 against 25 / 1 | 6, three per setting |
| LTX 4K ladder | 101, 202, 303 | a slow aerial push over a snowy mountain ridge at sunrise | 3840x2176 against 3840x2160 estimate | 3 / 1 | frames at 3840x2160 against 3840x2176 |
| MiniMax fast faces | 101, 202, 303 | a close-up of a person turning to the camera and smiling | 1344x768 | 8 / 1 against 20 / 1 | 6, fast against full |
| MiniMax image fast steps | 101, 202, 303 | a studio portrait of a woman in a red coat | 1328x1328 estimate | 2 / 1 against 4 / 1 | 6 stills |
| Qwen object remover and mover: filled box against 6 px outline, both variants on a 1 MP canvas | 101, 202, 303 | move the red car to the empty parking spot for the mover and remove the red car and rebuild the road behind it for the remover | 1328x1328 | 8 / 1 both variants | 3 per variant |

Nothing here was measured on a GPU in this session.
