#!/usr/bin/env python3
"""
Automated QA of the assembled testimonial: length, A/V sync, loudness, dead air, fillers, repeated content,
confidential terms, time without a face. With --retranscribe it also listens to the final audio again and
compares it with the plan, which is the only way to catch words clipped by a cut.
Writes work/qa/report.md and work/qa/contact_sheet.jpg. Exits 1 if there are failures.
It complements a full human watch-through; it does not replace one.
"""
import argparse
import difflib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from common import ffprobe, flat_words, font, load_json, whisper

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("transcribe", HERE / "01_transcribe_sources.py")
transcribe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transcribe)

norm = lambda s: re.sub(r"[^\w']", "", s.lower())
tc = lambda t: f"{int(t // 60):02d}:{t % 60:05.2f}"


def repeated(words: list[dict], n: int = 6) -> list[tuple[float, float, str]]:
    seen, hits, last = {}, [], -99.0
    toks = [norm(w["word"]) for w in words]
    for i in range(len(toks) - n + 1):
        key = tuple(toks[i:i + n])
        if key in seen and words[i]["start"] - last > 5:
            hits.append((words[seen[key]]["start"], words[i]["start"], " ".join(w["word"] for w in words[i:i + n])))
            last = words[i]["start"]
        seen.setdefault(key, i)
    return hits


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def spoken_at(term: list[str], words: list[dict]) -> list[float]:
    """Times where the term is said. Splits "Falcon-network" and "Falcon's" so they still match."""
    toks = [(t, w["start"]) for w in words for t in tokens(w["word"])]
    return [toks[i][1] for i in range(len(toks) - len(term) + 1) if [t for t, _ in toks[i:i + len(term)]] == term]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="project.json")
    ap.add_argument("--video", default=None, help="Default: the newest render in output/")
    ap.add_argument("--retranscribe", metavar="MODEL", default=None, help="Whisper model for the second listen, e.g. medium")
    args = ap.parse_args()

    base = Path(args.project).resolve().parent
    project, tl = load_json(args.project), load_json(base / "work" / "timeline.json")
    master, draft = base / "output" / "testimonial_master.mp4", base / "output" / "testimonial_preview.mp4"
    renders = sorted((p for p in (master, draft) if p.exists()), key=lambda p: p.stat().st_mtime)
    if not args.video and not renders:
        raise SystemExit("nothing to check: run 03_assemble_testimonial.py first")
    video = Path(args.video).resolve() if args.video else renders[-1]
    segs, intro_end = tl["segments"], tl["intro_end"]
    spoken_file = base / "work" / "spoken_words.json"
    if not spoken_file.exists() or any("name_caption" not in e for e in segs):
        raise SystemExit("this render was made by an older version: run 03_assemble_testimonial.py again")
    words = flat_words(load_json(spoken_file))  # audible words, before subtitle fixes and redactions
    subtitles = flat_words(load_json(base / "work" / "final_words.json"))
    body = [w for w in words if w["start"] >= intro_end]
    fail, warn, info = [], [], []

    heard = []
    if args.retranscribe:
        from faster_whisper import WhisperModel
        model = WhisperModel(args.retranscribe, device="auto", compute_type="auto")
        heard = [{"start": w.start, "word": w.word} for s in whisper(video, model) for w in s.words or []]

    m = ffprobe(video)
    lo, hi = project.get("video", {}).get("target_minutes", [4, 8])
    info.append(f"Video: `{video.name}`, {m['width']}x{m['height']}, {tc(m['duration'])}")
    if not lo * 60 <= m["duration"] <= hi * 60:
        warn.append(f"Length {tc(m['duration'])} is outside the {lo}-{hi} minute target")
    if abs(m["duration"] - tl["duration"]) > 0.15:
        fail.append(f"Video is {m['duration']:.2f}s but the timeline is {tl['duration']:.2f}s: re-run the assembly before trusting the time codes")
    if abs(m["video_duration"] - m["audio_duration"]) > 0.1:
        fail.append(f"Audio and video lengths differ by {abs(m['video_duration'] - m['audio_duration']):.2f}s")

    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "silencedetect=noise=-38dB:d=1.0,loudnorm=print_format=json",
                          "-f", "null", "-"], stderr=subprocess.PIPE, text=True, check=True).stderr
    lufs = float(json.loads(log[log.rindex("{"):log.rindex("}") + 1])["input_i"])
    info.append(f"Loudness: {lufs:.1f} LUFS")
    if abs(lufs + 14) > 1.5:
        warn.append(f"Loudness {lufs:.1f} LUFS, target is -14")
    for a, d in re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", log):
        if float(a) > intro_end + 0.3:
            warn.append(f"{tc(float(a) - float(d))}: {float(d):.1f}s of dead air")

    for h in transcribe.find_fillers(body):
        warn.append(f"{tc(h['start'])}: possible filler ({h['kind']}) \"{h['text']}\"")
    for first, again, text in repeated(body):
        warn.append(f"{tc(again)}: repeats {tc(first)}: \"{text}...\"")

    # Confidential terms: speech, all text drawn on screen, and file names of visuals.
    # Speech is checked in every transcript, because Whisper may mishear a term that the glossary then corrects.
    shown = [(e["start"], "quote", f"{e['quote']['text']} {e['quote'].get('author', '')}") for e in segs if e.get("quote")]
    shown += [(e["start"], "name caption", f"{e['name_caption']['name']} {e['name_caption'].get('title', '')}") for e in segs if e["name_caption"]]
    shown += [(e["start"], "file name", Path(e["visual"]["file"]).stem) for e in segs if e.get("visual")]
    if intro_end:
        client = project.get("client", {})
        shown.append((0.0, "intro", f"{client.get('name', '')} {client.get('title', '')}"))
        shown += [(0.0, "rundown caption", r.get("caption", "")) for r in project.get("intro", {}).get("rundown", [])]
    terms = [t for t in project.get("confidential_terms", []) if tokens(t)]
    for term in terms:
        times = []
        for t in sorted(t for source in (words, subtitles, heard) for t in spoken_at(tokens(term), source)):
            if not times or t - times[-1] > 1.0:  # the same moment found in several transcripts
                times.append(t)
        fail += [f"{tc(t)}: confidential term spoken: \"{term}\"" for t in times]
        for t, where, text in shown:
            if " ".join(tokens(term)) in " ".join(tokens(text.replace("_", " "))):
                fail.append(f"{tc(t)}: confidential term in {where}: \"{term}\"")
    if not terms:
        warn.append("confidential_terms is empty in project.json: nothing was screened")

    screen, hidden = {}, 0.0
    for e in segs:
        gone = 0.0
        v = e.get("visual")
        if v and v.get("speaker", "corner") == "none":
            gone = float(v.get("to", e["end"] - e["start"])) - float(v.get("from", 0))
            if gone > 12:
                warn.append(f"{tc(e['start'])}: no face on screen for {gone:.0f}s")
        hidden += gone
        screen[e["source"]] = screen.get(e["source"], 0) + e["end"] - e["start"] - gone
    total = max(0.1, tl["duration"] - intro_end)
    info.append("On screen: " + ", ".join(f"{k} {v / total:.0%}" for k, v in screen.items()) + f"; no face {hidden / total:.0%}")

    if args.retranscribe:
        cuts = [c for e in segs for c in e["cuts"]]
        a, b = [norm(w["word"]) for w in words], [norm(w["word"]) for w in heard]
        for op, i0, i1, j0, j1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == "equal" or i0 >= len(words):
                continue
            t = words[i0]["start"]
            if t >= intro_end and min((abs(t - c) for c in cuts), default=99) < 0.8:
                warn.append(f"{tc(t)}: at a cut, expected \"{' '.join(a[i0:i1])}\" but heard \"{' '.join(b[j0:j1])}\": listen for a clipped word")
    else:
        info.append("Clipped-word check skipped (run with --retranscribe medium)")

    qa = base / "work" / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    shots = [(1.0, "intro")] if intro_end > 1 else []
    for e in segs:
        shots.append(((e["start"] + e["end"]) / 2, e["id"]))
        for item in (e.get("visual"), e.get("quote")):
            if item:
                length = e["end"] - e["start"]
                shots.append((e["start"] + (float(item.get("from", 0)) + float(item.get("to", length))) / 2, f"{e['id']} insert"))
    tw, th, cols = 480, 270, 4
    sheet = Image.new("RGB", (tw * cols, (th + 26) * -(-len(shots) // cols)), (18, 18, 22))
    d, f = ImageDraw.Draw(sheet), font({}, 15)
    for i, (t, label) in enumerate(shots):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={tw}:{th}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, check=True).stdout
        x, y = i % cols * tw, i // cols * (th + 26)
        if len(raw) == tw * th * 3:
            sheet.paste(Image.frombytes("RGB", (tw, th), raw), (x, y + 26))
        d.text((x + 6, y + 4), f"{tc(t)}  {label}", font=f, fill=(255, 255, 255))
    sheet.save(qa / "contact_sheet.jpg", quality=88)

    lines = ["# Testimonial QA", ""] + [f"- {x}" for x in info]
    for title, items in (("Must fix", fail), ("Check", warn)):
        lines += ["", f"## {title} ({len(items)})", ""] + ([f"- {x}" for x in items] or ["- none"])
    (qa / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines) + f"\n\nContact sheet: {qa / 'contact_sheet.jpg'}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
