#!/usr/bin/env python3
"""
Stage 6: Generate N daily scheduled Antigravity automation jobs (one per optimal Short,
running 1 Short/day across ALL 7 days including weekends — never blasting all Shorts at once),
plus distribution_queue.json and tagged_leads_ledger.json.

Every generated scheduled job enforces:
- All enabled social channels (LinkedIn Company, Personal LinkedIn, Newsletter on Day 1,
  Company & Personal YouTube Shorts, X, Company & Personal Instagram Reels, TikTok)
- Network lead tagging (5-10 fresh non-overlapping 1st-degree ICP leads per LinkedIn post)
- First comment / self-reply linking BOTH full YouTube video AND company blog post on EVERY platform
- Sequential browser uploads (never concurrent uploads) + visual screenshot verification
"""
import argparse
import datetime as dt
import json
import re
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo


def load_config(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(raw)
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required for .yaml configs (`pip install pyyaml`), or use a .json config file."
        ) from exc
    return yaml.safe_load(raw)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def build_daily_prompt(
    day_num: int,
    total_days: int,
    run_date: dt.date,
    short: dict,
    cfg: dict,
    youtube_url: str,
    blog_url: str,
    service_url: str,
    shorts_dir: Path,
    queue_path: Path,
    ledger_path: Path,
) -> str:
    channels = cfg.get("channels", {})
    lead_cfg = cfg.get("lead_tagging", {})
    cid = short["id"]
    vid_4x5 = Path(short["video_4x5_path"]) if short.get("video_4x5_path") else (shorts_dir / "linkedin_4x5" / f"{cid}_linkedin_4x5.mp4")
    if short.get("video_9x16_path"):
        vid_9x16 = Path(short["video_9x16_path"])
    elif (shorts_dir / "faceless_9x16" / f"{cid}_faceless_9x16.mp4").exists():
        vid_9x16 = shorts_dir / "faceless_9x16" / f"{cid}_faceless_9x16.mp4"
    elif (shorts_dir / "youtube_shorts_faceless" / f"{cid}_yt_short.mp4").exists():
        vid_9x16 = shorts_dir / "youtube_shorts_faceless" / f"{cid}_yt_short.mp4"
    else:
        vid_9x16 = shorts_dir / "faceless_9x16" / f"{cid}_faceless_9x16.mp4"

    first_comment = (
        f"Full walkthrough on YouTube: {youtube_url}\n"
        f"Full article & checklist: {blog_url}"
    )

    enabled_lines = []
    for key, ch in channels.items():
        if not ch.get("enabled", False):
            continue
        if ch.get("day_only") and int(ch["day_only"]) != day_num:
            continue
        vfmt = ch.get("video_format", "faceless_9x16")
        vpath = vid_4x5 if vfmt == "linkedin_4x5" else vid_9x16
        enabled_lines.append(f"- {key}: {ch.get('url', '')} | video: {vpath}")

    exclude_titles = ", ".join(lead_cfg.get("exclude_titles", []))
    exclude_types = ", ".join(lead_cfg.get("exclude_company_types", []))
    exclude_explicit = ", ".join(lead_cfg.get("exclude_names_or_companies", [])) or "none configured"

    prompt = f"""Execute Day {day_num}/{total_days} ({run_date.isoformat()}) multi-channel Shorts distribution for Short `{cid}` using the `video-growth-engine` skill.

### Canonical Links
- Full YouTube video: {youtube_url}
- Company blog post: {blog_url}
- Target service page: {service_url}

### Enabled Channels & Video Files (Process ONE uploading platform at a time!)
{chr(10).join(enabled_lines)}

### Adapted Copy for `{cid}`
- YouTube Shorts Title: {short.get('youtube_title', short.get('hook_line_1', cid))}
- LinkedIn Company Copy: {short.get('linkedin_company_copy', '')}
- LinkedIn Personal Copy: {short.get('linkedin_personal_copy', '')}
- X Copy (<=280 chars): {short.get('x_copy', '')}
- Instagram Company Copy: {short.get('instagram_company_copy', '')}
- Instagram Personal Copy: {short.get('instagram_personal_copy', '')}
- TikTok Copy: {short.get('tiktok_copy', '')}

### Mandatory Non-Negotiable Rules
1. **Network Lead Tagging (LinkedIn Company & Personal):**
   - Read `{ledger_path}` first to avoid re-tagging anyone already tagged in this campaign.
   - Tag 5-10 fresh, non-overlapping 1st-degree ICP leads per LinkedIn post (distinct sets between Company Page and Personal LinkedIn).
   - ICP: {lead_cfg.get('icp_description', 'Relevant R&D and technical decision-makers')}
   - EXCLUDE titles: {exclude_titles}
   - EXCLUDE company types: {exclude_types}
   - EXCLUDE explicit names/accounts: {exclude_explicit}
   - Skip any connection with LinkedIn mention privacy restrictions and append all newly tagged names to `{ledger_path}`.
2. **First Comment / Reply on EVERY Platform:**
   - Immediately after publishing on EACH platform (LinkedIn Company, Personal LinkedIn, YouTube Shorts Company & Personal, X self-reply, Instagram Company & Personal, TikTok), post the first comment/reply verbatim:
     {first_comment}
3. **YouTube Shorts Settings:**
   - Include BOTH `{blog_url}` and `{service_url}` plus `{youtube_url}` in the Shorts description.
   - Audience = No (not made for kids), Altered content = No (unaltered real speakers/voices), link Related Video to `{youtube_url}` when on the same channel.
   - If YouTube Studio blocks automated file selection, open the Upload dialog and pause cleanly for the user.
4. **Instagram Crop Rule:**
   - On Instagram web Create -> Post, ALWAYS click the crop aspect-ratio icon and choose **Original** (9:16) with sound ON.
5. **Sequential Upload Hygiene & Verification:**
   - Stage only ONE upload file at a time in `browser_sandbox/uploads/`, complete attach -> 100% upload -> Post -> first comment in one continuous browser turn, inspect the final screenshot, and record every live URL in `{queue_path}` under Day {day_num}.
"""
    return prompt.strip()


