# Studio music and sound effects

Use the [official Audio Library guide](https://support.google.com/youtube/answer/3376882) and [Studio](https://www.youtube.com/audiolibrary). For every new production, search the live tabs with the browser, record the query and date in the plan and verify the license in Studio. If sign-in is missing, ask for Studio results or local downloads. Use a fresh search for each video even when an earlier choice might fit. Do not treat a filename, preview link or prior selection as license evidence.

Run the following from this skill after approval. Replace the sample paths and metadata with the actual downloaded items. Use --no-attribution only when confirmed in Studio. Otherwise use --credit with the exact text.

~~~powershell
python scripts/music.py attach --channel CHANNEL --draft ID --query "gentle instrumental" --file "C:/Downloads/music.mp3" --title TITLE --artist ARTIST --no-attribution
python scripts/music.py attach --kind sfx --channel CHANNEL --draft ID --query "door latch" --file "C:/Downloads/latch.mp3" --title TITLE --at 8.42 --event "door closes" --no-attribution
python scripts/music.py show --channel CHANNEL --draft ID
~~~

Music is recorded in music-selection.json and music-credits.txt. Effects are recorded in sfx-cues.json with their own credits. Include all required credits in the delivery description. Validate the hash again before use. The cue record is a proposal. Place it on the approved timeline and audition its full tail. For separate cuts in a shared draft, scope each selection and cue sheet to its episode. Never overwrite reviewed records.

The standalone mix command is a music-only comparison with automatic sidechain ducking unless speech is explicitly absent. Use timed automation for final delivery. Keep old catalog tools for historical projects only.
