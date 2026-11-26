<h1>
  <img src="docs/images/header-light.svg#gh-light-mode-only" height="56" alt="Unplatform AI Provider">
  <img src="docs/images/header-dark.svg#gh-dark-mode-only" height="56" alt="Unplatform AI Provider">
</h1>

> Turn any ComfyUI workflow into a model for Unplatform AI. Save it, add one URL in the app, generate.

<img src="docs/images/hero-dark.svg" alt="Unplatform AI connects through the UPAI node pack to a local ComfyUI endpoint, shown in the app's model picker." width="100%">

## Quick start

1. Install the pack from ComfyUI Manager, search "Unplatform AI Provider". See [getting started](docs/user/getting-started.md).
2. Open a workflow from `workflows/` and save it in ComfyUI.
3. Add the ComfyUI URL in Unplatform AI. See [getting started](docs/user/getting-started.md).

## Workflows

<table>
<thead>
<tr>
<th width="90"></th>
<th align="left">Model</th>
<th align="left">Kind</th>
<th align="left">Modes</th>
<th align="left">VRAM</th>
<th align="left">Docs</th>
</tr>
</thead>
<tbody>
<tr>
<td width="90" align="center"><a href="workflows/flux-2-klein-readme.md"><img src="docs/images/flux-2-klein.png" width="64" alt=""></a></td>
<td>FLUX.2 Klein</td>
<td>Image</td>
<td>T2I, I2I ≤4 refs</td>
<td>16 GB</td>
<td><a href="workflows/flux-2-klein-upai.json">JSON</a><br><a href="workflows/flux-2-klein-readme.md">Guide</a><br><a href="workflows/flux-2-klein-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/ideogram-4-readme.md"><img src="docs/images/ideogram-4.png" width="64" alt=""></a></td>
<td>Ideogram 4</td>
<td>Image</td>
<td>T2I</td>
<td>24 GB</td>
<td><a href="workflows/ideogram-4-upai.json">JSON</a><br><a href="workflows/ideogram-4-readme.md">Guide</a><br><a href="workflows/ideogram-4-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/krea-2-readme.md"><img src="docs/images/krea-2.png" width="64" alt=""></a></td>
<td>Krea 2</td>
<td>Image</td>
<td>T2I, I2I ≤2 refs</td>
<td>24 GB</td>
<td><a href="workflows/krea-2-upai.json">JSON</a><br><a href="workflows/krea-2-readme.md">Guide</a><br><a href="workflows/krea-2-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/ltx-2-5-readme.md"><img src="docs/images/ltx-2-5.png" width="64" alt=""></a></td>
<td>LTX 2.5</td>
<td>Video</td>
<td>T2V, I2V, FLF2V ≤2 refs +A, V2V extend ≤10 s +A, V2V upscale 720p/1080p/4K +A</td>
<td>32 GB</td>
<td><a href="workflows/ltx-2-5-upai.json">JSON</a><br><a href="workflows/ltx-2-5-readme.md">Guide</a><br><a href="workflows/ltx-2-5-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/minimax-h3-readme.md"><img src="docs/images/minimax-h3.png" width="64" alt=""></a></td>
<td>MiniMax H3</td>
<td>Video</td>
<td>T2V, I2V, FLF2V, R2V ≤9 img/3 vid/3 aud refs +A, V2V extend ≤15 s +A, Fast ≤9 s</td>
<td>32 GB</td>
<td><a href="workflows/minimax-h3-upai.json">JSON</a><br><a href="workflows/minimax-h3-readme.md">Guide</a><br><a href="workflows/minimax-h3-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/minimax-h3-image-readme.md"><img src="docs/images/minimax-h3.png" width="64" alt=""></a></td>
<td>MiniMax H3 Image</td>
<td>Image</td>
<td>T2I, I2I ≤16 refs, Fast</td>
<td>32 GB</td>
<td><a href="workflows/minimax-h3-image-upai.json">JSON</a><br><a href="workflows/minimax-h3-image-readme.md">Guide</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/moss-image-readme.md"><img src="docs/images/moss-image.png" width="64" alt=""></a></td>
<td>Moss Image</td>
<td>Image</td>
<td>T2I, I2I ≤1 ref, I2I pose ≤1 ref</td>
<td>12 GB</td>
<td><a href="workflows/moss-image-upai.json">JSON</a><br><a href="workflows/moss-image-readme.md">Guide</a><br><a href="workflows/moss-image-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/qwen-2-1-readme.md"><img src="docs/images/qwen-2-1.png" width="64" alt=""></a></td>
<td>Qwen 2.1</td>
<td>Image</td>
<td>T2I, I2I ≤10 refs, head/body swap ≤2 refs, outpaint, mask areas, object remove/move</td>
<td>12 GB</td>
<td><a href="workflows/qwen-2-1-upai.json">JSON</a><br><a href="workflows/qwen-2-1-readme.md">Guide</a><br><a href="workflows/qwen-2-1-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/wan-2-2-readme.md"><img src="docs/images/wan-2-2.png" width="64" alt=""></a></td>
<td>Wan 2.2</td>
<td>Video</td>
<td>T2V, I2V, FLF2V</td>
<td>24 GB</td>
<td><a href="workflows/wan-2-2-upai.json">JSON</a><br><a href="workflows/wan-2-2-readme.md">Guide</a><br><a href="workflows/wan-2-2-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="workflows/z-image-readme.md"><img src="docs/images/z-image.png" width="64" alt=""></a></td>
<td>Z-Image</td>
<td>Image</td>
<td>T2I, I2I</td>
<td>12 GB</td>
<td><a href="workflows/z-image-upai.json">JSON</a><br><a href="workflows/z-image-readme.md">Guide</a><br><a href="workflows/z-image-skill.md">Skill</a></td>
</tr>
</tbody>
</table>

