import {groupPhrases, checkSpeech} from './paragraphs.mjs';
import fs from 'node:fs';
import path from 'node:path';
import {validateScenePlan} from './scene-plan.mjs';

const seconds = (frame, fps) => frame / fps;
export function alignmentSegments(plan, cues) {
  if (plan.scenes.length !== cues.length) throw new Error('One narration cue per scene is required for alignment');
  return plan.scenes.map((scene, i) => {
    const cue = cues[i];
    if (scene.narrationCueIds.length !== 1 || scene.narrationCueIds[0] !== cue.id)
      throw new Error(`Narration cue mismatch in ${scene.id}`);
    const duration = seconds(scene.endFrame - scene.startFrame, plan.fps);
    const original = cue.endSeconds - cue.startSeconds;
    if (!(duration > 0 && original > 0)) throw new Error(`Invalid narration duration in ${scene.id}`);
    if (original > duration + .05) throw new Error(scene.id + ': extend picture or shorten the script');
    return {id: scene.id, cue, start: cue.startSeconds, duration: original, tempo: 1};
  });
}

export function alignNarration(folder) {
  const checked = validateScenePlan(folder);
  if (!checked) throw new Error('scene-plan.json is required');
  const {plan} = checked;
  const audioDir = path.join(folder, 'assets', 'generated', 'audio');
  const audio = path.join(audioDir, 'narration.mp3');
  const cacheFile = path.join(audioDir, '.narration-cache.json');
  const cueFile = path.join(folder, 'assets', 'generated', 'narration.ts');
  for (const file of [audio, cacheFile, cueFile]) if (!fs.existsSync(file)) throw new Error(`Missing ${file}; run videogen narration`);
  const cache = JSON.parse(fs.readFileSync(cacheFile, 'utf8'));
  // Multi-phrase masters have a measured speech clock. Align pictures to it
  // instead of padding or accelerating each phrase to match a scene.
  if (!cache.timedPhrases.length) throw new Error('No narration cues');
  groupPhrases(cache.timedPhrases);
  checkSpeech(audio, cache.timedPhrases);
  for (const scene of plan.scenes) {
    for (const id of scene.narrationCueIds ?? []) {
      const cue = cache.timedPhrases.find(row => row.id === id);
      if (!cue || cue.endSeconds <= scene.startFrame / plan.fps || cue.startSeconds >= scene.endFrame / plan.fps)
        throw new Error(scene.id + ': move the cut to the measured paragraph clock');
    }
  }
  if (cache.audioDurationSeconds > plan.durationFrames / plan.fps + .05)
    throw new Error('Extend picture or shorten the spoken paragraph');
  return {duration: cache.audioDurationSeconds, scenes: plan.scenes.length, maxTempo: 1};
}
