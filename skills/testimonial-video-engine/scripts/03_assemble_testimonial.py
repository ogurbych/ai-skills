#!/usr/bin/env python3
"""
Build the testimonial from edit_plan.json: interweaves interviews, places visuals with the speaker
kept on screen, adds quotes and name captions, and remaps subtitles to the final timeline.

Segments are cached, so a fix round re-renders only what changed.
  --check    validate the plan and print the running order, render nothing
  --preview  fast 720p draft
  --uhd      additional 3840x2160 master
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from common import (VIDEO_EXT, build_srt, ffprobe, fix_terms, flat_words, load_json, lower_third, quote_card, resolve,
                    rgb, run, save_json, words_payload)

FADE = 0.25


def kept_ranges(seg: dict) -> list[tuple[float, float]]:
    """Source ranges left after taking the "remove" list out of start..end."""
    out, cur = [], float(seg["start"])
    for a, b in sorted(seg.get("remove", [])):
        if a > cur:
            out.append((cur, a))
        cur = max(cur, b)
    if seg["end"] > cur:
        out.append((cur, float(seg["end"])))
    return out


def frame_ranges(seg: dict, fps: int) -> list[tuple[int, int]]:
    """Kept ranges as whole frames counted from seg.start, so audio and video cannot drift apart."""
    rel = [(round((a - seg["start"]) * fps), round((b - seg["start"]) * fps)) for a, b in kept_ranges(seg)]
    return [(a, b) for a, b in rel if b > a]


def seg_len(seg: dict, fps: int) -> float:
    return sum(b - a for a, b in frame_ranges(seg, fps)) / fps


def validate(plan: dict, project: dict, base: Path, fps: int) -> list[str]:
    errs, used, ids = [], [], set()
    for i, seg in enumerate(plan["timeline"]):
        name = seg.get("id") or f"#{i + 1}"
        if not seg.get("id") or seg["id"] in ids:
            errs.append(f"{name}: every segment needs its own unique id")
        ids.add(seg.get("id"))
        src = project["sources"].get(seg.get("source"))
        if not src:
            errs.append(f"{name}: unknown source '{seg.get('source')}'")
            continue
        path = resolve(base, src["file"])
        if not path.exists():
            errs.append(f"{name}: file not found: {path}")
            continue
        if not 0 <= seg["start"] < seg["end"] <= ffprobe(path)["duration"] + 0.05:
            errs.append(f"{name}: start/end is outside the source video")
            continue
        for a, b in seg.get("remove", []):
            if not seg["start"] <= a < b <= seg["end"]:
                errs.append(f"{name}: remove range {a}-{b} is outside the segment")
        for other, sid, a, b in used:
            if sid == seg["source"] and min(b, seg["end"]) - max(a, seg["start"]) > 0.3:
                errs.append(f"{name}: repeats source material already used in {other}")
        used.append((name, seg["source"], seg["start"], seg["end"]))
        length = seg_len(seg, fps)
        spans = {}
        for key in ("visual", "quote"):
            item = seg.get(key)
            if not item:
                continue
            a, b = float(item.get("from", 0)), float(item.get("to", length))
            if not 0 <= a < b <= length + 0.05:
                errs.append(f"{name}: {key} from/to must be inside the segment (0-{length:.2f}s, after removals)")
            spans[key] = (a, b)
        if "visual" in seg and not resolve(base, seg["visual"]["file"]).exists():
            errs.append(f"{name}: visual not found: {seg['visual']['file']}")
        if len(spans) == 2 and spans["visual"][0] < spans["quote"][1] and spans["quote"][0] < spans["visual"][1]:
            errs.append(f"{name}: quote and visual are on screen together; the quote would cover the visual")
        if "quote" in spans and wants_name(plan["timeline"], i) and spans["quote"][0] < 4.5:
            errs.append(f"{name}: quote overlaps the name caption; start it at 4.5s or later, or set lower_third to false")
    return errs


def wants_name(timeline: list[dict], i: int) -> bool:
    """Name caption: explicit choice, otherwise on a speaker's first segment."""
    seg = timeline[i]
    return seg.get("lower_third", all(s["source"] != seg["source"] for s in timeline[:i]))


