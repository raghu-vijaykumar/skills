# AI thumbnail workflow

Generate the thumbnail with an image-generation model by default. Give the
model multiple visual references and ask it to create a new thumbnail image.
Do not assemble the published artwork by programmatically compositing frames
and text. A raw video frame with overlaid text is only a fallback when the
creator explicitly asks for it. Resizing or encoding an accepted AI image to
meet the platform's file limits is allowed; it is not a new thumbnail design.

## Inputs

1. Gather at least two visual references when available. Use creator-supplied
   photos first for the people who should appear, then capture representative
   frames from the approved video for the places, action, and visual context.
   Select a few distinct references rather than near-duplicate frames. Do not
   silently substitute a person from another trip or invent an unfilmed event.
2. Gather the spoken context: `transcript.json`, an authored voiceover, or the
   audio description. If `transcript.json` has `speech: false`, say that there
   is no spoken hook and use the ambient audio and visible subject instead.
3. Read `title.txt` and `description.txt`, or draft them from the same audio and
   visual context.

## Prompt template

```text
Create a YouTube thumbnail in 16:9 landscape at 1280x720.

Video context:
- Title: <title>
- Spoken/voiceover hook: <exact quote or "no speech; ambient audio only">
- Subjects: <subjects visible in the supplied frames>
- Setting: <setting visible in the supplied frames>
- Tone: <tone from the audio and footage>

Identify each supplied image's role: creator portrait, place, action, or style.
Use the supplied images as references for the people, setting, and color.
Preserve the recognizable likeness of real people in supplied photos. Create a
new polished editorial image, not a screenshot or a programmatic collage with
text overlaid.
Include short thumbnail text: "<3-6 words>".
Keep the subject large and readable at small size. Leave safe margins.
Do not invent landmarks, brands, logos, locations, or events that are not in the
frames or the spoken context. Do not add watermarks.
```

## Approval

Show the generated image to the user. Check the people's likenesses, factual
setting, text spelling, and phone-size readability. If they request changes,
regenerate with the corrected context or composition. Write `thumbnail.png` or
`thumbnail.jpg` only after approval. Keep the prompt, reference image paths and
hashes, and accepted generated image together for provenance.

## Requirements

- 16:9 landscape, 1280x720 or larger.
- Under 2 MB for YouTube.
- Text is short, legible, and truthful.
- No fake logos, no misleading claims, no unrelated people.
- If the video has no speech, do not claim a spoken hook in the thumbnail or
  metadata.
- The title and description must use the same transcript/voiceover/audio context
  as the thumbnail, not just the visuals.
