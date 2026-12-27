# User Approval Gates & Automatic Fan-Out Scheduling Runbook

Never execute destructive edits, live website changes, live social publishing, or background scheduled automations without explicit user sign-off at the gates below.

---

## Mandatory User Approval Gates

### Gate 1 — Stage 1 Cut Plan (Before Clean Video Render)
- After running `01_ingest_and_transcribe.py`, show the user:
  - Source duration vs estimated cleaned duration
  - Number of silence/stumble/hallucination cuts proposed in `work/cut_plan.json`
- Proceed to `02_clean_edit_and_resync.py` once approved (or immediately if the user explicitly asked for full end-to-end Stage 1 in one pass).

### Gate 2 — Thumbnails, Titles & SEO Pack (Before YouTube Publish)
- Present:
  - All 4 `1280×720` thumbnails + ranked CTA/CTR recommendation
  - Top 3 Title options aligned with the winning thumbnail
  - YouTube description confirming clickable links to the **company blog post and/or target service page** in the opening lines
  - YouTube AI disclosure check (`No` when real people/voices are unaltered)
- Ask the user to pick the winning thumbnail and title (via `ask_question` when available).

### Gate 3 — Live WordPress Blog Edit via WPVibe (Before Website Publish)
- Present a **numbered approval list** of exact WordPress changes before touching the live site:
  1. New SEO/AEO blog post draft (slug, H1, outline, CTA) **OR** exact embed location on existing post
  2. Responsive `16:9` YouTube embed wrapper
  3. `VideoObject` JSON-LD schema with `Clip` chapters
  4. Cache flush + live desktop/mobile visual QA
- Apply ONLY approved numbered items.

### Gate 4 — Automatic Daily Fan-Out Scheduling & Live Social Rollout (Before Stage 6)
After Stage 5 Shorts (`4:5` LinkedIn + faceless `9:16`) pass visual QA, present the complete `N`-day rollout plan:
- Exact number of optimal fragments `N`
- Exact calendar dates (`Day 1..N`, **7 days/week including Saturdays and Sundays**) and local posting time (`CRON_TZ`)
- Target channels (LinkedIn Company, Personal LinkedIn, LinkedIn Newsletter on Day 1, Company & Personal YouTube Shorts, X, Company & Personal Instagram Reels, TikTok)
- Confirmation of mandatory lead-tagging filters + dedup ledger and mandatory first-comment links (`youtube_url` + `blog_url`) on every platform

Then ask the user via `ask_question`:
- **Question:** `"Approve the N-day fan-out schedule (1 Short/day across all channels, including weekends)?"`
- **Options:**
  1. `(Recommended) Publish Short 01 live now, then auto-schedule Days 2..N`
  2. `Auto-schedule all N Shorts starting tomorrow (1/day including weekends)`
  3. `Generate schedule files only (review before installing automations)`

---

## Automatic Fan-Out Scheduling Procedure (After Gate 4 Approval)

### Step 1 — Announce Creation & Run `04_generate_schedule.py --install`
Before writing into `~/.gemini/config/sidecars/`, output a short plain message naming the automations being created (do not expose internal `sidecar.json` details to the user), then execute:

```bash
python3 ./scripts/04_generate_schedule.py \
  --manifest "./work/shorts_manifest.json" \
  --config "./config.json" \
  --youtube-url "https://youtu.be/<VIDEO_ID>" \
  --blog-url "https://example.com/blog/your-post/" \
  --service-url "https://example.com/services/target-service/" \
  --shorts-dir "./output/shorts" \
  --start-date "YYYY-MM-DD" \
  --day-offset 1 \
  --preseed-leads "./schedules/tagged_leads_ledger.json" \
  --out-dir "./schedules" \
  --install
```
*(Use `--day-offset 0` when scheduling all `N` days from Day 1; use `--day-offset 1` and `--preseed-leads` when Day 1 / Short 01 was just published live so Days `2..N` never re-tag Day 1's leads.)*

### Step 2 — Verify Live Discovery (Read-Only)
Wait ~10 seconds if needed for the Language Server scan loop, then run:
```bash
python3 ./scripts/05_verify_schedules.py --queue "./schedules/distribution_queue.json"
```
Confirm all `N` (or `N-1`) scheduled automations appear as discovered (`DISABLED` / `SIDECAR_STATUS_STOPPED`).

### Step 3 — Surface Disabled State & `<automation-card>` Enablement Pills
> **NEVER enable scheduled automations programmatically** (never edit `~/.gemini/config/config.json` or call sidecar enable RPCs).

Start your message to the user with a bold first line stating that the automations are **created DISABLED and will not run until enabled**, followed by each `<automation-card sidecar-id="<id>"></automation-card>` on its own raw line, then ask via `ask_question`:
- `(Recommended) I've enabled them — verify live schedule status now`
- `I'll enable them later / leave them disabled for now`

### Step 4 — Verify Enabled State & Next Execution Timestamps
Once the user confirms they enabled the cards, re-run:
```bash
python3 ./scripts/05_verify_schedules.py --queue "./schedules/distribution_queue.json"
```
Report the confirmed **`enabled: true`**, **`SIDECAR_STATUS_RUNNING`**, and exact **absolute UTC + local `CRON_TZ` next run timestamps** for every single scheduled day! Remind the user to disable or remove the dated jobs after Day `N` completes (standard 5-field cron matches that calendar date annually).
