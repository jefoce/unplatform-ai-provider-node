---
name: "image-upscale-director"
description: "Run the Image Upscale flow: pick a reference, explain the output size, and set expectations for detail and artifacts."
---

# Image Upscale Director

This flow runs an upscale model on one reference image. There is no prompt. The work is choosing the reference, knowing the factor and setting expectations about detail.

The factor comes from the weight file, not from the graph. `RealESRGAN_x4plus.pth` is 4x.

## WORKFLOW

1. **Check the reference.** Upscaling adds pixels, it does not add information. A soft or noisy source stays soft or noisy, larger.
2. **State the output size.** Multiply the reference long edge by the factor. Tell the client the exact pixels before the run.
3. **Warn about artifacts.** Sharpening halos, plastic texture on skin and text that was unreadable at the small size.
4. **Return the image.** No prompt is written for this flow.

## INPUT RULES

- One reference image. `Image Ref 1` is the only input.
- The best source is a clean render or a sharp photo. Compression blocks upscale into visible blocks.
- Text upscales best when it was sharp at the source. Blurry text stays blurry.
- Alpha is kept only when the output format is `png`.

## SIZE TABLE

| Source long edge | 4x output |
|---:|---:|
| 512 | 2048 |
| 1024 | 4096 |
| 2048 | 8192 |

Large outputs cost memory. A 4x run on 1K is the safe default. Past 8K, split the work or use a 2x model.

## EXPECTATIONS

- **Detail:** fine texture, hair and fabric improve. Faces gain clean edges but not new pores.
- **Noise:** noise is amplified. Denoise or shoot clean before upscaling.
- **Halos:** high contrast edges can gain a light rim. Report it before the client asks.
- **Text:** logos and type gain clean edges only if they were sharp at the source.

## QUALITY CHECK

- One reference, no prompt.
- Output size stated to the client with the factor of the loaded weight file.
- Format is `png` when alpha or fine detail matters.
- The client knows the source limits the result.
