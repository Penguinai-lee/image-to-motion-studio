# Video Backend Adapter Guide

`image-to-motion-studio` is backend-agnostic. Before generating video in Step 4, detect which image-to-video tool, MCP server, CLI, or API exists in the current agent environment and select the highest-priority working adapter below.

---

## Capability Matrix & Priority Order

| Priority | Backend | Start + End Frame Lock | Supported Aspects | Typical Loop Duration | Execution Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`gflow` MCP** (`gflow_generate_video`) | **Yes** (`omni_1_2_flash`, up to 10 s; `veo_3_1_lite`) | `9:16`, `16:9` | `4–5 s` (`omni_1_2_flash`) | Sequential per profile; browser-driven |
| 2 | **`gflow` CLI** (`gflow video i2v`) | **Yes** (`--end-frame`) | `9:16`, `16:9` | `4–5 s` | Use only when `gflow` MCP is not registered |
| 3 | **Other Video MCP / Native Agent Video Tools** | Check tool schema | Check tool schema | `4–6 s` | Follow mounted tool schema |
| 4 | **Commercial Video APIs** (Veo / Kling / Runway / Seedance / Vidu) | Model-dependent (Kling, Vidu, Veo 3.1 support start+end; Runway Gen-4 may be start-only) | `9:16`, `16:9`, often `1:1` | `4–5 s` | Async submit + poll `task_id` |
| 5 | **Local Open-Weight / ComfyUI** (Wan 2.1/2.2, CogVideoX, LTX-Video) | Workflow-dependent (FLF2V workflows support start+end) | Flexible (`512x896`, `720x1280`, etc.) | `3–5 s` | Local GPU queue |

---

## Core Capability Rules (Apply to Every Backend)

1. **Seamless Loop Strategy**:
   - **Dual-frame capable backend**: Pass `initial_frame = base_image` AND `end_frame = base_image`. All motions generated from the same canonical base image stitch together with zero frame jump.
   - **Start-frame-only backend**: Generate a gentle motion that naturally settles near the starting pose, then post-process with `scripts/video_ops.py key-export ... --loop-fallback xfade` (short cross-fade loop) or `--loop-fallback pingpong` (forward + reverse boomerang, works well for subtle `idle` / bobbing motions).
2. **Aspect Ratio Alignment**:
   - Match `prep-base --aspect` to a ratio the active backend natively supports (e.g., `9:16` for standing characters on `gflow`, `16:9` for widescreen scenes, or `1:1` if supported by Kling/ComfyUI). Never feed a `1:1` image directly into a `9:16`/`16:9`-only model without padding first.
3. **Spend Confirmation & Hard Caps**:
   - Check remaining balance/credits first when supported.
   - Estimate total cost for batches (`count × per_clip_cost`) and confirm with the user unless they already explicitly approved running the batch.
   - Set per-call spend caps where available (e.g., `max_credits=50` on `gflow`).
   - **Never auto-retry ambiguous billed failures**: If a submit times out or returns `charged: maybe | yes`, inspect the project/job history before regenerating to prevent double billing.

---

## Adapter 1: `gflow` MCP (Google Flow — Preferred When Mounted)

1. **Preflight (0 credits)**:
   - Call `gflow_auth_status(profile=<profile>)` and `gflow_get_credits(profile=<profile>)`.
   - Call `gflow_list_models()` and prefer active models (`retires_on: null`), such as `omni_1_2_flash` (supports custom durations `3–10 s` with `end_frame`, typically 15 credits for 5 s) or `veo_3_1_lite`.
2. **One-Time Upload Consent**:
   - If the very first local upload returns `media-upload-rejected` (`flow-upload-consent-dialog`, `charged: no`), stop and ask the user to manually upload any image once on `flow.google.com` and click Accept on the rights dialog, then resume.
3. **Project Reuse (CRITICAL for Account Safety)**:
   - Capture `flow_project_id` from the first generation (or an existing project) and pass `project="<flow_project_id>"` on every subsequent call in the batch. Repeatedly creating a new project per video increases anti-automation heat.
4. **Sequential Execution & Pacing**:
   - **Never** launch concurrent `gflow` calls on the same profile (`ProfileLockedError`).
   - For batches of >5 videos, pace submissions gently (~30–60 s between submits, using the gap to encode the previous WebM locally) and take a 2-minute breather every 5 clips.
   - **WAF / Cooldown Rule**: If Flow returns `WafRejectionError` (`PUBLIC_ERROR_UNUSUAL_ACTIVITY`, `exit_code: 10`, `charged: no`), **stop immediately**. Do not retry into the block. Inform the user to cool down 30–60 minutes before resuming.
5. **Output Path Rule**:
   - Pass `out_file` as a relative path inside `GFLOW_CLI_OUTPUT_DIR` (e.g., `avatars/01-agent/raw/greet_green.mp4`).

---

## Adapter 2: `gflow` CLI

Use when `gflow` MCP is not mounted but `gflow` is on `PATH`:

```bash
gflow auth status --json
gflow credits user --json
gflow video i2v "<prompt>" \
  --initial-frame "<base_path>" \
  --end-frame "<base_path>" \
  --model omni-1.2-flash \
  --aspect 9:16 \
  --duration 5 \
  --project "<project_id>" \
  --max-credits 50 \
  --out-file "<output_mp4>" \
  --json
```

---

## Adapter 3: Commercial Video APIs (Python / REST Fallback)

When no video MCP is mounted and the user supplies an API key:

- **Google Gemini / Veo API (`google-genai`, `GEMINI_API_KEY`)**:
  - Call `client.models.generate_videos(model="veo-3.1-generate-preview", prompt=..., image=start_img, config={"last_frame": end_img, "aspect_ratio": "9:16", "duration_seconds": 5})` (verify exact active model ID and `last_frame` support in the installed SDK), poll the returned operation until done, and download the video bytes.
- **Kling API (`KLING_ACCESS_KEY` / `KLING_SECRET_KEY`)**:
  - Endpoint `POST /v1/videos/image2video` with `image` (base64/URL), `image_tail` (same base64/URL for seamless loop), `prompt`, `duration: "5"`, `mode: "std"` or `"pro"`. Poll `GET /v1/videos/image2video/{task_id}` and download the MP4.
- **Runway API (`RUNWAYML_API_SECRET`)**:
  - Endpoint `POST /v1/image_to_video` with `promptImage`, `promptText`, `duration: 5`, `ratio`. If the selected model version does not accept an end frame, apply `--loop-fallback xfade` or `pingpong` in Step 5.
- **Seedance / Volcengine / Vidu / OpenAI Sora**:
  - Map `base_image` -> start frame (and end frame where supported), request 4–5 s at matching aspect ratio, poll async task to completion, save raw MP4 to `raw/`, and proceed to Step 5.

---

## Adapter 4: Local ComfyUI / Open-Weight Models (Wan / LTX / CogVideoX)

When the user runs a local GPU ComfyUI server (`http://127.0.0.1:8188`):
- Prefer a **First-Last-Frame-to-Video (FLF2V)** workflow (e.g., Wan 2.1/2.2 FLF2V) binding `base_image` to both start and end frame nodes.
- Keep CFG moderate and denoising faithful to the input chroma screen; save the output MP4 into `raw/` and run `scripts/video_ops.py key-export` identically to cloud backends.
