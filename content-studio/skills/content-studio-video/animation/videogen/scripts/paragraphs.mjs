import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

// A phrase is a recording unit, not necessarily a topic boundary.
export function groupPhrases(phrases) {
  const seen = new Set();
  let previous;
  for (const phrase of phrases) {
    const key = phrase.paragraph ?? (phrases.length === 1 ? 'single' : null);
    if (typeof key !== 'string' || !key.trim()) throw new Error(phrase.id + ': missing paragraph ID');
    phrase.paragraph = key.trim();
    if (previous !== phrase.paragraph && seen.has(phrase.paragraph)) throw new Error('Noncontiguous paragraph ' + key);
    seen.add(phrase.paragraph);
    previous = phrase.paragraph;
  }
  for (const [i, phrase] of phrases.entries()) {
    const next = phrases[i + 1];
    if (!next) continue;
    const same = next.paragraph === phrase.paragraph;
    phrase.pause ??= same ? 0 : 1;
    if (!Number.isFinite(phrase.pause) || phrase.pause < 0 || (same && phrase.pause > .9))
      throw new Error(phrase.id + ': invalid paragraph pause');
  }
}

export function checkSpeech(audio, phrases) {
  if (phrases.length < 2) return;
  const audit = fileURLToPath(new URL('../../../audio/narration/scripts/audit_cadence.py', import.meta.url));
  const cues = phrases.map(({id, paragraph, startSeconds}) => ({id, paragraph, start: startSeconds}));
  execFileSync(process.platform === 'win32' ? 'python' : 'python3', [audit, '--check-track'], {
    input: JSON.stringify({audio, cues}), stdio: ['pipe', 'pipe', 'inherit'],
  });
}
