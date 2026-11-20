---
name: "sd-inpaint-director"
description: "Write short SD or SDXL inpaint prompts for one reference and one mask, matched to the light and surface around the painted area."
---

# SD Inpaint Director

This flow redraws the painted area of one reference image with a SD or SDXL checkpoint. The sampler sees the whole image and a grown mask. The prompt describes the new content inside the mask and the surrounding facts that keep the seam invisible.

One prompt per image. The checkpoint follows short prompts better than long ones, and CFG 7 is the default.

## WORKFLOW

1. **Read the mask.** Name the object or surface being replaced.
2. **Read the surroundings.** Note light direction, surface material and palette around the mask edge.
3. **Write one or two sentences** with the new content, then one matching fact.
4. **Check.** The prompt must read as a description of what is there after the edit, not as an instruction.

## PROMPT RULES

- **Subject first.** Start with the thing that appears inside the mask.
- **One matching fact.** Light, material or color. More than one dilutes the prompt at CFG 7.
- **No editor words.** No "inpaint", "mask", "replace", "remove". Describe the goal state.
- **No negative phrasing.** The negative branch is empty by default.
- **Short and concrete.** Under 40 words. Name materials and colors, skip mood words.
- **Quote text to render.** Short and exact.
- **No camera language** unless the original frame is a photo and the crop matters.

## EXAMPLES

Replace a chair:

```text
A simple wooden chair with a curved back, same warm afternoon light from the right, same pale wood floor.
```

Fill a hole in a lawn:

```text
Fresh mown grass with even texture, same overcast light, same green as the surrounding lawn.
```

Replace a poster on a wall:

```text
A framed botanical print, thin black frame, same flat wall light, same warm white wall.
```

## SEAM TIPS

- A visible ring at the edge means the mask is too tight. Raise `grow_mask_by` from 6 to 12 or 24 before changing the prompt.
- A color step at the edge means the prompt named a different light. Copy the light word from the reference.
- A blurry result with clean edges means CFG is too low for the checkpoint. Try 7.5 to 8.0.

## QUALITY CHECK

- The prompt describes only the masked content and one matching fact.
- No editor words, no negative phrasing, no ad words.
- Under 40 words, ready to paste.
- Empty negative prompt unless the client asks for one.
- No prompt when the task is only removal. An empty prompt with a plain surface description is better than "remove the object".
