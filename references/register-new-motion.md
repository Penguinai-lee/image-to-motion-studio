# Registering a New Motion Pack

`image-to-motion-studio` discovers motion packs dynamically from `./motions/*/` (ignoring `_template/`). You never need to edit `SKILL.md` to add a new motion (such as `celebrate`, `think`, `nod`, `surprised`, or `turntable`).

---

## Option A: Conversational Registration

Ask your agent: *"Add a new motion pack called `<motion_id>` to `image-to-motion-studio` for `<description of action>`."*

The agent will:
1. Copy `motions/_template/motion.md` to `motions/<motion_id>/motion.md`.
2. Fill in clear, camera-locked, return-to-start-pose prompt templates for:
   - `limbed_character` (arms/hands/flippers)
   - `naturally_limbless` (squash-and-stretch + accessory/eye acting, with explicit no-limb guard)
   - `object_or_scene` (if applicable)
3. Verify discovery by running:
   ```bash
   python ./scripts/video_ops.py list-motions ./motions
   ```

---

## Option B: Manual Registration

1. Create a folder `motions/<motion_id>/` using lowercase hyphenated naming (e.g., `motions/celebrate/`).
2. Copy `motions/_template/motion.md` into `motions/<motion_id>/motion.md`.
3. Fill in the YAML frontmatter (`id`, `name`, `targets`, `default_duration`, `loopable`) and concise prompt templates.
4. Keep every transparent-mode prompt compliant with the **4 Chroma Invariants**:
   - Static locked-off camera (no zoom, pan, or tilt)
   - Flat unchanged chroma screen with zero floor or cast shadows
   - Smooth return to exact starting pose (so all motions for a subject stitch seamlessly)
   - Explicit audio state (`Silent, no speech, no music, no text, no watermarks` by default)
5. Confirm `python ./scripts/video_ops.py list-motions ./motions` lists the new pack cleanly.
