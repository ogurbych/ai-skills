# Review and QA

The script finds measurable defects. Only a person watching the whole video with sound finds the rest.

## What the user looks for

- content that appears twice (the rundown at the start is the only exception)
- background noise, volume jumps
- "um", "aaa", "like", "how to say", false starts
- words or phrases cut at the start or end
- visuals that are displaced, cropped, too early, too late, or simply a bad idea
- anything confidential, on screen or spoken
- filler that a potential client does not need

Ask for time codes: "around 00:03-00:05", "at 03:45".

## Fixing by time code

1. Look up the time in `work/timeline.json`. Source time = `source_start` + (video time - `start`) + the length of any `remove` ranges before it.
2. Get exact word boundaries from `work/transcripts/<source>/words.json`.
3. Edit only that segment, render the preview, and watch from 3 seconds before to 3 seconds after the fix.
4. Later time codes shift after every cut. Work from the end of the video to the beginning, or look each one up again.

| Defect | Fix |
| --- | --- |
| Filler word | `remove` range. Keep it if cutting makes the voice jump |
| Clipped word | Move `start` or `end` by 0.1-0.2 s |
| Visible jump after a cut | Place a visual or a quote over it |
| Background noise | `01_transcribe_sources.py --only <source> --denoise`; used automatically afterwards |
| Voice sounds metallic after denoising | `"use_denoised": false` for that source |
| Wrong word in subtitles | Add it to `glossary` in `project.json` |

## Reading the QA report

- **Must fix:** confidential terms, audio and video of different length, a render that does not match the plan.
- **Check:** possible fillers, repeats, dead air, clipped words. Listen to each one; some are natural speech.
- Whisper drops many hesitations even when prompted to keep them, so a clean report does not mean clean audio.

## 4K

`--uhd` upscales the 1080p master. YouTube then uses a better codec, so the video looks cleaner, but no detail is added. If the interviews were recorded in 4K, set `width` and `height` in `project.json` to 3840 and 2160 instead.
