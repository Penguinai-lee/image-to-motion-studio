---
id: <motion-id>
name: <Human Readable Motion Name>
targets: [limbed_character, naturally_limbless, object_or_scene]
default_duration: 5
loopable: true
summary: <One-sentence description of what this motion does and when to use it.>
---

# Motion Pack: `<motion-id>`

Describe when to choose this motion pack and how it pairs with `idle`, `greet`, or `talk`.

---

## Prompt Prefix (Transparent Overlay Mode Only)

```text
Static locked-off camera, no camera movement, no zoom, no pan.
Solid flat uniform chroma key <SCREEN_NAME> screen background (<SCREEN_HEX>), completely unchanged, even soft studio lighting, no floor, no shadows or reflections on the background, no extra objects.
```

---

## Branch A: `limbed_character`

```text
The <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place and <DESCRIBE ACTION CLEARLY>, then smoothly settles back into its exact starting pose. Preserve the exact <ART_STYLE>, colors, outfit, and proportions from the starting frame. Silent, no speech, no music, no text, no watermarks.
```

---

## Branch B: `naturally_limbless`

```text
The cute armless <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place and <DESCRIBE SQUASH-STRETCH / ACCESSORY / EYE ACTION>, smoothly returning to its exact starting pose. Preserve the exact <ART_STYLE>, colors, accessories, and armless shape from the starting frame — do not add arms, hands, legs, or a mouth. Silent, no speech, no music, no text, no watermarks.
```

---

## Motion QA Checks
- <Key visual check 1>
- <Key visual check 2>
- Smooth return to frame 1 pose and position.
