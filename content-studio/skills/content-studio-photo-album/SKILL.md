---
name: content-studio-photo-album
description: Turn a photo dump into a curated travel book, wedding album, birthday keepsake, family yearbook or other themed photo story. Select strong images, write personal captions and original quote lines, art-direct individual pages and export a custom-size PDF and JPEGs.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Photo Album

**Page size is mandatory.** Obtain the finished width, height and units of one page from the user before starting. If missing or ambiguous, ask for the size and orientation. Never assume a default or infer it from the photos. Record the exact same size in preflight and album.json. Use width first, for example `8x10in`, `297x210mm` or `25x25cm`. Confirm whether supplied spread dimensions refer to a pair of pages.

Start with the folder, the audience and what is worth remembering. Use supplied context first. Ask only for missing essentials such as a must-include person or an uncertain place. Keep private photographs local. Never rename originals, delete rejects or post the album.

## Read the photographs

Use Python 3.11+ with Pillow 10+, pillow-heif 1.8+ for HEIC/HEIF, and Georgia and Arial on Windows (DejaVu fallback). Resolve the script relative to this skill. Keep the draft outside the photo folder. Use a fresh output path for every run and unique Windows TEMP/content-studio/album/<run-id> storage for studies.

```powershell
python "$skill/scripts/album.py" scan "$photos" "$scratch/index"
```

Inspect every numbered sheet against index.json. Check skipped files and report gaps, including unavailable HEIC codecs and RAW. Request compatible exports if important moments are missing. Use capture times as clues, checking camera clock changes. Group related scenes and bursts visually. Exact duplicates share a selection. Compare similar frames at full size for eye focus, expression, gesture, lighting, distractions and printable detail. Edge scores favor texture and noise. Preserve an irreplaceable imperfect moment in a smaller frame when useful. Document picks, alternates and exclusions by ID.

## Shape the book

Write the story in one sentence, then give each page a job. Choose enough pages for distinct moments. Change scale, alternate energy and stillness, and echo a cover detail at the close. Avoid repeating images or mechanically rotating templates.

- For travel, try arrival, a sense of place, a person in the landscape, a local detail, a turning point and a departure. Verify names and dates. A ticket and a view from the train can tell one story together.
- For a celebration, try anticipation, the gathering, a revealing gesture, the reaction and the quiet afterward. Check that important people have flattering frames. Pair a child's hand on the cake knife with the grandparent's reaction when both exist.
- Compare two themes on the same representative photos. **atlas** uses warm paper, teal serif type and rust accents for field journals. **vow** uses blush paper and wine italics for intimate occasions. **nocturne** uses midnight blue, ivory bold type and gold accents for evening events or graphic architecture. Carry one visual language through the book.
- Give each page a short label and one title, caption or original lyrical line. Write in the requested language and voice. Anchor the line in something visible or supplied. For a rainy outing with a shared umbrella, try *Three of us under one small sky.* Save longer lines for quiet pages. Never invent dialogue, feelings or memories. Verify and credit actual quotations. Keep original lines unattributed and distinguish them in the private notes.
- Direct each crop. Protect faces, hands, horizons and meaningful context. Pick one dominant picture. Use **cover** for a framed opening, **vista** for a wide scene, **portrait** for a tall subject, **keepsake** for a restrained square and **echo** for two related verticals. Change the layout if cropping costs too much. For requested retouching or color edits, identify a visible issue, compare an approved derivative with the original and keep the source and edit history. The compositor handles framing and typography only.

## Choose a reusable template

For an occasion album, set `template` and `palette` at book level. Omit the older `theme` field when using a template. Switch either value independently while keeping layout names, photos, labels and text. Recheck every crop and line break after switching.

- **heirloom** uses arched portraits, fine rules, centered serif titles and paired arches for echo. Check faces near the curved corners. Use vista for an unmasked wide photograph.
- **editorial** uses bold left-aligned typography and asymmetric photography. Try vista for a setting, portrait for the protagonist and echo for action and reaction.

