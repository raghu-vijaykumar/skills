import test from 'node:test';
import assert from 'node:assert/strict';
import {groupPhrases} from '../scripts/paragraphs.mjs';

test('only a topic change gets a long default pause', () => {
  const cues = ['a', 'a', 'b'].map((paragraph, id) => ({paragraph, id}));
  groupPhrases(cues);
  assert.deepEqual(cues.map(x => x.pause), [0, 1, undefined]);
  assert.throws(() => groupPhrases([{id:1}, {id:2}]), /paragraph/);
  assert.throws(() => groupPhrases([...cues, {paragraph:'a'}]), /Noncontiguous/);
  cues[0].pause = 4;
  assert.throws(() => groupPhrases(cues), /pause/);
});
