"""Synthesize one phrase and save the provider's word boundaries with its audio."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import edge_tts


async def synthesize(args: argparse.Namespace) -> None:
    # Collect audio and timing from the same response so a later TTS take cannot
    # silently become the clock for a different approved narration file.
    audio = bytearray()
    words: list[dict[str, float | str]] = []
    communication = edge_tts.Communicate(
        args.text, voice=args.voice, rate=args.rate, boundary="WordBoundary"
    )
    async for event in communication.stream():
        if event["type"] == "audio":
            audio.extend(event["data"])
        elif event["type"] == "WordBoundary":
            start = event["offset"] / 10_000_000
            end = (event["offset"] + event["duration"]) / 10_000_000
            words.append(
                {"text": event["text"], "startSeconds": start, "endSeconds": end}
            )

    if not audio or not words:
        raise RuntimeError("TTS returned no audio or no word boundaries")
    if any(
        not word["text"]
        or word["endSeconds"] <= word["startSeconds"]
        or (index and word["startSeconds"] < words[index - 1]["startSeconds"])
        for index, word in enumerate(words)
    ):
        raise RuntimeError("TTS returned invalid word boundaries")

    media = Path(args.output_media)
    timing = Path(args.output_words)
    media.parent.mkdir(parents=True, exist_ok=True)
    timing.parent.mkdir(parents=True, exist_ok=True)
    media.write_bytes(audio)
    timing.write_text(json.dumps(words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True)
    parser.add_argument("--voice", required=True)
    parser.add_argument("--rate", default="+0%")
    parser.add_argument("--output-media", required=True)
    parser.add_argument("--output-words", required=True)
    asyncio.run(synthesize(parser.parse_args()))


if __name__ == "__main__":
    main()
