import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {execFileSync, spawnSync} from 'node:child_process';
import {stitchNarration} from '../scripts/stitch-narration.mjs';

const available = ['ffmpeg', 'ffprobe'].every((tool) => spawnSync(tool, ['-version'], {stdio: 'ignore'}).status === 0);

test('assembled MP3 follows the sum of measured phrase durations', {skip: !available}, () => {
  const parent = path.join(os.tmpdir(), 'content-studio', 'narration-stitch-test');
  fs.mkdirSync(parent, {recursive: true});
  const dir = fs.mkdtempSync(path.join(parent, 'run-'));
  try {
    const phrases = [440, 880].map((frequency, index) => {
      const file = path.join(dir, `${index}.mp3`);
      execFileSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi',
        '-i', `sine=frequency=${frequency}:duration=1`, '-c:a', 'libmp3lame', '-q:a', '4', file]);
      return file;
    });
    const list = path.join(dir, 'concat.txt');
    fs.writeFileSync(list, phrases.map((file) => `file '${file.replaceAll('\\', '/')}'`).join('\n') + '\n');
    const output = path.join(dir, 'narration.mp3');
    stitchNarration(list, output);
    const duration = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries',
      'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', output], {encoding: 'utf8'}).trim());
    assert.ok(Math.abs(duration - 2) < 0.03, `two one-second cues became ${duration}s`);
  } finally {
    fs.rmSync(dir, {recursive: true, force: true});
  }
});
