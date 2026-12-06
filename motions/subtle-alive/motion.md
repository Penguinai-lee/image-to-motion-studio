---
id: subtle-alive
name: Generic Ambient Alive
targets: [object_or_scene, limbed_character, naturally_limbless]
default_duration: 5
loopable: true
summary: Universal gentle motion for any arbitrary image — products, icons, logos, illustrations, or full-frame scenes.
---

# Motion Pack: `subtle-alive`

Use for **any arbitrary input image** (product shots, UI icons, brand logos, scenery, posters, or artwork) in either `transparent` overlay mode or `full-frame` mode.

---

## Mode A: Transparent Overlay (Objects, Icons, Logos, Products)

```text
Static locked-off camera, no camera movement, no zoom, no pan.
Solid flat uniform chroma key <SCREEN_NAME> screen background (<SCREEN_HEX>), completely unchanged, even soft studio lighting, no floor, no shadows or reflections on the background, no extra objects.
The <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered and comes gently to life: subtle smooth floating bob, a soft clean specular light sweep across its surface, and delicate secondary motion on any flexible or glowing parts, smoothly returning to its exact starting position and lighting. Preserve the exact geometry, text/emblems if present, colors, and art style from the starting frame without distorting or morphing the object. Silent, no speech, no music, no extra text, no watermarks.
```

---

## Mode B: Full-Frame Scene / Illustration / Photo (Keep Original Background)

```text
Preserve the exact composition, art style, lighting, colors, and subject fidelity of the starting image. Bring the scene gently to life with natural, restrained ambient motion: <SPECIFIC_SCENE_MOTION — e.g., soft breeze rippling foliage/fabric, gentle drifting clouds or light motes, subtle shimmering water reflections, warm pulsing glow>, with a steady, composed camera (or ultra-gentle micro-breathing motion) that smoothly settles back to the exact starting frame. Do not morph subjects, add people, or introduce sudden scene cuts. Silent, no speech, no music, no text, no watermarks.
```

---

## Motion QA Checks
- Zero unintended warping/morphing of logos, product edges, or geometry.
- In `transparent` mode: chroma background stays flat with zero shadows or color shift.
- In `full-frame` mode: lighting and framing stay coherent and loop smoothly back to frame 1.
