---
name: "restore-faces-director"
description: "Run the Restore Faces flow: choose a reference, judge face damage, and decide when GFPGAN helps and when it hurts."
---

# Restore Faces Director

This flow restores faces in one reference image with GFPGAN. There is no prompt. The model returns one image.

The work is judging the input. GFPGAN rebuilds eyes, teeth, skin and hair from a learned prior. It helps a soft or compressed face and it invents detail when the face is small or turned.

## WORKFLOW

1. **Check the face size.** The face should cover enough pixels to read eyes and mouth. A face under roughly 128 pixels is a guess.
2. **Check the expression and the angle.** Front faces restore best. Profiles, hands over the face and strong shadows are weak.
3. **Run the flow.** One reference, no prompt and no mask.
4. **Compare at 100 percent.** Look at eye shape, teeth, hairline, jewellery and background text near the face.
5. **Decide the second pass.** If the face is over-smoothed, lower the damage by using a cleaner source. If the face is still soft, the source is too small and the flow cannot recover it.

## WHEN IT WORKS

- Compressed portraits with soft skin
- Old photos with readable face structure
- Product and editorial shots with one clear face
- Group photos where every face is large enough
- Images where the background is not near the face

## WHEN IT STRUGGLES

- Faces under roughly 128 pixels
- Profiles and faces turned past three quarters
- Sunglasses, veils and hands
- Heavy motion blur
- Painted or stylised faces
- Several overlapping faces

Say so before the run. A face that keeps the source identity reads better than a face rebuilt from a prior.

## OUTPUT

- `images` takes the restored image.
- `format` is `png` and keeps detail without a second compression pass.
- The output keeps the reference size.
- The mask output of the restore node is not used. The flow returns the image only.

## QUALITY CHECK

- One reference image, no prompt.
- Face checked at 100 percent zoom.
- Identity compared with the source, not only the skin.
- Output size matches the reference.
- The client knows the result is a reconstruction.
