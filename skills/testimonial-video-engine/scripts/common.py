"""Shared helpers for the testimonial-video-engine scripts (stdlib + Pillow only)."""
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def run(cmd: list) -> None:
    subprocess.run([str(c) for c in cmd], check=True)


def ffprobe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        check=True, stdout=subprocess.PIPE, text=True,
    ).stdout
    info = json.loads(out)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    total = float(info["format"].get("duration", 0))
    return {
        "duration": total,
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "video_duration": float(v.get("duration", total)) if v else 0.0,
        "audio_duration": float(a.get("duration", total)) if a else 0.0,
        "has_video": v is not None,
        "has_audio": a is not None,
    }


def load_json(path) -> dict:
    return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def resolve(base: Path, value: str) -> Path:
    """Resolve a path from a project file relative to that file's folder."""
    p = Path(value).expanduser()
    return p if p.is_absolute() else (base / p).resolve()


def flat_words(data: dict) -> list[dict]:
    words = []
    for seg in data.get("segments", []):
        for w in seg.get("words", []):
            txt = str(w.get("word", "")).strip()
            if txt:
                words.append({"start": float(w["start"]), "end": float(w["end"]), "word": txt})
    return words


def words_payload(words: list[dict]) -> dict:
    """Same shape as video-growth-engine clean_words.json, so its Shorts renderer can read it."""
    return {"segments": [{
        "id": 0,
        "start": words[0]["start"] if words else 0.0,
        "end": words[-1]["end"] if words else 0.0,
        "words": words,
    }]}


