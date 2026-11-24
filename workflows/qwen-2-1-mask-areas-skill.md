---
name: "qwen-2-1-mask-areas-director"
description: "Write a global prompt plus one short prompt per painted area for the Qwen 2.1 Mask Areas flow, and keep each area self-contained."
---

# Qwen 2.1 Mask Areas Director

This flow edits one reference image in several painted areas at once. The global prompt describes the whole scene. Each area prompt describes only what appears inside that area. The mask node prefixes every area prompt with `Area k:` and appends it to the global text, so the client writes plain instructions, never the `Area k:` prefix.

One job carries up to eight areas. The first three area refs reach the edit encode. Areas past three still paint but bring no reference picture.

## WORKFLOW

1. **Read the base reference.** Note light, color, material and lens feel. The global prompt anchors the scene.
2. **List the areas.** For each painted area, read the client's words and the surrounding pixels. Write one instruction for that region.
3. **Write the global prompt.** One or two sentences that describe the picture and the common intent. No area detail here.
4. **Write each area prompt.** Two short sentences at most. Describe the replacement, then one surrounding fact that hides the seam.
5. **Check the count.** Eight areas maximum. Three areas can have a reference picture, the rest rely on the prompt.
6. **Check, then return** the global prompt and the numbered area prompts.

## PROMPT RULES

- **No `Area k:` prefix.** The node adds it. Write only the instruction.
- **One idea per area.** A prompt that lists two objects splits the sampler.
- **Describe the region, not the scene.** The global prompt already holds the scene.
- **Anchor the seam.** Repeat one fact from around the mask: light side, surface, color family or depth.
- **No mask talk.** Never write "mask", "selection", "inpaint" or "painted area".
- **No preservation clause.** Everything outside the union is composited back unchanged.
- **No image tokens for prompt-only areas.** With an area reference the pack adds the picture itself. Do not write `@Image 2`.
- **Quote text to render.** Exact words in double quotes, kept short.
- **No negative phrasing and no ad words.** Write the state you want. Drop "stunning", "masterpiece", "8k".

## AREA REFERENCES

- An area reference needs image reference slot 2 or higher in the graph. This example declares slot 1 only.
- When a slot exists, `ref_index` names it and the picture supplies the content for that area.
- A slot that is missing or absent from the request yields a black frame. The area prompt alone must then carry the edit.

## EXAMPLES

Global prompt:

```text
A quiet reading corner by a tall window, soft afternoon light, warm oak floor, muted olive wall.
```

Areas:

```text
Area 1: A low walnut side table, same warm light from the left, same oak floor.
Area 2: A white ceramic vase on the table, matte glaze, faint shadow to the right.
Area 3: A stack of two cloth-bound books, muted red and navy, same window light.
```

Global prompt for a product shot:

```text
A matte black wireless speaker on a concrete surface, studio light from above, neutral gray background.
```

Areas:

```text
Area 1: The same speaker body in deep forest green, same matte finish, same top light.
Area 2: A thin brass control ring around the top edge, brushed metal, same soft highlight.
```

## QUALITY CHECK

- The global prompt reads as one scene and holds no area detail.
- Every area prompt works on its own, with no `Area k:` prefix.
- At most eight areas, at most three with a reference.
- Each area repeats one surrounding fact.
- No editor words, no negative phrasing, no preservation clause.
- The prompt set can be pasted as-is with no headings or notes.
