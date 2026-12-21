---
name: video-growth-engine
description: >-
  End-to-end video production, SEO/AEO publishing, and daily scheduled multi-channel
  Shorts distribution pipeline. Use when the user provides a raw video (1 video track,
  1 audio track) and wants to extract audio, transcribe SRT, clean-edit the video,
  resync timecodes, visually enrich the video, publish to YouTube and a WordPress
  blog (creating or updating the post via WPVibe with VideoObject schema), slice into
  optimal Shorts, and schedule one Short per day (including weekends) across all
  social channels with network lead tagging and first-comment links.
---

# Video Growth Engine

Turns a single raw video (`1 video track + 1 audio track`) into a complete omnichannel content campaign: cleaned & enriched YouTube anchor video, SEO/AEO company blog post via WPVibe, platform-native Shorts, and **`N` daily scheduled distribution jobs** (1 Short/day across all channels, including weekends).

Read detailed references only when entering each stage:
- Editing, visual enrichment, thumbnails & SEO/AEO: [pipeline-stages.md](./references/pipeline-stages.md)
- WPVibe blog creation/embed & `VideoObject` schema: [wpvibe-blog-aeo.md](./references/wpvibe-blog-aeo.md)
- Platform formatting, browser upload guardrails, lead tagging & first-comment rules: [platform-playbooks.md](./references/platform-playbooks.md)

---

## Expected Input & Setup

1. **Raw video:** Single MP4/MOV file with **1 video track and 1 audio track**.
2. **Project config:** Load the user's `config.json` (or `.yaml` — initialize from [config.example.json](./templates/config.example.json) or [config.example.yaml](./templates/config.example.yaml)) defining:
   - Brand tokens (colors, fonts, logo path, optional surname/PII redaction list)
   - Target service / blog URL and WordPress site identifier (for WPVibe)
   - Social channels (LinkedIn Company, Personal LinkedIn, LinkedIn Newsletter, Company YouTube, Personal YouTube, X, Company Instagram, Personal Instagram, TikTok)
   - ICP lead-tagging rules & strict exclusion list (clients, agencies, BD/sales roles, restricted names)
   - Timezone (`CRON_TZ`, IANA name) and daily posting hour

---

## Stage 1 — Ingest, Transcribe, Clean-Edit & Resync SRT (Mandatory First Step)

Never skip directly to enrichment or Shorts on an uncleaned raw video.

1. **Extract audio, transcribe with word timestamps, and draft cut plan:**
   ```bash
   python3 ./scripts/01_ingest_and_transcribe.py \
     --input "/path/to/raw_video.mp4" \
     --workdir "./work" \
     --whisper-model medium
   ```
   - Validates stream layout (`ffprobe`: 1 video + 1 audio track), extracts `audio_16k.wav`, runs local Whisper (`--word_timestamps True`) to produce `raw_transcript.srt` + `raw_words.json`, and detects dead air (`>0.75s`), trailing ASR hallucinations, and candidate cut boundaries into `work/cut_plan.json`.
2. **Review & refine `cut_plan.json`:**
   - Inspect `raw_transcript.srt` and `work/cut_plan.json` to also remove false starts, verbal stumbles, off-topic chatter, or retakes while preserving natural breathing room (`120–180 ms` pad around cuts).
3. **Clean-edit video & update SRT with exact post-cut timecodes:**
   ```bash
   python3 ./scripts/02_clean_edit_and_resync.py \
     --input "/path/to/raw_video.mp4" \
     --cut-plan "./work/cut_plan.json" \
     --raw-words "./work/raw_words.json" \
     --workdir "./work" \
     --glossary "./glossary.json" \
     --loudnorm
   ```
   - Produces:
     - `work/clean_master.mp4` (frame-accurate cuts, click-free audio fades, `-14 LUFS` loudness normalization)
     - `work/youtube_clean.srt` (exact post-cut timecodes, ≤42 chars/line, ≤2 lines/cue, domain terms fixed, optional PII/surnames redacted, no trailing Whisper hallucinations)
     - `work/clean_words.json` (word-level post-cut timestamps for Shorts karaoke captions)
   - Optional verification: run `--realign-whisper` if heavy edits shifted cadence, and verify frame count + A/V sync via `ffprobe`.

