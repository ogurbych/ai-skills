#!/usr/bin/env python3
"""
Stage 1B: Clean-edit raw video using cut_plan.json (FFmpeg frame-accurate cuts,
click-free audio fades, optional -14 LUFS loudness normalization) and deterministically
remap word-level timestamps + generate a clean YouTube-ready SRT (<=42 chars/line,
<=2 lines/cue, domain glossary applied, optional PII/surname redaction).
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path


def fmt_srt_ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def edit_video_ffmpeg(
    input_video: Path,
    keep_segments: list[dict],
    out_video: Path,
    fade_s: float = 0.03,
    loudnorm: bool = True,
    crf: int = 18,
) -> None:
    if not keep_segments:
        raise ValueError("keep_segments in cut_plan.json is empty.")

    parts = []
    concat_inputs = []
    for idx, seg in enumerate(keep_segments):
        s0 = float(seg["start"])
        s1 = float(seg["end"])
        dur = s1 - s0
        if dur <= 0.02:
            continue
        fd = min(fade_s, dur / 4.0)
        parts.append(f"[0:v:0]trim=start={s0:.3f}:end={s1:.3f},setpts=PTS-STARTPTS[v{idx}]")
        af = f"[0:a:0]atrim=start={s0:.3f}:end={s1:.3f},asetpts=PTS-STARTPTS"
        if fd > 0.005:
            af += f",afade=t=in:st=0:d={fd:.3f},afade=t=out:st={max(0.0, dur - fd):.3f}:d={fd:.3f}"
        af += f"[a{idx}]"
        parts.append(af)
        concat_inputs.append(f"[v{idx}][a{idx}]")

    n = len(concat_inputs)
    if n == 0:
        raise ValueError("No valid segments > 0.02s in keep_segments.")

    parts.append(f"{''.join(concat_inputs)}concat=n={n}:v=1:a=1[vcat][acat]")
    if loudnorm:
        parts.append("[acat]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        a_map = "[aout]"
    else:
        a_map = "[acat]"

    fc = ";".join(parts)
    cmd = [
        "ffmpeg", "-y", "-i", str(input_video),
        "-filter_complex", fc,
        "-map", "[vcat]", "-map", a_map,
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        "-loglevel", "error",
        str(out_video),
    ]
    subprocess.run(cmd, check=True)


def remap_words(raw_words_data: dict, keep_segments: list[dict]) -> list[dict]:
    """Deterministically map word timestamps from raw timeline to clean post-cut timeline."""
    raw_words = []
    for seg in raw_words_data.get("segments", []):
        for w in seg.get("words", []):
            txt = str(w.get("word", "")).strip()
            if txt:
                raw_words.append((float(w["start"]), float(w["end"]), txt))

    remapped = []
    offset = 0.0
    for seg in keep_segments:
        k0 = float(seg["start"])
        k1 = float(seg["end"])
        seg_dur = k1 - k0
        if seg_dur <= 0.02:
            continue
        for ws, we, txt in raw_words:
            mid = 0.5 * (ws + we)
            if k0 <= mid <= k1:
                ns = max(0.0, ws - k0) + offset
                ne = min(seg_dur, max(ns - offset + 0.04, we - k0)) + offset
                remapped.append({"start": round(ns, 3), "end": round(ne, 3), "word": txt})
        offset += seg_dur
    return remapped


def apply_glossary_and_redactions(text: str, glossary: dict[str, str], redact_terms: list[str]) -> str:
    out = text
    for wrong, right in glossary.items():
        out = re.sub(re.escape(wrong), right, out, flags=re.IGNORECASE)
    for term in redact_terms:
        if term.strip():
            out = re.sub(rf"\b{re.escape(term.strip())}\b", "", out, flags=re.IGNORECASE)
    out = re.sub(r"\s+([,.;:!?])", r"\1", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    return out


def wrap_two_lines(text: str, max_chars: int = 42) -> list[str]:
    words = text.split()
    if not words:
        return []
    if len(text) <= max_chars:
        return [text]
    # Try balanced split into 2 lines
    best_split = None
    best_diff = 999
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        if len(l1) <= max_chars and len(l2) <= max_chars:
            diff = abs(len(l1) - len(l2))
            if diff < best_diff:
                best_diff = diff
                best_split = [l1, l2]
    if best_split:
        return best_split
    # Greedy fallback
    l1, l2 = [], []
    for w in words:
        if len(" ".join(l1 + [w])) <= max_chars or not l1:
            l1.append(w)
        else:
            l2.append(w)
    return [" ".join(l1), " ".join(l2)] if l2 else [" ".join(l1)]


def build_clean_srt(
    remapped_words: list[dict],
    glossary: dict[str, str],
    redact_terms: list[str],
    max_chars_per_line: int = 42,
    max_cue_chars: int = 80,
    max_cue_dur: float = 5.2,
    pause_break_s: float = 0.65,
) -> str:
    cues = []
    buf = []

    def flush():
        if not buf:
            return
        raw_txt = " ".join(w["word"] for w in buf)
        clean_txt = apply_glossary_and_redactions(raw_txt, glossary, redact_terms)
        if clean_txt:
            lines = wrap_two_lines(clean_txt, max_chars_per_line)
            cues.append((buf[0]["start"], buf[-1]["end"], "\n".join(lines)))
        buf.clear()

    for w in remapped_words:
        if buf:
            gap = w["start"] - buf[-1]["end"]
            cur_dur = w["end"] - buf[0]["start"]
            projected = len(" ".join(x["word"] for x in buf)) + 1 + len(w["word"])
            ended_sentence = buf[-1]["word"].endswith((".", "?", "!"))
            if gap >= pause_break_s or cur_dur >= max_cue_dur or projected > max_cue_chars or (ended_sentence and len(buf) >= 5):
                flush()
        buf.append(w)
    flush()

    # Prevent tiny overlaps between adjacent cues
    out_blocks = []
    for idx, (s0, s1, body) in enumerate(cues, 1):
        if idx < len(cues) and s1 > cues[idx][0] - 0.02:
            s1 = max(s0 + 0.15, cues[idx][0] - 0.02)
        out_blocks.append(f"{idx}\n{fmt_srt_ts(s0)} --> {fmt_srt_ts(s1)}\n{body}\n")
    return "\n".join(out_blocks)


def verify_av_sync(video_path: Path) -> dict:
    res = subprocess.run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path)
    ], check=True, stdout=subprocess.PIPE, text=True)
    info = json.loads(res.stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    vd = float(v.get("duration", info["format"]["duration"]))
    ad = float(a.get("duration", info["format"]["duration"]))
    return {
        "video_duration_s": round(vd, 3),
        "audio_duration_s": round(ad, 3),
        "av_delta_s": round(abs(vd - ad), 3),
        "nb_frames": v.get("nb_frames"),
    }


def main():
    ap = argparse.ArgumentParser(description="Stage 1B: Clean-edit raw video and resync clean YouTube SRT.")
    ap.add_argument("--input", required=True, help="Path to raw video file")
    ap.add_argument("--cut-plan", required=True, help="Path to cut_plan.json")
    ap.add_argument("--raw-words", required=True, help="Path to raw_words.json from Stage 1A")
    ap.add_argument("--workdir", default="./work", help="Output working directory")
    ap.add_argument("--glossary", default=None, help="Optional JSON dict of {wrong_phrase: right_phrase}")
    ap.add_argument("--redact", nargs="*", default=[], help="Optional terms/surnames to strip from SRT")
    ap.add_argument("--loudnorm", action="store_true", help="Apply -14 LUFS loudness normalization")
    ap.add_argument("--crf", type=int, default=18, help="x264 CRF quality (default: 18)")
    ap.add_argument("--realign-whisper", default=None, help="Optional Whisper model to re-transcribe clean_master.mp4 for verification")
    args = ap.parse_args()

    input_video = Path(args.input).expanduser().resolve()
    cut_plan = json.loads(Path(args.cut_plan).read_text(encoding="utf-8"))
    raw_words = json.loads(Path(args.raw_words).read_text(encoding="utf-8"))
    workdir = Path(args.workdir).expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)

    glossary = {}
    if args.glossary and Path(args.glossary).exists():
        glossary = json.loads(Path(args.glossary).read_text(encoding="utf-8"))

    clean_mp4 = workdir / "clean_master.mp4"
    print(f"[1/3] Editing raw video ({len(cut_plan['keep_segments'])} kept segments) -> {clean_mp4.name}")
    edit_video_ffmpeg(input_video, cut_plan["keep_segments"], clean_mp4, loudnorm=args.loudnorm, crf=args.crf)
    sync = verify_av_sync(clean_mp4)
    print(f"      Verified clean_master.mp4: video={sync['video_duration_s']}s, "
          f"audio={sync['audio_duration_s']}s, delta={sync['av_delta_s']}s, frames={sync['nb_frames']}")

    print("[2/3] Remapping word timestamps to post-cut timeline...")
    remapped = remap_words(raw_words, cut_plan["keep_segments"])
    # Apply glossary on single-word level for karaoke captions too
    for w in remapped:
        w["word"] = apply_glossary_and_redactions(w["word"], glossary, args.redact)
    remapped = [w for w in remapped if w["word"]]

    clean_words_path = workdir / "clean_words.json"
    clean_words_payload = {
        "source": str(clean_mp4),
        "segments": [{"id": 0, "start": remapped[0]["start"] if remapped else 0.0,
                      "end": remapped[-1]["end"] if remapped else 0.0, "words": remapped}]
    }
    clean_words_path.write_text(json.dumps(clean_words_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("[3/3] Generating YouTube-ready clean SRT (<=42 chars/line, <=2 lines/cue)...")
    srt_text = build_clean_srt(remapped, glossary, args.redact)
    clean_srt_path = workdir / "youtube_clean.srt"
    clean_srt_path.write_text(srt_text, encoding="utf-8")

    if args.realign_whisper and shutil.which("whisper"):
        print(f"      Running optional Whisper verification pass ({args.realign_whisper}) on clean_master.mp4...")
        verify_dir = workdir / "whisper_verify"
        verify_dir.mkdir(exist_ok=True)
        subprocess.run([
            "whisper", str(clean_mp4), "--model", args.realign_whisper,
            "--word_timestamps", "True", "--output_format", "json", "--output_dir", str(verify_dir)
        ], check=True)

    cue_count = srt_text.count(" --> ")
    print(f"[OK] Wrote {clean_mp4.name}, {clean_srt_path.name} ({cue_count} cues), and {clean_words_path.name}")


if __name__ == "__main__":
    main()
