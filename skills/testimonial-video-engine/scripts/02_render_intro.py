#!/usr/bin/env python3
"""
Render the 5-7 s opening: company logo -> client logo (in the client's own colors) -> rapid rundown
of 4-5 fragments (0.75-0.8 s each) that preview the story.
Reads "brand", "client" and "intro" from project.json. Writes work/intro.mp4 and work/intro_words.json.
"""
import argparse
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from common import ffprobe, flat_words, font, load_json, load_logo, resolve, rgb, run, save_json, words_payload, wrap


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def background(colors: dict, W: int, H: int) -> Image.Image:
    """Vertical glow between two brand colors, built small and scaled up."""
    lo, hi = rgb(colors.get("bg_dark"), (15, 10, 38)), rgb(colors.get("bg_peak"), (46, 28, 108))
    strip = Image.new("RGB", (1, 256))
    for y in range(256):
        k = math.exp(-((y / 255 - 0.5) ** 2) / 0.06)
        strip.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(lo, hi)))
    return strip.resize((W, H), Image.Resampling.BICUBIC)


def splash(base: Path, who: dict, name: str, tagline: str, seconds: float, out: Path, W: int, H: int, fps: int):
    colors = who.get("colors", {})
    bg = background(colors, W, H)
    logo_file = who.get("logo_path") or who.get("logo_white_path")
    if logo_file:
        path = resolve(base, logo_file)
        if path.suffix.lower() == ".svg":
            import cairosvg
            png = base / "work" / f"{path.stem}.png"
            cairosvg.svg2png(url=str(path), write_to=str(png), output_width=1600)
            path = png
        logo = load_logo(path, (round(W * .42), round(H * .26)))
    else:
        f = font(who, round(H * .12))
        box = f.getbbox(name)
        logo = Image.new("RGBA", (box[2] + 8, box[3] + 8), (0, 0, 0, 0))
        ImageDraw.Draw(logo).text((4, 4), name, font=f, fill=rgb(colors.get("text_primary")))
    accent = rgb(colors.get("accent_teal") or colors.get("accent"), (14, 165, 200))
    ft = font(who, round(H * .032), bold=False)

    n = round(seconds * fps)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
         "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-frames:v", str(n), "-t", f"{n / fps:.6f}",
         "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(out)], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / fps
        k = ease(t / 0.45)
        im = bg.copy()
        size = (max(1, round(logo.width * (.86 + .14 * k))), max(1, round(logo.height * (.86 + .14 * k))))
        lg = logo.resize(size, Image.Resampling.BILINEAR)
        lg.putalpha(lg.getchannel("A").point(lambda a, k=k: round(a * k)))
        cy = round(H * (.46 if tagline else .5))
        im.paste(lg, ((W - lg.width) // 2, cy - lg.height // 2), lg)
        d = ImageDraw.Draw(im)
        line_w, y = W * .16 * ease((t - .25) / .4), cy + H * .19
        if line_w > 2:
            d.rectangle([W / 2 - line_w / 2, y, W / 2 + line_w / 2, y + H * .005], fill=accent)
        if tagline and t > .4:
            d.text((W / 2, y + H * .05), tagline, font=ft, fill=rgb(colors.get("text_primary")), anchor="mm")
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed while rendering a splash screen")


def fragment(base: Path, project: dict, item: dict, out: Path, W: int, H: int, fps: int):
    """One rundown beat: a short source clip with a slight punch-in and a one-line caption."""
    src = project["sources"][item["source"]]
    n = round((item["end"] - item["start"]) * fps)
    dur = n / fps
    brand = project["brand"]
    cap = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if item.get("caption"):
        d, f = ImageDraw.Draw(cap), font(brand, round(H * .075))
        lines, lh = wrap(d, item["caption"], f, round(W * .84)), round(H * .095)
        y0 = round(H * .9) - lh * len(lines)
        d.rectangle([0, y0 - H * .03, W, H], fill=rgb(brand.get("colors", {}).get("bg_dark"), (15, 10, 38)) + (215,))
        for i, line in enumerate(lines):
            d.text((W / 2, y0 + lh * i + lh / 2), line, font=f, fill=(255, 255, 255), anchor="mm")
    png = out.with_suffix(".png")
    cap.save(png)
    crop = "crop={}:{}:{}:{},".format(*src["main_crop"]) if src.get("main_crop") else ""
    voice = item.get("audio", True)
    audio = ["-ss", item["start"], "-t", dur, "-i", resolve(base, src["file"])] if voice else ["-f", "lavfi", "-t", dur, "-i", "anullsrc=r=48000:cl=stereo"]
    run(["ffmpeg", "-y", "-v", "error", "-ss", item["start"], "-t", dur + .2, "-i", resolve(base, src["file"]), "-i", png, *audio,
         "-filter_complex",
         f"[0:v]{crop}fps={fps}:start_time=0,scale={round(W * 1.08 / 2) * 2}:{round(H * 1.08 / 2) * 2}:force_original_aspect_ratio=increase,"
         f"crop={W}:{H},setsar=1,tpad=stop_mode=clone:stop_duration=1[v];[v][1:v]overlay=0:0,format=yuv420p[o];"
         f"[2:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.02,afade=t=out:st={max(0, dur - .04):.3f}:d=0.04,apad[a]",
         "-map", "[o]", "-map", "[a]", "-frames:v", n, "-t", f"{dur:.6f}", "-c:v", "libx264", "-crf", 14, "-c:a", "pcm_s16le", out])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="project.json")
    args = ap.parse_args()
    base = Path(args.project).resolve().parent
    project = load_json(args.project)
    video, intro, client = project.get("video", {}), project["intro"], project["client"]
    W, H, fps = video.get("width", 1920), video.get("height", 1080), video.get("fps", 30)
    tmp = base / "work" / "intro_parts"
    tmp.mkdir(parents=True, exist_ok=True)

    parts = [tmp / "0_company.mov", tmp / "1_client.mov"]
    splash(base, project["brand"], project["brand"]["company_name"], "", intro.get("company_seconds", 1.3), parts[0], W, H, fps)
    splash(base, client, client["name"], client.get("title", "Customer story"), intro.get("client_seconds", 1.6), parts[1], W, H, fps)

    t, words, starts = sum(ffprobe(p)["duration"] for p in parts), [], []
    for i, item in enumerate(intro.get("rundown", [])):
        length = item["end"] - item["start"]
        if not 0.7 <= length <= 0.9:
            print(f"[WARN] rundown {i + 1} is {length:.2f}s; 0.75-0.8s keeps the opening fast")
        out = tmp / f"{i + 2}_rundown.mov"
        fragment(base, project, item, out, W, H, fps)
        parts.append(out)
        starts.append(round(t, 3))
        wj = base / "work" / "transcripts" / item["source"] / "words.json"
        if item.get("audio", True) and wj.exists():
            for w in flat_words(load_json(wj)):
                if item["start"] <= (w["start"] + w["end"]) / 2 <= item["end"]:
                    s = max(w["start"], item["start"]) - item["start"] + t
                    words.append({"start": round(s, 3), "end": round(min(w["end"], item["end"]) - item["start"] + t, 3), "word": w["word"]})
        t += ffprobe(out)["duration"]

    listing = tmp / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    final = base / "work" / "intro.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", listing, "-c:v", "libx264", "-crf", 14, "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", final])
    save_json(base / "work" / "intro_words.json", {**words_payload(words), "fragment_starts": starts})
    print(f"[OK] {final.relative_to(base)}: {t:.2f}s ({len(parts) - 2} rundown fragments)")
    if not 5 <= t <= 7.2:
        print("[WARN] target length is 5-7 s: adjust company_seconds, client_seconds or the number of fragments")


if __name__ == "__main__":
    main()
