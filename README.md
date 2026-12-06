# Image to Motion Studio (Agent Skill)

A portable, cross-agent, backend-agnostic **Agent Skill** that turns **any single image or image batch** (avatars, mascots, pixel sprites, 3D renders, turnaround sheets, icons, or full-frame artwork) into reusable, seamlessly looping video assets — either **transparent-background overlays** (VP9 WebM / ProRes 4444 MOV for HyperFrames, web, OBS, or NLEs) or **full-frame MP4 clips**.

Works with **Antigravity**, **Claude Code**, **Cursor**, **Codex**, **Gemini CLI**, and any agent supporting the open `SKILL.md` specification, paired with **any image-to-video model** (Google Flow via `gflow` MCP/CLI, Veo API, Kling, Runway, Seedance, Vidu, ComfyUI, or native agent video tools).

Pairs naturally downstream of `image-style-studio` (**Image Style Unification -> Reusable Motion Asset Library**).

---

## Key Capabilities

- **Dual Output Modes**:
  - **Transparent Overlay Mode**: Smart tri-color chroma screen selection (`#00FF00` green, `#FF00FF` magenta, `#0000FF` blue) -> locked-camera generation -> auto-sampled YUV chroma keying + color-specific despill -> **transparent VP9 WebM** (or **ProRes 4444 MOV**).
  - **Full-Frame Mode**: Keeps original artwork/scene backgrounds and outputs clean looping `.mp4` clips.
- **Canonical Start/End Frame Stitching**: Every motion for a subject shares the same `base_<aspect>.png` as both `initial_frame` and `end_frame` (with `pingpong`/`xfade` fallbacks for start-frame-only models), so `idle`, `greet`, and `talk` clips chain seamlessly with zero frame jump.
- **Zero-Waste Twin Quality Gates**:
  - **Gate 1 (Pre-Spend Base Audit)**: Triages cropped limbs, turnaround sheets, ground shadows, white halos, and enclosed interior holes on a contact sheet *before* spending video credits.
  - **Gate 2 (Post-Keying Visual + Mathematical Alpha Audit)**: Generates 4-frame dark-checkerboard QA strips and checks `corner_alpha == 0` / `interior_alpha == 255` so magenta/green fringe or ghosted interiors are caught and re-keyed locally at zero extra model cost.
- **Armless-Safe Prompting**: Explicitly distinguishes limbed characters from naturally armless mascots/blobs (using squash-and-stretch hops, accessory inertia, and eye blinks while forbidding unwanted sprouted limbs).
- **Pluggable Motion Packs (`motions/`)**: Discovers motions dynamically at runtime (`greet`, `idle`, `talk`, `subtle-alive`, plus `_template/` for custom motions).
- **Cross-Platform CLI (`scripts/video_ops.py`)**: Pure Python + `ffmpeg` + `Pillow` (optional `rembg` for shadow-bearing 3D white-background cutouts) — works identically on Windows, macOS, and Linux.

---

## Included Motion Packs

| Motion ID | Target Subjects | Description |
| :--- | :--- | :--- |
| `greet` | Limbed characters & armless mascots | Friendly wave (limbed) or squash-and-stretch hop + accessory bob (armless), returning to base pose |
| `idle` | Any character or mascot | Subtle breathing, natural blinking, gentle float/sway for continuous background looping |
| `talk` | Any character or mascot | Rhythmic speaking gestures / bouncy cadence designed to pair with voiceover narration |
| `subtle-alive` | Any arbitrary image (objects, logos, scenes, posters) | Gentle ambient motion (shimmer, float, breeze, micro-parallax) without breaking composition |

---

## Installation (Any Agent)

Copy or symlink this folder into your agent's skills directory:

- **Antigravity / Open Agent Skills**: `.agents/skills/image-to-motion-studio/` (or register your shared `skills/` root)
- **Claude Code**: `.claude/skills/image-to-motion-studio/` (or `~/.claude/skills/image-to-motion-studio/`)
- **Cursor / Codex**: copy into your workspace or global skills folder

### Dependencies for `scripts/video_ops.py`

- **Required**: Python 3.10+, [`Pillow`](https://pypi.org/project/pillow/), and `ffmpeg` / `ffprobe` on `PATH` (with `libvpx-vp9` for transparent WebM).
- **Optional** (for 3D renders on white backgrounds with soft floor shadows): `rembg[cpu]` (can be invoked on demand via `uv run --with "rembg[cpu]" --with pillow`).

```bash
pip install pillow
ffmpeg -version
```

---

## Directory Structure

```text
image-to-motion-studio/
├── SKILL.md                         # Core backend-agnostic SOP (auto-discovers motions/)
├── README.md
├── motions/
│   ├── _template/motion.md          # Copy to register a new motion pack
│   ├── greet/motion.md              # Wave / armless bounce greeting
│   ├── idle/motion.md               # Looping breathing & blink idle
│   ├── talk/motion.md               # Speaking gesture / cadence loop
│   └── subtle-alive/motion.md       # Generic ambient motion for any image
├── references/
│   ├── video-backends.md            # Capability matrix & adapters (gflow, Veo, Kling, Runway, ComfyUI, APIs)
│   ├── triage-and-prep.md           # 5-axis triage, tri-color screen selection & base prep
│   ├── keying-and-qa.md             # Color-safe keying formulas, alpha checks & QA rubric
│   └── register-new-motion.md       # How to register a new motion pack
└── scripts/
    └── video_ops.py                 # list-motions / inspect / prep-base / make-grid / key-export / finalize-mp4 / qa-sheet
```

---

## Quick Verification

```bash
python scripts/video_ops.py list-motions motions
python scripts/video_ops.py --help
```
