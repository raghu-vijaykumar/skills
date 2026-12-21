# Compact motion themes

During each new video intake, show all ten animated previews together. Let the creator pick by number or name, or skip graphics. The first tile is a demonstration only. Never carry a choice across videos. Reuse a choice already made for this video. Defer this review for raw footage preparation. Respect explicit requests for no graphics.

From the motion graphics skill folder, generate an offline comparison in a fresh task temporary directory. Use a representative, rights-cleared SDR shot with both light and dark areas, preferably from this video. Omit the source and start arguments for a moving neutral background when no suitable shot is available. Use a reviewed SDR proxy for HDR. The gallery embeds a silent 12-second clip. Keep it private.

```powershell
python scripts/themes.py preview --source "<video.mp4>" --start 15 --output "<run>/themes.html"
python scripts/themes.py resolve glass-modern
```

Link the gallery and ask for a choice in chat. The buttons switch previews locally. The sample Dubai labels and schematic route illustrate the design only. Review one moment across all ten, then inspect the preferred design in single view. Record the chosen ID, resolved colours, scale and gallery evidence in the editable plan and approved timeline assets. Retain the selected cue sheet and its hash. A selection does not authorize the production plan, timeline or publication.

| Number | ID | Number | ID |
| --- | --- | --- | --- |
| 01 | midnight-luxe | 06 | electric-violet |
| 02 | ocean-breeze | 07 | desert-sand |
| 03 | sunset-escape | 08 | glass-modern |
| 04 | nordic-minimal | 09 | cinematic-red |
| 05 | emerald-luxury | 10 | pastel-journey |

Use the [catalog](../presets/themes.json) for every graphic. Start at 74% of the original reference dimensions. Maintain safe margins. Keep checklists within 30% of picture height, with up to six rows. Shorten copy or split crowded panels before shrinking type. Inspect phone readability, transitions, overlap and subject clearance over bright and dark shots.

## Production

For the ASS renderer, set the top-level cue sheet field `"theme": "glass-modern"` to the selected ID. Omission preserves the previous look for existing projects. Themed location, two-part title, CTA and checklist cards are compact. Effects inherit palette colours unless explicitly overridden. Use this checklist event inside the events array with real labels and evidence.

```json
{"kind":"checklist","start":1,"end":8,"evidence":"Verified itinerary and arrival shots","items":[{"at":1.5,"label":"Dubai Mall"},{"at":5,"label":"Miracle Garden"}]}
```

The gallery demonstrates the palette and motion direction. Native ASS uses simpler flat panels and transitions. It cannot reproduce the canvas route map or glass gradient. Author real maps, bespoke text and animated buttons in a supported graphics compositor using the resolved tokens. Verify geography. Do not pass map events to ASS. Recipe-specific graphics and stock clips have independent styles. Check compatibility and obtain review of any separate styling before use. Preview each actual graphic on the shot before final timeline approval. Verify the exact render again.
