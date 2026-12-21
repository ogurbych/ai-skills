# Video Growth Engine Skill

An end-to-end agent skill that turns a single raw video file (1 video track + 1 audio track) into a cleaned, visually enriched, SEO/AEO-indexed YouTube video, a companion WordPress blog post (created or updated via WPVibe with `VideoObject` schema), and a multi-day scheduled Short-form distribution campaign across all social channels.

Built for **Antigravity**, **Claude Code**, and **Codex** agents following the standard progressive-disclosure `SKILL.md` format.

---

## Pipeline Overview

```mermaid
flowchart TD
    A["Input: Raw Video (1 Video + 1 Audio Track)"] --> B["Stage 1: Extract Audio & Local Whisper SRT"]
    B --> C["Clean-Edit Video (Silence / Filler / Stumble Cuts) + Resync Clean SRT"]
    C --> D["Stage 2: Domain Visual Enrichment (Reusable Inserts) + 4 Thumbnails"]
    D --> E["Stage 3: Live SEO/AEO Research + Metadata + AI Disclosure Check"]
    E --> F["Stage 4: Publish Full YouTube Video (Links to Blog/Service)"]
    F --> G{"Company Blog Post Exists?"}
    G -- "No" --> H["Draft & Publish SEO/AEO Blog Post via WPVibe"]
    G -- "Yes" --> I["Embed 16:9 Video + VideoObject JSON-LD via WPVibe"]
    H --> I
    I --> J["Stage 5: Slice into Optimal N Fragments (4:5 LinkedIn + Faceless 9:16)"]
    J --> K["Stage 6: Generate N Daily Scheduled Jobs (1 Short/Day, Incl. Weekends)"]
    K --> L["Fan-Out Across All Channels + Network Lead Tagging + First-Comment Links"]
```

---

## What It Produces

1. **Cleaned Master Video + Proofread YouTube SRT (`Stage 1`)**
   - Extracts mono 16 kHz audio, runs local Whisper with word-level timestamps, detects dead air / filler / stumbles, renders a cleaned master MP4 (`-14 LUFS`, click-free fades), and deterministically remaps + proofreads a YouTube-ready `.srt` (≤42 chars/line, ≤2 lines/cue, domain glossary corrected).
2. **Enriched 16:9 Master + Reusable Visual Inserts + Thumbnails (`Stage 2`)**
   - Generates standalone reusable visual assets (`inserts/` + `manifest.json`) including charts, cards, and optional scientific renders (Open-Source PyMOL 3D + RDKit 2D), composites into the 16:9 master, and generates 4 high-CTR thumbnails with CTA scoring.
3. **Full YouTube Video + Company Blog Anchor (`Stages 3–4`)**
   - Publishes the full YouTube video with description links directly to the company blog post and/or target service page.
   - Uses **WPVibe** to either create a missing SEO/AEO blog post or update an existing one with a responsive `16:9` embed + `VideoObject` JSON-LD schema (`Clip` chapters), cache flush, and live desktop/mobile visual QA.
4. **Platform-Native Short Variants (`Stage 5`)**
   - Slices the cleaned master into the optimal number `N` of standalone 35–60s hooks and renders:
     - **4:5 (`1080×1350`)** for LinkedIn feed (zero blurry pillarboxes)
     - **Faceless 9:16 (`1080×1920`)** for YouTube Shorts, Instagram Reels, TikTok, and X (safe-zone karaoke captions clear of right-side icons & bottom bars + CTA pill)
     - **Dual-Host 9:16 (`1080×1920`)** optional variant when on-camera faces are desired
5. **N Daily Scheduled Fan-Out Jobs (`Stage 6`)**
   - Generates **`N` scheduled daily jobs** (one Short per day across **all 7 days including weekends**, never blasting all clips at once).
   - **Network lead tagging:** Tags 5–10 fresh, non-overlapping 1st-degree ICP leads per LinkedIn post (tracked in a dedup ledger so leads are never repeated).
   - **First-comment links everywhere:** Posts a first comment / reply with links to **both the full YouTube video and the company blog post** on every platform (LinkedIn Company, Personal LinkedIn, YouTube Shorts, X, Instagram Reels, TikTok).

