# Model categories

Candidate models for future app roles, surveyed for license and VRAM.

| Category | Model or project | License | VRAM (published or estimate) | Permissiveness | App role needed | Source URL |
| --- | --- | --- | --- | --- | --- | --- |
| Video background removal | BEN2 | MIT | about 2 to 4 GB estimate, 94.6M params | permissive | existing remove_background video role | https://huggingface.co/PramaLLC/BEN2 |
| Video matting | MatAnyone 2 | NTU S-Lab 1.0 | about 2 to 4 GB estimate, 35.3M params | non-commercial | existing role | https://github.com/pq-yang/MatAnyone2/blob/main/LICENSE.txt |
| Relight | Qwen-Image-Edit 2509 Relight LoRA | Apache-2.0 | about 12 GB estimate | permissive but on the older edit model | new relight role | https://huggingface.co/dx8152/Qwen-Image-Edit-2509-Relight |
| Relight | IC-Light | code Apache-2.0, weights creativeml-openrail-m | about 8 to 10 GB estimate | unclear | new relight role | https://huggingface.co/lllyasviel/ic-light |
| Video inpaint and outpaint | LTX-2.3 22B IC-LoRA In-Outpainting | LTX-2 Community License (free under 10M USD yearly revenue) | 32 GB | unclear | new role | https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-In-Outpainting |
| Motion transfer and pose control | LTX-2.5 union control and motion track IC-LoRAs | LTX-2.x Community License | 32 GB | unclear | new role | https://github.com/Lightricks/LTX-2/blob/main/LICENSE-2_x |
| Lip sync | InfiniteTalk | Apache-2.0 | about 24 to 40 GB estimate | permissive | new lip sync role | https://github.com/MeiGen-AI/InfiniteTalk |
| Lip sync | LatentSync 1.5 | code Apache-2.0, weights openrail++ | about 8 to 12 GB estimate | unclear | new role | https://huggingface.co/ByteDance/LatentSync-1.5 |
| Text to speech | IndexTTS2 | bilibili Model Use License | about 6 to 8 GB estimate | unclear | new tts role | https://github.com/index-tts/index-tts/blob/main/LICENSE |
| Text to speech | VibeVoice 1.5B | MIT | about 8 to 12 GB estimate, 2.7B params | permissive | new tts role | https://huggingface.co/microsoft/VibeVoice-1.5B |
| Audio from text | LTX-2.5 T2A | LTX-2.x Community License | 32 GB | unclear | new audio role | https://huggingface.co/api/models/Lightricks/LTX-2.5 |
| Image to 3D | TRELLIS 2 | MIT | 24 GB minimum, 4B params | permissive | new 3d role | https://huggingface.co/microsoft/TRELLIS.2-4B |
| Image to 3D | Hunyuan3D 2.x | Tencent Hunyuan 3D Community License (EU, UK and South Korea excluded) | 6 GB shape or 16 GB shape and texture | unclear | new 3d role | https://github.com/Tencent-Hunyuan/Hunyuan3D-2 |

None of these is in the pack. This feeds the app roadmap.