---

## Stage 2 — Visual Enrichment & Thumbnails

See [pipeline-stages.md](./references/pipeline-stages.md) for full asset & QA guidelines.

1. **Entity & cue extraction:** Extract key metrics, concepts, frameworks, and domain entities from `work/youtube_clean.srt` with exact start/end timestamps.
2. **Reusable standalone inserts:** Render every visual insert as a standalone file under `inserts/` + `inserts/manifest.json` so assets can be reused across future videos.
   - For chemistry/biotech videos: use **Open-Source PyMOL** (`pymol-open-source`, never watermarked evaluation builds) for 3D renders and **RDKit** for 2D renders.
   - Always check missing TTF glyphs (e.g., render `R²` with raised superscript `2` instead of unsupported Unicode glyphs).
3. **Composite & QA:** Composite inserts onto `work/clean_master.mp4` with lossless audio copy (`-c:a copy`) to produce `output/enriched_master.mp4`. Verify frames, duration, and zero text overlap via extracted QA frames.
4. **Thumbnails (4 options + CTA recommendation):** Generate 4 `1280×720` high-contrast thumbnails (MrBeast clarity pattern + brand design system), score expected CTR/CTA, and recommend the #1 winner.

---

## Stage 3 — Live SEO / AEO Research & Metadata Pack

1. Query live YouTube & Search demand (DataForSEO / available SEO connector) around the core topic and adjacent buyer queries.
2. Produce:
   - Top 3 Title options aligned with the winning thumbnail
   - SEO YouTube Description — **MUST link to the company blog post and/or target service page in the opening lines**
   - ≤500-character YouTube tag list
   - **YouTube AI Disclosure check:** If real speakers and real voices were NOT synthetically altered (standard charts/graphics/visuals only), set **Altered content = No**.

---

## Stage 4 — Anchor Publishing (YouTube + Company Blog via WPVibe)

Follow [wpvibe-blog-aeo.md](./references/wpvibe-blog-aeo.md) strictly. Always get user approval before publishing live edits to the company website.

1. **Publish full video on YouTube:**
   - Upload `output/enriched_master.mp4`, attach `work/youtube_clean.srt`, set the winning thumbnail, SEO title/tags, and description **linking directly to the company blog post and/or relevant service page**.
   - Record the live `youtube_url` (e.g., `https://youtu.be/<VIDEO_ID>`).
2. **Company Blog via WPVibe MCP:**
   - Check the company WordPress site via WPVibe (`list_sites`, `rest_api` search by topic/slug) to determine if a matching blog post already exists.
   - **If missing:** Draft a complete, AEO-structured SEO blog post grounded in the video transcript, aligned to the company's design system and topic cluster. Present for approval, then publish via WPVibe.
   - **If present:** Edit the post atomically via WPVibe to embed the YouTube video in a responsive `16:9` container (zero black bars or overflow) and inject valid `VideoObject` JSON-LD schema with `Clip` chapters so Google links the video and article as one AEO entity.
   - Flush page/sitemap/object caches and run live desktop + mobile visual QA in the browser.
   - Record the live `blog_url`. If the blog post was newly created, immediately verify that the original YouTube description contains the final live `blog_url`.

---

## Stage 5 — Optimal Short-Form Slicing & Multi-Aspect Rendering

