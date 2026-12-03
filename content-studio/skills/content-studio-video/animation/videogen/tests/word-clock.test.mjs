import test from 'node:test';
import assert from 'node:assert/strict';
import {cueStart, wordStart} from '../dist/animation/wordClock.js';

test('visual event follows a changed narration word without copied timestamps', () => {
  const make = (time) => [{id: 'repair', text: 'The lens restores focus.',
    startSeconds: time - 1, endSeconds: time + 2,
    words: [{text: 'The', startSeconds: time - 1, endSeconds: time - 0.8},
      {text: 'lens', startSeconds: time, endSeconds: time + 0.2},
      {text: 'restores', startSeconds: time + 0.25, endSeconds: time + 0.5}]}];
  assert.equal(wordStart(make(4), 'repair', 'lens'), 4);
  assert.equal(wordStart(make(7), 'repair', 'lens'), 7);
  assert.equal(cueStart(make(7), 'repair'), 6);
  assert.throws(() => wordStart(make(7), 'repair', 'missing'), /Missing measured word/);
  assert.throws(() => wordStart([{id: 'repair', text: 'test', startSeconds: 0, endSeconds: 1}], 'repair', 'test'), /no measured words/);
});