| Occasion | Suggested palette | Alternative | Story cue |
| --- | --- | --- | --- |
| Wedding | rosewood | champagne | Preparations, vows, family |
| Travel | lagoon | papaya | Departures, encounters, home |
| Pre-wedding | lilac | rosewood | Shared places and gestures |
| Reception | champagne | lagoon | Arrival, toasts, dance floor |
| Baby shower | sage | lilac | Small details and people gathering |
| Birthday | papaya | sage | Anticipation, candles, laughter |

These are starting points for any occasion. Match flowers, outfits or landscape colors. For custom colors replace the palette name with an object such as `{"paper":"#FFF6ED","ink":"#572135","accent":"#943C48"}`. Both foreground colors need 4.5 to 1 contrast with the paper. Keep comparison HTML private because it embeds photo proofs. Use a representative page number starting at one.

```powershell
python "$skill/scripts/compare.py" "$photos" "$scratch/styles.html" --plan "$draft/album.json" --page 1
```

## Plan and produce

Write album.json in the draft. Copy file and sha256 from index.json. Focus controls the crop bias on the excess axis from 0 (left/top) to 1 (right/bottom), default 0.5. Use one photo for plate or folio, two for duet, echo, shore, letter, passage or crossing, and three for sequence. For a no-repeat album add `"unique_photos": true` and copy each selected scan record including its dhash. This rejects repeated bytes and close horizontal gradient hashes (seven bits or fewer). Compare visually across days and phones for different crops or near-identical poses that pass the check. A match can also be a false alarm. Pick an alternate if in doubt.

For day folders use `scan` with `--glob "Day */Photos/**/*"` to exclude unrelated videos and previous drafts. The scan may use embedded previews. Confirm final selects against the full originals, particularly faces, rotation, color and sharpness. Use `similar_to` as a review hint. For large collections check output volume space and use a separate album draft.

For interior storytelling use either template. Choose **shore** or **letter** for a landscape above a detail and short reflection, **passage** for a tall lead and small companion, **crossing** for two wide frames separated by one line, **sequence** for a portrait and two related details, **duet** for paired phone portraits, and **plate** or **folio** for a single portrait with a brief caption. Vary pace, leave breathing room and check the focal points in the actual page aspect ratio.

```json
{
  "page_size": "8x10in",
  "template": "editorial",
  "palette": "lagoon",
  "pages": [
    {"layout": "cover", "label": "Western Ghats", "text": "A road through the rain",
     "photos": [{"file": "day1/road.jpg", "sha256": "<source digest>", "focus": [0.5, 0.35]}]}
  ]
}
```

Follow the [workflow precheck](../content-studio-workflow/SKILL.md) and its [approval and checklist instructions](../content-studio-workflow/references/planning.md). Create the draft directory first. Use the non-video profile and time a bounded page study. Include the source inventory, album.json hash, channel or private audience, theme comparison, page decisions, commands, measured estimates, fallbacks and review criteria in the editable plan. Obtain explicit approval of that revision before production. Recheck hashes before export and renew approval for changes.

```powershell
python "$workflow/scripts/preflight.py" --folder "$draft" profile --social
python "$workflow/scripts/preflight.py" --folder "$draft" init --kind album --page-size "$pageSize" --goal "$story" --input "$photos" --deliverable "$draft/book/album.pdf"
python "$skill/scripts/album.py" proof "$photos" "$draft/proofs" --plan "$draft/album.json"
python "$skill/scripts/album.py" render "$photos" "$draft/book" --plan "$draft/album.json"
```

Inspect proofs for sequence, awkward line breaks, missing glyphs and crops. Inspect the actual exported PDF page by page and JPEGs at full resolution. Compare review.json enlargement and retained area with the source, check skin tones and private details, confirm counts and record each decision. A failed run may leave partial files. Deliver only verified outputs. Keep the editable plan and review records private. Verify the actual PDF dimensions against the requested page size. Pages are rasterized at 300 dpi for final and 100 dpi for proof, rounded to the nearest pixel. Minimum edge is one inch and maximum area is 500 square inches. Confirm vendor bleed, gutter and color requirements separately before print.
