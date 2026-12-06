---
id: greet
name: Cheerful Greeting
targets: [limbed_character, naturally_limbless]
default_duration: 5
loopable: true
summary: Friendly wave (for limbed characters) or squash-and-stretch hop & accessory bob (for armless mascots), returning smoothly to exact start pose.
---

# Motion Pack: `greet`

Use for character entrances, introductions, section transitions, and friendly avatar greetings. Designed to return smoothly to the exact starting frame so it stitches seamlessly with `idle` and `talk`.

---

## Prompt Prefix (Transparent Overlay Mode Only)

Always prepend these two lines in `transparent` mode (omit in `full-frame` mode):
```text
Static locked-off camera, no camera movement, no zoom, no pan.
Solid flat uniform chroma key <SCREEN_NAME> screen background (<SCREEN_HEX>), completely unchanged, even soft studio lighting, no floor, no shadows or reflections on the background, no extra objects.
```
- `<SCREEN_NAME>` / `<SCREEN_HEX>`: `green` (`#00FF00`), `bright magenta` (`#FF00FF`), or `bright pure blue` (`#0000FF`).

---

## Branch A: `limbed_character` (Hands, Arms, Paws, or Flippers)

```text
The <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place and performs a warm friendly greeting: it blinks naturally with a cheerful smile, tilts its head gently, raises its <RIGHT_LIMB_OR_BOTH_HANDS> to wave hello happily side to side twice <OPTIONAL_PROP_OR_TAIL_MOTION>, then lowers its <LIMB> smoothly back to its side and settles into its exact starting pose. Preserve the exact <ART_STYLE>, colors, facial features, outfit, props, and proportions from the starting frame. Silent, no speech, no music, no text, no watermarks.
```

### Style & Variant Tips
- **Holding an object (e.g., glowing orb, laptop)**: Either wave one free hand while keeping the prop steady, or lift/present the prop gently with a cheerful head nod.
- **2D pixel art**: Add `"Maintain crisp retro pixel-art aesthetics with discrete pixel-clean motion; do not turn into smooth 3D or blurry gradients."`
- **Raised-arms starting pose**: Wave both raised hands cheerfully side to side rather than forcing arms down first.

---

## Branch B: `naturally_limbless` (Armless Blobs, Plushies, Geometric Mascots)

```text
The cute armless <ART_STYLE> <SUBJECT_DESCRIPTION> stays centered in place and performs a cheerful greeting: it squashes down playfully to anticipate, pops up into a happy bouncy hop while tilting warmly toward the viewer, <ACCESSORY_OR_EYE_ACTING>, and lands with a soft squishy bounce smoothly settling back into its exact starting pose. Preserve the exact <ART_STYLE>, colors, textures, accessories, and armless shape from the starting frame — do not add arms, hands, legs, or a mouth. Silent, no speech, no music, no text, no watermarks.
```

### Signature Accessory / Eye Acting Examples
- **Hat / beret**: `its beret lifts slightly with inertia and bobs cheerfully`
- **Glasses / sunglasses**: `a crisp glossy shine glides across its glasses as it tilts playfully`
- **Large expressive eyes**: `blinks its big expressive eyes warmly while tilting cheerfully`
- **Plain dome / orb**: `bobs curiously side to side with a soft jelly-like squish`

---

## Motion QA Checks
- Clear wave or bounce peaks around mid-clip (frames 2–3 of the 4-frame QA sheet).
- Start (frame 1) and end (frame 4) match pose and screen position.
- Zero extra fingers on limbed characters; zero sprouted limbs/mouth on armless mascots.
