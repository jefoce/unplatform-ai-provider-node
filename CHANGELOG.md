# Changelog

## 0.2.0 - 2026-12-16

### Added

- Optional `feature_warnings` list in the health response, with a boot log and a setup toast that name an unsupported ComfyUI version.
- Optional `outputs[].fps` frame rate for video results, so clients can play a result at its real speed.
- Optional `features` list in the health response, so clients can detect supported protocol features.
- Model roles and a tools list, so clients can offer upscale, background removal, segmentation and clean up models next to generation.
- `outputs` array in the job object with a zero-based `index`, media type and role, so a client can address each result on the content route.
- UPAI Mask node and an optional `masks` request field, so a model can take a mask next to an image reference.
- Mask single and areas modes. Single mode binds one mask to one image reference. Areas mode returns the union of the area masks and one mask per area.
- Optional area prompt and second image reference per mask item, so a mask can describe an edit and name the image it draws from. The mask capability block reports `prompts`, `areas` and `max_prompt_chars`.
- `bbox_mask` and `bbox_union` outputs on the UPAI Mask node, so a client can draw a filled rectangle over the mask extent and mark several areas in one frame.
- `clean_up` model role that removes content inside one mask from one image and restores the input size on the result.
- `restore`, `blur_background` and `interpolate` model roles, with an optional restore label and description.
- RGBA PNG output when a mask is connected, and optional mask output next to the result.
- Byte range requests on result content routes, so clients can seek video playback.
- Example workflows for mask edit, mask areas, inpainting, background removal, image upscale and clean up.
- UPAI Tool Option node and an optional `tool_options` request field, so a tool model can expose a number or choice value to the client.
- `tools.v2` feature name, so clients detect the new tool roles and `tool_options`.
- `mask_tools.v1` feature name, so clients detect the mask editor tool list on `capabilities.masks`.
- Drawing tool switches on UPAI Mask, so a workflow reports only the mask editor tools a client may offer.
- Core tools workflow with SeedVR2 upscale, SeedVR2 restore, BiRefNet HR background removal and FILM VFI interpolation. GMFSS was dropped because it needs cupy.
- Model on and off toggle that bypasses a model's groups.
- 4K option on the LTX 2.5 upscale, which runs the Refine Details IC-LoRA.
- One warning toast when a published model is stale, with a Re-export action.
- Re-export all workflows command and settings button, so every saved workflow is published again in one run.

### Changed

- Setup logs the pack version and whether the save hook installed, and warns when the server version differs so the page can be hard reloaded.
- One workflow file per model.
- MiniMax H3 Image split into its own workflow.
- Qwen 2.1 models merged with mask areas into one workflow.
- Tool workflows that duplicated the app built-ins removed.
- Compact workflow tables.
- Qwen 2.1 sampler settings aligned with the official template.
- Skill files frozen at 0.1.1.
- Mask uploads also accept 1-bit and LA PNGs, using the L channel.
- The masks request carries `image_index`, `prompt` and `ref_index` per item.
- Video and audio references may be up to 1 GiB.
- A mask workflow with no drawing tool enabled fails the export instead of publishing a dead mask editor.

### Fixed

- Video upscale models report video input and output kinds, so the app lists them under video upscaling.
- Background removal and segmentation models report their image input and output kinds.
- A duplicate install logs the conflicting module and skips its nodes and routes instead of registering twice.
- A workflow move no longer exports under the old path.
- Workflow saves reach the export hook again, including saves that carry a query string.
- Header text centered on the icon.
- Areas mode binds every area to image 1 and rejects an `image_index` other than 1 with `400 invalid_request`.
- An oversized mask returns `413` with `too_large`.
- Saved workflows keep their widget values in the right inputs, so mask, model and output settings export as before.
- An empty area prompt is treated as no prompt instead of a rejected request.
- A mask that names an absent image reference returns `400` with `invalid_request`.
- Mask uploads accept RGB and RGBA PNGs, using luminance and ignoring alpha.
- Growing and eroding a mask use a separable window, so large masks no longer stall.
- SeedVR2 workflow values match the required-first widget order, so `color_correction` and `prepend_frames` keep their saved values.
- Video upscale and interpolation keep the source audio in the output mp4.
- A restore capability always carries a description, so app builds that require it keep the model.

## 0.1.1 - 2026-11-11

### Added

- New models and modes: LTX 2.5 Extend, LTX 2.5 Upscale, MiniMax H3 Fast, MiniMax H3 Extend, MiniMax H3 Image, MiniMax H3 Image Fast, MOSS Pose and Qwen 2.1 Outpaint.
- Publish check for workflows that cannot be saved as a model.

### Changed

- Unified model descriptions across the app and the docs.
- Compatibility fixes.
- ComfyUI Manager install docs, including the separate Manager install on new ComfyUI versions.

### Fixed

- Registry publish.

## 0.1.0 - 2026-11-10

First release.

### Added

- Turn any ComfyUI workflow into a model for Unplatform AI with the UPAI nodes. Save the workflow and it is published.
- Nodes: UPAI Model, Prompt, Settings, Limits, Output, Image, Video and Audio references, Start and End frames.
- Several models in one workflow.
- Image and video generation over the `upai/1` HTTP protocol: text-to-image, image edit with references, text-to-video, image-to-video, first and last frame, reference-to-video, audio references.
- Queue with a running limit, queue position and progress, cancel and delete.
- Model status in the app: ready, stale (workflow changed since publish) or invalid with a reason.
- Access token, allowed origins and an optional LAN access setting.
- Disk guard: minimum free space and a results quota. Results are deleted after the app downloads them.
- Nine ready workflows with guides and prompt skills: FLUX.2 Klein, Ideogram 4, Krea 2, LTX 2.5, MiniMax H3, MOSS Image, Qwen 2.1, Wan 2.2, Z-Image.
- User guides: getting started, building a workflow, network, memory (VRAM and RAM), troubleshooting, FAQ, and one page per node.
- Mock server for testing the app without ComfyUI or models.
