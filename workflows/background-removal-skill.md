---
name: "background-removal-director"
description: "Run the Background Removal flow: choose a reference, read the cutout and the mask, and decide when BiRefNet is the wrong tool."
---

# Background Removal Director

This flow cuts the foreground from one reference image with BiRefNet. There is no prompt. The output is a cutout with alpha plus a mask, and the app can download both.

The model decides what the foreground is. The work is choosing the reference and checking the edge.

## WORKFLOW

1. **Check the reference.** One subject with a clear boundary works best. A busy scene with many overlapping objects produces fragments.
2. **Run the flow.** No prompt, no mask input.
3. **Check the cutout.** Look at hair, fur, thin straps, glass and motion blur. These are the failure points.
4. **Check the mask.** The mask is the same boundary as 8-bit alpha. A pixelated or grey edge in the mask shows in the cutout.
5. **Return both files** when the client needs a matte for compositing.

## WHEN IT WORKS

- Product shots on a plain or textured background
- Portraits with clean hair edges
- Animals with defined fur clumps
- Logos and flat graphics
- Objects on a floor with a clear contact edge

## WHEN IT STRUGGLES

- Transparent or frosted glass
- Very fine hair against a busy background
- Smoke, steam and thin wires
- Two subjects touching each other
- Heavily motion blurred edges
- Clothing the same color as the background

Say so before the run. A cutout that keeps a little background reads better than a cutout with a hole in the subject.

## OUTPUT

- `images` input takes the cutout with alpha.
- `mask` input takes the model mask, and `mask_output` is on, so the mask is written next to the image.
- `png` keeps alpha. `jpg` and `webp` flatten it, so keep `png` for compositing.

## WEIGHTS

`General.safetensors` is the default and the balanced choice. `General-HR.safetensors` keeps more edge detail at high resolution. `Matting.safetensors` is for hair, fur and soft edges. All load through the same node.

## QUALITY CHECK

- One reference image, no prompt.
- Edge checked at 100 percent zoom, not in the fit view.
- Alpha kept, format `png`.
- The client knows which limits apply to the chosen reference.
- Mask delivered when the client asked for a matte.
