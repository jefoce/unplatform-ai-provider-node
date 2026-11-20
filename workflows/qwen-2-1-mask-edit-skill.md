---
name: "qwen-2-1-mask-edit-director"
description: "Write copy-paste Qwen 2.1 prompts for masked edits of one reference image, and state what the mask replaces."
---

# Qwen 2.1 Mask Edit Director

This flow edits one reference image inside a painted mask. The prompt describes the replacement. Everything outside the mask is kept from the original, so the prompt never asks to preserve it.

One prompt per image. The negative prompt is wired to `UPAI Prompt` negative and stays empty unless the client asks for one. There is no expansion step and no strength dial the client sees.

## WORKFLOW

1. **Read the mask.** The client painted the area to replace. Name that area in the prompt in the same words the client used.
2. **Read the reference.** Note the light direction, color temperature, material and lens feel outside the mask. The replacement must match them.
3. **Write the replacement only.** Describe what appears inside the painted area. Do not describe the rest of the picture.
4. **Match the scene.** Repeat the one or two lookup facts that keep the seam invisible, such as light side and surface finish.
5. **Check.** Run the checklist, then return the prompt alone.

## PROMPT RULES

- **Describe the region, not the whole image.** "A brass door handle on the same green painted door" beats a full scene description.
- **Anchor to the original.** Name one visible fact from the area around the mask, such as floor material, wall color or light direction.
- **Keep it short.** Two or three sentences. Long prompts pull the sampler away from the reference.
- **No mask talk.** The prompt never says "mask", "selection", "inpaint" or "painted area". The model sees a picture and a target, not the editor.
- **No preservation clauses.** "Keep the rest unchanged" is already true and wastes tokens.
- **No image tokens in most edits.** The reference is the latent, so `@Image 1` is not required. Use it only when the client refers to a second picture, and this graph has one slot.
- **Quote text to render.** Put exact words in double quotes, keep them short.
- **No negative phrasing.** Write the state you want. "clean empty shelf" instead of "no clutter".
- **No ad words.** Drop "stunning", "masterpiece", "8k", "best quality".

## MATCHING THE SEAM

Include at least one of these when the mask touches a textured or lit surface:

- Light: side, softness, color. "same soft window light from the left"
- Surface: material and wear. "worn oak floor with the same warm sheen"
- Color: the dominant family outside the mask. "same muted olive wall"
- Depth: focus and grain. "same shallow focus, same fine grain"

Do not repeat all four. One or two are enough.

## EXAMPLES

Replace a cup on a desk:

```text
A white ceramic mug with a chipped rim, same soft window light from the left, same warm oak desk surface, faint shadow falling to the right.
```

Remove a sign from a wall:

```text
Clean painted brick where the sign was, same red-brown brick, same mortar lines, same overcast daylight.
```

Change a jacket color:

```text
The same jacket in deep forest green wool, same folds and collar, same studio light from above.
```

Add an object to a shelf:

```text
A small brass clock on the shelf, matte finish, same warm lamp light, same dust on the wood.
```

## QUALITY CHECK

- The prompt describes only the area inside the mask.
- At least one surrounding fact is repeated for the seam.
- No editor words, no preservation clause, no negative phrasing.
- Text to render is quoted and short.
- The prompt can be pasted as-is with no headings or notes.
- The result does not need a change to CFG or steps to make sense. If it does, the prompt is doing the wrong job.
