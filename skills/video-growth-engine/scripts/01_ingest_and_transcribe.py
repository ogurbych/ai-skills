#!/usr/bin/env python3
"""
Stage 1A: Validate raw single-track video, extract 16 kHz mono WAV audio,
transcribe locally with Whisper (word-level timestamps + SRT), and generate
an initial silence/dead-air cut_plan.json for Stage 1B clean editing.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path


def run_cmd(cmd, capture=False):
    if capture:
        res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return res.stdout, res.stderr
    subprocess.run(cmd, check=True)
    return "", ""


def probe_video(video_path: Path) -> dict:
    out, _ = run_cmd([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path)
    ], capture=True)
    info = json.loads(out)
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if len(v_streams) < 1 or len(a_streams) < 1:
        raise RuntimeError(
            f"Expected at least 1 video stream and 1 audio stream, found "
            f"{len(v_streams)} video and {len(a_streams)} audio in {video_path}"
        )
    if len(v_streams) != 1 or len(a_streams) != 1:
        print(
            f"[WARN] Expected 1 video + 1 audio track; found {len(v_streams)} video, "
            f"{len(a_streams)} audio. Using primary tracks 0:v:0 and 0:a:0.",
            file=sys.stderr,
        )
    return {
        "duration_s": float(info["format"]["duration"]),
        "video": {
            "codec": v_streams[0].get("codec_name"),
            "width": int(v_streams[0].get("width", 0)),
            "height": int(v_streams[0].get("height", 0)),
            "r_frame_rate": v_streams[0].get("r_frame_rate"),
        },
        "audio": {
            "codec": a_streams[0].get("codec_name"),
            "sample_rate": int(a_streams[0].get("sample_rate", 0)),
            "channels": int(a_streams[0].get("channels", 0)),
        },
    }


def extract_wav(video_path: Path, wav_path: Path) -> None:
    run_cmd([
        "ffmpeg", "-y", "-i", str(video_path),
        "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", "-loglevel", "error", str(wav_path)
    ])


def load_wav_samples(wav_path: Path):
    """Read the 16 kHz mono WAV from extract_wav() as float32 samples.

    faster-whisper decodes file paths with PyAV, and some version pairs crash there
    (open() got an unexpected keyword argument 'metadata_errors'). Samples skip PyAV.
    """
    import numpy as np
    with wave.open(str(wav_path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def transcribe_whisper(wav_path: Path, workdir: Path, model: str, language: str | None, whisper_python: str | None = None) -> tuple[Path, Path]:
    if whisper_python:
        # Delegate to an isolated Python environment (e.g., conda/venv with faster-whisper)
        helper = r"""
import json, sys, wave
import numpy as np
from faster_whisper import WhisperModel
wav_p, out_srt, out_json, model_name, lang = sys.argv[1:6]
lang = None if lang == "AUTO" else lang
def fmt(sec):
    ms = max(0, int(round(sec * 1000)))
    h, r = divmod(ms, 3600000); m, r = divmod(r, 60000); s, ms = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
wm = WhisperModel(model_name, device="auto", compute_type="auto")
with wave.open(wav_p) as w:
    audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
