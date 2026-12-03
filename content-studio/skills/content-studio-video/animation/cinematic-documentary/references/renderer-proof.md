# Renderer integration proof

Pinned source: `Moh4696/cinematic-skill` commit
`bf435561c6203f90f971300efe952b68b5ec3417` under its MIT license.

The local setup check passed with Python 3.13, NumPy, Pillow, Skia and FFmpeg.
The scaffold method created an editable channel draft. The narration method
produced one 48 kHz WAV and a matching timing file from the same synthesis
responses; the Hubble proof contains 160 measured words over 57.762 seconds.
The camera renderer produced bounded stills at 2, 4.8, 7, 16, 24, 29, 31,
36, 45, 55 and 56 seconds. These were visually inspected for focus transitions,
labels and camera composition. The full 57.762-second Hubble master was
reviewed at 29 regular samples plus critical frames, corrected for visibility
and safe-zone placement, and hash-inspected. Its SHA-256 is
`d746bcd45510d8042461feb1c9bbd9deba764745b35d9b0089d81030241e8ddd`.
The [source-linked final review](https://github.com/raghu-vijaykumar/revise-labs-content/blob/e814543b571bba450c98a29fb4c6da4eddb49531/drafts/00079-hubble-two-micron-mirror/research/final-review.md)
and [publishing manifest](https://github.com/raghu-vijaykumar/revise-labs-content/blob/e814543b571bba450c98a29fb4c6da4eddb49531/drafts/00079-hubble-two-micron-mirror/publication-package.json)
remain in the channel draft; the video media is local and not shipped as a
skill example.

`Doc.W` uses the measured word onset when present. A legacy timing file without
words falls back to the original letter-share estimate. The example cue file
shows the expected segment schema; it is synthetic, not film data.
