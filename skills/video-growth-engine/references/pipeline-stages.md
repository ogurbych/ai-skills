# Pipeline Stages Reference (Stages 1–3 & 5)

Detailed operational standards for video editing, visual enrichment, thumbnails, SEO/AEO research, and short-form slicing.

---

## Stage 1 — Raw Video Cleaning & Timecode Resync

### Input Validation
- Confirm via `ffprobe` that the input file contains **1 video stream** and **1 audio stream**.
- Record source resolution (`width x height`), frame rate (`r_frame_rate`), duration, and audio sample rate.

### Audio Extraction & Transcription
- Extract `16 kHz` mono PCM WAV (`-vn -ac 1 -ar 16000 -c:a pcm_s16le`) for highest Whisper accuracy.
- Run local Whisper with `--word_timestamps True` (`--output_format all`) so both `.srt` and word-level `.json` are preserved.

### Cleaning Rules (`cut_plan.json`)
- **Silences / dead air:** Trim silence gaps longer than `0.75s` (keep `0.15s` pre-roll and `0.15s` post-roll so speech sounds natural, never clipped).
- **Verbal stumbles / retakes / setup chatter:** Inspect `raw_transcript.srt` and remove false starts, mic checks, off-topic intros/outros, or repeated takes.
- **Trailing Whisper hallucinations:** Whisper frequently hallucinates `"Thank you."`, `"Thanks for watching."`, or repeats the last sentence over trailing room tone — always strip cues after the final real spoken word.
- **Audio polish:** Apply short `0.03s` audio crossfades / edge fades at segment boundaries to prevent clicks/pops, and normalize loudness to `-14 LUFS` (`loudnorm=I=-14:TP=-1.5:LRA=11`) for YouTube & social playback consistency.

### Clean YouTube SRT Rules (`youtube_clean.srt`)
- **Post-cut timecodes:** Deterministically remap every word timestamp through the exact kept segments in `cut_plan.json` (and optionally run a verification Whisper pass on `clean_master.mp4` if frame rounding drifted >100 ms).
- **Formatting:** Maximum **42 characters per line**, maximum **2 lines per cue**, natural phrase breaks, clean punctuation.
- **Domain glossary:** Fix ASR errors on scientific/technical/brand terms using `glossary.json` (e.g., `"R-squared"` → `"R²"`, `"log D"` → `"logD"`, `"the new motor"` → `"Tanimoto"`).
- **Privacy / naming policy:** Strip speaker surnames or restricted names if configured in `config.yaml` (`redact_terms`).

---

## Stage 2 — Visual Enrichment & Reusable Assets

### Standalone Reusable Inserts (`inserts/`)
- Save every visual insert as an independent file under `inserts/` alongside `inserts/manifest.json` (`id`, `start_s`, `end_s`, `entity`, `file`, `width`, `height`) so inserts can be reused in future videos or decks.
- Match each insert's exact entry/exit timestamp to the cleaned transcript (`work/youtube_clean.srt`) — never composite onto the unedited raw timeline.

### Scientific / Domain Visual Tooling Gotchas
- **3D Molecules (PyMOL):** Use **Open-Source PyMOL** (`pymol-open-source`, e.g. via conda/micromamba). **Never** use an expired commercial/evaluation PyMOL app — it stamps `"No License File - For Evaluation Only"` across every PNG.
- **2D Molecules (RDKit):** Render crisp transparent-background 2D structures via `rdkit.Chem.Draw.rdMolDraw2D.MolDraw2DCairo` matched to brand colors.
- **Font Glyph Safety:** Many commercial display TTFs lack Unicode glyphs like `²`, `✓`, `⊘`, or `Δ` (rendering ugly `(?)` boxes). Always draw `R²` with a raised superscript `2` helper and draw icons/checkmarks as clean vector paths.

### Compositing & Frame Verification
- Composite inserts onto `clean_master.mp4` using FFmpeg with lossless audio stream copy (`-c:a copy`) when audio is already normalized.
- Extract 1 frame per insert + contact sheet (`qa/inserts_qa_grid.jpg`) and inspect visually to confirm:
  - Zero overlapping text or clipped borders
  - Zero evaluation watermarks
  - Exact frame count and A/V duration match (`ffprobe`)

### High-CTR Thumbnails (4 Options + CTA Scoring)
- Generate **4 distinct `1280×720` PNG options** following the **MrBeast clarity pattern** adapted to the company's design system:
  - High foreground/background contrast
  - Maximum **3–5 bold words** (legible at mobile `160px` width)
  - One unmistakable visual focal tension (e.g., score shock, before/after split, clear human expression or bold data contrast)
- Score all 4 options across Mobile Legibility, Curiosity Gap, Topic Clarity, Brand Consistency, and Expected CTR/CTA; recommend #1 winner clearly.

---

## Stage 3 — Live SEO / AEO Research & YouTube Policy

- Run live keyword & YouTube trend research (e.g., DataForSEO) for:
  - Primary head term + YouTube search volume & difficulty
  - Long-tail problem queries (buyer intent / AEO questions)
  - Related cluster terms matching the company blog pillar structure
- Produce:
  - **3 Title options** (≤65 chars ideal so mobile doesn't truncate) aligned with the winning thumbnail
  - **YouTube Description:**
    - Lines 1–2 MUST include direct clickable links to the **company blog post** and/or **target service page**
    - Timestamped chapters (`00:00`, ...) matching `VideoObject` `Clip` schema on the blog
    - Concise summary + 3–5 hashtags
  - **YouTube Tags:** ≤500 characters total, mixing exact head terms, problem terms, and brand name
- **YouTube Altered / Synthetic Content Disclosure:**
  - If real people, real voices, and real facts were **not** synthetically altered or cloned (only standard slides, charts, 2D/3D renders, or B-roll added), select **No** for Altered Content.
  - Only select **Yes** if realistic synthetic people, voices, or fabricated scenes are shown.

---

## Stage 5 — Short-Form Fragment Selection

- Analyze the cleaned transcript as a social growth strategist to determine the **optimal number of standalone Shorts `N`** (typically `4–8` fragments for a 5–15 minute video).
- Every fragment MUST pass the 4-part standalone test:
  1. **Immediate 3-second hook** (metric, contradiction, or sharp question — zero slow throat-clearing)
  2. **Self-contained context** (makes complete sense without watching the rest of the interview)
  3. **Concrete proof or framework** (numbers, visual proof, or step-by-step takeaway)
  4. **Clean duration (`35–60s`)** ending on a natural vocal landing
- Render platform-native formats via `scripts/03_render_shorts.py`:
  - **4:5 (`1080×1350`)** for LinkedIn feed
  - **Faceless 9:16 (`1080×1920`)** for YouTube Shorts, Instagram Reels, TikTok, and X (leaves `x=890..1080` clear of right-side icons and `y>1640` clear of bottom UI bars)
  - Visually inspect QA contact sheets before scheduling Stage 6.
