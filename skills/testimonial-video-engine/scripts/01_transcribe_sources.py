#!/usr/bin/env python3
"""
Transcribe every interview listed in project.json with local Whisper (word timestamps).
Writes work/transcripts/<source>/{transcript.srt,words.json,fillers.json}; with --denoise
also work/denoised/<source>.wav, which the assembly step then uses automatically.
"""
import argparse
import re
from pathlib import Path

from common import ffprobe, flat_words, load_json, resolve, run, save_json, srt_ts, whisper

# Whisper silently drops hesitations. A prompt full of them makes it far more likely to keep them.
VERBATIM = "Umm, let me think like, hmm... Okay, uh, here's what I'm, aaah, thinking. Mmm, how to say..."
FILLERS = re.compile(r"^(u+h+m*|u+m+|e+r+m*|a{2,}h*|a+h+|o{2,}h*m*|h*m{2,}|e+h+)$", re.I)
PHRASES = ("how to say", "how do i say", "let's say", "you know", "i mean", "kind of", "sort of")


def find_fillers(words: list[dict]) -> list[dict]:
    clean = [re.sub(r"[^\w']", "", w["word"].lower()) for w in words]
    hits = [{"start": w["start"], "end": w["end"], "text": w["word"], "kind": "sound"}
            for w, c in zip(words, clean) if FILLERS.match(c)]
    for phrase in PHRASES:
        toks = phrase.split()
        for i in range(len(clean) - len(toks) + 1):
            if clean[i:i + len(toks)] == toks:
                hits.append({"start": words[i]["start"], "end": words[i + len(toks) - 1]["end"], "text": phrase, "kind": "phrase"})
    for i in range(1, len(clean)):
        if clean[i] and clean[i] == clean[i - 1]:
            hits.append({"start": words[i - 1]["start"], "end": words[i - 1]["end"], "text": words[i - 1]["word"], "kind": "repeat"})
    return sorted(hits, key=lambda h: h["start"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="project.json")
    ap.add_argument("--only", nargs="*", help="Transcribe only these source ids")
    ap.add_argument("--model", default="medium", help="Whisper model: small, medium, large-v3 (default: medium)")
    ap.add_argument("--language", default=None, help="ISO code, e.g. en (default: detect)")
    ap.add_argument("--denoise", action="store_true", help="Also write RNNoise voice-isolated audio")
    args = ap.parse_args()

    base = Path(args.project).resolve().parent
    project = load_json(args.project)
    ids = args.only or list(project["sources"])
    unknown = [i for i in ids if i not in project["sources"]]
    if unknown:
        raise SystemExit(f"Unknown source ids: {', '.join(unknown)}")

    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="auto", compute_type="auto")

    for sid in ids:
        src = resolve(base, project["sources"][sid]["file"])
        meta = ffprobe(src)
        if not meta["has_audio"]:
            print(f"[SKIP] {sid}: no audio track")
            continue
        out = base / "work" / "transcripts" / sid
        out.mkdir(parents=True, exist_ok=True)
        wav = out / "audio.wav"
        # 48 kHz is the native rate of RNNoise
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:a:0", "-ac", 1, "-ar", 48000, wav])
        if args.denoise:
            from pyrnnoise import RNNoise
            clean = base / "work" / "denoised" / f"{sid}.wav"
            clean.parent.mkdir(parents=True, exist_ok=True)
            for _ in RNNoise(sample_rate=48000).denoise_wav(str(wav), str(clean)):
                pass
            print(f"[OK] {sid}: voice-isolated audio -> {clean.relative_to(base)}")

        segments = whisper(wav, model, language=args.language, initial_prompt=VERBATIM)
        data, srt = {"segments": []}, []
        for i, s in enumerate(segments):
            words = [{"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word.strip()} for w in s.words or []]
            data["segments"].append({"id": i, "start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(), "words": words})
            srt.append(f"{i + 1}\n{srt_ts(s.start)} --> {srt_ts(s.end)}\n{s.text.strip()}\n")
        fillers = find_fillers(flat_words(data))
        save_json(out / "words.json", data)
        save_json(out / "fillers.json", fillers)
        (out / "transcript.srt").write_text("\n".join(srt), encoding="utf-8")
        print(f"[OK] {sid}: {meta['duration']:.0f}s, {len(srt)} segments, {len(fillers)} possible fillers -> {out.relative_to(base)}")


if __name__ == "__main__":
    main()