---

## Repository Layout

```text
video-growth-engine-skill/
├── README.md
├── LICENSE
├── install.sh
└── skill/
    └── video-growth-engine/
        ├── SKILL.md                            # Main agent skill runbook
        ├── scripts/
        │   ├── 01_ingest_and_transcribe.py     # ffprobe + WAV extract + Whisper + silence/cut draft
        │   ├── 02_clean_edit_and_resync.py     # FFmpeg cut-edit + loudnorm + SRT/JSON timecode resync
        │   ├── 03_render_shorts.py             # 4:5 LinkedIn, Faceless 9:16, Dual-Host 9:16 + QA grid
        │   └── 04_generate_schedule.py         # Generates N daily sidecar.json jobs + distribution queue
        ├── references/
        │   ├── pipeline-stages.md              # Detailed SOP for editing, enrichment, thumbnails, SEO/AEO
        │   ├── platform-playbooks.md           # Channel specs, browser upload guardrails, lead tagging, first comments
        │   └── wpvibe-blog-aeo.md              # WPVibe blog creation/embed, VideoObject schema, visual QA
        └── templates/
            ├── config.example.json             # Zero-dependency JSON config (brand, channels, timezone, ICP)
            ├── config.example.yaml             # Optional YAML variant (requires PyYAML)
            ├── cut_plan.example.json           # Stage 1 edit cut list schema
            ├── shorts_manifest.example.json    # Stage 5 optimal N-fragment manifest schema
            └── sidecar.example.json            # Antigravity scheduled automation template
```

---

## Prerequisites

- **CLI / Python:** `ffmpeg`, `ffprobe`, Python 3.10+, `pillow`, `numpy` (optional: `pyyaml` for `.yaml` configs)
- **Local ASR:** `openai-whisper` (`whisper` CLI) or `faster-whisper`
- **Optional (Life Sciences / Biotech visuals):** `rdkit`, Open-Source `pymol` (`pymol-open-source`, watermark-free)
- **Optional MCP / Agent Tools:**
  - `wpvibe` MCP server (for WordPress blog creation, embedding, and cache flush)
  - Browser automation subagent (for multi-channel publishing & live visual QA)
  - SEO connector (e.g., DataForSEO) for live YouTube & Search keyword research
  - Image-generator subagent for 4-option thumbnail generation

---

## Installation

Install into Antigravity (global `~/.gemini/config/skills/`) or cross-agent (`~/.agents/skills/`):

```bash
chmod +x install.sh
./install.sh
```

Or install into a specific project workspace:

```bash
./install.sh --workspace /path/to/your/project
```

Then copy `skill/video-growth-engine/templates/config.example.json` to your working project directory as `config.json` and fill in your brand tokens, channel URLs, timezone, and ICP lead-filtering rules. (Local `config.json` / `config.yaml` files are gitignored.)

---

## Quick Usage (with your Agent)

```text
Use the video-growth-engine skill on /path/to/raw_video.mp4 with my config.yaml.
Start with Stage 1 (audio extraction, Whisper SRT, clean video edit, and resynced SRT) and pause for my approval before Stage 4 live publishing.
```

---

## Security & Operational Guardrails

- **No credentials in repo:** Never store social passwords or API tokens in `config.yaml` or scripts; rely on persistent browser sessions and local keychain/env vars.
- **No blind blasts:** All `N` daily scheduled Antigravity automations are written **DISABLED** by default until explicitly enabled by the user.
- **Zero-bypass browser safety:** Never bypass logins, 2FA, CAPTCHAs, or platform upload dialogs; pause cleanly for user sign-in or file selection where required.
- **Confidentiality filters:** Define excluded accounts, clients, agencies, and restricted titles in your local `config.yaml` before lead tagging.
