# Input Triage, Chroma Selection & Base Preparation

Run this triage in Step 2–3 **before** invoking any paid video model. Clean, standardized base images prevent 90% of animation glitches and chroma-key failures.

---

## 1. Five-Axis Input Triage

Run `python ./scripts/video_ops.py inspect <input_file_or_dir>` first, then visually inspect each image (for >=4 images, delegate to a read-only subagent returning **text-only** findings if supported) and record:

| Axis | Categories | Action |
| :--- | :--- | :--- |
| **1. Subject Type** | `limbed_character` / `naturally_limbless` / `object_or_scene` | Picks the right prompt branch (`limbed` vs `armless` with explicit no-limb guard vs ambient motion). |
| **2. Completeness** | `ready` / `cropped_incomplete` / `turnaround_sheet` | Repair `cropped_incomplete` or extract single front view from `turnaround_sheet` with an image model *before* video generation. |
| **3. Source Background** | `transparent_png` / `white_closed_outline` / `white_3d_or_shadow` / `existing_chroma` / `complex_scene` | Determines how to isolate the subject cleanly (see Section 3). |
| **4. Chroma Color** *(transparent mode)* | `green` (`#00FF00`) / `magenta` (`#FF00FF`) / `blue` (`#0000FF`) | Zero color overlap with the subject (see Section 2). |
| **5. Defects** | White cutout halos, ground contact shadows, enclosed white/green holes, stains/stray fragments, tight margins | Clean deterministically before Gate 1 QA. |

---

## 2. Tri-Color Chroma Screen Selection (`transparent` Mode)

Never default blindly to green screen if the subject contains green or yellow-green hues.

| Subject Palette | Pick Screen Color | Hex | Why |
| :--- | :--- | :--- | :--- |
| No green/cyan/lime (blues, reds, pinks, warm browns, black/white, skin tones) | **Green** | `#00FF00` | Best H.264/YUV chroma preservation and built-in green despill |
| Contains green, lime, chartreuse, teal, cyan, or mint-green (e.g., green frog mascot, mint robot eyes, cyan `>_` terminal text) | **Magenta** | `#FF00FF` | Direct chromatic opposite of green/mint; zero risk of punching holes in green fur or glowing mint eyes |
| Warm golden-yellow, amber, orange, or terracotta with **no** blue/cyan accents | **Blue** | `#0000FF` | Exact RGB complement of yellow/orange; eliminates yellow-green spill and works cleanly with `despill=type=blue` |

> **Edge case (subject has both green AND pink/magenta):** Use **Blue** (`#0000FF`). If the subject contains all three primary chroma hues prominently, consider generating against a contrasting screen that avoids the subject's *outer perimeter* color and tightening `--sim`.

---

## 3. Background Removal & Base-Prep Decision Tree

Use `scripts/video_ops.py prep-base` with the strategy matching the input image:

1. **Pixel art or 2D ink lineart with a closed dark outline on pure white (`white_closed_outline`)**:
   - Method: `--bg-method flood-white --erode 1` (lossless exterior flood-fill from all 4 borders; 1 px erosion trims JPEG white ringing without blurring or distorting interior pixels).
   - **Check for enclosed white holes!** Exterior flood-fill cannot reach white background pockets trapped inside loops (hair ahoge curls, curved tails, under-chin notches, arms-on-hips). Inspect the contact sheet and patch any trapped white pockets before Step 4.
2. **3D matte/clay/vinyl renders on white with soft floor shadows or white-on-white edges (`white_3d_or_shadow`)**:
   - Method: `--bg-method rembg` (uses `rembg` AI matting to cleanly drop floor contact shadows and preserve white headbands/frills/ivory highlights touching the white backdrop).
   - If `rembg` is not installed in the active Python environment, invoke via `uv run --with "rembg[cpu]" --with pillow python ./scripts/video_ops.py prep-base ...`, or fall back to an image-to-image model placing the subject on the target flat chroma screen.
   - **Still check enclosed holes** (gaps under eyeglass rims, headphone arches, and thin floor shadows bridging between legs).
