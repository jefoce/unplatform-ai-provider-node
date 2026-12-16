# UPAI Mask

Adds one mask input to a model. A mask is an alpha PNG bound to an image reference slot. The app uploads the mask with the job and the job route fills the mask file. Connect the outputs to the nodes that use the masked area.

The node has two modes. `single` takes one mask per slot. `areas` takes one mask per painted area and returns the union plus one mask per area. Use one mode per workflow and at most one node in `areas` mode.

## Inputs

| Input | Type | Required | Default | Range |
|---|---|---|---|---|
| `mode` | combo | no | `single` | `single`, `areas` |
| `index` | int | no | `1` | 1 to 8, single mode only |
| `image_index` | int | no | `1` | 1 to 4, single mode only |
| `required` | boolean | no | `false` | true, false |
| `invert` | boolean | no | `false` | true, false |
| `grow` | int | no | `0` | -64 to 64 |
| `blur` | int | no | `0` | 0 to 64 |
| `mask` | combo | no | none | png files in the ComfyUI input directory |
| `ref_size` | int | no | `1024` | 256 to 2048 |
| `clip` | CLIP | no | none | optionally encodes area prompts |
| `conditioning` | Conditioning | no | none | base conditioning for area prompts |
| `area_strength` | float | no | `1.0` | 0.0 to 2.0 |
| `area_bounds` | combo | no | `default` | `default`, `mask bounds` |
| `upai_areas` | string | no | empty | set by the job route |
| `tool_brush` | boolean | no | `true` | true, false |
| `tool_segment` | boolean | no | `true` | true, false |
| `tool_ellipse` | boolean | no | `true` | true, false |
| `tool_rect` | boolean | no | `true` | true, false |
| `tool_eraser` | boolean | no | `true` | true, false |
| `tool_invert` | boolean | no | `true` | true, false |
| `tool_refine` | boolean | no | `true` | true, false |

## Outputs

| Output | Type | Meaning |
|---|---|---|
| `mask` | Mask | The single mask, or the union of the area masks. |
| `image` | Image | Gray preview of the mask. |
| `present` | boolean | False when no mask file is bound. |
| `area_masks` | Mask | One mask per area, ordered by area index. |
| `area_count` | int | Number of areas. |
| `area_prompt` | string | `Area k: <prompt>` lines for areas with a prompt. |
| `area_refs` | Image | One ref frame per area, black when the area has no ref. |
| `area_ref_present` | string | `1` or `0` per area. |
| `area_ref_slots` | string | Image ref slot per area, `0` when the area has no ref. |
| `conditioning` | Conditioning | Input plus one masked conditioning per area prompt. |
| `bbox_mask` | Mask | Filled rectangle over the mask extent. Areas mode gives one rectangle per area in index order. |
| `bbox_union` | Mask | One frame with every area rectangle: matches `bbox_mask` in single mode, and in areas mode fills all rectangles without a bridge. |

## Notes

- The mask must be an `L` PNG. A 1-bit, `LA`, `RGB` or `RGBA` PNG is also accepted, and `RGB` and `RGBA` use luminance with alpha ignored.
- The mask width and height must match the image reference at `image_index`, and image 1 in areas mode.
- `index` sets the mask slot and must be unique and contiguous from 1. A gap fails the export.
- At most 8 masks, 4 image reference slots and 8 areas.
- In areas mode every area applies to image 1 and each area can carry its own prompt and a second image reference. `ref_index` must name a different image reference slot.
- The `mask` widget is a test file for the editor. At run time the app replaces it with the user's upload.
- The drawing tool switches are a client hint and a packaging rule. The job route accepts any mask PNG and does not check which tool drew it.
- `bbox_union` exists because a MASK batch cannot be collapsed to one frame with core nodes, and a graph that marks two rectangles at once needs one frame.

## Example

A model that edits inside a painted area.

- Node 1: `mode` `single`, `index` 1, `image_index` 1, `required` true.
- Wire `mask` to the mask input of the inpaint conditioning.
- Wire the image ref with slot 1 to the same `image_index`.
- Wire `bbox_mask` to a node that needs a box around the painted area.

## Common mistakes

- Two masks with the same `index`, or a gap such as 1 and 3. The model is marked invalid.
- The mask size differs from the image reference. The job returns `400`.
- A mask names an image reference slot the request does not send. The job returns `400`.
- An oversized mask over 20 MiB or 16 megapixels. The job returns `413`.
- Two nodes in `areas` mode, or areas mixed with single mode. The export fails.
