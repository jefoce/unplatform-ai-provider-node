# Workflows

<table>
<thead>
<tr>
<th width="90"></th>
<th align="left">Model</th>
<th align="left">Kind</th>
<th align="left">Modes</th>
<th align="left">VRAM (full speed)</th>
<th align="left">Docs</th>
</tr>
</thead>
<tbody>
<tr>
<td width="90" align="center"></td>
<td>Background Removal</td>
<td>Image</td>
<td>Image-to-image background removal with 1 reference. Returns the cutout and the mask.</td>
<td>4 GB</td>
<td><a href="background-removal-upai.json">JSON</a><br><a href="background-removal-readme.md">Guide</a><br><a href="background-removal-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Blur Background</td>
<td>Image</td>
<td>Image-to-image background blur with 1 reference. A depth mask keeps the subject sharp.</td>
<td>4 GB</td>
<td><a href="blur-background-upai.json">JSON</a><br><a href="blur-background-readme.md">Guide</a><br><a href="blur-background-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Clean Up Core Inpaint</td>
<td>Image</td>
<td>Object removal with 1 reference and 1 required mask. No prompt. Core chain, result at input size.</td>
<td>8 GB</td>
<td><a href="clean-up-core-inpaint-upai.json">JSON</a><br><a href="clean-up-core-inpaint-readme.md">Guide</a><br><a href="clean-up-core-inpaint-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="flux-2-klein-readme.md"><img src="../docs/images/flux-2-klein.png" width="64" alt=""></a></td>
<td>FLUX.2 Klein</td>
<td>Image</td>
<td>Text-to-image / image-to-image with up to 4 references.</td>
<td>16 GB</td>
<td><a href="flux-2-klein-upai.json">JSON</a><br><a href="flux-2-klein-readme.md">Guide</a><br><a href="flux-2-klein-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="ideogram-4-readme.md"><img src="../docs/images/ideogram-4.png" width="64" alt=""></a></td>
<td>Ideogram 4</td>
<td>Image</td>
<td>Text-to-image.</td>
<td>24 GB</td>
<td><a href="ideogram-4-upai.json">JSON</a><br><a href="ideogram-4-readme.md">Guide</a><br><a href="ideogram-4-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Image Upscale</td>
<td>Image</td>
<td>Image upscale with 1 reference and a 4x upscale model.</td>
<td>4 GB</td>
<td><a href="image-upscale-upai.json">JSON</a><br><a href="image-upscale-readme.md">Guide</a><br><a href="image-upscale-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Interpolate RIFE</td>
<td>Video</td>
<td>Video-to-video frame interpolation with 1 video reference. Modes x2, x4 and slow. Silent.</td>
<td>8 GB</td>
<td><a href="interpolate-rife-upai.json">JSON</a><br><a href="interpolate-rife-readme.md">Guide</a><br><a href="interpolate-rife-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="krea-2-readme.md"><img src="../docs/images/krea-2.png" width="64" alt=""></a></td>
<td>Krea 2</td>
<td>Image</td>
<td>Text-to-image / image-to-image with up to 2 references.</td>
<td>24 GB</td>
<td><a href="krea-2-upai.json">JSON</a><br><a href="krea-2-readme.md">Guide</a><br><a href="krea-2-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="ltx-2-5-readme.md"><img src="../docs/images/ltx-2-5.png" width="64" alt=""></a></td>
<td>LTX 2.5<br><small>LTX 2.5 Extend<br>LTX 2.5 Upscale</small></td>
<td>Video</td>
<td>Text-to-video / image-to-video / first-last-frame video with up to 2 frame references. Generates audio.<br>Video-to-video extend by up to 10 seconds with 1 video reference. Audio continues.<br>Video-to-video upscale to 720p or 1080p with 1 video reference. Audio is kept.</td>
<td>32 GB</td>
<td><a href="ltx-2-5-upai.json">JSON</a><br><a href="ltx-2-5-readme.md">Guide</a><br><a href="ltx-2-5-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="minimax-h3-readme.md"><img src="../docs/images/minimax-h3.png" width="64" alt=""></a></td>
<td>MiniMax H3<br><small>MiniMax H3 Fast<br>MiniMax H3 Extend<br>MiniMax H3 Image<br>MiniMax H3 Image Fast</small></td>
<td>Video, image</td>
<td>Text-to-video / image-to-video with up to 9 image, 3 video and 3 audio references.<br>Fast text-to-video / image-to-video with up to 9 image, 3 video and 3 audio references.<br>Video-to-video extend by up to 15 seconds with 1 video reference. Audio continues.<br>Text-to-image / image-to-image with up to 16 references.<br>Fast 2-step text-to-image / image-to-image with up to 16 references.</td>
<td>32 GB</td>
<td><a href="minimax-h3-upai.json">JSON</a><br><a href="minimax-h3-readme.md">Guide</a><br><a href="minimax-h3-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="moss-image-readme.md"><img src="../docs/images/moss-image.png" width="64" alt=""></a></td>
<td>MOSS Image<br><small>MOSS Pose</small></td>
<td>Image</td>
<td>Text-to-image / image-to-image.<br>Image-to-image with 1 pose reference.</td>
<td>12 GB</td>
<td><a href="moss-image-upai.json">JSON</a><br><a href="moss-image-readme.md">Guide</a><br><a href="moss-image-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="qwen-2-1-readme.md"><img src="../docs/images/qwen-2-1.png" width="64" alt=""></a></td>
<td>Qwen 2.1<br><small>Qwen 2.1 Head Swap<br>Qwen 2.1 Body Swap<br>Qwen 2.1 Outpaint</small></td>
<td>Image</td>
<td>Text-to-image / image-to-image with up to 10 references.<br>Image-to-image with 2 references. No prompt.<br>Image-to-image with 2 references. No prompt.<br>Image-to-image outpaint to the selected resolution and aspect. No prompt.</td>
<td>12 GB</td>
<td><a href="qwen-2-1-upai.json">JSON</a><br><a href="qwen-2-1-readme.md">Guide</a><br><a href="qwen-2-1-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Qwen 2.1 Mask Areas</td>
<td>Image</td>
<td>Region edit on Qwen 2.1 with 1 reference, 1 to 8 painted areas and one prompt per area.</td>
<td>12 GB</td>
<td><a href="qwen-2-1-mask-areas-upai.json">JSON</a><br><a href="qwen-2-1-mask-areas-readme.md">Guide</a><br><a href="qwen-2-1-mask-areas-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Qwen 2.1 Mask Edit</td>
<td>Image</td>
<td>Masked image-to-image with 1 reference and 1 mask.</td>
<td>12 GB</td>
<td><a href="qwen-2-1-mask-edit-upai.json">JSON</a><br><a href="qwen-2-1-mask-edit-readme.md">Guide</a><br><a href="qwen-2-1-mask-edit-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>Restore Faces</td>
<td>Image</td>
<td>Image-to-image face restore with 1 reference. GFPGAN v1.4.</td>
<td>4 GB</td>
<td><a href="restore-faces-upai.json">JSON</a><br><a href="restore-faces-readme.md">Guide</a><br><a href="restore-faces-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>SD Inpaint</td>
<td>Image</td>
<td>Masked image-to-image with 1 reference and 1 mask on an SD or SDXL checkpoint.</td>
<td>8 GB</td>
<td><a href="sd-inpaint-upai.json">JSON</a><br><a href="sd-inpaint-readme.md">Guide</a><br><a href="sd-inpaint-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"></td>
<td>SDXL Mask Areas</td>
<td>Image</td>
<td>Regional inpainting on SDXL with 1 reference, 1 to 8 painted areas and one global prompt.</td>
<td>8 GB</td>
<td><a href="sdxl-mask-areas-upai.json">JSON</a><br><a href="sdxl-mask-areas-readme.md">Guide</a><br><a href="sdxl-mask-areas-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="wan-2-2-readme.md"><img src="../docs/images/wan-2-2.png" width="64" alt=""></a></td>
<td>Wan 2.2</td>
<td>Video</td>
<td>Text-to-video / image-to-video / first-last-frame video. Silent.</td>
<td>24 GB</td>
<td><a href="wan-2-2-upai.json">JSON</a><br><a href="wan-2-2-readme.md">Guide</a><br><a href="wan-2-2-skill.md">Skill</a></td>
</tr>
<tr>
<td width="90" align="center"><a href="z-image-readme.md"><img src="../docs/images/z-image.png" width="64" alt=""></a></td>
<td>Z-Image</td>
<td>Image</td>
<td>Text-to-image / image-to-image.</td>
<td>12 GB</td>
<td><a href="z-image-upai.json">JSON</a><br><a href="z-image-readme.md">Guide</a><br><a href="z-image-skill.md">Skill</a></td>
</tr>
</tbody>
</table>

<p>MiniMax H3 Image license excludes use in the US, EU, UK and South Korea. Check the license before use.</p>

Smaller cards run with offload to system RAM, slower. RAM must hold the models.
