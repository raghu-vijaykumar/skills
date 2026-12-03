# Renderer integration proof

Pinned source: `Moh4696/cinematic-skill` commit
`bf435561c6203f90f971300efe952b68b5ec3417` under its MIT license.

The local setup check passed with Python 3.13, NumPy, Pillow, Skia and FFmpeg.
The scaffold method created an editable channel draft. The narration method
produced one 48 kHz WAV and a matching timing file from the same synthesis
responses; the Hubble proof contains 160 measured words over 57.762 seconds.
The camera renderer produced bounded stills at 2, 4.8, 7, 16, 24, 29, 31,
36, 45, 55 and 56 seconds. These were visually inspected for focus transitions,
labels and camera composition. The full master is separately reviewed in the
channel draft and is not shipped as a skill example.

`Doc.W` uses the measured word onset when present. A legacy timing file without
words falls back to the original letter-share estimate. The example cue file
shows the expected segment schema; it is synthetic, not film data.
