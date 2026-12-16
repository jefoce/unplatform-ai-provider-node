# Changelog

## 0.2.0 - 2026-12-16

### Added

- Optional health `features` list: `tools.v1`, `masks.v1`, `outputs.v1`, `range.v1`, `masks.v2`, `tools.v2`, `mask_tools.v1`.
- Optional health `feature_warnings` names an unsupported ComfyUI version.
- Tool model roles and a tools list: `upscale`, `remove_background`, `segment`, `clean_up`, `restore`, `blur_background`, `interpolate`.
- Optional restore label and description on restore models.
- UPAI Mask node and optional `masks` request field with single and areas modes, per-area prompt and reference.
- `bbox_mask` and `bbox_union` outputs, and editor drawing tool switches in `capabilities.masks.tools`.
- UPAI Tool Option node and optional `tool_options` request field for a number or choice value on a tool model.
- Job `outputs` with zero-based index, media type, role, optional video `fps`, RGBA PNG for masked results and optional mask output.
- Byte range requests on content routes with `206` and `416`.
- Core tools workflow: SeedVR2 image and video upscale, SeedVR2 restore, BiRefNet HR background removal, FILM VFI interpolation.
- Per-model on/off toggle that bypasses that model's nodes, and a 4K upscale option on LTX 2.5 using the Refine Details LoRA.
- Stale published model toast with a Re-export action, and a Re-export all workflows command and settings button.

### Changed

- Workflow layout: one file per family, 11 files, 26 models. MiniMax H3 Image split into its own file, Qwen 2.1 merged with mask areas.
- Model descriptions are reference-aware, and tool workflows that duplicated the app built-ins were removed.
- Qwen 2.1 sampler settings follow the official template, and LTX 2.5 upscale follows the Refine Details reference.
- Mask uploads accept `L`, `1`, `LA`, `RGB` and `RGBA` PNGs, use the `L` channel or luminance and ignore alpha.
- Mask items may carry `image_index`, `prompt` and `ref_index`.
- Video and audio references may be up to 1 GiB.
- Malformed, unknown, off-grid or duplicate `size_overrides`, bad resolution or aspect entries, bad tool option choices now warn on export.
- A mask workflow with no drawing tool enabled fails the export.
- Export hook catches every save including query-carrying routes and never exports a move, and setup logs version and hook state.

### Fixed

- Video upscale models report video input and output kinds, segment is image only, and a restore capability always carries a description.
- Video upscale and interpolation keep the source audio.
- Saved workflows keep widget values on the right inputs, including SeedVR2 required-first widget order.
- Inputs added after 0.1.1 are optional, so stored 0.1.x prompts and exports still load.
- Duplicate installs log the conflicting module without skipping registration.
- Areas bind to image 1, an absent image returns `400`, an oversized mask returns `413 too_large`, and empty area prompts are ignored.
- Mask grow and erode use a separable window and no longer stall on large masks.
- Header text is centered on the icon.

### Security

- Settings panel sets or clears the token without showing the stored value, and adds allow LAN, allow remote and allowed hosts controls.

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
