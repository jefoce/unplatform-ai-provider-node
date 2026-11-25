---
name: "interpolate-rife-director"
description: "Run the Interpolate RIFE flow: pick a mode, read the output frame rate, and judge when interpolation helps."
---

# Interpolate RIFE Director

This flow resamples one reference video with RIFE VFI. There is no prompt. The mode control picks the multiplier and the output frame rate.

The work is choosing the mode and checking motion. Interpolation invents frames, it cannot recover detail that was never shot.

## WORKFLOW

1. **Check the source.** A stable clip with clear motion and a steady frame rate works best. Check the frame rate first.
2. **Pick the mode.** `x2` doubles the frame count and the frame rate and keeps the duration. `x4` quadruples both. `slow` doubles the frame count and keeps the source frame rate, so playback runs at half speed.
3. **Run the flow.** One video reference, no prompt.
4. **Check motion.** Look at fast pans, hands and thin objects. RIFE leaves warping where motion is ambiguous.
5. **Check the frame rate.** The app reports the output rate. `x2` and `x4` raise it, `slow` keeps it.

## WHEN IT WORKS

- Live action with steady camera motion
- Slow motion plates that need a smoother playback
- Animation and motion graphics with clean edges
- Clips up to a few seconds at 1080p

## WHEN IT STRUGGLES

- Fast occlusion, crossing limbs and overlapping subjects
- Very low frame rate sources with long exposure
- Heavy motion blur
- Text and fine repeating patterns
- Long clips at high resolution, where memory use grows with the frame count

Say so before the run. A mode that doubles frames can still show warping at a hard cut.

## OUTPUT

- `images` input takes the interpolated frames.
- `fps` input takes the computed frame rate.
- The output is silent. The audio stream from the reference is not carried.
- Format `mp4`, preview on.

## MODES

| Mode | Multiplier | Output fps | Duration |
|---|---|---|---|
| `x2` | 2 | source fps x 2 | same as source |
| `x4` | 4 | source fps x 4 | same as source |
| `slow` | 2 | source fps | twice the source |

The default is `x2`.

## QUALITY CHECK

- One video reference, no prompt.
- Mode matches the client request for frame rate or slow motion.
- Output frame rate stated to the client.
- Motion checked at full speed, not on a single frame.
- The client knows the output is silent.