def name_caption(timeline: list[dict], i: int, project: dict) -> dict | None:
    """The speaker whose name is drawn on this segment, or None. QA screens exactly what this returns."""
    seg = timeline[i]
    speaker = project["speakers"].get(project["sources"][seg["source"]].get("speaker", ""))
    covered = seg.get("visual") and float(seg["visual"].get("from", 0)) < 4.2
    # The name belongs under the face, never on top of a visual
    return speaker if speaker and wants_name(timeline, i) and not covered else None


def render_segment(seg: dict, speaker: dict | None, project: dict, base: Path, segdir: Path, W: int, H: int, fps: int, draft: bool) -> Path:
    src = project["sources"][seg["source"]]
    video = resolve(base, src["file"])
    clean = base / "work" / "denoised" / f"{seg['source']}.wav"
    audio = clean if clean.exists() and src.get("use_denoised", True) else video
    brand = project["brand"]
    visual = seg.get("visual")
    vfile = resolve(base, visual["file"]) if visual else None

    stamp = [seg, src, speaker, brand, W, H, fps, draft] + [
        [str(p), p.stat().st_mtime_ns] for p in (video, audio, vfile) if p]
    key = hashlib.sha1(json.dumps(stamp, sort_keys=True).encode()).hexdigest()[:12]
    out = segdir / f"{re.sub(r'[^A-Za-z0-9_-]', '_', seg['id'])}_{key}.mov"
    if out.exists():
        return out

    ranges = frame_ranges(seg, fps)
    total = sum(b - a for a, b in ranges)
    dur, n = total / fps, len(ranges)
    bg = "0x%02x%02x%02x" % rgb(brand.get("colors", {}).get("bg_dark"), (15, 10, 38))
    span = seg["end"] - seg["start"] + 0.5
    inputs = ["-ss", seg["start"], "-t", span, "-i", video, "-ss", seg["start"], "-t", span, "-i", audio]
    fc = [f"[0:v]fps={fps}:start_time=0,tpad=stop_mode=clone:stop_duration=1,split={n}" + "".join(f"[r{i}]" for i in range(n)),
          f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,asplit={n}" + "".join(f"[s{i}]" for i in range(n))]
    for i, (a, b) in enumerate(ranges):
        d = (b - a) / fps
        fd = min(0.02, d / 4)
        fc.append(f"[r{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{i}]")
        fc.append(f"[s{i}]atrim=start={a / fps:.6f}:end={b / fps:.6f},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d={fd:.4f},afade=t=out:st={d - fd:.4f}:d={fd:.4f}[a{i}]")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[vc][aout]")

    fit = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={bg},setsar=1"
    crop = "crop={}:{}:{}:{},".format(*src["main_crop"]) if src.get("main_crop") else ""
    pip = bool(visual) and visual.get("speaker", "corner") == "corner"
    if pip:
        fc.append("[vc]split=2[vm][vp]")
    fc.append(f"[{'vm' if pip else 'vc'}]{crop}{fit}[cur0]")
    cur, idx = "cur0", 2

    if visual:
        a, b = float(visual.get("from", 0)), float(visual.get("to", dur))
        is_video = vfile.suffix.lower() in VIDEO_EXT
        inputs += (["-i", vfile] if is_video else ["-loop", 1, "-framerate", fps, "-t", f"{dur:.4f}", "-i", vfile])
        # A clip starts when its slot starts and freezes on its last frame if the slot is longer
        delay = f"fps={fps},tpad=start_duration={a:.4f}:start_mode=clone:stop_mode=clone:stop=-1," if is_video else ""
        fc.append(f"[{idx}:v]{delay}{fit}[card]")
        layer = "card"
        if pip:
            fcrop = src.get("face_crop") or src.get("main_crop")
            fcrop = "crop={}:{}:{}:{},".format(*fcrop) if fcrop else ""
            pw, m, bw = round(W * .2 / 2) * 2, round(W * .02), max(2, round(W * .002))
            x = m if "left" in visual.get("corner", "bottom_right") else f"W-w-{m}"
            y = m if "top" in visual.get("corner", "bottom_right") else f"H-h-{m}"
            edge = "0x%02x%02x%02x" % rgb(brand.get("colors", {}).get("accent_teal"), (14, 165, 200))
            fc.append(f"[vp]{fcrop}scale={pw}:-2,setsar=1,pad=iw+{2 * bw}:ih+{2 * bw}:{bw}:{bw}:color={edge}[face]")
            fc.append(f"[card][face]overlay={x}:{y}[layer]")
            layer = "layer"
        # Fades only at edges inside the segment; a visual touching a cut appears with the cut
        fades = "format=yuva420p"
        if a > 0.01:
            fades += f",fade=t=in:st={a:.4f}:d={FADE}:alpha=1"
        if b < dur - 0.01:
            fades += f",fade=t=out:st={max(a, b - FADE):.4f}:d={FADE}:alpha=1"
        fc.append(f"[{layer}]{fades}[vis]")
        fc.append(f"[{cur}][vis]overlay=0:0:eof_action=pass[cur1]")
        cur, idx = "cur1", idx + 1

    cards = []
    if speaker:
        cards.append((lower_third(brand, speaker["name"], speaker.get("title", ""), W, H), 0.4, min(4.2, dur)))
    if seg.get("quote"):
        q = seg["quote"]
        cards.append((quote_card(brand, q["text"], q.get("author", ""), W, H), float(q.get("from", 0)), float(q.get("to", dur))))
    for i, (im, a, b) in enumerate(cards):
        png = out.with_name(f"{out.stem}_card{i}.png")
        im.save(png)
        inputs += ["-loop", 1, "-framerate", fps, "-t", f"{dur:.4f}", "-i", png]
        fc.append(f"[{idx}:v]format=rgba,fade=t=in:st={a:.4f}:d={FADE}:alpha=1,fade=t=out:st={max(a, b - FADE):.4f}:d={FADE}:alpha=1[k{i}]")
        fc.append(f"[{cur}][k{i}]overlay=0:0:eof_action=pass[n{i}]")
        cur, idx = f"n{i}", idx + 1
    fc.append(f"[{cur}]format=yuv420p[vout]")

    tmp = out.with_name(f"tmp_{out.name}")
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
         "-frames:v", total, "-t", f"{dur:.6f}", "-c:v", "libx264", "-preset", "ultrafast" if draft else "medium",
         "-crf", 24 if draft else 14, "-video_track_timescale", 90000, "-c:a", "pcm_s16le", tmp])
    tmp.rename(out)
    return out