1. **Determine optimal fragment count `N`:** Analyze `work/youtube_clean.srt` to select all standalone, high-retention 35–60s arcs (strong 3-second hook → concrete proof/metric → clear payoff). Write `work/shorts_manifest.json` following [shorts_manifest.example.json](./templates/shorts_manifest.example.json).
2. **Render platform-native variants for all `N` shorts:**
   ```bash
   python3 ./scripts/03_render_shorts.py \
     --video "./output/enriched_master.mp4" \
     --words "./work/clean_words.json" \
     --manifest "./work/shorts_manifest.json" \
     --config "./config.json" \
     --out-dir "./output/shorts" \
     --formats linkedin_4x5 faceless_9x16
   ```
   - `linkedin_4x5` (`1080×1350`): Native LinkedIn feed aspect ratio — zero gray pillarboxes.
   - `faceless_9x16` (`1080×1920`): Clean vertical video with zero speaker faces, universal safe-zone karaoke captions (clear of TikTok/Reels/Shorts right-side buttons and bottom bar), and CTA pill — ideal for YouTube Shorts, Instagram Reels, TikTok, and X.
   - `dual_host_9x16` (`1080×1920`): Optional variant when speaker cams are requested.
3. **Visual QA:** Inspect the generated QA contact sheets (`qa_grid_*.jpg`) before scheduling.

---

## Stage 6 — Daily Scheduled Fan-Out Distribution (1 Short / Day, Including Weekends)

**NEVER publish all `N` Shorts at once.** Distribute **1 Short per calendar day, 7 days/week (including Saturdays and Sundays)**, creating **`N` scheduled jobs** — one job per optimal video fragment.

1. **Generate `N` daily scheduled automation jobs + distribution queue:**
   ```bash
   python3 ./scripts/04_generate_schedule.py \
     --manifest "./work/shorts_manifest.json" \
     --config "./config.json" \
     --youtube-url "https://youtu.be/<VIDEO_ID>" \
     --blog-url "https://example.com/blog/your-post/" \
     --service-url "https://example.com/services/target-service/" \
     --shorts-dir "./output/shorts" \
     --start-date "YYYY-MM-DD" \
     --out-dir "./schedules"
   ```
   - Writes `N` Antigravity scheduled automation configs (`schedules/sidecars/<job-id>/sidecar.json`) with exact `CRON_TZ=<IANA_TZ>` dates covering consecutive days **including weekends**, plus `schedules/distribution_queue.json` and an empty `schedules/tagged_leads_ledger.json`.
   - When installing these into `~/.gemini/config/sidecars/<job-id>/sidecar.json`, follow the `automation` skill strictly:
     - Every newly created scheduled automation starts **DISABLED** — never enable it yourself; surface `<automation-card sidecar-id="<job-id>"></automation-card>` so the user enables each job after review.
2. **Mandatory per-day publishing rules (enforced inside every scheduled job prompt — see [platform-playbooks.md](./references/platform-playbooks.md)):**
   - **All available channels:** Publish the day's Short across LinkedIn Company Page, Personal LinkedIn, LinkedIn Newsletter (Day 1 / anchor edition), Company YouTube Shorts, Personal YouTube Shorts, X, Company Instagram, Personal Instagram, and TikTok.
   - **Network lead tagging (LinkedIn):** On EVERY LinkedIn post, tag **5–10 best-matching 1st-degree potential ICP leads** from the user's network. Use distinct, non-overlapping leads across Company Page vs Personal profile and across Days `1..N`, updating `tagged_leads_ledger.json`. Enforce all exclusion rules in `config.yaml` (no BD/sales titles, no agencies/dev shops, no restricted clients/partners, skip mention-restricted accounts).
   - **First-comment links on EVERY platform:** Immediately after publishing each Short, post a **first comment (or X self-reply)** containing clickable links to **both the full YouTube video (`youtube_url`) and the company blog post (`blog_url`)**.
   - **Sequential browser uploads:** Stage each upload file immediately before its single-platform browser turn and NEVER run two uploading browser subagents in parallel (turn exits wipe the shared upload sandbox). Attach → wait 100% upload → click Post within one continuous turn, and visually verify every live post via screenshot before logging the URL in `distribution_queue.json`.