3. **Existing transparent PNG (`transparent_png`)**:
   - Method: `--bg-method alpha` (composites directly onto the target chroma screen with optional `--erode 1` if faint fringe exists).
4. **Existing green/blue screen image (`existing_chroma`)**:
   - Method: `--bg-method flood-green` (or `flood-blue` / `flood-magenta`) with `--erode 2` or `--erode 3` to shave off cutout white halos, and swap to a safer screen color if the subject clashes with the original screen.
   - **Check interior matting holes**: If a dark inner ear or shadow was previously punched through to neon green, patch that interior region back to its surrounding dark color before moving to Step 4.
5. **Full-frame mode (`full-frame`)**:
   - Do **not** remove the background. Fit or pad minimally to the backend's supported aspect ratio only if required, preserving the original scene.

---

## 4. Safe Framing & Margin Targets (`transparent` Mode)

AI video models clip limbs and hops whenever the subject starts near the canvas border.

| Subject Type | Recommended Canvas Fill (within `1080×1920` `9:16` or `1920×1080` `16:9`) | Vertical Offset |
| :--- | :--- | :--- |
| Full-body standing character (waves hands overhead or side-to-side) | ~`740–780 px` max dimension (~55–65% height / ~70% width) | Slightly below center (`+60 px`) for overhead wave headroom |
| Compact armless mascot / blob (jumps & squashes vertically) | ~`660–700 px` max dimension (~20% side margins, ~35% top margin) | Slightly below center (`+80 px`) for jump apex |
| Seated character + prop (e.g., robot at laptop) | ~`760–860 px` max dimension | Slightly below center (`+60 px`) |

---

## 5. Pre-Video Image Repair Templates (Only If `cropped_incomplete` or `turnaround_sheet`)

Use a free or low-cost image-to-image model (e.g., `gflow` `nano2`, 0 Flow credits) to produce a clean `base_<aspect>` image *before* paying for video:

### Template A — Complete Cropped Character Body
```text
Full-body studio portrait of this exact character from the reference image, keeping the identical face, eyes, expression, hair, outfit, textures, and art style. Naturally complete the missing lower body / forearms / hands / feet into a well-proportioned full-body standing pose centered facing the camera, arms relaxed at the sides. Generous empty margin around the character on all four sides (character occupies about 55% of frame height, centered). Solid completely flat uniform bright chroma key <COLOR> screen background (<HEX>), even soft studio lighting, absolutely no floor, no ground shadow, no reflections, no extra objects, no text.
```

### Template B — Extract Single Front View from Multi-View Turnaround Sheet
```text
Single front-facing full-body studio portrait of ONLY the character from the front view of the reference turnaround sheet — show ONLY ONE character centered, NOT a turnaround sheet or multiple views. Faithfully preserve every exact detail from the reference: <LIST EXACT COLORS, TEXTURE, HEADWEAR, SCARF/OUTFIT, FOOT COLOR, EYES>. Standing straight facing the camera in a relaxed symmetric pose. Generous empty margin around the character on all four sides (character occupies about 55% of frame height, centered). Solid completely flat uniform bright chroma key <COLOR> screen background (<HEX>), even soft studio lighting, absolutely no floor, no ground shadow, no reflections, no extra objects, no text.
```

---

## 6. Gate 1 Checklist (Mandatory Before Generating Video)

Build a contact sheet (`python ./scripts/video_ops.py make-grid ...`) and verify every prepared base image:
- [ ] Single centered subject with generous margins on all 4 sides (no clipped arms/feet/hat).
- [ ] Background is 100% uniform flat chroma color (`std ~ 0`) with **zero** floor plane or ground contact shadow.
- [ ] **Zero** missed enclosed white holes (hair loops, tail curves, eyeglass rims, headphone arches, leg gaps).
- [ ] **Zero** eaten interior parts (white headbands/frills/eyes intact; no neon-green holes inside dark ears/clothing).
- [ ] **Zero** white cutout fringe halo around dark or colored outer rims.
- [ ] Subject identity matches original input faithfully.
