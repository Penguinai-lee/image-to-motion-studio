---
id: talk
name: Speaking & Explaining Loop
targets: [limbed_character, naturally_limbless]
default_duration: 5
loopable: true
summary: Rhythmic expressive gestures or bouncy speaking cadence designed to loop under voiceover narration.
---

# Motion Pack: `talk`

Use whenever an avatar is narrating, explaining slides, or conversing on screen. Designed to stay silent so you can layer any voiceover track underneath and loop freely.

---

## Prompt Prefix (Transparent Overlay Mode Only)

```text
Static locked-off camera, no camera movement, no zoom, no pan.
Solid flat uniform chroma key <SCREEN_NAME> screen background (<SCREEN_HEX>), completely unchanged, even soft studio lighting, no floor, no shadows or reflections on the background, no extra objects.
```

---

## Branch A: `limbed_character`

```text
The <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place while enthusiastically explaining something to the viewer: animated gentle mouth speaking motion (or cheerful rhythmic beak/visor pulse), friendly expressive eyebrow and head nods, natural blinking, and subtle conversational hand/arm gestures at chest level, smoothly settling back into its exact starting pose at the end. Keep gestures contained near the body so nothing clips the frame. Preserve the exact <ART_STYLE>, colors, outfit, and proportions from the starting frame. Silent, no speech, no audio, no music, no text, no watermarks.
```

---

## Branch B: `naturally_limbless`

```text
The cute armless <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place and animates in a lively conversational speaking rhythm: a series of 3–4 small, expressive rhythmic mini-bounces and enthusiastic tilts left and right as if happily chatting to the viewer, natural blinking and subtle accessory bobbing, smoothly settling back into its exact starting pose at the end. Preserve the exact <ART_STYLE>, colors, accessories, and armless shape from the starting frame — do not add arms, hands, legs, or a mouth. Silent, no speech, no audio, no music, no text, no watermarks.
```

---

## Motion QA Checks
- Expressive speaking cadence is visible without wild displacement or edge clipping.
- Audio stream is stripped during export so voiceover tracks layer cleanly.
- Smoothly returns to frame 1 so clips can repeat seamlessly across long narrations.
