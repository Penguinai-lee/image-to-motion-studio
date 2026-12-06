---
name: image-to-motion-studio
description: >-
  Animate any input image or avatar batch into reusable, seamlessly looping
  videos — either transparent-background overlay assets (VP9 WebM / ProRes 4444
  MOV for HyperFrames, web, or NLEs) or full-frame animated clips (MP4) — using
  pluggable motion packs. Works across any AI agent and any image-to-video model
  (gflow MCP/CLI, Veo API, Kling, Runway, Seedance, ComfyUI, or native video
  tools). Use when the user asks to animate images or avatars, turn static
  characters/sprites/turnarounds into reusable transparent video assets, build
  looping greet/idle/talk motion libraries, or add a new reusable motion pack.
---

# Image to Motion Studio

A portable, cross-agent, backend-agnostic workflow that turns **any single image or image batch** into reusable, looping video assets powered by pluggable motion packs in `./motions/`.

> **Extensibility rule:** Never hardcode motion lists in this file. Always discover available motions dynamically by scanning `./motions/*/` (ignoring `_template`).

---

## Quick Mode Router

| User Intent | Path |
| :--- | :--- |
| Animate images into **transparent overlay assets** (avatars, mascots, icons, cutouts for web/HyperFrames/NLE) | Run **Core Workflow (Steps 1–6)** in `transparent` mode |
| Animate arbitrary photos, posters, or scenes as **full-frame video** (keep original background) | Run **Core Workflow (Steps 1–6)** in `full-frame` mode (skip chroma-screen replacement & keying) |
| Add / register a new reusable motion pack (e.g., `celebrate`, `think`, `spin`) | Read [references/register-new-motion.md](./references/register-new-motion.md) |
| Select and configure the video-generation backend available in the current environment | Read [references/video-backends.md](./references/video-backends.md) |

---

## Core Workflow

### Step 1: Discover Motions, Mode & Video Backend

1. **Discover available motion packs dynamically** (scans `./motions/*/` excluding `_template`):
   ```bash
   python ./scripts/video_ops.py list-motions ./motions
   ```
   (If Python is unavailable, list subdirectories of `./motions/` and read each `motion.md`.)
   - Read the selected `motions/<motion_id>/motion.md` file(s). Default to `greet` for character/avatar batches or `subtle-alive` for arbitrary non-character images unless the user specifies otherwise.
2. **Choose output mode & format**:
   - **`transparent` mode** (default for avatars/cutouts/overlays): defaults to silent **VP9 WebM with Alpha (`yuva420p`)** for web/HyperFrames; supports `--format mov` (ProRes 4444) for Premiere/AE/DaVinci/Jianying and optional `--auto-crop`.
   - **`full-frame` mode** (for scenes/posters/photos): keeps original composition and exports `.mp4` (silent or with audio per user request).
3. **Detect video backend & capabilities** via [references/video-backends.md](./references/video-backends.md):
   - Note whether the backend supports **dual-frame locking** (`initial_frame` + `end_frame` for native seamless loops) or **start-frame only** (use `video_ops.py` loop fallback `pingpong` or `xfade`).
   - Note supported aspect ratios (e.g., `9:16`, `16:9`, `1:1`) and clip durations (prefer 4–5 s for crisp loops).
   - **Spend confirmation**: Before starting paid video generations (especially batches), check account balance if supported, estimate total cost, and confirm with the user if they have not already approved running the batch.

### Step 2: Inspect & Triage Every Input Image

Run the metadata inspector first:
```bash
python ./scripts/video_ops.py inspect <input_file_or_dir>
```
Then visually inspect each input image (for batches of >=4 images, delegate inspection to a read-only subagent returning **text-only** findings if your agent supports subagents) and classify per [references/triage-and-prep.md](./references/triage-and-prep.md):

1. **Subject Type**: `limbed_character` | `naturally_limbless` (mascots/blobs — **never** sprout arms/legs/mouth!) | `object_or_scene`.
2. **Completeness & Framing**:
   - `ready`: complete single figure or full-frame image.
   - `cropped_incomplete`: visibly severed limbs/torso that will break motion -> repair first with a free/cheap image model (or `image-style-studio`) before spending video credits.
   - `turnaround_sheet`: multi-view sheet -> extract ONE clean high-res front-facing single character via image-to-image (avoid low-res crops with floor shadows).
