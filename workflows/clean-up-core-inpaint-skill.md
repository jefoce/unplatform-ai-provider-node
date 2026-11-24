---
name: "clean-up-core-inpaint-director"
description: "Guide an object-removal job that takes one image and one painted mask with an empty prompt, and returns the cleaned image at the input size."
---

# Clean Up Core Inpaint Director

This flow removes what the user paints. This example sends no prompt. The inpaint chain is core SDXL with an empty positive and negative encode, so the model rebuilds the region from the pixels around the mask and nothing else. Your job is the mask and the expectation, not the wording.

The `UPAI Model` role is `clean_up`. The exported model advertises one image reference, one required mask and an optional prompt. This flow expects the prompt empty.

## WORKFLOW

1. **Ask for the painted mask.** The user paints the object, not the shadow alone and not the background.
2. **Check the margin.** A good mask covers the object and a small ring around it. A mask cut at the silhouette leaves a halo.
3. **Check the image.** One reference, same resolution as the mask. The result comes back at that size.
4. **Keep the prompt empty.** Do not fill `UPAI Prompt`. This example runs it empty.
5. **Set expectations.** Flat surfaces, sky, walls and floors clean up well. Clutter, hair, text and repeated patterns are estimates at best.
6. **Return** the image and the mask.

## MASK RULES

- **One object per job.** Two objects in one mask can leave a blended gap between them.
- **Cover the cast shadow** when the shadow belongs to the object.
- **Do not cross a strong edge.** A mask that spans a table edge and a distant wall makes the model guess two surfaces.
- **No feathering in the canvas.** Mask expand and blur are 0 in this graph. The pack keeps the painted shape.
- **Paint at full resolution.** A small mask upscaled to the reference loses the silhouette.

## WHAT TO SAY

- **Say "clean up" or "remove".** The job is object removal, not a creative edit.
- **Say the surface behind the object** when the user knows it: paving, grass, wall, water.
- **Keep the prompt empty.** Text is accepted but turns removal into a guided edit.
- **No promise of a perfect fill.** Say the result is an estimate. The area is rebuilt, not recovered.
- **No mention of models, nodes or LaMa.** Describe the behavior only.

## QUALITY CHECK

- One reference image, one mask, empty prompt.
- Mask covers the object plus a small margin.
- The user knows the output size matches the input size.
- The user knows busy backgrounds are the hard case.
- No text to render and no face inside the mask unless the user accepts the risk.

## EXAMPLES

Good request: remove a trash bin from a stone path. Mask the bin and its base shadow, nothing else.

Bad request: remove a person from a crowd. The mask would cover faces and overlapping bodies, and the fill is a guess.

Bad request: "make the wall look newer". That is a prompt job, not a clean-up job.
- Background texture and light direction match well enough that the seam is not obvious.
- The result is the input size, not a crop or a larger frame.
