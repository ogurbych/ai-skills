# Multi-Channel Publishing Playbooks, Lead Tagging & Browser Guardrails (Stage 6)

Hard-won operational rules for reliable, high-conversion daily Shorts distribution across all social channels.

---

## 1. Daily Scheduling Model (Never Blast All Shorts at Once)

- If Stage 5 identified **`N` optimal video fragments**, create **`N` separate scheduled daily jobs** (`Day 1` through `Day N`) using `scripts/04_generate_schedule.py`.
- **Cadence:** **1 Short per calendar day, 7 days/week (including Saturdays and Sundays)** at the configured `CRON_TZ` local time.
- **Antigravity Automation Safety:**
  - Write each job to `~/.gemini/config/sidecars/<job-id>/sidecar.json` with `"builtin": "schedule"` and `"restart_policy": "always"`.
  - Every new automation starts **DISABLED** by design — NEVER programmatically enable it; surface `<automation-card sidecar-id="<job-id>"></automation-card>` so the user explicitly enables it.

---

## 2. Mandatory Universal Rules (Every Day, Every Platform)

### A. First-Comment Links on ALL Platforms
Keep main post bodies clean and native; **immediately after publishing**, post a **first comment** (or self-reply on X) linking **both the full YouTube video and the company blog post**:

> Full breakdown on YouTube: `<youtube_url>`
> Full written guide & checklist: `<blog_url>`

Apply this on:
1. LinkedIn Company Page (first comment)
2. Personal LinkedIn (first comment)
3. YouTube Shorts — Company & Personal (first comment, pinned if available)
4. X (immediate self-reply to the video post)
5. Instagram Reels — Company & Personal (first comment)
6. TikTok (first comment, pinned if available)

### B. Original YouTube Video Description Links
On the original full-length YouTube video (and Shorts descriptions), always include clickable links to the **company blog post** and/or **target service page** within the top 2–3 lines (above the "Show more" fold).

### C. Network Lead Tagging on LinkedIn (5–10 Fresh ICP Leads per Post)
On every LinkedIn Company Page post AND every Personal LinkedIn post:
1. Select **5–10 best-matching 1st-degree connections** from the user's network relevant to the video topic.
2. **Zero overlap:** Never tag the same person on both Company Page and Personal LinkedIn on the same day, and do not re-tag anyone already listed in `schedules/tagged_leads_ledger.json` for this campaign.
3. **Strict Qualification & Exclusion Filters** (configured in `config.yaml`):
   - **INCLUDE ONLY:** Relevant decision-makers, R&D leads, scientific/technical leaders, or buyers at revenue-generating product companies or verified funded startups.
   - **NEVER TAG:** BD/sales/recruiting titles, competing agencies/dev shops, unfunded hobby projects, employees of your own company, or any confidential/excluded client or partner listed in `config.yaml`.
4. **Mention Privacy Handling:** If LinkedIn shows `"can't be mentioned"` for a connection due to their privacy settings, remove them cleanly and replace with the next qualified 1st-degree lead.
5. Append newly tagged names + profile URLs to `schedules/tagged_leads_ledger.json` after publishing.

---

## 3. Channel-by-Channel Formatting & Posting Specs

| # | Channel | Video Variant | Copy & Settings Notes |
|---|---|---|---|
| 1 | **LinkedIn Company Page** | `linkedin_4x5` (`1080×1350`) | Zero blurry sidebars. Short hook + key insight + 5–10 `@mentions` + first comment with YouTube + Blog links. |
| 2 | **Personal LinkedIn** | `linkedin_4x5` (`1080×1350`) | Founder voice (plain, concise, engineer-like, no hype). 5–10 fresh `@mentions` + first comment with YouTube + Blog links. |
| 3 | **LinkedIn Newsletter** *(Day 1 / Anchor)* | 16:9 Winning Thumbnail cover + embedded full YouTube URL | Publish once on Day 1 for the anchor video; link directly to full YouTube video and blog post. |
| 4 | **Company YouTube Shorts** | `faceless_9x16` (`1080×1920`) | Title ≤100 chars with `#shorts`, Description linking blog/service + full YouTube video, Audience = No, Altered Content = No, **link Related Video** to full YouTube video (`VIDEO_ID`), Public + first comment. |
| 5 | **Personal YouTube Shorts** | `faceless_9x16` (`1080×1920`) | Same SEO title/description linking full YouTube video + blog/service, Audience = No, Altered Content = No, Public + first comment. (Skip Related Video if full video lives on Company channel.) |
| 6 | **X (Twitter)** | `faceless_9x16` (`1080×1920`) | ≤280 chars (URL = 23 chars via t.co). Strong hook + blog link, then immediate self-reply with full YouTube video + blog links. |
| 7 | **Company Instagram Reels** | `faceless_9x16` (`1080×1920`) | Create → Post → **MUST select Original (9:16) in crop tool** (otherwise IG square-crops!) → Sound ON → caption + hashtags → Share → first comment with YouTube + Blog links. |
| 8 | **Personal Instagram Reels** | `faceless_9x16` (`1080×1920`) | Switch/sign in to personal account → same **Original (9:16)** crop + Sound ON → adapted founder caption → Share → first comment with YouTube + Blog links. |
| 9 | **TikTok** | `faceless_9x16` (`1080×1920`) | Upload via TikTok Studio (`tiktok.com/tiktokstudio/upload`) → clear auto-filled filename → paste punchy caption + hashtags → Everyone (Public), AI-generated toggle OFF, Sound ON → Post → first comment with YouTube + Blog links. |

---

## 4. Critical Browser Automation Guardrails

1. **Sequential Upload Rule (CRITICAL):**
   - Browser upload staging (`<ArtifactDir>/browser_sandbox/uploads/`) is automatically wiped on **cross-domain navigation** AND whenever **any browser subagent exits its turn**.
   - **NEVER run two uploading browser subagents concurrently.** Always process one platform at a time: stage file → run single-platform upload & publish turn → verify screenshot → stage next file.
2. **Single-Turn Upload-to-Publish Rule:**
   - Platforms like LinkedIn, X, Instagram, and TikTok stream local file bytes only when clicking **Post / Share**. Never pause a browser turn between attaching a local video and clicking **Post** — doing so wipes the staged file and triggers `"Network connection failed"`.
3. **YouTube Studio Manual File-Selection Handling:**
   - Automated file selection may be restricted on `studio.youtube.com`. Open the Upload dialog to **Select files**, notify the user with the exact local file path, and once selected, complete Title, Description, Related Video, Audience/AI settings, Public Publish, and first comment automatically.
4. **Never Bypass Auth or CAPTCHAs:**
   - Never store raw passwords in code or prompts. If any platform shows a login screen, 2FA, or CAPTCHA, leave the screen visible and pause cleanly for the user.
5. **Visual Proof Before Logging:**
   - Inspect the final screenshot of every published post + first comment before updating `schedules/distribution_queue.json`.