<p>T2I text-to-image, I2I image-to-image, T2V text-to-video, I2V image-to-video, FLF2V first-last-frame video, V2V video-to-video, R2V reference-to-video, +A adds audio, ≤N refs reference cap, ≤N s duration cap.</p>

<p>MiniMax H3 Image is not licensed for use in the US, EU, UK or South Korea. Check the license before use.</p>

<p>Qwen 2.1 weights use the Qwen Research License, non-commercial use only.</p>

### Core tools

<table>
<thead>
<tr>
<th align="left">Tool</th>
<th align="left">Role</th>
<th align="left">Engine</th>
<th align="left">VRAM</th>
<th align="left">License</th>
</tr>
</thead>
<tbody>
<tr><td>Image upscale 7B</td><td>upscale</td><td>SeedVR2 7B</td><td>24 GB estimate</td><td>Apache-2.0</td></tr>
<tr><td>Image upscale 3B</td><td>upscale</td><td>SeedVR2 3B</td><td>12 GB estimate</td><td>Apache-2.0</td></tr>
<tr><td>Video upscale</td><td>upscale</td><td>SeedVR2 3B</td><td>24 GB estimate</td><td>Apache-2.0</td></tr>
<tr><td>Detail restore</td><td>restore</td><td>SeedVR2 3B</td><td>12 GB estimate</td><td>Apache-2.0</td></tr>
<tr><td>Remove background</td><td>remove background</td><td>BiRefNet HR</td><td>8 GB estimate</td><td>MIT</td></tr>
<tr><td>Interpolate 2x</td><td>interpolate</td><td>GMFSS</td><td>8 GB estimate</td><td>MIT</td></tr>
</tbody>
</table>

<p><a href="workflows/core-tools-upai.json">JSON</a> and <a href="workflows/core-tools-readme.md">Guide</a> for the core tools workflow.</p>

Smaller cards run with offload to system RAM, slower. RAM must hold the models.

11 workflows. Some workflows hold several models. A required UPAI Mask needs app 0.6.0.

## Docs

- [Getting started](docs/user/getting-started.md)
- [Node reference](docs/user/nodes/README.md)
- [Build a workflow](docs/user/build-a-workflow.md)
- [Network](docs/user/network.md)
- [Memory](docs/user/memory.md)
- [Troubleshooting](docs/user/troubleshooting.md)
- [FAQ](docs/user/faq.md)

## For developers

- [Architecture](docs/ARCHITECTURE.md)
- [Development](docs/DEVELOPMENT.md)
- [Protocol spec](protocol/spec.md)

## License

GPL-3.0 for the pack. `protocol/` is MIT.

Not affiliated with ComfyUI or any model provider.
