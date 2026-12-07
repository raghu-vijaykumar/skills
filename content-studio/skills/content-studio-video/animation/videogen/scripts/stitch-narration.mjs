import {execFileSync} from 'node:child_process';

export function stitchNarration(concatList, output) {
  // Decode and encode once so each phrase's MP3 padding does not accumulate
  // between measured word cues and the assembled narration clock.
  execFileSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'concat',
    '-safe', '0', '-i', concatList, '-c:a', 'libmp3lame', '-q:a', '4', output],
  {stdio: ['ignore', 'ignore', 'pipe']});
}