3. **Background & Chroma Key Color** (`transparent` mode only):
   - Default **`green` (`#00FF00`)**.
   - Subject contains green / lime / cyan / mint-green -> switch to **`magenta` (`#FF00FF`)**.
   - Subject is warm yellow / orange / terracotta with no blue -> switch to **`blue` (`#0000FF`)**.
   - Identify removal method: `closed_outline_flood` (pixel art / 2D ink lineart on white), `ai_matting` (`rembg` for 3D renders on white with ground shadows or light-on-white rims), `alpha_composite` (existing transparent PNG), or `existing_screen_cleanup` (existing green/blue screen with halo or interior holes).

### Step 3: Prepare Standardized Base Images (Gate 1 — Before Spending Video Credits)

For each item, build a reusable canonical `base_<aspect>.png` stored inside `<output_root>/<numbered_slug>/`:
- **Sequential numbering**: Scan `<output_root>` for existing numbered prefixes (`01-`, `02-`, ...) and continue numbering automatically when appending new items.
- **Standardized margins**: In `transparent` mode, center the subject with generous motion headroom (~20–35% padding on sides/top) on a 100% flat chroma screen (`#00FF00` / `#FF00FF` / `#0000FF`) so raised hands or hops never clip frame edges.
- Use `scripts/video_ops.py prep-base` (see [references/triage-and-prep.md](./references/triage-and-prep.md) for exact flags, enclosed white-hole checks, and `rembg` usage).
- **Mandatory Gate 1 QA**: Build a preview grid with `scripts/video_ops.py make-grid` and visually verify every prepared base image (no leftover ground shadow, no missed enclosed white holes, no eaten white headwear/highlights, no green holes). Fix any `NEEDS_FIX` base **before** calling any video model.

### Step 4: Generate Raw Video Master(s)

For each verified base image:
1. Build the prompt from the chosen `motions/<motion_id>/motion.md` template, filling in:
   - Exact subject appearance, art style, and signature props from Step 2 triage.
   - Limb branch (`limbed` vs `naturally_limbless` with explicit negative `do not add arms, hands, legs, or a mouth`).
   - In `transparent` mode, lock all 4 chroma invariants: **static locked-off camera**, **flat unchanged chroma background with zero floor/shadows**, **smooth return to starting pose**, and **`Silent, no speech, no music, no text, no watermarks`** (unless audio is requested).
2. Call the selected video backend ([references/video-backends.md](./references/video-backends.md)):
   - Pass `initial_frame = base_image` and (when supported) `end_frame = base_image` so all motions for the same subject share the exact same canonical start/end pose and stitch seamlessly.
   - Save raw master video to `<output_root>/<numbered_slug>/raw/<motion_id>_<screen_or_raw>.mp4`.
   - **Pacing & safety**: On browser-driven backends (e.g., `gflow`), run **strictly sequentially**, **reuse one project ID** across the batch, pace submissions gently, and **stop immediately** on WAF / unusual-activity refusals (`next_action: "wait"` — never retry into a cooldown).

### Step 5: Key, Loop-Fix & Export Production Assets

1. **In `transparent` mode**, convert each raw master via `scripts/video_ops.py key-export`:
   - Auto-samples actual encoded corner RGB (compensating for H.264/YUV color shift) instead of assuming literal `#00FF00`.
   - Applies the color-specific keying + despill pipeline (`green` / `blue` / `magenta` with neutral-body protection; details in [references/keying-and-qa.md](./references/keying-and-qa.md)).
   - Exports silent transparent WebM (`transparent/<motion_id>.webm`, default) or ProRes 4444 MOV (`--format mov`).
   - If the video backend did not support `end_frame` locking and the user wants a seamless loop, add `--loop-fallback xfade` or `--loop-fallback pingpong`.
   - Add `--auto-crop` if the user wants tight transparent bounding boxes for CSS bottom-edge alignment.
2. **In `full-frame` mode**, run `scripts/video_ops.py finalize-mp4` (optional mute, loop fallback, and frame-sheet generation) to save `final/<motion_id>.mp4`.

### Step 6: Dual Verification (Gate 2) & Delivery

1. Generate a 4-frame dark-checkerboard QA contact sheet + mathematical alpha audit (`corner_alpha == 0`, `interior_alpha == 255`) using `scripts/video_ops.py qa-sheet` (built into `key-export` via `--qa-sheet`).
2. Visually inspect every QA sheet (delegate batches of >=4 sheets to a read-only subagent returning text-only verdicts if supported) against [references/keying-and-qa.md](./references/keying-and-qa.md):
   - If any transparent output has thin color fringe or ghosting, tune keying parameters (`--sim`, `--blend`, `--erode`) and re-export **locally at zero video cost**, then re-verify.
3. Deliver a concise summary table listing each item's base image, raw master, final asset path, file size, QA status, and total credits/cost used.
