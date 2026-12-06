#!/usr/bin/env python3
"""Cross-platform image/video preparation, chroma-key export, and QA utilities
for the image-to-motion-studio Agent Skill.

Required dependencies: Python 3.10+, Pillow, ffmpeg/ffprobe on PATH.
Optional dependency: rembg (only needed when --bg-method rembg is requested).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

SCREEN_RGB: dict[str, tuple[int, int, int]] = {
    "green": (0, 255, 0),
    "magenta": (255, 0, 255),
    "blue": (0, 0, 255),
}

ASPECT_SIZES: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
}


def run_cmd(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{err}")
    return proc


def probe_video(video_path: str) -> dict[str, Any]:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,codec_name,pix_fmt,r_frame_rate,duration,nb_frames:stream_tags=alpha_mode:format=duration",
            "-of",
            "json",
            video_path,
        ],
        capture=True,
    )
    data = json.loads(proc.stdout)
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    dur_raw = stream.get("duration") or fmt.get("duration")
    duration = float(dur_raw) if dur_raw not in (None, "N/A") else 0.0
    fps_str = stream.get("r_frame_rate", "24/1")
    if "/" in fps_str:
        num, den = fps_str.split("/", 1)
        fps = float(num) / float(den) if float(den) else 24.0
    else:
        fps = float(fps_str or 24.0)
    nb_frames_raw = stream.get("nb_frames")
    nb_frames = int(nb_frames_raw) if nb_frames_raw and str(nb_frames_raw).isdigit() else int(round(duration * fps))
    return {
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "codec": stream.get("codec_name", ""),
        "pix_fmt": stream.get("pix_fmt", ""),
        "fps": fps,
        "duration": duration,
        "nb_frames": nb_frames,
        "alpha_mode": (stream.get("tags") or {}).get("alpha_mode"),
    }


def parse_frontmatter(md_path: Path) -> dict[str, str]:
    text = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return {}
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


# ---------------------------------------------------------------------------
# Subcommand: list-motions
# ---------------------------------------------------------------------------
def cmd_list_motions(args: argparse.Namespace) -> None:
    root = Path(args.motions_dir)
    if not root.is_dir():
        raise SystemExit(f"Motions directory not found: {root}")
    packs = []
    for sub in sorted(root.iterdir()):
        if not sub.is_dir() or sub.name.startswith("_"):
            continue
        md = sub / "motion.md"
        if not md.is_file():
            continue
        meta = parse_frontmatter(md)
        packs.append(
            {
                "id": meta.get("id", sub.name),
                "name": meta.get("name", sub.name),
                "targets": meta.get("targets", ""),
                "default_duration": meta.get("default_duration", "5"),
                "loopable": meta.get("loopable", "true"),
                "summary": meta.get("summary", ""),
                "path": str(md),
            }
        )
    if args.json:
        print(json.dumps(packs, indent=2, ensure_ascii=False))
        return
    if not packs:
        print("No motion packs found.")
        return
    print(f"Found {len(packs)} motion pack(s) in {root}:")
    for p in packs:
        print(f"  - {p['id']:<14} | {p['name']} ({p['default_duration']}s, targets={p['targets']})")
        if p["summary"]:
            print(f"    {p['summary']}")


# ---------------------------------------------------------------------------
# Subcommand: next-index
# ---------------------------------------------------------------------------
def cmd_next_index(args: argparse.Namespace) -> None:
    root = Path(args.output_root)
    max_idx = 0
    if root.is_dir():
        for entry in root.iterdir():
            m = re.match(r"^(\d+)[-_]", entry.name)
            if m:
                max_idx = max(max_idx, int(m.group(1)))
    next_val = max_idx + 1
    width = max(2, args.width)
    print(f"{next_val:0{width}d}")


# ---------------------------------------------------------------------------
# Subcommand: inspect
# ---------------------------------------------------------------------------
def classify_bg_color(corners: list[tuple[int, int, int, int]]) -> str:
    if all(c[3] < 20 for c in corners):
        return "transparent"
    avg_r = sum(c[0] for c in corners) / len(corners)
    avg_g = sum(c[1] for c in corners) / len(corners)
    avg_b = sum(c[2] for c in corners) / len(corners)
    if avg_r >= 240 and avg_g >= 240 and avg_b >= 240:
        return "white"
    if avg_g >= 200 and avg_r <= 60 and avg_b <= 60:
        return "green"
    if avg_r >= 200 and avg_b >= 200 and avg_g <= 60:
        return "magenta"
    if avg_b >= 200 and avg_r <= 60 and avg_g <= 60:
        return "blue"
    return "other"


def cmd_inspect(args: argparse.Namespace) -> None:
    target = Path(args.path)
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = sorted(p for p in target.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    else:
        raise SystemExit(f"Path not found: {target}")

    rows = []
    for f in files:
        im = Image.open(f)
        has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
        rgba = im.convert("RGBA")
        w, h = rgba.size
        inset = min(4, max(0, min(w, h) // 10))
        corners = [
            rgba.getpixel((inset, inset)),
            rgba.getpixel((w - 1 - inset, inset)),
            rgba.getpixel((inset, h - 1 - inset)),
            rgba.getpixel((w - 1 - inset, h - 1 - inset)),
        ]
        bg_hint = classify_bg_color(corners)
        rows.append(
            {
                "file": f.name,
                "path": str(f),
                "width": w,
                "height": h,
                "aspect": round(w / h, 3),
                "has_alpha": has_alpha,
                "size_kb": round(f.stat().st_size / 1024, 1),
                "bg_hint": bg_hint,
                "tl_rgba": list(corners[0]),
                "br_rgba": list(corners[3]),
            }
        )
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    for r in rows:
        print(
            f"{r['file']} | {r['width']}x{r['height']} (ratio {r['aspect']}) | "
            f"alpha={r['has_alpha']} | {r['size_kb']} KB | bg={r['bg_hint']} | TL={tuple(r['tl_rgba'])}"
        )


# ---------------------------------------------------------------------------
# Subcommand: prep-base
# ---------------------------------------------------------------------------
def flood_exterior(rgba: Image.Image, predicate) -> bytearray:
    w, h = rgba.size
    px = rgba.load()
    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    def try_seed(x: int, y: int) -> None:
        idx = y * w + x
        if not visited[idx] and predicate(*px[x, y][:3]):
            visited[idx] = 1
            q.append((x, y))

    for x in range(w):
        try_seed(x, 0)
        try_seed(x, h - 1)
    for y in range(h):
        try_seed(0, y)
        try_seed(w - 1, y)

    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and predicate(*px[nx, ny][:3]):
                    visited[idx] = 1
                    q.append((nx, ny))
    return visited


def cmd_prep_base(args: argparse.Namespace) -> None:
    src = Path(args.input)
    dst = Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)

    im = Image.open(src)
    has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
    rgba = im.convert("RGBA")
    w, h = rgba.size

    method = args.bg_method
    if method == "auto":
        corners = [
            rgba.getpixel((4, 4)),
            rgba.getpixel((w - 5, 4)),
            rgba.getpixel((4, h - 5)),
            rgba.getpixel((w - 5, h - 5)),
        ]
        hint = classify_bg_color(corners)
        method = {
            "transparent": "alpha",
            "white": "flood-white",
            "green": "flood-green",
            "magenta": "flood-magenta",
            "blue": "flood-blue",
        }.get(hint, "none")

    cw_target, ch_target = ASPECT_SIZES[args.aspect]
    bg_rgb = SCREEN_RGB[args.screen]

    if method == "none":
        # Full-frame mode: fit/letterbox minimally without altering subject background
        rgb = im.convert("RGB")
        ratio = min(cw_target / rgb.width, ch_target / rgb.height)
        nw, nh = max(1, int(round(rgb.width * ratio))), max(1, int(round(rgb.height * ratio)))
        resample = Image.Resampling.NEAREST if args.nearest else Image.Resampling.LANCZOS
        resized = rgb.resize((nw, nh), resample)
        corner_bg = rgb.getpixel((0, 0))
        canvas = Image.new("RGB", (cw_target, ch_target), corner_bg)
        canvas.paste(resized, ((cw_target - nw) // 2, (ch_target - nh) // 2))
        canvas.save(dst)
        print(f"PREP_OK ({method}): {dst} | {cw_target}x{ch_target}")
        return

    if method == "rembg":
        try:
            from rembg import new_session, remove  # type: ignore
        except ImportError as exc:
            raise SystemExit(
                "rembg is not installed. Run via: "
                'uv run --with "rembg[cpu]" --with pillow python scripts/video_ops.py prep-base ...'
            ) from exc
        session = new_session(args.rembg_model)
        cut = remove(
            rgba,
            session=session,
            alpha_matting=True,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=15,
            alpha_matting_erode_size=5,
        )
        alpha = cut.split()[3]
        apx = alpha.load()
        for y in range(h):
            for x in range(w):
                if apx[x, y] < 95:
                    apx[x, y] = 0
                elif apx[x, y] > 235:
                    apx[x, y] = 255
        rgba = cut
        rgba.putalpha(alpha)
    elif method == "alpha":
        if not has_alpha:
            raise SystemExit(f"Input image has no alpha channel: {src}")
        alpha = rgba.split()[3]
    elif method.startswith("flood-"):
        target_name = method.split("-", 1)[1]
        tol = args.tol if args.tol is not None else (28 if target_name == "white" else 65)
        if target_name == "white":
            pred = lambda r, g, b: r >= 255 - tol and g >= 255 - tol and b >= 255 - tol
        elif target_name == "green":
            pred = lambda r, g, b: g >= 255 - tol and r <= tol and b <= tol
        elif target_name == "magenta":
            pred = lambda r, g, b: r >= 255 - tol and b >= 255 - tol and g <= tol
        elif target_name == "blue":
            pred = lambda r, g, b: b >= 255 - tol and r <= tol and g <= tol
        else:
            raise SystemExit(f"Unsupported flood method: {method}")
        ext = flood_exterior(rgba, pred)
        alpha = Image.new("L", (w, h), 255)
        apx = alpha.load()
        for y in range(h):
            row = y * w
            for x in range(w):
                if ext[row + x]:
                    apx[x, y] = 0
        rgba.putalpha(alpha)
    else:
        raise SystemExit(f"Unsupported --bg-method: {method}")

    if args.clear_interior_white:
        px = rgba.load()
        alpha = rgba.split()[3]
        apx = alpha.load()
        for y in range(h):
            for x in range(w):
                if apx[x, y] > 0:
                    r, g, b, _ = px[x, y]
                    if r > 210 and g > 210 and b > 210 and (max(r, g, b) - min(r, g, b)) < 28:
                        apx[x, y] = 0
        rgba.putalpha(alpha)

    if args.erode > 0:
        alpha = rgba.split()[3]
        for _ in range(args.erode):
            alpha = alpha.filter(ImageFilter.MinFilter(3))
        if not args.nearest:
            alpha = alpha.filter(ImageFilter.GaussianBlur(0.7))
        rgba.putalpha(alpha)

    # Tightly crop non-transparent bounds before centering with uniform margin
    bbox = rgba.split()[3].getbbox()
    if bbox:
        rgba = rgba.crop(bbox)

    ratio = min(args.scale_size / rgba.width, args.scale_size / rgba.height)
    nw, nh = max(1, int(round(rgba.width * ratio))), max(1, int(round(rgba.height * ratio)))
    resample = Image.Resampling.NEAREST if args.nearest else Image.Resampling.LANCZOS
    fg = rgba.resize((nw, nh), resample)

    canvas = Image.new("RGB", (cw_target, ch_target), bg_rgb)
    ox = (cw_target - nw) // 2
    oy = (ch_target - nh) // 2 + args.y_offset
    canvas.paste(fg, (ox, oy), fg.split()[3])
    canvas.save(dst)
    print(f"PREP_OK ({method} -> {args.screen}): {dst} | {cw_target}x{ch_target} | fg={nw}x{nh}")


# ---------------------------------------------------------------------------
# Subcommand: make-grid
# ---------------------------------------------------------------------------
def cmd_make_grid(args: argparse.Namespace) -> None:
    paths: list[Path] = []
    for item in args.inputs:
        p = Path(item)
        if p.is_dir():
            matched = sorted(Path(x) for x in glob.glob(str(p / args.glob), recursive=True))
            paths.extend(m for m in matched if m.is_file() and m.suffix.lower() in IMAGE_EXTS)
        elif p.is_file():
            paths.append(p)
        else:
            matched = sorted(Path(x) for x in glob.glob(item, recursive=True))
            paths.extend(m for m in matched if m.is_file() and m.suffix.lower() in IMAGE_EXTS)

    if not paths:
        raise SystemExit("No images matched for make-grid.")

    cols = max(1, args.cols)
    rows = (len(paths) + cols - 1) // cols
    tw, th = args.thumb_w, args.thumb_h
    sheet = Image.new("RGB", (tw * cols, th * rows), (30, 34, 42))
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB")
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        ox = (i % cols) * tw + (tw - im.width) // 2
        oy = (i // cols) * th + (th - im.height) // 2
        sheet.paste(im, (ox, oy))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"GRID_OK: {out} | {len(paths)} images ({cols}x{rows})")


# ---------------------------------------------------------------------------
# Keying, QA sheet, and Alpha Math Helpers
# ---------------------------------------------------------------------------
def sample_corner_color(raw_video: str, time_sec: float = 0.2) -> tuple[int, int, int, str]:
    with tempfile.TemporaryDirectory() as td:
        frame_png = os.path.join(td, "sample.png")
        run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(time_sec),
                "-i",
                raw_video,
                "-frames:v",
                "1",
                frame_png,
            ]
        )
        im = Image.open(frame_png).convert("RGB")
        w, h = im.size
        inset = min(16, max(2, min(w, h) // 20))
        pts = [
            im.getpixel((inset, inset)),
            im.getpixel((w - 1 - inset, inset)),
            im.getpixel((inset, h - 1 - inset)),
            im.getpixel((w - 1 - inset, h - 1 - inset)),
        ]
        r = int(round(sum(p[0] for p in pts) / 4.0))
        g = int(round(sum(p[1] for p in pts) / 4.0))
        b = int(round(sum(p[2] for p in pts) / 4.0))
        return r, g, b, f"0x{r:02X}{g:02X}{b:02X}"


def detect_screen_mode(r: int, g: int, b: int) -> str:
    if g > r + 50 and g > b + 50:
        return "green"
    if b > r + 50 and b > g + 50:
        return "blue"
    if r > g + 50 and b > g + 50:
        return "magenta"
    return "green"


def build_key_filter(
    hex_color: str,
    mode: str,
    sim: float,
    blend: float,
    despill_mix: float,
    erode: bool,
) -> str:
    if mode == "green":
        base = f"[0:v]chromakey={hex_color}:{sim}:{blend},despill=type=green:mix={despill_mix}:expand=0"
        if erode:
            return (
                f"{base},format=rgba,split[rgb][a];"
                f"[a]alphaextract,erosion,gblur=sigma=0.5[am];"
                f"[rgb][am]alphamerge"
            )
        return base
    if mode == "blue":
        base = f"[0:v]chromakey={hex_color}:{sim}:{blend},despill=type=blue:mix={despill_mix}:expand=0"
        if erode:
            return (
                f"{base},format=rgba,split[rgb][a];"
                f"[a]alphaextract,erosion,gblur=sigma=0.5[am];"
                f"[rgb][am]alphamerge"
            )
        return base
    # Magenta: keep similarity tight to protect neutral grey/white interiors,
    # strip magenta spill via selectivecolor, optionally choke alpha 1px.
    if erode:
        return (
            f"[0:v]chromakey={hex_color}:{sim}:{blend},format=rgba,split[rgb][a];"
            f"[rgb]format=rgb24,selectivecolor=magentas=-1 -1 -1 0,format=rgba[cleanrgb];"
            f"[a]alphaextract,erosion,gblur=sigma=0.5[am];"
            f"[cleanrgb][am]alphamerge"
        )
    return (
        f"[0:v]chromakey={hex_color}:{sim}:{blend},format=rgba,split[rgb][a];"
        f"[rgb]format=rgb24,selectivecolor=magentas=-1 -1 -1 0,format=rgba[cleanrgb];"
        f"[a]alphaextract[am];"
        f"[cleanrgb][am]alphamerge"
    )


def compute_auto_crop(raw_video: str, key_fc: str, pad: int = 16) -> tuple[int, int, int, int] | None:
    info = probe_video(raw_video)
    w, h = info["width"], info["height"]
    total = max(1, info["nb_frames"])
    sample_indices = sorted({max(0, min(total - 1, int(round(total * frac)))) for frac in (0.02, 0.2, 0.4, 0.6, 0.8, 0.96)})
    select_expr = "+".join(f"eq(n,{idx})" for idx in sample_indices)
    with tempfile.TemporaryDirectory() as td:
        pattern = os.path.join(td, "f_%02d.png")
        fc = f"{key_fc}[keyed];[keyed]select='{select_expr}',setpts=N/FRAME_RATE/TB"
        run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                raw_video,
                "-filter_complex",
                fc,
                "-fps_mode",
                "vfr",
                pattern,
            ]
        )
        x0, y0, x1, y1 = w, h, 0, 0
        for p in sorted(Path(td).glob("f_*.png")):
            im = Image.open(p).convert("RGBA")
            bb = im.split()[3].getbbox()
            if bb:
                x0 = min(x0, bb[0])
                y0 = min(y0, bb[1])
                x1 = max(x1, bb[2])
                y1 = max(y1, bb[3])
        if x1 <= x0 or y1 <= y0:
            return None
        x0 = max(0, (x0 - pad) & ~1)
        y0 = max(0, (y0 - pad) & ~1)
        x1 = min(w, ((x1 + pad + 1) & ~1))
        y1 = min(h, ((y1 + pad + 1) & ~1))
        cw = max(2, (x1 - x0) & ~1)
        ch = max(2, (y1 - y0) & ~1)
        return cw, ch, x0, y0


def render_qa_sheet(video_path: str, qa_path: str, transparent: bool = True) -> dict[str, Any]:
    info = probe_video(video_path)
    total = max(4, info["nb_frames"])
    f_indices = [
        min(total - 1, 2),
        min(total - 1, int(round(total * 0.28))),
        min(total - 1, int(round(total * 0.56))),
        max(0, total - 5),
    ]
    select_expr = "+".join(f"eq(n,{idx})" for idx in f_indices)

    in_args = ["-c:v", "libvpx-vp9", "-i", video_path] if video_path.lower().endswith(".webm") else ["-i", video_path]

    # Compute scaled tile dimensions preserving aspect
    vw = info["width"] or 720
    vh = info["height"] or 1280
    tile_h = 640
    tile_w = max(2, int(round(tile_h * (vw / vh))) & ~1)
    sheet_w = tile_w * 4

    Path(qa_path).parent.mkdir(parents=True, exist_ok=True)
    if transparent:
        fc = (
            f"[0:v]select='{select_expr}',setpts=N/FRAME_RATE/TB,scale={tile_w}:{tile_h},tile=4x1[fg];"
            f"color=c=#1e293b:s={sheet_w}x{tile_h},"
            f"geq=r='if(eq(mod(floor(X/16)+floor(Y/16),2),0),30,51)':"
            f"g='if(eq(mod(floor(X/16)+floor(Y/16),2),0),41,65)':"
            f"b='if(eq(mod(floor(X/16)+floor(Y/16),2),0),59,85)'[bg];"
            f"[bg][fg]overlay=0:0:shortest=1"
        )
    else:
        fc = f"[0:v]select='{select_expr}',setpts=N/FRAME_RATE/TB,scale={tile_w}:{tile_h},tile=4x1"

    run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            *in_args,
            "-filter_complex",
            fc,
            "-frames:v",
            "1",
            qa_path,
        ]
    )

    audit: dict[str, Any] = {
        "qa_sheet": qa_path,
        "width": info["width"],
        "height": info["height"],
        "codec": info["codec"],
        "alpha_mode": info["alpha_mode"],
    }

    if transparent:
        with tempfile.TemporaryDirectory() as td:
            check_png = os.path.join(td, "alpha_check.png")
            run_cmd(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    *in_args,
                    "-vf",
                    f"select='eq(n,{f_indices[0]})'",
                    "-frames:v",
                    "1",
                    check_png,
                ]
            )
            im = Image.open(check_png).convert("RGBA")
            a_band = im.split()[3]
            w, h = im.size
            inset = min(10, max(1, min(w, h) // 20))
            corner_alphas = [
                a_band.getpixel((inset, inset)),
                a_band.getpixel((w - 1 - inset, inset)),
                a_band.getpixel((inset, h - 1 - inset)),
                a_band.getpixel((w - 1 - inset, h - 1 - inset)),
            ]
            hist = a_band.histogram()
            total_px = w * h
            opaque_px = sum(hist[245:256])
            semi_px = sum(hist[20:245])
            max_alpha = max(i for i, count in enumerate(hist) if count > 0)
            audit.update(
                {
                    "corner_alpha_max": max(corner_alphas),
                    "interior_alpha_max": max_alpha,
                    "opaque_pct": round(100.0 * opaque_px / total_px, 2),
                    "semi_transparent_pct": round(100.0 * semi_px / total_px, 2),
                    "ghosting_warning": max_alpha < 250 or (opaque_px < semi_px and opaque_px > 0),
                }
            )
    return audit


def apply_loop_fallback(input_video: str, output_video: str, loop_mode: str, is_transparent: bool, fmt: str, crf: int, keep_audio: bool) -> None:
    info = probe_video(input_video)
    dur = max(1.0, info["duration"])
    in_args = ["-c:v", "libvpx-vp9", "-i", input_video] if input_video.lower().endswith(".webm") else ["-i", input_video]

    if loop_mode == "pingpong":
        fc = "[0:v]split[fwd][rev];[rev]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[rev2];[fwd][rev2]concat=n=2:v=1:a=0"
    elif loop_mode == "xfade":
        fade = min(0.4, dur * 0.2)
        main_end = max(0.2, dur - fade)
        fc = (
            f"[0:v]split[a][b];"
            f"[a]trim=start={fade}:end={dur},setpts=PTS-STARTPTS[body];"
            f"[b]trim=start=0:end={fade},setpts=PTS-STARTPTS[head];"
            f"[body][head]xfade=transition=fade:duration={fade}:offset={max(0.1, main_end - fade)}"
        )
    else:
        raise SystemExit(f"Unknown loop_mode: {loop_mode}")

    enc_args: list[str]
    if is_transparent and fmt == "webm":
        enc_args = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", str(crf), "-auto-alt-ref", "0"]
    elif is_transparent and fmt == "mov":
        enc_args = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    else:
        enc_args = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-movflags", "+faststart"]

    audio_args = [] if keep_audio else ["-an"]
    run_cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *in_args, "-filter_complex", fc, *enc_args, *audio_args, output_video])


# ---------------------------------------------------------------------------
# Subcommand: key-export
# ---------------------------------------------------------------------------
def cmd_key_export(args: argparse.Namespace) -> None:
    raw = str(Path(args.raw_video))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    r, g, b, hex_color = sample_corner_color(raw)
    mode = detect_screen_mode(r, g, b) if args.mode == "auto" else args.mode

    # Smart defaults per chroma color
    default_sim = {"green": 0.22, "blue": 0.24, "magenta": 0.24}[mode]
    default_blend = {"green": 0.08, "blue": 0.08, "magenta": 0.06}[mode]
    sim = args.sim if args.sim is not None else default_sim
    blend = args.blend if args.blend is not None else default_blend
    despill_mix = args.despill_mix
    erode = args.erode if args.erode is not None else (mode == "magenta")

    if mode == "magenta" and sim > 0.28:
        print(
            f"WARNING: magenta --sim={sim} > 0.28 may ghost neutral white/grey interiors; "
            "recommend --sim 0.24 --blend 0.05 --erode.",
            file=sys.stderr,
        )

    print(f"SAMPLED ({mode}): RGB=({r},{g},{b}) HEX={hex_color} | sim={sim} blend={blend} erode={erode}")
    fc = build_key_filter(hex_color, mode, sim, blend, despill_mix, erode)

    if args.auto_crop:
        crop = compute_auto_crop(raw, fc, pad=args.crop_pad)
        if crop:
            cw, ch, cx, cy = crop
            fc = f"{fc},crop={cw}:{ch}:{cx}:{cy}"
            print(f"AUTO_CROP: {cw}x{ch}+{cx}+{cy}")

    if args.format == "webm":
        enc_args = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", str(args.crf), "-auto-alt-ref", "0"]
    elif args.format == "mov":
        enc_args = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    else:
        raise SystemExit(f"Unsupported transparent format: {args.format}")

    audio_args = [] if args.keep_audio else ["-an"]

    if args.loop_fallback != "none":
        with tempfile.TemporaryDirectory() as td:
            tmp_out = os.path.join(td, f"keyed.{args.format}")
            run_cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw, "-filter_complex", fc, *enc_args, *audio_args, tmp_out])
            apply_loop_fallback(tmp_out, str(out), args.loop_fallback, True, args.format, args.crf, args.keep_audio)
    else:
        run_cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw, "-filter_complex", fc, *enc_args, *audio_args, str(out)])

    size_kb = round(out.stat().st_size / 1024, 1)
    print(f"EXPORT_OK: {out} | {size_kb} KB")

    if args.qa_sheet:
        audit = render_qa_sheet(str(out), args.qa_sheet, transparent=True)
        print("ALPHA_AUDIT:", json.dumps(audit))


# ---------------------------------------------------------------------------
# Subcommand: finalize-mp4 (Full-Frame mode)
# ---------------------------------------------------------------------------
def cmd_finalize_mp4(args: argparse.Namespace) -> None:
    raw = str(Path(args.raw_video))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    audio_args = ["-c:a", "aac", "-b:a", "128k"] if args.keep_audio else ["-an"]

    if args.loop_fallback != "none":
        apply_loop_fallback(raw, str(out), args.loop_fallback, False, "mp4", args.crf, args.keep_audio)
    else:
        run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                raw,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                str(args.crf),
                "-movflags",
                "+faststart",
                *audio_args,
                str(out),
            ]
        )
    size_kb = round(out.stat().st_size / 1024, 1)
    print(f"MP4_OK: {out} | {size_kb} KB")
    if args.qa_sheet:
        audit = render_qa_sheet(str(out), args.qa_sheet, transparent=False)
        print("QA_AUDIT:", json.dumps(audit))


# ---------------------------------------------------------------------------
# Subcommand: qa-sheet
# ---------------------------------------------------------------------------
def cmd_qa_sheet(args: argparse.Namespace) -> None:
    audit = render_qa_sheet(args.video, args.output, transparent=not args.opaque)
    print(json.dumps(audit, indent=2))


# ---------------------------------------------------------------------------
# CLI Argument Parser
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cross-platform utilities for image-to-motion-studio.")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("list-motions", help="Discover pluggable motion packs dynamically.")
    sp.add_argument("motions_dir", help="Path to motions/ directory.")
    sp.add_argument("--json", action="store_true", help="Output JSON.")
    sp.set_defaults(func=cmd_list_motions)

    sp = sub.add_parser("next-index", help="Print next sequential zero-padded index for an output directory.")
    sp.add_argument("output_root", help="Target asset library root directory.")
    sp.add_argument("--width", type=int, default=2, help="Zero-padding width (default: 2).")
    sp.set_defaults(func=cmd_next_index)

    sp = sub.add_parser("inspect", help="Inspect image dimensions, alpha, size, and corner background hints.")
    sp.add_argument("path", help="Image file or directory.")
    sp.add_argument("--json", action="store_true", help="Output JSON.")
    sp.set_defaults(func=cmd_inspect)

    sp = sub.add_parser("prep-base", help="Prepare a canonical base image on a flat chroma screen (or full-frame).")
    sp.add_argument("input", help="Source image path.")
    sp.add_argument("output", help="Output PNG path.")
    sp.add_argument(
        "--bg-method",
        default="auto",
        choices=["auto", "none", "alpha", "flood-white", "flood-green", "flood-magenta", "flood-blue", "rembg"],
        help="Background isolation strategy (default: auto).",
    )
    sp.add_argument("--screen", default="green", choices=["green", "magenta", "blue"], help="Target chroma screen color.")
    sp.add_argument("--aspect", default="9:16", choices=["9:16", "16:9", "1:1"], help="Target canvas aspect ratio.")
    sp.add_argument("--scale-size", type=int, default=720, help="Max subject width/height on canvas (px).")
    sp.add_argument("--y-offset", type=int, default=60, help="Vertical offset from center (px, positive = lower).")
    sp.add_argument("--erode", type=int, default=0, help="Inward alpha erosion passes to strip white halo / JPEG ringing.")
    sp.add_argument("--tol", type=int, default=None, help="Flood-fill color tolerance (0-255).")
    sp.add_argument("--nearest", action="store_true", help="Use nearest-neighbor resampling (preserves crisp pixel art).")
    sp.add_argument("--clear-interior-white", action="store_true", help="Also clear enclosed neutral-white holes (only for subjects with zero white interior parts).")
    sp.add_argument("--rembg-model", default="u2net", help="rembg model name (default: u2net).")
    sp.set_defaults(func=cmd_prep_base)

    sp = sub.add_parser("make-grid", help="Build a visual contact sheet grid for Gate 1 QA.")
    sp.add_argument("inputs", nargs="+", help="Image files, globs, or directories.")
    sp.add_argument("-o", "--output", required=True, help="Output contact sheet image path.")
    sp.add_argument("--glob", default="*.png", help="Glob pattern when an input is a directory (e.g. '**/base_*.png').")
    sp.add_argument("--cols", type=int, default=4, help="Grid columns (default: 4).")
    sp.add_argument("--thumb-w", type=int, default=270, help="Thumbnail width (default: 270).")
    sp.add_argument("--thumb-h", type=int, default=480, help="Thumbnail height (default: 480).")
    sp.set_defaults(func=cmd_make_grid)

    sp = sub.add_parser("key-export", help="Sample chroma color, key out screen, and export transparent WebM or ProRes MOV.")
    sp.add_argument("raw_video", help="Raw chroma-screen video file.")
    sp.add_argument("output", help="Output transparent video path (.webm or .mov).")
    sp.add_argument("--mode", default="auto", choices=["auto", "green", "magenta", "blue"], help="Chroma screen color (default: auto-detect).")
    sp.add_argument("--format", default="webm", choices=["webm", "mov"], help="Output format (default: webm).")
    sp.add_argument("--sim", type=float, default=None, help="ffmpeg chromakey similarity.")
    sp.add_argument("--blend", type=float, default=None, help="ffmpeg chromakey blend.")
    sp.add_argument("--despill-mix", type=float, default=0.45, help="Green/blue despill mix (default: 0.45).")
    sp.add_argument("--erode", dest="erode", action="store_true", default=None, help="Enable 1px alpha edge choke.")
    sp.add_argument("--no-erode", dest="erode", action="store_false", help="Disable 1px alpha edge choke.")
    sp.add_argument("--auto-crop", action="store_true", help="Tightly crop empty outer transparent margins across the clip.")
    sp.add_argument("--crop-pad", type=int, default=16, help="Extra padding (px) around --auto-crop bbox.")
    sp.add_argument("--loop-fallback", default="none", choices=["none", "xfade", "pingpong"], help="Post-process loop fallback for start-frame-only backends.")
    sp.add_argument("--keep-audio", action="store_true", help="Keep audio stream instead of muting.")
    sp.add_argument("--crf", type=int, default=24, help="Quality CRF (default: 24).")
    sp.add_argument("--qa-sheet", default=None, help="Optional path to write 4-frame dark-checkerboard QA strip + run alpha audit.")
    sp.set_defaults(func=cmd_key_export)

    sp = sub.add_parser("finalize-mp4", help="Finalize a full-frame (non-transparent) animated MP4.")
    sp.add_argument("raw_video", help="Raw generated video file.")
    sp.add_argument("output", help="Output MP4 path.")
    sp.add_argument("--loop-fallback", default="none", choices=["none", "xfade", "pingpong"], help="Loop fallback mode.")
    sp.add_argument("--keep-audio", action="store_true", help="Keep audio stream.")
    sp.add_argument("--crf", type=int, default=22, help="H.264 CRF (default: 22).")
    sp.add_argument("--qa-sheet", default=None, help="Optional path to write 4-frame QA strip.")
    sp.set_defaults(func=cmd_finalize_mp4)

    sp = sub.add_parser("qa-sheet", help="Render a 4-frame QA contact sheet and run mathematical alpha audit.")
    sp.add_argument("video", help="Video file (.webm, .mov, .mp4).")
    sp.add_argument("output", help="Output QA sheet PNG path.")
    sp.add_argument("--opaque", action="store_true", help="Treat as full-frame opaque video (skip checkerboard & alpha audit).")
    sp.set_defaults(func=cmd_qa_sheet)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
