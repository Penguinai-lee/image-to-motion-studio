---
id: idle
name: Subtle Breathing Idle
targets: [limbed_character, naturally_limbless, object_or_scene]
default_duration: 5
loopable: true
summary: Calm continuous background loop with natural blinking, soft breathing/floating, and micro-sway.
---

# Motion Pack: `idle`

Use as the foundational resting loop behind tutorials, dialogues, dashboards, or listening beats. Pairs seamlessly with `greet` and `talk` when generated from the same canonical `base_<aspect>` frame.

---

## Prompt Prefix (Transparent Overlay Mode Only)

```text
Static locked-off camera, no camera movement, no zoom, no pan.
Solid flat uniform chroma key <SCREEN_NAME> screen background (<SCREEN_HEX>), completely unchanged, even soft studio lighting, no floor, no shadows or reflections on the background, no extra objects.
```

---

## Branch A: `limbed_character`

```text
The <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place in a calm, relaxed idle loop: gentle subtle breathing motion in the chest and shoulders, one or two natural relaxed blinks, very slight soft sway of hair, clothing, or tail, with arms resting naturally in their starting position, smoothly returning to its exact starting pose. Keep motion subtle and calm — no waving, no jumping, no sudden gestures. Preserve the exact <ART_STYLE>, colors, outfit, and proportions from the starting frame. Silent, no speech, no music, no text, no watermarks.
```

---

## Branch B: `naturally_limbless`

```text
The cute armless <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place in a calm, cozy idle loop: soft rhythmic breathing squash-and-stretch (very gentle 2–3% expansion and settling), one or two warm natural blinks, and a tiny relaxed sway, smoothly returning to its exact starting pose. Keep motion subtle and calm — no big jumps. Preserve the exact <ART_STYLE>, colors, accessories, and armless shape from the starting frame — do not add arms, hands, legs, or a mouth. Silent, no speech, no music, no text, no watermarks.
```

---

## Branch C: `object_or_scene`

```text
The <ART_STYLE> <SUBJECT_DESCRIPTION> remains centered and steady with a gentle calm ambient loop: subtle soft hovering float or gentle micro-breathing pulse, faint soft surface shimmer, smoothly returning to its exact starting position and lighting. Preserve exact design, geometry, and colors. Silent, no speech, no music, no text, no watermarks.
```

---

## Motion QA Checks
- Movement stays calm and non-distracting (no erratic jumps or hand gestures).
- Seamlessly loops back to frame 1 with zero drift in position or scale.