def loudness_filter(listing: Path) -> str:
    """Two-pass EBU R128 to -14 LUFS (the first pass measures)."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-f", "concat", "-i", str(listing), "-map", "0:a", "-af",
                          "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                         stderr=subprocess.PIPE, text=True, check=True).stderr
    m = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
    return (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="project.json")
    ap.add_argument("--plan", default="edit_plan.json")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--uhd", action="store_true")
    args = ap.parse_args()

    base = Path(args.project).resolve().parent
    project, plan = load_json(args.project), load_json(args.plan)
    v = project.get("video", {})
    W, H, fps = v.get("width", 1920), v.get("height", 1080), v.get("fps", 30)
    errs = validate(plan, project, base, fps)
    if errs:
        raise SystemExit("edit plan has problems:\n  - " + "\n  - ".join(errs))

    intro = base / "work" / "intro.mp4"
    has_intro = plan.get("use_intro", True)
    if has_intro and not intro.exists():
        raise SystemExit("work/intro.mp4 is missing: run 02_render_intro.py or set use_intro to false")
    t = round(ffprobe(intro)["duration"] * fps) / fps if has_intro else 0.0
    entries, words, chapters, breaks = [], [], [], []
    if has_intro:
        iw = base / "work" / "intro_words.json"
        if iw.exists():
            words, breaks = flat_words(load_json(iw)), load_json(iw)["fragment_starts"]
    intro_end = t

    for i, seg in enumerate(plan["timeline"]):
        start = t
        wj = base / "work" / "transcripts" / seg["source"] / "words.json"
        src_words = flat_words(load_json(wj)) if wj.exists() else []
        joins = []
        for a, b in frame_ranges(seg, fps):
            s0, s1 = seg["start"] + a / fps, seg["start"] + b / fps
            for w in src_words:
                if s0 <= (w["start"] + w["end"]) / 2 < s1:
                    words.append({"start": round(max(w["start"], s0) - s0 + t, 3), "end": round(min(w["end"], s1) - s0 + t, 3), "word": w["word"]})
            joins.append(round(t, 3))
            t += (b - a) / fps
        entries.append({"id": seg["id"], "source": seg["source"], "beat": seg.get("beat", ""), "start": round(start, 3), "end": round(t, 3),
                        "source_start": seg["start"], "source_end": seg["end"], "cuts": joins,
                        "visual": seg.get("visual"), "quote": seg.get("quote"),
                        "name_caption": name_caption(plan["timeline"], i, project)})
        if seg.get("chapter"):
            chapters.append((0.0 if not chapters else start, seg["chapter"]))

    for e in entries:
        vis = f"  [{Path(e['visual']['file']).name}]" if e["visual"] else ""
        print(f"  {int(e['start'] // 60):02d}:{e['start'] % 60:04.1f}  {e['source']:12s} {e['end'] - e['start']:5.1f}s  {e['id']} {e['beat']}{vis}")
    print(f"  total {int(t // 60):02d}:{t % 60:04.1f}")
    if args.check:
        return

    # Subtitles get corrected and redacted; QA needs the words that are actually audible
    save_json(base / "work" / "spoken_words.json", words_payload([dict(w) for w in words]))
    words = fix_terms(words, {**project.get("glossary", {}), **{x: "" for x in project.get("redact_terms", [])}})
    for prev, w in zip(words, words[1:]):  # removing an opening "Um," must not leave a lowercase sentence
        if prev["word"][-1] in ".?!":
            w["word"] = w["word"][0].upper() + w["word"][1:]
    out = base / "output"
    out.mkdir(exist_ok=True)
    save_json(base / "work" / "final_words.json", words_payload(words))
    save_json(base / "work" / "timeline.json", {"intro_end": round(intro_end, 3), "duration": round(t, 3), "segments": entries})
    (out / "testimonial.srt").write_text(build_srt(words, breaks + [e["start"] for e in entries]), encoding="utf-8")
    if chapters:
        (out / "chapters.txt").write_text("".join(f"{int(s // 60):02d}:{int(s % 60):02d} {c}\n" for s, c in chapters), encoding="utf-8")

    if args.preview:
        W, H = round(W * 720 / H / 2) * 2, 720
    segdir = base / "work" / "segments" / ("draft" if args.preview else "final")
    segdir.mkdir(parents=True, exist_ok=True)
    parts = []
    if has_intro:
        part = segdir / f"_intro_{intro.stat().st_mtime_ns}.mov"
        if not part.exists():
            run(["ffmpeg", "-y", "-v", "error", "-i", intro, "-vf", f"scale={W}:{H},fps={fps},setsar=1,format=yuv420p", "-af",
                 "aresample=48000,aformat=channel_layouts=stereo,apad", "-frames:v", round(intro_end * fps), "-t", f"{intro_end:.6f}",
                 "-c:v", "libx264", "-crf", 24 if args.preview else 14, "-video_track_timescale", 90000, "-c:a", "pcm_s16le", part])
        parts.append(part)
    for i, seg in enumerate(plan["timeline"]):
        parts.append(render_segment(seg, name_caption(plan["timeline"], i, project), project, base, segdir, W, H, fps, args.preview))

    listing = segdir / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    name = "testimonial_preview.mp4" if args.preview else "testimonial_master.mp4"
    af = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" if args.preview else loudness_filter(listing)
    video = ["-c:v", "copy"] if args.preview else ["-c:v", "libx264", "-preset", "slow", "-crf", 17, "-pix_fmt", "yuv420p"]
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", listing, *video, "-af", af,
         "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out / name])
    print(f"[OK] output/{name}")
    if args.uhd and not args.preview:
        run(["ffmpeg", "-y", "-v", "error", "-i", out / name, "-vf", "scale=3840:2160:flags=lanczos", "-c:v", "libx264", "-preset", "medium",
             "-crf", 18, "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out / "testimonial_master_4k.mp4"])
        print("[OK] output/testimonial_master_4k.mp4")


if __name__ == "__main__":
    main()
