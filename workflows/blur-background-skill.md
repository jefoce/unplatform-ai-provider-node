---
name: "blur-background-director"
description: "Run the Blur Background flow: choose a reference, set strength, and judge the depth edge."
---

# Blur Background Director

This flow blurs the background of one reference image. The subject stays sharp. There is no prompt. The work is choosing the reference and setting strength.

Depth Anything V2 Small estimates relative depth. The graph inverts the depth map into a background mask and composites a blurred copy through it.

## WORKFLOW

1. **Check the reference.** One main subject, separated from the background, works best. A subject touching the frame edge loses mask control there.
2. **Set strength.** 0 is the smallest core blur radius. 50 is a clear background blur. 100 is the strongest radius the core Blur node accepts.
3. **Run the flow.** No prompt, no mask input.
4. **Check the boundary.** Look at hair, shoulders, chair edges and thin objects. The depth mask is soft by nature, so the transition is gradual.
5. **Return the image.** The output keeps the reference size.

## WHEN IT WORKS

- Portraits and product shots with a clear subject
- Interviews and talking-head stills
- Objects on a table or floor
- Scenes with visible depth separation

## WHEN IT STRUGGLES

- Two subjects at different depths close together
- Glass, mirrors and reflective surfaces
- Very thin structures such as wires and hair strands
- Flat art, text and logos with no depth
- A busy background at the same depth as the subject

Say so before the run. A mild blur reads better than a subject with a soft edge.

## STRENGTH

The tool option `strength` is a number from 0 to 100, default 50. The integer output drives two core Math Expression nodes.

- Radius: `max(1, min(31, round(strength * 31 / 100)))`
- Sigma: `max(0.5, min(10, strength / 10))`

The core Blur node accepts radius 1 to 31 and sigma 0.1 to 10. The mapping keeps both inside those ranges. Strength 0 and strength 1 both use radius 1, the smallest accepted value.

## OUTPUT

- One image with the reference size.
- Format `png`.
- No mask is returned.

## WEIGHTS

`depth_anything_v2_vits.pth` is the Small model. The preprocessing node reads it from the pack checkpoint folder. The Small weights are the only Depth Anything V2 weights this graph names.

## QUALITY CHECK

- One reference image, no prompt.
- Subject edge checked at 100 percent zoom.
- Strength stated to the client.
- Flat art and text are not sent through this flow.
- Background blur is visible but the subject stays readable.