def main():
    ap = argparse.ArgumentParser(description="Stage 6: Generate N daily scheduled jobs (incl. weekends) for Shorts fan-out.")
    ap.add_argument("--manifest", required=True, help="Path to shorts_manifest.json")
    ap.add_argument("--config", required=True, help="Path to config.yaml")
    ap.add_argument("--youtube-url", required=True, help="Published full YouTube video URL")
    ap.add_argument("--blog-url", required=True, help="Published company blog post URL")
    ap.add_argument("--service-url", default="", help="Optional company service page URL")
    ap.add_argument("--shorts-dir", required=True, help="Directory containing linkedin_4x5/ and faceless_9x16/")
    ap.add_argument("--start-date", default=None, help="YYYY-MM-DD for Day 1 (default: tomorrow in configured timezone)")
    ap.add_argument("--day-offset", type=int, default=0, help="Optional offset added to day numbering (e.g., 1 when Day 1 was already posted)")
    ap.add_argument("--preseed-leads", default=None, help="Optional JSON file of already-tagged leads to pre-seed tagged_leads_ledger.json")
    ap.add_argument("--install", action="store_true", help="Copy generated sidecars into ~/.gemini/config/sidecars/ (always DISABLED until user enables)")
    ap.add_argument("--sidecars-dir", default=None, help="Override target sidecars directory when using --install (default: ~/.gemini/config/sidecars)")
    ap.add_argument("--out-dir", default="./schedules", help="Output directory for generated sidecar.json files and queue ledger")
    args = ap.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    cfg = load_config(Path(args.config).expanduser().resolve())
    proj = cfg.get("project", {})
    tz_name = proj.get("timezone", "Europe/Berlin")
    hour = int(proj.get("daily_post_hour", 14))
    minute = int(proj.get("daily_post_minute", 0))
    campaign = slugify(proj.get("name", manifest.get("campaign_id", "video-campaign")))

    tz = ZoneInfo(tz_name)
    if args.start_date:
        start_d = dt.date.fromisoformat(args.start_date)
    else:
        start_d = dt.datetime.now(tz).date() + dt.timedelta(days=1)

    shorts = manifest.get("shorts", [])
    if not shorts:
        raise ValueError("No shorts found in shorts_manifest.json")

    out_dir = Path(args.out_dir).expanduser().resolve()
    sidecars_root = out_dir / "sidecars"
    sidecars_root.mkdir(parents=True, exist_ok=True)
    shorts_dir = Path(args.shorts_dir).expanduser().resolve()
    queue_path = out_dir / "distribution_queue.json"
    ledger_path = out_dir / "tagged_leads_ledger.json"

    if args.preseed_leads and Path(args.preseed_leads).expanduser().exists():
        shutil.copy2(Path(args.preseed_leads).expanduser().resolve(), ledger_path)
    elif not ledger_path.exists():
        ledger_path.write_text(json.dumps({"campaign": campaign, "tagged_leads": []}, indent=2), encoding="utf-8")

    service_url = args.service_url or cfg.get("brand", {}).get("service_url", cfg.get("brand", {}).get("website_url", ""))
    total_in_batch = len(shorts)
    total_campaign = total_in_batch + args.day_offset
    queue_days = []

    print(f"Generating {total_in_batch} daily scheduled jobs (7 days/week, including weekends) in {tz_name} at {hour:02d}:{minute:02d}:")
    for idx, short in enumerate(shorts, 1):
        day_num = idx + args.day_offset
        run_date = start_d + dt.timedelta(days=idx - 1)
        weekday = run_date.strftime("%a")
        short_slug = slugify(short["id"])
        sidecar_id = f"{campaign}-day-{day_num:02d}-{short_slug}"[:56].rstrip("-")
        cron_expr = f"CRON_TZ={tz_name} {minute} {hour} {run_date.day} {run_date.month} *"

        prompt = build_daily_prompt(
            day_num=day_num,
            total_days=total_campaign,
            run_date=run_date,
            short=short,
            cfg=cfg,
            youtube_url=args.youtube_url,
            blog_url=args.blog_url,
            service_url=service_url,
            shorts_dir=shorts_dir,
            queue_path=queue_path,
            ledger_path=ledger_path,
        )

        sidecar = {
            "builtin": "schedule",
            "args": [
                cron_expr,
                "agentapi",
                "new-conversation",
                "--",
                prompt,
            ],
            "restart_policy": "always",
            "display_name": f"{short['id']} Fan-Out (Day {day_num}/{total_campaign} · {run_date.strftime('%b %d')})",
            "description": f"Day {day_num}/{total_campaign} ({weekday} {run_date.isoformat()} {hour:02d}:{minute:02d} {tz_name}): publish {short['id']} across all enabled social channels with network lead tagging and first-comment links.",
            "agent_permissions": {
                "access_grants": [
                    f"read_file({shorts_dir})",
                    f"write_file({out_dir})"
                ]
            },
        }

        job_dir = sidecars_root / sidecar_id
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "sidecar.json").write_text(json.dumps(sidecar, indent=2, ensure_ascii=False), encoding="utf-8")

        queue_days.append({
            "day": day_num,
            "date": run_date.isoformat(),
            "weekday": weekday,
            "cron": cron_expr,
            "sidecar_id": sidecar_id,
            "short_id": short["id"],
            "status": "scheduled_disabled",
            "live_urls": {},
        })
        print(f"  Day {day_num:02d}/{total_campaign:02d} | {weekday} {run_date.isoformat()} {hour:02d}:{minute:02d} {tz_name} | {sidecar_id}")

    queue_payload = {
        "campaign": campaign,
        "timezone": tz_name,
        "youtube_url": args.youtube_url,
        "blog_url": args.blog_url,
        "service_url": service_url,
        "total_shorts": total_campaign,
        "days": queue_days,
    }
    queue_path.write_text(json.dumps(queue_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Wrote {total_in_batch} sidecar.json files under: {sidecars_root}")
    print(f"[OK] Wrote distribution ledger: {queue_path}")

    if args.install:
        target_root = Path(args.sidecars_dir).expanduser().resolve() if args.sidecars_dir else (Path.home() / ".gemini" / "config" / "sidecars")
        target_root.mkdir(parents=True, exist_ok=True)
        print(f"\nInstalling {total_in_batch} scheduled automations into {target_root} (ALL START DISABLED):")
        for d in queue_days:
            sid = d["sidecar_id"]
            dst = target_root / sid
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sidecars_root / sid / "sidecar.json", dst / "sidecar.json")
            print(f"  <automation-card sidecar-id=\"{sid}\"></automation-card>")
        print("\nNext: Verify discovery with 05_verify_schedules.py --queue", queue_path)
    else:
        print("\nNote: Pass --install (after user approval) to place these into ~/.gemini/config/sidecars/ (every job starts DISABLED until user enables).")


if __name__ == "__main__":
    main()