segs_iter, _ = wm.transcribe(audio, language=lang, word_timestamps=True)
segments, srt_lines = [], []
for idx, seg in enumerate(segs_iter, 1):
    words = [{"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word} for w in (seg.words or [])]
    segments.append({"id": idx - 1, "start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text.strip(), "words": words})
    srt_lines.append(f"{idx}\n{fmt(seg.start)} --> {fmt(seg.end)}\n{seg.text.strip()}\n")
open(out_srt, "w", encoding="utf-8").write("\n".join(srt_lines))
open(out_json, "w", encoding="utf-8").write(json.dumps({"segments": segments}, indent=2, ensure_ascii=False))
"""
        raw_srt = workdir / "raw_transcript.srt"
        raw_json = workdir / "raw_words.json"
        run_cmd([whisper_python, "-c", helper, str(wav_path), str(raw_srt), str(raw_json), model, language or "AUTO"])
        return raw_srt, raw_json

    whisper_bin = shutil.which("whisper")
    if whisper_bin:
        cmd = [
            whisper_bin, str(wav_path),
            "--model", model,
            "--word_timestamps", "True",
            "--output_format", "all",
            "--output_dir", str(workdir),
        ]
        if language:
            cmd.extend(["--language", language])
        run_cmd(cmd)
        stem = wav_path.stem
        raw_srt = workdir / "raw_transcript.srt"
        raw_json = workdir / "raw_words.json"
        shutil.copy2(workdir / f"{stem}.srt", raw_srt)
        shutil.copy2(workdir / f"{stem}.json", raw_json)
        return raw_srt, raw_json

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Neither `whisper` CLI (openai-whisper) nor `faster-whisper` Python package was found. "
            "Install one: `pip install openai-whisper` or `pip install faster-whisper`."
        ) from exc

    wm = WhisperModel(model, device="auto", compute_type="auto")
    segs_iter, _ = wm.transcribe(load_wav_samples(wav_path), language=language, word_timestamps=True)
    segments = []
    srt_lines = []
    for idx, seg in enumerate(segs_iter, 1):
        words = [
            {"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word}
            for w in (seg.words or [])
        ]
        segments.append({
            "id": idx - 1,
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
            "words": words,
        })
        srt_lines.append(f"{idx}\n{fmt_srt_ts(seg.start)} --> {fmt_srt_ts(seg.end)}\n{seg.text.strip()}\n")

    raw_srt = workdir / "raw_transcript.srt"
    raw_json = workdir / "raw_words.json"
    raw_srt.write_text("\n".join(srt_lines), encoding="utf-8")
    raw_json.write_text(json.dumps({"segments": segments}, indent=2, ensure_ascii=False), encoding="utf-8")
    return raw_srt, raw_json


def fmt_srt_ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def detect_silences(wav_path: Path, noise_db: float, min_silence_s: float) -> list[tuple[float, float]]:
    _, stderr = run_cmd([
        "ffmpeg", "-i", str(wav_path),
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence_s}",
        "-f", "null", "-"
    ], capture=True)
    silences = []
    cur_start = None
    for line in stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_end and cur_start is not None:
            silences.append((cur_start, float(m_end.group(1))))
            cur_start = None
    return silences


def build_initial_cut_plan(
    video_path: Path,
    duration_s: float,
    silences: list[tuple[float, float]],
    raw_words_path: Path,
    pad_s: float,
    min_cut_s: float,
) -> dict:
    # Identify spoken span from Whisper words to guard against trailing hallucinations/silence
    raw_data = json.loads(raw_words_path.read_text(encoding="utf-8"))
    hallucination_phrases = {"thank you.", "thanks for watching.", "thank you for watching.", "bye."}
    segments = raw_data.get("segments", [])
    while segments and segments[-1].get("text", "").strip().lower() in hallucination_phrases:
        if duration_s - float(segments[-1].get("start", duration_s)) < 12.0:
            segments = segments[:-1]
        else:
            break

    speech_start = 0.0
    speech_end = duration_s
    if segments:
        speech_start = max(0.0, float(segments[0]["start"]) - pad_s)
        speech_end = min(duration_s, float(segments[-1]["end"]) + pad_s)

    remove_ranges = []
    removed_notes = []
    if speech_start > min_cut_s:
        remove_ranges.append((0.0, speech_start))
        removed_notes.append({"start": 0.0, "end": round(speech_start, 3), "reason": "Leading silence / pre-roll"})

    for s0, s1 in silences:
        c0 = max(speech_start, s0 + pad_s)
        c1 = min(speech_end, s1 - pad_s)
        if c1 - c0 >= min_cut_s:
            remove_ranges.append((c0, c1))
            removed_notes.append({
                "start": round(c0, 3),
                "end": round(c1, 3),
                "reason": f"Silence gap ({s1 - s0:.2f}s)"
            })

    if duration_s - speech_end > min_cut_s:
        remove_ranges.append((speech_end, duration_s))
        removed_notes.append({
            "start": round(speech_end, 3),
            "end": round(duration_s, 3),
            "reason": "Trailing silence / ASR hallucination tail"
        })

    # Merge overlapping remove ranges
    remove_ranges.sort()
    merged = []
    for r0, r1 in remove_ranges:
        if merged and r0 <= merged[-1][1] + 0.05:
            merged[-1] = (merged[-1][0], max(merged[-1][1], r1))
        else:
            merged.append((r0, r1))

    # Invert into keep_segments
    keep_segments = []
    cursor = 0.0
    for r0, r1 in merged:
        if r0 - cursor > 0.10:
            keep_segments.append({"start": round(cursor, 3), "end": round(r0, 3), "note": "Keep speech segment"})
        cursor = max(cursor, r1)
    if duration_s - cursor > 0.10:
        keep_segments.append({"start": round(cursor, 3), "end": round(duration_s, 3), "note": "Keep speech segment"})

    if not keep_segments:
        keep_segments = [{"start": 0.0, "end": round(duration_s, 3), "note": "Full duration (no cuts detected)"}]

    kept_total = sum(seg["end"] - seg["start"] for seg in keep_segments)
    return {
        "source_video": str(video_path.resolve()),
        "source_duration_s": round(duration_s, 3),
        "estimated_clean_duration_s": round(kept_total, 3),
        "keep_segments": keep_segments,
        "removed_notes": removed_notes,
    }


def main():
    ap = argparse.ArgumentParser(description="Stage 1A: Extract audio, transcribe SRT, and draft cut_plan.json.")
    ap.add_argument("--input", required=True, help="Path to raw video file (1 video + 1 audio track)")
    ap.add_argument("--workdir", default="./work", help="Working output directory")
    ap.add_argument("--whisper-model", default="medium", help="Local Whisper model name (tiny/base/small/medium/large-v3)")
    ap.add_argument("--whisper-python", default=None, help="Optional Python binary inside an isolated faster-whisper env")
    ap.add_argument("--language", default=None, help="Optional ISO language code (e.g., en)")
    ap.add_argument("--silence-db", type=float, default=-35.0, help="Silence threshold in dB (default: -35)")
    ap.add_argument("--min-silence", type=float, default=0.75, help="Minimum silence duration to trim (seconds)")
    ap.add_argument("--pad", type=float, default=0.15, help="Natural breath padding kept around cuts (seconds)")
    ap.add_argument("--min-cut", type=float, default=0.35, help="Minimum removable cut length after padding (seconds)")
    args = ap.parse_args()

    video_path = Path(args.input).expanduser().resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Input video not found: {video_path}")

    workdir = Path(args.workdir).expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Probing input video: {video_path.name}")
    meta = probe_video(video_path)
    (workdir / "source_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"      {meta['video']['width']}x{meta['video']['height']} @ {meta['video']['r_frame_rate']}, "
          f"duration={meta['duration_s']:.2f}s, audio={meta['audio']['codec']} {meta['audio']['sample_rate']}Hz")

    wav_path = workdir / "audio_16k.wav"
    print(f"[2/4] Extracting 16 kHz mono WAV -> {wav_path.name}")
    extract_wav(video_path, wav_path)

    print(f"[3/4] Running local Whisper ({args.whisper_model}) with word timestamps...")
    raw_srt, raw_json = transcribe_whisper(wav_path, workdir, args.whisper_model, args.language, args.whisper_python)
    print(f"      Wrote {raw_srt.name} and {raw_json.name}")

    print(f"[4/4] Detecting silences (>{args.min_silence}s @ {args.silence_db}dB) and drafting cut_plan.json...")
    silences = detect_silences(wav_path, args.silence_db, args.min_silence)
    cut_plan = build_initial_cut_plan(video_path, meta["duration_s"], silences, raw_json, args.pad, args.min_cut)
    cut_plan_path = workdir / "cut_plan.json"
    cut_plan_path.write_text(json.dumps(cut_plan, indent=2, ensure_ascii=False), encoding="utf-8")

    saved_s = cut_plan["source_duration_s"] - cut_plan["estimated_clean_duration_s"]
    print(f"[OK] Draft cut plan written to {cut_plan_path}")
    print(f"     Segments kept: {len(cut_plan['keep_segments'])} | Trimmed: {saved_s:.2f}s "
          f"({cut_plan['source_duration_s']:.2f}s -> {cut_plan['estimated_clean_duration_s']:.2f}s)")
    print("     Next: review raw_transcript.srt & cut_plan.json (add any stumble/retake cuts), then run 02_clean_edit_and_resync.py.")


if __name__ == "__main__":
    main()
