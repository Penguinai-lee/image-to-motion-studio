# Chroma Keying, Export Formats & Gate 2 Visual QA

Use this reference in Steps 5–6 to turn raw generated videos into clean, production-ready transparent or full-frame assets and verify quality with zero wasted video re-runs.

---

## 1. Always Sample the Encoded Screen Color First

H.264 / YUV 4:2:0 video compression shifts pure RGB chroma colors slightly:
- `#00FF00` typically encodes as `~RGB(6..18, 235..248, 16..24)`
- `#FF00FF` typically encodes as `~RGB(245..249, 10..13, 234..236)`
- `#0000FF` typically encodes as `~RGB(2..14, 4..18, 235..246)`

`scripts/video_ops.py key-export` automatically samples the 4 outer corners (`16 px` inset) of frame `0.2 s` and passes the exact sampled hex color to `ffmpeg`'s `chromakey` filter. Do **not** hardcode `#00FF00` / `#FF00FF` / `#0000FF` during keying.

---

## 2. Proven Keying & Despill Matrix

| Screen Mode | Default `--sim` | Default `--blend` | Despill & Edge Pipeline | Critical Pitfall to Avoid |
| :--- | :---: | :---: | :--- | :--- |
| **`green`** | `0.22` | `0.08` | `chromakey` + `despill=type=green:mix=0.45` | For yellow/cyan accents (e.g., glowing aqua orb, golden fur), tighten `--sim 0.20 --despill-mix 0.35` so warm yellow or cyan does not shift. |
| **`blue`** | `0.24` | `0.08` | `chromakey` + `despill=type=blue:mix=0.45` | Avoid on subjects with blue clothing/eyes. Ideal for golden-yellow and terracotta/coral-orange characters. |
| **`magenta`** | `0.24` | `0.05–0.06` | `chromakey` + `selectivecolor=magentas=-1 -1 -1 0` + `--erode` (1 px alpha choke + `gblur=sigma=0.5`) | **CRITICAL:** Never push magenta `--sim` above `0.28` on white/grey/monochrome subjects! In YUV UV-space, neutral grey `(U=0, V=0)` sits ~`0.35` from magenta; `sim=0.32 + blend=0.08` makes white/grey bodies 40–50% semi-transparent (ghosted). Keep `sim <= 0.24`, `blend <= 0.06`, and remove thin 1–2 px magenta rims with `selectivecolor` + `--erode` instead. |

---

## 3. Export Formats & Optional Post-Processing

| Target Use Case | Command Flag | Codec & Pixel Format | Notes |
| :--- | :--- | :--- | :--- |
| **HyperFrames / Web / Electron / OBS** *(default)* | `--format webm` | `libvpx-vp9`, `yuva420p`, `-auto-alt-ref 0`, `alpha_mode=1` | Compact (~0.4–1.7 MB for 5 s), native alpha in Chromium `<video>` tags |
| **Premiere Pro / After Effects / DaVinci / Jianying** | `--format mov` | `prores_ks -profile:v 4444`, `yuva444p10le` | Visually lossless alpha master for desktop NLEs |
| **Full-Frame (Non-Transparent)** | `finalize-mp4` | `libx264`, `yuv420p`, `+faststart` | Keeps original background; optional mute & loop fallback |

### Useful Optional Flags
- **`--auto-crop`**: Scans sampled frames across the clip to find the union non-transparent bounding box (plus a small safety margin, rounded to even dimensions) and crops away empty outer transparent borders. Ideal when CSS layouts position avatars flush against `bottom: 0` in HyperFrames.
- **`--loop-fallback xfade`** (for start-frame-only video backends): Cross-fades the tail smoothly into the head over `0.4 s` so the clip loops without a hard jump.
- **`--loop-fallback pingpong`** (for start-frame-only backends on `idle`/gentle bobbing): Plays forward then smoothly reverses back to frame 0.
- **`--keep-audio`**: Keeps original audio stream (default strips audio `-an` so reusable overlay assets stay cleanly silent).

---

## 4. Gate 2 Dual Verification (Math + Visual)

Always verify every transparent output before declaring done:

1. **Mathematical Alpha Assertion** (printed automatically by `key-export` and `qa-sheet`):
   - `corner_alpha == 0` (outer background is 100% transparent).
   - `interior_max_alpha == 255` and `subject_opaque_ratio` is healthy (confirms the character body was **not** ghosted/semi-transparent).
   - `alpha_mode=1` metadata present for VP9 WebM.
2. **4-Frame Dark-Checkerboard Visual QA (`qa-sheet`)**:
   - Extracts 4 evenly spaced frames (`start`, `early motion`, `peak motion`, `return-to-start`), decodes **with `-c:v libvpx-vp9`** (critical! FFmpeg's default `vp9` decoder drops alpha unless `-c:v libvpx-vp9` is passed before `-i`), and composites them side-by-side over a dark slate checkerboard.
   - Check every sheet (delegate >=4 sheets to a read-only subagent returning text-only verdicts):
     - [ ] **Edges**: Zero green/blue/magenta halo, zero background squares, crisp fur/hair/fingers/laptop rims.
     - [ ] **Interiors**: Zero accidental holes or ghosting (white shells, translucent orbs, eyes, ears, and yellow/green fur stay 100% solid).
     - [ ] **Motion & Anatomy**: Clear intended action across frames 2–3, consistent identity, no extra fingers or unwanted sprouted limbs on armless mascots.
     - [ ] **Loop Continuity**: Frame 4 cleanly matches Frame 1's pose and position.

### Local Re-Key Recovery (0 Video Cost)
If Gate 2 flags `NEEDS_REKEY` (thin color rim or slight ghosting) while the animation itself is good:
- **Never regenerate the video!** Adjust `--sim`, `--blend`, `--despill-mix`, or `--erode` and re-run `scripts/video_ops.py key-export` on the saved `raw/*.mp4`, then re-check the updated QA sheet.