def whisper(path: Path, model, **options) -> list:
    """Transcribe any media file. Audio is decoded with FFmpeg, not PyAV, because mismatched
    faster-whisper / PyAV versions crash when Whisper is given a file path."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    return list(model.transcribe(audio, word_timestamps=True, **options)[0])


# ---------- subtitles ----------

def srt_ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, r = divmod(ms, 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _wrap_two(text: str, limit: int) -> str | None:
    """Best-balanced split into at most two lines, or None if it cannot fit."""
    if len(text) <= limit:
        return text
    toks = text.split()
    best = None
    for i in range(1, len(toks)):
        a, b = " ".join(toks[:i]), " ".join(toks[i:])
        if len(a) <= limit and len(b) <= limit and (best is None or abs(len(a) - len(b)) < best[0]):
            best = (abs(len(a) - len(b)), f"{a}\n{b}")
    return best[1] if best else None


def build_srt(words: list[dict], breaks: list[float] = (), limit: int = 42) -> str:
    """Cues of <=2 lines x `limit` chars. Never merges words across a cut listed in `breaks`."""
    cues, buf = [], []

    def flush():
        if buf:
            text = " ".join(w["word"] for w in buf)
            cues.append([buf[0]["start"], buf[-1]["end"], _wrap_two(text, limit) or text])
            buf.clear()

    for w in words:
        if buf:
            text = " ".join(x["word"] for x in buf + [w])
            crosses_cut = any(buf[-1]["start"] < b - 0.001 <= w["start"] + 0.001 for b in breaks)
            sentence_done = buf[-1]["word"][-1] in ".?!" and len(buf) >= 4
            if (crosses_cut or sentence_done or w["start"] - buf[-1]["end"] > 0.65
                    or w["end"] - buf[0]["start"] > 5.5 or _wrap_two(text, limit) is None):
                flush()
        buf.append(w)
    flush()
    blocks = []
    for i, (s, e, text) in enumerate(cues):
        if i + 1 < len(cues):
            e = min(e, cues[i + 1][0] - 0.02)
        blocks.append(f"{i + 1}\n{srt_ts(s)} --> {srt_ts(max(e, s + 0.1))}\n{text}\n")
    return "\n".join(blocks)


def fix_terms(words: list[dict], glossary: dict[str, str]) -> list[dict]:
    """Apply {wrong: right} to single words and multi-word phrases, keeping timings."""
    norm = lambda s: re.sub(r"[^\w']", "", s.lower())
    rules = sorted(((k.split(), v) for k, v in glossary.items() if k.strip()), key=lambda r: -len(r[0]))
    out, i = [], 0
    while i < len(words):
        for src, dst in rules:
            chunk = words[i:i + len(src)]
            if len(chunk) == len(src) and all(norm(c["word"]) == norm(s) for c, s in zip(chunk, src)):
                tail = re.search(r"[.,!?;:]*$", chunk[-1]["word"]).group()
                if dst:
                    out.append({"start": chunk[0]["start"], "end": chunk[-1]["end"], "word": dst + tail})
                i += len(src)
                break
        else:
            out.append(words[i])
            i += 1
    return out


# ---------- drawing ----------
# Text is drawn with Pillow, not FFmpeg drawtext/subtitles: many FFmpeg builds
# (Homebrew's default one included) ship without those filters.

def rgb(value, default=(255, 255, 255)) -> tuple:
    if value is None:
        return tuple(default)
    if isinstance(value, str):
        h = value.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(value[:3])


def font(brand: dict, size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    names = []
    d = Path(brand.get("font_dir") or "/nonexistent").expanduser()
    if d.is_dir():
        for pat in (["*ExtraBold*.[to]tf", "*-Bold*.[to]tf", "*Bold*.[to]tf"] if bold else ["*Medium*.[to]tf", "*Regular*.[to]tf"]):
            names += sorted(p for p in d.glob(pat) if "italic" not in p.name.lower())
    names += [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for n in names:
        if Path(n).exists():
            return ImageFont.truetype(str(n), size)
    return ImageFont.load_default(size)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    lines = [""]
    for tok in text.split():
        trial = f"{lines[-1]} {tok}".strip()
        if draw.textlength(trial, font=fnt) <= max_w or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(tok)
    return lines


def load_logo(path: Path, box: tuple[int, int]) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    im = im.crop(im.getbbox() or (0, 0, *im.size))
    k = min(box[0] / im.width, box[1] / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.Resampling.LANCZOS)


def quote_card(brand: dict, text: str, author: str, W: int, H: int) -> Image.Image:
    """Transparent full-frame PNG with a quote panel in the lower third."""
    c = brand.get("colors", {})
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, fa = font(brand, round(H * .044)), font(brand, round(H * .026), bold=False)
    lines = wrap(d, f"“{text}”", f, round(W * .74))
    lh, pad = round(H * .057), round(H * .032)
    h = pad * 2 + lh * len(lines) + (round(H * .045) if author else 0)
    w = max(max(d.textlength(x, font=f) for x in lines), d.textlength(author, font=fa)) + pad * 3
    x0, y0 = round((W - w) / 2), round(H * .93 - h)
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=round(H * .018), fill=rgb(c.get("bg_dark"), (15, 10, 38)) + (235,))
    d.rectangle([x0, y0 + pad, x0 + round(H * .006), y0 + h - pad], fill=rgb(c.get("accent_teal"), (14, 165, 200)) + (255,))
    for i, line in enumerate(lines):
        d.text((x0 + pad * 1.5, y0 + pad + i * lh), line, font=f, fill=rgb(c.get("text_primary")))
    if author:
        d.text((x0 + pad * 1.5, y0 + pad + lh * len(lines) + H * .01), author, font=fa, fill=rgb(c.get("text_muted"), (182, 178, 212)))
    return im


def lower_third(brand: dict, name: str, title: str, W: int, H: int) -> Image.Image:
    c = brand.get("colors", {})
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, ft = font(brand, round(H * .04)), font(brand, round(H * .025), bold=False)
    pad = round(H * .022)
    w = max(d.textlength(name, font=f), d.textlength(title, font=ft)) + pad * 2.5
    h = pad * 2 + round(H * .05) + (round(H * .032) if title else 0)
    x0, y0 = round(W * .045), round(H * .9 - h)
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=round(H * .012), fill=rgb(c.get("bg_dark"), (15, 10, 38)) + (225,))
    d.rectangle([x0, y0, x0 + round(H * .007), y0 + h], fill=rgb(c.get("accent_teal"), (14, 165, 200)) + (255,))
    d.text((x0 + pad * 1.3, y0 + pad), name, font=f, fill=rgb(c.get("text_primary")))
    if title:
        d.text((x0 + pad * 1.3, y0 + pad + H * .05), title, font=ft, fill=rgb(c.get("text_muted"), (182, 178, 212)))
    return im
