#!/usr/bin/env python3
"""Check the local tools used by testimonial-video-engine (macOS, Windows, Linux)."""
import importlib.util
import shutil
import sys
from pathlib import Path

has = lambda m: importlib.util.find_spec(m) is not None
ok = True


def report(label, found, hint, required=True):
    global ok
    tag = "[OK]" if found else ("[MISSING]" if required else "[OPTIONAL]")
    print(f"  {tag:11s} {label:28s} {'' if found else hint}")
    ok = ok and (found or not required)


print("=== Testimonial Video Engine: environment ===")
report("Python 3.10+", sys.version_info >= (3, 10), "install Python 3.10 or newer")
for b in ("ffmpeg", "ffprobe"):
    report(b, shutil.which(b) is not None, "macOS: brew install ffmpeg | Windows: winget install Gyan.FFmpeg | Linux: apt install ffmpeg")
report("pillow", has("PIL"), "pip install pillow")
report("faster-whisper", has("faster_whisper"), "pip install faster-whisper")
report("pyrnnoise", has("pyrnnoise"), "pip install pyrnnoise (voice isolation for noisy recordings)", required=False)
report("cairosvg", has("cairosvg"), "pip install cairosvg, plus the cairo library (converts SVG logos to PNG)", required=False)

sibling = Path(__file__).resolve().parents[2] / "video-growth-engine" / "scripts" / "03_render_shorts.py"
report("video-growth-engine skill", sibling.exists(), "install it next to this skill for Shorts rendering and scheduling", required=False)
report("numpy (Shorts rendering)", has("numpy"), "pip install numpy", required=False)

print("\nResult: " + ("READY" if ok else "missing required tools, see the hints above"))
sys.exit(0 if ok else 1)
