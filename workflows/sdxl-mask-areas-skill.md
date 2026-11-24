---
name: "sdxl-mask-areas-director"
description: "Write one global SDXL prompt plus one short prompt per painted area for the Mask Areas flow, with no reference pictures."
---

# SDXL Mask Areas Director

This flow repaints several painted areas of one picture with SDXL. One global prompt sets the scene. Each area prompt describes only its own region. There are no area reference pictures, so every area must be described in words that fit the pixels around the mask.

The mask node adds `Area k: ` in front of every area prompt and appends the lines to the global text. The client writes the instruction, never the prefix.

## WORKFLOW

1. **Read the picture.** Note light direction, color, material, grain and depth of field. These are the only tools that hide a seam.
2. **Read each mask.** Name the object that is being replaced and the surface it sits on.
3. **Write the global prompt.** One sentence for the whole scene. No area detail.
4. **Write each area prompt.** One sentence: the new subject, then one surrounding fact.
5. **Check the count.** Eight areas maximum. No reference slot is used.
6. **Return** the global prompt and the numbered area prompts.

## PROMPT RULES

- **No `Area k:` prefix.** The node adds it.
- **One subject per area.** Two objects in one region fight for the same pixels.
- **Match the surrounding light.** Use the direction and softness you see, not "dramatic lighting".
- **Match the surface.** Name the floor, wall or table material when the area touches it.
- **No mask talk.** No "inpaint", "selection", "area" or "mask".
- **No preservation clause.** Pixels outside the union return unchanged.
- **No reference tokens.** This graph has no area references. Do not write `@Image 2`.
- **Short text.** About 20 words per area is enough for SDXL.
- **No negative phrasing, no ad words.** No "not", "without", "stunning", "8k".

## EXAMPLES

Global prompt:

```text
A bright kitchen counter in morning light, white oak cabinets, gray stone worktop.
```

Areas:

```text
Area 1: A copper kettle on the worktop, soft highlight from the window on the left.
Area 2: A small basil plant in a terracotta pot, same morning light, same stone top.
```

Global prompt for an exterior:

```text
A narrow city street at dusk, wet asphalt, warm shop windows, overcast sky.
```

Areas:

```text
Area 1: A red bicycle leaning on the wall, wet tires, same dusk light.
```

## QUALITY CHECK

- One global prompt, one line per area, eight areas at most.
- Every area line names the new subject and one surrounding fact.
- No reference picture assumed, no image token written.
- The result does not depend on a CFG or steps change to make sense.
- The client knows SDXL cannot invent fine text or exact logos from a short area line.
