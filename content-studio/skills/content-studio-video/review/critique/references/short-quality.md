# Shorts evidence

1. Load channel preferences. For each episode declare `script`, `script_ledger`, `master`, `master_ledger` in a JSON array passed to preflight `init --shorts episodes.json`. Paths are draft-relative. For batches, an episode can list its subset of approved input folders in `inputs`.
2. Scan each original before selecting footage. For animation use storyboard preview folders. Scan the exact master again with its shot boundaries.

```powershell
$scan = 'content-studio/skills/content-studio-video/review/quality/scripts/scan_ranges.py'
python $scan --input $source --output $scanJson
python $scan --input $master --timeline $cuts --output $masterScan
```

The analysis clock is 30 fps. Default windows span two seconds. For exact boundaries supply `{"fps":30,"shots":[{"frame":0,"count":60},...]}` covering the entire file. Split mixed-quality windows and rescan. Map times back to original timestamps for VFR edits. Keep HDR picture and metadata decisions separate. Cache by input, timeline and scanner version.

3. Review moving ranges at 1×. Compare the strongest clean alternatives for each beat. Reject bad spans or whole files. Check tilt against verticals, motion against the background and softness against nearby detail. A moving subject or diagonal architecture can trigger false alarms.
4. Set ledger `genre` to `travel` or `other`. For travel, list `stops` and key `research` by stop. Record `cue`, verified `source` URL, `fact`, exact spoken `line`, `viewer_gain` and `gain_type` (context, history, experience or tip). Check sources and meaning manually. Remove lines that only describe the screen.
5. Add one scored `video_quality` artifact alongside narration and virality. Use half points and timestamped observations. Weights in percent:

| stability | level | sharpness | pan | framing | exposure | visibility | relevance | continuity |
|---|---|---|---|---|---|---|---|---|
|20|15|15|15|10|10|5|5|5|

At script stage list `inputs` folders relative to the ledger. Attach `scans` to the picture artifact, one per source or one for the master. Each entry needs `path`, scan file `sha256` and ordered `reviews`, one per range. Each review needs numeric `scores` keyed as above, `observation`, `decision` (opening, ending, hero, use or reject), and `defects` (empty only if clear). For flags record `playback_finding` and `resolution`. Only a verified `false_positive` clears a flag.

Reject shake, tilt, distracting sweeps, blur, obstructions, accidental movement, repeats and channel exclusions. Recheck any repair. Require 4.8 for opening, ending and hero shots, 4.5 elsewhere and 4 per axis. Review `ranked_ranges` by tier. Never select excluded or unresolved ranges.

6. Run the [three scores](artifact-scoring.md#shorts), then preflight `verify --phase before-render` before recording and export. Snapshot the verified checklist when creating the delivery timeline. Recheck the exact master and run `verify --phase complete`. Only evidence can clear a failure. A score cannot establish factual accuracy, shot intent or audience response.
