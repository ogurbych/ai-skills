#!/usr/bin/env python3
"""
Stage 5: Render platform-native Short variants from an enriched or clean 16:9 master video:
- linkedin_4x5   (1080x1350): Native LinkedIn feed format (zero gray pillarboxes)
- faceless_9x16  (1080x1920): Clean faceless vertical format for YouTube Shorts, Reels, TikTok, X
                              with universal safe-zone karaoke captions & CTA pill
- dual_host_9x16 (1080x1920): Optional vertical format including cropped dual-speaker row
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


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

FPS = 24
_FONT_CACHE = {}


def resolve_font(font_dir: Path | None, weight: str) -> str | None:
    candidates = []
    if font_dir and font_dir.exists():
        patterns = {
            "extrabold": ["*ExtraBold*.ttf", "*Black*.ttf", "*Bold*.ttf", "*.ttf"],
            "bold": ["*Bold*.ttf", "*SemiBold*.ttf", "*.ttf"],
            "semibold": ["*SemiBold*.ttf", "*Medium*.ttf", "*Bold*.ttf", "*.ttf"],
            "medium": ["*Medium*.ttf", "*Regular*.ttf", "*.ttf"],
        }
        for pat in patterns.get(weight, ["*.ttf"]):
            matches = sorted(font_dir.glob(pat))
            if matches:
                candidates.append(str(matches[0]))
                break

    system_fallbacks = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if weight in ("extrabold", "bold") else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if weight in ("extrabold", "bold") else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    candidates.extend(system_fallbacks)
    for c in candidates:
        if Path(c).exists():
            return c
    return None


def get_font(font_dir: Path | None, weight: str, size: int):
    key = (str(font_dir or ""), weight, size)
    if key not in _FONT_CACHE:
        path = resolve_font(font_dir, weight)
        _FONT_CACHE[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    return _FONT_CACHE[key]


def draw_r2_text(draw: ImageDraw.ImageDraw, xy, text: str, font_dir: Path | None, weight: str, size: int, fill, anchor="la"):
    """Render text cleanly even when display TTFs lack the Unicode superscript '²' glyph."""
    if "²" not in text:
        draw.text(xy, text, font=get_font(font_dir, weight, size), fill=fill, anchor=anchor)
        return
    mf = get_font(font_dir, weight, size)
    sf = get_font(font_dir, weight, max(12, int(round(size * 0.56))))
    parts = text.split("²")
    sw = draw.textlength("2", font=sf)
    tot = sum(draw.textlength(p, font=mf) for p in parts) + sw * (len(parts) - 1)
    x, y = xy
    h_anc = anchor[0] if anchor else "l"
    v_anc = anchor[1] if len(anchor) > 1 else "a"
    cx = x - tot / 2.0 if h_anc == "m" else (x - tot if h_anc == "r" else x)
    sdy = -int(size * 0.24) if v_anc == "m" else -int(size * 0.06)
    for i, part in enumerate(parts):
        if part:
            draw.text((cx, y), part, font=mf, fill=fill, anchor=f"l{v_anc}")
            cx += draw.textlength(part, font=mf)
        if i < len(parts) - 1:
            draw.text((cx + 1, y + sdy), "2", font=sf, fill=fill, anchor=f"l{v_anc}")
            cx += sw + 1


def load_words(words_json: Path) -> list[tuple[float, float, str]]:
    data = json.loads(words_json.read_text(encoding="utf-8"))
    words = []
    for seg in data.get("segments", []):
        for w in seg.get("words", []):
            txt = str(w.get("word", "")).strip()
            if txt:
                words.append((float(w["start"]), float(w["end"]), txt))
    return words


def group_captions(words: list[tuple[float, float, str]], s0: float, s1: float, max_words: int = 6) -> list[list[tuple[float, float, str]]]:
    rel = [(max(0.0, ws - s0), max(0.05, we - s0), wt) for ws, we, wt in words if ws >= s0 - 0.1 and we <= s1 + 0.15]
    groups = []
    cur = []
    for item in rel:
        if cur and (len(cur) >= max_words or item[0] - cur[-1][1] > 0.55 or cur[-1][2].endswith((".", "?", "!"))):
            groups.append(cur)
            cur = []
        cur.append(item)
    if cur:
        groups.append(cur)
    return groups


def load_logo(cfg: dict) -> Image.Image | None:
    lp = cfg.get("brand", {}).get("logo_white_path", "")
    if lp and Path(lp).expanduser().exists():
        im = Image.open(Path(lp).expanduser()).convert("RGBA")
        im.thumbnail((168, 38), Image.Resampling.LANCZOS)
        return im
    return None


def make_gradient_bg(vw: int, vh: int, colors: dict, peaks: list[tuple[float, float, float]]) -> Image.Image:
    yy = np.linspace(0, 1, vh, dtype=np.float32)[:, None]
    glow = np.zeros_like(yy)
    for center, width, weight in peaks:
        glow += np.exp(-((yy - center) ** 2) / width) * weight
    base = np.array(colors.get("bg_dark", [15, 10, 38]), dtype=np.float32)
    peak = np.array(colors.get("bg_peak", [46, 28, 108]), dtype=np.float32)
    col = base + (peak - base) * np.clip(glow, 0.0, 1.0)
    arr = np.broadcast_to(col[:, None, :], (vh, vw, 3)).astype(np.uint8).copy()
    return Image.fromarray(arr, mode="RGB")


def render_karaoke_rgba(
    groups, lt: float, cap_w: int, cap_h: int, font_dir: Path | None, colors: dict,
    font_size: int, max_w: int, max_lines: int, align: str = "left", box_x0: int = 40, box_max_x1: int = 890
) -> Image.Image:
    im = Image.new("RGBA", (cap_w, cap_h), (0, 0, 0, 0))
    active = None
    for idx, g in enumerate(groups):
        g_start = g[0][0]
        g_end = groups[idx + 1][0][0] if idx + 1 < len(groups) else g[-1][1] + 0.35
        if g_start - 0.05 <= lt < g_end:
            active = g
            break
    if not active:
        return im

    d = ImageDraw.Draw(im)
    weight = "extrabold" if font_size >= 44 else "bold"
    f_cap = get_font(font_dir, weight, font_size)
    space_w = d.textlength(" ", font=f_cap)

    lines = [[]]
    line_w = 0.0
    for ws, we, wt in active:
        ww = d.textlength(wt.replace("²", "2"), font=f_cap)
        if lines[-1] and line_w + space_w + ww > max_w and len(lines) < max_lines:
            lines.append([])
            line_w = 0.0
        lines[-1].append((ws, we, wt, ww))
        line_w += (space_w if len(lines[-1]) > 1 else 0.0) + ww

    lh = int(round(font_size * 1.32))
    pad_v = 18 if font_size >= 44 else 10
    total_h = len(lines) * lh + pad_v * 2
    y0 = (cap_h - total_h) // 2
    max_line_px = max(sum(x[3] for x in ln) + space_w * max(0, len(ln) - 1) for ln in lines)

    border_col = tuple(colors.get("border", [86, 68, 158])) + (210,)
    if align == "center":
        box_w = min(cap_w - 60, int(max_line_px + 48))
        x0 = (cap_w - box_w) // 2
        x1 = x0 + box_w
    else:
        x0 = box_x0
        x1 = min(box_max_x1, int(x0 + max_line_px + 48))

    d.rounded_rectangle([x0, y0, x1, y0 + total_h], radius=16, fill=(10, 6, 26, 228), outline=border_col, width=2)

    amber = tuple(colors.get("accent_amber", [245, 158, 11]))
    white = tuple(colors.get("text_primary", [255, 255, 255]))
    cy = y0 + pad_v
    for ln in lines:
        ln_w = sum(x[3] for x in ln) + space_w * max(0, len(ln) - 1)
        cx = (cap_w - ln_w) / 2.0 if align == "center" else (x0 + 24)
        for ws, we, wt, ww in ln:
            col = amber if (ws - 0.04 <= lt <= we + 0.08) else white
            draw_r2_text(d, (cx, cy), wt, font_dir, weight, font_size, col, anchor="la")
            cx += ww + space_w
        cy += lh
    return im


def render_clip(
    src_video: Path,
    all_words: list,
    short: dict,
    cfg: dict,
    fmt: str,
    out_dir: Path,
    scratch: Path,
) -> Path:
    t0 = time.time()
    cid = short["id"]
    s0 = float(short["start_s"])
    s1 = float(short["end_s"])
    dur = s1 - s0
    n_frames = int(round(dur * FPS))
    eyebrow = short.get("eyebrow", "HIGHLIGHT")
    h1 = short.get("hook_line_1", "")
    h2 = short.get("hook_line_2", "")

    brand = cfg.get("brand", {})
    colors = brand.get("colors", {})
    font_dir = Path(brand["font_dir"]).expanduser() if brand.get("font_dir") else None
    logo = load_logo(cfg)

    layout = cfg.get("video_layout", {})
    mc_w, mc_h, mc_x, mc_y = layout.get("main_crop", [1920, 1080, 0, 0])
    sc_cfg = layout.get("speaker_cams", {})
    use_cams = bool(sc_cfg.get("enabled", False)) and fmt in ("linkedin_4x5", "dual_host_9x16")

    pill_bg = tuple(colors.get("pill_bg", [56, 36, 124]))
    teal = tuple(colors.get("accent_teal", [14, 165, 200]))
    amber = tuple(colors.get("accent_amber", [245, 158, 11]))
    white = tuple(colors.get("text_primary", [255, 255, 255]))
    border = tuple(colors.get("border", [86, 68, 158]))

    if fmt == "linkedin_4x5":
        vw, vh = 1080, 1350
        cap_w, cap_h = 1080, 140
        bg = make_gradient_bg(vw, vh, colors, [(0.12, 0.05, 1.0)])
        d = ImageDraw.Draw(bg)
        if logo:
            bg.paste(logo, (30, 18), logo)
        else:
            d.text((30, 26), brand.get("company_name", ""), font=get_font(font_dir, "bold", 22), fill=white)
        ew = int(d.textlength(eyebrow.upper(), font=get_font(font_dir, "semibold", 18)))
        d.rounded_rectangle([vw - 30 - ew - 28, 17, vw - 30, 52], radius=17, fill=pill_bg)
        d.text((vw - 30 - ew // 2 - 14, 34), eyebrow.upper(), font=get_font(font_dir, "semibold", 18), fill=teal, anchor="mm")
        draw_r2_text(d, (540, 66), h1, font_dir, "extrabold", 42, white, anchor="ma")
        draw_r2_text(d, (540, 114), h2, font_dir, "bold", 30, amber, anchor="ma")

        # Scale main canvas cleanly preserving aspect ratio
        if use_cams:
            target_w = 992
            target_h = min(765, int(round(target_w * mc_h / mc_w)))
            mx = (vw - target_w) // 2
            my = 156
            d.rounded_rectangle([mx - 4, my - 4, mx + target_w + 4, my + target_h + 4], radius=14, outline=border, width=3)
            cam_y = my + target_h + 14
            d.rounded_rectangle([26, cam_y - 4, 538, cam_y + 268], radius=12, outline=border, width=3)
            d.rounded_rectangle([542, cam_y - 4, 1054, cam_y + 268], radius=12, outline=border, width=3)
            cap_y = min(vh - cap_h, cam_y + 278)
            lc = sc_cfg["left_crop"]
            rc = sc_cfg["right_crop"]
            fc = (
                f"[1:v]split=3[v_main][v_l][v_r];"
                f"[v_main]crop={mc_w}:{mc_h}:{mc_x}:{mc_y},scale={target_w}:{target_h}:flags=lanczos[main_s];"
                f"[v_l]crop={lc[0]}:{lc[1]}:{lc[2]}:{lc[3]},scale=504:264:flags=lanczos[l_s];"
                f"[v_r]crop={rc[0]}:{rc[1]}:{rc[2]}:{rc[3]},scale=504:264:flags=lanczos[r_s];"
                f"[0:v][main_s]overlay={mx}:{my}[c1];"
                f"[c1][l_s]overlay=30:{cam_y}[c2];"
                f"[c2][r_s]overlay=546:{cam_y}[c3];"
                f"[c3][2:v]overlay=0:{cap_y}:shortest=1[outv];"
            )
        else:
            target_w = 1020
            target_h = min(840, int(round(target_w * mc_h / mc_w)))
            mx = (vw - target_w) // 2
            my = 200 + max(0, (820 - target_h) // 2)
            d.rounded_rectangle([mx - 4, my - 4, mx + target_w + 4, my + target_h + 4], radius=16, outline=border, width=3)
            cap_y = min(vh - cap_h - 16, my + target_h + 36)
            fc = (
                f"[1:v]crop={mc_w}:{mc_h}:{mc_x}:{mc_y},scale={target_w}:{target_h}:flags=lanczos[main_s];"
                f"[0:v][main_s]overlay={mx}:{my}[c1];"
                f"[c1][2:v]overlay=0:{cap_y}:shortest=1[outv];"
            )
        cap_kwargs = dict(font_size=38, max_w=960, max_lines=2, align="center")
        suffix = "linkedin_4x5"

    else:
        # 9:16 vertical (faceless_9x16 or dual_host_9x16)
        vw, vh = 1080, 1920
        cap_w, cap_h = 1080, 260
        bg = make_gradient_bg(vw, vh, colors, [(0.18, 0.045, 1.0), (0.72, 0.05, 0.55)])
        d = ImageDraw.Draw(bg)
        if logo:
            bg.paste(logo, (36, 132), logo)
        else:
            d.text((36, 138), brand.get("company_name", ""), font=get_font(font_dir, "bold", 26), fill=white)
        ew = int(d.textlength(eyebrow.upper(), font=get_font(font_dir, "semibold", 20)))
        d.rounded_rectangle([vw - 36 - ew - 34, 130, vw - 36, 172], radius=21, fill=pill_bg)
        d.text((vw - 36 - ew // 2 - 17, 151), eyebrow.upper(), font=get_font(font_dir, "semibold", 20), fill=teal, anchor="mm")
        draw_r2_text(d, (540, 210), h1, font_dir, "extrabold", 52, white, anchor="ma")
        draw_r2_text(d, (540, 274), h2, font_dir, "bold", 38, amber, anchor="ma")

        target_w = 1040
        target_h = min(802, int(round(target_w * mc_h / mc_w)))
        mx = (vw - target_w) // 2
        my = 354 if fmt == "faceless_9x16" else 330
        d.rounded_rectangle([mx - 4, my - 4, mx + target_w + 4, my + target_h + 4], radius=18, outline=border, width=3)

        if fmt == "dual_host_9x16" and use_cams:
            cam_y = my + target_h + 18
            d.rounded_rectangle([26, cam_y - 4, 538, cam_y + 340], radius=14, outline=border, width=3)
            d.rounded_rectangle([542, cam_y - 4, 1054, cam_y + 340], radius=14, outline=border, width=3)
            cap_y = min(1540, cam_y + 352)
            lc = sc_cfg["left_crop"]
            rc = sc_cfg["right_crop"]
            fc = (
                f"[1:v]split=3[v_main][v_l][v_r];"
                f"[v_main]crop={mc_w}:{mc_h}:{mc_x}:{mc_y},scale={target_w}:{target_h}:flags=lanczos[main_s];"
                f"[v_l]crop={lc[0]}:{lc[1]}:{lc[2]}:{lc[3]},scale=504:336:flags=lanczos[l_s];"
                f"[v_r]crop={rc[0]}:{rc[1]}:{rc[2]}:{rc[3]},scale=504:336:flags=lanczos[r_s];"
                f"[0:v][main_s]overlay={mx}:{my}[c1];"
                f"[c1][l_s]overlay=30:{cam_y}[c2];"
                f"[c2][r_s]overlay=546:{cam_y}[c3];"
                f"[c3][2:v]overlay=0:{cap_y}:shortest=1[outv];"
            )
            cap_kwargs = dict(font_size=40, max_w=810, max_lines=2, align="left", box_x0=40, box_max_x1=890)
            suffix = "dual_host_9x16"
        else:
            # Faceless 9:16: large safe-zone captions + CTA pill safely clear of right icons (x<=890) & bottom bar (y<1650)
            cap_y = 1202
            d.rounded_rectangle([40, 1502, 888, 1612], radius=18, fill=(28, 19, 64), outline=border, width=2)
            d.text((70, 1524), brand.get("cta_eyebrow", "FULL WALKTHROUGH"), font=get_font(font_dir, "semibold", 20), fill=teal)
            d.text((70, 1560), brand.get("cta_text", "Watch full video -> link in comment"), font=get_font(font_dir, "bold", 25), fill=white)
            fc = (
                f"[1:v]crop={mc_w}:{mc_h}:{mc_x}:{mc_y},scale={target_w}:{target_h}:flags=lanczos[main_s];"
                f"[0:v][main_s]overlay={mx}:{my}[c1];"
                f"[c1][2:v]overlay=0:{cap_y}:shortest=1[outv];"
            )
            cap_kwargs = dict(font_size=48, max_w=810, max_lines=3, align="left", box_x0=40, box_max_x1=890)
            suffix = "faceless_9x16"

    fade_out_t = max(0.0, dur - 0.12)
    fc += f"[1:a]afade=t=in:st=0:d=0.08,afade=t=out:st={fade_out_t:.2f}:d=0.12[outa]"

    bg_png = scratch / f"{cid}_{suffix}_bg.png"
    bg.save(bg_png)

    fmt_dir = out_dir / suffix
    fmt_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = fmt_dir / f"{cid}_{suffix}.mp4"

    groups = group_captions(all_words, s0, s1)
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", str(FPS), "-i", str(bg_png),
        "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}", "-i", str(src_video),
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{cap_w}x{cap_h}", "-r", str(FPS), "-i", "-",
        "-filter_complex", fc,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-movflags", "+faststart",
        "-loglevel", "error",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(n_frames):
        lt = fi / FPS
        proc.stdin.write(render_karaoke_rgba(groups, lt, cap_w, cap_h, font_dir, colors, **cap_kwargs).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg failed while rendering {out_mp4.name}")

    qa_jpg = scratch / f"{cid}_{suffix}_qa.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-ss", f"{dur * 0.45:.2f}", "-i", str(out_mp4),
        "-frames:v", "1", "-q:v", "2", str(qa_jpg), "-loglevel", "error"
    ], check=True)
    print(f"  [OK] {out_mp4.relative_to(out_dir)} ({dur:.1f}s, {vw}x{vh}) in {time.time()-t0:.1f}s", flush=True)
    return qa_jpg


def build_qa_grid(qa_paths: list[Path], out_path: Path, tile_w: int, tile_h: int) -> None:
    if not qa_paths:
        return
    cols = min(3, len(qa_paths))
    rows = (len(qa_paths) + cols - 1) // cols
    grid = Image.new("RGB", (tile_w * cols, tile_h * rows), (18, 18, 22))
    for i, qp in enumerate(qa_paths):
        im = Image.open(qp).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        grid.paste(im, (c * tile_w, r * tile_h))
    grid.save(out_path, quality=92)


def main():
    ap = argparse.ArgumentParser(description="Stage 5: Render platform-native Shorts (4:5 LinkedIn + Faceless 9:16 + Dual-Host 9:16).")
    ap.add_argument("--video", required=True, help="Path to enriched_master.mp4 or clean_master.mp4")
    ap.add_argument("--words", required=True, help="Path to clean_words.json")
    ap.add_argument("--manifest", required=True, help="Path to shorts_manifest.json")
    ap.add_argument("--config", required=True, help="Path to config.yaml")
    ap.add_argument("--out-dir", default="./output/shorts", help="Output directory for rendered Shorts")
    ap.add_argument("--formats", nargs="+", default=["linkedin_4x5", "faceless_9x16"],
                    choices=["linkedin_4x5", "faceless_9x16", "dual_host_9x16"],
                    help="Formats to render")
    args = ap.parse_args()

    src_video = Path(args.video).expanduser().resolve()
    all_words = load_words(Path(args.words).expanduser().resolve())
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    cfg = load_config(Path(args.config).expanduser().resolve())
    out_dir = Path(args.out_dir).expanduser().resolve()
    scratch = out_dir / "_qa_scratch"
    scratch.mkdir(parents=True, exist_ok=True)

    for fmt in args.formats:
        print(f"=== Rendering format: {fmt} ({len(manifest['shorts'])} shorts) ===")
        qas = [render_clip(src_video, all_words, s, cfg, fmt, out_dir, scratch) for s in manifest["shorts"]]
        tw, th = (360, 450) if fmt == "linkedin_4x5" else (360, 640)
        grid_path = out_dir / f"qa_grid_{fmt}.jpg"
        build_qa_grid(qas, grid_path, tw, th)
        print(f"  [QA] Saved contact sheet: {grid_path}")


if __name__ == "__main__":
    main()
