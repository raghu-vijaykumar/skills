import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {MUTED, TEXT} from '../../design/color.ts';
import {FONT_SANS, LINE_HEIGHT, TYPE, WEIGHT} from '../../design/typography.ts';
import {portraitVideoBands} from '../../design/surfaces.ts';

// Shared caption bar, shown below the title in the reserved caption band so it
// never collides with the visual. Displays the current narration phrase
// word-by-word, driven by word boundaries from the same synthesized audio.
export function Captions({
  cues,
  y,
  fontSize = TYPE.caption,
}: {
  cues: readonly {id: string; text: string; startSeconds: number; endSeconds: number;
    words?: readonly {text: string; startSeconds: number; endSeconds: number}[]}[];
  y?: number;
  fontSize?: number;
}) {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const portrait = width < height;
  const {captionTop, side} = portraitVideoBands(width, height);
  const placement = portrait
    ? {left: side, right: side, top: y === undefined ? captionTop : y * height}
    : {left: '50%', top: (y ?? 0.115) * height, width: '86%', transform: 'translateX(-50%)'};
  const t = frame / fps;

  const active = cues.find((c) => t >= c.startSeconds && t < c.endSeconds);
  if (!active) return null;

  const progress = Math.max(0, Math.min(1, (t - active.startSeconds) / Math.max(0.001, active.endSeconds - active.startSeconds)));
  const words = active.text.split(/\s+/);
  // Legacy phrase-only caches retain proportional highlighting. A word clock
  // from the current TTS take takes precedence when token counts agree.
  // The provider can emit a short phrase such as "in 1993" as one boundary.
  // Highlight all tokens in that measured group together, preserving its
  // actual onset instead of spreading them evenly across the phrase.
  const boundaryTokens = active.words?.reduce((count, word) => count + word.text.split(/\s+/).filter(Boolean).length, 0);
  const spoken = boundaryTokens === words.length
    ? active.words!.filter((word) => t >= word.startSeconds)
      .reduce((count, word) => count + word.text.split(/\s+/).filter(Boolean).length, 0)
    : Math.floor(progress * words.length);

  return (
    <div
      data-captions
      style={{
        position: 'absolute',
        ...placement,
        display: 'flex',
        alignItems: 'center',
        justifyContent: portrait ? 'flex-start' : 'center',
        flexWrap: 'wrap',
        gap: '0 8px',
        textAlign: portrait ? 'left' : 'center',
        lineHeight: LINE_HEIGHT.caption,
        pointerEvents: 'none',
        fontFamily: FONT_SANS,
      }}
    >
      {words.map((word, i) => {
        const done = i < spoken;
        const isCurrent = i === spoken;
        return (
          <span
            key={i}
            style={{
              fontSize,
              fontWeight: WEIGHT.extraBold,
              color: isCurrent ? TEXT : done ? TEXT : MUTED,
              opacity: isCurrent ? 1 : done ? 0.92 : 0.55,
              background: isCurrent ? 'rgba(13,17,23,0.9)' : 'transparent',
              // Keep the portrait line breaks unchanged as the highlight moves.
              padding: portrait ? '2px 0' : isCurrent ? '2px 6px' : 0,
              borderRadius: 6,
            }}
          >
            {word}
          </span>
        );
      })}
    </div>
  );
}
